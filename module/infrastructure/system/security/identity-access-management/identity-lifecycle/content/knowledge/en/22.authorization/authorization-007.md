# Context in Authorization: Access Decisions Based on Context and Identity Lifecycle

An employee logs in successfully via Single Sign-On (SSO) and holds the `report-reader` role. The reporting system still needs to answer: **which department's reports** may that person read, in **which environment**, at **what time**, through **which authentication session**, and whether that permission remains valid after the person transfers roles or leaves the company?

If an application only checks "is signed in" or looks solely at role names, it may let users access a former department's data. If the application trusts an `X-Department` header sent by the browser, an attacker can forge a department to expand privileges. These cases show why **authorization** requires an **authorization context** that is properly constructed, verified, and updated.

In **Identity and Access Management (IAM)**, the **authorization context** is the set of relevant, sufficiently trustworthy facts enabling the system to evaluate **who (subject)** wants to **do what (action)** on **which resource (resource)** under **what conditions (environment/session/relationship)** governed by **which policy (policy)**. Context shifts authorization from rigid, role-only rules to decisions aligned with job state and point-in-time conditions.

This lesson is part of the **Authorization** chapter of the **Identity Lifecycle** module, tying directly into **Joiner–Mover–Leaver (JML)**: from verification, account creation, and initial provisioning to role changes, reviews, and revocation. It connects **IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing**, and mitigating **residual access**.

> **Core Principle:** Context is not arbitrary data asserted by the caller. Every attribute affecting permissions must have a **trusted source, scope, freshness, and verification method** matching the action's risk.

## 1. What Is Context in Authorization?

Conceptually, an authorization decision can be represented as:

```text
Decision = Evaluate(
    subject,
    action,
    resource,
    environment,
    session,
    relationships,
    policy
)
```

Example:

- **Subject:** employee `person-1045`, ACTIVE, Finance department.
- **Action:** `invoice.approve`.
- **Resource:** invoice `invoice-0071` in Finance, high value.
- **Environment:** current timestamp, production environment.
- **Session:** user completed MFA, yet the strong authentication occurred past the policy's freshness window.
- **Relationship:** user is not the invoice creator.
- **Policy:** only Finance approvers may approve invoices within their limit, cannot self-approve documents they created, and must satisfy step-up.

The system can return **DENY** or require **STEP_UP** even when the user holds the `finance-approver` role. The right decision depends on active context, not merely group membership in a directory.

### 1.1. Distinguishing Authentication, Authorization, and Context

| Concept | Question Answered | Example |
|---|---|---|
| **Identity proofing** | Has the identity been verified and linked to the right subject? | HR or identity proofing verifies a new hire. |
| **Authentication** | Has the accessing party proved control of the identity's authenticator? | Signing in via IdP with password/passkey and MFA. |
| **Authorization** | Is the authenticated subject or workload permitted to perform this action on the resource? | Whether Finance data export is permitted. |
| **Authorization context** | Which facts/attributes affect the decision right now? | Department, owner, tenant, assurance, expiry, JML state. |
| **Provisioning** | Were accounts/roles/attributes created, updated, or revoked in target systems? | SCIM updating a User or Group. |
| **Audit** | Why did the system allow/deny, and is it verifiable? | Decision log recording policy version, attribute sources, and outcome. |

**Successful authentication does not mean successful authorization.** Likewise, a successful SCIM attribute update does not prove the resource server is using the latest attribute.

### 1.2. How Context Differs from Role

A role represents a set of duties or rights under **Role-Based Access Control (RBAC)**. Context supplies extra facts that constrain or determine whether a role applies:

```text
User holds role: project-editor
Request: PATCH /projects/P-101

Conditions to evaluate:
  - Does P-101 belong to the user's tenant?
  - Is the user still assigned to project P-101?
  - Is the account still ACTIVE?
  - Is the resource in LOCKED state?
  - Does the session meet authentication requirements for this change?
```

Holding a valid role while failing one mandatory condition can still require denial. Context prevents "has role" from being mistaken for "allowed everything under all circumstances."

## 2. Six Context Data Groups to Distinguish

### 2.1. Subject Context — Who Is Acting?

**Subject** is the entity requesting access: a user, service, workload, or delegated principal.

Data may include:

- Stable `subjectId`, subject type (human/service).
- Lifecycle status: `ACTIVE`, `SUSPENDED`, `TERMINATED`.
- Department, job title, unit, manager, or sponsor.
- Roles, groups, entitlements, or approved privileges.
- Tenant, organization, scope of responsibility.
- Contract terms, expiration dates, or active grants.
- Association with a workload or application.
- Identity assurance attributes verified per policy.

Not every system needs all these attributes. **Minimal collection** of facts actually needed for policies reduces HR data exposure.

### 2.2. Action Context — What Is Requested?

**Actions** should be represented specifically, for example:

| Action | Relative Impact | Why Context Matters |
|---|---|---|
| `document.read` | Can be low or high depending on data. | Tenant, owner, classification. |
| `report.export` | Often high due to bulk export. | Scope, limits, DLP, time. |
| `invoice.approve` | Business-sensitive. | Limits, creator, SoD. |
| `user.role.grant` | IAM-privileged. | Target role, resource scope, approval. |
| `secret.read` | Highly sensitive. | Workload, purpose, assurance, policy. |
| `production.deploy` | System-impacting. | Environment, change state, JIT. |

Do not collapse all operations into an `isAuthenticated` flag. The API executing an action must reliably determine the **operation** from the route, method, and targeted resource.

### 2.3. Resource Context — Which Resource?

Resource context may contain:

- ID, resource type, and path/hierarchy.
- Owning **tenant** or organization.
- **Owner** or responsible team.
- Data classification, environment `production`/`test`.
- Department/project/region tied to the resource.
- Business state: draft, approved, archived, locked.
- Sensitive attributes: monetary amount, impact, retention rules.
- Parent–child relationships or delegated scopes.

Crucial point: **resource attributes must be read from the resource-managing system or approved source**, never trusting client-supplied `ownerId` or `tenantId`.

### 2.4. Environment Context — External Conditions

Environmental context can include:

- Current time and active permission windows.
- Network address or zone determined via trusted infrastructure.
- Application environment: staging/production.
- Session risk level or detection-system requirements.
- System change state, maintenance windows, incident mode.
- Access channel: browser, CLI, API, workload.
- Device posture obtained from an authoritative device-management source.

**IP, location, or device alone are not strong standalone identity proof.** An IP may belong to NAT/VPN/shared networks; client headers can be forged. Using environmental context requires assessing provenance and limitations.

### 2.5. Session Context — How Was Authentication Performed?

Session context can contain:

- Session ID or secure session reference.
- Latest authentication timestamp, session lifetime.
- Authentication method and assurance level asserted by the IdP.
- Which policy scope MFA/step-up was completed for.
- Session revocation status, session version, or risk markers.
- Verified issuer/client/audience/tenant.

**MFA completed at one point in time** does not mean the session remains eligible forever to approve sensitive transactions. Policies may require authentication freshness or per-action-tier step-up.

### 2.6. Relationship and Governance Context

Relationships and governance rules cannot always be cleanly captured by a single role:

- Is the user a member of the project containing the resource?
- Is the user the creator of the record?
- Is the approver independent from the requester (**Separation of Duties — SoD**)?
- Who delegated the right, and for what time window?
- Is there an unexpired approval, ticket, or permitted change?
- Which service account is the subject, and are workload/owner valid?
- Is there an approved, unexpired risk exception?

This dataset lets systems enforce rules richer than "role A may perform action B."

## 3. Architecture Using Context for Decisions

In policy-management architectures, responsibilities can separate into:

- **Policy Enforcement Point (PEP):** blocks requests or enforces outcomes; typically in the API/controller/gateway/resource.
- **Policy Decision Point (PDP):** evaluates policies and returns decisions.
- **Policy Information Point (PIP):** supplies attributes, relationships, states, or events for decisions.
- **Policy Administration Point (PAP):** manages, approves, versions, and publishes policies.

These are **logical roles**. A product may combine or distribute them across components.

### 3.1. Decision Flow

```mermaid
sequenceDiagram
    participant C as Client
    participant PEP as API / PEP
    participant PIP as IdP, IAM, DB / PIP
    participant PDP as Policy Decision Point
    participant AUD as Audit

    C->>PEP: Request action on resource
    PEP->>PEP: Authenticate / verify token and identify principal
    PEP->>PIP: Fetch account, resource, relation, session context
    PIP-->>PEP: Attributes + source + timestamp
    PEP->>PDP: subject + action + resource + context
    PDP->>PDP: Evaluate active policy version
    PDP-->>PEP: ALLOW / DENY / INDETERMINATE / obligations
    alt ALLOW and obligations satisfied
        PEP->>PEP: Verify scope and execute action
    else DENY or unmet conditions
        PEP-->>C: Deny / require step-up
    end
    PEP->>AUD: Decision ID, outcome, minimized evidence
```

**A PDP does not protect resources if the PEP ignores its decision.** For instance, checking permissions in the web UI while the backend API skips checks still lets users call the API directly.

### 3.2. Where Must the PEP Enforce?

| Enforcement Point | Can Protect | Limitations |
|---|---|---|
| UI/frontend | Hide buttons, guide navigation. | Not a security boundary; clients can bypass it. |
| API gateway | Validate tokens, tenant, coarse scopes, rate limits. | Often lacks per-resource granular details. |
| Backend controller/service | Business actions/resources/subjects. | Requires full policy integration and coverage. |
| Data access layer | Filter records by tenant/owner/ABAC. | Does not replace business-action checks. |
| Database row-level security | Isolate data under suitable policies. | Depends on app passing trusted identity/context. |
| Secrets manager/cloud IAM | Direct permissions on platform resources. | Has separate policies and principals; needs reconciliation. |

Layered defense is valuable, yet **each layer must know its responsibility**; never rely on hiding a "Delete" button in the frontend to ensure the backend blocks deletion.

## 4. How Should a Valid Authorization Context Be Structured?

Sample request context:

```json
{
  "decisionId": "authz-dec-7021",
  "subject": {
    "id": "person-1045",
    "type": "HUMAN",
    "lifecycleState": "ACTIVE",
    "department": "FINANCE",
    "roles": ["finance-approver"],
    "tenantId": "tenant-a"
  },
  "action": "invoice.approve",
  "resource": {
    "id": "invoice-0071",
    "type": "INVOICE",
    "tenantId": "tenant-a",
    "department": "FINANCE",
    "createdBy": "person-1099",
    "amount": 72000000,
    "currency": "VND",
    "state": "PENDING_APPROVAL"
  },
  "session": {
    "issuer": "https://login.example.invalid",
    "authenticatedAt": "2026-11-23T09:40:00+07:00",
    "assuranceLevel": "MFA_APPROVED_BY_POLICY",
    "revoked": false
  },
  "environment": {
    "requestTime": "2026-11-23T09:48:00+07:00",
    "deployment": "production"
  },
  "policy": {
    "name": "finance-invoice-approval",
    "version": "v7"
  }
}
```

All names and values are **illustrative data**. Amounts, limits, and assurance labels are not mandatory parameters; real policies require explicit definitions, units, and sources.

### 4.1. Context Must Carry Provenance and Freshness

In real applications, attributes should not appear as an unattributed "bag of JSON." For each critical field, know:

| Attribute | Reasonable Source | Must Verify |
|---|---|---|
| `subject.id` | Principal from **verified** token/session, IAM mapping. | Issuer, subject ID, tenant, account link. |
| `subject.lifecycleState` | IAM/HRIS or authoritative directory. | Effective date and freshness. |
| `subject.roles` | IAM/IGA, IdP, or target role registry per architecture. | Grant source, direct rights, caches, and revocation. |
| `resource.tenantId` | Server-side database/resource catalog. | Never trust client query/body. |
| `resource.createdBy` | Controlled business data. | Immutability or mutation audits. |
| `session.assuranceLevel` | IdP/OP and security session manager. | Signed/verified value, contract semantics. |
| `environment.requestTime` | Trusted server/infrastructure clock. | Clock sync, appropriate timezone. |
| `riskScore` if present | Approved risk engine service. | Freshness, confidence, and missing-data handling. |

When critical data is **missing, unverified, or stale**, the PDP must not invent permissive values that allow sensitive actions.

### 4.2. External Input vs. Normalized Context

Distinguish:

1. **Raw input:** route, token, headers, body, network metadata.
2. **Verified input:** verified principal and claims, values from trusted server/gateway.
3. **Canonical authorization context:** normalized object consumed by policy.
4. **Decision evidence:** facts and policy version saved for auditing.

For example, the client sends `department=FINANCE` in the HTTP body. That is **request data**, not proof the subject belongs to Finance. The backend must retrieve department from an approved source or principal claims meeting freshness policies.

## 5. Authorization Decisions Are Not Just a Boolean

A policy engine may yield logical outcomes:

- **ALLOW/PERMIT:** request permitted within evaluated conditions.
- **DENY:** a prohibiting condition or missing permission was identified.
- **NOT_APPLICABLE:** the evaluated policy does not apply to this request.
- **INDETERMINATE:** insufficient facts or error prevents a trustworthy decision.

Exact labels and models vary by tool. **The PEP must have explicit default handling**, normally refusing access when no allowing policy exists or mandatory facts cannot be verified.

### 5.1. Obligations and Advice Accompanying Decisions

Beyond ALLOW/DENY, policies can require **obligations** before executing the action:

- Mandatory **step-up authentication**.
- Independent approval required.
- Restricting returned fields or applying masking.
- Capping exportable record counts.
- Elevated audit logging.
- Active JIT privilege required.
- Rechecking a resource condition before writing.

Example:

```text
decision = CONDITIONAL_ALLOW
obligations = [
  "REQUIRE_RECENT_MFA",
  "RECORD_APPROVAL_AUDIT"
]

PEP executes action only after all
mandatory obligations are satisfied and verified.
```

This is an illustrative model; not every policy engine has a `CONDITIONAL_ALLOW` state. If a product does not support obligations as a standalone outcome, the app can model a step-up-required state and re-evaluate.

### 5.2. Two-Pass Evaluation Examples

| Case | Subject has right role? | Session meets policy? | Resource relationship matches? | Outcome |
|---|---|---|---|---|
| A | Yes | Yes | Yes | ALLOW if other conditions pass. |
| B | Yes | No, needs fresher MFA | Yes | Require STEP_UP or DENY. |
| C | Yes | Yes | No, different tenant | DENY. |
| D | No | Yes | Yes | DENY. |
| E | Yes | Unknown if session revoked? | Yes | Do not grant sensitive access without mandatory proof. |

## 6. RBAC: Roles as Part of Context

In **Role-Based Access Control (RBAC)**, roles typically bundle a set of permissions:

```text
role project-reader:
  projects.read

role project-maintainer:
  projects.read
  projects.update

role project-admin:
  projects.read
  projects.update
  projects.manage-members
```

Simple check pattern:

```text
ALLOW when:
    subject.roles contains a role granted the action permission
    AND account is eligible for use
    AND resource is within permitted scope
```

"Account is eligible" and "within permitted scope" can be modeled across layers. Checking only `project-admin` without checking tenant or project allows a role granted for project A to be used on project B.

### 6.1. What Does Role Scope Mean?

An assignment should specify:

```yaml
subjectId: person-1045
role: project-admin
resourceScope: project-P101
tenantId: tenant-a
approvedBy: person-0090
validFrom: "2026-11-01T09:00:00+07:00"
validUntil: "2026-12-01T17:00:00+07:00"
```

The above is **illustrative IAM data**. Permissions valid within one scope do not automatically extend to other resources. Policies and enforcers must also handle scope expiration or account revocation prior to `validUntil`.

### 6.2. Effective Roles Can Come from Multiple Sources

- Roles assigned directly inside the application.
- IdP/directory groups, including nested groups.
- Org-scoped or project-scoped roles.
- Eligible/active roles via PAM/PIM.
- Time-bound delegated rights.
- Separate cloud IAM or database policies.

When a subject goes through Mover, removing a directory group **does not prove** all effective roles are gone. Context must compute or reference **effective entitlements**, paired with target readback/reconciliation.

## 7. ABAC: Context as the Foundation of Policy

**Attribute-Based Access Control (ABAC)** evaluates attributes of subject, resource, action, and environment. Context turns a static permission into a conditional decision rather than a blanket role grant.

Policy example:

```text
ALLOW document.read if:
  subject.lifecycleState == ACTIVE
  AND subject.tenantId == resource.tenantId
  AND subject.department == resource.department
  AND resource.classification does not exceed granted clearance
  AND request falls within active policy scope
```

This is **pseudocode**, not syntax for a specific ABAC tool. Implementations must define the clearance/classification ordering and how missing data is interpreted.

### 7.1. Sample ABAC Matrix

| Subject | Resource | Context | Expected Decision |
|---|---|---|---|
| Finance employee, ACTIVE | Finance report in same tenant | Valid session | ALLOW if sufficient permissions. |
| Finance employee, ACTIVE | HR report in same tenant | Different department, no exception | DENY. |
| Finance employee, TERMINATED | Finance report | Still holds old session | DENY per Leaver policy. |
| Unexpired contractor | Sponsor-approved report | Matching project and tenant | ALLOW within valid scope. |
| Expired contractor | Same report | Contract expiry reached | DENY. |
| High-role administrator | Data in another tenant | No cross-tenant permission | DENY. |

**High roles do not override tenant boundaries or lifecycle conditions.** Exceptions, if permitted, require explicit policies and authority rather than skipping checks.

### 7.2. ABAC and Attribute Freshness

An employee transfers departments at 09:00, and the IdP updates `department=FINANCE`. Yet an application session from 08:50 still stores `department=SUPPORT`.

If the resource relies only on session-cached attributes, the user can keep seeing Support data. Therefore:

- Identify which attributes are **security-sensitive**.
- Set maximum lifetime/TTL or event-driven invalidation when attributes change.
- Re-evaluate permissions after Mover/Leaver events.
- Read status from the authority or sufficiently fresh cache versions for sensitive actions.
- Test both ALLOW and DENY scenarios using actual permissions.

## 8. Relationships and Relationship-Based Authorization

Not every permission depends on department/role. Some policies are **relationship-based**, often called ReBAC when an architecture expresses permissions as links between subjects and resources.

Example:

```text
User -> member of -> Project
Project -> owns -> Document

Can read Document if:
  User is a valid member of Project
  AND Document belongs to Project
  AND User holds permission documents.read
```

Relationships also need **provenance, scope, and lifecycles**:

- Who is allowed to add users to a project?
- When does membership end?
- What happens to old access if a project changes owner or tenant?
- Does sharing a document via link create a new grant?
- Are there nested groups or delegated relationships?

### 8.1. SoD as a Business Relationship Context

In payment approvals:

```text
DENY invoice.approve when:
  subject.id == invoice.createdBy
```

This is the rule **never self-approve a record you created**. If the system checks only the `approver` role, it can miss an essential Separation of Duties (SoD) conflict.

Policies must know which account actually created the record and handle cases where that field is untrusted or tampered with. For sensitive transactions, record evidence of both requester and approver, not just a Boolean decision.

## 9. Environmental Context: Time, Network, Device, and Risk

### 9.1. Validity Windows

A temporary permission may be valid only when:

```text
validFrom <= requestTime < validUntil
```

Keep in mind:

- Use a trusted server clock, never client clocks for decisions.
- Normalize timezones and absolute timestamp comparisons.
- Define clear boundaries to avoid off-by-one-minute gaps.
- Handle permissions revoked **before the expiration date**.
- For JIT, ensure active sessions/rights never outlive the policy window.

### 9.2. Network and IP

An example rule: allow admin operations only from approved networks. However:

- IPs may belong to gateways/NAT/VPNs rather than uniquely identifying a user.
- `X-Forwarded-For` is trustworthy only if set/sanitized by a **trusted reverse proxy/gateway**, stripping client-forged headers.
- An "inside office IP" policy does not replace MFA and account authentication.
- Network location is a **context signal**, not absolute identity proof.

### 9.3. Device Posture

An application may require knowing whether a device is managed, encrypted, or meets security baselines. This fact must come from an **approved device-management/attestation service**, never trusting a Boolean flag sent by JavaScript or the user.

For sensitive decisions, specify posture-evaluation freshness windows and behavior when the posture service is unavailable.

### 9.4. Risk-Based Access

A risk engine can evaluate sessions/actions from verified signals such as new devices, anomalous logins, or recent security changes.

Examples:

- Low risk + routine read → evaluate under baseline policy.
- High risk + data export → require step-up or deny per policy.
- Risk evaluation unavailable → handle per documented rules; never default to `risk=LOW`.

**A risk score is not a single source of truth.** Policies must account for false positives, freshness, and missing data, avoiding accusing users of "fraud" solely from one anomalous signal.

## 10. Session Context and Integration with IdP/SSO

The **Identity Provider (IdP)** authenticates the user; the **SAML Service Provider** or **OIDC Relying Party** verifies the login result and creates an app session. Context can ingest claims from the IdP, provided they are validated per protocol.

### 10.1. What Data Comes from SAML/OIDC?

| Data | SAML | OIDC | Control |
|---|---|---|---|
| Subject | Agreed NameID/subject identifier. | `sub` paired with `iss`. | Link to right account and tenant. |
| Issuer | IdP Issuer. | `iss`. | Match trust configuration. |
| Target app | Audience/Recipient. | `aud` for RP; API access tokens have separate audience. | Reject tokens meant for other apps. |
| Validity | Conditions, timestamps, and request correlation. | exp/nbf where present, state/nonce per flow. | Reject expired/replayed messages. |
| Attributes | AttributeStatement if issued. | Claims issued per scope/profile. | Use only claims from authorized sources. |
| Auth assurance | AuthnContext per configuration. | `acr`, `amr`, `auth_time` if present. | Interpret semantics and freshness accurately. |

**Never accept unverified email, group, or department HTTP headers in place of IdP claims.** Nor use an OIDC ID Token to call APIs like a valid access token.

### 10.2. Session Creation and Permission Re-Evaluation

Suppose the SP stores `roles=["support-reader"]` in a session cookie/server session at 08:00. The employee goes through Mover at 09:00:

- **IdP/Directory** may have updated groups.
- **SP session** may still retain cached old attributes.
- **Resource Server** may continue trusting cached roles until session expiry.
- **SCIM** may have removed the app role while a secondary API still holds a long-lived token.

Policies must therefore specify **when context is re-evaluated**: on every sensitive request, on session refresh, upon revocation events, or per appropriate TTL.

### 10.3. Do Not Confuse SSO Logout with Revoking All Permissions

IdP sessions, SP sessions, and API access tokens have distinct lifecycles. Logging out at the IdP or locking new logins does not necessarily:

- Expire already-open SP sessions immediately.
- Make resource servers reject self-contained access tokens instantly.
- Invalidate API keys, SSH keys, or local passwords.
- Remove direct roles inside targets.

**Authorization context at the resource** must evaluate current status and actual revocation mechanisms when policy demands timely cut-off.

## 11. SCIM, Directory, and Attribute Sources in Context

**System for Cross-domain Identity Management (SCIM)** manages objects such as Users and Groups across integrated systems. A **Directory** stores groups, accounts, and attributes; both commonly serve as **data feeds** for context rather than making authorization decisions for every app on their own.

### 11.1. Three Commonly Confused State Layers

```text
HRIS:
  employmentStatus = TERMINATED

IdP / Directory:
  userAccount = DISABLED

SaaS Application:
  role = admin
  session = ACTIVE
```

This is an **inconsistent state** that occurs when systems update asynchronously. A policy checking only Directory User disabled while the SaaS API ignores that state can still permit wrong actions.

### 11.2. SCIM Updates and Authorization Readback

Example:

1. IAM receives Mover.
2. IAM updates desired entitlements for the new role.
3. Connector/SCIM updates Group or `department` attribute.
4. Target responds with success.
5. Application **reads back** groups, direct roles, and effective permissions.
6. Authorization tests or policy evaluation verify old operations return DENY when required.

**SCIM does not automatically reset all sessions.** Reporting should separate `provisioningApplied` from `effectiveAccessVerified`.

### 11.3. Attribute Source-of-Truth

Maintain a governance table:

| Attribute | Authority | Consumer | Update Rule |
|---|---|---|---|
| Employment state | HRIS/contractor registry. | IAM, IdP, API policy. | Versioned events with effective time. |
| Department | HRIS or approved HR system. | IdP, ABAC policy. | Updated on Mover. |
| App role | IAM/IGA or policy-backed app owner. | PDP/PEP. | Per approval and lifecycle. |
| Resource owner | Resource system. | Resource authorization. | Per ownership-change transaction. |
| Device posture | Trusted device/endpoint management. | Risk/conditional access. | Has TTL and verified source. |
| Service ownership | Service catalog/workload platform. | Machine identity policy. | Per workload lifecycle. |

If a user edits an ungoverned profile field themselves, **that field must never unlock sensitive permissions**.

## 12. Context Across the Joiner–Mover–Leaver Lifecycle

### 12.1. Joiner — Preparing Context Before Granting Access

A new hire must not receive access merely because an HRIS record exists.

Workflow may include:

1. Authoritative source confirms identity and start timestamp.
2. IAM/IGA creates account and appropriate lifecycle state.
3. IdP enrolls authenticators and login controls.
4. SCIM/connectors provision minimal accounts or roles to right apps.
5. PDP receives **ACTIVE and scoped** context from current sources.
6. PEP checks both account and policy before permitting operations.
7. Audits record who granted roles, policy version, and evidence sources.

**Prior to the permitted start time**, a valid IdP assertion is insufficient for an SP to grant app permissions if policy requires active status.

### 12.2. Mover — New Rights, Old Rights, and Old Context

When changing departments/roles:

- **Subject context** changes: department, manager, eligible roles.
- **Relationship context** changes: project memberships, approval limits.
- **Resource context** may remain unchanged while subject relationships shift.
- **Session context** may hold stale claims/roles.
- **Desired state** changes: old rights must be revoked; new rights need approval.
- **Actual state** must be read back at targets.

The biggest challenge is not **granting new permissions**, but **revoking old ones** across every grant path.

### 12.3. Leaver — Preventing Old Context from Prolonging Access

When Leaver takes effect:

1. IAM resolves linked identities/accounts and cut-off timestamp.
2. Block new authentications or issuance of new credentials/tokens where capable.
3. Revoke entitlements, admin/PAM roles, and related target accounts.
4. Refresh or invalidate old SP/API contexts/sessions per policy.
5. Handle related tokens, API keys, SSH keys, or personal credentials.
6. Verify effective access at apps/resources, not just IdP status.
7. Track unverified exceptions and preserve audit evidence.

**An access token containing `employmentStatus=ACTIVE` issued prior to Leaver is historical data, not an immutable authority granting access forever.**

### 12.4. Lifecycle Change Matrix

| JML Event | Context Before | Desired Context After | Mandatory Verification |
|---|---|---|---|
| Effective Joiner | Account not yet eligible. | ACTIVE, approved baseline roles. | Only scoped actions receive ALLOW. |
| Mover Support → Finance | Department Support, Support role. | Department Finance, old roles removed and valid new ones added. | Support actions return DENY; Finance actions ALLOW if eligible. |
| Leaver | ACTIVE, active session. | No personal permissions outside policy. | New logins blocked and resources deny old access. |
| Contractor expired | Active sponsor and grant. | Access ends per contract. | Not prolonged by stale groups/tokens. |
| Rehire | Inactive old identity. | Authoritative enrollment, recomputed rights. | Never auto-restore historical entitlements. |
| Workload decommission | Active service principal. | No unnecessary principal/permissions remain. | Old credentials blocked, ownership verified. |

## 13. Real-World Scenario: Mover with Sensitive Data Read Access

Suppose employee Mai belongs to Support with `customer.case.read`. On 2026-12-01, Mai transfers to Finance and is granted `invoice.report.read`. Both apps share SSO.

### 13.1. State Before Mover

```yaml
subjectId: person-mai
lifecycleState: ACTIVE
department: SUPPORT
roles:
  - support-reader
ssoSession:
  issuedAt: "2026-12-01T08:30:00+07:00"
  departmentClaim: SUPPORT
resource:
  tenantId: tenant-a
  application: customer-support
```

### 13.2. Mover Event and Desired State

```json
{
  "eventId": "mover-2026-033",
  "subjectId": "person-mai",
  "effectiveAt": "2026-12-01T09:00:00+07:00",
  "sourceVersion": 83,
  "newDepartment": "FINANCE",
  "desiredRoles": ["finance-report-reader"],
  "removeRoles": ["support-reader"]
}
```

Data is illustrative, not a mandatory schema.

### 13.3. What Can Go Wrong?

| Component | Changed? | Risk If Missed |
|---|---|---|
| HRIS | Department becomes FINANCE. | Only the business source, not yet app enforcement. |
| IdP group | Removed Support and granted Finance. | Direct SaaS roles may linger. |
| SCIM | Sent Group update. | Target may lag or fail to apply. |
| SP session | Still holds 08:30 Support claim. | ABAC might still permit reading old cases. |
| Customer Support API | Still allows `customer.case.read`. | **Residual access** after Mover. |
| Finance API | Allows `invoice.report.read`. | Successful grant does not prove old rights were removed. |

### 13.4. Verification Design

1. Determine policy effective time and target permissions.
2. Read back HRIS/IdP/SCIM/applications.
3. Probe safely with the old session: Support action **must return DENY** past the revocation limit.
4. Probe with a proper session: Finance action returns **ALLOW** once role is approved.
5. Check direct grants, nested groups, and remaining tokens.
6. Log decision ID, context version, target, and observation time.
7. If a target cannot deny promptly, open an exception with an owner and compensating controls.

**Core solution:** context must reflect **current permissions at execution time**, or provide invalidation for stale contexts when policy requires.

## 14. Stale Context, Caching, and Data Freshness

Context is rarely read directly from authoritative sources on **every request**. To lower latency, systems use token claims, local caches, distributed caches, or session data.

### 14.1. Types of Latency

- **Source update latency:** time from JML event until the authority updates.
- **Provisioning latency:** time for IAM/SCIM to push changes to targets.
- **Cache propagation latency:** time for fresh data to reach PDP/PEP or sessions.
- **Session/token lifetime:** how long stale facts remain accepted.
- **Authorization verification latency:** time for readbacks to prove the new state.

A decision may rely on data that was **true at token issuance** yet **false at API invocation**. Distinguish these two timestamps.

### 14.2. Sensitivity-Based TTL Rules

Not all attributes need the same TTL:

| Data Type | Stale Risk | Design Guidance |
|---|---|---|
| Display name | Usually low. | Longer cache acceptable for UI display. |
| Department governing sensitive data | High after Mover. | Short TTL / event-driven invalidation and source checks. |
| Leaver status | Very high when immediate block needed. | Event-driven revocation, policies checking current state. |
| Production-admin / JIT roles | Very high. | Narrow TTL, live validity and revocation checks at resource. |
| Tenant/resource ownership | High during ownership changes. | Read in same transaction or use trusted versioned data. |
| Device posture | Action-dependent. | Evidence TTL aligned with required assurance. |

These are **guiding principles**, not universal standard TTLs. Acceptable windows depend on organizational risk and technical capabilities.

### 14.3. Cache Keys Must Include Full Scope

A dangerous authorization cache:

```text
cacheKey = subjectId + action
```

It omits **tenant, resource, scope, and mutable attributes**. An ALLOW for project A could be reused wrongly on project B.

A strategy to consider:

```text
cacheKey = hash(
  subjectId, tenantId, action, resourceId,
  policyVersion, entitlementVersion, relevantContextVersion
)
```

Not every field must sit in the key if the app has another proven invalidation mechanism. However, **never cache a decision beyond the scope of the facts evaluated**.

### 14.4. Issued Tokens Do Not Update Themselves

SAML assertions, OIDC ID Tokens, and OAuth access tokens snapshot claims at issuance time. When HRIS/IdP states change, already-issued tokens do not mutate.

If a resource server validates only signature and expiry, it continues accepting stale tokens until expiry. Architecture-dependent remedies include:

- Short-lived tokens with risk-appropriate lifetimes.
- Introspection or session-status lookups where suitable.
- Denylists/revocation markers or account security versions.
- Authorization decisions reading current status at the resource.
- Blocking permissions/roles directly at the target.
- Alerts/exceptions when immediate token blocking is impossible.

**Never claim "all permissions revoked immediately" merely because the IdP locked the account** if APIs still accept tokens and have independent permission paths.

## 15. TOCTOU: Context Changing Between Check and Execution

**Time-of-check to time-of-use (TOCTOU)** is the mismatch between checking conditions and acting on the result.

Example:

1. 10:00: API reads `invoice.state=PENDING`.
2. 10:00: policy allows the approver to approve the invoice.
3. Simultaneously, another process changes the invoice's owner/tenant or status.
4. API executes approve based on the stale check.

When resource attributes govern security/SoD, checking only at request entry without protecting commit time can fail.

### 15.1. Common Mitigations

- Read resources and verify conditions **within the same transaction** when feasible.
- Use optimistic locking/version checks or conditional updates.
- Recheck ownership/state right before critical writes.
- Bind decisions to **resource version**, action, and scope.
- Minimize the window between PDP decision and action.
- Never share decisions across requests with different contexts.

Conceptual SQL example:

```sql
UPDATE invoices
SET state = 'APPROVED'
WHERE id = :invoiceId
  AND tenant_id = :trustedTenantId
  AND state = 'PENDING_APPROVAL'
  AND version = :expectedVersion;
```

This illustrates **concurrency control**, not advice to move all IAM policy into SQL. The application must still evaluate authorization and ensure transactions check updated row counts, SoD rules, and audits.

## 16. Context in Multi-Tenant Authorization

A multi-tenant SaaS must verify tenant in both **principal** and **resource**. An `admin` role in tenant A does not automatically confer rights in tenant B.

### 16.1. Minimum Rule

```text
ALLOW only if:
  subject.tenantId == resource.tenantId
  AND requestedAction is in subject permissions
  AND account/lifecycle/session satisfy policy
```

If cross-tenant admin rights exist, they need a **separate, scoped, explicitly approved policy** rather than dropping tenant checks globally.

### 16.2. Common Mistakes

- Reading `tenantId` from a query parameter and trusting it without verification.
- Linking two different IdPs solely by matching email.
- Caching ALLOW without tenant/resource in the key.
- Querying the database solely by resource ID without a tenant filter.
- Trusting a validly signed issuer token without checking audience/client.
- Letting a tenant-A session switch to tenant B without re-evaluating authorization.
- Declaring global app roles when business logic only has per-project roles.

For B2B Federation, account linking keys should consider **issuer + stable subject identifier + tenant**. Token signatures do not replace tenant-scoped authorization.

## 17. Context for Administrative Rights, JIT, and SoD

**Administrators** often hold powers to grant rights, change policies, or alter infrastructure. Missing or stale context here poses major risks.

### 17.1. What Does Privileged Context Need?

| Attribute | Meaning |
|---|---|
| Admin principal ID | Admin account linked to a verified identity. |
| Privileged role + scope | Exact project/tenant/resource privileges. |
| Eligible vs. active | Whether eligible to elevate or currently active. |
| JIT validUntil | Actual elevation expiration time. |
| Approval reference | Valid decision and approver. |
| Session assurance | Suitable MFA/step-up and authentication freshness. |
| Device/network conditions | Extra access constraints per risk policy. |
| Incident/break-glass mode | Emergency cases with dedicated process and audit. |
| Lifecycle state | Whether the person still holds duties and admin eligibility. |

**An eligible role does not mean active permissions**, yet remains an elevation path. On Mover/Leaver, revoke both **eligible and active** assignments per policy, then check issued sessions.

### 17.2. JIT Deployment Example

```text
ALLOW production.deploy if:
  account ACTIVE
  AND role platform-operator still valid
  AND privilegedActivation.active == true
  AND privilegedActivation.scope includes production-project-P
  AND requestTime < privilegedActivation.expiresAt
  AND session satisfies step-up
  AND changeTicket is approved and valid
```

Policy checks go beyond group `platform-operator`. If JIT expired or the ticket excludes that project, the PEP must deny.

### 17.3. Break-Glass Is a Governed Exception

Emergency accounts may need to bypass standard paths for recovery, yet:

- Must have a **valid activation workflow**.
- Restrict who can use them, credentials, purpose, and duration.
- Log and monitor at heightened sensitivity.
- Review after every use.
- Never let an account or credential known by a Leaver remain as residual access.

Never accept a client-supplied `isEmergency=true` flag to bypass all policies.

## 18. Context for Service Accounts and Machine Identities

Not every subject is a browser user. **Service accounts, workload identities, bots, and CI/CD principals** have distinct context:

- Service/workload ID and issuer/authentication source.
- Runtime environment, namespace, cluster, project.
- Owner team and consuming application.
- Purpose and resource scope.
- Credential type, audience, token TTL, trust relationship.
- Workload lifecycle state.
- Approved API/service-to-service permissions.

### 18.1. Illustrative Model

```json
{
  "subject": {
    "id": "svc-invoice-sync",
    "type": "WORKLOAD",
    "ownerTeam": "finance-platform",
    "workload": "invoice-sync",
    "environment": "production",
    "lifecycleState": "ACTIVE"
  },
  "action": "invoice.import",
  "resource": {
    "service": "finance-api",
    "tenantId": "tenant-a"
  },
  "credential": {
    "issuer": "trusted-workload-issuer",
    "audience": "finance-api",
    "shortLived": true
  }
}
```

The data above is conceptual. Having `shortLived=true` is **insufficient** to validate a token; the resource server must check issuer, audience, signature/verification, expiry, and permissions.

### 18.2. Avoid Confusing Human Lifecycles with Service Lifecycles

An engineer creates a service account and later leaves. When that happens:

1. Revoke the engineer's **personal** access to the workload, secrets manager, and cloud.
2. Confirm the workload remains valid and assign a new owner team.
3. Evaluate secrets that person could read/copy; rotate when appropriate.
4. Never automatically delete a service account still serving production systems.
5. When the workload retires, revoke its service-principal permissions/credentials and deprovision separately.
6. Reconciliation verifies owner, purpose, credentials, and effective permissions.

Do not tie an employee's `employmentStatus` as the sole flag determining whether a machine identity stays active.

### 18.3. Delegation and On-Behalf-Of

In some flows, a service calls an API **on behalf of a user**. Context must distinguish:

- **Acting principal:** workload/client making the request.
- **End-user subject:** user being represented.
- **Delegated scope:** actions allowed by grant.
- **Target resource:** API and tenant.
- **Session/token provenance:** issuer, audience, expiry, and delegation mechanism.

Do not let a workload escalate a read-only user access token into admin permissions simply because the workload itself has high roles. Maintain clear policy boundaries between **application rights** and **delegated user rights**.

## 19. Implementing Context Checks in Java Applications

In Java applications, **authorization enforcement** can sit in controllers/services or a dedicated layer. The examples below are illustrative structures independent of specific Spring Security, OPA, or Zanzibar libraries.

### 19.1. Data Model

```java
record AuthorizationRequest(
    String subjectId,
    String tenantId,
    String action,
    String resourceId,
    String sessionId
) {}

enum Decision {
    ALLOW,
    DENY,
    INDETERMINATE
}

interface AuthorizationService {
    Decision evaluate(AuthorizationRequest request);
}
```

String IDs here are minimal examples for readability. Production code should use **strong types, validation, explicit error semantics, tenant boundaries, and a real policy engine**.

### 19.2. PEP Must Not Pull Sensitive Context from Request Bodies

Pseudocode example:

```text
handleApproveInvoice(httpRequest, invoiceId):
    principal = authenticateAndVerify(httpRequest)

    resource = invoiceRepository.getById(invoiceId)
    if resource is missing:
        return safeNotFoundResponse()

    subject = identityService.getCurrentSubject(principal.subjectId)
    session = sessionService.getVerifiedContext(principal.sessionId)

    context = authorizationContextBuilder.build(
        subject = subject,
        action = "invoice.approve",
        resource = resource,
        session = session,
        now = trustedClock.now()
    )

    decision = policyEngine.evaluate(context)

    if decision requires stepUp:
        return requestReauthentication()

    if decision != ALLOW:
        auditDeniedDecisionWithoutSecrets(context, decision)
        return forbiddenResponse()

    inTransaction:
        assertResourceVersionAndPolicyPreconditions(resource)
        invoiceRepository.approve(invoiceId, principal.subjectId)

    auditSuccessfulDecisionAndWrite()
    return successResponse()
```

This is **pseudocode**, not ready for direct production use. Real systems must handle errors, log minimization, race conditions, non-disclosing status codes, and authorization/transaction consistency.

### 19.3. Anti-Pattern to Avoid

```java
// Bad example: trusting client-supplied role and tenant.
boolean canApprove(String roleFromHttpHeader, String tenantFromQuery) {
    return "admin".equals(roleFromHttpHeader);
}
```

Problems:

- Client can forge `roleFromHttpHeader`.
- Ignores resource tenant.
- Ignores JML, session, expiry, SoD.
- Lacks audit/policy version.
- Ignores invoice owner/amount.

Using an endpoint annotation can be part of a PEP, yet **resource-level permission decisions** still require trustworthy business context.

## 20. Reconciliation and Authorization Evidence

An ALLOW decision at 09:00 may be valid then, yet when the user goes through Mover at 09:30, the organization needs to catch leftover active paths.

**Reconciliation** compares:

- **Desired access:** target permissions per HRIS, policies, and approvals.
- **Actual access:** roles, groups, direct grants, sessions/credentials, and effective target rights.
- **Decision behavior:** whether resource servers ALLOW/DENY as policy expects.

### 20.1. Minimum Evidence for a Decision

An audit record can include:

```json
{
  "decisionId": "authz-dec-7021",
  "subjectId": "person-1045",
  "action": "invoice.approve",
  "resourceRef": "invoice-0071",
  "tenantId": "tenant-a",
  "policyId": "finance-invoice-approval",
  "policyVersion": "v7",
  "contextVersion": "jml-source-version-83",
  "evaluatedAt": "2026-11-23T09:48:00+07:00",
  "outcome": "DENY",
  "reasonCode": "MFA_TOO_OLD",
  "sourceStatus": "VERIFIED"
}
```

Fields are **illustrative**; never log raw tokens, session cookies, passwords, secrets, sensitive document numbers, or full employee profiles unnecessarily. For sensitive info, log reference IDs and restrict log access.

### 20.2. Context-Related Operational Metrics

| Metric | Meaning |
|---|---|
| **Authorization denial by policy reason** | Distinguishes missing permission, wrong tenant, insufficient session, stale context. |
| **Policy evaluation latency** | Decision time, including PIP attribute retrieval. |
| **Context freshness violations** | Decisions using data older than policy limits. |
| **Missing attribute / indeterminate rate** | Share of requests missing mandatory facts. |
| **Post-Mover residual access** | Old permissions still accepted past removal deadline. |
| **Post-Leaver access-block latency** | Time from Leaver effective time until resources deny old paths. |
| **Privileged activation outside scope** | JIT/PAM requests targeting wrong resources or durations. |
| **Tenant isolation violations** | Cross-tenant requests wrongly permitted. |
| **Decision-cache invalidation lag** | Delay from permission change until caches stop allowing stale access. |
| **Unknown authorization coverage** | Systems/access paths lacking verification evidence. |

A spike in DENY rate may reflect a policy change, shifting user behavior, or anomalous activity. **Do not jump straight to "under attack"** from the metric alone; inspect context and corroborating evidence.

## 21. Testing Authorization Context

To test thoroughly, vary **every context variable** and verify expected policy outputs rather than testing only one admin and one non-admin user.

### 21.1. Test Matrix

| ID | Context Variant | Expected Outcome |
|---|---|---|
| `CTX-01` | Active subject, valid role, matching tenant/resource, valid session. | ALLOW if full policy passes. |
| `CTX-02` | Terminated subject with unexpired old token. | DENY per Leaver policy. |
| `CTX-03` | Mover subject, old role still cached. | Old permission receives DENY past required cutoff. |
| `CTX-04` | Finance subject accesses out-of-scope HR resource. | DENY. |
| `CTX-05` | Client alters `tenantId` in URL/header. | Does not unlock cross-tenant access. |
| `CTX-06` | Department attribute lacks provenance or is stale. | Do not ALLOW sensitive resource. |
| `CTX-07` | Holds approver role yet created the invoice. | DENY per SoD. |
| `CTX-08` | Holds role yet lacks step-up for sensitive action. | STEP_UP/DENY per policy. |
| `CTX-09` | JIT eligible but not yet active. | No active privilege. |
| `CTX-10` | JIT active yet expired. | DENY. |
| `CTX-11` | Service principal valid for workload, wrong API audience. | DENY. |
| `CTX-12` | Risk/PIP unavailable, missing mandatory fact. | Do not grant sensitive access; log INDETERMINATE. |
| `CTX-13` | Resource changes tenant/owner after check. | Transaction/version check rejects invalid mutation. |
| `CTX-14` | Cached ALLOW for resource A tried against B. | Never reuse decision outside scope. |
| `CTX-15` | SCIM updates group while old direct grant stays. | Detect mismatch; access blocked per policy. |
| `CTX-16` | Rehired user, delayed old-event token arrives. | Do not restore grants from prior lifecycle. |
| `CTX-17` | Directory query returns partial data due to ACLs. | UNKNOWN/INDETERMINATE; never conclude access is clean. |
| `CTX-18` | API session issued before Leaver continues calling. | Blocked per approved mechanism/time bound. |

### 21.2. Avoiding False Conclusions in Tests

A test checking only that `roles` in JSON contains the group is not an effective-access test. For high-risk actions:

1. Prepare authorized test fixtures and principals.
2. Ensure context sources, policy version, and timestamps are deterministic.
3. Send real sandbox requests through the exact PEP/Resource Server path.
4. Verify **ALLOW or DENY matches expectation**.
5. Read back role/resource/session states if needed.
6. Log secret-redacted outcomes.
7. Clean up test accounts, roles, sessions, and service credentials.

**A negative test PASSES when the invalid request is rejected**, not when the API returns 200.

## 22. Common Design Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Treating successful login as sufficient access. | Users read/edit out-of-scope resources. | Enforce authorization at API/resource. |
| Trusting client-sent `department`, `tenantId`, or `role`. | Attribute spoofing / cross-tenant access. | Fetch attributes from verified sources. |
| Checking role while ignoring resource owner/scope. | Tenant-A role misused in tenant B. | Full context and resource-level policies. |
| Checking permissions only in frontend. | APIs can be called directly. | Backend/resource PEP. |
| Using email as the sole identity key. | Mislinking on email change/reuse. | Issuer + stable subject ID + tenant. |
| Caching ALLOW solely by subject and action. | Reusing decisions across other resources. | Key/invalidation by scope and policy version. |
| Treating old tokens as current state. | Residual access after Mover/Leaver. | Freshness, revocation, and readbacks. |
| Conflating missing data with false. | Fail-open or hard-to-debug denials. | Explicit INDETERMINATE/UNKNOWN handling. |
| Ignoring direct roles outside IdP. | Group removed while access persists. | Inventory effective entitlements at targets. |
| Relying on IP alone for trust. | Bypass via proxy/spoofed headers/NAT. | Trusted network sources, multi-signal checks. |
| Assuming MFA claims cover all actions. | Missing step-up when required. | Assurance policy and auth freshness. |
| Ignoring SoD and business relationships. | Self-approval or conflicting duties. | Relationship context and auditing. |
| Skipping resource state checks before commit. | TOCTOU, writing to changed resource. | Transactions/versions/conditional writes. |
| Treating SCIM success as API access blocked. | Old sessions/credentials keep working. | Effective-access readback. |
| Treating service identities like HRIS staff. | Wrongly deleting workloads or missing owners. | Separate lifecycle and policy for machine identities. |
| Logging full tokens, profiles, secrets in decision logs. | Sensitive data exposure. | Minimal audits, reference IDs, and access control. |
| Using client emergency flags to bypass policy. | Break-glass abuse. | Trusted approval/monitoring mechanisms. |
| Omitting policy version and timestamp. | Cannot explain historical outcomes. | Versioned policies, context provenance, and audits. |

## 23. Case Exercises

### Case A — Valid Role, Wrong Tenant

An administrator holds `project-admin` in tenant A. When calling an API to update a project in tenant B, the backend checks only the role and permits the operation.

**Question:** What context is missing, and where must the PEP check?

**Hint:** check issuer/account mapping, principal tenant, and true server-read resource tenant; evaluate roles within scope rather than defaulting to global roles.

### Case B — Mover with Session Holding Old Group

Mai transfers from Support to Finance. The Directory removed the Support group; the SaaS session still holds pre-Mover Support claims and the API still ALLOWs `customer.case.read`.

**Question:** How do you ensure context reflects the new permissions?

**Hint:** implement invalidation, TTLs, event-driven re-evaluation, target role removal, and test that the actual action returns DENY rather than checking only the Directory.

### Case C — Client-Sent Header

An API reads `X-Department: FINANCE` to grant access to Finance reports. The header is read straight from public HTTP requests.

**Question:** Why is this not trustworthy context?

**Hint:** clients can alter headers; department must come from verified IAM/session claims or an authoritative source and be checked against the resource.

### Case D — Missing Fact from Policy Engine

The resource-management service fails to return owner info due to a network error. The PDP cannot tell whether the user belongs to the project, yet policy defaults to allowing when owner is unreadable.

**Question:** What mechanism is wrong?

**Hint:** fail-open on missing mandatory facts; mark INDETERMINATE, withhold sensitive permissions, and implement retries, alerts, and proper error handling.

### Case E — Service Account Without HRIS Identity

A production workload uses a service principal to read invoice info. The ABAC checker requires every subject to have `employmentStatus=ACTIVE`; the service principal lacks that attribute and fails.

**Question:** Should we assign a fake `employmentStatus=ACTIVE` to the bot?

**Hint:** no. Classify subject types and use workload-appropriate context: owner, deployment state, purpose, issuer/audience, trust, resource scope, and credential lifecycle.

### Case F — Expired JIT Privilege Still Works at API

An engineer activates `production-admin` for 30 minutes. After 30 minutes, the privileged-management system marks it expired, yet the API keeps accepting the old session.

**Question:** Which context and decision layers must be checked?

**Hint:** active privilege, grant expiry, session/token TTL, resource authorization, and revocation; verify at the target that the action returns DENY.

### Case G — Resource Changes After PDP ALLOW

A user is allowed to approve an invoice while it belongs to Finance. Right before the write, the invoice is transferred to another department, yet the API proceeds with approval.

**Question:** Where is the TOCTOU flaw? How do you fix it?

**Hint:** verify resource version/tenant/owner inside the same transaction or conditional update, re-evaluating security-affecting conditions before commit.

## 24. Authorization Context Design Checklist

1. Are **authentication, authorization, provisioning, and auditing** clearly separated?
2. Does the PEP enforce at the **API/resource** rather than only the frontend?
3. Does context establish **subject, action, resource, environment, session, and relationships**?
4. Is **Subject ID** stable, bound to issuer/tenant, and not based solely on email?
5. Do access-affecting attributes have **authoritative sources**, timestamps, and freshness policies?
6. Are client assertions of role, tenant, department, or emergency status prevented?
7. Are **resource ID/owner/tenant** read from trusted server-side sources?
8. Are roles scoped to **resource/tenant/project** rather than role names alone?
9. Does ABAC handle missing, untrusted, or stale attributes safely?
10. Are owner/project/approver relationships and **SoD** verified when required by business logic?
11. Are **ALLOW, DENY, INDETERMINATE/UNKNOWN** and safe defaults separated?
12. Are **MFA/step-up, approvals, and JIT** obligations checked by the PEP before executing actions?
13. Is IdP/SSO context verified for signature, issuer, audience, and account mapping per protocol?
14. Is the difference between **ID Token, API Access Token, and session** respected?
15. Are SCIM/Directory updates **read back** at targets rather than assuming "sent successfully" suffices?
16. Do **Joiners** receive access only upon effective timestamp and approval?
17. Do **Movers** remove old rights, direct grants, cached claims, and nested groups?
18. Do **Leavers** block old access paths per policy rather than only locking the IdP?
19. Do admin accounts verify **PAM eligible/active, JIT expiry, and step-up**?
20. Do machine/service identities have separate context, lifecycles, and valid owners/workloads?
21. Do decision caches include **tenant/resource/policy/context versions** or equivalent invalidation?
22. Is stale-context lifetime bounded according to **risk level**?
23. Is **TOCTOU** prevented between permission evaluation and sensitive commits?
24. Are both **ALLOW and DENY** tested across each context variable?
25. Do audits capture decision ID, policy version, source/freshness, and reason codes **without storing secrets**?
26. Does reconciliation catch **residual access and coverage gaps** with owners and readbacks?
27. Is PDP/PIP failure handling safe against failing open on sensitive actions?
28. When changing policies, are versioning, regression testing, rollback, and JML impact review in place?
29. Do emergency/break-glass exceptions have owners, scopes, limits, and monitoring?
30. Can you explain **why a request got ALLOW/DENY** using context the system actually verified?

## Conclusion

**Context in Authorization** is the set of sourced, timestamped facts used to decide **who may do what on which resource, under what conditions**. Context encompasses **subject, action, resource, environment, session, and business relationships**, gathered from trusted sources and evaluated via RBAC/ABAC or relationship models. The PEP must enforce outcomes at resource-protection boundaries without turning client-supplied data into privileges.

In the **Identity Lifecycle**, context's greatest value is accurately reflecting **Joiner–Mover–Leaver**: access starts only when eligible, recomputes when roles shift, and ends when relationships terminate. **IdP/SSO** authenticates identities and issues claims; **SCIM/Directory** aids account/attribute management; **PAM/JIT** governs privileges; and **readbacks, auditing, and reconciliation** prove actual state. When organizations govern **provenance, freshness, scope, revocation, and caching** of context well, systems authorize accurately and shrink **residual access**.

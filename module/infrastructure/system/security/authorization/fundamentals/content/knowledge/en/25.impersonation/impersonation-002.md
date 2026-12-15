# Support Impersonation: Supporting Users Without Losing Authorization Boundaries

Customer Lan in tenant `T1` reports that she cannot view document `DOC-42` in the SaaS application. Binh, a provider support engineer, needs to reproduce the UI and error under Lan's permissions. If Binh logs in with Lan's password, changes `session.userId` to Lan's ID, or uses a token with all of the customer's permissions, the system may no longer know **who is actually acting**. Binh also risks seeing data outside the support ticket or performing operations that Lan is permitted to do, but support staff **are not permitted to perform**.

**Support impersonation** is a mechanism that allows a **real support actor** to interact with the application from the **perspective or partial permission context of a represented user**, via a scoped and separately audited support session. It helps diagnose issues, but must preserve two identities: the **real actor** and the **represented subject**.

In this lesson, the mechanism is designed on the principle of **attenuated delegation**: a request is executed only if it falls within both **the permissions the represented user has on the resource** and **the actions/tenant/resources granted to the support session**, while also satisfying conditions on duration, ticket, authentication, approval, and policy. Having permission to use the impersonation tool is **not** a license to bypass tenant authorization.

The **Support impersonation** lesson belongs to the **Impersonation** chapter in the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. The content applies the **subject – action – resource – context** model, distinguishes authentication from authorization, and combines RBAC, ABAC, object/tenant-level permissions, server-side enforcement, policy management, auditing, and access vulnerability testing.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **impersonation**, **delegation**, **support access**, **account switching**, and normal **authentication sessions**.
2. Model **real actor**, **represented subject**, **tenant**, **resource**, **support grant**, **session**, and **action** as distinct entities.
3. Design impersonation with **ticket/justification, policy-based consent or approval, MFA, scope, expiration, operation restrictions, and revocation**.
4. Explain why **effective permission is the intersection of mandatory conditions**, not an arbitrary union of support permissions and customer permissions.
5. Implement server-side policies with TypeScript, SQL, and PEP; prevent **cross-tenant, privilege escalation, confused deputy, BOLA/IDOR, and mass assignment** vulnerabilities.
6. Design auditing that traces the real actor, restricts derived resources, and tests revocation and misuse scenarios.

## 2. What Impersonation Is and Is Not

In technical support, impersonation can be implemented at different levels:

| Mechanism | Purpose | Security Difference |
| --- | --- | --- |
| **View as user** | View UI/results according to user capabilities | Usually read-only; can simulate without creating an acting-as session |
| **Support impersonation** | Perform a set of operations under user context to resolve a ticket | Always preserves real support actor, ticket, scope, expiry, and audit |
| **Standard delegation** | Principal A grants specific permissions to B per policy | B uses a delegation grant, not necessarily opening UI under A's identity |
| **Account switching** | Same person logs into another account they own | Not representing someone else; each account is authenticated separately |
| **Actual login with user's password** | Access as if actor is the user | Unsuitable for safe support: loses traceability and increases credential exposure risk |
| **Break-glass** | Emergency response under special policy | Requires separate management, monitoring, and accountability; not default support impersonation |

A system may only need **read-only view-as** to reproduce UI bugs. If acting on the customer's behalf is unnecessary, **do not grant write permissions**. Acting-as capabilities should only be provided with clear business justification and corresponding controls.

### 2.1. Three Questions That Must Not Be Merged

```text
1. Authentication:
   Who actually logged in and controls the support session?
   -> actor = support_user/Binh

2. Representation:
   Whose permissions is Binh viewing/representing?
   -> representedSubject = tenant_user/Lan

3. Authorization:
   Is Binh allowed to perform action X on resource R of T1
   within this support session?
   -> check Lan's permissions, Binh's grant, and policy.
```

**Never** replace Binh's identity with Lan's in logs, or assume that because Lan has `document:delete`, Binh can also delete documents while impersonating.

### 2.2. Dual-Identity Model

```mermaid
flowchart LR
    A[Binh - real actor] --> S[Scoped support session with grant]
    S --> R[Lan - represented subject]
    R --> U[User permissions on DOC-42]
    S --> G[Support constraints: T1 + DOC-42 + read]
    U --> P[PDP]
    G --> P
    P --> E{Both permissions and context pass?}
    E -->|Yes| V[View-as reads filtered data]
    E -->|No| D[DENY and audit]
```

When viewing logs or data history, it must be explicit that **Binh acted through a support session representing Lan**. Do not record a support operation as a voluntary action by Lan.

## 3. Support Impersonation and Permission Boundaries

### 3.1. A User Having Permission Does Not Mean Support May Use It

Suppose Lan has the following permissions in `T1`:

```text
document:read    DOC-42
document:update  DOC-42
document:export  DOC-42
member:invite    T1
```

Binh is only granted support access to **read DOC-42**. While impersonating, Binh can only read that exact document (and possibly only non-sensitive fields), even though Lan has permission to update, export, and invite members.

One way to express this:

```text
EffectiveImpersonationPermission =
    TargetUserPermission(subject=Lan, action, resource, context)
    AND SupportActorPermission(actor=Binh, impersonate)
    AND ScopedSupportGrant(actor, representedUser=Lan, tenant, resource, action)
    AND SessionAndApprovalAndContextValid
    AND NOT MandatoryDeny
```

**This is a logical intersection of conditions**, not a role-based subtraction that the system can skip on error. An `ALLOW` from the target-user PDP is insufficient if the support grant does not match, and a valid support grant cannot give Lan a permission Lan does not hold.

### 3.2. User Role Differs from Support Role

| Entity | Role or Relationship | Meaning |
| --- | --- | --- |
| **Lan** | `editor` in `T1`, owner of `DOC-42` | Lan's actual permissions on resources |
| **Binh** | Platform `support_operator` | May request access via support tools |
| **Support grant** | `VIEW DOC-42 AS Lan`, expires in 15 minutes | Specific boundary of a support session |
| **Tenant** | `T1` | Data boundary, never inferred solely from URL |
| **Resource** | `DOC-42` | Specific object allowed to be viewed |

Support operators should not be silently added to every tenant membership. Instead, the product can use a **separate support authorization branch**. If the organization truly requires guest membership, it must be explicitly designed, expiry-checked, and never implicitly expand platform permissions.

### 3.3. Never Use `OR` to Expand Permissions

```ts
// WRONG: support role automatically bypasses all user/resource checks.
if (actor.isSupport || targetCanReadDocument) return "ALLOW";

// WRONG: sets subject to user Lan and discards Binh's identity.
req.user = representedUser;
await documents.update(req.params.id, req.body);

// Conceptually right: PEP requires actor, represented subject, and grant.
// authorizeImpersonation({ actor, represented, session, grant,
//                          action, resource, context })
```

Intersecting permissions also does not eliminate **mandatory denies**: if a document is `archived`, outside the tenant, classified `restricted`, or in an unsupported legal jurisdiction, access must not be allowed merely because both entities hold valid roles.

## 4. Lifecycle of a Support Impersonation Session

A controlled flow may include:

1. **Basis/ticket:** customer reports a bug, requests support, or a valid operational workflow; never enter a fake `ticketId` and treat it as approval.
2. **Verify actor:** Binh logs in with a dedicated support identity, active account, `support:impersonation-request` permission, and fresh MFA.
3. **Identify represented subject:** Lan is looked up from the IAM source of tenant `T1`, active account, not a client-asserted ID.
4. **Policy-based consent/approval:** depending on the product, customer consent, independent admin approval, contractual basis, or equivalent conditions may be required. **Do not assume consent is unnecessary.**
5. **Select minimal scope:** `T1`, `DOC-42`, `document:read`, 15-minute duration, reason, ticket, and possibly restricting access to non-sensitive fields.
6. **Create separate support session:** bind immutable real actor, represented user, grant ID, scope, createdAt/expiry, and active state; never issue Lan's normal login credentials.
7. **Enforce on every request:** PEP evaluates support role, Lan's current permissions, grant, tenant, resource, action, and ABAC conditions.
8. **End/revoke:** when the ticket closes, actor/target/grant is revoked, expired, or the customer stops the session; update sessions/tokens/caches/workers per contract.
9. **Audit and post-review:** record reason, approver, timestamps, accessed resources, and actual decisions. Authorized personnel can inspect support history.

```mermaid
flowchart TD
    T[Valid ticket] --> A[Support actor authenticated + MFA]
    A --> B[Verify represented user and tenant]
    B --> C[Consent / approval per policy]
    C --> D[Grant with scope, action, expiry]
    D --> S[Dual-identity support session]
    S --> Q[Request reaches PEP]
    Q --> P{User permission AND support grant AND context?}
    P -->|Yes| E[Execute only allowed action]
    P -->|No or error| X[DENY]
    E --> L[Audit real actor and represented user]
    D --> R[Revoked or expired]
    R --> X
```

### 4.1. Support Session Must Differ from User Session

Never give Binh Lan's password, refresh token, or session cookie. A support session should have:

- **Dedicated Session ID**, sufficient entropy, bound to the authenticated actor and appropriate cookie/token protections.
- **Immutable Actor ID:** who actually opened the support session. Disallow changing `actorId` in requests or via UI user selection.
- **Scoped represented user/tenant ID:** cannot switch from Lan to An or from `T1` to `T2` by changing the URL path.
- **Grant ID and expiry:** every request must link to a valid grant, not merely trust permission claims cached at session creation.
- **Assurance context:** MFA, device/risk posture if required by policy; signals verified by server/IdP.
- **Revocation and version:** ability to stop the session early, handle concurrent sessions, and handle loss of actor permissions.

When creating sessions or changing sensitive state, protect against **session fixation, replay, CSRF/XSS, and token leakage**, and never place support bearer tokens in URLs or logs.

### 4.2. Consent and Approval Conditions

Customer consent and organizational approval serve different purposes. Consent indicates the user/data owner agrees under the workflow; approval confirms an authorized actor permits support access under policy. Depending on context and contract, both, either, or a dedicated emergency workflow may be required.

If the ticket creator can simultaneously approve support access for themselves, risk increases. **Separation of Duties** can be applied: the requester must not be the approver, sensitive cases require dual confirmation, and the supported subject must belong to a properly scoped tenant.

**Note:** The mere existence of a ticket does not automatically prove it was approved by an authorized person, is still open, and permits the exact action. Ticket/consent status must be checked by the PIP as current policy data.

### 4.3. States and Time Limits

```text
REQUESTED -> APPROVED -> ACTIVE -> REVOKED
                       |        -> EXPIRED
                       +-> DENIED/CANCELLED

Support session executes only when:
state = ACTIVE
AND notBefore <= serverNow < expiresAt
AND ticket/approval/consent remain valid per policy
AND actor and target are still eligible
```

Store UTC timestamps or instants with explicit offsets. The exact boundary `expiresAt` **must not count as valid**. If time-checking code runs across multiple services, ensure consistent clock synchronization and bounded skew; when time cannot be verified, block sensitive operations.

Extension is a **permission change** and must go through appropriate new checks/approvals. Never let Binh extend a support session by modifying `expiresAt` in the body or using an unbounded refresh token.

## 5. Operations That Should Be Forbidden or Specially Restricted

A support session should normally be **read-only by default**, and only consider opening specific actions with stronger justification/approval.

| Operation | Illustrative Support Policy | Reason |
| --- | --- | --- |
| `document:read` on DOC-42 | May allow after full checks | Diagnosing display or read-permission bugs |
| `document:comment` | Only if separate write grant approved, recording real author | Creating content on user's behalf can confuse attribution |
| `document:update` | **DENY** in basic view-as flow | Modifies customer data |
| `document:export` | **DENY** without dedicated export policy | Creates hard-to-revoke copies, data leak risk |
| `member:assign-role` | **DENY** | Self-escalation or altering tenant membership |
| `security-settings:update` | **DENY** | Could disable customer security controls |
| `billing:payout-change` | **DENY** | Risk of moving money or changing accounts |
| `credential:reset`, `mfa:disable` | **DENY** during impersonation | Can lead to account takeover |
| `api-key:create`, `token:mint` | **DENY** | Creates credentials surviving beyond the support session |
| `support:impersonate-another` | **DENY** by default | Disallows pivoting/chaining impersonation |

Some products may allow support to update simple details or perform diagnostic operations with side effects. When doing so, **define a dedicated support action**, constrain fields/resources, require appropriate approval, and record the real actor clearly. Never use an `impersonate:anything` permission.

### 5.1. Field-Level Read Permissions Still Matter

Even when `document:read` is permitted, do not return the raw database entity containing secrets, access tokens, bank details, `restricted` data, or internal-only fields. The serializer/read-field policy must evaluate both Lan's read permissions **and Binh's support restrictions**, since object-level read permission does not automatically grant every property.

### 5.2. Derived Resources Must Have Dedicated Policies

An export file, preview image, signed URL, search snippet, cache entry, or trace log can contain out-of-scope data. Entitlements must be checked when retrieving artifacts; never assume a URL issued during a support session remains usable after the grant expires or is revoked. Prefer disabling bulk downloads/clipboards in view-as unless strictly necessary.

## 6. Tenant Isolation and Preventing Confused Deputy

Suppose Binh is representing Lan in `T1` and has a grant only for `DOC-42`. Binh must not be able to change the URL to:

```http
GET /support/tenants/T2/users/lan/documents/DOC-42
Cookie: support_session=<redacted>
```

Even if document IDs collide across two tenants, the PEP must load the resource in the **correct tenant**, determine whether Lan belongs to that tenant, and compare against the grant's scope. A valid `support_session` in `T1` does not prove permission in `T2`.

### 6.1. Confused Deputy

A support service holding global database credentials is a **technically privileged deputy**. If the service lets the client choose `representedUserId`/`tenantId` and uses strong credentials to fetch data without checking grants and target permissions, it becomes a **confused deputy**: a strong service tricked into doing what a weaker caller is forbidden to do.

To prevent this:

1. **Never trust request bodies/headers** for `actorId`, `isSupport`, `isAdmin`, `approved`, `tenantMembership`, or `targetCanRead`.
2. **Take the real actor from authentication**; obtain represented subject and grant from verified sessions/grant stores.
3. **Derive fixed actions server-side** from the route/service method; never accept `document:read` from the client to stand in for a `document:export` endpoint.
4. **Load resources scoped to the tenant** of the grant, enforcing object-level and field-level checks.
5. **Never treat a service account's technical privileges as the support user's business permissions**.
6. **Re-evaluate inside workers** if jobs run after grant expiration/revocation; never trust an `authorized=true` flag in a queue message.

### 6.2. Never Turn Represented User into Platform Superuser

Some policies allow platform admins to manage tenant metadata or assist via dedicated grants. Never treat a `platform_admin` role as an `OR` exception to bypass Lan's permissions. Impersonation must preserve **actor – represented subject – grant – tenant – resource** boundaries even if the actor holds other platform operational roles.

### 6.3. Distinguish UI Presentation from Backend Operations

A banner saying "You are supporting Lan" helps staff stay aware, but is not a security layer. Browsers can make direct HTTP calls via DevTools or custom clients. Every endpoint, GraphQL resolver, RPC, download, and worker must verify the impersonation session on the **server**; if an endpoint does not support impersonation, **deny it** rather than falling back to either principal's normal permissions.

## 7. Data Model for Support Impersonation

A support session must be linked to an **approved justification**, not just two user IDs. The PostgreSQL schema below separates grant and session tables so revoking one grant immediately prevents all linked sessions from executing.

### 7.1. Grant Bounded by Tenant, Target, Resource, and Expiration

```sql
CREATE TABLE support_impersonation_grants (
  id VARCHAR(64) PRIMARY KEY,
  actor_id VARCHAR(64) NOT NULL,
  represented_user_id VARCHAR(64) NOT NULL,
  tenant_id VARCHAR(64) NOT NULL,
  resource_type VARCHAR(32) NOT NULL,
  resource_id VARCHAR(64) NOT NULL,
  permitted_action VARCHAR(128) NOT NULL,
  ticket_id VARCHAR(64) NOT NULL,
  approved_by VARCHAR(64) NOT NULL,
  consent_ref VARCHAR(64) NULL,
  state VARCHAR(16) NOT NULL,
  not_before TIMESTAMPTZ NOT NULL,
  expires_at TIMESTAMPTZ NOT NULL,
  grant_version BIGINT NOT NULL DEFAULT 1,
  policy_version VARCHAR(64) NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
  revoked_at TIMESTAMPTZ NULL,
  CHECK (actor_id <> represented_user_id),
  CHECK (actor_id <> approved_by),
  CHECK (state IN ('ACTIVE', 'REVOKED')),
  CHECK (not_before < expires_at),
  CHECK (grant_version > 0)
);

CREATE TABLE support_impersonation_sessions (
  id VARCHAR(64) PRIMARY KEY,
  grant_id VARCHAR(64) NOT NULL
    REFERENCES support_impersonation_grants(id),
  actor_id VARCHAR(64) NOT NULL,
  represented_user_id VARCHAR(64) NOT NULL,
  tenant_id VARCHAR(64) NOT NULL,
  state VARCHAR(16) NOT NULL,
  not_before TIMESTAMPTZ NOT NULL,
  expires_at TIMESTAMPTZ NOT NULL,
  session_version BIGINT NOT NULL DEFAULT 1,
  created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CHECK (state IN ('ACTIVE', 'REVOKED')),
  CHECK (not_before < expires_at)
);

CREATE INDEX support_impersonation_by_actor
  ON support_impersonation_grants(actor_id, tenant_id, state, expires_at);
```

**This schema is illustrative only.** The `actor_id <> approved_by` constraint reflects the example policy's separation of requester/approver, **not that the approver is authorized**. You must add appropriate foreign keys, verify target tenant membership, ticket/consent integrity, define who receives grants, and handle multiple actions if supported by the product. Each grant covers **one action on one resource** here to minimize wildcard risks in the lesson.

Do not allow a session's `expires_at` to exceed the grant's expiry, nor its `not_before` to precede the grant's. These cross-table invariants must be enforced by transactions/services or well-designed strong constraints, not solely single-row `CHECK` constraints.

### 7.2. Reading Session and Grant Must Check Real-Time Validity

```sql
-- Find valid support session bound to grant for authenticated actor.
SELECT s.id AS session_id,
       s.actor_id,
       s.represented_user_id,
       s.tenant_id,
       s.session_version,
       g.id AS grant_id,
       g.permitted_action,
       g.resource_type,
       g.resource_id,
       g.grant_version
FROM support_impersonation_sessions AS s
JOIN support_impersonation_grants AS g
  ON g.id = s.grant_id
WHERE s.id = :verified_support_session_id
  AND s.actor_id = :authenticated_actor_id
  AND s.represented_user_id = g.represented_user_id
  AND s.tenant_id = g.tenant_id
  AND g.actor_id = s.actor_id
  AND s.state = 'ACTIVE'
  AND g.state = 'ACTIVE'
  AND s.not_before <= clock_timestamp()
  AND clock_timestamp() < s.expires_at
  AND g.not_before <= clock_timestamp()
  AND clock_timestamp() < g.expires_at;
```

This query only proves **session/grant conditions at the read snapshot**; it does not prove actor role, target permissions, ticket validity, consent, resource status, or request action. Nor does it guarantee all `clock_timestamp()` calls evaluate at the **exact same instant**; production code should capture one consistent timestamp at the decision point and define commit semantics clearly.

### 7.3. Revoking a Grant and Invalidating Dependent Sessions

```sql
-- Illustrative statement: execute only after verifying actor has
-- permission to revoke the grant in the tenant; never trust client-supplied grant ID.
UPDATE support_impersonation_grants
SET state = 'REVOKED',
    revoked_at = CURRENT_TIMESTAMP,
    grant_version = grant_version + 1
WHERE id = :grant_id
  AND state = 'ACTIVE'
  AND grant_version = :expected_grant_version;
```

Check the affected row count. Disallow `POST /impersonation/sessions` or refresh tokens from creating new sessions off a revoked grant. Child sessions still marked `state=ACTIVE` in the table **must also fail** at the PDP because the grant is no longer active. You can update child sessions or bump revoke versions for cleanup, but fail-closed enforcement must never depend on a cleanup job having finished.

**Race/TOCTOU protection:** When a target is disabled, membership changes, or a document is moved across tenants, read authorization must reflect those changes even if the support grant table did not change. Every check must use attributes of appropriate freshness, and side-effecting operations must verify conditions at commit time.

## 8. TypeScript: Policy for Viewing a Document via Support Impersonation

The code below applies a **read-only view-as** policy for `document:read`, illustrating the **AND** rule between the support grant and the represented user's actual read permission. Unsupported actions must **DENY**, never falling back to Lan's full permissions.

### 8.1. Data Types and Trusted Sources

```ts
type Action =
  | "document:read"
  | "document:update"
  | "document:export"
  | "member:assign-role"
  | "security-settings:update";

type VerifiedActor = Readonly<{
  id: string;
  authenticated: boolean;
  active: boolean;
  supportRoleActive: boolean;
  verifiedMfaAtMs: number | null;
}>;

type RepresentedUser = Readonly<{
  id: string;
  active: boolean;
  activeTenantIds: readonly string[];
}>;

type Document = Readonly<{
  id: string;
  tenantId: string;
  ownerId: string;
  visibility: "tenant" | "private";
  classification: "standard" | "restricted";
  status: "draft" | "published" | "archived";
  version: number;
}>;

type SupportGrant = Readonly<{
  id: string;
  actorId: string;
  representedUserId: string;
  tenantId: string;
  resourceId: string;
  permittedAction: "document:read";
  approvedBy: string;
  state: "ACTIVE" | "REVOKED";
  notBeforeMs: number;
  expiresAtMs: number;
  grantVersion: number;
}>;

type SupportSession = Readonly<{
  id: string;
  grantId: string;
  actorId: string;
  representedUserId: string;
  tenantId: string;
  state: "ACTIVE" | "REVOKED";
  notBeforeMs: number;
  expiresAtMs: number;
}>;

type AuthorizationContext = Readonly<{
  nowMs: number;                    // Server clock.
  ticketApprovedNow: boolean;       // PIP verifies ticket/justification.
  consentRequirementMet: boolean;   // PIP evaluates consent per policy.
  targetCanReadObjectNow: boolean;  // Trusted tenant/object/read-field PDP.
  resourceRestrictedByPolicy: boolean;
}>;

type Decision =
  | { effect: "PERMIT"; basis: "scoped-support-view" }
  | { effect: "DENY"; reason: string };

function validInterval(start: number, end: number, now: number): boolean {
  return Number.isFinite(start) && Number.isFinite(end) &&
    Number.isFinite(now) && start < end &&
    start <= now && now < end;
}

function freshMfa(at: number | null, now: number): boolean {
  return at !== null && Number.isFinite(at) && Number.isFinite(now) &&
    at <= now && now - at <= 5 * 60_000;
}
```

**Critical condition:** `targetCanReadObjectNow` must be **computed by the tenant PDP from Lan's current permissions on the actual document**, not a boolean from the client, UI session, or unverified user profile. In a real system, make it a trusted PDP result carrying version/policy/reason. `ticketApprovedNow` and `consentRequirementMet` must likewise be verified for the specific grant, tenant, and scope.

### 8.2. Decision Function: No Scope Bypass Paths

```ts
function authorizeSupportImpersonation(
  actor: VerifiedActor | null,
  represented: RepresentedUser | null,
  session: SupportSession | null,
  grant: SupportGrant | null,
  action: Action,
  resource: Document,
  context: AuthorizationContext,
): Decision {
  const deny = (reason: string): Decision => ({ effect: "DENY", reason });
  const now = context.nowMs;

  if (!actor?.authenticated || !actor.active || !actor.supportRoleActive) {
    return deny("INVALID_OR_UNAUTHORIZED_SUPPORT_ACTOR");
  }
  if (!represented?.active || !Number.isFinite(now)) {
    return deny("INVALID_REPRESENTED_USER_OR_CLOCK");
  }
  if (actor.id === represented.id) return deny("SELF_IMPERSONATION_NOT_SUPPORTED");

  // Illustrative policy allows read only; disallows update/export/admin.
  if (action !== "document:read") return deny("ACTION_NOT_SUPPORTED_IN_VIEW_AS");
  if (resource.status === "archived") return deny("DOCUMENT_ARCHIVED");
  if (resource.classification !== "standard" ||
      context.resourceRestrictedByPolicy) {
    return deny("SENSITIVE_RESOURCE_NOT_ALLOWED");
  }
  if (!represented.activeTenantIds.includes(resource.tenantId)) {
    return deny("REPRESENTED_USER_OUTSIDE_TENANT");
  }

  // Session and grant must match exact real actor, represented user, and tenant.
  if (!session || !grant ||
      session.state !== "ACTIVE" || grant.state !== "ACTIVE" ||
      !session.id || !grant.id ||
      session.grantId !== grant.id ||
      session.actorId !== actor.id || grant.actorId !== actor.id ||
      session.representedUserId !== represented.id ||
      grant.representedUserId !== represented.id ||
      session.tenantId !== resource.tenantId ||
      grant.tenantId !== resource.tenantId ||
      grant.resourceId !== resource.id ||
      grant.permittedAction !== "document:read" ||
      !grant.approvedBy || grant.approvedBy === actor.id ||
      !Number.isSafeInteger(grant.grantVersion) || grant.grantVersion < 1) {
    return deny("SUPPORT_SCOPE_OR_GRANT_INVALID");
  }
  if (!validInterval(session.notBeforeMs, session.expiresAtMs, now) ||
      !validInterval(grant.notBeforeMs, grant.expiresAtMs, now) ||
      session.notBeforeMs < grant.notBeforeMs ||
      session.expiresAtMs > grant.expiresAtMs) {
    return deny("SUPPORT_SESSION_OR_GRANT_EXPIRED");
  }
  if (!context.ticketApprovedNow || !context.consentRequirementMet) {
    return deny("SUPPORT_BASIS_NOT_VALID");
  }
  if (!freshMfa(actor.verifiedMfaAtMs, now)) {
    return deny("FRESH_MFA_REQUIRED");
  }

  // Support authority MUST NOT grant additional permissions to represented user.
  if (!context.targetCanReadObjectNow) {
    return deny("REPRESENTED_USER_CANNOT_READ_OBJECT");
  }

  return { effect: "PERMIT", basis: "scoped-support-view" };
}
```

**Reading the decision top-to-bottom:** the actor must be authorized to use the tool, the represented user must be active and in the tenant, the action must be allowlisted, and the resource must be safe; **then** the session/grant must match both identities, tenant, document, and time bounds; ticket/consent/MFA must pass; **finally**, Lan herself must have read permission on the object. There is no `actor.isSupport || targetCanRead` branch.

**This code only illustrates policy logic**—it does not cryptographically verify tokens/cookies, ensure integrity of database objects, validate approval authenticity, or completely solve all TOCTOU issues. A production implementation must runtime-validate schemas, verify policy/grant versions, enforce revocation, and wire real tenant/read-field policies. Support permissions covering multiple actions require dedicated decision functions/constraints—**never widen a type union and allow every action**.

### 8.3. Testing Scoped Decisions

```ts
const now = Date.parse("2026-11-28T03:00:00Z");
const actor: VerifiedActor = {
  id: "usr_binh", authenticated: true, active: true,
  supportRoleActive: true, verifiedMfaAtMs: now - 60_000,
};
const represented: RepresentedUser = {
  id: "usr_lan", active: true, activeTenantIds: ["T1"],
};
const doc: Document = {
  id: "DOC-42", tenantId: "T1", ownerId: "usr_lan",
  visibility: "private", classification: "standard",
  status: "draft", version: 7,
};
const grant: SupportGrant = {
  id: "SG-42", actorId: "usr_binh",
  representedUserId: "usr_lan", tenantId: "T1",
  resourceId: "DOC-42", permittedAction: "document:read",
  approvedBy: "admin_an", state: "ACTIVE",
  notBeforeMs: now - 60_000, expiresAtMs: now + 14 * 60_000,
  grantVersion: 2,
};
const session: SupportSession = {
  id: "SS-11", grantId: "SG-42",
  actorId: "usr_binh", representedUserId: "usr_lan",
  tenantId: "T1", state: "ACTIVE",
  notBeforeMs: now - 30_000, expiresAtMs: now + 10 * 60_000,
};
const ctx: AuthorizationContext = {
  nowMs: now, ticketApprovedNow: true, consentRequirementMet: true,
  targetCanReadObjectNow: true, resourceRestrictedByPolicy: false,
};

authorizeSupportImpersonation(
  actor, represented, session, grant, "document:read", doc, ctx
);
// PERMIT when all conditions are truly verified server-side.

authorizeSupportImpersonation(
  actor, represented, session, grant, "document:export", doc, ctx
);
// DENY: ACTION_NOT_SUPPORTED_IN_VIEW_AS.

authorizeSupportImpersonation(
  actor, represented, session, grant, "document:read",
  { ...doc, tenantId: "T2" }, ctx
);
// DENY: REPRESENTED_USER_OUTSIDE_TENANT.

authorizeSupportImpersonation(
  actor, represented, session, grant, "document:read",
  { ...doc, id: "DOC-99" }, ctx
);
// DENY: SUPPORT_SCOPE_OR_GRANT_INVALID.

authorizeSupportImpersonation(
  actor, represented, session, grant, "document:read", doc,
  { ...ctx, targetCanReadObjectNow: false }
);
// DENY: REPRESENTED_USER_CANNOT_READ_OBJECT.

authorizeSupportImpersonation(
  actor, represented, { ...session, state: "REVOKED" },
  grant, "document:read", doc, ctx
);
// DENY: SUPPORT_SCOPE_OR_GRANT_INVALID.

authorizeSupportImpersonation(
  actor, represented, session, grant, "document:read", doc,
  { ...ctx, nowMs: session.expiresAtMs }
);
// DENY: SUPPORT_SESSION_OR_GRANT_EXPIRED.
```

These examples vary data snapshots **per request**. In a real application, when Lan's permissions are removed or the session is revoked, PIP/PDP must detect it per the committed freshness level; never reuse `targetCanReadObjectNow=true` saved at session creation.

## 9. PEP and API: Starting, Using, and Ending a Support Session

A **Policy Enforcement Point (PEP)** must exist on the server for both **support session creation** and **every action inside the session**. The **PDP** evaluates policy, the **PIP** supplies attributes of actor, target, grant, ticket, and object; the **PAP** manages policy versions, action allowlists, approval rules, and durations. A `PERMIT` decision must be enforced alongside defined obligations: field filtering, audit logging, preserving attribution, and resource limits.

### 9.1. Initializing a Support Session

Example route:

```http
POST /platform/support/impersonation-sessions HTTP/1.1
Content-Type: application/json

{
  "approvedGrantId": "SG-42"
}
```

The client only sends the **ID of the grant it wants to use**, never self-asserting permissions, approver, actor, tenant, or represented user. The server:

1. Authenticates the real actor, account status, support role, and MFA.
2. Loads the approved grant by ID, verifies **grant.actorId** matches the actor, state/time/version, and current ticket/consent.
3. Verifies the represented user in the tenant, scope/action, and resource classification policy.
4. Creates a **dedicated** session not exceeding grant expiry, bound to actor and target, with a short expiry.
5. Logs the session start event and returns a secure session reference over an appropriate channel; never issues the target's real login token.

A successful response creating the session is **not a permanent PERMIT** for subsequent requests. Every resource read must still go through the PDP.

### 9.2. Endpoint for Reading a Document in a Support Session

```ts
// Pseudocode: framework and services must be implemented by the product.
app.get("/platform/support/sessions/:sessionId/documents/:docId",
  requireAuthenticatedSupportActor, async (req, res) => {
    try {
      // Authentication still returns BINH, never overwritten to LAN.
      const actor = await identity.loadVerifiedSupportActor(req.auth);
      const supportSession = await supportSessions.currentForActor(
        req.params.sessionId, actor?.id
      );
      if (!supportSession) return res.sendStatus(404);

      const grant = await supportGrants.currentById(
        supportSession.grantId
      );
      const represented = await directory.currentRepresentedUser(
        supportSession.representedUserId,
        supportSession.tenantId
      );
      const doc = await documents.findWithinTenant(
        supportSession.tenantId, req.params.docId
      );
      if (!doc) return res.sendStatus(404);

      // Target PDP must answer LAN's permission on DOC-42 specifically.
      const entitlement = await tenantPolicy.canReadDocumentNow({
        subject: represented,
        tenantId: doc.tenantId,
        resource: doc,
        action: "document:read",
      });
      const basis = await supportBasis.verifyCurrent({
        grant, supportSession, represented, resource: doc,
      });
      const decision = authorizeSupportImpersonation(
        actor, represented, supportSession, grant,
        "document:read", doc, {
          nowMs: Date.now(),
          ticketApprovedNow: basis.ticketApproved,
          consentRequirementMet: basis.consentSatisfied,
          targetCanReadObjectNow: entitlement.effect === "PERMIT",
          resourceRestrictedByPolicy: basis.resourceRestricted,
        }
      );
      await audit.recordSupportAuthorization({
        realActorId: actor?.id,
        representedUserId: represented?.id,
        supportSessionId: supportSession.id,
        grantId: grant?.id,
        tenantId: doc.tenantId,
        resourceId: doc.id,
        action: "document:read",
        decision,
      });
      if (decision.effect !== "PERMIT") return res.sendStatus(403);

      // Filter fields per both target read-field policy and support data policy.
      return res.json(
        serializeSupportReadableFields(doc, represented, actor)
      );
    } catch (error) {
      reportSupportAuthorizationFailure(error);
      return res.sendStatus(503); // Never return document when PIP/PDP fails.
    }
  });
```

**This is integration pseudocode**, not a ready-to-run application. `tenantPolicy.canReadDocumentNow()` must check current RBAC/ABAC/ACL, owner/object, status, and tenant; `supportBasis.verifyCurrent()` must check ticket/consent bound to the exact grant and session. If any component cannot be loaded/verified, no permit is granted. In production, add session credential integrity checks, CSRF defenses if cookie-based, input validation, rate limiting, revocation/consistency checks, and scoped data access layers.

### 9.3. Stopping a Support Session

A route `POST /platform/support/sessions/:id/stop` can let the **real actor owning the session** or an admin with explicit revoke permission stop the session. Stopping must be an atomic update on state/version, revoke or invalidate the session token/cookie, prevent refresh, record an audit log, and notify per policy.

If Binh has multiple tabs or multiple sessions open, stopping one session does not automatically stop all others; there must be a way to **revoke the parent grant** when terminating all ticket-based access. Requests targeting another person's session ID must be blocked, never relying solely on hard-to-guess IDs.

### 9.4. Workers, GraphQL, and Downloads Must Not Bypass PEP

If the same document is also served by `GET /documents/:id/download`, GraphQL `document(id)`, or a preview-rendering worker, they must understand **impersonation context** and apply appropriate permissions. Never let the frontend call regular tenant APIs with a support token and swap the subject itself. For asynchronous jobs, store only verified actor, represented user, grant, operation, and scope; workers must **re-evaluate at execution time** or use a purposefully designed execution lease.

## 10. Auditing and Transparency Toward Users

Support impersonation increases the risk of **ambiguous accountability**: actions can appear as though performed directly by the customer. Therefore, audits must preserve the immutable real actor identity and clearly indicate when an operation occurred under a support context.

### 10.1. An Illustrative Audit Event

```json
{
  "event": "support_impersonation.authorization_decision",
  "requestId": "req_9204",
  "realActorId": "usr_binh",
  "representedUserId": "usr_lan",
  "supportSessionId": "SS-11",
  "supportGrantId": "SG-42",
  "targetTenantId": "T1",
  "targetResourceId": "DOC-42",
  "action": "document:read",
  "ticketId": "SUP-2042",
  "policyVersion": "support-impersonation-v5",
  "decision": "PERMIT",
  "enforcement": "READ_FILTERED_FIELDS"
}
```

Never log raw support cookies, access tokens, passwords, MFA codes, session secrets, document contents, or unnecessary personal data. Restrict log read access, enforce retention, and protect against unauthorized modification/deletion; link **start, read, deny, stop, expire, revoke** events via session/grant/request IDs.

### 10.2. Accurate Attribution in Business History

If a write action is permitted under a different support policy, data history must show both the **real actor** and the **represented user**, e.g., "Binh (Support) updated on behalf of Lan", rather than only "Lan updated". This prevents viewers from mistaking support operations for voluntary customer actions.

If the system only stores a single `updatedById` column, extend the audit/actor-context model rather than silently overwriting it with the represented user ID. For data reads, audit access without fabricating modification records.

### 10.3. Transparency in the UI

While support impersonation is active, display a prominent banner: "You are viewing under Lan's context / T1 — time-limited support session", allowed actions, reason, and an **End support** button. Disallowed buttons may be hidden to reduce confusion, **but the backend must still block them**.

Depending on agreements and privacy policies, users or tenant admins may be notified when sessions start/end, inspect support history, or actively request termination. Some workflows may delay notification on a valid basis; that must be codified in policy rather than letting support staff arbitrarily suppress trails.

## 11. Revocation, Caches, and Time of Evaluation

### 11.1. What Causes a Support Session to Lose Access?

An unexpired support grant can still be blocked when:

- The real actor is locked or loses the `support_operator` role.
- The represented user is disabled, leaves the tenant, or loses permissions on the resource.
- The ticket closes, consent/approval is revoked, or other support conditions are no longer met.
- The document is deleted, moved to another tenant, or changes classification, ACL, or status.
- The support session/grant is revoked, expires, or restrictive policies change.
- The actor's MFA loses freshness, device trust lapses, or risk context fails.

Never use an `isImpersonating=true` flag stored in the browser to decide permissions. When required current evidence is missing, **fail closed**.

### 11.2. Decision Caches Must Include Impersonation Scope

A cache keyed only by `subjectId+resourceId` can mistakenly reuse Lan's normal-session permit for Binh in an impersonation session, or vice versa. Cache keys/invalidation must account for **realActorId, representedUserId, supportSession/grant/version, tenant, resource, action, policy version, target entitlement, context, and expiration**.

It is not always necessary to put every raw field in the key; the key point is that every variable capable of changing the decision must be reflected via version, TTL, or invalidation. A `PERMIT` must never be cached beyond the shortest expiry among the relevant session, grant, ticket/approval, MFA, target permission, and resource policy.

### 11.3. Access Revoked Mid-Request

Suppose Binh requests a read at 09:14:59, the support session expires at 09:15:00, and the DB query and response complete afterward. Policy must define a **timestamp** trustworthy enough for reads and data release. For sensitive write operations, check at **commit** or use a transaction/version/authorization fence.

In particular, never enqueue an export while a grant exists and let a worker run an hour later on an old permit. Even for read-only operations, long-running fetches/streams must be protected; policies can bound stream lifetimes, use short session leases, or recheck periodically.

### 11.4. Concurrent Sessions and Target Changes

If Binh is impersonating Lan while An receives another support grant to impersonate the same Lan, each session must be bound to its **own actor/grant**. Revoking Binh's grant does not automatically revoke An's unless policy requires stopping all support; audit each case accurately.

If Lan's roles change while both sessions are open, the PEP for both sessions must **re-evaluate Lan's permissions**. Never allow a session to keep `ALLOW` simply because target permissions were snapshotted at start time.

## 12. Common Vulnerabilities and Mitigations

| Flawed Design | Consequence | Control |
| --- | --- | --- |
| Support enters customer's password/OTP | Credential exposure, real actor unknown | Dual-identity support session, never know customer credentials |
| Only stores `effectiveUserId=Lan` | Audit claims Lan did everything | Store real actor and represented user separately |
| `if (isSupport) return ALLOW` | Reads/modifies any tenant | Permission + scoped grant + target policy |
| Accepts client-sent `representedUserId` | Switches to another user by changing ID | Bind to server-side grant/session |
| Grant `tenantId=T1` used in `T2` | Cross-tenant leak | Compare grant, target, and resource tenants |
| Target has read so support gets export | Bulk data copy exposure | Action allowlist, separate export policy |
| Impersonation allowed to change MFA/role/password | Account takeover | Mandatory deny list and separate admin workflows |
| Unapproved support invite is already ACTIVE | Unjustified access | Ticket, consent/approval, and state verified by PIP |
| Session unexpired while grant revoked | Unauthorized access continues | Check grant state/version per request |
| Cache does not distinguish real actor/target | Permission leak across sessions | Impersonation-aware scope/key/invalidation |
| GraphQL omits support context checks | Bypasses REST PEP | Shared policy and integration tests on all entry points |
| File preview/signed URL has long TTL | Data persists after support stops | Artifact authorization and separate revoke/TTL |
| Audits after releasing data, reports failure to block | Data leaked despite error response | Enforce audit obligation before release when required |
| User switching exists only in UI | Client calls API directly to bypass | Server PEP checks every action |

## 13. Support Impersonation Test Matrix

Test both **PDP logic** and **real HTTP/API paths**. For `DENY` requests, verify **no out-of-scope data is returned, no database changes occur, and no unauthorized artifacts are issued**.

| Test Case | Context | Expected Result |
| --- | --- | --- |
| Valid session start | Binh has role, fresh MFA, valid grant/approval | Creates separate support session, audited |
| No valid ticket | Self-declared grant or closed ticket | **DENY**, no session created |
| Insufficient policy consent | Ticket exists but required consent missing | **DENY** |
| Actor lost support role | Grant/session still active | **DENY** |
| Actor inactive | Support account locked | **DENY** |
| Stale actor MFA | Grant valid but MFA freshness expired | **DENY/STEP-UP**; no data returned |
| Spoofed actor in body/header | Client declares another support ID | Does not alter server principal |
| Spoofed target in request | Swaps Lan to An in path/body | **DENY**, session stays bound to Lan |
| Read valid document | Lan can read DOC-42, Binh's grant matches scope | **PERMIT**, only support-permitted fields |
| Lan loses read permission | Target permission revoked | **DENY** even if Binh's grant unexpired |
| Lan leaves tenant | Represented T1 membership inactive | **DENY** |
| Cross-tenant | Support grant T1, actual resource belongs to T2 | **DENY** |
| Different document in same tenant | Grant DOC-42, request DOC-99 | **DENY** |
| Wrong action | Grant read, request update | **DENY** |
| Unauthorized export | Lan has export but support only has read | **DENY** |
| Assign role during impersonation | Binh calls `member:assign-role` | **DENY** |
| Reset password/MFA | Binh calls security API as Lan | **DENY** |
| Restricted resource | DOC-42 classification elevated | **DENY** per example policy |
| Archived resource | Document is archived | **DENY** per example policy |
| Session before start time | `now < session.notBefore` | **DENY** |
| Session at exact expiration | `now = session.expiresAt` | **DENY** |
| Grant expires before session | Grant expiry arrives earlier | **DENY**, do not substitute session for grant |
| Session revoked | State REVOKED, cookie still present | **DENY** |
| Grant revoked | Session still ACTIVE but grant REVOKED | **DENY** |
| Approval revoked | Grant still ACTIVE in database | **DENY** when approval is mandatory |
| Session/grant actor mismatch | Binh's session with another person's grant | **DENY** |
| Session/grant target mismatch | Lan's session, An's grant | **DENY** |
| Self-impersonation | Actor equals represented user in example policy | **DENY** |
| Permission lost on role change | Lan or Binh loses role while session open | Reflects new permissions per revocation contract |
| Cached permit across users | Cache from Lan/Binh reused for An | No leaked outcome |
| GraphQL bypass | Resolver omits support context checks | Integration test detects/blocks |
| Bulk multiple objects | List containing DOC-42 and DOC-99 | Does not return DOC-99 |
| Signed URL after revoke | Artifact from support session still exists | Enforces revoke/TTL policy, does not reuse old permit |
| Delayed background job | Grant expired when worker executes | Does not run outside scope/expiry |
| Concurrent stop/read | Session stopped mid-query/stream | Enforces consistency contract, no policy-violating leak |
| PIP/PDP error | Cannot load target entitlement or ticket | **Fail closed** |
| Mandatory audit fails | Cannot guarantee log before reading data | Does not disclose data violating obligation |
| Nested impersonation | Binh supporting then requesting to impersonate An | **DENY** if disallowed by policy |
| Switch session to T2 | Change path/session context from T1 to T2 | **DENY**, requires newly approved grant |
| Verify attribution | Support operation logged | Both real actor and represented subject present |

Tests should use a **simulated clock** at `notBefore/expiresAt`, change roles and grants while sessions are open, inspect events/audits, inspect actual responses, query the DB after blocked requests, and call APIs directly bypassing the UI. Add tests for IdP flows, cookies/CSRF, rate limits, caches, GraphQL, downloads, and workers if the product includes those paths.

### Case Study Exercise

Tenant `T1` has Lan and private document `DOC-42`. Lan is the owner so she has `document:read` and `document:update`. Binh is a support operator, just completed MFA, has an approved ticket `SUP-2042`, and support grant `SG-42` for **view-as read DOC-42** only for 15 minutes. All other consent/context conditions are satisfied.

**Questions:** (1) Can Binh read DOC-42 via the support session? (2) Can he edit DOC-42 because Lan is the owner? (3) Can he read DOC-99 in the same T1? (4) Can he continue reading DOC-42 when Lan's permission is removed or the grant is revoked? (5) Can he obtain Lan's refresh token to avoid requesting approval again? (6) Who must be recorded in logs and access history?

**Answers:** (1) **May PERMIT** if PDP and read-field policy pass. (2) **DENY** because the support grant only allows read; Lan's owner privileges do not expand the grant. (3) **DENY** because it is a different document. (4) **DENY** once the permission change takes effect under the revocation policy; an unexpired session does not retain an old permit. (5) **No**, support must never receive Lan's login credentials. (6) **Binh as the real actor**, Lan as the represented user, along with tenant/resource, ticket/grant, policy version, timestamp, and actual outcome.

## 14. Takeaways

- **Support impersonation is a controlled support mechanism, not actually logging in with the customer's account.** Always preserve two identities: real actor and represented user.
- **Effective permissions must satisfy both the target's permissions and the scoped support permissions**, plus session/ticket/approval/consent/MFA/tenant/resource/context. Never use `OR` or platform roles as bypasses.
- **Read-only by default**; actions like role assignment, security settings, password changes, MFA, tokens, exports, and payouts must be forbidden or have stronger dedicated policies/workflows.
- **Impersonation sessions are time-limited, revocable, and must not use customer tokens.** When the target loses permissions, the actor loses roles, or the grant expires, the PEP must block access per the revocation contract.
- **APIs, GraphQL, workers, search, caches, previews, and signed URLs** must all maintain tenant/object and field-level boundaries; derived data is not automatically exempt from controls.
- **Audits must show who actually acted** and why. Test scenarios with wrong actor/target/tenant/action, revocation, stale caches, TOCTOU, and actual side effects; when permissions cannot be verified, **deny by default / fail closed**.

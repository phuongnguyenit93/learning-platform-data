# Platform admin: administering the platform while preserving tenant isolation

A SaaS system serves companies `T1`, `T2`, and `T3`. The provider's operations staff holds the `platform_admin` role to monitor incidents, adjust quotas, or suspend tenants. Yet should that person automatically be able to open contracts, view payroll reports, or edit private documents across all three customers?

**No, not by default.** **Platform administration** permissions and **per-tenant data access** permissions are two separate scopes. If a `platform_admin` role is implemented as `bypass all tenant checks`, tenant isolation collapses right at the highest-privilege account.

The **Platform admin** lesson belongs to the **Tenant isolation** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. It applies the **subject – action – resource – context** model, distinguishing authentication from authorization decisions, combining RBAC, ABAC, and object/tenant-level permissions, server-side enforcement, policy governance, auditing, and access vulnerability testing.

> **Core message:** A platform admin manages **explicitly granted platform functions**, and does not inherently possess permission to read or write all **customer resources**. When assisting a tenant, use a permission branch with explicit purpose, resource, expiration, approval, and audit.

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish the **platform control plane**, **tenant control plane**, and **tenant data plane**.
2. Design permissions for platform admin functions following **least privilege**, avoiding superuser roles by default.
3. Explain **scoped support access**, **just-in-time grants**, separation of approvers, and controlled **break-glass** mechanisms.
4. Apply **RBAC + ABAC + resource scope** policies when a platform actor accesses a specific tenant.
5. Design SQL/TypeScript and API PEPs, RLS limitations, caching, versioning, TOCTOU defenses, and auditing.
6. Test cross-tenant access across APIs, GraphQL, search, bulk operations, workers, exports, logs, and derived resources.

## 2. Who is a platform admin?

A **platform admin** is a subject assigned platform-wide responsibilities: managing tenant statuses, operating infrastructure, distributing security policies, or supporting customers. It is a **job role**, not a flag turning on the ability to run every action.

### 2.1. Distinguishing control plane and data plane

| Plane | Example resources | Common actions |
| --- | --- | --- |
| **Platform control plane** | Tenant directory, quotas, activation state, policy versions | List tenant metadata, suspend tenant, publish policy |
| **Tenant control plane** | Members, roles, per-tenant config of `T1` | `T1` tenant admin invites users and assigns roles in `T1` |
| **Tenant data plane** | Contracts, documents, orders, payroll of `T1` | Authorized `T1` users read/edit specific objects |
| **Support/diagnostic plane** | Tickets, minimized logs, supported records | Support operator views temporarily approved data |

This is a **policy scope** separation, not necessarily physically separate server clusters.

For example, the `platform_operator` role holds `platform:tenant-suspend`, allowing it to change the **operational state** of tenant `T2`. That does not imply `document:read` or `document:update` permissions on `T2`'s documents.

### 2.2. Platform admin differs from tenant admin

| Subject | Permissions that may be granted | Must not be inferred |
| --- | --- | --- |
| Ordinary member in `T1` | Business actions per role in `T1` | Administer tenant or access `T2` |
| `T1`'s `tenant_admin` | Manage members and allowed configs in `T1` | Read all private documents or administer `T2` |
| `platform_operator` | Manage platform quotas, state, and health | View customer records or contract contents |
| `security_admin` | Administer/publish certain approved policies | Implicitly decrypt per-tenant data |
| `support_operator` | Handle tickets; may be eligible for temporary grants | Arbitrarily pick any tenant/document to read |
| Service account | Machine-to-machine actions per specific action/scope | Superuser merely for being on an internal network |

A platform admin can **also** be a member of a tenant, yet those are **two independent permission relationships**. If An is both a `platform_operator` and a `viewer` of `T1`, a request to read a `T1` document must go through the appropriate tenant/object policy; never use the platform role as a shortcut.

### 2.3. A single role does not replace an authorization decision

```text
isPlatformOperator(subject)
    -> Does subject have BASE permission for certain operational actions?

canReadTenantDocument(subject, document)
    -> Does subject have permission to read THIS SPECIFIC document?

Never assume:
isPlatformOperator(subject) => canReadTenantDocument(subject, all documents)
```

**Authentication** proves who the caller is. **Authorization** concludes whether the caller may perform a specific action on a specific resource in the current context.

## 3. Invariants of tenant isolation

Tenant isolation means permissions from `T1` cannot be used to access `T2` data, **unless** the system has an explicitly designed and approved cross-tenant flow. This must hold true for users, admins, service accounts, jobs, and all data paths.

```mermaid
flowchart TD
    U[T1 Member] --> T[Tenant API PEP]
    T --> PDP[PDP: subject action resource context]
    PDP --> R1[(T1 Data)]
    PDP -.->|No grant| R2[(T2 Data)]
    A[Platform operator] --> CP[Control plane]
    CP --> M[(Tenant metadata and status)]
    CP -.->|No default permission| R1
    S[Support operator] --> G[Approved support grant]
    G --> PDP
```

### 3.1. Four design conditions

1. **The resource's real tenant must be server-verified:** e.g., `document.tenantId` is read from the repository, never using a self-declared `X-Tenant-Id` header as proof of permission.
2. **Grants carry action and scope:** permissions in `T1` do not apply to `T2`; platform permissions apply only to defined control plane functions.
3. **Do not bundle actions with different risk levels:** `platform:tenant-list`, `platform:tenant-suspend`, `platform:policy-publish`, and `tenant:document-read-support` must be separated.
4. **All entry points enforce the same boundary:** REST, GraphQL, RPC, exports, caches, search, workers, support queries, and logs.

### 3.2. Metadata is not automatically public either

The control plane may hold organization names, contacts, service tiers, or security details. `platform:tenant-list` should return only **field-filtered metadata**, without automatically opening access to confidential audit logs, detailed billing, or customer data payloads.

### 3.3. Tenant filters must accompany object authorization

```sql
-- WRONG for endpoints needing tenant isolation: filtering only by ID.
SELECT * FROM documents WHERE id = :document_id;

-- BETTER: query by server-verified tenant.
SELECT id, tenant_id, title, status
FROM documents
WHERE tenant_id = :verified_tenant_id
  AND id = :document_id;
```

The second query is a **defense layer**, not sufficient on its own: the server must still prove the actor is permitted to read **that specific document**. If `:verified_tenant_id` actually came arbitrarily from the client, the SQL filter does not produce valid authorization.

## 4. Designing permissions for platform admins

Define permissions per specific action; avoid uncontrolled `*:*` wildcards:

| Permission | What does it allow? | Conditions or limits |
| --- | --- | --- |
| `platform:tenant-list` | View permitted tenant metadata | Field filtering, auditing |
| `platform:tenant-suspend` | Suspend a tenant in the control plane | Fresh MFA, independent approval, conditional update |
| `platform:policy-publish` | Publish authoritative policies | Review, separation of duties, versioning |
| `platform:health-read` | View service health | Never expose customer payloads/secrets |
| `tenant:document-read-support` | Read a specific document per ticket | Grant per tenant/document, expiry, approval |
| `tenant:document-update-support` | Write specific support fields, if any | Dedicated action, field authorization, stricter approval |
| `platform:emergency-activate` | Activate governed emergency flow | Strong identity, time bounds, alerts, post-review |

An illustrative role map:

```text
platform_operator:
  platform:tenant-list
  platform:tenant-suspend
  platform:health-read

security_admin:
  platform:policy-publish
  platform:health-read

support_operator:
  platform:health-read
  tenant:document-read-support   (base capability, not yet a read permit)
```

### 4.1. OR logic can open a bypass

```ts
// UNSAFE: platform role bypasses all tenant boundaries.
if (actor.isPlatformAdmin || actor.tenantId === document.tenantId) {
  return "ALLOW";
}

// Better: each action gets an explicit policy branch:
// - Tenant API: tenant membership + object/field permission.
// - Platform API: platform permission + target + context.
// - Support API: support permission + approved scoped grant
//                + resource/classification + context.
```

Never let an unconditional `ALLOW` branch override mandatory barriers like wrong tenant, `restricted` data, or revoked approvals.

## 5. When is accessing tenant data for support needed?

Certain cases: troubleshooting a bug on a specific document, investigating a justified incident, recovering service per procedure, or helping a customer perform a difficult operation. Those situations do not justify **standing** tenant-wide read access.

### 5.1. Scoped just-in-time grants

Suppose Binh is the provider's `support_operator`. Customer `T1` opens ticket `SUP-2042` regarding document `DOC-42`.

1. **Identify ticket and justification:** describe purpose without storing unnecessary secrets.
2. **Restrict scope:** `actorId=usr_binh`, `tenantId=T1`, `documentId=DOC-42`, action `tenant:document-read-support`.
3. **Approval:** authorized approver, independent from requester when policy requires; handle consent/contract terms if applicable.
4. **Issue short-lived grant:** start/expiration timestamps, ticket, approver, version, and state.
5. **Re-evaluate every request:** account, role, grant, tenant/document, classification, MFA, and current policy.
6. **Audit and monitor:** who accessed, why, which resource, and outcome.
7. **Revoke:** when the ticket closes, expires, or policy changes, stale cached permits must no longer apply.

```mermaid
flowchart TD
    T[Valid support ticket] --> A[Approve scope]
    A --> G[Grant actor + T1 + DOC-42 + read + expiry]
    G --> R[Read request]
    R --> P[PEP and PDP check role grant context]
    P --> Q{Permit within exact scope?}
    Q -->|No / error| X[Block and audit]
    Q -->|Yes| D[Return permitted fields]
    D --> L[Audit action]
    G --> E[Grant expires or is revoked]
    E --> X
```

**A support grant does not turn support staff into an ordinary tenant member.** It is a cross-tenant path with **its own semantics**, separately controlled and audited.

### 5.2. Impersonation must preserve the real actor's identity

With delegated login support (*impersonation*), distinguish:

- **Real actor:** the support staff member actually calling the API.
- **Represented subject:** the customer user being impersonated.
- **Delegation scope:** action, tenant, resource, duration, purpose, and boundaries.
- **Audit:** record both the original actor and the represented account along with the reason.

Do not simply replace `req.userId` with the customer's user ID and make every system believe the staff member is that user. Doing so erases audit trails and bypasses MFA, object-level, or SoD policies.

### 5.3. Break-glass needs its own policy

In emergencies, a **break-glass** mechanism may be permitted when normal approval workflows cannot keep up. It still requires strong identity, minimal scope, expiration, stated purpose, independent alerts, auditing, and post-incident review. Never create a `catch { return true; }` branch or `X-Superuser` header as a shortcut.

High-privilege emergency credentials must be managed separately and kept out of daily request paths; the number of people able to activate and operate post-activation must be limited.

## 6. SQL model: separating platform roles and support grants

Instead of adding a `platform_admin` role into **every tenant's** membership table, we can use two distinct data structures:

```sql
CREATE TABLE platform_role_assignments (
  actor_id VARCHAR(64) NOT NULL,
  platform_role VARCHAR(64) NOT NULL,
  active BOOLEAN NOT NULL,
  PRIMARY KEY (actor_id, platform_role)
);

CREATE TABLE tenant_support_grants (
  id VARCHAR(64) PRIMARY KEY,
  actor_id VARCHAR(64) NOT NULL,
  tenant_id VARCHAR(64) NOT NULL,
  document_id VARCHAR(64) NOT NULL,
  action VARCHAR(128) NOT NULL,
  ticket_id VARCHAR(64) NOT NULL,
  approved_by VARCHAR(64) NOT NULL,
  state VARCHAR(16) NOT NULL,
  not_before TIMESTAMP NOT NULL,
  expires_at TIMESTAMP NOT NULL,
  grant_version BIGINT NOT NULL,
  CHECK (state IN ('ACTIVE', 'REVOKED')),
  CHECK (not_before < expires_at),
  CHECK (actor_id <> approved_by)
);
```

This is an **illustrative schema**. Production needs scoped foreign keys to actor/tenant/document, operation constraints, genuinely authorized approvers, time checks, and transactions/auditing. The `actor_id <> approved_by` constraint expresses partial SoD; it does not prove the approver is authorized.

### 6.1. Example of a bounded grant

```json
{
  "id": "SG-52",
  "actorId": "usr_binh",
  "tenantId": "T1",
  "documentId": "DOC-42",
  "action": "tenant:document-read-support",
  "ticketId": "SUP-2042",
  "approvedBy": "usr_an",
  "state": "ACTIVE",
  "validFrom": "2026-11-28T03:00:00Z",
  "expiresAt": "2026-11-28T03:15:00Z",
  "grantVersion": 4
}
```

Never replace this with `{"isPlatformAdmin":true,"canAccessAllTenants":true}`. A grant on **T1's DOC-42** grants no rights on DOC-99 in the same tenant, grants no read access to T2, and grants no edit or export rights.

### 6.2. Row-Level Security as an extra defense layer

A PostgreSQL system can apply **Row-Level Security (RLS)** for tenant filtering:

```sql
-- Example where tenant_id is text/varchar and app_tenant_api is a dedicated DB role.
ALTER TABLE documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE documents FORCE ROW LEVEL SECURITY;

CREATE POLICY documents_tenant_policy ON documents
  FOR ALL TO app_tenant_api
  USING (tenant_id = current_setting('app.tenant_id', true))
  WITH CHECK (tenant_id = current_setting('app.tenant_id', true));
```

The application must set `app.tenant_id` from a **server-verified tenant** inside a controlled transaction/connection, never directly from the URL. If the setting is missing, comparing with `NULL` produces no permit. RLS still **does not automatically check** whether the user has permission to read the document.

Notably, DB superusers or roles with `BYPASSRLS` can bypass RLS; `FORCE ROW LEVEL SECURITY` affects table owners, yet **does not bind superuser/`BYPASSRLS`**. Never use RLS-bypassing accounts for normal API requests or support flows. Separate migration/maintenance credentials.

A database session setting is also not cryptographic proof. If SQL injection exists or callers can run arbitrary SQL, they can alter the setting. RLS is only **one defense layer**, not a substitute for authentication, authorization, and injection prevention.

## 7. TypeScript: separating platform and support authorization decisions

The following example illustrates four actions:

- `platform:tenant-list`: permits viewing only platform metadata.
- `platform:tenant-suspend`: suspends a tenant with MFA and independent approval.
- `platform:policy-publish`: publishes policy with approval and MFA.
- `tenant:document-read-support`: permits reading **only the exact document covered by a support grant**, with no edits or exports.

### 7.1. Data types and base permissions

```ts
type Action =
  | "platform:tenant-list"
  | "platform:tenant-suspend"
  | "platform:policy-publish"
  | "tenant:document-read-support";

type PlatformRole =
  | "platform_operator"
  | "security_admin"
  | "support_operator";

const ROLE_PERMISSIONS: Readonly<Record<PlatformRole, readonly Action[]>> = {
  platform_operator: ["platform:tenant-list", "platform:tenant-suspend"],
  security_admin: ["platform:policy-publish"],
  support_operator: ["tenant:document-read-support"],
};

type Actor = Readonly<{
  id: string;
  authenticated: boolean;
  active: boolean;
  platformRoles: readonly PlatformRole[];
  verifiedMfaAtMs: number | null;
}>;

type Resource =
  | Readonly<{ kind: "platform"; id: "platform" }>
  | Readonly<{ kind: "tenant"; tenantId: string; state: "active" | "suspended" }>
  | Readonly<{
      kind: "document";
      tenantId: string;
      documentId: string;
      status: "draft" | "published" | "archived";
      classification: "standard" | "restricted";
    }>;

type SupportGrant = Readonly<{
  id: string;
  actorId: string;
  tenantId: string;
  documentId: string;
  action: "tenant:document-read-support";
  ticketId: string;
  approvedBy: string;
  state: "ACTIVE" | "REVOKED";
  validFromMs: number;
  expiresAtMs: number;
}>;

type ChangeApproval = Readonly<{
  actorId: string;
  action: "platform:tenant-suspend" | "platform:policy-publish";
  scopeId: string; // tenantId or "platform".
  approvedBy: string;
  state: "APPROVED" | "REVOKED";
  expiresAtMs: number;
}>;

type Context = Readonly<{
  nowMs: number; // Server clock.
  supportTicketValid: boolean; // Verified from ticketing system.
}>;

type Decision =
  | { effect: "PERMIT"; basis: "platform-role" | "approved-change" | "support-grant" }
  | { effect: "DENY"; reason: string };

function freshMfa(atMs: number | null, nowMs: number, maxAgeMs: number): boolean {
  return atMs !== null && Number.isFinite(atMs) &&
    Number.isFinite(nowMs) && atMs <= nowMs && nowMs - atMs <= maxAgeMs;
}
```

`Actor` must come from verified IAM/session, `Resource` from the repository, and `SupportGrant` and `ChangeApproval` from authoritative stores. **TypeScript types do not validate runtime data.** If parsers, databases, or caches return wrong values, block before invoking policy.

### 7.2. Decision function: base role + scoped grant + context

```ts
function authorizePlatformRequest(
  actor: Actor | null,
  action: Action,
  resource: Resource,
  context: Context,
  grant: SupportGrant | null = null,
  approval: ChangeApproval | null = null,
): Decision {
  const deny = (reason: string): Decision => ({ effect: "DENY", reason });
  const now = context.nowMs;

  if (!actor?.authenticated || !actor.active || !Number.isFinite(now)) {
    return deny("INVALID_ACTOR_OR_CLOCK");
  }
  const hasRolePermission = actor.platformRoles.some(role =>
    ROLE_PERMISSIONS[role]?.includes(action) === true
  );
  if (!hasRolePermission) return deny("PLATFORM_ACTION_NOT_GRANTED");

  // Allows listing metadata only; never implies permission to read tenant data.
  if (action === "platform:tenant-list") {
    if (resource.kind !== "platform") return deny("RESOURCE_TYPE_MISMATCH");
    return { effect: "PERMIT", basis: "platform-role" };
  }

  // Support: requires dedicated grant matching actor, tenant, document, action,
  // valid ticket, independent approval, and current time window.
  if (action === "tenant:document-read-support") {
    if (resource.kind !== "document") return deny("RESOURCE_TYPE_MISMATCH");
    if (resource.status === "archived") return deny("DOCUMENT_ARCHIVED");
    if (resource.classification !== "standard") {
      return deny("RESTRICTED_DATA_NEEDS_SEPARATE_POLICY");
    }
    if (!grant || !context.supportTicketValid ||
        grant.state !== "ACTIVE" || !grant.ticketId ||
        grant.actorId !== actor.id || grant.approvedBy === actor.id ||
        grant.tenantId !== resource.tenantId ||
        grant.documentId !== resource.documentId ||
        grant.action !== action ||
        !Number.isFinite(grant.validFromMs) ||
        !Number.isFinite(grant.expiresAtMs) ||
        now < grant.validFromMs || now >= grant.expiresAtMs) {
      return deny("NO_VALID_SCOPED_SUPPORT_GRANT");
    }
    if (!freshMfa(actor.verifiedMfaAtMs, now, 10 * 60_000)) {
      return deny("FRESH_MFA_REQUIRED");
    }
    return { effect: "PERMIT", basis: "support-grant" };
  }

  // Platform control plane: base permission alone is not enough for writes.
  if (action === "platform:tenant-suspend" ||
      action === "platform:policy-publish") {
    const scopeId = action === "platform:tenant-suspend"
      ? resource.kind === "tenant" ? resource.tenantId : null
      : resource.kind === "platform" ? "platform" : null;
    if (!scopeId) return deny("RESOURCE_TYPE_MISMATCH");

    if (action === "platform:tenant-suspend" &&
        resource.kind === "tenant" && resource.state !== "active") {
      return deny("TENANT_NOT_ACTIVE");
    }
    if (!approval || approval.state !== "APPROVED" ||
        approval.actorId !== actor.id || approval.approvedBy === actor.id ||
        approval.action !== action || approval.scopeId !== scopeId ||
        !Number.isFinite(approval.expiresAtMs) ||
        now >= approval.expiresAtMs) {
      return deny("INDEPENDENT_APPROVAL_REQUIRED");
    }
    if (!freshMfa(actor.verifiedMfaAtMs, now, 5 * 60_000)) {
      return deny("FRESH_MFA_REQUIRED");
    }
    return { effect: "PERMIT", basis: "approved-change" };
  }

  return deny("UNKNOWN_ACTION");
}
```

**How to read this:** `platform_operator` lacks `tenant:document-read-support`. `support_operator` holds the base permission to **be considered** for reading data, yet receives Permit only when a matching, valid grant exists. `security_admin` has permission to publish policies yet still needs independent approval and fresh MFA.

**Example limitations:** `supportTicketValid` must be **server-verified from the ticket linked to the grant**, never taken from headers/body. Approvals must verify that the approver is authorized, plus ticket, version, target, and revocation state; not just a boolean. Illustrative code does not handle all deny rules, special classifications, legal holds, exports, or consistency checks if the grant changes mid-commit.

### 7.3. Example: support grant covers only a single document

```ts
const now = Date.parse("2026-11-28T03:05:00Z");
const binh: Actor = {
  id: "usr_binh", authenticated: true, active: true,
  platformRoles: ["support_operator"],
  verifiedMfaAtMs: now - 60_000,
};
const doc: Resource = {
  kind: "document", tenantId: "T1", documentId: "DOC-42",
  status: "draft", classification: "standard",
};
const grant: SupportGrant = {
  id: "SG-52", actorId: "usr_binh", tenantId: "T1",
  documentId: "DOC-42", action: "tenant:document-read-support",
  ticketId: "SUP-2042", approvedBy: "usr_an", state: "ACTIVE",
  validFromMs: now - 5 * 60_000,
  expiresAtMs: now + 10 * 60_000,
};

authorizePlatformRequest(binh, "tenant:document-read-support",
  doc, { nowMs: now, supportTicketValid: true }, grant);
// PERMIT: role + matching tenant/document + ticket + grant + MFA.

authorizePlatformRequest(binh, "tenant:document-read-support",
  { ...doc, tenantId: "T2" },
  { nowMs: now, supportTicketValid: true }, grant);
// DENY: NO_VALID_SCOPED_SUPPORT_GRANT due to wrong tenant.

authorizePlatformRequest(binh, "tenant:document-read-support",
  { ...doc, documentId: "DOC-99" },
  { nowMs: now, supportTicketValid: true }, grant);
// DENY: NO_VALID_SCOPED_SUPPORT_GRANT due to wrong document.

authorizePlatformRequest(binh, "platform:tenant-suspend",
  { kind: "tenant", tenantId: "T1", state: "active" },
  { nowMs: now, supportTicketValid: true });
// DENY: PLATFORM_ACTION_NOT_GRANTED.

authorizePlatformRequest(binh, "tenant:document-read-support",
  doc, { nowMs: now, supportTicketValid: true },
  { ...grant, state: "REVOKED" });
// DENY: NO_VALID_SCOPED_SUPPORT_GRANT.
```

If someone is already a legitimate member of `T1`, normal tenant API paths must enforce tenant RBAC/ABAC/ACLs. Never silently add support operators into tenants or attach `isPlatformAdmin=true` to tenant principals as a way to bypass these controls.

## 8. Server-side PEP: each endpoint uses an exact action

### 8.1. Control plane admin endpoint

```ts
// Pseudocode: requireAuth, identity, tenants, approvals, audit provided by app.
app.post("/platform/tenants/:tenantId/suspend", requireAuth,
  async (req, res) => {
    try {
      const actor = await identity.currentVerifiedPlatformActor(req.auth);
      const target = await tenants.loadVerified(req.params.tenantId);
      if (!target) return res.sendStatus(404);

      const approval = await approvals.currentFor(
        actor?.id, "platform:tenant-suspend", target.tenantId
      );
      const decision = authorizePlatformRequest(
        actor, "platform:tenant-suspend",
        { kind: "tenant", tenantId: target.tenantId, state: target.state },
        { nowMs: Date.now(), supportTicketValid: false },
        null, approval
      );
      await audit.recordAdminDecision(actor?.id, target.tenantId, decision);
      if (decision.effect !== "PERMIT") return res.sendStatus(403);

      // Conditional write: tenant/version/approval fence/idempotency.
      const applied = await tenants.suspendConditionally(target, approval);
      if (!applied) return res.sendStatus(409);
      return res.sendStatus(204);
    } catch (err) {
      reportPolicyFailure(err);
      return res.sendStatus(503);
    }
  });
```

`suspendConditionally` must enforce consistency conditions at commit time; approval or actor permissions may be revoked after precheck. This is **integration pseudocode**, not a standalone runnable service.

### 8.2. Support endpoint reading only approved data

```ts
// Pseudocode: separate support path from ordinary tenant APIs.
app.get("/platform/support/tenants/:tenantId/documents/:documentId",
  requireAuth, async (req, res) => {
    try {
      const actor = await identity.currentVerifiedPlatformActor(req.auth);
      const doc = await documents.findWithinTenant(
        req.params.tenantId, req.params.documentId
      );
      if (!doc) return res.sendStatus(404);

      const grant = await supportGrants.currentFor(
        actor?.id, doc.tenantId, doc.id, "tenant:document-read-support"
      );
      const context: Context = {
        nowMs: Date.now(),
        supportTicketValid: await supportTickets.isCurrentApproved(grant),
      };
      const decision = authorizePlatformRequest(
        actor, "tenant:document-read-support",
        { kind: "document", tenantId: doc.tenantId, documentId: doc.id,
          status: doc.status, classification: doc.classification },
        context, grant
      );
      await audit.recordSupportRead(actor?.id, doc.id, decision);
      if (decision.effect !== "PERMIT") return res.sendStatus(403);

      // Return only permitted fields; never expose full entity.
      return res.json(serializeApprovedSupportFields(doc));
    } catch (err) {
      reportPolicyFailure(err);
      return res.sendStatus(503);
    }
  });
```

This route **does not grant** `document:update`, `document:export`, or permission to read `DOC-99`. Even when allowed to read `DOC-42`, field-level policy may require redacting personal emails, secrets, restricted data, or unnecessary identifiers.

**Audit note:** For sensitive read operations, if auditing is a mandatory obligation, persist it durably **before disclosing data**. For writes, a `503` returned **after the DB already committed** does not mean the action did not happen; proper transactions/outboxes, transaction statuses, and idempotency are needed.

### 8.3. Every execution path must verify tenant

| Execution path | Risk | Requirement |
| --- | --- | --- |
| REST/GraphQL/gRPC | One resolver forgets middleware | Exact action mapping, consistent PEP |
| Admin UI | Hiding buttons while API stays open | Server checks; UI only aids UX |
| Search/list | Leaking snippets/counts from other tenants | Scope-filtered queries and per-item checks |
| Bulk/export | One permit shared across whole list | Per-resource checks, separate export action |
| Background jobs | Running after grant expired | Re-evaluate or use scoped/expiring/revocable delegation |
| Cache/CDN | T1 response wrongly served to T2 | Partition keys, tenant, version, auth context |
| Object storage/signed URLs | Links still valid post-revocation | Derived resource policy, TTL/revocation |
| Backups, logs, analytics | Multi-tenant aggregated datasets | Separate ops permissions, masking, auditing |

## 9. Confused deputy and subtle cross-tenant paths

**Confused deputy** occurs when a service with broad technical privileges is exploited by a caller to perform operations the caller themselves is forbidden from doing. For example, a support API accepts `tenantId=T2` from the client and uses global database credentials to fetch documents while checking only `actor.isSupport=true`.

Mitigations:

1. Never use an `isPlatformAdmin` or `isSupport` flag as a final permit.
2. Preserve **real actor**, action, tenant/resource, and purpose/grant scope across the entire service chain.
3. Authenticate machine-to-machine identity and authorize the **original requester** when services act on behalf of users.
4. Never trust `X-Actor`, `X-Tenant`, or `X-Approved` headers from public clients.
5. Separate maintenance/migration credentials that can bypass RLS from normal API connections.

### 9.1. Derived data also falls under tenant isolation

Even when SQL tables enforce tenant filters, these paths can still leak:

- Search indices holding multiple tenants' documents where queries omit tenant filters.
- Caches keyed solely by `documentId` instead of tenant and permissions.
- Pre-signed download URLs issued before a support grant was revoked.
- Logs/traces storing raw payloads and displaying them unmasked on platform dashboards.
- Multi-tenant exports/reports downloaded via generic metadata endpoints.
- Events/queues carrying an `authorized=true` flag sent by a client or stale request.

**Tenant boundaries must span the entire data processing pipeline**, not just primary database tables.

### 9.2. Database roles differ from application permissions

A service account with privileges to query all tables does not mean users calling that service can view all records. Conversely, a platform admin with operational permissions does not get root credentials. Constrain DB privileges, guard queries, prevent injection, and protect derived data alongside service-level authorization checks.

## 10. Auditing, revocation, and consistency

### 10.1. Audit distinguishing actor, target tenant, and grant

```json
{
  "requestId": "req-730",
  "actorId": "usr_binh",
  "actorType": "platform_support",
  "action": "tenant:document-read-support",
  "targetTenantId": "T1",
  "targetResourceId": "DOC-42",
  "supportGrantId": "SG-52",
  "ticketId": "SUP-2042",
  "policyVersion": "platform-isolation-v3",
  "decision": "PERMIT",
  "enforcement": "READ_FILTERED_FIELDS"
}
```

Audit must record **who** acted, permission provenance, tenant/resource, policy/grant version, decision, and actual outcome. Never log tokens, passwords, ticket secrets, document content, or unnecessary personal data. Restrict log read/edit/delete permissions.

### 10.2. Caches and stale-permission windows

Authorization results can depend on:

```text
actorId + action + tenantId + resourceId
+ grantId/grantVersion + policyVersion
+ MFA/assurance + resourceVersion + expiresAt
```

Cached `PERMIT` entries must have TTLs/invalidations no longer than the shortest relevant validity window; when a grant is revoked **early**, invalidation, version fences, or live checks against the authoritative store are required. Roles in stale JWTs must never override newly effective permission updates.

### 10.3. TOCTOU and asynchronous operations

At `t1`, Binh receives a support grant for `DOC-42`. At `t2`, the grant is revoked or the document becomes `restricted`. At `t3`, a worker attempts to export a file. If policy requires revocation to take effect before `t3`, block the operation using re-evaluation, transactions, concurrency checks, or appropriate epoch fences.

`document:read` at `t1` does not grant `document:export` at `t3`. Those are two different actions. Systems must clearly state consistency guarantees and revocation latency bounds.

### 10.4. Monitoring anomalous platform admin behavior

Monitor wrong-tenant/document attempts, overly broad support grants, invalid MFA or approvals, unusual spikes in document reads, break-glass activations, impersonations, permits served from stale caches, and PDP/PIP failures. Raise alerts at appropriate thresholds, without ever widening permissions because a monitoring service failed.

## 11. Platform admin and tenant isolation test matrix

Do not assert only that the API returns `403`. For denied requests, verify **no document was returned, modified, exported, or saved out of scope**.

| Test case | Conditions | Result |
| --- | --- | --- |
| Platform operator views metadata | Has `platform:tenant-list` | **PERMIT** with allowed fields |
| Platform operator reads document | Lacks support permission/grant | **DENY** |
| Legitimate tenant suspend | Permission, independent approval, fresh MFA | **PERMIT** |
| Suspend without approval | Has role yet lacks approval | **DENY** |
| Suspend with expired MFA | Approval valid yet MFA stale | **DENY** |
| Support operator suspends tenant | Holds only support role | **DENY** |
| Security admin publishes policy | Valid permission, approval, version, MFA | **PERMIT** per policy |
| Security admin reads document | Holds only publish permission | **DENY** |
| Support reads exact granted document | T1, DOC-42, read, active grant | **PERMIT** with filtered fields |
| Support reads different tenant | Grant T1, requests T2 | **DENY** |
| Support reads different document | Grant DOC-42, requests DOC-99 | **DENY** |
| Support uses read grant to update/export | Lacks matching action | **DENY** |
| Support platform role removed | Grant exists yet role revoked | **DENY** |
| Self-approved grant | `approvedBy = actorId` | **DENY** |
| Expired grant | `now >= expiresAt` | **DENY** |
| Grant not yet active | `now < validFrom` | **DENY** |
| Revoked grant | State `REVOKED` | **DENY** |
| Ticket no longer valid | Grant active, ticket closed | **DENY** |
| Restricted document | Standard grant covers only standard | **DENY** |
| Expired support MFA | Valid role and grant yet stale MFA | **DENY** |
| Inactive actor | Stored role/grant still present | **DENY** |
| Token with stale role | Role revoked yet token unexpired | Never honor stale rights |
| Wrong resource kind | Suspend action on a document | **DENY** |
| Forged platform role | Body sends `isPlatformAdmin=true` | No effect on principal |
| Forged tenant | Client declares T1 for document actually in T2 | **DENY** |
| Query missing tenant filter | Looks up document solely by global ID | Integration test detects/blocks |
| REST/GraphQL mismatch | GraphQL resolver bypasses PEP | Integration test detects bypass |
| Multi-tenant bulk | List contains T1 and T2 | Zero out-of-scope items leaked/modified |
| Cache key missing tenant | T1 response served to T2 | Prevent leak; test keys and invalidation |
| DB role `BYPASSRLS` | Ordinary API uses bypass credentials | Test/config flags and rejects |
| Still-valid signed URL | Grant revoked yet download link works | Enforce artifact policy and revoke/TTL |
| Delayed worker run | Grant expires before worker executes | Never honor stale permit |
| Approval revoked before commit | Suspend in flight | Transaction/fence blocks unauthorized write |
| PDP/PIP timeout | Cannot verify role/grant | **Fail closed**, do not execute |
| Mandatory audit fails | Cannot persist evidence | Never commit against contract; durable audit |
| Unauthorized break-glass | Missing permission/expired/no justification | **DENY**, alert, and audit |
| Unauthorized impersonation | Support impersonates user without delegation | **DENY**, record real actor |

**Unit tests** verify role-permission mappings, approval scopes, expiration, and MFA. **Integration tests** must traverse HTTP/GraphQL, IAM, PDP/PIP, DB/RLS, search, caches, object storage, workers, and audits; verify both response bodies and real side-effect mutations.

### Case study

Binh has the `support_operator` role. An has the `platform_operator` role. Binh receives active grant `SG-52` to read `DOC-42` in `T1` for ticket `SUP-2042`, approved by an independent authority; Binh just completed MFA. `DOC-99` is in the same tenant yet outside the grant; `DOC-12` belongs to `T2`. An has permission to suspend tenants with sufficient approval and MFA, yet lacks support data permissions.

**Questions:** Can Binh (1) read DOC-42, (2) read DOC-99, (3) read DOC-12, (4) edit DOC-42, (5) suspend T1? Can An (6) read DOC-42 merely because An is a platform operator? What happens if grant SG-52 is revoked while Binh's session is still valid?

**Answers:** (1) **May PERMIT** when grant, ticket, classification, MFA, and read-field policy all pass. (2) **DENY** because wrong document. (3) **DENY** because wrong tenant. (4) **DENY** because a read grant does not include update. (5) **DENY** because the support role lacks the suspend action. (6) **DENY** because An only has a control-plane operational role. Once the grant is revoked, Binh loses read access per the revocation contract even though the login session remains valid; caches/workers must not honor stale permits beyond bounds.

## 12. Key takeaway

- **Platform admin does not mean superuser over tenant data.** The control plane, tenant control plane, and tenant data plane require distinct permissions.
- **Tenant isolation applies to platform staff as well.** Platform roles do not by default open read or edit access to customer contracts.
- **Support access, impersonation, and break-glass require separate policies** binding purpose, actor, tenant, resource, action, duration, approval, and audit.
- **RBAC supplies base permissions; ABAC and resource scope decide the final permit** based on current roles, tenant/document, classification, MFA, approvals, policies, and grants.
- **Isolation must span every data path:** APIs, search, caches, CDNs, exports, signed URLs, workers, logs, backups, and RLS.
- **Revocation, TOCTOU defenses, and negative tests are mandatory.** When permissions or policies cannot be verified, **deny by default / fail closed**.

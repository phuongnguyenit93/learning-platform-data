# Tenant context: establishing and maintaining trusted tenant context

An employee named Lan shares a single login account across two organizations: in tenant A, Lan is an `editor`; in tenant B, Lan only has the `viewer` role. When Lan calls the API to edit a document belonging to tenant B, the backend must not use the `editor` role from tenant A to grant permission. If the application merely reads a `tenantId` field sent by the browser and treats it as an authenticated tenant, an attacker can swap this value to probe or manipulate another organization's data.

**Tenant context** is the set of verified information describing **on behalf of which principal, within which tenant scope, and for which action on which resource a request is being processed**. It differs from a free-form `tenantId` variable in a header or URL. A trusted tenant context must be constructed at the server boundary, bound to the current identity and membership, and then propagated consistently across every permission check and data access point.

This lesson belongs to the **Tenant isolation** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. Its content builds on the **subject – action – resource – context** foundation, separating authentication from authorization, combining RBAC/ABAC and object permissions, server-side enforcement, policy management, auditing, and testing cross-tenant access vulnerabilities.

## 1. Learning objectives

After this lesson, you will be able to:

- Distinguish **requested tenant**, **authenticated identity**, **tenant principal**, **effective tenant**, **resource tenant**, and **trusted tenant context**.
- Explain why a tenant in a URL, subdomain, header, token claim, or session **does not automatically prove access permission**.
- Design a workflow to determine tenant context from verified identity, active membership, and tenant selection policy.
- Represent tenant context in code as a validated, request-immutable object rather than an easily overwritten string.
- Simultaneously verify **subject/action/resource/context**, without substituting "correct tenant" for per-object permissions and ACLs.
- Propagate tenant context accurately across REST, GraphQL, RPC, messages/queues, background jobs, PostgreSQL/RLS, caches, search, object storage, and audit logs.
- Detect and remediate tenant confusion, cross-tenant BOLA/IDOR, confused deputy, context leakage, stale membership, TOCTOU, and fail-open flaws.
- Design negative tests, invariants, operational observability, and tenant isolation review workflows.

## 2. Easily confused concepts

| Concept | Example | What it proves or represents |
| --- | --- | --- |
| **Authenticated identity** | `issuer-1/sub-17` | Who is using a verified credential |
| **Internal account** | `account-17` | User record mapped from the identity |
| **Requested tenant** | `tenant-B` in URL | Client wants to operate in tenant B |
| **Tenant principal** | `tp-B-17` | Status of `account-17` within tenant B, with membership/roles/grants |
| **Effective tenant** | `tenant-B` after validation | Tenant scope accepted by the server for this request |
| **Resource tenant** | `document.tenant_id=tenant-B` from DB | Organization owning the specific object |
| **Tenant context** | `{actor, principal, tenant, provenance, version}` | Server-verified context for downstream use |
| **Authorization decision** | `PERMIT` for `document:read` on D42 | Policy result for the exact subject, action, and resource |

Example of Lan having one account yet two tenant principals:

```text
account: account-17 (Lan)
identity: issuer-idp-1 / subject-17

tenant-A:
  tenantPrincipal = tp-A-17
  membership = ACTIVE
  roles = [editor]

tenant-B:
  tenantPrincipal = tp-B-17
  membership = ACTIVE
  roles = [viewer]
```

When a request enters B, only roles and grants matching **`tp-B-17`** are considered. Do not create a combined `roles=["editor","viewer"]` set on the account and apply it across every tenant.

### Tenant context is not an authorization decision

A valid context may state "Lan is an active member of tenant B." Yet Lan may still **not be allowed** to delete `doc-B-9` because the `viewer` role lacks `document:delete`. Two separate questions apply:

1. **Tenant resolution:** Who is acting, and in which permitted tenant?
2. **Action/object authorization:** Does that principal have permission to perform the action on the specific object under current conditions?

## 3. Tenant context in the subject – action – resource – context model

```text
subject:
  actorId = account-17
  tenantPrincipalId = tp-B-17
  membership = ACTIVE
  tenantScopedRoles = [viewer]

action:
  document:read

resource:
  id = doc-B-9
  type = document
  tenantId = tenant-B
  ownerPrincipalId = tp-B-24
  classification = INTERNAL

context:
  effectiveTenantId = tenant-B
  authenticationStrength = password+mfa
  policyVersion = tenant-policy-v12
  requestId = req-731
```

An illustrative policy:

```text
PERMIT document:read only when:
  actor identity is authenticated;
  tenant principal is active in tenant-B;
  effectiveTenantId == resource.tenantId;
  principal has document:read permission in B;
  principal has valid owner/ACL/visibility relation on doc-B-9;
  classification and context are both satisfied;
  no blocking deny or unfulfilled obligation exists.
```

**Tenant equality is a necessary condition in standard isolation models, not a sufficient condition.** A document residing in the same tenant does not automatically allow every member to read private documents.

## 4. Where clients may propose a tenant

Many applications accept a tenant in multiple locations:

| Location | Example | Proper handling |
| --- | --- | --- |
| URL path | `/tenants/tenant-B/documents` | Only a **requested tenant**; must verify membership |
| Subdomain | `tenant-b.example.test` | Look up governed domain–tenant mapping, then verify principal |
| Header | `X-Tenant-ID: tenant-B` | Do not trust client-written headers |
| Request body | `{"tenantId":"tenant-B"}` | Use as a business parameter if allowed, never as proof of permission |
| Session tenant selection | `activeTenant=tenant-B` | Must verify membership on select/switch and per SLA on subsequent requests |
| Access token claim | `tenant_id=tenant-B` | Verify signature, issuer/audience, scope, freshness, semantics, and related permissions |
| Internal service metadata | `tenant-context: ...` | Accept only over channels where caller is authenticated and authorized to forward it |
| Resource record | `doc.tenant_id=tenant-B` | Authoritative source for the object's tenant; not chosen by caller |

In particular, a validly signed JWT may contain `tenant_id`, but that claim **does not by itself prove membership is still active** or that the actor has permission on the object. Some systems treat tokens as permission snapshots within their lifetime; if so, revocation windows and mechanisms to restrict stale tokens must be clearly specified.

### Tenant conflicts across sources

```http
GET /api/tenants/tenant-B/documents/doc-B-9
Authorization: Bearer <signed-token-associated-with-tenant-A>
X-Tenant-ID: tenant-C
```

Never pick a tenant arbitrarily by a rule like "header overrides token" without an explicit contract. The server must clearly define **which source represents the requested tenant**, which sources only describe identity/scope, when tenant switching is allowed, and when conflicts must be rejected.

## 5. Tenant resolution: the process of forming trusted context

```mermaid
flowchart TD
    A["HTTP/RPC request"] --> B["Authentication: verify credential, issuer, audience"]
    B --> C["Map identity to account/actor"]
    C --> D["Parse requested tenant per route/domain contract"]
    D --> E["Look up active tenant from authoritative store"]
    E --> F["Look up tenant principal + current membership"]
    F --> G{"Actor belongs to requested tenant?"}
    G -- "No" --> X["Deny/NotFound, no side effects"]
    G -- "Yes" --> H["Create immutable TrustedTenantContext"]
    H --> I["Load resource within right tenant"]
    I --> J["PEP/PDP: action + object + context"]
    J --> K{"Valid Permit?"}
    K -- "No/error" --> X
    K -- "Yes" --> L["Execute conditionally + audit"]
```

The sequence may vary if a route carries only an object ID and the object's tenant must be fetched from a secure locator. Even then, the system must **prove the actor has permission in that tenant before emitting data** and never treat a client-forged tenant value as trusted evidence.

### Steps for a typical request

1. **Authentication:** verify credential/session/token for valid issuer, audience, expiration, and status per contract.
2. **Identity mapping:** link the verified `(issuer, subject)` to an internal account/principal; do not use unverified email as a unique identifier key.
3. **Tenant intent:** parse the client-requested tenant per the designed route/domain or context.
4. **Tenant lookup:** confirm the tenant exists and has an eligible status; do not return unauthorized metadata.
5. **Membership/tenant principal:** find the actor's active principal in the tenant; check permission to select the tenant, account status, and membership.
6. **Context construction:** construct a context object that only the server can produce after the steps above.
7. **Resource authorization:** load the tenant-scoped object and query the PDP/PEP with the right action/resource/context.
8. **Enforcement:** verify state/version conditions, obligations, and side effects on the server.

### Default tenant selection: do not infer from highest role

If an actor belongs to multiple tenants, the application may remember the currently selected tenant in the session or require callers to specify the tenant in the URL. **Never automatically pick the "most recent" tenant from cache when the request specifies another tenant**, and never pick a tenant where the user has an admin role for every endpoint. If the tenant is ambiguous and there is no trusted default-tenant contract, prompt to choose a tenant or reject the request; never fall back to a system-wide tenant.

## 6. Designing a trusted TenantContext object

One way to reduce coding mistakes is to **separate the requested tenant string from the trusted context**, allowing only a constructor/tenant resolver to create validated contexts.

```ts
// Illustrative TypeScript: branding helps catch type mix-ups at compile time,
// but is not a runtime security mechanism.
declare const trustedContextBrand: unique symbol;

type TrustedTenantContext = Readonly<{
  actorId: string;
  tenantId: string;
  tenantPrincipalId: string;
  membershipVersion: number;
  identityIssuer: string;
  authnSessionId: string;
  requestId: string;
  [trustedContextBrand]: true;
}>;

type RequestedTenant = {
  requestedTenantId: string;
};

// Call only after authentication and membership have been verified.
async function resolveTrustedTenantContext(
  actor: VerifiedActor,
  requested: RequestedTenant,
  requestId: string
): Promise<TrustedTenantContext> {
  const tenantId = parseTenantId(requested.requestedTenantId);
  const membership = await membershipStore.findActiveForActor({
    actorId: actor.id,
    tenantId
  });
  if (!membership) throw new ForbiddenError();

  return Object.freeze({
    actorId: actor.id,
    tenantId,
    tenantPrincipalId: membership.principalId,
    membershipVersion: membership.version,
    identityIssuer: actor.issuer,
    authnSessionId: actor.sessionId,
    requestId,
    [trustedContextBrand]: true as const
  });
}
```

**Understand the limitations:** `unique symbol` and `Object.freeze` are tools to prevent mistakes in code; they **do not protect against malicious code in the same process**. Security relies on authenticated actors, authoritative stores, correct policies, and a boundary where only trusted components create/use the context. Distributed systems need context protected in transit, not merely a TypeScript brand.

### Carry only what is necessary

It is unnecessary to copy all roles, ACLs, PII, emails, and JWTs into the context. One can store just the principal/tenant along with a version and load current permissions when needed. The more snapshotted permissions embedded in the context, the stricter the freshness and revocation strategy must be.

## 7. Distinguishing actor, tenant principal, and effective subject

A request may involve multiple identities:

| Concept | Example | Why it matters |
| --- | --- | --- |
| **Actor** | User Lan `account-17` | Who actually initiated the request |
| **Tenant principal** | `tp-B-17` | Lan's standing within tenant B |
| **Executor** | `export-worker` | Service identity executing the job |
| **Initiator** | Lan requesting export | Who benefits from / initiated the action |
| **Effective subject** | Delegated permissions with specific scope | Which permissions are used in the decision |
| **Delegation evidence** | Time-bound/scoped grant | Why the executor is allowed to act on behalf of the initiator |

In ordinary synchronous requests, the actor and tenant principal are directly linked. With background jobs or impersonation, they may differ. **Never replace the user with a service admin** merely because execution moves to a worker.

### Classic confused deputy

A worker has DB credentials capable of viewing all tenants to run internal jobs. A client sends:

```json
{
  "jobType": "export",
  "tenantId": "tenant-B",
  "requestedBy": "admin"
}
```

If the worker trusts the payload and exports tenant B, it exercises service privileges in place of the caller's permissions. Jobs must be created from authenticated APIs, storing the approved initiator/effective tenant/scope, protecting message integrity, and having the worker re-verify current conditions per policy.

## 8. Tenant switching: one account, multiple organizations

A user may select "Switch to organization B" in the UI. That action **is not privilege escalation**, but a request for the server to change the **working context**.

```text
Lan logged in with account-17.

In tenant A:
  principal = tp-A-17
  roles = [editor]

Selecting tenant B:
  server verifies active membership in B
  principal = tp-B-17
  roles = [viewer]
```

Dangerous bug:

```ts
// WRONG: retaining A's roles when switching tenants.
session.activeTenantId = req.body.tenantId;
// session.roles is still ["editor"] from tenant A.
```

Right approach: resolve **principal/roles/grants for tenant B**, update the verified context, refresh tenant-scoped caches, and never reuse tenant A's `PERMIT` decisions or UI state.

### Proper tenant switching flow

1. Actor is authenticated.
2. Server verifies active membership in B.
3. If the session stores an active tenant, select B via a server-controlled operation with CSRF protection when using cookies.
4. Refresh B's tenant principal and entitlement version.
5. Invalidate tenant A's request-scoped caches and query state.
6. Subsequent requests sending tenant B are **verified per contract**, not merely trusted via client flags.
7. Each resource/API must still verify action and object-level policies.

A token bound strictly to tenant A may **not be usable in B** even if the account holds membership in B. In that case, a new token/session with appropriate audience/scope or a pre-designed tenant selection mechanism is required; never mutate JWT claims on the frontend.

## 9. Trusted sources for tenant context

| Data | Authoritative source | Do not trust |
| --- | --- | --- |
| Identity subject | Verified IdP/session | `userId` in body |
| Identity → account mapping | Internal identity link table | Matching or unverified email |
| Membership in tenant | Versioned membership service/DB | Same-named role in another tenant |
| Tenant role/permission | Role assignment for exact principal/tenant | Self-declared `roles=["admin"]` |
| Resource's tenant | Resource DB/canonical registry | Client-written `tenantId` on object |
| Child object's parent tenant | Constrained DB relationship | Forged `projectId` in JSON |
| Tenant status | Verified tenant registry | Client-supplied `tenantActive=true` flag |
| Delegation scope | Signed/verified grant or trusted DB | Arbitrary `X-On-Behalf-Of` header |

When receiving trusted context from **an internal gateway**, downstream must authenticate the gateway/service identity and ensure the gateway strips spoofed headers from clients. Audience-bound tokens, mTLS, and protected hop-level metadata can be used. **Never treat a request coming from an internal network as proof of a trusted tenant context.**

## 10. Context propagation: keeping the right tenant across layers

```mermaid
flowchart TD
    U["User / OAuth session"] --> G["Authenticating Gateway"]
    G --> API["API: resolve trusted tenant principal"]
    API --> PEP["PEP/PDP: action + object + tenant"]
    PEP --> DB["DB: tenant-scoped query / RLS"]
    PEP --> CACHE["Cache: tenant + principal + scope key"]
    PEP --> SEARCH["Search index: tenant + object predicates"]
    API --> OUTBOX["Outbox: verified actor/tenant/scope"]
    OUTBOX --> QUEUE["Queue"]
    QUEUE --> WORKER["Worker: verify message + re-authorize"]
    WORKER --> STORE["Private artifact storage"]
    STORE --> DOWNLOAD["Download PEP: verify exact tenant/user"]
    API --> AUDIT["Audit: actor, tenant, action, outcome"]
```

**Principle:** tenant context must be passed across calls with **trusted provenance**, not "re-guessed" from an arbitrary parameter at every layer. Each downstream component must receive the minimal required data and enforce controls according to its responsibility.

### Request-scoped context instead of global mutable state

Unsafe:

```ts
// WRONG in a server application handling concurrent requests.
let currentTenantId: string;
app.use((req, res, next) => {
  currentTenantId = req.params.tenantId;
  next();
});
```

Two concurrent requests from tenants A and B can overwrite the global variable; A's query running later may read tenant B. Use **explicit** parameters or framework-provided request-local context with isolation guarantees. If using `AsyncLocalStorage`, understand propagation boundaries and background tasks, and never let request data outlive the request lifecycle.

## 11. SQL schema to protect tenant boundaries

A concise PostgreSQL model:

```sql
CREATE TABLE tenants (
  id UUID PRIMARY KEY,
  status TEXT NOT NULL CHECK
    (status IN ('ACTIVE', 'SUSPENDED', 'CLOSED'))
);

CREATE TABLE accounts (
  id UUID PRIMARY KEY,
  status TEXT NOT NULL CHECK
    (status IN ('ACTIVE', 'DISABLED'))
);

CREATE TABLE tenant_principals (
  tenant_id UUID NOT NULL REFERENCES tenants(id),
  principal_id UUID NOT NULL,
  account_id UUID NOT NULL REFERENCES accounts(id),
  status TEXT NOT NULL CHECK
    (status IN ('ACTIVE', 'SUSPENDED', 'REVOKED')),
  entitlement_version BIGINT NOT NULL DEFAULT 1,
  PRIMARY KEY (tenant_id, principal_id),
  UNIQUE (tenant_id, account_id)
);

CREATE TABLE projects (
  tenant_id UUID NOT NULL REFERENCES tenants(id),
  id UUID NOT NULL,
  name TEXT NOT NULL,
  PRIMARY KEY (tenant_id, id)
);

CREATE TABLE documents (
  tenant_id UUID NOT NULL,
  id UUID NOT NULL,
  project_id UUID NOT NULL,
  owner_principal_id UUID NOT NULL,
  state TEXT NOT NULL,
  title TEXT NOT NULL,
  version BIGINT NOT NULL DEFAULT 1,
  PRIMARY KEY (tenant_id, id),
  FOREIGN KEY (tenant_id, project_id)
    REFERENCES projects (tenant_id, id),
  FOREIGN KEY (tenant_id, owner_principal_id)
    REFERENCES tenant_principals (tenant_id, principal_id)
);
```

**The core is tenant-based composite keys.** The foreign key `(tenant_id, project_id)` prevents a tenant A document from pointing to a tenant B project. Likewise, the owner principal must belong to the same tenant. This is **defense in depth at the data layer**; it does not replace checking whether the actor has permission to edit or read the document.

The schema omits full identity links, role assignments, ACLs, audit logs, lifecycle tables, and indexes. If the system supports external/cross-tenant sharing, model **guest principals or approved grants**, rather than simply dropping composite constraints to allow arbitrary cross-pointing IDs.

### Queries must never make the tenant optional

Unsafe:

```sql
-- WRONG: missing tenant predicate; IDs may collide across tenants.
SELECT * FROM documents WHERE id = :document_id;

-- WRONG: NULL tenant can turn into a system-wide query.
SELECT * FROM documents
WHERE (:tenant_id IS NULL OR tenant_id = :tenant_id);
```

Right approach:

```sql
SELECT id, title, state, owner_principal_id, version
FROM documents
WHERE tenant_id = :effective_tenant_id
  AND id = :document_id;
```

`:effective_tenant_id` must come from the **trusted tenant context**, not a query string or an unverified global value.

## 12. Object authorization within an established tenant

Once the PEP has tenant A's context, it must still check **permission on the exact object**.

```http
PATCH /api/tenants/tenant-A/documents/doc-A-42
Authorization: Bearer <token>
```

Flow:

1. Authenticate actor → `account-17`.
2. Resolve context → `tenant=A`, `principal=tp-A-17`.
3. Load `doc-A-42` by `(tenant A, document ID)` from DB.
4. PEP queries PDP for `subject=tp-A-17`, `action=document:update`, `resource=doc-A-42`, and context.
5. PDP combines `editor` role in A, owner/ACL, state, classification, and request conditions.
6. Only when a valid Permit is returned and obligations can be met does the server update with tenant/version/state predicates.

If a user swaps `documentId` for a private document belonging to another principal **within the same tenant**, tenant verification may pass, yet object-level authorization must Deny. That is an **intra-tenant BOLA/IDOR** flaw, distinct from cross-tenant access.

### Do not trust object tenant from the body

```json
{
  "title": "New draft",
  "tenantId": "tenant-A",
  "ownerPrincipalId": "tp-A-17",
  "state": "DRAFT"
}
```

This body does not prove the object actually belongs to A or is owned by Lan. For standard `document:update`, accept only allowed fields (such as `title`); do not let clients alter tenant/owner/state/ACL without dedicated actions. The server loads current metadata from the DB/PIP before evaluation.

## 13. Tenant context and role/permission-based access

RBAC in SaaS should generally use **tenant-scoped role assignments**:

```text
RoleAssignment(tenant, tenantPrincipal, role)

(tenant-A, tp-A-17, editor)
(tenant-B, tp-B-17, viewer)
```

A role query must bind properly:

```sql
SELECT DISTINCT rp.permission_code
FROM tenant_principals AS tp
JOIN role_assignments AS ra
  ON ra.tenant_id = tp.tenant_id
 AND ra.principal_id = tp.principal_id
JOIN tenant_roles AS r
  ON r.tenant_id = ra.tenant_id
 AND r.id = ra.role_id
JOIN role_permissions AS rp
  ON rp.tenant_id = r.tenant_id
 AND rp.role_id = r.id
WHERE tp.tenant_id = :effective_tenant_id
  AND tp.principal_id = :tenant_principal_id
  AND tp.status = 'ACTIVE'
  AND ra.status = 'ACTIVE'
  AND r.status = 'ACTIVE';
```

Table names `role_assignments`, `tenant_roles`, and `role_permissions` are illustrative; define the actual schema accordingly. Results are only **candidate permissions**. A `document:read` permission does not prove permission to read every document in the same tenant: owner/ACL, classification, and ABAC conditions are still required.

### Same role code, different effective permissions

Tenant A may define `editor` as containing `document:export`, while tenant B defines `editor` as containing only `document:update`. Do not compare permissions merely by role code string from a token/session. You must know the **role identifier, permission definitions, and tenant scope**, especially if global role templates and per-tenant overrides exist.

## 14. Tenant context in a TypeScript API

A sample controller with explicit context:

```ts
async function updateDocument(req: Request, res: Response) {
  const actor = authentication.requireVerifiedActor(req);
  const context = await resolveTrustedTenantContext(
    actor,
    { requestedTenantId: req.params.tenantId },
    req.id
  );

  const documentId = parseDocumentId(req.params.documentId);
  const input = validateEditableDocumentFields(req.body);

  const resource = await documents.findOne({
    tenantId: context.tenantId,
    documentId
  });
  if (!resource) throw new NotFoundError();

  // PEP/PDP must check action, object, ABAC, and tenant thoroughly.
  const rawDecision: unknown = await authorization.evaluate({
    subject: {
      accountId: context.actorId,
      tenantPrincipalId: context.tenantPrincipalId,
      tenantId: context.tenantId
    },
    action: "document:update",
    resource: {
      type: "document",
      id: resource.id,
      tenantId: resource.tenantId,
      ownerPrincipalId: resource.ownerPrincipalId,
      state: resource.state,
      version: resource.version
    },
    context: {
      requestId: context.requestId,
      membershipVersion: context.membershipVersion
    }
  });
  const decision = parseValidatedDecision(rawDecision);
  if (decision.effect !== "PERMIT") throw new ForbiddenError();

  await obligations.ensureSupported(decision.obligations);
  const updated = await documents.updateIfCurrent({
    tenantId: context.tenantId,
    documentId,
    expectedVersion: resource.version,
    expectedState: "DRAFT",
    principalId: context.tenantPrincipalId,
    fields: input
  });
  if (!updated) throw new ConflictError();

  // If audit is a mandatory obligation: write atomically/outbox in transaction.
  return res.status(200).json({ id: updated.id, version: updated.version });
}
```

**This is illustrative code**, not a complete framework. Production must ensure `authorization.evaluate` fails closed on timeouts or malformed responses; `decision.obligations` are not ignored; and `updateIfCurrent` binds the exact tenant and conditions at commit time. If permissions change in another membership/ACL table, the document's `expectedVersion` **is not sufficient** to guarantee permissions remain valid; transaction/version fencing or re-evaluation under a consistency contract is required.

### Do not "update" context to another tenant deep inside a service

A downstream service should receive `TrustedTenantContext` or a specifically scoped authorization context object, rather than exposing an arbitrary `setCurrentTenant(id)` API. If a use case genuinely needs a tenant transfer (e.g., migrating between organizations), that is a **special action** requiring explicit policy, audit, and workflow; never just mutate a `tenantId` property and keep running.

## 15. PostgreSQL Row-Level Security and tenant context

**Row-Level Security (RLS)** allows PostgreSQL to enforce permission conditions on table rows. It is useful as **defense in depth**: even if a query omits `WHERE tenant_id`, RLS can prevent wrong-tenant access if configured properly with the right DB role.

### Tenant isolation policy template

```sql
ALTER TABLE documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE documents FORCE ROW LEVEL SECURITY;

CREATE POLICY documents_tenant_isolation
ON documents
FOR ALL
TO app_runtime
USING (
  tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
)
WITH CHECK (
  tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
);
```

This policy is a **tenant-level restriction example**. It does not tell whether the principal has the `document:read` role, an object ACL, or which state/fields may be edited. `USING` restricts which rows are visible/operable under the policy; `WITH CHECK` guards new data after INSERT/UPDATE to match the tenant. Separate policies per operation and application role may be needed in a real system.

### Setting context per transaction

```sql
BEGIN;

-- Only after backend has authenticated actor and verified tenant membership.
SELECT set_config('app.tenant_id', :verified_tenant_id, true);

SELECT id, title
FROM documents
WHERE id = :document_id;

COMMIT;
```

The `true` argument in `set_config` means the value is set **for the scope of the transaction**. When using a connection pool, set tenant context in the **same transaction** as the protected queries, rather than setting session variables arbitrarily and letting connections be reused by other requests.

### What RLS does not solve by itself

- `current_setting` is an application-set configuration variable; it **does not verify the actor has membership in that tenant**. If code or SQL injection allows setting arbitrary tenants, using a GUC for RLS alone is not a complete isolation boundary.
- Superusers, roles with `BYPASSRLS`, and special owner/execution contexts can bypass policies. `FORCE ROW LEVEL SECURITY` does not subject superusers or `BYPASSRLS` to policies.
- An `app_runtime` service must not use DB credentials with bypass privileges just for "easier debugging."
- Tables such as `role_assignments`, `document_acl`, event stores, or search indices also need protection, not just `documents`.
- Privileged functions/views, `SECURITY DEFINER`, background maintenance, and analytics queries require separate review.
- Tenant-level RLS **does not replace object-level authorization** for private documents within the same tenant.

**Do not treat RLS as license to skip API PEP/PDP checks**, and do not treat application-level filters as a reason to drop enforceable DB constraints.

## 16. Connection pooling and tenant context leakage

A connection pool can reuse the same connection:

```text
Request A:
  connection #7
  SET app.tenant_id = 'A'
  SELECT ...
  release connection

Request B:
  connection #7
  forgets to update app.tenant_id
  SELECT ...
  accidentally sees context A
```

If session-level `SET` is used without proper reset, this causes **tenant context leakage**. A better approach is transaction-local configuration, plus:

1. Every protected operation begins with **trusted tenant resolution**.
2. The transaction binds the tenant context once from the validated value.
3. Queries execute on the **same connection/transaction**.
4. The connection returns to the pool after commit/rollback; do not hold tenant in global state.
5. Queries lacking context must fail safely, never falling back to a default tenant.
6. Test interleaved A/B requests on a small pool size to detect leaked data.

### ORMs can also lose context

An ORM may fire lazy queries outside the transaction where tenant was set, or run relation loaders on a different connection. Check transaction propagation, connection pinning, raw SQL escape hatches, and shared repository methods. If attaching tenant predicates in ORM middleware, the middleware must also handle nested relations, aggregates, raw queries, `updateMany`, and ID-only bypass methods.

**Do not rely on a global `currentTenant` variable** when the server handles concurrent requests. Use explicit arguments or framework-guaranteed request-scoped contexts.

## 17. Caching and context keys

A list response for tenant A may be cached. If the key relies only on `userId` or `path`, tenant B risks receiving A's results:

```text
Wrong:
  cache["documents:page1"] = itemsFromTenantA
  cache["account-17:canExport"] = true

Better scoping:
  account + tenantPrincipal + tenant + action
  + resource/query/filter + policyVersion + entitlementVersion
```

Specific key design depends on the data. You need:

- **Tenant namespace** for object caches, collection caches, rate-limiter state where meaningful, and session entitlements.
- **Principal/action/object scope** for cached authorizations; never cache a tenant-wide `PERMIT` and apply it to private documents.
- **Policy/role/ACL versions** or invalidation mechanisms when permissions change.
- **Field-level projection** appropriate for the user: never reuse a response containing sensitive fields for another user.
- **Aligned TTL and revocation SLA**, especially after membership removal or role downgrade.
- **CDN/HTTP caching**: responses containing user/tenant-specific data must not default to public/shared caching.

### Cache is not an authoritative permission source

A prior `PERMIT` is not proof that a role/membership is still active. When the cache fails, expires, or has insufficient keys, **re-evaluate** against the authoritative source; never fall back to "allow all."

## 18. Tenant-scoped search, collections, counts, and analytics

A `GET /tenants/A/documents` API must filter by **tenant first**, yet typically must also filter by owner/ACL/classification:

```sql
SELECT d.id, d.title, d.state, d.created_at
FROM documents AS d
WHERE d.tenant_id = :effective_tenant_id
  AND d.deleted_at IS NULL
  AND d.classification_rank <= :verified_clearance
  AND (
    d.owner_principal_id = :tenant_principal_id
    OR EXISTS (
      SELECT 1
      FROM document_acl AS a
      WHERE a.tenant_id = d.tenant_id
        AND a.document_id = d.id
        AND a.principal_id = :tenant_principal_id
        AND a.permission_code = 'document:read'
        AND a.status = 'ACTIVE'
    )
  )
ORDER BY d.created_at DESC, d.id DESC
LIMIT :page_size;
```

**This is an illustrative predicate**: it does not include tenant-wide roles, grant expiration, deny rules, membership status, or complex ABAC conditions. Before querying, check the `document:list` action; object/field policies must be fully enforced in production.

### Authorization filtering must precede pagination and aggregation

Unsafe:

```text
1. Load first 50 objects in tenant.
2. Return totalCount of entire tenant.
3. Filter out objects the user cannot view.
```

Paginating **before permission filtering** can omit valid items and leak counts, facets, and search suggestions. Better:

```text
tenant scope
  ∩ business filters
  ∩ authorized-object predicate
  → sorted authorized set
  → pagination / COUNT / facets / exports
```

Even a dashboard returning only `totalCount` or autocomplete suggestions can leak another tenant's metadata. All list/search/analytics flows must apply appropriate tenant and object-level policies.

### Search indices and RAG

When data enters a search index or vector store, every document/chunk needs trusted **tenant identity and security metadata**. Retrieval must filter by tenant and permissions before text/snippets/chunks enter the response or model prompt. Filtering results **after data has entered the prompt** is too late. Handle index staleness after sharing/revocation or classification changes per SLA.

## 19. Object storage, file paths, and signed URLs

It is not only the DB that needs tenant context. Export artifacts, attachments, backups, and signed URLs are also resources requiring isolation.

Example namespace:

```text
private-storage/
  tenants/tenant-A/documents/doc-A-42/attachment-v2.pdf
  tenants/tenant-B/documents/doc-B-9/attachment-v1.pdf
```

**Tenant-prefixed paths help organize data, but do not create authorization.** If a caller can sign a URL for an arbitrary object key, they can pass `tenants/tenant-B/...` to access another tenant.

Secure download flow:

1. Authenticate actor and resolve trusted tenant context.
2. Load attachment metadata by `tenantId + attachmentId` from a trusted store.
3. Check `document:download` or corresponding permission on the object and field/classification.
4. Server generates a signed URL **for the exact resolved key**, with a short TTL, purpose, and appropriate constraints.
5. Never return raw storage keys or unauthorized bucket listings.
6. When strong revocation is required, account for the non-immediately-revocable nature of signed URLs; use a download proxy or compatible invalidation/object-key rotation mechanisms.

### Object key injection

Unsafe:

```ts
// WRONG: client directly picks the key to sign.
return storage.signDownloadUrl(req.query.key);
```

Right approach: `req.query.attachmentId` is looked up within the current tenant, resource permissions are checked, and the server retrieves `storageKey` from protected metadata. Uploads also require checking tenant, quota, MIME/content validation, classification, and permission to attach files to the object.

## 20. How messages, queues, and background jobs carry tenant context

Asynchronous paths **lack the original HTTP request** to rely on, so provenance and scope must be stored at job creation time.

```json
{
  "eventType": "DocumentExportRequested",
  "jobId": "job-812",
  "initiatorActorId": "account-17",
  "tenantId": "tenant-A",
  "tenantPrincipalId": "tp-A-17",
  "action": "document:export",
  "resourceScope": "project-A1",
  "entitlementVersion": 12,
  "policyVersion": "export-policy-v9",
  "requestId": "req-731"
}
```

This is an **illustrative payload**. Never assume a self-contained JSON becomes trustworthy just because it sits in a queue. The producer must be protected, and message integrity and producer identity verified; workers must look up canonical jobs from DB/queue contracts rather than trusting all caller-supplied fields.

### Job creation

- PEP verifies the actor has `document:export` on the right tenant/project and exported data.
- Store the **verified** initiator and tenant context with scope; do not accept `requestedBy=admin` in the body.
- Record job/outbox in the appropriate transaction.
- Do not pre-generate files before permissions and obligations are verified.

### Worker execution

- Worker authenticates its own **workload identity**.
- Fetch the job belonging to the tenant and trusted source; verify message/job version and action scope.
- Re-verify membership, grants, and object/field policies as required at execution time.
- Query data only with the **job's verified tenant context**, never the worker's last-used tenant.
- Write results, audit logs, and protect artifacts upon completion.

### Retries and dead-letter queues

During retries, tenant context must not be lost or turn "global." Dead-letter consumers/replay tools also require administrative authorization and must not modify `tenantId` to move jobs to another tenant. Events may be delivered multiple times; use tenant/operation-namespaced idempotency keys to avoid cross-writes or duplicates.

## 21. Service-to-service RPC and deputy confusion

A service receives:

```http
POST /internal/documents/export
X-Actor-Id: account-17
X-Tenant-ID: tenant-A
```

These headers are trustworthy only if the connection genuinely originates from an **authenticated caller authorized to assert that context**, and the server enforces the contract. The gateway must strip forged client-sent headers before adding its own if the trust model relies on a gateway.

One approach:

1. Authenticate service A (mTLS or audience-bound token).
2. Verify service A is authorized to invoke the corresponding function.
3. Verify actor/tenant/delegation context using scoped tokens or protected job data.
4. Resolve resources by tenant in service B; never use service A's global role to authorize user data.
5. When service B calls service C, pass **context with fresh or verified provenance** and appropriate audience/scope.

### Distinguishing service permissions from acting on behalf of users

A system maintenance scheduled job may have its own principal authorized to operate across multiple tenants **under a controlled administrative process**. However, an RPC executing a user's request must never use that privilege to bypass user permissions. Define explicit **system actions**, **delegation scopes**, and **actor/executor audits**, preventing confused deputy abuse.

## 22. Cross-tenant workflows: exceptions must be designed

Some business cases genuinely require interacting across multiple tenants:

- Sharing documents with guests from another organization.
- Accounting systems consolidating figures from subsidiaries.
- Migrating data from an old tenant to a new tenant.
- Support or break-glass access under an approved process.

Never solve these by removing `resource.tenant_id == context.tenant_id` checks everywhere.

### External sharing model

```text
document in tenant-A
externalGuestPrincipal in tenant-A
  -> linked to verified external identity
  -> granted can_view(doc-A-42)
  -> expiresAt/approval/audit
```

Thus, the object retains tenant owner A; the guest has standing and specific grants **within the scope controlled by tenant A**. If using direct cross-tenant relationships, policies and storage must enforce the same protections for the tenant owner, consent, recipient, and revocation.

### Multi-tenant administration

A system administrator may be assigned to handle multiple tenants, but that permission must be represented by a **separate system principal/action**, authorization of target tenant selection, step-up/approval if needed, and full auditing. Do not make endpoints accept `tenantId="*"` or `tenantId=null` to operate across all tenants.

## 23. Migration, shard routing, and data residency

Tenant context can also determine **database/shard**, storage region, encryption key namespace, or backup scope. This is a critical boundary:

```text
TrustedTenantContext(tenant-A)
  -> tenant registry
  -> shard-03 / region-VN
  -> database connection / storage namespace
```

Shard/region info must come from a **trusted tenant registry**, not a caller-controlled `region` parameter. If clients can tell the server to connect to another tenant's shard, tenant isolation is breached before SQL even runs.

### Moving a tenant between shards

- Use migration transactions/workflows with owner, approval, and audit.
- Data may temporarily exist at both source and target; define the canonical source and `MIGRATING` state.
- Do not let requests route randomly between two shards with differing permissions or resource versions.
- Handle backfill, retries, cutover, cache/index invalidation, and token/session mappings.
- Backup/restore must check **tenant scope** and administrative permissions, avoiding accidentally restoring A's data into B.

Tenant boundaries do not necessarily equal physical database boundaries. **Shared databases can achieve logical isolation**, though they require multiple enforcement layers and strong testing; database-per-tenant also does not automatically protect API, cache, storage, or worker layers.

## 24. Tenant context in audit and observability

An event might record:

```json
{
  "eventType": "tenant_scoped_authorization_evaluated",
  "requestId": "req-731",
  "actorId": "account-17",
  "tenantPrincipalId": "tp-B-17",
  "requestedTenantId": "tenant-B",
  "effectiveTenantId": "tenant-B",
  "resourceType": "document",
  "resourceId": "doc-B-9",
  "resourceTenantId": "tenant-B",
  "action": "document:update",
  "policyVersion": "tenant-policy-v12",
  "membershipVersion": 9,
  "decision": "DENY",
  "reasonCode": "ACTION_PERMISSION_MISSING",
  "enforcementOutcome": "NOT_EXECUTED"
}
```

**This is an illustrative internal log format**, not a mandatory standard. Audit logs should distinguish requested vs. effective vs. resource tenant to detect tenant confusion, without exposing raw JWTs, cookies, secrets, document content, or full ACLs. Even resource IDs or reason codes can be sensitive and require log-viewing authorization.

### Operational metrics

| Metric | Meaning |
| --- | --- |
| Tenant resolution failures | Requests selecting tenants outside membership or disabled tenants |
| Cross-tenant resource mismatch | Indicator of attack, bug, or routing mix-up |
| RLS rejections/errors | Queries missing context, wrong DB role, or wrong tenant |
| Cache context mismatch | Risk of reusing cross-tenant data |
| PDP/PIP availability | Ability to evaluate permissions in the right tenant |
| Membership revocation lag | Delay for permission revocation across layers |
| Worker/job context validation failures | Forged, stale, or wrong-tenant messages |
| Unauthorized side effects | Must be zero after Deny/error |
| Data leakage regression tests | Number of failing cross-tenant/BOLA test cases |

To avoid high cardinality and data leaks, do not arbitrarily put tenant IDs, user IDs, or object IDs into metric labels at scale; use access-controlled traces/logs for specific investigations.

## 25. Behavior on context errors and deny by default

| Situation | Proper behavior |
| --- | --- |
| Missing credentials on private endpoint | `401` per authentication contract |
| Valid credentials, required tenant not selected | Error prompting tenant selection or rejection; never auto-pick admin tenant |
| Actor lacks active membership in requested tenant | `403` or `404` to avoid tenant disclosure |
| Tenant is suspended | Reject normal actions per policy |
| Resource belongs to another tenant | `403/404`; emit no metadata |
| JWT tenant claim differs from route outside contract | Reject or require appropriate token/scope |
| Membership store/PDP unavailable | Fail closed; `5xx` appropriate for infrastructure failure |
| Tenant context missing in DB query | Do not execute system-wide query |
| Cached context mismatched | Do not reuse; re-verify |
| Role/grant recently revoked | Respect freshness/revocation SLA |
| Special cross-tenant function | Requires explicit permission, approval/delegation, and audit |

The server need not always return the same HTTP status; what matters is **no Permit, no side effects, and no disclosure of unauthorized data**. A request returning Deny that already wrote to the DB or enqueued a job before returning the error is still a vulnerability.

### Non-existent tenant vs. unauthorized tenant

To prevent enumeration, some endpoints return the same `404` for "does not exist" and "no permission." This must not be treated as an absolute concealment guarantee if timing or error bodies differ; minimize response metadata and audit detailed internal reasons under access control.

## 26. Common mistakes with tenant context

**1. Using `tenantId` from the body as authorization proof.** Callers pick tenant B without membership.

**2. Merging an account's roles across tenants.** Tenant A's editor role is used to edit tenant B's data.

**3. Failing to distinguish requested and effective tenant.** A client-proposed value is treated as validated context.

**4. Trusting `X-Tenant-ID` headers from the Internet.** Clients spoof gateway metadata.

**5. Checking tenant only without checking object ACLs.** Member A reads private documents of another user in A.

**6. Querying solely by document ID.** Omits tenant predicate or collides across tenants sharing IDs.

**7. Auto-falling back to a tenant when data is missing.** Null/empty tenant causes system-wide queries or default admin access.

**8. Global mutable `currentTenant`.** Concurrent requests overwrite context.

**9. Connection pool retaining old RLS session variables.** Request B queries DB with context A.

**10. Running the application as DB owner/`BYPASSRLS`.** RLS fails to protect as expected.

**11. ORM raw queries omitting tenant filters.** Repositories are protected, yet custom SQL/aggregate paths leak.

**12. Caching by account without tenant principal.** Tenant A results/Permits are served in B.

**13. Filtering Search/RAG after retrieval.** Chunks from another tenant already entered the prompt or logs.

**14. Taking storage keys from clients.** Signed URLs are issued for tenant B files.

**15. Worker trusting `tenantId` in queue payloads.** Broad-privilege services become confused deputies.

**16. Failing to recheck after permissions are revoked.** An export job created in A continues even after the principal left the tenant.

**17. Cross-tenant sharing via dropping all tenant checks.** A single exception turns into a systemic vulnerability.

**18. Support admin impersonation without approval.** Privileged actions hidden under a tenant flag.

**19. Logs/traces lacking effective tenant.** Hard to spot tenant confusion; yet putting too many IDs in metrics leaks data.

**20. Tenant context missing in an auxiliary service.** GraphQL resolvers, event consumers, analytics, or backups run with global scope.

## 27. Tenant context test matrix

Setup:

- Lan has `account-17`, principal `tp-A-17` (role `editor`) in tenant A and `tp-B-17` (role `viewer`) in tenant B.
- Minh is a member of A but lacks read permission on Lan's private document `doc-A-private`.
- Tenant B has `doc-B-1`, `doc-B-private`; `doc-A-1` belongs to A. Create two documents with identical IDs in A/B to test composite identity.
- Includes a PostgreSQL connection pool, cache, GraphQL, queue worker, and separate storage artifacts.
- Tests can simulate wrong-audience tokens, revoked memberships, suspended tenants, PDP timeouts, stale caches, and concurrent requests.

| Case | Input/situation | Expected outcome |
| --- | --- | --- |
| 1 | Lan reads valid object A, selects tenant A | Permit if object/ACL/context hold |
| 2 | Lan calls update B while only viewer in B | Deny; do not use A's editor role |
| 3 | Lan calls update A with editor A on own object in valid state | Succeeds when all policies are valid |
| 4 | Lan sends `tenantId=B` in body with URL A | Body does not alter effective tenant |
| 5 | Lan sends `X-Tenant-ID=B` header outside contract | Not swayed by forged header |
| 6 | User without B membership selects B in URL | Deny; no B metadata disclosed |
| 7 | Account disabled yet token still unexpired | Principal not accepted as authorized |
| 8 | Tenant suspended | Disallow actions violating policy |
| 9 | Membership A revoked | A's roles/cache unusable after revocation SLA |
| 10 | Tenant principal B shares A's role code with different permissions | Uses B's permissions |
| 11 | Mismatched JWT issuer/audience | Authentication fails; no context created |
| 12 | Tenant-A-bound token used to access B | Blocked or requires contract-compliant token |
| 13 | Session switches A→B | Roles/caches/cursors switch to B's principal |
| 14 | Two concurrent tabs operate in A and B | Request-scoped contexts do not mix |
| 15 | Client omits tenant when API requires it | No global/administrator fallback |
| 16 | Duplicate document IDs between A and B | Returns right object per tenant and ACL |
| 17 | Document B requested via route A | Does not load/return B's data |
| 18 | Member A reads Minh's `doc-A-private` | Deny despite matching tenant |
| 19 | Client-declared owner/classification | Ignored; uses trusted DB/PIP |
| 20 | POST `role:assign` targeting principal B by admin A | Does not create cross-tenant assignment |
| 21 | Composite foreign key | Attempt to write document A pointing to project B | Database rejects |
| 22 | Query missing tenant predicate with RLS properly enabled | Returns no out-of-tenant rows |
| 23 | Query runs under `BYPASSRLS` role | Test detects architectural flaw; blocks deploy |
| 24 | RLS context missing | Does not accidentally query entire system |
| 25 | Connection pool runs A then B on same connection | No A context leaks into B |
| 26 | Concurrent queries A/B | No global variable race |
| 27 | ORM raw SQL omits tenant | Test detects and blocks wrong access |
| 28 | Cached role A used in B | No reuse of Permit/response |
| 29 | List cache across different principals in same tenant | Does not leak private objects |
| 30 | List cursor from A used in B | Does not expose out-of-scope A/B data |
| 31 | COUNT/facets with hidden objects | Does not leak stats outside authorized set |
| 32 | Search index holds tenant B data | Query A returns no title/snippet from B |
| 33 | RAG retrieval | Chunk B does not enter A's prompt |
| 34 | User modifies storage key in query | Does not receive signed URL for object B |
| 35 | Download artifact after permissions revoked | Download policy enforces current state |
| 36 | Worker receives job with forged `tenantId` | Does not use tenant declared by untrusted caller |
| 37 | Queue retry | Tenant/scope/initiator not lost or turned global |
| 38 | Job A revoked before worker exports file | Worker re-evaluates; does not issue unauthorized file |
| 39 | Service RPC forged `X-Actor-Id` header | Downstream authenticates source and delegation |
| 40 | Service with system privileges executes viewer's request | Does not use service privilege to bypass |
| 41 | External guest with approved grant | Views only right object, within expiry |
| 42 | Guest without grant | Deny; does not bypass tenant isolation |
| 43 | Support self-enables cross-tenant impersonation | Deny if missing action/approval/audit |
| 44 | Tenant migration across shards | Routing does not mix data; clear source of truth |
| 45 | PDP/membership store timeout | Fail closed; no side effects |
| 46 | Malformed/missing tenant context downstream | Protected query does not execute |
| 47 | Tenant mismatch in audit event | Captures requested/effective/resource tenant |
| 48 | GraphQL nested `documents/owner.email` | Resolver preserves tenant and field permissions |
| 49 | Batch update containing IDs from tenants A and B | Does not write item B without authorization |
| 50 | Policy denies yet job was enqueued | Test catches unauthorized side effect; fails |

### Invariants for property-based testing

```text
Invariant 1:
  EffectiveTenant is constructed from VerifiedActor + ActiveMembership;
  ClientRequestedTenant alone can never become TrustedContext.

Invariant 2:
  For protected resources:
    resource.tenant != effectiveTenant
  => no Permit under standard isolation rules.

Invariant 3:
  HasPermission(principal-A, action, tenant-A)
  does not imply HasPermission(principal-B, action, tenant-B).

Invariant 4:
  Matching tenant yet invalid object ACL/context
  => DENY.

Invariant 5:
  Missing/invalid/stale tenant context
  => no system-wide queries or protected side effects.

Invariant 6:
  Async jobs/services/caches/search/storage
  never reuse tenant and principal from another request.

Invariant 7:
  PEP/PDP DENY or unverifiable decision
  => database/queue/file/response emits no protected data.
```

Tests should assert across **HTTP response, database, role assignments, cache, connection state, search hits, file storage, queue/outbox, signed URLs, and audit logs**. Checking only status `403` is insufficient if a tenant B record was already modified before the controller returned an error.

## 28. Case study: multi-layer context flaws

An API is written as:

```ts
let currentTenantId = "default";

async function patchDocument(req, res) {
  currentTenantId = req.headers["x-tenant-id"];
  const actor = requireAuthentication(req);

  // Combines actor's roles across all tenants.
  if (!actor.roles.includes("editor")) throw new ForbiddenError();

  // Looks up document by ID only, ignoring tenant.
  const doc = await db.documents.findById(req.params.id);
  await db.documents.update(doc.id, req.body);
  return res.json(doc);
}
```

Identify at least eight flaws:

1. **Global mutable tenant context:** concurrent A/B requests can overwrite `currentTenantId`.
2. **Trusting self-declared header:** neither `X-Tenant-ID` provenance nor membership is verified.
3. **Roles merged across all tenants:** A's editor role works in B.
4. **No tenant principal resolution:** `actor` is not bound to tenant-specific membership.
5. **ID-only query:** lacks `tenant_id` binding, prone to BOLA/cross-tenant flaws.
6. **No object ACL check:** an editor may not be permitted to edit every document in the tenant.
7. **Mass assignment:** `req.body` can include owner, tenant, classification, state.
8. **No action and context checks:** lacks PEP/PDP for `document:update` on the exact resource.
9. **No state/version protection:** object could change after the check.
10. **Arbitrarily returning stale/raw document:** may expose unauthorized fields.
11. **No audit or PDP error handling:** hard to detect unauthorized access.
12. **No side-effect checks on failure:** DB write may occur before returning an error.

Remediation: construct **TrustedTenantContext** from identity and membership, look up documents by **tenant + ID**, use roles/permissions for the **exact tenant principal**, enforce object/ABAC checks on the server, validate fields and perform conditional updates, audit, and test DB/cache/worker paths.

## 29. Tenant context implementation checklist

- Are **identity, account, tenant principal, requested tenant, effective tenant, and resource tenant** distinguished?
- Is tenant context constructed by the server from authentication + active membership, without trusting self-declared bodies/headers?
- Is there an explicit contract for tenants in routes, subdomains, token claims, and sessions, resolving source conflicts explicitly?
- When a user switches tenants, are the right tenant's principal, roles, grants, and cache invalidations resolved?
- Is tenant context immutable/request-scoped and passed explicitly through services/repositories?
- Do all queries, JOINs, FKs, and writes bind tenant; are duplicate IDs across tenants tested?
- Are object-level ACLs/owner/classification checked **in addition to** tenant equality?
- Does RLS (if used) have safe transaction context, non-bypassing app DB roles, and connection pool tests?
- Do ORM raw queries, nested relations, aggregations, and batches preserve tenant scope?
- Do caches, CDNs, search indices, analytics, RAG, storage keys, and signed URLs preserve tenant/object policies?
- Do queues/workers/webhooks/RPCs have producer identity, initiator, delegation, and SLA-compliant re-authorization?
- Do system admins, support/impersonation, and external sharing have **explicit cross-tenant policies** and audits?
- Do migrations, backups, and shard/region routing use a trusted source of truth and prevent clients from picking shards arbitrarily?
- Do PDP/PIP/membership service failures, missing context, or non-matching policies **fail closed**?
- When roles/memberships/ACLs are revoked, do tokens/sessions/caches/jobs meet freshness/revocation SLAs?
- Does audit log actor/effective principal/requested/effective/resource tenant, action, policy version, and outcome?
- Are BOLA/IDOR, cross-tenant access, stale context, global variable races, connection pools, cache/RAG leaks, queue spoofing, and pre-Deny side effects tested?

## Summary

**Tenant context** is not a `tenantId` grabbed arbitrarily from a URL, header, body, or token. It is a **server-verified context** binding **identity, tenant principal, current membership, and effective tenant**, then used consistently when evaluating **subject – action – resource – context**. In multi-tenant systems, permissions in A never automatically grant permissions in B; likewise, sharing a tenant is not enough to access every object. Tenant context must be protected end-to-end across **APIs, databases/RLS, connection pools, caches, search, storage, queues, workers, and audit logs**. Only by combining **RBAC/ABAC/object-level authorization, deny by default, consistency/revocation, cross-tenant testing, and server-side enforcement** can a system maintain tenant isolation even across asynchronous or internally privileged paths.

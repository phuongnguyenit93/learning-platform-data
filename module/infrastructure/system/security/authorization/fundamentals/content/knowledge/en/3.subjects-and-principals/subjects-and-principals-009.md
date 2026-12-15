# Tenant Principal: Tenant-Scoped Identities

In a multi-organization (**multi-tenant**) application, the same person may be an administrator of organization A, a read-only member of organization B, and not belong to organization C at all. A background service may also be granted permission to process data for one tenant without automatically accessing other tenants. If a system stores only `userId` and a global `role`, such cases are very easy to mishandle.

A **tenant principal** is a way of representing a subject recognized by the authorization system **within the scope of a specific tenant**. It helps the system answer: *“In what capacity is this authenticated identity acting in which tenant, and what permissions does that capacity carry?”*

This lesson belongs to the **Subjects and Principals** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. It focuses on the relationships among subject, principal, tenant, roles, and object-level access control—connecting authentication with authorization decisions in APIs, RBAC/ABAC policies, data layers, and auditing.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish **identity**, **subject**, **principal**, **tenant**, and **tenant principal** without confusing a tenant ID with authorization proof.
- Explain why a single identity can have multiple tenant principals with different roles, statuses, and permissions.
- Construct a trusted authorization context from an authenticated identity and server-verified membership.
- Enforce **tenant isolation**, RBAC, ABAC, and object-level permission checks throughout the request lifecycle.
- Design data schemas, APIs, and audit logs scoped to both tenant and principal.
- Identify and test for bugs such as IDOR/BOLA, cross-tenant bypass, service identity confusion, stale privileges, and **confused deputy**.

## 2. Concepts to Distinguish

| Concept | Meaning | Example |
| --- | --- | --- |
| **Identity** | Identity profile recognized by the authentication system; in federated systems, requires both **issuer** and the issuer's identifier | `(issuer=login.example, sub=user-17)` |
| **Subject** | Entity submitting a request or being evaluated in an authorization decision | Logged-in user, workload, API client |
| **Principal** | Representation of an actor recognized by the security system for assigning permissions and enforcing policies | Principal for `user-17` or `service-exporter` |
| **Tenant** | Organization/customer boundary for data, members, and policies | `tenant-A`, `tenant-B` |
| **Tenant principal** | Representation of a principal **within a specific tenant**, typically bound to membership, role, and status | `(tenant-A, principal-A-17)` |
| **Resource** | Target object being accessed | `document-50` in `tenant-A` |
| **Context** | Verified attributes used in the decision | Active tenant, membership status, document classification, permission expiration |

**Terminology note:** `tenant principal` is not the name of a single uniform data structure across all platforms. Depending on architecture, it may be a membership record, a principal provisioned inside a tenant, or an identity bound to a tenant's security context. For example, some cloud IAM platforms create a `service principal` object inside a tenant to represent an application. This lesson uses the **general multi-tenant authorization model meaning** and always specifies how data is verified.

### A Tenant ID Is Not a Tenant Principal

Suppose a client calls:

```http
GET /api/tenants/tenant-B/documents/document-50
Authorization: Bearer <token>
```

The value `tenant-B` in the URL is only the **tenant the client is requesting to access**. It does not yet prove the caller has permission to act in tenant B. The server must authenticate the token, find a valid link between the subject and tenant B, and then check permissions for `document-50`. If no valid tenant principal exists, the request must be denied.

Similarly, a JWT carrying a `tenant_id` claim or an `X-Tenant-Id` header has meaning only under the system's **trust contract**. A tenant identifier from the client is an input to verify; claims from a trusted issuer still need evaluation against audience, scope, expiration, and permission revocation rules.

## 3. One Identity, Multiple Tenant Principals

For example, user Lan logs in via an identity provider and holds permissions in two tenants:

| Authenticated Identity | Tenant | Tenant Principal | Role in Tenant | Status |
| --- | --- | --- | --- | --- |
| `(idp-1, lan-17)` | `tenant-A` | `tp-A-17` | `admin` | Active |
| `(idp-1, lan-17)` | `tenant-B` | `tp-B-31` | `viewer` | Active |
| `(idp-1, lan-17)` | `tenant-C` | None | None | Access denied |

Lan still has **one login identity** in this example, yet holds **two separate authorization capacities**. Being `admin` in A does not make Lan `admin` in B. Switching tenants in the UI must result in a distinct authorization context verified by the server.

```mermaid
flowchart TD
    I["Identity: issuer=idp-1, subject=lan-17"]
    I --> A["Tenant principal tp-A-17"]
    I --> B["Tenant principal tp-B-31"]
    A --> TA["Tenant A: admin, active"]
    B --> TB["Tenant B: viewer, active"]
    TA --> RA["Tenant A resources"]
    TB --> RB["Tenant B resources"]
    TC["Tenant C"] -. "No membership/delegation" .-> I
```

This model provides three benefits:

1. **Permission isolation:** permissions are bound to a specific tenant and cannot inadvertently bleed into another organization.
2. **Independent lifecycle:** an organization can suspend, revoke, or change a member's role without deleting their global login account.
3. **Traceability:** activity is logged with both the actor identity and the tenant capacity used at execution time.

### Identifiers Should Be Stable, Scoped, and Collision-Free

If two identity providers both issue `sub=user-17`, they are **not necessarily the same person**. When linking identities from external IdPs, use a composite unique key such as `(issuer, subject)` within system scope alongside a verified account-linking workflow. Emails, display names, and phone numbers can change or collide; they are unsuitable as unique authorization identifiers.

A `principalId` is globally meaningful only if the system **specifies and guarantees** global uniqueness. If principal IDs are scoped per tenant, the true key is **`(tenantId, principalId)`**. Permission tables, caches, logs, and internal APIs must follow the same rule.

## 4. Tenant Principal in the Request Lifecycle

A typical document read flow includes:

```mermaid
flowchart TD
    R["Request: tenantId + documentId"] --> AUTH{"Valid session/token?"}
    AUTH -- "Invalid or missing" --> U["401 Unauthorized"]
    AUTH -- "Valid" --> ID["Trusted actor identity: issuer, subject, principal kind"]
    ID --> T["Select target tenant from request / established context"]
    T --> M{"Active tenant principal in target tenant?"}
    M -- "No" --> F["403 Forbidden"]
    M -- "Yes" --> P["Load roles, permissions, attributes from trusted source"]
    P --> Q{"Permitted to perform action?"}
    Q -- "No" --> F
    Q -- "Yes" --> D["Query resource with tenantId filter"]
    D --> E{"Resource exists in tenant?"}
    E -- "No" --> N["404 Not Found"]
    E -- "Yes" --> O{"Object-level/ABAC policy allows?"}
    O -- "No" --> N
    O -- "Yes" --> X["Execute, filter returned fields, audit"]
    X --> OK["200 / appropriate response"]
```

**Step 1 — Authentication.** The server verifies token signature, issuer, audience, and expiration or session validity, attaching the authenticated actor to server context. If a valid identity is absent on an API requiring login, return `401`.

**Step 2 — Determine target tenant.** The tenant may come from the URL, subdomain, selected workspace, or verified claim. Whatever the source, the server must distinguish the **tenant requested** from the **tenants the actor is permitted to use**.

**Step 3 — Resolve tenant principal.** Look up the membership/principal in the selected tenant. Check `active` status, principal kind, expiration, and relevant constraints. This step establishes the permitted working capacity within the tenant. When lacking access in a tenant, never fall back to a global role or a previously accessed tenant.

**Step 4 — Functional authorization.** Check actions such as `document:read`, `document:update`, or `member:invite` based on RBAC and policies. A `viewer` role in tenant B must never carry administrative permissions in tenant A.

**Step 5 — Object authorization.** Load the resource **within tenant scope**; then evaluate owner, ACL, classification, status, parent/child relationships, and ABAC conditions. Holding `editor` does not guarantee permission to edit every record.

**Step 6 — Execution and auditing.** The server reads/writes only permitted data, enforcing tenant constraints in queries and writes. Logs can record identity, tenant principal, tenant, action, resource, decision, and correlation ID.

Steps may be optimized or combined in implementation, but **every path to data or side effects must preserve these authorization invariants**.

## 5. Reference Data Structure

One way to represent the relationships:

```text
identities
  identity_id
  issuer
  subject
  ...

tenants
  tenant_id
  ...

tenant_principals
  principal_id
  tenant_id
  identity_id
  principal_kind  // human | service
  role
  status          // active | suspended | revoked

documents
  document_id
  tenant_id
  owner_principal_id
  visibility

document_grants
  tenant_id
  document_id
  principal_id
  permission
```

This schema is a reference model. A production system may separate **memberships**, **role assignments**, **groups**, **service principals**, and **ACLs** into distinct tables; a principal may also be provisioned directly inside a tenant instead of linking `identity_id`. What must stay consistent are **identity keys, tenant boundaries, and relationships between permissions and resources**.

### SQL Constraint Example

```sql
CREATE TABLE tenant_principals (
    principal_id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    identity_issuer TEXT NOT NULL,
    identity_subject TEXT NOT NULL,
    principal_kind TEXT NOT NULL
        CHECK (principal_kind IN ('human', 'service')),
    role TEXT NOT NULL,
    status TEXT NOT NULL
        CHECK (status IN ('active', 'suspended', 'revoked')),
    UNIQUE (tenant_id, identity_issuer, identity_subject, principal_kind),
    UNIQUE (tenant_id, principal_id)
);

CREATE TABLE documents (
    document_id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    owner_principal_id UUID NOT NULL,
    visibility TEXT NOT NULL
        CHECK (visibility IN ('tenant', 'private')),
    title TEXT NOT NULL,
    FOREIGN KEY (tenant_id, owner_principal_id)
        REFERENCES tenant_principals (tenant_id, principal_id)
);
```

The **composite foreign key** prevents a `tenant-A` document from referencing an owner principal belonging to `tenant-B`, even if application code accidentally passes the wrong ID. The illustrative tables omit tenant `FOREIGN KEY` constraints, centralized role management, permission change history, and query indexes; add these according to actual system requirements.

If a system allows actors of multiple identity types or gives one principal multiple roles, normalize into join tables and clear permission-combining rules. Avoid using a single `role` column to represent every policy once business logic involves independent roles or ABAC attributes.

### When Removing or Revoking a Member

Hard-deleting a tenant principal can break owner references, audit trails, and accountability history. A common option is to **disable** the principal, revoke roles/grants, and preserve the identity key for auditing per retention policy. Resource ownership can be transferred via a separately authorized task. Never delete old trails and reassign the same ID to a new member.

## 6. Implementing Server-Side Authorization

Example API `GET /api/tenants/:tenantId/documents/:documentId`. Assume authentication middleware has verified identity and attached a trusted actor to the request, and the repository filters accurately by tenant.

```ts
type Actor = {
  issuer: string;        // Verified from session/token
  subject: string;       // Identifier issued by issuer
  kind: "human" | "service";
};

type Role = "viewer" | "editor" | "admin" | "service_reader";

type TenantPrincipal = {
  id: string;
  tenantId: string;
  kind: Actor["kind"];
  role: Role;
  status: "active" | "suspended" | "revoked";
};

type Document = {
  id: string;
  tenantId: string;
  ownerPrincipalId: string;
  visibility: "tenant" | "private";
  title: string;
  body: string;
};

function mayReadDocument(principal: TenantPrincipal, document: Document) {
  if (principal.status !== "active") return false;
  if (principal.tenantId !== document.tenantId) return false;

  // Example policy: all listed roles can read tenant-shared
  // documents, but service_reader cannot read private ones.
  const canReadTenantDocument: Role[] = [
    "viewer", "editor", "admin", "service_reader"
  ];
  if (!canReadTenantDocument.includes(principal.role)) return false;
  if (document.visibility === "tenant") return true;

  return principal.kind === "human" &&
    (document.ownerPrincipalId === principal.id ||
     principal.role === "admin");
}

async function getDocument(req: Request, res: Response) {
  // Use only the actor provided by authentication middleware.
  const actor: Actor = requireAuthenticatedActor(req); // 401 if missing
  const tenantId = parseTenantId(req.params.tenantId);
  const documentId = parseDocumentId(req.params.documentId);

  // Never take role/principalId from client-set body or headers.
  const principal: TenantPrincipal | null =
    await principalRepository.findActiveByIdentityAndTenant({
      tenantId,
      issuer: actor.issuer,
      subject: actor.subject,
      kind: actor.kind
    });

  // Capacity within the tenant is a mandatory prerequisite.
  if (!principal || principal.status !== "active") {
    throw new ForbiddenError();
  }

  // Look up only documents belonging to the verified tenant.
  const document: Document | null = await documentRepository.findOne({
    id: documentId,
    tenantId
  });
  if (!document) throw new NotFoundError();

  if (!mayReadDocument(principal, document)) {
    // Example policy hides existence of private documents.
    throw new NotFoundError();
  }

  await audit.record({
    actorIssuer: actor.issuer,
    actorSubject: actor.subject,
    tenantId,
    tenantPrincipalId: principal.id,
    action: "document:read",
    resourceId: document.id,
    decision: "PERMIT"
  });

  // Build response from a field allowlist, never serializing the raw entity.
  return res.json({
    id: document.id,
    title: document.title,
    body: document.body
  });
}
```

This is **illustrative code**; `Request`, `Response`, repositories, and exceptions depend on the framework. `findActiveByIdentityAndTenant` must genuinely query using **all of** issuer, subject, kind, tenant, and status from trusted storage. If a system supports multiple roles, the principal may need to load a permission set and apply finer-grained policies. Never take roles directly from an unverified token, and never assume roles embedded in a token always reflect current permissions.

### Putting Tenant Bounds into Queries

```sql
SELECT document_id, tenant_id, owner_principal_id, visibility, title, body
FROM documents
WHERE document_id = :document_id
  AND tenant_id = :tenant_id;
```

Querying `WHERE document_id = :document_id` while omitting tenant is a frequent source of vulnerabilities. For list/search/export/count, apply the same tenant scope and object permissions across the **entire returned dataset**. For updates, include permission and status conditions in `UPDATE ... WHERE` or use appropriate transactions to prevent permissions from changing between check and write.

### Does a Tenant Principal Replace Object Authorization?

No. Knowing Lan is an `editor` in tenant A answers only the **organization-level** question; you still must verify whether Lan is permitted to edit `doc-50` specifically. Policy may require Lan to be the owner, hold a `document:update` grant, the document to be unlocked, and it to belong to a project Lan manages.

A complete check can be expressed as:

```text
Permit(subject, "document:update", document, context) if:
  1. authentication identifies a valid actor;
  2. actor holds an active tenant principal in document.tenantId;
  3. role or grant in the tenant allows document:update;
  4. document belongs to the right tenant and project scope;
  5. object/ABAC policy satisfies owner, status, and other conditions.
Otherwise: Deny.
```

## 7. Tenant Principals for Services and Workloads

A principal does not have to represent a human. A multi-tenant system may include:

- **Human principal:** employee, administrator, or partner logged in via a user session.
- **Service principal / workload identity:** application or background job calling APIs with a machine identity; authenticated via client credentials, certificates, workload identity federation, or an equivalent trusted mechanism.
- **Delegated actor:** service acting **on behalf of a user** under a bounded delegation; must track both service and delegating user identities, scope, target objects, and expiration.

For example, `service-exporter` holds tenant principal `tp-A-export` with `document:export` in tenant A. It must not automatically export tenant B or receive `member:invite` simply because it runs on internal infrastructure.

| Attribute | Human Tenant Principal | Service Tenant Principal |
| --- | --- | --- |
| Authentication source | Session, OIDC, SSO, user mechanisms | Client credentials, workload identity, mTLS, etc. |
| Permission boundary | Tenant membership, roles, grants | Tenant binding, scopes, actions, resources |
| Lifecycle | Invite, role change, suspend, offboard | Provision, credential rotation/revocation, disable workload |
| Audit | Who operated in which tenant | Which workload, which tenant, which request/job |
| Typical risks | Role confusion, tenant switching, IDOR | Over-broad credentials, confused deputy, bypassing tenants with system privileges |

**Never equate a service principal with a “super admin.”** Enforce **least privilege**: each service receives only the minimum permissions needed per tenant and action. If a job must process multiple tenants, require an explicit multi-tenant capability, log the target tenant on each run, and apply independent checks instead of using a database connection that bypasses all constraints.

### Delegation and Impersonation

Suppose a user asks a reporting service to generate a file. The service may operate in one of two ways:

1. **Service's own permission:** the service principal holds `report:generate` for tenant A per system policy.
2. **On behalf of user:** the service acts within the user's delegated bounds, constrained by action/resource and expiration, while preserving the actor chain.

Never set `userId=admin` or `tenantId=B` in internal requests to spoof identity. If the system supports impersonation for operations, require a dedicated permission, reason, time limit, auditing of both real and represented actors, and an exit mechanism.

## 8. Managing the Tenant Principal Lifecycle

Principals inside a tenant change with administrative events. Each change must ensure **new permissions take effect at the right time**:

| Event | Impact on Authorization |
| --- | --- |
| **Invite / provision** | Create access only when invitation/org policy and identity verification succeed; an invite email alone does not prove permission |
| **Activate** | Membership becomes active after activation conditions are met |
| **Assign role/grant** | Apply in the right tenant; record who granted it and on what basis |
| **Switch tenant** | Rebuild tenant context and look up corresponding permissions; never reuse roles from the previous tenant |
| **Suspend / revoke** | Block new requests per latency requirements; invalidate appropriate caches/sessions/grants |
| **Remove / offboard** | Revoke permissions, handle ownership, retain audit records per retention policy |
| **Migrate / merge identity** | Link identities with verification; never auto-grant access merely due to matching email |

### Permission Freshness

Roles in an access token or cache may not update immediately when an administrator revokes access. Adopt a risk-appropriate strategy: short-lived tokens, version-based invalidation, live membership lookups for sensitive actions, cache keys containing identity + tenant + scope, and session revocation when needed. “Login is still valid” **does not mean** “tenant membership is still valid.”

### Changing Owners or Deleting Principals

Documents can outlive a creator leaving a tenant. Resource ownership and administration need clear transfer workflows. Never change ownership by accepting `ownerPrincipalId` from client input without dedicated permissions; never reuse old principal IDs for new members.

## 9. RBAC, ABAC, and Object-Level Policies

**Tenant-scoped RBAC** is a clear starting point:

| Role in Tenant | Illustrative Permissions |
| --- | --- |
| `viewer` | `document:read` for documents shared within the tenant |
| `editor` | `document:read`, `document:create`, and `document:update` when object conditions hold |
| `admin` | Manage members/grants within the tenant per governance policy; not implicitly a system-wide admin |
| `service_reader` | Limited read access for approved workloads in the tenant |

**ABAC** adds attributes such as `resource.classification`, `resource.status`, `subject.department`, `context.time`, and `context.authStrength`. Attributes used for authorization must come from verified sources or be constrained by policy, never taken freely from request bodies.

**Object-level authorization** adds owner, ACLs, project/document relationships, sharing rights, and record state. Document ACLs should include **tenant scope**, not just `principalId`, if identifiers can collide across tenants or if architecture requires relational binding.

Example:

```text
subject = identity(issuer=idp-1, sub=lan-17)
tenantPrincipal = (tenant=tenant-B, id=tp-B-31, role=viewer)
action = document:update
resource = (tenant=tenant-B, id=doc-B-7, owner=tp-B-22)
context = (membership=active, documentStatus=draft)

Result: DENY because role viewer is not permitted document:update.
Changing role to editor still does not guarantee ALLOW:
owner/grant and document-level conditions must still be evaluated.
```

## 10. Characteristic Security Risks

| Design Flaw | Scenario | Mitigation |
| --- | --- | --- |
| **Global roles** | Admin of tenant A edits settings of tenant B | Bind role assignments to tenant; verify matching tenant membership |
| **Trusting client-declared tenant** | Change `X-Tenant-Id` to read another tenant | Server validates target tenant against trusted tenant principal |
| **BOLA / IDOR** | Change `documentId` to fetch someone else's record | Scope queries by tenant and enforce object checks |
| **Identity confusion** | Two IdPs share `sub` or duplicate emails | Key identities by issuer/subject; verify account linking |
| **Confused deputy** | Over-privileged service executes request exceeding user permissions | Separate service actor and delegated actor; verify scope/tenant |
| **Stale privilege** | Role revoked but token/cache still permits | TTL, versioning, invalidation, live checks for sensitive operations |
| **Privilege escalation via body** | Client sends `role=admin` or `ownerPrincipalId` | Never trust client-declared privileges; field allowlists and dedicated policies |
| **Leakage via secondary queries** | List API filters tenant but export/count skips filter | Enforce identical permission policies for search, export, aggregates |
| **Tenantless cache keys** | Cached document from A served to B | Tenant-aware cache keys; verify permissions before serving cached data |
| **Uncontrolled cross-tenant authority** | Internal service queries DB with system-wide privileges | Dedicated cross-tenant permissions, audits, per-operation scoping |

In architectures using **Row Level Security (RLS)**, the database can add a layer of tenant enforcement. However, RLS is only safe when the tenant context is set from a trusted source, database sessions do not leak context across connection pools, privileged roles cannot inadvertently bypass policies, and all access paths are tested.

## 11. Auditing Tenant Principals

A useful access event must answer: **who** (real identity), **in what capacity** (tenant principal), **in which tenant**, **doing what**, **on which object**, and **with what result**.

```json
{
  "eventType": "authorization_decision",
  "actor": {
    "issuer": "idp-1",
    "subject": "lan-17",
    "kind": "human"
  },
  "tenantId": "tenant-B",
  "tenantPrincipalId": "tp-B-31",
  "action": "document:update",
  "resourceType": "document",
  "resourceId": "doc-B-7",
  "decision": "DENY",
  "reasonCode": "ROLE_NOT_ALLOWED",
  "correlationId": "request-123"
}
```

For delegated access, also record the service actor and represented user in an appropriate format. Never place tokens, cookies, passwords, secrets, or full sensitive payloads in audit logs. Logs must have access restrictions and retention policies. **Audits support investigation and verification, but never replace server-side authorization checks.**

## 12. Testing Tenant Principals

Test setup:

- Lan is `admin` in tenant A, `viewer` in tenant B, and not a member of tenant C.
- Minh is `editor` in tenant B, owning `doc-B-1`.
- Document `doc-A-1` belongs to tenant A; `doc-B-1` and `doc-B-2` belong to tenant B; `doc-B-2` is private.
- Workload `exporter-A` holds a tenant principal only in tenant A.

| Case | Action | Expected |
| --- | --- | --- |
| Missing authentication | Call login-required endpoint | `401` |
| Valid tenant membership | Lan reads shared document in tenant B | Allowed if viewer role policy is satisfied |
| Different permissions per tenant | Lan updates document in B using A's admin role | `DENY`; no mutations |
| No tenant principal | Lan calls tenant C API | `DENY`; no C data returned |
| Cross-tenant ID swap | GET `/tenants/B/documents/doc-A-1` | Not found within B's scope; no A data returned |
| Same-tenant object swap | Lan reads someone else's private `doc-B-2` | `DENY` per object policy |
| Revoked permission | Suspend Lan's membership in B then send request | No longer permitted per revocation requirements |
| Service in another tenant | `exporter-A` calls export for tenant B | `DENY` even though service runs internally |
| Same `sub`, different issuer | Login from unlinked second IdP | Does not receive Lan's permissions |
| Client-declared role | Send `role=admin` in body/header | Does not alter permissions |
| Aggregate endpoints | List, search, count, export in B | Return only permitted metrics/records |
| Concurrent write | Principal revoked before commit | Does not write past conditions; handled via transaction/policy |
| Switching tenants in UI | A → B → A | Each request uses the right tenant principal; no permission cache leakage |
| Audit | Important `ALLOW` and `DENY` events | Accurately log identity, tenant principal, tenant, action, and outcome |

Tests must send requests directly to the API, not merely verify UI button hiding. For each denied case, inspect **response, database state, emitted messages/jobs, and logs**: no out-of-scope changes or leaks may occur. Also test background paths, batch jobs, nested routes, and admin APIs.

A systematic testing approach takes the Cartesian product of **identity × tenant × role × action × resource × membership status**, selecting key boundary cases. The same identity must be tested across **at least two tenants with different roles** to catch global-permission bugs.

## 13. Checklist When Adding Multi-Tenant Features

- From what source is identity authenticated? Does the identity key include **issuer + subject** where needed?
- `tenantId` in a request is only the target tenant; has the server verified the actor holds an active tenant principal in that tenant?
- Are roles/grants looked up in the **exact tenant**, or is a global role accidentally used?
- Do all resource checks enforce tenant boundaries and object/ABAC permissions?
- Are caches, unique keys, ACLs, owner relationships, and SQL queries properly tenant-scoped?
- Are human principals, service principals, and on-behalf-of delegations clearly separated?
- Do membership/grant revocations take effect within required bounds, including stale tokens and caches?
- Have read, write, list, search, export, batch, and background paths all been verified?
- Do audits capture **real actor + tenant principal + tenant + action + outcome** while protecting sensitive data?
- Have cross-tenant access, ID tampering, mismatched tenant roles, revoked permissions, and identity collisions been tested?

## Summary

A **tenant principal** represents an actor within a **specific tenant scope**, enabling one identity to hold multiple independent authorization capacities without mixing roles or grants across organizations. Authentication determines **who the actor is**; the server must then verify **whether the actor holds a valid tenant principal in the target tenant**, and apply **RBAC, ABAC, and object checks** before executing any action. Designing data keys, caches, service delegations, membership lifecycles, and audits around the same tenant boundary significantly reduces unauthorized access risks and ensures decisions accurately reflect **subject – action – resource – context**.

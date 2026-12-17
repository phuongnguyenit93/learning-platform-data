# Deny by Default — Default-Deny in Authorization Design

A development team built a multi-customer document management API. Their initial rule was: "If the user is not marked as `guest`, allow access." The application worked fine with two roles: `admin` and `member`. A few months later, the product added an `external_auditor` role, a data export endpoint, and a report-processing worker. Nobody updated all the legacy authorization branches. Because `external_auditor !== guest`, users who were only supposed to view summary reports could download raw documents belonging to other tenants.

This failure pattern emerges when a system **permits by default and only denies explicitly listed cases**. A new permission, role, feature, state, or access path omitted from the deny list can be exposed unintentionally.

The **Deny by default** principle reverses that assumption: **without valid proof and an explicit permit decision, an action must not be executed**. Access must be granted through **explicitly conditioned allow rules**, rather than relying on the absence of a reason to deny.

In the **Authorization design** chapter, the **"Deny by default"** lesson focuses on applying default-deny from policy design down to APIs, databases, caches, queues, workers, multi-tenant data, partners, and the control plane. It is part of the *Secure Design Principles* module, targeting **least privilege, secure defaults, defense in depth, and fail-secure error handling**; identifying trust boundaries, reducing attack surface, and evaluating architecture before deployment.

> **Foundational invariant:** a sensitive operation is executed only when a **verified principal** has **explicit permission for the exact action, resource, and context**, no prohibitive rule applies, and the enforcement point confirms an `ALLOW` outcome. All other cases must not result in a successful action.

## 1. Learning Outcomes

After this lesson, learners will be able to:

1. Explain why **deny by default** is safer than an allow-unless-blocked model.
2. Distinguish authentication, authorization, `ALLOW`, `DENY`, `NOT_APPLICABLE`, and `INDETERMINATE`.
3. Build policies around **principal – action – resource – context** instead of simple role comparisons.
4. Design system behavior when new endpoints, permissions, roles, tenants, or resources are introduced.
5. Ensure REST, GraphQL, gRPC, worker, queue, webhook, and admin tool flows **create no authorization bypass paths**.
6. Apply defense in depth using IAM, data scoping, RLS, and private storage.
7. Handle policy service failures, missing attributes, stale caches, or changing permissions in a **fail-secure** manner.
8. Test that unauthorized requests **not only return HTTP errors, but also produce zero side effects**.

## 2. Proper Definition of Deny by Default

**Deny by default** is an authorization principle in which **the default final decision is deny**, switching to allow only when an intentionally designed policy proves that all mandatory conditions are met.

This can be expressed at the action level:

\[
\operatorname{Permit}(p,a,r,c)
=
\begin{cases}
\text{true}, & \text{when an authoritative policy returns a valid ALLOW}\\
\text{false}, & \text{in all other cases}
\end{cases}
\]

Where:

- \(p\): **principal** — user, workload, service account, or system job.
- \(a\): **action** — read, edit, delete, share, approve, refund, export data, etc.
- \(r\): **resource** — document, invoice, account, table row, API capability, etc.
- \(c\): **context** — tenant, timestamp, state, environment, approval, request source, policy version, etc.

This formula describes **the decision at the enforcement point**, not that every internal policy engine has only two outcomes. A PDP may distinguish multiple outcome types for diagnostics and policy combining, but the PEP **must never treat an unclear status as ALLOW**.

### Three Practical Rules

- **No matching allow rule → deny.**
- **Missing data needed to verify permission → do not execute.**
- **An applicable mandatory deny rule exists → do not permit merely because another allow rule also matches**, unless the system has an explicitly designed and approved combining policy.

### What Deny by Default Does Not Mean

| Misunderstanding | The Difference |
| --- | --- |
| "Block every request permanently" | The system must still have explicit allow rules for legitimate functions |
| "Just require login" | Authentication does not prove permission for an action/resource |
| "Only the admin role can do everything" | Admin privileges may be bounded by tenant, task, and expiration |
| "There is a default-deny firewall" | Network policy is only one layer; business authorization must still be checked |
| "Return 403 for any error" | Ambiguous results must be classified for operations, but must not cause side effects |
| "Not writing a deny rule means allow" | This is the exact mindset opposed to deny by default |

## 3. Comparing Allow by Default vs. Deny by Default

### Anti-pattern: Allow If Not on the Deny List

```ts
// INTENTIONALLY INSECURE.
function canDownloadDocument(user: User): boolean {
  return user.role !== "guest";
}
```

With a new `external_auditor` role, the expression returns `true` even though no rule permits downloading files. With `user.role=undefined` due to a mapping bug, the expression may also return `true`.

Similarly:

```ts
// WRONG: using negation of a blocklist as permission.
if (!blockedActions.includes(request.action)) {
  await executeSensitiveAction(request);
}
```

Any new action omitted from `blockedActions` will execute automatically.

### Explicit Allowlist Model

```ts
type Role = "viewer" | "editor" | "tenant_admin";

const permissions: Readonly<Record<Role, ReadonlySet<string>>> = {
  viewer: new Set(["document.read"]),
  editor: new Set(["document.read", "document.edit"]),
  tenant_admin: new Set([
    "document.read",
    "document.edit",
    "document.share",
    "document.delete"
  ])
};

function hasRoleAction(
  role: unknown,
  action: string
): boolean {
  if (typeof role !== "string" ||
      !Object.prototype.hasOwnProperty.call(permissions, role)) {
    return false;
  }
  return permissions[role as Role].has(action);
}
```

This avoids **unknown roles/actions automatically receiving privileges**. However, it is only a **role–action check** and does not yet prove the user may act on a **specific document**. To be complete, tenant, ACL, ownership, classification, state, and prohibitive rules must still be verified.

### Impact Matrix When the System Changes

| Change | Allow by Default | Deny by Default |
| --- | --- | --- |
| Adding a new role | May be permitted because it is absent from the deny list | Has no permissions and is denied |
| Adding a data export endpoint | May skip old checks if routing fails to cover it | Not exposed/cannot run until policy is attached |
| Adding `payment.refund` action | May become enabled because it is "not blocked" | Usable only by principals with explicit permission |
| Missing `tenantId` or ACL | May fall back to global scope | Cannot resolve permission → does not execute |
| Policy service timeout | Risks skipping check to preserve availability | Does not execute actions requiring a permission decision |
| Newly created resource | May inherit public access unintentionally | Private until a valid sharing policy is applied |

**The value of deny by default lies in resilience to change**: when a developer forgets to write a rule for a new case, the initial consequence is an unworking feature rather than unauthorized data exposure.

## 4. Authentication Is Not Authorization

A system cannot implement deny by default properly if it equates "we know who sent it" with "they are allowed to do it."

- **Authentication:** proof of who the caller is — session, token, workload identity, mTLS, etc.
- **Authorization:** is the caller allowed to perform the action on the resource in the current context?
- **Validation:** is the input properly formatted and within bounds?
- **Business invariants:** is the resource in a valid state for the action?

A request with a valid JWT and schema-compliant input can still be **unauthorized** to delete another tenant's document.

```text
Valid token for user_A
  ≠ user_A is allowed document.delete
  ≠ user_A is allowed to delete document_B1
  ≠ document_B1 is in a deletable state
```

### Example

User A has `document.read` on D1, but not `document.share`. The API receives:

```http
POST /documents/D1/share HTTP/1.1
Authorization: Bearer <valid-token>
Content-Type: application/json

{"recipientId":"user_B","permission":"document.read"}
```

The token may authenticate user A accurately. **Deny by default** still requires `document.share` to be granted on D1 and recipient B to be within permitted scope. Share permission cannot be inferred from read permission.

## 5. Principal – Action – Resource – Context

A proper permission check needs enough information to separate **general capability** from **object-specific authority**.

| Attribute | Example | Authoritative Source |
| --- | --- | --- |
| Principal | `user_17`, `report_worker` | Verified identity/session/workload authentication |
| Action | `invoice.approve` | Server-selected operation from endpoint/use case |
| Resource | Invoice I1 belonging to tenant A | Trusted metadata/database |
| Tenant | Tenant A of which user is a member | Trusted membership/tenant authorization |
| Ownership/relationship | User is owner/editor/viewer of D1 | Verified ACL/ReBAC/domain relationship |
| Business state | Invoice is `SUBMITTED` | Authoritative record at decision time |
| Approval/SoD | Independent approval exists for the action | Workflow approval with scope/version/TTL |
| Time/environment | Grant is active, request is in production | Policy/time source and environment |
| Sensitivity | Resource is `RESTRICTED` | Authoritative data classification |

### Never Accept Decision-Critical Attributes from the Client

```json
{
  "documentId": "D1",
  "tenantId": "tenant_B",
  "role": "admin",
  "isAuthorized": true,
  "skipPolicy": true
}
```

The client may propose the target object; it **must not self-assert** roles, tenant memberships, policy decisions, or security bypass flags. The server must map `documentId` to the real resource and evaluate permissions using trusted principal/context data.

### "Owner" Is Not a Blank Check

A policy may let an owner edit a draft while **forbidding deletion of documents under legal hold**, exporting overly sensitive data, or altering organization-level roles. Ownership is a policy input attribute, not an unconditional ALLOW.

## 6. Policy Outcomes: Permit, Deny, Not Applicable, Indeterminate

Some policy engines return only booleans. Complex systems often need to distinguish four outcomes internally:

| Outcome | Meaning | Action at PEP |
| --- | --- | --- |
| `PERMIT` or `ALLOW` | Valid allow rule applies after policy combining | May execute, provided all other mandatory conditions hold |
| `DENY` | Prohibitive rule applies or policy denies | Do not execute |
| `NOT_APPLICABLE` | No policy matches the request/action/resource | **Do not execute** |
| `INDETERMINATE` | Missing attributes, policy error, or unable to evaluate | **Do not execute** |

**Key point:** `NOT_APPLICABLE` does not mean "not forbidden"; it means **no basis for granting permission**.

### PEP Pseudocode

```ts
type Decision =
  | { kind: "PERMIT"; policyId: string; version: string }
  | { kind: "DENY"; reasonCode: string }
  | { kind: "NOT_APPLICABLE" }
  | { kind: "INDETERMINATE"; errorCode: string };

function enforce(decision: Decision): void {
  if (decision.kind !== "PERMIT") {
    throw new AccessDenied();
  }
}
```

In a real application, unavailable policy errors should be distinguished from DENY in **auditing/observability** for operational response. Neither, however, must produce sensitive side effects without a PERMIT.

### Do Not Handle Errors with Ambiguous Truthy/Falsy Values

```ts
// INTENTIONALLY WRONG: undefined or error is turned into true.
try {
  return await policyService.check(request);
} catch {
  return true;
}
```

`catch { return true }` is **fail-open**: right when permissions cannot be verified, the system allows instead of denying.

## 7. Policy Combining and ALLOW/DENY Conflicts

A user may simultaneously satisfy multiple rules:

- Tenant admin role allows reading documents in the tenant.
- `RESTRICTED` document classification forbids exporting raw files.
- A special grant allows reading metadata without viewing content.
- Legal hold policy forbids deletion.
- Operational policy forbids tasks once approval expires.

The system needs a **well-defined policy combining algorithm**, independent of arbitrary rule list order.

### Common Models

- **Deny-overrides:** if an applicable mandatory deny rule matches, deny even if another rule permits.
- **Permit-overrides:** a matching permit rule can override deny; suitable only when the threat model and policy intent genuinely require it, and must be evaluated carefully.
- **First-applicable:** the first matching rule decides; ordering becomes a security factor.
- **All-required / intersection:** multiple independent condition groups must all permit, e.g., user permission **and** workload permission **and** domain invariant.

**No combining algorithm is automatically safe in every case.** However, for **mandatory prohibitive constraints** like cross-tenant isolation, legal hold, or classification policies, letting a general permit rule override a deny is a major risk.

### Compositional Design Illustration

```text
PERMIT only when:
  principal is valid
  AND allow rule for action/resource matches
  AND membership/tenant scope is valid
  AND data has sufficient attributes to evaluate
  AND no mandatory deny rule applies
  AND business state/approval is valid
  AND enforcement point holds appropriate infrastructure privileges

Any mandatory condition false/indeterminate:
  DO NOT EXECUTE
```

### Common Rule-Ordering Bug

```ts
// WRONG: broad admin rule runs first, ignoring RESTRICTED prohibition.
if (actor.role === "tenant_admin") return "PERMIT";
if (resource.classification === "RESTRICTED") return "DENY";
```

A better approach is applying **mandatory constraints** independently before issuing a final permit, or using a policy engine with tested combining semantics:

```ts
if (resource.classification === "RESTRICTED" &&
    action === "document.export_raw") {
  return { kind: "DENY", reasonCode: "RESTRICTED_EXPORT" };
}
if (await hasExplicitPermission(actor, action, resource)) {
  return { kind: "PERMIT", policyId: "document-rule", version: "v3" };
}
return { kind: "NOT_APPLICABLE" };
```

The example illustrates a single mandatory rule; in practice, all relevant policies must be combined and evaluation errors handled properly.

## 8. RBAC, ABAC, and ReBAC All Require Deny by Default

### Role-Based Access Control (RBAC)

RBAC assigns permissions to roles. A **new role** has no permissions until explicitly granted.

| Role | `document.read` | `document.edit` | `document.share` | `document.export_raw` |
| --- | --- | --- | --- | --- |
| Viewer | Conditional | No | No | No |
| Editor | Conditional | Conditional | No | No |
| Tenant admin | Conditional | Conditional | Conditional | Per data policy |
| Unknown role | No | No | No | No |

"Conditional" means additional resource/tenant/state checks are required, not just role alone.

### Attribute-Based Access Control (ABAC)

ABAC relies on user, resource, and environment attributes. When a **mandatory** attribute is missing, do not assume a favorable value:

```text
ALLOW document.export if:
  actor.tenantId == document.tenantId
  AND actor.clearance >= document.classification
  AND document.exportAllowed == true
  AND grant.expiresAt > now
```

If `document.classification` or `grant.expiresAt` cannot be read, that is not evidence for allowing access.

### Relationship-Based Access Control (ReBAC)

ReBAC relies on relationships such as owner, project member, reviewer, or document viewer.

```text
user A --member_of--> project P
document D --belongs_to--> project P
user A --can_read--> document D   (only when policy validly derives it)
```

If the relationship graph finds no valid authorization path, **never default to assuming the user has permission just because they share an organization or guessed a document ID**.

### Avoiding Misconceptions When Combining Models

RBAC, ABAC, and ReBAC can be combined. However:

- Holding a role does not override a mandatory deny.
- Having a membership relationship does not grant privileges in another tenant.
- Receiving an ABAC attribute from the client does not make it trusted.
- An "unable to evaluate" policy must never return PERMIT.

## 9. End-to-End Example: Multi-Tenant SaaS Document API

Assume a document management platform has:

- `tenant_A` and `tenant_B`.
- User U belongs to tenant A with permission to view document D1.
- D2 belongs to tenant B.
- D1 can be in `DRAFT`, `ACTIVE`, `ARCHIVED`, or `DELETED` state.
- Documents carry classification `PUBLIC`, `INTERNAL`, or `RESTRICTED`.
- User permissions come from memberships, ACLs, and business policies.
- File contents reside in private object storage.

### Invariants

**I1:** U cannot read D2 by guessing `documentId` or altering `tenantId` in the request.

**I2:** `document.read` permission does not imply `document.share`, `document.delete`, or `document.export_raw`.

**I3:** A `RESTRICTED` resource cannot be exported in violation of mandatory policy even if the actor holds a broad `tenant_admin` role.

**I4:** Without an explicit ALLOW, do not return bytes, signed URLs, export files, or cached sensitive content.

**I5:** HTTP, GraphQL, workers, admin tools, and internal APIs uphold equivalent invariants.

**I6:** Newly created resources default to private, shared only when a grant is intentionally issued.

### An Object Access Matrix

| Principal | Action | Resource | Expected Decision |
| --- | --- | --- | --- |
| U tenant A | `read` | D1 granted | PERMIT |
| U tenant A | `read` | D2 tenant B | DENY |
| U tenant A | `share` | D1 lacking share grant | DENY |
| Tenant admin A | `delete` | D1 under legal hold | DENY |
| Reviewer A | `approve` | D1, not an approver | DENY |
| Unknown principal | `read` | Internal D1 | DENY |
| Anonymous | `read` | Explicitly published public page | May PERMIT per public policy |
| Exporter workload | `export` | Job scoped to tenant A | PERMIT within scope |
| Exporter workload | `export` | Job missing grant or tenant B | DENY |

**Deny by default does not make public resources impossible.** A public resource can have an explicitly defined **allow rule for anonymous**, restricted to public fields and actions.

## 10. API Design: From Thin Controllers to Secure Use Cases

### Anti-pattern: Generic Role Check in Controller

```ts
// INTENTIONALLY INSECURE.
app.get("/documents/:id", requireLogin, async (req, res) => {
  if (req.user.role !== "guest") {
    const document = await database.documents.findById(req.params.id);
    return res.json(document);
  }
  return res.sendStatus(403);
});
```

This authenticates the user but fails to check **which tenant owns the document**, what action is being executed, and which fields may be returned.

### Designing an Explicit Security Contract

```ts
type VerifiedActor = Readonly<{
  userId: string;
  activeTenantId: string;
}>;

type DocumentMeta = Readonly<{
  id: string;
  tenantId: string;
  classification: "PUBLIC" | "INTERNAL" | "RESTRICTED";
  state: "ACTIVE" | "ARCHIVED" | "DELETED";
  version: number;
}>;

type AuthorizationRequest = {
  actor: VerifiedActor;
  action: "document.read" | "document.share" | "document.delete";
  resource: DocumentMeta;
};

async function readDocument(
  actor: VerifiedActor,
  documentId: string
) {
  // Tenant scope must come from verified identity.
  const doc = await documents.findScoped({
    documentId,
    tenantId: actor.activeTenantId
  });
  if (!doc || doc.state === "DELETED") {
    throw new ResourceUnavailable();
  }

  const decision = await policy.evaluate({
    actor,
    action: "document.read",
    resource: doc
  });
  if (decision.kind !== "PERMIT") {
    throw new AccessDenied();
  }

  const fields = permittedProjection(decision, doc);
  return documents.readFields(doc.id, fields);
}
```

This is **educational pseudocode**. Implement `VerifiedActor` from trusted authentication sources, avoiding JSON **type assertions**; `findScoped` and `readFields` must enforce proper scope; `permittedProjection` must derive from verified policy. Critical read/write conditions must be backed by appropriate transactions/versioning/constraints.

### Controllers Must Not Mint Permissions

```ts
app.get("/documents/:id", async (req, res) => {
  const actor = await requireVerifiedActor(req);
  const id = parseDocumentId(req.params.id);

  const result = await documentUseCases.readDocument(actor, id);
  res.setHeader("Cache-Control", "private, no-store");
  return res.json(result);
});
```

The controller only coordinates. It never accepts `isAdmin`, `skipAuthorization`, or self-asserted `tenantId` flags and turns them into ALLOW.

## 11. Do Not Let New Endpoints Default to Public

In an API with dozens of routes, bugs frequently come from a new endpoint or legacy alias lacking middleware/policy attachment.

### Anti-pattern: Protecting Only Listed Routes

```ts
// WRONG: routes outside protectedRoutes can be accessed freely.
const protectedRoutes = ["/billing", "/admin"];

app.use((req, res, next) => {
  if (!protectedRoutes.some(path => req.path.startsWith(path))) {
    return next();
  }
  return requireLogin(req, res, next);
});
```

When `/exports` or `/api/v2/documents/:id/raw` is added, the route may go unprotected. New gRPC, WebSocket, GraphQL, or webhook paths can similarly fall outside the middleware.

### Design: No Policy, No Exposed Operation

Every route can be modeled with mandatory metadata:

```ts
type RoutePolicy =
  | { access: "public"; publicPolicyId: string }
  | { access: "authenticated"; action: KnownAction }
  | { access: "service"; action: KnownServiceAction };

function registerRoute(
  route: RouteDefinition,
  policy: RoutePolicy | undefined
) {
  if (!policy) throw new Error("ROUTE_WITHOUT_AUTHORIZATION_POLICY");

  if (policy.access === "public") {
    assertApprovedPublicPolicy(policy.publicPolicyId);
  }
  router.register(route, enforceRoutePolicy(policy));
}
```

This is a **design pattern**: not every framework needs this exact syntax, but the idea is that **a policy must be specified before a route is ready to serve**. A "public" route must be an explicit decision, not the default when a developer forgets an annotation.

### For New Actions

- A new action **does not inherit permissions** from a similar action.
- Permission enum/schema updates must have owners and reviews.
- New roles do not receive new actions by default unless policy explicitly states so.
- New API versions and path aliases must pass through equivalent enforcement.
- WebSocket subscriptions, gRPC methods, GraphQL fields, and batch jobs also require action mappings.

## 12. New Resources and Default Permissions

Deny by default applies from **resource creation**. If a new file is created and its ACL is changed from public to private afterward, a window of exposure may exist.

### Secure Creation Defaults

| Resource Type | Purpose-Appropriate Default |
| --- | --- |
| User document | Private within owner/tenant scope, not shared publicly |
| Object storage | Private; only required identities hold access |
| New project | No members beyond creator/explicit org policy |
| New API key | Minimal scope, no admin granted by default |
| New user | Baseline role with required privileges, no admin attached |
| New service account | Zero privileged actions until granted |
| New queue/topic | Restricted producer/consumer ACLs |
| New database table | Role-scoped access, no broad default grants |
| New feature/endpoint | Not public until a policy is declared |
| Signed URL | Issued only when permitted, with appropriate scope/TTL |

**An application with public features can still be deny by default** if "public" is an explicit policy applied to the **exact resource and data**.

### Inherited Permissions

When child documents inherit permissions from a parent project, define:

- Which permission types are inherited?
- Can a child resource carry a more sensitive classification?
- Does a deny policy on the child override an allow on the parent?
- When moving a document to another project, how are existing ACLs and signed URLs handled?
- Could parent relationships form cycles or suffer from incomplete relational data?

"Same project" must not count as ALLOW for every action if the contract imposes additional conditions.

## 13. Authorization in Multi-Tenant Systems

**Tenant isolation** is a critical special case: a principal may be valid and hold a high role in tenant A, yet have **zero rights in tenant B**.

### Common Pitfall

```ts
// WRONG: takes tenant from client, uses credential that reads all tenants.
const tenantId = req.headers["x-tenant-id"];
const invoices = await db.invoices.findAll({ tenantId });
```

If the user changes `X-Tenant-Id` to B, the query can return B's data.

### Safer Model

1. Authenticate user/workload identity.
2. If the user selects an active tenant, verify the user **is a member and holds permissions in the chosen tenant**.
3. Establish tenant context from an authoritative source.
4. Retrieve resource metadata by ID and verified tenant scope.
5. Evaluate permissions on object/field/action.
6. Keep queries, caches, queues, storage, and audits within the proper scope.

### Do Not Trust a Route Tenant as Permission

```http
GET /tenants/tenant_B/invoices/inv_900 HTTP/1.1
Authorization: Bearer <token-user-A>
```

This path expresses the **requested intent** for tenant B. It does not prove user A has access to tenant B. The server must verify membership/authorization relationships before proceeding.

### When a User Belongs to Multiple Tenants

Separate:

- The list of tenants the user is a member of.
- The active tenant for the request.
- Roles/permissions **per tenant**.
- Which tenant owns the resource.
- Specially approved cross-tenant actions, if any.

A `tenant_admin` role in tenant A is not equivalent to `tenant_admin` across the whole system.

## 14. Database Scoping and Row-Level Security (RLS)

Application authorization is mandatory, and **defense in depth** can place additional limits in the database.

### Scoped Query Example

```sql
SELECT id, tenant_id, total_amount, status
FROM invoices
WHERE id = $1
  AND tenant_id = $2;
```

`$2` must come from verified tenant context, not a self-asserted header.

### PostgreSQL RLS Illustration

```sql
-- Demo: uses text tenant_id to focus on RLS;
-- production systems choose schema/data types per domain.
CREATE TABLE tenant_documents (
  id text PRIMARY KEY,
  tenant_id text NOT NULL,
  body text NOT NULL
);

ALTER TABLE tenant_documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE tenant_documents FORCE ROW LEVEL SECURITY;

-- Applies to an appropriately configured application role.
CREATE POLICY tenant_read_policy
  ON tenant_documents
  FOR SELECT
  TO app_document_reader
  USING (
    tenant_id = current_setting('app.tenant_id', true)
  );

-- No INSERT/UPDATE/DELETE policies for this role:
-- those operations are not open by default.
```

Understand carefully:

- The DB role must actually be subject to RLS; superusers and roles with `BYPASSRLS` can skip it.
- Table owners receive special treatment; `FORCE ROW LEVEL SECURITY` helps apply policies to owners where appropriate, but does not stop superusers/`BYPASSRLS`.
- `current_setting(..., true)` may be unset; when it does not match a tenant, the predicate admits no matching rows.
- `app.tenant_id` context **must not come from unverified request data**. If a compromised process can set arbitrary values, RLS relying solely on a session variable provides no isolation against a compromised process.
- With connection pools, set context scoped to the transaction and prevent state leaking from prior requests.
- A `FOR SELECT` policy does not authorize mutations; review other policies and DB grants.
- RLS does not inherently understand business permissions like `invoice.approve`, separation of duties, or approval versions.

### Transaction-Local Tenant Context

```sql
BEGIN;
SET LOCAL app.tenant_id = 'tenant_A';
SELECT id, body FROM tenant_documents;
COMMIT;
```

This only illustrates DB context lifecycle. In production, `tenant_A` must be authoritative, driver/pool modes must be tested, and workloads need least-privilege DB roles. Never treat a `SET LOCAL` in code as complete proof of every security boundary.

## 15. Database Deny by Default Differs from Object Permissions

If a DB account is granted `SELECT` on a table, that does not mean every user going through the service may view every row.

```text
DB credential:
  "The application may read the invoices table as a technical privilege."

Business authorization:
  "User A may read invoice I belonging to tenant A,
   in an eligible state, with a permitted subset of fields."

The two decisions belong to different domains.
```

### Why Not Use DB Superuser for Every API?

A bug missing a tenant filter under a superuser credential can expose system-wide data. With restricted roles and data policies, the same bug can have a smaller blast radius.

### Default-Deny in Migrations and Admin Tools

Migrations/schema maintenance may need elevated privileges. Those are **special paths** with dedicated roles, expiration, scope, review, and auditing — not a reason to grant full privileges to the runtime API and omit authorization.

## 16. Query Filters, Field-Level Permissions, and Result Lists

A `GET /documents` API typically returns a list rather than a single object. Checking only `document.read` role without scoping each record can expose metadata from other tenants.

### Choose One of Two Clear Contracts

- **Query constrained at the source:** fetch only rows within authoritative scope, combining row/resource policies and field authorization.
- **Fetch candidate set then filter by policy:** only when volume and risk model permit, ensuring unfiltered data is never logged/cached/returned and no unauthorized side effects occur.

Avoid:

```ts
// WRONG: checks only role, then returns all rows.
if (actor.permissions.includes("document.read")) {
  return db.documents.findAll();
}
```

### Field-Level Deny by Default

A user allowed to read metadata is not automatically allowed to view:

- Raw content.
- API keys attached to the document.
- Internal notes.
- Personal email addresses.
- Sensitive IDs or redacted content.
- Direct download links or signed URLs.
- Aggregated report data that could reveal restricted fields.

When adding a new field to a schema, the response must not expand automatically because the code runs `SELECT *` or serializes the entire ORM entity.

A safe pattern is **positive projection**:

```ts
function publicDocumentDto(doc: DocumentEntity) {
  return {
    id: doc.id,
    title: doc.title,
    updatedAt: doc.updatedAt
  };
}
```

Deciding which fields are returned must still align with policy/resource classification. **Positive projection reduces leaks when adding new fields**, but does not replace object authorization.

## 17. GraphQL: Deny by Default at Fields and Resolvers

GraphQL typically exposes a single HTTP endpoint. Checking authentication only at `POST /graphql` allows inner fields or mutations to access unauthorized data.

### Risk Example

```graphql
query {
  document(id: "D1") {
    id
    title
    ownerEmail
    rawDownloadUrl
    auditEvents {
      actorEmail
    }
  }
}
```

Even if the user may read `title`, they may not be permitted to read `ownerEmail`, `auditEvents`, or generate `rawDownloadUrl`.

### Design Approach

1. Resolvers load resource metadata within trusted scope.
2. Check actions **per field/operation type** when fields carry different permissions.
3. Never deserialize `isAdmin` or `tenantId` from GraphQL variables as permissions.
4. For collections, filter data per policy and enforce query depth/complexity limits.
5. DataLoader/cache keys must include principal/tenant/projection; do not share privileged data through caches.
6. Mutations must enforce transactions, idempotency, and state checks.
7. New fields do not expose sensitive data by default prior to review.

**Do not rely on the UI not querying that field.** Clients can send arbitrary GraphQL queries.

## 18. gRPC, WebSocket, and Subscriptions

A gRPC method may bypass REST middleware; a long-lived WebSocket connection can outlive permission changes.

Requirements:

- Authenticate identity upon channel establishment per contract.
- **Authorize each RPC/operation or subscription** whenever actions/resources change.
- Never treat an authenticated connection as blanket authority for all messages.
- For subscriptions, define tenant/resource scope and revocation handling.
- Never allow arbitrary client-chosen topics or channels to listen to another tenant's data.
- Bound batch sizes, event fan-out, stream duration, and resource exhaustion.
- When the service cannot verify a grant, do not emit sensitive data.

A WebSocket `subscribe("tenant_B:invoices")` from a tenant A user must be denied even if the connection is open and the token carries a valid signature.

## 19. Queues, Workers, and Async Jobs: Deny by Default at Execution

An API might check permissions at job creation, while a worker runs later with credentials able to read many tenants.

### Anti-pattern

```ts
// WRONG: worker trusts a permission flag passed by the producer.
async function executeExportJob(message) {
  if (message.allowed !== false) {
    await exportAll(message.tenantId);
  }
}
```

When `allowed` is absent, `undefined !== false` evaluates to true: **no permission proof, yet allowed**.

### Authoritative Job Design

```json
{
  "jobId": "export_871",
  "jobType": "TENANT_DOCUMENT_EXPORT",
  "requestedBy": "user_A",
  "tenantId": "tenant_A",
  "resourceIds": ["D1", "D2"],
  "authorizationMode": "RECHECK_AT_EXECUTION",
  "status": "PENDING",
  "expiresAt": "2026-12-03T12:00:00Z",
  "version": 1
}
```

This record **must be created by a permission-checked use case**, not a client-injected JSON message. The queue may carry only `jobId`. The worker reads the trusted job store, validates job type/scope/state/grant and permissions at runtime, and only then accesses raw DB/storage.

### Recheck and Durable Grants

Two options can be valid depending on business needs:

- **Recheck at execution:** the worker checks policies/permissions active at execution time.
- **Durable scoped grant:** the job receives a grant with explicit scope, expiration, and revocation terms at creation; the worker verifies that grant.

Whichever option is used, **missing grants or unverifiable permissions must not become ALLOW**. Never fall back to an admin account when the requesting user lacks permissions.

### Broker ACLs and DLQs

- Producers may publish only authorized job types/topics.
- Consumers may read/ack only appropriate queues.
- DLQ replay must go through an authorized, scoped, and audited operation.
- Replaying old jobs must evaluate expiration, revocation, and idempotency.
- Workers must use least-privilege credentials for the task.

An internal queue is not automatically a "trusted source" for all actions.

## 20. Service-to-Service and Acting on Behalf of Users

Service B may authenticate service A via mTLS, but **A being a valid caller does not prove an end-user has permission to ask B for any action**.

```mermaid
flowchart TD
    U[User tenant A] --> A[Frontend API]
    A -->|Valid workload identity| B[Reporting Service]
    B --> P{Caller + delegated scope + resource authz}
    P -->|PERMIT| D[(Scoped data)]
    P -->|DENY / missing / error| X[No side effect]
    A -. Does not grant allTenants privilege .-> P
```

B needs to know:

- Which service is the immediate caller?
- Is that caller permitted to invoke this capability?
- Is the task running **on behalf of someone** or as a system-owned job?
- Is there a trusted grant/OBO token with proper issuer, audience, action, resource, and expiration?
- Does the tenant scope match the resource?
- Are approval/SoD mandatory?

**Deny by default** at the target service prevents a low-privilege service from exploiting an intermediary service's credentials to execute privileged actions (*confused deputy*).

### Never Fall Back to System Admin When User Is Missing

```ts
// WRONG: missing user context runs as system privilege.
const principal = request.user ?? SYSTEM_ADMIN;
```

When no user is present, the system must **explicitly identify an authorized system-owned workflow**, never treating missing information as a reason to assume a privileged principal.

## 21. Cloud IAM, Secret Manager, and Storage

Deny by default in the application is only one layer. If every workload can read all secrets and buckets, an application bug still has a huge blast radius.

### Infrastructure Boundaries to Review

| Resource | Target Default-Deny Behavior |
| --- | --- |
| Service account/IAM role | Zero sensitive permissions before explicit grants |
| Secret manager | Workloads read only secrets needed for their task |
| Object storage | Objects private, bucket policies restricted; never auto-public |
| KMS | Only identities with exact key/action rights may decrypt |
| Queue/broker | Producer/consumer ACLs per topic/action |
| Database | Roles hold only required GRANTs, RLS/row filters where appropriate |
| Network egress | Reach only required destinations/ports, controlling SSRF |
| CI/CD | Untrusted builds lack deploy rights or access to production secrets |
| Control plane | Prevent user-plane workloads from editing IAM/Deployments of privileged services |

### Resource Names Are Not Permissions

A bucket named `private-documents` can still be public if its policy is wrong. A namespace named `admin` does not stop other workloads with valid credentials from reading data. Inspect **effective permissions**, rather than inferring from names.

### A Signed URL Is Temporary Access Authority

Generating a signed URL issues a **bearer capability**. The system must check permissions before issuing the URL, bind object/method/TTL, minimize link leakage, and understand the provider's revocation mechanics. Do not issue long-lived URLs when a user only needs to view a file once.

## 22. Default Deny in Approval Workflows and Separation of Duties

An invoice may be approved by:

- An eligible role.
- An approver distinct from the creator per policy.
- An amount within limits.
- A resource in `SUBMITTED` state.
- Content/version matching the reviewed revision.
- An unexpired approval.

An `approved=true` flag in a request or cache record **is insufficient** if these conditions are unverified.

### Workflow Illustration

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> SUBMITTED: Authorized submitter
    SUBMITTED --> APPROVED: Valid approver + SoD + version
    SUBMITTED --> REJECTED: Authoritative rejection rule
    SUBMITTED --> SUBMITTED: No PERMIT / missing info
    APPROVED --> EXECUTING: Worker verifies validity/version
    EXECUTING --> COMPLETE: Side effect confirmed
    EXECUTING --> RECONCILE: External outcome unclear
```

If the user lacks approval rights, the invoice **must not transition to APPROVED**, no outbox event leading to payment is emitted, and no external provider command is issued.

### Deny by Default Is Not Admin Fallback

When the policy service fails to respond, **do not retry the action as `SYSTEM_ADMIN`**. If business needs require emergency actions, build a **separate break-glass workflow** with conditions and auditing, not a `skipPolicy=true` option.

## 23. Break-Glass and Exceptions: "Special Allowances" Must Still Be Explicit

Some environments need emergency access for recovery or incident investigation. Deny by default does not forbid exceptions, but exceptions require a **defined workflow**:

1. Who is authorized to initiate a break-glass request?
2. Are MFA, purpose verification, a ticket, or independent approval required?
3. What is the maximum resource/action scope?
4. How long does the permission last and how is it revoked?
5. Is audit logging enforced somewhere the actor cannot easily alter?
6. Are real-time alerts and post-incident reviews in place?
7. Are ordinary users prevented from calling break-glass paths via proxies/workers?

### Anti-pattern

```ts
// WRONG: any authorization failure turns into emergency privilege.
try {
  await authorize(actor, action, resource);
} catch {
  return privilegedExecute(action, resource);
}
```

### Proper Model

A break-glass action is a **separate protected operation** with verified identity and scoped temporary capability. It must never trigger automatically on timeouts or code errors.

## 24. Policy Service Unavailable: Fail Securely Instead of Fail-Open

In distributed systems, the PDP/IdP/database can be slow, time out, or fail. The PEP must distinguish:

| Situation | Appropriate Handling |
| --- | --- |
| No authenticated principal | Disallow private operations |
| Valid principal lacking permission | DENY, zero side effects |
| Policy `NOT_APPLICABLE` | No basis for ALLOW → deny |
| Policy `INDETERMINATE` | Do not execute sensitive tasks; log error and monitor |
| Policy service timeout | Do not auto-allow to preserve availability |
| Expired ALLOW cache | Do not treat as fresh unlimited permission |
| Resource metadata fails to load | Do not infer public/owner by default |
| DB or queue unavailable | Do not claim mutation succeeded |
| Provider response fails schema | Do not treat as a successful business state |
| New route lacks policy | Block at registration/deploy or runtime |

### May Cached Content Be Served When the PDP Fails?

**Explicitly designed and approved** cases may exist, such as public content or a resource with an active, time-bounded capability. Distinguish carefully:

- **Data cache:** does not prove the current caller has permission.
- **Decision cache:** must bind principal/action/resource/tenant, TTL, and revocation rules.
- **Active grant/capability:** usable per contract, without widening action/scope.
- **Sensitive mutations:** should not rely on a generic stale `ALLOW` to skip mandatory checks.

Never keep a global `lastKnownAllowed=true` variable as a "recovery" plan.

## 25. Caching, TOCTOU, and Changing Permissions

Authorization is a **context- and time-dependent** decision. Permissions can change:

- User has a role revoked.
- Resource changes tenant/owner/classification.
- Grant expires.
- Document moves to `RESTRICTED`.
- Approval is invalidated after content changes.
- Service account/token is revoked.
- Policy is updated.

### A Dangerous Cache Key

```ts
// WRONG: user was once permitted to do something.
authorizationCache.set(userId, true);
```

If every subsequent request only checks that boolean, the user can act on other objects, other tenants, or more sensitive actions.

### Scoped Cache Model

```text
key = principal | tenant | action | resource |
      resourceVersion | policyVersion | grantEpoch
value = explicit decision + expiry

When no valid entry exists or revocation is uncertain:
  do not infer PERMIT
```

This is a model; not every system stores every field identically. The goal is ensuring the cache never turns a decision in **context A** into permission in **context B**.

### Time-of-Check to Time-of-Use (TOCTOU)

```text
t0: API checks whether user has invoice.approve on I
t1: Amount of I changes
t2: API writes status=APPROVED via raw UPDATE

The decision at t0 may no longer apply to the content at t2.
```

Use transactions, version/conditional updates, rechecks, or version-bound grants. **Deny by default at the check step is insufficient if the write step fails to enforce invariants the policy depends on.**

```sql
UPDATE invoices
SET status = 'APPROVED',
    version = version + 1
WHERE id = $1
  AND tenant_id = $2
  AND status = 'SUBMITTED'
  AND version = $3
RETURNING id, version;
```

This query prevents mutations when state/version changes. It **does not replace principal authorization and separation of duties**, which must be verified from authoritative data.

## 26. Error Responses: Denying Without Leaking Extra Information

When denying, error messages must not leak data:

```json
{
  "error": "ACCESS_DENIED",
  "documentOwnerEmail": "owner@example.test",
  "tenantName": "Secret Acquisitions"
}
```

Even without returning document content, the error body can reveal **existence, owner, tenant, or sensitive data**.

### Common HTTP Statuses

| Status | Situation | Notes |
| --- | --- | --- |
| `401 Unauthorized` | No valid authentication; usually includes challenge mechanism | Standard HTTP name is Unauthorized, though semantics mean lacking valid authentication |
| `403 Forbidden` | Authentication may be valid, but action is not permitted | Do not attach out-of-scope metadata |
| `404 Not Found` | Does not exist or existence is intentionally hidden | Can be used to reduce object enumeration per policy |
| `409 Conflict` | Version/state no longer matches | Do not let conflicts bypass authorization |
| `503` or suitable internal error | PDP/IdP unavailable | Do not execute action; client must not see internal secrets |

**No single status code automatically guarantees safety.** What matters is **zero unauthorized side effects**, no data leakage, and accurate error classification in audits.

### Enumeration Risk via Timing and Metadata

Even when returning `404` for wrong-tenant objects, large differences in latency, response size, or rate-limit counters can leak information. Assess sensitivity and test empirically; never promise to eliminate every side channel simply by swapping status codes.

## 27. Auditing Denial Decisions

Deny by default also needs **observability** to tell whether valid users lack permissions due to misconfiguration or anomalous probing is occurring.

Consider logging:

- Verified principal/workload.
- Sanitized tenant, action, and resource reference.
- Outcome `PERMIT/DENY/NOT_APPLICABLE/INDETERMINATE`.
- Policy ID/version, reason code.
- Request/job/trace ID.
- Timestamp and entry point.
- Whether side effects actually occurred.
- Retry count or grant/approval reference when relevant.

**Never log tokens, API keys, private keys, raw bodies, or unnecessary PII.** Audit storage itself is a data asset requiring authorization, tamper resistance, and proper retention.

### Do Not Let Audit Substitute for Blocking Bypasses

An endpoint returning `403` after it already:

- Created an export job.
- Sent an email containing the document.
- Issued a signed URL.
- Called a refund API.
- Wrote a role grant record.

... means **deny by default has failed**. Permission checks must occur **before security-sensitive side effects**, and asynchronous paths must preserve the same invariants.

## 28. Designing Explicit Public Access

A common misconception is that deny by default forbids public pages. In reality, **public access is also an intentional allow rule**.

Example:

```text
Route: GET /public/articles/{id}

Principal: anonymous permitted
Action: article.read_published
Resource: article with state=PUBLISHED and publicVisibility=true
Projection: title, summary, publicBody
Constraints: do not return drafts, author private notes, admin metadata
```

If the article transitions to `DRAFT` or `privateVisibility`, the policy no longer matches and requests are denied/hidden appropriately.

### What Not to Do

```ts
// WRONG: missing header means public.
if (!req.headers.authorization) {
  return readAnyResource(req.params.id);
}
```

Public access must flow through a **resource-specific policy**; never rely simply on the client not being logged in.

## 29. Defense in Depth and Bypass Paths

A system with authorization middleware on REST may still have other paths:

```mermaid
flowchart TD
    U[User / Client] --> REST[REST PEP]
    U --> GQL[GraphQL PEP]
    U --> WS[WebSocket PEP]
    REST --> UC[Authorized Use Case]
    GQL --> UC
    WS --> UC
    Q[Queue / Worker PEP] --> UC
    CLI[Admin / CLI with dedicated policy] --> UC
    UC --> D[Domain rules]
    D --> DB[(Scoped DB / RLS)]
    D --> ST[(Private storage / IAM)]
    LEG[Legacy raw endpoint] -. Bypass must be removed .-> DB
```

### Check Every Path

1. HTTP GET/POST/PUT/PATCH/DELETE.
2. REST aliases and legacy API versions.
3. GraphQL queries/mutations/subscriptions/fields.
4. gRPC methods and streaming.
5. WebSocket messages/topics.
6. Queues/workers, schedulers, job replays/DLQs.
7. Webhooks/callbacks and service-to-service calls.
8. CLI, support tools, batch/migration jobs.
9. Raw databases, object storage, caches/CDNs.
10. IAM, CI/CD, control plane, and credential issuance paths.

**Deny by default has no effect if an attacker finds an entry point that bypasses the required policy.** The solution is non-bypassable enforcement points, consistent policies, and infrastructure privileges that minimize harm.

## 30. Threat Model: How Deny by Default Breaks

| Threat Pattern | How It Happens | Design Mitigation |
| --- | --- | --- |
| **Unknown role permit** | `role !== guest` permits new roles | Explicit allow map, unknown → deny |
| **Missing route policy** | New endpoint lacks middleware | Route registration requires policy |
| **Broken object authorization** | User A swaps ID to B's document | Actor–action–resource–tenant check |
| **Mass assignment** | Client sends `isAdmin=true` or `tenantId` | Field allowlist, server authoritative sources |
| **Policy error fail-open** | PDP timeout → `true` | Only explicit PERMIT at PEP |
| **Policy combination flaw** | Broad admin allow overrides classification deny | Mandatory deny and explicit combining rules |
| **Cache scope leak** | Cached ALLOW for resource A reused for B | Scoped cache, TTL/revocation |
| **Confused deputy** | Service B trusts service A's token as user authority | Caller + delegated authority + resource check |
| **Queue replay** | Old job runs after revocation | Scoped grants/recheck/idempotency |
| **RLS bypass** | DB superuser role or broken pooled tenant context | Least privilege, RLS tests, transaction scope |
| **Field leak** | Serializing ORM entity returns newly added field | Positive projection, field-level policy |
| **Public link leak** | Signed URL issued before permission check | Capability scope/TTL and private storage |
| **Control-plane escalation** | User-plane edits service accounts/policies | IAM/RBAC/SoD and audit |
| **Failover escalation** | Error → admin token, plaintext HTTP | Strict auth/TLS, no privileged fallback |

A threat model aims to find **concrete paths from low-privilege principals to assets**, not merely list threat category names.

## 31. Negative Test Matrix

| Scenario | Mandatory Outcome |
| --- | --- |
| Valid user reads granted resource | PERMIT, right fields |
| Unauthenticated user accesses private document | No data returned |
| Unknown role appears | Not automatically granted permissions |
| Unknown action `document.export_raw` | Not executed before policy exists |
| New endpoint lacks authorization metadata | Not exposed or blocked |
| Valid token, action lacks permission | DENY |
| User A guesses tenant B's document ID | No bytes, unauthorized metadata, or URL returned |
| Client sends `role=admin` | Does not alter principal/policy |
| Client sends `tenantId=B` in path/header | Not used as tenant authorization |
| Tenant admin tries to export RESTRICTED resource | Mandatory deny enforced |
| Newly created resource without ACL | Private, not implicitly public |
| Resource moves tenants after check | Does not execute under stale wrong scope |
| PDP returns `NOT_APPLICABLE` | Not executed |
| PDP returns `INDETERMINATE`/timeout | Not executed |
| PDP has conflicting permit/deny | Outcome follows combining contract, not random |
| Cache holds ALLOW from another user/tenant | Does not grant out-of-context permission |
| User role revoked before worker runs | Follows recheck/grant model, no scope expansion |
| Queue job lacks trusted record | Does not export or create side effects |
| WebSocket subscribes to another tenant's topic | Receives no events |
| GraphQL requests extra field `rawDownloadUrl` | Does not generate unauthorized capability |
| Database reader attempts to UPDATE user roles | DB/IAM denies |
| RLS context missing or wrong tenant | Returns no out-of-scope data |
| Old signed URL after expiry | Cannot download per capability contract |
| Admin tool calls privileged action without approval | DENY and audited |
| Low-privilege CI role tries to edit privileged service account | Control plane denies |
| Error response for unauthorized object | Does not leak owner/tenant metadata |
| Denied request | No unauthorized jobs, grants, emails, payments, or files |
| Valid flow after refactor | Continues working properly with audit |

### Tests Must Inspect Actual Side Effects

Asserting `HTTP 403` is not enough. Check:

- **Database:** no unauthorized grants, roles, or state mutations.
- **Queue/outbox:** no jobs or events capable of producing unauthorized side effects.
- **Storage:** no public files/links or cross-tenant leaks.
- **Provider sandbox:** no payments/refunds/notifications dispatched.
- **Cache:** no privileged responses stored under ordinary user keys.
- **Audit:** decision/actor/resource logged properly without secrets.

If an endpoint returns `403` **after** sending funds, creating a share, or enqueuing an export, the test must fail.

## 32. Illustrative Given–When–Then Scenarios

```gherkin
Scenario: Unknown role does not inherit permissions
  Given the system grants document.share only to defined roles
  And user U holds a new role with no attached permissions
  When U invokes share on D1
  Then the policy does not return PERMIT
  And no share grant or notification is created

Scenario: Valid user is still denied on wrong-tenant object
  Given user A is validly authenticated and belongs to tenant A
  And document D2 belongs to tenant B
  When A requests to read D2 using a valid ID
  Then no content or signed URL for D2 is returned
  And audit records the non-permit decision

Scenario: Missing policy for new action
  Given an export_raw endpoint was just added to the API
  And no authoritative policy exists yet for export_raw
  When a user sends a request to that endpoint
  Then the endpoint must not operate openly
  And no export file is created

Scenario: PDP failure does not cause fail-open
  Given the policy service cannot verify invoice.approve permission
  When an actor requests to approve invoice I
  Then invoice I does not transition to APPROVED
  And no payment outbox event is created
  And the system reports/monitors the error appropriately

Scenario: Mandatory deny overrides broad role
  Given tenant admin A holds document.read in their tenant
  And document D has classification RESTRICTED forbidding raw export
  When A requests document.export_raw for D
  Then there is no final PERMIT
  And no file or raw download capability is issued

Scenario: Async job must have valid permission scope
  Given export job J was created while user U still had permission
  And at execution time J's permission/grant is invalid per policy
  When the worker claims and executes J
  Then the worker does not read or export out-of-scope data
  And does not fall back to admin credentials

Scenario: RLS configuration leaks no data when tenant is missing
  Given the DB reader role is subject to Row-Level Security
  And tenant context is not validly set
  When the worker queries tenant_documents
  Then no out-of-scope private rows are returned
  And the worker does not switch to DB superuser to retry
```

## 33. Testing Authorization as an Architectural Property

Beyond unit tests for individual policies, verify **general properties**:

### 33.1. Permission Monotonicity by Scope

If a principal holds fewer privileges or a resource is more sensitive, the system must never accidentally grant **more permissions** due to fallback rules.

Example:

```text
Viewer ⊆ Editor, if the permission model defines it so.
Yet Editor does not inherit export_raw or delete.
A RESTRICTED resource does not loosen constraints
merely because the user is a tenant_admin.
```

Not all roles form a linear order; test according to the actual lattice/relationships instead of assuming "admin covers everything."

### 33.2. Unknown-Input Property

Test **unrecognized** roles, actions, resource types, enums, feature flags, and fields. Never allow `default: allow` or `else return true` conditions.

### 33.3. Cross-Tenant Property

For every pair of principal A and resource B with no permission relationship, neither B's content nor side effects on B may be produced. Tests can be generated from the access matrix across multiple entry points.

### 33.4. Mutation-Before-Deny Property

Simulate policy DENY and observe that **all side-effect adapters** were never invoked or performed only defined harmless operations. Use fakes/mocks in unit tests and real sandboxes in integration tests.

### 33.5. Failure-Injection Property

Simulate missing attributes, PDP timeouts, database errors, cache misses, expired tokens, worker replays, version conflicts, and downstream unavailability. No path may return PERMIT from error handling.

### 33.6. Architectural Rules

Where static checks can be established:

- Endpoints or resolvers missing policy metadata fail build/registration.
- User-facing modules do not directly import raw privileged adapters.
- New action enums require explicit mapping.
- Raw SQL/export endpoints are restricted by package/role.
- No `skipAuth`/`bypassTenant` flags on standard paths.

**Limitation:** static checks do not replace runtime/IAM tests and cannot prevent a deployment with overbroad credentials. Still, they help catch forgotten policies when adding features.

## 34. Sample ADR: Applying Deny by Default to a Multi-Tenant API

```text
Title:
  Explicit authorization and default deny for document operations.

Context:
  Multi-tenant SaaS currently uses scattered role checks.
  Some endpoints default to allow if role != guest.
  GraphQL, export worker, and admin tools have separate access paths.

Security invariants:
  - No action without a verified principal/approved public policy.
  - No private resource access without explicit action-resource scope.
  - Unknown roles/actions/resources never become automatically permitted.
  - Mandatory denies survive overlapping allow rules.
  - Failure to evaluate authorization never causes side effects.
  - No alternate entrypoint bypasses the policy.

Decision:
  - Model requests as principal/action/resource/context.
  - Enforce at use-case/target service PEP, not only UI.
  - Define policy outcomes PERMIT/DENY/NOT_APPLICABLE/INDETERMINATE.
  - Only final PERMIT may execute protected operations.
  - Require policy metadata for route/resolver/method registration.
  - Use explicit public policy for anonymous resources.
  - Separate role permission from object/tenant/data classification.
  - Apply mandatory denies and documented combining algorithm.
  - Add DB roles, RLS/scoped queries and private storage as defense.
  - Worker validates trusted job scope, expiry and execution authority.
  - Privileged/break-glass operations have independent workflow.
  - Audit decisions and verify no unauthorized side effects.

Alternatives:
  A. Allow except blocked roles/actions.
  B. Trust gateway authentication for all downstream requests.
  C. Require explicit action/resource authorization at execution.

Chosen:
  C, because A/B create permission-opening paths when new roles/routes appear,
  when policies fail, or when an intermediary service is exploited.

Tradeoffs:
  More policies, more negative tests, and PDP/cache operational cost.
  New features may be denied initially until permissions are granted.
  In return, clearer permission boundaries and lower default-open risk.

Acceptance:
  Unknown role/action, missing policy, cross-tenant ID, policy
  timeout, worker replay, GraphQL field leak, and RLS bypass are blocked.
  Allowed flows still operate properly with full auditing.
```

A real ADR must specify **who the policy owner is**, policy versions, combining algorithms, review workflows, migration steps from legacy systems, and handling when the PDP is unavailable. "Deny by default" is not just a slogan in an architecture document.

## 35. Roadmap for Migrating an Allow-by-Default System

### Step 1 — Inventory Actions and Access Paths

List REST, GraphQL, gRPC, WebSocket, workers, schedulers, webhooks, CLI, admin tools, databases, and storage. For each path, identify assets and possible side effects.

### Step 2 — Build an Action/Resource Access Matrix

Do not list only "admin, member, guest." Document **who may do what on which resource under which conditions**, including field-level and tenant scope.

### Step 3 — Find Suspicious Code Patterns

Look for patterns such as:

```ts
role !== "guest"
!blockedActions.includes(action)
if (!policyResult) allow()
catch { return true }
const user = request.user ?? SYSTEM_ADMIN
allowed === undefined ? true : allowed
```

Not every negation is wrong; evaluate semantics. The focus is **lacking PERMIT proof yet code still proceeds to side effects**.

### Step 4 — Standardize Policy Results and PEPs

Use a uniform contract for `PERMIT/DENY/NOT_APPLICABLE/INDETERMINATE` and defined policy combining. Block execution whenever permit is absent.

### Step 5 — Attach Policies to Entry Points

Require policy metadata on routes, resolvers, RPCs, subscriptions, and jobs. Public routes also need explicit designation.

### Step 6 — Strengthen Data/Infrastructure Defenses

Narrow DB roles, enable appropriate row/tenant policies, protect object storage, queue/secret IAM, and control-plane privileges. Remove superuser credentials from ordinary user paths where possible.

### Step 7 — Prepare to Handle Legitimate Denies

During transition, some legitimate requests may be denied due to incomplete rules. Establish telemetry and an **authoritative review process** to update policies, rather than temporarily placing a system-wide `allowAll`.

**Shadow evaluation** can run in parallel to measure differences between old and new policies, but **shadow denies must never be mistaken for active enforcement** and evaluation must not leak sensitive data. When turning on real enforcement, test side effects.

### Step 8 — Negative Testing and Fault Injection

Test missing policies, unknown roles/actions, cross-tenant IDs, expired grants, policy timeouts, stale caches, worker replays, route aliases, GraphQL fields, and newly added data.

### Step 9 — Remove Legacy Paths

Delete bypass flags, legacy endpoints, and overly broad DB/storage privileges. A new secure facade **does not protect the system** if old raw paths remain callable with internal tokens.

### Step 10 — Monitor and Tune Policies

Track deny rates, not-applicable, indeterminate, misconfiguration false-denies, policy drift, unused permissions, and cross-tenant attempts. Update via review with owners, audits, and regression tests.

## 36. Common Misconceptions

**"Deny by default means every feature requires login."** No. Public content can have an anonymous allow rule, provided it is intentionally defined.

**"A validly signed JWT is enough."** A JWT authenticates identity; it does not automatically grant access to every action and resource.

**"The admin role allows everything."** Roles can be scoped by tenant/function/time; mandatory denies and business rules still apply.

**"If no DENY is seen, ALLOW it."** That is allow by default. `NOT_APPLICABLE` must never be converted into permit.

**"When the policy engine fails, open access so the service stays up."** That is fail-open. For protected actions, no valid permit means no execution.

**"One middleware at the gateway is enough."** Queues, gRPC, GraphQL, workers, CLI, and raw data access can bypass the gateway. Enforcement is required at relevant execution paths.

**"Caching ALLOW by user ID is enough."** Permissions depend on action/resource/tenant/state and can expire.

**"Adding a new field to the JSON response does not affect permissions."** Sensitive fields can leak via mass serialization. Use projections/field policies.

**"Documents have unguessable UUIDs, so object authz is unnecessary."** An unguessable ID is not an access license.

**"RLS replaces all authorization."** RLS helps scope data but cannot resolve all workflows, approvals, SoD, and action-based permissions.

**"Internal traffic with valid mTLS needs no user checks."** Workload authentication differs from delegation and business permissions.

**"If a queue message has `allowed=true`, the worker can trust it."** A low-privilege producer might forge the message; use trusted jobs/grants and verify at execution.

**"Returning 403 proves there was no impact."** Emails, files, or payments may have been triggered before returning the error.

**"More deny rules automatically mean safer policies."** Conflicting policies without clear combining algorithms and testability create other bugs. Favor clear, centralized, verifiable policies.

**"Break-glass is a button that skips every policy."** That is privilege escalation without identity, scope, expiration, and auditing.

**"We can temporarily enable allow-all during migration and forget to remove it."** A broad, unbounded exception breaks the principle. Migrations need transition policies and test evidence.

## 37. Case-Based Exercises

### Scenario A — Unknown Role

`canAccess = role !== guest` currently protects files. A new `external_auditor` role is added without any granted permissions.

*Task:* describe the exposure path, replace it with an explicit allow policy, and write tests for unrecognized roles/actions.

### Scenario B — API Lacking a Policy

The dev team adds `GET /api/documents/{id}/raw`; the API Gateway only restricts paths on an old list.

*Task:* design default policy for route registration and enforcement in the use case. How can CI detect endpoints missing a policy?

### Scenario C — Tenant Admin Reads the Wrong Tenant

A user is tenant admin of A, sends `X-Tenant-ID: tenant_B`, and calls a data export endpoint backed by a DB credential that reads the entire system.

*Task:* distinguish identity, tenant membership, action, and resource; design query/DB roles and a test verifying zero tenant B files.

### Scenario D — Overlapping Permit and Deny

A broad admin role permits viewing all documents in a tenant, yet D1 is classified RESTRICTED and must not be raw-exported.

*Task:* define the combining algorithm and execution order of mandatory denies; write tests preventing broad permits from overriding prohibitions.

### Scenario E — Policy Service Timeout

The PDP fails to respond within 2 seconds; the handler catches the exception and runs the action using a system token.

*Task:* identify the fail-open flaw, design `INDETERMINATE` status handling, and specify operational behavior that is both secure and diagnosable.

### Scenario F — GraphQL Returns a New Field

`privateNotes` is added to an ORM model, and the resolver returns the entire object to the client. Users may view the document title but not notes.

*Task:* design field-level policy/positive projection and a test ensuring added fields do not become public automatically.

### Scenario G — Export Worker Runs After Revocation

A user requests an export while authorized, but permissions are revoked before the worker runs. The message contains `allowed=true`.

*Task:* compare recheck vs. durable scoped grant, expiry/revocation rules, IAM limits, and tests confirming no unauthorized output.

### Scenario H — Legitimate Anonymous Access

A knowledge platform hosts public articles alongside draft/private ones. Some team members think deny by default requires blocking all unauthenticated users.

*Task:* design an anonymous allow rule for `article.read_published`; keep drafts, admin metadata, and mutations closed.

### Scenario I — RLS and Connection Pooling

A service sets `app.tenant_id` on a DB connection without resetting it. Tenant B's request reuses A's connection.

*Task:* analyze pooled session state, transaction-local context, DB roles, and concurrency tests.

### Scenario J — Unbounded Break-Glass

Support has an `/admin/force` API allowing any support member to invoke it without a ticket or TTL.

*Task:* design identity, approval, scope, expiration, and auditing; explain why "support staff are trusted" is insufficient.

### Scenario K — Avoiding Rollout Disruption

After applying new policies, 8% of legitimate requests are denied due to missing rules. Product proposes enabling `ALLOW_IF_POLICY_UNKNOWN`.

*Task:* build a shadow evaluation, policy owner, permission backfill, and safe rollback plan without enabling allow-all.

## 38. Pre-Deployment Deny-by-Default Review Checklist

1. Does every sensitive operation have a **Policy Enforcement Point (PEP)**?
2. Do permission decisions accurately model principal, action, resource, and context?
3. Are principal/tenant/role obtained from trusted verified sources, never client self-assertions?
4. Are unknown roles, actions, resource types, and fields **disallowed** by default?
5. Does lacking an applicable policy return `NOT_APPLICABLE`/DENY instead of ALLOW?
6. Do PDP errors, timeouts, or missing attributes produce **zero sensitive side effects**?
7. Is an allow/deny combining algorithm defined and tested?
8. Can mandatory denies (classification, legal hold, cross-tenant) be overridden by a role permit?
9. Are role permissions ever mistaken for permissions across every object/tenant?
10. Are client-supplied tenant paths/headers/queries verified against membership and scope?
11. Are object ownership/ACLs/ReBAC verified against authoritative sources?
12. Do new routes, GraphQL resolvers, gRPC methods, and WebSocket subscriptions require explicit policies?
13. Does public/anonymous access have explicit policies on action, resource state, and field projection?
14. Are new resources private/least-privilege by default prior to sharing?
15. Can new entity/response fields get serialized automatically outside policy?
16. Do list/batch/search queries filter rows and fields within scope?
17. Do DB roles have minimal privileges, avoiding superuser/`BYPASSRLS` on normal paths?
18. Do RLS/connection pools control tenant context and test missing/wrong-context cases?
19. Do object storage, KMS, secrets, queues, and networks provide supporting infrastructure privileges?
20. Do workers have trusted job records, scope, expiration, and execution-time authorization or scoped grants?
21. Are DLQ replays, schedulers, webhooks, and admin CLIs free of policy bypass paths?
22. Do target services check caller workload **and** end-user/delegation when business logic requires it?
23. Are validly signed tokens with the wrong audience/scope rejected?
24. Do ALLOW caches have scope/TTL/invalidation aligned with principal/action/resource?
25. Are mutations protected against TOCTOU using transactions/versioning/conditional updates when needed?
26. When a resource changes tenant, classification, or approval version, are old permissions re-evaluated?
27. Does break-glass have a dedicated workflow, scope, TTL, approval, and audit?
28. Do 401/403/404 error responses avoid leaking unauthorized metadata/state?
29. Do audits log decision/caller/action/resource/policy version without exposing secrets?
30. Do negative tests verify **no unauthorized bytes, files, jobs, grants, emails, payments, or roles**?
31. Does fault injection test PDP timeouts, cache misses, DB errors, job replays, and network failures?
32. Does review verify effective IAM/DB/queue policies in reality, not just classes/interfaces?
33. Does the ADR document policy owners, combining semantics, rollout plan, residual risks, and acceptance tests?

## Key Takeaways

- **Deny by default:** only a valid, properly scoped `PERMIT` decision permits a protected action.
- **No allow rule ≠ permitted:** unknown roles, actions, resources, missing policies, or `NOT_APPLICABLE` are never grounds to permit.
- **Authentication ≠ authorization:** a valid token does not prove permission on the right object, tenant, field, or workflow.
- **Denies must be enforced before side effects** and across every path that can cause impact: REST, GraphQL, workers, gRPC, storage, database, control plane.
- **Policy engine failures must not fail-open:** missing information or `INDETERMINATE` must not execute privileged actions.
- **Public access and break-glass can still exist**, but both require explicit policies, scopes, and commensurate controls.
- **Defense in depth:** role/permission, object-level policy, tenant isolation, DB/RLS/IAM, private storage, versioning, and auditing reinforce one another.
- **Test authorization from a side-effect perspective**, not just HTTP codes: unauthorized operations must not create data, send money, or issue capabilities.

When evaluating an authorization design, ask: **"If tomorrow we add a new role, a sensitive field, an endpoint, a worker, or a tenant — and forget to update policy in one place — will the system default to opening access or denying it?"** An architecture following **Deny by default** must answer with **an explicit PERMIT contract, non-bypassable enforcement points, constrained infrastructure permissions, and concrete negative tests**.

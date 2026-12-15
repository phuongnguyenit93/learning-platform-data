# Centralize Enforcement: Centralizing Authorization Enforcement on the Server

A SaaS system offers three ways to edit a document: a REST API **`PATCH /documents/:id`**, a GraphQL mutation **`updateDocument`**, and a worker handling bulk synchronization requests. The engineering team carefully checked roles in REST middleware, yet the GraphQL resolver still called the repository directly to update documents. Result: a user denied on REST could edit the exact same document via GraphQL.

The bug was not a missing individual **`if`** statement. The system lacked **centralized authorization enforcement**: every sensitive business execution path must share a **consistent authorization decision and enforcement contract**, placed at **trusted boundaries capable of protecting the resource**. Centralizing policies reduces duplicated, diverging rules; centralizing protected call paths into domain services prevents bypasses; adding layers at the database, queues, and files guards against other access paths.

**Centralizing enforcement** does not mean stuffing every permission check into the API Gateway and assuming the backend is safe. The gateway does not know a document's current owner, project, tenant, or status when those live only in the domain. **Policies can be managed centrally, while PEPs (Policy Enforcement Points) often must live across multiple tiers.** Each PEP must enforce valid decisions and block actions whenever a Permit cannot be proven.

This lesson belongs to the **Server-side enforcement** chapter in the **`SECURITY_AUTHORIZATION_FUNDAMENTALS`** module. It connects server-side execution with **subject – action – resource – context** authorization, separating authentication from authorization, RBAC/ABAC, object/tenant/field-level permissions, policy management, auditing, and testing unauthorized access flaws.

## 1. Learning Objectives

After this lesson, you can:

1. Explain centralized enforcement, distinguishing **centralized policy management**, **centralized decisions**, and **distributed enforcement**.
2. Show why protecting only the frontend, API Gateway, or one router is insufficient for object-level, function-level, and field-level authorization.
3. Design a standard execution path: **AuthN → verified tenant → resolve resource → PDP → PEP → domain side effect/audit**.
4. Standardize actions/resources/permissions and decision context across REST, GraphQL, RPC, workers, and batches.
5. Apply PEP/PDP/PAP/PIP with clear responsibilities, handling Permit/Deny/NotApplicable/Indeterminate under **default deny**.
6. Protect multi-tenant data across repositories, SQL JOINs, list/search/export, and RLS without conflating tenant ID with permission.
7. Apply shared domain authorization, pre-side-effect guards, versioning/freshness, transactions, and conditional writes to mitigate TOCTOU.
8. Handle PDP unavailability, audit failures, stale caches, policy drift, and fail-safe behavior without self-granting access.
9. Evaluate central libraries, remote PDPs, and sidecars, plus policy rollout strategies.
10. Build a test matrix covering cross-entry-points, objects, tenants, fields, workers, audits, concurrency, and negative tests.

## 2. What Is Centralized Enforcement?

There are several related, yet distinct concepts:

| Concept | What Is Centralized? | Example | Watch Out For |
|---|---|---|---|
| **Centralized policy management** | Source governing rules, versions, approvals | PAP managing policy bundles | Rules may be distributed to multiple PDPs |
| **Centralized decision** | Permit/Deny evaluation logic | Shared PDP service or library | A PDP cannot block code that bypasses it |
| **Centralized enforcement path** | How all domain operations pass through guards | Domain command service with `authorizeOrThrow` | Must cover all entry points |
| **Distributed PEP** | Checkpoints across multiple boundaries | Gateway + API + domain + DB/worker | Share identical policy semantics, never copy rules ad hoc |
| **Defense in depth** | Multiple containment and detection layers | Tenant-scoped SQL, RLS, auditing | Not an excuse to skip domain authorization |

**Practical goal:** Every sensitive operation flows through a **controlled execution path** using **unified policies**, with zero shortcuts whether requests arrive from UI, CLI, integrations, webhooks, GraphQL, or internal services.

### 2.1. Centralization Does Not Mean "One Middleware for Everything"

HTTP middleware is great for authentication, coarse-grained permission checks, tenant context, and rate limiting. Yet it rarely knows:

- Which tenant document D-101 truly belongs to.
- Whether the user holds membership in the project containing the document.
- Whether **approved** status forbids editing.
- Whether the **salary** field may be returned to the caller.
- Whether an export path must filter the whole collection.
- Whether permissions tied to owner/version changed inside a transaction.

Therefore, **the central enforcement path should sit close enough to domain operations and authoritative data**. Middleware can be the first PEP, not the only PEP.

### 2.2. Why Not Copy-Paste `if` Authorization Checks Everywhere?

If every controller writes:

~~~ts
if (user.role === "Editor") {
  return documentRepo.update(id, body);
}
~~~

it becomes hard to ensure all services check the same tenant, project, owner, deny rules, expiry, policy version, and fields. When policies change, one controller is easily missed. Centralizing means **defining shared action/semantics and a unified evaluation engine or service**, then reusing them across every flow.

### 2.3. A "Centralized Decision" Cannot Protect a Path That Never Calls It

A flawless PDP cannot stop a GraphQL resolver that runs **`UPDATE documents`** directly without invoking the PEP. Thus two distinct problems must be solved:

1. **Right decision:** complete, deterministic policy with fresh data and version control.
2. **Right coverage:** every entry point and side effect must be forced through enforcement.

## 3. Running Model: Three Entry Points, Two Tenants

Suppose the system contains documents:

| Document | Tenant | Project | Owner | Status | Classification |
|---|---|---|---|---|---|
| **D-101** | T-ALPHA | P-10 | U-17 | draft | internal |
| **D-102** | T-ALPHA | P-20 | U-29 | approved | confidential |
| **D-201** | T-BETA | P-90 | U-70 | draft | internal |

Principals and assignments:

| Principal | Role/Relation | Scope |
|---|---|---|
| **U-17 / An** | ProjectEditor | T-ALPHA/P-10 |
| **U-29 / Binh** | ProjectViewer | T-ALPHA/P-20 |
| **U-34 / Chi** | TenantAdmin with dedicated permissions | T-ALPHA |
| **U-70 / Dung** | ProjectEditor | T-BETA/P-90 |
| **sync-worker** | Workload running assigned sync commands | Tenant, job, action, and item scope |

The application exposes:

~~~text
REST       PATCH /api/tenants/T-ALPHA/documents/D-101
GraphQL    mutation updateDocument(documentId: "D-101", ...)
gRPC       DocumentCommandService.UpdateDocument
Worker     sync-document-title job
CSV import bulk title updates
CLI        admin document update
~~~

Example policy:

- Only principals holding **document:update** in the right tenant/project may be considered for editing.
- D-101 must belong to the verified tenant.
- Status must be **draft** or another specifically permitted state.
- Editable fields include only **title**, never **ownerId**, **tenantId**, or **classification**.
- No overriding explicit Deny applies.
- Workers execute only authorized jobs and stay within item scope.
- Users outside T-BETA cannot edit D-201 through any path.

**Invariant to verify:** If a request is not Permitted for the corresponding domain operation, **every entry point must block**; 403/404 on REST alongside 200 on GraphQL is a coverage vulnerability.

## 4. Threat Model: Which Paths Can Bypass Checks?

A review must inventory **entry points**, **trust boundaries**, **resources**, and **side effects**.

| Access Path | Example | How It Can Bypass |
|---|---|---|
| UI/browser | Edit button hidden | Direct HTTP calls |
| Alternate REST route | `/documents/:id` vs. `/bulk` | One route forgets a guard |
| GraphQL | mutations, `node(id)`, nested resolvers | Resolver reads/writes repo directly |
| gRPC/internal API | Service-to-service request | Assumes all internal workloads are admin |
| Worker/queue | Data-processing job | Trusts `tenantId`, actor, or action from payload |
| Webhook | Payment/storage event | Trusts unverified webhook body or source |
| Batch/import/export | CSV, scheduled export | Checks first item then applies to whole batch |
| Search/analytics | COUNT, facets, autocomplete | Mis-filters tenant or leaks statistics |
| Repository/ORM | `findById`/`updateById` | Missing tenant/object scoping |
| Database | SQL console, broad app credentials | Missing RLS/column privileges |
| File/object storage | Signed URLs | Generates download link before checks |
| Cache/CDN | Shared response cache | Mixes tenants/users or stale cached Permits |
| Admin/support/impersonation | View as target | Borrows all target rights, drops action scope |

Not every vulnerability shares one mechanism. **Function-level authorization** stops invoking ungranted functions; **object-level** stops accessing unauthorized IDs; **field-level** stops reading/writing sensitive attributes; **tenant isolation** preserves organizational boundaries. Centralized enforcement must cover all four.

### 4.1. What Is Not a Primary Barrier?

- Hiding buttons or running JavaScript checks in the frontend.
- Hard-to-guess API paths.
- Random resource UUIDs.
- JWT signatures without resource authorization.
- CORS, rate limits, or CAPTCHAs.
- An API Gateway that only verifies tokens.
- "Runs only inside the VPC," "internal route," "private queue."
- Parameterized SQL queries using a client-selected tenant.

Those measures serve their own purposes, **never replacing authorization decisions**.

## 5. Standard Path of a Protected Operation

Design a pipeline separating authentication, tenant selection, metadata, and execution:

~~~mermaid
flowchart TD
  REQ["REST / GraphQL / gRPC / Worker"] --> AUTH["AuthN: principal / workload identity"]
  AUTH --> TENANT["Resolve requested tenant -> verified tenant"]
  TENANT --> LOAD["Load trusted resource metadata in scope"]
  LOAD --> DEC["PDP: subject + action + resource + context"]
  PIP["PIP: memberships, ACL, owner, status, freshness"] --> DEC
  PAP["PAP: versioned policy/deny rules"] --> DEC
  DEC --> CHECK{"Valid Permit?"}
  CHECK -- "No / error / missing grounds" --> STOP["PEP: block, no side effect"]
  CHECK -- "Yes" --> EFFECT["PEP: enforce obligations + scoped operation"]
  EFFECT --> OUT["Commit / data release + audit/outbox"]
~~~

In this pipeline:

1. **AuthN** comes from verified tokens/sessions/mTLS, never a user ID in the body.
2. **Tenant selection** becomes an authorized tenant context only after membership/delegation checks.
3. **Resource metadata** is queried from trusted sources; initial lookups also restrict tenant and exposed fields.
4. **PDP** evaluates canonically named actions with complete context.
5. **PEP** allows proceeding only on Permit when all conditions/obligations are enforceable.
6. **Domain operation** continues constraining tenant/object/field rather than trusting one prior check blindly.
7. **Audit** separates decision from actual outcome and handles mandatory logging failures per policy.

### 5.1. Resolving Metadata Without Disclosing the Resource

To check owner/project, the server may need to read metadata before authorization. That lookup is an internal technical step and **must never expose metadata to the caller**. For out-of-tenant resources, tenant-scoped lookups find nothing; for in-tenant out-of-scope resources, the PDP Denies before serialization. Avoid error bodies revealing the owner or tenant of an inaccessible resource.

### 5.2. Without Permit, Zero Side Effects

Cases that must block include:

- Explicit Deny.
- NotApplicable because no policy allows it.
- Indeterminate due to PIP/PDP failures or missing mandatory attributes.
- Tenant/resource mismatch.
- Policy version below minimum floor.
- Unenforceable obligations, e.g., field masking required while code returns full JSON.
- Decision older than freshness/revocation contract allows.

## 6. Choosing PEPs: Where Is Enforcement Needed?

A strong system uses **multiple PEP layers**, sharing policy semantics and audit contracts.

| Layer | Should Protect | Must Not Assume |
|---|---|---|
| API Gateway / Edge | Initial AuthN, audience, coarse endpoint permissions, rate limits | Cannot know every owner/ACL |
| Router / handler | Request parsing, verified tenant, action mapping | Route guard suffices for all objects |
| Domain application service | Business actions, object state, commands/queries, field obligations | Internal callers are always valid |
| Domain repository | Tenant scope, conditional updates, visibility predicates | `WHERE tenant_id` alone grants object access |
| Database | RLS/column privileges, FKs, least privilege | DB understands every business approval |
| Storage / download | File/resource binding, short-lived links, tenant | Key prefixes equal permissions |
| Worker / scheduler | Job identity, delegated actor, tenant/item action | Job in queue equals Permit |
| GraphQL/gRPC | Resolver/RPC guards, field/object checks | REST middleware protects other paths |

### 6.1. What Should Be Centralized

- Catalog of **resource types** and **canonical action names**.
- Endpoint/use-case → action mappings.
- Policy bundles, versioning, deny precedence, freshness requirements.
- **Authorization client/SDK** with consistent types and error semantics.
- Mandatory **domain guards** before core operations.
- Request/decision/audit schemas and correlation IDs.
- Test fixtures and authorization contract tests.
- Code ownership/reviews for sensitive permissions.

### 6.2. What Still Must Be Enforced Locally

- Accurate tenant filters and JOINs inside each query.
- Field projection/masking matching returned schemas.
- Conditional writes with owner/status/version.
- Transaction boundaries and workflow approvals.
- Rate/storage/download limits and anti-leakage in responses.
- Live checks for jobs, webhooks, and background tasks.

**Centralize rule semantics, rather than cramming every data detail into one giant singleton.** A shared policy engine produces decisions, while domain code remains responsible for blocking side effects per those decisions.

## 7. Standardizing Actions, Resources, and Context

Systems are easier to govern with an explicit catalog:

| Canonical Domain Action | Common Entry Points | Resource | Conditions |
|---|---|---|---|
| `document:read` | `GET /documents/:id`, GraphQL `document` | Document | Tenant/object visibility |
| `document:list` | `GET /documents`, search | DocumentCollection | Collection filter before pagination |
| `document:create` | `POST /documents` | Project/Document | Create permission and target tenant/project |
| `document:update` | PATCH, mutation, worker | Document | Project role, status, field allowlist |
| `document:transfer_owner` | Dedicated endpoint | Document + new owner | Owner, recipient, approval/SoD |
| `document:delete` | DELETE, batch | Document | State, ownership, and role/scope |
| `document:export` | Download/report worker | Collection/file | Export action + row/field policy |
| `policy:publish` | Admin UI, CLI | PolicyBundle | PAP permission + approval/version |
| `role:assign` | Admin API, background | RoleAssignment | Scope and anti-privilege-escalation |
| `audit:read` | Audit API | AuditEvent | Dedicated tenant/object/field checks |

### 7.1. Permissions Are Not HTTP Verbs

**GET** can return secrets or start an export; **POST** may only enqueue a job; **PATCH** might change ownership. Actions should reflect **business semantics**, rather than labeling every GET "read" and every POST "write" regardless of resource type.

### 7.2. Resource IDs Are Never Permissions

Knowing **D-201** or tenant **T-BETA** gives the caller zero rights. Resource identifiers from paths, queries, or bodies are selectors only; the server must verify the actual object, tenant, owner, and project.

### 7.3. Explicit Deny, NotApplicable, and Indeterminate

A decision contract typically needs four states:

- **Permit:** Valid matching rule allows access with complete context.
- **Deny:** Rule rejects, e.g., missing scope or explicit prohibition.
- **NotApplicable:** No policy matches; the PEP must block under default deny.
- **Indeterminate:** Insufficient grounds to evaluate, e.g., PIP failure; the PEP must block, usually returning an error distinct from Deny.

If your policy engine uses different combinators, define **deny precedence** and defaults explicitly. Never collapse exceptions into Permit.

## 8. Decision and Execution Must Be Two Separate Things

A PDP may return:

~~~json
{
  "effect": "Permit",
  "decisionId": "dec-901",
  "policyVersion": "v13",
  "resourceId": "D-101",
  "action": "document:read",
  "obligations": {
    "allowedFields": ["id", "title", "updatedAt"]
  },
  "validUntil": "2026-12-01T09:01:00Z"
}
~~~

**The PEP may execute only when decision fields match the current request** (subject/tenant/action/resource/resource version or matching binding) and obligations are understood and safely enforced. If the PDP requires dropping **`salary`** yet the serializer still returns **`fullDocument`**, permitting read turns into a field-level leak.

### 8.1. Obligations Are Not Mere Advice

PDPs can return mandatory **obligations**: field projection, max rows, required step-up, audit-before-release, or data masking. If the PEP does not support or cannot verify an obligation, **a bare Permit is not enough**. Optional **advice** must be clearly separated from obligations so code never confuses them.

### 8.2. Never Reuse Decisions Across Objects

**Permit `document:update` D-101** does not apply to D-102; Permits in T-ALPHA do not apply in T-BETA; read Permits do not cover export/delete. For batches, decisions may return item-scoped lists or visibility predicates, yet the PEP must ensure every item remains within scope.

### 8.3. Error Status Codes Do Not Change Authorization Guarantees

A PEP may return 403, 404, 409, or 503 depending on failure type and contract. **The invariant is zero side effects without Permit**; an HTTP 403 does not prove the DB wasn't updated by a handler running prior to the guard.

## 9. TypeScript Code Example: Centralized Authorization Contract

Define a shared contract so services speak one consistent decision language:

~~~ts
type AuthzEffect = "Permit" | "Deny" | "NotApplicable" | "Indeterminate";

type Actor = {
  principalId: string;
  principalType: "user" | "workload";
  enabled: boolean;
  authenticatedAt: number;
};

type VerifiedTenantContext = {
  tenantId: string;
  principalId: string;
  membershipVersion: number;
};

type ResourceRef = {
  type: "Document" | "Project" | "DocumentCollection";
  id: string;
  tenantId: string;
  version?: number;
};

type Action =
  | "document:read"
  | "document:list"
  | "document:create"
  | "document:update"
  | "document:delete"
  | "document:transfer_owner"
  | "document:export";

type Decision = {
  effect: AuthzEffect;
  decisionId: string;
  policyVersion: string;
  reasonCode: string;
  validUntilMs?: number;
  obligations?: {
    allowedFields?: readonly string[];
    maxItems?: number;
  };
};

type AuthorizationRequest = {
  actor: Actor;
  tenant: VerifiedTenantContext;
  action: Action;
  resource: ResourceRef;
  context: {
    requestId: string;
    nowMs: number;
    requiredPolicyVersion?: string;
  };
};

interface AuthorizationService {
  decide(request: AuthorizationRequest): Promise<Decision>;
}

class AuthorizationError extends Error {
  constructor(
    readonly kind: "denied" | "unavailable",
    readonly reasonCode: string
  ) {
    super(reasonCode);
  }
}

async function requirePermit(
  service: AuthorizationService,
  request: AuthorizationRequest
): Promise<Decision> {
  if (!request.actor.enabled ||
      request.actor.principalId !== request.tenant.principalId ||
      request.resource.tenantId !== request.tenant.tenantId) {
    throw new AuthorizationError("denied", "CONTEXT_MISMATCH");
  }

  let decision: Decision;
  try {
    decision = await service.decide(request);
  } catch {
    throw new AuthorizationError("unavailable", "PDP_UNAVAILABLE");
  }

  if (decision.effect === "Deny" ||
      decision.effect === "NotApplicable") {
    throw new AuthorizationError("denied", decision.reasonCode);
  }
  if (decision.effect !== "Permit") {
    throw new AuthorizationError("unavailable", decision.reasonCode);
  }
  if (decision.validUntilMs !== undefined &&
      request.context.nowMs >= decision.validUntilMs) {
    throw new AuthorizationError("unavailable", "DECISION_EXPIRED");
  }

  // Caller must enforce obligations before data release/commit.
  return decision;
}
~~~

**This is educational code**, not a complete security SDK. Production requires binding decisions to specific subject/action/resource/tenant/version, enforcing minimum `policyVersion`, rejecting unsupported obligations, and verifying PIP freshness. This function shows that **every effect other than Permit grants zero execution rights**.

### 9.1. Do Not Return Booleans from Exception Handlers

A helper like:

~~~ts
// WRONG: PDP error opens access.
async function canEdit(req: AuthorizationRequest): Promise<boolean> {
  try {
    return (await authorization.decide(req)).effect === "Permit";
  } catch {
    return true;
  }
}
~~~

is a **fail-open** vulnerability. If the PDP is unavailable, APIs should return a temporary unavailability error or block per contract, never assume the caller is authorized.

### 9.2. Why Does the `Action` Type Matter?

Literal unions/enums prevent typos like **`document:updat`** causing the policy engine to return `NotApplicable` while a wrapper treats it as Permit. Action catalogs must be managed and reviewed whenever adding use cases, rather than relying solely on URL paths.

## 10. Domain Service: Where the Enforcement Path Centralizes

One structural pattern:

~~~text
HTTP REST ------------------------+
GraphQL resolver -----------------+
gRPC RPC -------------------------+--> DocumentCommands.updateTitle(ctx, cmd)
CLI/admin command ----------------+             |
Worker / queue -------------------+             +--> Authz / PEP
                                                +--> Repository scoped write
                                                +--> Audit/outbox
~~~

**Never let every adapter call repository updates directly.** Adapters only parse/validate transport input, authenticate requests, construct trusted context, and invoke the **domain application service**. All side effects on document ownership, updates, or deletion centralize inside the corresponding command.

### 10.1. Designing Commands with Field Allowlists

~~~ts
type UpdateTitleCommand = {
  documentId: string;
  newTitle: string;
  expectedVersion: number;
};

type TrustedRequestContext = {
  actor: Actor;
  tenant: VerifiedTenantContext;
  requestId: string;
};

class DocumentCommands {
  constructor(
    private readonly repo: DocumentRepository,
    private readonly authz: AuthorizationService,
    private readonly audit: AuditOutbox
  ) {}

  async updateTitle(
    ctx: TrustedRequestContext,
    cmd: UpdateTitleCommand
  ): Promise<{ id: string; version: number }> {
    const meta = await this.repo.findMetadataWithinTenant(
      ctx.tenant.tenantId, cmd.documentId
    );
    if (!meta) throw new NotFoundError();

    await requirePermit(this.authz, {
      actor: ctx.actor,
      tenant: ctx.tenant,
      action: "document:update",
      resource: {
        type: "Document",
        id: meta.id,
        tenantId: meta.tenantId,
        version: meta.version
      },
      context: {
        requestId: ctx.requestId,
        nowMs: Date.now()
      }
    });

    if (meta.status !== "draft") {
      throw new DomainConflictError("NOT_EDITABLE");
    }

    return this.repo.transaction(async tx => {
      // Requires conditional write and extra policy/freshness checks
      // if resource/ACL/status changes between decision and commit.
      const changed = await tx.updateTitleIfCurrent({
        tenantId: ctx.tenant.tenantId,
        id: meta.id,
        title: cmd.newTitle,
        expectedVersion: cmd.expectedVersion,
        requiredStatus: "draft"
      });
      if (!changed) throw new DomainConflictError("STALE_RESOURCE");

      await this.audit.insertWithinTransaction(tx, {
        eventType: "DocumentTitleUpdated",
        actorId: ctx.actor.principalId,
        tenantId: ctx.tenant.tenantId,
        resourceId: meta.id,
        requestId: ctx.requestId
      });
      return changed;
    });
  }
}
~~~

**Intentional limitations:** This example illustrates only the guard and shared call path. Production must compare **`cmd.expectedVersion`** with the policy-evaluated metadata or use a version fence inside the same transaction; **`document:update`** needs an explicit **`title`** field policy; **`requirePermit`** returns obligations that this example's caller has not yet enforced. Thus, this snippet is **not yet safe for actions with mandatory obligations**. Production designs must enforce obligations/title permissions and revalidate when state changes; never treat illustrative code as drop-in.

### 10.2. Why Should Repositories Not Expose Arbitrary Public `updateById`?

If a handler can call **`repo.updateById(id, body)`** directly, domain guards can still be bypassed. Restrict module exports, permit mutations only through command services, and use code owners/reviews and static tests to catch bypasses. DB roles/RLS/column privileges add another line of defense, though **they do not replace business authorization**.

### 10.3. Read Paths Must Also Be Centralized

A **`DocumentQueries.getVisible`** method should take trusted context and action, enforce visibility/field projections, and then return a DTO. Never let controllers load full database entities and strip fields ad hoc at the UI layer. In caches, key responses by principal/tenant/action/field/version or forbid shared caching.

## 11. REST and GraphQL Calling the Same Business Command

REST adapter:

~~~ts
app.patch(
  "/api/tenants/:tenantKey/documents/:id/title",
  requireAuthentication,
  resolveAuthorizedTenantContext,
  async (req, res) => {
    const input = validateUpdateTitleBody(req.body);
    if (!input.ok) return res.sendStatus(422);

    try {
      const result = await documentCommands.updateTitle(
        req.trustedContext,
        {
          documentId: req.params.id,
          newTitle: input.title,
          expectedVersion: input.expectedVersion
        }
      );
      return res.json(result);
    } catch (e) {
      return sendMappedDomainError(res, e);
    }
  }
);
~~~

GraphQL adapter:

~~~ts
const resolvers = {
  Mutation: {
    updateDocumentTitle: async (
      _parent: unknown,
      args: { id: string; title: string; expectedVersion: number },
      ctx: GraphQLContext
    ) => documentCommands.updateTitle(
      ctx.trustedRequestContext,
      {
        documentId: args.id,
        newTitle: args.title,
        expectedVersion: args.expectedVersion
      }
    )
  }
};
~~~

Both adapters invoke **the exact same `DocumentCommands.updateTitle`**, rather than copying a separate policy branch into GraphQL. GraphQL global IDs, aliases, fragments, nested fields, and DataLoaders still need proper context; guarding a mutation command does not protect **other data-reading resolvers**.

### 11.1. Adapters Are Only Part of the Trust Boundary

**`req.trustedContext`** must be built by AuthN/tenant-resolution middleware from trusted sources, never deserialized from client input. `GraphQLContext` must come from the same trust boundary. When internal services call `DocumentCommands` directly, verify workload/delegated actor/context rather than blindly trusting caller-passed context.

### 11.2. Passing Dependencies Through Protected Interfaces

A strong practice is **never exporting raw mutation repositories to adapters**. Export only domain command/query services. In monorepos where arbitrary imports are possible, add boundary rules, static analysis, architectural tests, and code reviews. These technical controls cut the risk of *missing PEP calls*, though they are not absolute guarantees against deliberate developer bypasses.

## 12. SQL and Tenant-Scoped Repositories

Shared-schema data needs explicit tenant ownership:

~~~sql
CREATE TABLE projects (
  tenant_id uuid NOT NULL,
  id uuid NOT NULL,
  name text NOT NULL,
  PRIMARY KEY (tenant_id, id)
);

CREATE TABLE documents (
  tenant_id uuid NOT NULL,
  id uuid NOT NULL,
  project_id uuid NOT NULL,
  owner_user_id uuid NOT NULL,
  title text NOT NULL,
  status text NOT NULL,
  version bigint NOT NULL DEFAULT 1,
  PRIMARY KEY (tenant_id, id),
  FOREIGN KEY (tenant_id, project_id)
    REFERENCES projects(tenant_id, id)
);
~~~

### 12.1. Scopes and JOINs Must Match on Tenant Too

~~~sql
-- Illustrative query; membership/permissions are governed by policy service.
SELECT d.id, d.title, d.status, d.version
FROM documents AS d
JOIN projects AS p
  ON p.tenant_id = d.tenant_id
 AND p.id = d.project_id
WHERE d.tenant_id = :verified_tenant_id
  AND d.id = :document_id;
~~~

This is only a **metadata lookup / scoped query**, not a Permit for `document:read`; object-level and field-level authorization remain mandatory. Never return `title` prior to policy checks if titles are sensitive.

### 12.2. Conditional UPDATE Guards Against Resource State Changes

~~~sql
UPDATE documents
SET title = :validated_title,
    version = version + 1
WHERE tenant_id = :verified_tenant_id
  AND id = :document_id
  AND status = 'draft'
  AND version = :expected_version
RETURNING id, version;
~~~

**Never execute UPDATE unless prior permission for `document:update` on the object and `title` field was granted.** This query locks down state/tenant/version, preventing lost updates and certain TOCTOU bugs; it does not itself handle roles revoked between PDP check and commit.

### 12.3. Why Filter Tenant in Queries?

A global document UUID may be hard to guess, yet **it is neither a secret nor a permitted resource**. `WHERE tenant_id` does not replace object-level permissions, yet stops many cross-tenant bugs and prevents accidentally loading another tenant's data into PIPs/serializers.

### 12.4. Composite Foreign Keys and Child Tables

If child records/comments/files belong to a document, **`(tenant_id, document_id)`** foreign keys stop cross-tenant references. Never JOIN solely on `documentId` when IDs lack guaranteed global uniqueness. Scope unique constraints to business boundaries instead of global uniqueness that could inadvertently leak resource existence across tenants.

## 13. Database RLS: Complementary Guard, Not a Full PDP

PostgreSQL Row-Level Security reduces the risk of repositories omitting tenant filters:

~~~sql
ALTER TABLE documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE documents FORCE ROW LEVEL SECURITY;

CREATE POLICY document_tenant_scope ON documents
FOR ALL
USING (
  tenant_id = NULLIF(
    current_setting('app.tenant_id', true), ''
  )::uuid
)
WITH CHECK (
  tenant_id = NULLIF(
    current_setting('app.tenant_id', true), ''
  )::uuid
);
~~~

Every transaction must bind the **verified** tenant context:

~~~sql
BEGIN;
SELECT set_config('app.tenant_id', :verified_tenant_id, true);
SELECT id, title FROM documents WHERE id = :document_id;
COMMIT;
~~~

The **`true`** argument makes the setting transaction-local, preventing connection pools from reusing the prior request's `tenantId`.

### 13.1. Limits to Understand Clearly

- Custom setting **`app.tenant_id`** can be altered by code/SQL running under the same credentials; **not a standalone security boundary against arbitrary SQL injection**.
- App roles need least privilege, lacking **`BYPASSRLS`** and superuser rights; understand table-owner rules and **`FORCE RLS`**.
- Tenant-ID policies guard only the tenant boundary; **they do not know whether `ProjectEditor` may edit D-101**.
- RLS in this database does not protect files, search indexes, caches, or external exports.
- Test pool concurrency, missing tenant settings, background jobs, and migrations.
- When policies combine permissive/restrictive rules, understand composition rules so a broad rule never accidentally opens access.

**Database-layer takeaway:** RLS is valuable defense in depth where suitable, never a license to drop **domain PEPs** or scoped RBAC/ABAC/field policies.

## 14. Enforcement for List, Search, Count, and Export

**Detail endpoints** are not the only place requiring decisions. A list query may touch thousands of objects; checking permissions per item after pagination is both slow and causes wrong counts/pages while risking metadata leaks.

### 14.1. Visibility Predicates Before Pagination

~~~sql
-- project_visibility illustrates a data source evaluated by policy.
SELECT d.id, d.title
FROM documents d
WHERE d.tenant_id = :verified_tenant_id
  AND EXISTS (
    SELECT 1 FROM project_visibility pv
    WHERE pv.tenant_id = d.tenant_id
      AND pv.project_id = d.project_id
      AND pv.user_id = :authenticated_user_id
      AND pv.can_read = true
  )
ORDER BY d.id
LIMIT :page_size;
~~~

Real systems still require **`document:read`**/classification/explicit Deny policy, often via ACL/relationship-aware filters. Visibility predicates must match or stay narrower than the permitted set; **`can_read` in an auxiliary table never replaces the PDP** when permissions depend on additional conditions.

### 14.2. COUNT/Facets Are Data Too

If a user can see 12 documents yet the API returns **`total=900`** across the tenant, unauthorized statistics leak. Apply collection visibility to counts, facets, suggestions, autocomplete, and BI, or specify a dedicated statistical permission.

### 14.3. Exports Must Use a Separate Action

**`document:list`** or **`document:read`** does not automatically grant downloading a tenant-wide CSV. Export workers must check **`document:export`**, row scope, field policy, output file access, expiry, and auditing. Selecting all columns for export routinely violates field-level policy even when row filters are right.

### 14.4. Search Indexes Can Go Stale

Search services can lag behind owner or tenant changes. Index filters lower risk, yet sensitive hits require re-checking against authoritative sources/policies or enforcing a freshness contract—never returning snippets solely because the index holds a matching `tenantId`.

## 15. Field-Level Enforcement Is Not Frontend Work

Example document entity:

~~~json
{
  "id": "D-101",
  "tenantId": "T-ALPHA",
  "title": "Release plan",
  "ownerUserId": "U-17",
  "internalRiskScore": 93,
  "securityNotes": "restricted",
  "version": 7
}
~~~

A user granted **`document:read`** might be permitted to view only **`id`/`title`/`version`**. Field policies may yield projections, redactions, or Denies:

~~~ts
function projectAllowedFields<T extends Record<string, unknown>>(
  entity: T,
  fields: readonly (keyof T)[]
): Partial<T> {
  const output: Partial<T> = {};
  for (const key of fields) {
    output[key] = entity[key];
  }
  return output;
}
~~~

**This only projects after policy has verified `fields`.** If the caller sends `fields` containing `securityNotes` and code treats it as `allowedFields`, the vulnerability remains. Queries, serializers, GraphQL resolvers, logs, caches, and exports must all honor field policies.

### 15.1. Write Allowlists and Mass Assignment

Never let a title-update endpoint pass all of **`req.body`** straight into an ORM update. **`ownerUserId`, `tenantId`, `classification`, `status`** carry authorization semantics; only separately granted actions and valid policies may change them.

### 15.2. Nested GraphQL Fields Are Not Automatically Safe

Guarding `document(id)` on the parent resolver does not permit nested `document.securityNotes`. Guards may be needed at field resolvers or the canonical projection layer. Aliases, fragments, and introspection must never alter decisions on sensitive fields.

## 16. Workers, Queues, Schedulers, and Batches: Execution Paths Without HTTP

**Centralized enforcement** fails easily when guards live only in REST middleware. Workers, schedulers, importers, and event consumers bypass that router yet still produce side effects.

### 16.1. A Job Is Not Proof of Permit

~~~json
{
  "jobId": "J-701",
  "type": "document-title-sync",
  "requestedBy": "U-17",
  "verifiedTenantId": "T-ALPHA",
  "action": "document:update",
  "resourceIds": ["D-101", "D-102"],
  "requestPolicyVersion": "v13"
}
~~~

A job carrying `tenantId`/`action` **does not prove the actor is authorized on every item**. Workers must verify job source, workload identity, actor/delegation, allowed actions, scope, expiry, revocation, and resource state. D-101 and D-102 may differ in owner, status, and project.

### 16.2. Workers Sharing the Same Domain Command

~~~ts
async function processDocumentTitleJob(
  job: TrustedJob,
  worker: TrustedWorkload
): Promise<JobItemResult[]> {
  await verifyJobOriginAndWorkerScope(job, worker);
  const results: JobItemResult[] = [];

  for (const item of job.items) {
    const ctx = await resolveDelegatedRequestContext(job, worker, item);
    try {
      await documentCommands.updateTitle(ctx, {
        documentId: item.documentId,
        newTitle: item.title,
        expectedVersion: item.expectedVersion
      });
      results.push({ documentId: item.documentId, status: "updated" });
    } catch (err) {
      results.push({
        documentId: item.documentId,
        status: classifyFailureWithoutLeaking(err)
      });
    }
  }
  return results;
}
~~~

Illustrative code. **`resolveDelegatedRequestContext`** must verify tenant, chain, expiry/revocation—not merely copy `userId` from the payload and call it trusted. If an atomic batch is required, processing item-by-item here does not fit; use a batch transaction/plan.

### 16.3. Atomic or Partial?

- **Atomic:** One Denied item rolls back the entire batch.
- **Partial:** Commits only Permitted items and records per-item outcomes.
- **Snapshot:** Freezes the item set at submission, yet reauthorizes at execution per consistency contract.

Never "check the first item → update all items." Each resource/action/field/tenant must stay within scope or use a visibility predicate preserving the same policy.

### 16.4. Delayed Jobs and Revoked Permissions

A user has access at 09:00, gets revoked at 09:05, and the worker runs at 09:10. Reauthorize at run time, or use an approved **authorization lease** with explicit scope, expiry, and revocation. Never assume "already queued means Permitted forever."

### 16.5. Schedulers and Webhooks

Schedulers use workload identities, system-task policies, and tenant scopes; never treat all service accounts as admins. Webhooks must verify signatures/mTLS, prevent replays, and map external accounts to canonical tenants from internal sources; **payload `tenantId` never grants permissions**.

## 17. Service-to-Service Calls and Trusted Context Propagation

~~~text
Client -> API Gateway -> BFF -> Document Service -> Storage Service
                                   |
                                   +--> PDP/PIP
~~~

Three identities can coexist: **transport caller** (BFF mTLS), **origin actor** (U-17), and **effective/delegated subject** (for OBO/impersonation). Never trust `X-User-ID` headers if clients or services could spoof them. Use peer authentication, signed internal assertions, or token exchange with verified issuer/audience/scope and expiry.

### 17.1. mTLS Does Not Replace Business AuthZ

mTLS proves service A is calling service B; **it does not prove A may act as U-17 to edit D-201**. The resource service still verifies actor, action, tenant, resource, and delegation scope.

### 17.2. Preserve the Real Actor During Impersonation

Audits record `realActor`, `effectiveSubject`, `executorWorkload`, `session/delegationId`, and `verifiedTenant`. Never overwrite `actorId` with `targetUser`; SoD must evaluate the real human identity, never counting a worker as the approver.

### 17.3. Policy Sidecars Still Require a PEP

A library/sidecar PDP can accurately return Deny, yet if a service forgets to call it, a bypass exists. Mandatory domain guards, architectural tests, and database defense in depth remain essential.

### 17.4. Queues Are Not Absolute Trust Boundaries

Workers verify producers, job integrity, replay/idempotency, and item scope; arriving over an internal bus does not make content trustworthy or permissions current.

## 18. Choosing an Authorization Centralization Model

| Approach | Pros | Trade-offs | Controls |
|---|---|---|---|
| **Shared policy library** | Low latency, type-safe | Version drift | SDK tests + release governance |
| **Remote PDP** | Consistent decisions, fast updates | Network/availability | Timeouts, redundancy, fail closed |
| **PDP sidecar** | Close to PEP | Policy distribution lag | Health/version checks |
| **Embedded policy bundle** | Evaluates locally | Bundles can age | Version floor, integrity, expiry |
| **Domain authorization service** | Knows owner/ACL/action | Coupling/bottleneck | Clear API, bounded calls |
| **RLS/database rules** | Blocks bad queries near data | Lacks full business/field rules | Domain PEP, least privilege |

Small apps may use a shared authz module in a monolith. Microservices usually need **centrally managed policies** paired with **distributed PEPs across resource services**. "One place making decisions" does not mean "only one place blocking requests."

### 18.1. Remote PDPs Can Become Bottlenecks

Add redundancy, bounded timeouts, circuit breakers, latency SLOs, and signed local policy bundles where suitable. **Never handle an offline PDP with allow-all.** Fallbacks may use only approved, unexpired policy bundles/leases scoped to specific actions.

### 18.2. Different Languages, Identical Semantics

Node, Java, and Go must agree on effects, Deny precedence, `NotApplicable`/`Indeterminate`, obligation enforcement, and freshness. Use conformance tests rather than assuming shared JSON guarantees identical behavior.

### 18.3. Policy Governance

Domain teams own business rules; Security governs guardrails; Platform maintains runtime infrastructure. PAP allows centralized editing yet requires code reviews, approval/SoD, and versioning so no single person can silently widen global privileges.

## 19. Caching, Policy Versions, and Attribute Freshness

Mutable attributes include roles/project memberships, ownership, status, classification, tenant status, delegations/sessions, ACLs, and policies. Decision caches may need:

~~~text
actorId + verifiedTenantId + action + resourceId + resourceVersion
+ membership/ACL version + policyVersion + relevant context
~~~

This is not an exhaustive key for every policy; if decisions depend on IP, device assurance, time, amounts, or other context, bind or invalidate appropriately.

### 19.1. TTL Alone Is Insufficient for Revocation

A 10-minute cached Permit violates a 30-second revocation requirement and opens an unauthorized window. Use event invalidation, version fences, bounded decision leases, or live re-checks for high-risk actions. Never keep stale Permits past the freshness contract.

### 19.2. Decision Caches and Response Caches Differ

A cached `document:read` Permit differs from a cached serialized HTTP response. Responses must partition by principal/tenant/action/field/version or avoid shared caching because they can hold confidential data. A key using only `documentId` easily mixes tenants.

### 19.3. Concurrent PDP v12/v13 Versions

A new policy may add an explicit Deny. PEPs need a minimum acceptable `policyVersion`, record `policyVersion`/`decisionId` in audits, detect drift, and reject v12 indefinitely once v13 is mandatory.

## 20. TOCTOU: Permit Valid at Check Time, Invalid at Write Time

Example: D-101 is draft version 7; PDP Permits. Another actor transitions D-101 to approved version 8. An ID-only UPDATE handler lacking status/version still edits the approved document. That is **time-of-check to time-of-use**.

### 20.1. Conditional Update

~~~sql
UPDATE documents
SET title = :validated_title,
    version = version + 1
WHERE tenant_id = :verified_tenant_id
  AND id = :document_id
  AND status = 'draft'
  AND version = :decision_resource_version
RETURNING id, version;
~~~

If 0 rows return, do not treat the write as succeeded. Never emit `COMMITTED` audits or HTTP 2xx for a write that did not happen. Return 409/404/403 per contract.

### 20.2. Row Locks and External IAM Databases

Locking a document row in DB A does not lock a user's membership in IAM B. For sensitive permissions, define freshness/revocation rules, use version fences, consistent snapshots, or reauthorize close to commit; never promise strong consistency without architectural support.

### 20.3. Field Scope Binding

A **`update:title`** Permit must never apply to a whole-entity patch. Domain interfaces accept only `validatedTitle`, rejecting `ownerId`/`tenantId`/`classification`, which belong to separate actions.

### 20.4. `decisionId` Is Not a Permanent Capability

Never pass `decisionId` through a queue for a worker to apply to another resource. Signed authorization leases, when used, must bind subject, tenant, action, resource, policy/attribute versions, expiry, audience, revocation, and replay protection per threat model.

## 21. Fail Closed, Dependency Outages, and HTTP Responses

| Scenario | Typical PEP Response | Side Effect |
|---|---|---|
| Unauthenticated | 401 | None |
| Missing membership/action | 403/404 | None |
| Resource in wrong tenant | Consistent 404/403 | None |
| Deny or NotApplicable | 403 | None |
| PDP/PIP timeout | 503, Indeterminate | None |
| Policy version too old | 503/blocked | None |
| Unenforceable obligation | 500/503/blocked | None |
| Resource version conflict | 409 | No bad update |
| Permit and commit | 2xx | Only permitted operation |
| Permit yet rolled back | 409/503 | No commit |

**Fail closed** does not mean 403 for every failure; distinguish policy Deny from dependency outages, and block whenever a trustworthy Permit is absent.

### 21.1. Circuit Breakers

Circuit breakers can stop calling a failing PDP and return **`AUTHORIZATION_UNAVAILABLE`**. Never flip to Allow. Fallbacks may use only approved policy bundles/leases with valid version and expiry, never permission wildcards.

### 21.2. Bounded Retries

Define explicit timeouts, retry budgets, and jitter; never retry infinitely and crush the PDP. Never retry side effects without idempotency/reconciliation.

### 21.3. Break-Glass

If emergency exceptions are allowed, implement a dedicated workflow with scope, expiry, reason, step-up, approval/audit, and post-hoc review. Never accept `force=true`/`bypassAuth=true` on ordinary requests to skip enforcement.

## 22. Central Policy Management via PAP

Centralized enforcement also requires **centralized policy governance**: the same action/resource needs reviewed, versioned, tested rules instead of scattered controller `if-else` copies.

A useful PAP supports:
- Catalog of subjects/actions/resources/context and rule owners.
- Policy bundles with versions, effective dates, explicit Denies, and default deny.
- Review/approval/SoD for privileged rule changes.
- Static validation, simulation, and regression tests prior to publish.
- Signed policy artifacts/distribution when the threat model demands it.
- Minimum policy version enforcement for PEPs/PDPs and replica drift tracking.
- Controlled rollbacks, auditing who changed what, why, and its impact.
- Compatibility checks between schemas/obligations and service SDKs.

### 22.1. Adding a New Action

When adding **`POST /documents/:id/archive`**:

1. Define canonical action **`document:archive`**.
2. Specify role/scope/tenant/object state and explicit Denies.
3. Add rules with Permit/Deny tests, never defaulting to Permit.
4. Ensure the domain command calls PEP before updating status.
5. Share the same command across REST/GraphQL/workers if exposed via multiple adapters.
6. Add auditing, versioning/freshness, and a rollout plan.

Never let `archive` borrow a broad `update` permission merely because both modify documents.

### 22.2. Policy Version Mismatches SDK Version

Policy v14 may introduce a **`maskFields`** obligation that an older SDK cannot interpret. The PEP must **withhold data** whenever a mandatory obligation cannot be executed. CI/contract tests must verify compatibility across policy engine, SDKs, PEPs, and resource schemas.

### 22.3. Shadow Mode Is Not Enforcement

Shadow evaluation logs **would Permit/Deny** for comparison against production, yet shadow Permits must never unlock live requests. Canaries track outcomes, latency, version drift, rollback plans, and anomalous Denies.

### 22.4. PAP Itself Is a Resource Requiring Authorization

A `TenantAdmin` must not automatically gain permission to publish global policies. **`policy:create/review/approve/publish`** need their own scope, SoD, approvals, versions, and audits so the PAP never becomes a bypass vector.

## 23. Auditing: Separating Decisions from Enforcement Outcomes

An illustrative audit event:

~~~json
{
  "eventId": "AUD-901",
  "requestId": "req-901",
  "decisionId": "dec-901",
  "actorId": "U-17",
  "actorType": "user",
  "action": "document:update",
  "resourceType": "Document",
  "resourceId": "D-101",
  "verifiedTenantId": "T-ALPHA",
  "resourceVersionBefore": 7,
  "resourceVersionAfter": 8,
  "policyVersion": "v13",
  "authorizationEffect": "Permit",
  "enforcementOutcome": "COMMITTED",
  "entryPoint": "graphql",
  "domainTransactionId": "tx-901"
}
~~~

A Denied request has **`enforcementOutcome=BLOCKED`** and performs no write. A PIP timeout is **`Indeterminate`**, never logged as "user intentionally lacked permission."

### 23.1. Questions Audits Must Answer

- Who passed AuthN, and do real actor and effective subject differ?
- Which action/resource/tenant, `policyVersion`, and `attributeVersions` applied?
- Which entry point/domain PDP/PEP ran?
- Were field/data-release obligations enforced?
- Did the DB commit, job enqueue, file export, signed URL, or provider call actually happen?
- Were there revocations/TOCTOU/stale caches during the decision?
- Did any side effect lack `decisionId`, `requestId`, or transaction correlation?

### 23.2. Transactional Outbox

For writes requiring mandatory auditing, business changes and outbox rows are written **atomically in the same transaction** when sharing a DB. Publishers emit post-commit, and consumers deduplicate via stable `eventId`. Never record **`DocumentUpdated COMMITTED`** solely on a PDP Permit when `UPDATE` did not run.

### 23.3. Auditing Reads and Denies

Reads lack a business write transaction; use a durable audit channel per policy. For sensitive data, require audit evidence to persist before releasing data. **`ResponsePrepared`** differs from **`DataReturned/DeliveryConfirmed`**; never claim the client received data without delivery proof.

### 23.4. Protecting the Audit Store

Audits contain sensitive tenants, actors, policies, reasons, and resource IDs. Readers require object/tenant/field authorization; writers are append-only; retention services hold dedicated privileges. Never log raw JWTs, refresh tokens, session cookies, passwords, signed URLs, or full PII-laden responses.

### 23.5. Metrics and Alerts

Track Permit/Deny/NotApplicable/Indeterminate by action/entry point, mutations lacking decision correlation, tenant/field mismatches, policy drift, stale attributes, PDP latency/outages, blocked jobs, and audit backlogs. Avoid unbounded-cardinality labels like `userId`/`resourceId` on metrics; keep details in protected audits.

## 24. How to Guarantee No Bypass Paths Exist

Having `@RequirePermission` annotations or a shared SDK **is insufficient** if other paths can hit the DB or files directly.

### 24.1. Inventory Side-Effect Sinks

~~~text
REST mutating routes
GraphQL mutations and field resolvers
gRPC/RPC/internal endpoints
scheduled jobs and queue consumers
CSV import/export, admin tools, CLI
database writes, object-storage uploads/downloads
search/query/analytics endpoints
webhooks and integration callbacks
policy/role/tenant-management APIs
~~~

A control table:

| Entry Point | Domain Action | Domain Service | Guard |
|---|---|---|---|
| REST PATCH title | `document:update:title` | `DocumentCommands` | Domain PEP |
| GraphQL update title | `document:update:title` | `DocumentCommands` | Domain + field |
| Worker sync title | `document:update:title` | `DocumentCommands` | Job + domain |
| CSV import | `document:bulk_update` | `BulkCommands` | Batch + item |
| REST export | `document:export` | `ExportCommands` | Collection + output |
| CLI owner transfer | `document:transfer_owner` | `OwnershipCommands` | Workflow PEP |

If a write path does not map to a domain action, review it before shipping.

### 24.2. Dependency Boundaries

Do not export raw mutation repositories to adapters unnecessarily. Use package visibility, static architecture tests, code owners, and least-privilege DB roles. Types like **`TrustedContext`** catch developer mistakes, yet runtime verification remains essential: TypeScript types can be cast or forged from untrusted inputs.

### 24.3. Negative Contract Tests

For the same subject/action/resource:

~~~text
REST PATCH         -> Deny
GraphQL mutation   -> Deny
gRPC               -> Deny
Queue job          -> Deny
CSV import         -> Deny
Admin CLI          -> Deny unless explicitly granted
DB role direct API -> Blocked/scoped by database privileges
~~~

**Inspect database/queue/file/cache after Deny**, not only HTTP codes. REST returning 403 while GraphQL commits an UPDATE is a security coverage bug.

### 24.4. Code Review from Side-Effect Sink Backward to PEP

When a PR adds a queue consumer, trace what DB tables it writes, files it creates, or providers it calls, then walk backward to the guard. Hunt for **`repo.update`**, **`storage.signUrl`**, **`policy.publish`**, or **`roles.assign`** calls lacking action/tenant/object policy rather than checking only controller annotations.

## 25. Common Centralized Enforcement Mistakes

### Mistake 1: AuthN Only at API Gateway

Gateway verifies tokens, then domain services let any authenticated user update. **Fix:** Domain PEP checks action, object, tenant, and fields.

### Mistake 2: Each Controller Checks Roles Independently

Rules are duplicated across files, omitting scope or explicit Denies. **Fix:** Action catalog, shared policy semantics, and mandatory domain guards.

### Mistake 3: GraphQL Bypasses REST

Resolvers call the ORM directly. **Fix:** Resolvers call the shared command/query service, and nested fields enforce authorization too.

### Mistake 4: Workers Are Trusted by Default

Broad workload credentials, jobs holding client-editable `tenantId`. **Fix:** Producer integrity, job provenance, actor/workload scope, and reauthorization.

### Mistake 5: Role/UserId/TenantId Headers Trusted Blindly

Callers pick their own identity or scope. **Fix:** AuthN from trusted sources, verified tenant selection, never raw headers as Permits.

### Mistake 6: Global Roles in a Multi-Tenant App

Tenant A's `ProjectEditor` works in tenant B. **Fix:** Scoped assignments, `resourceTenantId`, and object membership/ACLs.

### Mistake 7: PDP Permits While Serializer Drops Obligations

Sensitive fields leak even when policy allowed only a few fields. **Fix:** Enforce mandatory obligations at projection/GraphQL/export layers.

### Mistake 8: Right Tenant, Out-of-Scope Object

Same-tenant user lacks access to project P-20 yet query filters only `WHERE tenant_id`. **Fix:** Object-level relation/ACL policies.

### Mistake 9: Collapsing All Effects into One Boolean

`NotApplicable` or `Indeterminate` treated as Allow. **Fix:** Typed effects and default-deny PEPs.

### Mistake 10: PDP Timeout Opens Access

Availability prioritized via allow-all. **Fix:** Fail closed, or fall back only to approved versioned/expiring scoped bundles/leases.

### Mistake 11: Permit Cached Only by `resourceId`

A's Permit reused for B or for delete. **Fix:** Context-bound cache keys, invalidation/freshness.

### Mistake 12: Old SDK Ignores Unknown Mandatory Obligations

New policy requires `maskFields`, old service returns full response. **Fix:** Compatibility tests and rejecting unsupported obligations.

### Mistake 13: Batch Checks Only the First Item

One Permit opens thousands of unauthorized items. **Fix:** Per-item decisions or policy-equivalent bulk visibility filters.

### Mistake 14: Filtering After Pagination

Lists, counts, or facets leak unauthorized data. **Fix:** Predicates before pagination and aggregation.

### Mistake 15: RLS Session Context Leaks to Next Request

Connection pool retains old `tenantId`. **Fix:** Transaction-local settings, least-privilege roles, and pool tests.

### Mistake 16: Impersonation Drops Actor Restrictions

Support inherits every privilege of the target. **Fix:** Composite actor+subject+session policies, Deny sensitive actions.

### Mistake 17: TOCTOU on Owner/Status

Decision used stale version, unconditional UPDATE. **Fix:** Conditional writes, revalidation/version fences.

### Mistake 18: Audit Permit Logged as COMMITTED

Transaction rolled back while logs claim execution succeeded. **Fix:** Separate decision effect and enforcement outcome fields.

### Mistake 19: Exports Reuse Read Permissions

Permission to read one page allows downloading tenant-wide ZIP/CSV. **Fix:** Export action, row/field scope, and output-file authorization.

### Mistake 20: Hidden Admin Bypass

Body `force=true`, `skipAuth=true`, or a special role bypasses everything. **Fix:** Dedicated break-glass workflow with scope, expiry, approvals, and post-audit.

### Mistake 21: Policies Published Without Review

PAP becomes a global privilege-escalation path. **Fix:** Policy owners, versioning, review/SoD, and conformance tests.

### Mistake 22: Tests Cover Only REST Happy Paths

GraphQL, queues, gRPC, search, caches, and files go untested. **Fix:** Cross-entry-point negative tests asserting side effects.

## 26. Centralized Enforcement Test Matrix

Fixtures: U-17 `ProjectEditor` T-ALPHA/P-10; U-29 `ProjectViewer` T-ALPHA/P-20; U-70 `ProjectEditor` T-BETA/P-90. D-101 is T-ALPHA/P-10/draft, D-102 is T-ALPHA/P-20/approved, D-201 is T-BETA/P-90/draft. Update policy permits only draft titles with valid tenant/project permission.

| # | Scenario | Expected Result |
|---|---|---|
| 1 | U-17 updates D-101 title via REST | Permit if policy holds |
| 2 | U-17 updates D-101 via GraphQL | Same policy/outcome as REST |
| 3 | U-17 updates D-101 via valid OBO gRPC | Same business AuthZ/provenance |
| 4 | U-17 updates D-101 via approved worker job | Only permitted fields/items |
| 5 | U-17 updates D-102 in different project | Denied across all entry points |
| 6 | U-17 updates D-201 in tenant B | Denied cross-tenant |
| 7 | Viewer U-29 tries updating D-102 | Function Denied |
| 8 | U-70 updates D-201 in tenant B | Permit if role/project/status remain valid |
| 9 | U-17 spoofs body `tenantId=T-BETA` | Verified tenant unchanged |
| 10 | Client sends header `X-Role=Admin` | No privilege escalation |
| 11 | Client sends query `userId=U-34` | Not used as principal |
| 12 | Reuses D-101 decision to edit D-201 | Not reused |
| 13 | Reuses read Permit for delete | Not reused |
| 14 | Unauthenticated user | 401, no side effect |
| 15 | Valid JWT signature with wrong audience | AuthN rejected |
| 16 | JWT role revoked while token unexpired | No stale Permit past contract |
| 17 | Valid mTLS workload lacking business scope | Denied |
| 18 | Non-existent `tenantId` | No verified context created |
| 19 | Suspended tenant | Blocked per policy |
| 20 | Resource metadata not found | No owner/tenant leaked |
| 21 | PDP effect Deny | No DB/job/file updates |
| 22 | PDP effect NotApplicable | Default deny |
| 23 | PDP effect Indeterminate | Fail closed |
| 24 | PDP timeout | Never fails open |
| 25 | PIP membership unavailable | No Permit |
| 26 | Explicit Deny overrides broad Admin | Denied |
| 27 | `policyVersion` below minimum floor | Old Permit rejected |
| 28 | Expired decision | Does not execute |
| 29 | Permit with `maskFields` | Forbidden fields withheld |
| 30 | PEP does not understand mandatory obligation | Does not return full entity |
| 31 | PATCH `ownerUserId` via `updateTitle` | Mass assignment rejected |
| 32 | PATCH `tenantId` via `updateTitle` | Tenant unchanged |
| 33 | PATCH `classification` | Cannot edit using title permission |
| 34 | `document:update` substituted for `transfer_owner` | Denied without dedicated permission |
| 35 | UI hides Edit while direct HTTP sent | Server checks independently |
| 36 | REST route alias forgot guard | Caught by negative test |
| 37 | GraphQL mutation calls repo directly | Architecture/integration test FAILS |
| 38 | GraphQL nested `securityNotes` unauthorized | Blocked by field policy |
| 39 | GraphQL aliases for multiple objects | Each resource checked |
| 40 | GraphQL DataLoader cache lacks tenant | Never returns cross-tenant data |
| 41 | List missing object visibility predicate | Test FAILS if rows leak |
| 42 | COUNT includes out-of-scope objects | Test FAILS |
| 43 | Facets/autocomplete leak another project | Test FAILS |
| 44 | Search index holds stale owner | Recheck or valid freshness |
| 45 | Has `document:read` without export permission | Export Denied |
| 46 | CSV export includes confidential fields | Blocked by field policy |
| 47 | Export job includes out-of-tenant D-201 | Never exported |
| 48 | Atomic batch with one Denied item | Whole batch rolled back |
| 49 | Partial batch with one Denied item | Commits only Permitted items |
| 50 | Queue payload tenant tampered | Blocked by worker |
| 51 | Job queued then actor revoked | Worker reauthorizes or uses valid lease |
| 52 | Worker lacks workload identity/scope | Blocked |
| 53 | Forged webhook signature | Zero side effects |
| 54 | Valid webhook with different tenant mapping | Never updates wrong tenant |
| 55 | API returns 403 yet UPDATE succeeded | Test FAILS |
| 56 | API returns 200 yet transaction rolled back | Test FAILS |
| 57 | Resource version changed between PDP and write | Blocked by conditional update |
| 58 | Owner/ACL changed between PDP and write | Revalidated / version fence |
| 59 | DB query missing `app.tenant_id` | RLS returns no rows |
| 60 | Pool reuses prior request's `tenantId` | Test FAILS if mixed |
| 61 | DB role holds broad `BYPASSRLS` | Configuration test FAILS |
| 62 | RLS tenant matches, object permission fails | Domain PEP Denies |
| 63 | Cache key uses only `documentId` | Cross-tenant leakage test FAILS |
| 64 | Cached read Permit applied to delete | Not used |
| 65 | Cached response contains forbidden fields | Not served |
| 66 | CDN shared cache across actors | No response leaked |
| 67 | Audit `COMMITTED` written before commit | Test FAILS |
| 68 | Mandatory audit outbox fails | Rolled back |
| 69 | Outbox publishes event twice | Consumer deduplicates |
| 70 | PDP v12/v13 running simultaneously | Minimum-version fence |
| 71 | New action missing rule | NotApplicable/Deny |
| 72 | CLI/admin script calls repo bypassing guard | Boundary test/DB catches it |
| 73 | Support impersonation actor differs from target | Composite policy + accurate audit |
| 74 | SoD two accounts belonging to same human | Cannot self-approve |
| 75 | Break-glass missing reason/expiry | Denied / safe workflow |
| 76 | PDP outage | Alerted, fail-safe |
| 77 | Tenant A audit reader reads B's events | Denied |
| 78 | GET secret uses generic read permission | Dedicated field/function rule |
| 79 | Signed URL for tenant B file | No link issued |
| 80 | Internal gRPC missing user/delegation context | Never defaults to Admin |

### 26.1. Verify All Side Effects After Deny

Inspect DB state, queues, files/exports, response bodies/fields/counts, audit effects/outcomes, caches, and provider calls. **An HTTP 403 does not prove data went unmodified.** After Permit, verify only the exact permitted action and scope executed.

### 26.2. Positive and Negative Tests Complement Each Other

Positive tests prove authorized users are not wrongly locked out. Negative tests prove **bypasses fail across every adapter and sink**. A single REST happy-path test never proves centralized enforcement.

## 27. Multi-Entry-Point Integration Tests

The tests below verify **actual PEPs** and domain state, not just standalone PDP unit tests. Tokens/IDs are synthetic fixtures for an authorized test environment.

~~~ts
describe("Centralized authorization enforcement", () => {
  it("denies cross-tenant title update via REST", async () => {
    const before = await testDb.getDocument("T-BETA", "D-201");

    const res = await request(app)
      .patch("/api/tenants/T-ALPHA/documents/D-201/title")
      .set("Authorization", "Bearer TEST_TOKEN_U17")
      .send({ title: "forbidden", expectedVersion: before.version });

    expect([403, 404]).toContain(res.status);
    expect(await testDb.getDocument("T-BETA", "D-201")).toEqual(before);
  });

  it("denies the same cross-tenant update via GraphQL", async () => {
    const before = await testDb.getDocument("T-BETA", "D-201");

    const res = await graphQLAs("TEST_TOKEN_U17", {
      query: "mutation($id: ID!, $v: Int!) { updateDocumentTitle(id:$id, title:\"forbidden\", expectedVersion:$v) { id } }",
      variables: { id: "D-201", v: before.version }
    });

    expect(res.errors?.length).toBeGreaterThan(0);
    expect(await testDb.getDocument("T-BETA", "D-201")).toEqual(before);
  });

  it("blocks a forged tenant in a worker job", async () => {
    const before = await testDb.getDocument("T-BETA", "D-201");

    const result = await runWorkerWithTestJob({
      requestedBy: "U-17",
      claimedTenantId: "T-BETA",
      itemId: "D-201",
      action: "document:update"
    });

    expect(result.status).toBe("blocked");
    expect(await testDb.getDocument("T-BETA", "D-201")).toEqual(before);
  });

  it("fails closed when the PDP is unavailable", async () => {
    await testFixture.setPdpUnavailable(true);
    const before = await testDb.getDocument("T-ALPHA", "D-101");

    const res = await request(app)
      .patch("/api/tenants/T-ALPHA/documents/D-101/title")
      .set("Authorization", "Bearer TEST_TOKEN_U17")
      .send({ title: "blocked", expectedVersion: before.version });

    expect([503, 403]).toContain(res.status);
    expect(await testDb.getDocument("T-ALPHA", "D-101")).toEqual(before);
  });

  it("does not allow changing owner and tenant via a title API", async () => {
    const before = await testDb.getDocument("T-ALPHA", "D-101");

    const res = await request(app)
      .patch("/api/tenants/T-ALPHA/documents/D-101/title")
      .set("Authorization", "Bearer TEST_TOKEN_U17")
      .send({
        title: "allowed?",
        expectedVersion: before.version,
        ownerUserId: "U-70",
        tenantId: "T-BETA"
      });

    expect([400, 403, 422]).toContain(res.status);
    expect(await testDb.getDocument("T-ALPHA", "D-101")).toEqual(before);
  });
});
~~~

**Note:** Test code omits full imports, fixtures, and setup, highlighting key assertions. GraphQL may return HTTP 200 with an `errors` array; inspect both response and DB. Worker tests must run through real queue/consumer paths rather than mocking away the PEP and claiming coverage.

### 27.1. Contract Tests for the Policy Engine

~~~text
input: U-17, document:update, D-101/T-ALPHA/P-10/draft
expected: Permit when role and title field are valid

input: U-17, document:update, D-102/T-ALPHA/P-20/approved
expected: Deny

input: U-17, document:update, D-201/T-BETA/P-90/draft
expected: Deny

input: U-17, document:delete, D-101
expected: Deny if missing delete permission

input: valid actor/resource, PIP unavailable
expected: Indeterminate, PEP blocks
~~~

Test not only that the engine returns the right effect, but also **the mapping from effect to PEP execution**. If a PDP returns Deny accurately yet the handler still calls `repository.update`, the integrated security test must FAIL.

### 27.2. Cross-Adapter Consistency Tests

With identical fixtures, send requests through REST/GraphQL/gRPC/worker. Verify:
- Identical canonical action, tenant, resource metadata, and `policyVersion`.
- Zero domain side effects on Deny.
- No bugs caused by an adapter failing to pass **owner/project/field context**.
- Audits preserve distinct `entryPoint`, actor, and `decisionId` while outcomes match.
- When resource version changes, no adapter overwrites newer state.

### 27.3. Negative Tests Should Inject Dependency Failures

Inject PDP timeouts, stale role caches, delayed revocation events, DB conflicts, audit outbox errors, and job replays. Without fault injection, a system tested only on happy paths can fail open in production.

## 28. Optimizing Performance Without Dropping Authorization

Centralized enforcement can add latency from PIP/PDP calls. Optimize while preserving invariants:

- **Batch authorization** with explicitly bound item IDs and actions.
- **Visibility predicates** filtering in the DB to avoid N+1 checks on lists.
- **Local policy bundles** with contractual signatures/versions/freshness.
- **PIP caching** with TTL and invalidation on role/ACL/owner changes.
- **Timeout budgets** and circuit breakers that never fail open.
- **Load tests** across tenants with many objects and complex role scopes.
- **Canary rollouts** for new policy bundles measuring outcome drift.
- **Protected metrics/traces** for latency and counts, minimizing PII.
- **Reconciliation** between caches/relationship graphs and sources of truth.

### 28.1. Bulk Authorization Instead of Skipping Per-Item Checks

For exporting 10,000 documents, calling the PDP once per row can be expensive. Build a **bulk visibility predicate** approved by domain/PDP, apply it in SQL with tenant/project/share/classification/deny rules, and validate equivalence against the per-item evaluator via conformance tests. Never treat a general collection Permit as an automatic Permit for every uninspected item.

### 28.2. Do Not Cache Decisions Missing Context

The same D-101 can yield different effects for different principals, actions, tenants, devices, timestamps, field projections, or `policyVersion`. Cache keys must cover all dependencies or PEPs must re-evaluate. TTL alone never replaces revocation contracts.

## 29. Adoption Roadmap for Existing Systems

To migrate away from scattered checks:

1. **Inventory:** Routes, GraphQL/gRPC, workers, queues, exports, database sinks.
2. **Threat model:** BOLA/BFLA, field exposure, cross-tenant, SoD, privilege escalation.
3. **Action catalog:** Resource types, permission/action names, scopes/owners.
4. **Decision contract:** Effects, obligations, error semantics, versions, freshness.
5. **Trusted context:** AuthN, tenant verification, workloads, delegation/impersonation.
6. **Domain services:** Place guards inside reused command/query paths.
7. **Boundary controls:** Restrict raw mutation repositories, least-privilege DB roles, RLS where appropriate.
8. **Conditional writes:** Tenant/status/version guards, domain validation, and audit outboxes.
9. **Cross-entry-point tests:** Single policy fixture testing REST/GraphQL/workers and DB state.
10. **Shadow simulation:** Observe new policy diffs without granting access.
11. **Canary rollout:** Watch Deny/Indeterminate rates, latency, stale caches, `policyVersion`.
12. **Governance:** Every new action needs an owner, policy, and CI tests.
13. **Periodic review:** Reconcile entry-point inventory with code and runtime telemetry.
14. **Incident playbook:** When a bypass is found, rapidly block the dangerous path, preserve audits, and remediate cleanly.

### 29.1. Do Not Mark "Protected" Based Only on Annotations

A route wearing `@RequirePermission` can still return forbidden fields or run UPDATE before the guard. Declare coverage only once execution-path and side-effect tests satisfy invariants.

### 29.2. Default Deny Does Not Mean Adding Allow-All to Silence Errors

When migrating legacy systems to default deny, valid actions may initially be blocked. Find the exact canonical action and add explicitly scoped Permits—never add wildcard Allows to quiet alerts.

### 29.3. Fix Discovered Bypass Paths Immediately Without Waiting for Full Migration

If a GraphQL mutation currently bypasses object checks and writes cross-tenant, restrict/fix it within authorized channels right away. Never delay remediation because a policy-engine refactor is underway.

## 30. Case Study: REST Checks Permissions While GraphQL and Worker Do Not

A system has a REST route:

~~~ts
app.patch("/documents/:id", requireAuthentication, async (req, res) => {
  const d = await repo.findById(req.params.id);
  if (!d || !await canUpdate(req.user, d)) {
    return res.sendStatus(403);
  }
  await repo.update(req.params.id, req.body);
  return res.sendStatus(204);
});
~~~

GraphQL:

~~~ts
const resolvers = {
  Mutation: {
    updateDocument: async (_: unknown, args: UpdateArgs) =>
      repo.update(args.id, args.patch)
  }
};
~~~

Worker:

~~~ts
queue.on("document-sync", async job => {
  await repo.update(job.documentId, job.patch);
});
~~~

### 30.1. Questions

1. Identify at least ten vulnerabilities or missing conditions across the three snippets.
2. Define a minimal action catalog for read, update, export, and transfer owner.
3. Identify the source of truth for actor, tenant, owner, project, classification, and status.
4. Refactor REST/GraphQL/worker onto shared **`DocumentCommands.updateTitle`**.
5. How does each adapter build trusted context without trusting client fields?
6. Write SQL conditional update preserving tenant/status/version.
7. How do you stop transport adapters from calling raw repository mutations?
8. When the PDP returns `NotApplicable` or is unavailable, how should responses and audits behave?
9. If adding CSV import, choose atomic vs. partial and explain what each item must check.
10. Write at least eight negative tests covering cross-tenant, mass assignment, worker revocation, and TOCTOU.

### 30.2. Solution Hints

Flaws: `findById` lacks tenant scope; `canUpdate` may check only role; `req.body` mass assignment; missing status/version fence; GraphQL lacks AuthN/AuthZ; worker skips producer/actor/tenant verification; no field-level checks; no audit/outbox; no default deny; unrestricted DB roles; missing cache/consistency policy and tests.

You need a **domain command** taking typed inputs (`documentId`, `newTitle`, `expectedVersion`) only; it loads tenant-scoped metadata, calls the PEP with canonical action and object/field checks, runs conditional SQL, writes audit/outbox, and returns accurate outcomes. REST/GraphQL/workers only translate transport/trusted identity into the command without duplicating business `if`s. Workers must also verify job origin, delegated scope, and freshness.

### 30.3. Refactoring Alone Is Not Automatically Safe

Moving logic into one class does not create security by itself. If that class merely calls **`repo.update`** without guards and field policies, the bug persists. **Final acceptance criterion: Deny causes zero side effects on every entry point.**

## 31. Centralized Enforcement Implementation Checklist

- [ ] Distinguish centralized policy, centralized decision, and distributed PEPs.
- [ ] Gateway AuthN is never treated as sufficient for object/tenant/field authorization.
- [ ] Complete inventory of REST/GraphQL/gRPC/workers/CLI/batches/webhooks.
- [ ] Every domain action has a canonical name, resource type, policy, and owner.
- [ ] Client-selected tenant IDs are resolved and verified for membership/delegation.
- [ ] Actor and workload identities come from trusted AuthN, never arbitrary body/header values.
- [ ] Domain commands/queries serve as the shared execution path across entry points.
- [ ] Transport adapters cannot call raw mutation repositories where preventable.
- [ ] PEPs check function/object/tenant/field/ABAC per resource.
- [ ] PDP effects `Permit`/`Deny`/`NotApplicable`/`Indeterminate` map consistently.
- [ ] Explicit Deny and default deny cannot be bypassed by broad roles.
- [ ] Mandatory obligations are enforced; unknown mandatory obligations block.
- [ ] Scoped RBAC by tenant/project, never reusing global roles arbitrarily.
- [ ] Owner/status/classification come from authoritative resource metadata.
- [ ] SQL JOIN/WHERE preserve tenant; conditional updates preserve status/version.
- [ ] RLS/DB roles provide defense in depth; connection pools and workers are tested.
- [ ] List/search/count/facets apply visibility predicates before pagination.
- [ ] Exports have a separate action, row/field/file access scope, and auditing.
- [ ] GraphQL nested fields, aliases, and DataLoaders create no bypass paths.
- [ ] gRPC verifies workload and user/delegation/OBO context.
- [ ] Queues/webhooks verify producers, replay protection, tenant mapping, and item scope.
- [ ] Caches/decision leases have proper keys/versions/freshness and invalidation.
- [ ] Unavailable PDP, stale policy, or unknown obligation never fails open.
- [ ] TOCTOU is mitigated via version fences/transactions/reauthorization as needed.
- [ ] PAP changes are versioned, reviewed, approved/SoD-checked, and regression-tested.
- [ ] Dedicated break-glass workflow with scope/expiry/reason/audit, no hidden bypasses.
- [ ] Audits store `decisionId`, actor, tenant, action, resource, policy version, and outcome.
- [ ] Writes + audit/outbox have appropriate atomicity; event collectors are idempotent.
- [ ] Negative tests compare REST/GraphQL/gRPC/workers/batches on identical cases.
- [ ] Tests verify zero side effects after Deny, not merely HTTP status codes.
- [ ] Monitoring tracks PDP/PEP latency, Deny/Indeterminate, version drift, and audit backlog.
- [ ] CI/code reviews catch new side-effect sinks missing guards.
- [ ] Incident runbooks exist for PIP/PDP/audit outages alongside clear revocation policies.

## Key Takeaways

**Centralizing enforcement means unifying how policies are interpreted and routing business execution so every sensitive action passes through trustworthy authorization without any entry point bypassing it.** Policies can be managed centrally, while **PEPs must guard resource-protecting boundaries** from API/domain services down to workers and the data layer. A gateway verifying JWTs never replaces object-level, tenant-level, field-level, and TOCTOU protections.

Every request requires **subject – action – resource – context**, verified identity/tenant, scoped RBAC/ABAC, object permissions, and a **valid Permit with enforceable obligations** before releasing data or triggering side effects. `Deny`/`NotApplicable`/`Indeterminate` must halt execution. Maintain policy/attribute freshness, conditional writes, audit/outbox correlation, and cross-entry-point tests. **Do not ask only "is middleware attached?"; prove that every path lacking a Permit can neither disclose data nor alter state unlawfully.**

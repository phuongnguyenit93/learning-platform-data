# Function mapping: mapping functions to actions and access permissions

A document management system has these functions: listing documents, reading content, editing drafts, approving, exporting CSVs, and managing sharing permissions. The UI may display the "Approve" button only to users with the `approver` role, yet an attacker can still call `POST /documents/42/approve` directly. If the API checks only login status without knowing **which permission that function requires**, UI permissions offer zero protection.

**Function mapping** in authorization is establishing a clearly governed relationship between each **function execution path** (HTTP route, controller, use case, RPC method, GraphQL resolver, message handler, background job, etc.) and the **business action/permission** the subject must hold. Proper mapping tells the Policy Enforcement Point (PEP) what **action, resource, tenant, and context** to ask the Policy Decision Point (PDP) to evaluate before producing side effects or releasing data.

This lesson belongs to the **Function-level** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. Learners apply the **subject – action – resource – context** model, RBAC/ABAC, object-level and tenant-level permissions, server-side enforcement, policy governance, auditing, and testing for **Broken Function Level Authorization (BFLA)**.

## 1. Learning objectives

After this lesson, you will be able to:

- Explain **function mapping** and distinguish function, endpoint, action, permission, role, resource, handler, and policy.
- Inventory every entry point reaching protected functions, not only buttons visible in the UI.
- Build a **Function → Action → Resource → Policy/Scope** matrix and spot missing, ambiguous, or overly broad mappings.
- Design mappings with a **default deny** rule when a function or action is undeclared, never assuming new functions are public.
- Distinguish **one-function-one-action**, **many-endpoints-one-action**, **one-endpoint-many-actions**, and multi-side-effect functions.
- Integrate mappings into server-side PEPs; resolve tenant principals, load resources, check RBAC/ABAC/ACLs, and handle PDP errors.
- Protect REST, GraphQL, gRPC, WebSocket, queue consumers, crons, exports, and permission-administration APIs consistently.
- Write tests for coverage, authorization contracts, BFLA, BOLA/IDOR, cross-tenant access, stale policies, role escalation, and TOCTOU.

## 2. Distinguishing function, endpoint, action, and permission

A common error is treating these terms as synonyms:

| Concept | Role | Example |
| --- | --- | --- |
| **Function (business capability)** | Capability the system provides | Approving documents |
| **Entrypoint** | Where users/systems can trigger the function | `POST /invoices/:id/approve` |
| **Handler / use case** | Business execution code | `approveInvoice()` |
| **Action** | Operation identifier evaluated by policy | `invoice:approve` |
| **Permission** | Capability to perform an action granted by the permission model | `invoice:approve` in the `approver` role |
| **Role** | Group of permissions assigned to a principal | `finance_approver` |
| **Resource** | Target object acted upon | Invoice `inv-A-42` in tenant A |
| **Context** | Request-time conditions | Invoice is `PENDING`; valid MFA present |
| **Decision** | Policy evaluation result | `PERMIT`, `DENY`, or error/not-applicable state |

Permission names may match action names (`invoice:approve`), yet conceptually **an action is what is requested**, whereas **a permission/grant is the basis of authorization**. A function having an assigned action does not mean every caller receives Permit.

### Scope of "function-level"

Function-level authorization asks: **is the subject permitted to use this kind of function?** For example, a `viewer` cannot invoke the role-assignment function. Object-level authorization then asks: **may that function be applied to this exact object?**

```text
Function check:
  Can the Subject perform document:update?

Object/context check:
  Can the Subject update doc-A-42?
  Does doc-A-42 belong to the same tenant?
  Does the Subject hold owner/ACL/project scope?
  Is doc-A-42 in a state permitting update?
```

**Both checks must go together** when required by policy. BFLA is missing permission checks on the *function*; BOLA/IDOR is missing permission checks on the *specific object*. A route with accurate mapping can still suffer from BOLA if it skips loading the object and checking tenant/ACL.

## 3. Why function mapping matters

In many codebases, a single function appears in several places:

```text
UI button "Export"
    -> REST POST /documents/export
    -> GraphQL exportDocuments mutation
    -> Admin report endpoint
    -> Queue message ExportDocumentsRequested
    -> Worker executeExport()
```

If only the REST controller checks `document:export` while the GraphQL resolver calls `executeExport()` directly, a second entry point bypasses permissions. If only the UI button is hidden, every API can still be called directly. If middleware waves through all `POST` requests for "logged-in users," high-risk functions remain exposed.

Function mapping provides:

1. **Consistency:** equivalent entry points enforce equivalent actions/policies.
2. **Gap detection:** unmapped new functions must be blocked or fail tests.
3. **Governance:** visibility into which operations are affected when roles/permissions change.
4. **Auditing:** logs record `invoice:approve` rather than merely "HTTP POST."
5. **Least privilege:** separates `document:read` from `document:export` and `role:assign`.
6. **Testability:** generates a test matrix from the manifest covering both Permit and Deny.
7. **Defense in depth:** protects both entry points and sensitive execution boundaries.

An incomplete mapping or one sitting only in docs without enforcement **creates zero security**.

## 4. Steps to build a function inventory

Before binding actions, know **which points can cause side effects or disclose information**:

| Source | Examples to catalog | Risk of omission |
| --- | --- | --- |
| REST | `POST /roles/assign`, `GET /documents` | Legacy APIs lacking UI remain reachable |
| GraphQL | `approveInvoice` mutation, nested `documents` field | Root checked while nested resolver unchecked |
| gRPC/RPC | `InvoiceService.Approve` | Trusting internal network and skipping authz |
| WebSocket | `document.publish` message | Checking only at connect, not per command |
| Message consumer | `ExportRequested` handler | Forged/replayed messages abusing broad service rights |
| Cron/scheduled job | `expireShareLinks`, `syncRoles` | Jobs running under global admin rights |
| Admin/maintenance | Bulk role assignment, CSV import | Internal paths missing grantable scope |
| File/data access | Download, presigned URL, stream | Read API protected while artifact is public |
| Search/list/report | Query, autocomplete, count, export | Data leaked via metadata/collections |
| Webhook | Billing event, workflow callback | Accepting forged user/tenant from payload |

For each function, record **technical/business owner**, entrypoint list, action, resource type, tenant scope, sensitivity level, effects, policy version, and required tests. Never use "not visible in the menu" as an excuse to omit a function from the inventory.

### Minimal inventory

```text
functionId: document.approve
entrypoints:
  - POST /api/tenants/:tenantId/documents/:documentId/approve
  - Mutation.approveDocument
useCase: ApproveDocument
action: document:approve
resourceType: document
scope: tenant + specific object
additionalConstraints:
  - document.state == IN_REVIEW
  - reviewer != document.createdBy
  - required approval obligations
securityOwner: document-team
```

This is an **illustrative** manifest structure, not a mandatory standard. Every listed entrypoint must enforce policies in code, not just appear in declarations.

## 5. Function → Action → Resource → Policy matrix

A concrete mapping matrix aids permission reviews:

| Function/handler | Entrypoint | Action | Resource | Constraints |
| --- | --- | --- | --- | --- |
| `listDocuments` | `GET /documents` | `document:list` | Tenant collection | Must filter permitted objects; safe counts/facets |
| `readDocument` | `GET /documents/:id` | `document:read` | Specific Document | Tenant + ACL/owner + classification |
| `updateDocument` | `PATCH /documents/:id` | `document:update` | Specific Document | Owner/editor grant + `DRAFT` state |
| `submitDocument` | `POST /documents/:id/submit` | `document:submit` | Specific Document | Valid state transition |
| `approveDocument` | `POST /documents/:id/approve` | `document:approve` | Specific Document | Reviewer + SoD; no self-approval |
| `publishDocument` | `POST /documents/:id/publish` | `document:publish` | Specific Document | `APPROVED` state, publisher grant |
| `exportDocuments` | `POST /documents/export` | `document:export` | Collection/project | Row/field scoping, worker recheck |
| `shareDocument` | `POST /documents/:id/share` | `document:share` | Document + recipient | Grantable scope, ACL, tenant |
| `inviteMember` | `POST /members/invite` | `member:invite` | Tenant + invitee | Actor holds membership-admin rights |
| `assignRole` | `POST /roles/assign` | `role:assign` | Tenant principal + role | Grantable roles, SoD, approval |
| `publishPolicy` | `POST /policies/publish` | `policy:publish` | Policy set/version | PAP permission, independent review/rollout |

Endpoint and action names are examples only. Crucially: **never guess actions arbitrarily from method names, HTTP methods, or role names**; use business semantics agreed upon by engineering and policy owners.

### Cases requiring explicit specification

- A function with multiple actions **depending on input** must map each business branch, never picking the weakest action.
- A function creating multiple side effects must verify all required permissions or split transactions/workflows.
- One function calling another does not mean the caller's permission automatically covers all internal operations.
- If a broad action like `manage` exists, clarify exactly what it covers to avoid accidentally granting delete/export.

## 6. Mapping flow from request to enforcement

```mermaid
flowchart TD
  A["REST / GraphQL / RPC / job / WebSocket"] --> B["Entry adapter + authentication"]
  B --> C["Select function ID and action from manifest"]
  C --> D{"Mapping exists and is valid?"}
  D -- "No" --> X["Deny / block misconfiguration"]
  D -- "Yes" --> E["Resolve principal in requested tenant"]
  E --> F["Load trusted resource/target"]
  F --> G["PEP queries PDP: subject, action, resource, context"]
  G --> H{"Valid Permit + obligations satisfied?"}
  H -- "No / error" --> X
  H -- "Yes" --> I["Verify state/version/tenant at execution point"]
  I --> J["Execute use case / side effects"]
  J --> K["Audit + scoped response"]
```

**Mapping identifies the action to check**; it does not grant Permit by itself. The PEP must supply the authenticated identity, tenant-scoped principal, defined action, in-scope resource, and current context. The PDP may use RBAC/ABAC/ACLs or another engine; the PEP is responsible for **not proceeding** without a verified Permit.

Resource loading order varies by system. For instance, a URL containing only a document ID requires a safe query to resolve its tenant; reading metadata before authorization must minimize leaks and never return unauthorized data.

## 7. Business functions are not HTTP methods

`POST` does not mean `create`; `GET` does not mean public:

| Request | Semantically accurate mapping |
| --- | --- |
| `GET /documents/:id` | `document:read` |
| `GET /documents/:id/download` | `document:download` or a read policy explicitly defining download |
| `POST /documents/:id/approve` | `document:approve` |
| `POST /documents/:id/publish` | `document:publish` |
| `POST /documents/export` | `document:export` |
| `POST /members/:id/disable` | `member:disable` |
| `POST /roles/:id/assign` | `role:assign` |
| `DELETE /documents/:id` | `document:delete` |

If middleware maps `all GET => read, all POST => write`, then `publish`, `approve`, `share`, and `export` receive the wrong privilege checks. Routes can even be refactored while **action semantics stay identical**.

### One action, multiple endpoints

The same ability to read a document can appear in:

```text
REST: GET /documents/:id
GraphQL: document(id: ...)
gRPC: DocumentService.GetDocument
Internal facade: getDocumentDetails()
```

If all return the exact same content under the exact same policy, they may map to `document:read`. However, GraphQL may need extra field-level actions for sensitive fields, and raw-file downloads may need a dedicated `document:download`.

## 8. One endpoint with multiple actions by branch

Consider a generic command API:

```http
POST /api/documents/doc-42/commands
Content-Type: application/json

{"command": "publish"}
```

It is unsafe if middleware checks `document:update` for the whole endpoint while the handler calls `publish()` or `delete()` based on a client-supplied string.

### Mapping commands with an allowlist

```ts
const COMMAND_ACTIONS = {
  submit: "document:submit",
  approve: "document:approve",
  publish: "document:publish",
  archive: "document:archive"
} as const;

type DocumentCommand = keyof typeof COMMAND_ACTIONS;

function parseCommand(value: unknown): DocumentCommand {
  if (typeof value !== "string" ||
      !Object.prototype.hasOwnProperty.call(COMMAND_ACTIONS, value)) {
    throw new BadRequestError("Unsupported document command");
  }
  return value as DocumentCommand;
}

function actionForCommand(command: DocumentCommand) {
  return COMMAND_ACTIONS[command];
}
```

The client selects **the command it wants to invoke**, while the server determines the corresponding action via a reviewed map. Clients must never send `requiredPermission="document:read"` to make a `publish` command get checked as a read.

### Adding new commands requires adding policy

If a developer adds `restore` to a switch without adding `document:restore` and checks, CI should catch it. At runtime, **unknown functions/commands must be rejected**, never falling back to `document:read` or `authenticated_user`. Never write:

```ts
// WRONG: new function gets assigned the weakest action automatically.
const action = COMMAND_ACTIONS[command] ?? "document:read";
```

## 9. One function causing multiple side effects

A `approveAndPublish()` function might:

1. Approve a document.
2. Transition state to `PUBLISHED`.
3. Notify the whole tenant.
4. Generate a public link or export artifact.

Holding only `document:approve` **does not automatically grant `document:publish`, `document:share`, or `document:export`**. Pick one intentional design:

- **Split functions:** `approve` then `publish`, each with its own PEP/policy and state machine.
- **Composite business action:** `document:approve_and_publish` with a policy explicitly covering all side effects, scopes, obligations, and reviewers.
- **Check each required action:** run inside a transaction/workflow ensuring every mandatory condition passes before producing irreversible side effects.

Never check only the first action and perform a second sensitive side effect simply because "we're already in the same function."

### Warning on transactions

If a function triggers side effects across the DB and external systems, a single DB transaction cannot guarantee atomicity across queues, email, and object storage. Use transactional outboxes, idempotent workflows, and verification/compensation steps where appropriate. **Never issue signed URLs or files before corresponding permissions are verified.**

## 10. Mapping manifests and deny by default

One governance pattern is defining a shared manifest used for route registration, auditing, and testing. Every entry point belongs to exactly one of two groups:

1. **Protected:** explicit action, resource resolver, and policy scope.
2. **Explicit public:** intentionally approved as public, with its own bounds (rate limits, exposure) and never confused with "unconfigured."

There is no third group of "unknown, so wave through."

### Illustrative TypeScript manifest

```ts
type ProtectedRoute = {
  kind: "protected";
  routeId: string;
  method: "GET" | "POST" | "PATCH" | "DELETE";
  path: string;
  action: string;
  resourceType: string;
  resourceResolver: string;
  ownerTeam: string;
};

type PublicRoute = {
  kind: "public";
  routeId: string;
  method: "GET" | "POST";
  path: string;
  publicReason: string;
  ownerTeam: string;
};

type RouteDefinition = ProtectedRoute | PublicRoute;

const routes = [
  {
    kind: "protected",
    routeId: "documents.get",
    method: "GET",
    path: "/tenants/:tenantId/documents/:documentId",
    action: "document:read",
    resourceType: "document",
    resourceResolver: "loadDocumentForTenant",
    ownerTeam: "documents"
  },
  {
    kind: "protected",
    routeId: "documents.publish",
    method: "POST",
    path: "/tenants/:tenantId/documents/:documentId/publish",
    action: "document:publish",
    resourceType: "document",
    resourceResolver: "loadDocumentForTenant",
    ownerTeam: "documents"
  },
  {
    kind: "public",
    routeId: "health.liveness",
    method: "GET",
    path: "/health/live",
    publicReason: "No private metadata; operational probe",
    ownerTeam: "platform"
  }
] satisfies readonly RouteDefinition[];
```

**No real framework router is wired here**: the application must register these exact routes, validate route parameters, and prevent handlers from being registered outside the manifest. A manifest is just data; without enforcement bindings and coverage tests, it can drift from runtime.

### Startup validation sample

```ts
function assertRouteCoverage(
  registered: readonly { method: string; path: string }[],
  declared: readonly RouteDefinition[]
) {
  const keys = (method: string, path: string) => method + " " + path;
  const declarations = new Set<string>();
  for (const def of declared) {
    const key = keys(def.method, def.path);
    if (declarations.has(key)) throw new Error("Duplicate route: " + key);
    declarations.add(key);
    if (def.kind === "protected" &&
        (!def.action || !def.resourceResolver)) {
      throw new Error("Incomplete protected route: " + key);
    }
  }
  for (const route of registered) {
    if (!declarations.has(keys(route.method, route.path))) {
      throw new Error("Unmapped route: " + route.method + " " + route.path);
    }
  }
}
```

This checks only **basic coverage**. Production needs normalized path templates, `HEAD`/`OPTIONS`, version and prefix routers, wildcards, route precedence, plugin routes, dynamic feature flags, non-HTTP handlers, and verification of approved public routes.

## 11. Mapping at the controller or service layer?

Placing a PEP in the **controller** makes each entrypoint's action clear. Yet a use case can be invoked by another controller, queue consumer, or test harness. If only controllers check permissions, alternate callers calling the business service directly become bypasses.

### Two complementary defense layers

- **Entry PEP:** route/method/resolver maps to the right action, authenticates actor, tenant, and resource type, and returns safe errors.
- **Use-case/domain PEP:** prior to sensitive operations, ensures callers pass an `AuthorizedContext` or invokes the authorization service with exact action/object—especially when multiple callers share a use case.

Two layers do not mean endlessly duplicating every field check: divide responsibilities clearly without conflicting policies. For instance, the entrypoint blocks callers barred from `role:assign`, while the domain service checks **which target roles the actor may grant** and blocks self-grants.

### Internal API trust boundaries

An internal service must not assume "request came from backend" means authorized. Service-to-service calls must verify workload identity, audience, tenant scope, and—when acting on behalf of a user—delegation/initiator. Never trust `X-User-Id` or `X-Role` from untrusted callers.

## 12. TypeScript: PEP wrapper mapping functions to actions

Framework-agnostic pseudocode demonstrating **mapping → principal → resource → decision → handler** separation:

```ts
type FunctionSpec = {
  id: string;
  action: string;
  resourceType: "document" | "role_assignment";
};

type AuthzInput = {
  subject: {
    actorId: string;
    tenantPrincipalId: string;
    tenantId: string;
  };
  action: string;
  resource: {
    type: string;
    id: string;
    tenantId: string;
    state?: string;
    ownerPrincipalId?: string;
    version?: number;
  };
  context: {
    functionId: string;
    requestId: string;
  };
};

async function enforceFunction(
  req: Request,
  spec: FunctionSpec,
  loadResource: (
    tenantId: string,
    req: Request
  ) => Promise<{
    id: string;
    tenantId: string;
    state?: string;
    ownerPrincipalId?: string;
    version?: number;
  } | null>
) {
  if (!actionCatalog.isKnown(spec.action)) {
    throw new ConfigurationError("Unknown action: " + spec.action);
  }

  const actor = await authentication.requireVerifiedActor(req);
  const tenantId = parseTenantId(req.params.tenantId);
  const principal = await tenantPrincipals.findActive({
    actorId: actor.id,
    tenantId
  });
  if (!principal) throw new ForbiddenError();

  const resource = await loadResource(tenantId, req);
  if (!resource) throw new NotFoundError();
  if (resource.tenantId !== tenantId) {
    throw new ForbiddenError(); // Do not leak cross-tenant resource data.
  }

  const input: AuthzInput = {
    subject: {
      actorId: actor.id,
      tenantPrincipalId: principal.id,
      tenantId
    },
    action: spec.action,
    resource: {
      type: spec.resourceType,
      id: resource.id,
      tenantId: resource.tenantId,
      state: resource.state,
      ownerPrincipalId: resource.ownerPrincipalId,
      version: resource.version
    },
    context: {
      functionId: spec.id,
      requestId: req.id
    }
  };

  let raw: unknown;
  try {
    raw = await pdp.evaluate(input);
  } catch (error) {
    await audit.authorizationDependencyFailed({
      requestId: req.id, functionId: spec.id, tenantId
    });
    throw new ServiceUnavailableError("AUTHORIZATION_UNAVAILABLE");
  }

  const decision = parseValidatedDecision(raw);
  if (decision.kind !== "PERMIT") throw new ForbiddenError();
  const obligations = validateSupportedObligations(decision.obligations);

  return {
    actor,
    principal,
    tenantId,
    resource,
    requiredAction: spec.action,
    obligations
  };
}
```

Interfaces and repositories in this example are **illustrative contracts**, not built-in APIs. `parseValidatedDecision` must understand your exact PDP schema. For instance, under AuthZEN Authorization API 1.0, the core decision is typically a Boolean `decision` in the response; never let clients pass an arbitrary `kind` enum.

### Using the wrapper in a handler

```ts
async function publishDocument(req: Request, res: Response) {
  const ctx = await enforceFunction(
    req,
    {
      id: "documents.publish",
      action: "document:publish",
      resourceType: "document"
    },
    async (tenantId, request) => {
      return documents.findOne({
        tenantId,
        documentId: parseDocumentId(request.params.documentId)
      });
    }
  );

  // Mandatory obligations must be handled per contract,
  // e.g., MFA/audit/approval cannot be skipped.
  await obligations.prepare(ctx.obligations);

  const updated = await documents.publishIfCurrent({
    tenantId: ctx.tenantId,
    documentId: ctx.resource.id,
    expectedVersion: ctx.resource.version,
    expectedState: "APPROVED",
    // Check current owner/ACL/membership if policy depends on them.
    principalId: ctx.principal.id
  });
  if (!updated) throw new ConflictError();

  // If audit is a mandatory obligation, use transaction/outbox
  // instead of committing and doing best-effort logging.
  await obligations.complete(ctx.obligations, updated);
  return res.status(200).json({ id: updated.id, state: updated.state });
}
```

Core point: mapping ensures the handler uses `document:publish` rather than confusing it with `document:update`; still, **state, owner, tenant, ACL, and version at commit time** must remain guarded. With multiple permission sources, `publishIfCurrent` needs transactions/conditional checks or appropriate re-evaluation to avoid TOCTOU. `expectedVersion` alone does not constitute a complete security proof.

## 13. Resource mapping

Mapping the right action on the **wrong resource** is still insecure.

Example request:

```http
POST /tenants/tenant-A/documents/doc-B-9/publish
```

If the PEP queries the PDP with `{tenantId:"tenant-A", id:"doc-B-9"}` taken purely from the URL, the PDP evaluates a fabricated object not matching the database. The server must **load the object from an authoritative source** by tenant + ID (or canonical ID followed by ownership/tenant check) before constructing the resource context.

### Resource source table

| Function | Where must resource resolve from? | Why? |
| --- | --- | --- |
| `document:read` | Document database within tenant | Confirm real object, owner, classification |
| `document:publish` | Document record and workflow state | Verify `APPROVED` and object permissions |
| `role:assign` | Target tenant principal and target role | Prevent cross-tenant roles / self-escalation |
| `invoice:approve` | Invoice and creator/approval state | Protect SoD |
| `document:export` | Project/collection scope and filtered rows | Avoid exporting unauthorized objects/fields |
| `share_link:create` | Document, share recipient, and policy | Avoid creating links for out-of-scope objects |

Never let clients supply `resource.ownerId`, `resource.state`, or `targetRoleIsGrantable` to bypass policy. For functions whose target does not yet exist like `create`, policies typically evaluate the **parent container/tenant/project**, the create action, validated proposed attributes, and quotas; a nonexistent object ID cannot prove permission.

## 14. Function mapping and RBAC/ABAC

Mapping specifies the action, while policy decides:

```text
Function: publishDocument()
Action: document:publish

Subject:
  tenantPrincipal = tp-A-17
  roles = [publisher]

Resource:
  doc-A-42, tenant A, project A1
  owner = tp-A-24, state = APPROVED

Context:
  membership active
  required approval evidence present

PERMIT when:
  role/grant permits document:publish in A;
  object is within granted scope;
  state and approval match;
  no applicable deny or unfulfilled obligation exists.
```

**RBAC:** `publisher` role contains `document:publish`. **ABAC:** `APPROVED` state, classification/visibility, clearance, risk score, or business context. **Object-level:** project membership, ACL, owner/relationship. **Tenant-level:** user and resource share the same tenant, barring controlled cross-tenant workflows.

### Do not hardcode the entire policy into the mapping

A `approveDocument → document:approve` mapping should stay stable even when the organization changes which roles may approve. If mapping turns into `if(role=="manager")` inside every controller, business owners struggle to manage permissions and endpoints drift. Place role/attribute logic in versioned, owned policies, keeping **business action semantics** in the mapping.

## 15. Function mapping for lists, search, and exports

A `listDocuments()` function may check `document:list` at the route, yet returned items still require **object collection filtering**:

```text
GET /documents
   -> action document:list
   -> principal permitted to list in tenant
   -> query fetches only discoverable/readable objects per policy
   -> ORDER BY / LIMIT on authorized set
   -> serialize only permitted fields
```

Mistakes:

- Checking `document:list` once and running `SELECT * FROM documents WHERE tenant_id=?`.
- Returning tenant-wide `COUNT(*)` even though items were ACL-filtered.
- Filtering permissions after `LIMIT`, causing incomplete pages and statistical leaks.
- Letting `document:read` implicitly export the entire tenant to CSV.

### Actions for exports

`document:export` can differ from `document:list` and `document:download`. Function mapping must protect:

1. API to **create the export job**.
2. Worker **executing the export** with service principal and initiator scope.
3. Query **selecting permitted objects/fields** within the tenant.
4. Endpoint or signed URL **downloading the artifact** with authentication/authorization and TTL.

A queued job **is not an unlimited license**; if permissions are revoked before execution, the worker must recheck per revocation policy.

## 16. Function mapping for GraphQL

GraphQL does not necessarily expose one HTTP route per function. Most requests hit `POST /graphql`, so mapping everything to `graphql:access` is far too broad.

Example:

```graphql
mutation {
  approveInvoice(id: "inv-A-42") {
    id
    status
  }
}
```

Proper mapping lives at resolvers/use cases:

```text
Mutation.approveInvoice -> invoice:approve
Query.document(id)       -> document:read
Query.documents          -> document:list + object filtering
Document.owner.email     -> owner:read_contact (when sensitive field)
Mutation.assignRole      -> role:assign
```

### Nested resolvers

```graphql
query {
  projects {
    documents {
      id
      title
      owner { email }
    }
  }
}
```

Being permitted `project:list` does not imply `document:list` or permission to view `owner.email`. Sensitive collections/fields need PEPs at their exact resolvers or data-access layers, not only at the root. Scope DataLoaders/caches by request/tenant/principal; never use a global cache keyed only by document ID if IDs can collide or permissions differ.

### GraphQL aliases and batching

A single request can submit multiple fields/mutations with aliases. Never check only `"operation type=mutation"` and allow everything inside. Every invoked field/use case must be mapped and enforced, even when clients rename aliases or combine multiple valid operations in one request.

## 17. Function mapping for gRPC, WebSocket, and messages

### gRPC

```text
DocumentService/GetDocument       -> document:read
DocumentService/PublishDocument   -> document:publish
RoleService/AssignRole            -> role:assign
```

An interceptor can look up service/method and apply action mapping. However, target objects and field permissions still need service-layer checks. Service identities via mTLS or tokens must be authenticated; internal RPCs do not automatically hold `admin`.

### WebSocket

Authentication when opening a socket **is not enough** to authorize every subsequent message:

```json
{
  "event": "document.publish",
  "tenantId": "tenant-A",
  "documentId": "doc-A-42"
}
```

The message dispatcher maps `document.publish` → `document:publish`. Every command must check principal, tenant, object, and currently valid permissions. If a role is revoked while the socket stays open, the system needs re-evaluation or invalidation rather than honoring connection-time privileges forever.

### Message consumers and queues

A worker receiving `DocumentPublishRequested` must not automatically treat the message as an authorized command. Authenticate the origin/producer at the trust boundary, protect queue and message integrity, look up tasks from trusted sources, check idempotency/expiry, and distinguish:

- **Executor actor:** the worker's service principal.
- **Initiator:** the user or service that requested the function.
- **Effective authorization:** permissions, delegation, and scope permitted at execution time.

If a worker uses tenant-wide service credentials to execute a viewer's task, that can become a **confused deputy** flaw. Function mapping must cover **worker actions** and how initiator scopes are verified.

## 18. Administrative actions: where function mapping is most often exploited

Permission-granting functions must be mapped individually:

| Function | Action | Mandatory checks beyond action |
| --- | --- | --- |
| `inviteMember` | `member:invite` | Tenant, recipient, quota/approval |
| `removeMember` | `member:remove` | Target, SoD, preventing removal of last owner |
| `assignRole` | `role:assign` | Target tenant, grantable roles, self-grant |
| `revokeRole` | `role:revoke` | Actor, target, role, scope |
| `editRoleDefinition` | `role:edit_definition` | New permissions affect every member with role |
| `grantObjectAccess` | `permission:grant` | Only objects and permissions shareable by grantor |
| `publishPolicy` | `policy:publish` | PAP permission, version, approval, rollback |
| `impersonateUser` | `identity:impersonate` | Approval, actor/effective subject, TTL, audit |

A tenant admin may hold `member:invite` without holding `role:assign`. Someone holding `role:assign_limited` still cannot assign every role: the **target role** is part of the resource/context in the check, bounded by **grantable roles**.

### Self-escalation

```http
POST /tenants/A/role-assignments
Content-Type: application/json

{"targetPrincipalId":"me","roleCode":"system_admin"}
```

If the route maps to `member:update` or checks only "logged in," the user can assign high privileges to themselves. Correct `role:assign` mapping is necessary **yet insufficient**: policy must block roles outside grantable scope, disallowed self-approval, and cross-tenant edits.

## 19. SQL/policy catalog for mapping traceability

Beyond a code manifest, a system can maintain an action catalog and registry tables to audit changes:

```sql
CREATE TABLE action_catalog (
    action_code TEXT PRIMARY KEY,
    resource_type TEXT NOT NULL,
    description TEXT NOT NULL,
    risk_level TEXT NOT NULL CHECK
      (risk_level IN ('LOW', 'MEDIUM', 'HIGH')),
    status TEXT NOT NULL CHECK
      (status IN ('ACTIVE', 'DEPRECATED'))
);

CREATE TABLE function_registry (
    function_id TEXT PRIMARY KEY,
    entrypoint_type TEXT NOT NULL,
    entrypoint_name TEXT NOT NULL,
    required_action TEXT NOT NULL REFERENCES action_catalog(action_code),
    resource_type TEXT NOT NULL,
    owner_team TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('ACTIVE', 'DISABLED')),
    UNIQUE (entrypoint_type, entrypoint_name)
);

CREATE TABLE function_mapping_audit (
    id UUID PRIMARY KEY,
    function_id TEXT NOT NULL,
    old_action TEXT,
    new_action TEXT NOT NULL,
    change_reason TEXT NOT NULL,
    changed_by TEXT NOT NULL,
    changed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

This is an **educational** model, not a mandate that every app store mappings in a DB. For dynamic command mapping, one entrypoint can have multiple actions by branch; a one-action-per-entrypoint `function_registry` would need a separate `function_action_rules` table or granular function IDs per command. **This schema fits one-function-one-action** and must never be used to collapse all branches into the weakest permission.

A registry aids impact reviews:

- Adding `document:archive`: which endpoints/workers require it?
- Changing `role:assign` to `role:assign_privileged`: which handlers must change?
- Disabling a permission: which functions become unusable?
- Publishing a new action: do corresponding policies, RBAC mappings, and tests exist?

If code is the source of truth, synchronize the DB registry via a controlled pipeline rather than letting it become a conflicting second source.

## 20. Managing mapping lifecycle and ownership

A mapping evolves alongside the feature:

```mermaid
flowchart LR
  A["Propose function"] --> B["Define action/resource/scope"]
  B --> C["Security & business review"]
  C --> D["Update manifest + policy + role mapping"]
  D --> E["Implement handler with PEP"]
  E --> F["Coverage & negative authorization tests"]
  F --> G["Audit + monitor production"]
  G --> H["Review/change/deprecate mapping"]
  H --> C
```

### Checklist when adding a new function

1. List all entry points including batch, GraphQL, workers, and admin.
2. Identify business action and risk tier; avoid reusing overly broad actions.
3. Define resource type, tenant, and how ID/owner/state are resolved.
4. Define baseline RBAC and object/ABAC/context checks.
5. Define responses for insufficient permissions, policy no-match, and PDP/PIP errors.
6. Define obligations, approvals, auditing, and retention if required.
7. Register the mapping in an owned manifest/catalog.
8. Write negative tests and coverage tests before rollout.
9. Verify legacy paths and workers cannot bypass.
10. When changing an action, analyze impact on existing roles, grants, policies, and users.

### Changing a mapping can escalate privileges

Changing `document:export` to `document:read` on an export endpoint is not a harmless rename: every user with read permission could suddenly bulk-export. Enforce PR diff reviews and invariant tests, disallowing downgrades to weaker permissions without business and security approval.

## 21. Contract tests and CI to catch missed routes

A test suite should verify:

- All registered entry points have a **protected** or approved **explicit public** mapping.
- Every action in the manifest exists in the catalog; deprecated actions cannot be used by new functions.
- No route/command has two conflicting mappings.
- Functions with sensitive side effects are never mapped to `read/list`.
- Different routes reaching the same use case enforce the same security contract when semantics match.
- Tests cover **unprivileged** principals, **wrong tenant**, and **permissions on another object**.
- Tests verify **PDP error/timeout**, **missing attributes**, and **policy no-match**.
- CI detects new endpoints lacking tests or authorization metadata.

### Coverage check pseudocode

```ts
for (const handler of runtimeEntryPoints.enumerate()) {
  const mapping = functionManifest.find(handler.identity);
  assert(mapping !== undefined, "Unmapped handler: " + handler.identity);

  if (mapping.kind === "public") {
    assert(publicRouteReview.hasApproval(mapping.routeId));
  } else {
    assert(actionCatalog.hasActive(mapping.action));
    assert(resourceResolvers.has(mapping.resourceResolver));
    assert(authorizationTests.hasNegativeCase(mapping.routeId));
  }
}
```

There is no single `runtimeEntryPoints.enumerate()` API across all frameworks; build adapters per framework router, GraphQL schema, gRPC descriptors, WebSocket dispatch table, and message consumers. Some dynamic handlers cannot be statically enumerated; combine integration/routing tests with runtime default deny.

### Testing action changes across releases

A "mapping diff gate" can flag:

```text
documents.export:
  oldAction: document:export
  newAction: document:read

Result: HIGH-RISK MAPPING CHANGE
Required: owner/security approval + negative test export-as-viewer
```

Changing a single string can massively alter effective permissions; treat mappings as **part of the security policy** requiring review.

## 22. Testing BFLA and BOLA together

Distinctions:

| Flaw | Example | Focused test |
| --- | --- | --- |
| **BFLA** | Viewer calls `role:assign` API directly | Viewer denied, zero assignments created |
| **BOLA/IDOR** | Editor updates another user's private document | Holds action yet blocked on unauthorized resource |
| **Cross-tenant** | Editor A uses update rights on tenant B object | Tenant A role cannot operate in B |
| **Mass assignment** | Editor sends `role=admin` or `ownerId` in update | Server modifies no privileged fields |
| **Confused deputy** | Worker uses service privileges to export for viewer | Worker checks scope/initiator, never exceeds |
| **Policy bypass** | GraphQL mutation calls use case skipping PEP | Enforces same policy as REST |

A passing test for function permission does not prove all objects are safe; and a safe object-read endpoint does not prove administrative/granting functions are protected.

### Negative test examples (pseudocode)

```ts
it("viewer cannot invoke role:assign", async () => {
  const before = await db.roleAssignments.count({ tenantId: "A" });

  const response = await api.as("viewer-A").post(
    "/api/tenants/A/roles/assign",
    { targetPrincipalId: "tp-A-17", roleCode: "admin" }
  );

  expect(response.status).toBe(403);
  const after = await db.roleAssignments.count({ tenantId: "A" });
  expect(after).toBe(before); // Zero side effects.
});

it("editor cannot publish other tenant's document", async () => {
  const previous = await db.documents.version("tenant-B", "doc-B-9");
  const response = await api.as("editor-A").post(
    "/api/tenants/A/documents/doc-B-9/publish"
  );
  expect([403, 404]).toContain(response.status);
  expect(await db.documents.version("tenant-B", "doc-B-9"))
    .toBe(previous);
});
```

`api.as` and `db.documents.version` are mock helpers. Crucially, **assert backend state and zero data leaks**, not just HTTP status codes.

## 23. Function mapping test matrix

Assumptions:

- Tenant A has Lan `editor`, Minh `viewer`, Hoa `approver`, An `tenant_admin_limited`.
- Tenant B has isolated users, roles, and documents.
- `doc-A-1` created by Lan, state `DRAFT`; `doc-A-2` private to Minh; `doc-B-1` in B.
- System includes REST, GraphQL, WebSocket, queue workers, and exports.
- Simulated PDP returns `PERMIT`, `DENY`, no-match, timeout, and malformed responses.

| Case | Scenario | Expected outcome |
| --- | --- | --- |
| 1. Valid REST read | Viewer reads ACL-granted document | `document:read` mapping and policy allow |
| 2. REST publish wrong function | Editor with only update calls publish | DENY, state unchanged |
| 3. Missing route mapping | New `/bulk-publish` route undeclared | CI/startup fails or runtime default deny |
| 4. Nonexistent mapped action | Route maps to `document:super_action` | Fail closed, config alert |
| 5. Duplicate mapping | Two registry entries with different actions on same route | Validation fails |
| 6. Explicit public route | Health liveness approved public | Needs no role, leaks no private data |
| 7. Bogus public route | Password-change endpoint marked public | Caught by review/tests |
| 8. Ambiguous HTTP POST | Both submit and approve use POST | Separate actions checked |
| 9. Client forged action | Body sends `requiredAction=read` on publish | Server uses mapped action, ignores body |
| 10. Unknown command | Body sends `command=delete_all` | Never falls back to weaker action |
| 11. Nested branch | Approve command internally calls publish | Does not publish without permission/contract |
| 12. One action, many entrypoints | REST and GraphQL read same document | Equivalent object-level policy applied |
| 13. GraphQL mutation | Viewer calls `approveInvoice` mutation | DENY even if `POST /graphql` is permitted |
| 14. GraphQL nested field | List projects then read `owner.email` | Private field redacted/denied |
| 15. GraphQL alias | Rename alias / combine multiple mutations | Each use case still checked |
| 16. gRPC method | Viewer calls `RoleService.AssignRole` | DENY per `role:assign` |
| 17. WebSocket command | Socket connected before role revoked | New command re-evaluated/denied |
| 18. Forged queue message | Message lacks trusted origin | Never treated as authorized task |
| 19. Worker confused deputy | Broad export worker, viewer initiator | Creates no files beyond viewer's scope |
| 20. Delayed export job | Role revoked after enqueue | Worker rechecks per policy |
| 21. Signed URL | Viewer guesses admin's export URL | Cannot download artifact |
| 22. Tenant role | Lan editor in A, viewer in B, updates B | DENY, never uses A's role |
| 23. Object-level | Lan edits Minh's private doc | DENY despite `document:update` |
| 24. Owner/state TOCTOU | Document changes state after PDP Permit | Conditional update aborts/rechecks |
| 25. Scoped role assign | An assigns viewer to member A | Permit when grantable and approval valid |
| 26. Self privilege escalation | An assigns `system_admin` to self | DENY |
| 27. Cross-tenant role grant | Admin A assigns role to user B | DENY, leaks no B metadata |
| 28. Service-to-service | Internal RPC sends forged `X-User-Id=admin` | Distrusts header, checks service/delegation |
| 29. PDP DENY | Function role matches yet object policy denies | Zero side effects |
| 30. PDP no-match | New action has no rule | Deny by default |
| 31. PDP timeout | Authorization service unresponsive | Infrastructure error, no Permit |
| 32. Malformed PDP response | Missing/invalid decision field | Does not execute |
| 33. List route | Holds `document:list`, private items exist | Collection query filters objects before pagination |
| 34. Count/facet leak | Lists right items yet returns tenant-wide count | Leaks no unauthorized counts/facets |
| 35. Bulk operation | Batch mixes allowed and forbidden objects | Zero unauthorized side effects |
| 36. Field mass assignment | User updates title with `ownerId` | Does not change owner unlawfully |
| 37. Stale mapping cache | Route changes action while cache keeps old permit | Does not reuse cached authz across versions |
| 38. Policy deploy skew | New function action, old PDP | Denies and alerts, never grants by default |
| 39. Auditing | Function allowed/denied/errored | Logs functionId/action/tenant/resource/actor/outcome |
| 40. Mapping coverage report | Lists routes, jobs, and mutations | Catches unmapped or negative-test-less entry points |

### Invariants suited for property-based tests

```text
Invariant A:
  ProtectedFunction lacks a valid mapping
  => ProtectedSideEffects == 0.

Invariant B:
  Caller lacks permission for mappedAction
  => function never executes, even when authenticated.

Invariant C:
  Function maps right action yet resource/tenant is out of bounds
  => never Permitted.

Invariant D:
  A use case exporting data via REST/GraphQL/worker
  => no path bypasses action policy and object scope.

Invariant E:
  PDP timeout/malformed/no-match
  => zero protected data releases or writes.

Invariant F:
  Mapping changes from stronger to weaker action
  => requires impact review, negative tests, and policy rollout.
```

## 24. Auditing and observing coverage

Authorization logs should record **semantic function IDs and action codes**, not just HTTP methods:

```json
{
  "eventType": "function_authorization_evaluated",
  "requestId": "req-42c",
  "entrypoint": "REST",
  "functionId": "documents.publish",
  "mappedAction": "document:publish",
  "tenantId": "tenant-A",
  "actorId": "account-17",
  "tenantPrincipalId": "tp-A-17",
  "resourceType": "document",
  "resourceId": "doc-A-42",
  "policyVersion": "documents-v12",
  "decision": "DENY",
  "reasonCode": "MISSING_ACTION_PERMISSION",
  "enforcementOutcome": "NOT_EXECUTED"
}
```

This is an **illustrative internal event**. Never log raw tokens, cookies, secrets, document contents, or full ACLs. Reason codes can disclose permission structure; expose them to clients only if your disclosure policy allows.

### Metrics to track

| Metric | Meaning |
| --- | --- |
| Percentage of mapped entrypoints | Detects unguarded new routes, resolvers, or jobs |
| Functions mapped to unknown actions | Rollout/configuration errors |
| `DENY` rate by function/action | Detects probing, broken UX, or policy drift |
| `NotApplicable`/PDP error counts | Detects mapping-policy mismatches |
| Authorization latency per function | Performance impact, N+1 PDP calls |
| Count of high-risk mapping changes | Triggers security review |
| REST/GraphQL/worker behavior drift | Detects bypass paths |
| Protected side effects after `DENY` | Must equal 0; critical alert |

Do not use user IDs or document IDs as high-cardinality metric labels. Use access-restricted traces/logs to investigate individual requests.

## 25. Common implementation mistakes

**1. Mapping by HTTP method name.** Every POST gets action `create`, giving approve/publish/export the wrong permission.

**2. Checking roles on the frontend.** Hiding menus while the API still lets viewers call `role:assign`.

**3. Unmapped new routes still running.** Missing default deny and coverage tests.

**4. One overly broad action.** `document:manage` exposes share/export/delete when a role should only edit.

**5. Single endpoint with branches checking one action.** `operation=publish` uses `document:update` permission.

**6. Trusting client-sent actions.** Client passes `document:read` for a write function.

**7. Right action mapping, forged resource from body.** Client supplies owner/tenant/state to earn a PDP Permit.

**8. Omitting tenant scope.** Tenant A permission used on tenant B object.

**9. Checking only at the controller.** Jobs/GraphQL/RPC invoke the underlying use case directly.

**10. Checking only function-level.** Editor with `document:update` edits another user's private document.

**11. Checking only object-level.** User permitted to read an object can invoke export or role-assign functions.

**12. Forgotten inherited permissions.** Removing a role fails to stop permissions arriving via groups/ACLs, falsely reporting revocation.

**13. Unsynchronized mapping/policy rollout.** New action returns no-match and a developer hotfixes with `allow all`.

**14. PDP/PIP error turning into Permit.** `catch(() => true)` opens protected functions.

**15. Internal paths running as superuser.** Workers run functions for users beyond their rights.

**16. Skipping rechecks on state changes.** A `DRAFT`-time Permit is reused after transitioning to `PUBLISHED`.

**17. Auditing only HTTP statuses.** Cannot tell which action was checked or actual side effects.

**18. Leaving bulk, import, and maintenance unguarded.** Another admin endpoint bypasses all normal role-grant rules.

## 26. Case study exercise: "One endpoint for every command"

A team implements:

```ts
async function documentCommands(req, res) {
  const user = req.authenticatedUser;
  if (!user.roles.includes("editor")) throw new ForbiddenError();

  switch (req.body.command) {
    case "update":
      return updateDoc(req.params.id, req.body.changes);
    case "approve":
      return approveDoc(req.params.id);
    case "publish":
      return publishDoc(req.params.id);
    case "share":
      return shareDoc(req.params.id, req.body.targetUserId);
    default:
      throw new BadRequestError();
  }
}
```

Identify the flaws:

1. **Mapping by role instead of action:** `editor` does not implicitly hold `document:approve`, `document:publish`, or `document:share`.
2. **No tenant principal:** the role might belong to another tenant.
3. **No trusted resource resolution:** an arbitrary ID could point to another owner/tenant's object.
4. **No state checks:** approve/publish have transition rules, SoD, and obligations.
5. **No field/recipient checks:** `changes` may contain owner/classification; `targetUserId` may fall outside sharing bounds.
6. **No per-command PDP/PEP:** new cases in the switch silently become permitted.
7. **No version/transaction:** the document can change between check and update.
8. **No action-specific auditing:** hard to verify who approved/published/shared.
9. **No protection on alternate use-case callers:** GraphQL/workers could call the underlying functions directly.

### A remediation direction

```text
command == update
  => document:update + tenant/object/field/state checks

command == approve
  => document:approve + reviewer + SoD + state checks

command == publish
  => document:publish + publisher + approved state checks

command == share
  => document:share + grantable scope + recipient checks

unknown command
  => reject; no fallback action
```

After mapping the action, enforce uniformly at the service layer, load resources from trusted DB/PIP sources, validate inputs, and verify obligations. Significant side-effecting actions require appropriate audits and transactions.

## 27. Function mapping implementation checklist

- Have **function, entrypoint, action, permission, role, resource**, and policy scope been clearly defined?
- Are REST, GraphQL, gRPC, WebSocket, webhooks, workers, crons, bulk/imports, and admin functions all inventoried?
- Does every protected execution path have a mapping or an approved **explicit public** marker?
- Do new or catalog-mismatched mappings trigger **default deny**, CI, or startup validation?
- Do dynamic commands enforce per-branch action allowlists without trusting body actions?
- Have one-to-many side-effect functions split actions or adopted tight composite contracts?
- Do all handlers pull actor from authentication, and tenant principal and resource from trusted sources?
- Are RBAC function permissions combined with tenant/object ACL/ABAC/state/context on the server?
- Do role/permission-granting APIs check target role, target principal, grantable scope, SoD, and self-escalation?
- Do internal RPCs and workers enforce service principals and initiator/delegation scope instead of defaulting to superuser?
- Do list/search/count/export enforce proper object filtering and field-level projections?
- Do GraphQL nested resolvers/DataLoaders guard each collection and sensitive field?
- Are TOCTOU, token/ACL revocation, mapping versioning, and cache invalidation handled?
- Do PDP/PIP timeouts, malformed decisions, and action no-matches fail closed?
- Do mapping changes have owners, diff reviews, migrations, and regression tests?
- Do audits log functionId, action, actor, tenant, resource, decision, and side effects?
- Does the test matrix cover BFLA, BOLA, cross-tenant, worker/GraphQL bypasses, role escalation, and public-route drift?

## Summary

**Function mapping** turns a "technical feature" into a meaningful authorization requirement: **which function → which action → which resource → which policy/scope**. Mappings must cover **every entry point** (REST, GraphQL, RPC, WebSocket, workers, etc.) and **every side-effecting branch**, never relying on UI buttons, HTTP methods, or role names. Yet mapping alone is insufficient: **the PEP must authenticate the principal, load the tenant-scoped resource, verify RBAC/ABAC/ACLs, and execute only after a valid Permit**, while guarding states, transactions, and obligations against concurrent changes. Combining owned manifests, default deny, coverage and negative tests, auditing, and mapping-change reviews stops BFLA while upholding **object-level authorization, tenant isolation, and least privilege**.

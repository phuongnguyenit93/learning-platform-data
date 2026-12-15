# Check Every Entry Point: Enforcing Authorization Across All System Paths

A document management system may block regular users from calling `DELETE /api/documents/D42` using RBAC middleware. Yet the exact same deletion operation is exposed through a GraphQL mutation, an internal gRPC method, a queue worker, a bulk import endpoint, or a support tool. If **even one of those paths** fails to check authorization on the actual resource, a user or compromised service can still delete D42 by routing around the protected endpoint.

**Checking every entry point** is the principle of designing and testing **server-side authorization across every path that can read protected data, mutate state, cause side effects, or trigger privileged tasks**. Hiding buttons on the frontend, verifying tokens at an API gateway, or attaching middleware to a REST router does not automatically protect queue consumers, GraphQL resolvers, WebSocket messages, scheduled jobs, or internal admin paths.

This lesson belongs to the **Server-side enforcement** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. Learners apply the **subject – action – resource – context** model, distinguish authentication from authorization decisions, practice RBAC/ABAC, object/tenant permissions, server-side enforcement, policy governance, auditing, and testing privilege-escalation vulnerabilities across entry points.

## 1. Learning Objectives

After this lesson, you can:

- Define **entry point**, **trust boundary**, **protected operation**, **PEP/PDP/PIP/PAP**, and **complete mediation**.
- Inventory **synchronous, asynchronous, internal, administrative, and data** entry points capable of reaching sensitive resources.
- Distinguish gateway authentication from **authorization on the right action and resource**, including for service principals.
- Design an action catalog and map routes, operations, RPCs, and events/jobs to canonical permissions, eliminating unguarded aliases or bypass paths.
- Construct verified context containing **actor, tenant principal, action, canonical resource, and request conditions**.
- Structure boundary and domain/repository enforcement so all entry points share identical invariants rather than depending on a single middleware.
- Protect REST, GraphQL, gRPC, WebSocket/SSE, webhooks, queues, cron jobs, CLIs, uploads/downloads, search, exports, and admin tooling.
- Address **BOLA/IDOR**, **BFLA**, cross-tenant access, mass assignment, confused deputy, stale caches, policy gaps, TOCTOU, and background-job bypasses.
- Design negative tests, permission matrices, fault injection, auditing, and monitoring proving **zero side effects after Deny**.

## 2. What Is an Entry Point?

An **entry point** is a boundary where an actor, service, event, or process can trigger code producing security-relevant outcomes. It does not have to be a public HTTP endpoint.

| Entry Point Type | Examples | Effects Requiring Protection |
| --- | --- | --- |
| REST/HTTP | `GET /documents/D42`, `PATCH /documents/D42` | Reading/writing objects |
| GraphQL | `document(id)`, `updateDocument`, nested resolvers | Reading fields, mutating data, introspection if needed |
| gRPC/internal RPC | `DocumentService.Delete` | Invoking functions across services |
| WebSocket | `subscribe:project`, `document:update` | Subscribing to streams, receiving/editing realtime data |
| SSE/event stream | `GET /events` | Continuously receiving scoped data |
| Inbound webhook | `POST /hooks/provider` | Mutating state from external events |
| Queue consumer | `ApprovePaymentRequested` | Worker executing actions after the request ended |
| Cron/scheduler | `nightly-export` | Generating reports, cleaning/deleting data |
| Admin/support UI/API | `/admin/users/:id/roles` | Changing roles, impersonation, editing policies |
| CLI/maintenance script | `batch-reassign-owner` | Privileged data operations outside APIs |
| File/storage endpoint | `download/attachment`, signed URLs | Serving files or blob access permissions |
| Search/reporting | `GET /search`, `COUNT`, `export` | Disclosing lists, counts, facets, rows/fields |
| Database function / direct job | Stored procedures, triggers, ETL | Side effects bypassing the API tier |

**Core point:** A single protected operation may have **many entry points**. Checking one path never guarantees all other paths enforce the same policy.

### Example: Deleting Document D42

```text
DELETE /api/documents/D42
GraphQL mutation deleteDocument(id: "D42")
gRPC DocumentService.Delete(document_id: "D42")
Queue DeleteDocumentJob { documentId: "D42" }
Admin CLI delete-document D42
Retention worker cleanup
```

These paths do not necessarily share the same **actor and permissions**: retention cron may run as an authorized system principal, while user requests rely on roles/ACLs. Yet every path must have an **intentional policy**, evidence, and enforcement—none may be "allowed merely because it runs internally."

## 3. Complete Mediation: Always Check Before Use

The **complete mediation** principle requires every execution of a protected operation to pass through a valid authorization decision of appropriate freshness. Never interpret this as "log in once and skip checks on later requests."

```text
Request / Job / Event
  -> Authenticate actor/executor
  -> Resolve verified tenant principal/delegation
  -> Map exact business action
  -> Resolve canonical resource + attributes
  -> Evaluate policy + contextual conditions
  -> Enforce deny/obligations
  -> Execute guarded operation
  -> Audit outcome
```

Checks can span multiple tiers: gateway, controller, domain service, PDP, and repository. **Multiple layers are defense in depth**, yet you must define where final authority sits and guarantee every path to the protected operation passes through it.

### Authentication Does Not Replace Authorization

A validly signed JWT proves a credential was issued by a trusted issuer and meets verification contracts; it **does not prove** the holder has `document:delete` on D42. Likewise, a service holding a valid mTLS certificate still needs permission to call `role:assign` for the right tenant/scope.

### Authorization Is Not Only for UI Display

Hiding a "Delete" button improves UX but does not stop manually crafted requests. The frontend may estimate permissions to render UI; **the server must decide and enforce**.

## 4. Threat Model: Which Doors Do Attackers Slip Around?

An attacker can:

1. Change HTTP method, route, query parameter, or object ID.
2. Call a GraphQL mutation hidden in the UI yet still enabled in the schema.
3. Craft WebSocket frames manually instead of clicking buttons.
4. Inject payloads into webhooks/events when source authentication is weak.
5. Enqueue messages via a lower-privileged API so a broad-privilege worker executes them.
6. Exploit exposed gRPC/internal endpoints or reach them via SSRF/confused deputy.
7. Abuse batch operations to touch objects outside the tenant or ACL.
8. Download files using signed URLs issued before permissions were revoked.
9. Call admin/debug endpoints accidentally deployed to production.
10. Exploit stale caches, tokens, or authorization snapshots.

**An attacker does not even need internal network access** for confused deputy bugs to exist: an insufficiently validated public API that queues jobs for an over-privileged worker is enough.

### Illustrative Attack Graph

```mermaid
flowchart TD
    U["User lacking delete permission"] --> REST["REST DELETE /D42"]
    U --> GQL["GraphQL deleteDocument"]
    U --> WS["WebSocket deleteDocument"]
    U --> API["POST /jobs"]
    REST --> PEP["Authz PEP"]
    GQL --> DOMAIN["Shared delete use case"]
    WS --> DOMAIN
    API --> QUEUE["Queue"]
    QUEUE --> W["Worker with service identity"]
    W --> DOMAIN
    PEP --> DOMAIN
    DOMAIN --> DB["Documents DB"]
```

If `DOMAIN` lacks a trusted authorization boundary and leaves each caller to decide whether to check permissions, GraphQL/WS/Worker can bypass REST's `PEP`. Good design puts security invariants at **entry-point adapters and protected use cases** or a unified mechanism provably free of bypasses.

## 5. Mapping Every Entry Point

Before adding middleware, build an **inventory** of entry points and operations. Minimum columns needed:

| Inventory Column | Meaning |
| --- | --- |
| Entry point ID | Route/RPC/resolver/event handler/CLI/job name |
| Exposed to | Public user, tenant admin, partner, internal service, scheduler |
| Authentication mode | User session, service token, webhook signature, workload identity |
| Principal context | Actor, tenant principal, delegated initiator, executor |
| Business action | `document:read`, `document:delete`, `role:assign`, ... |
| Canonical resource | Type, ID, tenant, owner, project, state, classification |
| PEP owner | Component responsible for denying/checking obligations |
| Policy source | PDP/policy version, object ACL, ABAC/tenant conditions |
| Side effects | DB, queue, storage, email, third-party API, audit |
| Freshness/SLA | Token, revocation, policy/ACL consistency |
| Tests/evidence | Permission tests, negative cases, logs, traces |

Do not list only frontend-used routes. Inspect **API schemas, handler registrations, internal RPC methods, async consumers, infrastructure triggers, admin endpoints, and runbook scripts** during engineering inventories you are authorized to perform.

### When Must the Inventory Be Updated?

- Adding/modifying routes, GraphQL fields, resolvers, or gRPC methods.
- Adding event types, queues, cron jobs/workers, or webhooks.
- Changing action mappings, role-permission matrices, or resource schemas.
- Splitting monoliths into services, migrating DBs/storage, deploying search indexes.
- Adding support/admin tooling, break-glass, or impersonation.
- Changing upload/export/download permissions or signed URL behavior.

**Without an inventory, claiming "every entry point is protected" is guesswork.**

## 6. A Consistent Action Catalog

An endpoint named `/export` does not merely require `document:read`. Define business actions explicitly:

| Entry Point | Canonical Action | Target Resource |
| --- | --- | --- |
| `GET /documents/:id` | `document:read` | Specific document |
| `PATCH /documents/:id` | `document:update` | Specific document |
| `DELETE /documents/:id` | `document:delete` | Specific document |
| GraphQL `document(id)` | `document:read` | Specific document |
| GraphQL `deleteDocument` | `document:delete` | Specific document |
| gRPC `Document.Delete` | `document:delete` | Specific document |
| WS `document.update` | `document:update` | Specific document |
| `GET /documents` | `document:list` + object visibility | Container/collection + items |
| `POST /exports` | `document:export` | Document/field set and destination |
| `POST /roles/assign` | `role:assign` | Role assignment, target principal |
| `POST /delegations/revoke` | `delegation:revoke` | Specific grant |
| `POST /impersonations` | `impersonation:begin` | Target + tenant + scope |

All entry points executing **the same business operation** should share a consistent action contract. Policies may still vary by **human vs. service actor**, operation mode, scope, and side effects. Never use route names as permission sources if routes can change or be aliased.

### Avoid Overly Broad Actions

A `document:manage` permission covering read, export, share, delete, and approve easily leads to over-privileging. When actions carry distinct constraints, split `document:read`, `document:export`, `document:share`, and `document:delete` and enforce each per entry point.

### BFLA vs. BOLA

**Broken Function Level Authorization (BFLA)**: an actor is not permitted to invoke `document:delete`, yet the handler runs anyway. **Broken Object Level Authorization (BOLA/IDOR)**: an actor may call `document:read` generally, yet accesses document D99 on which they lack permission. One entry point can suffer from **both** if it checks only login.

## 7. Actor, Tenant Principal, Executor, and Initiator

In a synchronous request:

```text
actor = account-17
tenantPrincipal = tp-A-17
effectiveTenant = tenant-A
action = document:delete
resource = doc-A-42
```

In a worker:

```text
executor = document-worker-service
initiator = account-17
initiatorTenantPrincipal = tp-A-17
effectiveTenant = tenant-A
requestedAction = document:export
jobId = job-812
```

A worker must never say "I hold DB admin credentials, therefore the user is allowed." **Executor identity** proves the service may run that class of job; **initiator identity/authorization** proves the user's request has authority. A scheduled system task may lack a human initiator, yet needs a dedicated **system principal/action** with explicit grants and auditing.

### Never Trust Self-Declared Context

```http
X-User-Id: admin
X-Tenant-ID: tenant-B
X-Role: super_admin
X-On-Behalf-Of: owner
```

These headers are **untrusted input** if clients or unauthenticated callers can send them. Gateways must strip spoofed headers under trusted-proxy models; downstream services must authenticate callers and verify the scope of propagated context. **An internal network is not proof of authorization.**

## 8. Resolve Resources by Canonical ID, Never Trust Owner/Tenant from Body

A user sends:

```http
PATCH /api/tenants/tenant-A/documents/doc-A-42
Authorization: Bearer <valid-token>
Content-Type: application/json

{
  "title": "New content",
  "tenantId": "tenant-A",
  "ownerPrincipalId": "tp-A-attacker",
  "classification": "PUBLIC"
}
```

The server must **load the current document from a trusted DB/PIP** using `tenant + document ID`, then check action, owner/ACL/ABAC/state. Never trust `ownerPrincipalId` or `classification` in the body as permission proof or allow mutating them when the action forbids it.

### Resource Lookup Without Leaking Metadata

If the object belongs to another tenant or the user may not see it, return `404` instead of `403` to limit enumeration per contract. Yet **never emit title, owner, count, classification, or existence hints** in public responses/logs before checking. Internal audits may record reason codes under access controls.

### Colliding IDs Across Tenants

If local ID `42` exists in both tenant A and tenant B, `SELECT WHERE id=42` can load the wrong object. Use composite keys or tenant-bound canonical locators, and check the resource's tenant from the source of truth rather than trusting only the requested tenant.

## 9. Check Both the Action and Object-Level Permissions

An illustrative final decision:

```text
CanDelete(principal, document, request) =
  Authenticated(principal)
  AND ActiveTenantPrincipal(principal, document.tenantId)
  AND HasActionPermission(principal, "document:delete")
  AND ObjectPolicyAllows(principal, document, "delete")
  AND ClassificationAndStateAllowed(document)
  AND ContextRequirementsSatisfied(request)
  AND AllMandatoryObligationsCanBeEnforced
  AND NoApplicableBlockingPolicy
```

**Right tenant + right action permission is still insufficient.** Document D42 may belong to someone else, be under legal hold, or already be published; policy may forbid deletion. RBAC evaluates role rules, ABAC evaluates attributes, ACL/ReBAC evaluates object relationships, and context verifies tenant, MFA, risk, time, or workflow state.

### Checking Multi-Tenant Callers

Lan holds `editor` in tenant A and `viewer` in B. Requests for tenant B documents **must never** use A's `editor` role. Every entry point must resolve the **matching tenant principal**; never merge roles across the entire account and apply them to every tenant.

## 10. Distinguishing PEP, PDP, PIP, and PAP

| Component | Responsibility |
| --- | --- |
| **PEP – Policy Enforcement Point** | Blocks/allows action execution, handles obligations, releases no data prematurely |
| **PDP – Policy Decision Point** | Evaluates requests and policies to return Permit/Deny/NotApplicable/Indeterminate per contract |
| **PIP – Policy Information Point** | Provides trusted attributes: owner, tenant, membership, classification, state |
| **PAP – Policy Administration Point** | Manages policy versions, reviews, approvals, and deployment |

**Where should PEPs live?** No "single middleware" fits all systems. A practical architecture:

1. **Entry point adapter:** authenticates transport/caller, parses input, and maps the business action.
2. **Application/domain use case:** enforces authorization invariants over subject, action, and canonical resource.
3. **Repository/DB/storage guard:** queries/updates by tenant, version, scope, and commit-time conditions.
4. **External side-effect adapter:** runs queues/exports/downloads/third-party calls only after Permit and valid obligations.

Different tiers must not call multiple PDPs with conflicting policies lacking combining rules. Clearly designate **who owns the final decision**, who enforces it, and how it is audited.

## 11. "Check Every Entry Point" Does Not Mean Blindly Checking the Same Role

A document-reading API and a retention-deletion job can use **two distinct principal/action policies**:

```text
GET /documents/D42:
  user actor + document:read + object ACL + tenant

RetentionWorker.delete(D42):
  workload principal + retention:delete_expired
  + document retention state + tenant + approval/legal hold
```

Do not force cron jobs to "log in pretending to be an admin user" to reuse a route, and do not let workers skip all checks simply because they are internal services. **System privileges must be explicit, least-privilege, and audited.**

### Warning on Service-to-Service Delegation

When service B executes "on behalf of a user" called by service A, B must verify both **service A's identity** and the **authorized initiator/scope**. A token/cookie valid only for service A does not prove the user may perform the action on objects in B.

## 12. REST API: Check by HTTP Method and Resource

Example controller:

```ts
async function deleteDocument(req: Request, res: Response) {
  const actor = await authn.requireVerifiedActor(req);
  const tenantId = parseTenantId(req.params.tenantId);
  const documentId = parseDocumentId(req.params.documentId);
  const principal = await identity.resolveActiveTenantPrincipal({
    actorId: actor.id, tenantId
  });
  if (!principal) throw new ForbiddenError();

  const document = await documents.findOne({ tenantId, documentId });
  if (!document) throw new NotFoundError();

  const decision = await authorization.evaluateVerified({
    actor, principal,
    action: "document:delete",
    resource: document,
    context: verifiedRequestContext(req)
  });
  if (decision.effect !== "PERMIT") throw new ForbiddenError();

  await obligations.enforce(decision.obligations);
  const deleted = await documents.deleteIfStillAuthorized({
    tenantId,
    documentId,
    expectedVersion: document.version,
    principalId: principal.id,
    policyEvidence: decision
  });
  if (!deleted) throw new ConflictError();
  return res.status(204).end();
}
```

**TypeScript pseudocode:** `authorization.evaluateVerified`, `deleteIfStillAuthorized`, and repositories are illustrative interfaces; they must validate PDP responses and implement real transactions/re-checks. Passing `policyEvidence` alone does not automatically guarantee the DB verified permission/tenant/state at commit.

### Never Check Only GET

A developer might guard `GET /documents/:id` yet forget `PATCH`, `POST /documents/:id/share`, `DELETE`, or `POST /documents/:id/restore`. Every method has its own action; a `GET` can also cause side effects (downloads/token issuance), so mappings must reflect **business semantics**, not just method names.

### HTTP Method Overrides and Route Aliases

If the framework supports `X-HTTP-Method-Override`, route aliases, versioned APIs, or compatibility endpoints, security checks must govern the **actual operation executed by the router**. A request may reach the delete handler via an alias looking like an ordinary POST.

## 13. GraphQL: Queries, Mutations, and Nested Resolvers Are All Entry Points

GraphQL typically exposes many operations through **one** HTTP endpoint, `POST /graphql`. Middleware checking only whether `POST /graphql` is allowed has no idea whether the query reads a profile, deletes a document, or assigns admin roles.

```graphql
query ViewDocument {
  document(id: "doc-A-42") {
    id
    title
    owner {
      id
      email
    }
    restrictedNotes
  }
}
```

GraphQL involves **field-level** authorization: a user may view `title` without being permitted to view `restrictedNotes` or `owner.email`. Protecting only top-level `document` does not protect nested resolvers using separate data loaders.

### Mutation Aliases and Batching

```graphql
mutation BatchDelete {
  a: deleteDocument(id: "doc-A-42") { id }
  b: deleteDocument(id: "doc-B-9") { id }
}
```

Checking the action once per HTTP request allows mutation `b` to cross tenant/object boundaries. Every mutation invocation must resolve its resource and check the matching tenant/action. When multiple operations share a request, each operation/field carries its own policy and obligations.

### Multi-Layer GraphQL Defense

1. Authenticate actor/caller on the transport.
2. Bind trusted context into execution context; never trust `userId` from GraphQL variables.
3. Evaluate permissions on top-level operations **and sensitive fields**.
4. DataLoaders/caches must isolate by tenant/principal/permission projection, never using process-wide caches keyed only by object ID.
5. Lists/filters/pagination/counts must be restricted to the authorized set.
6. Mutations must invoke protected use cases, never calling ORM writes directly bypassing PEPs.
7. Subscriptions check both at subscribe time and during event emission if permissions can change.
8. Control introspection/schema exposure and depth/complexity/rate limits per threat model; **hiding schema never replaces authorization**.

### Resolver Pseudocode

```ts
const resolvers = {
  Mutation: {
    deleteDocument: async (
      _parent: unknown,
      args: { id: string },
      ctx: GraphQLContext
    ) => {
      const verified = await ctx.requireTrustedActorTenant();
      return documentUseCases.deleteDocument({
        context: verified,
        documentId: parseDocumentId(args.id)
      });
    }
  },
  Document: {
    restrictedNotes: async (
      parent: Document,
      _args: unknown,
      ctx: GraphQLContext
    ) => {
      const verified = await ctx.requireTrustedActorTenant();
      return documentUseCases.readRestrictedNotes({
        context: verified,
        documentId: parent.id
      });
    }
  }
};
```

**Illustrative, not a complete GraphQL schema/framework.** `readRestrictedNotes` must independently verify field/resource scope and classification; `parent.id` from the parent resolver is not proof the user may view that field. In particular, the server must never pick data loaders based on a client-supplied role string.

## 14. gRPC and Internal RPC: Service Identity Is Not Data Permission

A service calls:

```text
DocumentService.Delete(
  tenant_id = "tenant-A",
  document_id = "doc-A-42",
  requested_by = "account-17"
)
```

`requested_by` is caller-supplied. If the receiver trusts it blindly, another service can pass `requested_by=admin`. The receiver must:

- Authenticate the **calling service** via mTLS or audience-bound tokens.
- Verify the service is permitted to call `DocumentService.Delete` for its purpose.
- If acting **on behalf of a user**, verify delegation/initiator context from a trusted source and scope.
- Resolve canonical tenant/resource and evaluate action/object-level policy.
- Never leave an internal "maintenance" RPC method bypassing all rules.
- Enforce deadlines/fail closed and log decisions with both executor and initiator.

### Interceptors Are Useful but Insufficient

A gRPC interceptor can enforce service authentication and **method-level allowlists**. However, interceptors usually have not loaded the document from the DB to know its owner, legal hold, or tenant; therefore, protected use cases/PDPs still require object-level decisions.

### Protobuf Fields Are Not Authentication

A `PrincipalContext` inside a protobuf message is merely **data**, not a credential. To trust it, verify who created it, audience, integrity, expiry, scope, token exchange, or canonical job lookups. Internal networks and protobuf schemas do not stop callers from populating `role="admin"`.

## 15. WebSockets: Handshakes Only Open Connections, Never Grant All Actions

A WebSocket connection can stay open for hours:

```text
t1: User logs in, socket CONNECT succeeds.
t2: User loses update permission on D42.
t3: Socket sends {"type":"document.update","id":"D42",...}.
```

Checking credentials only at `CONNECT` lets stale roles/grants persist at t3. Enforce authorization on **every protected message/command**, or use a session-revision/recheck mechanism satisfying the revocation contract.

### Subscription Authorization

```json
{
  "type": "subscribe",
  "channel": "tenant-A/project-A1/documents",
  "resourceId": "project-A1"
}
```

To allow subscribing:

1. Authenticate actor/session and tenant principal.
2. Server resolves project A1 and permissions `project:subscribe` or `document:discover` per policy.
3. Filter every emitted event/object and field by **the subscriber's permissions**.
4. When membership/ACL/tenant state changes, re-evaluate, halt delivery, or invalidate subscriptions.
5. Never broadcast tenant-wide and rely on the client to filter.

### Illustrative WebSocket Handler

```ts
async function onDocumentUpdate(
  connection: VerifiedSocketConnection,
  payload: unknown
) {
  const input = validateDocumentUpdateFrame(payload);
  const context = await socketAuthz.resolveCurrentContext(connection);
  await documentUseCases.update({
    context,
    documentId: input.documentId,
    editableFields: input.editableFields
  });
}
```

`VerifiedSocketConnection` must hold verified identity/session, never a client-declared ID. `documentUseCases.update` must enforce action/object/state identically to REST/GraphQL, including version/commit guards.

## 16. SSE and Continuous Data Streams

Server-Sent Events (SSE) typically open one HTTP `GET /events`, after which **the server pushes many events**. If permissions change mid-stream, checking only when opening the stream is insufficient.

```text
GET /tenants/A/projects/A1/events
  -> verify actor and subscription permission
  -> stream event-1
  -> role/membership revoked
  -> event-2 should not leak protected data
```

Design **revalidation/invalidation** by TTL/revision and filter at the emission source. An "event ID" does not automatically authorize replaying historical events. When reconnecting with `Last-Event-ID`, re-check scope on every event; never let an old cursor from tenant A read tenant B.

## 17. Inbound Webhooks: Source Signatures Are Only Step One

Webhooks from payment providers or partner systems can alter invoice/order state:

```http
POST /integrations/provider-A/events
X-Webhook-Signature: <signature>
Content-Type: application/json

{
  "eventType": "payment.completed",
  "tenantId": "tenant-A",
  "paymentId": "P42"
}
```

A valid signature (alongside timestamp/replay checks per provider contract) authenticates the **event source** and payload integrity. Yet it **does not prove** the provider may modify **any** payment or tenant. The backend still must:

- Map the integration identity to the server-configured **tenant/merchant/account**.
- Validate which actions and state transitions each event type may trigger.
- Load the canonical payment/tenant; never trust a payload-declared `tenantId`.
- Verify the event actually belongs to the linked merchant/account; cross-check object IDs and amounts where needed.
- Prevent replay/duplicates using event ID + producer scope.
- Never let a spoofed `eventType` trigger unrelated privileged actions like `role:assign`.
- Audit integration principal, event ID, target object, and enforcement outcome.

### Webhooks Are Not Ordinary User Requests

A valid webhook needs no human user. Use an **integration/service principal** with policies allowing only valid transitions, rather than faking `actor=system_admin` and skipping authorization. Managing integration connections/secrets also needs separate actions and tenant scope.

## 18. Queues and Workers: Entry Points Executed at a Different Time

A public API may return `202 Accepted` right after enqueueing; critical side effects occur **when the worker runs**:

```mermaid
sequenceDiagram
    participant U as User
    participant A as API
    participant Q as Queue
    participant W as Worker
    participant D as Database
    U->>A: POST /documents/D42/export
    A->>A: Authenticate + authorize requested job
    A->>Q: Protected job, initiator/tenant/scope
    Q-->>W: Job event
    W->>W: Verify producer/job + executor identity
    W->>W: Re-evaluate initiator + scope by policy
    W->>D: Tenant-scoped authorized rows
    D-->>W: Rows
    W->>W: Filter fields + write private artifact
```

A worker holding broad database credentials can process multiple tenants; **that is a technical capability**, not proof the initiator may export every document.

### Separating Two Authorization Checks

**At job creation:** verify actor has `document:export` on the scope, validate requested filters/destination, store initiator and policy evidence in the canonical job, and never enqueue before a valid decision.

**At worker execution:** authenticate workload and job source, load initiator/scope from trusted stores, re-check permissions/resources per freshness and revocation SLA, run tenant-scoped queries/field filters, and protect artifacts and download PEPs.

### Never Let Queue Payloads Self-Authorize

```json
{
  "jobType": "export",
  "tenantId": "tenant-B",
  "requestedBy": "admin",
  "resourceIds": ["doc-B-secret"]
}
```

This is **untrusted input** if an API lets clients push raw payloads onto queues or workers accept unverified producers. Use job IDs referencing authorized records, producer identity, integrity and scope binding, plus idempotency.

### Retries and Dead-Letter Queues

A job permitted at t1 may have its ACL revoked at t2 before a worker retry at t3. **Never rely on an unexpiring cached Permit from t1.** Dead-letter replay/ops tools require scoped admin permissions; operators must never edit `tenantId`/`initiator` in payloads to replay under elevated privileges.

## 19. Scheduled Jobs and Cron: No User Still Requires a Principal

Cleanup cron jobs run on schedule without user requests:

```text
Job: expire_old_documents
Principal: retention-service
Action: retention:archive_expired
Tenant scope: eligible tenants via trusted registry
Resource filter: expired + eligible + no legal_hold
```

Scheduled job authorization relies on **workload identity, job definitions, and policies**, rather than borrowing a long-lived admin JWT. If a cron runs across tenants, enforce explicit system-level scope, review, and auditing; never use `tenantId=null` to bypass all queries in application code.

### Cron Ownership and Policies Need Governance

- Who may create or edit job schedules?
- Who may pick tenant/target scopes for jobs?
- Can the job alter state, delete files, or emit data externally?
- Which commands may be rerun, replayed, or triggered on-demand?
- Who may disable, approve, or roll back jobs?
- When policy/retention rules change, which version does the job use?

**Scheduled jobs are privileged entry points** requiring inventory and testing just like HTTP APIs.

## 20. Batches, Imports, and Bulk Updates: Check Every Item

```http
POST /api/tenants/tenant-A/documents/bulk-delete
Content-Type: application/json

{"documentIds":["doc-A-1","doc-A-2","doc-B-9"]}
```

Never evaluate `document:delete` on **one** document and delete all IDs, nor check only the first request item's tenant. Every item must:

1. Resolve its canonical resource in the right tenant.
2. Check action, owner/ACL/ABAC/state.
3. Enforce delete prerequisites (retention/legal hold, approvals).
4. Record per-object decisions and outcomes or run inside a batch transaction per contract.
5. Cause zero side effects on Denied items.

### Atomic or Partial Success?

Systems may choose:

- **All-or-nothing:** if any item is invalid/unauthorized, roll back the whole batch.
- **Per-item result:** process only valid items and report per-item errors without disclosing out-of-scope metadata.

**Publish explicit semantics**—never delete half a list and return `403` as if nothing happened. Under partial success, audits/reports must show which objects committed; under atomic semantics, transactions/locks must truly protect every item.

## 21. Admin, Support, Debug, and Maintenance Tooling

Commonly forgotten routes:

```text
/admin/tenants/:id/users/:id/role-assignments
/support/impersonate/:accountId
/debug/force-refresh-permission-cache
/internal/reindex?tenant=...
/maintenance/batch-reset
CLI: reassign-document-owner --tenant=...
```

Never call them "trusted" simply because URLs contain `/internal` or sit behind a VPN. VPN/SSO provides an authentication layer, yet does not decide **which operator has permissions on which tenant/resource**.

### Privileged Operations Must Be Explicit

- `role:assign` checks grantable roles, target tenant principal, SoD, and approval.
- `impersonation:begin` checks real actor, target, scope, TTL, ticket, and auditing.
- `policy:publish` enforces review/change-control and outcome verification.
- `debug:read_sensitive` must never act as a shortcut around `document:read`.
- `maintenance:delete` requires request scope, dry runs, approval, and risk-appropriate auditing.

For break-glass access, design **dedicated actions, lifetimes, approvals, scopes, and audits**—never accept an `isEmergency=true` flag from clients or use `if (isSuperAdmin) allowAll` to drop all boundaries.

## 22. Uploads, Downloads, and Object Storage Are Entry Points

### Upload

`POST /documents/D42/attachments` is not merely "writing a file." Check whether the actor holds `attachment:create` or `document:edit` on exact D42, tenant, file type, quota, classification, and destination. Never let clients pick arbitrary storage keys targeting another tenant, owner, or file ACL.

### Download

`GET /attachments/A99/download` must:

1. Authenticate actor/session.
2. Resolve attachment by `tenant + attachmentId` from the metadata DB.
3. Check `attachment:download`, object relations, classification, status, and context.
4. Retrieve the **trusted storage key** on the server, never taking raw keys from the client.
5. Stream response or issue a properly scoped/short-TTL signed URL, auditing when required.

Unsafe:

```ts
// WRONG: client picks any tenant's object key directly.
const signedUrl = await storage.signGetUrl(req.query.objectKey);
return res.json({ signedUrl });
```

### Signed URLs and Revocation

An issued signed URL can stay usable until expiry under storage mechanics, even after roles or ACLs change. When strict revocation is needed, use an authorizing download proxy on every request, short TTLs, or supported invalidation/key rotation. **Issuing a URL is a security side effect** and must never occur before authorization checks.

## 23. Collections, Searches, COUNTs, Facets, and Exports

A user holding `document:list` may see only a subset of documents. Queries must filter by:

```text
tenant scope
  ∩ action permission
  ∩ owner/ACL/group/ReBAC allowed objects
  ∩ classification/state/ABAC
  ∩ business filters
  -> authorized set
  -> sort/pagination/count/facets
```

Unsafe:

```ts
// WRONG: paginates tenant-wide first, then filters permissions.
const page = await repo.findMany({ tenantId, limit: 20 });
const visible = page.filter(x => x.ownerPrincipalId === currentPrincipalId);
return {
  items: visible,
  totalCount: await repo.count({ tenantId })
};
```

This leaks `totalCount`, produces misleading empty pages, and violates the authorized set. In search indexes, apply permission/tenant filters **before** returning titles, snippets, highlights, rankings, or facets containing out-of-scope data.

### RAG Is Also a Data-Exposure Path

When AI search/RAG retrieves document chunks to inject into model prompts, loading unauthorized chunks into the prompt and filtering only the output already causes **data exposure at the retrieval boundary**. Enforce tenant/object/field authorization before context enters the model, and manage ACL/index staleness per consistency SLA.

### Bulk Exports Are a Separate Action

`document:read` on one item does not grant project-wide `document:export`. Workers must filter every row/field, destination, retention, and download permission per policy. Never let a reporting endpoint running `select all columns` expose PII merely because the user authenticated.

## 24. CLI Tools, Migrations, ETL, and Direct DB Access

Maintenance scripts may talk directly to the DB, bypassing the entire API. Distinguish:

- **Trusted deployment migrations:** narrow schema/migration privileges, controlled CI/CD pipelines, zero direct user parameters.
- **Operator CLIs:** authenticated operator identity, tenant scope, approvals, audited invocations.
- **ETL/reporting connectors:** service identity, scoped queries, data residency/boundaries.
- **DB admin/console:** privileged out-of-band operations governed separately from normal user data paths.

You cannot route every DB admin action through an HTTP PEP, yet you need **equivalent threat-model controls**: least privilege, policy runbooks, approvals, change management, auditing, and DB/RLS/row/column protections where needed.

### "Intentional Bypasses" Must Still Be Controlled

A migration allowed to disable certain constraints during a maintenance window **does not grant** every maintenance script unrestricted read/delete rights over arbitrary data. Include them in the inventory with principal, scope, timing, testing, rollback, and accountable owner.

## 25. Enforcement Architecture: Adapters, Protected Use Cases, and Repositories

One way to keep endpoints from writing divergent authorization checks is **defining protected use cases with explicit contracts**, where entry-point adapters supply only verified context:

```mermaid
flowchart TD
    REST["REST adapter"] --> USECASE["ProtectedDocumentUseCase"]
    GQL["GraphQL resolver"] --> USECASE
    RPC["gRPC method"] --> USECASE
    WS["WebSocket command"] --> USECASE
    JOB["Worker / queue consumer"] --> USECASE
    CLI["Authorized admin CLI"] --> USECASE
    USECASE --> PDP["PDP + PIP: verified action/resource"]
    USECASE --> TX["Repository: tenant/version guard"]
    USECASE --> AUDIT["Audit + outbox"]
    TX --> DB["Resource DB"]
```

**Critical requirement:** routing every path "through the same class" is not automatically safe. That class must demand a **security context unforgeable from untrusted input**, enforce exact action/object rules, and handle obligations and side effects. Moreover, no caller may call raw repository writes directly bypassing that layer.

### Two Types of Authorization to Distinguish

1. **Transport/caller authorization:** e.g., service A may invoke `Document.Delete` over gRPC, or browser users may call this API category.
2. **Business/resource authorization:** may the principal delete **D42 in tenant A** in its current state?

Calls require both when relevant. Checking only the service-to-service caller cannot decide the human initiator's data permissions.

### Do Not Pass `isAuthorized=true` Booleans

A dangerous interface:

```ts
// WRONG: caller self-declares that permissions were checked.
await documentRepository.delete({
  tenantId,
  documentId,
  isAuthorized: true
});
```

If GraphQL, workers, or test tools can pass `true`, the "security boundary" degrades into an unenforceable convention. Require a **protected entry/use case**, server-generated proof/evidence, and repository/DB constraints; even proof tokens need scope, versioning, and verification at the receiver.

## 26. TypeScript: `TrustedExecutionContext` and Protected Operations

Example data types:

```ts
type VerifiedUserPrincipal = Readonly<{
  kind: "USER";
  actorAccountId: string;
  tenantId: string;
  tenantPrincipalId: string;
  authSessionId: string;
  entitlementVersion: number;
}>;

type VerifiedWorkloadPrincipal = Readonly<{
  kind: "WORKLOAD";
  serviceId: string;
  audience: string;
  tenantId: string;
  grantedSystemActions: readonly string[];
}>;

type TrustedExecutionContext = Readonly<{
  principal: VerifiedUserPrincipal | VerifiedWorkloadPrincipal;
  requestId: string;
  entryPoint: string;
  initiator?: {
    actorAccountId: string;
    tenantPrincipalId: string;
    approvedDelegationId?: string;
  };
  policyContextVersion: string;
}>;

type ProtectedOperation = Readonly<{
  action: "document:read" | "document:update" |
          "document:delete" | "document:export";
  resourceType: "document";
  tenantId: string;
  documentId: string;
}>;
```

**TypeScript types only help developers avoid mistakes**—they are not runtime verification. `TrustedExecutionContext` must be built by trusted adapters after authentication and tenant/delegation verification, never deserialized from client JSON. `entryPoint` and `requestId` support auditing; **they grant zero permissions**.

### Protected Use Case

```ts
class DocumentUseCases {
  constructor(
    private readonly repo: DocumentRepository,
    private readonly policy: AuthorizationService,
    private readonly audit: AuditService
  ) {}

  async deleteDocument(input: {
    context: TrustedExecutionContext;
    documentId: string;
  }): Promise<void> {
    const tenantId = input.context.principal.tenantId;
    const documentId = parseDocumentId(input.documentId);

    const document = await this.repo.findCanonical({
      tenantId, documentId
    });
    if (!document) throw new NotFoundError();

    const raw: unknown = await this.policy.evaluate({
      subject: input.context.principal,
      initiator: input.context.initiator,
      action: "document:delete",
      resource: {
        id: document.id,
        tenantId: document.tenantId,
        ownerPrincipalId: document.ownerPrincipalId,
        classification: document.classification,
        state: document.state,
        legalHold: document.legalHold,
        version: document.version
      },
      context: {
        requestId: input.context.requestId,
        entryPoint: input.context.entryPoint,
        policyContextVersion: input.context.policyContextVersion
      }
    });
    const decision = parseValidatedPolicyDecision(raw);

    if (decision.effect !== "PERMIT") {
      await this.audit.recordDeniedAttempt({
        context: input.context,
        action: "document:delete",
        tenantId,
        documentId,
        reasonCode: decision.reasonCode
      });
      throw new ForbiddenError();
    }

    const obligations = validateRequiredObligations(
      decision.obligations
    );
    await enforcePreconditions(obligations, input.context);

    const committed = await this.repo.deleteWithPolicyFence({
      tenantId,
      documentId,
      expectedVersion: document.version,
      securityContext: input.context,
      expectedPolicyEvidence: decision,
      obligations
    });
    if (!committed) throw new ConflictError();
  }
}
```

This is **architectural pseudocode**: services/repositories are incomplete and **cannot be copied straight into production**. `deleteWithPolicyFence` must revalidate conditions at commit or follow a provable consistency protocol; `expectedPolicyEvidence` does not automatically keep PDP results fresh. If successful auditing is a mandatory obligation, mutation and event recording must be atomic or durably guaranteed; if the PDP errors/times out, never run repository writes.

### Beware of Spoofing `TrustedExecutionContext` in Code

Any developer in the same codebase could cast `as TrustedExecutionContext`; type systems are no defense against insiders or buggy code. Use security reviews, module encapsulation, permissioned service APIs, boundary tests, repository guards/DB RLS, and controls over raw SQL paths. Any process holding DB admin credentials capable of skipping guards must be modeled as a **privileged execution path** in your threat model.

## 27. Adapters for REST, GraphQL, RPC, and Workers

The same use case can be invoked with **different trusted contexts** for the same action:

```ts
// REST adapter
async function deleteRest(req: Request, res: Response) {
  const ctx = await contexts.fromAuthenticatedHttpRequest(req);
  await documentUseCases.deleteDocument({
    context: ctx,
    documentId: req.params.documentId
  });
  res.status(204).end();
}

// GraphQL adapter
async function deleteGraphql(
  _parent: unknown,
  args: { id: string },
  gqlCtx: GraphQLContext
) {
  const ctx = await contexts.fromGraphqlExecution(gqlCtx);
  await documentUseCases.deleteDocument({
    context: ctx,
    documentId: args.id
  });
  return { id: args.id, deleted: true };
}

// gRPC adapter
async function deleteGrpc(
  call: VerifiedGrpcCall,
  request: DeleteDocumentRequest
) {
  const ctx = await contexts.fromVerifiedGrpcCall(call);
  await documentUseCases.deleteDocument({
    context: ctx,
    documentId: request.documentId
  });
  return { completed: true };
}

// Queue worker adapter
async function deleteFromJob(message: VerifiedJobMessage) {
  const ctx = await contexts.fromCanonicalAuthorizedJob(message);
  await documentUseCases.deleteDocument({
    context: ctx,
    documentId: message.documentId
  });
}
```

**Mandatory requirement:** `contexts.from...` functions must genuinely verify the caller and bind initiator/executor, tenant, and resource scope. `VerifiedJobMessage` cannot be merely a type alias for raw queue JSON. A worker may need `retention:delete_expired` **distinct from** user `document:delete`; in that case, adapters/use cases should expose a separate operation with explicit policy rather than impersonating an admin user to reuse an endpoint.

### Forbid "Shortcut" Bypass Paths

Unsafe:

```ts
if (isInternalCaller(req)) {
  await repo.deleteRaw(documentId); // bypasses policy
}
```

If a genuine privileged path is needed, model it as a **named, authorized, audited use case** such as `RetentionDeleteExpired` checking scope/retention/legal hold and service identity. `isInternalCaller` is not a license to skip object-level authorization.

## 28. SQL: Tenant-Bound Queries and Defense in Depth

For private documents, queries must constrain tenant/object from trusted context:

```sql
SELECT d.id, d.owner_principal_id, d.state,
       d.classification_rank, d.version
FROM documents AS d
WHERE d.tenant_id = :verified_tenant_id
  AND d.id = :document_id;
```

This condition **only selects the right object**; it is not yet a Permit. A principal may hold `document:read` yet lack permission to read a private object inside that same tenant; the PDP must check owner/ACL/group grants, state, and classification.

### Composite Foreign Keys

```sql
CREATE TABLE documents (
    tenant_id UUID NOT NULL,
    id UUID NOT NULL,
    project_id UUID NOT NULL,
    owner_principal_id UUID NOT NULL,
    state TEXT NOT NULL,
    version BIGINT NOT NULL DEFAULT 1,
    PRIMARY KEY (tenant_id, id),
    FOREIGN KEY (tenant_id, project_id)
      REFERENCES projects (tenant_id, id),
    FOREIGN KEY (tenant_id, owner_principal_id)
      REFERENCES tenant_principals (tenant_id, principal_id)
);
```

`projects` and `tenant_principals` must define matching unique/composite keys; this snippet is an **illustrative partial schema**, not standalone runnable DDL. Composite FKs stop document A from pointing to owner/project B, yet cannot tell whether a user may update or delete.

## 29. Row-Level Security and the Boundaries of RLS

PostgreSQL RLS adds a secondary layer so a raw query forgetting a tenant filter returns no out-of-scope rows:

```sql
ALTER TABLE documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE documents FORCE ROW LEVEL SECURITY;

CREATE POLICY documents_tenant_guard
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

**Warning:** `app.tenant_id` is an application-provided setting; it does not verify actor/membership by itself. If SQL injection or a caller can arbitrarily modify the tenant GUC, this policy is not a standalone security boundary. Tenant-level RLS **does not yet** distinguish owner/ACL and action permissions within a tenant. Database superusers, `BYPASSRLS` roles, certain execution contexts, and `SECURITY DEFINER` require separate review.

### Connection Pooling

```sql
BEGIN;
SELECT set_config('app.tenant_id', :verified_tenant_id, true);
SELECT id, state FROM documents
WHERE id = :document_id;
COMMIT;
```

The `true` parameter scopes the setting **to the transaction**; ensure all related queries share the exact same connection/transaction so tenant A's session variable never leaks when the connection serves B. If an ORM executes lazy loads or raw queries outside the transaction, tenant context may be lost or fail to protect.

### RLS and Service Privileges

A worker performing maintenance across tenants may need a separate DB role or security function; enforce policies, scope, and auditing, and never give user-facing APIs `BYPASSRLS` credentials out of convenience. Even with RLS enabled, the PEP still needs action/field/object/obligation checks.

## 30. TOCTOU: Checked Right, Committed Wrong

A bug arises when data changes after the check:

```text
t1: Lan is editor of D42 (version 8).
t2: PEP/PDP Permits document:update.
t3: Admin revokes editor / moves D42 to PUBLISHED.
t4: UPDATE documents SET ... WHERE id='D42'.
```

If `t4` drops tenant/version/state or skips re-checking roles/ACLs, side effects can happen after access was lost.

### Guards in the Database

```sql
UPDATE documents
SET title = :validated_title,
    version = version + 1
WHERE tenant_id = :verified_tenant_id
  AND id = :document_id
  AND version = :expected_version
  AND state = 'DRAFT'
RETURNING id, version;
```

This is a **guard over resource version/state/tenant**, which does not by itself protect against changes to roles/ACLs stored in another table/service that leave the document version unchanged. For sensitive actions, use same-store transactions/rechecks, entitlement versions, consistency tokens, locks/fencing, or a matching protocol between PDP and DB.

### Never Retry by Dropping Predicates

When `UPDATE ... RETURNING` returns zero rows, code must re-evaluate or return conflict. Never retry using `UPDATE WHERE id=:id` to "avoid concurrency errors." A transaction checked at t1 must never treat its Permit as perpetually valid.

### External Side Effects and Transactions

Sending emails, enqueueing jobs, or calling payment APIs **before** knowing the DB transaction committed can leave unwanted side effects even when errors return. Use transactional outboxes / idempotent consumers where needed, emitting events only after final authorization holds. For non-rollbackable external actions, verify permissions close to execution and build compensating workflows if business rules require them.

## 31. Obligations and Field-Level Enforcement

A PDP can return `PERMIT` with obligations:

```json
{
  "effect": "PERMIT",
  "obligations": [
    {"type": "MFA_STEP_UP"},
    {"type": "AUDIT_REQUIRED"},
    {"type": "REDACT_FIELDS", "fields": ["personalId"]}
  ]
}
```

This is an **illustrative internal format**, not a universal PDP schema. The PEP must:

1. Validate response schema, source, and version per contract.
2. Halt if any mandatory obligation is unsupported or cannot be executed.
3. Enforce step-up/approval prior to releasing data or committing actions per policy.
4. Redact sensitive fields **on the server**, never sending raw JSON for the frontend to hide.
5. Guarantee auditing at the required level: transaction/outbox for writes, durable sink before data release when policy mandates.
6. Never interpret `PERMIT` as broader than the requested action/resource.

**An entry point may check the action properly yet still leak fields** if GraphQL nested fields, serializers, export projections, or search snippets skip redaction obligations.

## 32. Caches, Tokens, and Permission Changes

A cached `PERMIT` must never be applied unconditionally to another action or object:

```text
Wrong:
  cache["user-17:canRead"] = true

Consider:
  actor/tenantPrincipal/tenant
  + action + resourceId/resourceVersion
  + membership/ACL/role/policy revisions
  + relevant context (session, risk, MFA, time)
```

Every dimension does not need to sit literally in the key if reliable invalidation exists, yet **every factor affecting the decision must be reflected** via keys, versions, or revalidation. Positive caches from tenant A must never serve B; cached `document:read` must never serve `document:export`.

### Auth Tokens Carrying Role Claims

An unexpired JWT may carry roles snapshotted at issuance, while membership/roles were later revoked. When sensitive actions need fast revocation, use session/entitlement versions, introspection, token exchange, or fresher lookups per SLA. Never let a GraphQL resolver read live roles while a worker reads stale JWT roles and reaches conflicting outcomes.

### Multiple Cache Layers

API caches, GraphQL DataLoaders, PDP decision caches, search indexes, CDNs, client state, and signed URLs all have different semantics. **Clearing one cache is insufficient** if another entry point still honors an old Allow. Inventory permission sources and invalidation paths, and test synthetic revoke→access across every critical path.

## 33. Deny by Default and Infrastructure Failures

An entry point must distinguish:

| Scenario | Safe Behavior |
| --- | --- |
| Unauthenticated on private feature | `401` or equivalent authentication error |
| Authenticated yet lacks action | Appropriate `403/404`, zero side effects |
| Has action yet lacks object permission | Deny on exact resource |
| Inactive tenant principal / wrong tenant | Never apply roles from another tenant |
| PDP `NOT_APPLICABLE` | Never treat as `PERMIT` |
| PDP `INDETERMINATE`/timeout | Fail closed; appropriate infrastructure error |
| PIP missing mandatory owner/classification | Never assume favorable defaults |
| Cached Permit past freshness | Re-evaluate or reject, never extend TTL |
| Unsupported obligation | Never release data or write side effects |
| Queue message missing initiator/scope | Reject/quarantine, never run as admin service |
| Resource version/state changed before commit | Abort/recheck per consistency contract |
| Unmapped/unpolicied action | Deny; never fall back to `read` for new actions |

**Never collapse all errors into `403`:** PDP timeouts can return `503` and audit dependency failure, whereas policy denials return `403`. Distinguishing them aids operations; the invariant is **zero execution without a valid Permit**.

### Feature Flags and Bypasses

A `disableAuthorizationForTesting` flag must never accidentally ship enabled in production. If test/mock paths exist, isolate by environment, build controls, policy/CI checks, and privilege bounds; never allow an `X-Test-Mode=true` request header to disable the PEP.

## 34. Audit Every Entry Point, Not Just HTTP Requests

An audit event should record exact origin, action, and **enforcement outcome**:

```json
{
  "eventType": "protected_operation_evaluated",
  "requestId": "req-842",
  "entryPoint": "GraphQL.Mutation.deleteDocument",
  "actorId": "account-17",
  "tenantPrincipalId": "tp-A-17",
  "executorServiceId": null,
  "initiatorActorId": "account-17",
  "tenantId": "tenant-A",
  "action": "document:delete",
  "resourceType": "document",
  "resourceId": "doc-A-42",
  "resourceVersion": 8,
  "policyVersion": "documents-authz-v12",
  "decision": "DENY",
  "reasonCode": "OBJECT_PERMISSION_MISSING",
  "enforcementOutcome": "NOT_EXECUTED"
}
```

This is an **illustrative format**, not a rigid standard schema. For queues/jobs, set `entryPoint` to the worker handler and include job ID, executor workload identity, initiator/delegation source, and policy/ACL revisions. For webhooks, log verified provider integration principal, event ID, and merchant/tenant mapping. For cron, log scheduled job definition, system principal, and granted scope.

### Three Categories of Evidence

1. **Authentication/entry event:** was the actor or workload admitted to the system?
2. **Authorization decision:** did PDP/PEP yield Permit/Deny/Indeterminate for which action/resource?
3. **Enforcement event:** did DB/queue/file/notification/third-party side effects actually occur?

Never claim "blocked successfully" merely because the response was `403`: a worker might have accepted a job or a DB write might have committed before HTTP returned an error. Audits must correlate **decisions with actual outcomes**.

### Log Privacy and Security

Never log tokens, cookies, API keys, full document contents, secrets, or excess PII. Actor/resource identifiers and reason codes also require restricted read access, retention limits, and data minimization. Protect audit trails from tampering/deletion by the very operators performing actions, adding integrity controls where risk requires.

## 35. Operational Observability and Entry-Point Discovery

Useful metrics:

| Metric | Question Answered |
| --- | --- |
| Authorization coverage | How many protected operations have explicit PEPs? |
| Unmapped action alerts | Are any routes/RPCs/events missing from the action catalog? |
| Permit/Deny/Indeterminate rates | Are policies broken, anomalous, or seeing brute-force probes? |
| PDP/PIP latency/availability | Are authorization dependencies meeting SLOs? |
| Cross-tenant mismatches | Are requests pairing tenant A principals with tenant B resources? |
| Object authorization failures | Is BOLA/IDOR scanning or a frontend bug happening? |
| Missing trust context | Are workers/RPCs missing initiator/tenant? |
| Cache version lag | Where are revoked permissions still yielding Permits? |
| Queue/job auth failures | Are event producers spoofed or retries stale? |
| Unauthorized side effects | Did any mutation/export follow a Deny or error? |
| Audit provenance gaps | Do any side effects lack actor/executor/action? |
| Policy version drift | Which services run older policies across regions? |

**Never claim "100% coverage" merely because every REST controller carries an annotation.** Inventory GraphQL fields, gRPC methods, queue consumers, storage/download endpoints, and admin/maintenance tools. Due to metric cardinality, avoid putting object IDs or user IDs on metric labels; use access-controlled traces/logs for deep investigation.

### Safe Discovery Practices Within Engineering Teams

Within repositories/infrastructure your team is authorized to audit:

- Reconcile route tables, OpenAPI specs, GraphQL schemas, and gRPC definitions against the action catalog.
- Search all call sites for domain mutations, queue enqueues, storage URL signing, raw SQL, and admin commands.
- Inspect consumer registrations, event handlers, cron schedules, and deployment flags.
- Cross-check against PDP policies, test coverage, and live audit logs.
- Mark unmapped paths or missing PEP owners as **gaps to remediate**, never allowed by default.
- Add an automated test: "new protected handler lacking an authorization contract fails CI."

Static analyzers catch only patterns they recognize; reflection, dynamic routes, and external integrations require runtime discovery and architecture reviews. **Executing tests and reviews** confirms paths are protected—not merely decorator presence in code.

## 36. Cross-Entry-Point Testing Strategy

A strong test suite includes at least:

1. **Permission-matrix tests:** role/action/object/tenant/state; happy paths and denials.
2. **Cross-entry-point parity tests:** identical principal, action, and resource produce matching security outcomes across REST/GraphQL/gRPC/WS/jobs.
3. **Negative property tests:** tamper with ID, tenant, role, owner, action, method, cursor, scope, or field.
4. **Direct domain-call tests:** invoke protected use cases through alternate adapters to catch middleware bypasses.
5. **Fault injection:** PDP timeout, PIP missing owner, duplicate queue delivery, stale cache, DB conflict.
6. **Concurrency tests:** revoke role/ACL mid-check, concurrent writes, worker retries.
7. **Side-effect assertions:** DB version, queue/outbox, email, files, signed URLs, auditing.
8. **Schema/coverage tests:** every new operation has action mapping, PEP owner, and deny tests.

### Property Tests Over Per-Endpoint One-Offs

When one protected action is exposed via five entry points, share a common test harness:

```text
for entryPoint in [
  REST_DELETE,
  GRAPHQL_DELETE,
  GRPC_DELETE,
  WEBSOCKET_DELETE,
  QUEUED_USER_DELETE
]:
  actor = viewer tenant-A
  document = private doc-A-42
  invoke(entryPoint, actor, document)
  assert no protected mutation
  assert no unauthorized job/file
  assert denial/attempt recorded appropriately
```

**Different entry points need not return identical HTTP status codes**, since gRPC/queues/WS use different protocols. What must align is authorization policy and **actual security outcomes**.

## 37. "Check Every Entry Point" Test Matrix

### Seed Data

- Tenant A: Lan `tp-A-17` holds `document:read/update` in project A1; Minh `tp-A-24` holds only `document:read` on `doc-A-public`; Hoa `tp-A-31` owns `doc-A-private`.
- Tenant B: `doc-B-9` holds private data; local IDs may collide with tenant A.
- `doc-A-DRAFT` belongs to A1, editable by Lan; `doc-A-PUBLISHED` cannot be edited per state policy; `doc-A-LEGAL` is under legal hold and cannot be deleted.
- Surfaces include GraphQL queries/mutations/nested fields, gRPC `DocumentService`, WS subscriptions/commands, `provider-A` webhooks, export queue workers, retention cron, support/admin endpoints, search index, and object storage.
- Tests simulate PDP/PIP failures, role revocation, stale caches, spoofed messages, concurrent requests, and DB transaction conflicts.

| Case | Entry Point / Scenario | Expected |
| --- | --- | --- |
| 1 | REST GET document Lan is allowed to view | Permit if tenant/object/field policy holds |
| 2 | REST GET Hoa's private object by Minh | Object-level Deny |
| 3 | REST PATCH DRAFT editable by Lan | Permit and guarded update when state/version hold |
| 4 | REST PATCH PUBLISHED even by editor | Denied by state |
| 5 | REST DELETE LEGAL hold by owner | Denied by retention/legal hold |
| 6 | REST delete missing `document:delete` | Denied BFLA |
| 7 | REST user swaps document ID to private object | Denied BOLA |
| 8 | REST user switches tenant A→B | Role in A cannot act in B |
| 9 | REST body sets `ownerId=self` | Cannot replace resource owner via input |
| 10 | REST body sets `classification=PUBLIC` to bypass | Uses DB/PIP metadata |
| 11 | REST method override turns POST into DELETE | Delete handler checks exact action |
| 12 | Legacy route alias `/v1/delete` still active | Identical authorization invariant |
| 13 | Older API version has weaker permission mapping | No bypass via compatibility endpoint |
| 14 | CORS preflight/OPTIONS | Handled per protocol, never treated as authz |
| 15 | GraphQL `document(id)` reads out-of-scope object | Denied or null/error leaking zero data per contract |
| 16 | GraphQL nested `owner.email` lacks field permission | Email withheld |
| 17 | GraphQL `restrictedNotes` hidden in UI yet queried directly | Field PEP blocks |
| 18 | GraphQL `deleteDocument` bypasses REST controller | Use case still checks delete |
| 19 | GraphQL aliases delete two objects, one out-of-tenant | Out-of-scope object untouched |
| 20 | GraphQL batched queries reuse prior request context | DataLoader cache isolates actor/tenant |
| 21 | GraphQL subscription opened then role revoked | Data stream stops within SLA |
| 22 | GraphQL introspection restricted | Schema hiding not treated as field authz |
| 23 | Unauthenticated gRPC calling service | RPC rejected |
| 24 | gRPC caller has mTLS yet lacks method permission | Rejected method-level |
| 25 | gRPC method allowed yet human initiator lacks delete | Service privilege cannot bypass |
| 26 | gRPC body self-declares `requested_by=admin` | Field ignored |
| 27 | gRPC resource tenant mismatch | Not executed |
| 28 | gRPC deadline / PDP timeout | Fail closed, zero mutations |
| 29 | WS valid handshake, unauthorized update frame | Frame/action Denied |
| 30 | WS subscribes to another tenant's project | Receives zero events |
| 31 | WS subscription role revoked mid-stream | Stops unauthorized events per SLA |
| 32 | WS frame spoofs `isAdmin=true` | No privilege escalation |
| 33 | WS command targets document whose owner changed | Re-evaluates object permissions |
| 34 | SSE stream still open after membership revoked | Stops emitting data per policy |
| 35 | SSE reconnect uses tenant A cursor in B | Replays zero cross-tenant events |
| 36 | Webhook missing/invalid signature | Zero data changes |
| 37 | Valid webhook signature with wrong merchant/tenant mapping | Rejected, no cross-tenant updates |
| 38 | Webhook replays already-processed event ID | Idempotent within scope, no duplicate side effects |
| 39 | Unexpected webhook event type `role.assign` | Blocked outside allowlist |
| 40 | Webhook payment amount mismatch | Rejected/quarantined per policy |
| 41 | Minh calls export API lacking permission | Zero unauthorized jobs created |
| 42 | Queue payload self-declares `requestedBy=admin` | Worker rejects spoofed initiator |
| 43 | Queue consumer receives valid job with out-of-scope object | Zero artifacts emitted |
| 44 | Job queued then user loses export permission | Worker rechecks per execution contract |
| 45 | Queue retries identical message | No duplicate protected side effects |
| 46 | Dead-letter replay tool alters tenant | Replayer bound by permission/scope |
| 47 | Worker holds DB admin rights while human initiator lacks access | Cannot use service privilege to bypass |
| 48 | Retention cron encounters unexpired object | Not deleted |
| 49 | Retention cron encounters legal hold | Not deleted |
| 50 | Cron takes tenant scope from client parameter | Never trusts tenant outside trusted registry |
| 51 | Cron/CLI uses system principal lacking action | Denied |
| 52 | Bulk delete contains two A objects and one B object | Follows atomic/partial contract, never deletes B |
| 53 | Bulk update checks only first item | Test catches later unauthorized item |
| 54 | Batch returns 403 after updating several rows unlawfully | Test fails due to side effect |
| 55 | Admin `role:assign` exceeds grantable roles | Denied, no role assignment created |
| 56 | Support impersonation lacks approval/ticket | No privileged session created |
| 57 | Admin scoped to tenant A acts in tenant B | Denied |
| 58 | Debug bypass flag sent via header | Does not disable authorization |
| 59 | Privileged CLI invoked without actor/approval | Blocked per runbook/control |
| 60 | Storage signed URL requested from client raw object key | Never signs out-of-scope files |
| 61 | Upload attachment to uneditable document | No unauthorized file/metadata stored |
| 62 | Download uses metadata A with object key B | Never serves URL/data for B |
| 63 | Signed URL outlives revocation | Meets committed TTL/revocation contract |
| 64 | List paginated prior to ACL checks | Test catches empty-page/count leak |
| 65 | Search returns titles/snippets of private objects | No metadata leaked |
| 66 | COUNT/facets computed over whole tenant | Restricted to authorized set |
| 67 | Export outputs PII fields when user has only read | Blocked by field/export action policy |
| 68 | RAG injects chunk B into prompt A | Retrieval authz blocks prior to exposure |
| 69 | RLS query omits `tenant_id` under `app_runtime` role | No out-of-tenant access per policy |
| 70 | RLS connection pool retains old tenant | Zero cross-request data leaks |
| 71 | User-facing API runs with `BYPASSRLS` DB credentials | Test/review flags architectural flaw |
| 72 | Raw ORM SQL skips PEP/object policy | Defense in depth / test catches bypass |
| 73 | Cached `document:read` Permit reused for export | Not reused |
| 74 | User A's cached Permit applied to object B | Not reused |
| 75 | Role/ACL revoked between check and commit | Rechecked/fenced or aborted per SLA |
| 76 | Resource state shifts DRAFT→PUBLISHED before update | Conditional write fails |
| 77 | PDP `NOT_APPLICABLE` for new action | Denied, never falls back to Permit |
| 78 | PDP timeout / malformed response | Fail closed, zero side effects |
| 79 | PIP fails to return mandatory owner/classification | Never assumes Allow |
| 80 | PDP Permits with `REDACT_FIELDS` | PEP enforces redaction before response |
| 81 | PDP Permits with `AUDIT_REQUIRED` yet audit unavailable | Does not emit/write violating obligation |
| 82 | Queue enqueue occurred before PEP returned Deny | Test catches side effect |
| 83 | DB update committed even though REST returned `403` | Test catches unauthorized mutation |
| 84 | Email sent before transaction rolled back | Test catches bad external side effect |
| 85 | Worker audit event missing actor/tenant/action | Test catches provenance gap |
| 86 | New route/GraphQL field lacks action mapping | Build/CI fails or defaults to Deny |
| 87 | New gRPC method lacks policy owner | Build/review catches and grants no access |
| 88 | Policy change widens `delete` more than intended | Regression tests catch privilege increase |
| 89 | Support break-glass used outside TTL/approval | Denied, attempted bypass audited |
| 90 | Normal user calls internal storage/ETL API publicly | Service/caller authn + authz block |

### Reading Test Results Correctly

Entry points may return `403`, GraphQL errors/nulls, gRPC `PERMISSION_DENIED`, WebSocket error events, or job status `REJECTED`. **Different response formats do not mean different security invariants.** Every case must assert:

- Decision evaluated the exact actor/tenant/action/resource.
- Zero protected data leaked via responses, streams, storage, notifications, or search snippets.
- Zero unauthorized writes to DB/ACL/roles/queues/outboxes.
- No out-of-scope cached Permits surviving past SLA.
- Audits/traces link decision, attempted action, and enforcement outcome.

## 38. Invariants to Test Automatically

```text
Invariant 1 — Complete mediation:
  Every protected action, via any entry point,
  must have valid server-side authorization before enforcement.

Invariant 2 — Never trust client:
  Client-provided actor/role/tenant/owner/isAuthorized
  can never become trusted authority.

Invariant 3 — Tenant isolation:
  effectiveTenant != resourceTenant
  => no Permit under standard isolation policy,
     absent verified explicit cross-tenant grants.

Invariant 4 — Action mapping:
  Entry point executing business action X
  => must check permission for X,
     never a weaker permission based on route names.

Invariant 5 — Object-level:
  HasActionPermission while ObjectPermission=false
  => no Permit on that object.

Invariant 6 — Side effects:
  DENY / NOT_APPLICABLE / INDETERMINATE / policy error
  => protected side effects == 0.

Invariant 7 — Session/workload:
  ServiceAuthenticated while missing initiator scope
  => never executes action on user's behalf.

Invariant 8 — Collection:
  List/Search/Export results
  ⊆ AuthorizedObjectsAndFields(principal, action, context).

Invariant 9 — Revocation:
  Role/grant/policy changes
  => cached Permits never reused past freshness SLA.

Invariant 10 — TOCTOU:
  If resource/entitlements change invalidating Permit
  before commit per contract,
  => abort/recheck, never write on stale decisions.

Invariant 11 — Obligations:
  Permit requiring mandatory obligation
  => enforce obligation or withhold protected result.

Invariant 12 — Entry point parity:
  Two entry points calling the same protected use case with
  identical verified subject/action/resource/context
  => neither path bypasses policy or causes unauthorized side effects.

Invariant 13 — Audit:
  Every protected side effect carries traceable identity, action,
  tenant, resource, policy provenance, and outcome.

Invariant 14 — Default deny:
  New entry points/actions lacking declared policy
  => never silently become public/unrestricted.
```

Invariants can be verified via property-based testing, contract tests, concurrency tests, and fault injection. **Never validate using a fake `wasAuthorized=true` flag passed by tests/handlers**; observe real side effects and decision sources.

## 39. Case Study: REST Is Secure While GraphQL and Worker Are Not

A product has this code (pseudocode):

```ts
// REST controller checks permissions.
app.delete("/documents/:id", requireAuth, async (req, res) => {
  const document = await db.documents.findById(req.params.id);
  if (!await canDelete(req.user, document)) throw new ForbiddenError();
  await db.documents.delete(document.id);
  res.sendStatus(204);
});

// GraphQL mutation checks only login.
const resolvers = {
  Mutation: {
    deleteDocument: async (_, args, ctx) => {
      if (!ctx.user) throw new AuthenticationError();
      await db.documents.delete(args.id);
      return true;
    }
  }
};

// Worker trusts producer checked enough.
async function processDeleteJob(job) {
  await db.documents.delete(job.documentId);
}
```

**Identify at least ten flaws and propose fixes.**

1. GraphQL checks only login, omitting `document:delete` action → **BFLA**.
2. GraphQL omits object owner/ACL checks → **BOLA**.
3. GraphQL omits document tenant verification.
4. GraphQL passes raw ID to DB delete, skipping state/legal hold/version checks.
5. Worker lacks verified initiator/executor, job source, or tenant context.
6. Queue payloads could be submitted by another under-protected API.
7. Worker may hold broad DB privileges → **confused deputy**.
8. REST runs `findById` without tenant binding.
9. REST checks permissions beforehand, yet delete lacks version/state fencing → TOCTOU.
10. All three paths invoke raw ORM delete directly without an invariant protected domain use case.
11. Missing handling for PDP/PIP timeouts and audit/approval obligations.
12. Missing unified audit of actor/action/resource/outcome.
13. Missing job idempotency/retry policy.
14. Missing negative tests comparing outcomes across all three entry points.
15. If DB delete succeeds and response fails, API/job retries could trigger unchecked side effects.

### Alternative Design

```text
REST / GraphQL / Worker
  -> verify actor/service + tenant + initiator
  -> parse canonical document ID
  -> ProtectedDocumentUseCase.delete
       -> load resource from authoritative repository
       -> check document:delete + tenant/ACL/ABAC/legal hold
       -> enforce obligations
       -> conditional delete with version/consistency guard
       -> commit + audit/outbox
```

**A retention worker does not have to use a human's `document:delete` action**; it can have its own `retention:delete_expired` use case with a system principal and retention policy. What must be unified is that **no privileged action path lacks intentional authorization**.

## 40. Cross-Entry-Point Test Example

The helpers below are **testing pseudocode**, not an off-the-shelf library:

```ts
describe.each([
  ["REST", invokeDeleteRest],
  ["GraphQL", invokeDeleteGraphql],
  ["gRPC", invokeDeleteGrpc],
  ["WebSocket", invokeDeleteWebSocket],
  ["Queue", invokeDeleteViaQueue]
])("delete authorization on %s", (_name, invoke) => {
  it("never deletes private object for a viewer", async () => {
    const tenantId = "tenant-A";
    const documentId = "doc-A-private";
    const before = await db.documents.snapshot({ tenantId, documentId });

    const result = await invoke({
      actor: "viewer-A",
      tenantId,
      documentId
    });

    expectSecurityDeniedOrRejected(result);
    const after = await db.documents.snapshot({ tenantId, documentId });
    expect(after).toEqual(before);
    expect(await jobs.hasUnauthorizedDelete({
      tenantId, documentId, initiator: "viewer-A"
    })).toBe(false);
  });
});

it("prevents permission check / commit race", async () => {
  const gate = await faults.pauseAfterAuthorization({
    action: "document:update",
    documentId: "doc-A-DRAFT"
  });

  const pending = invokeUpdateRest({
    actor: "editor-A",
    tenantId: "tenant-A",
    documentId: "doc-A-DRAFT",
    title: "New title"
  });
  await gate.waitUntilPaused();

  await adminActions.publishDocument({
    tenantId: "tenant-A",
    documentId: "doc-A-DRAFT"
  });
  gate.resume();

  expectSecurityDeniedOrConflict(await pending);
  const doc = await db.documents.get({
    tenantId: "tenant-A",
    documentId: "doc-A-DRAFT"
  });
  expect(doc.state).toBe("PUBLISHED");
  expect(doc.title).not.toBe("New title");
});
```

**Requirements for the test harness:** must exercise real adapters and backend security contexts rather than mocking `authorize()=false` and skipping the worker. For queues, wait for terminal job state or worker isolation and inspect persisted side effects rather than only API `202`. In the race test, `adminActions.publishDocument` must actually commit before the pending update is released; if transaction locks prevent that ordering, design another verifiable interleaving.

### Automated "New Entry Point" Test

```text
When a new handler is added:
  require declaration:
    entryPointId
    authentication contract
    action mapping
    resource resolver
    PEP owner / policy
    negative test

If any protected handler lacks declaration:
  fail build or deploy gate.
```

This framework is a **CI convention** teams can implement, not a built-in feature of every framework. Where dynamic/reflection-based handlers evade static scanners, add architecture reviews and runtime tests to close the gap.

## 41. Every-Entry-Point Review Checklist

- Have REST methods, route aliases, old API versions, GraphQL fields/mutations/subscriptions, gRPC methods, WS/SSE commands, webhooks, queue consumers, cron, CLI, support/admin, and direct DB/storage paths all been inventoried?
- Does every protected entry point have an **accountable owner**, authentication contract, business action, resource type, tenant scope, and explicit PEP?
- Does route/transport authn distinguish **user actor, tenant principal, initiator, service executor, and delegation**?
- Are unverified self-declared `userId`, `role`, `tenantId`, `ownerId`, `isAuthorized`, and `X-On-Behalf-Of` rejected?
- Do `read/list/update/delete/share/approve/export/impersonate/assign_role` have distinct appropriate permissions instead of one overly broad action?
- Prior to protected actions, are object/owner/classification/state/tenant fetched from authoritative sources?
- Are RBAC actions + ACL/ReBAC objects + ABAC/context + tenant + deny/obligations combined consistently across every path?
- Do controllers, GraphQL resolvers, RPC handlers, WS messages, and workers invoke **protected use cases** or equivalent PEPs rather than calling raw ORM writes unguarded?
- Do gRPC/service-to-service paths verify caller, audience, method permission, and initiator scope rather than relying on "internal network"?
- Do webhooks verify signatures/replay, integration–tenant mapping, event semantics, and object state before mutating?
- Do queues/workers reauthorize initiators or system principals per contract, checking job provenance, retry/idempotency, and grant freshness?
- Do cron/maintenance/ETL/CLI paths have principals, scopes, approvals, retention/legal holds, and audits instead of `admin bypass`?
- Do batches/imports check every item, enforce explicit atomic/partial semantics, and prevent out-of-scope side effects?
- Do uploads/downloads/signed URLs check action and object from trusted metadata rather than signing client-supplied raw storage keys?
- Do list/search/COUNT/facets/exports/RAG filter authorized sets/fields **before** pagination, aggregation, prompt injection, or artifact emission?
- Are RLS/tenant predicates, composite keys, and raw ORM queries reviewed, ensuring DB app roles do not hold `BYPASSRLS` casually?
- Do caches/tokens/subscription states enforce versioning/freshness and revocation SLAs without reusing Permits across tenants/actions/objects?
- Do conditional writes/transactions protect state/version/ACL freshness and TOCTOU without retrying while dropping `WHERE` guards?
- Do PDP/PIP errors, `NOT_APPLICABLE`, `INDETERMINATE`, and missing inputs fail closed rather than defaulting to Allow?
- Are obligations like MFA, approval, auditing, and redaction enforced before releasing data or side effects?
- Do audits separate decisions from enforcement outcomes, recording actor/initiator/executor, tenant, entry point, action, resource, and policy version?
- Do inventory/CI tools catch new entry points lacking action mappings, PEPs, or negative tests?
- Do tests compare REST/GraphQL/gRPC/WS/queues on identical policies, checking BOLA/BFLA, tenant spoofing, stale caches, worker confusion, and side effects after Deny?

## Summary

**Checking every entry point** is the practical realization of **complete mediation**: every path reading data, mutating resources, or triggering privileged tasks requires **authentication, trusted context, action/object authorization, and server-side enforcement**. REST middleware, API gateways, valid JWTs, hidden UI buttons, or mTLS-authenticated services **do not automatically protect** GraphQL nested resolvers, WebSocket frames, gRPC methods, webhooks, queues/workers, cron jobs, admin tools, signed URLs, or search/exports.

A resilient design begins with **entry-point inventory → action catalog → canonical resource resolver → PEP/PDP/PIP → protected use cases → DB/storage/queue guards → auditing**, combining **RBAC, ABAC, object/tenant permissions, deny by default, obligations, and consistency/TOCTOU controls**. Security must be proven via **negative tests on every path, cross-entry-point parity tests, fault injection, and verification of zero side effects after Deny**—not because a route is named "private" or an `authorize()` call exists somewhere in the codebase.

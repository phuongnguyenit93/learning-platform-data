# Policy Enforcement Point (PEP): The Point of Enforcing Authorization Decisions

## Learning Objectives

In a security system, **determining whether a request is allowed or not** is only half the problem. If an API still reads data or performs an update after the policy has returned `Deny`, the authorization decision provides no protection. The **Policy Enforcement Point (PEP)** is the control point that actually **enforces the authorization decision** on an access request: allowing valid actions to proceed, blocking invalid actions, and executing required constraints before data or state is affected.

In the authorization module, PEP is the link that brings the **subject–action–resource–context** model, RBAC, ABAC, object-level permissions, and tenant boundaries into real server-side processing flows.

After studying this lesson, you will be able to:

1. Explain the role of PEP and distinguish it from **Policy Decision Point (PDP)**, **Policy Administration Point (PAP)**, and **Policy Information Point (PIP)**.
2. Identify where permissions must be enforced across APIs, services, databases, GraphQL, WebSockets, and background jobs.
3. Design an **authentication → authorization request construction → evaluation → enforcement** flow following the deny-by-default principle.
4. Preserve tenant, object, and field-level boundaries in both queries and write operations.
5. Handle PDP failures, concurrent data changes, caching, auditing, and testing to prove that unauthorized access is genuinely blocked.

## 1. What Problem Does PEP Solve?

Suppose user An sends:

```http
PATCH /api/documents/doc-42
Content-Type: application/json

{"title": "Updated draft"}
```

Business policy states:

- The user must have a valid membership in the tenant containing the document.
- The `editor` role may only edit **draft documents owned by themselves**.
- The `tenant_admin` role may edit draft documents within that tenant.
- Published documents or documents belonging to another tenant cannot be edited through this action.

A policy evaluation component might compute:

```text
authorize(An, document:update, doc-42, context) -> Deny
```

However, if the controller **does not use the result** and still calls `database.update("doc-42", ...)`, the document is still modified without authorization. The system has an authorization function, but **lacks a proper enforcement point** on this execution path.

PEP ensures the mandatory flow is:

```text
Update request
    -> determine trustworthy subject, action, resource, context
    -> receive authorization decision
    -> if not Permit: block, do not update
    -> if Permit: execute strictly within the granted scope
    -> respond and record the outcome
```

**PEP is an architectural role, not necessarily a standalone product or service.** It can be middleware, a handler, a service method, a proxy/gateway, a row-level security mechanism, or a combination of components protecting different access paths.

## 2. PEP vs. PDP, PAP, and PIP

Four components commonly appear in an authorization architecture:

| Component | Role | Primary Question | Example |
| --- | --- | --- | --- |
| **PEP — Policy Enforcement Point** | Enforces the decision, blocks or allows the operation to proceed | "May this request pass, and what data may be returned/written?" | Handler `PATCH /documents/:id` rejects before modifying |
| **PDP — Policy Decision Point** | Evaluates policies to decide permit/deny | "Given this subject, action, resource, and context, what is the decision?" | `canUpdateDocument(...)` or policy engine |
| **PAP — Policy Administration Point** | Administers, approves, versions, and publishes policies | "Which permission rules are currently in effect?" | Role–permission management, tenant policies |
| **PIP — Policy Information Point** | Provides attributes for policy evaluation | "What are the actual role, tenant, owner, and status?" | Membership repository, document metadata |

Typical flow diagram:

```mermaid
flowchart TD
    A[Client or service invokes action] --> B[PEP receives request after authentication]
    B --> C[Collect concrete action and resource]
    C --> D[PDP evaluates policy]
    E[PAP manages policies] --> D
    F[PIP supplies trusted attributes] --> D
    D -->|Permit| G[PEP enforces exact permissions and constraints]
    D -->|Deny or error preventing permit| H[PEP blocks action]
    G --> I[Protected database, service, or job]
    G --> J[Audit outcome]
    H --> K[Denial response and appropriate audit]
```

Key takeaways:

- **PDP makes decisions; PEP enforces decisions.** Calling the PDP and ignoring the result is an enforcement failure.
- **PAP manages policies; PEP does not rewrite policies on its own** to grant temporary access when an error occurs.
- **PIP supplies facts; PEP/PDP should not trust client-asserted roles, owners, or tenants** if they determine permissions.
- In small applications, all four responsibilities may reside in a single backend. Logically separating responsibilities still makes testing and auditing clearer.

**Authentication** verifies the requester's identity. PEP typically uses the authenticated principal, but **a successful login does not mean permission to perform an action**. For public endpoints, PEP may evaluate an `anonymous subject` against public policy instead of bypassing authorization.

## 3. What Invariants Must a Correct PEP Guarantee?

### 3.1. Complete Mediation: Every Path to an Operation Must Be Checked

If the same data can be modified via a REST API, a GraphQL mutation, a background job, and an admin tool, protecting one endpoint does not make the remaining paths safe. Every path must go through an **appropriate enforcement point** and apply policies for the actual action/resource.

You can reuse a shared service containing enforcement logic, combining boundary checks with database constraints. For privileged logic, avoid designs where each controller arbitrarily adds or omits permission conditions.

### 3.2. Deny by Default and Fail Closed

PEP should only allow an action after receiving a **valid Permit result** and satisfying all mandatory conditions. If the PDP denies, no policy matches, critical information is missing, or safe evaluation is impossible, PEP must reject the operation according to system rules.

Some policy engines produce these results:

| Result from PDP | Meaning | Safe Enforcement Behavior |
| --- | --- | --- |
| `Permit` | Request matches an allowing policy | Proceed **if** constraints, obligations, and execution-time checks are satisfied |
| `Deny` | Policy denies | Block operation |
| `NotApplicable` | No applicable policy exists | Do not assume allowed; apply combining/default rules |
| `Indeterminate` | Insufficient information or evaluation error | Do not allow through without a valid decision |

Detailed rules depend on the engine, but **never write `if (decision !== "Deny") allow`**, because `NotApplicable` or errors could inadvertently be allowed.

If the PDP is unavailable, the server may respond with a service error such as `503` per operational design. "Fail closed" means **do not perform unauthorized access**, not that every failure must be turned into HTTP `403`.

### 3.3. Accurate Subject, Action, Resource, and Context

PEP must protect the exact business question:

```text
subject  = u-17, editor in tenant A
action   = document:update
resource = doc-42, tenant A, owner u-17, status draft
context  = active tenant, timestamp, authentication level
```

You cannot replace the entire decision with `isAuthenticated` or `role === "editor"`; those checks do not know the specific document. If the subject is an `editor` in tenant A but the resource is a document in tenant B, it must be denied even if the role name is the same.

### 3.4. Decisions Must Block **Before Causing Side Effects**

PEP must not write data, send emails, emit notifications, or enqueue privileged jobs and only check permissions afterward. Irreversible or resource-intensive operations must sit behind the blocking point or inside a transaction/workflow with clear validation and compensation mechanisms.

### 3.5. Permit Does Not Mean Downstream Constraints Can Be Ignored

A `Permit` for `document:read` may apply only to **one object and one set of fields**. It does not automatically grant permission to read the entire collection, download bulk exports, or change the owner. PEP must ensure the **actual execution scope** matches the granted scope.

## 4. Where Should PEP Be Placed?

There is no single location that is always sufficient for every operation. Checks should be placed near **trust boundaries** and especially close to where impactful actions execute.

| Location | Suitable for Protecting | Limitations if Used Alone |
| --- | --- | --- |
| **API gateway / reverse proxy** | Blocking endpoints missing tokens, checking coarse scopes, rate limiting | Usually lacks owner, tenant, and state of **each individual resource** |
| **Middleware/route guard** | Protecting route-level actions; requiring login or coarse-grained permissions | Difficult to prevent BOLA/IDOR without loading the resource |
| **Controller/handler** | Mapping action and request, checking specific objects | Easy to duplicate logic or forget on new endpoints |
| **Service/domain operation** | Protecting business operations with multiple callers or background jobs | Must ensure all callers go through the service |
| **Database / row-level security** | Blocking cross-tenant queries, rows, and data scopes | Cannot replace business policies and high-level action checks on its own |
| **Storage/download gateway** | Protecting file downloads, reports, and signed URLs | Permission to create a file does not automatically grant permission to download it |
| **Message consumer / worker** | Protecting async operations by original actor, tenant, and action | Queue payloads and service accounts can be abused if trusted unconditionally |

**Practical combination:** the gateway performs preliminary request authentication, the handler identifies action/resource, the service applies business policies, and the database enforces data limits at read/write level. For multi-tenant systems, row-level security can serve as an additional defense-in-depth layer.

### Are UI Permission Checks a PEP?

The frontend may query `can(user, "course:publish", course)` to hide or disable the publish button, but users can call HTTP directly or alter requests using other tools. **The UI is not a trustworthy enforcement point for server-side access control.** It improves usability; a server-side PEP on the execution path is what prevents unauthorized commands.

### Is a Gateway Enough to Protect Multi-Tenancy?

A gateway might know the user is `tenant_admin` without knowing which tenant `document-42` belongs to or who its owner is. A gateway decision should not act as a blanket pass allowing every service to read/modify every resource. Checks must occur where specific resource data exists, or trustworthy resource information must be supplied so the PDP can evaluate fully.

## 5. Request Execution Flow with PEP

A server-side authorization flow can follow these steps:

1. **Authenticate the subject:** verify session/token; if credentials are absent on an endpoint allowing guests, represent an anonymous subject explicitly. Invalid credentials are handled according to authentication policy.
2. **Determine the business action:** the handler binds `document:update`, `report:export`, `membership:assign_role`, etc.; do not trust a client-supplied `action` to downgrade privilege checks.
3. **Load trustworthy resource and context:** determine tenant, owner, status, membership, target/new role, and actually required attributes.
4. **Send evaluation request:** PDP returns a decision based on PAP-managed policies and PIP attributes.
5. **Enforce the decision:** PEP halts immediately if a valid `Permit` is not received; produce no side effects.
6. **Apply obligations and limits:** e.g., restrict data fields, filter record sets, require approval/MFA, or use an appropriate endpoint; if a mandatory obligation cannot be fulfilled, deny.
7. **Protected operation:** read properly scoped data, update with write-time guards, or create a constrained job.
8. **Audit and respond:** record the decision and actual execution outcome appropriately; ensure the response does not leak out-of-scope data.

A request may traverse multiple PEPs: checking when initiating a job, checking inside the worker when reading data, and checking when the user downloads the generated file. **Each checkpoint serves a different execution step**, which does not mean every check must be routed over a remote PDP network call.

## 6. Example: Implementing PEP in a Document Update API

Suppose the policy is:

- `editor` may edit **drafts they own** within their tenant.
- `tenant_admin` may edit **draft** documents belonging to that tenant.
- Neither may change `tenantId`, `ownerId`, or `status` using `document:update`; publishing or transferring ownership requires separate actions.
- Requests from other tenants and operations with unclear permissions must be blocked.

### 6.1. Data Model and Evaluation Function (PDP)

```ts
type Role = "viewer" | "editor" | "tenant_admin";
type Action = "document:update" | "document:publish";

type Principal = {
  kind: "authenticated";
  userId: string;
  tenantId: string;               // Membership verified by backend.
  roles: ReadonlySet<Role>;
};

type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  status: "draft" | "published";
  version: number;
};

type Decision = { effect: "Permit" } | { effect: "Deny" };

// Illustrative PDP: evaluates policy; does not write data itself.
function decide(
  subject: Principal,
  action: Action,
  resource: Document,
): Decision {
  if (subject.tenantId !== resource.tenantId) {
    return { effect: "Deny" };
  }

  if (action === "document:update") {
    if (resource.status !== "draft") {
      return { effect: "Deny" };
    }

    if (subject.roles.has("tenant_admin")) {
      return { effect: "Permit" };
    }

    if (
      subject.roles.has("editor") &&
      subject.userId === resource.ownerId
    ) {
      return { effect: "Permit" };
    }
  }

  // Other actions require their own policies.
  return { effect: "Deny" };
}
```

The `decide` function explains **why** a request is permitted or denied. However, it **does not protect** the document by itself if the caller ignores the result.

### 6.2. PEP in the Handler

```ts
// Repository/audit interfaces and functions are illustrative placeholders.
async function patchDocument(
  req: RequestContext,
  res: ResponseContext,
) {
  const subject: Principal = req.authenticatedPrincipal;
  const tenantId = req.trustedTenantContext.tenantId;

  // Fetch document by ID and verified tenant.
  const document = await documents.findByIdAndTenant(
    req.params.documentId,
    tenantId,
  );
  if (!document) {
    return res.sendStatus(404);
  }

  // Action determined by route/server.
  const decision = decide(subject, "document:update", document);

  // PEP: not Permit => stop before any side effects.
  if (decision.effect !== "Permit") {
    await audit({
      actorId: subject.userId,
      tenantId,
      resourceId: document.id,
      action: "document:update",
      decision: "Deny",
    });
    return res.sendStatus(403);
  }

  // Accept only fields allowed by the update action.
  const patch = validateEditableDocumentFields(req.body);

  // Repository MUST re-check the noted conditions
  // inside a transaction/write operation with trustworthy guards.
  const outcome = await documents.updateWithAuthorizationGuards({
    actorId: subject.userId,
    tenantId,
    documentId: document.id,
    expectedVersion: document.version,
    patch,
    requiredAction: "document:update",
  });

  if (outcome === "conflict") return res.sendStatus(409);
  if (outcome === "forbidden") return res.sendStatus(403);

  await audit({
    actorId: subject.userId,
    tenantId,
    resourceId: document.id,
    action: "document:update",
    decision: "Permit",
    execution: "Applied",
  });
  return res.sendStatus(204);
}
```

**Mandatory contract of `updateWithAuthorizationGuards`:** inside the transaction, the repository/service must verify the **actor's current role and membership**, the document's tenant and owner, `status=draft`, unchanged version, and the writable-field allowlist; only then should it perform the update. Merely naming a function "authorization guards" or passing `requiredAction` into it **creates no security** if the implementation does not verify these conditions.

In a system with a remote PDP, `decide` can be replaced by `policyClient.evaluate(...)`. PEP must catch connection errors or indeterminate decisions and handle them under a safe-denial policy, **never** defaulting to proceeding with writes when the PDP times out.

### 6.3. Why Are Write-Time Guards Necessary?

Consider the sequence:

```text
t0: doc-42 is in draft state; editor has permission -> PDP Permit
t1: someone else publishes doc-42 or revokes the editor role
t2: original request still executes UPDATE
```

Without re-checking, the request at `t2` can modify an already published document or use a revoked permission. This is a **time-of-check/time-of-use (TOCTOU)** gap.

One way to address this is a transaction that re-validates membership information and resource conditions at write time, using optimistic locking/versioning or appropriate locks. The SQL example below represents only **part** of the resource guard:

```sql
UPDATE documents
SET title = :new_title,
    version = version + 1
WHERE id = :document_id
  AND tenant_id = :authorized_tenant_id
  AND status = 'draft'
  AND version = :expected_version;
```

The SQL statement must check the number of updated rows and be paired with **actor authorization checks** within a consistent transaction/authorization model; by itself it does not verify role, owner, or membership. The system must define a permission revocation policy: re-evaluate on commit, use tightly scoped/short-lived authorization tokens, or use an equivalent mechanism. Stale role tokens should not be treated as the sole proof when permission changes are sensitive.

## 7. PEP for Lists, Search, and Reports

A decision permitting `document:list` **does not automatically allow viewing every document**. PEP must ensure **every returned row and field** falls within the granted scope.

For example, a user who is an `editor` in tenant A may view tenant A's public documents and private documents they own:

```sql
SELECT id, title, status
FROM documents
WHERE tenant_id = :authorized_tenant_id
  AND (
    visibility = 'tenant_public'
    OR owner_id = :authenticated_user_id
  )
ORDER BY id
LIMIT :page_size;
```

Parameters must come from a verified context and be passed as query parameters. The SQL condition is only **illustrative of one policy**; real products may need shared groups, statuses, ACLs, or classifications. Beyond row filtering, exact **columns** must be returned: internal emails, audit details, or secret keys should not appear simply because the user is allowed to read the title.

### PEP at the Query Layer Instead of Client-Side Filtering

Do not load all records and send them to the frontend for the frontend to decide which ones to hide. Data has already crossed the trust boundary. Depending on traffic, the system can:

- Translate access decisions into tested query/ORM filters.
- Use database row-level security as an additional defense layer.
- Check per object before loading/streaming data.
- Separate aggregate reporting endpoints from individual data view/export endpoints.

With datasets of many thousands of objects, verify that **all results, total counts, pagination, and exported data** comply with the permission scope. A `count(*)` without tenant filtering can still leak information.

## 8. When Decisions Contain Conditions, Filters, or Obligations

A PDP may return results richer than a boolean, for example:

```json
{
  "effect": "Permit",
  "resourceScope": { "tenantId": "tenant-A" },
  "allowedFields": ["id", "title", "status"],
  "obligations": ["audit_sensitive_read"]
}
```

This example describes a **custom application-designed contract**; each policy engine has its own format and representation for obligations.

If PEP receives a decision with limits/obligations, it must:

1. Verify that the PDP response has a valid structure and is bound to the exact subject, action, resource, tenant, and context version.
2. Apply resource filters and field allowlists before querying or responding.
3. Fulfill mandatory obligations such as auditing, recording access reasons, or requiring an approval step per design.
4. Deny when it does not understand, support, or cannot fulfill a **mandatory obligation**; avoid silently ignoring it.

For example, if the PDP returns `Permit` requiring `allowedFields=["id","title"]` but the handler still returns the full object containing `privateNotes`, PEP **has enforced the scope incorrectly**. Likewise, "having checked export permission" does not prove the exported file contains no data from another tenant.

### Separating Pre-Checks from Execution-Time Controls

Sensitive permissions may require two phases:

- **Pre-check:** decides whether the request may begin.
- **Execution-time enforcement:** maintains constraints during actual read/write, and re-checks if data or permissions may have changed.

Do not assume a `Permit` at one moment remains valid forever for every subsequent processing step.

## 9. PEP Across Background Jobs, WebSockets, GraphQL, and Internal Services

| Execution Path | Risk If PEP Is Missing | Appropriate Structure |
| --- | --- | --- |
| **GraphQL** | `documentById` resolver or mutation skips object/tenant checks | Bind explicit actions to resolvers/services; check actual resources |
| **WebSocket** | Authenticates only at connect time without checking actions on sensitive messages | Authorize by message/subscription type and object scope |
| **Background job** | Worker uses a broad service account to execute tasks the user lacks permission for | Record original actor, action, tenant, and approved scope; check before/at runtime per policy |
| **RPC/service-to-service** | Internal endpoints trust every caller inside the network as admin | Authenticate workload identity, grant per-service permissions, restrict acting-on-behalf-of |
| **Export/download** | Job creates a file with proper permissions, but the download URL lets others read it | Check `report:download` by file, owner, tenant, or valid capability |
| **Batch API** | Single decision for the entire list, ignoring elements belonging to other tenants | Determine per-item/set policy; process atomically or report per-item errors safely |
| **Scheduler/automation** | Task scheduled while permission existed runs after permission is revoked | Define delegation validity, re-evaluate, or use bounded tokens with clear TTL |

**Confused deputy** is the risk where a high-privilege service is tricked by a low-privilege user into acting on their behalf. For example, `export-worker` has read access across all tenants, but a request authorized to initiate an export in tenant A passes `tenantId=B` in the payload. PEP must control **data scope and the delegator**, not merely check that the job is run by a trusted service account.

### Do Not Trust Job Payloads as Authorization Grants

A queue message like:

```json
{
  "actorId": "user-17",
  "tenantId": "tenant-B",
  "action": "report:export",
  "isAuthorized": true
}
```

does not prove permission by itself. Those fields can be forged or mispopulated in the job-enqueuing system. The worker needs to know the message origin, integrity, verified delegation/context, and revocation handling policy. A boolean `isAuthorized` may be useful for tracking progress, but it does not replace enforcement constraints for tenant and dataset scope.

## 10. Error Handling and Responses in PEP

| Case | Typical HTTP Response | Security Requirement |
| --- | --- | --- |
| Missing or invalid credentials on an authenticated endpoint | `401 Unauthorized` | Do not treat malformed tokens as valid principals |
| Valid subject denied the action | `403 Forbidden` | Do not perform the unauthorized operation |
| Object does not exist or existence must be hidden | `404 Not Found` | Avoid leaking information about other tenants/owners |
| Resource version changed or state no longer valid | `409 Conflict` in appropriate designs | Do not update when guards fail; do not use `409` to mask missing-permission errors |
| PDP unavailable or essential data missing | `503` or appropriate service error | Refuse execution; do not fall back to Allow |
| Requests exceed rate limit | `429 Too Many Requests` | Rate limiting helps prevent abuse; does not replace authorization |

`401` typically relates to authentication despite the status name "Unauthorized"; `403` typically indicates the request was understood but execution is not permitted. `404` may be appropriate to hide the existence of cross-tenant resources. Status code choices must be consistent and avoid becoming an information-inference side channel.

**An error response is not by itself proof of security.** An API that returns `403` after already sending an email, modifying data, or enqueueing a job is still an enforcement bug.

## 11. Auditing: Recording Both the Decision and Actual Outcome

PEP is well positioned to record **what was requested and what the system actually did**. An illustrative log record:

```json
{
  "timestamp": "2026-06-01T09:30:00Z",
  "actorId": "user-17",
  "tenantId": "tenant-A",
  "action": "document:update",
  "resourceType": "document",
  "resourceId": "doc-42",
  "authorizationDecision": "Permit",
  "executionOutcome": "Conflict",
  "reasonCode": "DOCUMENT_VERSION_CHANGED",
  "policyVersion": "v3",
  "traceId": "req-abc123"
}
```

This is illustrative data. If the decision was `Permit` but the transaction failed due to a version change, **do not log it as if the update succeeded**. Distinguish:

- **Authorization decision:** `Permit`, `Deny`, or an error state converted into denial.
- **Execution outcome:** applied, aborted, conflict, query failure, or denied again at write time.
- **Scope:** tenant, resource, actor, and action applied; include policy version and reason when needed.

Do not log passwords, access tokens, secrets, or full sensitive payloads. Logs require access control, retention periods, integrity protection, and appropriate investigation mechanisms. For privileged events, immutable auditing or dedicated trustworthy logging mechanisms may be needed.

### How Do Audit Failures Affect PEP?

If business rules require **mandatory audit logging** before executing a sensitive admin action, PEP should not simply ignore an audit failure and proceed anyway. Design choices depend on requirements: record the audit within the same transaction/reliable outbox, or reject when mandatory logging cannot be guaranteed. For less sensitive actions, asynchronous auditing may be acceptable; assurance levels and error handling must be explicitly defined.

Auditing supports compliance and investigation, **not a substitute for blocking access**.

## 12. Common Vulnerabilities When Enforcing Policies

### 12.1. PDP Exists, but the Handler Forgets to Check the Result

```ts
const decision = decide(subject, "document:update", doc);
await documents.update(doc.id, req.body); // Bug: ignored decision!
```

Fix by placing the execution path behind a mandatory `Permit` check, possibly consolidating into a dedicated service/gate and adding integration tests.

### 12.2. Checking Only Role, Ignoring the Object

```ts
if (subject.roles.has("editor")) {
  return documents.findById(req.params.id);
}
```

The `editor` role does not prove permission to read/edit a **specific document**. Tenant, owner, status, and policy must be checked for the exact ID. This bug pattern can cause **Broken Object Level Authorization (BOLA/IDOR)**.

### 12.3. Middleware Protects Routes, but Not Jobs or GraphQL

REST controllers check policies, while workers/jobs use the same repository and bypass PEP. Protect business logic inside a trusted service or build PEPs for every execution path, avoiding internal tools becoming privilege-bypass routes.

### 12.4. Collection Read Permission Expands to Reading Every Element

PEP permits `document:list` but returns private documents, cross-tenant totals, or unfiltered exports. The fix is translating object policies into query and serializer constraints.

### 12.5. Checking Only Before Writing, Ignoring Concurrent Changes

The PDP allows editing while the document is `draft`, but the document is published before the write commits. Transactions, versions, guards, or consistency mechanisms are needed so rules are not bypassed when state changes.

### 12.6. PDP Timeout Falls Back to Permit

Some systems write `try { await authorize() } catch { return true }` to avoid disrupting user experience. This turns a policy engine outage into an authorization bypass. Handle **fail closed**, monitor error rates, and maintain appropriate availability designs.

### 12.7. Reusing Cached Permission Results in the Wrong Context

A `Permit` decision for `u-17/document:update/doc-42` must not be reused to edit `doc-43` or tenant B. Caching must account for attributes affecting permissions and invalidation/TTL mechanisms when role, owner, status, or policy changes.

### 12.8. Restricting Only in the UI

Hiding a delete button or disabling a form does not block forged requests. Server-side PEP is required before deletion, ensuring deletion genuinely does not happen on `Deny`.

## 13. Testing PEP: Proving Actual Blocking Behavior

Proper PEP testing requires **sending real requests through the execution path** and observing responses, data state, output files, jobs, and side effects. PDP unit tests are necessary but insufficient: a function returning `Deny` properly does not prove the controller actually uses it.

### 13.1. Example Decision Matrix

Based on the `document:update` policy in section 6:

| Subject | Resource | Context | Expected |
| --- | --- | --- | --- |
| `editor` tenant A | `draft` in A owned by themselves | Valid session | `Permit` |
| `editor` tenant A | `draft` in A owned by someone else | Valid session | `Deny` |
| `editor` tenant A | `published` in A owned by themselves | Valid session | `Deny` |
| `tenant_admin` A | `draft` in A, any owner | Valid session | `Permit` |
| `tenant_admin` A | `draft` belonging to tenant B | Valid session | `Deny` |
| `viewer` tenant A | `draft` in A | Valid session | `Deny` |
| Anonymous | `draft` in A | Unauthenticated | `Deny` |
| User whose role was just revoked | `draft` in A | Token/cache still holds old role | `Deny` per designed revocation policy |

### 13.2. Essential Integration Tests

1. **Swap IDs:** call the API on a document not owned by the subject or in another tenant; verify reading/editing fails.
2. **Spoof role or tenant:** send `{"role":"tenant_admin","tenantId":"B"}` in body/headers; verify the server does not use it as permission evidence.
3. **Call endpoints directly:** bypass the UI, try PATCH/DELETE, GraphQL mutations, or WebSocket messages.
4. **Wrong action:** a user with `document:read` attempts `document:update` or `document:publish`; verify proper denial.
5. **State changes:** transition a document from `draft` to `published` or revoke a role right before write; verify guards block it.
6. **PDP unavailable:** simulate timeout, invalid decision, or missing policy; verify no updates occur.
7. **List data:** filter per record, column, total count, and export; tenant B must not appear on any path.
8. **Side effects:** no "Updated" events, emails, jobs, or database mutations when denied.

Example specification:

```text
Given: An is editor of tenant A, doc-42 is Binh's draft in A
When:  An sends PATCH /api/documents/doc-42
Then:  API rejects (e.g., 403)
And:   doc-42 retains its title/status/version in the database
And:   no DocumentUpdated event is emitted

Given: An is tenant_admin of A; doc-99 is a draft in tenant B
When:  An sends PATCH /api/documents/doc-99
Then:  API rejects or hides the object (e.g., 404)
And:   tenant B data remains unchanged

Given: An is currently allowed to edit doc-42 in draft state
When:  doc-42 transitions to published before the write transaction
Then:  UPDATE is not applied
And:   an appropriate conflict/denial response is returned

Given: PDP cannot evaluate the decision
When:  Client invokes an administrative action
Then:  no changes occur and the request fails safely
```

During reviews, confirm that every sensitive endpoint has minimal enforcement tests and at least one denial test proving **data does not change**. In multi-tenant systems, include cross-tenant ID-swapping tests even for high-privilege roles.

## 14. Practical Exercise

A multi-tenant training platform has these endpoints:

- `GET /courses/{id}`: read a course, including private courses.
- `POST /courses/{id}/publish`: publish a course.
- `POST /reports/enrollment/export`: create an enrollment report export job.
- `GET /reports/exports/{id}/download`: download export output.

Policy: `viewer` can only view public or shared courses; `editor` can edit drafts they own; `publisher` can publish approved courses in the tenant; `analyst` can export reports in the tenant but only download files within their allowed scope.

Perform the following:

1. Record the required **subject, action, resource, context** at each endpoint. For export, use a logical resource/dataset at job creation and the file resource with its ID at download.
2. Select PEPs at handlers/services, workers, and the download gateway; specify the **trusted data** PIP must supply.
3. Describe how the PDP returns decisions, and how PEP handles `Deny`, `NotApplicable`, timeout, and scoped `Permit`.
4. Write at least six integration tests: reading another tenant's resource, publishing an unapproved course, exporting the wrong tenant, downloading someone else's file, PDP timeout, and revoking permissions while a job is running.
5. For each denial test, verify **no unauthorized records, files, jobs, or events** are created or modified; verify auditing per design.

**Self-assessment:** Analyst A is allowed to export tenant A's report, PDP returns `Permit`, yet the worker queries tenant B as well. Where is the bug? PEP and the query layer **failed to preserve data scope constraints**, so the result still violates access control even though the initial authorization decision was right.

## Key Takeaways

**Policy Enforcement Point (PEP) is where authorization decisions turn into verifiable protective behavior.** PEP must check every execution path, use trustworthy subject–action–resource–context, **allow only on a valid Permit**, preserve object/tenant boundaries across both queries and writes, handle failures safely, control asynchronous tasks, and record actual outcomes. PDP makes decisions, PAP manages policies, PIP provides attributes; PEP ensures these components **genuinely prevent unauthorized access on the server**.

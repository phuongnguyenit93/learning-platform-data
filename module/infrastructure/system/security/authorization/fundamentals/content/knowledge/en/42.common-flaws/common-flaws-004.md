# IDOR: Insecure Direct Object Reference Vulnerabilities

## 1. What is IDOR and why is it dangerous?

**IDOR (Insecure Direct Object Reference)** is an access control flaw that occurs when an application uses a user-controllable identifier or reference to retrieve or modify an object **without adequately verifying** whether the current subject holds permission for **that exact object**.

An API can authenticate users properly, run token-validation middleware, and still suffer from IDOR. For example:

~~~http
GET /api/documents/101
Authorization: Bearer <an-access-token>
~~~

If An is allowed to read her own document `101`, yet can change `101` to `102` and receive Binh's private document without permission, the API suffers from IDOR. The issue is not that IDs are guessable integers; the core issue is that **the server trusts the reference without enforcing object-level authorization**.

In modern APIs, this flaw class is commonly discussed alongside **BOLA (Broken Object Level Authorization)**. IDOR emphasizes how the object is referenced directly by an ID or key; BOLA emphasizes the missing or flawed **object-level authorization** step when an API accesses an object. The two terms overlap heavily, though they should not be conflated with every other access control flaw.

This lesson belongs to the **Common flaws** chapter of module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. It connects the **subject – action – resource – context** model with RBAC, ABAC, object-level ACLs, tenants, server-side enforcement, policy management, auditing, and unauthorized-access testing.

After this lesson, learners will be able to:

1. Identify IDOR across read, update, delete, download, export, batch, and object-relationship APIs.
2. Distinguish IDOR/BOLA from authentication flaws, broken function-level authorization, mass assignment, and field-level authorization.
3. Design authorization decisions for **the exact resource and action**, rather than relying solely on role or login state.
4. Enforce tenant scoping, ownership, membership, ACLs, and ABAC on the server.
5. Prevent resource existence leakage, including through `403`/`404` responses, search, or caches.
6. Write negative tests, cross-subject/resource matrices, and race/concurrency tests.

## 2. From valid authentication to broken authorization

Authentication answers: **"Who sent this request?"**

Authorization answers: **"Is this subject allowed to perform this action on this resource in the current context?"**

~~~text
authenticate(token) -> subject = user-An

authorize(
    subject = user-An,
    action = document.read,
    resource = document-102,
    context = tenant-Acme + current-role + ACL
) -> DENY
~~~

If a handler merely runs `authenticate(token)` followed by `findById(documentId)` and returns the result, someone else's document may be exposed. The fact that An logged in does not prove An owns or was shared document `102`.

A secure decision must verify:

- **Subject:** the actually authenticated user/service and current membership.
- **Action:** read, update, delete, transfer ownership, download file, or export data are distinct permissions.
- **Resource:** the resolved object with its owner, tenant, ACL, status, and parent relationships where needed.
- **Context:** currently authorized tenant, session assurance, policy version, purpose, time, or business conditions.

**Key invariant:** for an allowed action with the same subject and context, changing only the resource ID to an ungranted object must cause the request to be denied or expose no data.

## 3. Flawed example: looking up a record solely by ID

Suppose an application exposes a document download endpoint:

~~~ts
// VULNERABLE EXAMPLE: DO NOT USE IN PRODUCTION
app.get("/api/documents/:id", requireAuthentication, async (req, res) => {
  const document = await documents.findById(req.params.id);
  if (!document) return res.sendStatus(404);
  return res.json(document);
});
~~~

`requireAuthentication` identifies the caller, but `findById` does not scope by tenant, membership, or object-level permissions. The handler also serializes the entire object without field-level disclosure controls.

Sample data:

| Resource | Tenant | Owner | Read ACL |
| --- | --- | --- | --- |
| `doc-101` | Acme | An | An |
| `doc-102` | Acme | Binh | Binh |
| `doc-103` | Acme | Binh | An and Binh |
| `doc-501` | Beta | Dung | Dung |

When An calls:

- `GET /documents/doc-101` → may `ALLOW` if policy grants owners read access.
- `GET /documents/doc-102` → `DENY`, even within the same tenant.
- `GET /documents/doc-103` → may `ALLOW` via read ACL.
- `GET /documents/doc-501` → `DENY` due to tenant boundary, unless an explicitly authorized cross-tenant mechanism exists.

IDOR tests must exercise the cases above—not merely an unauthenticated account or a nonexistent ID.

## 4. IDOR does not happen only with sequential IDs

Many identifiers can act as direct object references:

| Reference Type | Example | Potential Consequence |
| --- | --- | --- |
| URL path ID | `/documents/102` | Reading/modifying another object |
| Query parameter | `/invoices?invoiceId=78` | Retrieving someone else's invoice |
| JSON body | `{"userId":"u-8","role":"ADMIN"}` | Modifying info or privileges of an unmanaged object |
| Header / tenant selector | `X-Tenant-Id: beta` | Crossing tenant scope if server trusts header |
| GraphQL argument | `document(id:"doc-102")` | Querying/mutating a forbidden object |
| Nested ID | `/projects/9/tasks/42` | Acting on a task in another project |
| File / object-store key | `/downloads/files/payroll-2026.csv` | Downloading private files |
| Job / batch ID | `/exports/job-778/result` | Viewing another user's export results |
| Slug or public key | `/teams/finance/settings` | Altering config simply by knowing the slug |
| UUID / ULID | `/documents/550e8400-...` | Still accessible if the ID leaks elsewhere |

**Random UUIDs do not replace authorization.** They may make guessing objects harder, yet IDs can still leak through links, logs, emails, referrers, search, or another API. If the server skips permission checks, knowing the exact ID suffices to exploit it.

Likewise, Base64-encoding, hashing IDs, or using hard-to-guess filenames does not turn a reference into proof of authorization. A signed URL can only represent authority within its **signed scope, expiration, and conditions**; revocation requirements and credential leakage must also be accounted for.

## 5. Distinguishing IDOR, BOLA, BFLA, and mass assignment

Related flaws with distinct failure points:

| Flaw | Key Characteristic | Example |
| --- | --- | --- |
| IDOR / BOLA | Missing permission check on a **specific object** | Viewer alters ID to read Binh's document |
| Broken Function Level Authorization (BFLA) | Missing check on who may invoke a **function** | Regular user calls admin endpoint `/admin/roles` |
| Broken Object Property Level Authorization (BOPLA) | Missing permission control on object **fields/properties** | Viewer can read the object but also sees `salary` |
| Mass assignment | Writing out-of-allowlist fields via auto-binding | Body containing `isAdmin=true` is bound to entity |
| Authentication flaw | Broken identity/credential verification | Server accepts forged or expired tokens |

One endpoint can contain multiple flaws simultaneously. For example, a user calls `PATCH /employees/102` despite not managing employee `102` (IDOR), while the payload includes `salary` and `isAdmin` that the ORM writes directly (mass assignment/BOPLA).

Therefore, patching by checking `role=EDITOR` is insufficient. You must check the action on the **specific resource ID**, restrict modifiable fields, and enforce tenant scope.

## 6. Dimensions of unauthorized access

### Horizontal privilege escalation

Two users hold comparable privilege tiers, yet one accesses the other's private objects. For instance, An holds `document.read` yet must not read Binh's personal document.

### Vertical privilege escalation

A lower-privileged user leverages IDs or API paths to operate on admin-only objects or privileges. For example, a viewer knows an admin's `userId` and sends `PATCH /users/admin-1/roles` to alter roles, or edits a document requiring `document.delete`.

### Cross-tenant access

An account in Acme changes `tenantId` or a resource ID to read Beta's data. This is a critical risk in multi-tenant SaaS and cannot be fixed by a role named `ADMIN` if that role is tenant-scoped.

### Access across relationships

A user can view project A but lacks rights to tasks in project B. If the server checks `projectId` in the URL yet looks up `taskId` globally across the tasks table, the user can access tasks outside the approved project.

These dimensions are not mutually exclusive. A single request can simultaneously cross tenants and bypass object-level or function-level checks.

## 7. Resource identity and trust boundaries

The client may supply an ID to **request** access, but the server must resolve the object and evaluate permissions against trustworthy facts.

~~~text
Untrusted request input:
  requestedDocumentId = "doc-102"
  requestedTenantId   = "tenant-acme"

Verified server context:
  authenticatedSubjectId = "user-An"
  activeMemberships      = lookupIAM(user-An)
  resolvedDocument       = lookupScopedDocument("doc-102")
  resourceTenant         = resolvedDocument.tenant_id
  owner/ACL/classification = database/PIP
~~~

Never trust fields like `ownerId`, `tenantId`, `isAdmin`, `role`, `canEdit`, or `acl` in the body as proof of authority. If a client sends `resource.ownerId=user-An` to "prove" ownership, the server must ignore it or check against the true record.

Distinguish between:

- `requested_resource_id`: user-supplied reference, potentially forged or nonexistent.
- `resolved_resource_id`: ID verified against an authoritative data source.
- `effective_tenant_id`: tenant verified via membership/session.
- `resource_tenant_id`: the resource's actual tenant, not a request parameter.
- `resource_acl_version` or `authz_revision`: metadata indicating whether cached decisions remain fresh.

Field names reflecting trust boundaries keep code, logs, and tests from confusing client inputs with authoritative permission attributes.

## 8. Object-level policies: owner, ACL, RBAC, ABAC, tenant

A predicate for reading a document might look like:

~~~text
canReadDocument(subject, document, context) =
    authenticated(subject)
    AND subject.account_state == ACTIVE
    AND activeMember(subject, document.tenant_id)
    AND resourceVisibleInVerifiedTenant(document, context)
    AND (
        hasPermission(subject, "document.read")
        OR isOwner(subject, document)
        OR hasGrant(subject, document, "read")
    )
    AND clearanceSufficient(subject, document)
    AND policyConditionsSatisfied(context)
~~~

This is an illustrative business choice: owner or ACL can grant read access in place of a role permission. If policy mandates that **everyone** hold `document.read` in RBAC, place that permission as a mandatory `AND` outside the `OR` group.

Key principles:

- **Role** defines functional rights, but does not grant access to every object of that type when objects have individual ACLs.
- **Owner** must not bypass tenant, account state, or classification checks.
- **ACL** must be loaded from the object or current permission store, never supplied by the client.
- **ABAC** may inspect classification, department, share expiration, workflow status, or session assurance level.
- **Tenant** is a mandatory boundary for regular users and tenant admins; special cross-tenant access requires dedicated scope, expiration, approval, and audit.
- **Default deny:** without an explicit `ALLOW` path, grant nothing.

Conditions must be evaluated with exact data types and semantics; never match roles by substring or use `OR` logic that accidentally bypasses tenant checks.

## 9. Fixing at the API: authenticate and verify the exact object

A safer handler can execute as follows:

1. Verify token/session and obtain `subjectId` from a trusted source.
2. Verify membership in the active tenant.
3. Resolve the object **within tenant scope** where the data model permits.
4. Check the action on the resolved object via policy.
5. Return only a DTO containing permitted fields; never serialize the raw entity.
6. Emit required audit events without tokens/sensitive contents.

~~~ts
// TypeScript pseudocode: interfaces depend on the actual framework.
async function getDocument(
  ctx: VerifiedRequestContext,
  documentId: string
): Promise<DocumentReadDTO> {
  // This tenant must be server-verified via membership/session.
  const doc = await documentRepo.findInTenant({
    documentId,
    tenantId: ctx.verifiedTenantId
  });

  if (!doc) {
    // Use the same error policy for nonexistent or undisclosed objects.
    throw publicError(404, "RESOURCE_NOT_FOUND");
  }

  const decision = await policy.authorize({
    subject: ctx.subject,
    action: "document.read",
    resource: doc,
    context: {
      verifiedTenantId: ctx.verifiedTenantId,
      sessionAssurance: ctx.sessionAssurance
    }
  });

  if (decision.kind === "ERROR") {
    throw publicError(503, "AUTHORIZATION_UNAVAILABLE");
  }

  if (decision.kind !== "ALLOW") {
    // 404 conceals existence if that is the governing policy.
    throw publicError(404, "RESOURCE_NOT_FOUND");
  }

  return documentPresenter.toAuthorizedReadDTO(doc, ctx);
}
~~~

**Note:** `findInTenant` restricts only tenant; it does not replace owner/ACL, permission, or classification rules. Moreover, `documentPresenter` must filter fields per individual permission; object-level `ALLOW` does not permit returning every internal field.

If global/support admins are allowed to access multiple tenants, use a **dedicated decision path** permitted by policy instead of turning `verifiedTenantId` into a wildcard via a request parameter.

## 10. Repository scoping, permission-filtered queries, and SQL

Reduce IDOR risk by pushing tenant/object scope constraints down to data queries where appropriate:

~~~sql
-- Simple example: document must belong to the verified tenant.
SELECT id, tenant_id, owner_id, classification_rank, state
FROM documents
WHERE id = :document_id
  AND tenant_id = :verified_tenant_id;
~~~

This query does **not** verify full document read rights. It must be paired with membership checks and subject, ACL, classification, and status rules at the PEP/PDP or in queries with complete predicates.

Example owner-only read model:

~~~sql
SELECT d.id, d.tenant_id, d.title
FROM documents AS d
JOIN tenant_memberships AS m
  ON m.tenant_id = d.tenant_id
 AND m.user_id = :verified_subject_id
 AND m.status = 'ACTIVE'
WHERE d.id = :document_id
  AND d.tenant_id = :verified_tenant_id
  AND d.owner_id = :verified_subject_id;
~~~

SQL here encodes **a specific policy**. If the system permits ACL or role-based access, an owner-only query will falsely deny shared data. Design matching predicates rather than arbitrarily adding `OR true`/wildcards.

Some databases offer Row-Level Security (RLS) to enforce constraints inside the DB. RLS can serve as an **additional defense layer**, yet you must still govern connection context, session pooling, database roles, admin queries, bypass paths, and action-specific rights. Never assume "enabling RLS eliminates IDOR".

## 11. Nested routes: parent–child relationships must be verified

Consider:

~~~http
GET /api/projects/9/tasks/42
~~~

If the server verifies access to project `9` yet fetches `taskId=42` from a global tasks table, the caller can substitute a task ID belonging to another project:

~~~ts
// INSECURE: task may not belong to the checked project.
const project = await projects.findById(projectId);
await assertCanReadProject(subject, project);
const task = await tasks.findById(taskId);
return task;
~~~

The proper approach verifies both **the relationship** and permissions on the task:

~~~ts
const project = await projects.findInTenant(
  projectId, ctx.verifiedTenantId
);
if (!project) throw publicError(404, "NOT_FOUND");

const task = await tasks.findByProject({
  projectId: project.id,
  taskId
});
if (!task) throw publicError(404, "NOT_FOUND");

const decision = await policy.authorize({
  subject: ctx.subject,
  action: "task.read",
  resource: task,
  context: { parentProject: project }
});
if (decision.kind !== "ALLOW") throw safeAuthzError(decision);

return toTaskReadDTO(task);
~~~

If policy permits reading tasks only when allowed to read the parent project, enforce that condition within `task.read` or via an unbypassable guard. Never assume all tasks in a project share identical permissions if tasks carry individual ACLs.

The same applies to `/organizations/:orgId/users/:userId`, `/accounts/:accountId/transactions/:id`, and `/documents/:documentId/comments/:id`: child IDs must be bound to the verified parent.

## 12. Write-path IDOR is even more dangerous than reads

IDOR does not merely leak data. A request can modify or delete resources the subject does not own:

~~~http
PATCH /api/documents/doc-102
Content-Type: application/json

{ "title": "New Title" }
~~~

The server must check **`document.update` on `doc-102`**, never reusing `document.read` or merely checking a generic `EDITOR` role.

For sensitive operations:

- `PATCH/PUT`: check permissions on both object and **modified fields**, preventing mass assignment.
- `DELETE`: check `document.delete`; read/edit access does not imply delete rights.
- `POST .../approve`: check action, transaction state, limits, and creator–approver separation.
- `POST .../transfer`: check source resource, target resource, tenant relationships, and transaction rights.
- `PATCH .../owner`: ownership/assignment transfer permissions generally differ from `document.update`.
- `POST .../share`: caller must be authorized to grant ACLs and only within their own privilege ceiling.

Write paths also face **TOCTOU**: permissions or object states can change between PEP evaluation and database commit. For high-risk operations, use transactions, optimistic version checks, appropriate locking, and re-verify permissions/state right before side effects per policy.

## 13. Batch, bulk updates, and exports also require per-resource checks

Suppose an endpoint receives:

~~~json
{
  "documentIds": ["doc-101", "doc-103", "doc-501"]
}
~~~

An is allowed to read the first two Acme documents but has no permission on the last Beta document. Checking only whether An holds `document.export` in Acme and exporting all three IDs is IDOR via batch.

Two valid handling strategies:

| Strategy | Behavior | Security Requirement |
| --- | --- | --- |
| All-or-nothing | Reject entire batch if any ID is unauthorized | Produce no side effects before checking all items |
| Partial success | Process only permitted resources | Responses must not leak forbidden IDs, counts, or metadata beyond policy |

If partial results are allowed, every count, item status, and error message must obey existence-concealment policies. Never return `"doc-501 exists but belongs to Beta"` to an Acme user.

For asynchronous exports:

1. Check permission to create the job and the scope of all input resources.
2. Persist requester, tenant, policy/revision, and protected manifest.
3. Have the worker re-evaluate permissions at execution time if policy requires; do not treat job IDs as indefinite permits.
4. Ensure the download endpoint checks subject authority over **that exact job and file** or uses properly bounded capabilities.
5. Audit job creation, execution, and file download, including denied attempts.

**Job IDs are object IDs too.** `GET /exports/:jobId/result` can suffer from IDOR even when source data was carefully checked.

## 14. Search, pagination, and counts can cause indirect leaks

An API may guard `GET /documents/:id` yet overlook:

~~~http
GET /api/documents?tenantId=beta
GET /api/search?q=budget
GET /api/documents?ownerId=user-Binh
~~~

If query filters rely solely on client parameters, callers can retrieve unauthorized object lists or infer existence from counts/facets.

Secure design:

- Bind search/list queries to authoritative tenant and resource scopes at the query layer.
- Apply security trimming to **every result**, not merely the right to invoke search.
- Compute totals, facets, suggestions, and snippets strictly over the permitted resource set.
- Cursors/page tokens should not embed unprotected secret IDs or metadata; re-check permissions appropriately on subsequent pages.
- Never treat `ownerId` in a query as proof the user may view that owner's list.
- For asynchronous search indexes, permissions may be revoked before the index updates; enforce freshness and re-check controls.

An important case: a user receives no body for a Beta document yet sees `total=1` when searching for a distinctive ID, confirming the document exists. That is **information disclosure**, even with an empty item payload.

## 15. File access and signed URLs

Attachments often involve multiple identifiers: document ID, attachment ID, storage key, export ID, and signed URL. An endpoint might authorize the parent document yet use a request-supplied attachment key to serve arbitrary files.

Flawed example:

~~~ts
// INSECURE EXAMPLE
await assertCanReadDocument(ctx.subject, documentId);
return storage.download(req.query.objectKey);
~~~

`objectKey` can point to a file outside the checked document. The right approach resolves **the attachment belonging to that document** on the server and checks permissions on the related resource:

~~~text
document = findAuthorizedDocument(subject, documentId)
attachment = findAttachmentByDocument(document.id, attachmentId)
check attachment/download policy
download(attachment.trustedStorageKey)
~~~

Never construct storage paths by concatenating unvalidated raw input; preventing path traversal and IDOR are distinct defensive layers that can compound into an incident if neglected.

Signed URLs grant **capability-based access**. Before issuing a link, verify permissions on the resource, constrain object, HTTP method, and lifetime; establish a revocation strategy if roles/ACLs change before expiry. Never log raw signed URLs, as they can be replayed like credentials.

## 16. GraphQL, gRPC, and internal APIs still need object authorization

In GraphQL:

~~~graphql
query {
  document(id: "doc-102") {
    id
    title
  }
}
~~~

The resolver must verify permissions on the resolved document. If the `updateDocument(id: "doc-102")` mutation delegates to another service, check `document.update` rather than mistakenly reusing read rights.

GraphQL also involves:

- Aliases and fragments accessing the same resource through multiple paths.
- Nested resolvers such as `user(id) { documents { ... } }`.
- Base64-encoded node/global IDs that remain object references.
- DataLoader/caches shared across subjects if keys lack scope.
- Field-level authorization and nested relationship requirements.

For gRPC, workers, message queues, and internal APIs, never assume "only backend services call this, so no permission checks are needed". Service-to-service authentication proves service identity; you must still determine whom the service acts for, what action is delegated, and on which object and tenant.

Never trust `userId` or `tenantId` in messages without verifying origin and delegation mechanisms. A background job triggered by An must not inherit worker root rights to bypass An's permissions.

## 17. 401, 403, 404 responses and concealing existence

Responses must distinguish **unauthenticated** from **authenticated but unauthorized**:

| Situation | Typical Response | Rationale |
| --- | --- | --- |
| Missing or invalid session/token | `401` | Authentication failure |
| Authenticated, lacking rights on a known/disclosed object | `403` | Authorization `DENY` |
| Object does not exist | `404` | No resource |
| Object exists, but user may not learn it exists | `404` per disclosure policy | Prevent enumeration |
| Mandatory PDP/PIP unavailable | Appropriate `503`/`5xx` | `ERROR`, fail closed; never use stale `ALLOW` |

Example when concealment applies:

~~~text
GET /documents/doc-not-exist -> 404 RESOURCE_NOT_FOUND
GET /documents/doc-private   -> 404 RESOURCE_NOT_FOUND
~~~

Avoid external messages like `"You are not the owner of Beta's document"` or `"Only ADMIN role can read document 102"` when the existence of the document or tenant is confidential.

**Consistency extends beyond status codes:** bodies, headers, redirects, search metadata, CDN behavior, and obvious side channels can also leak existence. Identical timing cannot always be guaranteed, yet unnecessary distinguishable differences should be avoided.

Internal logs may distinguish `NOT_FOUND` from `DENY_CONCEALED` for investigation, under strict audit access controls and without logging raw documents or tokens.

## 18. PEP, PDP, PIP, and enforcement placement

A common architecture consists of:

- **PEP – Policy Enforcement Point:** intercepts requests and enforces allow/deny before reading/returning/mutating data.
- **PDP – Policy Decision Point:** evaluates `authorize(subject, action, resource, context)`.
- **PIP – Policy Information Point:** supplies roles, memberships, ACLs, owner, classification, tenant, and policy state.
- **PAP / policy management:** administers, tests, reviews, versions, and publishes policies.

~~~mermaid
flowchart TD
  A[Request with resource ID] --> B[Authentication and verified context]
  B --> C[Resolve resource within tenant/scope]
  C --> D[PIP supplies object attributes, membership, ACL]
  D --> E[PDP evaluates action on exact object]
  E --> F{Decision}
  F -- ALLOW --> G[PEP returns DTO or executes action]
  F -- DENY --> H[PEP halts, returns safe error]
  F -- ERROR --> I[PEP fails closed]
  G --> J[Audit outcome]
  H --> J
  I --> J
~~~

A separate PDP microservice is not mandatory. An in-process policy library still serves as a PDP provided the contract is consistently enforced. The key is **no path bypasses the PEP**, including batches, exports, admin tools, repositories, streams, and workers.

If middleware only checks `document.read` on the route while the handler subsequently fetches a different attachment by ID, an enforcement check is needed where the attachment is accessed. Authorizing too early before resolving the object can also fail because true tenant/owner/ACL values are unknown.

## 19. Defense in depth: database, cache, and storage

Access control should not depend on a single layer.

| Layer | Control | Misconception to avoid |
| --- | --- | --- |
| API middleware | Authenticate subject and coarse action | Does not replace object-level authorization |
| Service/PEP | Policy decision on actual resource | Never reuse decisions from another object |
| Repository/ORM | Tenant-scoped queries, owner/ACL filters | Tenant match alone does not grant all object rights |
| Database RLS | DB-level access constraints by context | Must govern connection context and bypass paths |
| Cache | Keys scoped by subject/action/resource/tenant/revision | TTL does not guarantee immediate revocation |
| Object storage | Resolve trusted storage keys and download rights | Hard-to-guess keys or signed URLs do not always revoke instantly |
| Audit/monitoring | Record attempts, denies, and policy versions | Do not log secrets or leak forbidden tenants/resources |

**Decision caches** must distinguish `doc-101` from `doc-102`, Acme from Beta, `read` from `delete`, and the role/ACL/policy revision used. If a cache keys only on `userId + action`, an `ALLOW` for `doc-101` could wrongly authorize `doc-102`.

**Response caches/CDNs** must isolate by user/tenant/permitted scope or avoid caching private data in shared layers. After permission revocation, stale cached files or search results must not continue being served beyond the product's consistency SLA.

## 20. Superficial fixes that do not cure IDOR

| Insufficient Measure | Why it is insufficient |
| --- | --- |
| Replacing numeric IDs with UUIDs | IDs can still leak; server still lacks permission checks |
| Base64-encoding IDs | Anyone can decode them |
| Hiding links and Delete buttons on the frontend | APIs can still be called directly |
| Using `POST` instead of `GET` | HTTP method is not an authorization mechanism |
| Checking that the user is logged in | Does not decide permissions on the specific object |
| Checking only `EDITOR` role | Role proves neither ownership/ACL nor tenant |
| Comparing owner ID from request body | Client can self-assert owner |
| Checking parent permission without binding child | Child ID may belong to a different parent |
| Returning `404` after executing the update | Response does not undo unauthorized side effects |
| Adding rate limits | Slows ID enumeration, does not stop a single unauthorized access |
| Caching `ALLOW` for an entire resource type | Rights on one object do not transfer to another |

UUIDs, rate limits, enumeration detection, and security logging remain useful **supporting layers**, yet the core requirement is **server-side authorization on the actual resource**.

## 21. Auditing and monitoring for IDOR

Events should be logged at an appropriate level:

- Authenticated subject, actor type (user/service), action.
- Resource type and safe reference or unverified attempted reference.
- Verified effective tenant, and resource tenant where permissible in logs.
- Decision `ALLOW`/`DENY`/`ERROR`, internal reason code, policy version.
- Request ID, trace ID, timestamp, actual outcome.
- Fields aiding cross-tenant detection or repeated denied ID probes, without exposing document contents.

Example:

~~~json
{
  "event_type": "authorization.decision",
  "request_id": "req-9a1",
  "subject_ref": "user-pseudo-an",
  "action": "document.read",
  "resource": {
    "type": "document",
    "attempted_ref": "doc-pseudo-102",
    "scope": "object"
  },
  "effective_tenant_ref": "tenant-acme",
  "decision": "DENY",
  "reason_code": "OBJECT_READ_NOT_GRANTED",
  "policy_version": "v12",
  "response_status": 404,
  "outcome": "blocked"
}
~~~

`attempted_ref` in the example is pseudonymized. Never store raw tokens, cookies, signed URLs, document contents, or sensitive metadata in general logs. If an object was not resolved, do not log owner/tenant as established facts merely from client input.

Anomalies such as a subject probing many distinct IDs sequentially or triggering repeated cross-tenant `DENY`s warrant investigation, without automatically assuming malice: buggy clients, policy changes, or migrations can produce similar patterns.

## 22. Methodology for writing IDOR tests

A thorough test suite requires **at least two subjects and two objects** of the same type with different permissions. For SaaS, add **two tenants**. The goal is to verify that swapping IDs flips decisions as specified.

### Step 1: Build fixtures

~~~text
Tenant Acme:
  An (VIEWER, ACTIVE)
  Binh (EDITOR, ACTIVE)
  doc-101: owner=An, ACL=[An]
  doc-102: owner=Binh, ACL=[Binh]
  doc-103: owner=Binh, ACL=[An,Binh]

Tenant Beta:
  Dung (TENANT_ADMIN, ACTIVE)
  doc-501: owner=Dung, ACL=[Dung]

Other:
  doc-999: nonexistent
  service-job-1: Binh's export, not An's
~~~

### Step 2: Select comparison pairs

1. An reads `doc-101` (positive).
2. An reads `doc-102` (negative horizontal).
3. An reads `doc-103` (positive object grant).
4. An reads `doc-501` (negative cross-tenant).
5. An reads `doc-999` (not found, no existence inference).
6. An updates/deletes `doc-102` (negative write).
7. An downloads Binh's export file/job (negative indirect object).

### Step 3: Verify **no side effects**

For denied write requests, read the database back via a privileged test fixture and verify that object, ACL, owner, version, status, and audit outcome suffered no unauthorized changes. HTTP `403`/`404` alone does not prove no transaction committed.

### Step 4: Repeat across API paths

Test REST, GraphQL, bulk, search, file download, async jobs, admin workflows, and workers within realistic scope. Never assume fixing `GET` suffices.

## 23. TypeScript integration test example

Jest/Supertest-style pseudocode using hypothetical `apiAs` (builds requests with fixture subject credentials) and `adminFixture` (privileged test helper for state inspection).

~~~ts
describe("IDOR: document object access", () => {
  it("allows An to read a document she owns", async () => {
    const res = await apiAs("An").get("/api/documents/doc-101");
    expect(res.status).toBe(200);
    expect(res.body.id).toBe("doc-101");
  });

  it("denies An access to Binh's private document", async () => {
    const res = await apiAs("An").get("/api/documents/doc-102");
    expect([403, 404]).toContain(res.status);
    expect(JSON.stringify(res.body)).not.toContain("SECRET_DOC_102");
  });

  it("allows An to read explicitly shared document", async () => {
    const res = await apiAs("An").get("/api/documents/doc-103");
    expect(res.status).toBe(200);
  });

  it("does not cross tenant boundary", async () => {
    const res = await apiAs("An").get("/api/documents/doc-501");
    expect([403, 404]).toContain(res.status);
    expect(JSON.stringify(res.body)).not.toContain("SECRET_BETA");
  });

  it("does not update another user's document", async () => {
    const before = await adminFixture.readDocument("doc-102");
    const res = await apiAs("An")
      .patch("/api/documents/doc-102")
      .send({ title: "Unauthorized edit" });

    expect([403, 404]).toContain(res.status);

    const after = await adminFixture.readDocument("doc-102");
    expect(after.title).toBe(before.title);
    expect(after.version).toBe(before.version);
  });
});
~~~

In production tests, assert the exact status defined by the **contract**, rather than accepting both `403` and `404` once policy mandates one. `[403,404]` here merely illustrates that disclosure policies may differ.

Tests should also assert responses do not expose resource IDs or owners of other tenants in headers, error bodies, caches, or client-returned traces.

## 24. Negative test matrix by action and scope

| Case | Varied Condition | Expectation |
| --- | --- | --- |
| User reads own object | Valid subject and resource | `ALLOW` if policy grants |
| User reads private object of same-role peer | Swap object ID only | `DENY` |
| User reads object with shared ACL | ACL includes user | `ALLOW` if all other guards pass |
| User reads object in another tenant | Swap resource ID to Beta | `DENY`, no metadata leak |
| User sends forged tenant header | `X-Tenant-Id` mismatches membership | Must not change verified effective tenant |
| User self-asserts owner in body | `ownerId` = self | Must not alter authorization |
| Viewer calls `DELETE` on another's object | Change method/action | `DENY`, no side effects |
| Editor can read but not delete | Action `read` → `delete` | `DENY` |
| User swaps task ID in nested route | Child outside parent | `DENY`/`404` |
| User fetches attachment of another document | Swap attachment ID or storage key | `DENY` |
| User downloads another's export job | Swap job ID | `DENY` |
| Batch includes an ID from another tenant | Add forbidden object to list | Reject or process only permitted items per policy |
| Search query targets another owner | Client-supplied `ownerId`/filter | No forbidden hits, snippets, facets, or counts |
| GraphQL query/mutation with different ID | Change `id` argument | Accurate object-level decision |
| Account suspended while still knowing ID | Account state changes | `DENY` |
| Tenant membership revoked | Token still unexpired | New permissions take effect per requirement |
| ACL revoked | Cached `ALLOW` still exists | Do not continue serving stale `ALLOW` |
| Resource changes owner/tenant | ID unchanged | Re-evaluate permissions against updated resource |
| PDP timeout | No trustworthy decision | Fail closed, never reuse stale `ALLOW` beyond policy |
| Worker runs An's job after revocation | Execution time differs from request time | Re-check per consistency model |
| Race between authorize and update | Resource/ACL changes before commit | Do not commit against revoked rights |
| Query for nonexistent ID | Change ID only | No data or stack trace leak |

Write/batch cases must verify **post-request data state**, not just status codes. Read cases must inspect response bodies, field-level disclosure, headers, search, exports, and caching channels.

## 25. Property-based, metamorphic, and mutation testing

Beyond static fixtures, test **invariants**:

~~~text
for each authenticated subject:
  for each action:
    for each resource:
      if NOT authorize(subject, action, resource, context):
        assert apiDoesNotExposeOrMutate(resource)

assert tenantMismatchAndNoExplicitCrossTenantGrant -> DENY
assert unknownResource -> NoSensitiveMetadataExposed
assert readPermissionDoesNotImplyDeletePermission
assert ownerOrRoleAloneDoesNotBypassMandatoryTenantGuard
assert deniedMutation -> persistedStateUnchanged
assert policyError -> noSensitiveSideEffect
~~~

**Property-based testing:** generate combinations of user, tenant, role, ACL, action, and resource ID to uncover gaps. Save failing seeds for reproducibility.

**Metamorphic testing:** keep the request identical, changing a single factor:

- From `doc-101` owned by An to `doc-102` owned by Binh → `ALLOW` flips to `DENY`.
- From `doc-102` without ACL to `doc-103` with ACL → `DENY` may flip to `ALLOW`.
- Keep resource, revoke ACL → `ALLOW` flips to `DENY`.
- Keep subject, change resource tenant → must `DENY` unless explicitly granted cross-tenant policy.
- Keep document, change action `read` to `delete` → decision changes per permission.

**Mutation testing:** temporarily weaken code in a test environment (remove tenant predicate, remove ACL check, swap `AND` to `OR`, omit parent/child check) and verify the test suite catches it by failing. Never alter real production permissions to perform this technique.

## 26. Common misconceptions in remediation and testing

### Misconception 1: "The endpoint returns 404, so there is no IDOR"

A handler could execute the update and then return `404` when unauthorized. Inspect **actual side effects**. For `GET`, a `404` on one request does not prove file download or search paths are protected.

### Misconception 2: "Comparing `owner_id` is always enough"

Documents may have shared ACLs, scoped admin roles, workflows, or parent–child relationships. A rigid owner check can cause false denials, while dropping owner checks in favor of role checks opens access. Policy must define all `ALLOW` paths explicitly.

### Misconception 3: "Checking tenant is enough"

Two users within the same tenant can hold private documents. Tenant checks are a vital guard, not a substitute for ACLs or object-level authorization.

### Misconception 4: "Random IDs provide complete protection"

IDs can appear in links, logs, metadata, or shared documents. Object-level checks are required on every request.

### Misconception 5: "Function-level middleware handled it"

`requireRole("EDITOR")` middleware verifies role, not whether the user matches a **specific object**. You need a PEP in service/handler/repository depending on architecture.

### Misconception 6: "Internal services don't need checks"

A worker running with powerful credentials can process user-supplied IDs without verifying delegated rights. Internal paths can still become unauthorized access vectors.

### Misconception 7: "Only GET has IDOR"

`PATCH`, `DELETE`, export, share, approve, bulk, and job results typically carry greater impact. Cover all actions and derived channels.

## 27. Code review checklist for IDOR prevention

When reviewing an endpoint accepting an object ID, verify:

1. Where does the ID come from: path, query, body, GraphQL argument, file key, or job ID?
2. Is the subject authenticated from a verified token/session rather than client input?
3. Is the tenant verified from membership/resource rather than solely from headers?
4. Is the object resolved within valid scope, and are child IDs bound to their parent?
5. Does the checked action match `read`/`update`/`delete`/`share`/`export` rather than reusing `ALLOW` from another action?
6. Does policy handle owner, ACL, role, group, ABAC, and state as required?
7. When no `ALLOW` rule matches or the PDP fails, does processing halt?
8. Do responses apply DTO field filtering, leaking no data via nested JSON/search/aggregates?
9. Are file/download/export/batch/queue/internal entry points protected?
10. Do any decision/response caches omit subject, tenant, action, resource, or revision?
11. Are permissions re-verified before commit for sensitive actions if ACL/state can change?
12. Are there negative integration tests with different users, objects, tenants, and recently revoked rights?
13. Are `DENY`/`ERROR` audits safe, with anomaly metrics and investigation workflows?
14. Is log read access restricted so audits do not become an object-ID leakage channel?

**Review anchor:** looking at every point where a service returns or mutates an object, can you point out **where** and **from what facts** the system proves the subject has authority over **that exact object**?

## 28. Hands-on exercise: locking down IDOR access paths

A multi-tenant document app has:

~~~text
Tenants: Acme, Beta
Users:
  An   - Acme VIEWER
  Binh - Acme EDITOR
  Dung - Beta TENANT_ADMIN

Documents:
  doc-101 - Acme, owner=An, private
  doc-102 - Acme, owner=Binh, private
  doc-103 - Acme, owner=Binh, shared to An (read only)
  doc-501 - Beta, owner=Dung, private

Endpoints:
  GET    /documents/:id
  PATCH  /documents/:id
  DELETE /documents/:id
  GET    /documents/:id/attachments/:attachmentId
  POST   /documents/export
  GET    /exports/:jobId/result
~~~

**Practice tasks:**

1. Write `authorize(subject, action, resource, context)` policies for `document.read`, `update`, `delete`, `attachment.download`, and `document.export`.
2. Enforce tenant guard and active membership; read ACL must not imply update/delete rights.
3. Update repository queries to bind tenant and parent–child relationships properly without skipping object-level PEPs.
4. Create DTOs exporting only allowed fields; do not return storage keys or internal ACLs without authorization.
5. Add tests verifying An reads `doc-101`, is denied `doc-102`, reads `doc-103` via share, and is blocked from `doc-501`.
6. Add negative tests for `PATCH`/`DELETE` `doc-102`, downloading an attachment from a different document, and exporting with `doc-501`'s ID; assert zero side effects.
7. Simulate `doc-103`'s ACL being revoked while cache still holds `ALLOW`, ensuring new requests do not use stale rights beyond consistency guarantees.
8. Verify `403`/`404` responses, search/counts, export jobs, and audits leak no forbidden data.
9. Test concurrency: permissions change between authorize and commit on a write operation.
10. Explain why replacing `doc-101` with a UUID does not substitute for any of these checks.

### Self-check questions

- Can an authenticated user swap an ID to read another user's object?
- Is a tenant admin accidentally treated as a global admin?
- Does the `EDITOR` role inadvertently permit editing all tenant documents regardless of owner/ACL?
- Are nested IDs and attachment IDs verified against their parent relationships?
- Do export jobs, signed URLs, search, batches, and internal workers have any PEP bypass paths?
- Is read access on an object mistakenly reused for deletion or privilege grants?
- When policy errors occur, do responses fall back to stale cached `ALLOW`s?
- Do tests read the database back to confirm a `DENY` request produced no side effects?

**Takeaway:** **IDOR is not an ID-formatting bug; it is a failure to enforce authorization on the referenced object.** To prevent it, authenticate the subject, verify tenant and resource relationships, evaluate the exact action–resource–context on the server, and deny by default without authorization. Never rely on unguessable IDs, the frontend, or broad roles. Tests must prove that swapping an ID to an unauthorized object leaks no data, mutates no state, and crosses no tenant boundaries.

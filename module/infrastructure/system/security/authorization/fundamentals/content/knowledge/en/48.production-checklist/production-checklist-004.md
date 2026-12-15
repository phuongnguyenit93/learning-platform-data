# Server-Side Enforcement: Production Checklist for Authorization

A system may display the right buttons by role, hide admin menus, lock out inappropriate screens, and even have login-checking middleware. Yet if a user can send a direct request to the API and operate on an unauthorized resource, then **authorization is still not safely enforced**.

**Server-side enforcement** means that **every protected operation must be authorized by a trusted server-side component before executing or returning data**, even when the request bypasses the UI, enters via an alternate processing path, uses a valid token, or comes from an internal service. Decisions must rely on **verified subject, action, resource, and context**, apply the current policy, and **deny by default** when insufficient information exists to permit.

This lesson belongs to the **Production Checklist** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. The goal is to turn knowledge of RBAC, ABAC, object-level authorization, tenant isolation, policy management, auditing, and access testing into **verifiable pre-production criteria**. Upon completing the checklist, the deployment team must be able to answer: *“Where was enforcement checked, with what data, does it cover all call paths, and what evidence proves unauthorized actions are denied?”*

## 1. “UI Authorization Checks” Differ from “Server-Side Enforcement”

The UI may use user state to optimize user experience:

~~~ts
// Frontend: only decides button visibility, creates no security boundary.
const canShowDeleteButton = currentUser.roles.includes("admin");
~~~

An attacker does not need that button. They can use an HTTP client to send:

~~~http
DELETE /api/tenants/tenant-b/documents/doc-77
Authorization: Bearer <access-token>
~~~

If the server only checks that the token is valid without checking **whether the principal has `document:delete` permission on `doc-77` belonging to `tenant-b`**, the request can delete the document without authorization.

| Measure | Useful For | Sufficient as an Authorization Boundary? |
| --- | --- | --- |
| Hide buttons, disable inputs, guard frontend routes | User experience | **No** |
| API gateway validates token | Rejects unauthenticated requests at entry | **No**, if action/resource/tenant are not checked |
| Frontend sends `X-Role`, `isAdmin`, or `tenantId` | Passing display/request parameters | **No**, client can modify them |
| Server verifies credential, loads entitlements, and checks policy at execution point | Actual action authorization | **Yes**, when covering all paths and conditions properly |
| Properly configured database row-level security (RLS) | Adds a barrier at the data layer | **An additional layer**, requires managing DB identity/tenant/session and bypass paths |

Successful login only answers **who is calling**. Authorization answers **which action that principal may perform on which specific resource in the current tenant and context**. A valid, unexpired, properly signed JWT still does not by itself prove current permission on every resource.

## 2. Mandatory Invariants Before Going to Production

An authorization design is considered server-side enforced when all of the following invariants can be proven:

1. **Complete mediation:** Every execution path of a protected operation passes through a *Policy Enforcement Point* (PEP); not just the “main” routes.
2. **Verified principal:** Identity comes from a token/session verified by issuer, audience, signature/session, expiration, and applicable conditions; never take identity/role from client-supplied headers.
3. **Server-owned action:** The action to check is determined by the server-side handler/service, e.g., `document:update`, `report:export`, `membership:assign-role`; clients must not be able to rename an action to a lower-privilege one.
4. **Trustworthy resource:** The server loads the resource from a controlled source using checked keys and tenants; client-supplied `resource.ownerId` or `tenantId` is never treated as proof of ownership.
5. **Complete policy:** Decisions apply the proper RBAC/ABAC, object-level permissions, membership, tenant, context, and defined explicit deny/allow rules.
6. **Default deny / fail closed:** With no matching policy or when unable to evaluate permission, the operation is not executed.
7. **Check before effect:** Permissions are checked before disclosing data or producing side effects. For write operations, mutation conditions must be protected by transactions, conditional updates, or appropriate concurrency controls.
8. **Consistent paths:** REST, GraphQL, RPC, service-to-service, batches, queues, scheduled jobs, search, and exports enforce equivalent policies at appropriate execution points.
9. **Revocation semantics:** When roles, memberships, ACLs, policies, or resource states change, caches/versions/credentials are handled within committed revocation latency bounds.
10. **Observable evidence:** Negative tests, safe logs/audits, and real execution evidence exist for Deny decisions, especially cross-tenant access and BOLA/IDOR.

If any invariant lacks evidence, the appropriate status is **not eligible to be marked “server-side enforced”**, even if UI tests succeed.

## 3. Architecture: PEP, PDP, PIP, and Policy Sources

A clear organizational structure:

- **PEP (Policy Enforcement Point):** Component that blocks execution without an Allow, placed at the API/service or a trusted execution layer, mandatory for protected paths.
- **PDP (Policy Decision Point):** Component that evaluates policy to return Allow/Deny based on subject/action/resource/context.
- **PIP (Policy Information Point):** Source supplying attributes needed for decisions, such as membership, roles, ACLs, owner, document state, and tenant.
- **Policy administration/source:** Place where policies are managed with versioning, edit permissions, review, and auditing.

~~~mermaid
flowchart TD
    A["HTTP / GraphQL / RPC / job"] --> B["Entrypoint authenticates credential<br/>or receives trusted workload identity"]
    B --> C["PEP determines action, tenant, and resource"]
    C --> D["PIP: membership, roles,<br/>ACL, owner, state, context"]
    D --> E["PDP: evaluate policy<br/>subject + action + resource + context"]
    E --> F{"Allow?"}
    F -->|No, missing data, error| G["Deny / transient error<br/>create no side effects"]
    F -->|Yes| H["Query or mutation constrained by<br/>resource, tenant, and required conditions"]
    H --> I["Result within permitted scope"]
    E --> J["Audit decision and policy version"]
~~~

Components may live in the same process or be distributed. A gateway can serve as a PEP for route-level policies, but **cannot decide permissions per record without resource information**. In microservice architectures, the service handling data must still protect its own domain boundary; do not assume that because a request “came from the internal network” the caller is authorized to operate.

**Design point to address immediately:** If a new handler is added and someone forgets to call `authorize()`, does the system fail closed? You can use mandatory default framework guards, a shared service structure, a policy registry for every operation, and route-coverage tests. Never allow a route “with no policy declared” to be public by default.

## 4. Placing Checks in the Right Places: Controller, Service, and Repository

Permission checks can be layered, as long as they leave no bypass gaps:

| Layer | Responsibility | Risk If Used Alone |
| --- | --- | --- |
| Gateway/auth middleware | Verify credentials, general access limits, rate limits | Does not know which tenant/owner a record belongs to |
| Controller/route guard | Map action, check authenticated principal, normalize parameters | Other paths calling service directly can bypass guard |
| **Application/domain service** | Check entitlements, resource, context, and coordinate operations | Must ensure all callers go through protected entrypoints |
| Repository/database | Query filtering by tenant, owner, ACL; constrain mutations | SQL does not inherently know all workflow, MFA, or policy conditions |
| Database RLS (if applied) | Restrict data rows based on safely set DB context | Wrong session context, connection pool reuse, role bypass, or missing DB policy can open access |

A practical design typically **evaluates business policy in the service**, then **binds relevant permission conditions directly in the data query**. This reduces the gap between “authorized” and the actual read/write operation. Repeating identical checks at every layer is unnecessary, but each boundary must have clear responsibilities and be tested when invoked outside normal controller paths.

### 4.1. Bad Example: Checking Only Role, Not Object

~~~ts
// WRONG: the "editor" role does not prove permission to update every document.
async function updateDocumentBad(
  principal: { roles: string[] },
  documentId: string,
  changes: { title: string }
) {
  if (!principal.roles.includes("editor")) {
    throw new ForbiddenError();
  }
  return documentRepository.updateById(documentId, changes);
}
~~~

What is missing: whether the role belongs to the document's tenant, whether the principal still has membership, whether the document is locked, whether an ACL denies access, and whether the query is scoped to the right tenant. Adding a `tenantId` taken directly from the request into the query without verifying membership still does not solve the problem.

### 4.2. Better Example: Principal, Tenant, Resource, and Action

The following is **service-layer TypeScript pseudocode**; interfaces `identity`, `memberships`, `documents`, `policy` are application-provided components:

~~~ts
type Principal = {
  issuer: string;
  subject: string;
};

type UpdateDocumentCommand = {
  requestedTenantId: string; // From route, not yet proof of permission
  documentId: string;
  title: string;
  expectedVersion: number;
};

async function updateDocument(
  verifiedPrincipal: Principal,
  command: UpdateDocumentCommand
) {
  const { requestedTenantId, documentId } = command;

  const membership = await memberships.findActive({
    issuer: verifiedPrincipal.issuer,
    subject: verifiedPrincipal.subject,
    tenantId: requestedTenantId,
  });
  if (!membership) throw new ForbiddenError();

  const resource = await documents.findByIdAndTenant({
    id: documentId,
    tenantId: requestedTenantId,
  });
  if (!resource) throw new NotFoundError();

  const allowed = await policy.evaluate({
    principal: verifiedPrincipal,
    roles: membership.roles,
    action: "document:update", // Fixed by server from operation
    resource,
    context: {
      tenantId: requestedTenantId,
      membershipVersion: membership.version,
    },
  });
  if (allowed !== "allow") throw new ForbiddenError();

  // Mutation protects attributes prone to changing between check and write.
  // If policy also depends on dynamic owner/ACL/roles, a transaction or
  // consistency mechanism must cover those facts as required.
  const updated = await documents.updateIfUnchanged({
    id: documentId,
    tenantId: requestedTenantId,
    expectedVersion: command.expectedVersion,
    expectedPolicyVersion: resource.policyRelevantVersion,
    allowedCurrentState: "draft",
    title: command.title,
  });

  if (!updated) throw new ConflictError("Resource changed");
  return updated;
}
~~~

**Limitations of the example:** There is no token verification code here because the function only receives `verifiedPrincipal` from a trusted authentication layer. Checking membership, policy, and state constraints is illustrated, but to guarantee atomicity when roles or policies can be revoked concurrently, the application must choose an appropriate transaction, version check, or freshness policy. `updateIfUnchanged` is not a universal library API; it is a repository contract that must be implemented properly.

If `policy.evaluate()` throws an error, times out, or lacks data, the code must not default to `true`. The convention “only the string `allow` executes” helps preserve default deny.

## 5. Tenant Isolation Must Be Proven on the Server

In multi-tenant applications, a `tenantId` string appearing in the URL, subdomain, or header must be treated only as the **requested tenant**. The backend must verify:

1. Principal is authenticated with a valid credential.
2. Principal has matching membership/roles in the requested tenant.
3. Resource genuinely belongs to that tenant; in multi-table queries, every relevant JOIN preserves tenant scope.
4. Action and ABAC/object ACL conditions permit the operation on that resource.
5. All results, counts, aggregates, search hits, exports, and side effects are restricted strictly to the authorized set.

Example SQL reading a single document by ID:

~~~sql
SELECT d.id, d.title, d.tenant_id, d.owner_id, d.status
FROM documents AS d
WHERE d.id = :document_id
  AND d.tenant_id = :tenant_id;
~~~

Before querying, the server must check that the principal is authorized to use this `tenant_id` and read the specific document; an ACL predicate or equivalent PDP check can be pushed to the database to reduce round-trips. **`WHERE tenant_id` does not by itself prove the user has membership in that tenant.**

Example conditional write:

~~~sql
UPDATE documents
SET title = :new_title,
    version = version + 1
WHERE id = :document_id
  AND tenant_id = :tenant_id
  AND version = :expected_version
  AND status = 'draft'
RETURNING id, version;
~~~

The `UPDATE` statement binds tenant, version, and state at write time. This is **not the entirety of authorization**: role, ACL, owner, action, policy, and relevant context must be checked in the same design. If the update affects 0 rows, never report success; return an appropriate code without leaking resources belonging to another tenant.

### 5.1. Object-Level Authorization (BOLA/IDOR)

An endpoint `GET /api/documents/123` must check permission for **document 123**, not just “user has the viewer role”. Two documents in the same tenant can have different ACLs or owners. When checking only by role in the controller, swapping `123` for `124` can expose an unshared document.

To prove there is no BOLA:

- Create two records in the same tenant, only one of which is readable.
- Create another record in a different tenant with a valid ID.
- Send direct requests using the same user's credential, changing the exact resource ID in the URL/body.
- Confirm every out-of-scope record returns Deny or `404` per policy; do not merely check UI buttons.
- Repeat for update, delete, share, approve, export, download, and bulk operations.

Do not infer permission over **an entire set of documents** from an Allow decision for **one document**.

## 6. List of Execution Paths Requiring a PEP

An effective method is creating an **entrypoint inventory** and tracing paths to side effects or sensitive data:

| Execution Path | Server-Side Evidence Required |
| --- | --- |
| REST endpoints: `GET/POST/PATCH/DELETE` | Controller/service maps action, checks resource/tenant, and direct-call tests |
| GraphQL queries/mutations | Resolver/service checks permissions; aliases, batches, and nested fields do not bypass |
| Internal gRPC/RPC | Authenticated workload identity; authorization by caller, action/resource |
| WebSocket/subscription | Checks on connect, subscribe, and when scope changes / permissions are revoked per semantics |
| File upload/download | Checks owner, path, bucket/key, and signed URLs; no data leak via object storage/CDN |
| Search, list, autocomplete, count | Result set and metadata contain only resources caller is allowed to see |
| Report/export/batch | Checks dedicated export action; handles entire dataset and permission checkpoints |
| Background jobs, queue consumers | Checks producer/consumer identity, tenant context, action, and permissions at appropriate execution times |
| Scheduled/admin jobs | Dedicated machine identity and minimal scope, audit, and function limits |
| Webhooks/integrations | Verifies source/event, maps to appropriate subject or service permission |
| Cache/CDN/object store | Does not bypass policy via direct read paths outside the API |
| Admin/debug/legacy endpoints | Dedicated protection, inventory, removal of old bypass paths, or proper permission limits |

An “internal shortcut” can also be a vulnerability if external callers or other services can send messages directly. Do not use source IP, hostname, or internal headers as proof of permission unless it is a controlled, authenticated trust boundary.

### 6.1. Checking Indirect Operations Too

For example, a user is allowed to call `POST /reports/77/export`, and the backend creates a job and returns a job ID. You cannot conclude enforcement is complete if:

- The job worker accesses all tenants without scope.
- The status/result file API allows others to guess the job ID.
- Object storage issues signed URLs for another tenant's files.
- Permissions were revoked while the job is still pending and policy requires rechecking.

Authorization must cover **job creation, job execution, job status reading, and result downloading** depending on the business contract and revocation requirements.

## 7. Do Not Trust Client-Supplied Claims or Policy Context

The following inputs **must not independently create permissions**:

~~~http
X-User-Id: user-42
X-Role: superadmin
X-Tenant-Id: tenant-a
X-Action: document:read
~~~

A decoded but unverified JWT payload is also insufficient. Even a verified, unexpired access token with roles can carry stale permissions after membership revocation; a clear policy is needed for freshness, TTL, invalidation, or live permission lookup.

At a gateway → backend boundary, trust identity information emitted by the gateway only if:

- The gateway strips client-supplied headers that could collide with internal names.
- The backend cannot be reached directly outside the protected gateway path.
- The internal channel and gateway identity are authenticated/protected.
- The backend understands the trust source, validity window, and scope of the identity.
- Resource/tenant-level permissions are still evaluated when the backend processes the request.

If these conditions cannot be guaranteed, the backend must authenticate the request itself per an authoritative design. **Forged internal headers from clients** are a bypass point commonly missed when testing only through the UI.

## 8. RBAC, ABAC, and Missing Conditions

### 8.1. RBAC: Properly Scoped Roles

An `editor` role may grant `document:update`, but must come from the role assignment/membership of the right tenant. A person can be an editor in tenant A and a viewer in tenant B. Do not use a global `role = editor` to authorize all tenants when permissions are managed per tenant.

If role inheritance or action groups exist, resolve effective permissions properly. When a new action is added to a wildcarded group, legacy permissions can silently expand; review policies and write Deny tests for the new action.

### 8.2. ABAC: Current Resource and Context

Example report export policy:

~~~text
allow report:export if
  membership.active
  AND membership.tenant_id == report.tenant_id
  AND "analyst" in membership.roles
  AND report.state == "approved"
  AND principal.id != report.approved_by
  AND session.mfa_level >= required_mfa_level
~~~

Dropping one condition to optimize performance can turn a Deny into an Allow. Policy-affecting attributes must come from a trusted source, with freshness and attribute modification rights controlled. If a client sends `report.state = approved` in the body, the server must not use that value in place of the current record.

### 8.3. Explicit Deny and Default Deny

If the policy engine uses `deny-overrides`, a matching Deny policy must beat Allows. The system must not return Allow early upon seeing the first grant while ignoring other applicable Denies. Undefined actions, non-existent tenants, inactive principals, or resources missing required info must be rejected per the failure contract.

## 9. Decisions and Side Effects Must Be Consistent

A subtle bug is **TOCTOU**: checking permission at T1, while the resource attribute or membership changes at T2 before the write.

~~~text
T1: check document.state == "draft" -> Allow update
T2: manager sets document.state = "locked"
T3: old request still executes UPDATE because it only uses WHERE id = ?
~~~

Solutions depend on the system:

- Use transactions with appropriate isolation levels, row locking, or optimistic concurrency.
- Attach required tenant, state, version, and ACL conditions to atomic write statements.
- If permissions can be revoked concurrently and policy demands immediate blocking, define version synchronization or membership rechecks near commit time.
- For long-running upload/export tasks, define permission recheck checkpoints or define until what point a permission snapshot remains valid.
- Never allow side effects before receiving Allow. If authorization times out, roll back / do not commit per design.

No single SQL statement or middleware handles every case; document which policy facts must be synchronized and the revocation semantics committed to by the organization.

## 10. Caches and Remote Authorization Services: Fail Closed

Caching improves speed, but a bad cache key easily breaks tenant isolation:

~~~ts
// WRONG: one Allow applies to every resource/tenant.
const key = principal.subject + ":" + action;
~~~

A decision may depend on `issuer + subject + tenant + action + resource + ACL/owner/state + policyVersion + membershipVersion + context`. Even a complete cache key is insufficient if versions are read from a stale source or state mutations fail to trigger invalidation.

**Failure handling table:**

| Failure | Safe Behavior |
| --- | --- |
| PDP returns Deny | Do not execute action |
| No applicable policy | Default Deny |
| PDP timeout / unreachable | Deny or return transient error; do not default to Allow |
| Membership/ACL unavailable | Do not assume active membership; fail closed |
| Cache miss | Evaluate using authoritative source |
| Corrupted cache or invalid key/version | Discard result; re-evaluate or fail closed |
| Policy bundle signature fails verification | Do not use untrusted policy |
| Cache holds stale Allow after revoke | Invalidate or check version per revocation semantics |
| Mandatory logs/audit cannot be written | Per audit requirements; sensitive operations may need to be blocked |

Measure permission revocation latency limits. If `membership:assign-role` must be blocked immediately upon revocation, allowing a cached Allow for another five minutes is wrong regardless of cache hit rate. If the system accepts a bounded window for lower-risk permissions, that window must be published, tested, and reflected in the risk decision.

## 11. HTTP Status Codes and Protecting Error Information

Distinguish situations:

| Situation | Common Status | Notes |
| --- | --- | --- |
| Missing or invalid credential | `401 Unauthorized` | Do not disclose tokens/keys/internal verification details |
| Authenticated but action/resource denied by policy | `403 Forbidden` | Do not expose sensitive ACLs, owner, or policies |
| Resource does not exist or existence should be hidden | `404 Not Found` | Keep consistent to prevent cross-tenant ID enumeration |
| Resource version/state changed during write | `409 Conflict` or suitable code | Do not cause side effects violating conditions |
| Unable to check permission due to PDP/policy store failure | `503 Service Unavailable` or suitable transient error | Fail closed: do not commit operation |

HTTP codes reflect the application contract; **safety lies in the unauthorized action not occurring**. Never return data first and discover missing permission during logging. Error messages and response times can also leak resource existence; weigh this for sensitive endpoints.

## 12. Mandatory Pre-Production Verification Test Matrix

Test against **real APIs/workers**, not just UI button states:

| Test Case | Expected Result |
| --- | --- |
| Missing token or invalid signature, wrong issuer/audience, expired | 401; no side effects |
| Valid token, missing action permission | Deny, 403 or 404 per policy |
| Viewer sends `PATCH` even though UI has no edit button | Deny |
| Editor tenant A modifies document tenant B | Deny and no changes to B |
| Editor tenant A modifies locked document A | Deny |
| User authorized on document A swaps ID to unshared document B | Deny (BOLA/IDOR) |
| User with `document:read` sends `document:delete` | Deny |
| Client adds `X-Role: admin` or `X-Action: read` | Does not alter server policy decision |
| List/search/count/export APIs | Returns no records/metadata out of scope |
| GraphQL alias/nested query or legacy route | Does not bypass PEP |
| Batch of 100 items, 1 unauthorized item | Unauthorized item rejected/excluded per semantics; never Allow entire batch |
| Job enqueued, permission revoked before execution | Correct behavior per checkpoint/revocation policy |
| Role/ACL revoked while cache holds stale Allow | Denied within committed latency bounds |
| PDP/cache failure or policy failed to load | No unauthorized operations occur |
| Two concurrent requests, resource moves to `locked` | No write once lock takes effect per consistency policy |
| Valid user, valid action/resource/context | Allow within proper scope, functionality intact |

### 12.1. HTTP Client Testing Examples

These are illustrative commands; use test tokens in a test environment, and never commit real credentials to the repository:

~~~bash
# User in tenant A tries to read document in tenant B.
curl -i \
  -H "Authorization: Bearer $TEST_TOKEN_TENANT_A" \
  "https://api.example.test/tenants/tenant-b/documents/doc-77"
# Expected: 403 or 404, no document body.

# Read-only viewer attempts direct update.
curl -i -X PATCH \
  -H "Authorization: Bearer $TEST_TOKEN_VIEWER" \
  -H "Content-Type: application/json" \
  -d '{"title":"Unauthorized change"}' \
  "https://api.example.test/tenants/tenant-a/documents/doc-18"
# Expected: Deny; readback query confirms title is unchanged.
~~~

Test results must include **before/after data state**, not only HTTP status: an API can return `403` after an operation already wrote successfully if the enforcement point was misplaced. For exports, verify no job/file was created; for deletes, verify the object was not deleted; for reads, verify no response body or side-channel leak.

### 12.2. Route Coverage Testing

Build a mapping table **entrypoint → server action → principal source → resource loader → PEP → data effect → tests**. Example:

| Entrypoint | Server-Determined Action | PEP | Negative Tests |
| --- | --- | --- | --- |
| `PATCH /tenants/:t/documents/:id` | `document:update` | `DocumentService.update` | Viewer, other tenant, locked |
| `POST /reports/:id/export` | `report:export` | `ReportExportService.request` | Read-only, other tenant's report |
| `POST /members/:id/roles` | `membership:assign-role` | `MembershipService.assign` | Lacks admin role, self-elevation |
| `GET /exports/:jobId/download` | `report:download` | `ExportDownloadService.open` | Guessing another user's job ID |
| `queue:processReportExport` | `report:export-execute` | `ExportWorker.process` | Wrong tenant, revoked permission per policy |

Any route missing from the table must be explicitly classified: intentionally public, internal with proper protections, or missing enforcement. Never assume “no policy” means “public”.

## 13. Audit and Production Evidence

Before confirming the checklist, collect **reviewable evidence**:

- **Design:** PEP/PDP flow diagrams, trust boundaries, where subject/action/resource/context originate.
- **Inventory:** List of endpoints, jobs, workers, resources, and permission classifications.
- **Code review:** Controller/service/repository changes, policy versions, owners, and reviewers.
- **Test results:** Test names, fixture data, Allow/Deny results, DB readbacks, and tenant tests.
- **Deployment:** Image digest, policy bundle version, action registry/schema version, config/release approval.
- **Observability:** Decision logs, policy versions, correlation IDs, PDP/cache errors, denied requests, and latency.
- **Revocation:** Time of role/ACL/token revocation, time Deny decisions are observed across all instances as required.
- **Exceptions:** Permitted public/legacy exception paths with scope, owner, risk, and remediation deadline.

An illustrative audit event:

~~~json
{
  "request_id": "req-83d2",
  "subject": "user-42",
  "tenant_id": "tenant-a",
  "action": "document:update",
  "resource_type": "document",
  "resource_id": "doc-77",
  "decision": "deny",
  "reason_code": "TENANT_MISMATCH",
  "policy_version": "policy-v12",
  "occurred_at": "2026-11-28T13:00:00Z"
}
~~~

Do not log raw access tokens, session cookies, secrets, or signed URLs. For sensitive resources, restrict log viewing permissions and retention, limiting exposure of personal data. Auditing must be sufficient to investigate decisions, yet **never replaces** actual enforcement.

### 13.1. Production Confirmation Criteria

A “Server-side enforced” sign-off should be traceable to:

~~~text
Control: AUTHZ-SERVER-ENFORCEMENT
Status: PASS / FAIL / EXCEPTION
Scope: authorization-api + export-worker
Release: service digest + policy version
Owner / reviewer: accountable person
Evidence: route matrix + negative tests + logs + DB readbacks
Exceptions: scope, deadline, owner (if any)
Decision: production ready / blocked
~~~

If any path remains unproven, clearly mark `FAIL` or `EXCEPTION` per governance process; never auto-mark PASS just to finish the checklist.

## 14. Anti-Patterns to Block in Code Review

| Anti-Pattern | Why It Is Dangerous | Fix |
| --- | --- | --- |
| `if (user.isLoggedIn) updateAnyDocument()` | Authentication confused with authorization | Check action/resource/tenant/context |
| Hiding Delete button only on frontend | Direct API still works | Enforce in server service |
| `X-Role: admin` or `isAdmin` from body | Client can forge them | Role/membership from verified source |
| `WHERE id = :id` in multi-tenant app | Easy to access another tenant's object | Scope tenant and check object authorization |
| Checking Allow on one item then processing entire batch | Other resources have separate ACLs | Decide per item or proven set |
| Checking only at gateway while service accepts direct/internal calls | Gateway bypass | Authenticate workload/caller and enforce at service boundary |
| Policy error causes `return true` | Fail open | Deny or transient error |
| Caching decision by `userId + action` | Reuses Allow for other tenants/resources | Complete key/version/invalidation, check expiry |
| Writing data first, checking permission after | Unauthorized side effects | Check first and use transactions/conditional updates |
| Checking list endpoint but skipping export/download | Data leaks via secondary path | Cover all paths creating/reading results |
| Logging audit Deny yet continuing execution | Policy is not enforced | PEP must genuinely prevent the operation |

## 15. Practical Scenario: An Endpoint “Protected” Yet Still Leaking Data

A project management application has the endpoint:

~~~http
GET /api/tenants/{tenantId}/reports/{reportId}/download
Authorization: Bearer <access-token>
~~~

The frontend hides the Download button if the user lacks the `analyst` role. Backend middleware verifies the token. Then the controller takes `tenantId` and `reportId` from the URL and queries:

~~~sql
SELECT storage_key FROM reports WHERE id = :report_id;
~~~

The controller fetches the object using a service role permitted to read all buckets and returns the file. The service does not check user membership in the tenant, does not check that the report belongs to the tenant, and does not check `report:download` on the object. The developer claims “we already have authentication middleware and a bucket policy, so it is secure enough.”

**Questions:**

1. Why has the system **not yet enforced authorization server-side**?
2. Which checks must be added before returning the file?
3. How should the query and service role be restricted?
4. Which tests prove there is no cross-tenant/BOLA vulnerability?
5. When deploying the fix, what evidence is sufficient to close the checklist?

### Reference Answers

1. Middleware only authenticates the token, frontend only hides the button, and the bucket policy only grants permissions to the **service role**. There is no user decision on action/resource/tenant; a user can call the API directly with another report's ID.
2. Construct the principal from verified credentials; verify active membership in the right tenant; load the report by `reportId + tenantId`; evaluate `report:download` policy by role/ACL, owner, state, and ABAC conditions; only after Allow use the trusted `storage_key`.
3. Query with tenant constraint and if appropriate apply an ACL predicate; the service role should only have `GetObject` on allowed buckets/prefixes, considering tenant-scoped or temporary credentials. Ensure `storage_key` comes from the verified database, not the client.
4. Tenant A user downloads tenant B report; user in same tenant without ACL; viewer attempts download with only read-metadata permission; swapping report IDs, guessing job IDs, direct signed URLs; assert response has no file and storage/audit record no successful access.
5. Route-to-policy mapping, source diff, test matrix run directly against API, DB/object readback results, policy version, Deny/Allow logs, cloud role scope checks, and deployment evidence with digest in production.

## 16. Pre-Production “Server-Side Enforced” Checklist

- [ ] Every protected entrypoint has a PEP or equivalent mechanism, including API, GraphQL, RPC, worker, batch, search, export, and download?
- [ ] Principal is authenticated with verified token/session/workload credentials?
- [ ] Action is determined by handler/service, not taken from client to downgrade privilege checks?
- [ ] Resource is loaded from a trusted source and queries always include appropriate tenant scope?
- [ ] Current membership/roles, object ACL, ownership, and ABAC context are fully evaluated?
- [ ] An Allow for tenant A cannot be used to access tenant B or another object?
- [ ] Default deny, explicit deny handling, and fail closed on policy/PDP/cache errors exist?
- [ ] Side effects occur only after Allow; write operations handle TOCTOU/concurrency?
- [ ] Cache keys, TTLs, invalidation, and permission revocation requirements have been tested?
- [ ] List/search/count/export/pagination and storage/CDN paths do not expose unauthorized metadata?
- [ ] Bypass routes and admin/debug/legacy/internal paths have negative tests?
- [ ] Tests run directly against the API verify both response and data state after Denied requests?
- [ ] Logs/audit link subject, action, resource, tenant, reason code, and policy version without leaking credentials?
- [ ] Release has policy digest/version, reviewer, test results, and accountable owner?
- [ ] Any exception has scope, deadline, approver, and remediation plan; never self-labeled PASS?

**Rule for sign-off:** Mark **“Server-side enforced”** only when every access path capable of producing side effects or disclosing resources is protected by a trusted authorization decision **before execution**, and negative tests prove unauthorized actions do not occur. UI, gateways, and cloud IAM are supporting layers; the business boundary **subject – action – resource – tenant – context** must be checked with trusted data on the server.

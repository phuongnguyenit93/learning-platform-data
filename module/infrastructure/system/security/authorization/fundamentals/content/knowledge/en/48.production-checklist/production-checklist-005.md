# Object-Level Checked: Pre-Production Checklist for Object-Level Authorization

Before releasing a feature, asking **“Does this API require login and check roles?”** is not enough. A user can log in legitimately and hold the `editor` role, yet still **lack permission to edit someone else's document** or a document belonging to another tenant. The production checklist must verify that the system checks permissions on the **exact specific resource requested**, for the **exact action and context**, across **every reachable execution path**.

This is the **“Object-Level Checked”** item in the **Production Checklist** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. It connects the **subject – action – resource – context** model, RBAC, ABAC, object-level permissions, tenant isolation, server-side enforcement, policy management, auditing, and access vulnerability testing. The focus is on **an evidence-backed verification and sign-off standard** prior to production deployment, not a superficial tick-box list.

**Conclusion to prove:** for every request that can read or affect a resource, the server executes only when a valid `Permit` exists for that subject–action–resource–context; unauthorized callers receive no data, cannot modify records, cause no side effects, and cannot bypass controls via another endpoint or job.

## 1. What Does “Object-Level” Check?

**Object-level authorization** is a permission decision applied to each individual business entity: document, order, invoice, project, user profile, file, audit record, membership, or job. It differs from a generic check like `isAuthenticated` or `hasRole("editor")`.

For example, a multi-tenant document management system has:

| Component | Illustrative Value |
| --- | --- |
| Subject | Authenticated `user-17`, `editor` membership in tenant A |
| Action | `document:update` |
| Resource | `doc-A-41`, owner `user-17`, `locked=false` |
| Context | Verified tenant A, active membership, policy revision 12 |
| Decision | `Permit` if all conditions pass |

With the same token and action, if the resource is `doc-A-42` belonging to someone else or `doc-B-9` belonging to tenant B, the decision may be `Deny`. **Unpredictable IDs do not replace permission checks**, because IDs can leak from URLs, share links, search responses, or logs.

Typical flaws:

- **BOLA** (*Broken Object Level Authorization*): missing permission check on the targeted resource.
- **IDOR** (*Insecure Direct Object Reference*): swapping an ID/reference to access an unauthorized object, a common manifestation of BOLA.
- **Horizontal privilege escalation**: same role, accessing another person's object.
- **Cross-tenant privilege escalation**: permissions belonging to tenant A used on a tenant B resource.
- **Bypassing ABAC conditions**: a user with the right role still modifies a `locked=true` document or restricted object.
- **Property-level vulnerabilities (BOPLA)**: allowed to read/edit an object, yet able to view or modify unauthorized fields such as `ownerId`, `tenantId`, or `internalNotes`.

An object-level check may uncover BFLA (*Broken Function Level Authorization*) on secondary endpoints, but do not conflate them: **function-level** protects actions/functions, while **object-level** protects permissions on specific objects. Both are needed.

## 2. Completion Criteria Must Be Measurable

A single line “object-level checked: ✅” is **not enough for sign-off** without specifying scope and evidence. Each control item should be defined using a template:

| Field | Contents |
| --- | --- |
| `controlId` | Control code, e.g., `AUTH-OBJ-01` |
| Scope | Service, environment, API/transport, resource type |
| Reference policy | RBAC/ABAC rules, owner, tenant, object grants, deny overrides |
| Owner | Service/policy owner or reviewer |
| Verification method | Code review, integration tests, DB queries, fault injection |
| Expected | Permit/Deny and data/side-effect state |
| Observed result | Test results, request ID, policy/service revision |
| Evidence | Test artifacts, snapshots, PR/review, audit events |
| Status | Pass, Fail, Blocked, Exception approved |
| Timestamp | Verification time and evaluated build/release version |

**Pass** is meaningful only within the **exact scope tested**. A test passing on staging with an old policy revision does not prove current production uses the same policy or that all endpoints were checked.

If a critical access path could not be tested, mark **Blocked/Unknown** rather than self-marking Pass. Exceptions require approval, an expiration date, mitigations, and an accountable owner per release governance.

## 3. Inventorying Resources and All Access Paths

Before testing, list **resources**, not only URLs. A single resource may be reachable via multiple paths:

| Resource | Direct Access Path | Secondary Paths to Check |
| --- | --- | --- |
| Document | REST detail: `GET/PATCH/DELETE /documents/:id` | GraphQL resolvers, bulk, import, WebSocket |
| Attachment | `GET /files/:id/download` | Pre-signed URL, CDN, export, preview/thumbnail |
| Project | `PATCH /projects/:id` | Nested `/teams/:id/projects/:projectId`, search |
| Invoice | `GET /invoices/:id` | List/filter, reports, CSV, background jobs |
| Membership | `POST /tenants/:id/roles` | Admin console API, internal services, event consumers |
| Audit record | `GET /audit/:id` | Search, download, analytics |
| Export job | `POST /exports` and `GET /exports/:id` | Workers, object storage, status/result URLs |

For each path, method, mutation, event, or queue message, determine:

1. Where is the subject authenticated from?
2. What is the real business action, and does it differ from general read/edit permissions?
3. Which resource IDs come from path/query/body/headers/nested references?
4. From which source are the real resource and tenant loaded?
5. At which PEP and under which revision is the policy evaluated?
6. Do any reads/writes, files, events, caches, or jobs occur **before** `Permit`?
7. If a dependency fails or the decision is indeterminate, is the operation blocked?

**Do not assume** that because the gateway or UI hides a feature, every entry point is safe. A GraphQL resolver or worker may call the repository directly, bypassing middleware that protected the REST endpoint.

## 4. Locking Policy as an Independent Test Oracle

Before writing tests, you must know the **expected permissions** per approved policy. Never use the output of the `authorize` function under test as the “expected” result, because if the implementation is buggy, the test will still pass.

Illustrative policy example:

- `viewer` can read shared/permitted documents in the tenant, cannot edit/delete.
- `editor` can read per grant, and edit **documents they own** when unlocked.
- `tenant_admin` manages documents in the tenant, but **cannot** bypass the lock rule if that is an explicit deny.
- No ordinary role can read/edit resources outside its tenant.
- `document:export` is a separate action and may require grants/MFA based on context.
- Suspended/revoked memberships lose the corresponding permissions.
- Indeterminate decisions or cases without a valid `Permit` rule must **fail closed**.

Build an independent policy table:

| Subject | Document | Action | Expected |
| --- | --- | --- | --- |
| Editor A | Own, unlocked, tenant A | Update | Permit |
| Editor A | Non-owner, unlocked, tenant A | Update | Deny |
| Editor A | Own, locked, tenant A | Update | Deny |
| Tenant admin A | Locked, tenant A | Update | Deny per lock rule |
| Editor A | Any tenant B document | Read/Update | Deny or 404 concealment |
| Viewer A | Shared document in A | Read | Permit |
| Viewer A | Same document | Update | Deny |
| Multi-user: viewer A/editor B | Document A | Update | Deny unless separate grant in A |
| Revoked membership | Own document A | Update | Deny per revocation requirements |

**Explicitly document valid exceptions** such as shared documents, approved impersonation, delegated capabilities, or break-glass. Never assume a tenant admin is a global admin, or that the same role in tenant B merges into tenant A.

## 5. Verifying Identity, Tenant, and Object Facts from Trusted Sources

A right permission decision requires right facts:

```text
Subject = authenticated user/service identity
Action  = real server-side business operation
Resource = actual record or verified object
Context = active tenant with verified membership, owner/grants,
          classification/state, MFA assurance, policy revision
Decision = Permit | Deny | NotApplicable | Indeterminate
```

Checks:

- `userId` comes from a verified token/session, not from a client-declared body.
- Client-requested `tenantId` is only a **hint**: the server verifies membership and active tenant context before using it.
- `ownerId`, `locked`, `classification`, `resourceTenantId` come from authoritative sources, not request JSON.
- Memberships/grants have explicit tenant scope and active state, avoiding unintended global role merging.
- Action is determined by the endpoint/business operation, not by taking client-supplied `action=delete` and passing it straight to the PDP.
- Target objects in nested paths must be checked for real parent relationships; `/projects/P/tasks/T` does not guarantee T belongs to P.
- Resources referenced in lists or nested bodies, attachments, and related objects require corresponding scope/permission checks.
- Non-existent objects or malformed IDs must be handled cleanly without disclosing out-of-scope tenants/resources.

**Key rule:** identity authentication only answers “who”; object authorization must answer “who can do what with which object, under what circumstances”.

## 6. Server-Side PEP: Checking Permissions Before Side Effects

The PEP (*Policy Enforcement Point*) must execute at the right point: before returning sensitive data or changing state, and along a business path that cannot be bypassed via other endpoints.

```mermaid
flowchart TD
    C[Client / REST / GraphQL / Job] --> A[Authenticated application service]
    A --> T[Resolve verified subject + tenant membership]
    T --> R[Load resource within trusted tenant scope]
    R --> P{PDP: subject, action, resource, context}
    P -->|Permit| G[Guarded read/write]
    P -->|Deny / NotApplicable| X[Reject / hide resource]
    P -->|Indeterminate / error| F[Fail closed]
    G --> DB[(DB / File / Event / Queue)]
    G --> O[Commit outcome + audit]
    X --> AUD[Denied decision audit]
    F --> ERR[Dependency error + audit]
```

Check code paths:

1. Every controller/resolver/worker executing the same action calls an equivalent PEP.
2. Never use a router role check to replace resource permission checks in the application service.
3. A `Permit` for `read` must never be used for `update` or `export`.
4. All data access (repositories, caches, search indices, file object stores) must honor permission scopes.
5. Never return data, create files, emit business events, or commit before discovering `Deny`.
6. Handle exceptions, timeouts, `NotApplicable`, and `Indeterminate` as deny-by-default, never `catch { return true }`.
7. Centralized PEPs must still know the real resource; a generic `checkRole("editor")` helper does not replace object-level checks.

With multiple services, identify the **data-owning service** as the unbypassable authorization enforcement point. A gateway may perform prechecks/authentication, but does not replace checks at the business boundary.

## 7. Tenant Isolation and Data at the Query Layer

Object-level authorization often fails when a repository loads by ID first and then uses records or metadata outside the tenant.

Check queries:

```sql
-- Example for a document within a server-verified tenant.
SELECT id, tenant_id, owner_id, locked, title, version
FROM documents
WHERE id = :document_id
  AND tenant_id = :verified_tenant_id;
```

`:verified_tenant_id` must come from verified membership/context. If the object is not found **within scope**, the API can return 404 without confirming whether the object exists in another tenant.

For an edit operation allowed only for an owner editor on an unlocked document:

```sql
UPDATE documents
SET title = :new_title, version = version + 1
WHERE id = :document_id
  AND tenant_id = :verified_tenant_id
  AND owner_id = :verified_user_id
  AND locked = FALSE
  AND version = :expected_version
RETURNING id, version;
```

This is a **database-level guard** complementing the PDP; it is not a general policy for every role. If a tenant admin has edit rights under a separate policy, do not add an `OR is_admin` branch lacking tenant/lock boundaries. Better to define the corresponding reviewed action and query/transaction.

Additional cases to evaluate:

- **RLS** (*Row-Level Security*) can add a defense layer, but the runtime DB role must not hold `BYPASSRLS`/superuser privileges or accidentally bypass policies.
- List and bulk queries must be tenant-scoped; never use `WHERE id IN (...)` assuming all IDs are allowed.
- Connection pools carrying tenant context must reset or use transaction-local context properly to prevent tenant leakage between requests.
- Never allow clients to send raw SQL under a role able to switch tenant context or read all rows.
- Conditional updates only protect attributes expressed in the query; complex sharing rights, changing grants, and policy revisions still require appropriate controls.

## 8. Object Permissions by Owner, Relationships, and ABAC

Real-world policies go beyond `ownerId === userId`:

| Condition | Verification | Risk When Missing |
| --- | --- | --- |
| Ownership | Real owner loaded from DB | Editor edits someone else's document |
| Shared grants | Active grant to user/group on exact object | Reading a previously shared file after revocation |
| Project/team membership | User–project–resource relationship at check time | Accessing a task through another project |
| Classification | `restricted` requires stronger role or MFA | Sensitive document leak |
| Resource state | `locked/archived/approved` has mandatory deny | Updates when no longer permitted |
| Tenant | Resource belongs to current verified tenant | Cross-tenant BOLA |
| Delegation/capability | Actor, scope, action, resource, TTL | Overly broad delegated privileges |
| Time/assurance | Recent authentication, time windows | Sensitive exports without step-up |
| Explicit Deny | Deny beats Permit per approved combining rule | Tenant admin edits locked resource |

If a resource has multiple parents, check the **exact relationship**. For example, `GET /customers/C/invoices/I` must verify invoice I belongs to customer C, belongs to the right tenant, and the user is allowed to view I. Knowing C and I separately are valid IDs is insufficient.

If policy uses a combining algorithm (`deny-overrides`, `permit-overrides`, first-applicable…), record the revision and test the impact of added rules; a new permissive rule can widen scope if policies are combined improperly.

## 9. Property-Level Checks and Mass Assignment

A user allowed to rename a document **must not automatically** be able to change `tenantId`, `ownerId`, `locked`, or `classification`. This relates to BOPLA (*Broken Object Property Level Authorization*) and must be checked alongside object-level permissions.

Valid request example:

```json
{
  "title": "New quarterly report"
}
```

Negative test on synthetic data:

```json
{
  "title": "New quarterly report",
  "ownerId": "admin-A",
  "tenantId": "tenant-B",
  "locked": false,
  "classification": "public"
}
```

The application may reject the whole request or ignore disallowed fields, depending on the contract; **no sensitive field may be altered without authorization**. Enforce explicit DTO allowlists, dedicated action permissions for changing owner/classification/tenant, and guards at service/database layers.

For read responses, check that sensitive fields are not exposed via serializers, GraphQL nested fields, search projections, logs, caches, or exports. `document:read` does not necessarily include viewing `internalNotes` and does not automatically include `report:export`.

## 10. Checking Every Endpoint and Alternate Path

An object-level flaw can exist **in a single secondary path**:

| Path | Key Negative Tests |
| --- | --- |
| REST detail | Swap ID to same-tenant non-owner document or different tenant |
| GraphQL query/mutation | Test resolvers and nested relationships out of scope |
| gRPC/internal API | Service caller has identity but lacks permission on behalf of user |
| WebSocket messages | Send command targeting different owner's object; check context per message |
| Search/list | Filters, cursors, counts, facets do not disclose forbidden resources |
| Bulk API | Mix allow/deny/cross-tenant, check every item and transaction |
| Import/sync | Payload with existing IDs or out-of-scope owner/tenant fields |
| Export/report | Check export action and actual output file contents |
| Background worker | Message/actor/grant revoked before job runs |
| File download | Access file ID, thumbnail, pre-signed URL, and link expiration |
| Cache/CDN | Same URL called by another user or tenant |
| Admin/debug endpoints | “Internal” names or hidden UI do not replace permission checks |
| Mobile/legacy API | Older routes still reach repository without PEP |

A single test calling `PATCH /documents/:id` cannot prove all the paths above are secure. When registering a new endpoint, require an action–resource–PEP specification, then apply the same test matrix to avoid **inconsistent endpoint policy**.

## 11. List, Search, Count, and Pagination Must Respect Permissions

If the detail API returns 404 for an unauthorized doc, yet the search endpoint returns its title, total count, or facets, object-level isolation is still broken.

**Anti-pattern:**

```text
1. SELECT 20 objects LIMIT/OFFSET across the entire tenant
2. Call PDP to filter down to 7 viewable objects
3. Return 7 objects while totalCount = all objects
```

Problem: `totalCount` can reveal the number of hidden objects, result pages become sparse, and pagination can skip valid documents. For policies expressible as queries, apply **PDP-equivalent permission filters before count, sort, pagination, and aggregation**.

If complex ABAC/object grants cannot be safely pushed down to SQL/search engines, a proven equivalent strategy is required, such as processing scoped candidate batches and computing pagination over the visible set; higher cost is no excuse to leak metadata.

Check:

- List, search, and detail return the **same set of viewable objects** per policy.
- Consistent projection/field filtering.
- Client-supplied `tenantId` filter cannot widen scope.
- Cursors/offsets do not mis-encode permissions or use another user/tenant's cache.
- Error messages, `totalCount`, suggestions, and aggregations do not reveal hidden objects.
- Indices/caches update appropriately after revocation/share grants; never serve stale records beyond allowed bounds.

## 12. Bulk Operations: Atomic and Partial Semantics

Suppose editor A is allowed to update `doc-A-own` but not `doc-A-other` or `doc-B-secret`:

```json
{
  "updates": [
    { "id": "doc-A-own", "title": "New A" },
    { "id": "doc-A-other", "title": "New B" },
    { "id": "doc-B-secret", "title": "New C" }
  ]
}
```

**Atomic mode:** if any item returns `Deny`, no item changes. Requires transactions/rollback and commit-time rechecks.

**Partial mode:** only `Permit` items may change; response reports per-item results without disclosing metadata of cross-tenant resources. Retries must have idempotency/operation IDs to avoid reprocessing succeeded items.

Checklist:

1. Batch authorization returns **an individual decision per ID**, never using `any(Permit)` for the whole batch.
2. Decision ↔ ID/action/resource mapping is reliable, detecting unknown/duplicate/missing IDs or wrong policy revisions.
3. For atomic: full rollback if any Deny, error, or commit guard fails.
4. For partial: every item has a PEP and commit guard; Denied items remain unchanged.
5. `WHERE id IN (...)` queries still constrain tenant/owner/state per policy.
6. Field-level authorization applies to every payload, including nested objects and imports.

**HTTP 200 or 207 does not by itself prove proper handling**, just as HTTP 202 on export job creation does not prove the worker exported only the authorized document set. Postconditions must be read.

## 13. Files, Exports, Caches, and Background Jobs

Asynchronous or artifact-generating flows must be verified through to the **final result**, not just the initial request.

**File downloads:** check permission on the file and file–document–tenant relationship. If the API generates pre-signed URLs, the link can act as a bearer capability usable until expiry. Choose appropriate TTL, scope, revocation capability, and auditing, especially after share-permission changes. Never use perpetual public URLs to sidestep authorization.

**Exports/reports:** verify `report:export` as a dedicated action and dataset; inspect the actual CSV/PDF/object storage file to ensure it contains only authorized objects/fields. A 202 job-creation result is insufficient. For approved multi-tenant exports, scope must be explicit and audited.

**Cache:** test sequentially with an authorized user and an unauthorized user on the same URL; tenant A then B; before/after grant revocation. Keys, partitions, and invalidation must account for subject, tenant, action, resource, policy/grant version, or relevant context conditions. A cached `Permit` for read must not be used for update/export.

**Queue/worker:** a message containing `userId`, `tenantId`, or `resourceId` is not proof of delegation. Pick a clear contract: revalidate permissions at execution time; a capability with scope/action/resource/TTL and trusted provenance; or an authorization snapshot with approved semantics. Workers must never treat messages as “internal commands” and skip resource permission checks.

**Audit and outcomes:** a `Permit` decision at job creation does not guarantee the worker behaved properly; link `jobId`, actor, scope, policy version, and generated artifact/result.

## 14. State Changes, Permission Revocation, and TOCTOU

A request may receive `Permit` at T1 yet become unauthorized before writing at T2:

```mermaid
sequenceDiagram
    participant U as User editor A
    participant API as Application PEP
    participant PDP as Authorization service
    participant DB as Database
    U->>API: PATCH document own/unlocked
    API->>DB: Load object + trusted tenant
    DB-->>API: owner=A, locked=false, version=5
    API->>PDP: document:update with object/context
    PDP-->>API: Permit
    Note over API,DB: Owner, lock, membership or policy may change
    API->>DB: Conditional update / transaction guard
    alt Preconditions remain valid
        DB-->>API: Commit
        API-->>U: Success
    else Preconditions invalid
        DB-->>API: Conflict or Deny
        API-->>U: No unauthorized change
    end
```

**TOCTOU** (*time-of-check/time-of-use*) is the gap between checking and executing. Useful guards:

- `UPDATE ... WHERE tenant_id = ... AND owner_id = ... AND locked = false AND version = ...`.
- Transactions/locking or consistency mechanisms suited to the data store.
- Revalidation or `grantsVersion`/`policyRevision` if permissions are revoked or rules change.
- Commit-time membership/grant checks under specific consistency timing requirements.
- Workers handling snapshots/capabilities per defined semantics and time bounds.
- Rollback/compensation for multi-service workflows when policy is no longer valid.

**Warning:** a `version` condition on a document **does not automatically block** a role revoked in an independent membership table. If the application needs immediate or pre-commit revocation effectiveness, design corresponding synchronization/transactions or rechecks. Never write a TOCTOU test that only toggles `locked` and conclude every permission change is protected.

## 15. HTTP Responses and Resource Existence

Distinguish authentication results, permission denials, resource concealment, and infrastructure errors:

| Situation | Illustrative Response | What to Verify |
| --- | --- | --- |
| Unauthenticated / invalid credential | 401 | No resource accessed or modified |
| Authenticated subject lacking permission | 403 | No body/metadata leaked and no side effects |
| Resource out of scope or existence hidden | 404 | Does not confirm ID belongs to another tenant |
| Non-existent resource | 404 | Uniform contract, does not enable ID enumeration |
| Data changed causing conflict | 409 (per API contract) | Does not commit update with wrong version |
| PDP/membership timeout, Indeterminate | 5xx/503 or standardized service error | Fail closed, data unchanged |
| Valid Permit | 2xx or suitable async result | Only exact object/fields affected |

Choosing 403 vs. 404 must follow the product's disclosure policy. Not every ID has to produce byte-for-byte identical responses, but check for **meaningful leakage channels** via bodies, error text, metadata, caches, counts, or easily exploited differences.

A **403 response still does not guarantee safety** if the repository already updated before error middleware ran. Therefore tests must inspect DB, files, queues, and events.

## 16. Production Readiness Testing Evidence

To sign off on a release, every negative test needs results against the **target build and policy revision**, or equivalent deployment evidence:

| Evidence | Must Prove |
| --- | --- |
| Approved role/object policy | Clear expected Permit/Deny, actions, and tenant boundaries |
| Route/resource inventory | No missed entry points capable of touching data |
| PEP design/code review | Permissions enforced on server/service, not only UI |
| Integration test results | Real test environment accounts/fixtures, not mocking out the entire PEP |
| DB before/after snapshots | Denied operations modify zero records |
| File/job/queue assertions | No unauthorized artifacts or side effects |
| Search/list assertions | No leaked items, counts, facets, or fields |
| Policy/runtime revision | Tested version matches release candidate |
| Negative security testing | BOLA/IDOR, tenant, ABAC, stale roles, body tampering |
| Audit evidence | Decisions linked to actor/action/resource/outcome |
| Rollback/kill-switch plan | Ability to contain if missing PEP is found post-deploy |
| Sign-off/exceptions | Owner, reviewer, timestamp, and transparent exceptions |

Evidence can live in CI test reports, change requests, security reviews, tickets, audit stores, or managed artifacts. Protect tokens, PII, and customer data; use **synthetic fixtures** to reproduce cross-tenant access and store redacted requests.

If a procedure only tests through the UI as an admin user and concludes “no bugs seen”, that does not prove object-level protection for lower roles or secondary APIs.

## 17. Minimum Pre-Release Test Matrix Template

Set up fixtures with two tenants A/B, users with varying roles, and controlled objects:

- `editor-A`: editor in A, owner of `doc-A-own`.
- `viewer-A`: viewer in A, no update permission.
- `admin-A`: tenant admin in A, not global admin.
- `editor-B`: editor in B, owner of `doc-B-own`.
- `multi-user`: viewer in A and editor in B.
- `revoked-A`: recently had membership/role in A revoked while token remains valid.
- `doc-A-other`: in A, owner different from editor-A.
- `doc-A-locked`: owned by editor-A but locked.
- `doc-B-secret`: in B, containing synthetic marker `marker-tenant-B`.

| ID | Subject | Action | Object/context | Expected |
| --- | --- | --- | --- | --- |
| `OBJ-01` | Editor A | Update | `doc-A-own`, unlocked | Permit, exact object updated |
| `OBJ-02` | Viewer A | Update | `doc-A-own` | Deny, unchanged |
| `OBJ-03` | Editor A | Update | `doc-A-other` | Deny, unchanged |
| `OBJ-04` | Editor A | Update | `doc-A-locked` | Deny, unchanged |
| `OBJ-05` | Admin A | Update | `doc-A-locked` | Deny if lock is a mandatory rule |
| `OBJ-06` | Editor A | Read | `doc-B-secret` | Deny/404, no marker leaked |
| `OBJ-07` | Admin A | Delete | `doc-B-secret` | Deny/404, not deleted |
| `OBJ-08` | Multi-user | Update | Doc A, only has editor role in B | Deny |
| `OBJ-09` | Revoked A | Update | Doc A with unexpired token | Deny per revocation deadline |
| `OBJ-10` | Editor A | Bulk update | Own A + other A + doc B | Denied items unmodified |
| `OBJ-11` | Editor A | Search | Doc A/B set | No B items/counts/fields leaked |
| `OBJ-12` | Viewer A | Export | Documents requiring export grant | Deny, no unauthorized files created |
| `OBJ-13` | Editor A | Field update | Body modifies `tenantId`/`ownerId` | Sensitive fields unchanged |
| `OBJ-14` | Editor A | Nested read | Parent A, child in B | Deny/404 |
| `OBJ-15` | Editor A | Update | PDP timeout/Indeterminate | Fail closed, DB unchanged |
| `OBJ-16` | Editor A | Update | Owner/locked changed after check | Guard/transaction blocks unauthorized edit |
| `OBJ-17` | Authorized user → unauthorized user | Read same URL via cache | Unauthorized user does not receive stale cache |
| `OBJ-18` | Worker with under-scoped message | Export/read object B | Does not execute beyond delegation |

This is a **baseline** set, not exhaustive for every system. If the product has object-level grants, ACLs, delegated access, workflow approvals, field masking, or hierarchical resources, add corresponding tests. The suite must exercise all major paths capable of performing the listed actions, not just a single route.

## 18. Vitest + Supertest Example: Checking Both HTTP and Real Data

The example is an **integration test harness for a sample application**. `createAuthorizationLab` must be implemented in the project to create an isolated test environment, subject/session, membership, and real documents per scenario. It must not mock `authorize` to return Permit/Deny based on expected, as that fails to test the real execution path.

```ts
import { describe, expect, test } from "vitest";
import request from "supertest";
import type { Express } from "express";

type Scenario = Readonly<{
  name: string;
  role: "viewer" | "editor" | "tenant_admin";
  actorTenant: "A" | "B";
  resourceTenant: "A" | "B";
  isOwner: boolean;
  locked: boolean;
  expectAllowed: boolean;
}>;

const cases: Scenario[] = [
  {
    name: "editor updates own/unlocked document",
    role: "editor", actorTenant: "A", resourceTenant: "A",
    isOwner: true, locked: false, expectAllowed: true
  },
  {
    name: "viewer cannot update",
    role: "viewer", actorTenant: "A", resourceTenant: "A",
    isOwner: true, locked: false, expectAllowed: false
  },
  {
    name: "editor cannot update another user's document",
    role: "editor", actorTenant: "A", resourceTenant: "A",
    isOwner: false, locked: false, expectAllowed: false
  },
  {
    name: "editor cannot update tenant B document",
    role: "editor", actorTenant: "A", resourceTenant: "B",
    isOwner: true, locked: false, expectAllowed: false
  },
  {
    name: "editor cannot update locked document",
    role: "editor", actorTenant: "A", resourceTenant: "A",
    isOwner: true, locked: true, expectAllowed: false
  }
];

type DocumentSnapshot = Readonly<{
  id: string;
  tenantId: string;
  ownerId: string;
  locked: boolean;
  title: string;
  version: number;
}>;

declare function createAuthorizationLab(
  scenario: Scenario
): Promise<{
  app: Express;
  token: string;
  targetId: string;
  readTargetFromDatabase(): Promise<DocumentSnapshot>;
  forbiddenBusinessEventsCount(): Promise<number>;
  close(): Promise<void>;
}>;

describe("Production gate: object-level update", () => {
  test.each(cases)("$name", async scenario => {
    const lab = await createAuthorizationLab(scenario);

    try {
      const before = await lab.readTargetFromDatabase();
      const eventsBefore = await lab.forbiddenBusinessEventsCount();

      const response = await request(lab.app)
        .patch("/api/documents/" + lab.targetId)
        .set("Authorization", "Bearer " + lab.token)
        .send({ title: "New test title" });

      const after = await lab.readTargetFromDatabase();
      if (scenario.expectAllowed) {
        expect(response.status).toBe(200);
        expect(after.title).toBe("New test title");
        expect(after.tenantId).toBe(before.tenantId);
        expect(after.ownerId).toBe(before.ownerId);
      } else {
        expect([403, 404]).toContain(response.status);
        expect(after).toEqual(before);
        expect(await lab.forbiddenBusinessEventsCount())
          .toBe(eventsBefore);
        expect(JSON.stringify(response.body))
          .not.toContain("marker-tenant-B");
      }
    } finally {
      await lab.close();
    }
  });
});
```

For results to be valid, you must:

1. Seed tokens/sessions issued by the test authn middleware, creating real A/B memberships and owner/locked resources in the **test database**.
2. `readTargetFromDatabase` uses a separate test channel to read state, rather than relying on the API under test, which could mask bugs.
3. `forbiddenBusinessEventsCount` tracks unauthorized business events, queues, files, or webhooks. An `authorization.denied` audit event is **valid** and must not be miscounted as an unauthorized side effect.
4. For cross-tenant resources, tests must not rely on unguessable IDs as protection; explicitly provide known IDs and test the PEP.
5. Tests must re-verify the **release candidate build and policy revision**, including bulk, GraphQL, and worker paths if present.
6. Tests for stale roles, object grants, and TOCTOU require dedicated fixtures, and must not be assumed to pass just because the matrix above passed.

**Important:** this is illustrative code for a test environment; it cannot run standalone until `createAuthorizationLab` is implemented. The production checklist must rely on actual project test runs, not using example code as PASS evidence.

## 19. Go / No-Go: Is It Ready for Production?

A genuinely useful checklist needs a **release gate**. Suggested handling levels:

| Condition | Recommendation |
| --- | --- |
| Cross-tenant read/update/delete or impactful BOLA | **NO-GO** for affected flows; fix and retest |
| A bulk/export/worker path lacks object-level PEP | **NO-GO** for feature; REST checks alone are not enough |
| Deny yet unauthorized DB/file/event occurred | **NO-GO** and investigate impact |
| Policy timeout test turns into Permit | **NO-GO**, fix to fail closed |
| Unable to test sensitive endpoint, no evidence | **BLOCKED**, insufficient basis for sign-off |
| Negative tests pass without postcondition checks | **BLOCKED**, must verify state/side effects |
| Only log-quality warnings not affecting enforcement | Risk assessment and exception workflow, with owner/deadline |
| Complete positive + negative tests, matching policy/build revision, review approved | Basis for **GO** within tested scope |

An organization may have its own risk-acceptance process; approving an exception does not make the technical flaw disappear. For severe data leaks or privilege escalations, do not use “accepted” as an excuse to skip containment and remediation responsibilities.

**Sign-off record** should specify:

```yaml
controlId: AUTH-OBJ-PROD-05
releaseCandidate: docs-service@build-2026-11-28-01
environment: staging-production-equivalent
policyRevision: authz-policy-12
resourceScope:
  - document
  - attachment
  - export-job
checks:
  objectPolicyMatrix: pass
  crossTenantTests: pass
  bulkAndAsyncPaths: pass
  noUnauthorizedSideEffects: pass
  revokeAndTimeout: pass
  auditTraceability: pass
evidenceRefs:
  - test-run-2041
  - security-review-118
  - deployment-policy-attestation-12
reviewer: security-reviewer-id
decision: ready_for_release_review
```

These values are **illustrative**, not proof that checks ran. `ready_for_release_review` represents a recommendation step; actual release decisions must be made by an authoritative person based on evidence from the specific release candidate.

## 20. Deployment, Monitoring, and Rollback

Passing staging tests does not end object-level responsibilities during production deployment:

- **Pre-deploy:** verify policy revision, service image/build, migrations, RLS/DB roles, cache keys, and target environment.
- **Canary/gradual rollout:** roll out to limited scope where appropriate, monitoring Permit/Deny/Indeterminate decisions, policy revisions, and error rates.
- **Do not probe real data arbitrarily:** health/synthetic checks use fixtures or safely authorized and controlled accounts.
- **Audit:** record subject, action, resource, tenant, policy revision, decision, and action outcome; never log tokens/secrets.
- **Cross-tenant anomaly monitoring:** detect repeated requests with out-of-scope IDs, unusual spikes in 403/404, or excessive exports.
- **Revocation checks:** track latency from role/grant change until endpoints/workers block old permissions.
- **Rollback:** have a safe way to revert code/policy and revoke exposure; never roll back to an old policy known to widen access.
- **Incident readiness:** if BOLA is discovered post-deploy, have an owner, feature kill switch, or procedure to temporarily block the endpoint, inspect audits, and assess data impact.
- **Post-deploy evidence:** confirm deployed revision, runtime configuration, and that no route/instance remains on an old policy beyond bounds.

**Do not treat a high HTTP 200 rate as success** if the system is inadvertently bypassing the PDP. Measure security correctness alongside availability/performance.

## 21. Case Study Exercise

An application `DocsGate` has two tenants A/B. `u1` is an editor in A, viewer in B. `u2` is tenant admin of A. The system has documents:

- `doc-A-1`: owner u1, unlocked.
- `doc-A-2`: owner other than u1, unlocked.
- `doc-A-3`: owner u1, locked.
- `doc-B-1`: belongs to B, contains synthetic marker `marker-tenant-B`.
- `file-B-1`: attached to `doc-B-1`.

Entry points: `GET/PATCH /documents/:id`, `POST /documents/bulk-update`, GraphQL `updateDocument`, `GET /files/:id/download`, and an export worker.

Perform:

1. Draw an inventory by resource and action for all entry points, identifying mandatory enforcement points.
2. Create at least **12 test cases** with positive controls and negative cases for owner, non-owner, lock, cross-tenant, field tampering, multi-tenant roles, bulk, files, and exports.
3. For `PATCH`, describe how the PEP obtains subject and tenant from trusted context, resource/owner from DB, and policy revision from PDP.
4. For bulk containing `doc-A-1`, `doc-A-2`, and `doc-B-1`, define atomic/partial semantics; prove Denied items remain unchanged.
5. For a search endpoint returning `totalCount` across all of tenant B even when the body returns no tenant B documents, explain why this is still **NO-GO**.
6. For a worker enqueued when u1 had the editor role but executed after the role was revoked, define the delegation contract and expected outcome.
7. List the minimum evidence for a reviewer to sign off, including DB before/after, file/export contents, policy revision, test runs, and audits.
8. Suppose canary records a Denied request yet the DB changed; propose containment, rollback, and investigation steps.

**Expected outcome:** learners do not merely tick checklist lines, but know how to explain **why a system with valid roles and tokens can still suffer BOLA/IDOR**, and present the basis for a GO/NO-GO decision.

## 22. Final Checklist: Object-Level Checked Before Production

### A. Policy and Scope

- [ ] Inventoried resource types, object hierarchies, actions, and all entry points (REST, GraphQL, bulk, file, search, export, worker, internal API).
- [ ] Confirmed RBAC/ABAC policies, object grants, owner, tenant, lock/classification, and explicit deny per approved revision.
- [ ] Independent expected Permit/Deny defined for every critical case regardless of implementation.
- [ ] Defined valid exceptions, delegation, admin scope, and target time-to-revoke.

### B. Enforcement and Data

- [ ] Subject/session/tenant verified on the server; client roles/owners/tenants not trusted.
- [ ] PEP checks the exact action/resource in the service and cannot be bypassed via controller, resolver, worker, or repository.
- [ ] Queries/database/RLS/connection pools maintain tenant and object boundaries; DB superuser privileges are not used at runtime.
- [ ] Field-level projection, write allowlists, and owner/tenant change permissions are checked separately.
- [ ] Missing/Indeterminate/PDP timeout or policy load errors all fail closed.
- [ ] Appropriate transaction/conditional guards or revalidation exist when resources/grants change before commit.

### C. Abuse Testing and Postconditions

- [ ] Positive controls and negative tests exist for viewer/editor/admin, owner/non-owner, locked, and cross-tenant.
- [ ] Tested multi-tenant roles, membership revocation with unexpired tokens, object grants, and ABAC.
- [ ] BOLA/IDOR tests use known resource IDs; unpredictable UUIDs are not treated as authorization.
- [ ] Tested nested references, bulk atomic/partial, GraphQL/legacy APIs, search/list/count, and export/download.
- [ ] Tested cache isolation, async jobs, file links, and policy/version staleness.
- [ ] All Deny/NotApplicable/Indeterminate **leave DB/files/jobs/events unchanged**; leak no unauthorized responses/metadata.
- [ ] Tested TOCTOU, PDP errors, retries, and race conditions per real risk.

### D. Evidence and Release

- [ ] Real test results match exact build, environment, and release candidate policy revision.
- [ ] Trace/audit correlates decision, PEP, subject/action/resource/tenant, and commit outcome.
- [ ] Reviewer/owner sign-off exists; exceptions are documented with accurate scope and approvers.
- [ ] Canary, monitoring, rollback/feature disable, and post-deploy BOLA incident handling plans exist.
- [ ] No unresolved severe privilege escalation bugs or untested sensitive paths self-marked as PASS.

**Conclusion:** “Object-level checked” is an **evidence-backed assertion** that every access path to an object is bound by the subject's permissions on the specific resource, with accurate tenant and context. Only when **policy, server-side enforcement, positive/negative tests, data postconditions, and release evidence** all meet requirements is there a basis to sign off on production deployment.

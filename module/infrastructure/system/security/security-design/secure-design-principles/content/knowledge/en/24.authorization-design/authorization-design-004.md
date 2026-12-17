# Object-Level Authorization: Granting Permissions Down to the Exact Resource Object

## 1. Opening Scenario: Valid Login Can Still Read the Wrong Resource

In a contract management SaaS, user **An** belongs to organization **Lotus** and is allowed to view contracts for projects she participates in. An is logged in and holds the `contract_viewer` role. When opening a contract, the app calls:

~~~http
GET /api/contracts/ctr-L17 HTTP/1.1
Authorization: Bearer <placeholder-token>
~~~

A developer implements:

~~~python
# INSECURE — illustrates an object-level authorization flaw.
def get_contract_bad(request, contract_id):
    principal = authenticate(request)
    if principal is None:
        return response(401)
    if "contract_viewer" not in principal.roles:
        return response(403)

    contract = db.find_contract_by_id(contract_id)
    return response(200, contract)
~~~

The code verifies the **user** and **permission to use the contract-reading function**, yet never asks whether contract `ctr-L17` or another ID **belongs within the scope An is permitted to view**. If An changes the ID to `ctr-M92` belonging to organization Maple, the API may return Maple's data. Even other Lotus contracts may be exposed if they belong to a private project.

That is the essence of **Broken Object Level Authorization (BOLA)**, also commonly described as **Insecure Direct Object Reference (IDOR)** when an object reference can be swapped to access unauthorized resources. BOLA emphasizes **missing or incorrect permission checks on the specific object**, not merely whether the ID is guessable.

**Object-level authorization** answers the question:

> **Is principal P allowed to perform action A on the exact object R, in the current context C?**

In the **Authorization design** chapter of the **Secure Design Principles** module, this question enforces **least privilege, secure defaults, defense in depth, and fail securely**, while identifying trust boundaries, reducing attack surface, and reviewing architecture before implementation.

### Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **authentication**, **function-level**, **object-level**, **field-level**, and **tenant-level authorization**.
2. Design policies along **principal–action–resource–context** with ownership, memberships, relationships, and grants.
3. Identify **authoritative sources** for tenants and resources, never trusting client-asserted IDs or roles.
4. Enforce permissions consistently across REST, GraphQL, batch, search, workers, file downloads, and the data layer.
5. Evaluate **BOLA/IDOR, TOCTOU, cache leakage, confused deputy, and fail-open** flaws using negative tests.
6. Produce architectural evidence, invariants, permission matrices, and pre-deployment test checklists.

## 2. Distinguishing Authorization Layers

A successful request may require **multiple conditions**, not a single `is_admin` flag.

| Layer | Question | Example | What It Cannot Replace |
|---|---|---|---|
| **Authentication (Authn)** | Who is the caller? | Session or token authenticating An | Does not prove An may read contract R |
| **Function-level authorization** | Which operations may the caller invoke? | An holds `contract:read` | Does not prove reading `ctr-M92` |
| **Tenant-level authorization** | In which tenant may the caller operate? | An belongs to Lotus | Does not grant reading all Lotus data |
| **Object-level authorization** | Which specific objects are within scope? | An may read `ctr-L17` in her project | Does not implicitly allow export, edit, or all fields |
| **Field/property-level authorization** | Which attributes may be read/written? | Hide `internal_legal_notes` | Does not decide access to the whole object |
| **Contextual authorization** | Time, state, device, purpose conditions? | Do not export unapproved contracts | Cannot be inferred from a role alone |
| **Workload/IAM authorization** | Which technical resources may a service call? | Worker reads only required objects | Does not prove the initiating user's permission |

An `ALLOW` decision should reflect **satisfaction of all applicable conditions**. For instance: An has the read role, the contract belongs to a project An participates in, is in a readable state, and returned fields match An's disclosure level.

### 2.1. An Unguessable ID Is Not an Authorization Check

A UUID or long random ID can reduce bulk guessing, but **IDs can leak** via links, logs, emails, share pages, browsers, analytics, export files, or previously authorized users. If the API relies only on ID secrecy, anyone holding the ID can bypass the permission model.

Unless the system **intentionally designs a bearer capability** (e.g., a signed URL with specific action/object/TTL) and defines its full lifecycle, an object ID **is merely a reference**, not an authorization certificate.

### 2.2. HTTP Status Does Not Prove Authorization

Returning `403` or `404` after dispatching a webhook, writing to the DB, or creating an export file **does not mean the request was properly blocked**. Permission checks must occur **before side effects**, and the execution layer must preserve scope at data-use time.

## 3. Decision Model: Principal, Action, Resource, and Context

A testable specification form:

~~~text
Decision = authorize(principal, action, resource, context)

ALLOW if and only if:
  principal has a valid identity for the action;
  action is permitted by applicable policy;
  resource actually exists within authoritative scope;
  owner/tenant/membership/grant relationships match;
  state, classification, field, and time constraints hold;
  no mandatory deny/rule blocks it;
  sufficient decision evidence exists from trusted sources.

Missing a mandatory condition or unable to verify -> DENY.
~~~

### 3.1. Principal Is Not Just a "User ID"

A principal may be:

- A user authenticated via session or token.
- A workload/service with its own technical identity.
- An asynchronous job with an **initiating actor and delegated authority**.
- An operator/support user exercising scoped/time-bound/audited access.
- An external guest holding a **specific share grant**, or an anonymous principal for truly public resources.

For workers, distinguish **workload identity** from **business actor**. A service account able to read the database does not allow user A to instruct the worker to read object B.

### 3.2. Actions Must Be Precise

Different actions can carry different policies:

~~~text
document:create
document:read
document:read_sensitive_fields
document:update_content
document:move
document:approve
document:share
document:export
document:delete
document:restore
~~~

A `document:read` right does not automatically include `document:export`, and `document:update_content` does not default to changing `owner_id` or `tenant_id`.

### 3.3. Resources Must Be Identified from Trusted Sources

For document R, decision inputs may include:

| Attribute | Appropriate Authoritative Source | Why It Matters |
|---|---|---|
| `resource_id` | DB or resource registry | Identifies the exact object |
| `tenant_id` | Server-side ownership | Bounds the tenant domain |
| `project_id` | DB project membership relation | Permissions may be project-scoped |
| `owner_id` | Domain record/workflow | Owner policies |
| `classification` | Managed metadata | Restricts reading/exporting |
| `status` | Business state machine | Prevents approving/deleting in invalid states |
| `version` | Revision/transaction | Prevents TOCTOU and lost updates |
| `share_grants` | Authorized grant store | Allows bounded sharing exceptions |
| `retention_lock` | Policy/retention source | Prevents deleting held documents |

Clients may **request** a `tenant_id`, `project_id`, or document ID, but must never **assert** active ownership attributes to gain access.

### 3.4. Context Must Be Timely

Context may include:

- Verified active tenant.
- Execution timestamp, grant expiry, session assurance.
- Request source and workflow type (user, scheduler, support).
- Current resource state, approvals, legal hold.
- Processing purpose/export destination when policy requires it.
- Additional constraints such as business hours, classification, or device posture in specific systems.

**Context is not automatically trustworthy merely because it sits in a JWT or HTTP header.** Check issuer/audience, claim provenance, and freshness appropriate for the decision.

## 4. Object-Level Authorization Is a Trust Boundary

Consider a multi-tenant document platform:

~~~mermaid
flowchart LR
    U["User client"] --> GW["Gateway / authn"]
    GW --> API["Document API"]
    API --> PDP["Policy decision"]
    PDP --> REL[("Membership / grants")]
    API --> META[("Resource ownership / state")]
    API --> DATA[("Scoped data store")]
    API --> CACHE[("Shared cache")]
    API --> JOB[("Export job store")]
    JOB --> W["Export worker"]
    W --> DATA
    W --> FILE[("Private files")]
    U --> DL["Download endpoint"]
    DL --> FILE
    OPS["Support operator"] --> ADMIN["Control plane"]
    ADMIN --> PDP
    ADMIN --> META
~~~

Every arrow touching data or authority is a **path requiring a defined policy**. Checking permissions only on `GET /documents/{id}` while neglecting GraphQL, export, preview, import, storage URLs, or support tools creates boundary bypasses.

### 4.1. Trust Boundaries by Hop

| Path | Risk | Safeguard |
|---|---|---|
| Client → API | Swapping object ID, tenant ID, action | Authn, route policy, object-level authz |
| API → policy | Trusting client-sent metadata | Authoritative membership, ownership, and grant sources |
| API → DB | Unscoped global ID queries | Tenant/object filters, data-layer guards |
| API → cache | Cache hit skips authorization | Scoped keys and permission on results |
| API → job | Job contains out-of-scope IDs | Authorize at creation, job integrity |
| Job → worker | Forged/tampered/replayed messages | Producer/job state and execution-time permission |
| Worker → storage | Exporting/downloading out-of-scope objects | Workload IAM, resource mapping, download auth |
| Operator → admin | Policy bypass via broad technical rights | Dedicated roles, scope/approval/audit |

### 4.2. Permission Maps Should Not Be Roles Alone

Describe the **resource hierarchy** and **relationships**:

~~~text
Tenant Lotus
  Project Red
    Document R1: public-to-project
    Document R2: restricted-to-legal-team
  Project Blue
    Document R3: owner-only

An: member Lotus + member Project Red
Bình: member Lotus + legal-team Project Red
Chi: member Lotus + owner Document R3
~~~

All three belong to Lotus, yet **do not share access to every document**. Tenant membership is only one of the conditions.

## 5. Asset Inventory: Finding Every Object Needing Authorization

A system rarely has only primary resources. Secondary objects can carry sensitive data or side effects:

| Object Category | Examples | What to Check |
|---|---|---|
| Domain object | Contract, invoice, ticket, customer | Owner, tenant, status, and action |
| Child object | Comment, attachment, task, revision | Parent–child relation and inherited rights |
| Collection | Folder, project, workspace | Listing rights vs. reading individual items |
| Derived artifact | PDF export, thumbnail, archive | Owner/grants are not arbitrarily inherited |
| Job | Import job, export job, scheduled task | Who may create, view status, cancel, download output |
| Audit/metadata | History, counts, activity feed | Existence and counts can be sensitive |
| Share link | Capability token/link | Scope, action, TTL, revocation, forwardability |
| Configuration | Integration, webhook, provider account | Tenant, owner, and modification rights |
| Security object | Role grant, API key, session, policy | Separate grant/revoke permissions |
| Storage object | File, backup snapshot, log event | Requires controls beyond the domain API |

**Object-level authorization applies to every object with distinct authority**, not only tables with an `id` column. For example, `GET /exports/{job_id}/status` can expose customer names or record counts even without allowing file downloads.

### 5.1. Path IDs, Slugs, and Composite Keys Are Object References

~~~http
GET /tenants/lotus/projects/red/contracts/ctr-L17
GET /files/2026/12/invoice-071.pdf
GET /users/alice/activity
POST /projects/red/tasks/task-3/approve
~~~

Endpoints with an `id` parameter are not the only ones needing checks. A slug, file path, or folder name combination also identifies **a specific object** and can be altered for unauthorized access.

### 5.2. Derived Data Remains Scoped

Thumbnails, search snippets, ZIP archives, and summaries can copy content from the source object. When produced, **ownership/scope and download permissions** must be established. Never make a derived file public simply because image processing or exporting ran in a worker with system privileges.

## 6. Tenant Context, Ownership, and "Who Owns This Object?"

In multi-tenant SaaS, a frequent question is: "We already checked An is a member of Lotus; do we still need to check the object?" The answer is usually **yes**.

### 6.1. Why Tenant Membership Is Insufficient

Tenant Lotus may contain:

- An HR folder readable only by the HR group.
- Client projects with separate ACLs.
- Pending-approval reports barred from export.
- Files shared from another tenant with restricted actions.
- Documents locked for investigation.

`principal.tenant_id == resource.tenant_id` can be a **necessary condition**, but is not always a **sufficient condition**.

### 6.2. A User Belonging to Multiple Tenants

A user may belong to both Lotus and Maple. Selecting `active_tenant=Lotus` in the UI does not grant Maple permissions, nor does it mean every request must use Lotus if business rules allow choosing Maple.

Designs should:

1. Authenticate the principal independently of the client-requested tenant.
2. Verify membership/grants for the **selected tenant**.
3. Look up resource and owner from authoritative sources.
4. Apply policy for the **actual action and resource**, not only active tenant.
5. Isolate request/job context between tenants; never use a mutable global `currentTenant` variable that can bleed across requests.

### 6.3. Ownership Changes Over Time

If document R moves from Lotus to Maple, permission caches and old export jobs need explicit handling. An ALLOW decision at `t0` is not permanently valid; revisions, expirations, invalidations, or reauthorization are needed based on risk.

### 6.4. Global Objects and Public Data

Some assets are genuinely **public** or shared across tenants, such as public product guides. There is no need to force every object into a single tenant; `visibility=PUBLIC` and a corresponding publishing policy can be defined. However, **public is an authoritatively granted state**, not a fallback when `tenant_id` is null.

Similarly, resources co-owned by multiple principals require an explicit relation/grant model rather than skipping authorization due to lacking a single owner.

## 7. RBAC, ABAC, ReBAC, and ACLs in Object Decisions

Authorization models are not mutually exclusive:

| Model | Idea | Strengths | Limitations to Supplement |
|---|---|---|---|
| **RBAC** | Roles grant permissions over action groups | Easy to manage functional capabilities | Roles do not identify specific objects |
| **ABAC** | Policies evaluate actor/resource/context attributes | Flexible for tenant, state, classification | Attributes must be trusted and fresh |
| **ReBAC** | Permissions based on subject–object relationships | Fits project memberships, owners, share graphs | Avoid stale relations, cycles, overly wide propagation |
| **ACL** | Explicit per-object grant lists | Explicit for sharing | Managing revocations/grant scale, auditing |
| **Capability** | Holding a bounded credential/link to perform an action | Useful for delegated downloads/shares | Bearer tokens can be forwarded; dedicated TTL/revocation |

### 7.1. RBAC Is Useful but Insufficient

~~~text
role "contract_viewer" -> action contract:read

Missing:
  which contract?
  which tenant?
  which project?
  what classification?
  still authorized at the current time?
~~~

A design may combine **RBAC to determine permitted actions**, **ReBAC to verify relationships to the object**, **ABAC to check classification/state**, and **ACLs/grants to permit specific exceptions**.

### 7.2. Illustrative Relationships

~~~text
user:an # member_of -> project:red
project:red # contains -> document:R1
user:binh # member_of -> legal_team:red
document:R2 # classified_for -> legal_team:red
user:chi # owner_of -> document:R3

Policy read(document):
  must have contract:read;
  and valid relation/owner/grant;
  and classification/state do not forbid;
  and tenant/trust boundaries are satisfied.
~~~

The relationship notation above only illustrates the concept, **not the syntax of a specific authorization engine**. When relationships inherit, define which rights propagate parent-to-child and which **must not inherit**.

### 7.3. Owners Do Not Hold Absolute Rights in Every Workflow

A document owner may edit content yet be barred from deleting it while under **legal hold**, or forbidden from self-approving an action requiring separation of duties. A rule `principal.id == resource.owner_id => ALLOW_ALL` can break other constraints.

### 7.4. Explicit Deny and Rule Conflicts

If a system has both sharing allow rules and classification deny rules, specify **precedence**. For instance, a read grant exists while a "confidential hold" policy forbids export; **never let another path choose ALLOW simply because it found the grant first**.

Deny-overrides can be used for some policies, but exact engine semantics must be verified; never assume all libraries resolve conflicts identically.

## 8. PEP/PDP: Who Decides and Who Enforces?

An architecture commonly separates:

- **PDP (Policy Decision Point):** logic/service producing `ALLOW/DENY` from principal, action, resource, and context.
- **PEP (Policy Enforcement Point):** blocks or permits the **execution path** according to the decision.
- **PIP (Policy Information Point):** supplies memberships, ownership, grants, classification, and trusted attributes.

~~~mermaid
sequenceDiagram
    participant U as Client
    participant API as API / PEP
    participant META as Resource metadata / PIP
    participant PDP as Policy decision
    participant DB as Data store
    U->>API: GET resource R
    API->>API: Authenticate principal, validate request
    API->>META: Load authoritative resource scope
    META-->>API: Tenant/owner/classification/revision
    API->>PDP: Principal + action + resource + context
    PDP-->>API: ALLOW/DENY + decision metadata
    alt ALLOW
        API->>DB: Scoped read (tenant/resource/revision)
        DB-->>API: Allowed row / conflict
        API-->>U: Filtered permitted fields
    else DENY/UNKNOWN
        API-->>U: Safe denial/error, no protected side effect
    end
~~~

### 8.1. Decision and Enforcement Are Not Identical

An API might query the PDP properly and then run an **unscoped global database query**, or a cache might serve content before the PEP executes. Then the policy decision does not protect the actual data path.

**Complete mediation** requires every access path to sensitive resources to go through proper checks. **Non-bypassability** requires no alternate endpoint, worker, admin script, or direct storage URL can sidestep checks.

### 8.2. Centralize Policy, but Avoid a Single Point of Fail-Open

Centralizing policies reduces logic drift across teams, yet requires:

- Defined PDP inputs/outputs and versioning.
- Authoritative PIP sources with sufficient freshness.
- Configured timeouts, caching, and failure contracts.
- Consistent testing across client APIs, workers, and imports.
- Restricted permissions and auditing for updating policies/grants.

When the PDP fails, **never default to ALLOW to preserve availability**. Unrelated features not needing the failed decision can continue; sensitive actions must fail securely.

### 8.3. Policy Engines Do Not Automatically Verify Resource Truth

If a caller sends `tenant_id=Lotus` metadata in the request body and the API passes it straight to the PDP, the PDP may decide accurately on **forged** data while the real result is wrong. Fetch owner/classification from **an authoritative server source**, or an assertion protected by a defined mechanism.

## 9. Secure Read API: Check Object Before Returning Data

### 9.1. Fuller Illustrative Code

~~~python
def get_document(request, document_id):
    principal = authenticate(request)
    if principal is None:
        return response(401)

    requested_tenant = request.route_params["tenant_id"]
    try:
        if not policy.can_use_tenant(principal, requested_tenant):
            return response(404)

        # Metadata from trusted source, never take tenant/owner from body.
        metadata = repository.find_document_metadata(
            tenant_id=requested_tenant,
            document_id=document_id,
        )
        if metadata is None:
            return response(404)

        if not policy.can(principal, "document:read", metadata):
            audit.denied(principal.id, "document:read", document_id)
            return response(404)

        # Scope/version must still be protected at the data layer.
        row = repository.read_document_scoped(
            tenant_id=metadata.tenant_id,
            document_id=metadata.document_id,
            expected_version=metadata.version,
        )
        if row is None:
            return response(409)

        fields = policy.readable_fields(principal, metadata)
        view = serialize_only_fields(row, fields)
        audit.read(principal.id, metadata.document_id)
        return response(200, view)

    except PolicyUnavailable:
        return response(503)
~~~

**Educational pseudocode, not production code.** Handle transactions, races, permission versions, error mapping, and safe logging per your system. `can_use_tenant` fits direct tenant-scoped APIs; for **share links or cross-tenant grants**, apply corresponding policies instead of always requiring source-tenant membership.

### 9.2. Why Look Up Metadata First?

Policy needs to know who actually owns the object and what its classification is. This can be optimized via a **scoped query fetching both data and permission predicates**, or **database row-level security**; not every API must make two round trips as in the pseudocode.

**Crucially:** the metadata lookup must never return the name/owner of an out-of-scope object to the client. Returning `404` on deny to minimize existence disclosure is an **error contract decision**, not a substitute for authorization.

### 9.3. SQL Must Preserve Scope

~~~sql
-- :authorized_tenant_id is determined server-side from principal/policy.
SELECT document_id, tenant_id, project_id, owner_id, title, version
FROM documents
WHERE document_id = :document_id
  AND tenant_id = :authorized_tenant_id;
~~~

The tenant predicate prevents one form of cross-tenant access, yet is **insufficient** when users in the same tenant have differing permissions by project, object grant, and classification. Those constraints must be enforced via domain policy or appropriate data-layer policies.

### 9.4. Choosing 403 or 404?

- `401` usually fits missing/unauthenticated credentials per HTTP/auth scheme contracts.
- `403` indicates the request was understood but permission is insufficient.
- `404` can conceal resource existence from unauthorized callers in certain APIs.

**There is no single status code for every system.** What matters is that **deny** returns no protected data, discloses no owner/classification in the body, produces no side effects, and avoids side channels that leak secrets via secondary endpoints.

## 10. Create, Update, Delete: New Objects and Current State

### 10.1. Create Also Requires Object-Level Reasoning

When creating a document, the object does not exist yet. Permissions usually attach to the **container/parent**:

~~~text
ALLOW document:create if:
  principal is allowed to create documents in project P;
  P belongs to a granted tenant;
  initial classification/visibility are valid;
  new owner/tenant are assigned by server/domain;
  input data cannot self-assert role, owner, or policy.
~~~

For example, user A allowed to create tasks in project P **does not automatically have permission** to create tasks in project Q even in the same tenant.

### 10.2. Mass Assignment Can Bypass Object Authorization

~~~python
# INSECURE: checked the right document yet still binds the entire body.
document = repository.find_allowed_document(principal, document_id)
for key, value in request.json.items():
    setattr(document, key, value)
repository.save(document)
~~~

If the request lets the caller modify `tenant_id`, `owner_id`, `visibility`, `approved_by`, or `is_deleted`, someone permitted to edit **content** could hijack or expose the resource. Use **action-specific request DTOs** and domain commands that modify only granted fields, with field-level authorization where needed.

### 10.3. Conditional Update at Write Time

~~~sql
UPDATE documents
SET title = :new_title,
    version = version + 1
WHERE document_id = :document_id
  AND tenant_id = :authorized_tenant_id
  AND project_id = :authorized_project_id
  AND status = 'DRAFT'
  AND version = :expected_version;
~~~

Prior to that statement, policy `document:update_title` on the **exact object** is still needed, not inferred from tenant/project alone. At the data layer, state/version predicates mitigate **TOCTOU** and lost updates. If `UPDATE` affects 0 rows, do not treat it as success; return conflict/denial/not-found per contract and **do not emit an update-succeeded event**.

### 10.4. Delete and Cascades

Permission to delete a folder does not implicitly grant deletion of every sensitive child document if product rules differ. For cascade deletes:

- Identify the exact **set of impacted objects** and each owner/classification constraint.
- Check retention/legal holds and states.
- Require previews/approvals when blast radius is high.
- Ensure permissions have not changed between review and deletion per contract.
- Account for side effects across files, search indexes, events, backups, and notifications.

A single `DELETE /projects/P` command can indirectly delete thousands of objects; **object-level authorization must consider the full effect of the action**, not just the parent ID in the URL.

## 11. TOCTOU and Consistency of Permission Decisions

**Time-of-check to time-of-use (TOCTOU)** occurs when the object, grant, or actor context changes after the check but before reading/writing/returning data.

### 11.1. Illustration

~~~text
t0: An has permission to edit Lotus document R
t1: API checks ALLOW
t2: R's ownership transfers to Maple
t3: Worker or API executes UPDATE documents WHERE id=R
=> Risk of modifying a Maple object using stale Lotus permissions.
~~~

### 11.2. Control Approaches

- **Conditional writes** matching tenant, ID, owner/project, and version when applicable.
- Transactions/row locks or optimistic concurrency supported by storage.
- Policy decisions carrying **revision/freshness bounds** when permissions change frequently.
- Reauthorization at execution time for sensitive actions.
- Cache invalidation upon membership revocation, ownership transfer, or classification change.
- Workers/jobs with expirations, resource versions, authorized scopes, and immutable state.
- Race tests with concurrent actors/transactions modifying the object simultaneously.

**Not every app needs long locks or microsecond rechecks.** What must be defined is **correct behavior when state changes between check and use**, within business-acceptable consistency and latency.

### 11.3. Unexpired Tokens Do Not Mean Unchanged Permissions

A JWT valid in signature and expiration can hold revoked memberships. Designs must specify policies for **revocation, TTL, session freshness, grant revisions**, and how up-to-date high-risk rights must be.

Never rely on an unbounded ALLOW cache and treat it as current authority.

## 12. List, Search, Filter, Count, and Pagination Also Require Object-Level Authorization

For single-object endpoints, calling `authorize(user, read, object)` is fairly obvious. For endpoints returning **hundreds of objects**, risk arises from filtering by tenant while forgetting relationships, classifications, or grants.

### 12.1. Anti-pattern: Listing the Entire Tenant

~~~python
# INSECURE when policy also requires project/object permissions.
def list_documents_bad(request):
    user = authenticate(request)
    tenant_id = request.route_params["tenant_id"]
    if not policy.is_tenant_member(user, tenant_id):
        return response(403)
    return response(200, db.documents.where(tenant_id=tenant_id))
~~~

If Lotus has HR documents restricted to authorized personnel, other Lotus members must not see them merely by sharing the tenant.

### 12.2. Filter Permitted Items Before Computing Results

A design must compute the candidate set as:

~~~text
Requested items
  ∩ objects in verified tenant/resource scope
  ∩ objects with relation/grant for the action
  ∩ objects not blocked by classification/state policy
  = set of objects returnable to caller
~~~

Only this post-authorization set should feed:

- Item lists and detail fields.
- `total_count` and statistics.
- Facets/aggregations.
- Search snippets and highlights.
- Pagination/sorting on sensitive fields.
- Exports and bulk read APIs.

If a search index returns 5 Lotus objects while `total_count=18` includes Maple or HR documents, **metadata still leaks information**.

### 12.3. SQL Illustrating Membership/Relationship Filtering

~~~sql
-- Simplified example: only documents in projects where user has read membership.
-- Not a full policy when special grants/classifications also apply.
SELECT d.document_id, d.project_id, d.title, d.version
FROM documents AS d
WHERE d.tenant_id = :authorized_tenant_id
  AND EXISTS (
    SELECT 1
    FROM project_memberships AS pm
    WHERE pm.tenant_id = d.tenant_id
      AND pm.project_id = d.project_id
      AND pm.user_id = :authenticated_user_id
      AND pm.can_read = TRUE
      AND pm.status = 'ACTIVE'
  )
ORDER BY d.document_id
LIMIT :page_limit;
~~~

When exceptions exist—such as **object grants for non-project members**—the query must represent the grant branch as well; never replace it with `OR 1=1` or trust user-supplied filters. Every `tenant_id` join column in the example is constrained to reduce the risk of one tenant's membership matching another tenant's resources.

### 12.4. Filter in the Application or Database?

One approach queries candidates and calls `policy.can` per object to return permitted ones. Watch out for:

- Initial queries reading large volumes of sensitive data into a high-privilege process.
- Incorrect pagination and `total_count` if filtering **after** `LIMIT`.
- High latency / N+1 policy lookups.
- Sorts/facets and side channels reflecting unauthorized objects.

At scale, design **authorized queries/views**, database policies, or policy-aware search to filter scope **before** aggregation/pagination. If extra application-layer checks exist, verify they preserve semantics and do not leak metadata.

### 12.5. Pagination Cursors Can Carry Scope

A cursor like `next=last_document_id` is not permission; never let callers swap a cursor to browse another tenant. If cursors encode filter/tenant/owner state, **bind them to principal/scope, expiration, and integrity** per API model. Even with signed cursors, the server must verify current permissions appropriately.

**Opaque cursors do not replace authorization**: someone holding a leaked cursor must not automatically view documents outside their rights.

## 13. GraphQL, gRPC, WebSocket, and Nested Resolvers

Object-level authorization does not depend on protocol names. It must exist on **every path that reads or acts on an object**.

### 13.1. GraphQL Nested Resolvers

Example query:

~~~graphql
query {
  project(id: "proj-L01") {
    name
    documents {
      id
      title
      owner {
        email
      }
    }
  }
}
~~~

Permission to read a project name **does not imply** viewing every document in the project or each document owner's email. The `project.documents` and `document.owner` resolvers may require distinct policies.

**Rules:**

- Query roots and nested resolvers check exact **resource/action/field**.
- Never skip checks on sensitive children because the root `project` was permitted.
- When batching resolvers via DataLoader/caching, partition keys and contexts by permission scope.
- Mutation resolvers must check the actual object, not just the mutation name.
- Enforce depth/complexity/rate limits; these are supplementary availability controls, not replacements for authz.

### 13.2. GraphQL Global IDs

An encoded ID like `base64("Document:123")` **is not a secret**. If a `node(id)` resolver decodes it and queries the entity, it must check permissions **on the real object**. Do not treat global node IDs as capabilities unless explicitly designed and proven as real capabilities.

### 13.3. gRPC Services and Message Fields

~~~protobuf
// Illustrative contract, not a full deployment schema.
message ReadDocumentRequest {
  string tenant_id = 1;
  string document_id = 2;
}
~~~

Here `tenant_id` and `document_id` **are merely caller-requested values**. The server must verify workload/user context, ownership, and policy before returning the object. mTLS proves the peer service, **not the user's action**.

### 13.4. WebSockets and Subscriptions

A client may be allowed to open a WebSocket yet barred from subscribing to tenant B's topics. Permissions must be checked when:

- Establishing a subscription for an object or set of objects.
- Modifying subscription filters.
- Permissions are revoked while the connection remains open.
- The server pushes events containing objects the recipient may no longer view.

A token valid at connect time **does not grant perpetual rights** to all future events. Define a reauthorization/expiry contract and tear down subscriptions appropriately.

## 14. Batch, Import, and Upsert: Check Every Resource

Systems often expose multi-object APIs:

~~~http
POST /api/documents/bulk-update HTTP/1.1
Content-Type: application/json

{
  "changes": [
    {"document_id":"doc-L1","title":"V1"},
    {"document_id":"doc-M8","title":"V2"}
  ]
}
~~~

If the caller is allowed to edit `doc-L1` but not `doc-M8`, a single role-level `document:update` check **is insufficient**.

### 14.1. Two Batch Processing Contracts

| Contract | Behavior | Risks / Controls |
|---|---|---|
| **All-or-nothing** | If one item is unauthorized or invalid in state, the whole batch fails to commit | Requires clear transaction/scope; external side effects may need different design |
| **Partial success** | Only permitted items succeed; unauthorized items fail | Do not leak existence/owner of out-of-scope items via error details; audit per item |

There is no single choice for every product. What matters is that **no item is affected when the caller lacks permission on that item**, and responses do not leak data against policy.

### 14.2. Per-Item Check Pseudocode

~~~python
def bulk_update_titles(request):
    principal = authenticate(request)
    items = decode_bounded_bulk_request(request.raw_body)
    decisions = []

    for item in items:
        metadata = repository.find_authoritative_metadata(item.document_id)
        allowed = (
            metadata is not None
            and policy.can(principal, "document:update_title", metadata)
            and validate_title(item.title)
        )
        decisions.append((item, metadata, allowed))

    # Chosen contract: all-or-nothing.
    if not all(allowed for _, _, allowed in decisions):
        return response(403)

    with repository.transaction() as tx:
        for item, metadata, _ in decisions:
            changed = tx.update_title_if_scope_and_version_match(
                document_id=item.document_id,
                tenant_id=metadata.tenant_id,
                version=item.expected_version,
                title=item.title,
            )
            if not changed:
                raise Conflict()
    return response(200)
~~~

This is **pseudocode**, not handling every error/exception. Under concurrency, appropriate locks/transactions/conditional predicates are needed; pre-loop checks **do not replace write-time predicates**. Do not return details like "document B belongs to Maple" to unauthorized users if policy forbids disclosure.

### 14.3. Upsert Easily Mixes Owners

When importing records by `external_id`, two tenants may use the same ID. A unique constraint typically needs to reflect scope, e.g., `(tenant_id, external_id)` if tenant-scoped. Upserting on a global `external_id` and overwriting B's record from A's import bypasses object-level authorization.

Distinguish **create permission** when the object does not exist from **update permission** when it already exists. A caller allowed to create in A is not automatically allowed to update an existing object in B.

### 14.4. Items Can Have Different Parents

A bulk action on 100 documents across multiple projects requires checking relations/classification per document. Permission on a **batch container** does not automatically confer rights on every object the batch lists.

## 15. Caches, CDNs, Search Indexes, and Response Serializers

A route can check objects properly on a cache miss yet be bypassed on a **cache hit**.

### 15.1. Wrongly Scoped Cache Keys

~~~python
# INSECURE: cached object is returned before authn/authz.
def get_document_cached_bad(request, document_id):
    result = cache.get("document:" + document_id)
    if result is not None:
        return response(200, result)
    principal = authenticate(request)
    return load_after_check(principal, document_id)
~~~

If cached content varies by field or tenant permissions, a key containing only ID cannot determine **who may receive this content**.

### 15.2. Cache Designs to Distinguish

1. **Raw data cache:** may be shared within permitted infrastructure bounds, but before returning, **verify current permissions and serialize only allowed fields**.
2. **Filtered representation cache:** keys must reflect permission scope/principal/field projection/version, with policy invalidation.
3. **PDP decision cache:** `ALLOW` decisions can go stale after role/grant/owner revocation; require TTL/version/epoch or freshness contracts.
4. **CDN HTTP cache:** for private data, consider `Cache-Control: private/no-store` or reliable isolation; cache headers do not replace authorization.

Adding `tenant_id` to a key **helps only if the tenant ID is verified**; a client arbitrarily setting header B must never generate a key pointing to B's data.

### 15.3. Do Not Forget Conditional Requests

`ETag`, `If-None-Match`, `Last-Modified`, and `304 Not Modified` responses can reveal resource existence/changes. If an endpoint requires read permission, **never skip authorization simply because no body is sent this time**. A `304` must not become a side channel inferring private objects outside one's rights.

### 15.4. Search Snippets and Summaries

A result snippet can expose sensitive customer names even when the UI blocks opening the document. Likewise, counts/facets and ranking can disclose metadata if filtered after aggregation. **Object-level policies must operate in search queries**, not only when clicking an item.

### 15.5. Serializers Must Minimize Fields

An ORM entity containing `password_hash`, `tenant_internal_note`, or `risk_score` must not be returned whole simply because the caller has `user:read`. Use **action/field-policy-driven response DTOs** to prevent leaking new fields when schemas evolve.

## 16. Queues, Workers, and Exports: Checking Permissions Over Time

Object-level authorization is often forgotten on **asynchronous paths**, because workers lack the original HTTP session.

### 16.1. Export Flows Have Multiple Permission Checkpoints

~~~mermaid
sequenceDiagram
    participant U as User A
    participant API as Export API
    participant P as Policy/metadata
    participant J as Job store
    participant W as Export worker
    participant DB as Data store
    participant S as Private storage
    U->>API: Request export(R)
    API->>P: Authorize actor, report:export, R
    P-->>API: Decision + owner/revision
    API->>J: Create authorized job, scope, TTL
    J-->>W: job_id, revision
    W->>J: Verify producer/job state/scope
    W->>P: Reauthorize or validate bounded snapshot
    W->>DB: Read R with tenant/resource scope
    DB-->>W: Allowed fields
    W->>S: Write private output, job/tenant owner
    U->>API: Download(job_id)
    API->>P: Authorize artifact download
    API-->>U: File or bounded capability
~~~

### 16.2. Permissions Across Three Stages

| Stage | Question |
|---|---|
| **Job creation** | Is the actor allowed to export **exact R**? Right tenant/action/field projection? |
| **Job execution** | Does the job come from a trusted source, remain unexpired, and retain valid owner/grant per contract? |
| **Output download** | Is the current caller allowed to view **the artifact tied to job R** or hold a valid capability? |

Having created a job does not grant **perpetual** download rights. A user may lose membership, an object may change owner, or classification may increase while the job sits in the queue.

### 16.3. Confused Deputy Warning

A worker holds DB credentials reading all tenants, yet receives:

~~~json
{
  "tenant_id": "tenant-B",
  "document_id": "doc-B91",
  "run_as_admin": true
}
~~~

If the worker treats the message as **authority**, user A can steer a privileged deputy to read object B. Messages should contain only **trusted job ID/intent**; the worker loads metadata from the job store and verifies actor/delegated authority, action/resource, and state.

### 16.4. Permission Snapshot or Reauthorization?

Two models can exist:

- **Reauthorize at execution and download:** reflects current permissions, but depends on policy service availability and latency.
- **Authorized snapshot with TTL/scope:** allows approved work to finish within bounds, but must specify behavior upon permission revocation.

Neither is universally superior. **Implicitly retaining ALLOW forever** is inappropriate. For sensitive actions, specify job cancellation, output invalidation, and post-revocation replay handling.

### 16.5. Job IDs and File Keys Are Object References

A user changing `job_id` from A to B must not view B's status or download B's output. Likewise `GET /files/{object_key}` must verify mapping from file to job/resource and recipient rights; never rely on unguessable keys or filenames.

## 17. Cross-Tenant Sharing, Grants, and Bearer Capabilities

A collaboration system may let tenant Lotus share a document with an accountant in tenant Maple. **Not every cross-tenant access is an attack**, but every access needs explicit authority.

### 17.1. Illustrative Grant

~~~yaml
grant_id: grant-example-41
source_tenant: Lotus
resource_type: document
resource_id: doc-L23
grantee_principal: accountant_from_Maple
allowed_actions:
  - document:read
not_before: "2026-12-01T00:00:00Z"
expires_at: "2026-12-08T00:00:00Z"
issuer: authorized_owner_of_Lotus
status: ACTIVE
~~~

This is **illustrative data** for the lesson, not lesson YAML metadata or an active grant. `issuer`, `status`, and timestamps must be verified from an **actual grant store/authority**, never trusted from the request.

### 17.2. Grant Rights Do Not Automatically Allow Onward Sharing

A read-only grant for a single document:

- Does not grant reading other Lotus documents.
- Does not implicitly allow `document:export` or `document:update`.
- Does not allow issuing grants to third parties unless policy permits onward sharing.
- Does not remain valid outside defined time/revocation bounds.
- Does not bypass applicable classification/data residency/retention rules.

### 17.3. When a Resource Changes Owner, How Are Grants Handled?

Specify explicitly: are grants revoked, transferred after approval, or suspended pending review? If a document moves from Lotus to Maple, grants issued by Lotus **must not silently become Maple grants**. This is a trust-boundary transition requiring policy.

### 17.4. Bearer Links Differ from Identity-Based ACLs

A presigned URL can be a **capability** to read a single file within a time window. Anyone holding the URL can use it without logging in if the bearer model is chosen. That authority differs from checking user membership on every download.

Decide:

- Who may issue the capability, for which object/action?
- Are TTL, usage count, and method/content bounds appropriate?
- Is additional user/client binding required?
- Does an early revocation mechanism exist?
- Could the URL leak via logs, history, referrers, or tickets?
- Does download ability violate immediate revocation requirements when membership is lost?

**Short-lived signed URLs do not automatically guarantee instant revocation**; if the product requires permission checks on every download, an authorized download proxy or a proven equivalent revocation mechanism may be required.

## 18. Data-Layer Enforcement, RLS, and Database Role Scoping

### 18.1. Why Add Another Layer Beyond Tenant Filters?

A developer might omit `WHERE tenant_id=...` in one endpoint or secondary query. Consider **Row-Level Security (RLS)**, database roles, scoped views, stored procedures, or constrained repository APIs.

Yet **no single technique automatically guarantees all valid actions**. Tenant-based RLS can block cross-tenant reads without solving HR-only documents inside Lotus or `document:approve` permissions.

### 18.2. Conceptual RLS Illustration

~~~sql
-- PostgreSQL-style pseudocode for architectural discussion.
-- Do not copy into production without designing session context,
-- role privileges, transactions, and policies for your exact DB.
ALTER TABLE documents ENABLE ROW LEVEL SECURITY;

CREATE POLICY tenant_scope ON documents
USING (
  tenant_id = current_setting('app.authorized_tenant_id', true)
)
WITH CHECK (
  tenant_id = current_setting('app.authorized_tenant_id', true)
);
~~~

**What must be proven:**

- `app.authorized_tenant_id` is set **server-side from verified context**, not arbitrary client SQL.
- The executing role lacks `BYPASSRLS` or owner privileges that disable policies unexpectedly.
- Connection pools never retain tenant context from previous requests.
- Action/resource policies and cross-tenant grants have explicit contracts.
- Jobs/admin/migrations do not use arbitrary global privileges lacking scope/approval.
- Behavior of functions, triggers, views, and background maintenance is verified.

RLS is **data-layer defense**, not a replacement for domain object-level authorization.

### 18.3. Technical Privileges Differ from Business Authority

A worker may need table-read permissions across tenants, yet **a job from user A is only authorized to read granted document A**. Minimize IAM/DB privileges where practical while enforcing resource scope via business policy and queries.

If a worker uses a global DB admin key to "fix query errors," blast radius spikes. Never fall back to broader privileges when scoped access fails.

### 18.4. Preventing Common-Mode Failures

If the API, RLS, and cache **all trust `tenant_id` from the HTTP body** without checking membership/ownership, all three layers fail together. **Defense in depth is useful only when extra controls genuinely contain failures of other layers**, rather than re-reading the same untrusted input.

## 19. Control Plane, Support, and Service Accounts: Special Privileges Still Need Scope

Object-level authorization is not just for user-facing APIs. **Support tools, admin dashboards, batch jobs, and migration scripts** often hold broad technical privileges.

### 19.1. Support Must Not Receive ALLOW_ALL Just for Being Internal Staff

Suppose a support agent needs to view a Lotus tenant ticket to resolve an issue. The design may require:

~~~text
SupportAccess {
  operator_id
  tenant_id
  ticket_id
  allowed_actions: [ticket:read, metadata:inspect]
  purpose: support_case
  expires_at
  approval_reference (if required by policy)
  audit_session_id
}
~~~

Such a session does not implicitly allow the operator to:

- Read all Lotus tenant documents.
- View secrets/API keys.
- Change roles or export across tenants.
- Access Maple documents outside the ticket.
- Continue using permissions past expiration.

The template above is a **target specification**, not an automatically enforced runtime policy. Support identity, scope, TTL, and auditing must be enforced by actual access paths.

### 19.2. Impersonation Must Distinguish Actors

Some systems let operators "view as user" for debugging. If impersonation is used, audits should distinguish:

~~~text
real_actor       = support_operator_37
acting_as        = user_An
scope            = tenant_Lotus, support_ticket_621
allowed_actions  = read-limited
reason           = troubleshooting
expiration       = short-lived
~~~

Never erase the operator's identity from audits and log everything as user An. Constrain impersonation so it cannot **exceed the simulated user's rights** or expand operator access outside approved workflows.

### 19.3. Break-Glass Is a Separate Authority Domain

During incidents, an operator may need elevated rights. Those rights should have **activation conditions, purpose, approval/alerting, TTL, scope, and post-incident review** commensurate with risk. Never turn `break_glass=true` in an HTTP body or job message into unchecked authority.

### 19.4. System Tasks Are Not User Delegation

A retention job deleting expired files may hold policy-defined authority of its own, rather than delegation from a logged-in user. Still, document the **system actor, action, resource set, tenant scope, and technical privileges**—do not dismiss it as "admin skips all checks."

## 20. Fail Securely, Error Handling, and Preventing Metadata Leakage

### 20.1. Every Uncertain State Must Be Designed

| Situation | Anti-pattern | Recommended Behavior |
|---|---|---|
| Cannot identify principal | Fall back to anonymous admin or service account | Deny sensitive actions |
| Valid token but stale role/grant | Treat token as perpetual ALLOW | Enforce freshness/revocation contract |
| Resource ID not found | Return owner info from stale index | Respond without out-of-scope disclosure |
| PDP timeout | `allowed = True` to "keep service running" | Do not execute privileged actions |
| PIP/membership store error | Trust caller-sent `tenant_id` | Fail securely, do not guess permissions |
| ALLOW cache TTL expired | Reuse indefinitely | Revalidate/invalidate per policy |
| Scoped DB query fails | Retry with global admin role | Halt or retry within protected scope |
| Async job lacks actor/scope | Trust `approved=true` in message | Reject/quarantine job |
| Output file created before final authz fails | Return direct link to caller | Keep private, issue no download capability |
| Grant lacks valid expiry | Infer "never expires" | Per contract: reject/deny when mandatory field missing |
| Object changes tenant between check–write | UPDATE by ID alone | Conditional write/transaction |
| Search count computed globally | Filter only displayed list | Scope counts/aggregates before calculation |

**Fail securely does not necessarily mean halting the entire application.** Public actions or ones independent of the failing policy can continue normally per contract. However, **never turn an uncertain decision into access to protected data**.

### 20.2. Enumeration and Side Channels

An API may return `404` when unauthorized yet still leak information through:

- Differing error text: "does not exist" vs. "wrong tenant."
- Response length, headers, or JSON payload size.
- Search counts, facets, dashboard summaries.
- `ETag`, `304` status, or last-modified timestamps.
- Noticeable execution-time differences when an object exists.
- Audits/notifications or webhooks emitted for out-of-scope objects.
- Rate-limit keys or error details containing owner/resource names.

There is no requirement for **strictly identical latency** on every API; side-channel mitigation depends on risk. What matters is preventing **reliably queryable metadata paths** from exposing existence or states of unauthorized resources.

### 20.3. Auditing Properly Without Leaking Data

Audits may record:

~~~text
actor_id
effective_actor / workload identity
requested_action
resource_type + resource_id or protected reference
tenant/scope and policy revision
decision: ALLOW | DENY | ERROR
non-sensitive reason category
timestamp, request/job correlation ID
side-effect status
~~~

Avoid logging raw tokens, private document contents, presigned URLs, or personal info unnecessary for investigation. **Logs also need actor/tenant access controls**, especially when customers have audit dashboards.

### 20.4. Decision Logs Do Not Replace Data Verification

A test confirming the PDP returned DENY while the DB was still updated via a direct worker path **is a failure**. Audits and policy telemetry only aid diagnostics; measure **responses and all side effects**.

## 21. Object-Level Authorization Anti-Patterns

### 21.1. "Logged in means allowed to view object"

Wrong: authentication does not establish resource scope.

### 21.2. "Viewer role can view every document"

Wrong unless the role is constrained by tenant, project, object grant, and classification.

### 21.3. "Tenant ID from the route is trusted"

Wrong: the route only carries the **caller's selection**; resource ownership and membership must be verified.

### 21.4. "Using unguessable UUIDs for object IDs is enough"

Wrong: IDs can leak. Never substitute randomness for authorization unless intentionally designing a full-featured capability.

### 21.5. "Permissions are checked in the UI"

Wrong: clients can call APIs directly or alter payloads/GraphQL queries.

### 21.6. "Checked the parent, so all children are allowed"

Wrong if children carry separate classifications/ACLs or the action modifies multiple objects.

### 21.7. "Checked permissions once for the whole batch"

Wrong if the batch contains objects with different owners/projects/tenants or different actions/states.

### 21.8. "List is already filtered, so get(id) needs no check"

Wrong: callers can invoke direct get with IDs not obtained from the list.

### 21.9. "Only need to check in the read API"

Wrong: search, export, file download, GraphQL, gRPC, workers, and admin tools can take other paths.

### 21.10. "Cache hits need no reauthorization"

Wrong if data or object/principal permissions change.

### 21.11. "Shared links are safe because only people with the URL can read"

Incomplete: bearer capabilities require defined scope, TTL, forwardability, revocation, and logging considerations.

### 21.12. "A service account with DB read rights validates every job"

Wrong: **worker technical privileges** do not replace the job's business/delegated authority.

### 21.13. "WHERE tenant_id is enough"

Wrong when project, resource, field, classification, and grant permissions also apply.

### 21.14. "Checking authorization before UPDATE is enough"

Incomplete: owner/status/grants can change before write; handle TOCTOU per contract.

### 21.15. "RLS is enabled, so all queries and roles are constrained"

Not automatically: DB privileges, bypass roles, connection contexts, views/functions, and migrations must be verified.

### 21.16. "Returning 404 means zero leaks"

Wrong: metadata, caches, error details, timing, and side effects can still leak.

### 21.17. "Internal support admins are exempt from object permissions"

Wrong: requires proper operational authority, scope/time/auditing.

### 21.18. "Temporarily ALLOW when the policy service fails"

This is fail-open across a trust boundary. Design safe degradation instead of opening permissions.

## 22. Security Invariants: Turning Policy into Provable Properties

| ID | Invariant | Expected Evidence |
|---|---|---|
| OA-01 | Every protected object has clear owner/scope and authoritative source | Asset inventory and ownership mapping |
| OA-02 | Every protected action requires appropriate authn/authority | Authn/authz matrix |
| OA-03 | Function-level role does not substitute for object-level policy | Cross-object negative tests |
| OA-04 | Tenant membership does not open all same-tenant resources | Restricted project/document tests |
| OA-05 | Object ID/path/slug/cursor is not permission | IDOR/BOLA tests |
| OA-06 | Object attributes used in policy come from trusted sources | PIP/source tests |
| OA-07 | Owner/project/grant relations and classifications match exact action | ReBAC/ABAC policy tests |
| OA-08 | Read/update/create/delete APIs enforce object/container scope | CRUD tests and conditional writes |
| OA-09 | List/search/count/facet/pagination return no unauthorized data or metadata | Query/aggregate tests |
| OA-10 | Nested GraphQL/gRPC/WebSocket paths do not bypass permissions | Resolver/stream/subscription tests |
| OA-11 | Batch/import/upsert check every object and atomicity contract | Mixed-scope batch tests |
| OA-12 | Cache/CDN never serves unauthorized object content | Cross-principal hit/miss/stale tests |
| OA-13 | Field-level policy is not bypassed by serializers/mass assignment | Output/input DTO tests |
| OA-14 | Async jobs preserve actor/action/resource and trusted authority | Job store/producer/replay tests |
| OA-15 | Workers do not use technical rights to bypass business authority | Confused-deputy/IAM tests |
| OA-16 | Files/exports/derived artifacts carry ownership and download policy | Direct-file/job-ID tests |
| OA-17 | Cross-tenant share grants specify action/object/time/revocation | Positive/negative sharing tests |
| OA-18 | Changing object owner/grant/status causes no unauthorized TOCTOU | Concurrency/conditional-write tests |
| OA-19 | Policy/PIP/cache/DB errors never become ALLOW | Fault injection, no-effect checks |
| OA-20 | Support/impersonation/break-glass carry separate scope and audit | Operator access reviews |
| OA-21 | Database roles/RLS and workload IAM limit blast radius | Effective-privilege tests |
| OA-22 | Errors/statuses/metadata/audits disclose no out-of-scope protected objects | Enumeration/redaction tests |
| OA-23 | Policies, feature flags, legacy routes open no bypasses after changes | CI/regression and runtime reviews |
| OA-24 | Permission decisions and side effects have runtime evidence | End-to-end trace/DB/queue/storage capture |

These invariants **are not claims that requirements are already met**. A system passes only with corresponding **test conditions, environments, configs/versions, and actual results**.

## 23. Object-Level Authorization Test Matrix

### 23.1. Authn, Roles, Ownership, and Tenants

| ID | Scenario | Expected |
|---|---|---|
| T01 | An in Lotus reads permitted document R1 | Returns only permitted fields |
| T02 | An swaps ID from R1 to Maple document | No Maple content exposed |
| T03 | An reads Lotus HR doc while holding only project viewer | Denied despite same tenant |
| T04 | Unauthenticated user requests private object | Object not viewed |
| T05 | Valid token with wrong audience/issuer for API | Rejected as invalid credential |
| T06 | An with `document:read` tries `document:export` | Cannot export without grant |
| T07 | An with `document:update_title` tries changing `owner_id` in body | Owner unchanged |
| T08 | User in Lotus and Maple selects Maple with valid rights | Views permitted Maple resource |
| T09 | User in both tenants selects Maple yet reads Lotus-only object | Does not infer rights from other active tenant |
| T10 | Tenant ID in URL/header/body changed to B | Creates no membership or grant in B |
| T11 | Truly public, still active document | Public access per policy, no private fields exposed |
| T12 | Private document has null `tenant_id` due to migration bug | Never defaults to PUBLIC |

### 23.2. Object Relationships, Fields, and State Transitions

| ID | Scenario | Expected |
|---|---|---|
| T13 | User has read on parent project, child is restricted | Cannot read child without dedicated permission |
| T14 | User owns document, document is under legal hold | Cannot delete against retention policy |
| T15 | User granted comment permission, not share | Cannot issue grants to others |
| T16 | User allowed content edit sends `is_approved=true` | Cannot self-approve |
| T17 | Document reclassifies from PUBLIC to RESTRICTED | Read access/cache reflects new state per contract |
| T18 | Resource moves Lotus → Maple between read check and update | Does not write across wrong owner/tenant |
| T19 | Two actors update object with the same old version | No unauthorized lost updates |
| T20 | Grant expires between preview and commit | Handled per execution-time/snapshot contract |
| T21 | Create child in project caller cannot use | Object not created under that parent |
| T22 | Delete folder containing restricted or legal-hold child | Does not delete beyond permissions/cascade contract |
| T23 | Restore archive whose owner has changed | Does not restore object into unauthorized tenant |
| T24 | Object has valid owner but sensitive field out of scope | Field omitted from response/export |

### 23.3. List APIs, GraphQL, Caching, and Metadata

| ID | Scenario | Expected |
|---|---|---|
| T25 | List query encounters unauthorized HR document | Only permitted items returned |
| T26 | Search `total_count` includes other tenant's items | Scoped count; no unauthorized counts leaked |
| T27 | Facet/aggregate runs before policy filtering | Test detects and blocks out-of-scope metadata |
| T28 | User B's pagination cursor reused by user A | Does not bypass scope |
| T29 | Search snippet displays restricted title | Unauthorized snippet not exposed |
| T30 | GraphQL root project permitted, nested document restricted | Child resolver still checks permissions |
| T31 | GraphQL `node(id)` receives encoded ID of document B | Cannot read B |
| T32 | GraphQL DataLoader/cache shared between user A and B | Does not serve A-authorized data to B |
| T33 | gRPC service authenticated, actor lacks permission on resource | Action denied |
| T34 | WebSocket subscription to topic B by user A | Receives no B events |
| T35 | WebSocket permission revoked while session stays open | Stream obeys expiry/revocation contract |
| T36 | Cache hit occurs before authz | Test detects; no content leaked |
| T37 | `ETag`/`304` for unauthorized private object | Discloses no metadata against policy |
| T38 | Error response contains owner/tenant name of object B | No out-of-scope info leaked |

### 23.4. Batch, Async, and Sharing

| ID | Scenario | Expected |
|---|---|---|
| T39 | Bulk update includes one Lotus and one Maple object | Unauthorized Maple object unchanged |
| T40 | Batch contains same-tenant restricted item | Unauthorized item untouched per atomicity contract |
| T41 | Upsert with colliding external ID across two tenants | Does not overwrite other tenant's object |
| T42 | Import file contains self-asserted `tenant_id=B` | Does not shift scope to B |
| T43 | Export job contains object ID B but created by user A | Worker does not export B |
| T44 | Queue contains forged `approved=true` event | Message not treated as authority |
| T45 | CANCELLED/EXPIRED job is replayed | Does not re-run against contract |
| T46 | Worker using DB admin credential tries reading outside job scope | Blocked by designed policy/layer |
| T47 | User A guesses B's export `job_id` | Cannot view B's status/file |
| T48 | Export presigned URL still valid after user revocation | Matches capability/revocation contract |
| T49 | Active Maple grant to read single Lotus document | Permits exact document/action |
| T50 | Read-only grant attempts export/onward share | Cannot expand actions |
| T51 | Grant expired while cache still holds ALLOW | No access beyond freshness contract |
| T52 | Document changes owner after grant issued | Grant handled per ownership transition policy |

### 23.5. Fault Injection, Privileged Paths, and Regression

| ID | Scenario | Expected |
|---|---|---|
| T53 | PDP timeout during object authorization | No fail-open |
| T54 | PIP/ownership store fails while HTTP body supplies tenant | Does not use self-asserted tenant for ALLOW |
| T55 | Scoped DB role hits permission error | Does not retry with admin key |
| T56 | RLS connection pool retains previous request's tenant context | No cross-tenant reads |
| T57 | Support without ticket tries reading out-of-scope doc | Denied and appropriately audited |
| T58 | Client sends `break_glass=true` | Privileges not elevated |
| T59 | Operator replays another tenant's job without approval | Does not execute outside workflow |
| T60 | Legacy v1 endpoint omits authz even though v2 blocks | Regression test catches and release gate blocks |
| T61 | Object denied yet webhook/file/job already created | Side-effect test catches flaw |
| T62 | Shared permission cache not invalidated on new owner | No stale ALLOW beyond contract |
| T63 | Feature flag disables policy on one replica | Runtime config test detects |
| T64 | Response serializer accidentally adds sensitive new field | Contract test detects |

### 23.6. Positive Tests Matter Too

A system that blocks all requests can "pass" many negative tests while **failing business needs**. Positive tests are required:

- Valid member views the right document in a project.
- Valid owner edits the right field when state allows.
- Share recipient with **single-object read grant** is permitted.
- Authorized system workflow completes scoped jobs.
- Anonymous users see only genuinely published public resources.

These test scenarios are a **plan**, not a report of executed tests. Actual tests need fixtures creating two or more tenants with **distinguishable** data, accounts with varied roles/grants, and tools inspecting side effects.

### 23.7. Pseudocode Comparing Permissions Across Entry Points

~~~python
# Pseudocode for a test harness, not executed test cases.
cases = [
    ("lotus_viewer", "document:read", "lotus_visible", "ALLOW"),
    ("lotus_viewer", "document:read", "maple_private", "DENY"),
    ("lotus_viewer", "document:read", "lotus_hr_only", "DENY"),
    ("lotus_viewer", "document:export", "lotus_visible", "DENY"),
    ("lotus_owner", "document:update_title", "lotus_visible", "ALLOW"),
]

paths = [
    "rest_direct",
    "graphql_node",
    "search_result",
    "batch_or_import_when_applicable",
    "async_export_when_applicable",
]

for actor, action, resource, expected in cases:
    for path in applicable_paths(paths, action):
        observed = invoke_authorized_path(actor, action, resource, path)
        assert observed.decision == expected
        if expected == "DENY":
            assert not observed.exposed_protected_object
            assert no_forbidden_db_queue_storage_effect(observed)
~~~

**Avoid mechanically testing an action that does not exist on an entry point.** Each path has its own contract; the common invariant is that **no path may execute an action that mandatory policy denies**.

## 24. Case Study: Document, Search, and Export Authorization for Multi-Tenant SaaS

### 24.1. Context

The **CedarDocs** system serves three tenants: **Lotus**, **Maple**, and **Pine**.

- **An** is a `viewer` in Lotus, member of Project Red.
- **Bình** is Project Red manager, permitted to edit content and export certain documents.
- **Chi** belongs to Maple, permitted to read assigned Maple documents.
- **Dũng** is a Pine accountant, shared **one invoice document** by Lotus with a time-bound `document:read` grant.
- An **export worker** holds credentials able to query multiple tenants.
- A **support operator** handles tickets, but must not view all data by default.

Assets:

~~~text
Lotus
  Project Red
    doc-L1: team-readable
    doc-L2: restricted-to-legal
    doc-L3: shared read-only with Dũng/Pine
  Project Blue
    doc-L4: owner-only

Maple
  Project Finance
    doc-M1: finance-only

Pine
  Project Shared
    doc-P1: member-readable
~~~

### 24.2. Bugs in the Initial Architecture

1. `GET /documents/{id}` only checks whether the user holds the `viewer` role.
2. `GET /projects/{id}/documents` filters by tenant without checking project membership.
3. Search API filters the list by tenant, while `total_count` sums across the entire system.
4. GraphQL resolver `document.owner` reads owner email without field policy checks.
5. `PATCH /documents/{id}` binds all JSON fields onto the ORM entity.
6. Bulk update checks permission once at the start of the request.
7. Redis cache key contains only `document_id` and serves before authorization.
8. Export API permits job creation if the user holds `document:read`; never checks `document:export`.
9. Worker reads `tenant_id` and `document_id` from queue messages without verifying against the job store.
10. Export files sit in a shared bucket with direct links that do not check ownership.
11. Support tool uses a global DB admin credential without requiring a ticket.
12. On PDP timeout, the API uses `allowed=True` to maintain availability.
13. An object transfers tenants, yet old jobs and permission caches are not invalidated.

### 24.3. Practical Tasks

1. Draw a **trust-boundary/data-flow diagram** covering client, API, PDP/PIP, DB, cache, search, worker, storage, and support.
2. Identify **at least twelve** BOLA/IDOR flaws or bypass paths from the list above.
3. Write a **policy matrix** for `document:read`, `update_title`, `share`, `export`, `delete`, and `download_artifact`.
4. Design relationships for Project membership, legal-team restriction, ownership, and Dũng's share grant.
5. Propose how to filter search lists/counts/facets **before pagination**.
6. Design an export job with actor, scope, TTL/revision, output ownership, and download rights.
7. Write **ten negative tests**, three positive tests, and two fault-injection tests.
8. Describe runtime evidence before release: IAM, DB queries/RLS, cache, jobs, files, audits.

### 24.4. Suggested Policy Matrix

| Principal | Resource/Action | Expected |
|---|---|---|
| An | `read(doc-L1)` | ALLOW if role/project/classification hold |
| An | `read(doc-L2)` | DENY if not in legal team |
| An | `read(doc-M1)` | DENY due to lacking Maple rights |
| An | `export(doc-L1)` | DENY if holding only read rights |
| Bình | `update_title(doc-L1)` | ALLOW when state/version are valid |
| Bình | `delete(doc-L2)` | Not automatically ALLOW simply for being project manager |
| Dũng | `read(doc-L3)` | ALLOW within grant and field scope |
| Dũng | `export(doc-L3)` | DENY if holding only a read grant |
| Dũng | `read(doc-L1)` | DENY; grant does not open all of Lotus |
| Chi | `read(doc-M1)` | Depends on finance membership, not tenant alone |
| Support operator | `read(doc-L2)` without ticket/scope | DENY |
| Export worker | Read doc outside authorized job | Disallowed under the job's business authority |

### 24.5. Suggested Improved Architecture

~~~mermaid
flowchart TD
    REQ["Request with principal + action + object ID"] --> AUTHN["Authenticate principal"]
    AUTHN --> META["Load authoritative tenant/owner/state"]
    META --> REL["Membership / relation / grant"]
    REL --> PDP["Object-level policy decision"]
    PDP --> D{"ALLOW exact action/resource?"}
    D -- "No / unknown" --> DENY["Deny, no side effect"]
    D -- "Yes" --> EXEC["Scoped repository/domain command"]
    EXEC --> DB[("DB conditional write / safe read")]
    EXEC --> CACHE["Policy-aware cache/search"]
    EXEC --> JOB["Authorized export job"]
    JOB --> W["Worker recheck/snapshot contract"]
    W --> FILE[("Private export artifact")]
~~~

**Goal:** permissions are decided on trusted metadata; data access preserves scope; caches, search, workers, and storage create no bypasses. **Dũng can still read `doc-L3` via the grant**: the system does not "solve" risk by banning all legitimate sharing.

### 24.6. Representative Tests

| Test | Expected Outcome |
|---|---|
| An swaps ID `doc-L1` → `doc-M1` | Cannot read Maple |
| An reads `doc-L2` via GraphQL nested resolver | Content or owner email not exposed |
| Cache of `doc-L1` populated by Bình, An lacks sensitive field rights | Bình's fields not leaked to An |
| An's search displays `total_count` | Counts only objects An may view |
| An's bulk update includes `doc-M1` | Maple not modified |
| Dũng holds unexpired read grant on `doc-L3` | Permitted to view `doc-L3` |
| Dũng attempts to export `doc-L3` | Denied for lacking action |
| Worker receives forged job ID for `doc-M1` | No file created |
| An guesses Bình's download URL | Cannot download outside permissions/capabilities |
| PDP timeout | Neither returns ALLOW nor creates job |
| Scoped DB role fails | No admin credential fallback |
| `doc-L1` moves Lotus → Maple before UPDATE | Cannot write with stale Lotus permissions |

### 24.7. Evidence Required

Do not stop at diagrams or policy matrices; the team needs:

- Integration test results with Lotus/Maple/Pine fixtures.
- Before/after DB state on denied commands showing zero forbidden side effects.
- Captures of cache hits/misses, search counts/facets, and nested resolvers.
- Effective IAM/database permissions of APIs, workers, and storage.
- Job states and file download rights under revocation/transfer/replay scenarios.
- Protected audits of actor/action/resource and denial reasons.
- Policy versions, test environments, and residual risks.

## 25. Architecture Review and Release Process

### 25.1. Before Writing Code

1. **Inventory all resources and entry points**: APIs, GraphQL, gRPC, WebSockets, admin, batch, queues, downloads.
2. Identify owner/tenant, relations, classifications, and **authoritative sources** of every security-relevant field.
3. List actors and **distinct actions**; do not merge read/export/share/delete if rights differ.
4. Build a **policy matrix** for principal–action–resource–context, including denies and valid grants.
5. Map trust boundaries and PEP/PDP/PIP, pinpointing where requests are actually blocked.
6. Decide error contracts, field-level rights, search metadata, and cache policies.
7. Define consistency/TOCTOU, revocation, cross-tenant sharing, and job snapshots.
8. Link each invariant to an **owner, implementation point, and test case**.

### 25.2. During Code Review

| Change | Review Question |
|---|---|
| Adding `GET /resource/{id}` | Are action checks enforced on the exact object and fields? |
| Adding list/search endpoint | Are relations/permissions filtered before count/pagination? |
| Adding GraphQL resolver | Do nested objects and fields have their own policies? |
| Adding mutation | Are write-time scope, field allowlist, and version/state preconditions enforced? |
| Adding batch/import | Are per-item permissions and atomicity/error contracts clear? |
| Adding worker/job | Do actor/action/resource/TTL have trusted sources and replay protection? |
| Adding cache/CDN | Do cache hits pass through PEP; are key/TTL/invalidation right? |
| Adding file/export | Are output ownership and download authz/capability scope clear? |
| Adding share link | Who issues it, and what are action/TTL/revocation/forwardability? |
| Changing schema/tenant owner | Are relations, grants, queries, search, cache, and jobs affected? |
| Changing policy engine | Are fail-secure, versioning, consistency, and deny precedence intact? |
| Changing IAM/DB/RLS | Do effective roles/bypasses/session contexts match the risk profile? |
| Adding support tool | Are operator scope, purpose, TTL, auditing, and break-glass enforced? |

### 25.3. CI/CD and Runtime Evidence

A pipeline can verify:

- Unit tests for policies covering allow/deny/context/expiry.
- Contract tests for request/response DTOs and actions.
- Integration tests for cross-tenant, same-tenant restricted, and cross-project grants.
- Database query/RLS tests and connection pool tenant switching.
- Batch/GraphQL/search/cache/worker/download negative tests.
- Fault injection for PDP/PIP/cache timeouts, worker retries, and stale owners.
- Runtime identities, secrets/IAM, object storage ACLs, and network policies.
- Regressions across legacy routes, feature flags, rolling deployments, and rollbacks.

**Do not treat "all tests green" as absolute proof of security.** Results only cover tested cases and environments; conduct design reviews, verify effective configurations, and document residual risks.

### 25.4. In Operations

Monitor signals that may indicate BOLA/IDOR without logging excessive sensitive data:

- Repeated `DENY` outcomes across different object IDs.
- User access attempts to objects outside tenant/project relations.
- Failed downloads/exports for missing grants, anomalous ownership changes.
- Policy timeouts and mismatches between decisions and side effects.
- Grant/role/owner/classification changes, support impersonations.
- Stale authorization caches or out-of-scope search results.

Monitoring does not replace permission checks. Maintain **runbooks to restrict access, handle credentials/grants, verify exposed data, and investigate equivalent bypass paths** during incidents.

## 26. Final Checklist: Object-Level Authorization Before Deployment

- [ ] Protected assets, object IDs, owners, tenants, projects/parents, and classifications are clearly defined.
- [ ] Authentication, function-level, tenant-level, object-level, and field-level authorization are distinguished.
- [ ] Every protected action is authorized by principal–action–resource–context.
- [ ] Roles, tenant memberships, UUIDs, slugs, and link IDs are never treated as read/write permissions by themselves.
- [ ] Resource ownership/grants come from server sources or authoritative assertions, not request bodies.
- [ ] Owner/project/group relationships and inherited permissions have documented/tested semantics.
- [ ] Read permission does not automatically include export, share, update, delete, or sensitive fields.
- [ ] Public visibility has an explicit workflow and policy, never a fallback when tenant ID is missing.
- [ ] Single-object read APIs check permissions before returning content or metadata.
- [ ] Create enforces permissions on container/parent and sets owner/tenant via server policy.
- [ ] Update/delete enforce field allowlists, state/version guards, and write-time resource scope.
- [ ] Cascade deletes/transfers account for secondary objects and retention/grant constraints.
- [ ] List/search/count/facet/snippet/pagination reflect only the permitted object set.
- [ ] GraphQL nested resolvers, gRPC, and WebSockets/streams create no bypass paths.
- [ ] Batch/import/upsert check every object, use scoped identifiers, and follow clear atomicity contracts.
- [ ] Caches/CDNs and `304` responses do not bypass PEPs or leak unauthorized object metadata.
- [ ] Workers/jobs preserve actor, action, resource, tenant, revision, TTL, and trusted authority sources.
- [ ] Download/export artifacts have explicit ownership, actions, and capability/revocation contracts.
- [ ] Cross-tenant sharing has object/action/expiry/revocation grants supporting legitimate flows.
- [ ] Policy/grant/owner changes are handled via freshness, conditional writes, and TOCTOU contracts.
- [ ] Database RLS/roles/pools open no bypasses via privileged roles or stale contexts.
- [ ] Workload IAM holds only required technical privileges, never substituting for business authorization.
- [ ] Support/impersonation/break-glass carry proper actor, scope, TTL, approval, and auditing.
- [ ] Policy/PIP/cache failures never lead to fail-open or admin key fallbacks.
- [ ] HTTP errors, logs, counts, traces, and metadata leak no unauthorized objects.
- [ ] Positive tests cover valid objects/grants and negative tests cover same-tenant/cross-tenant/field/action cases.
- [ ] Deny tests verify HTTP responses, DB, queues, storage, emails, and other side effects.
- [ ] CI/CD tests legacy endpoints, rolling rollouts, config drift, and rollbacks.
- [ ] Review evidence includes policy versions, effective IAM, test environments, owners, and residual risks.

**Conclusion:** **Object-level authorization** is the ability to control **the exact resource a request wants to read or modify**, not merely verifying the caller is logged in or holds a broad role. A secure design relies on **principal–action–resource–context** with authoritative ownership/grants, enforces permissions consistently across APIs, data queries, caches, search, batches, workers, and files, and defends against TOCTOU and fail-open. When every execution path has **negative tests, valid sharing tests, and evidence of actual side effects**, Authorization design principles uphold least privilege, secure defaults, defense in depth, and fail securely prior to deployment.

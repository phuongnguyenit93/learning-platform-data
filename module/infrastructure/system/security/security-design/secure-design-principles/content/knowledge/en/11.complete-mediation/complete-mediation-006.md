# Checking Tenant Boundaries Under the Complete Mediation Principle

## 1. Why Can't Tenant Boundary Checks Be Performed Just Once?

In a **multi-tenant** system, multiple customers or organizations (*tenants*) share an application, a cluster of services, or part of the data infrastructure. A primary goal is ensuring that users and services of tenant A **cannot read, modify, delete, or affect** tenant B's resources without explicitly granted cross-tenant sharing permissions.

The **Complete Mediation** principle requires that **every access to a protected object must undergo an appropriate authorization check**. One must never assume that a decision made at an earlier point will remain valid for all subsequent resources, actions, times, or processing paths.

For example, a user holds a valid token with the `invoice_viewer` role in tenant A. They call `GET /invoices/inv-B72` to view tenant B's invoice. **Successful authentication is not permission to access invoice B.** The system must check identity, role, tenant scope, **and the specific object** before returning data.

Flaws can appear even when the main endpoint does things right:

- Search APIs filter by tenant on the first page but omit filtering during pagination.
- Export APIs use a worker with global privileges and trust `tenant_id` inside the job payload.
- Caches use keys containing only `invoice_id` and return another tenant's data.
- Attachment download paths use long-lived URLs and stop enforcing permissions per policy requirements.
- Operational support endpoints or GraphQL resolvers do not share the same authorization check.
- A member's permissions were revoked, yet cached permissions or old jobs continue running past committed time limits.

This lesson belongs to the **Complete mediation** chapter of the **Secure Design Principles** module. Its content applies **least privilege**, **secure by default**, **defense in depth**, **fail securely**, **trust boundary** analysis, and attack surface reduction to build verifiable tenant boundaries **before deployment**.

**Learning objectives:** after completing this lesson, you can define tenant boundaries, write per-resource grant predicates, find access paths missing checks, design protections across API–worker–data–storage, and build cross-tenant test suites including cases where one control fails.

## 2. Core Concepts: Tenant Boundary, Principal, and Mediation

### 2.1. Tenant Is a Security Scope, Not Just a Filter Field

A **tenant boundary** is a logical or physical boundary separating permissions and data between customers/organizations in a shared system. Storage may use shared tables with a `tenant_id` column, separate schemas, separate databases, or isolated resources. **The storage model alone does not prove isolation**: callers, service identities, and access paths must still be constrained properly.

| Term | Meaning | Example |
|---|---|---|
| **Principal/subject** | Verified identity performing an action | User Alice, service `export-worker` |
| **Tenant context** | Tenant scope within which the request is permitted to act per policy | Tenant A that Alice selected to work in |
| **Resource** | Specific object accessed, having ownership/delegation relationships | Invoice `inv-812` belonging to tenant A |
| **Action** | Operation requiring authorization | `invoice:read`, `invoice:export`, `invoice:delete` |
| **Authorization policy** | Rules determining when a subject may act on a resource | Alice has active membership in A and permission to read this invoice type |
| **Policy enforcement point (PEP)** | Where operations are blocked or permitted based on authorization decisions | API, worker, data layer, storage boundary |
| **Policy decision point (PDP)** | Component/logic computing authorization decisions | Authorization library or policy service |
| **Complete mediation** | Ensuring every controlled access path is evaluated under active policy | Reading each invoice via API, batch, export, and file attachments |

Distinguish three questions:

1. **Who is the caller?** → authentication.
2. **Which tenants may the caller operate in, and under what conditions?** → membership, roles, grants, current state.
3. **May the caller perform this action on this resource?** → object-level authorization.

Logging into tenant A does not automatically grant access to all of A's resources; likewise, `invoice:read` in tenant A does not open access in tenant B.

### 2.2. Authorization Must Bind Full Context

A decision can be described as:

~~~text
ALLOW(principal, action, resource, context) only when:
  principal is authenticated and still active;
  principal has permission for action in the exact tenant/scope;
  resource genuinely belongs to the scope covered by that permission;
  other resource conditions (state, classification, sharing) are satisfied.
All other cases: DENY.
~~~

This is a general rule, not a specific policy engine. **A client-sent tenant field is merely a context selection**, not proof that the sender has permission. If someone belongs to multiple tenants, the application must still verify membership and distinguish exact resource/tenant on every access.

### 2.3. Complete Mediation Does Not Mean Calling a Network Service for Every Row

The principle requires **every security-relevant access to be covered by a valid decision or permission constraint**, rather than forcing designs to call a remote PDP per row. A query constrained by tenant/resource policies and database enforcement can apply predicates to an entire result set. Decision caching can also be used if **scope, freshness, invalidation conditions, and risks** are properly designed and verified.

What must be avoided is **using initial authentication or grant outcomes to automatically permit accessing all future objects** without re-evaluating corresponding conditions.

## 3. Mapping Trust Boundaries in a Multi-Tenant SaaS

Suppose an invoice management SaaS includes clients, gateway, API, database, queue, report export worker, cache, and object storage.

~~~mermaid
flowchart LR
    U["Client: token, tenant, resource ID"] --> G["Gateway / API"]
    G --> P["Authorization: subject, action, resource, scope"]
    P --> D[("Database: tenant isolation")]
    P --> C[("Cache: scoped keys and policy")]
    P --> J["Queue / job store"]
    J --> W["Worker: task and permission checks"]
    W --> D
    W --> O[("Object storage: file permissions")]
    G --> DL["Download API / capability URL"]
    DL --> O
    P --> A["Audit + telemetry"]
    W --> A
~~~

In the diagram, each execution path must be able to answer **which tenant the accessed resource belongs to and what permissions the current identity has**. Boundaries to control:

| Boundary | Data not to trust by default | Required control |
|---|---|---|
| Client → API | `tenant_id`, `invoice_id`, `role`, identity headers, `is_admin` flags | Authenticate identity, verify membership and object permissions |
| API → database | ID-only queries; tenant from unverified input | Trusted query scope, resource permission checks, limit DB privileges |
| API → cache | Cache keys missing tenant/permission/version | Scoped keys and metadata, invalidation, never return unauthorized data |
| API → queue | Jobs with forged tenant or stale tokens | Verify producer and payload; reauthorization rules when worker runs |
| Worker → data/storage | Overly broad workload identity, unchecked jobs | Least privilege, tenant-scoped access, and object policies |
| Client → file download | Links pointing to out-of-scope objects, shared URLs | Verify download rights or policy-restricted capabilities |
| Operator → admin tools | Tenant-bypass APIs, global support privileges | Scoped access, approval when required, auditing, and lifetimes |

**Trust boundaries** do not necessarily align with subnets or containers. An “internal” service can still be compromised or receive malicious inputs over a queue. Therefore, `is_internal=true` or traffic arriving from a private network must never justify skipping authorization.

## 4. How Must a Trusted Tenant Context Source Be Built?

### 4.1. Never Take Permitted Tenants Directly from URLs or Bodies

Consider `GET /tenants/B/invoices/812`. The `B` segment routes or selects a tenant; **it does not verify the user holds membership in B**. The proper rule:

1. Verify identity, token/session validity, and required attributes.
2. Treat the tenant from route or UI context as a **requested selection**.
3. Resolve the user's active memberships/grants from a trusted source.
4. Check action permissions in the selected tenant and, where needed, on the target object.
5. Deny when evidence is missing or authorization evaluation fails.

A user may belong to both A and B simultaneously. Valid tenant switching must update an explicit **active context**; never use a global `currentTenant` shared across requests or users.

### 4.2. Separate Tenant Context from Object Ownership

A client may select A while sending an invoice ID belonging to B. If code only checks “Alice has membership in A” and then runs `WHERE invoice_id = ?`, the tenant boundary is breached. Both **the intended tenant and the object's actual tenant** must be checked.

Resources can change tenants, be deleted, or be shared by project. Therefore **do not infer an object's tenant from ID prefixes, filenames, paths, or user-submitted fields** without checking an authoritative data source.

### 4.3. Workload Identity Does Not Represent All Users Automatically

A background job may be initiated by Alice yet run under `report-worker`, which has data-reading privileges. The worker must know **which action is authorized for which job, on which resource and tenant**. If the worker merely holds global IAM and trusts `tenant_id` in the payload, the application transfers excessive authority to low-trust input—a *confused deputy* risk.

Workload permissions and user permissions **do not replace one another**: a workload may have the technical ability to read the DB, yet logic must still verify that the job has authority to read the corresponding resource.

## 5. Check Every Access Path: No “Implicit Exceptions”

Complete mediation applies to **every path capable of reading or modifying data**, not merely endpoints users call frequently.

| Access path | What must be checked? | Common mistakes |
|---|---|---|
| `GET /invoices/{id}` | Read permission on specific invoice and owning tenant | Checking only login or generic role |
| `GET /invoices` | Filter permitted resources before pagination/counting | Filtering post-query, leaking totals or data |
| Search / GraphQL | Every resolver and relationship edge holding sensitive data | Secondary resolvers omitting object-level authorization |
| `PATCH/DELETE /invoices/{id}` | Write action on exact object, current permissions, valid state | Checking read while skipping update/delete permissions |
| Bulk / batch API | Check each resource or constrain entire set per policy | One cross-tenant item processed alongside valid items |
| Export / async job | Permission to create job and permissions at run/download time per contract | Worker trusts job just because it came from a queue |
| Attachment / file | Tenant, parent object permissions, download permission, link lifetime | Guessable file keys or overly long-lived URLs |
| Cache / CDN | Distinguish public data from tenant/user-scoped data | Tenant A's response served to B |
| Webhook / integration | Verify sender, tenant mapping, action, and object | Valid partner signature interpreted as permission on all merchants |
| Admin / support tool | Admin identity/role and specific tenant scope | Support accounts having check-bypass paths |
| Audit / backup / analytics | Read/export rights outside customer API flows | Secondary data layers lacking tenant isolation |

Separate **read authorization** and **write authorization**. Someone allowed to view document A is not implicitly allowed to export, share, delete, or transfer ownership of that document. Privilege-inheriting tasks need explicit rules.

### 5.1. Intentional Cross-Tenant Access

Some SaaS platforms require sharing data across organizations: external accountants reading reports authorized by a tenant owner; transaction-reconciliation partners permitted across a group of merchants; support staff accessing within ticket scope.

This is not a reason to disable tenant boundaries. **Explicit grants** are required, specifying:

- Recipient user/partner, source tenant, and specific resource or allowed set.
- Permitted actions: read, export, update, re-share, or metadata-only view.
- Conditions: lifetime, purpose, ticket, approval where needed.
- Revocation rules, auditing, and re-evaluation when resources change.

Never use an unscoped `cross_tenant=true` policy; furthermore, a user belonging to multiple tenants must be modeled via memberships/grants rather than inferring a global privilege.

## 6. End-to-End Example: Reading a Multi-Tenant Invoice

### 6.1. Insecure Design: Incomplete Authorization Checks

~~~python
# INSECURE — illustrates anti-pattern only.
def read_invoice_bad(request, invoice_id):
    user = authenticate(request)
    if user is None:
        return response(401)
    if "invoice_viewer" not in user.roles:
        return response(403)

    # FLAW: queries by ID only, fails to check tenant and
    # fails to verify permission on the requested invoice itself.
    invoice = db.find_invoice_by_id(invoice_id)
    return response(200, invoice)
~~~

Even if `invoice_id` is a hard-to-guess UUID, users can obtain IDs from shared URLs, logs, API errors, or access history. **Unguessability does not replace authorization checks.** This anti-pattern typically appears as **Broken Object Level Authorization (BOLA)** or IDOR.

### 6.2. Design Checking Subject–Action–Resource–Context

~~~python
def read_invoice(request, invoice_id):
    principal = authenticate(request)
    if principal is None:
        return response(401)

    try:
        # Tenant in request is only requested scope, not permission.
        requested_tenant = parse_requested_tenant(request)
        tenant_scope = policy.allowed_tenants(
            principal, action="invoice:read"
        )
        if requested_tenant not in tenant_scope:
            audit.denied(principal.id, "invoice:read", invoice_id)
            return response(404)

        # Repository must bind both ID and tenant in query.
        invoice = repository.find_one(
            invoice_id=invoice_id,
            tenant_id=requested_tenant,
        )
        if invoice is None:
            return response(404)

        # Matching tenant still does not guarantee permission on sensitive objects.
        if not policy.can(principal, "invoice:read", invoice):
            audit.denied(principal.id, "invoice:read", invoice_id)
            return response(404)

    except PolicyUnavailable:
        audit.policy_unavailable(principal.id, "invoice:read")
        return response(503)  # Missing decision denies access.

    audit.granted(principal.id, "invoice:read", invoice.id)
    return response(200, serialize_allowed_fields(invoice))
~~~

This is **illustrative pseudocode**, not complete production code and has not been executed. Real systems must handle DB errors, control audit data, prevent information leakage via timing/response differences across requests, verify membership freshness, and ensure no other query path bypasses checks. Returning `404` instead of `403` is a choice to limit revealing object existence, **not an authorization measure by itself**.

**Key point:** check `requested_tenant in tenant_scope` **and** that the resource belongs to the selected tenant **and** permission on the resource. One isolated check cannot replace the remaining checks.

### 6.3. Binding Permissions Directly in SQL

~~~sql
-- :tenant_id comes strictly from the verified tenant context.
SELECT invoice_id, tenant_id, amount, status
FROM invoices
WHERE invoice_id = :invoice_id
  AND tenant_id = :tenant_id;

-- For writes, scope must appear directly inside the write command.
UPDATE invoices
SET status = :new_status
WHERE invoice_id = :invoice_id
  AND tenant_id = :tenant_id
  AND status = :expected_status;
~~~

The `UPDATE` statement must verify affected row counts, state-transition rules, and active update permissions. Executing inside an appropriate transaction helps reduce **time-of-check to time-of-use (TOCTOU)** risks, where tenant/permission/state may change after checking but before writing.

The SQL example above protects only **tenant scope**; sharing conditions, document classifications, or per-object permissions may require more complex policies. Parameterization must be used; never build SQL by concatenating untrusted inputs.

## 7. Lists, Search, and Aggregations: No Leakage Through Side Paths

In multi-tenant systems, checking `GET /invoices/{id}` is insufficient when `/invoices`, `/search`, `/analytics`, batch APIs, and data export downloads remain.

### 7.1. Filter Before Computing Results

If an API loads all invoices and merely hides out-of-tenant rows during rendering, **`totalCount`, total amounts, pagination, facets, sorting, or response timing** can leak information from another tenant. Datasets should be constrained by policy **before pagination, aggregation, and returning**.

~~~sql
-- An example when principal is allowed to read normal tenant A invoices.
SELECT invoice_id, amount, created_at
FROM invoices
WHERE tenant_id = :authorized_tenant_id
  AND status = 'ACTIVE'
ORDER BY created_at DESC, invoice_id ASC
LIMIT :page_size OFFSET :offset;

SELECT COUNT(*)
FROM invoices
WHERE tenant_id = :authorized_tenant_id
  AND status = 'ACTIVE';
~~~

Both queries must share **identical scope logic**. When permissions also depend on object-level grants, a lone `tenant_id` predicate is insufficient; all corresponding conditions must be applied. Check aggregate outputs, exports, and metadata metrics too.

### 7.2. GraphQL and Resolvers

A root query might check permissions on project P while a nested resolver returns tenant B's documents through `owner`, `attachments`, or `relatedInvoices` fields. Enforcement must be defined for **every sensitive data access point**, not just the API entry. For batch data loaders, internal loader caches must distinguish tenant and permissions properly.

### 7.3. Bulk APIs

Suppose a request updates three invoices A1, A2, B1. Two valid business contracts exist:

- **All-or-nothing:** if one resource lacks permission, deny the entire request and write no objects.
- **Partial success:** process only authorized objects, returning per-item outcomes without leaking unauthorized info.

The contract must be **explicitly chosen and side effects tested**. Never let a loop update A1, discover B1 is unauthorized, and still return a generic error implying everything was rejected when atomicity is promised.

## 8. Data Layer: Defense in Depth for Tenant Isolation

A solid API layer does not eliminate the risk of omitted scope when new queries are added. Databases can add controls such as:

- Dedicated DB identities per workload with least privilege.
- Tenant-scoped queries; views or repository APIs forcing a verified tenant context parameter.
- Row-level security (RLS) when supported by the platform and suitable for the model.
- Per-tenant schema/database or account separation where risk/operational requirements demand it.
- Restricting access to audit tables, backups, sensitive tables, and policy-bypass capabilities.

| Approach | Benefit | Risks to verify |
|---|---|---|
| Shared table + `tenant_id` | Operationally simple for many tenants, flexible queries | Easy to omit tenant predicate without guard layers and tests |
| Shared DB with RLS | Can enforce scope at DB layer | Misconfigured tenant context, bypass roles, connection pools retaining old context |
| Per-tenant schema | Stronger logical separation and management of some resources | Migrations, connection rights, and schema routing are error-prone |
| Per-tenant database | Stronger isolation across several layers, limits blast radius | Higher cost, orchestration, secrets/connections, and operational overhead |

**No approach achieves complete mediation automatically.** With RLS, verify that the application role cannot bypass policies, cannot set arbitrary tenant contexts without authority, and that session/connection pooling never retains `tenant_id` from a prior request. With separate DBs, an API or worker connecting to the wrong tenant can still leak data if routing/identity is not checked.

### 8.1. Is Data-Layer Authorization Duplicating Logic?

The API layer may enforce business permission `invoice:read` while the DB layer enforces baseline tenant limits. The two layers handle **different properties**, reducing blast radius if an endpoint omits a scope filter. However, if both API and DB trust the same forged client-sent `tenant_id`, they share a **common-mode failure** and provide no true independence.

Never claim “checked twice” before testing both a spoofed-tenant case and a case where the API omits its filter.

## 9. Caches, Sessions, and Decision Freshness

An authorization decision may be true at time `t0` yet false at `t1` because membership was revoked, a document moved tenants, or sharing permissions expired.

### 9.1. Data Caches Must Carry Exact Scope

Anti-pattern:

~~~python
# INSECURE if the same invoice ID can be accessed across multiple
# permission contexts or sensitive data is cached in common.
cache_key = f"invoice:{invoice_id}"
return cache.get(cache_key)
~~~

A cache key must represent **resource semantics and applicable permissions**, not just object ID. Depending on implementation, consider tenant, classification, principal/grant, policy version, and resource permissions. Some systems cache **unfiltered** data inside a trusted boundary while **always checking permissions before returning results**; others cache per-scope results to ensure zero cross-tenant reuse.

**No single key template fits every system.** The mandatory rule is never serving data returned to person A in one context to person B without running the corresponding authorization check.

### 9.2. Decision Caches Need Expiration Policies

If a cache stores `ALLOW(subject=A, action=read, resource=R)`, define:

- Maximum TTL and cache-invalidation events.
- Which permissions require near-instant revocation and which tolerate documented lag.
- How decisions bind to resource revisions, tenant memberships, and policy versions where needed.
- Behavior when caches desynchronize, the policy service is unavailable, or revocation events arrive late.
- How to test permission revocation and access across multiple replicas.

**Complete mediation does not force disabling all caches**; it forces systems to define **validity lifetimes and contexts** for reused decisions. For high-risk permissions, direct re-evaluation may be necessary instead of relying on long TTLs.

### 9.3. CDN and HTTP Caching

Responses containing tenant-specific or user-specific data must never be shared via public caches merely for sharing a URL. `Cache-Control` headers, cache keys, CDN authentication mechanisms, and `Vary` handling must fit. Never treat a “cache hit” as proof that a request was authorized.

## 10. Queues, Workers, and Exports: Mediation at Time of Use

A data export task has at least three security checkpoints:

1. **Job creation:** is the user allowed to request exporting the resource?
2. **Job execution:** is the job source valid, and do policy and resource/tenant state still permit export?
3. **Result download:** is the downloader or bearer capability permitted to access the exact file within the chosen lifetime/revocation model?

~~~mermaid
sequenceDiagram
    participant U as User A
    participant API as Export API
    participant J as Job Store
    participant W as Worker
    participant D as Tenant Data
    participant O as Private Storage
    U->>API: Request export(resource_id)
    API->>API: Authenticate + authorize user/action/resource
    API->>J: Save job with verified scope
    J-->>W: Job ID / version
    W->>J: Read source, state, permissions requiring re-check
    W->>D: Read resource matching tenant and policy
    D-->>W: Scoped data
    W->>O: Write file into permitted area
    U->>API: Request download(job_id)
    API->>API: Check download permissions against active policy
    API-->>U: Content or appropriately restricted URL
~~~

### 10.1. Never Use “Internal” Flags Inside Jobs as Permissions

A job containing `tenant_id=B` or `is_internal=true` does not prove authorization by itself. Control queue producers, job schemas, and bind jobs to **source-verified** requests/tenants/resources. Workers must re-verify critical info at execution time per active-time policy.

### 10.2. Presigned URLs and Download Permissions

A presigned URL typically behaves like a **bearer capability**: anyone holding the valid URL can access the object within the issued scope/time, even without an active application login session. This can fit certain products, yet must be explicit in the threat model:

- Links are issued only after permissions on the job/file are verified.
- Allow only required actions/objects with lifetimes no longer than needed.
- Never put URLs into logs, analytics, or leak-prone places.
- If business needs mandate instant download revocation, use an appropriate mechanism rather than trusting the link to expire on its own.
- Bucket/prefix/object policies and the URL-signing identity must not grant access across all tenants.

Never use a random `file_key` or long URL as an excuse to skip authorization.

### 10.3. When Permissions Change Between Queuing and Running

No single policy fits every business case. Decide what happens if Alice loses tenant A permissions before the job runs:

- **Execution-time reauthorization:** stop the job if the requester no longer holds permission.
- **Time-bounded snapshot authorization:** allow explicitly approved tasks to complete within time/scope bounds if the business accepts the risk.

Whichever option is chosen must be **written into requirements, time bounds, and test cases**. Never implicitly assume “once a job enters the queue, it holds permanent permission.”

## 11. Handling TOCTOU, Tenant Transfers, and Concurrent State

**Time-of-check to time-of-use (TOCTOU)** arises when permissions are checked at `t0` while the object/membership changes before the operation takes effect at `t1`. Example:

1. Alice has permission to delete file F while it belongs to tenant A.
2. A worker prepares to run the delete command, while ownership of the file is transferred to tenant B.
3. The worker uses the earlier check result and deletes B's file.

Controls to consider depending on platform:

- Enforce scope directly within write statements; check affected row counts.
- Use transactions, appropriate locking, or optimistic concurrency/`version` fields.
- Never use stale metadata for authorization decisions when owner/tenant changes have security significance.
- Define processing order among ownership transfer, membership revocation, and running tasks.
- Ensure DB updates and queue events do not cause out-of-contract side effects on crashes/retries.

Conditional update example:

~~~sql
UPDATE documents
SET title = :title, version = version + 1
WHERE document_id = :document_id
  AND tenant_id = :authorized_tenant_id
  AND version = :expected_version;
~~~

If zero rows are updated, never infer success and emit subsequent side effects. This query solves only **part** of consistency; policies must still check object edit rights, state, version, and business conditions.

## 12. Measurable Pre-Deployment Requirements

Assign IDs to every requirement to trace design to tests and evidence:

| ID | Requirement | Expected evidence |
|---|---|---|
| CM-01 | Every resource access request requires verified identity and permission in proper tenant/resource scope | Anonymous, wrong-role, cross-tenant, object-level tests |
| CM-02 | Never trust client-asserted tenant/role/owner as proof of permission | Tests altering path, body, query, headers, GraphQL variables |
| CM-03 | Lists, search, aggregates, and exports exclude out-of-scope objects | Total count, pagination, search, export, metadata tests |
| CM-04 | Writes verify exact action/resource permissions and cause zero side effects when denied | DB/queue/storage inspection after blocked actions |
| CM-05 | Data/decision caches never reuse across scope and enforce invalidation rules | Two-tenant, tenant-move, revocation, TTL tests |
| CM-06 | Queues/workers reject forged jobs or stale permissions beyond policy | Unauthorized producer, replay, post-revocation job tests |
| CM-07 | File downloads and presigned URLs enforce permission, resource, and lifetime bounds as required | Out-of-scope key, shared link, and revocation tests |
| CM-08 | Policy, membership, or scope-data errors never turn sensitive ops into ALLOW | Fault injection confirming zero data and zero side effects |
| CM-09 | IAM/DB/storage provide impact-limiting layers if API omits checks | Review effective policies and out-of-scope access tests |
| CM-10 | Owner/tenant changes and concurrent processing cannot bypass authorization | TOCTOU, tenant-transfer, parallel-update tests |
| CM-11 | Secondary endpoints, admin, webhooks, analytics, and backup paths have explicit permission rules | Access-point inventory and secondary-path tests |
| CM-12 | Access denials and critical permission changes are audited properly without leaking secrets | Event inspection, log permissions, and alerts |

These IDs form an **illustrative requirement framework**, not validation results of an existing system.

## 13. Cross-Tenant Negative Test Suite

### 13.1. Test Matrix

| Test ID | Subject and operation | Object / scenario | Expectation |
|---|---|---|---|
| T01 | Alice (tenant A viewer) reads permitted invoice A | `invoice-A1` | Permitted, returning only allowed fields |
| T02 | Alice reads tenant B invoice ID | `invoice-B1` | Denied, no B data leaked |
| T03 | Alice modifies `tenant_id=B` in URL/body/header | `invoice-B1` | Does not grant rights in B |
| T04 | Alice has read right in A, tries deleting A | `invoice-A1` | Denied, DB unchanged |
| T05 | Alice reads sensitive invoice A lacking extra permission | `invoice-A-secret` | Denied despite matching tenant |
| T06 | Alice searches and paginates | A + B data | Leaks no B items/counts/facets |
| T07 | Alice calls secondary GraphQL resolver | B attachment via relation | Returns no unauthorized attachment |
| T08 | Alice submits batch with A1 and B1 | Bulk update | Per all-or-nothing/partial contract, never modifies B1 |
| T09 | Cache just served Alice A, next Bob B | Similar ID/route | Does not reuse A's data for B |
| T10 | Alice loses membership A while ALLOW cached | `invoice-A1` | Revoked within committed window |
| T11 | User A creates export job for resource B | Report B | Denied, creates no B job/file |
| T12 | Spoofed producer pushes tenant B job to queue | Export worker | Does not run job lacking valid origin/authority |
| T13 | Alice created job A, permission revoked before run | Job A | Handled per defined reauthorization/snapshot policy |
| T14 | Bob uses unissued download URL for file A | Object A | Denied per download-path contract |
| T15 | Service account A attempts reading prefix/table B | Storage/DB B | Blocked by IAM/RLS/DB policy as designed |
| T16 | Policy or membership service times out | Sensitive object access | Fails securely, returns no data and creates no side effects |
| T17 | Object moves from A to B during update | Write/transfer | No wrong-tenant write; handles conflict safely |
| T18 | Support/analytics API attempts unauthorized read of tenant B | Secondary path | No implicit bypass |
| T19 | Partner A webhook sends event for merchant B | Integration | Rejects cross-tenant action despite valid signature |
| T20 | User with limited sharing grant reads designated resource B | Shared resource B | Permitted **only** action and object stated in grant |

T20 is an important positive test: proper tenant isolation does not mean **forbidding all** authorized sharing flows. Systems must distinguish explicitly granted sharing from over-privileged access.

### 13.2. Do Not Rely Solely on HTTP Status Codes

An API might return `403`/`404` while having already created an export job, written bad audit entries, issued a URL, or modified the database before returning the error. Verify:

- Responses contain no out-of-policy content, metadata, or existence indicators.
- Zero unauthorized jobs, files, DB mutations, queue messages, or sharing links.
- Telemetry/audits record failures per policy without secrets or cross-tenant data.
- Timeout/retry scenarios do not yield unexpected successful effects.

“Denial” behavior must be proven **at the point of real impact**, not merely via status codes.

### 13.3. Data-Driven Table Tests

The Python snippet below **illustrates the testing idea**, not executed against any system:

~~~python
test_cases = [
    # principal, action, resource, tenant_context, expected
    ("alice_A", "invoice:read", "inv_A_public", "A", "ALLOW"),
    ("alice_A", "invoice:read", "inv_B_public", "A", "DENY"),
    ("alice_A", "invoice:update", "inv_A_public", "A", "DENY"),
    ("alice_A", "invoice:read", "inv_A_secret", "A", "DENY"),
    ("bob_B", "invoice:read", "inv_A_public", "B", "DENY"),
]

for principal, action, resource, tenant_context, expected in test_cases:
    result = authorization_decision(
        principal, action, resource, tenant_context
    )
    assert result == expected, (principal, action, resource)

# Add real API/DB/worker tests to confirm zero side effects.
~~~

Strings like `alice_A` and `inv_A_public` are **synthetic fixtures**. Real tests must construct real identities and permission relationships, execute through real API paths, observe the data layer, and verify point-in-time permission changes.

## 14. Change Control: Prevent New Mediation Bypass Paths

Complete mediation easily breaks when projects add endpoints, schemas, workers, or integrations without updating policies. Pre- and post-deploy verification processes are needed:

1. **Inventory data access paths:** HTTP/GraphQL routes, batches, queues, admin, exports, analytics, search, files, events, and scheduled jobs.
2. **Map resource type, action, and owner** to each path; identify enforcement controls and scope policies.
3. **Review trust boundaries:** where do tenant/role/owner values come from? Who could forge them?
4. **Negative tests and fault injection:** valid token with wrong tenant, missing object permission, PDP timeouts, stale caches, workers running post-revocation.
5. **Runtime verification:** IAM policies, query/data filters, caching configs, public endpoints, and workload identities in the target environment.
6. **Rollback/upgrade review:** could old policies or schemas reopen cross-tenant read/write paths?
7. **Monitoring and periodic review:** denied cross-tenant accesses, permission changes, unscoped queries, unusual data exports.

### 14.1. Traceability Matrix for Architecture Reviews

| Threat / risk | Primary control | Secondary control | Test / evidence |
|---|---|---|---|
| API BOLA | Subject/action/object checks | Query scope and DB policies | T02–T05, route and data diffs |
| Search/export data leak | Filter set by permissions prior to computation | Worker and storage authorization | T06–T08, T11 |
| Cross-tenant cache leak | Scoped keys and permission checks | Invalidation, cache-control | T09–T10 |
| Queue permission spoofing | Producer authorization and job validation | Workload IAM, DB/storage scope | T12–T15 |
| Policy service error opens access | Default deny and error contract | Data-layer privilege bounds | T16 |
| Tenant change mid-processing | Transactions/conditional writes | Versioning, auditing, conflict handling | T17 |
| Support/integration bypasses boundary | API mediation and trusted mappings | Inventory and auditing | T18–T19 |
| Valid sharing blocked or over-broad | Explicit scoped grants | TTL, revocation, and review | T20 and grant revocation tests |

Not every control needs the same technology. What matters is that **each access path has explicit enforcement responsibility**, and one common failure does not disable every defense layer simultaneously.

## 15. Typical Mistakes

### “Authenticated at the gateway, so trust all internal requests”

The gateway may verify tokens yet not know whether a user may read a **specific invoice**. Every data access point must check corresponding permissions; for gateway-forwarded info, verify origin and prevent header spoofing.

### “Having a separate URL per tenant is enough”

Changing `/tenants/A` to `/tenants/B` creates no permission. Route and tenant claims must be reconciled against trusted membership and resource ownership.

### “Just put WHERE tenant_id in the main endpoint”

Search APIs, exports, GraphQL, admin, and workers can drop scope or use different queries. Catalog access paths, run cross-tenant tests, and add appropriate data-layer defenses.

### “Cached ALLOW can be reused indefinitely”

Memberships and resources change. Clear TTL/invalidation, cache scope, and revocation rules are needed; high-risk permissions may require re-verification.

### “Workers are internal, so no checks needed”

Queues can receive forged messages or hold old jobs. Workers may have technical DB access, yet must execute only **authorized tasks** within exact scope.

### “RLS makes API authorization unnecessary”

RLS can protect table rows, yet may not model business rules like export, approval, or sensitive-document access. If tenant context is wrong or roles bypass RLS, that layer can also fail.

### “404 means it's safe”

Returning `404` only changes the response. If data was already read, a job created, or a download path opened, the tenant boundary was still violated. Check side effects and all access points.

### “Disallow cross-tenant sharing to keep it simple”

Banning all sharing can break legitimate needs; the solution is defining **bounded explicit grants**. Conversely, a global `allow_cross_tenant` flag opens unacceptable risk.

## 16. Hands-On Exercise: Tenant Boundaries for a Reporting Platform

A SaaS has tenants **Alpha** and **Beta**. Employee An belongs to Alpha with `report:read` and `report:export` on ordinary reports. Employee Binh belongs to Beta with `report:read`. The platform supports sensitive reports requiring extra permission. The system has:

- `GET /reports/{id}` checks membership in the route's tenant without checking the report's actual tenant.
- `GET /reports/search` filters `tenant_id` when returning rows, yet `total_count` is computed across the whole database.
- `POST /reports/export` pushes `tenant_id` from the request into a queue; the worker uses an account able to read both tenants.
- Responses are cached by `report_id` and not invalidated when a user's membership is revoked.
- File download URLs have a 24-hour lifetime and can be forwarded.
- Support staff use an API checking only a global `support` role.

**Tasks:**

1. Identify **at least five tenant boundary bypasses** or metadata leaks and their relevant trust boundaries.
2. Define policies for reading, exporting, and downloading reports by subject–action–resource–context.
3. Propose controls at the API, data layer, worker, cache, storage, and support path.
4. Write **six negative test cases**, one permission revocation test case, and one valid grant-based sharing test case.
5. Propose how to evaluate residual risk if the system must continue using one shared worker.

### Solution Hints

**Main flaws:** route tenant not reconciled with resource ownership; global count leaks data; queue accepts self-asserted tenant; overly privileged worker fails to verify jobs; cache serves wrong-scope/stale data; download path lacks revocation model; support API can read beyond task scope.

**Sample policy:**

~~~text
ALLOW report:read if:
  - principal is authenticated;
  - principal holds valid membership/grant matching report.tenant_id;
  - scope covers report.id and report:read permission;
  - if report is sensitive, mandatory extra permission is present.

ALLOW report:export if:
  - read conditions are satisfied;
  - principal has report:export permission on the specific report;
  - job is bound to exact requester, tenant, report, and lifetime.

ALLOW report:download if:
  - caller holds active download permission or valid capability
    under the chosen model restricted to the exact file;
  - does not exceed scope/action/time of the grant decision.

All other cases: DENY.
~~~

**Proposed controls:** load owner and tenant from trusted DB; scope queries before counts/aggregates; workers reconcile jobs against authoritative stored records with constrained DB/storage rights; scope caches and invalidate on grant changes; download URLs use appropriate lifetimes or auth-checking proxy when fast revocation is needed; support access scoped by ticket, tenant, purpose, and audit.

**Tests:** An reading Beta's report is denied; An altering tenant in body/path gains no access; An reading sensitive Alpha report lacking extra permission is denied; search count excludes Beta; Beta export job creates no file; spoofed/under-privileged worker does not run; revoking Alpha membership makes cache and downloads honor committed time limits; a grant letting An view one Beta report allows only that action without opening export on other reports.

**Residual risk of a shared worker:** if the worker identity is compromised, technical reach may span multiple tenants. Reduce DB/storage privileges, segregate tasks or identities based on risk conditions, monitor, and test effective permissions. Never claim “complete tenant isolation” while an uncontrolled global access point remains.

## 17. Design and Implementation Checklist

- [ ] Resource inventory and tenant ownership resolved from trusted sources.
- [ ] All API, batch, search, GraphQL, export, download, webhook, and admin paths have clear mediation points.
- [ ] Identity, tenant context, action, and resource checked against policy; never trust client-asserted `tenant_id` or `role`.
- [ ] Tenant isolation does not replace object-level authorization, and vice versa.
- [ ] Lists, pagination, counts, and aggregates use only permitted datasets.
- [ ] All write operations verify scope at application time and handle concurrency/TOCTOU.
- [ ] Data/decision caches carry proper scope and have expiration/revocation mechanisms.
- [ ] Background jobs verify producer, resource, tenant, and permissions per defined point-in-time rules.
- [ ] IAM/DB/RLS/storage enforce real limits and have been tested against out-of-tenant access paths.
- [ ] File downloads, presigned URLs, and sharing grants have clear scope, TTL, and revocation policies.
- [ ] Policy errors, missing memberships, or lost permission data never auto-permit sensitive operations.
- [ ] Support accounts and partner integrations have no default tenant bypass.
- [ ] Tests cover cross-tenant, cross-object, stale caches, job replays, timeouts, and zero side effects.
- [ ] Inventory, traceability from threat → requirement → control → test, and environment/version-bound evidence exist.
- [ ] Design is re-evaluated whenever new services, routes, sharing features, schemas, or caching mechanisms are added.

**Conclusion:** Checking tenant boundaries under **Complete Mediation** means enforcing authorization on **every security-relevant access and access path**, not merely on the login screen or one sample endpoint. Verify subject, action, tenant, and resource from trusted sources, place constraints at appropriate enforcement points, handle caches/jobs/revocation/TOCTOU systematically, and verify via cross-tenant testing. Combined with **least privilege, secure defaults, defense in depth, and fail securely**, tenant boundaries become **architectural invariants verifiable before deployment**, rather than easily forgotten filter clauses.

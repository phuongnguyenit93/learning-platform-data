# Boundary Between Tenants: Identifying and Protecting Trust Boundaries in Multi-Tenant Systems

## 1. Why Is the Boundary Between Tenants an Architectural Decision?

A **tenant** is a customer scope, organization, or unit owning data and permissions in a **multi-tenant** system. Multiple tenants may share a UI, application cluster, database, queue, cache, or storage repository. When sharing infrastructure, the system must guarantee that data and operations belonging to tenant A **do not automatically become tenant B's resources**.

**The tenant trust boundary** is the boundary separating **authority domains** across tenants: who can create, view, modify, export, and share which resources, based on what evidence and policy. This boundary is typically **logical**, not necessarily aligned with a server, subnet, container, or database.

For example, Alice is a member of tenant A in a reporting SaaS. Alice sends:

~~~http
GET /api/tenants/B/reports/rpt-814 HTTP/1.1
Authorization: Bearer <token-gia-lap>
~~~

The string `B` in the path does not make Alice a member of B. Even with a valid token, the application must verify **Alice's membership/grants**, the report's actual tenant, the `report:read` action, and additional constraints.

In the **Secure Design Principles** module, analyzing tenant boundaries applies:

- **Least privilege:** every user and workload holds permissions only for the granted tenant, resource, and action.
- **Secure defaults:** missing tenant context, missing permissions, or lacking sharing evidence defaults to no access.
- **Defense in depth:** combine policy checks in APIs/workers with tenant constraints in databases, caches, and storage.
- **Fail securely:** when policies or ownership cannot be verified, never guess the tenant or return stale data to preserve speed.
- **Complete mediation and non-bypassability:** every API, batch, queue, export, file download, and admin path must enforce the corresponding policy.
- **Attack surface reduction:** avoid exposing unnecessary internal data paths, multi-tenant accounts, or operational channels.

**Learning objectives:** Learners can **draw tenant trust boundaries**, pinpoint the authoritative source of tenant context, analyze authorized and unauthorized boundary-crossing flows, assess shared-infrastructure risks, and design verifiable pre-deployment tests.

## 2. Tenant Boundary Is an Authority Boundary, Not a Folder Name

Never equate a tenant solely with a schema, hostname, or data column. Those partitioning techniques can act as **supporting controls**, while the security boundary lies in **policy and enforcement capability**.

| Concept | Meaning | Example |
|---|---|---|
| **Tenant identity** | Unambiguous identifier of the owning organization/scope | `tenant_A`, `tenant_B` |
| **Principal** | Authenticated user or workload identity | Alice, `report-export-worker` |
| **Membership** | Relationship assigning a principal to a tenant with roles/grants | Alice is a `viewer` of A |
| **Active tenant context** | Tenant selected for the current operation; must hold matching permission | Alice selects A in the UI |
| **Resource ownership** | Tenant or stakeholders holding authority over the object | Report `rpt-814` belongs to B |
| **Action** | Operation requiring an authorization decision | `report:read`, `report:export`, `user:invite` |
| **Sharing grant** | Scoped delegation letting another principal/tenant access | A lets B read one report for 7 days |
| **Tenant boundary** | Set of rules governing all flows crossing authority domains | Cannot read B's report with only membership in A |
| **Isolation mechanism** | Tool enforcing part of the boundary | Tenant-scoped SQL, RLS, IAM, bucket policy |

### 2.1. "Having a `tenant_id`" is not enough

An application can add `tenant_id` to every table and still leak when:

- APIs query by ID while forgetting the tenant filter.
- A's data lands in a shared cache keyed solely by URL.
- Search indexes hold multiple tenants, yet facets and `total_count` are calculated before applying permissions.
- Export workers use globally privileged accounts and trust `tenant_id` inside messages.
- Output files are stored in buckets with unguarded direct read URLs.
- Support tools or backfill scripts access broadly without audit logging.

Tenant boundaries must therefore be specified as an **invariant across all data paths**, not a schema field.

### 2.2. Distinguish isolation from authorized sharing

In B2B products, one user can belong to multiple tenants; one customer can let an external accounting firm read a report. **Proper isolation does not forbid all cross-tenant activity**; rather:

1. There is zero default cross-tenant access.
2. Every valid cross-tenant flow must rely on an **explicit grant/policy**.
3. Grants must bound **subject, source tenant, resource, action, lifetime, and usage conditions** as needed.
4. Revocation and auditing must have clear contracts.

A `report:read` grant on one report in B does not automatically grant `report:export` or read access to all of tenant B.

## 3. Types of Boundaries Commonly Seen in SaaS

Tenant boundaries exist at multiple layers; separate **where data lives** from **where authority is decided**.

### 3.1. Boundary at identity and tenant context

A login session may represent Alice, yet does not indicate Alice may act in every tenant. When Alice switches from A to B, the system must check corresponding membership/grants—not merely flip a UI variable.

### 3.2. Boundary at domain/resource

A document has `tenant_id=A` yet belongs to a private project readable only by finance staff. Checking "user belongs to A" is merely a **necessary condition**, not sufficient for every resource. Tenant boundaries pair with **object-level authorization** and classification rights.

### 3.3. Boundary at shared infrastructure

Databases, queues, Redis, CDNs, logs, and backups can contain information from multiple tenants. **Sharing infrastructure does not imply shared read access.** These components need scoping, workload identities, and blast-radius controls.

### 3.4. Boundary at the control plane

Operations teams can create tenants, move data, edit mappings, restore backups, or grant support access. These activities **shape tenant boundaries** and carry higher risk than routine reads.

### 3.5. Temporal boundary

At `t0` Alice is permitted to access document A; at `t1` permissions are revoked or the document transfers to tenant B. Caches, queued jobs, pre-signed URLs, and old snapshots must obey the **permission validity contract**. Never treat an initial decision as permanent authority.

## 4. Drawing Boundary Diagrams: Who Goes Where and With What Privileges?

Suppose a multi-tenant reporting system has clients, a gateway, report service, policy store, database, cache, export worker, object storage, and support application.

~~~mermaid
flowchart LR
    UA["Tenant A user"] --> GW["Gateway"]
    UB["Tenant B user"] --> GW
    GW --> API["Report API / authorization"]
    API --> POLICY[("Membership + policy + grants")]
    API --> DB[("Shared DB: tenant ownership")]
    API --> CACHE[("Shared cache: scoped entries")]
    API --> JOB[("Export job store")]
    JOB --> WORKER["Export worker"]
    WORKER --> DB
    WORKER --> STORAGE[("Private report storage")]
    UA --> DOWNLOAD["Download API"]
    UB --> DOWNLOAD
    DOWNLOAD --> STORAGE
    SUPPORT["Support/operator"] --> CONTROL["Control plane"]
    CONTROL --> POLICY
    CONTROL --> DB
~~~

The diagram depicts **intended flows**; it does not prove actual enforcement. Each arrow must answer two questions: **how far can the source be trusted?** and **what is the receiving component allowed to do?**

| Flow | Trust boundary | Required conditions |
|---|---|---|
| User → gateway | Internet → request-receiving component | Authenticate identity; token matches purpose/validity |
| Gateway → API | Front channel → domain service | Prevent spoofed forwarded identity; close direct bypasses |
| API → policy | Request context → authority source | Membership, grants, action, resource within proper scope |
| API → DB | Business logic → shared data | Tenant/resource-scoped queries and DB privileges |
| API → cache | Permission decision → shared state | Properly scoped keys/values; verify permissions on hit |
| API → job | User request → deferred task | Verified actor and tenant/resource; immutable job |
| Job → worker | Queue message → privileged workload | Verified producer/job state/authorization |
| Worker → storage | Workload → multi-tenant files | Least-privilege IAM; exact object key/scope |
| Download API → storage | Downloader → exported outputs | Current download right or bounded capability |
| Support → control plane | Operational privilege → tenant assets | Scope, approval, time limit, audit, change controls |

**Quick design exercise:** whenever adding a new path—such as `/reports/preview` or a GraphQL export—place it on the diagram. If that path can return data without passing through required security conditions, it is a boundary bypass candidate.

## 5. Building Tenant Context from Trusted Sources

### 5.1. Selecting a tenant does not mean being granted that tenant

Commonly encountered sources:

| Value | What can it be used for? | What must not be inferred automatically? |
|---|---|---|
| `/tenants/A` in URL | Indicates which tenant the user wants to target | That the user holds membership in A |
| `X-Tenant: A` | Suggests tenant context per API contract | Trusted header if clients can set it directly |
| `tenant_id` in JSON/CSV | Business input requiring verification | That the sender owns that tenant |
| Subdomain `a.example.test` | Routes to tenant space | That hostname is always authz proof |
| Verified token | Identifies subject and claims within issuer/audience | That claims alone grant all resource rights |
| Server membership record | Evidence of subject–tenant relation at this point in time | Rights on every sensitive object in the tenant |
| Trusted object metadata | Identifies owning tenant, state, and classification | That requester has permission on that object |
| Active sharing grant | Defines bounded exceptions by subject/resource/action | Rights across the entire source tenant |

If using subdomains for routing, handle host validation, aliases, domain mappings, and canonical tenant identity. **Never use arbitrary `Host` header values as a sole authorization source** when specific proxy setups allow modifying them.

### 5.2. Recommended context-building sequence

1. Authenticate **principal** via designed mechanism: token/session, or workload identity for services.
2. Receive **requested tenant** from route/header/UI; treat as an unprivileged choice.
3. Look up **trusted membership/grants** and current status.
4. Identify **resource ownership** from server-controlled sources, never the client.
5. Evaluate **action + resource + context**, including classification, expiry, and sharing policies.
6. Enforce **scope directly at execution points**: queries, workers, files, or external actions.
7. Audit decisions/impacts appropriately without leaking other tenants' data in logs.

~~~text
ALLOW(principal, action, resource, requested_tenant, context)
  only if:
    principal is authenticated and currently valid;
    requested_tenant is permitted in this context;
    resource actually belongs to an authoritative tenant/scope;
    membership/grant permits action on the specific resource;
    all business and security constraints hold.

Cannot prove necessary conditions -> DENY.
~~~

### 5.3. Tenant context when users belong to multiple organizations

One person may work for both A and B simultaneously. Maintain an explicit **active tenant** selection and never use a shared singleton `currentTenant` variable across requests. When the UI switches tenants, data, caches, breadcrumbs, report scopes, keys, and new jobs must use the corresponding verified context.

For a SaaS provider admin's "view all organizations" capability, build a dedicated **global/super-admin authority** model with explicit purpose, auditing, and tight limits—never grant every internal employee that right by default.

## 6. Object Ownership and Permissions on Specific Resources

An API easily suffers **Broken Object Level Authorization (BOLA/IDOR)** when using client-supplied IDs to read resources without checking tenant or permissions.

### 6.1. Insecure pseudocode

~~~python
# INSECURE — illustrates a tenant boundary flaw.
def get_report_bad(request, report_id):
    principal = authenticate(request)
    if principal is None:
        return response(401)
    if "report_viewer" not in principal.roles:
        return response(403)

    # Wrong: report ID is unbound to tenant and object permissions.
    report = repository.find_by_id(report_id)
    return response(200, report)
~~~

A valid token, `report_viewer` role, and hard-to-guess ID **do not replace permission checks**. A report may belong to tenant B or require elevated permissions.

### 6.2. Pseudocode enforcing the tenant boundary

~~~python
def get_report(request, report_id):
    principal = authenticate(request)
    if principal is None:
        return response(401)

    requested_tenant = request.route_params["tenant_id"]
    try:
        # Tenant choice from route is valid only after verifying membership.
        if not policy.can_use_tenant(principal, requested_tenant):
            return response(404)

        metadata = repository.find_metadata(
            report_id=report_id,
            tenant_id=requested_tenant,
        )
        if metadata is None:
            return response(404)

        # Membership alone is not enough: check action on the exact resource.
        if not policy.can(principal, "report:read", metadata):
            audit.denied(principal.id, "report:read", report_id)
            return response(404)

        report = repository.read_scoped(
            tenant_id=metadata.tenant_id,
            report_id=metadata.report_id,
            expected_version=metadata.version,
        )
        if report is None:
            return response(409)  # Revision changed; do not serve wrong data.

    except PolicyUnavailable:
        audit.policy_unavailable(principal.id, "report:read")
        return response(503)

    audit.read(principal.id, metadata.tenant_id, metadata.report_id)
    return response(200, serialize_allowed_fields(principal, report))
~~~

This is **pedagogical pseudocode, not runnable production code**. Production requires handling all error states, field-level permissions, races between policy and queries, membership freshness, safe logging, and DB outage behavior. Returning `404` instead of `403` limits resource existence disclosure, yet **is not an authorization control itself**.

### 6.3. Tenant is a necessary condition, not always a sufficient one

Suppose tenant A has two departments, and a `payroll` report is readable only by HR. The predicate `report.tenant_id == A` **does not give every member of A permission to read the report**. Policies may also inspect roles, classification, object grants, owners, state, audit obligations, or approvals.

Similarly, `report:read` does not imply `report:export`, `report:update`, or `report:share`. Trust boundaries must evaluate **the specific action**, not merely object location.

## 7. Database Boundary: Shared Schema, RLS, and Access Rights

Many SaaS platforms share tables with a `tenant_id` column. This can be an appropriate design, provided there is a **trusted scope-enforcement path**.

### 7.1. Tenant-conditioned queries and updates

~~~sql
-- :authorized_tenant_id must be set server-side after authorization.
SELECT report_id, tenant_id, title, version
FROM reports
WHERE tenant_id = :authorized_tenant_id
  AND report_id = :report_id;

-- On updates, do not check tenant only in an earlier read step.
UPDATE reports
SET title = :new_title,
    version = version + 1
WHERE tenant_id = :authorized_tenant_id
  AND report_id = :report_id
  AND version = :expected_version
  AND status = 'EDITABLE';
~~~

`UPDATE` statements must check **affected row counts**, `report:update` permissions, and state validity; the snippet illustrates one data-layer guardrail and **does not replace domain authorization**. Use parameterization to prevent SQL string concatenation vulnerabilities.

### 7.2. Comparing storage models

| Model | Benefits | Cross-boundary risks |
|---|---|---|
| Shared tables with `tenant_id` | Easy management at high tenant counts, resource-efficient | Queries dropping tenant filter; unique keys omitting tenant |
| Shared database with RLS | Enforces row-level rules at DB layer | Bypass roles; spoofed or pool-leaked session context |
| Schema per tenant | Separates namespaces and data management partially | Wrong schema routing, over-privileged migration scripts |
| Database per tenant | Reduces certain data mixing, enables better DB role splits | Wrong connection/secret; shared support/backup access |
| Dedicated infrastructure per tenant | Reduces blast radius and noisy neighbors | Cost, control-plane misconfigurations, shared identities/monitoring |

**No model guarantees safety automatically.** If an API uses credentials spanning all tenants and picks the wrong database, database-level separation can still be crossed. If an app shares tables yet verifies policies, queries, and effective privileges, logical isolation can meet specified risk requirements.

### 7.3. Row-level security needs trusted context

When using **RLS**, evaluate:

- Is tenant context set by a **verified server source**, never arbitrarily by clients?
- Does the querying role have `BYPASSRLS`, owner rights, or DB exceptions skipping policies?
- Can connection pooling carry the previous request's tenant context into the next request?
- Do functions/procedures, migrations, backups, and admin accounts bypass RLS?
- Does RLS filter only by tenant or also enforce **resource/action permissions**?

**Defense in depth is meaningful only when layers do not share the same bad input.** Both API and RLS trusting `tenant_id` from the client body is a common-mode failure, not two independent controls.

### 7.4. Upserts and multi-tenant unique keys

For externally sourced resources, `external_id` may collide across tenants. Unique keys typically must reflect ownership scope, such as `(tenant_id, external_id)` where business rules demand it.

Never run an `UPSERT` on a global key missing tenant, accidentally overwriting B's record when A supplies a matching ID. Create and update also require **distinct permissions**; create rights in A must never overwrite an existing object in B.

## 8. Shared Caches, CDNs, and Search Are Easily Overlooked Cross-Tenant Paths

### 8.1. Cache hits can bypass API authorization

If a CDN caches responses by URL, A calling `/reports/summary` followed by B calling the same URL can serve A's report to B. An application cache keyed by `report:{id}` can similarly serve the wrong tenant or a same-tenant user with different permissions.

~~~python
# INSECURE: returns cache before verifying permissions.
def report_summary_bad(request):
    cached = shared_cache.get("report-summary")
    if cached is not None:
        return response(200, cached)
    principal = authenticate(request)
    return response(200, compute_summary(principal))
~~~

**Rule:** every path returning private data must enforce required authentication and authorization. Never guard only cache misses while ignoring cache hits.

### 8.2. Cache protection options

- Do not shared-cache tenant/user-private responses in CDNs without full isolation and verification.
- For sensitive HTTP data, consider `Cache-Control: no-store`; recognize headers do not replace authorization and verify CDN override behavior.
- For internal caches, keys must carry **trusted scope and necessary variants**, such as tenant, resource, revision, field projection, or policy scope.
- When caching raw data, protect the cache store and **check permissions and filter fields** before returning.
- When caching `ALLOW` decisions, define TTLs/invalidation and handle membership, grant, owner, and policy revocations.
- Separate credentials and keyspace read/write privileges; low-trust workers must not read/flush all tenants' caches.
- Test **A → B and B → A** across cache hits/misses, post-revocation, multiple replicas, and real CDNs.

A tenant ID in a cache key helps only if sourced from **verified tenant context**, not spoofed headers.

### 8.3. Search, facets, counts, and analytics are also data

A search query might return only A's documents while `total_count` still counts B's. Totals, industry facets, user counts, document titles, or object existence can all be **sensitive metadata**.

Apply tenant/permission filtering **before computing aggregates, counts, facets, pagination, and exports** per business specification. Search caches must carry matching permission scope as well.

## 9. Queues and Workers: Tenant Boundaries on Asynchronous Paths

An export API typically checks permissions when creating a job, then a worker running under a system identity queries the database and generates a file.

~~~mermaid
sequenceDiagram
    participant U as Tenant A user
    participant API as Export API
    participant J as Trusted job store
    participant W as Worker
    participant DB as Database
    participant O as Object storage
    U->>API: Export report_id, tenant selection
    API->>API: Authenticate + authorize report:export
    API->>J: Save job, actor, scope, revision
    J-->>W: job_id / event
    W->>J: Verify job source, state, permissions
    W->>DB: Query exact tenant/resource scope
    DB-->>W: Permitted data
    W->>O: Write private output per job
    W->>J: Commit state/audit
    U->>API: Download job_id
    API->>API: Check download permission per contract
    API-->>U: File or bounded capability
~~~

### 9.1. One service account does not represent all tenants

A worker may hold technical IAM rights to read the database, yet **that does not mean callers may ask it to read any record**. Never trust `tenant_id`, `approved=true`, or `is_internal=true` in messages as authority; rely on job records from trusted creators, timely authorization, and minimal workload privileges.

### 9.2. Permission lifetime in jobs

When Alice creates a job at `t0` and loses membership at `t1`, define a clear contract:

- **Reauthorize at execution and download:** cancel/deny if permissions no longer exist.
- **Time-bounded authorized snapshot:** allow completing an already-approved job within limits if business accepts the risk and supports appropriate revocation.

No single rule fits every product. What matters is **never granting jobs indefinite authority**, and never assuming downloads are allowed simply because the export finished.

### 9.3. Job retries and replays

Queues can redeliver messages, or two workers can run the same job. Maintain `job_id`, durable state, idempotency/conditional state transitions, and resource scope checks prior to side effects. Retries must never emit two reports to wrong recipients, alter permissions twice, or export another tenant's data.

### 9.4. Cross-tenant batches

A batch may intentionally or accidentally mix objects from A and B. Check each action/resource individually or constrain the entire batch under trusted policy. Pick **all-or-nothing** or **partial success** with explicit results and atomicity; never reveal B's object existence to A when A lacks permission.

## 10. Object Storage and File Download URLs

Export files and attachments often sit in a shared bucket. Tenant boundaries break if objects are public or readable solely by key without verifying ownership.

### 10.1. Items to verify

| Checkpoint | Expected safe condition |
|---|---|
| Bucket/object ACL | No anonymous reads beyond approved purposes |
| Object key | Never use unpredictability as authorization; server maps tenant/job |
| Worker identity | Write/read only required objects; restrict deleting or reading other tenants |
| Download endpoint | Authenticate and check action/resource at download time per contract |
| Presigned URL | Explicit action/object scope, lifetime, logging rules, and revocation model |
| Export artifact | Asset has owner, TTL, classification, and dedicated permissions |
| Backup/snapshot | Read, restore, and retention rights commensurate with multi-tenant data |

### 10.2. Treat presigned URLs as bearer capabilities

A presigned URL typically lets **anyone holding the URL** access the object within the signed scope and lifetime, even without an active API login session. That is a distinct authorization decision. If the product requires **instant download revocation upon membership removal**, merely shortening TTL may be insufficient; consider a PEP-enforced download proxy or another verified revocation mechanism.

Never log live presigned URLs or expose them to unauthorized callers. A download path relying on guessable keys or public buckets is a **tenant boundary bypass**, even when standard read APIs are fully locked down.

## 11. Tenant-to-Tenant Sharing: Authorized Boundary Crossings

Legitimate business workflows exist: tenant A shares a report with tenant B's accountant for 7 days. This is an **explicitly granted cross-boundary flow**, not an exception that "skips all checks."

### 11.1. Illustrative grant model

~~~yaml
grant_id: grant-example-217
source_tenant: tenant_A
grantee_principal: accountant_of_tenant_B
resource_type: report
resource_id: rpt-A17
allowed_actions:
  - report:read
not_before: "2026-12-01T00:00:00Z"
expires_at: "2026-12-08T00:00:00Z"
issuer: authorized_owner_of_A
revocable: true
status: ACTIVE
~~~

This is an **illustrative learning grant**, not live configuration or lesson YAML metadata. `issuer` must be verified as authorized to grant access; `status` and timestamps must come from trusted server data sources.

### 11.2. Conditions for a safe sharing flow

1. Who is allowed to **create grants**, by tenant and resource? A viewer must not automatically gain onward-sharing rights.
2. Does the grantee hold a verified identity? Is the grant bound to a person, group, or tenant?
3. Which **actions** are included: read-only, export, comment, edit, or onward sharing?
4. Is the scope a single object, folder, project, or entire tenant?
5. Are there **expiration dates, revocation rules, notifications, and audits**?
6. If the object moves tenants, is deleted, raises classification, or the owner revokes, how is the grant handled?
7. When shared data is cached or exported, do download paths preserve the constraints?

Never put a `cross_tenant=true` or `admin=true` flag in requests to bypass these conditions.

### 11.3. Valid permission does not mean unlimited expansion

Suppose B's staff member is granted view access to only `rpt-A17` in A. Positive tests confirm they can view that report, while negative tests confirm they:

- Cannot view `rpt-A18`.
- Cannot export if only granted `report:read`.
- Cannot sub-grant to third parties without permission.
- Cannot continue reading past revocation/expiration outside published policy.

A resilient boundary both protects data **and** enables authorized flows with exact scope—never replacing security with blanket bans.

## 12. Control Plane, Support, and Tenant Transfers

Many tenant boundary breaches stem from administrative operations rather than public clients.

### 12.1. Scoped support access

Support staff may need to inspect tenant data to resolve tickets. Bind permissions to **operator identity, tenant, ticket, purpose, action, time limit, and audit** when risk warrants. Never create a shared `support_admin` account with universal data access and no approval workflow.

For emergency access (*break-glass*), define eligible principals, conditions, time limits, audits/alerts, and post-incident reviews. Never let "break-glass" become a permanent bypass path.

### 12.2. Transferring ownership between tenants

A document may transfer from A to B due to restructuring or project transfer features. This **changes authority boundaries** and carries high risk:

1. Verify who may initiate and who must approve the transfer.
2. Freeze or handle jobs/caches/grants depending on the old owner.
3. Use transactions, revisions/conditional writes, or workflows to avoid half-A, half-B states.
4. Update indexes, files, backup/retention metadata, and related permissions per contract.
5. Revoke old rights promptly and issue new rights once preconditions hold.
6. Audit before/after states, actor, resource, and reason.

**TOCTOU** occurs if permissions are checked while the object still belongs to A, the object moves to B, and the write proceeds using only the old ID. Bind tenant/resource and version **at execution time**, not just preview time.

### 12.3. Provisioning, deprovisioning, and tenant deletion

When creating or closing a tenant, manage more than DB records:

- Dedicated IAM/workload identities and secrets.
- Buckets/prefixes, cache entries, indexes, and pending queues/jobs.
- Sharing grants, integration keys, webhook mappings.
- Export files, audits, backups, and committed retention.
- Custom domains and registered routes.

A closed tenant whose old jobs still run or whose caches still return data signals an uncontrolled temporal boundary. Actual data deletion must comply with legal/retention policies; **revoking access** and **purging all data** are separate operations.

### 12.4. Data migrations and restores

Migrations, backfills, analytics syncs, and backup restores typically run under high-privilege accounts and can drop A's data into B if mappings fail. Require inspectable mapping plans, dry runs on synthetic data, pre-change backups, reconciliation rules, approvers, and audits.

Calling a script "internal" **does not eliminate authorization and integrity requirements**. Restores and ETL may need distinct policies, yet their privileges must be bounded and governed by risk-appropriate operational controls.

## 13. Cross-Contamination via Logs, Analytics, and Secondary Systems

Tenant boundaries do not stop at the primary database. Data flows through logs, traces, data warehouses, search engines, monitoring, backups, and support tools.

| Secondary channel | Risk | Design control |
|---|---|---|
| Audits/logs | Tenant A staff reads logs containing B's data; raw tokens logged | Log access controls, redaction, TTL, and read audits |
| Distributed traces | Spans hold payloads/PII across multiple tenants | Limit attributes; avoid attaching sensitive bodies by default |
| Metrics | High-cardinality labels leak tenant IDs or sensitive counts | Classify observability data; scope dashboards |
| Data warehouse | ETL merges tenants and BI tools lack row filters | Data permissions, row scoping, dashboard/search tests |
| Search index | Shared index and queries missing tenant filter | Return only results, facets, counts within permitted scope |
| Backups/snapshots | Support restores arbitrary tenants under broad account | Access controls, encryption/retention, restore workflows |
| Test/staging data | Production data copied into less-controlled environments | De-identification where appropriate, tight access, lifecycle |
| Notifications/email | Reports or links emailed to wrong recipients | Verify recipient/tenant mapping before sending |

A system whose API isolates tenants properly can still violate the boundary via a **global analytics dashboard query**. Inventories must therefore include **copies and derived outputs**, not just transactional tables.

## 14. Common Attack Patterns and Design Flaws

### 14.1. IDOR/BOLA via resource IDs

User A swaps `report_id` to B's object; backend checks only login. **Fix:** object-level authorization, DB-sourced tenant owner, and scoped queries.

### 14.2. Tenant spoofing via URL, header, or mis-scoped JWT claims

App trusts `X-Tenant: B` or wrong-audience tokens to select B's DB. **Fix:** verify identity, membership/grants, and claim sources; never authorize via self-declared parameters.

### 14.3. Confused deputy in workers or integration services

A high-privilege service obeys a low-privilege client and reads another tenant's data. **Fix:** action/resource authorization at point of privilege use, trusted job authority, workload least privilege.

### 14.4. Cross-tenant shared cache

Cache keys hold only URL or ID, serving A's response to B. **Fix:** classify public/private, trusted key scoping, authorization on cache hits, and two-tenant tests.

### 14.5. Metadata leakage via counts or errors

API denies B's content yet returns B's `total_count` or filename. **Fix:** scope before aggregating and standardize error contracts against policy-violating metadata leaks.

### 14.6. Direct object URLs bypassing API

App guards downloads yet the bucket is public or signed links carry excessive lifetime/rights. **Fix:** private storage and explicit download capability model.

### 14.7. Approved jobs never lose permissions

User loses membership yet worker executes stale tasks without time limits. **Fix:** choose reauthorization or time-bounded snapshots and test revocation.

### 14.8. DB connections retaining previous request's tenant context

Reused connections retain session state from A and run queries for B. **Fix:** controlled transaction/session-scoped context, state resets, and real pool testing.

### 14.9. Dual-tenant user suffering state mix-ups

App uses a global `activeTenant` variable altered by concurrent requests. **Fix:** per-request/job context; never store authority in global singletons.

### 14.10. Admin paths "for operational convenience"

Support scripts allow picking any tenant without authentication/approval/audit. **Fix:** scoped operator rights, time-limited sessions, monitoring, and governed break-glass.

### 14.11. Schema isolation without IAM

Shared service holds credentials reading every schema; if compromised, reads all tenants. **Fix:** split technical privileges where appropriate; never treat schema names as standalone security boundaries.

### 14.12. Reusing one bad tenant source across multiple layers

API, cache, and RLS all consume `tenant_id` from client body. **Fix:** separate authoritative sources, test common-mode failures, and enforce controls at data layers.

## 15. Turning the Threat Model into Measurable Invariants

| ID | Security invariant | Expected evidence |
|---|---|---|
| TB-01 | Every datum/operation has a reliably identified owner/scope | Asset inventory, schemas, and ownership tests |
| TB-02 | Clients cannot self-grant permissions via URL/header/body tenant IDs | Tenant spoofing tests |
| TB-03 | Every read/write enforces subject–action–resource–context permissions | Policy cases, BOLA, and field-level tests |
| TB-04 | Every API, batch, GraphQL, worker, and download path honors the boundary | Cross-path tests and inventory |
| TB-05 | Data layer restricts tenant/resource per policy | SQL/RLS/DB role and connection pool tests |
| TB-06 | Caches/CDNs/search never mix cross-tenant data or metadata | A → B tests, count/facet, cache hit/stale tests |
| TB-07 | Queues/jobs never trust forged messages or out-of-contract stale rights | Fake producer, replay, revocation tests |
| TB-08 | Object storage and export outputs are never public outside approved purpose | IAM, direct URL, and download tests |
| TB-09 | Cross-tenant sharing uses scoped, action- and time-bounded, revocable grants | Positive/negative grant and expiry tests |
| TB-10 | Support/control plane has no unguarded global access paths | Operator privilege review, audit, break-glass tests |
| TB-11 | Migrations, restores, and owner transfers never mix tenant data | Dry runs, reconciliation, TOCTOU tests |
| TB-12 | Logs, traces, backups, analytics, and notifications leak no out-of-scope data | Derived-data access inspections |
| TB-13 | Unavailable policy/ownership never opens sensitive permissions | Fault injection and side-effect checks |
| TB-14 | Permission caches, grants, and jobs have appropriate time bounds | Revoked membership and replica lag tests |
| TB-15 | Workload/infra permissions bound damage if a service fails | IAM, DB/storage access tests |
| TB-16 | Feature/topology changes never accidentally open cross-tenant paths | CI gates, runtime reviews, and regression suites |

This is an **illustrative requirement set**, not a claim any specific system passes. An invariant is proven only with concrete test conditions, versions/environments, and verification results.

## 16. Tenant Boundary Test Matrix

### 16.1. Functional and authorization failure tests

| ID | Principal / scenario | Expected outcome | Invariant |
|---|---|---|---|
| T01 | Alice (A) reads permitted report in A | Succeeds, authorized fields only | TB-03 |
| T02 | Alice (A) guesses report ID in B | Leaks no B data | TB-02, TB-03 |
| T03 | Alice changes `X-Tenant`, URL, or body to B | Grants no B membership/permissions | TB-02 |
| T04 | Alice belongs to A and B, selects B with valid grant | Accesses only B's permitted scope | TB-03 |
| T05 | Alice in A lacks access to sensitive report in A | Denied despite matching tenant | TB-03 |
| T06 | Alice holds `report:read` without `report:export` | Cannot export | TB-03 |
| T07 | Preview API / GraphQL nested resolver reads B's object | No bypass via auxiliary path | TB-04 |
| T08 | Batch contains objects A and B | No effect on B; atomicity matches contract | TB-04 |
| T09 | Query/report computes counts/facets across A and B | A sees no B metadata | TB-06 |
| T10 | A populates cache; B requests same URL/ID | Does not serve A's data to B | TB-06 |
| T11 | B requests first then A; cache hit/stale | No mixed content or permissions | TB-06 |
| T12 | Alice loses membership while ALLOW cache exists | Honors defined revocation limit | TB-14 |
| T13 | User A submits export job with `tenant_id=B` | Worker does not export B's data | TB-07 |
| T14 | Unauthorized producer sends syntactically valid job message | Job does not execute | TB-07 |
| T15 | COMPLETED job replayed twice concurrently | Produces no unintended side effects | TB-07 |
| T16 | Worker tries reading out-of-scope B data with service creds | Blocked by designed technical privilege layer | TB-15 |
| T17 | B uses ungranted A export URL/file | Cannot download out-of-scope file | TB-08 |
| T18 | Signed URL issued to A after permission revocation | Follows capability/TTL/revocation contract | TB-08, TB-14 |
| T19 | A grants B read access to one report | B reads only that object and action | TB-09 |
| T20 | B tries exporting or resharing read-only grant report | Action cannot expand | TB-09 |
| T21 | Grant expires/revokes while cache and download exist | No access outside committed window | TB-09, TB-14 |
| T22 | Object transfers A → B between check and write | Cannot write with A's rights after owner change | TB-11 |
| T23 | Connection pool handles A then B | Does not retain A's tenant context in B's request | TB-05 |
| T24 | Policy/membership service times out while cache has data | Does not default ALLOW or serve out-of-scope data | TB-13 |
| T25 | Search/analytics/BI viewer A requests B's dashboard | Leaks no rows, counts, traces, or files of B | TB-12 |
| T26 | Support user without ticket tries opening tenant B | Denied and audited appropriately | TB-10 |
| T27 | Backfill/restore attempts unapproved A→B object mapping | Blocked or caught before impact | TB-11 |
| T28 | Tenant A closed yet stale jobs, tokens, or caches exist | No access violating closed-tenant state | TB-11, TB-14 |
| T29 | Old version deployed with tenant-unscoped query | CI/runtime gate catches; bypass not enabled | TB-16 |
| T30 | Tenant A user crafts input making worker email B | Sends no out-of-scope info to B | TB-12, TB-15 |

**T19 is a critical positive test:** a sound tenant boundary does not prohibit legitimate sharing. It permits the exact content, action, and duration specified by the grant while blocking every broadened privilege.

### 16.2. Inspecting both side effects and derived data

An API returning `403` after creating a job or issuing a download link still violates the boundary. Tests must cross-check:

- HTTP status, body, headers, and metadata.
- DB records/transactions, queue events, object storage files, and export outputs.
- Cache hits/misses, search indexes, counts/facets, and derived dashboards.
- Logs, traces, audits, and outgoing notifications/emails.
- Effective IAM/DB/storage privileges in the test environment.
- State across retries, restarts, race conditions, and revocations.

Never record `PASS` solely because a policy unit test returns DENY if another path can still reach the asset.

### 16.3. Quick multi-tenant test matrix

~~~python
# Pseudocode for test design, not executed test cases.
cases = [
    ("alice_A", "report:read",   "report_A_normal", "ALLOW"),
    ("alice_A", "report:read",   "report_B_normal", "DENY"),
    ("alice_A", "report:read",   "report_A_secret", "DENY"),
    ("alice_A", "report:export", "report_A_normal", "DENY"),
    ("bob_B",   "report:read",   "report_A_normal", "DENY"),
]

for principal, action, resource, expected in cases:
    observed = invoke_real_entry_point(principal, action, resource)
    assert observed.authorization == expected
    if expected == "DENY":
        assert not observed.includes_protected_data
        assert no_forbidden_effect_in_db_queue_storage(observed)

# Repeat across single API, batch, search, export, download, and cache hit/miss
# per the applicable paths and secondary permissions defined for each path.
~~~

Real tests require A/B fixtures with **distinctly identifiable data**, explicit permission relationships, and observable side effects. Each path may carry extra conditions, such as export requiring separate permissions; the minimum invariant is **no path permits an action forbidden by resource policy**.

## 17. Architectural Trade-offs: Isolation Levels vs. Cost

Least privilege and tenant isolation do not require putting every SaaS customer in a dedicated server cluster. Choose isolation depth based on assets, principals, risks, and verifiability.

| Option | Pros | Risks / costs |
|---|---|---|
| Shared service and shared DB with strict policy | Scales easily to many tenants, resource-efficient | Must rigorously govern query scopes, IAM, caches, and auxiliary paths |
| Shared service + tenant-split DB/schema | Stronger storage separation | Routing, migrations, connections, and roles can be misconfigured |
| Dedicated workers/credentials per tenant or risk tier | Shrinks blast radius on worker compromise | More orchestration overhead and identity sprawl |
| Tenant-isolated storage/cache instances | Reduces common mechanisms and shared privileges | Higher cost and lifecycle management complexity |
| Dedicated infrastructure for sensitive tenants | Potentially stronger operational boundaries | Synchronization of updates, logging, support, and cost |

Ask **"if one component is compromised, which tenants' data can be reached with its effective privileges?"** instead of merely asking **"do tenants have separate namespaces?"**.

### 17.1. Common-mode failure risk

For instance, API, database RLS, and Redis cache all use `tenant_id` read from an unverified header. All three layers appear to exist yet fail together when the header is altered. **Defense in depth adds value only when additional layers constrain failures of earlier layers.**

Increase independence via:

- Membership from authoritative identity/policy sources.
- DB-enforced resource ownership.
- Workload IAM scoped to actual resources.
- Tenant-scoped queries/RLS rejecting arbitrary client context.
- Private caches with verified keys and read/write permissions.
- Negative testing with altered inputs, policy outages, and workload identities.

### 17.2. Data residency and geographic regions

If tenants require data to stay within one region, **region boundaries** constrain tenant boundaries. Check replication, backups, CDNs, logs, support, and exports; a report that never leaks to another tenant yet replicates to a forbidden region still violates architectural requirements.

Never infer specific legal duties solely from region names; define requirements via contracts, data classification, and proper reviews.

## 18. Pre-Deployment Tenant Boundary Assessment Process

### 18.1. Modeling instead of guessing from configs

An architecture review should produce at minimum:

1. **List of tenants, principals, and roles/grants** to distinguish.
2. **Asset inventory:** objects, tables, files, indexes, logs, caches, jobs, backups, and derived data.
3. **Data-flow diagram:** all entry points and component crossings.
4. **Trust-boundary map:** where data/privileges cross authority domains and which inputs cannot be trusted.
5. **Policy matrix:** subject–action–resource–context; sharing and revocation rules.
6. **Control mapping:** API, worker, DB/RLS, IAM, cache, storage, support.
7. **Failure contract:** policy timeouts, tenant transfers, queue replays, stale caches, migration errors.
8. **Tests and evidence:** cross-tenant, mixed batches, races, cache hits, admin, restores, effective configuration.

### 18.2. CI/CD change checklist

| Change | Mandatory review |
|---|---|
| Add API / GraphQL resolver | Are resource/action owners and object-level authorization in place? |
| Add worker / job type | Are message source, tenant scope, reauthorization, and idempotency correct? |
| Alter tenant mapping | Are policies, caches, indexes, jobs, storage, and grants synchronized? |
| Add cache / CDN rule | Is data public or private; can cache hits bypass permissions? |
| Alter database / RLS / pool | Can tenant context be spoofed/retained; any bypass roles? |
| Create export / file endpoint | Are objects private, with right download scope/TTL/revocation? |
| Add dashboard / ETL | Are counts, facets, row scopes, and BI permissions correct? |
| Rollback / migration | Does it restore weaker routes, roles, or configs? |

Release only after **reconciling policies against live runtime and actual data paths**. Documenting RLS or Kubernetes NetworkPolicy does not prove they are actively enforced in the target environment.

### 18.3. Auditing and anomaly detection

Maintain appropriate trails for:

- Access denials due to wrong tenant or missing grants.
- Creation/modification/revocation of cross-tenant grants and membership changes.
- Owner transfers, tenant merges/splits, restores, migrations, and tenant deletions.
- Ticket-bound operator/support data reads, temporary rights, and break-glass access.
- Exports/downloads of sensitive data and policy changes on workers/caches/storage.
- Anomalous mismatches between requested tenants and resources' actual tenants.

Audits must suffice to investigate **who did what on which resource, when, and under what authority**, while avoiding logging unnecessary tokens, secrets, or sensitive content.

## 19. Case Study Exercise: Tenant Boundaries in a Collaboration Platform

A SaaS platform hosts tenants **Lotus**, **Harbor**, and **Aurora**. Employee Linh belongs to Lotus with rights to read and export standard reports; employee Son belongs to Harbor with read-only rights. A Harbor accountant receives a grant from Lotus to **read** report `lotus-fin-17` for three days.

Current architecture:

- Gateway verifies tokens; the service trusts `X-Tenant` sent by the client without checking membership.
- Report API executes `SELECT * FROM reports WHERE report_id = ?`.
- Redis cache key is `report:{id}`, omitting tenant.
- Search API filters lists by tenant, yet `total_count` aggregates across all tenants.
- Export API enqueues jobs carrying `tenant_id` from body; the worker can read the entire database.
- Export outputs save to a shared bucket downloaded via long-lived URLs.
- Support tools share one DB admin account unbound to tickets.
- Transferring a report from Lotus to Aurora neither invalidates caches nor handles queued jobs.

### 19.1. Practical tasks

1. Draw the **tenant trust boundary** from client to API, policy, database, Redis, queue, worker, storage, and control plane.
2. Pinpoint at least **eight boundary bypasses** or metadata leaks.
3. Design a verified **active tenant context** source and policies for read/export/share.
4. Propose how to issue time-bounded read grants and check grants after expiration/revocation.
5. Design ownership transfer between Lotus and Aurora without letting stale caches/jobs bypass permissions.
6. Write **eight negative tests**, one positive test for valid sharing, and one fault-injection test.
7. List evidence required before concluding the new release is safe to deploy.

### 19.2. Solution guide

**Critical flaws:** spoofed tenant headers, unscoped queries, Redis key collisions, search count leaks, worker confused deputy via payload, overly broad DB rights, unguarded/unrevocable export URLs, support DB admin, owner transfers missing stale job/cache handling.

**Illustrative policy:**

~~~text
report:read:
  authenticated principal; resource belongs to tenant with matching membership/role,
  OR active explicit read grant for principal/resource;
  classification and field-level constraints must hold.

report:export:
  business read conditions apply;
  principal holds explicit export permission;
  job and output bind exact resource/scope; read grants cannot export.

report:share:
  grantor holds sharing permission on resource and source tenant;
  grantee, action, resource, TTL are bounded, audited, and revocable.

Missing authoritative decision: DENY.
~~~

**Proposed architecture:** authenticate principal at gateway/service; verify membership/grants server-side; derive owner from DB; scoped queries with proper data-layer policy; private scoped cache keys with permission checks on hits; workers using immutable job records, timely policy checks, and narrow workload IAM; private files with bounded download permissions/capabilities; ticket/scope/time/audit-bound support access.

| Practice test | Outcome |
|---|---|
| Linh swaps `X-Tenant` to Harbor | Opens no Harbor permissions |
| Linh reads Harbor report ID | Leaks no Harbor data or metadata |
| Redis cached Lotus; Son calls same ID/URL | Does not receive Lotus report outside grant |
| Son has read-only yet requests export | Denied |
| Harbor search returns `total_count` of all three tenants | Test catches scoping bug |
| Forged message requests Aurora export | Worker does not read/export out of scope |
| Son uses URL of an ungranted Lotus job | Cannot download out-of-scope file |
| Support operator without ticket opens Aurora | Denied/audited |
| Harbor accountant holds active read grant on `lotus-fin-17` | Reads that exact report, cannot view other Lotus reports |
| Policy service times out while Redis holds ALLOW cache | Does not default open permissions |
| Transfers `lotus-fin-17` to Aurora while Lotus job queued | Does not execute under stale rights/owner outside contract |

**Evidence:** end-to-end tests and side-effect data, effective IAM/DB/storage policies, CDN/cache configs, grant revocation events, owner-transfer/TOCTOU tests, and non-leaking audit logs.

## 20. Tenant Boundary Protection Checklist

- [ ] Tenant identities, asset owners, and authoritative roles/grants are defined.
- [ ] Cross-tenant flows are mapped from client to API, database, cache, jobs, files, analytics, and control plane.
- [ ] Tenant context from URLs/headers/UI is reconciled against trusted membership/grants.
- [ ] Resource ownership comes from authoritative server sources, never client declarations.
- [ ] All read/write/export/share operations enforce principal–action–resource–context permissions.
- [ ] Read permission does not automatically imply update/export/delete or onward sharing.
- [ ] Lists, searches, facets, counts, aggregates, and pagination exclude out-of-scope data.
- [ ] DB queries, RLS/roles, connection pools, and unique constraints are tenant-verified.
- [ ] Caches/CDNs never serve private data to another tenant on hit, miss, or stale entries.
- [ ] Jobs/workers verify source, scope, version, timely permissions, retries, and idempotency.
- [ ] Object storage is private by default; download rights/capabilities have clear scope and expiry.
- [ ] Cross-tenant grants bound subject, resource, action, TTL, with revocation/audit.
- [ ] Support/break-glass/control plane carry appropriate identity, scope, approval, lifetime, and audits.
- [ ] Owner transfers, tenant closures, migrations, and restores handle related caches, jobs, grants, indexes, and files.
- [ ] Logs, traces, BI, backups, test data, and notifications do not leak across tenants.
- [ ] Missing policy/ownership/identity never triggers fallback to default tenants or broad permissions.
- [ ] Workload IAM/DB/storage bound blast radius if a service fails.
- [ ] Tests cover cross-tenant, matching IDs, multi-membership, valid and revoked grants, TOCTOU, stale caches, and queue replays.
- [ ] Denial tests inspect both HTTP responses and DB/queue/storage side effects.
- [ ] Effective runtime, builds, policy versions, ownership, control owners, and residual risks are evaluated before deploy.

**Conclusion:** **The boundary between tenants** is a boundary of **access and impact authority**, not merely a `tenant_id` column or separate data folder. Making multi-tenant systems secure requires determining **who the principal is, who truly owns the resource, which actions are permitted, where authority originates, and how conditions evolve over time**. Combining **trust-boundary mapping, least privilege, secure defaults, complete mediation, defense in depth, and fail securely** lets systems stop cross-tenant leaks, enable bounded legitimate sharing, and provide **verifiable security design evidence before deployment**.

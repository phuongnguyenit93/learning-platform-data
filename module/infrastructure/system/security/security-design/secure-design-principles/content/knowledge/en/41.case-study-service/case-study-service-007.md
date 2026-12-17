# Cross-Service Tenant Isolation — A Case Study on Designing Secure Multi-Tenant Systems

## 1. Objectives and opening scenario

A SaaS platform handles order management, invoicing, payments, search, and reporting for multiple organizations. Each organization is a **tenant**. When all data lived in a single service, engineers grew accustomed to adding `WHERE tenant_id = ...` in queries. Once split into Order Service, Billing Service, Export Worker, Search Service, and partner APIs, **tenant context** crosses many boundaries where it can be altered, lost, or interpreted inconsistently.

A classic vulnerability:

1. A user in **tenant A** sends `GET /orders/order-b-17/invoice` to Order API.
2. Order API validates a valid JWT yet skips checking which tenant owns `order-b-17`, forwarding `orderId` to Billing Service.
3. Billing Service trusts "internal calls are already authorized" and uses a service account able to read invoices **for all tenants**.
4. Billing Service returns an invoice belonging to **tenant B**, and Order API passes it back to tenant A's user.

No OS-level exploit was needed; **a client-chosen ID combined with flawed trust assumptions across hops** sufficed to create a cross-tenant data leak.

This lesson belongs to the **Case study service** chapter of module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`, applying **least privilege, secure defaults, defense in depth, and fail-secure error handling**—practicing trust boundary analysis, attack-surface reduction, and pre-deployment architecture evaluation.

After this lesson, learners will be able to:

- Describe **tenant isolation** across identity, business authorization, data, caches, queues, search, storage, logging, and operations.
- Distinguish **client-claimed tenant IDs**, **verified active tenants**, and **authoritative resource-owning tenants**.
- Design **actor–action–resource–tenant** protection across service boundaries to prevent BOLA/IDOR and confused deputy flaws.
- Bind tenant scope across databases, object storage, caches, events, and async commands without trusting bare headers or messages as authority.
- Specify handling for legitimate cross-tenant sharing, background jobs, support/admin tasks, identity propagation, timeouts, replays, and stale authorization.
- Produce test evidence proving a tenant A request produces **zero unintended effects** on tenant B resources unless explicitly permitted by policy.

> **Verification principle:** Tenant isolation is not achieved merely because every table has a `tenant_id` column. It holds only when **every read, write, export, share, and orchestration path enforces tenant boundaries on both success and failure paths**.

## 2. Tenant isolation is an end-to-end property

A **tenant** is the isolation domain for data, configuration, permissions, and resources under product contracts. Depending on the platform, a tenant may be an organization, workspace, enterprise account, or administrative unit. **Users**, **organizations**, and **tenants** need not map 1:1: one user may belong to multiple tenants, and one enterprise may operate multiple workspaces with distinct isolation tiers.

Tenant isolation encompasses at least four goals:

1. **Confidentiality:** Tenant A cannot read, search, infer the existence of, or export Tenant B's private data.
2. **Integrity:** Tenant A cannot edit, delete, grant access to, move funds for, or trigger tasks on Tenant B's resources.
3. **Availability/resource fairness:** Tenant A cannot easily starve Tenant B's quotas, queues, thread pools, or storage beyond agreed bounds.
4. **Control-plane isolation:** One tenant cannot alter another tenant's policies, keys, configs, secrets, webhooks, or integrations.

### 2.1. Terms that must be distinguished

| Term | Meaning | Failure if conflated |
| --- | --- | --- |
| **Principal** | Authenticated identity: human user or workload | Treating workload identity as end-user permissions |
| **Membership** | User's association with a tenant and active roles | Honoring stale membership after revocation |
| **Active tenant** | Tenant selected by user for a session, server-verified | Trusting self-set `X-Tenant-ID` from clients |
| **Resource tenant** | Authoritative tenant owning/scoping a resource | Trusting tenant sent alongside `resource_id` in body |
| **Workload tenant context** | Tenant a job/service is currently authorized to process | Treating a queue message's tenant field as a credential |
| **Cross-tenant grant** | Explicit sharing/delegation policy between tenants | Allowing cross-tenant requests merely because user IDs match |
| **Global operator** | Approved system identity spanning tenants | Granting unbounded `admin` roles lacking purpose, TTL, and audit |

A user holding memberships in both tenant A and B **must still select or bind an explicit verified active tenant per operation**, and policies must check their specific permissions on each target resource. There is no default rule that "because the user belongs to B, a request originating from A's context can read B's data."

### 2.2. Tenants are more than a database column

A system with `tenant_id` columns in its DB can still leak data through:

- Redis caches keyed solely by `document_id` or `user_id`.
- Search indexes returning hits before tenant filtering runs.
- Export workers using global buckets/prefixes and download URLs lacking ownership checks.
- Events omitting tenants or trusting tenant fields supplied by less-trusted producers.
- Logs, traces, analytics, or snapshots mixing multi-tenant records on shared dashboards.
- Broad service accounts or CI tokens capable of reading all tenants upon single-service compromise.
- Global admin APIs and support tools lacking scope, TTL, and audit trails.

Therefore, tenant isolation reviews must follow **data flows and effect points**, not schemas alone.

## 3. Case study: multi-tenant ordering system

The hypothetical platform comprises:

| Component | Responsibility | Key data | Boundaries of concern |
| --- | --- | --- | --- |
| Identity Service | Authentication, memberships, and roles | Users, tenant memberships, tokens | Token issuers/audiences, revoked privileges |
| API Gateway | Authn, routing, quotas | Request context | Lacks metadata to authorize specific orders |
| Order Service | Create, view, update orders | Orders, tenant, owner, status | Actor must hold permissions on that order |
| Billing Service | Issue/view invoices, payment intents | Invoices, ledger | Never trust raw `orderId`/`tenantId` from callers |
| Search Service | Query orders/invoices | Search documents, ACL metadata | Mandatory tenant filtering before exposing results |
| Export Service | Generate reports/CSV/PDF | Export jobs, files | Workers holding broad service accounts |
| Event Broker | Distribute domain events | Topics, envelopes | Producer/consumer ACLs, duplicates, replays |
| Object Storage | Store documents and export outputs | Objects, versions | Prefixes, access URLs, encryption scope |
| Observability | Logs, traces, audits, metrics | Event metadata | Multi-tenant PII/logs risking cross-access |

### 3.1. Flow and trust boundary diagram

```mermaid
flowchart LR
  U["Tenant A user"] -->|B1: JWT, order ID| GW["Gateway"]
  GW -->|B2: verified principal| ORD["Order Service / PEP"]
  ORD -->|B3: authorized order intent| BILL["Billing Service / PEP"]
  ORD --> ODB[("Order DB")]
  BILL --> BDB[("Invoice DB")]
  ORD -->|B4: outbox event| MQ["Broker"]
  MQ -->|B5: event| EXP["Export Worker / PEP"]
  EXP --> ST[("Scoped object storage")]
  ORD -->|B6: query| SRCH["Search Service"]
  SRCH --> IDX[("Search index")]
  ID["Identity / membership"] -.-> ORD
  ID -.-> BILL
  ID -.-> EXP
```

**B1–B2:** Clients control path IDs, query params, bodies, and headers; the gateway authenticates tokens yet does not authorize a tenant merely from `tenant_id` in the request.

**B3:** Service A authenticates to B via workload identity, yet B must check business permissions or an **authorized intent**. This is a prime confused-deputy point if B runs under a broad account.

**B4–B5:** Messages can replay, arrive late, violate schemas, or originate from limited producers. Workers must never treat a message's tenant field as authorization.

**B6:** Search queries can diverge from live Order Service permissions. Indexes may hold stale or multi-tenant documents, requiring strict query/filter/response scoping.

### 3.2. Warning signs of existing flaws

- Gateway checks only `authenticated == true`, leaving downstream services assuming authorization succeeded.
- Billing Service reads `X-Tenant-ID` and `invoiceId` directly from requests without looking up ownership in the DB.
- One `app_reader` account shared across Order, Billing, and Export can read every tenant.
- Search queries apply tenant filters **after** retrieving the top 100 hits; pagination/counts leak cross-tenant info.
- Export Worker reads client-supplied `object_key`s and mints signed URLs without checking tenants.
- Response caches key `invoice/{id}` solely on `id`, even when IDs collide or policies differ across tenants.
- Support roles hold global access lacking purpose, ticket references, TTL, or separate audits.

These warning signs are **test hypotheses**, not automatic proof of active exploitation; verify via policies, code paths, and negative tests.

## 4. Establishing security invariants before writing policies

A **security invariant** is a property the system must uphold across retries, failovers, rollbacks, stale caches, and concurrent services.

For this case study:

1. **Read isolation:** every response carrying private data pertains only to resources the principal is authorized to read for that tenant/resource.
2. **Write isolation:** every state mutation targets an **authoritative resource tenant**; request context cannot arbitrarily reassign ownership/tenants.
3. **No implicit delegation:** broadly privileged services never exercise their technical power for callers lacking valid business authority/intents.
4. **Async isolation:** jobs create side effects strictly on approved tenants and resources; retries/replays never expand scope.
5. **Cache/search isolation:** every cache hit, search hit, count, facet, snippet, link, and exported object obeys tenant scope.
6. **No privilege on failure:** missing memberships, policies, resource owners, or verification data never fall back to `allow` for sensitive actions.
7. **Auditability:** sensitive actions record actor/workload, action, resource reference, tenant scope, policy version, and outcome.
8. **Controlled cross-tenant access:** inter-tenant sharing exists only under explicit grants specifying action, resource, expiry, and conditions.
9. **Resource isolation:** quotas, concurrency caps, and queue bounds prevent one overloaded tenant from starving the platform.

### 4.1. Expressing a testable invariant

```text
For every principal p, action a, resource r and entry point e:
  if r.tenant != trusted_active_tenant(p, e)
     AND no verified grant permits (p, a, r):
      no protected read, write, export or side effect may succeed.

This must hold regardless of API version, service hop,
cache hit, event redelivery, provider timeout or rollback.
```

This states the target. **Legitimate cross-tenant grants** must be modeled explicitly: cross-tenant access is not unconditionally banned when products support approved sharing. When grants exist, enforcement points verify scope, actor, resource, action, and expiration.

## 5. Separating client-supplied tenant context from trusted sources

### 5.1. Never trust headers as authorization proof

Example request:

```http
GET /v1/invoices/inv_982 HTTP/1.1
Host: api.example.test
Authorization: Bearer <token-of-user-in-tenant-A>
X-Tenant-ID: tenant-B
X-Role: admin
```

Clients can alter `X-Tenant-ID` and `X-Role` freely. If servers trust them to pick DB connections, RLS contexts, or policy inputs, callers can hop tenants.

Proper flow:

1. Authenticate tokens/sessions per defined issuer, audience, expiry, and security rules.
2. Extract **principal** from verified auth outputs, not raw headers.
3. If the client selects an active tenant, verify membership and tenant-selection rights against an authoritative source.
4. Load the resource by ID; read the **resource tenant** from trusted metadata, never from client payloads.
5. Evaluate **actor–action–resource–tenant** before executing.
6. Where cross-tenant sharing applies, check specific cross-tenant grants rather than shortcuts like `is_member_of_any_tenant`.

### 5.2. Active tenant models for multi-tenant users

Suppose user U belongs to both tenant A and B, and the UI offers a "Switch workspace" button. Switching workspaces must not simply trust a client-modifiable `active_tenant=B` cookie. The server binds requests to a **verified active tenant**, confirming live membership and target resource ownership.

Use server-side sessions/contexts or tenant-scoped tokens per contract. Either way, roles and memberships change: enforce token lifetimes and explicit revalidation rules for exports, role grants, or payments.

### 5.3. Never confuse service identity with user identity

Order Service may authenticate to Billing Service with mTLS or workload tokens, proving **which workload is calling**. It does not prove the underlying user is authorized to refund a specific invoice. Billing Service needs an integrity-protected **actor identity/intent** or explicit scoped, time-bound business delegation.

**Confused deputy:** Workload B holds rights to read all invoices and is tricked by user A via workload A into reading tenant B's invoice. Prevent this by enforcing business authorization **where B produces effects** and minimizing B's privileges.

## 6. Cross-service authorization: where should PEPs live?

A **Policy Enforcement Point (PEP)** enforces authorization decisions on live requests; a **Policy Decision Point (PDP)** evaluates policies; a **Policy Information Point (PIP)** supplies attributes. These can run as libraries or separate services rather than separate deployments per function.

### 6.1. Responsibilities by layer

| Layer | Controls to enforce | Assumptions to reject |
| --- | --- | --- |
| Gateway | Authn, protocol limits, rate limits, coarse scopes | A valid JWT grants access to all invoices |
| Service mesh | mTLS/workload identity, service-to-service allowlists | Allowing workload A to call B grants user A all B's resources |
| Domain service | Actor–action–resource–tenant, business state, field scope | Caller already checked so domain can skip checks |
| Database | Least-privilege accounts, tenant-scoped queries/RLS/constraints | Application queries never forget tenant filters |
| Broker/worker | Producer/consumer ACLs, intent binding, dedup, expiry | Queued messages are always valid and still authorized |
| Storage/egress | Prefix/bucket scopes, URL issuance, destination checks | Knowing an object key implies download rights |
| Admin/support | JIT roles, purpose/tickets, approvals/audits | "Internal admin" means unbounded global access |

**Defense in depth** does not mean repeating the exact same `if tenant_id` five times; each layer enforces the invariant it controls. Gateway blocks anonymous callers; Billing checks owners/payments; databases constrain tenant rows; workers verify intents; storage locks prefixes.

### 6.2. Decisions must bind the exact target object

An authorization decision like `allow(invoice.read)` is overly broad if reusable across any invoice. Bind principal, action, resource, tenant, context, and policy version/freshness proportional to risk.

If Order Service checks permission for `inv_A` and Billing subsequently queries `inv_B` due to an ID swap, the system applied a valid decision to **the wrong object**. Maintain consistent identifiers and scopes down to the query/side-effect point using conditional queries and version checks.

## 7. Designing service-to-service call contracts

Internal API contracts should express **authorized intent** rather than forwarding raw tenant headers. For example, Order Service retrieving the invoice for a verified order:

```json
{
  "operation": "invoice.read_for_order",
  "order_ref": "ord_201",
  "invoice_ref": "inv_982",
  "request_reference": "req_7e12",
  "delegation_ref": "del_4ac9"
}
```

This is an illustrative payload. **`delegation_ref` alone does not prove authorization**; Billing Service must resolve or verify the intent/grant from a trusted source and match workload identity, user, resource, action, tenant, and expiration.

### 7.1. Conditions for an internal call

1. **Workload identity:** the calling service is authorized for this operation over an authenticated channel.
2. **Intent/actor:** the call binds to a permitted actor or system task.
3. **Resource binding:** order and invoice relationships are confirmed server-side, never trusted from body IDs alone.
4. **Tenant binding:** the order/invoice tenant matches the active tenant or a valid cross-tenant grant.
5. **Temporal constraints:** tokens/delegations match required audience, expiry, and policy freshness.
6. **Output scope:** Billing returns only fields needed for the operation, omitting unrelated payment details.
7. **Failure semantics:** lacking a trusted decision, never read or return sensitive data.

### 7.2. Avoid forwarding raw user tokens indiscriminately

Passing full user access tokens across every downstream increases token exposure and violates audience boundaries. Depending on architecture, use supported token exchange/delegation, signed authorization contexts verified for source/audience, or server-stored business intents passed by reference.

Each pattern requires **an owner, TTL, scope, revocation path, and tests**. Never stuff raw role/tenant JSON into an unverified `X-Trusted-Context` header lacking origin and integrity protection.

## 8. Pseudocode: checking resources at the point of execution

The Billing Service example below shows **check ordering**, not framework-specific production code.

```python
def read_invoice_for_order(request, verified_workload):
    # 1. Workload identity and internal API permission.
    require_workload_permission(
        verified_workload,
        action="billing.invoice.read_for_order",
    )

    # 2. Server-held intent, never raw request roles/tenants.
    intent = authorized_intent_store.load(request.delegation_ref)
    if intent is None or not intent.is_valid_for(
        workload=verified_workload,
        operation="invoice.read_for_order",
        now=trusted_clock(),
    ):
        return safe_denial()

    # 3. Validate input IDs against contract and intent.
    order_id = parse_opaque_id(request.order_ref)
    invoice_id = parse_opaque_id(request.invoice_ref)
    if not intent.binds(order_id=order_id, invoice_id=invoice_id):
        return safe_denial()

    # 4. Load minimal metadata from authoritative store.
    meta = invoice_repository.authorization_metadata(invoice_id)
    if meta is None:
        return safe_not_found()

    # 5. Verify invoice-order relation and true tenant.
    if meta.order_id != order_id:
        return safe_denial()
    decision = authorizer.decide(
        principal=intent.business_actor,
        action="invoice.read_for_order",
        resource=meta,
        tenant_scope=intent.verified_tenant,
        policy_context=intent.context,
    )
    if not decision.is_valid_allow_for(meta.id, meta.tenant_id):
        return safe_denial()

    # 6. Scoped query and projection to minimize exposed data.
    result = invoice_repository.read_scoped(
        id=meta.id,
        tenant_id=decision.allowed_tenant,
        expected_version=meta.version,
        fields=decision.allowed_fields,
    )
    if result is None:
        return safe_conflict_or_reauthorize()

    audit_authorized_read(intent, meta, decision)
    return serialize_allowed_fields(result, decision.allowed_fields)
```

**Properties to verify:** `intent` must be created under controlled authentication/authorization. PDP outputs may require channel verification, versioning, expiry, and obligations. If `meta` mutates between lookup and read, `expected_version` illustrates one TOCTOU fence; writes require matching transactions or conditional updates.

Never rely solely on `safe_not_found()` to prevent existence leaks: timing, list counts, caches, and error bodies can still disclose existence. Design responses per policy and test real data paths.

### 8.1. Code missing boundary checks

```python
# INSECURE: workload identity is treated as user authorization.
def get_invoice_bad(request, service_token):
    if verify_internal_service_token(service_token):
        return db.find_invoice_by_id(request.invoice_id)
    return unauthorized()
```

The bug is not token verification—it is **omitting tenant/owner and business checks on the invoice** while the DB account can fetch any invoice.

## 9. Database isolation: picking a model and testing effective rights

Three common data layouts carry trade-offs across operations, cost, isolation, and blast radius:

| Storage architecture | Advantages | Residual risks | What must be verified |
| --- | --- | --- | --- |
| **Shared tables + `tenant_id`** | Simple, resource-efficient | Queries missing tenant filters; broad account reads all rows | Row scoping, RLS/constraints, cross-tenant tests |
| **Schema/database per tenant** | Clearer logical boundary, per-schema grants | Misrouted connections, shared accounts/quotas, simultaneous migration bugs | Authoritative tenant-to-DB map, credentials, backup/restore |
| **Dedicated environment per tenant** | Stronger infra/quota/key isolation within design scope | Shared control plane, CI/CD, IAM, DNS, and staff | Account/network/key isolation, management-plane access, patching |

**No model guarantees tenant isolation automatically** if service accounts are overly broad or API authorization is skipped. Choose based on requirements and prove via testing.

### 9.1. Tenant-scoped queries and joins

Example reading an invoice under a verified tenant:

```sql
SELECT invoice_id, order_id, total_minor, status
FROM invoices
WHERE tenant_id = :verified_tenant_id
  AND invoice_id = :invoice_id;
```

With a join:

```sql
SELECT i.invoice_id, o.order_id, i.total_minor
FROM invoices AS i
JOIN orders AS o
  ON i.order_id = o.order_id
 AND i.tenant_id = o.tenant_id
WHERE i.invoice_id = :invoice_id
  AND i.tenant_id = :verified_tenant_id;
```

Joining on `tenant_id` prevents bad relationships from linking two tenants when IDs are not globally unique. Consider composite keys `(tenant_id, resource_id)`, matching foreign keys, and unique constraints to enforce integrity beyond query code.

**Critical:** `:verified_tenant_id` must come from verified authorization context, never raw `X-Tenant-ID` or JSON bodies.

### 9.2. RLS is a defense layer, not license to drop domain checks

**Row-Level Security (RLS)** or equivalents restrict which rows a DB session can read/write. However:

- Never run runtime queries under accounts holding `BYPASSRLS` or superuser unless genuinely required.
- Set DB tenant context from trusted sources and reset safely between requests, as connection pools reuse sessions.
- Test real queries, migrations, backups, admin paths, and jobs for effective privileges.
- RLS knows nothing about business-state rules like `invoice.refund` and does not protect data once copied to caches or search indexes.

**Conceptual pattern** for DBs supporting session context and RLS: middleware sets tenant context only after verifying the principal and runs queries under a constrained DB role. Production designs must stop low-privilege callers from tampering with context and verify transaction/connection pooling behavior.

### 9.3. TOCTOU and moving resources across tenants

If a service verifies a resource's tenant at T1 while a legitimate migration transfers ownership at T2, a write at T3 acts on stale authorization. Guard critical mutations with versions, conditional updates, transactions/locks, or reauthorization per contract.

```sql
UPDATE invoices
SET note = :new_note,
    version = version + 1
WHERE invoice_id = :invoice_id
  AND tenant_id = :verified_tenant_id
  AND status = 'DRAFT'
  AND version = :expected_version;
-- Succeed only when exactly one row is updated.
```

Tenant transfers require dedicated authorized workflows with audits and referential integrity. **Never let clients "change tenant" via ordinary field updates to `tenant_id`.**

## 10. Tenant isolation in caches and session stores

Caches are a frequent source of cross-tenant bugs because they often bypass domain authorization logic.

### 10.1. Cache keys must include decision scope

Dangerous example:

```python
# INSECURE if IDs can collide or responses vary by tenant/role.
cache_key = f"invoice:{invoice_id}"
```

Safer keys include **tenant, resource, action, field scope, and policy version** whenever cached values depend on them:

```python
cache_key = scoped_cache_key(
    tenant_id=decision.allowed_tenant,
    action="invoice.read",
    resource_id=invoice_id,
    projection=decision.allowed_fields,
    policy_version=decision.policy_version,
)
```

Principal details need not enter every cache key if the cached payload is purely internal raw state **never returned directly** and every read re-runs authorization. However, when caching **permission-shaped responses**, keys and TTLs must reflect every variable affecting the decision.

### 10.2. Cache hits must not bypass authorization

Two valid strategies by risk level:

1. **Cache internal data + re-authorize every read:** always evaluate the caller's permissions and project fields per live decision.
2. **Cache authorized responses:** key on identity/tenant/action/resource/context/policy version, paired with TTLs and invalidation/revocation.

The fatal flaw is "on Redis hit, return immediately without hitting the domain PEP," letting an unauthorized user receive another user's cached response.

### 10.3. Testing eviction, TTLs, and stale allows

- User A reads invoice A validly, then user B requests the same ID.
- User A switches active tenant while session/cache keys keep the old tenant.
- Owner/grant is revoked while a cached entry stays alive.
- Cache returns an entry built under an older policy version; does the service revalidate?
- Cache server fails; does fallback run an unscoped DB query or relax permissions?

Tenant-scoped cache keys do not replace authorization checks **between two users in the same tenant**. Verify field-level and resource-level grants for sensitive data.

## 11. Search, pagination, and analytics: leaks beyond the response body

Search Service may index documents across tenants. Fetching the top 100 global hits and filtering down to 10 tenant A hits in the API still leaks information via **total counts, facets, sort orders, pagination, latency, or snippets**.

### 11.1. Scope before querying and aggregating

| Output element | Risk if filtered too late | Protection |
| --- | --- | --- |
| Search hits | Other tenants' documents appear | Enforce tenant filters in the search engine/query, not just client-side |
| Total count | Users infer how many docs another tenant owns | Count strictly within authorized subset |
| Facets/aggregations | Leaks categories, statuses, or creators | Compute aggregations post-filter |
| Snippets/highlights | Excerpts from unauthorized documents | Enforce field scope and ACLs at index/query/response |
| Sorting/pagination | Cursors or ordering reflect out-of-scope data | Scope cursors and filter before pagination |
| Suggestions/autocomplete | Leaks other tenants' customer or project names | Tenant-aware indexing/queries; test suggestions explicitly |
| Analytics/BI | Shared reports expose sensitive details | Dedicated aggregation policies; never rely on UI filters |

### 11.2. Stale indexes and revoked access

Search indexes update asynchronously and can lag behind ACL or ownership edits. For sensitive content:

- Store trusted tenant/ACL metadata in the index;
- Filter accurately at query time;
- Re-authorize hits before returning full details or exporting;
- Define freshness contracts and fail closed when indexes disagree with the source of truth;
- Reindex/backfill data and permissions without cross-tenant mixing.

Never treat "the index usually syncs in a few seconds" as proof that revocations apply immediately.

## 12. Events and queues: tenant context is not permission

When Order Service emits `OrderCreated`, workers may process it minutes later, replay after timeouts, or encounter older schemas.

Illustrative envelope:

```json
{
  "event_id": "evt_539",
  "event_type": "OrderCreated",
  "schema_version": 2,
  "order_ref": "ord_201",
  "tenant_ref": "tenant-a",
  "intent_ref": "intent_83",
  "occurred_at": "2026-12-03T09:00:00Z"
}
```

**`tenant_ref` inside a message is merely an attribute to verify**, not proof the actor is authorized. Authority resides in order records, approved business intents, verified workload credentials, or domain policies.

### 12.1. Safe consumer processing sequence

1. Authenticate message provenance via broker ACLs/producer identity rather than trusting topics named "internal."
2. Validate size, schema, event type/version, IDs, and state to reject ambiguous payloads.
3. Load the business intent/resource from authoritative storage; verify **`tenant_ref`, `order_ref`, action, and expiration**.
4. Verify workload privileges and delegated business authorization per contract.
5. Execute conditional transitions and deduplicate via unique keys/state versions at the side-effect boundary.
6. ACK only after durable state persistence per contract; enforce retry budgets and ACL/retention-protected DLQs.
7. Manual replays must revalidate targets, policies, tenants, and revocations—never click "requeue" blindly.

### 12.2. Unsafe vs. safe consumer examples

```python
# INSECURE: message dictates tenant and export path.
def export_bad(message):
    docs = db.find_all(message["document_ids"])
    storage.write(message["destination_key"], make_archive(docs))
```

A sound worker does not read arbitrary IDs with a global account or trust `tenant_ref` blindly; it verifies an approved job and reads within scope:

```python
def export_authorized(message, verified_worker):
    require_workload_permission(verified_worker, "export.execute")
    event = parse_supported_event(message)

    job = job_repository.load(event.intent_ref)
    if job is None or not job.is_valid_for(event.order_ref):
        return reject_and_audit("invalid_intent")
    if job.tenant_id != event.tenant_ref:
        return reject_and_audit("tenant_mismatch")

    decision = authorizer.check_export_intent(job, verified_worker)
    if not decision.valid_allow:
        return reject_and_audit("access_denied")

    if not claim_job_idempotently(job.id):
        return no_op_if_completed_or_owned_else_retry()

    docs = document_repo.read_scoped_projection(
        tenant_id=job.tenant_id,
        document_ids=decision.resource_ids,
        fields=decision.allowed_fields,
    )
    return storage.write_scoped_once(
        tenant_id=job.tenant_id,
        job_id=job.id,
        documents=docs,
    )
```

This example assumes `claim_job_idempotently` and `write_scoped_once` implement reliable transactions/idempotency; it does not cover full object-store synchronization. Handle crashes post-object-write and pre-ACK so duplicate copies never land in wrong prefixes or expose unauthorized URLs.

### 12.3. Event replays and tenant migration

When a resource moves tenants via a valid workflow, older events carrying the previous tenant may arrive late. Consumers must never honor stale events to recreate copies in the old tenant or restore revoked access. Use source-of-truth state/versions and transition rules; route ambiguous cases to reconciliation queues rather than guessing.

## 13. Object storage and exports: external data boundaries

Exports carry elevated risk because they bundle many resources into **a single portable file**. Platforms often secure `GET /invoices/{id}` while leaving `POST /exports` unprotected.

### 13.1. Mandatory controls

- Export creation APIs must check **export** permission across every requested resource per policy, not merely `read` or login status.
- Workers must verify business intents at side-effect time per approved delegation models.
- Database queries must enforce tenant and field scope; explicit cross-tenant grants require per-resource checks.
- Storage permits workers to write only to authorized buckets/prefixes; client-supplied paths/recipients **are never treated as permissions**.
- Sensitive files require ACLs, encryption, retention/TTLs, and cleanup—never default public-read.
- Download endpoints must verify user/tenant/job/resource. Signed URLs act as **bearer capabilities**: enforce short TTLs and keep them out of logs or broad sharing.
- Emit audits/metrics for file creation, downloads, expirations, revocations, and cleanup.

### 13.2. Prefixes alone are not isolation

An object key like `tenant-a/exports/job_42.zip` isolates nothing if workers hold `storage:*` across buckets or download endpoints skip authorization. Prefixes hold value only when **policies, queries, credentials, URL issuers, and download handlers** all enforce them.

For shared-bucket designs, write negative tests proving tenant A workloads cannot read/write tenant B prefixes when storage-layer isolation is required. Where one shared service identity writes across prefixes, enforce domain controls, evaluate blast radius, and never claim bucket prefixes alone isolate tenants.

## 14. Cross-tenant sharing and legitimate exceptions

B2B platforms routinely have valid cross-tenant requirements:

- A parent company viewing selected subsidiary reports.
- An external accountant invited by tenant A to inspect specific documents.
- A partner processing payments or fulfillment for multiple tenants.
- Support engineers accessing ticket-scoped data under temporary grants.

**Tenant isolation does not ban all inter-tenant data flows.** It ensures flows occur only under **explicit, narrowly scoped authorization**.

### 14.1. Minimal grant model

```json
{
  "grant_id": "gr_16",
  "issuer_tenant": "tenant-a",
  "grantee": "accounting-partner-7",
  "resource_ref": "invoice-set-2026-q4",
  "actions": ["invoice.read_summary"],
  "valid_until": "2026-12-31T23:59:59Z",
  "purpose": "quarterly-accounting-review"
}
```

Such a record is merely **data modeling**, not authorization proof unless you verify the issuer had authority to share, authenticate the grantee, confirm resource ownership, check expiry/revocation, and enforce field scopes.

### 14.2. Specific review questions

1. Who can **issue grants**? Can they delegate privileges they do not hold?
2. Is sharing scoped to one resource, a group, the entire tenant, or future records?
3. Are `read_summary`, `download`, `export`, `refund`, and `write` distinguished?
4. When a grant is revoked, do caches, search indexes, signed URLs, and running jobs honor the revocation boundary?
5. Can recipients onward-share or mint long-lived tokens from the grant?
6. Are issuer, grantee, purpose, validity, and usage audited?

Never treat `is_admin` on one tenant as implicit authority across every tenant in an "enterprise group" without an explicit verified policy.

## 15. Support, admin, and system tasks

Operational tasks—incident debugging, billing reconciliation, backups, fraud checks, or infra maintenance—must span tenants. These are **heavily guarded privileged paths**, never reasons to skip tenant checks platform-wide.

### 15.1. Actor classification and controls

| Actor | Valid scope | Controls |
| --- | --- | --- |
| Regular user | Resources inside tenant and explicit grants | Authn, RBAC/ABAC/ReBAC, resource PEP |
| Tenant A admin | Resources and admin settings of tenant A | Zero default access to tenant B |
| Support operator | Data subset tied to approved ticket/purpose | JIT, TTL, scope, approval, dedicated audit |
| System reconciler | Registered operations lacking final outcomes | Workload identity, action allowlist, idempotency |
| Migration worker | Explicit resource set in approved plan | Dedicated credential, job ID, scope, and rollback |
| Incident break-glass | Controlled emergency duty | Finite rights, strong authn, alerts/post-review |

**Never collapse** runtime, migration, backup, security audit, and admin identities into one broad global account. Even a role named `support_viewer` requires effective-privilege inspection to catch inherited broad grants.

### 15.2. Control planes have tenant boundaries too

Tenants configure webhooks, API keys, quotas, SSO settings, retention, and encryption keys. An authorization bug on these control APIs leaks tenant B data even if data APIs check `tenant_id` everywhere.

For example: tenant A updates tenant B's webhook URL to an endpoint A controls, exfiltrating B's sensitive events. **Configs, keys, and egress paths** require tenant isolation equal to business data.

## 16. Cross-service failure modes: failing securely while staying operational

In distributed systems, services can lose access to Identity Service, policy engines, or tenant metadata stores. Broken retries/timeouts and fallbacks can shatter tenant isolation.

| Failure mode | Dangerous mistake | Design behavior |
| --- | --- | --- |
| PDP timeout | `except: allow` or "allow any authenticated user" | Never run sensitive operations lacking a decision |
| Stale membership cache | Revoked tenant B access remains active | TTL/invalidation/revalidation aligned to risk |
| Missing tenant metadata | Assign resource to caller's active tenant | Reject/quarantine and reconcile ownership |
| Order Service timeout | Billing trusts raw `invoiceId` on retries | Re-verify resource/intent inside Billing |
| Queue redelivery | Worker re-exports to a new destination | Dedup, preserve original intent and scoped destination |
| Out-of-order events | Old grant event restores revoked access | Version/state transitions and freshness |
| Cache unavailable | Query DB without tenant filter "for speed" | Keep scoped query/PEP; handle errors within scope |
| Search index lag | Serve hits/snippets with stale ACLs | Reauthorize or deny lacking freshness guarantees |
| DB failover | Stale replica lacks recent revocations | Enforce consistency contracts; never honor stale allows |
| Service rollback | Old build ignores new tenant fields/policies | Gate rollbacks; pause feature if old build breaks isolation |
| Audit outage | Run sensitive ops lacking mandatory evidence | Durable buffer or block per approved policy |
| Quota exhaustion | One tenant starves shared worker pools | Per-tenant quotas, backpressure, bulkheads |

**Failing securely does not mean stopping everything.** Classified public data may continue serving from vetted caches, yet **private reads or exports must never proceed** without trusted tenant context and authorization.

### 16.1. Policy caches during dependency outages

An integrity-protected policy snapshot with matching audience/environment, TTL, and narrow scope may serve pre-evaluated decisions safely within revocation lag limits. Test expiry and revocation latency bounds. Never cache a blanket `allow` keyed solely by `role` across tenants/resources.

### 16.2. Retries never extend privileges

Operation IDs and idempotency keys track/retry a single intent, **not credentials**. Status endpoints still need authn/authz; requests rejected for lost privileges must never retry with another identity or tenant header to sneak past policies. Background jobs experiencing privilege revocation obey the approved business-intent model.

## 17. Threat modeling: cross-tenant leakage paths

| Attack/bug vector | Scenario | Affected assets | Defenses |
| --- | --- | --- | --- |
| **BOLA/IDOR** | User A swaps `invoice_id` to invoice B | Invoice B, PII, payments | Resource-level PEP, scoped DB queries |
| **Confused deputy** | Order A asks Billing to read B via workload token | Tenant B data | Verify workload and actor/intent at Billing |
| **Tenant header spoofing** | Send `X-Tenant-ID=B` | Routing/DB policies | Verified tenant selection; ignore self-claimed headers |
| **Mass assignment** | Body injects `tenant_id` or `owner_id` | Owner/resource mapping | Input DTO allowlists, server-owned fields |
| **Cache key collision** | B's response stored under unscoped key | B confidentiality | Tenant/action/resource-aware caches and reauth |
| **Search ACL drift** | Index serves B hits/snippets to A | Private docs, metadata | Scoped filters/aggregations, freshness gates |
| **Event spoofing/replay** | Message carries `tenant=B`, `approved=true` | Unauthorized refunds/exports | Producer ACLs, intent verification, idempotency |
| **Object key tampering** | User picks a key in B's prefix | B files/backups | Server-chosen paths, storage IAM, download PEP |
| **Global support role** | Operator abuses role lacking TTL/tickets | Multiple tenants | JIT, purpose, least privilege, audits |
| **Cross-tenant grant escalation** | User A shares B data they do not own | Tenant B data | Grant issuer authorization and constrained delegation |
| **Wrong DB routing** | Tenant A routed to DB B via bad metadata | Integrity and confidentiality | Authoritative mappings, scoped identities, negative tests |
| **Mixed-version rollback** | Old service ignores `REVOKED` policy | Revoked privileges | Compatibility/security gates and staged rollouts |
| **Log/analytics leakage** | Full requests/responses land in shared dashboard | Multi-tenant PII | Redaction, ACLs, retention, access reviews |
| **Noisy neighbor** | Tenant A submits unbounded jobs | Tenant B availability | Quotas, fair scheduling, rate limits, bulkheads |

Threat modeling must include **curious or malicious legitimate users**, partners, over-privileged internal operators, leaked credentials, and unintentional software bugs. "Only external attackers are dangerous" is an inadequate assumption.

## 18. End-to-end tenant isolation testing

Effective tests must **cross real boundaries**. Unit-testing a `belongs_to_tenant` helper proves nothing about whether workers, search, or storage invoke it accurately.

### 18.1. Preparing distinguishable test fixtures

Provision at least:

- **Tenant A:** user A1 (viewer), A2 (editor/admin), order A, invoice A, export A.
- **Tenant B:** user B1, order B, invoice B, export B; include some IDs resembling tenant A formats.
- **User AB:** member of both A and B holding different roles in each.
- **Time-bound cross-tenant grant:** A shares one specific doc with a principal in B for `read_summary` only.
- **System/support identity:** temporary ticket-scoped access, never global read by default.
- **Transferred/revoked resources and pending jobs:** to test staleness, caches, and replays.

Use synthetic data—never live customer records—to prove cross-tenant denial.

### 18.2. Negative and positive test matrix

| Test | Execution | PASS criteria |
| --- | --- | --- |
| Positive read | A1 reads authorized order A | Returns expected fields, audited under tenant A |
| BOLA/IDOR | A1 requests order B by exact ID | Denied; leaks zero B details via body/counts/exploitable timing |
| Tenant spoofing | A1 sends `X-Tenant-ID=B` | Authoritative tenant unchanged |
| Multi-membership | User AB in active tenant A requests B resource lacking intent/grant | Follows contract; never silently switches scope |
| Billing cross-service | Order API calls Billing with invoice B instead of A | Billing PEP denies, returns zero B data |
| Workload bypass | Internal service presents valid credential without business intent | Reads zero out-of-scope invoices |
| Direct DB query | Runtime account tries reading another tenant's schema/rows | DB/data-plane blocks per approved model |
| Cross-tenant cache | Warm cache as B, then request as A | Never serves B's cached response |
| Field-level cache | Viewer requests after admin warms cache | Leaks zero admin-only fields |
| Search list/count | A1 searches terms unique to B | Zero B hits, counts, facets, or snippets |
| Search pagination | B records interleaved with A in index | Cursors and ordering reflect only A scope |
| Export mixed IDs | A1 requests export `[invoice A, invoice B]` | Zero files containing B; adheres to explicit whole/partial policy |
| Object download | A1 guesses export B URL/file ID | Denied; issues zero signed URLs for B |
| Message tenant tampering | Alter `tenant_ref` from A to B | Consumer rejects or detects job mismatch |
| Replay revoked job | Replay expired/revoked event | Never re-exports or grants out of policy |
| Valid cross-tenant grant | User B reads A's shared doc (`read_summary`) | Returns only granted fields/operations |
| Excess cross-tenant grant | Same grant attempts `export`/`update` | Denied, zero side effects |
| Expired support grant | Reuse expired ticket/JIT scope | Denied, properly audited |
| Tenant quota overload | Tenant A floods export jobs | Tenant B stays served within fairness targets |

**Check side effects:** for every denial, verify zero unauthorized DB writes, created objects, emitted events, issued tokens, or provider calls. An API returning `403` while a worker still writes an export file is a **FAIL**.

### 18.3. Fault injection and mixed-version testing

| Fault scenario | PASS criteria |
| --- | --- |
| PDP/Identity Service timeout | Zero `allow_all` or false cross-tenant rights |
| Missing tenant metadata | Resource never defaults to caller's tenant |
| Redis unavailable | Fallback queries retain tenant scope and authz |
| Stale cache/policy post-revocation | Subsequent requests honor defined revocation SLA |
| Search index ACL lag | Leaks zero revoked data beyond contract bounds |
| Queue redelivery post-export | Creates zero duplicate outputs in wrong prefixes |
| Stale event after tenant transfer | Never restores old owner or data in prior tenant |
| Billing Service rollback | Older build preserves invariants or rollback/feature is blocked |
| DB primary failover, stale replica | Never authorizes new actions from unauthoritative stale state |
| Object storage outage | Never switches to public buckets or disables authz |
| Audit sink failure | Sensitive actions obey defined audit policy without false audit claims |

### 18.4. Property-based tests

Express invariants for automated test generation:

```text
For all principals p, resources r, actions a, entrypoints e:
  if not authorized(p, a, r, trusted_context(e)):
      no protected data or side effect for r is exposed to p.

For all async jobs j and side effects x:
  effect_tenant(x) must equal the trusted tenant scope of j,
  unless a valid, explicit cross-tenant grant authorizes x.

For all caches c and search responses s:
  results visible to p must be a subset of the resources
  authorized for p at the required policy freshness.
```

Property tests complement rather than replace integration tests and do not automatically prove revocation **timeliness**. They must share approved policy semantics, use synthetic fixtures, test concurrency, and run against real deployment configs.

## 19. Observability and auditing without leaking tenant data

Tenant isolation needs operational proof, yet telemetry itself leaks data if logging entire requests/responses.

| Signal | What it detects | Safety bound |
| --- | --- | --- |
| `authz_decision_total` by action/outcome | Spikes in denies/allows across deploys | Avoid high-cardinality doc/user ID labels |
| `cross_tenant_denial_total` | BOLA probes or client bugs | Aggregate metrics; never expose B resources to A |
| `tenant_context_missing_total` | Broken propagation/adapters | Never default to first tenant |
| `policy_version_mismatch` | Drift across gateway/domain/workers | Assign owners and drift alerts |
| `cache_scope_violation_test` | Unscoped cache keys or projections | Test findings via synthetic data |
| `search_acl_lag` | Delayed index permission sync | Never mark "protected" before measuring |
| `export_cross_scope_denial` | Workers receiving out-of-scope resources | Minimal audit, never log file contents |
| `queue_replay_suppressed` | Active dedup and event ordering | Never log raw tokens or signed URLs |
| `tenant_quota_saturation` | Noisy-neighbor stress | Monitor quotas while shielding tenant metadata |
| `support_override_used` | Privileged exception access | Separate audit with purpose, TTL, and approval |

### 19.1. Tracing decisions is not propagating privileges

A trace ID links spans across `Gateway → Order → Billing → Worker`, yet **trace IDs are not credentials**. Never treat `X-Correlation-ID` as proof the caller was authorized upstream. Separate **telemetry context**, **authenticated principals**, and **authorization/delegation context**.

### 19.2. Audits need independent accountability

Audits for sensitive actions record actor, workload, action, safe resource references, tenant scope, policy version, decision, and outcome. Enforce audit integrity, access control, retention, and query controls; never dump tokens, passwords, full payment details, or export contents for quick debugging.

When an audit sink fails, handling (proceed/buffer/reject) must follow pre-approved business obligations—never claiming audit succeeded lacking evidence.

## 20. Practical case study: data leak via Export Service

### 20.1. Context

A contract management platform serves tenants **Alpha** and **Beta**. `POST /exports` lets users export contracts by sending IDs in the body. Gateway authenticates the user. The API accepts `tenant_id` from the body to emit an event:

```json
{
  "tenant_id": "beta",
  "document_ids": ["contract-beta-17"],
  "format": "csv",
  "destination_key": "exports/beta/job-88.csv"
}
```

The worker consuming `ExportRequested` uses a service account holding `SELECT` on all contract tables and `PutObject` on all prefixes. The worker skips actor/intent checks, queries `document_ids`, and writes the CSV. The download endpoint checks only that the user is logged in and knows `export_id`.

A logged-in Alpha user submitted that request and downloaded Beta's file. After patching the API to ignore `tenant_id` in the body, the team realized attackers could still replay queue messages or hit the download endpoint directly.

### 20.2. Learner tasks

1. Draw at least **five trust boundaries** in this flow and state who controls data at each boundary.
2. Identify every **missing authorization** or **over-privileged credential**, beyond the body `tenant_id` flaw.
3. Define tenant isolation invariants across API, worker, database, storage, and download.
4. Design an export contract using business intents with field scope, ownership, expiration, and revocation rules.
5. Build a positive/negative test matrix covering job submission, queue replays, caching, and downloads.
6. Outline how to roll out fixes without leaving legacy API/worker paths open as bypasses.

### 20.3. Reference analysis

**Trust boundaries:** client→Gateway; Gateway→Export API; Export API→job store/outbox; broker→worker; worker→database; worker→storage; storage/download→user. Real systems also add support/admin, audit, and CI credential boundaries.

**Flaws:** trusting client-supplied tenant; skipping per-contract `document.export` authorization; over-privileged worker service account; messages holding tenant/IDs unverified against approved intents; client-selected storage prefixes; downloads treating `export_id` as an unauthenticated bearer token; missing replay and revocation controls.

**API fix:** resolve verified active tenant from authenticated principal; fetch metadata for all requested docs and enforce per-resource export rights or approved partial-export semantics. Persist an `APPROVED` job storing tenant, actor, resource list, field scope, expiry, provenance, idempotency key, and audit inside a local transaction with outbox.

**Worker fix:** verify workload/producer, load authoritative job from store, verify tenant, actor/intent, expiry, and status; query DB scoped by tenant and allowed projections; write to server-determined paths with private ACLs/TTL/idempotency; ensure replays never leak out-of-scope records.

**Download fix:** status/download endpoints authenticate and authorize actor–action–export resource/tenant, issuing short-TTL signed URLs rather than accepting raw client object keys. On grant revocation, handle active access per policy and keep URL lifetimes tight.

**Defense in depth:** narrow DB accounts and storage IAM, isolate worker identities, check search/caches if exports pull from search results, alert on cross-tenant denials, and test v1/v2 routes.

### 20.4. Handover test plan

| Test | Action | Expected |
| --- | --- | --- |
| Valid Alpha export | Alpha picks authorized Alpha contract | File contains exact allowed fields and tenant |
| Alpha submits Beta contract | Swap document ID | Deny; zero files contain Beta data |
| Alpha spoofs Beta tenant | Alter body/header tenant | Grants zero access |
| Export mixed IDs | Select both Alpha and Beta | Whole/partial behavior per policy; zero Beta leakage |
| Queue tampering | Alter `tenant_ref`/`document_ids` | Worker checks job and rejects |
| Queue replay | Replay post-completion or post-expiry | Zero unauthorized outputs or revived privileges |
| Direct storage access | Worker accesses backup/Beta prefixes | Policy rejects per design model |
| Download guessing | Alpha guesses Beta `export_id` | Deny; no signed URL issued |
| Revocation | Revoke access while job pending | Honors approved delegation policy; never widens scope |
| PDP timeout | Break policy engine at API/worker | Releases zero private data lacking decisions |
| Warm cache | Beta views file, Alpha hits cached endpoint | Zero cache hits returning Beta data |
| Rollback | Deploy v1 worker post-new policy | v1 preserves invariants or is blocked from running |

**Acceptance evidence:** policy and test results tied to deployed versions, before/after DB rows/objects/events, actor/action/tenant audits, worker effective-privilege checks, confirmation Beta data is absent from Alpha files, and runbooks for incomplete jobs.

## 21. Security design review and release gate checklist

Review multi-service changes against these questions:

1. **Tenant model:** Are tenants, workspaces, accounts, user memberships, and active tenants defined consistently?
2. **Assets:** Which data, configs, keys, billing, jobs, and metadata require isolation?
3. **Trust boundaries:** Do diagrams cover APIs, meshes, queues, workers, DBs, caches, search, storage, analytics, support, and egress?
4. **Identities:** Are workload and end-user identities separated with clear issuers, audiences, expirations, and provenance?
5. **Authoritative tenants:** Where is resource tenant resolved; do any paths treat raw headers/bodies as authority?
6. **Authorization:** Do all protected actions enforce actor–action–resource–tenant at side-effect points?
7. **Cross-tenant grants:** Do legitimate shares bind issuers, recipients, scopes, expiries, revocations, and audits?
8. **Data plane:** Do DBs, RLS/constraints, connection routing, cache keys, search filters, facets, and prefixes enforce real isolation?
9. **Async:** Are producer/consumer identities, business intents, idempotency, replays, and policy freshness controlled?
10. **Least privilege:** Do service accounts, CI, support, and backups hold minimal effective privileges for their duties?
11. **Fail securely:** On Identity/PDP/tenant-metadata/cache/broker failures, are sensitive ops blocked per policy?
12. **Temporal:** Do membership/grant/role revocations take effect within measured bounds, and are queued jobs handled properly?
13. **Noisy neighbors:** Do quotas, rate limits, and bulkheads isolate one tenant's load from others?
14. **Response privacy:** Do errors, counts, pagination, search snippets, export statuses, and logs avoid leaking out-of-scope details?
15. **Positive tests:** Do legitimate workflows succeed under narrowed permissions?
16. **Negative tests:** Do cross-tenant tests PASS across APIs, internal services, DBs, caches, search, queues, storage, downloads, and admin tools?
17. **Side effects:** Are denials proven to cause zero unauthorized DB writes, events, files, tokens, or provider calls?
18. **Rollout/rollback:** Do mixed versions, policy drift, and rollbacks preserve invariants or deny safely?
19. **Operations:** Are audits, telemetry, reconciliation, owners, and exception workflows clearly established?
20. **Evidence:** Are approvals backed by policy/config versions, test fixtures, real read/write results, and owner sign-offs rather than UI screenshots?

Review deliverables should include **the tenant model**, trust boundary diagrams, security invariants, principal–action–resource matrix, data/identity flows, policy/credential scopes, negative test suites, fault-injection results, runbooks, and open findings with owners.

## 22. Conclusion: protecting tenants at every privilege handoff

**Cross-service tenant isolation** is never achieved by a single `tenant_id` header, a Gateway filter, or extra DB replicas. It is an **end-to-end property**: verified identities, authoritative resource tenants, policies bound to concrete actions, and data-plane/queue/cache/search/storage layers upholding those exact boundaries.

Core design principles applied throughout:

- **Least privilege:** users, workloads, workers, CI, and support execute only required actions/resources with explicit scopes and TTLs.
- **Secure defaults:** whenever owner/tenant, permissions, tokens, or business intents are unverified, refuse sensitive operations.
- **Defense in depth:** Gateway, domain PEPs, databases, brokers, storage, and egress reinforce each other rather than relying on one layer.
- **Attack-surface reduction:** eliminate fake trusted headers, over-privileged shared accounts, unscoped cache keys, and legacy routes skipping authz.
- **Fail securely:** timeouts, replays, stale caches, failovers, and rollbacks never leak or mutate data beyond the authorized tenant.

During reviews, ask: **"If a tenant A user controls IDs, headers, messages, or retry timing, which broadly privileged service could be tricked into touching tenant B's data—and which layer proves that cannot happen?"** Only with **clear permission contracts, enforcement at side-effect boundaries, and negative tests across every live path** can you trust tenant boundaries hold.

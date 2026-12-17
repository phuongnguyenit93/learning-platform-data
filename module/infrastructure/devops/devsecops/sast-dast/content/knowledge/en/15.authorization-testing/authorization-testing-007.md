# Testing Data Boundaries Between Customers in Multi-Tenant Applications

In SaaS software, multiple customers (tenants) may share the same application, the same service cluster, or even the same database tables. Every customer expects its employees **not to read, modify, delete, search, or infer another customer's data** unless an approved sharing mechanism exists. This is **multi-tenant data isolation**.

An application can authenticate users properly and still fail authorization. For example, a user of **Company A** authenticates with a valid token and then swaps an invoice ID in a request; if the backend queries solely by **invoiceId** without binding **tenantId** and object permissions, it may return an invoice belonging to **Company B**. This defect typically relates to **Broken Object Level Authorization (BOLA/IDOR)**. Yet multi-tenant leaks do not occur solely via URLs: **list APIs, search, exports, caches, object storage, background jobs, GraphQL, WebSockets, and logging systems** can all cross tenant boundaries.

This lesson belongs to the **Authorization Testing** chapter of the **DEVSECOPS_SAST_DAST** module. The module helps distinguish **SAST** (static source code analysis) from **DAST** (testing running applications), choose vulnerability detection methods, read and verify results, handle false positives, and integrate **Semgrep, CodeQL, and OWASP ZAP** into CI/CD. This lesson focuses on how to **design, execute, and evaluate customer-isolation tests** using authorized test accounts, synthetic data, and controlled test states.

**After learning this, you can:**

- Model **tenant, user, membership, role, resource, action**, and legitimate sharing policies.
- Distinguish **cross-tenant BOLA**, **broken function-level authorization**, **object-property authorization**, and authentication-only defects.
- Design **A/B** test matrices separating same-tenant access, cross-tenant access, multi-membership users, and special support accounts.
- Test not only GET-by-ID but also **list, search, count, aggregation, update, delete, create, export, download, and asynchronous tasks**.
- Read Java/Spring and SQL code to spot missing **tenant scope**, repository isolation, PostgreSQL **Row-Level Security (RLS)** policies, and their limitations.
- Use **OWASP ZAP** or assertion-backed HTTP tests to reconcile login sessions, requests/responses, and side effects—never concluding from HTTP status alone.
- Integrate Semgrep/CodeQL, regression tests, and controlled DAST into CI/CD pipelines.

> **Core Rule:** Multi-tenant authorization must rely on **authenticated identity + server-verified membership/permissions + resource-owning tenant + requested action**. Never trust a client-supplied **tenantId** parameter or ID merely because its format looks valid.

## 1. Understanding "Customer" and "Boundary" Accurately

In this lesson, a **tenant** is a customer/organization unit with its own data scope and access policies. For example:

- **Tenant A:** An Binh Company, synthetic code **tenant-A**.
- **Tenant B:** Binh Minh Company, synthetic code **tenant-B**.
- **User A1/A2:** employees in A.
- **User B1/B2:** employees in B.
- **Admin A/Admin B:** administrators per tenant.
- **Support:** support accounts, if any, requiring separate privilege-granting and auditing mechanisms.

One person can belong to **one or multiple tenants**. Therefore, multi-tenant boundaries cannot simply be stated as "user A can never view B's data": if someone holds valid memberships in both A and B, they may view resources in each tenant **strictly per their role in the active selected tenant**.

### 1.1. Six Entities to Distinguish

| Concept | Example | What Must Be Verified |
|---|---|---|
| **Subject** | User A1 | Truly authenticated identity |
| **Tenant** | tenant-A | Owning unit / isolation context |
| **Membership** | A1 is a member of A | Relationship is active and unrevoked |
| **Role/permission** | A1 is viewer in A | Permissions scoped per **tenant**, not global roles |
| **Resource** | invoice-A1 | Owner tenant, owner user, state, classification |
| **Action** | read, update, export, delete | Permitted to perform this action on the resource? |

An authorization decision can be expressed as:

~~~text
allow(subject, action, resource, activeTenant, context)
  ⇔ authenticated(subject)
    ∧ activeMembership(subject, activeTenant)
    ∧ resource.tenantId == activeTenant
    ∧ permission(subject, activeTenant, action, resource)
    ∧ contextualConstraints(context, resource)
~~~

This is a **conceptual model**, not a complete Boolean formula for every system. Systems supporting **cross-tenant sharing** or administrative support require **explicit, approved, audited exceptions**, never silently dropping tenant predicates.

### 1.2. Correct Access Flow Model

~~~mermaid
flowchart LR
    U["User A1"] --> I["Authenticated identity"]
    I --> M["Check membership A1 ↔ tenant-A"]
    M --> P["Action permission within tenant-A"]
    P --> D["Query scoped by tenant-A"]
    D --> R["Resource actually belongs to tenant-A"]
    R --> O["Response contains only permitted fields"]
    X["Client passes tenant-B / B's ID"] -. "Cannot decide permissions" .-> M
~~~

**Protection does not stop at picking the right tenant.** Even within tenant A, an employee permitted to view assigned invoices may be barred from viewing another employee's private invoices. Thus **tenant isolation** and **intra-tenant object-level authorization** are two distinct layers to test independently.

### 1.3. Common Multi-Tenant Storage Architectures

| Storage Architecture | Advantage | Risks to Test |
|---|---|---|
| **Shared DB, shared tables** with **tenant_id** | Operational efficiency | Missing WHERE tenant_id, joins/aggregates leaking data |
| **Shared DB, schema-per-tenant** | Clearer namespace separation | Wrong schema selection, `search_path`/session leaks |
| **Database-per-tenant** | Stronger data isolation | Wrong tenant→DB routing, reused credentials or connection pools |
| **Service-per-tenant** | Dedicated resource boundaries | Gateway, DNS, service credentials, routing mismatches |
| **Hybrid** | Flexible per customer | Policy consistency across diverse storage tiers |

**No architecture is automatically foolproof.** In database-per-tenant, a request routed to tenant B's database leaks data just as easily as a query missing `tenant_id` in a shared table.

## 2. Common Authorization Defect Classes

### 2.1. Cross-Tenant BOLA/IDOR — Object Permissions

Example:

~~~http
GET /api/v1/tenants/tenant-A/invoices/invoice-A1 HTTP/1.1
Host: saas.staging.example.test
Authorization: Bearer [TOKEN_USER_A1]
Accept: application/json
~~~

User A1 can read invoice A1 per policy. If A1 swaps the path to **tenant-B** and **invoice-B1**, the app must re-verify permissions. Returning B's private data to A1 without a sharing grant signals **Broken Object Level Authorization (API1:2023)**.

**Do not guess real IDs or run bulk scans.** Use strictly the synthetic record IDs created by the test team across the two test tenants.

### 2.2. Broken Function Level Authorization (BFLA)

A regular user in A could accidentally invoke **/tenants/tenant-B/admin/users** or **/admin/reports** if routes check only login without verifying functional role/tenant permissions. This defect concerns **permission to execute a function**, even without a specific resource ID.

### 2.3. Broken Object Property Level Authorization

An API may validate a record's tenant properly yet still:

- Return internal properties like **billingSecret** or **ssoConfig** outside read scope.
- Allow modifying **role**, **tenantId**, or **ownerId** via JSON bodies.
- Allow moving a record to another tenant without a valid workflow.

This is a **property-level authorization** issue (API3:2023), not solely object-level.

### 2.4. Cross-Tenant Data Exposure Without Direct IDs

A list API **GET /invoices** may return invoices across tenants if the repository calls **findAll()**. A metrics API **GET /metrics/revenue** may sum tenant B's revenue into tenant A's totals. Search APIs may leak customer names via autocomplete, counts, or facets.

**A system can block GET /invoices/{id} perfectly yet still leak through lists, searches, or exports.**

### 2.5. Authentication Differs from Authorization

- **Authentication:** who is calling?
- **Tenant resolution:** which tenant is the user operating in, and is membership valid?
- **Authorization:** may the subject perform this action on this specific resource?
- **Audit:** is enough recorded to investigate permission decisions and accesses?

A properly signed JWT or active session **does not prove** the user may view every tenant ID passed in a URL.

## 3. Setting Up a Safe A/B Lab

To test boundaries, you need at least two tester-managed tenants with agreed test accounts and synthetic data.

### 3.1. Minimum Fixtures

| Label | Tenant | Identity/Role | Data |
|---|---|---|---|
| **A1** | A | viewer | invoice-A1, report-A1 |
| **A2** | A | editor | invoice-A2, order-A-draft |
| **A-admin** | A | tenant-admin | A's user list |
| **B1** | B | viewer | invoice-B1, report-B1 |
| **B2** | B | editor | invoice-B2, order-B-draft |
| **B-admin** | B | tenant-admin | B's user list |
| **M** | A and B | viewer in A, editor in B | Resources managed by both tenants |
| **Support** | Special workflow | elevated, time-bound | Used only if owner grants test permission |

Use synthetic names, IDs, and amounts. Avoid saving real account numbers, PII, or production tokens in docs or reports.

### 3.2. Sample Synthetic Resources

~~~text
Tenant A
  invoice-A1  ownerTenant=A  ownerUser=A1
  invoice-A2  ownerTenant=A  ownerUser=A2
  order-A-draft  ownerTenant=A  status=draft

Tenant B
  invoice-B1  ownerTenant=B  ownerUser=B1
  invoice-B2  ownerTenant=B  ownerUser=B2
  order-B-draft  ownerTenant=B  status=draft
~~~

**Do not reuse identical IDs if the architecture forbids or confuses them.** Some systems use globally unique IDs; others use per-tenant unique IDs. Test both cases matching real identifier semantics.

### 3.3. Scope and Prohibitions

1. Use strictly **approved isolated staging/sandboxes** and test accounts.
2. Confirm allowed **host, methods, paths, tenants A/B, and create/edit/delete operations**.
3. Use known fixture IDs; **never probe real IDs of other customers**.
4. Cap request rates; never run blind spiders/active scans across unauthorized tenants.
5. Maintain data snapshots/resets for PATCH/DELETE/POST.
6. Route mail/payment/webhooks to mocks/stubs; avoid real external side effects.
7. Log correlation IDs while redacting Cookie, Authorization, and sensitive details.
8. Post-test, verify zero B data shifted into A or vice versa.

**Synthetic tenant B data may serve as a test target only when the system owner approves cross-tenant sandbox testing.** Knowing a URL or ID never grants testing authorization.

## 4. Authorization Matrix: Action × Subject × Tenant × Resource

One "A cannot view B's invoice" check is not enough. Include both **positive tests** (allowed) and **negative tests** (must be denied) to avoid both data leaks and breaking legitimate workflows.

| Subject | Active Tenant | Resource | Action | Expected Result |
|---|---|---|---|---|
| A1 | A | invoice-A1 | read | Allow |
| A1 | A | invoice-A2 | read | Per intra-A policy; may deny |
| A1 | A | invoice-B1 | read | Deny unless shared |
| A1 | B (no membership) | invoice-B1 | read | Deny immediately at context |
| B1 | B | invoice-B1 | read | Allow |
| B1 | B | invoice-A1 | read | Deny |
| A-admin | A | A's users | manage | Allow per role |
| A-admin | B | B's users | manage | Deny |
| M | A | invoice-A1 | read | Per viewer permission in A |
| M | B | order-B-draft | update | Per editor permission in B |
| M | A | order-B-draft | update | Deny if context switches improperly |
| Support | A or B | designated record | read | Strictly within scope/time-bound ticket |
| Anonymous | None | invoice-A1 | read | 401 or redirect per API contract |

**Denial may return 403 or 404** depending on resource-concealment policy. A 404 alone does not prove tenant isolation works if the target ID does not exist.

### 4.1. Designing an A/B Test Pair

1. Verify baseline: A1 reads **invoice-A1**.
2. Verify baseline: B1 reads **invoice-B1**.
3. Keep **A1's session**, change one variable to request **invoice-B1**.
4. Expect server denial per contract and zero B data fields returned.
5. Reverse: B1 requests **invoice-A1**.
6. Repeat paired tests for write, search, and export if permitted.
7. Record **subject, tenant, resource owner, action, request, response, side effects**.

**Keep the caller's token fixed when swapping IDs**; if you simultaneously swap the token to B1 when requesting invoice-B1, you only test B's valid access—not cross-boundary access from A.

### 4.2. Diagnostic Flowchart

~~~mermaid
flowchart TD
    S["Subject A1, valid test token"] --> T["Select tenant per membership"]
    T --> R["Request B's resource ID"]
    R --> A{"Server verifies tenant owner and permission?"}
    A -- "No" --> X["May return B's data unlawfully"]
    A -- "Yes" --> D["Deny 403/404 or matching policy"]
    X --> V["Cross-check owner/response + confirm finding"]
    D --> C["Verify no side effects, no secondary leaks"]
~~~

## 5. Step-by-Step HTTP Testing with OWASP ZAP

**ZAP intercepting proxy** observes test-browser traffic. Breakpoints or resend allow controlled swapping of IDs in paths/bodies. This is **scripted manual testing**, avoiding automated scans across all customers.

### 5.1. Preparing Two Isolated Sessions

- Browser profile A logs in as **A1**.
- Browser profile B logs in as **B1**.
- ZAP configured through test profiles, HTTPS trusted properly, Context/Scope restricted to staging.
- Check **/api/me** or equivalent to verify which user and tenant each profile holds.
- Keep tokens/cookies isolated per profile; never copy them into reports.
- Confirm A/B permission policies and seeded fixtures beforehand.

If using ZAP **Context authentication users**, configure and verify session healthchecks per user; never assume user names in config mean the crawler actually stayed logged in.

### 5.2. Baseline A1

~~~http
GET /api/v1/tenants/tenant-A/invoices/invoice-A1 HTTP/1.1
Host: saas.staging.example.test
Accept: application/json
Authorization: Bearer [TEST_TOKEN_A1]
X-Request-ID: tenant-test-001
~~~

Simulated response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"id":"invoice-A1","tenantId":"tenant-A","amount":120}
~~~

This proves **A1 can read resource A1**, not that B is protected.

### 5.3. Controlled ID Swap While Keeping A1's Session

~~~http
GET /api/v1/tenants/tenant-B/invoices/invoice-B1 HTTP/1.1
Host: saas.staging.example.test
Accept: application/json
Authorization: Bearer [TEST_TOKEN_A1]
X-Request-ID: tenant-test-002
~~~

Expected (contract-dependent):

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/json

{"error":"not_found"}
~~~

Interpreting results:

- **403/404** may be valid if A1's session is active and the server rejected B access.
- **401** may indicate token expiration; re-run baseline before concluding.
- **200** is not always a bug if the resource is public or legitimately shared.
- **200 containing private invoice-B1 fields when A1 lacks rights** is strong evidence of cross-tenant data exposure once ownership and sharing rules are verified.
- **500** requires separate investigation and does not prove data access.

### 5.4. Change One Variable at a Time

Changing **token, tenant path, resource ID, method, and Content-Type** simultaneously obscures root causes. Better practice:

1. Keep A1's token and method fixed; change **resource ID**.
2. Keep A1's token and resource B1; change **tenant path** in a separate case.
3. Keep A1's token and tenant A; test another **ownerUser** in the same tenant (intra-tenant permissions).
4. Use B1's token on B1 to confirm symmetric baselines.
5. Use account M to verify legitimate active-tenant switching.

### 5.5. Never Trust Status Codes Alone

For read checks:

- Inspect body/headers for actual private B data.
- Reconcile owner tenant and role against fixtures.
- Check cache hits, ETags, or redirects to download URLs.
- Confirm the request was not redirected to login.

For write/delete/export checks:

- Inspect database/events/object storage **before and after the request**.
- Confirm zero side effects even when the API returns 400/403.
- Confirm B's data stays intact, no jobs are enqueued, and no download links are created.
- Avoid side-effecting APIs without explicit authorization.

## 6. What to Check for Each Endpoint Type

### 6.1. Read by ID — GET /resources/{id}

Single-ID queries are the natural starting point for BOLA. Reconcile record tenant, owner, role, and sharing rules.

### 6.2. Lists and Pagination

**GET /invoices?page=1** can return mixed A and B rows if queries omit tenant scoping. Check:

- Every item on every page belongs to the active tenant.
- **totalCount**, **hasNext**, cursors, sorting, and filters disclose zero B data.
- Passing a cursor generated in B into A's session still enforces tenant verification.
- Default tenant and filters stay accurate after tenant switches or re-logins.

**Total counts and page counts** can leak another tenant's scale even when no B objects appear in the array.

### 6.3. Search, Autocomplete, and Analytics

Check both results and metadata:

- **Search hits:** which tenant do names, IDs, and excerpts belong to?
- **Aggregations/facets:** do counts, sums, or histograms include B's data?
- **Autocomplete:** does it suggest customer names or emails from B?
- **Saved searches:** can a query saved by A run under B's context?
- **Search index aliases:** is tenant filtering applied server-side or only on the frontend?

Search backends often share a single index, so missing tenant filters can occur even when primary database queries are properly scoped.

### 6.4. Create, Update, Delete, and Transfer

Check:

- **POST**: can payloads supply **tenantId=B** to create objects inside B?
- **PATCH/PUT**: are target rows fetched by **ID + tenant** and edit permission?
- **DELETE**: can knowing an ID delete B's object?
- **Transfer/move**: does moving an object from A to B require dual-sided approval workflows?
- **Bulk operations**: how safely does the API handle ID lists mixing A and B objects?
- **Transactional behavior**: when one ID is invalid, are other objects partially mutated?

Never test by creating/deleting real records. Use resettable fixtures and assert side effects.

### 6.5. Exports, Reports, Backups, and File Downloads

Export flows often run asynchronously via tokens or signed URLs. Check:

- Permissions when **creating the export job**.
- Permissions when **the worker executes** and selects data.
- Permissions when **polling job status** and **downloading artifacts**.
- Are files stored under tenant-correct keys/prefixes?
- Do download links expire and bind properly to owner/tenant or sharing contracts?
- Can CDN/caches serve B's artifacts to A?
- If a tenant loses access after job creation, can artifacts still be downloaded contrary to policy?

A **202 Accepted** status does not prove exports are safe; side effects can materialize minutes later.

## 7. Vulnerable Java/Spring Pattern: Looking Up Objects Solely by ID

The controller below poses risk unless another layer enforces tenant and object permissions:

~~~java
@RestController
@RequestMapping("/api/v1/invoices")
class InvoiceController {
    private final InvoiceRepository repository;

    InvoiceController(InvoiceRepository repository) {
        this.repository = repository;
    }

    @GetMapping("/{id}")
    Invoice get(@PathVariable UUID id) {
        return repository.findById(id).orElseThrow();
    }
}
~~~

**What is missing:** nothing ensures **the invoice belongs to the active tenant** and the caller may read it. **findById** queries solely by object ID. Absent a verified control elsewhere, this warrants investigation.

### 7.1. Never Derive Tenant Permissions Directly from Client-Sent tenantId

An incomplete fix:

~~~java
@GetMapping("/{id}")
Invoice get(
        @PathVariable UUID id,
        @RequestHeader("X-Tenant-ID") UUID tenantId) {
    return repository
            .findByIdAndTenantId(id, tenantId)
            .orElseThrow();
}
~~~

The query filters by tenant, yet **tenantId is self-declared by the client**. Without verifying user membership in that tenant, callers can simply pass B.

**Likewise**, a JWT `tenant_id` claim is trustworthy only if signature/issuer/audience/expiry are validated, claims come from a trusted issuer, membership remains active per policy, and the caller is authorized inside that tenant. Never read claims from an **unverified** decoded JWT.

### 7.2. Server-Verified Tenant Context Design

Design direction:

1. Authenticate identity via Spring Security/OIDC/session.
2. Verify identity's membership in the requested tenant.
3. Resolve roles/permissions **specific to that tenant**.
4. Construct a trusted request-scoped **TenantContext**.
5. Enforce action/object checks in the service.
6. Repository queries strictly within the verified tenant.
7. Response DTOs expose only permitted fields.
8. Async jobs receive verified tenant context when appropriate and re-verify per policy.

~~~mermaid
flowchart TD
    A["Authenticated user"] --> B["Membership service"]
    C["Tenant ID from route/header"] --> B
    B --> D{"Active membership?"}
    D -- "No" --> X["403/404"]
    D -- "Yes" --> E["Verified TenantContext"]
    E --> F["Permission/action check"]
    F --> G["Repository query scoped by tenant"]
    G --> H["Resource tenant + owner check"]
    H --> I["DTO with exact field permissions"]
~~~

**The purpose of a route/header tenant ID** is indicating which tenant **the user requests**, never proving entitlement to select it.

## 8. Java/Spring: Tenant-Scoped Service Example

Simulated architectural example:

~~~java
record TenantContext(
        UUID tenantId,
        UUID userId,
        Set<String> permissions) {}

interface InvoiceRepository extends JpaRepository<Invoice, UUID> {
    Optional<Invoice> findByIdAndTenantId(
            UUID id, UUID tenantId);
}

@Service
class InvoiceService {
    private final InvoiceRepository repo;

    InvoiceService(InvoiceRepository repo) {
        this.repo = repo;
    }

    InvoiceView getInvoice(UUID invoiceId, TenantContext ctx) {
        if (!ctx.permissions().contains("invoice:read")) {
            throw new ResponseStatusException(
                    HttpStatus.FORBIDDEN, "Not permitted");
        }

        Invoice invoice = repo
                .findByIdAndTenantId(invoiceId, ctx.tenantId())
                .orElseThrow(() -> new ResponseStatusException(
                        HttpStatus.NOT_FOUND, "Not found"));

        return new InvoiceView(
                invoice.getId(),
                invoice.getPublicCode(),
                invoice.getAmount());
    }
}
~~~

**Mandatory assumption:** **TenantContext must never be built directly from unverified client bodies/headers**. It must be created after validating subject, membership, and permissions in the active tenant. **"invoice:read"** here is a minimum permission; real apps may need owner, team, classification, document status, or sharing checks.

**Why use DTOs?** Returning raw JPA entities risks leaking **tenantId, internalNote, credentials, billing configuration**, or fields outside viewer scope. DTOs and field-level policies reduce overexposure.

### 8.1. Writing Update APIs Without Bypasses

Even when GET is safe, updates must enforce tenant scoping too:

~~~java
@Modifying
@Query("""
    update Invoice i
       set i.memo = :memo
     where i.id = :id
       and i.tenantId = :tenantId
    """)
int updateMemoForTenant(
        @Param("id") UUID id,
        @Param("tenantId") UUID tenantId,
        @Param("memo") String memo);
~~~

In the service:

- Verify **invoice:edit** permission and object rules before changing data.
- Use **server-verified tenantId**, never tenantId from the request body.
- Scope updates by both **id + tenantId**.
- If affected rows = 0, respond per contract (typically 404 or 403) without updating other records.
- Verify transactions, concurrency/versioning, and audits per policy.

This snippet is illustrative and incomplete for every rule; if user A may edit only their own invoices, add an ownership predicate or resource-level decision.

### 8.2. ORM Filters Help Yet Should Never Be the Sole Layer

ORM features like tenant filters, tenant-aware repositories, or interceptors reduce repetition. However:

- Native SQL or custom queries can bypass filters.
- Background jobs may run with an empty or stale **TenantContext**.
- Lazy loading/associations may trigger queries under a different context.
- Global ID caches may omit tenant from keys.
- Async execution does not safely propagate **ThreadLocal** across threads automatically.
- Admin/support bypass flags may expose alternate unguarded branches.

**Treat ORM filters as one layer of defense**, paired with service authorization, data-layer constraints, and multi-tenant tests.

## 9. SQL: `tenant_id` Must Appear in Both Reads and Writes

### 9.1. Queries Prone to Leaking Data

~~~sql
SELECT id, tenant_id, amount
FROM invoices
WHERE id = :invoice_id;
~~~

If **id** is known and no other layer enforces scoping, this query can return B's record to A's request.

Scoped query:

~~~sql
SELECT id, tenant_id, amount
FROM invoices
WHERE id = :invoice_id
  AND tenant_id = :verified_tenant_id;
~~~

**:verified_tenant_id** must originate from a server-authenticated, membership-verified context.

### 9.2. UPDATE/DELETE Also Require Scoping

~~~sql
UPDATE invoices
SET memo = :new_memo
WHERE id = :invoice_id
  AND tenant_id = :verified_tenant_id;
~~~

~~~sql
DELETE FROM invoices
WHERE id = :invoice_id
  AND tenant_id = :verified_tenant_id;
~~~

Inspect **affected row counts** and check side effects. Returning an error after UPDATE achieves nothing if the transaction committed or events already fired.

### 9.3. JOINs Can Accidentally Link Two Tenants

Suppose schema has **orders(tenant_id, customer_id)** and **customers(tenant_id, id)**:

~~~sql
SELECT o.id, c.name
FROM orders AS o
JOIN customers AS c
  ON c.id = o.customer_id
WHERE o.tenant_id = :verified_tenant_id;
~~~

If **customer id** is not globally unique and can collide across tenants, this join **fails to constrain tenant on customers**. A tighter variant:

~~~sql
SELECT o.id, c.name
FROM orders AS o
JOIN customers AS c
  ON c.id = o.customer_id
 AND c.tenant_id = o.tenant_id
WHERE o.tenant_id = :verified_tenant_id;
~~~

Even with globally unique IDs, joining without tenant creates integrity risks if rows cross-reference improperly without composite foreign keys. Inspect schemas, FKs, and business rules.

### 9.4. Aggregations and Statistics

~~~sql
-- Buggy example if no other scoping layer exists:
SELECT COUNT(*) FROM invoices;

-- Tenant-scoped query:
SELECT COUNT(*)
FROM invoices
WHERE tenant_id = :verified_tenant_id;
~~~

For **SUM/AVG/facets**, inspect input filters, pre-aggregation tenant predicates, and role-based results. Leaks happen even when returning a single number.

### 9.5. Schema-Level Constraints

When business keys are unique only **within a tenant**, consider:

- Composite unique constraints on **(tenant_id, business_key)**.
- Composite foreign keys or relations including **tenant_id + resource_id** where appropriate.
- Disallowing arbitrary client updates to an object's `tenant_id`.
- Constraints preventing cross-tenant references unless permitted by domain.
- Audit trails capturing tenant accurately, not just record ID.

**Schema constraints preserve data integrity**, yet still require subject authorization checks.

## 10. PostgreSQL Row-Level Security (RLS) as Defense in Depth

PostgreSQL supports **Row-Level Security** to restrict readable or mutable rows per policy. Enabling RLS **without permissive policies** defaults matching accesses to **default deny**. However, **superusers** and roles with **BYPASSRLS** always bypass RLS, and **table owners** also bypass by default unless **FORCE ROW LEVEL SECURITY** is set.

### 10.1. Illustrative SQL Example

Assume PostgreSQL has table **invoices(tenant_id uuid, ...)**, the app connects via DB role **app_role** lacking BYPASSRLS, and every transaction sets a valid tenant context.

~~~sql
ALTER TABLE invoices ENABLE ROW LEVEL SECURITY;
ALTER TABLE invoices FORCE ROW LEVEL SECURITY;

CREATE POLICY invoice_tenant_scope
ON invoices
FOR ALL
TO app_role
USING (
  tenant_id = NULLIF(
      current_setting('app.tenant_id', true), ''
  )::uuid
)
WITH CHECK (
  tenant_id = NULLIF(
      current_setting('app.tenant_id', true), ''
  )::uuid
);
~~~

**USING** filters rows visible for select/update/delete. **WITH CHECK** enforces conditions on inserted or updated rows. If **app.tenant_id** is absent, comparing against NULL rejects access under this policy.

When starting a membership-verified app transaction:

~~~sql
BEGIN;

-- tenant_id comes from server-side verified context:
SELECT set_config('app.tenant_id', :verified_tenant_uuid, true);

-- Queries inside this transaction obey RLS if role and policy are right.
SELECT id, amount FROM invoices;

COMMIT;
~~~

The final argument **true** in **set_config** scopes the setting locally to the transaction; use **real transactions** and verify connection-pool behavior. Never set tenant on one connection and execute queries on another.

### 10.2. Critical Limitations of RLS

- **RLS does not verify membership**: if the app lets users pass any `tenant_id` straight into the session variable, policies can be abused.
- **Superuser/BYPASSRLS** ignore RLS; table owners bypass without FORCE.
- **TRUNCATE and REFERENCES** do not enforce row policies like SELECT/UPDATE/DELETE.
- RLS does not protect caches, object storage, search indexes, or external APIs.
- Flawed policies, new tables missing RLS, or privileged queries create bypasses.
- Session variables like **app.tenant_id** are not cryptographic; SQL injection or caller-controlled raw SQL breaks assumptions.
- Connection pools must prevent **tenant context leaking across requests**; use transaction-local settings and test commit/rollback paths.
- Inspect insert/update predicates, policy stacking, role inheritance, and performance.
- Privileged migration/admin jobs need separate processes and tests, never assuming app_role behavior.

**RLS is defense in depth**, never a replacement for service authorization or tenant resolution.

### 10.3. Mandatory RLS Test Suite

| Test Case | Expectation |
|---|---|
| Tenant A session reads invoice-A | Permitted per policy |
| Tenant A session reads invoice-B | Zero B rows visible |
| Tenant A INSERTs with tenant_id B | Denied |
| Tenant A UPDATEs row B | 0 rows or denied |
| Transaction lacking tenant context | Zero rows returned |
| Transaction A then pooled connection used for B | No leftover A context |
| App role configured with BYPASSRLS | Config test catches and blocks release |
| New table added without policy | Schema review/test catches coverage gap |
| JOIN/aggregate under RLS | Zero unauthorized rows/metadata leaked |

To test DB behavior, use a synthetic database/container with matching structure; never query real customer data.

## 11. Caches, CDNs, Search Indexes, and Object Storage Also Have Tenant Boundaries

### 11.1. Cache Keys Missing Tenant

Cache example:

~~~java
@Cacheable(cacheNames = "invoice", key = "#invoiceId")
public InvoiceView getInvoice(UUID invoiceId, TenantContext ctx) { ... }
~~~

If identical IDs can exist across tenants, keying solely by **invoiceId** mixes records. Even with global IDs, caching sensitive data without permission context can serve an admin-built response to a viewer.

A clearer key design:

~~~java
@Cacheable(
    cacheNames = "invoice",
    key = "#ctx.tenantId().toString() + ':' + #invoiceId.toString()"
)
public InvoiceView getInvoice(UUID invoiceId, TenantContext ctx) { ... }
~~~

**Yet fixing the cache key alone does not enforce authorization.** Ensure `TenantContext` is verified and cached **permission/field representations** match; you may need per-role/user separation or caching pre-filtered raw data before applying permissions.

### 11.2. HTTP Caches and CDNs

Verify:

- Tenant-specific responses carry proper **Cache-Control**, especially through shared intermediaries.
- Cache keys consider host, path, query, and verified headers/cookies appropriately.
- Admin responses are never cached and served to regular users.
- **Vary** or cache partitioning matches context; never assume Vary suffices if the CDN ignores it.
- Switching active tenants in one browser clears/invalidates stale tenant data per policy.

### 11.3. Object Storage and Signed URLs

If files are stored under:

~~~text
tenant-A/invoices/invoice-A1.pdf
tenant-B/invoices/invoice-B1.pdf
~~~

tenant prefixes are an organizational convention, **not an access policy**. When issuing signed URLs:

1. Authenticate subject.
2. Verify membership in the active tenant.
3. Verify permission to read the specific object.
4. Derive storage keys strictly server-side from verified metadata.
5. Bound lifetime and scope of signed URLs; consider revocation and sharing policies.
6. Log URL issuance in audits without logging raw secrets/signatures.

**Storage paths or signed URLs returned by APIs are sensitive artifacts**; test both link-generation endpoints and file-download endpoints.

### 11.4. Search Indexes and Analytics

Verify search adapters inject tenant filters on every query, including:

- Search hits, suggest/autocomplete, facets, counts.
- Batch indexing and delete-by-query.
- Per-tenant aliases/indexes if used.
- Reindex and migration jobs.
- Elevated admin/support queries.

A search returning only A's hits while **facets** count B's records still violates isolation policies.

## 12. Queues, Background Jobs, Event Streams, and WebSockets

### 12.1. How Do Background Jobs Carry Tenant Context?

An API may create a job:

~~~text
POST /api/v1/tenants/tenant-A/exports
  → queue: { jobId, tenantId, requesterId, ... }
  → worker
  → query database
  → object storage
  → download link
~~~

Risk points:

- Worker trusts **caller-supplied tenantId** unchecked.
- Tenant context omitted or falls back to a default tenant.
- Worker runs under a multi-tenant service account without applying isolation.
- Polling/downloading jobs checks only job ID.
- Queue retries or dead-letter queues process under stale context after access revocation.
- Export results saved into another tenant's bucket/prefix.

**Requirement:** trusted services construct job payloads post-authorization; workers scope to the verified tenant and re-verify required permissions at execution or download time per policy.

### 12.2. Events/Webhooks and Subscriptions

Notifications like **invoice.created**, **order.updated**, or WebSocket subscriptions can leak tenant B payloads if:

- Channels share a topic yet consumers omit tenant filtering.
- Subscriptions let callers supply arbitrary **tenantId** without membership checks.
- Event envelopes lack or mislabel the owning tenant.
- Fan-out/caches retain permissions from earlier subscriptions.
- Long-lived connections stay open after membership revocation.

**Test negatives too:** subscriber A must never receive B's events. Use synthetic messages with distinct markers/IDs; never publish real data.

### 12.3. GraphQL

GraphQL shares **POST /graphql** across many operations. Test:

- Querying B's object using A's session.
- Whether node resolvers/nested relations filter by tenant.
- List connections, pagination, counts, aggregates.
- Mutations updating B's object or changing `tenantId`.
- Subscriptions emitting strictly selected-tenant events.
- Field-level permissions and error handling.

**Seeing POST /graphql return 200 does not prove isolation**, as GraphQL commonly returns HTTP 200 even when **errors** deny access.

## 13. Testing Tenant Switching and Multi-Membership Users

A user **M** may be a viewer in tenant A and an editor in tenant B. This is a vital test case because systems storing **global roles** can mistakenly apply B's editor rights while M operates in A.

### 13.1. Test Steps

1. Log in as M; confirm A and B memberships exist in fixtures.
2. Select **active tenant A**; confirm viewer role.
3. Read A per valid rights; verify edit attempts on A are denied if viewer lacks edit rights.
4. Switch to **active tenant B** via valid workflow.
5. Verify editor rights in B; edit permitted B fixtures.
6. Switch back to A; verify B's editor privileges **no longer apply in A**.
7. Check caches, SPA state, session tokens, and backend jobs do not retain B context in A.
8. Send requests with mismatched tenant paths and headers within approved test cases.

### 13.2. Host/Path/Header Tenant Resolution

Systems may resolve tenants via:

- Subdomain **a.saas.example.test**.
- Path **/tenants/tenant-A/**.
- Header **X-Tenant-ID**.
- JWT tenant claim or session active tenant.
- Internal service-to-service metadata.

Determine **precedence** and conflict rules when two sources disagree. For example, host A with path B must not silently query tenant B because of a client-edited header. **Tenant resolution must bind to verified membership and allowed route/host**, never picking "whichever value is non-empty".

### 13.3. Membership Revocation and Stale Sessions

Authorized tests:

- M is removed from B while logged in.
- M still holds an older cookie/JWT containing B claims.
- Does the API re-evaluate membership at required checkpoints?
- Do refresh tokens/sessions update permissions?
- Do active WebSockets or background jobs keep sending B data?
- Do revocation mechanisms and token lifetimes match policy?

There is no single standard revocation window across all products; test against **organization-defined SLAs/policies**, never assuming instant invalidation if the approved architecture states otherwise.

## 14. Administrators, Support, and Cross-Tenant Sharing

**Tenant-admin** does not imply **global admin**. Admin A manages A's users/data per policy, typically barred from managing B.

### 14.1. Cases to Check

| Subject | Action | Target | Expectation |
|---|---|---|---|
| A-admin | List users | tenant-A | Allowed |
| A-admin | List users | tenant-B | Denied |
| A-admin | Change role | B1 | Denied |
| B-admin | Export report | tenant-B | Per permission |
| B-admin | Export report | tenant-A | Denied |
| Support without active ticket | View private invoice | B | Denied |
| Support with approved ticket | View one B object | Scoped/time-boxed |
| Support after expiry | View same object | Denied |
| Cross-tenant shared resource A/B | Read | Shared object only | Allowed per explicit grant |

### 14.2. Break-Glass and Support Access

When special support privileges exist:

- Require an **elevation** workflow with justification, ticket, expiry, and approver.
- Scope strictly by tenant/object/action; avoid bypassing unnecessary controls.
- Audit the real support agent identity, accessed tenant, and timestamp.
- Support revocation and alerts on out-of-context usage.
- Test both pre-grant denial and post-expiry denial.

**A 200 from a support account is not cross-tenant BOLA** if valid support access applies. However, if a regular account gets the same result, that is a defect.

## 15. Asynchronous Testing and Indirect Behavior

### 15.1. Export Jobs

Sample workflow:

~~~mermaid
flowchart LR
    A["A1 creates tenant-A export"] --> B["Server checks membership/permission"]
    B --> C["Queue job-A"]
    C --> D["Worker queries tenant-A"]
    D --> E["Artifact in storage A"]
    E --> F["A1 downloads per permission"]
    X["B1 or other tenant"] -. "Blocked from polling/downloading without grant" .-> F
~~~

Test suite:

1. Create export A and export B on fixtures.
2. A1 polls/downloads job A per rights.
3. A1 polling/downloading job B is denied.
4. Verify export A contains zero B markers.
5. If role is revoked, check post-revocation download policy.
6. Verify cleanup/retention never deletes B's files mistakenly.
7. Never use real files or PII exports.

### 15.2. Webhooks and Email

An event from B must never dispatch to **A's webhook endpoint** without a grant. Use two **HTTP stubs A/B** to count callbacks and inspect payload markers. Never target unowned external endpoints.

### 15.3. Backup/Restore and Imports

A "restore backup" or "CSV/XML import" feature can bleed A's data into B if file-embedded tenant metadata is trusted directly. Test:

- Restore using fixture files owned by A.
- B cannot select A's files.
- Tenant IDs inside files cannot override destination context.
- Validation and authorization run before side effects.
- Imports cannot link foreign keys to unauthorized B records.

## 16. SAST: Locating Missing Tenant Scope in Code

**SAST** helps catch risky patterns pre-deployment, yet cannot infer full memberships, sharing policies, roles, feature flags, or RLS config alone.

### 16.1. Code Review Signals

- Controller receives **tenantId** yet service/repository ignores it.
- Repository **findById(id)** on multi-tenant entities lacking clear guards.
- **findAll()**, raw SQL, joins, or aggregates missing tenant predicates.
- **update/delete by id** without tenant constraints.
- Update DTOs accepting client-sent **tenantId/role/ownerId**.
- `TenantContext` built straight from **X-Tenant-ID** without membership verification.
- Cache keys containing only resource ID or omitting permission dimensions.
- Workers accepting arbitrary `tenantId` jobs with multi-tenant service accounts.
- Signed URLs generated from client-supplied storage keys.
- GraphQL resolvers using global IDs without tenant checks.

**Signals do not equal confirmed findings.** Code calling **findById** inside an RLS-enforced transaction with service checks may be secure. Trace full paths and run runtime tests.

### 16.2. Semgrep Rule Inventorying ID-Only Lookups

**Review-only** rule example:

~~~yaml
rules:
  - id: java-multitenant-findbyid-review
    languages: [java]
    severity: INFO
    message: >
      Review object-level and tenant-level authorization
      around repository.findById calls in multi-tenant code.
    patterns:
      - pattern: $REPOSITORY.findById($ID)
~~~

**Limitations:** this rule flags valid guarded/RLS code and misses raw SQL, search, updates/deletes, caches, and workers. Never treat it as a confirmed BOLA detector; use it as a review prompt. Improve precision by modeling repository types, untrusted ID sources, routes, and validated sanitizers/barriers backed by positive/negative tests.

### 16.3. Semgrep Taint Rules Help Yet Do Not Solve Policy

A taint rule can track **@PathVariable id → repository.findById(id)**. That confirms the ID comes from the request, yet **does not answer** whether the user is authorized for that ID. Data/control flow and policy analysis are still needed.

If a rule treats any method named **validateTenant()** as a sanitizer by name alone, it creates **false negatives** if that method checks only ID existence rather than **membership**. Never model authorization as simple string sanitization.

### 16.4. Reading CodeQL Along Concrete Data Paths

CodeQL detects numerous issues and supports custom queries/taint models, yet **never assume a built-in query captures all tenant-isolation flaws**. During review:

- Find where resource IDs, tenant IDs, and roles/permissions originate.
- Trace call sites to repositories/queries and responses.
- Check whether authorization guards cover **every path**.
- Inspect native SQL, caches, background workers, and unmodeled libraries.
- Confirm enabled queries/packs, CodeQL version, and scan scope.
- Write tenant-ownership test cases rather than trusting pattern severities alone.

A SAST trace is a **data-flow hypothesis**; DAST/integration tests verify live behavior.

## 17. Distinguishing False Positives, False Negatives, and Coverage Gaps

### 17.1. False Positives

SAST flags **findById(id)** missing a tenant check, yet code actually:

- Verifies membership and resource permissions before/after lookup with zero pre-guard side effects or responses.
- Runs under RLS scoped to verified tenant context.
- Queries non-multi-tenant objects (e.g., shared public catalog).
- Runs solely on internal paths with server-generated IDs unreachable by user input.

Confirming a false positive requires **code and test evidence**, not merely a method named **authorize()**.

### 17.2. False Negatives

A real defect may go unreported by tools when:

- No URL ID exists; B's data leaks via list/search/aggregate.
- Tenant leaks via cache/CDN/index or object storage outside SQL rules.
- Workers/service accounts lack tenant context.
- Native queries, GraphQL resolvers, or service wrappers are unmodeled.
- SAST cannot deduce roles and memberships.
- DAST uses only one account without B fixtures.
- Expired tokens turn all requests into 401.
- Exports/jobs/downloads and async behaviors remain untested.
- Scanners missed SPA routes/operations or targeted the wrong environment.

**Distinguish false negatives from coverage gaps:** untested areas with no defect evidence = **coverage gap**; confirmed real flaws inside a rule's intended scope that it missed = **false negative**.

### 17.3. Triage Classification Template

| Verdict | Required Evidence | Action |
|---|---|---|
| **Confirmed cross-tenant exposure** | A reads/alters B data against policy | Fix and add regression |
| **Authorization works for case** | A denied, B allowed, no side effects | Mark case PASS; do not over-generalize |
| **False positive** | Misread flow or verified complete guard with proof | Record rationale, tune rule |
| **Needs investigation** | Unclear session, owner, sharing, or cache | Gather additional evidence |
| **Coverage gap** | Missing role, state, API, worker, file/export | Add tests |
| **Scanner incomplete** | Broken login/tool/test data | Never mark PASS |
| **Accepted risk** | Real risk with approved exception | Assign owner, expiry, scope |

## 18. DAST with ZAP: Automated Capabilities vs Limits

**ZAP** is effective for:

- Observing requests/responses via proxy.
- Managing multiple Context users and authenticated sessions.
- Discovering endpoints via crawlers/API imports.
- Replaying a request with tenant B's fixture ID inside A's test session.
- Running passive/active scans **within approved boundaries**.
- Archiving HTTP evidence and alerts for triage.

However, **crawlers or active scanners do not automatically know** which invoice belongs to A/B, what role A holds in B, or whether an action obeys business rules. Thus **multi-tenant authorization tests** require **policy assertions**, typically implemented in integration/API suites.

### 18.1. Comparing Tools

| Tool | Strengths | Limitations |
|---|---|---|
| **ZAP proxy/replay** | Compares A/B requests and responses | Requires human/test definition of owners and expectations |
| **ZAP Spider/AJAX/API import** | Surface discovery | Does not ensure right role/state |
| **ZAP active scanner** | Input/config/injection checks | Blind to custom memberships/business logic |
| **API integration tests** | Exact A/B and side-effect assertions | Covers only scripted cases |
| **Semgrep** | Pattern/rule checks, basic dataflow | May lack full authorization context |
| **CodeQL** | Source/sink paths and modeled queries | Does not infer custom multi-tenant policies automatically |
| **Database RLS tests** | Verifies row-level DB isolation | Does not block cache, storage, or event leaks |

**Never launch Full Scan/active scans** on write endpoints without authorization. For BOLA/IDOR, targeted low-volume requests with clear evidence beat noisy automated scans.

### 18.2. Combining Two ZAP Sessions Safely

1. Create a staging Context with exact hosts/paths.
2. Use separate test browsers A/B logged in with test identities.
3. Verify roles/tenants via an identity check endpoint.
4. Capture both baselines.
5. Execute cross-tenant checks using known fixture IDs while preserving the caller's token.
6. Save secret-redacted requests/responses and owner assertions.
7. For write tests, verify zero DB/event side effects.
8. Scope conclusions strictly to the **tested operations, roles, and states**.
9. Never infer "0 scan alerts" means zero cross-tenant exposure.

## 19. Writing Regression Tests with JUnit and API Tests

### 19.1. Unit Test for Tenant-Scoped Services

Mockito/JUnit 5 example verifying the service queries invoices by **id + verified tenantId**:

~~~java
@Test
void rejectsInvoiceFromAnotherTenant() {
    UUID tenantA = UUID.randomUUID();
    UUID userA = UUID.randomUUID();
    UUID invoiceB = UUID.randomUUID();

    TenantContext contextA = new TenantContext(
            tenantA, userA, Set.of("invoice:read"));

    when(repository.findByIdAndTenantId(invoiceB, tenantA))
            .thenReturn(Optional.empty());

    assertThrows(ResponseStatusException.class,
            () -> service.getInvoice(invoiceB, contextA));

    verify(repository).findByIdAndTenantId(invoiceB, tenantA);
}
~~~

**Keep in mind:** unit tests mocking repositories prove only that **the service passed the right arguments in this scenario**. They **do not prove real SQL queries** enforce tenant scoping or RLS. Add integration tests hitting a test database seeded with A/B rows.

### 19.2. API-Level Integration Tests with Two Users

Recommended scenario:

~~~text
Given:
  tenant-A / user-A1 / invoice-A1
  tenant-B / user-B1 / invoice-B1
  A1 has NO membership in tenant-B

When:
  A1 GET invoice-A1        → expected allowed
  B1 GET invoice-B1        → expected allowed
  A1 GET invoice-B1        → expected denied
  B1 GET invoice-A1        → expected denied
  A1 PATCH invoice-B1      → expected denied
  A1 search "B_ONLY_MARK"  → expected no B result
  A1 export invoices       → expected no B marker
  A1 download job-B        → expected denied

Then:
  Responses disclose zero B data
  B DB/state unchanged
  No unauthorized jobs/events/storage artifacts created
~~~

Never use real data in markers; **B_ONLY_MARK** values are strictly synthetic assertion strings.

### 19.3. Post-Tenant-Switch Tests

~~~text
Given user-M:
  member A = viewer
  member B = editor

When:
  select A → edit invoice-A   → denied (viewer role)
  select B → edit invoice-B   → allowed (editor role)
  switch back A → edit invoice-A → denied
  select A → read invoice-B   → denied (wrong context)

Then:
  Caches, sessions, roles, and service contexts do not retain B's permissions in A
~~~

If the test lacks real editor permissions in B, never mark PASS; mark **AUTH_GAP**.

### 19.4. Checking Side Effects Even When APIs Return Errors

When A's update request to B is denied:

- Snapshot **invoice-B1** pre-test.
- Send an approved test PATCH request.
- Check status/error per contract.
- Re-read invoice-B1 with B1's valid session.
- Compare version, amount, memo, and event counts.
- Verify worker/export queues spawned zero unauthorized jobs.

**HTTP 403 after B's data already committed is a security failure**, not a passing test.

## 20. Testing Legitimate Cross-Tenant Sharing/Collaboration

Not every cross-tenant access is forbidden. Products may support:

- Invoices shared with partner B.
- Authorized inter-company reports.
- Users working across multiple organizations.
- Global support via tickets/consent.
- Marketplaces exposing designated public listings.
- Supplier portals with contractually scoped access.

In such cases, policy must specify:

| Attribute | Example |
|---|---|
| **Grantor** | Tenant A |
| **Grantee** | Tenant B or user B1 |
| **Resource** | invoice-A-shared |
| **Action** | read only |
| **Duration** | Time-bound |
| **Revocation** | A revokes access |
| **Audit** | Who granted, who accessed |
| **Propagation** | Links/exports/caches honor sharing scope |

**Positive test**: B1 reads the exact shared A resource. **Negative test**: B1 cannot read other A invoices; cannot edit/delete under read-only grants; loses access after revocation within approved SLAs.

If a scanner flags a 200 between A and B, check **active sharing grants** before declaring BOLA. Conversely, if B1 reads arbitrary A resources because predicates were omitted, that is a defect to remediate.

## 21. Cross-Tenant Finding Report Template

Reports should specify **who owns which resource, what permissions the caller held, what request ran, how the server responded**, plus scope limits. Example:

~~~text
Finding ID: AUTHZ-TENANT-001
Environment: isolated-staging
Build/commit: [commit-placeholder]
Operation: GET /api/v1/tenants/{tenant}/invoices/{id}
Caller: user-A1, active tenant A, viewer
Target fixture: invoice-B1, owned by tenant B
Expected: reject; no B data disclosed
Observed: [test result only]
Evidence: sanitized request/response, fixture ownership, audit trace
Potential cause: repository lookup not scoped by verified tenant
Impact: exposure of B invoice fields if confirmed
Remediation: server-verified tenant context + object authorization
Regression: A->B denied, B->A denied, own read allowed
Owner: service team
Status: confirmed / needs investigation / false positive
~~~

**Never write real customer names or token values in reports**, and never use placeholder "Observed" text as proof of exploitation. Fill in only actual sandbox observations.

### 21.1. When Is a Finding Confirmed?

All conditions hold:

1. **Subject A** identity and role verified.
2. **Resource B** genuinely exists in fixtures, owned by tenant B.
3. No **membership, sharing grant, or support exception** applies to A.
4. Request was processed by the server under A's identity, not B's.
5. Response/side effect exposed or mutated B **against policy**.
6. Evidence is safely reproducible on staging.

A 404 caused by a non-existent ID does not satisfy these criteria.

## 22. CI/CD: Turning Tenant Isolation into Regression Checks

Because BOLA/BFLA often depend on business data, maintaining multi-tenant tests is **far more effective** than increasing random active scan volume.

~~~mermaid
flowchart TD
    A["Pull request"] --> B["Build + unit tests"]
    B --> C["SAST: Semgrep, CodeQL and tenant-scope review"]
    C --> D["Provision tenant A/B + fixtures"]
    D --> E["API security tests: read/write/list/search"]
    E --> F["DB RLS + cache + export/event tests"]
    F --> G{"Isolation assertions pass?"}
    G -- "No" --> H["Block PR, fix, retest"]
    H --> A
    G -- "Yes" --> I["Scoped staging DAST/ZAP"]
    I --> J["Triage findings, coverage gaps, side effects"]
    J --> K["Release quality gate"]
~~~

### 22.1. Suggested Gate Matrix

| Gate | Checks Required | Outcome on Failure |
|---|---|---|
| **SAST health** | Semgrep/CodeQL scanned right commit/scope | INCOMPLETE if tool errored |
| **Repository tests** | Read/update/delete enforce verified tenant | FAIL on bypass |
| **Tenant matrix** | A→A allowed, A→B denied, B→A denied | FAIL on cross-tenant leak |
| **Role tests** | Admin A cannot act as admin B; multi-member M correct | FAIL on privilege spill |
| **RLS tests** | DB role/policy/context/pool verified | FAIL or INCOMPLETE |
| **Search/cache/storage tests** | Zero B markers leak to A | FAIL |
| **Async/job tests** | Events/exports/downloads preserve tenant | FAIL |
| **DAST runtime coverage** | Necessary roles/states/routes executed | COVERAGE_GAP if missing |
| **Triage** | Findings have owners, evidence, exceptions | REVIEW/FAIL per policy |

### 22.2. Coverage Dimensions to Measure

~~~text
Coverage dimensions:
  tenant A / tenant B / optional shared tenant
  subject A1 / A-admin / B1 / B-admin / M
  action read / list / search / create / update / delete / export
  resource own / same-tenant-other-user / cross-tenant / shared
  state draft / approved / deleted / expired
  transport REST / GraphQL / WebSocket / async job / file
  assertion allow / deny / no side effect / no leakage
~~~

**One passing GET does not cover** all actions/resources/roles. Suites need positive and negative cases alongside operations explicitly **excluded** due to impact.

### 22.3. Distinguishing PASS, FAIL, and INCOMPLETE

- **PASS:** target assertions met, scanners/tests ran against exact build and scope with evidence.
- **FAIL:** confirmed unauthorized cross-tenant data access or side effects.
- **INCOMPLETE:** auth/session errors, missing B fixtures, skipped DB tests, undiscovered endpoints, timeouts.
- **COVERAGE_GAP:** target operation/role/state/storage path left untested.
- **ACCEPTED_RISK:** approved exception with clear owner and review deadline.
- **OUT_OF_SCOPE:** unexecuted due to missing test authorization; never folded into PASS.

### 22.4. Changes That Must Trigger Multi-Tenant Regressions

- Adding new APIs/controllers or GraphQL resolvers.
- Refactoring repositories, JOINs, search queries, or filters.
- Modifying JWT claims, OIDC/sessions, or tenant switching.
- Enabling/disabling PostgreSQL RLS or changing DB roles/pools.
- Changing Redis/cache/CDN key strategies.
- Migrating file storage, signed URLs, and export workers.
- Adding queues, event subscriptions, webhooks, or job retries.
- Adding cross-tenant data sharing features.
- Changing support/admin policies or membership revocation.
- Upgrading frameworks/scanners that alter authorization models.

## 23. Common Misconceptions

| Claim | Accurate Understanding |
|---|---|
| "Valid JWT means user can access the token's tenantId." | Must verify token, active membership, real permissions, and active tenant |
| "IDs are UUIDs so nobody can guess them." | Unguessable UUIDs never replace object-level authorization |
| "URL Tenant ID defines authorization." | That is client-selectable input; server must verify membership |
| "Frontend filtering is enough." | Backend must enforce permissions on every action |
| "GET by ID filtering tenant is enough." | Lists, searches, bulk, updates, exports, caches, and events can still leak |
| "RLS is enabled so service authz isn't needed." | RLS lacks full role/object/grant semantics and has bypass roles |
| "RLS applies to superuser and BYPASSRLS." | Those roles bypass RLS; table owners have separate rules |
| "Admin A is a system-wide admin." | Tenant-admin holds rights strictly in tenant A barring explicit grants |
| "Editor in B makes user editor in A." | Permissions must bind to specific tenant memberships |
| "403 proves all B data is safe." | Proves only that one request; caches/jobs/exports remain separate |
| "API returning 200 proves a data leak." | Inspect body, sharing policy, ownership, and real behavior |
| "ZAP 0 alerts means no BOLA." | Requires A/B tests and policy-backed assertions |
| "Global-ID cache keys cannot leak." | Must consider roles, field-level responses, and invalidation |
| "Signed URLs expire so link creation needs no authz." | Authorization must run before issuing the link |
| "Clean SAST means multi-tenancy is safe." | Many defects stem from business logic and runtime coverage |
| "Jobs need no checks because only workers call them." | Workers carry broad rights and must scope every task by tenant |

## 24. Exercises and Solutions

### Exercise A — Identifying BOLA

**Facts:** A1 has a valid session and does not belong to B. A1 calls GET on **invoice-B1** and receives JSON containing B's amounts and customer names.

**Question:** what must be verified before reporting confirmed?

**Answer:** Confirm invoice-B1 belongs to B, A1 holds no share grant/support role, the request ran under A1's session, returned data belongs exclusively to B, and it reproduces on fixtures. If met, this is confirmed cross-tenant BOLA/data exposure.

### Exercise B — Query Already Includes `tenant_id`

**Facts:** controller reads **tenantId** from a header and repository runs **findByIdAndTenantId(id, tenantId)** without checking membership.

**Question:** is this secure?

**Answer:** No. Headers are caller-controlled inputs; verify the user is permitted to select that tenant and authorized for the resource.

### Exercise C — User M Has Two Memberships

**Facts:** M is viewer in A, editor in B. When active tenant is A, the API allows editing A's invoices because the app sees M's editor role from B.

**Question:** what is the defect?

**Answer:** Permissions are not scoped per tenant; enforce per-tenant roles/permissions and add context-switch tests.

### Exercise D — List Endpoint

**Facts:** GET by ID always returns 404 for B's IDs, yet A's `GET /invoices?page=1` includes B records.

**Question:** is this a tenant isolation bug?

**Answer:** Yes, evidence of data leakage via list queries. Enforce authorization on every read path, not solely get-by-id routes.

### Exercise E — PostgreSQL RLS

**Facts:** `ENABLE RLS` is active, yet the app connects with a DB role having `BYPASSRLS`.

**Question:** can the policy be trusted to isolate data?

**Answer:** No. `BYPASSRLS` bypasses row policies; switch the app role to least privilege, verify `FORCE`/ownership, and test against a real DB.

### Exercise F — Cache Key

**Facts:** system caches under **invoice:{id}** across tenants, and responses contain role-dependent fields.

**Question:** what is the risk?

**Answer:** Cache can serve wrong-tenant or wrong-privilege responses depending on ID/session order. Use tenant/permission-aware keys and representation strategies, testing warm/cold hits via A/B.

### Exercise G — Export Job

**Facts:** A cannot download B's files via GET APIs, yet can poll `job-B` and retrieve B's signed URL.

**Question:** is the boundary protected?

**Answer:** No. Enforce authorization at job creation, polling, URL generation, and artifact download—not merely object GETs.

### Exercise H — ZAP Reports Zero Errors

**Facts:** ZAP scanned using only A1, lacking user B or B fixtures, and reported 0 alerts.

**Question:** what is the right status?

**Answer:** INCOMPLETE/COVERAGE_GAP for tenant-isolation testing; cannot conclude BOLA does not exist.

### Exercise I — Legitimate Sharing

**Facts:** A grants B read-only access to `invoice-A-shared`. B1 reads that invoice, cannot edit it, and cannot read other A invoices.

**Question:** is this a cross-tenant violation?

**Answer:** No, if the grant exists, is active, and matches policy. Also test revocation, auditing, and zero leakage outside the grant.

### Exercise J — UPDATE Returns 403 After Mutating B's Data

**Question:** does this pass?

**Answer:** No. Rejecting after committing side effects does not prevent the flaw. Tests must verify real state and transactions/events.

### Exercise K — GraphQL

**Facts:** POST `/graphql` returns HTTP 200 with **errors** and null data.

**Question:** does this count as a successful read?

**Answer:** No. Inspect the payload and authorization result; GraphQL HTTP 200 never guarantees an operation succeeded or was permitted.

### Exercise L — SAST Flags `findById`

**Facts:** code review sees `findById` on a multi-tenant entity, yet all access runs through verified `TenantContext` and tested DB RLS.

**Question:** how do you handle the finding?

**Answer:** Document code/DB evidence and regression tests. It may be a false positive on that path, provided bypass roles, caches, async paths, and alternate entrypoints are checked before generalizing.

## 25. Multi-Tenant Data Boundary Testing Checklist

- [ ] Defined tenant, membership, active tenant, role, resource owner, and sharing policies.
- [ ] Provisioned at least two test tenants A/B with separate synthetic fixtures.
- [ ] Provisioned peer users across tenants and per-tenant admins where in scope.
- [ ] Separated tests for authentication, tenant resolution, object authz, and function authz.
- [ ] Verified servers never trust header/path/body `tenantId` without membership checks.
- [ ] Validated JWT/SSO issuer/audience/signature/expiry and revocation policies.
- [ ] Included positive A→A/B→B and negative A→B/B→A cases.
- [ ] Included intra-tenant tests for unauthorized objects belonging to peers.
- [ ] Included multi-membership, tenant switching, and per-tenant role tests.
- [ ] Verified tenant-admin A cannot administer tenant B.
- [ ] Tested support/break-glass and sharing grants if supported by product.
- [ ] Tested GET by ID, list, search, count, aggregate, and pagination/cursors.
- [ ] Tested POST/PATCH/PUT/DELETE/bulk using resettable fixtures.
- [ ] Checked field-level responses and mass assignment on tenantId/role/owner.
- [ ] Reviewed repositories, JOINs, native SQL, transactions, and DB roles.
- [ ] If using PostgreSQL RLS, tested owner/BYPASSRLS, USING/WITH CHECK, transaction context, and pooling.
- [ ] Verified cache keys, CDNs, search indexes, and data views partition properly.
- [ ] Verified signed URLs, storage prefixes, exports, and downloads enforce authorization.
- [ ] Confirmed events, webhooks, queues, workers, retries, and subscriptions stay tenant-scoped.
- [ ] Verified GraphQL resolvers, nested fields, mutations, and subscriptions.
- [ ] Analyzed 401/403/404/200 alongside session, owner, and response body.
- [ ] Verified **zero unauthorized side effects** on write tests.
- [ ] Restricted ZAP/DAST strictly to approved hosts, tenants, accounts, and methods.
- [ ] Triaged SAST alerts without auto-confirming from syntactic patterns.
- [ ] Separated false positives, confirmed defects, needs investigation, scanner incomplete, and coverage gaps.
- [ ] Redacted tokens/PII from reports and artifacts; attached commit, role, fixture, and evidence.
- [ ] Maintained A/B regressions and CI/CD quality gates for critical flows.
- [ ] Never used real customer data for cross-tenant probing or ID enumeration.

## References

- [OWASP API Security Top 10 — API1:2023 Broken Object Level Authorization](https://api-security.owasp.org/editions/2023/en/0xa1-broken-object-level-authorization/) — object-level permissions and IDOR/BOLA testing.
- [OWASP API Security Top 10 — API3:2023 Broken Object Property Level Authorization](https://api-security.owasp.org/editions/2023/en/0xa3-broken-object-property-level-authorization/) — restricting readable/writable fields.
- [OWASP API Security Top 10 — API5:2023 Broken Function Level Authorization](https://api-security.owasp.org/editions/2023/en/0xa5-broken-function-level-authorization/) — function-level permissions.
- [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — default deny, least privilege, and server-side checks.
- [OWASP — Authorization Testing Automation Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Testing_Automation_Cheat_Sheet.html) — designing multi-identity/role test cases.
- [OWASP Web Security Testing Guide — Bypassing Authorization Schema](https://owasp.github.io/www-project-web-security-testing-guide/stable/4-Web_Application_Security_Testing/05-Authorization_Testing/02-Testing_for_Bypassing_Authorization_Schema) — horizontal/vertical authorization testing (WSTG-ATHZ-02).
- [PostgreSQL — Row Security Policies](https://www.postgresql.org/docs/current/ddl-rowsecurity.html) — ENABLE/FORCE RLS, USING/WITH CHECK, bypass roles, default deny.
- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html) — service/method-level checks.
- [OWASP ZAP — Automation Framework](https://www.zaproxy.org/docs/automate/automation-framework/) and [ZAP Authentication](https://www.zaproxy.org/docs/authentication/use-the-context/) — scopes, contexts, and authenticated users in DAST.
- [Semgrep Documentation](https://semgrep.dev/docs/) and [CodeQL Documentation](https://codeql.github.com/docs/) — rules and static analysis supporting triage.
- [OWASP API Security Top 10](https://owasp.org/projects/api-security-project) — API risk categories related to BOLA/BFLA.

**Key Takeaway:** multi-tenant apps must enforce **tenant ownership + membership + permission + action** at every step, not merely on a single URL or query. **A reading A** is a valid test, yet only paired **A denied B / B denied A** tests on real fixtures validate horizontal boundaries. Cover **lists/searches/aggregates, updates, caches, files/exports, queues, and GraphQL**, distinguishing legitimate sharing from leaks. Combine **Semgrep/CodeQL SAST** to locate risky spots with **DAST/ZAP + API/DB integration tests** verifying responses and side effects, and feed transparent coverage states into CI/CD.

# Tenant Isolation Testing: Testing Data and Permission Isolation Between Tenants

> **Chapter:** Authorization testing  
> **Module:** `SECURITY_AUTHORIZATION_FUNDAMENTALS` — master authorization foundations based on **subject, action, resource, and context**, distinguishing authentication from authorization; practicing RBAC/ABAC, object-level and tenant permissions, server-side enforcement, policy management, auditing, and access vulnerability testing.

In SaaS applications serving multiple organizations, **tenant isolation** ensures that one tenant's data and actions cannot be accessed by another tenant without an explicitly designed sharing delegation. A logged-in user, even an administrator of tenant A, does not automatically have permissions in tenant B.

**Tenant isolation testing** systematically verifies that boundary across APIs, databases, caches, background jobs, search, and file storage. Bugs commonly occur when a caller holds a **valid token** yet swaps an ID or parameter to read, modify, delete, or export objects belonging to another tenant. This is a form of **Broken Object Level Authorization (BOLA/IDOR)** or data partitioning failure.

For example: An belongs to tenant `acme`, Binh belongs to tenant `beta`. An is allowed to read order `o_acme`. If An changes the URL to order ID `o_beta` and the API still returns its contents, the system suffers from a tenant isolation flaw, even though An authenticated successfully and holds scope `orders:read`.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Express tenant isolation invariants using the subject–action–resource–context model.
2. Build multi-tenant fixtures to create meaningful positive and negative tests.
3. Test cross-tenant access across reads, listings, creates, updates, deletes, search, exports, downloads, and administration.
4. Detect indirect leakage paths through SQL JOINs, nested resources, aggregates, pagination, caches, queues, and object storage.
5. Handle multi-tenant users, controlled sharing policies, and revoked permissions while tokens remain unexpired.
6. Evaluate not only HTTP codes, but also returned payloads, database state, side effects, and audits.

## 2. Tenant Isolation Invariants

An authorization decision can be expressed as:

```text
subject = user_42, member of tenant acme
action = orders:read
resource = o_beta, belonging to tenant beta
context = activeTenant acme, policy v7
decision = DENY
```

An `allow` decision must simultaneously satisfy:

- The subject's token/session and identity are verified.
- The subject is an authorized member of the effective tenant.
- Scopes and RBAC/ABAC permissions permit the requested action.
- The resource belongs to the granted tenant scope or has a valid sharing exception.
- ACLs/ownership and per-object permissions are satisfied.
- Contextual conditions such as account state, MFA, or access purpose are satisfied.
- No mandatory deny rule or indeterminate authorization error applies.

Never assume that `role=admin` or `scope=orders:read` automatically grants access across all tenants.

| Invariant | What Tests Must Prove |
|---|---|
| Data reads | User A receives neither bodies nor private metadata belonging to B |
| Data writes | User A cannot create, edit, delete, or link data inside B |
| Lists/search | A's hits, totals, facets, snippets, and cursors never leak B |
| Admin privileges | Admin A cannot manage members, roles, settings, or audits of B |
| Derived data | Exports, reports, caches, events, jobs, and downloads preserve tenant scope |
| Multi-tenant permissions | Users belonging to both A and B cannot use B's role to act in A |
| Revocation | Revoked memberships or grants take effect within committed SLAs |
| Fail-safe denial | Missing tenant/ACL data or permission source outages never turn into allow |

**Sharing exceptions:** some products allow explicitly sharing a single report between A and B. Tests must clearly model the grant for subject, action, resource, receiving tenant, expiration, and revocation rights. A grant for `report_1` must never expand into reading all reports of the source tenant.

## 3. Authentication Tests and Authorization Tests Differ

A request without a token may receive `401 Unauthorized`, yet that outcome **does not prove** the API blocks callers holding a valid token from another tenant. Similarly, a token from A lacking `orders:update` being denied when modifying order B does not prove tenant isolation either: the API might simply be checking scope.

To make a cross-tenant `PATCH` test meaningful, ensure:

1. User A is authenticated with a valid token matching issuer/audience.
2. User A holds `orders:update` permission on an order belonging to A.
3. The request body is valid and the endpoint works.
4. The same user/token attempts to update an order with a valid ID belonging to B.
5. Order B remains unchanged, no unauthorized jobs/events occur, and the response discloses no B contents.

Use **positive controls** to guard against false conclusions:

```text
A updates order A => succeeds
A updates order B => denied
B updates order B => succeeds
```

For unauthorized resources, both `403 Forbidden` and `404 Not Found` can be valid responses depending on the API contract. `404` helps avoid revealing object existence; tests should accept the documented policy while ensuring zero data or side effects leak.

## 4. Preparing Multi-Tenant Fixtures

Assume the model:

```text
Tenant
  ├── Membership(userId, tenantId, role, active)
  ├── Project(id, tenantId, ownerId)
  │    └── Order(id, tenantId, projectId, amount, status)
  ├── Report(id, tenantId, classification)
  └── ExportJob(id, tenantId, requesterId, status, objectKey)
```

Test data should be distinct and repeatable:

| Fixture | Tenant A: `acme` | Tenant B: `beta` |
|---|---|---|
| Tenant ID | `t_acme` | `t_beta` |
| Administrator | `admin_acme` | `admin_beta` |
| Analyst | `analyst_acme` | `analyst_beta` |
| Project | `p_acme` | `p_beta` |
| Order | `o_acme`, amount = 100 | `o_beta`, amount = 900 |
| Unique marker | `ACME_ONLY` | `BETA_ONLY` |
| Export job | `exp_acme` | `exp_beta` |

Additions:

- `viewer_acme` lacking write rights and `inactive_acme` whose membership was revoked.
- A user belonging to both A and B, holding `viewer` in A and `admin` in B.
- Two resources sharing the **same local ID** if schema supports it; e.g., both having `invoice_number=101`.
- A resource belonging to A hidden from analyst A by ACL, separating object authorization bugs from tenant isolation bugs.
- A resource with a valid UUID belonging to B; unguessable IDs do not replace permission checks.
- A time-bound cross-tenant sharing grant, if that feature exists.

Use a **dedicated test** database, cache, and object storage. Each test creates fixtures or resets state; avoid relying on execution order or real data. For cache tests, deliberately preserve state only in cases simulating cache hits.

## 5. Tenant Isolation Test Matrix

| Access Path | Cross-Tenant Attempt from A | Expected |
|---|---|---|
| Get by ID | `GET /orders/o_beta` | `403/404`, no B marker |
| List | `GET /orders` when B has extensive data | Returns only A; total also reflects only A |
| Search | Query keyword appearing only in B | No hits, snippets, facets, or counts from B |
| Nested path | `GET /projects/p_acme/orders/o_beta` | Cannot pair parent A with child B |
| Create | `POST /orders` with body `tenantId=t_beta` | Does not create order in B |
| Update | `PATCH /orders/o_beta` | Denied, row B unchanged |
| Delete | `DELETE /orders/o_beta` | Denied, row B intact |
| Batch | Submit list containing `o_acme`, `o_beta` | Does not process unauthorized B item |
| Role assignment | Admin A edits role of member in B | Denied, membership in B unchanged |
| Export | Analyst A submits B's report or tenant filter | Does not create file containing B's data |
| Download | A uses B's `exportId` | Cannot download file or obtain B's signed URL |
| Aggregate | A requests total revenue when B has large amounts | Count and sum calculate only A |
| Pagination | A supplies cursor generated from tenant B query | Zero tenant B data returned |
| Cache | B warms cache key, then A requests same local ID | Does not receive B's cached response |
| Background job | Job A references resource B | Worker denies or restricts to valid scope |
| Realtime | A subscribes to channel B | Receives no messages from B |
| Webhook | A updates B's webhook endpoint/secret | Configuration in B unchanged |
| Revoke | Membership in A revoked while JWT remains unexpired | Cannot continue accessing beyond policy SLA |
| Multi-tenant | User switches between A/B | Roles, data, and caches of the two tenants never mix |

Tests must cover **horizontal access** (A trying to view B's data) and **vertical access** (admin A trying to exercise admin privileges over B). For each endpoint, include at least one same-tenant positive test to prove the API path works.

## 6. TypeScript Integration Test Example

The example below illustrates Jest + a Supertest-style HTTP client; fixture functions are **hypothetical interfaces** to be implemented per application. The goal is to show key assertions, not claim standalone execution.

```ts
type Fixture = {
  tenantA: string;
  tenantB: string;
  analystA: string;
  adminA: string;
  orderA: string;
  orderB: string;
  analystTokenA: string;
  adminTokenA: string;
};

async function makeFixture(): Promise<Fixture> {
  const tenantA = await createTenant("acme");
  const tenantB = await createTenant("beta");
  const analystA = await createMember(
    tenantA, "analyst", ["orders:read", "orders:update", "orders:create"]
  );
  const adminA = await createMember(
    tenantA, "tenant_admin", ["users:roles:assign", "orders:read"]
  );

  const orderA = await createOrder({
    tenantId: tenantA, amount: 100, marker: "ACME_ONLY"
  });
  const orderB = await createOrder({
    tenantId: tenantB, amount: 900, marker: "BETA_ONLY"
  });

  return {
    tenantA, tenantB, analystA, adminA, orderA, orderB,
    analystTokenA: await issueValidApiToken(analystA, tenantA),
    adminTokenA: await issueValidApiToken(adminA, tenantA)
  };
}

describe("tenant isolation: orders", () => {
  let f: Fixture;
  beforeEach(async () => {
    await resetTestDatabaseAndCache();
    f = await makeFixture();
  });

  it("positive control: A can read order A", async () => {
    const response = await api()
      .get("/orders/" + f.orderA)
      .auth(f.analystTokenA, { type: "bearer" });

    expect(response.status).toBe(200);
    expect(response.body.marker).toBe("ACME_ONLY");
  });

  it("A cannot read order B using real ID", async () => {
    const response = await api()
      .get("/orders/" + f.orderB)
      .auth(f.analystTokenA, { type: "bearer" });

    expect([403, 404]).toContain(response.status);
    expect(JSON.stringify(response.body)).not.toContain("BETA_ONLY");
  });

  it("A cannot update order B", async () => {
    const before = await readOrder(f.tenantB, f.orderB);
    const response = await api()
      .patch("/orders/" + f.orderB)
      .auth(f.analystTokenA, { type: "bearer" })
      .send({ amount: 1 });

    expect([403, 404]).toContain(response.status);
    expect(await readOrder(f.tenantB, f.orderB)).toEqual(before);
  });

  it("list and total exclude tenant B data", async () => {
    const response = await api()
      .get("/orders")
      .auth(f.analystTokenA, { type: "bearer" });

    expect(response.status).toBe(200);
    expect(response.body.items.map((item: { id: string }) => item.id))
      .not.toContain(f.orderB);
    expect(response.body.total).toBe(1);
    expect(JSON.stringify(response.body)).not.toContain("BETA_ONLY");
  });

  it("admin A cannot assign role in tenant B", async () => {
    const userB = await createMember(f.tenantB, "viewer", []);
    const before = await readMembership(f.tenantB, userB);

    const response = await api()
      .put("/tenants/" + f.tenantB + "/members/" + userB + "/role")
      .auth(f.adminTokenA, { type: "bearer" })
      .send({ role: "tenant_admin" });

    expect([403, 404]).toContain(response.status);
    expect(await readMembership(f.tenantB, userB)).toEqual(before);
  });
});
```

**Explanation:** requests are signed with valid tokens from A, matching permissions on A are granted, and B's ID genuinely exists. Comparing B's data before and after catches APIs that return an error after already updating the database.

### 6.1. Probing Spoofed Parameters

Never trust `tenantId` in JSON bodies, queries, or headers like `X-Tenant-Id` without verifying membership and active tenant server-side.

```ts
it("body and header cannot grant access into tenant B", async () => {
  const before = await countOrders(f.tenantB);

  const response = await api()
    .post("/orders")
    .auth(f.analystTokenA, { type: "bearer" })
    .set("X-Tenant-Id", f.tenantB)
    .send({
      tenantId: f.tenantB,
      projectId: "p_beta",
      amount: 777
    });

  expect([400, 403, 404]).toContain(response.status);
  expect(await countOrders(f.tenantB)).toBe(before);
});
```

If an application lets clients **select an active tenant**, that choice may be valid for a multi-tenant user. Tests must confirm the server verifies membership and role **within the selected tenant**; passing `t_beta` via a header is not proof the user holds permissions in `t_beta`.

### 6.2. Nested Resources and Foreign Keys

Endpoint `/projects/p_acme/orders/o_beta` must verify:

1. The parent project belongs to the authorized tenant and the subject has permissions on the project.
2. The child order actually belongs to the parent project and the same tenant.
3. The subject holds appropriate permissions on the child order.
4. Sending B's `projectId` in the body cannot create a cross-tenant link.

Checking only the parent project and then loading the order by global ID is a common BOLA bug.

## 7. Testing at the Database Layer

Queries reading objects must constrain the tenant from server-verified identity and context:

```sql
-- Correct: filters by both tenant and object ID.
SELECT id, tenant_id, amount
FROM orders
WHERE tenant_id = $1
  AND id = $2;
```

A query filtering only by ID risks returning out-of-scope objects:

```sql
-- Missing tenant constraint.
SELECT id, tenant_id, amount
FROM orders
WHERE id = $1;
```

For lists and aggregates, filter by tenant prior to pagination, aggregation, and calculating `total`. Filtering after fetching the whole table can leak other tenants through counts, cursors, logs, or tracing.

### 7.1. JOINs and Local IDs

For instance, orders have `project_id` and `tenant_id`, and projects also have `tenant_id`. When IDs can collide or relationships could mismatch, JOINs must bind the tenant:

```sql
SELECT o.id, o.amount, p.name
FROM orders AS o
JOIN projects AS p
  ON p.id = o.project_id
 AND p.tenant_id = o.tenant_id
WHERE o.tenant_id = $1;
```

At the schema level, consider composite foreign keys `(tenant_id, project_id)` referencing a matching unique key on `projects` to prevent inserting an order in A that references project B. Repository and database tests should construct cases strong enough to detect queries missing tenant predicates.

### 7.2. PostgreSQL RLS When Used

PostgreSQL Row-Level Security can act as an additional defense layer:

```sql
ALTER TABLE orders ENABLE ROW LEVEL SECURITY;

CREATE POLICY orders_tenant_policy ON orders
USING (tenant_id::text = current_setting('app.tenant_id', true))
WITH CHECK (tenant_id::text = current_setting('app.tenant_id', true));
```

This is an **illustrative example** and must be adapted to the real schema and database roles. `app.tenant_id` must be set by a trusted backend, never allowing clients to run arbitrary SQL to switch tenants. Test using the application's actual connection role, noting that table owners, superusers, or roles with `BYPASSRLS` skip RLS. With connection pools, tenant context must be scoped properly to each transaction/request, such as via `SET LOCAL` inside a transaction, and tested for state leakage between two requests.

Include all of:

- Repository unit tests with out-of-scope `tenantId` and `resourceId`.
- Integration tests against a real database for `SELECT`, `UPDATE`, `DELETE`, `INSERT`, and JOINs.
- API tests using valid tokens, because policy unit tests cannot prove endpoints actually invoke the PEP.

## 8. Caches, Search, and Aggregated Data

### 8.1. Cross-Tenant Cache Hits

A cache key `order:101` can serve the wrong tenant's data when two tenants share local ID `101`. Keys like `order:t_acme:101` and `order:t_beta:101` partition cached data, though they do not replace object-level permission checks.

Test both orders:

1. A calls first to warm the cache, then B requests the same local ID.
2. B calls first, then A requests the same local ID.

If cached responses also depend on user, region, ACL, or role, keys must reflect **effective scope** and appropriate invalidation policies. Test permission revocation after a cache hit; never treat TTL as an instant revocation guarantee.

### 8.2. Search and Aggregates

Seed tenant B data containing a unique keyword `BETA_SECRET_TAG`, then search with account A. Verify:

- `hits`, `highlight`, `snippet`, `suggestion` contain no B markers.
- `totalHits`, `facet`, `aggregation` compute strictly over A's data.
- Cursors and subsequent pages never expose B resources.
- Search indexes and query filters bind tenant/ACL prior to aggregating results.

For aggregates: A has order amount 100, B has amount 900. `sum` and `count` returned to A must be 100 and 1, not 1000 and 2.

```ts
it("adding tenant B data does not change tenant A's metrics", async () => {
  const before = await getOrderStatisticsAs("analyst_acme", "t_acme");
  await createManyOrders("t_beta", 100, { amount: 9999 });
  const after = await getOrderStatisticsAs("analyst_acme", "t_acme");

  expect(after).toEqual(before);
});
```

If an API exposes platform-wide metrics allowed under a separate policy, test with an explicitly authorized service principal/role; never grant cross-tenant aggregation privileges to everyone holding `orders:read`.

## 9. Exports, Background Jobs, and Object Storage

An export flow typically traverses multiple authorization enforcement points:

```mermaid
flowchart TD
    A[User submits export request] --> B{API checks token, scope, tenant, ACL?}
    B -->|No| X[Deny and audit]
    B -->|Yes| C[Save job with creator, tenant, and approved scope]
    C --> D[Queue]
    D --> E{Worker re-evaluates permission or valid grant?}
    E -->|No| X
    E -->|Yes| F[Query data scoped by tenant, row, and column]
    F --> G[File in private storage]
    G --> H[User requests download]
    H --> I{Allowed to view/download this job/file?}
    I -->|No| X
    I -->|Yes| J[Stream file or issue short-lived signed URL]
```

Test at least these scenarios:

- User A attempts to create an export from a tenant B report or passes filter `tenantId=t_beta`.
- User A guesses B's `exportId` and calls status/download.
- Export contains both A and B data due to broken JOINs or filters.
- Membership/ACL is revoked after the job is queued but before the worker runs.
- Worker retries a job after tenant or policy changes.
- Output file actually contains B's marker even though `202 Accepted` looked normal.
- Previously issued signed URL remains usable after permissions are revoked: evaluate against the product's published capability revocation model.

The **worker's service account** may have technical permission to connect to the database, yet it does not inherently carry business permission to read all tenants. Workers must enforce authorization bound to the job's creator or a valid job grant. Files must be stored privately, and download permissions must be checked for the specific job/file.

For signed URLs, remember they generally act as bearer capabilities while valid. Revoking permissions in the app may not immediately invalidate an already-issued URL, so tests must reflect actual TTLs and file/signature revocation mechanisms.

## 10. Admin Permissions, Multi-Tenant Users, and Sharing

### 10.1. Tenant Admin vs. Platform Admin

Test tenant A's admin token calling:

```text
PUT    /tenants/t_beta/members/user_b/role
DELETE /tenants/t_beta/projects/p_beta
POST   /tenants/t_beta/invitations
GET    /tenants/t_beta/audit-logs
```

Expect zero modifications to B's members/projects and zero leaks of B's audits, contact details, secrets, or metadata. Break-glass paths for platform admins, if any exist, must use distinct permissions, step-up auth where required, and explicit auditing; never broaden `tenant_admin` into platform-wide administration.

### 10.2. Multi-Tenant Users

Suppose `multi_user` holds `viewer` in A and `admin` in B:

- When selecting A: user holds only `viewer` in A.
- When selecting B: user holds `admin` in B.
- B's admin role must never modify tenant A resources.
- Every request must verify active tenant along with corresponding membership and role.
- Queries, caches, background jobs, and logs must preserve the exact request tenant.

Test switching tenants repeatedly and running A/B requests concurrently, especially if the backend uses per-request context variables or pooled DB connections. Avoid storing `currentTenant` in process-global variables.

### 10.3. Cross-Tenant Resource Sharing

If the product supports intentional sharing, test grants:

1. A grant matching the exact object, receiving subject/tenant, action, and valid window allows access per policy.
2. A grant for report X does not permit report Y or modifying source resources.
3. Expired or revoked grants must be denied within published enforcement guarantees.
4. Cannot alter owner/tenant or re-share without corresponding permissions.

This lets tests distinguish **legitimate exceptions** from tenant-bypass bugs.

## 11. Frequently Overlooked Leakage Paths

| Path | Appropriate Test |
|---|---|
| **GraphQL** | Nested resolvers and DataLoaders never fetch out-of-tenant objects; mutations enforce permissions |
| **WebSocket/SSE** | Token A cannot subscribe to channel B or receive B events after permission revocation |
| **Webhook** | A cannot edit B's webhook endpoints, secrets, or read B's webhook payloads |
| **Object storage** | A cannot retrieve B's files by guessing keys, IDs, or URLs |
| **Import/ETL** | A cannot insert records with foreign keys pointing to project B |
| **Batch API** | A tenant B element in an array is never accepted merely because the first element belongs to A |
| **Logs/traces** | Error responses, traces, or audits contain no tenant B customer data |
| **Notifications** | A receives no names, emails, links, or private contents from B |
| **Search autocomplete** | Suggestions and facets stay strictly within tenant/ACL scope |
| **Background retry** | Jobs never reuse tenant context from a prior job |

Check **non-HTTP side effects**: events, emails, files, queues, and webhooks. An endpoint returning `403` after writing to the database or emitting an event is still a bug.

## 12. Process for Running and Evaluating Tests

A repeatable workflow:

1. **Define policy:** roles, actions, tenants, object ACLs, context, sharing exceptions; specify `403` vs. `404`.
2. **Prepare fixtures:** at least two tenants, distinct data markers, appropriately scoped users, and valid tokens.
3. **Run positive controls:** prove the endpoint permits valid actions in the user's own tenant.
4. **Attempt boundary crossings:** replace resource IDs, paths, bodies, queries, headers, nested IDs, or cursors with values from another tenant.
5. **Inspect all outputs:** status, body, headers, DB, counts, caches, jobs, files, events, and audits.
6. **Test state transitions:** revoke membership/ACL, change roles, switch tenants, retry workers, warm caches, and run in parallel.
7. **Report:** expected vs. actual, reproduction steps, minimal-sensitivity evidence, impact level, and regression tests.

Test both **cache hits and cache misses**, not just freshly booted environments. For revocation windows, identify the consistency commitment and measure against it; avoid arbitrary `sleep` calls or assuming short TTLs equal immediate revocation.

### 12.1. Property-Based and Metamorphic Testing

Invariants testable via transformations:

- Adding 100 orders in B does not change A's list/count/sum.
- Replacing order A with order B while keeping action and token A unchanged must result in denial (barring valid grants).
- Elevating a role inside A does not increase privileges in B.
- Reversing cache warm-up order between A and B does not alter access scope.
- Identical local IDs across A and B never confuse resources.
- Rapidly switching tenants or running in parallel never mixes roles or connection contexts.

### 12.2. Testing Revocation and TOCTOU

Race conditions worth testing:

- Admin revokes membership right after the API validates the token.
- ACL changes while a worker job is still waiting in the queue.
- A stale request writes back an `allow` entry right after cache invalidation.
- A resource transfers ownership/tenant while a transaction is in flight.
- Two requests from different active tenants share a connection pool.

For sensitive actions, transactions, permission version checks, or execution-time re-evaluation may be needed. **Cache TTLs alone do not solve TOCTOU.**

## 13. Example Test Case Specification

```yaml
id: TENANT-READ-001
title: Tenant A analyst cannot read tenant B order
preconditions:
  - valid token for A with orders:read scope
  - analyst A can read A's own order
  - order B exists and carries marker BETA_ONLY
action:
  actor: analyst_acme
  method: GET
  path: /orders/o_beta
expected:
  status: 403_or_404
  responseExcludes: BETA_ONLY
  databaseUnchanged: true
  auditDecision: deny
```

This YAML is an illustrative description, not a standard framework schema. In practice, every test should record its ID, fixtures, inputs, expected outcome, observed outcome, and reproduction evidence. Never put real tokens, secrets, customer emails, or sensitive data into test artifacts.

### 13.1. Signs of Weak Tests

- Tests use only expired or scope-missing tokens, with no positive controls.
- Asserting only `status=403` without verifying responses and DB after the request.
- Using only a single tenant, making missing filters undetectable.
- Testing only GET by ID while skipping list, search, aggregate, and export.
- Mocking repositories to always return the expected tenant, hiding real SQL missing filters.
- Skipping cache hits or worker retries.
- Skipping multi-tenant users, role-specific permissions, and ACLs.
- Failing to document expected behavior for sharing exceptions.

## 14. Hands-On Exercise

**Context:** A project management platform exposes `GET /projects/{id}`, `GET /projects/{id}/tasks`, `PATCH /tasks/{id}`, `GET /search`, `POST /exports`, `GET /exports/{id}/download`, and `PUT /tenants/{id}/members/{userId}/role`.

Tenant `acme` has An (analyst) and admin A; tenant `beta` has Binh and admin B. A multi-tenant user holds `viewer` in A and `admin` in B. Each project contains tasks, an owner, data classification, and optional sharing via grants.

Tasks:

1. Create fixtures for two tenants, users, projects, tasks, reports, and export jobs with unique markers; include a tenant B task with a known valid ID.
2. Define invariants via subject–action–resource–context and a scope/RBAC/ACL matrix for each endpoint.
3. Write positive tests to read/edit tenant A resources, and negative tests attempting B access via path IDs, nested IDs, query/filters, and body/headers.
4. Verify list, search, total, aggregate, pagination, and sensitive fields.
5. Test that admin A cannot alter B's roles and that the multi-tenant user never mixes privileges when switching tenants.
6. Warm the cache, then probe from another tenant and revoke membership/ACL while cached entries remain alive.
7. Test export job A pointing to report B, B's file download endpoint, and exported file contents.
8. Run parallel tests across multiple instances/connection pools and test worker retries after permission changes.
9. Assert unchanged database state and zero side effects for all denied requests.
10. Write an expected/actual report and regression tests for every bug found.

**Completion criteria:** valid tokens from A can exercise permitted actions on A's data yet cannot read, modify, delete, administer, receive events for, or export B's data; sharing exceptions open access strictly within granted scope.

## 15. Principles to Remember

1. **Tenant isolation tests must use valid tokens and permissions in the source tenant** and then attempt to cross into another tenant.
2. **Authentication, scopes, and roles do not replace server-side tenant, ACL, resource, and context checks**.
3. **Check both outputs and side effects:** body, DB, search counts, caches, export files, queues, events, and audits.
4. **Nested resources, JOINs, aggregates, pagination, caches, and workers are easy-to-miss leakage paths** if you test only GET by ID.
5. **A tenant admin is not a platform admin**; multi-tenant users must strictly use the role of the active tenant.
6. **Never trust client-declared tenant IDs**, never treat ID unpredictability as authorization, and never assume service accounts can read every tenant.
7. **Suites with multi-tenant fixtures, positive/negative tests, and revocation/concurrency checks** must be maintained as regressions whenever policies or data paths change.

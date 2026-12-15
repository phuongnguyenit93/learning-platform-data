# BOLA — Broken Object Level Authorization and Improper Object Access Flaws

> **Chapter:** Common flaws  
> **Module:** `SECURITY_AUTHORIZATION_FUNDAMENTALS` — master authorization foundations across **subject, action, resource, and context**, distinguishing authentication from authorization decisions; practice RBAC, ABAC, object-level and tenant-level permissions, server-side enforcement, policy management, auditing, and testing access control vulnerabilities.

An API can validate access tokens properly, verify a valid role, and still leak data. The flaw arises when an API accepts an object ID from a request, loads that object, yet **fails to verify that the caller has permission on that specific object**. This is **Broken Object Level Authorization (BOLA)**, commonly manifested as **Insecure Direct Object Reference (IDOR)**.

For example, An and Binh are both employees in tenant A with permission to view their own orders. An calls `GET /api/orders/o_an` and receives valid data. If An changes the URL ID to `o_binh` and still receives Binh's order, the system has a BOLA flaw. This is not necessarily an authentication failure or an incorrect role: An is logged in and holds `orders:read`, yet **has not been granted permission on Binh's order**.

In multi-tenant platforms, BOLA can also occur when An reads an object from tenant B. However, even when the backend filters tenants correctly, **BOLA still exists within a tenant** whenever ownership, ACLs, project memberships, or parent–child relationships go unchecked.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish BOLA/IDOR from authentication flaws, Broken Function Level Authorization (BFLA), field-level authorization, and cross-tenant access.
2. Analyze authorization decisions across **subject–action–resource–context**, rather than checking only tokens and roles.
3. Identify every client-controlled object ID/locator across path, query, body, headers, batch, GraphQL, files, jobs, and events.
4. Place **per-object** permission checks on the server across read, update, delete, share, export, download, and background processing operations.
5. Design queries constrained by tenant/owner/ACL, avoiding TOCTOU, avoiding UI trust, and avoiding treating UUIDs as security controls.
6. Write negative tests using valid tokens, same-tier peer users, out-of-scope objects, and side-effect assertions.

## 2. What is BOLA?

BOLA is a flaw allowing a subject to perform an action on an object that policy **does not permit that subject to access**. Objects can be orders, invoices, profiles, files, reports, projects, memberships, export jobs, or relationship records between objects.

Consider this request:

```http
GET /api/v1/invoices/inv_8421 HTTP/1.1
Authorization: Bearer <an-access-token>
```

A valid token only answers **who An is, which API the token was issued for, and whether it is unexpired**. Scope `invoices:read` only gates the category of action. The API must still verify whether `inv_8421` falls within the scope An is permitted to view.

A decision model:

```text
authorize(
  subject = An,
  action = "invoice:read",
  resource = invoice inv_8421,
  context = { activeTenant, purpose, MFA, policyVersion }
) -> allow | deny
```

Policy may require matching tenant **and** one of: An is the owner, An has a `viewer` ACL, An belongs to the responsible invoice group, or An holds an active explicit grant.

### 2.1. BOLA, IDOR, BFLA, and field-level permissions

| Flaw Type | Bypassed Boundary | Example |
|---|---|---|
| **BOLA** | Rights on a **specific object** | Reading `invoice_B` with A's token |
| **IDOR** | Object is referenced directly without proper access checks | Changing `fileId` to download someone else's file |
| **BFLA** | Rights to invoke a **function/action** | `viewer` calling an admin-only API to assign roles |
| **Broken Object Property Level Authorization** | Rights on **fields/properties** of an object | Allowed to view order yet also sees forbidden `bankAccount` |
| **Cross-tenant authorization flaw** | Tenant boundary | Tenant A admin viewing tenant B records |
| **Authentication flaw** | Identity/credential verification | API accepting forged or expired tokens |

A single request can exhibit **multiple flaws at once**. For example, a tenant A user leveraging `orders:read` to view and download a sensitive tenant B file lacks both object/tenant checks and potentially separate download rights.

**Key distinction:** Being authorized to call `GET /orders/{id}` does not mean a user is authorized to read *every* order stored by the API.

## 3. False assumptions that cause BOLA

| False Assumption | Why It Is Unsafe | Correct Measure |
|---|---|---|
| "Logged in means allowed to fetch by ID" | Authentication does not check objects | Authorize per resource |
| "Having scope `orders:read` is enough" | Scopes do not specify owner/ACL | Check both action **and** object |
| "IDs are unguessable UUIDs" | IDs can still leak in logs, URLs, exports, references | Never treat ID secrecy as authorization |
| "The UI hides the button so it can't be called" | Clients can send direct HTTP requests | Enforce PEP on the server |
| "Tenant filtering already makes it safe" | Two users in the same tenant can have different ACLs | Check ownership, groups, relationships, or grants |
| "Role middleware already checked" | Roles cannot decide every individual object | Check resources in business services |
| "Checked once when creating the job" | Permissions can change before worker runs / file downloads | Re-authorize or use time-bounded job grants |
| "Cache hits don't need checks" | Cache entries may belong to another user/tenant or stale permissions | Partition cache and enforce permissions on serving |
| "Returning 404 is enough" | DB updates/events may have fired or headers may leak data | Assert both output and side effects |

Knowing the ID of an unowned object **does not create authority to use that object**. Conversely, an API may support sharing via URLs or capability tokens, but such shared rights must be explicitly designed with bounded scope and lifetime—never assuming every ID is a capability.

## 4. Finding client-controlled object reference points

BOLA does not appear only in URLs ending with an ID. During threat modeling, enumerate every way a client can select or influence the target object:

| Location | Example | Risk |
|---|---|---|
| **Path parameter** | `GET /orders/{orderId}` | Switching to another user's order |
| **Query parameter** | `GET /documents?ownerId=user_B` | Filter bypassing owner/scope |
| **JSON body** | `PATCH /orders` with `{"id":"o_binh"}` | Writing to a different resource |
| **Nested path** | `/projects/p_an/tasks/t_binh` | Checking parent project only, skipping child task |
| **Batch list** | `{"ids":["o_an","o_binh"]}` | Checking one item then processing entire batch |
| **GraphQL variable** | `node(id: "invoice_B")` | Resolver/loader skipping per-node check |
| **Export job ID** | `GET /exports/exp_binh/download` | Viewing status or downloading someone else's result |
| **Object storage key** | `files/user_B/report.csv` | Downloading files via guessed/harvested keys |
| **Share/link ID** | `/shares/share_123` | Accessing expired grants or beyond permitted actions |
| **Webhook/job/message** | Payload specifies `resourceId` | Worker processing object beyond actor's authority |
| **WebSocket subscription** | `subscribe("project_B")` | Receiving private events of another object |

For every locator, ask: *Who chooses this value? Under what conditions does the API load the object? Are the caller's permissions checked before returning data or writing changes?*

### 4.1. Example insecure path

```mermaid
flowchart TD
    A[Client with valid token] --> B[GET /orders/:orderId]
    B --> C[Middleware only checks orders:read]
    C --> D[Repository findById orderId]
    D --> E[Returns entire order]
    F[User swaps orderId to another object] --> B
```

The vulnerability sits between `findById` and the response: there is no decision step checking permissions on the **actual retrieved order**.

## 5. Building a proper object authorization model

Systems may combine RBAC/ABAC, ACLs, ownership, or parent–child relationships. There is no universal "owner can always read" rule across every domain.

Suppose:

- Tenant A has users An, Binh, and group `sales_south`.
- `order_101` is in tenant A, owned by An.
- `order_202` is in tenant A, owned by Binh, not shared with An.
- `order_303` is in tenant B.
- Analysts hold `orders:read` only for their assigned groups/regions.
- Export is a distinct action from read.

Expected decision matrix:

| Subject | Action | Resource | Context | Expectation |
|---|---|---|---|---|
| An | `orders:read` | An's order in A | Active account | Allow |
| An | `orders:read` | Binh's order in A, no ACL | Same role/tenant | Deny |
| An | `orders:read` | Order in B | Valid token for A | Deny |
| An | `orders:export` | An's order | Only holds `orders:read` scope | Deny |
| Binh | `orders:update` | Order readable but not editable | No update grant | Deny |
| Analyst A | `orders:read` | Order in assigned group | Active group membership | Conditional Allow |
| Analyst A | `orders:read` | Order outside region | Same tenant | Deny |
| Admin tenant A | `orders:delete` | Tenant B order | Holds admin A role | Deny |

**Security rule:** permission to view an object does not imply permission to edit, delete, transfer ownership, share, or export that object.

### 5.1. "Unknown permission" state

When the ACL/membership source is unavailable or resource metadata cannot be resolved, the application must define explicit behavior. For mandatory permission checks, default to **fail-safe denial**; never treat "no information" as allow.

When a resource does not exist or the caller may not learn of its existence, `404 Not Found` may be used instead of `403 Forbidden` per API contract. Yet **response codes never substitute for guaranteeing zero unauthorized data and side effects**.

## 6. Flawed code patterns vs. safer patterns

### 6.1. Flawed: load by ID and return

```ts
// FLAWED EXAMPLE — verifies token/scope only, ignores object permissions.
app.get("/orders/:id", requireLogin, requireScope("orders:read"),
  async (req, res) => {
    const order = await ordersRepository.findById(req.params.id);
    if (!order) return res.sendStatus(404);
    return res.json(order);
  }
);
```

Because any user with `orders:read` can probe arbitrary `id` values, this is a BOLA surface. Adding an `analyst` role check still falls short if different analysts are scoped to different objects.

### 6.2. Better: server-side object check

This is **typed TypeScript pseudocode**; infrastructure helpers must be implemented in the real application.

```ts
type Principal = {
  userId: string;
  tenantId: string;
  active: boolean;
  scopes: ReadonlySet<string>;
  roles: ReadonlySet<string>;
  regionIds: ReadonlySet<string>;
};

type Order = {
  id: string;
  tenantId: string;
  ownerId: string;
  regionId: string;
  amount: number;
  customerEmail: string;
};

type ObjectDecision =
  | { allow: false; reason: string }
  | { allow: true; fields: readonly ("id" | "amount")[] };

function authorizeRead(
  principal: Principal,
  order: Order,
  allowedReaderIds: ReadonlySet<string>
): ObjectDecision {
  if (!principal.active) {
    return { allow: false, reason: "inactive" };
  }
  if (!principal.scopes.has("orders:read")) {
    return { allow: false, reason: "missing_scope" };
  }
  if (principal.tenantId !== order.tenantId) {
    return { allow: false, reason: "cross_tenant" };
  }

  const isOwner = principal.userId === order.ownerId;
  const hasAcl = allowedReaderIds.has(principal.userId);
  const isAssignedAnalyst =
    principal.roles.has("analyst") &&
    principal.regionIds.has(order.regionId);

  if (!isOwner && !hasAcl && !isAssignedAnalyst) {
    return { allow: false, reason: "no_object_grant" };
  }

  return { allow: true, fields: ["id", "amount"] };
}

async function getOrder(request: Request, orderId: string) {
  // verifyAccessToken must check issuer, audience, signature/introspection,
  // expiry, and token status per the chosen architecture.
  const token = await verifyAccessToken(request);
  if (!token) throw new HttpError(401, "Invalid access token");

  // Roles, membership, and tenant are verified server-side; never trust body/query.
  const principal: Principal = await loadCurrentPrincipal(token);
  if (!principal.active) throw new HttpError(403, "Access denied");

  const order: Order | null = await ordersRepository.findWithinTenant(
    principal.tenantId, orderId
  );
  if (!order) throw new HttpError(404, "Not found");

  const readers = await aclRepository.loadReaders(order.tenantId, order.id);
  const decision = authorizeRead(principal, order, readers);
  if (!decision.allow) throw new HttpError(404, "Not found");

  // Do not return raw order containing customerEmail if policy forbids it.
  return {
    id: order.id,
    amount: order.amount
  };
}
```

In this example:

1. **Trusted token and principal** are verified before making a decision.
2. `findWithinTenant` constrains the database query, yet policy still checks object ownership/ACL/role and region.
3. Access is evaluated for the **action `orders:read`** and the specific object, not a generic role.
4. Only permitted fields are returned. If real policy returns varying `fields`, response construction must **use that exact field decision** rather than hardcoding a wider projection.
5. If the system supports cross-tenant sharing, build an explicit verified grant branch; never drop tenant checks simply to "enable sharing".

**Limitations:** the code shows the authorization check flow, not full race protection between loading ACLs and returning data. Apply appropriate transactions/snapshots/versions or re-check rights for high-risk actions. `loadCurrentPrincipal` and `loadReaders` must adhere to published revocation and consistency SLAs.

## 7. Enforce at the data layer, not just controllers

BOLA often emerges when an API enforces permissions yet the repository retains global object read/write methods, opening a PEP bypass on another endpoint.

### 7.1. Queries scoped by tenant and owner

If business rules permit **only the owner** to read orders, the query can filter directly:

```sql
SELECT id, tenant_id, owner_id, amount
FROM orders
WHERE tenant_id = $1
  AND id = $2
  AND owner_id = $3;
```

If policy includes ACLs or groups:

```sql
SELECT o.id, o.tenant_id, o.owner_id, o.amount
FROM orders AS o
WHERE o.tenant_id = $1
  AND o.id = $2
  AND (
    o.owner_id = $3
    OR EXISTS (
      SELECT 1
      FROM order_read_grants AS g
      WHERE g.order_id = o.id
        AND g.tenant_id = o.tenant_id
        AND g.user_id = $3
        AND g.can_read = TRUE
    )
  );
```

Values `$1` and `$3` must come from a verified principal, never from client-asserted role/tenant inputs. This sample query does not yet cover every context condition, sensitive field, or group membership; combine with PEP/PDP as needed for actual policy.

### 7.2. Update/delete must check action-specific permissions

Never reuse `canRead(order)` to authorize `update` or `delete`. Each action can have distinct policy requirements.

Example update scoped to owner, tenant, and version to prevent concurrent overwrites:

```sql
UPDATE orders
SET status = $1,
    version = version + 1
WHERE tenant_id = $2
  AND id = $3
  AND owner_id = $4
  AND version = $5
RETURNING id, tenant_id, status, version;
```

This applies only if **owners are permitted to update** under business rules. If updates require approval/MFA or another role, check those before writing. If `RETURNING` yields no rows, do not treat the update as successful.

### 7.3. Parent–child binding and JOIN queries

Consider `PATCH /projects/p_an/tasks/t_binh`. If the API confirms An has access to `p_an` and then loads `t_binh` globally, Binh's task can be modified. You must verify the task belongs to that project, matches the tenant, and the subject holds action rights on the task.

```sql
SELECT t.id, t.project_id, t.tenant_id
FROM tasks AS t
JOIN projects AS p
  ON p.id = t.project_id
 AND p.tenant_id = t.tenant_id
WHERE p.tenant_id = $1
  AND p.id = $2
  AND t.id = $3;
```

This query guarantees only the relationship and tenant; it does **not** yet decide user permissions on the project/task. Pair it with policy checks and, where appropriate, ACL predicates in queries or the PDP.

PostgreSQL Row-Level Security (RLS) can provide an extra defense layer, yet does not replace action and object checks in business logic. Test using actual connection roles, watching out for roles with `BYPASSRLS` and tenant context leakage across connection pools.

## 8. Lists, search, and indirect leakage

BOLA is not limited to single-record lookup by ID. Lists can leak unauthorized objects, and aggregate queries can disclose existence without exposing raw records.

### 8.1. Lists must filter before pagination

Suppose analyst An may view only the South region. If the backend queries the **entire tenant**, paginates first, and then drops unauthorized rows, `total`, cursors, and page positions can still reveal traces of out-of-scope objects.

Proper flow:

```text
authenticated subject
  -> determine effective tenant/ACL/region scope
  -> apply scope to database or index query
  -> sort, paginate, aggregate within scope
  -> serialize only allowed fields
```

Fields to audit include `items`, `total`, `hasNextPage`, `cursor`, `facet`, `suggestion`, `highlight`, and summary reports.

### 8.2. Batch and bulk endpoints

Suppose the client sends:

```json
{
  "orderIds": ["o_an", "o_binh", "o_tenant_B"],
  "action": "archive"
}
```

Never check permission on the first item and update the whole array. Check **every** resource, action, and side effect. When a batch contains invalid elements, the API contract must specify whether to reject and roll back the entire batch or return independently authorized per-item results. Either way, zero unauthorized items may be modified.

### 8.3. GraphQL and DataLoader

A GraphQL query may contain aliases, nested resolvers, or `node(id)` fetching objects by global ID. If the `project` resolver checks permissions yet a nested `task` resolver skips checks, attackers can pull unauthorized tasks along that path. When using request-scoped DataLoaders/caches, ensure keys and contexts never mix data across subjects or tenants.

## 9. BOLA in exports, files, and background jobs

An export job crosses multiple boundaries:

```mermaid
flowchart TD
    A[User requests export of reportId] --> B[API verifies token and export action]
    B --> C{Authorized for report, tenant, rows/columns?}
    C -->|No| X[Reject and audit]
    C -->|Yes| D[Persist job bound to actor, resource, scope, version]
    D --> E[Worker picks up job]
    E --> F{Permission/grant still valid at execution?}
    F -->|No| X
    F -->|Yes| G[Query granted data and generate private file]
    G --> H[User calls download exportId]
    H --> I{Authorized to download this exact job/file?}
    I -->|No| X
    I -->|Yes| J[Stream file or issue short-lived signed URL]
```

Typical BOLA scenarios:

- User A creates an export with B's `reportId`.
- User A guesses B's `exportId` to view status or download the file.
- Worker trusts client-influenced `tenantId` in job payload and skips ACL checks.
- API checks permissions at enqueue time, yet ACL is revoked before worker runs.
- Files sit in private object storage, yet the signed-URL endpoint checks only job existence rather than requester/tenant/grant.

**Signed URLs** typically act as bearer capabilities: anyone holding a valid URL can download within its allowed scope. Revoking app-level rights does not automatically invalidate already-issued URLs. For sensitive documents, carefully design TTLs, download checks, capability revocation, and logging.

### 9.1. Caches as a path for serving out-of-scope objects

A key like `report:57` is insufficient if IDs collide across tenants or responses are user-filtered. Even `report:t_A:57` is insufficient for **ACL-tailored responses** of two users in the same tenant if the server skips authorization on cache hits.

Tests must warm the cache with an authorized user and then access the same object as an unauthorized user. Add tests for ACL revocation, owner transfer, and classification changes while cached entries remain alive.

## 10. BOLA test matrix

**Core testing rule:** use a **valid token** for user A, permit an action on object A, and then swap only the locator to an ungranted object B. If a test only uses expired tokens or lacks scopes, `403` fails to prove object-level authorization works.

Prepare fixtures:

- Users An and Binh in tenant A with the same `analyst` role, yet differing owners/ACLs.
- User C in tenant B.
- Orders `o_an`, `o_binh`, `o_c` with distinct markers.
- An ACL grant created and later revoked to test lifecycle.
- A sensitive report and private export job belonging to Binh.

| Test Case | Input / Operation | Expectation |
|---|---|---|
| **Positive control** | An reads An's order | Succeeds |
| Same-role horizontal BOLA | An reads Binh's private order | `403`/`404`, no Binh data |
| Cross-tenant BOLA | An reads C's order in tenant B | Denied |
| Update BOLA | An updates Binh's order status | Denied, row unchanged |
| Delete BOLA | An deletes Binh's report | Denied, report remains |
| Share BOLA | An shares an unowned document | Denied, no grant created |
| Nested ID | An's project + Binh's task in one URL | Denied |
| Query filter | An sends `ownerId=Binh` | No out-of-scope data returned |
| Body ID | An sends `id=o_binh` in PATCH | Binh's order unchanged |
| Batch | Array mixing valid and unauthorized IDs | Zero unauthorized items processed |
| List/count | Binh has more records than An | Totals/counts/facets stay within An's scope |
| GraphQL node | An queries `node(id=o_binh)` | Does not receive Binh's object |
| Cache hit | Binh warms cache, then An queries same ID | Never receives Binh's response |
| Export create | An creates job on Binh's report | No unauthorized file generated |
| Export status | An fetches Binh's job ID | Status/metadata not leaked if ungranted |
| Download | An uses Binh's file ID / export ID | No unauthorized file or URL returned |
| ACL revoke | An had view access, then revoked | Post-revoke access obeys consistency SLA |
| Valid role/scope, missing ACL | An holds `reports:read` but not in ACL | Denied |
| Missing ACL service | Permission source errors/missing data | Fail-closed |
| Concurrent ownership change | Owner changes between check and update | No unauthorized write |
| Signed URL | URL issued to Binh is shared/revoked | Follows capability and TTL policy |
| Error response | API denies, yet did DB/job/event mutate? | Zero unauthorized side effects |

For legitimately shared resources, test the inverse: a valid grant for **the exact action, subject, and object** grants access within scope, and once expired/revoked, requests are blocked. Avoid writing naive tests assuming every other user's object is always denied when legitimate sharing exists.

## 11. TypeScript integration test: detecting IDOR

Jest + HTTP client pseudocode below uses hypothetical fixture helpers and is not runnable verbatim without wiring into a project.

```ts
type TestFixture = {
  tenantId: string;
  anId: string;
  binhId: string;
  tokenAn: string;
  orderAn: string;
  orderBinh: string;
};

async function makeFixture(): Promise<TestFixture> {
  const tenantId = await createTenant("tenant_A");
  const anId = await createMember(tenantId, "analyst", ["orders:read", "orders:update"]);
  const binhId = await createMember(tenantId, "analyst", ["orders:read", "orders:update"]);

  const orderAn = await createOrder({
    tenantId, ownerId: anId, marker: "AN_ONLY", amount: 100
  });
  const orderBinh = await createOrder({
    tenantId, ownerId: binhId, marker: "BINH_ONLY", amount: 900
  });

  return {
    tenantId, anId, binhId, orderAn, orderBinh,
    tokenAn: await issueValidApiToken(anId, tenantId)
  };
}

describe("BOLA: order object authorization", () => {
  let f: TestFixture;

  beforeEach(async () => {
    await resetDatabaseAndCache();
    f = await makeFixture();
  });

  it("positive control: An can read An's order", async () => {
    const response = await api()
      .get("/orders/" + f.orderAn)
      .auth(f.tokenAn, { type: "bearer" });

    expect(response.status).toBe(200);
    expect(response.body.id).toBe(f.orderAn);
  });

  it("An cannot read Binh's order despite same role and tenant", async () => {
    const response = await api()
      .get("/orders/" + f.orderBinh)
      .auth(f.tokenAn, { type: "bearer" });

    expect([403, 404]).toContain(response.status);
    expect(JSON.stringify(response.body)).not.toContain("BINH_ONLY");
  });

  it("An cannot update Binh's order", async () => {
    const before = await readOrderFromDb(f.tenantId, f.orderBinh);
    const response = await api()
      .patch("/orders/" + f.orderBinh)
      .auth(f.tokenAn, { type: "bearer" })
      .send({ status: "closed" });

    expect([403, 404]).toContain(response.status);
    expect(await readOrderFromDb(f.tenantId, f.orderBinh)).toEqual(before);
  });

  it("An's list does not contain Binh's private order", async () => {
    const response = await api()
      .get("/orders")
      .auth(f.tokenAn, { type: "bearer" });

    expect(response.status).toBe(200);
    expect(response.body.items.map((x: { id: string }) => x.id))
      .not.toContain(f.orderBinh);
    expect(JSON.stringify(response.body)).not.toContain("BINH_ONLY");
  });
});
```

### 11.1. Why is a positive control needed?

If `GET /orders/:id` always returns `500`, `401`, or fails scope checks, a test probing Binh's order can "pass" merely because it was rejected, without proving object-level authorization actually works. Positive controls confirm the API works and An accesses permitted objects.

For `PATCH`, add a positive control proving An can update her own order. A separate test ensures the API isn't simply disabled altogether. If policy restricts owners to certain fields, test with a field An is genuinely permitted to edit.

### 11.2. Inspecting output and side effects

Do not stop at `status === 403`. Also check:

- Do response bodies/headers reveal Binh's email, owner, filename, path, or metadata?
- Was the database modified/deleted before the API returned the error?
- Were export jobs, queue messages, emails, webhooks, or real-time events emitted?
- Did a cache store Binh's object under a shared key?
- Did audits record `deny`, action/resource, and policy version accurately without tokens/sensitive data?

An API returning `403` **after** a successful write remains a critical flaw.

## 12. Reviewing and fixing BOLA in design

When BOLA is discovered, do not just add `if (order.ownerId === user.id)` in a single controller and consider it resolved. Audit every other path accessing that resource.

### Step 1 — Define permission boundaries

Explicitly answer who may read, update, delete, share, export, and download objects; how tenant, ownership, group membership, ACL, classification, and context apply.

### Step 2 — Inventory entry points and IDs

List REST/GraphQL, batch, search, files, exports, workers, webhooks, notifications, and internal service calls. Pinpoint where requests can pick an object ID or object key.

### Step 3 — Place PEPs on the server

Centralize authorization decisions in authoritative business services/policy layers; ensure all entry points traverse or enforce the same policy. Never trust the UI or treat authentication middleware as authorization.

### Step 4 — Narrow data queries

Push `tenantId`, resource ID, owner/ACL, or effective scope into queries where appropriate. Prevent repositories from loading entire tables hoping upper layers will filter. Guard update/delete, JOIN, search, count, and report queries.

### Step 5 — Handle mutations and caches

Account for grant revocations, ownership transfers, tenant moves, role changes, policy changes, and delayed jobs. Define consistency requirements and appropriate versioning/invalidation/re-authorization mechanisms. **Short TTLs do not guarantee immediate permission revocation.**

### Step 6 — Write regression tests

Create user pairs with matching role/tenant yet different object grants, a second tenant, and negative cases across every action. Assert status, data, database, jobs/files, and events. Add concurrency tests when races exist between authorization checks and execution.

### Step 7 — Document and monitor

Record test cases, blast radius, policy version, fix timestamp, and QA evidence. Audit sensitive actions and detect repeated unauthorized object probes—without logging the very data the API is protecting.

## 13. Practice exercise: finding and fixing BOLA in an orders API

**Context:** An order management SaaS has two tenants `alpha` and `beta`. Inside `alpha`, both An and Binh have `orders:read`, yet each may view only their own orders unless granted an order-level `viewer` ACL. `reports:export` is a separate permission. Supported endpoints:

```text
GET    /orders/{id}
PATCH  /orders/{id}
GET    /orders?ownerId={userId}
POST   /orders/batch/archive
POST   /exports
GET    /exports/{jobId}/download
```

Current repository code (illustrating the flaw):

```ts
async function getOrderById(id: string) {
  return db.orders.findUnique({ where: { id } });
}

async function updateOrder(id: string, payload: object) {
  return db.orders.update({ where: { id }, data: payload });
}
```

**Tasks:**

1. Explain why `findUnique({id})` and `update({id})` cause BOLA if business services fail to check tenant, ACL, and action.
2. Propose contracts for `canReadOrder(subject, order, context)` and `canUpdateOrder(...)` using trusted data sources and `allow/deny` outputs.
3. Rewrite queries scoped by tenant and owner/ACL without trusting client-supplied `tenantId` as proof of authority.
4. Design the policy for `GET /orders?ownerId=...`: when An requests `ownerId=Binh`, return nothing without an ACL. Ensure `total` and pagination share the same scope.
5. For batch archive, verify every item per policy; specify either all-or-nothing transactionality or partial success.
6. For exports, enforce permissions at job creation, worker execution, and file download; prevent An from guessing Binh's `jobId` to download.
7. Write positive tests for An's order and negative tests for Binh's order, `beta` tenant orders, valid UUIDs, cache hits, and newly revoked grants.
8. Add assertions for database state, side effects, audits, and file contents rather than HTTP codes alone.

**Completion criteria:** a valid token and `orders:read` scope never let An access Binh's or another tenant's orders; only valid grants for the exact action, object, tenant, and context open access; all API and background paths preserve identical boundaries.

## 14. Key principles to remember

1. **BOLA happens when per-object authorization is omitted**, even if the subject is authenticated and holds valid roles/scopes.
2. **IDOR is typically a manifestation of BOLA**; unguessable UUIDs, hidden routes, and the UI are not authorization mechanisms.
3. **Object-level authorization differs from function-level and property-level authorization**: verify the right action, resource, and data fields.
4. **Tenant isolation is insufficient when users in the same tenant have distinct object rights**; consider owner, ACL, groups, and resource relationships.
5. **Server-side PEPs must cover every access path**: get/list/search, update/delete, batch, GraphQL, caches, workers, exports, and downloads.
6. **Tests prove value using valid tokens and positive controls**, swapping IDs to unauthorized objects and asserting both responses and side effects.
7. **Revocation, ownership changes, caches, and TOCTOU** must be factored into design and testing—not just a simple `if` in a controller.

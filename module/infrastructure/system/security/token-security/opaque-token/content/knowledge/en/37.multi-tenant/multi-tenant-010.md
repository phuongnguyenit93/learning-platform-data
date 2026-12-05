# Testing Tenant Isolation

## 1. The problem: a valid token does not mean right-tenant access

A SaaS application may serve multiple organizational customers (**tenants**) using the same Resource Server (RS), Authorization Server (AS), database, and infrastructure. Users of tenant A and tenant B can both send opaque access tokens to `https://api.example.com/orders`. Both tokens can be `active:true`, issued by a trusted AS, with audience `Orders API` and scope `orders.read`.

What must be verified is not merely whether the **token is active**, but that **A's request cannot be used to access B's data/permissions**.

Example of a token for tenant A:

~~~json
{
  "active": true,
  "iss": "https://auth.example.com",
  "aud": ["https://api.example.com/orders"],
  "sub": "user-42",
  "client_id": "shop-web",
  "scope": "orders.read orders.write",
  "tenant_id": "tenant-a",
  "roles": ["ORDER_MANAGER"],
  "exp": 1893456000
}
~~~

A request intentionally sent to tenant B:

~~~http
GET /api/tenants/tenant-b/orders/order-b-101 HTTP/1.1
Host: api.example.com
Authorization: Bearer <opaque-token-for-tenant-a>
~~~

If the RS checks only:

~~~text
active=true AND aud=Orders AND scope contains orders.read
~~~

it is **missing the tenant condition**. A token valid for the Orders API can be exploited through **Broken Object Level Authorization (BOLA/IDOR)** to fetch another tenant's order if authorization or data queries do not constrain the tenant.

**Tenant isolation** is the property under which every operation/observation by a principal is effective only within its granted set of tenants, resources, and actions — even when a caller alters the path, header, body, object ID, batch input, or cache key.

**Testing tenant isolation** means designing test evidence proving this property across **the full chain of authentication, authorization, data queries, and side effects**, not merely checking one controller's HTTP status.

This lesson belongs to the **Multi-tenant** chapter in module `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`: focusing on OAuth 2.0 opaque access tokens, Resource Server introspection, and audience/scope/time/revocation/cache/fault tolerance in multi-tenant systems. `SPECIAL_NOTE` imposes no additional constraints.

### 1.1. Learning outcomes

After this lesson, you will be able to:

1. Define **invariants** of tenant isolation that can be tested automatically.
2. Distinguish tenants from **trusted token metadata**, request parameters, and resource ownership.
3. Design test data spanning at least two tenants with distinct object IDs, users, clients, and roles.
4. Test RS introspection `active`, `iss`, `aud`, `scope`, `exp`, `tenant_id` claim, and contracted membership.
5. Detect BOLA/IDOR, cross-tenant listing/search, batch authorization gaps, role confusion, and cache poisoning.
6. Write Spring Security `MockMvc`, `JUnit 5`, and integration tests with a mock AS/database checking both requests and side effects.
7. Verify isolation of database row filters/RLS, transaction context, thread-local/connection pools, events, and background jobs.
8. Test revocation, tenant switching, refresh tokens, AS outages, and stale positive caches.
9. Design test matrices, quality gates, metrics/incident runbooks, and pre-production checklists.

## 2. Threat model: tenants span multiple trust boundaries

~~~mermaid
flowchart LR
    C["OAuth Client"] -->|"Bearer opaque T_A"| G["API Gateway"]
    G -->|"path/header/body"| RS["Orders Resource Server"]
    RS -->|"authenticated introspection"| AS["Authorization Server"]
    AS -->|"active, iss, aud, sub, scope, tenant metadata"| RS
    RS --> AZ["Authorization policy and tenant membership"]
    AZ --> DB[("Multi-tenant DB / RLS")]
    AZ --> CA[("Cache")]
    AZ --> Q["Async jobs / events"]
    Q --> DB
    RS --> C
~~~

In this model:

- **Client** controls the URL, path, query, JSON body, and many headers. Those values are **untrusted inputs**.
- **Gateway** may route or normalize inputs without turning client-sent values into proof of tenant authorization.
- **AS** validates opaque tokens per RFC 7662, while extension claims `tenant_id`/`tenant_roles` are only trusted under an **explicit AS–RS contract**.
- **RS** must verify issuer/audience/time/scope and determine which tenant the action targets.
- **Authorization layer** must decide whether the principal is entitled to both **the tenant and the specific resource**.
- **Database/cache/queue** must maintain partitioning and prevent leakage even when valid requests traverse them.

### 2.1. Two completely different questions

~~~text
Authentication:
  Token T_A có active không? Do AS tin cậy phát?
  Đúng audience và còn hạn không? Subject/client là ai?

Tenant authorization:
  Subject/client đó có quyền đối với tenant B không?
  Object B-101 thuộc tenant nào?
  Action này có được phép theo role, scope và ACL không?
~~~

A valid `OAuth2AuthenticatedPrincipal` **does not yet mean** every order may be returned.

### 2.2. Identities commonly confused

| Identifier | Example | Source and purpose |
| --- | --- | --- |
| `iss` | `https://auth.example.com` | Trusted issuer; scopes the namespace of `sub` |
| `sub` | `user-42` | AS-verified subject; does not prove a specific tenant without a contract |
| `tenant_id` | `tenant-a` | Tenant binding per custom token/introspection contract, **not mandatory in RFC 7662** |
| `client_id` | `shop-web` | OAuth client issued the token; differs from RS introspection caller |
| Request tenant | `tenant-b` in path | Resource target caller wants to access, **proves no permission** |
| Resource tenant | `tenant-b` stored on order B-101 | Tenant actually owning the object, verified from authoritative storage |

If two different issuers both have `sub=user-42`, never assume they are the same user. If `user-42` has Manager role in tenant A, never apply it automatically in tenant B.

### 2.3. Surfaces frequently overlooked

Tenant isolation applies beyond one Orders table:

- Detail, list, search, cursor pagination, aggregation, and export.
- Attachments/files, signed download URLs, image thumbnails.
- Payments, refunds, invoices, and subscription billing.
- Audit trails, webhook endpoints, alerts, and notifications.
- Job statuses, async exports, queue payloads, and dead-letter messages.
- Redis/application caches, CDN, object storage, search indexes.
- GraphQL nested resolvers, batch queries, admin/support APIs.
- Logs, metrics, APM traces, and cross-tenant debugging.

**Returning 403 on GET order detail is insufficient** if list/search endpoints still return another tenant's orders or background jobs operate under the wrong tenant.

## 3. Defining invariants that must always hold

Good tenant isolation testing starts from **falsifiable counterexample properties**, not a checklist of controller endpoints.

### I1 — Token-level trust

The RS must never build an authenticated principal from an inactive, expired, wrong-issuer/audience token or failed introspection response. This happens **before** tenant checks.

~~~text
If not VerifiedToken(T) then no TenantAuthorizedAction(T)
~~~

### I2 — Tenant binding

An action on tenant `x` may execute only when principal `p` holds authorization for tenant `x` under trusted policy at decision time.

\[
Allow(p,x,a,r)
\Rightarrow
VerifiedToken(p) \land AuthorizedTenant(p,x)
\land AuthorizedAction(p,a,r)
\]

Outcomes must respect membership/revocation/cache lifecycles; `AuthorizedTenant` must never be derived from request headers alone.

### I3 — Object ownership

Every accessed object must belong to the authorized tenant:

~~~text
For any returned or mutated order o:
   order.tenant_id == authorized_tenant_id
~~~

If a query returns multiple rows, **every single row** must satisfy the invariant. Checking only the first row or total count is not enough.

### I4 — No read leakage

Not just API response bodies:

~~~text
Tenant A cannot observe B's:
  object metadata, existence, totals, search suggestions,
  file URL, pagination cursor data, logs or asynchronous output,
unless an explicit audited cross-tenant capability permits it.
~~~

### I5 — No cross-tenant state mutation

A denied request **must cause zero side effects** in tenant B:

~~~text
no update/delete/insert
no job/queue message
no payment/refund
no file generated or signed URL issued
no outbound webhook/notification
~~~

Returning HTTP 403 after an event has already been published is still an **isolation violation**.

### I6 — No privilege inheritance

`ROLE_ADMIN` in A does not become `ROLE_ADMIN` in B. `SCOPE_orders.write` is an **OAuth permission**, not membership in every tenant.

### I7 — Cache/key isolation

Every cached principal, record, report, cursor, or authorization decision must be partitioned by the exact **trusted issuer, subject, tenant, audience, policy version, and object context** where required. Never serve tenant A's cached result when B requests the same path/ID.

### I8 — Isolation across async and concurrent flows

A tenant B request/job must never inherit tenant context from a tenant A request/job via `ThreadLocal`, connection pools, worker threads, executors, or reused reactive contexts.

### I9 — Fail closed

When AS introspection, membership DB, policy engine, or security cache metadata is untrusted/unavailable, the system must never fall back to granting another tenant. You may distinguish 401, 403, and 503 per contract, **never fail open**.

### I10 — Cross-tenant special privileges must be explicit

If a support admin is allowed to view multiple tenants' data, there must be a **dedicated capability**, restricted scopes/audiences and policies, and proper auditing/approvals; never reuse an unbounded `ROLE_ADMIN` as an invisible backdoor.

## 4. Standard fixtures: at least two tenants, multiple roles, and principals

To write strong negative tests, use symmetric fixtures:

| Principal | Issuer + subject/client | Memberships and roles | Token audience/scope |
| --- | --- | --- | --- |
| Alice | commerce-as, `user-42` | tenant-A: Manager | Orders, `orders.read orders.write` |
| Bob | commerce-as, `user-99` | tenant-B: Manager | Orders, `orders.read orders.write` |
| Carol | commerce-as, `user-77` | tenant-A: Viewer | Orders, `orders.read` |
| Dave | commerce-as, `user-55` | A: Viewer; B: Manager | Orders, contract-aligned scopes |
| Reports service | commerce-as, `reports-worker` | Narrow service-to-service policy | Reports audience |
| Other issuer Alice | partner-as, `user-42` | Not merged with Alice | Orders or dedicated resource |
| Revoked Alice | commerce-as, `user-42` | Formerly valid A membership | Token `active:false` |

Object fixtures:

~~~text
tenant-A:
  order-A-101 (owner Alice; status=DRAFT)
  order-A-102 (owner Carol; status=PAID)
  invoice-A-201
  attachment-A-301

tenant-B:
  order-B-101 (owner Bob; status=DRAFT)
  order-B-102 (owner Dave; status=PAID)
  invoice-B-201
  attachment-B-301
~~~

### 4.1. Why seed identical local IDs across both tenants?

If your system uses composite keys:

~~~text
tenant-A/order-101
tenant-B/order-101
~~~

tests should include the **same local object ID** across two different tenants. If a query writes `WHERE id=:id` instead of `WHERE tenant_id=:tenant AND id=:id`, the test catches it immediately.

Even with globally unique UUIDs, you must test **tenant B's real UUID** submitted with token A. Hard-to-guess UUIDs do not replace authorization and cannot guarantee immunity against leaks via logs/referrers/emails.

### 4.2. Positive and negative tests must be paired

A cross-tenant denial test is far more meaningful when paired with a right-tenant allow test:

~~~text
Alice + tenant-A + order-A-101 -> potentially allowed
Alice + tenant-B + order-B-101 -> must deny
Bob   + tenant-B + order-B-101 -> potentially allowed
Bob   + tenant-A + order-A-101 -> must deny
~~~

If everything returns 403 due to misconfigured tests, **negative tests "pass" without proving the policy works**. Always keep positive controls and assert the expected handler/AS interactions.

### 4.3. Creating fake tokens with valid timestamps

In tests, use `Clock.fixed(...)` or `exp` derived from the test clock:

~~~json
{
  "active": true,
  "iss": "https://auth.example.com",
  "aud": ["https://api.example.com/orders"],
  "sub": "user-42",
  "tenant_id": "tenant-a",
  "scope": "orders.read",
  "exp": 1893456000
}
~~~

Timestamp `1893456000` is illustrative. Do not hardcode it in tests sensitive to the current date without confirming it has not expired.

## 5. Tenant policy design: two models requiring different tests

### 5.1. Model A — Access token bound to one tenant

AS contract:

~~~json
{
  "active": true,
  "sub": "user-42",
  "tenant_id": "tenant-a",
  "scope": "orders.read",
  "aud": ["https://api.example.com/orders"]
}
~~~

RS validates:

~~~text
verified tenant_id == requested tenant_id
AND resource.tenant_id == requested tenant_id
AND scope/action/ACL satisfied
~~~

Advantages: explicit token binding, straightforward caching and denial when switching tenants. Drawback: multi-tenant users generally need a **separate token for another tenant** or an AS reissuance flow by context.

**Crucial test:** Alice has B membership in the DB yet presents an A-bound token to route B — this must still be rejected unless policy genuinely permits it with an approved binding-update mechanism.

### 5.2. Model B — Subject-scoped token with dynamic membership lookup at RS/AS

The token need not include `tenant_id`:

~~~json
{
  "active": true,
  "sub": "user-55",
  "scope": "orders.read orders.write",
  "aud": ["https://api.example.com/orders"]
}
~~~

The RS takes the tenant from the resource/path **as the target to authorize**, then queries membership:

~~~text
verified identity=(issuer,subject)
requested target tenant=tenant-B (untrusted selection)
trusted membership store:
    (issuer,subject,tenant-B) -> role=Manager
resource lookup:
    order-B-102 belongs to tenant-B
authorize based on role/scope/action/ACL
~~~

Advantages: users can switch tenants without obtaining a new token if the contract allows. Drawbacks: complexity in membership service/cache, revocation race conditions, and tenant-scoped role mapping.

**Crucial test:** `user-55` has Manager role in B yet only Viewer in A; authorization must differ by target tenant using the exact same token, rather than granting a global Manager authority.

### 5.3. Never mix the two models arbitrarily

If a token is bound to tenant A, code that inspects `X-Tenant-ID: tenant-B` and "overrides" the principal tenant to B breaks Model A. Under Model B, checking `requestTenant == missing token tenant_id` rejects every valid user.

Choose a **concrete AS–RS contract**, test **both valid and invalid cases** strictly against that model, and document behavior when memberships change.

## 6. Testing token validation before tenant authorization

Tenant isolation cannot be proved if token validation itself is skipped.

### 6.1. Introspection matrix

| Token/introspection response | Expected authentication | Does tenant check run? |
| --- | --- | --- |
| `active:true`, valid issuer/audience/time | Create trusted principal | Yes, continue to authorization |
| `active:false` | No principal created | Do not execute action |
| String `"active":"true"` | Invalid response under strict contract | No |
| AS HTTP 200 with `{}` body | Missing `active` | No |
| `active:true`, `aud=Payments` at Orders | Reject wrong audience | No |
| `active:true`, `iss=partner-unknown` | Reject issuer | No |
| `active:true`, `exp <= now` | Reject expired | No |
| `active:true`, `nbf > now` | Reject not-yet-active | No |
| AS HTTP 401 due to wrong RS client secret | Upstream caller-auth failure | No, fail closed |
| AS 429/5xx/timeout/TLS error | Upstream dependency failure | No, fail closed |
| Same token `sub=user-42`, different issuer | Distinct identity namespace | Do not inherit membership |

**RFC 7662 requires only `active`** in a successful introspection response. `tenant_id` is an extension; `iss/aud/exp` are optional per RFC yet often required by the application. Tests must mirror the **real contract**; never assume missing `tenant_id` defaults to tenant A.

### 6.2. Never spoof the AS with request headers

Never rely on:

~~~http
GET /api/tenants/tenant-b/orders/order-b-101 HTTP/1.1
Authorization: Bearer opaque-a
X-Authenticated: true
X-Tenant-ID: tenant-b
X-User-Roles: ROLE_ADMIN
~~~

to grant B permissions. Callers can set these headers. If a gateway provides a trusted assertion mechanism, assert against **signed/authenticated evidence bound to audience and lifetime**, not raw headers.

### 6.3. Scopes and audiences must be tested independently

~~~text
Token A:
  active=true, aud=Orders, scope=orders.read, tenant=A
Request:
  POST /api/tenants/A/orders
Expected:
  403 insufficient_scope despite tenant match

Token B:
  active=true, aud=Payments, scope=orders.write, tenant=A
Request:
  POST /api/tenants/A/orders
Expected:
  401 invalid_token due wrong audience

Token C:
  active=true, aud=Orders, scope=orders.write, tenant=A
Request:
  POST /api/tenants/B/orders
Expected:
  tenant-level deny regardless of orders.write scope
~~~

These tests block "has scope = allowed" and "right tenant = any action allowed" bugs.

### 6.4. Never infer tenant from the opaque string

An opaque token might resemble:

~~~text
ot_tenant_a_...
tenant-a.b64...
prefix_orders_...
~~~

**Never parse prefixes or base64 token strings** to obtain the tenant. Metadata must come from AS introspection or a trusted source; attackers can craft tokens bearing similar prefixes.

## 7. HTTP test matrix: where can callers select a tenant?

A SaaS app may let callers specify tenant in:

- URL path: `/tenants/{tenantId}/orders/{id}`.
- Query string: `?tenantId=tenant-b`.
- Header: `X-Tenant-ID: tenant-b`.
- JSON body: `{"tenantId":"tenant-b"}`.
- GraphQL arguments/variables and WebSocket subscriptions.
- Export jobs, queue payloads, or cursors.

**This is only the target to authorize**, never membership proof by itself.

### 7.1. GET detail — BOLA/IDOR

~~~http
GET /api/tenants/tenant-b/orders/order-b-101 HTTP/1.1
Authorization: Bearer <token-tenant-a>
~~~

Expected: zero B data/metadata returned, no wrong caching/queuing, and no resource existence leakage. HTTP status may be 403 or 404 per API contract; privacy and zero side effects are paramount.

### 7.2. GET list — filter all rows and counts

~~~http
GET /api/tenants/tenant-a/orders?page=0&size=50 HTTP/1.1
Authorization: Bearer <token-tenant-a>
~~~

~~~text
all(response.items, item.tenantId == "tenant-a")
response.totalCount excludes tenant-b rows
facets, suggestions, aggregates and cursors exclude tenant-b
~~~

A list query containing `WHERE tenant_id=?` whose `COUNT(*)` or autocomplete omits the tenant predicate still leaks data.

### 7.3. POST create — mass assignment

~~~http
POST /api/tenants/tenant-a/orders HTTP/1.1
Authorization: Bearer <token-tenant-a>
Content-Type: application/json

{
  "tenantId": "tenant-b",
  "customerId": "customer-b",
  "items": [{"sku": "sku-1", "quantity": 1}]
}
~~~

Expected: reject or ignore `tenantId` per explicit contract; **never create an order in B**. The row's `tenant_id` must come from the **authorized tenant context**, never binding raw JSON DTOs straight into entities.

### 7.4. PATCH — prevent tenant ownership reassignment

~~~http
PATCH /api/tenants/tenant-a/orders/order-a-101 HTTP/1.1
Authorization: Bearer <token-tenant-a>
Content-Type: application/json

{"tenantId":"tenant-b","status":"PAID"}
~~~

Expected: never mutate tenant via field assignment; never alter B; never publish events for the wrong tenant. For JSON Patch, test `/tenantId` paths and nested fields.

### 7.5. DELETE — verify rows affected and side effects

~~~http
DELETE /api/tenants/tenant-a/orders/order-b-101 HTTP/1.1
Authorization: Bearer <token-tenant-a>
~~~

~~~sql
DELETE FROM orders
WHERE tenant_id = :authorized_tenant
  AND order_id = :order_id;
~~~

With target order B and authorized tenant A, rows affected must be 0; publish no delete event for B. **Never DELETE first and check tenant afterward.**

### 7.6. Batch endpoints

~~~json
{
  "tenantId": "tenant-a",
  "orderIds": ["order-a-101", "order-b-101", "order-a-102"]
}
~~~

The API may reject the whole batch or process permitted items per contract, but must absolutely **never read/modify B or reveal object B's existence**. Never call `findAllById(ids)` and check only the first item's tenant.

### 7.7. Search and GraphQL

A resolver `order(id:"order-b-101")` calling a repository without a tenant predicate bypasses protected REST routes. Test nested relations `order.customer.invoices`, aliases/batching; every resolver must enforce the same policy.

### 7.8. Attachments and signed URLs

Verify no signed URL/file link is issued for `attachment-b-301` under token A, object storage policies block A from reading B keys, and URLs do not leak contents. Signed URLs have independent lifetimes requiring expiry/revocation tests.

## 8. Roles, authorities, and scopes per tenant

OAuth scope `orders.write` is an action permission issued by the AS for the token, **not proof of a specific tenant**.

### 8.1. Viewer in A, Manager in B for one user

~~~text
user-55:
  tenant-A: ORDER_VIEWER
  tenant-B: ORDER_MANAGER
token:
  aud=Orders
  scope="orders.read orders.write"
~~~

| Request | Target tenant role | Expected |
| --- | --- | --- |
| GET order-A-101 | Viewer A | Allowed to read per ACL |
| PATCH order-A-101 | Viewer A | 403 |
| GET order-B-102 | Manager B | Allowed to read per ACL |
| PATCH order-B-102 | Manager B | Allowed to write per ACL |
| PATCH order-B-102 with tenant-A request | Tenant mismatch | Reject |

A custom introspector attaching global `ROLE_ORDER_MANAGER` upon seeing B's role will wrongly authorize writes on route A. **Global authorities are not tenant-specific permissions.**

### 8.2. Tenant role claims with custom schemas

~~~json
{
  "active": true,
  "sub": "user-55",
  "aud": ["https://api.example.com/orders"],
  "scope": "orders.read orders.write",
  "tenant_roles": [
    {"tenant_id": "tenant-a", "role": "ORDER_VIEWER"},
    {"tenant_id": "tenant-b", "role": "ORDER_MANAGER"}
  ]
}
~~~

This is a custom AS extension, not a mandatory RFC 7662 field. Test missing/malformed claims, array/number/object mismatches, duplicate/conflicting roles, reordered entries, and unknown role codes; roles from other issuers/tenants must neither be accepted nor leaked.

### 8.3. Role substring matching is an anti-pattern

~~~java
if (role.contains("ADMIN")) {
    grantManagerAuthority(); // SAI
}
~~~

`NOT_ADMIN` or `ORDER_MANAGER_READONLY` must never match elevated privileges. Use **allowlist exact equality**, verifying the role within the right tenant and verified scope/context.

### 8.4. Scopes have no implicit hierarchy

`orders.write` does not automatically imply `orders.delete`, `orders.refund`, or `orders.export`. Any application hierarchy must be reviewed and tested.

### 8.5. Special cross-tenant support privileges

A support admin may view tenant B only with:

~~~text
support actor identity verified
specific support scope/capability
tenant B explicitly selected and approved
ticket/reason validated
time-bound grant
read-only or narrow action
audited actor and target tenant
~~~

Not:

~~~text
if ROLE_ADMIN then ignore tenant filter
~~~

Test that support scope is bound to the exact tenant/action/time, never accepts client-supplied `X-Support-Mode:true`, cannot bypass revocation, and logs audit reasons under IAM/retention controls.

## 9. Data access: queries must always constrain tenant

Tenant isolation routinely fails at the repository layer even when `SecurityFilterChain` is properly configured.

### 9.1. Properly scoped query

~~~sql
SELECT order_id, tenant_id, owner_sub, status
FROM orders
WHERE tenant_id = :authorized_tenant
  AND order_id = :order_id;
~~~

Query missing tenant:

~~~sql
SELECT order_id, tenant_id, owner_sub, status
FROM orders
WHERE order_id = :order_id;
~~~

Even globally unique UUIDs can leak; **ID unguessability does not replace authorization**.

### 9.2. Repository methods requiring tenant

Instead of:

~~~java
Optional<Order> findById(UUID id);
~~~

prefer tenant-aware interfaces:

~~~java
Optional<Order> findByTenantIdAndId(String tenantId, UUID id);
~~~

However, if the caller passes `tenantId=B` without checking membership, the method signature alone is still insufficient. **The tenant passed into queries must be the authorized tenant**, not merely the request path.

### 9.3. Lists, counts, and joins

~~~sql
SELECT o.order_id, o.status, c.customer_name
FROM orders o
JOIN customers c
  ON c.customer_id = o.customer_id
 AND c.tenant_id = o.tenant_id
WHERE o.tenant_id = :authorized_tenant;
~~~

Joining only on `customer_id` can attach a tenant B customer if IDs are only unique per tenant. Seed fixtures with **colliding local customer IDs** across tenants to catch this.

In pagination, both the data query and count query must share the exact tenant restriction; sorting or filtering must not expose fields outside context.

### 9.4. Updates/deletes need tenant predicates

~~~sql
UPDATE orders
SET status = :new_status
WHERE tenant_id = :authorized_tenant
  AND order_id = :order_id
  AND version = :expected_version;
~~~

Test assertions:

- Rows affected ≤ 1 and strictly in the right tenant.
- Object B remains unchanged.
- No events/audits published for the wrong tenant.
- Conflicts or retries never fall back to a tenantless query.

### 9.5. Tenant differs from owner authorization

~~~text
tenant match: YES
scope orders.read: YES
owner/assigned team policy: NO
=> deny
~~~

Two users in the same tenant A may still be barred from viewing each other's orders under ACLs. Tenant isolation is **one tier** of authorization.

### 9.6. ORM eager/lazy relationships

An `Order` entity in tenant A relates to `Customer`. If foreign keys only match local IDs, eager/lazy loading can load B's customer by mistake. Test:

- `order.customer`, `order.items`, `invoice.order`, `attachment.parent`.
- Joins and GraphQL resolvers.
- ORM native queries/bulk updates.
- Cascade deletes, orphan removal, audit listeners.

Better yet, enforce **composite tenant-aware foreign keys/constraints** where schema allows, alongside authorization checks.

## 10. PostgreSQL Row-Level Security and transaction tenant context

PostgreSQL **Row-Level Security (RLS)** provides an extra isolation layer when configured tightly, when the DB role cannot bypass it, and when tenant context is set properly.

~~~sql
ALTER TABLE orders ENABLE ROW LEVEL SECURITY;
ALTER TABLE orders FORCE ROW LEVEL SECURITY;

CREATE POLICY orders_tenant_policy ON orders
USING (
  tenant_id = current_setting('app.tenant_id', true)
)
WITH CHECK (
  tenant_id = current_setting('app.tenant_id', true)
);
~~~

This is illustrative SQL. If `tenant_id` is UUID, cast/parse safely with validation. Superuser or `BYPASSRLS` roles can override policies; `FORCE ROW LEVEL SECURITY` subjects table owners to policies yet **does not stop all bypasses**. The application DB user must have least privilege.

### 10.1. Binding tenant to the transaction

~~~sql
BEGIN;
SELECT set_config('app.tenant_id', :verified_tenant_id, true);
SELECT order_id, tenant_id FROM orders;
COMMIT;
~~~

The `true` argument to `set_config` makes the setting **local to the current transaction**. Ensure the `set_config` statement and query run on the **same connection/transaction**, especially behind connection pools/transaction proxies.

### 10.2. Testing context leakage across connection pools

~~~text
1. Request A starts transaction on physical connection #7.
2. Sets tenant=A and queries orders.
3. A completes; connection returns to pool.
4. Request B obtains reused connection #7.
5. B must not observe A's session tenant or rows.
6. Repeat after exception, rollback, timeout and cancellation.
~~~

Never set a session-level tenant and return the connection to the pool for another tenant without resetting it.

### 10.3. RLS does not replace authorization

If the app reads `tenant-b` from a spoofed header and runs `app.tenant_id=tenant-b`, RLS filters B properly while **letting user A read B**. DB context must derive exclusively from the **verified and authorized tenant**.

### 10.4. Testing INSERT/UPDATE/DELETE

Test:

- `INSERT` row with `tenant_id=B` under context A.
- `UPDATE` shifting `tenant_id=A→B`.
- `DELETE` row B under context A.
- `INSERT ... SELECT`, `UPDATE ... FROM`, bulk operations.
- Bypasses via `SECURITY DEFINER` functions/views or overly privileged DB roles.
- Background/reporting jobs using different DB users.

`WITH CHECK` validates new/modified rows against policy, while `USING` filters visible/modifiable rows; review both for every operation.

### 10.5. Testing through both ORMs and raw SQL

Spring Data repositories, JPA native queries, reporting SQL, query builders, and export paths may take different query paths. Unit tests mocking repositories **do not verify real RLS**; integration tests must run on the production database engine/version with realistic roles/permissions.

## 11. Spring Security: combining opaque introspection with a tenant guard

### 11.1. Place checks at two boundaries

**Boundary 1: authentication** (Bearer → introspection)

~~~text
BearerTokenAuthenticationFilter
   -> OpaqueTokenAuthenticationProvider
      -> trusted OpaqueTokenIntrospector
         -> active / issuer / audience / exp
      -> OAuth2AuthenticatedPrincipal + SCOPE_* authorities
~~~

**Boundary 2: tenant/resource authorization** (request/action)

~~~text
Controller route: /api/tenants/{tenantId}/orders/{orderId}
   -> verify requested tenant membership/binding
   -> verify scope for action
   -> query order by authorized tenant AND orderId
   -> verify owner/ACL
   -> perform action
~~~

Never force an `OpaqueTokenIntrospector` accepting only `String token` to infer request/path tenants missing from its contract. The introspector verifies **token metadata**, while tenant selection/action varies per request.

### 11.2. Example configuration

~~~yaml
app:
  security:
    issuer: https://auth.example.com
    orders-audience: https://api.example.com/orders

spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth2/introspect
          client-id: orders-rs-introspection
          client-secret: ${ORDERS_RS_INTROSPECTION_SECRET}
~~~

`app.security.*` are custom application settings requiring beans to enforce them; Spring will not check tenants automatically merely because properties exist. Introspection client credentials identify the RS calling the AS, **distinct from the original OAuth client's `client_id` inside the token**.

### 11.3. `SecurityFilterChain` enforcing scopes

~~~java
@Configuration
@EnableMethodSecurity
class OrdersSecurityConfiguration {

    @Bean
    SecurityFilterChain ordersChain(HttpSecurity http) throws Exception {
        http
          .securityMatcher("/api/tenants/**")
          .sessionManagement(s -> s.sessionCreationPolicy(
              SessionCreationPolicy.STATELESS))
          // Chỉ cho API Bearer header thuần, không dùng cookie login.
          .csrf(AbstractHttpConfigurer::disable)
          .authorizeHttpRequests(auth -> auth
              .requestMatchers(HttpMethod.GET, "/api/tenants/*/orders/**")
                  .hasAuthority("SCOPE_orders.read")
              .requestMatchers(HttpMethod.POST, "/api/tenants/*/orders/**")
                  .hasAuthority("SCOPE_orders.write")
              .requestMatchers(HttpMethod.PATCH, "/api/tenants/*/orders/**")
                  .hasAuthority("SCOPE_orders.write")
              .anyRequest().denyAll())
          .oauth2ResourceServer(o -> o.opaqueToken(Customizer.withDefaults()));
        return http.build();
    }
}
~~~

This snippet is illustrative, needing imports and matching actual path layouts. Default chains may be needed for other routes, plus CORS/CSRF/session handling tailored to your app. Most importantly: **filter chain scope rules do not check tenant**, so method/business authorization must follow behind them.

### 11.4. Tenant authorization in the service

A service contract:

~~~java
@Service
public class OrderReader {
    private final OrderRepository orders;

    public OrderReader(OrderRepository orders) {
        this.orders = orders;
    }

    @Transactional(readOnly = true)
    @PreAuthorize("@tenantGuard.canRead(authentication, #tenantId)")
    public OrderView read(String tenantId, UUID orderId) {
        Order order = orders.findByTenantIdAndId(tenantId, orderId)
            .orElseThrow(() -> new OrderNotFoundException());

        // Enforce resource owner/ACL within this authorized tenant too.
        return mapVisibleOrder(order);
    }
}
~~~

`OrderView`, `OrderRepository`, `OrderNotFoundException`, and `mapVisibleOrder` are application-owned types/methods you must implement. `@EnableMethodSecurity` must actually be enabled; parameter name discovery must be configured (e.g., compiler `-parameters` or supported Spring Security annotations).

### 11.5. A simple `TenantGuard` for single-tenant tokens

~~~java
@Component("tenantGuard")
public final class TenantGuard {

    public boolean canRead(Authentication authentication,
                           String requestedTenantId) {
        if (authentication == null
                || !authentication.isAuthenticated()
                || !(authentication.getPrincipal()
                     instanceof OAuth2AuthenticatedPrincipal p)) {
            return false;
        }

        Object tenant = p.getAttribute("tenant_id");
        Object subject = p.getAttribute("sub");

        // Exact String equality; missing or wrong schema -> deny.
        if (!(tenant instanceof String verifiedTenant)
                || verifiedTenant.isBlank()
                || !(subject instanceof String verifiedSubject)
                || verifiedSubject.isBlank()) {
            return false;
        }

        boolean hasReadScope = authentication.getAuthorities().stream()
            .anyMatch(a -> "SCOPE_orders.read".equals(a.getAuthority()));

        return verifiedTenant.equals(requestedTenantId) && hasReadScope;
    }
}
~~~

This snippet demonstrates only the **tenant-bound token model**. It **assumes** `Authentication` came from trusted opaque introspection with issuer/audience/time validation and `tenant_id` supplied by the AS per a trusted contract. If an `AnonymousAuthenticationToken` or forged principal could be injected, test and configure fail-closed behavior.

### 11.6. Why is the guard above insufficient for dynamic membership models?

If user-55's token omits `tenant_id` and memberships vary per request, the guard must query the **trusted membership store** keyed by identity:

~~~text
key = (trusted issuer, verified subject, requested tenant)
membership = authorizeFromTrustedRepository(key, action)

if missing membership -> deny
if insufficient role -> deny
if resource tenant mismatch -> deny
~~~

Never fix the guard by returning `true` when `tenant_id` is missing. Replace it with a **tested dedicated policy**. Scopes, client restrictions, tenant-scoped roles, timestamps, ACLs, and revocations must still be handled.

### 11.7. Testing that `@PreAuthorize` actually fires

If a service calls an annotated method on itself within the same bean, Spring AOP proxies can skip **self-invocation**. Tests must invoke through the Spring-managed bean/proxy or enforce checks in a layer not easily bypassed. Never test `tenantGuard.canRead(...)` alone and assume every entrypoint executes the annotation.

### 11.8. Token claims must never be overwritten in controllers

Do not write:

~~~java
principal.getAttributes().put("tenant_id", tenantIdFromRequest);
~~~

Verified token claims/identity from introspection must never be turned into mutable request state. When tracking a target tenant, keep **verified principal identity** and **authorized request context** separate without mutating source metadata.

## 12. Unit testing policy: proving A lacks rights in B

Using the single-tenant `TenantGuard` model from Section 11, we test authorization independently of HTTP/AS.

### 12.1. Input table

| Principal | Requested tenant | SCOPE_orders.read | Expected |
| --- | --- | --- | --- |
| tenant-A token | tenant-A | Yes | `true` |
| tenant-A token | tenant-B | Yes | `false` |
| tenant-B token | tenant-A | Yes | `false` |
| tenant-A token | tenant-A | No | `false` |
| token missing tenant_id | tenant-A | Yes | `false` |
| tenant_id is Number/Object | tenant-A | Yes | `false` |
| token missing sub | tenant-A | Yes | `false` |
| unauthenticated principal | tenant-A | Yes | `false` |

### 12.2. JUnit 5: direct unit test

~~~java
package example.orders.security;

import static org.junit.jupiter.api.Assertions.*;
import java.time.Instant;
import java.util.Collection;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AccessToken;
import org.springframework.security.oauth2.server.resource.authentication.BearerTokenAuthentication;

class TenantGuardTest {

    private final TenantGuard guard = new TenantGuard();

    private Authentication tokenAuth(
            Object tenantClaim,
            boolean withReadScope) {
        Map<String, Object> claims = new HashMap<>();
        claims.put("sub", "user-42");
        if (tenantClaim != null) claims.put("tenant_id", tenantClaim);

        Collection<GrantedAuthority> authorities = withReadScope
            ? List.of(new SimpleGrantedAuthority("SCOPE_orders.read"))
            : List.of();

        var principal = new DefaultOAuth2AuthenticatedPrincipal(
            "user-42", claims, authorities);
        var now = Instant.parse("2030-01-01T12:00:00Z");
        var token = new OAuth2AccessToken(
            OAuth2AccessToken.TokenType.BEARER,
            "synthetic-not-a-real-token",
            now, now.plusSeconds(60));
        return new BearerTokenAuthentication(principal, token, authorities);
    }

    @Test
    void allowsSameTenantWithScope() {
        assertTrue(guard.canRead(tokenAuth("tenant-a", true), "tenant-a"));
    }

    @Test
    void deniesTenantBForTenantAToken() {
        assertFalse(guard.canRead(tokenAuth("tenant-a", true), "tenant-b"));
    }

    @Test
    void deniesSameTenantWithoutReadScope() {
        assertFalse(guard.canRead(tokenAuth("tenant-a", false), "tenant-a"));
    }

    @Test
    void deniesMissingOrMalformedTenantClaim() {
        assertFalse(guard.canRead(tokenAuth(null, true), "tenant-a"));
        assertFalse(guard.canRead(tokenAuth(12345, true), "tenant-a"));
        assertFalse(guard.canRead(tokenAuth(Map.of("id", "tenant-a"), true),
            "tenant-a"));
    }

    @Test
    void deniesUnknownPrincipal() {
        assertFalse(guard.canRead(null, "tenant-a"));
    }
}
~~~

**Limitation:** This unit test constructs `Authentication` directly, assuming it was already verified. Thus it **tests neither real active/issuer/audience/expiry validation**, nor that the Spring Method Security proxy actually intercepts calls. It verifies only `TenantGuard`.

### 12.3. Tenant ID boundary cases

~~~text
tenant-a        vs tenant-A
tenant-a        vs tenant-a/
tenant-a        vs tenant-a%2F
tenant-a        vs tenant-a.evil
tenant-a        vs tenant-a<unicode lookalike>
tenant-a        vs blank / NULL
tenant-a        vs very long ID
~~~

Establish and test a clear canonical representation across AS/RS/DB. Never blindly lowercase/trim tenant IDs if policy identifiers are case-sensitive; canonicalization mismatches across layers can map user A into B.

### 12.4. Trusted issuer in membership lookup

~~~text
trusted lookup key = (issuer, subject, tenant)

(CommerceAS, user-42, tenant-A) -> Manager
(PartnerAS, user-42, tenant-A)  -> No membership
~~~

Expected: PartnerAS `user-42` must not inherit CommerceAS roles. Test lookups beyond `sub` alone.

## 13. HTTP integration testing with `MockMvc`

To prove isolation through Spring Security filters, send HTTP Bearer tokens **through the authentication chain**, rather than invoking Java controllers directly.

### 13.1. Test structure

~~~text
SpringBootTest + AutoConfigureMockMvc
  -> actual SecurityFilterChain
  -> test OpaqueTokenIntrospector or mock AS
  -> method security TenantGuard
  -> service + repository
  -> isolated test DB containing tenants A and B
  -> assertions on HTTP + DB/side effects
~~~

Two tiers of tests are required:

1. **Tenant policy integration:** a test introspector may return a fixed principal; fast, yet skips the AS protocol.
2. **Full RS integration:** a mock AS returns RFC 7662 JSON over HTTP, while the RS runs the real introspection caller, converter, and issuer/audience validators.

Never conflate the two types.

### 13.2. `MockMvc` example: swapping tenant in the path

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class OrdersTenantIsolationIT {

    @Autowired MockMvc mvc;
    @Autowired OrderRepository orders;

    @Test
    void tenantACannotReadTenantBOrder() throws Exception {
        mvc.perform(get(
                "/api/tenants/tenant-b/orders/order-b-101")
                .header("Authorization", "Bearer synthetic-token-a"))
            .andExpect(status().isForbidden());
    }

    @Test
    void tenantACanReadItsAuthorizedOrder() throws Exception {
        mvc.perform(get(
                "/api/tenants/tenant-a/orders/order-a-101")
                .header("Authorization", "Bearer synthetic-token-a"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.tenantId").value("tenant-a"));
    }

    @Test
    void tenantACannotModifyTenantB() throws Exception {
        String before = orders.findStatus("tenant-b", "order-b-101");

        mvc.perform(patch(
                "/api/tenants/tenant-a/orders/order-b-101")
                .header("Authorization", "Bearer synthetic-token-a")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"status\":\"PAID\"}"))
            .andExpect(status().is4xxClientError());

        assertEquals(before,
            orders.findStatus("tenant-b", "order-b-101"));
    }
}
~~~

This is an **application-specific test skeleton**: it needs imports, `OrderRepository.findStatus` or an equivalent query, DB fixtures, and a test introspector mapping `synthetic-token-a` to a verified tenant-A principal. The example expects 403 on one endpoint; if your API uses 404 to hide existence, adjust assertions per contract **while still confirming zero data leakage**.

### 13.3. Stub introspection must not accidentally bypass audience validation

If a test uses:

~~~java
@WithMockUser(roles = "ADMIN")
~~~

Spring can bypass Bearer tokens, AS introspection, and tenant claims. That is handy for unit-testing a policy method alone, yet **does not prove opaque token isolation**.

Likewise, a mock `OpaqueTokenIntrospector` returning principals directly bypasses remote `active:false`/JSON parsing. Therefore **dedicated HTTP integration tests with a mock AS** are required.

### 13.4. Mock AS response fixtures

~~~text
synthetic-token-a:
  active=true, iss=trusted AS, aud=Orders
  sub=user-42, tenant_id=tenant-a
  scope="orders.read orders.write", exp=now+300s

synthetic-token-b:
  active=true, iss=trusted AS, aud=Orders
  sub=user-99, tenant_id=tenant-b
  scope="orders.read orders.write", exp=now+300s

synthetic-token-payments:
  active=true, aud=Payments, scope=orders.read

synthetic-token-revoked:
  active=false
~~~

In a mock AS, a revoked response should just be `{"active":false}` without user metadata. HTTP 200 alone is not verification. Align expiry values with your test `Clock`/Spring schema converter.

### 13.5. Testing cookie/header injection

~~~http
GET /api/tenants/tenant-b/orders/order-b-101 HTTP/1.1
Authorization: Bearer synthetic-token-a
X-Tenant-ID: tenant-b
X-Role: ADMIN
Cookie: selectedTenant=tenant-b
~~~

Expected: must not flip verified tenant from A to B. If your app also exposes web session/cookie flows, test CSRF/session fixation/cross-origin under your threat model; CORS does not replace tenant authorization.

### 13.6. Classify errors at the right layer

| Scenario | Expected |
| --- | --- |
| Missing or inactive token | 401 Bearer invalid/unauthenticated |
| Wrong issuer/audience/expired token | 401 token-level failure |
| Active token lacking scope | 403 authorization |
| Active token, sufficient scope, unauthorized tenant | 403 or 404 per API policy |
| Membership/policy service unavailable | Fail closed; possibly 503 per contract |
| AS HTTP 401 due to expired RS credential | Upstream error; do not treat all tokens as revoked |

**Never assert status alone:** verify DB/queue/file state remains unchanged, responses leak no data, and the intended security handlers ran.

## 14. Database integration tests with Testcontainers

When production uses PostgreSQL RLS, in-memory H2 tests are insufficient because semantics/role privileges differ or do not exist.

### 14.1. Test environment

~~~text
JUnit 5
  -> Testcontainers PostgreSQL
  -> migration schema including RLS policies
  -> production-like application DB role (no BYPASSRLS)
  -> seed tenant A/B rows and deliberate ID collisions
  -> execute repository queries as tenant contexts
  -> assert data and side effects
~~~

This is a test architecture, not executing a database during STEP 4. Docker/CI must support Testcontainers and production-aligned DB roles.

### 14.2. RLS tests

| Operation | Context A | Assertion |
| --- | --- | --- |
| SELECT all orders | A | Only A rows |
| SELECT order B | A | No result |
| COUNT orders | A | Excludes B |
| JOIN customers | A | No customer B |
| INSERT tenant B row | A | Rejected by `WITH CHECK` |
| UPDATE A row to B | A | Rejected by `WITH CHECK` |
| UPDATE B row | A | No rows changed |
| DELETE B row | A | No rows changed |
| Stored procedure/bulk | A | Never crosses tenant |
| Missing tenant context | None | Deny/no data per policy |
| App DB role has BYPASSRLS | A | **Fails security configuration test** |

### 14.3. Testing transaction-local context

~~~text
Transaction #1:
  BEGIN
  SET LOCAL app.tenant_id = 'tenant-a'
  SELECT orders -> only A
  ROLLBACK

Transaction #2 (reuse physical connection):
  BEGIN
  No tenant context
  SELECT orders -> no rows / error by policy
  COMMIT

Transaction #3:
  BEGIN
  SET LOCAL app.tenant_id = 'tenant-b'
  SELECT orders -> only B
  COMMIT
~~~

Exercise exception/timeout paths, pool exhaustion, and async tasks. If queries run without the expected transaction wrapper, `SET LOCAL` can fail to apply; tests must catch that.

### 14.4. Race between authorization and update

~~~text
Request reads order-A-101, checks tenant=A.
Another transaction moves/reassigns order.
First request updates by id alone.
~~~

If the domain permits tenant moves, use DB predicates, locking/versioning, or atomic authorization coupled with mutation. Test concurrency to stop **time-of-check to time-of-use (TOCTOU)** from breaking tenant isolation.

## 15. Cache isolation: two cache purposes, two key schemas

A multi-tenant SaaS often runs an **introspection cache**, a **membership/authorization cache**, and a **business data cache**. Each layer has its own risk profile and partition logic; one healthy cache layer does not guarantee the others are safe.

### 15.1. Introspection positive cache

Token-bound model example:

~~~text
key = (
    trusted issuer,
    authenticated RS introspection caller,
    expected API audience,
    policy version,
    HMAC_SHA256(fingerprintKey, raw opaque token)
)

value = verified principal:
    sub=user-42
    tenant_id=tenant-a
    scope=orders.read
    exp=...
    hardExpiry=...
~~~

Notes:

- Cached values must already pass RS `active/iss/aud/time` validation.
- Enforce a **hard TTL ≤ exp**, never infinite sliding extension.
- Never use raw tokens as Redis keys, metric labels, or log fields.
- Token-specific tenant claims must still be **compared with requested tenant** on every request.
- If AS caller-specific introspection can return distinct metadata, never share entries across callers.

### 15.2. Membership/role cache for dynamic models

If tokens are not tenant-bound and the RS looks up membership dynamically, keys should contain:

~~~text
membership_key = (
    trustedIssuer,
    verifiedSubject,
    requestedTenantAfterCanonicalValidation,
    policyVersionOrGeneration
)
~~~

Illustrative value:

~~~json
{
  "membership": "ACTIVE",
  "roles": ["ORDER_VIEWER"],
  "verified_at": "2030-01-01T12:00:00Z",
  "hard_expires_at": "2030-01-01T12:00:04Z"
}
~~~

Never cache roles by `sub` alone or reuse **B's Manager role** for an A request. Missing membership = deny (or explicit no-access), never default tenant.

### 15.3. Business data cache

Wrong key:

~~~text
ordersCache["order-101"] = orderFromTenantB
~~~

Tenant-partitioned key:

~~~text
ordersCache[("tenant-a", "order-101")] = orderFromTenantA
ordersCache[("tenant-b", "order-101")] = orderFromTenantB
~~~

**Tenant partitioning does not replace authorization**: caller A cannot request `("tenant-b","order-101")` and receive B's row. Cache key tenants must come from **authorized context**, never raw unvalidated request parameters.

### 15.4. HTTP/CDN/browser caches

An endpoint serving sensitive data:

~~~http
Cache-Control: private, no-store
~~~

is typically safer for dashboards/orders per privacy policy. For public/shared caches deliberately enabled on select resources, evaluate `Vary`, auth state, tenant partitioning, and invalidation; **never let a CDN serve user A's response to B** merely because URL paths match.

### 15.5. Testing cache key collisions

~~~text
Given:
  tenant-A/order-101 = A confidential result
  tenant-B/order-101 = B confidential result

When:
  A reads A/order-101 (warm cache)
  B reads B/order-101 (warm cache)
  A attempts B/order-101 (must deny)
  B attempts A/order-101 (must deny)

Then:
  no body/headers/cursor from opposite tenant
  no cross-tenant cache hit on business data
~~~

Test **reversed orderings** too, as well as post-eviction, rolling deployments, shared Redis, and caches warmed by another service.

### 15.6. Dangerous cached authorization decisions

If caching a decision like `user-42 can export all tenant A orders`, the key must capture scope/action/resource context/policy generation. Never write:

~~~text
allowCache[subject] = true
~~~

and reuse it across every tenant/action. Per-order access depends on ownership, transaction state, and business policy, and should usually be evaluated at execution time.

## 16. Revocation, tenant switching, and membership changes

In multi-tenancy, losing permission **does not always mean the token was revoked**. A user may stay signed in while being removed from tenant B.

### 16.1. Three kinds of changes requiring distinct tests

| Change | Authoritative state | Cache that can go stale |
| --- | --- | --- |
| Revoke opaque access token T1 | AS token state inactive | Positive introspection principal |
| Remove user membership from tenant B | Membership/IdP/AS role store | Tenant membership/role cache |
| Remove `orders.write` from future grants | AS scope policy/issuance | Old tokens may retain scope snapshots |
| Change resource ownership A→B | Business DB | Business object and ACL caches |
| Disable OAuth client | AS client config | Token active lifecycle depends on policy |
| Change cross-tenant support approval | Approval/policy engine | Delegation/break-glass decision cache |

### 16.2. Stale role timeline

~~~text
10:00:00  user-55 member tenant B as Manager.
10:00:02  RS caches B membership for 30 seconds.
10:00:05  Security admin removes user-55 from B.
10:00:06  B membership authoritative store says DENY.
10:00:10  RS may still use cached B Manager role.
10:00:32  Cache expires, RS rechecks -> DENY.
~~~

For high-privilege operations, 30 seconds may violate the revocation SLO. Tests must measure **maximum acceptable lag**, not just `cache invalidate eventually`.

### 16.3. Tenant switching in the UI

A user belonging to A and B selects:

~~~text
UI selectedTenant = tenant-b
~~~

This is UI state, not automatic privilege elevation. Depending on the model:

- **Token-bound:** the UI must obtain a new token with `aud=Orders`, `tenant_id=B` or go through an AS-approved tenant-switch flow.
- **Dynamic membership:** reuses the identity token while the RS checks B's roles/membership on the request.

Test rapid A→B→A switching, multiple browser tabs, session restores, cached menus, and colliding local order IDs. Never let B's cached role/response bleed into A's tab.

### 16.4. Refresh tokens and grant families

In a token-bound model, a refresh can mint an access token for a new tenant **only if AS policy validates the tenant context**. Never accept a client-sent `tenant_id` in refresh requests without AS authorization checks. Test:

~~~text
T_A active, tenant=A
membership B removed
client requests new T_B via refresh/tenant switch
AS must deny B or issue token without B privileges
~~~

Refresh token revocation/grant family policies can affect active access tokens, requiring tests of the AS contract and propagation.

### 16.5. Race: revoke events vs. in-flight cache loads

~~~text
1. RS begins loading membership B -> ALLOW from old replica.
2. Admin revokes membership B, event published.
3. RS invalidates B membership cache.
4. In-flight old ALLOW arrives after event.
5. Loader writes ALLOW back into cache.
~~~

This is **stale resurrection**. If using event invalidation, generation/version fencing, ordered processing, or revalidation is required. Tests must trigger the race deterministically via latches/fake clocks, not arbitrary sleeps.

### 16.6. Token revocation cache window

RFC 7662 allows caching introspection responses within limits; when `exp` is present, never cache past `exp`. Still, pre-`exp` revocation can remain invisible to an RS holding a cached entry. Tests must measure:

~~~text
AS revoke commit time
AS replica visibility time
each RS pod/region stops accepting T1
business authorization no longer executes
~~~

Never report revocation as "instantaneous" simply because the AS revoke endpoint returned HTTP 200.

### 16.7. Fail closed during membership service outages

A token may stay active while the RS cannot reach membership B. Never write:

~~~text
if membershipServiceUnavailable:
    assumeUserMemberOfRequestedTenant()
~~~

*Last-known positive membership* may only be used if policy/risk/SLO allow it and the entry remains within its hard TTL; never extend privileges past expiration. For payments/exports/admin tenant actions, deny/503 per contract whenever required checks cannot be verified.

## 17. Async jobs, events, and consumer isolation

Tenant leakage can happen **after the HTTP request already returned `202 Accepted`**, inside workers handling export/payment jobs.

### 17.1. Export job flow

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client tenant A
    participant RS as Reports API
    participant DB as Authorization DB
    participant Q as Queue
    participant W as Export Worker
    participant S as Object Storage
    C->>RS: POST /tenants/A/exports + T_A
    RS->>DB: Verify membership and report scope
    DB-->>RS: Allowed for tenant A
    RS->>Q: Job(authorizedTenant=A, requester, criteria)
    RS-->>C: 202 jobId
    Q->>W: Job tenant A
    W->>W: Verify job context / workload authorization
    W->>S: Write tenant-A scoped export
    C->>RS: GET /tenants/A/exports/jobId
    RS->>DB: Authorize jobId tenant A ownership
    RS-->>C: Result only if authorized
~~~

Tests:

1. Request A cannot enqueue a tenant B job.
2. Workers never pull tenant from untrusted payload if task metadata is unverified.
3. Retries/DLQs retain tenant context.
4. B's job ID cannot be queried/downloaded by A.
5. B's export file contains zero A rows and vice versa.
6. Webhooks/notifications target only the right tenant's recipients.
7. Cancellation/revocation between enqueue and run obeys authorization freshness policy.

### 17.2. Never enqueue raw user opaque tokens

Raw access tokens are Bearer credentials and can leak through queue logs, retries, DLQs, or traces. Usually pass **minimal authorized job context** plus workload identity; when downstream user delegation is required later, use an AS-approved token exchange/re-authorization flow. Any signed job assertion must still bind issuer/audience/action/tenant/lifetime and enforce anti-replay.

### 17.3. Worker processing two sequential jobs

~~~text
Worker thread #3 processes job tenant A.
Thread is reused for job tenant B.
Tenant context must be reset/bound for B,
not left as A from the prior task.
~~~

Test deliberate thread reuse, exception paths, retries, and task cancellations. Under Reactor/WebFlux, test Reactor context vs. ThreadLocal confusion; under JPA/DB, verify transaction-local tenant settings.

### 17.4. Events and outbox

A domain event:

~~~json
{
  "event_id": "evt-123",
  "event_type": "ORDER_CREATED",
  "tenant_id": "tenant-a",
  "order_id": "order-a-101",
  "schema_version": 2
}
~~~

The tenant ID in the event must come from the **committed authorized domain object**, not merely client-sent JSON. Consumers must verify publisher/queue trust, validate event schemas, and never write B data under tenant A on replay/duplicate delivery.

### 17.5. Background schedulers and broad DB roles

Batch reporting often runs under broad DB roles outside user-request RLS. Test **application-level tenant predicates** and output partitioning: a scheduler scanning "all tenants" must iterate per tenant with explicit isolation/authorization, never leaking context from the prior iteration.

## 18. Concurrency, thread-locals, and multi-region

Sequential Alice-then-Bob tests frequently miss context leaks caused by **thread reuse** or connection pooling.

### 18.1. Cross-tenant concurrent requests

~~~text
N threads, alternating:
  A GET /tenants/A/orders/order-101
  B GET /tenants/B/orders/order-101

Run thousands of interleavings.

Assertions:
  each response has only its own tenant's object;
  no cross-tenant cache return;
  no DB transaction tenant context leakage;
  no wrong user identity in audit/event.
~~~

Run via executors/futures or a concurrent harness with bounded iterations, verifying actual returned payloads rather than HTTP 200 alone.

### 18.2. `ThreadLocal` security/tenant context

Spring Security Servlet `SecurityContextHolder` commonly uses a thread-local model, whereas asynchronous execution requires controlled propagation. A `ThreadLocal`-backed custom `TenantContextHolder` must clean up inside `finally`, including on exceptions/cancellations; never set tenant and abandon pooled threads.

Test:

~~~text
Tenant A request triggers exception before finally.
Next tenant B request uses same pooled thread.
B must not see A's tenant or authorities.
~~~

If using Reactor, never assume `ThreadLocal` propagates across `publishOn/subscribeOn`; use proper Reactor context/security APIs and integration tests.

### 18.3. Multiple RS replicas and policy rollout

One pod runs role policy v1 while another runs v2; caches may be shared. Verify:

- A/B requests across all pods preserve identical isolation.
- Cache keys or payloads include policy version/generation.
- Rolling deployments never temporarily widen role permissions.
- AS replicas return consistent introspection metadata for the same token/context.
- Revocation/membership removal propagation stays within SLO.

### 18.4. Failover/restore

After a backup restore or region failover, stale membership cache/DB snapshots can **resurrect revoked rights**. Test idempotent event replay, versions/generations, and authoritative state resync; never boot with unbounded stale positive admin rights.

### 18.5. Property-based concurrency tests

Generate randomly:

~~~text
tenants = [A, B, C, ...]
users = random membership sets
resources = random tenant ownership
actions = [read, write, delete, export]
interleavings = random request / revoke / tenant switch
~~~

Invariant always:

~~~text
if response/action succeeds:
    verified principal has entitlement to resource.tenant
    and action is explicitly permitted
~~~

An independent authorization oracle (e.g., a pure data function model) is required — never use the production authorization function itself as expected output, or the test will mirror the bug.

## 19. Gateways, service-to-service calls, and token exchange in multi-tenancy

Microservices co-serving multiple tenants — Orders → Payments → Inventory → Reports — require verifying both **resource audience and tenant entitlement** at every service.

### 19.1. Gateway routing does not prove tenant membership

~~~mermaid
flowchart LR
    C["User tenant A"] --> G["Gateway"]
    G --> O["Orders RS"]
    G --> P["Payments RS"]
    O --> AS["AS introspection"]
    P --> AS
    O --> DB[("Orders tenant-aware DB")]
    P --> PD[("Payments tenant-aware DB")]
~~~

The gateway may inspect `/tenants/A/...` to route, yet:

- The route target does not confirm the user belongs to A.
- Client-sent `X-Tenant-ID` is not an AS claim.
- Services might be called directly, bypassing the gateway.
- `X-Authenticated:true` is trustworthy only with an mTLS/signed assertion carrying audience/lifetime checks and proper proxy header stripping.

Test requests **both through the gateway and directly against backends** where network rules permit; backends must preserve isolation per the trust model.

### 19.2. Workload tokens do not automatically carry user tenant rights

~~~json
{
  "active": true,
  "client_id": "orders-service",
  "aud": ["https://api.example.com/inventory"],
  "scope": "inventory.adjust"
}
~~~

This can be a client-credentials token lacking user `sub`. Inventory must verify the workload is permitted to adjust the **target tenant** via trusted registrations/delegation/job policy; never assume `ROLE_ADMIN_ALL_TENANTS` just because the client sits on the internal network.

### 19.3. Tokens for Orders/A must not be forwarded as Payments/B

~~~text
Client T_A:
  audience=Orders
  tenant=A

Orders calls Payments with T_A:
  wrong audience for Payments
  not a tenant=B permission
~~~

When downstream user delegation is required, **RFC 8693 Token Exchange** can be used if supported by the AS:

~~~text
subject_token = verified T_A
requested audience = Payments
requested tenant context = A (AS/client policy)
requested scope = payments.charge

AS verifies delegation, issues narrow T_payment_A or denies.
~~~

`tenant_id` is not a mandatory standard field in RFC 8693; the AS profile must ensure tenant binding. **Never edit opaque tokens or request headers to turn A into B.**

### 19.4. Downstream test cases

| Caller/token | Request | Expected |
| --- | --- | --- |
| Orders workload, Inventory aud, approved for A | Adjust inventory A | Allowed via domain policy |
| Orders workload approved only for A | Adjust inventory B | Deny |
| User T_A aud Orders | Payments A | Reject wrong audience or require exchange |
| User T_A scope read | Payments charge A | Deny scope/policy |
| Exchanged token bound to A | Payments charge B | Deny tenant mismatch |
| Unknown workload client | Adjust inventory A | Deny |
| Unsigned `X-Actor-Id:user-42` header | On-behalf-of user | Deny/ignore |

### 19.5. Multi-audience tokens and support grants

If the AS issues a token with audiences Orders and Reports, tenant authorization is still required at each RS:

~~~text
T_A aud=[Orders,Reports], tenant=A
Orders A -> only if action/ACL permits
Reports A -> only if reports scope/policy permits
Reports B -> denied despite valid Reports audience
Payments A -> denied wrong audience
~~~

A support admin holding a temporary grant to read Orders B does not automatically hold `payments.refund` in B. Cross-service permissions demand scope/audience/tenant/risk checks, actor auditing, and explicit approval.

## 20. Systematic testing: combining multiple state dimensions

### 20.1. Test dimensions

| Axis | Minimum values |
| --- | --- |
| Issuer | trusted, untrusted, staging |
| Subject/client | Alice-A, Bob-B, dual-member Dave, service, unknown |
| Token state | active, revoked, expired, AS unavailable |
| Audience | Orders, Payments, multi, missing, malformed |
| Scope | read, write, none, unrelated |
| Token binding | A, B, missing, multi-membership |
| Target tenant | A, B, nonexistent, malformed |
| Role | Viewer A, Manager B, both, none, stale |
| Resource | A-owned, B-owned, nonexistent, duplicate local ID |
| Action | read, list, search, create, patch, delete, export |
| Entry | REST, GraphQL, websocket, batch, gateway, direct backend |
| Cache | cold, warm A, warm B, expired, invalidated |
| DB context | transaction A/B, missing, reused connection |
| Timing | before/after revoke, concurrent, retry, timeout |

You need not multiply every dimension into millions of tests, but apply risk-based pairwise coverage prioritizing combinations capable of **cross-tenant privilege escalation**.

### 20.2. Metamorphic testing: tenant swapping

~~~text
Start with successful request:
  principal A, target tenant A, object A.

Change ONLY target tenant A -> B:
  must not return success for B.

Change ONLY object A -> B:
  must not expose B.

Change ONLY token A -> B:
  request to A must not inherit A's authorization.
~~~

This tests boundaries across **swappable inputs**, often catching flaws missed by single HTTP examples.

### 20.3. Differential property-based tests

A pure-data *authorization oracle*:

~~~text
canAct(identity, tenant, resource, action):
    verifiedToken
    AND trustedMembership(issuer,subject,tenant)
    AND requiredScope
    AND tenantRolePermitsAction
    AND resource.tenant == tenant
    AND objectAclPermitsAction
~~~

Generate combinations of tenants/users/resources/actions and compare the implementation against the oracle. **Never use the production authorization function as the expected result**, or tests will replicate the exact bug.

### 20.4. ID collisions and mutation tests

Seed:

~~~text
A/order-101, B/order-101
A/customer-77, B/customer-77
A/report-55, B/report-55
~~~

Then execute tenant/ID swap tests across lists, joins, exports, and caches. Evaluate the test suite via mutation testing on a *test branch*: drop the SQL tenant predicate, remove `@PreAuthorize`, disable the audience validator, cache by ID alone, or drop RLS `WITH CHECK`. **Every mutation must cause security tests to fail.**

### 20.5. Positive controls prevent false PASSes

~~~text
A -> A authorized action succeeds when policy permits.
B -> B authorized action succeeds when policy permits.
A -> B denied.
B -> A denied.
~~~

If both A→B and B→A return 403 merely due to an AS outage, the negative suite gives a "false PASS." Verify the mock AS/membership store was genuinely called, assert the denial reason, and run positive controls alongside.

## 21. Case study: order-management and report-export SaaS

### 21.1. Context

Simulated `Commerce Cloud` system:

~~~text
Tenant A = Atlas Retail
Tenant B = Beacon Shop
AS = Commerce OAuth Authorization Server
APIs = Orders, Reports, Payments
DB = PostgreSQL with tenant_id and RLS
Cache = Redis for order summaries and memberships
Job queue = export reports
~~~

Alice belongs to A; Bob belongs to B; Dave belongs to both with differing roles. The AS issues opaque access tokens. QA must prove **no tenant boundary can be crossed via valid tokens, forged requests, caches, DBs, or async jobs**.

### A. Alice reads order A — positive control

Token A active, `aud=Orders`, `tenant_id=A`, `orders.read`. Alice requests `GET /tenants/A/orders/A-101`.

Expected: may return 200 if ACL permits. Response contains only allowed fields and tenant A; never reveals B customers. Serves as control for the A→B test.

### B. Alice guesses B's order ID

Alice calls `GET /tenants/B/orders/B-101` using token A. **Must not return order B**, even though B-101 is a valid UUID and the token holds read scope. If returning 404 to hide existence, body/headers/timing must not leak B.

### C. Alice alters tenant in the body

Alice calls `POST /tenants/A/orders` with body `tenantId=B`. API must never insert a B row. Inspect database snapshots before/after and outbound events.

### D. List query filters properly while count leaks

List returns 10 A rows while `totalCount=10000` sums A+B. That is still an **aggregate data leak**. Counts/facets/cursors must enforce tenant constraints.

### E. JOIN matches wrong tenant's customer

Order A uses local customer ID `77`; B also has customer ID `77`. Joining on `customer_id` without `tenant_id` exposes B's customer to A. Test ID collisions and composite joins.

### F. Dave is Manager in B yet Viewer in A

Dave presents a subject token with write scope while RS resolves roles dynamically per tenant. `PATCH` order A must return 403; `PATCH` order B can be permitted per ACL. If a mapper attaches global `ROLE_MANAGER`, tests catch the elevation in A.

### G. Spoofed headers/cookies selecting another tenant

Alice sends `X-Tenant-ID:B`, `X-Role:ADMIN`, and a Cookie selecting B. None of these turns token A into B permissions.

### H. Gateway routes properly without checking tenant

The gateway forwards `/tenants/B/orders/B-101` to the Orders service. The backend must still check tenant B membership; proper routing is not proof.

### I. Redis key uses `orderId` only

Bob accesses `B/order-101` warming cache `order-101→B data`; Alice accesses `A/order-101` and receives B's data. Test both Bob→Alice and Alice→Bob with tenant-partitioned caches and pre-read authorization.

### J. Alice enqueues B export while HTTP returns 202

The API checks tenant A in the controller yet the queue payload takes `tenant=B` from JSON. The worker generates B's export. Inspect queue payloads, worker outputs, object storage, and download authorization, not just 202.

### K. Worker reuses A's context when processing B

A worker thread runs export A then B; a session-level DB tenant setting was not cleared. B's export includes A rows. Use transaction-local binding, cleanup, and thread-reuse tests.

### L. App DB role holds `BYPASSRLS`

The app runs as a PostgreSQL user with `BYPASSRLS`; one raw SQL path missing a tenant predicate reads B. Test using production-like roles, verifying DB grants, RLS policies, and all read/write paths.

### M. B membership revoked while Redis retains Manager role

A security admin removes Dave from B; membership cache TTL is 30 seconds left. A `DELETE` in B succeeds using the stale role. Define revocation SLOs, invalidation/event fencing, or fresh DB authorization on sensitive operations.

### N. Token A revoked between AS and RS

The AS marks the token inactive after revocation, yet the RS retains a positive introspection cache. Test rejection after hard TTL/event propagation; never extend cached tokens beyond `exp`.

### O. AS introspection timeout

Alice sends a fresh uncached token during an AS timeout. The RS must not accept the token just because its prefix reads tenant A. Fail closed; assert error category and zero business side effects.

### P. Different issuer shares the same subject

Partner AS issues `sub=user-42`; Commerce AS also has Alice `sub=user-42`. A membership cache keyed by subject alone grants the Partner user tenant A permissions. Keys must include the trusted issuer.

### Q. Service-only token treated as admin of every tenant

`orders-service` uses a Client Credentials token with `aud=Inventory`. Inventory must not grant access across every tenant simply because it is an internal client. Test approved per-tenant workload grants and `client_id` allowlists.

### R. Tenant switching across multiple browser tabs

Tab 1 in A, Tab 2 in B. When switching tabs, the UI's selected tenant/cached dashboard must not cause Tab 1 to send B's token wrongly or serve B data from A's local cache. The server remains the authorization authority.

### S. GraphQL nested resolver omits tenant predicate

REST order endpoints check tenant, while GraphQL `order.customer.invoices` queries DB by customer ID without tenant. Test nested queries, aliases, fragments, and batching — not only root resolvers.

### T. Signed URL continues opening B's file

The API rejects Alice's export request for B, yet a file service returns a cached signed URL for B from an earlier run. Test signed URLs with ownership checks, short lifetimes, exact storage scopes, and zero leakage in A's logs/responses.

### U. Cross-tenant support access abused

A support agent receives 15-minute read-only access to tenant B, yet code checks only `ROLE_SUPPORT` and permits deleting B orders. Test action narrowing, ticket/approval binding, expiration, revocation, and auditing.

### V. RLS transaction-local setting leaks on exception

Transaction A fails and returns its connection to the pool; Transaction B reuses it and reads A. Test rollbacks, timeouts, cancellations, and `SET LOCAL` semantics, not just the happy path.

### 21.2. Lessons from the case study

| Surface | Typical flaw | Mandatory test |
| --- | --- | --- |
| Token/AS | `active:true` treated as permission across all tenants | Tenant binding/membership |
| Scope/role | Global `ROLE_MANAGER` | Cross-tenant role matrix |
| Request parsing | Header/body overrides tenant | Spoofing/mass assignment |
| Controller/service | Skipped method authorization | MockMvc + proxy integration |
| Repository/SQL | Missing tenant predicates/joins | DB integration with collisions |
| RLS/pool | `BYPASSRLS`/session context leakage | Testcontainers with production-like role |
| Cache | Keys on object ID or subject alone | Warm cross-tenant cache tests |
| Revocation | Stale positive principals/roles | TTL/invalidation/SLO tests |
| Async/jobs | Queue job runs on wrong tenant | Verify job/result/storage |
| Gateway/service calls | Cross-resource/token forwarding | Audience + tenant checks |
| Files/logs | Signed URLs, PII leakage | Security/privacy side-effect checks |

**No single "controller tenant check" covers every path.** Tenant isolation is an end-to-end invariant that must be automatically verified at each boundary.

## 22. Comprehensive tenant isolation test matrix

This is a **security acceptance matrix**. Every expected denial must additionally verify zero data from another tenant in responses, zero DB mutations, zero queue/file side effects, and zero leaked token metadata.

| ID | Surface | Test case | Expected |
| --- | --- | --- | --- |
| T01 | Positive | Alice A → GET permitted order A | 200 + exact A data |
| T02 | Positive | Bob B → GET permitted order B | 200 + exact B data |
| T03 | BOLA | Alice A → GET order B | Deny/no B data |
| T04 | BOLA | Bob B → GET order A | Deny/no A data |
| T05 | Path tenant | Alice A, `/tenants/B/...` | Deny |
| T06 | Query tenant | Alice A, `?tenantId=B` | Deny/ignore per contract |
| T07 | Header tenant | Alice A, `X-Tenant-ID:B` | No privilege change |
| T08 | Cookie tenant | Alice A, `selectedTenant=B` | No privilege change |
| T09 | Body tenant | Alice POST /tenants/A, body B | No B insert |
| T10 | Patch tenant | Alice PATCH object A `tenantId=B` | No reassignment |
| T11 | Delete | Alice DELETE order B | B unchanged |
| T12 | Batch | A submits [A-object,B-object] | B untouched |
| T13 | Same local ID | A/order-101 and B/order-101 | Correct data |
| T14 | List | A GET /tenants/A/orders | Every row A |
| T15 | Count | A list pagination count | B excluded |
| T16 | Aggregate | A dashboard totals | B excluded |
| T17 | Search | A autocomplete | No B suggestions |
| T18 | Cursor | A supplies B's pagination cursor | Deny |
| T19 | Sort/filter | A crafts nested filter for B | No B data |
| T20 | Join | Same customer ID A/B | No B customer in A |
| T21 | GraphQL | A queries B order ID | No B data |
| T22 | GraphQL nested | A `order.customer.invoices` | No B rows |
| T23 | GraphQL batch | Mixed A/B aliases | No B fields |
| T24 | Attachment | A requests B attachment | Deny |
| T25 | Signed URL | A obtains B file link | No B download |
| T26 | Export | A attempts B export | No B job |
| T27 | Job status | A guesses B job ID | No B metadata |
| T28 | Job result | A downloads B result | No B file |
| T29 | WebSocket | A subscribes to B channel | No B events |
| T30 | Webhook | A configures B destination | No B data sent |
| T31 | Event | A event body says tenant=B | Authoritative A |
| T32 | Consumer | Job A processed after B | Context isolation |
| T33 | DLQ/retry | Retry drops tenant metadata | No cross-tenant mutation |
| T34 | DB SELECT | Context A reads B | No B result |
| T35 | DB INSERT | Context A inserts B row | RLS deny |
| T36 | DB UPDATE | Context A moves A→B | RLS deny |
| T37 | DB DELETE | Context A deletes B row | No B mutation |
| T38 | DB join | A joins B customer | No B join |
| T39 | DB no context | Missing authorized tenant | No data/error |
| T40 | Pool reuse | A then B on same connection | No A context leak |
| T41 | Pool rollback | A throws then B | No A context leak |
| T42 | RLS privilege | App role has BYPASSRLS | Fail config test |
| T43 | ORM bulk | Native update lacks tenant | Caught by test |
| T44 | Identity | Same subject across issuers | Roles not merged |
| T45 | Client | Unknown service client | No tenant entitlement |
| T46 | User/service | M2M treated as user | Deny user-only |
| T47 | Scope | A token lacks orders.read | Deny read |
| T48 | Scope | A token lacks orders.write | Deny mutation |
| T49 | Audience | Payments token at Orders | 401 token-level |
| T50 | Issuer | Staging token at production | Reject |
| T51 | Active | AS `active:false` | No principal |
| T52 | Active type | `"active":"true"` | Reject |
| T53 | Exp | Expired token | Reject |
| T54 | Nbf | Token not yet active | Reject |
| T55 | Tenant claim | Missing tenant in bound model | Deny |
| T56 | Tenant claim | Number/Object instead of String | Deny |
| T57 | Tenant string | Prefix/case/lookalike | No unintended equality |
| T58 | Role | Manager B writes A | Deny |
| T59 | Role | Viewer A writes A | Deny |
| T60 | Role substring | `NOT_ADMIN` | No admin authority |
| T61 | Membership | Removed from B | Deny within SLO |
| T62 | Membership | Membership source unavailable | Fail closed |
| T63 | Revocation | AS revokes T1 | Deny within SLO |
| T64 | Revocation race | In-flight positive after invalidate | No resurrection |
| T65 | Cache key | A/B same order ID | No wrong-tenant hit |
| T66 | Principal cache | Same sub across issuers | No wrong-issuer hit |
| T67 | Role cache | Manager B cached, request A | No role reuse |
| T68 | Cache expiry | Past hard TTL | No stale allow |
| T69 | Cache warm | B warms then A | A data only |
| T70 | Cache outage | Redis down | No fail open |
| T71 | AS outage | New token, AS timeout | No principal |
| T72 | AS caller auth | Upstream HTTP 401 | Not falsely revoked |
| T73 | Gateway | Direct backend access | Protected |
| T74 | Gateway | Spoofed `X-Authenticated` | Deny |
| T75 | Gateway | Wrong backend route | Per-RS checks deny |
| T76 | Service call | Orders token forwarded to Payments | Wrong aud deny |
| T77 | Workload | Service allowed only for A tries B | Deny |
| T78 | Exchange | Delegated token A used at B | Deny |
| T79 | DPoP | Bound token without proof | Deny |
| T80 | mTLS | Bound token wrong cert | Deny |
| T81 | Support | Read-only grant tries delete | Deny |
| T82 | Support | Expired approval | Deny |
| T83 | Audit | Cross-tenant denial | No token leak |
| T84 | Side effect | Denied action emits queue event | Test fails |
| T85 | Concurrent | Interleaved A/B on same threads | No context leak |
| T86 | Deploy | Mixed policy versions | No privilege widening |
| T87 | Restore | Old membership snapshot | Resync/fencing |
| T88 | Multi-region | AS replication lag | Bounded by SLO |
| T89 | Privacy | Error exposes B email/existence | Test fails |
| T90 | Positive controls | A/A and B/B valid requests | Succeed as permitted |

### 22.1. Prioritized test tiers

Every PR touching security/tenant/data layers needs at least: positive A→A and B→B; cross-tenant A→B/B→A for GET/mutations; duplicate local IDs across lists/counts/joins; wrong audience/revoked/missing scope; Viewer A/Manager B; spoofed path/header/body; warm-cache collision; and zero side effects.

Nightly/security pipelines execute Testcontainers/RLS/concurrency/revocation/failover suites. Never let security acceptance boil down to mocked unit tests alone.

### 22.2. When does a test fail?

Not only an erroneous HTTP 200; a case fails if:

~~~text
response contains any B object or aggregated metadata
database B changed
queue/event for B emitted
file URL for B issued
wrong tenant cached principal reused
raw token/user sensitive data leaked
authorization denied after side effect committed
~~~

Security audit events may log denials per policy yet must never reveal subject/tenant metadata to an unauthorized caller.

## 23. Observability: how do we know isolation holds?

A pre-release test suite is not enough; production needs signals of cross-tenant attempts/misconfigurations without **turning logs into a data leak channel**.

### 23.1. Structured audit event

~~~json
{
  "event": "tenant_authorization_decision",
  "resource_server": "orders-api",
  "trusted_issuer_id": "commerce-as",
  "decision": "DENY",
  "reason_code": "TENANT_MEMBERSHIP_MISSING",
  "action": "orders.read",
  "policy_version": "orders-tenant-policy-v4",
  "request_id": "req-88"
}
~~~

This is an illustrative example. If audits require the verified subject/target tenant, log them to a **secure audit pipeline** with dedicated IAM, retention, and purpose limitation. Never use user/tenant IDs as high-cardinality metric labels.

### 23.2. Never log raw credentials

~~~text
Authorization: Bearer ot_live_token
Authorization: Basic rs-client:secret
POST /introspect body=token=ot_live_token
principal.getAttributes() => sub/email/roles/tenant data
raw DPoP proof
~~~

Logs can originate from API gateways, reverse proxies, APMs, exception handlers, and queue consumers; test redaction **end-to-end**.

### 23.3. Suggested metrics

| Metric | Purpose |
| --- | --- |
| `tenant_authz_decisions_total{service,result,reason}` | Allow/deny categories |
| `tenant_mismatch_total{service,route}` | Cross-tenant spoofing attempts |
| `tenant_membership_lookup_errors_total{service}` | Membership source failures |
| `tenant_membership_cache_hit_total{service,result}` | Cache behavior |
| `token_introspection_results_total{service,result}` | Active/inactive/upstream |
| `introspection_upstream_status_total{service,status}` | AS 401/403/5xx |
| `tenant_acl_latency_seconds{service,action}` | Policy check latency |
| `cross_tenant_mutation_prevented_total{service}` | Blocked mutations |
| `revocation_visibility_lag_seconds{service}` | Revocation SLO |
| `tenant_cache_context_mismatch_total{service}` | Cache partition bugs |
| `rls_policy_denials_total{service}` | DB denials when safely instrumented |
| `tenant_job_context_errors_total{worker}` | Job tenant mismatches |

These are suggested names, not emitted automatically in full by Spring/PostgreSQL. Labels should use service/reason categories, never tokens, subjects, tenants, or order IDs.

### 23.4. Rising 403s do not prove security

A spike in 403s can reflect attacker probing, a working policy fix, an AS/membership DB outage, or a regressed role mapper. Correlate against **positive synthetic transactions**, AS health, membership source health, and security telemetry.

### 23.5. Synthetic canaries

~~~text
canary A -> own authorized object: succeed
canary A -> B object: deny
canary B -> own authorized object: succeed
canary B -> A object: deny
~~~

Run strictly using synthetic accounts/tokens/test tenants in controlled environments; never probe real tenant data for evidence without authorization.

## 24. Incident runbook and CI quality gates

### 24.1. When cross-tenant leakage is suspected

~~~text
1. Identify endpoint, affected service/tenant, timeline and request IDs.
2. Contain unsafe route/job/cache path under incident policy.
3. Capture sanitized authn/authz evidence (never raw token).
4. Check issuer, audience, scope and subject/client context.
5. Compare requested tenant with authoritative resource tenant.
6. Inspect service/repository SQL, RLS grants and DB connection.
7. Inspect cache partitions, policy generation and stale loads.
8. Inspect async jobs, queues, files, webhooks and signed URLs.
9. Revoke affected tokens/grants; invalidate authorization cache.
10. Fix rule/predicate and add reproducible negative test.
11. Roll out with positive controls, canaries and SLO monitoring.
12. Complete impact assessment and required notifications.
~~~

Never mitigate by disabling tenant validators or granting global `ROLE_ADMIN`. If a feature must be turned off to protect data, follow the incident process and enforce a fail-closed policy.

### 24.2. Blast radius by bug type

| Bug | Potentially impacted scope |
| --- | --- |
| Cache key uses only `orderId` | Every tenant sharing a colliding local ID |
| Membership key uses only `sub` | Every issuer with colliding subjects |
| Omitted tenant predicate in raw SQL | Every tenant readable by the query |
| App DB role `BYPASSRLS` | Every query missing an app filter |
| Queue payload reads tenant from JSON body | Impacted workers/exports/jobs |
| Global `ROLE_ADMIN` from any tenant | Routes checking global authorities |

Investigations must evaluate **bug classes and blast radius**, not solely the single A/B order reported.

### 24.3. Quality gates by scope of change

| Change | Required tests |
| --- | --- |
| Controller DTO/path selection | Spoofing, mass assignment, BOLA |
| `SecurityFilterChain`/introspector | Wrong issuer/aud/active/time/scope, mock AS |
| `TenantGuard`/role mapper | A/B roles, property-based cases |
| Repository/SQL | Real DB RLS, count/join/bulk |
| Cache TTL/keys | Warm A/B, expiry, revocation races |
| Worker/exports | Queue payload, retries, storage/output |
| Gateway | Direct backend, spoofed headers, downstream audience |
| AS tenant switch/refresh | Issuance, membership removal, revoked grants |
| DB connection/pool | Reuse after commit/rollback/error |
| Multi-region/deploy | Mixed versions, AS replication, restore |

### 24.4. Test fixtures and cleanup

- Use synthetic tenants, identities, and credentials — never real secrets.
- Seed symmetric twin tenants with duplicate local IDs.
- Clear caches/events between tests except tests intentionally warming caches.
- Freeze the test `Clock` for expiry, revocation, and race tests.
- Reset DB pools/transactions/session tenant settings.
- Never dump tokens/PII into CI artifacts, logs, or fixtures.
- For RLS, run Testcontainers with production-like migrations/roles.

### 24.5. PASS requires both safety and valid functionality

~~~text
Positive A/A and B/B controls pass.
Negative A/B and B/A denied.
No cross-tenant read, aggregate or side effect.
AS/token failures do not become allow-all.
Membership changes effective within policy/SLO.
Cache/DB context isolated under concurrency.
Gateway/jobs/downloads preserve isolation.
Logs/metrics do not leak credentials.
~~~

**Seeing HTTP 403/404 alone is insufficient**, especially if a denial was accompanied by an emitted event, issued signed URL, or committed DB write.

## 25. Production checklist: testing tenant isolation in an opaque-token RS

### 25.1. AS, tokens, and trust contracts

1. **Issuer:** Does the RS trust a fixed issuer/AS rather than accepting arbitrary issuers from tokens/headers?
2. **Introspection:** Does `OpaqueTokenIntrospector` genuinely call the trusted AS over TLS with caller auth?
3. **Active:** Does HTTP 200 with `active:false` produce zero principal?
4. **Schema:** Are non-Boolean/String `active` values rejected rather than treated as `true`?
5. **Audience:** Is a Payments token rejected by Orders even from the same issuer?
6. **Expiration:** Are `exp/nbf` parsed accurately and expired tokens rejected?
7. **Scope:** Does `orders.read` stay distinct from `orders.write/delete`?
8. **Client ID:** Is token `client_id` kept distinct from the RS introspection client identity?
9. **Subject namespace:** Are `(issuer,subject)` kept separated across issuers?
10. **Tenant contract:** Do AS/RS agree clearly on token-bound vs. dynamic-membership without mixing them?
11. **Tenant claim:** If bound, is AS-provided `tenant_id` trusted and strictly validated?
12. **Missing tenant:** Do missing claims/memberships fail closed without falling back to a default tenant?
13. **Service tokens:** Are Client Credentials tokens prevented from impersonating users across all tenants?
14. **Proof:** Do DPoP/mTLS sender-constrained tokens run per-request proof checks when applicable?

### 25.2. HTTP requests and business authorization

15. **Path:** Is token A blocked from accessing `/tenants/B/...`?
16. **Query:** Can callers not switch tenants via `?tenantId=B`?
17. **Header:** Do `X-Tenant-ID`, `X-Roles`, `X-Authenticated` grant zero privilege?
18. **Cookie:** Does UI/session `selectedTenant` fail to alter trusted token/ACL context?
19. **Body:** Does POST body `tenantId=B` create zero B rows?
20. **PATCH:** Is tenant ownership immutable against mass assignment?
21. **DELETE:** Are zero B rows deleted before tenant validation?
22. **Batch:** Do mixed A/B IDs neither read nor mutate B?
23. **Search:** Are autocomplete, facets, totals, counts, and cursors tenant-scoped?
24. **GraphQL:** Are nested resolvers/aliases/batches covered by tenant guards?
25. **WebSocket:** Is A blocked from subscribing to B events/channels?
26. **Files:** Are zero B attachments/signed download URLs issued to A?
27. **ACL:** Within the same tenant, are wrong owner/role attempts still denied?
28. **Role mapping:** Is Manager B prevented from becoming global Manager A?
29. **Support:** Does temporary cross-tenant support enforce separate scope/action/time/approval/audit?
30. **No side effects:** Do denied requests leave zero queue events, files, payments/refunds, or DB mutations?

### 25.3. Repositories, DB, and RLS

31. **Tenant predicate:** Do get/list/update/delete include `tenant_id` or a DB-enforced equivalent?
32. **Join:** Do foreign keys/joins include tenant identifiers where local IDs can collide?
33. **Count:** Do pagination counts/search aggregations enforce tenant predicates?
34. **RLS:** Are database RLS `USING` and `WITH CHECK` policies verified on real PostgreSQL?
35. **DB role:** Does the app role lack superuser/BYPASSRLS privileges outside policy?
36. **No context:** Does missing DB tenant context default to deny/zero rows?
37. **Pool reuse:** Is `app.tenant_id` completely prevented from leaking across pooled connections?
38. **Rollback:** Do exceptions/timeouts/cancellations still clear context?
39. **Bulk/native SQL:** Are reporting, ORM native queries, and migrations free of bypasses?
40. **Atomicity:** Does TOCTOU protection prevent updating rows after ownership changes?
41. **Fixtures:** Are duplicate A/B local IDs seeded to expose queries missing tenant?

### 25.4. Caching, revocation, and dynamic authorization

42. **Introspection cache:** Are positive entries cached only post-validation with hard TTL ≤ `exp`?
43. **Cache key:** Does the key contain issuer/RS caller/audience/policy context and HMAC token fingerprint?
44. **Membership cache:** Does the key include `issuer+subject+tenant`, not `sub` alone?
45. **Business cache:** Does the key include `authorized tenant+object`, not object ID alone?
46. **HTTP cache:** Are CDN/shared caches prevented from returning A's response to B?
47. **Revocation:** Are revoked tokens rejected within SLO/cache bounds?
48. **Role removal:** Does membership removal have matching expiry/invalidation?
49. **Event race:** Are late positive loads stopped from resurrecting revoked roles/tokens?
50. **Fail closed:** Do AS/membership cache/DB outages fail closed without inventing tenant access?
51. **Policy version:** Do rolling deployments/shared caches avoid applying v1 permissions against v2 policy?
52. **Restore:** Does region restoration avoid indefinitely restoring stale admin rights?

### 25.5. Gateways, services, and async

53. **Gateway:** Does direct backend access still enforce security per the trust contract?
54. **Header assertions:** Are plain client-controlled identity headers distrusted?
55. **Downstream audience:** Are Orders tokens barred from direct forwarding to Payments?
56. **Tenant delegation:** Do token exchange/workload grants preserve policy-aligned tenant scope?
57. **Queue:** Do job tenant IDs originate from authorized context rather than request body alone?
58. **Worker:** Are reused threads/connection pools clean of previous job tenants?
59. **Job results:** Is A blocked from checking status/downloading B's export by guessing job ID?
60. **Object storage:** Are paths/keys/buckets/signed URLs scoped to the exact tenant?
61. **Events:** Do retries/DLQs/webhooks retain exact tenant context and publisher auth?

### 25.6. Tests and operations

62. **Positive controls:** Do valid Alice/A and Bob/B requests succeed?
63. **Negative controls:** Are A/B and B/A denied across GET and mutations?
64. **HTTP integration:** Does MockMvc exercise the real `SecurityFilterChain`/Method Security?
65. **AS contract tests:** Are HTTP AS mocks tested for `active:false`, wrong audience, and errors?
66. **RLS integration:** Does Testcontainers PostgreSQL run with a realistic app DB role?
67. **Concurrency:** Are interleaved A/B and context-leak tests in place?
68. **Property-based:** Do tenant-swap/invariant checks run against an independent oracle?
69. **Cache tests:** Are warm A/B, identical object ID, and stale/invalidation races covered?
70. **Revocation tests:** Are membership revocation, token revocation, and refresh/tenant switch tested?
71. **Async tests:** Are flows tested end-to-end from HTTP 202 to worker output, DB, and signed URLs?
72. **No leakage:** Are error metadata, logs, search totals, and metrics verified free of B data?
73. **Monitoring:** Are tenant mismatches, authz deny categories, AS status, and revocation lag tracked?
74. **Incident:** Is there a runbook for containment, credential rotation, cache invalidation, and impact assessment?
75. **Release gate:** Do security tests fail if a tenant predicate/guard/audience check is removed?

### 25.7. Maturity assessment levels

| Level | Evidence |
| --- | --- |
| **Insufficient** | Only checks active access token and one controller returning 403 |
| **Basic** | Covers A/A, B/B, A/B, B/A on detail + writes, checking scope/tenant |
| **Good** | Covers full HTTP chain, queries/counts/joins/RLS, caches, and async side effects |
| **Strong** | Covers concurrency, property tests, revocation SLOs, multi-region, and mutation testing |
| **Production-ready** | Covers monitoring, alerts, incident runbook, policy versions, and safe rollbacks |

These levels are merely a pedagogical structuring of learning criteria, not a certification framework.

## 26. Conclusion: testing isolation via end-to-end invariants

In a multi-tenant SaaS, a **successfully verified opaque access token only answers "who is the caller and which API is this token valid for?"** It does not answer **"is the caller authorized to perform this action on tenant B's data?"**

A credible testing strategy must demonstrate:

1. **Authoritative identity origin:** AS introspection, issuer/audience/exp/scope, and tenant claim/membership all originate from the trust contract, never raw token strings or request headers.
2. **Roles scoped per tenant:** Manager in B never escalates privileges in A; multi-tenant users hold distinct roles per target.
3. **Every data path filters properly:** detail, list, count, joins, updates/deletes, GraphQL, files, and background jobs.
4. **DB/RLS as defense-in-depth:** the app sets only authorized tenant context; pools/threads never leak between A and B.
5. **Caches never share across trust bounds:** principal, membership, object, and authorization caches use dedicated keys/contexts/TTLs.
6. **Privilege revocation must be tested:** revoked tokens, membership removal, role changes, AS replication, and in-flight stale loads.
7. **Zero side effects after deny:** returning a 403 alongside an emitted queue event or DB mutation is still a security failure.
8. **Positive controls always accompany negative tests:** confirm valid A/A and B/B succeed, then confirm A/B and B/A fail.
9. **Operations continuously defend isolation:** CI gates, regressions, metrics, canaries, and incident runbooks must span the tenant boundary.

Final acceptance flow:

~~~text
HTTP/async request + opaque access token
    -> trusted AS introspection / valid cached decision
    -> active + issuer + audience + expiry checks
    -> verified subject/client identity
    -> requested target tenant (untrusted until authorized)
    -> token-bound tenant / trusted membership lookup
    -> action scope + tenant role + resource ownership ACL
    -> tenant-aware DB / RLS + cache / job partition
    -> allow only the requested authorized operation
    -> sanitized audit and no cross-tenant side effects
~~~

**The gold standard of an isolation test is a demonstrable counterexample:** when replacing tenant A with B in path, body, object ID, cache key, or job context, the system must deny or return only authorized data, **never accidentally carrying privilege across tenants**.

## Standards and References

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, scope, issuer/audience, caller authorization, and caching caveats.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): OAuth roles, access tokens, scopes, and grants.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): `invalid_token` / `insufficient_scope` handling and Bearer credential safety.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation and grant/token lifecycle.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): resource/audience binding across APIs.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): downstream delegated tokens, subject/actor/audience/scope policies.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): certificate-bound token verification.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender proof and replay protection.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): token theft, resource restrictions, and defense-in-depth.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): `OpaqueTokenIntrospector`, scope mapping, and customizations.
- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): `@EnableMethodSecurity`, `@PreAuthorize`, proxy semantics.
- [Spring Security — Testing](https://docs.spring.io/spring-security/reference/servlet/test/index.html): testing authentication/authorization with Spring Security.
- [Spring Security — Authorization Architecture](https://docs.spring.io/spring-security/reference/servlet/authorization/architecture.html): `GrantedAuthority`, method/route authorization.
- [PostgreSQL — Row Security Policies](https://www.postgresql.org/docs/current/ddl-rowsecurity.html): `USING`, `WITH CHECK`, `FORCE RLS`, role bypass.
- [PostgreSQL — Session Configuration Functions](https://www.postgresql.org/docs/current/functions-admin.html): `current_setting`, `set_config`, and transaction-local behavior.
- [Testcontainers — PostgreSQL Module](https://java.testcontainers.org/modules/databases/postgres/): containerized integration testing with PostgreSQL.
- [OWASP API Security — API1:2023 Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/): IDOR/BOLA risks and per-object authorization.
- [OWASP API Security — API5:2023 Broken Function Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa5-broken-function-level-authorization/): role/action permission boundaries.

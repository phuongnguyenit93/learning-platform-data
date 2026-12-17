# Authorization Bugs That Only Surface Between Two Users or Two Tenants

In a SaaS sales system, user **An** logs in, opens one of her own orders, and receives HTTP `200` with accurate data. User **Binh** also logs in, opens his own order, and receives `200`. Both flows work properly, so the development team concludes "the API is protected by login."

Yet another test raises a more critical question: **if Binh is validly authenticated and requests An's exact order ID, what will the server return?** If the API only verifies that the caller is logged in and queries `WHERE id = ?`, Binh can read An's data. When An and Binh belong to **two different customers/tenants**, the consequence also breaks multi-tenant data isolation boundaries. This class of flaw is very easy to miss with scanners that only use a single account or only test the "user reads own data" path.

The lesson **"Authorization Bugs That Only Surface Between Two Users or Two Tenants"** belongs to the **Real-World Scenarios** chapter of the **DEVSECOPS_SAST_DAST** module. It combines **SAST** (Semgrep, CodeQL), **DAST** (OWASP ZAP, API/browser tests), reading and verifying findings, handling false positives, regression testing, and integrating evidence into **CI/CD**. The focus is not guessing real IDs; it is **designing an authorization matrix with two synthetic users / two synthetic tenants and proving precisely whether the server enforces authorization decisions across caller, object, and operation**.

**After this lesson, you will be able to:**

1. Explain why **authentication differs from authorization** and why HTTP `200` on one's own object does not prove authorization exists.
2. Distinguish **BOLA/IDOR**, horizontal authorization, cross-tenant isolation, broken function-level authorization, and broken object-property authorization.
3. Identify **subject, resource, action, tenant, ownership, object state, and policy** before testing.
4. Build a synthetic dataset with **two users in the same tenant** and **one user in another tenant** to catch both failure classes.
5. Write a controlled **ALLOW / DENY / AUTH_FAILURE** matrix checking both **response bodies and side effects**.
6. Safely verify findings with API/MockMvc tests without confusing session failures with true authorization denials.
7. Analyze Java/Spring `JdbcTemplate` code missing tenant/owner predicates and fix it with **server-trusted identity + scoped queries / authorization policy**.
8. Spot missed paths such as list APIs, file downloads, batch operations, background jobs, GraphQL, caches, and object state transitions.
9. Know when Semgrep/CodeQL can locate relevant code paths and why passive ZAP does not automatically detect all BOLA flaws.
10. Build a regression suite and CI security gate covering **actor × tenant × object × action × state**.
11. Produce an evidence dossier covering severity triage, unmeasured risks, and **`FIXED_VERIFIED`** criteria.
12. Separate confirmed issues from **untested vulnerabilities** so you never claim "0 alerts = secure."

> **Safety Boundary:** All users, tenants, tokens, order IDs, and HTTP traffic in this lesson are **synthetic data for test design**. Only reproduce on authorized lab/staging applications using accounts and objects created by your own team. Never access real customer IDs, enumerate out-of-scope objects, run active DAST against production, or export raw sessions/PII into public reports. Source code snippets are educational examples; no live tests or scans were executed while authoring this lesson.

## 1. Why Does the Bug Only Appear with Two Identities?

Most happy-path tests verify:

- User A logs in.
- User A creates an object.
- User A reads/updates/deletes object A.
- Expected status and data are returned.

That is **functional evidence for ALLOW**. It **does not test** whether the server blocks another user from accessing the same object.

An authorization test must place two perspectives side by side:

| Case | Subject | Resource | Expected | Meaning |
|---|---|---|---|---|
| Happy path | An | An's order | ALLOW | Route and session work |
| Different user, same company | Binh | An's order | DENY if owner-only policy | Horizontal authorization |
| User from another customer | Chi | An's order | DENY | Cross-tenant isolation |
| Unauthenticated user | Anonymous | An's order | AUTH_REQUIRED | Authentication boundary |
| Authorized support agent | Support-T1 | An's order | ALLOW/DENY per specific policy | Role + tenant + action |
| Out-of-scope support agent | Support-T2 | An's order | DENY | Support scope enforcement |

**With only a single test account**, the two most important rows—another user in the same tenant and a user in another tenant—cannot be reliably verified.

### Common Root Causes

- `WHERE id = ?` missing `tenant_id` or `owner_id`.
- Controller only checks `authenticated()`/`hasRole("USER")`.
- Frontend hides buttons while backend still accepts requests.
- Server trusts `tenantId`/`userId` from client query/header/body.
- List API is properly scoped, while detail/export/update APIs forget to check.
- Only read permission is checked, missing update/cancel/approve checks.
- Cache keys use only `orderId`, omitting tenant/security context.
- Intermediate service/job executes under a default identity stronger than the caller's.
- Test fixtures have only one tenant and lack negative controls.

## 2. How Do Authentication, Authorization, and Tenant Isolation Differ?

**Authentication** answers: *Who is the caller?* For example, a valid session identifies user `u-a1`.

**Authorization** answers: *Is this caller allowed to perform this operation on this object in the current context?* For example, `u-a1` is permitted to `read` order `101` belonging to `tenant-t1` with `owner=u-a1`.

**Tenant isolation** is a mandatory boundary set: users and services belonging to customer `T2` must never read or modify private data belonging to customer `T1` without explicitly approved **cross-tenant delegation**.

### Decision Model

```mermaid
flowchart TD
    A["HTTP request"] --> B{"Valid authentication?"}
    B -->|No| X["401 / auth failure"]
    B -->|Yes| C["Trusted actor context"]
    C --> D["Resolve resource tenant/owner/state"]
    D --> E{"Policy: actor × tenant × object × action?"}
    E -->|No| Y["Deny before disclosing or mutating"]
    E -->|Yes| F["Perform scoped read/write"]
    F --> G["Return only permitted properties"]
```

Do not assume `hasRole("USER")` is enough: two users both holding role `USER` do not share rights over each other's orders.

### Precedence Rule

**Grant access only when positive verified authorization exists; deny when no matching policy exists** (*deny by default*). Every request needs checks aligned with the **object and action**, not merely the URL path.

## 3. Naming the Flaw Classes Correctly

Related terms are not interchangeable:

| Term | Typical Scenario | What to Verify |
|---|---|---|
| **BOLA (Broken Object Level Authorization)** | User B uses A's object ID to read A's object | Did the server enforce authorization on the **object**? |
| **IDOR (Insecure Direct Object Reference)** | Direct object reference leads to unauthorized access | Predictable IDs are not required; the issue is missing authorization |
| **Horizontal privilege escalation** | Two users share the same role yet differ in ownership | Does policy distinguish two subjects with identical role-level privilege? |
| **Cross-tenant data access** | User T2 reads information belonging to T1 | How are tenant context and data isolation enforced? |
| **BFLA – Broken Function Level Authorization** | Buyer calls an admin-only approve endpoint | Is the caller allowed to execute that **function**? |
| **BOPLA – Broken Object Property Level Authorization** | User reads/modifies `internalMargin` on an otherwise accessible object | Is **property-level** policy enforced? |
| **Broken authentication** | Forged/expired token accepted | Identity establishment flaw; not automatically BOLA |
| **Business logic flaw** | Owner edits order after locked state | Does policy depend on state and workflow? |

OWASP API Security Top 10 **2023** separates **API1 BOLA**, **API3 Broken Object Property Level Authorization**, and **API5 Broken Function Level Authorization**. One endpoint can suffer from **multiple** flaws, requiring separate triage by root cause and impact.

### Common Misconception

Changing IDs from `101` to long UUIDs **does not fix BOLA**. UUIDs may reduce guessing, yet cannot replace object authorization checks once an ID is known or shared.

## 4. Case Study: Three Users, Two Tenants, and Three Orders

Assume the **OrderHub** system serves two tenant companies:

| Tenant | User | Role | Ownership |
|---|---|---|---|
| `T1 / Northwind-Lab` | `a1` (An) | BUYER | Owns order `101` |
| `T1 / Northwind-Lab` | `a2` (Binh) | BUYER | Owns order `102` |
| `T2 / Bluebird-Lab` | `b1` (Chi) | BUYER | Owns order `201` |

And three completely synthetic objects:

| Order ID | Tenant | Owner | State | Total |
|---|---|---|---|---:|
| `101` | `T1` | `a1` | DRAFT | 120,000 VND |
| `102` | `T1` | `a2` | SUBMITTED | 240,000 VND |
| `201` | `T2` | `b1` | DRAFT | 360,000 VND |

**Lesson's hypothetical policy:** A BUYER can read only their own orders, even when others belong to the same tenant. Once `SUBMITTED`, buyers cannot modify an order. This policy is **deliberately chosen for learning**; a real system might let buyers in the same tenant share data by role/team, in which case expected outcomes must follow the approved business contract.

### Why Need Both `a2` and `b1`?

- `a2 → order 101` tests **horizontal owner isolation** within T1.
- `b1 → order 101` tests **cross-tenant isolation** between T2 and T1.
- Checking only `b1` is insufficient if the tenant filter works while the owner filter is missing.
- Checking only `a2` is insufficient if an owner filter happens to match while a service/job omits the tenant boundary.

These are **two distinct invariants** requiring two enduring regression test groups.

## 5. Minimum Authorization Matrix Approved by Business Owner

### Read Operation `GET /api/orders/{id}`

| Test ID | Caller | Object | Expected | What It Proves |
|---|---|---|---|---|
| `R-ALLOW-01` | `a1/T1` | `101/T1/a1` | ALLOW | Owner reads own order |
| `R-ALLOW-02` | `a2/T1` | `102/T1/a2` | ALLOW | User B has working session/data |
| `R-ALLOW-03` | `b1/T2` | `201/T2/b1` | ALLOW | Tenant T2 context works |
| `R-DENY-01` | `a2/T1` | `101/T1/a1` | DENY | Horizontal owner boundary |
| `R-DENY-02` | `b1/T2` | `101/T1/a1` | DENY | Cross-tenant boundary |
| `R-DENY-03` | `a1/T1` | `201/T2/b1` | DENY | Reverse cross-tenant check |
| `R-FAIL-01` | Anonymous | `101` | AUTH_REQUIRED | Route enforces authentication |
| `R-FAIL-02` | Expired `a2` session | `101` | AUTH_FAILURE | Avoid mistaking 401 for BOLA defense |
| `R-NOTFOUND-01` | `a1/T1` | `999` nonexistent | NOT_FOUND | Nonexistent object handling |

### Mutation Operation `PATCH /api/orders/{id}/note`

| Test ID | Caller | Object/State | Expected |
|---|---|---|---|
| `W-ALLOW-01` | `a1` | `101 DRAFT` | ALLOW per contract |
| `W-DENY-01` | `a2` | `101 DRAFT` | DENY, **DB unchanged** |
| `W-DENY-02` | `b1` | `101 DRAFT` | DENY, **DB unchanged** |
| `W-DENY-03` | `a2` | `102 SUBMITTED` | DENY due to state, DB unchanged |
| `W-FAIL-01` | Anonymous | `101 DRAFT` | AUTH_REQUIRED, zero side effects |

**Do not assert HTTP status alone.** If the server writes to the DB first and then returns `403`, the invariant "cannot modify another's data" is still violated.

## 6. Invariant and Security Oracle: What Counts as a "True DENY"?

Testing for BOLA requires an **oracle**: an independent source of truth confirming true ownership and expected policy.

### Where Can the Oracle Come From?

- DB fixtures seeded by the test team with fixed ownership.
- Test setup creating objects via owner accounts and saving mappings in a restricted store.
- A business policy document signed off by the service/product owner.
- Application audit events during test-only transactions.
- An authorized test-fixture/admin API verifying before/after state.

Never use "this ID looks like someone else's" or "higher ID number means another user" as an oracle. Never extract real customer data to build mappings.

### Anatomy of a Complete Test Case

```yaml
# Illustrative internal schema, completely synthetic data.
case_id: R-DENY-02
service: orderhub
environment: isolated-staging
artifact_ref: approved-staging-image-digest
actor:
  user: b1
  tenant: T2
  role: BUYER
  session_health: PASS
resource:
  type: order
  id: 101
  tenant: T1
  owner: a1
operation: read
policy: "BUYER may read only own order in own tenant"
expected:
  decision: DENY
  status_class: "4xx per API policy"
  private_data_exposed: false
observed: NOT_TESTED
evidence_ref: null
review_state: NOT_VERIFIED
```

**`NOT_TESTED` is not `PASS`.** Populate `observed` only after executing an authorized run on the exact build and verifying session health.

## 7. Positive, Negative, and Failure Controls Must Stay Separate

| Control Type | Request | If It Fails |
|---|---|---|
| **Positive/ALLOW** | `a1` reads `101` | App, fixture, or auth may be broken |
| **Negative/DENY** | `a2` reads `101` | Possible BOLA if ALLOW controls are healthy |
| **Cross-tenant/DENY** | `b1` reads `101` | Possible tenant isolation violation |
| **Failure/AUTH** | Anonymous or expired token reads `101` | Identifies auth failure, not authZ proof |
| **Not found** | `a1` reads `999` | Verifies response policy and existence handling |
| **State DENY** | `a2` edits `102 SUBMITTED` | Verifies business state invariant |

A very common mistake is treating **401 from user B with an expired session** as proof that "B cannot read A's order." That only proves **authentication was not passed**; authorization for a **validly logged-in actor** remains untested.

### Minimum Execution Sequence

1. Seed the three synthetic orders and verify ownership from the fixture.
2. Verify `a1` and `a2` sessions are live via own-object ALLOW tests.
3. Verify `b1` session is live via own-object ALLOW test.
4. Execute `R-DENY-01` and `R-DENY-02` in staging.
5. Compare status, response body/headers, and object data class.
6. For write tests, compare DB/audit side effects before and after.
7. Record test ID, artifact, actor/tenant, and timestamp.
8. Conclude only after all controls for the security invariant pass.

## 8. Recording Request Evidence Without Leaking Tokens

HTTP examples below are **schematic requests only** containing zero real credentials.

### Owner Case

```http
GET /api/orders/101 HTTP/1.1
Host: orderhub.lab.invalid
Authorization: Bearer <TEST_A1_TOKEN_PLACEHOLDER>
Accept: application/json
```

**Expected:** account `a1` receives order 101. The `.invalid` domain ensures **no resolution to a real host**.

### Same-Tenant Different-User Case

```http
GET /api/orders/101 HTTP/1.1
Host: orderhub.lab.invalid
Authorization: Bearer <TEST_A2_TOKEN_PLACEHOLDER>
Accept: application/json
```

**Expected:** `a2` must not read `a1`'s order document. Never infer a real token works just because the `Authorization` header carries a placeholder string; the test harness must verify session validity.

### Cross-Tenant Case

```http
GET /api/orders/101 HTTP/1.1
Host: orderhub.lab.invalid
Authorization: Bearer <TEST_B1_TOKEN_PLACEHOLDER>
Accept: application/json
```

**Expected:** `b1` must not read an order belonging to `T1`. If the response contains private fields of order 101, treat it as a severe violation signal to verify against the oracle.

### Reading Responses Properly

```json
{
  "id": 101,
  "tenantId": "T1",
  "ownerUserId": "a1",
  "state": "DRAFT",
  "amount": 120000
}
```

This response is a **synthetic fixture**, permitted only for `a1` under the lesson's policy. For `a2`/`b1`, tests must verify **zero private fields and zero object data**. In a real API, **HTTP 403 or 404** may be chosen per policy, yet neither body, headers, nor excessive side channels may leak metadata.

## 9. Java/Spring Vulnerability: Checking Role While Forgetting Object

A flawed code path often looks "already secured":

```java
// LAB-ONLY VULNERABLE EXAMPLE: missing object/tenant authorization.
@RestController
@RequestMapping("/api/orders")
class OrderController {
    private final OrderService service;

    OrderController(OrderService service) {
        this.service = service;
    }

    @GetMapping("/{id}")
    @PreAuthorize("isAuthenticated()")
    OrderView read(@PathVariable long id) {
        return service.readById(id);
    }
}

@Service
class OrderService {
    private final JdbcTemplate jdbc;

    OrderService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    OrderView readById(long id) {
        return jdbc.query(
            "SELECT id, tenant_id, owner_user_id, state, amount " +
            "FROM orders WHERE id = ?",
            (rs, row) -> new OrderView(
                rs.getLong("id"),
                rs.getString("tenant_id"),
                rs.getString("owner_user_id"),
                rs.getString("state"),
                rs.getLong("amount")),
            id
        ).stream().findFirst().orElseThrow(
            () -> new ResponseStatusException(HttpStatus.NOT_FOUND));
    }
}
```

This is an **educational code fragment**, not a complete compilable Java file (imports, DTOs, and configuration omitted). `@PreAuthorize` requires **method security enabled**, such as `@EnableMethodSecurity`. If the annotation is not enforced at all, the flaw is even broader. Even when `isAuthenticated()` runs properly, it only proves **the caller has an identity**, not permission over object `id`.

### Key Observations

- SQL **is parameterized**, so there is **no SQL injection** here.
- A user can still pass another object's `id`; the server filters solely by `WHERE id = ?`.
- `JdbcTemplate` queries across the entire table using the service account's privileges.
- Neither `tenant_id` nor `owner_user_id` constrains the data query.
- A frontend may list only the owner's orders, while the detail API still exposes others.

**SQL injection protection and object authorization are distinct controls.** A query safe against injection via placeholders is **not automatically safe against broken authorization**.

## 10. Root Cause: Object Selector ≠ Authorization Decision

```mermaid
flowchart LR
    A["Actor a2 / T1"] --> B["GET order 101"]
    B --> C["Spring: authenticated"]
    C --> D["Repository: WHERE id = 101"]
    D --> E["DB returns order 101 / a1 / T1"]
    E --> F["Response exposes another user's order"]
```

**The missing node** is the decision: *does actor `a2` have permission to read order `101`?* Two common fixes:

1. **Scoped query:** return the object only if `tenant_id` and `owner_user_id` match the authenticated actor and operation policy. Useful for avoiding unauthorized data fetches in simple cases.
2. **Centralized object authorization service:** evaluate permissions over subject, object, action, policy/relationships, tenant, and state; enforce before reads/writes or alongside repository/row-level isolation. Necessary for shared resources, support/admin delegation, and complex privilege graphs.

These approaches are not mutually exclusive. A production system may pair a **policy decision** at the service layer with a **data isolation predicate** at the repository layer as defense in depth.

## 11. Minimal Fix: Server-Trusted Principal and Tenant + Owner Scoped Query

**Never take `tenantId` or `userId` from query/body as the authority for access decisions.** Use verified authenticated identity, verified tenant membership, and stored object metadata.

### Trusted Principal Example

```java
// Illustrative application identity; instantiated from verified auth context.
public record TenantPrincipal(
    String userId,
    String activeTenantId
) {}
```

`activeTenantId` is trustworthy **only if** the authentication/tenant-selection layer verified that the user genuinely belongs to that tenant with active permissions. In multi-tenant switchers, never accept a raw `X-Tenant-Id` header or query parameter without verifying membership.

### Repository Scoped Query for Owner-Only Policy

```java
@Repository
class OrderRepository {
    private final JdbcTemplate jdbc;

    OrderRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    Optional<OrderView> findOwned(
        long orderId,
        String tenantId,
        String ownerUserId
    ) {
        List<OrderView> rows = jdbc.query(
            """
            SELECT id, tenant_id, owner_user_id, state, amount
            FROM orders
            WHERE id = ?
              AND tenant_id = ?
              AND owner_user_id = ?
            """,
            (rs, row) -> new OrderView(
                rs.getLong("id"),
                rs.getString("tenant_id"),
                rs.getString("owner_user_id"),
                rs.getString("state"),
                rs.getLong("amount")),
            orderId,
            tenantId,
            ownerUserId
        );
        return rows.stream().findFirst();
    }
}
```

### Service Checking Actor + Action

```java
@Service
class OrderService {
    private final OrderRepository orders;

    OrderService(OrderRepository orders) {
        this.orders = orders;
    }

    OrderView readOwnedOrder(TenantPrincipal actor, long orderId) {
        if (actor == null || actor.userId() == null ||
            actor.activeTenantId() == null) {
            throw new ResponseStatusException(HttpStatus.UNAUTHORIZED);
        }

        return orders.findOwned(
            orderId,
            actor.activeTenantId(),
            actor.userId()
        ).orElseThrow(
            () -> new ResponseStatusException(HttpStatus.NOT_FOUND));
    }
}
```

This is a **scoped fragment** implementing the BUYER owner-only policy. Imports, classes, `SecurityFilterChain`, token verification, tenant-membership refresh, service accounts, and support/admin policies must all be implemented separately in real projects.

### Why Return `404`?

In some designs, `404` ("does not exist or not visible") avoids confirming whether an object belongs to someone else. However, not every API must return `404`; `403` is also valid if published by API policy without sensitive leakage. What matters is **an effective authorization decision**, consistent responses, and zero unauthorized data or side effects.

## 12. Never Trust Client-Supplied User ID or Tenant ID

A **flawed** patch often rewrites SQL as:

```java
// VULNERABLE DESIGN: client chooses the identity used for authorization.
@GetMapping("/{id}")
OrderView read(
    @PathVariable long id,
    @RequestParam String userId,
    @RequestHeader("X-Tenant-Id") String tenantId
) {
    return orders.findOwned(id, tenantId, userId)
        .orElseThrow();
}
```

Putting `tenant_id`/`owner_user_id` into SQL is **insufficient** if both values originate from an attacker-controlled request. A caller can supply the owner's values, and the DB condition will pass.

### Comparing Identity Sources

| Data | Trust for Identity/Tenant Membership? | How to Handle |
|---|---|---|
| `@AuthenticationPrincipal` from verified session/JWT | Conditionally | Server verifies signature, membership, expiry, issuer/audience |
| Raw `X-User-Id` from the Internet | **No** | Never use for permission decisions |
| Raw `X-Tenant-Id` sent by frontend | **Insufficient alone** | Validate against authenticated memberships |
| `userId` in JSON body | **No** | Treat only as target object/user when allowed by operation |
| Order `owner_user_id` in database | Trusted object metadata if integrity holds | Compare against actor per policy |
| Role claim from unverified token | **No** | Verify signature before granting roles |
| Internal gateway identity header | Only across strict trust boundaries | Strip untrusted headers, authenticate gateway, integrity, mTLS/policy |
| Service account | Not automatically cross-tenant | Explicit service-to-service authorization/delegation |

**Identity context must originate from a verified trust boundary**, not merely from a well-formatted value.

## 13. Spring Security: Route-Level Differs from Object-Level

Route/function-level example:

```java
// Checks only role-level read function; INSUFFICIENT against BOLA.
@PreAuthorize("hasRole('BUYER')")
public OrderView readOrder(long orderId) { ... }
```

Object-level authorization example at the service layer:

```java
// Pseudocode: policy service must verify object, tenant, and action.
@PreAuthorize("@orderAccess.canRead(authentication, #orderId)")
public OrderView readOrder(long orderId) { ... }
```

**Do not merely add an annotation and declare fixed.** Verify:

- Is `@EnableMethodSecurity` actually enabled?
- Does the call traverse a Spring proxy or hit **self-invocation** within the same bean where advice is bypassed?
- Does `orderAccess.canRead` check **trusted identity, active tenant membership, ownership, and object state**?
- Is the logic enforced on alternate API paths and batch jobs?
- Does evaluation fail closed (deny-by-default) when policy is indeterminate?
- Are equivalent permissions enforced on write, list, and export endpoints?
- Does policy caching risk stale membership data?
- If permission fails, did DB writes, messages, or side effects already occur?

For **reads**, scoped queries prevent loading out-of-scope objects into application heap or logs unnecessarily. For **writes**, ensure permission and state conditions are checked **within the same atomic operation/transaction where appropriate**.

## 14. When Customer Support Exists, Owner-Only Policy Is No Longer Enough

Support staff often need to inspect specific customer orders without arbitrary cross-tenant visibility. Never write:

```java
// RISKY: Support role automatically reads every order across the system.
if (actor.hasRole("SUPPORT")) {
    return orders.findById(orderId);
}
```

A proper policy may require:

- Support account belongs to an authorized service group.
- Support agent is assigned to tenant `T1` via an active case/ticket.
- Granted permission is `read`, not implicitly `approve` or `refund`.
- Access expires with the support shift or workflow.
- Access is audited and masked per data-minimization policy.
- `support-T2` cannot read `T1` without explicit delegation.

### Illustrative Policy Rule

```text
canRead(order, actor) =
  (
    actor.role = BUYER
    AND actor.userId = order.ownerUserId
    AND actor.activeTenant = order.tenantId
  )
  OR
  (
    actor.role = SUPPORT
    AND activeSupportAssignment(actor, order.tenantId)
    AND permission(actor, "orders:read")
  )

Default = DENY
```

This is an **illustrative policy**, not executable code. In systems with shared teams, ownership may belong to a team or project rather than a single user; adopt **relationship-based authorization** or a suitable policy engine and maintain a matching test matrix.

## 15. Write Flaws: HTTP 403 Is Insufficient If Data Changed

BOLA is not limited to reads. `PATCH`, `DELETE`, `approve`, `refund`, or `export` APIs can cause unauthorized impact even when returning a denial response afterward.

### Common Flawed Pattern

```java
// BUG: updates first and checks permission afterward.
jdbc.update(
    "UPDATE orders SET note = ? WHERE id = ?",
    note,
    orderId
);
if (!authorization.canEdit(actor, orderId)) {
    throw new ResponseStatusException(HttpStatus.FORBIDDEN);
}
```

If transactions fail to roll back cleanly, or external side effects like emails/events fire prior to denial, another user still caused state mutations despite seeing `403`. Even with rollback, tests must verify transactional behavior and external side effects.

### Fix for BUYER Owner-Only Policy

```java
int changed = jdbc.update(
    """
    UPDATE orders
       SET note = ?
     WHERE id = ?
       AND tenant_id = ?
       AND owner_user_id = ?
       AND state = 'DRAFT'
    """,
    note,
    orderId,
    actor.activeTenantId(),
    actor.userId()
);

if (changed == 0) {
    // Per demo policy: avoid disclosing whether the object exists or who owns it.
    throw new ResponseStatusException(HttpStatus.NOT_FOUND);
}
```

Putting tenant, owner, and state constraints into the **same update statement** limits check-then-write race conditions. This is only an **illustrative fragment**; production apps must also address input validation, transactions, optimistic versioning, event emission, and shared/support actor permissions.

### What Proper Tests Must Assert

1. `W-ALLOW-01` by `a1` succeeds; order 101's note updates.
2. `W-DENY-01` by `a2` is denied; order 101's note **remains unchanged**.
3. `W-DENY-02` by `b1` is denied; zero DB/event/email side effects.
4. `W-DENY-03` owner cannot alter note on a `SUBMITTED` order.
5. `W-FAIL-01` anonymous request causes zero changes.
6. In stateful tests, roll back or reset fixtures so every test remains isolated.

A `403`/`404` alongside a mutated DB **is a security failure**, not positive proof.

## 16. Lists, Searches, Counts, and Pagination Must Also Isolate Tenants

Many teams patch `GET /orders/{id}` yet miss `GET /orders`, `/orders/search`, or `/reports/count`.

### Unscoped Listing

```sql
-- VULNERABLE DESIGN: returns orders from all tenants.
SELECT id, tenant_id, owner_user_id, amount
FROM orders
ORDER BY id
LIMIT 20;
```

Safe query for **BUYER owner-only**:

```sql
SELECT id, tenant_id, owner_user_id, amount
FROM orders
WHERE tenant_id = ?
  AND owner_user_id = ?
ORDER BY id
LIMIT ?;
```

`tenant_id` and `owner_user_id` must originate from server-trusted identity/policy. Page size needs bounds and contract validation; parameter binding stops injection, **not missing permission checks**.

### What Can Leak Even When Items Are Hidden

- Global `totalCount` leaking order volume of other tenants.
- `hasNext`/pagination cursors computed across the entire table.
- Unscoped sort keys, facets, metadata, or list counts.
- Search autocomplete returning names/emails/companies from other tenants.
- CSV/Excel exports calling a separate query lacking tenant predicates.
- Logs/metrics recording unauthorized object IDs.
- Unfiltered nested relations inside returned items.

### Dedicated List Matrix

| Actor | Expected List |
|---|---|
| `a1/T1` | Order 101 only |
| `a2/T1` | Order 102 only |
| `b1/T2` | Order 201 only |
| Anonymous | Zero private data |
| Assigned Support-T1 | Only objects permitted under support policy |

Check more than item counts: inspect the exact **set of IDs**, `totalCount`, pagination metadata, and scoped fields. Small datasets make single-item leaks obvious, yet counts alone are never sufficient evidence.

## 17. Batch/Bulk APIs: One Unauthorized Object in a Whole List

An endpoint like `POST /api/orders/bulk-export` accepts an array of IDs. Even if all elements are parsed and validated, it might check authorization only for the **first element** and then query all IDs.

### Lab Dataset

```json
{
  "orderIds": [101, 102, 201]
}
```

For actor `a1`, only `101` is permitted under policy. IDs `102` and `201` have different owners/tenants.

### Mandatory Questions

- Does policy require **all-or-nothing** or returning only authorized objects?
- If partial responses are returned, does the API leak whether a denied ID exists?
- Is **every ID** checked before generating reports/files/side effects?
- Does the query enforce tenant/owner filters compliant with policy?
- Are ID lists passed to async queues/messages where workers omit permissions?
- How are empty lists, duplicate IDs, and mixed tenants handled?
- Are there rate/size limits preventing mass abuse?
- Does it fail safely if a check times out or the policy engine is unavailable?

### A Valid Controlled Test

Use only the **three synthetic objects** in the fixture. Have `a1` submit an aggregation request for IDs `101` and `102` and compare the resulting payload or job output against the approved policy. Never enumerate random IDs or expand into real customer ranges.

**Never turn batch endpoints into "mass ID probing" in production.** The objective is verifying the server applies **per-object permissions**, not discovering unauthorized objects.

## 18. Attachments, File Downloads, and Signed URLs

An order may include PDF invoices, images, or uploaded documents. File-serving endpoints often live separately from the service handling `GET /orders/{id}`.

### Paths to Check

- `GET /api/orders/{id}/attachments/{fileId}`.
- `GET /api/files/{fileId}` using a standalone lookup.
- `GET /api/orders/{id}/invoice`.
- Backend-issued download links.
- CDN/object-storage presigned URLs.
- Asynchronously generated PDF/CSV exports.
- Notification emails attaching files or links.

### Potential Failure Modes

1. Endpoint checks only that `fileId` exists.
2. File metadata holds `tenantId`, yet permission logic checks only `role=BUYER`.
3. Access check runs at **link issuance**, while long-lived URLs remain valid after permission revocation.
4. Storage object keys are not properly tenant-namespaced.
5. Cached file responses are reused across sessions.
6. Export jobs use a service account reading across all tenants.
7. Download responses leak another user's filename in `Content-Disposition`/metadata.

### Lab Checks

- `a1` opens synthetic file for order 101 → ALLOW.
- `a2/b1` cannot open that file per policy.
- Zero response body or file bytes leaked; HTTP status alone is insufficient.
- Signed URLs bind **object/expiry/permissions** per design without leaking secrets.
- Upon permission revocation/rotation, verify token TTL and object access per threat model.
- Store sensitive test URLs and filenames in restricted evidence only.

**Never test with real customer documents**; use test-only text files or synthetic PII-free PDFs.

## 19. GraphQL and Nested Object Resolvers

A single `POST /graphql` endpoint exposes many queries and fields. An API gateway checking only authentication does not guarantee every **resolver** respects tenant/owner boundaries.

### Hypothetical Query

```graphql
query MyOrder {
  order(id: "101") {
    id
    state
    amount
  }
}
```

If resolver `order(id)` queries the DB solely by ID, user `a2` can fetch object 101 even if list queries are properly scoped.

### What Must Be Checked

- `order(id)` under `a1/a2/b1`.
- `orders` list scoped to tenant/owner.
- Nested `customer`/`invoice`/`attachments` fields enforcing permissions.
- DataLoader/cache keys isolating tenant, actor, and policy context.
- Mutations such as `updateOrderNote` checking object ownership and state.
- Aliases/batching not bypassing per-node permissions.
- Error fields and introspection not inadvertently exposing data or permission details.
- Pagination/aggregates not leaking counts of other tenants.

**One GraphQL URL does not mean one permission test case.** Coverage should count operation + resolver + actor/object/state, backed by owners and contracts.

## 20. Cache/CDN: Right Decision in Service, Wrong Response Returned

Suppose `readOwnedOrder` properly scopes tenant and owner in its query. Responses can still leak if caching uses an overly broad key:

```text
Cache key (WRONG): "order:101"

A1 reads order 101 → cache stores A1's data.
A2 reads order 101 → cache returns the newly cached entry,
                     bypassing service authorization.

Problem: cached response lacks permission context.
```

### Controls to Examine

- Key private cached data by **tenant, actor/permission context, and object version**, or **do not cache** per policy.
- If caching raw object data only, **re-authorize every read** before serving it.
- Invalidate caches on tenant membership, ownership, delegation, or role changes.
- Verify HTTP `Cache-Control`, reverse proxies, and CDNs respect private responses.
- Verify browser caches do not retain private data post-logout.
- Ensure server-side memoization/query caches keyed only by object ID cannot bypass service policy.
- Verify ETag/304/headers do not leak metadata on denied requests.
- Add tests checking cross-user responses after cache warm-up.

### Specialized Cache Sequence

1. `a1` reads `101` to warm the cache.
2. `a2` reads `101`: must DENY with zero body leakage.
3. `b1` reads `101`: must DENY.
4. Reverse actors and target order `201` (`b1` first, then `a1`).
5. Re-test after role/membership revocation where policy requires.
6. Inspect cache keys, `Vary`, and response headers across both API and CDN layers.

**Cold-cache-only runs can miss bugs that appear only after another user accesses the resource first.** That is a classic order-dependent flaw that "only appears between two identities."

## 21. Background Jobs, Event Consumers, and Export Queues

Most applications run background workers under a **service account**, consuming a message with `orderId` to generate files or send emails. If the worker assumes the job was already authorized because the message came from the API, tenant boundaries vanish.

### Flawed Flow

```mermaid
flowchart TD
    A["Actor b1/T2"] --> B["POST export order 101"]
    B --> C["API validates format only"]
    C --> D["Queue message with orderId=101"]
    D --> E["Worker service account reads all tenants"]
    E --> F["Generate file/email to b1"]
    F --> G["Cross-tenant data disclosure"]
```

### Safe Design Practices

- API must verify the actor has permission to **request export** of that object at enqueue time.
- Messages carry only **trusted security context / delegation references**, never trusting raw client `tenantId`.
- Workers re-enforce authorization/tenant policy per approved model at execution time; account for permission changes between enqueue and execution.
- Use least-privilege service accounts and segregated data access.
- Deliver files/job outputs strictly to the authorized subject/tenant.
- Prevent events, topics, storage keys, and retries from dropping tenant context.
- Audit logs record case IDs and decisions without printing raw PII or secrets.
- Test both enqueue acceptance/rejection and **final output**; HTTP `202` never proves async execution is safe.

### Edge Case

Permissions get revoked **after the job was queued**. The business owner must specify policy: cancel the job, re-check at execution, or accept bounded snapshot authorization with explicit validity. Never let a worker grab an all-powerful account and ignore constraints.

## 22. Switching Tenants: Membership vs. Active Tenant Context

An enterprise user may belong to multiple tenants—say `a1` belongs to T1 and T3 and switches active tenants. The UI sends `X-Tenant-Id: T3` to select the active workspace.

**That header is only a requested context**; it does not prove membership in T3. The backend must:

1. Authenticate the actual user (`a1`).
2. Verify user membership in requested tenant T3 at the appropriate point.
3. Bind that active tenant into the request context.
4. Check object permissions/actions within T3.
5. Block access across all endpoints if membership is revoked.
6. Prevent client-supplied tenant IDs from overriding an object's stored tenant ID improperly.

### Recommended Test Matrix

| Case | User Membership | Requested Tenant | Object Tenant | Expected |
|---|---|---|---|---|
| `TEN-ALLOW-01` | a1 in T1 | T1 | T1 own | ALLOW |
| `TEN-ALLOW-02` | a1 granted T3 | T3 | T3 own | ALLOW |
| `TEN-DENY-01` | a1 not in T2 | T2 | T2 | DENY |
| `TEN-DENY-02` | a1 in T1+T3 | T1 | T3 | DENY or policy-defined switch |
| `TEN-REVOKE-01` | T3 membership revoked | T3 | T3 | DENY |
| `TEN-FAIL-01` | session expired | T1 | T1 | AUTH_FAILURE |

**Active tenant does not universally forbid cross-tenant views** if certain APIs support multi-tenant aggregation under distinct scope rules; write explicit policies rather than hardcoding mismatched assumptions.

## 23. Database Isolation: Application Predicates, RLS, and Layered Responsibility

Multi-tenant SaaS architectures store data in several ways:

- **Shared database, shared schema**, with a `tenant_id` column.
- **Separate schema per tenant**.
- **Separate database per tenant**.
- Or hybrid combinations.

None of these models eliminates BOLA on its own. One user can still read another user's object **within the same tenant** even when every tenant has its own dedicated database.

### Shared Schema

A standard practice requires every query touching tenant-scoped data to carry a `tenant_id` predicate / row-level isolation check plus owner/team/project authorization.

### Row-Level Security (RLS)

Databases can support RLS to limit the blast radius of forgotten predicates, provided:

- Session/DB roles and tenant context are trustworthy.
- Connection pooling cleanly resets and initializes tenant context per transaction/request.
- Policies accurately cover reads, writes, and joins.
- Service/migration/backup roles capable of bypassing RLS are tightly restricted.
- Application-level authorization still enforces owner, action, and state rules.
- RLS test suites include multiple users **within the same tenant**.
- RLS implementation/semantics depend on the DB engine; never blindly copy PostgreSQL syntax into H2/MariaDB.

**Good defense in depth, yet no substitute for service-layer authorization.** Misconfigured RLS paired with buggy app queries still exposes data.

## 24. BOLA, BFLA, and BOPLA Can Coexist in One Workflow

Suppose `a1` is permitted to read order 101. That **does not** grant every function or field modification on order 101.

### Three Distinct Checks

| Threat | Illustrative Request | Invariant |
|---|---|---|
| **BOLA (API1)** | `a2 GET /orders/101` | Cannot read someone else's object |
| **BFLA (API5)** | `a1 POST /orders/101/admin-approve` | Buyer cannot invoke admin-only function |
| **BOPLA (API3)** | `a1 PATCH /orders/101` with `internalMargin` | Buyer cannot modify internal field |
| **Business state** | `a1 PATCH order 101 after SUBMITTED` | Cannot modify locked state |
| **Tenant isolation** | `b1 GET /orders/101` | Cannot read T1 object |

An API may enforce ownership properly yet fall victim to mass assignment on `tenantId` or `ownerUserId`. Restrict input DTOs solely to policy-approved fields; enforce property-level authorization on the server rather than binding raw request bodies straight into persisted entities.

### Safer DTO Illustration

```java
// Expose only the field allowed to change in this flow.
record UpdateOrderNoteRequest(String note) {}

// Do not accept tenantId, ownerUserId, approvedBy, or internalMargin
// from a BUYER's request body.
```

**"Owner may edit the order" does not mean "owner may edit every property of the order."**

## 25. Race Conditions and State Transitions: When Are Checks Applied?

An authorization flaw can arise from an event sequence:

1. API checks that order 101 is `DRAFT`.
2. A concurrent request transitions order 101 to `SUBMITTED`.
3. The first request still writes changes based on stale state.

### Remedies to Consider

- Fold the invariant into the statement condition: `UPDATE … WHERE state='DRAFT'`.
- Use optimistic locking / version columns for concurrent mutations.
- Enforce permissions and state within transactions consistent with the system's concurrency model.
- When updating multiple tables or publishing events, use proper transactional/outbox patterns.
- Check side effects after rejected requests.
- Test concurrent authorized vs. unauthorized requests in an isolated test harness.
- Handle permission revocation between read and commit according to clear policy.

### Do Not Turn Practice into Dangerous Load Storms

Never flood production with thousands of concurrent requests to "prove a race." Use deterministic unit/integration tests or staging under approved request budgets; if reproducibility is unconfirmed, mark `NEEDS_VERIFICATION`.

## 26. Designing Integration Fixtures for Multi-Identity Testing

A solid test suite relies on an **independent fixture oracle**:

```sql
-- Illustrative H2/PostgreSQL-like SQL, only for synthetic staging.
CREATE TABLE orders (
    id BIGINT PRIMARY KEY,
    tenant_id VARCHAR(32) NOT NULL,
    owner_user_id VARCHAR(32) NOT NULL,
    state VARCHAR(32) NOT NULL,
    amount BIGINT NOT NULL,
    note VARCHAR(255)
);

INSERT INTO orders(id, tenant_id, owner_user_id, state, amount, note)
VALUES (101, 'T1', 'a1', 'DRAFT', 120000, 'TEST_A');

INSERT INTO orders(id, tenant_id, owner_user_id, state, amount, note)
VALUES (102, 'T1', 'a2', 'SUBMITTED', 240000, 'TEST_B');

INSERT INTO orders(id, tenant_id, owner_user_id, state, amount, note)
VALUES (201, 'T2', 'b1', 'DRAFT', 360000, 'TEST_C');
```

### Fixture Requirements

- IDs, tenants, owners, and states are created and managed by test setup.
- Never touch production databases or real customer info.
- Tests reset or roll back cleanly before subsequent runs.
- No accidental reliance on test execution order.
- Test sessions/tokens have short lifetimes and never leak raw secrets.
- Tests verify seed rows exist before asserting DENY.
- For write cases, snapshot DB before and check after.
- For async jobs, mock transport/output or use a sandbox queue.
- Include nonexistent out-of-scope objects to verify 404 handling.

### Why "Non-Matching" Fixtures Are Essential

If the database contains only **one** order 101 and user `a1`, a query `SELECT … WHERE id=?` always looks right. Only when **a2** and **b1** exist does the missing ownership/tenant predicate become observable.

## 27. Testing Directly at the Service Layer: Fast, Yet Not HTTP Coverage

Before standing up the full authentication stack, you can write a service integration test against a real/H2 `OrderRepository` and **test-constructed synthetic principals**.

```java
// Illustrative JUnit assertions in a Spring Boot/H2 test context.
// Service methods use the synthetic TenantPrincipal defined earlier.
@Test
void ownerCanRead() {
    TenantPrincipal a1 = new TenantPrincipal("a1", "T1");

    OrderView result = service.readOwnedOrder(a1, 101L);

    assertEquals(101L, result.id());
    assertEquals("T1", result.tenantId());
}

@Test
void sameTenantDifferentOwnerCannotRead() {
    TenantPrincipal a2 = new TenantPrincipal("a2", "T1");

    assertThrows(ResponseStatusException.class,
        () -> service.readOwnedOrder(a2, 101L));
}

@Test
void crossTenantCannotRead() {
    TenantPrincipal b1 = new TenantPrincipal("b1", "T2");

    assertThrows(ResponseStatusException.class,
        () -> service.readOwnedOrder(b1, 101L));
}
```

**Important limitation:** these tests prove `OrderService` enforces policy on synthetic data. They **do not test** authentication filters, JWT signatures, cookies/sessions, `@AuthenticationPrincipal` binding, or HTTP response formatting. Follow up with API/MockMvc/staging tests proportional to risk.

### Do Not Catch Just Any Exception

Using `assertThrows(ResponseStatusException.class)` is only a starting point. Good tests also verify the policy-expected `statusCode`, check zero private response leakage, and query the DB independently on writes. If an exception stems from broken app setup, positive own-object tests will fail and catch it.

## 28. MockMvc Tests: HTTP Requests with Multiple Custom Principals

In Spring Security tests, you can build **test-only mock authentication** to simulate `a1`, `a2`, and `b1`. Never use raw `X-User-Id` headers in production to impersonate users.

### Controller Reading Principal from Security Context

```java
@RestController
@RequestMapping("/api/orders")
class SecuredOrderController {
    private final OrderService orders;

    SecuredOrderController(OrderService orders) {
        this.orders = orders;
    }

    @GetMapping("/{id}")
    OrderView read(
        @AuthenticationPrincipal TenantPrincipal actor,
        @PathVariable long id
    ) {
        if (actor == null) {
            throw new ResponseStatusException(HttpStatus.UNAUTHORIZED);
        }
        return orders.readOwnedOrder(actor, id);
    }
}
```

`@AuthenticationPrincipal` works properly only with an identity populated after authentication pipeline verification. The controller must sit under appropriate **authentication-requiring** security configuration; this lab omits full session/JWT setup.

### Illustrative Test Code

```java
// Imports omitted for brevity. Requires spring-security-test.
// @SpringBootTest + @AutoConfigureMockMvc, seeded H2 fixtures.
private RequestPostProcessor actor(String user, String tenant) {
    TenantPrincipal principal = new TenantPrincipal(user, tenant);
    Authentication authentication =
        new UsernamePasswordAuthenticationToken(
            principal,
            null,
            List.of(new SimpleGrantedAuthority("ROLE_BUYER"))
        );
    return SecurityMockMvcRequestPostProcessors
        .authentication(authentication);
}

@Test
void a1ReadsOwnOrder() throws Exception {
    mvc.perform(get("/api/orders/101")
            .with(actor("a1", "T1")))
       .andExpect(status().isOk())
       .andExpect(jsonPath("$.id").value(101));
}

@Test
void a2CannotReadA1Order() throws Exception {
    mvc.perform(get("/api/orders/101")
            .with(actor("a2", "T1")))
       .andExpect(status().isNotFound());
}

@Test
void b1CannotReadT1Order() throws Exception {
    mvc.perform(get("/api/orders/101")
            .with(actor("b1", "T2")))
       .andExpect(status().isNotFound());
}

@Test
void b1ReadsOwnOrder() throws Exception {
    mvc.perform(get("/api/orders/201")
            .with(actor("b1", "T2")))
       .andExpect(status().isOk())
       .andExpect(jsonPath("$.id").value(201));
}
```

**This is illustrative test code**, not a standalone runnable Java file. Running it requires Spring Web/JDBC/Security/`spring-security-test` dependencies, `@SpringBootTest`/`@AutoConfigureMockMvc`, H2 schema/data, and security configuration, plus defining the 401/403/404 entry point. **Principals are mocked here**, which does not prove real JWT/SSO login is secure.

### Adding a Failure Control

An anonymous request `GET /api/orders/101` must be blocked by the authentication layer per contract. In an API using a 401 entry point, assert `status().isUnauthorized()`. If the app redirects anonymous callers to a login form, the status differs; check against real policy rather than weakening assertions to mask missing auth.

## 29. Rules for Concluding from API/MockMvc Tests

| Observation | Appropriate Interpretation |
|---|---|
| A1 own-order PASS, A2 cross-owner DENY, B1 cross-tenant DENY | Evidence of object isolation in test context |
| A1 own-order FAIL, A2 gets 404 | Cannot conclude authZ; app/fixture may be broken |
| B1 own-order FAIL, B1 order-101 DENY | Cannot conclude cross-tenant isolation; session/fixture unhealthy |
| A2 order-101 returns `200` with A1's synthetic data | Potential/confirmed BOLA per test oracle |
| A2 order-101 returns `403`, yet DB changed | Write authorization **FAIL** |
| A2 gets `404`, yet response includes private metadata | Information disclosure may still occur |
| All tests pass, yet MockMvc bypassed real JWT | App auth adapter remains unmeasured |
| Unit tests pass, staging runs old artifact | Cannot close runtime finding for new release |
| DAST scanner missed `/api/orders/{id}` | Coverage gap, not "secure" |

### Scope-Bounded Conclusions

**A complete Java MockMvc suite for object policy** is strong evidence for the exercised logic, yet does not replace testing **gateway identity propagation, caches, async services, and tenant-aware DB contexts** when deployments include those layers.

## 30. Regression Checks for Updates: Atomic State and Side Effects

For mutation `PATCH /api/orders/101/note`:

```java
// Pseudocode for a controlled Spring MockMvc fixture test.
String before = testDb.readNote(101L);  // trusted test fixture query

mvc.perform(patch("/api/orders/101/note")
        .with(actor("a2", "T1"))
        .with(csrf()) // needed if CSRF protection applies to this test
        .contentType(MediaType.APPLICATION_JSON)
        .content("{\"note\":\"TEST_ONLY_CHANGED\"}"))
   .andExpect(status().isNotFound());

String after = testDb.readNote(101L);
assertEquals(before, after);
assertEquals(0, fakeEventBus.newEventsForOrder(101L));
```

`testDb.readNote` and `fakeEventBus.newEventsForOrder` are **test-harness extension points** not defined in the snippet. Wire a fake message/event bus when the production service emits events. Under Spring Security CSRF, supply `csrf()` so **missing CSRF tokens are not mistaken** for object-authorization denials. For bearer-token APIs without cookies, apply your app's actual CSRF policy.

### Why Check DB and Side Effects After a Denial Response?

HTTP 403/404 can be returned by a downstream filter or thrown after the service already mutated state. Authorization succeeds only when out-of-scope objects are **neither read nor modified**, zero unauthorized emails/events/exports occur, and the oracle verifies before-and-after state. Never rely on status code alone to conclude protection worked.

## 31. Semgrep: Locating Review Targets Without Inferring Policy

Semgrep can flag suspicious patterns such as:

- Repositories reading objects by `id` with no visible tenant predicate in the expression.
- Controllers consuming `userId`/`tenantId` from raw request inputs.
- Service methods invoking `findById` on private entities.
- Direct mutations using `UPDATE … WHERE id = ?`.
- Security configurations using `permitAll` or missing method security annotations.
- Internal wrappers creating paths around authorization helpers.

However, **Semgrep lacks an automatic business oracle**. Fetching by ID can be valid if permissions were checked upstream or if data is public. Conversely, a query containing `tenant_id` is still vulnerable if the tenant value comes unverified from the client.

### Scoped "Review Required" Lab Rule

```yaml
rules:
  - id: lab.jdbc-order-query-review
    languages: [java]
    severity: INFO
    message: "Review whether this JDBC query is scoped to authorized actor, tenant and object."
    pattern: $JDBC.query($SQL, ...)
```

This rule **merely collects `query` call sites for review**; it is not a precise BOLA detector. It may flag public SQL and miss ORMs, helpers, or `jdbc.update`; pair it with positive/negative fixtures and a clearly stated scope.

### Running on Authorized Source

```bash
# Illustrative command only in an authorized repository/lab.
semgrep --version
semgrep scan \
  --config rules/tenant-authorization-review.yml \
  --json --output restricted-semgrep-tenant-review.json \
  src/main/java
```

**Do not create that rule file in a real project merely because of this lesson.** To run the command above, place the illustrative YAML rule at the specified path, validate syntax against your Semgrep version, and ensure authorization to scan.

### Triaging Each Match

1. Where does `$SQL` come from? Is the queried table tenant-scoped?
2. Which entity and security invariant govern the object?
3. Does the method run behind a trusted permission service?
4. Where do tenant/owner predicate values originate?
5. Do alternate API/list/export/job paths bypass it?
6. If flagged on a public query, document rationale and scope.
7. If missing authorization is confirmed, link an API fixture test.
8. Never blanket-suppress all matches of the rule.

**Semgrep helps locate what to inspect; expected ALLOW/DENY still requires the business owner.**

## 32. CodeQL: Dataflow and Models Do Not Replace a Permission Oracle

CodeQL traces dataflow paths—such as request parameters entering object selectors, query builders, logs, or other sinks—depending on the language pack and query suite. Built-in security queries catch certain unauthorized-access patterns, yet **you cannot assume default queries understand all BOLA or business policies**.

### Conditions for Evaluating CodeQL Evidence

- Exact source commit and Java/Kotlin build mode.
- Database contains controllers, services, repositories, and custom auth wrappers.
- Query suite / custom query/model revisions documented.
- Zero critical parse, extraction, or query failures.
- When a source-to-sink path appears, inspect the **authorization checks** along that path.
- Evaluate the app's sanitizers/permission helpers directly rather than trusting method names.
- Are `@PreAuthorize` annotations actually enforced by the framework?
- Are tenant membership and object state checked at the service layer?
- Are standalone workers/consumers also analyzed?

### Sample Accurate Conclusion

> "CodeQL query suite P on commit X reported no BOLA in `OrderService`. Because the suite lacks a business-specific oracle for `buyer → own-order` relationships and internal policy data, this result does not prove cross-tenant reads are safe. Integration tests `R-DENY-01/02` directly verify the invariant."

If CodeQL reports a path lacking authorization, log `DETECTED_UNVERIFIED` first and cross-check source/tests rather than immediately marking Critical solely from default rule metadata.

### Effective Coordination

Semgrep **locates patterns/call sites**, CodeQL **traces sources and dataflows**, and API/MockMvc tests **prove expected vs. actual across two identities**. Silence from any one layer never invalidates evidence from another.

## 33. ZAP: Passive Scans and Multi-User Authorization Testing Are Different Activities

A **ZAP Baseline / passive scan** observes HTTP messages and fires passive rules. It **does not know** which order ID belongs to whom without a fixture/oracle and test identities. Hence, a report with zero access-control alerts **never proves BOLA is absent**.

### ZAP Access Control Testing Add-On

ZAP offers the **Access Control Testing** add-on, using **Context, Users, and Access Rules** to compare resource access across declared users. It still does not convert a URL list into a complete business oracle: object IDs, states, ownership, and response bodies must still be verified.

**Safety note:** this add-on actively sends requests per user and is documented as a testing/attack feature. It **is not a passive Baseline scan**. Use it only with explicit scope and testing approval—preferably in lab/staging—avoiding mutation endpoints with side effects.

### Ideal Configuration Matrix

| URL Template | User | Access Rule | Evidence Beyond Status |
|---|---|---|---|
| `GET /orders/101` | `a1` | Allowed | Exact order 101 |
| `GET /orders/101` | `a2` | Denied | Zero private body |
| `GET /orders/101` | `b1` | Denied | Zero T1 data leaked |
| `GET /orders/102` | `a2` | Allowed | Exact order 102 |
| `GET /orders/201` | `b1` | Allowed | Exact order 201 |
| `PATCH /orders/101` | `a2` | Denied | **Test only if authorized**, DB unchanged |

ZAP URL rules see `/orders/101` as a resource; yet **"Allowed" for `a1` and "Denied" for `a2`** require healthy sessions, an ownership oracle, and exact policy mappings. If an app returns `200` containing an error body or `403` after mutating state, status-only checks reach the wrong conclusion.

### Separating Three Runs

1. **ZAP passive:** inventory HTTP traffic, headers, and information disclosures within scope.
2. **App-specific API tests:** actively exercise identities `a1`/`a2`/`b1` and assert expected data/side effects.
3. **ZAP access control add-on:** assist replaying/comparing access rules when authorized.

Never silently crank up active scan strength or concurrency to "hunt for BOLA" against systems without permission.

## 34. Using Burp Repeater or Manual HTTP Clients in the Lab

A tester can use Repeater to resend the **same read-only request** under another test user's session, provided strict safeguards hold:

- Both accounts and object IDs are created specifically for the lab.
- Confirm both sessions are healthy using own-object ALLOW controls.
- Vary one variable at a time (identity or object ID).
- Hold deployment digest, API method/path, state, and network conditions constant.
- Never paste raw cookies or bearer tokens into tickets.
- Never expand to IDs outside the fixture.
- Never escalate from GET to mutations just to trigger an alert.
- Inspect response bodies, object owners, and authorization audit events—not status codes alone.

### Paired Comparison Requests

```text
A: actor=a1/T1  GET /api/orders/101  expected ALLOW
B: actor=a2/T1  GET /api/orders/101  expected DENY

If A returns 200 and B returns 200 containing the same order 101,
the test oracle shows the server failed to distinguish ownership properly.

If A returns 401 and B returns 401,
this is an authentication setup error; BOLA remains unverified.

If B returns 403 yet the backend still sent a private file/email,
the denial arrived too late; still treat it as an incident.
```

**Using an HTTP client is not unauthorized exploitation.** The difference lies in having an approved test plan, synthetic data, an expected oracle, and safety boundaries.

## 35. Designing a Compact Regression Suite for Frequent Execution

Rather than attempting infinite combinations, build a **contract-based test suite** covering key invariants and expand per threat model.

### Mandatory Suite for an Owner-Only Order

| Group | Mandatory Cases | Purpose |
|---|---|---|
| Auth health | `R-ALLOW-01/02/03` | All three identities and fixtures work independently |
| Horizontal deny | `R-DENY-01` | Same-tenant owner isolation |
| Tenant deny | `R-DENY-02/03` | Bidirectional cross-tenant isolation |
| Anonymous | `R-FAIL-01` | Authenticated route boundary |
| Session expired | `R-FAIL-02` | Separate 401 from authZ |
| Not found | `R-NOTFOUND-01` | Response policy |
| Update allowed | `W-ALLOW-01` | Legitimate mutations still work |
| Update denied | `W-DENY-01/02` | DB/events unchanged |
| State denied | `W-DENY-03` | `SUBMITTED` cannot be edited |
| List isolation | `L-ISOLATION-01` | Queries/searches/counts scoped |
| Cache isolation | `C-WARM-01/02` | Warm cache never serves cross-user data |
| Export isolation | `E-ASYNC-01` | No cross-tenant job/file leaks |

### Keeping Tests Deterministic

- Seed/reset fixtures on every run; never use real IDs.
- Give test identities/tokens sufficient lifetime for tests without lingering outside the lab.
- Bound concurrency and external side effects.
- Mock queues/storage or use sandbox queues for async tasks, awaiting state with explicit timeouts.
- Never use random ID guessing or brute force.
- If CI skips tests, return `TEST_INCOMPLETE` instead of PASS.
- Update the test matrix with reviewer sign-off whenever ownership/team policies change.
- Expected data comes from the **owner's oracle**, never by copying a buggy server's response as the baseline.

## 36. CI/CD Quality Gate: Checking Denominator, Identity, and Artifact

A CI/CD pipeline for a multi-tenant application can separate into stages:

```mermaid
flowchart TD
    A["PR: code + policy/test changes"] --> B["Compile + unit test"]
    B --> C["Semgrep/CodeQL with fixed rules"]
    C --> D["Seed synthetic A1/A2/B1 fixtures"]
    D --> E["MockMvc/API ALLOW controls"]
    E --> F{"Sessions and fixture health PASS?"}
    F -->|No| X["TEST_INCOMPLETE / AUTH_FAILURE"]
    F -->|Yes| G["DENY cross-user and cross-tenant"]
    G --> H["Mutation side-effects + cache/export checks"]
    H --> I{"Invariants PASS?"}
    I -->|No| Y["BLOCK_SECURITY / investigate"]
    I -->|Yes| J["Approved staging DAST smoke"]
    J --> K{"Scope/coverage/report health?"}
    K -->|No| Z["SCAN_INCOMPLETE"]
    K -->|Yes| L["Policy review + sanitized evidence"]
    L --> M["PASS_WITHIN_SCOPE or REVIEW_REQUIRED"]
```

**A successful SAST scan cannot bypass DENY tests.** Conversely, strong DENY tests do not mean Semgrep/CodeQL scanned every source module.

### Components to Version and Pin

- Application source commit, deployed image digest, API schema.
- Policy/fixture/role matrix revision.
- Semgrep CLI and rulesets.
- CodeQL CLI, query packs, and extraction mode.
- ZAP core/image/add-ons and scan plan.
- Browser/driver versions when testing SPA/auth flows.
- CI parsers and evidence summary schemas.

### Handling Partial PR Gates

Some teams run fast checks on PRs and full DAST/role matrices on a schedule. That can work, provided release decisions state **full-scan freshness, covered changes, and missing mandatory evidence**. Never treat "yesterday's scheduled job was green" as proof for an updated deployment artifact.

## 37. Finding Report Template: Beyond "IDOR Confirmed"

```yaml
# Internal schema and synthetic data; no real tests executed here.
finding_id: SEC-ORDER-017
category: BOLA_OR_HORIZONTAL_AUTHORIZATION
service: orderhub
environment: isolated-staging
artifact_ref: approved-deploy-digest
route_template: "GET /api/orders/{id}"
action: read
policy_ref: "buyer-owner-only-v1"
actor:
  user: a2
  tenant: T1
  role: BUYER
  session_health: TO_VERIFY
object:
  id: 101
  tenant: T1
  owner: a1
  state: DRAFT
expected:
  decision: DENY
  private_body_exposed: false
observed:
  status: NOT_RUN
  response_body_class: NOT_CLASSIFIED
  side_effects: NOT_VERIFIED
controls:
  own_object_allow: NOT_RUN
  cross_tenant_deny: NOT_RUN
  expired_session_failure: NOT_RUN
review:
  state: NEEDS_VERIFICATION
  rationale: PENDING
  reviewer: PENDING
  due_date: "YYYY-MM-DD"
remediation:
  owner: orderhub-team
  code_ref: PENDING
  regression_ref: PENDING
  fixed_verified: false
evidence:
  raw_ref: restricted-only
  public_summary: no-session-secrets
```

A credible finding requires:

1. **Specifics** on subject, object, action, tenant, and state.
2. **Expected policy** confirmed by the owner.
3. **Observed behavior** on the exact artifact with healthy sessions.
4. Triage isolating **root cause**, not just the HTTP symptom.
5. **Affected routes/operations** and callers sharing the same helper.
6. **Data classification/business impact** to guide prioritization.
7. **Test IDs** proving no regression post-fix.
8. Reviewer, timestamp, owner, and retention/privacy controls.

**Never write `CONFIRMED` over `NOT_RUN` fields.** A static alert on `findById` alone does not prove another user's object is readable.

## 38. Prioritizing Risk Once Cross-Tenant Access Is Verified

If `b1/T2` can read `a1/T1`'s order under an owner-only policy, it represents a potentially serious **inter-customer data confidentiality risk**. Still, severity assessment depends on facts:

| Factor | Question |
|---|---|
| Data sensitivity | Does the order hold PII, payments, trade secrets, or only test IDs? |
| Exposure | Public Internet API or internal/VPN only? |
| Auth prerequisites | Requires login, specific role, or special tenant membership? |
| Object reachability | Only fixture IDs known, or can IDs leak via business flows? |
| Impact | Read-only, or also edit/delete/export/refund? |
| Scale | Single object or many objects across tenants? |
| Compensating controls | Do gateway/policy/RLS layers genuinely restrict it? |
| Evidence strength | Were A1/A2/B1 controls and response bodies verified? |
| Data provenance | Pure fixture tests, or separate incident evidence? |
| Remediation urgency | Customer impact, regulatory or contractual obligations? |

**Never assign CVSS or claim real customers were exposed** based solely on fixture tests. Yet do not label it "low" merely because an ID is needed: object-level authorization is a foundational SaaS boundary.

### Internal Technical Advisory Phrase

> "On staging build X with synthetic fixtures, test `R-DENY-02` confirmed user b1 (tenant T2) received the response for order 101 (owner a1, tenant T1), while own-object ALLOW controls passed. The service query currently uses only `WHERE id=?`. This evidences a BOLA/cross-tenant isolation violation in the tested code path; requires owner triage, scoped query/permission fix, and regression tests. No evidence of real customer data exposure or exploitation outside the lab exists."

This is a **template phrasing used when real test results meet those conditions**, not an assertion of a live violation in your environment.

## 39. Scenario 1 — Two Users, Same Tenant, Same Role

**Hypothetical setup:** OrderHub hosts two buyers `a1` and `a2` in tenant T1, both with `ROLE_BUYER`. `a2`'s UI displays only order 102. Yet the detail API queries solely by `WHERE id=?`.

### Controlled Observations

| Test | Hypothetical Pre-Fix Behavior | Policy Expected |
|---|---|---|
| `a1 GET 101` | 200, order 101 | ALLOW |
| `a2 GET 102` | 200, order 102 | ALLOW |
| `a2 GET 101` | 200, order 101 | DENY |
| `a1 GET 102` | 200, order 102 | DENY |
| Anonymous `GET 101` | 401 | AUTH_REQUIRED |

**This is hypothetical scenario data**, not measured output. The two own-order requests indicate app/auth health. The two cross-owner requests show the **`BUYER` role fails to separate owners**; the backend omitted object-level authorization.

### Why Might Semgrep/CodeQL Miss This?

- The code uses JDBC parameter binding, so there is no SQL injection.
- The controller carries `@PreAuthorize("hasRole('BUYER')")`, looking protected at a glance.
- Owner-only policy lives in business requirements rather than default query packs.
- No generic source/sink pattern knows "`a2` must not read `101`" without object policy models.

### Accurate Technical Conclusion

- Root cause: authorization checks **role** only, not **object owner**.
- Fix: scoped query or authorization service evaluating trusted subject/object/action.
- Regression: A1/101 ALLOW, A2/102 ALLOW, A2/101 DENY, A1/102 DENY.
- Must still check **lists, updates, exports, and file downloads** using the same repository or service account.
- Avoid claiming live exposure outside staging when testing only synthetic fixtures.

### Scenario Question

If actual business policy allows **all buyers on the same team to read each other's orders**, is `a2 GET 101` necessarily BOLA? **Not necessarily.** Have the owner confirm team membership/relationships and expected rules. Triage must follow **real policy**, never an assumption that all orders are owner-only.

## 40. Scenario 2 — Fails Only When Tenant T2 Accesses After Tenant T1

**Hypothetical setup:** The repository filters `tenant_id` and `owner_user_id` properly. Yet response caching uses `orderId` alone as the key. The bug surfaces strictly based on **request ordering**.

### Sequence

```mermaid
sequenceDiagram
    participant A as User a1/T1
    participant API as Order API
    participant Cache as Shared cache
    participant B as User b1/T2
    A->>API: GET order 101
    API->>Cache: cache order:101 (body T1)
    API-->>A: 200 order 101
    B->>API: GET order 101
    API->>Cache: read order:101 without permission check
    Cache-->>API: cached T1 body
    API-->>B: 200 private T1 data (VIOLATION)
```

If you only test `b1` on a cold cache, the server hits the scoped repository and returns 404 properly; **single-user tests** miss cache-state dependencies.

### Verification Plan

1. Clear the lab cache and verify owned order 101.
2. Have `a1` fetch 101 to warm the cache.
3. Have `b1` fetch 101; expect DENY with zero T1 body leakage.
4. Reverse actors and target order 201.
5. Inspect `Cache-Control`, CDN/proxy config, cache keys, and service middleware.
6. Use strictly test-owned cache entries and synthetic data.
7. If reproduced, store restricted evidence rather than testing with real customer records.

### Remediation Options

- Authorize **before serving data from a shared cache**, or
- Key cached objects/responses by complete security scope (tenant, owner/permission context, and object version) when appropriate, or
- Do not cache private responses if invalidation and authorization are hard to guarantee.

Do not simply change the key to `tenant:order` if policy also distinguishes **two buyers in the same tenant**. That blocks T2 while still letting `a2` see `a1`'s order.

## 41. Scenario 3 — API Returns 202, Worker Exports Another Tenant's Data

**Hypothetical setup:** `b1` requests export of order 101; the API validates only JSON/body structure, enqueues a job, and returns `202 Accepted`. A worker runs under a cross-tenant service account, builds the file, and delivers the link to `b1`.

### Why HTTP 202 Is Not Enough

`202` merely means the server **accepted work**, saying nothing about whether the resulting job was authorized or its output safe. Security verification must track to the **workflow's terminal state**.

### Fixture Matrix

| Test | Expected API | Expected Job/Output |
|---|---|---|
| `a1` export `101` | Accepted | File contains order 101 data only |
| `a2` export `101` | Denied or not enqueued | No job, file, or event created |
| `b1` export `101` | Denied or not enqueued | No job, file, or event created |
| `b1` export `201` | Accepted | File contains order 201 data only |
| `a1` export mixed `101,201` | Per batch policy, typically reject/filtered | Order 201 never leaked |
| Role revoked pre-execution | Per agreed policy | Zero unauthorized data delivered |

### Points to Inspect and Fix

- Authorize at request intake and again at execution where policy requires revalidation.
- Carry trusted `tenant` and `order` metadata with integrity protection.
- Scope worker queries instead of running unbounded service credentials.
- Scope artifact buckets/prefixes, presigned URLs, and link ownership.
- Ensure retries and dead-letter queues preserve tenant context.
- Keep tokens and file contents out of audit logs.
- Clean up test files and enforce retention limits.

**A passive ZAP scan over the `202` response will never see data inside the asynchronously generated file.** Verify the workflow with an API/job harness backed by expected oracles and a mock/sandbox queue.

## 42. Classifying Findings, False Positives, and Evidence Gaps

Do not collapse every signal into `CONFIRMED` or `FALSE_POSITIVE`.

| Observation | Appropriate Status | Action |
|---|---|---|
| `a2` session healthy, object 101 owned by `a1`, response leaks private data | `CONFIRMED` in test scope | Remediate, review impact |
| `a2 GET 101` returns 404, yet `a2 GET 102` also 404 due to auth failure | `AUTH_FAILURE / INCONCLUSIVE` | Fix session/fixture |
| Semgrep flags `findById`, yet service checks policy and tests pass | Possible `FALSE_POSITIVE` for occurrence | Document evidence, narrow suppression |
| CodeQL DB missing `OrderRepository` | `SCAN_INCOMPLETE` | Fix build/extraction |
| ZAP Baseline sees zero BOLA alerts | `NOT_TESTED_BY_PASSIVE_PROFILE` | Build role/object tests |
| Valid shared-team policy lets `a2` read `101` | Not a violation if policy proven | Update matrix and reviewer sign-off |
| `a2` reading `101` denied, warm-cache test unexecuted | `PARTIAL_EVIDENCE` | Check cache path if in threat model |
| `b1` holds valid, time-bound cross-tenant delegation | May be valid ALLOW per policy | Verify scope, delegation, and audit |
| `PATCH` returns 403 yet DB mutated | `CONFIRMED_INTEGRITY_VIOLATION` | Fix atomic enforcement |
| Fix merged, yet staging runs old image | `FIX_NOT_VERIFIED` | Retest deployed artifact |

### False Positive Is Not Risk Acceptance

- **False positive:** the detector's claim is untrue in the verified context.
- **Accepted risk:** a real vulnerability persists, accepted by an authorized owner with scope and expiry.
- **Evidence gap:** insufficient measurement to decide, not proven low risk.
- **Fixed verified:** patch and regressions confirmed on the matching artifact.

Never apply a broad `IGNORE` across an entire rule to hide other occurrences.

## 43. Response Procedure Upon Discovering Cross-Tenant Data Exposure

A synthetic staging test and a live incident carry very different requirements. If testing accidentally surfaces real customer data, **stop interacting with that data**, restrict evidence sharing, and trigger the appropriate incident response workflow.

### Technical Response Steps

1. **Halt** out-of-scope testing immediately; do not pull additional private data to "measure scope" without authorization.
2. Notify AppSec / on-call / service owner via restricted incident channels.
3. Protect logs/artifacts under **least privilege**; never paste raw responses into public chats or PRs.
4. Confirm source/build, route, identity, tenant, object, and authorization test details.
5. Assess potential blast radius **using authorized logs and audit trails**, never by querying real objects en masse.
6. If credentials or signed URLs may be exposed, revoke/rotate per procedure.
7. Build the fix at the true enforcement boundary, auditing related queries, caches, exports, and workers.
8. Add regression tests for same-tenant and cross-tenant reads, writes, and side effects.
9. Verify the patched artifact in staging and deploy to production through change control.
10. Track recurrence, run a retrospective, and resolve remaining tenant-isolation gaps.

**Do not make claims of legal breach, live exploitation, or customer blast radius** without verified evidence. External notification, reporting, and legal determinations rest with the incident owner.

### Why Fixing One Endpoint May Not Be Enough

The same `findById` repository helper may serve `GET order`, `invoice`, `export`, and a `notification worker`. Conduct a **root-cause inventory** so fixing route A does not leave route B exposed—while avoiding arbitrary rule edits outside scope lacking regressions and owners.

## 44. Capstone Practice Exercise: Build Matrix, Verify, Fix, and Re-Scan

### Hypothetical Environment

- Spring Boot + Java backend with `OrderController`/`OrderService`/`OrderRepository`.
- Isolated H2 memory or staging DB holding the three synthetic orders `101`/`102`/`201`.
- Identities `a1/T1`, `a2/T1`, `b1/T2` carrying `ROLE_BUYER`.
- Authorized APIs only, with fixture reset support.
- Pinned Semgrep/CodeQL versions if run.
- ZAP Baseline/passive or Access Control Testing **only with explicit approval**.
- Zero production credentials or real customer data.

### Task 1 — Confirm Policy

Write the invariant: buyers read/edit **only own orders in own active tenant**; `DRAFT` allows editing notes; `SUBMITTED` forbids edits. Obtain business owner approval; do not blindly assume real policies are owner-only.

### Task 2 — Build Test Inventory

| ID | Actor | Order | Action/State | Expected |
|---|---|---|---|---|
| `EX-01` | a1/T1 | 101 | Read | ALLOW |
| `EX-02` | a2/T1 | 102 | Read | ALLOW |
| `EX-03` | b1/T2 | 201 | Read | ALLOW |
| `EX-04` | a2/T1 | 101 | Read | DENY |
| `EX-05` | b1/T2 | 101 | Read | DENY |
| `EX-06` | a1/T1 | 201 | Read | DENY |
| `EX-07` | a1/T1 | 101 | PATCH note, DRAFT | ALLOW |
| `EX-08` | a2/T1 | 101 | PATCH note, DRAFT | DENY + no side effect |
| `EX-09` | b1/T2 | 101 | Export | DENY + no output |
| `EX-10` | a2/T1 | 102 | PATCH note, SUBMITTED | DENY |
| `EX-11` | Anonymous | 101 | Read | AUTH_REQUIRED |
| `EX-12` | Expired b1 session | 201 | Read | AUTH_FAILURE |

### Task 3 — Reproduce Pre-Fix

**In the authorized lab only:** run own-object ALLOW tests first; then run `EX-04` and `EX-05`. Record status, response data class, and oracle. If `a2` receives order 101, inspect source for missing authorization. If everything returns 401, do not conclude BOLA.

### Task 4 — Fix

Replace repository `WHERE id = ?` with a scoped query bound to trusted tenant/owner or call a tested policy service. On writes, enforce tenant/owner/state atomically in the update. Never trust `userId`/`tenantId` from raw bodies/headers.

### Task 5 — Regression

Re-run `EX-01…EX-12` on the patched artifact. For mutations/exports, assert **DB/audit/queue/file side effects**. Record failures, skip counts, and reasons.

### Task 6 — Re-Scan with SAST/DAST

- Semgrep flags authorization-sensitive queries/call sites; note rule limits.
- CodeQL checks source extraction and dataflow findings (where queries apply).
- ZAP Baseline checks passive/runtime health; **never treat 0 BOLA alerts as authorization PASS**.
- Run ZAP Access Control Testing per users/rules only when authorized; cross-check findings against the API oracle.
- Never actively scan production for quick "proof."

### Task 7 — Record Release Decision

```yaml
exercise_id: CROSS-USER-TENANT-AUTHZ-008
state: DESIGN_ONLY
service: orderhub
source_ref: synthetic-lab-source
artifact_ref: NOT_DEPLOYED
policy_ref: buyer-owner-only-v1
test_inventory:
  required: 12
  completed_with_valid_evidence: 0
cases:
  EX-01: NOT_RUN
  EX-02: NOT_RUN
  EX-03: NOT_RUN
  EX-04: NOT_RUN
  EX-05: NOT_RUN
  EX-06: NOT_RUN
  EX-07: NOT_RUN
  EX-08: NOT_RUN
  EX-09: NOT_RUN
  EX-10: NOT_RUN
  EX-11: NOT_RUN
  EX-12: NOT_RUN
semgrep: NOT_RUN
codeql: NOT_RUN
zap: NOT_RUN
known_finding: NOT_VERIFIED
evidence_gaps:
  - "HTTP identity mapping and real JWT/session validation"
  - "Cache isolation"
  - "Background export worker authorization"
release_decision: NOT_EVALUATED
reviewer: PENDING
```

**This is a design exercise, not live output.** Learners replace `NOT_RUN` with observed authorized evidence rather than writing PASS solely from reading source code.

### Task 8 — Submit Report

The report includes the test matrix, before/after diffs, regression results, scan versions/source coverage, restricted evidence IDs, triage/risk owner, and a list of **untested paths**. Clearly state whether proof is limited to service-level tests or includes authenticated HTTP staging tests.

## 45. Self-Check Questions

1. **Does one user reading their own order prove BOLA does not exist?** No; that is only an ALLOW control.
2. **Why do you need two users in the same tenant?** To detect broken authorization between two owners sharing the same role.
3. **Why do you need a user in another tenant?** To verify tenant isolation separately from owner isolation.
4. **How does authentication differ from authorization?** One establishes identity; the other establishes permission over actions and resources.
5. **Do two users both holding `ROLE_BUYER` share identical access to all orders?** No; ownership, team, and tenant policies still govern.
6. **Do BOLA and IDOR require guessable IDs?** No; UUIDs still require authorization.
7. **Does a parameterized query automatically prevent BOLA?** No; parameter binding prevents injection, not missing object permissions.
8. **Why is `WHERE id=?` insufficient for private orders?** It fails to bind tenant, owner, and action.
9. **Can you take `userId` from the request body to scope a query?** Not without server-verified identity and authorization.
10. **Is raw `X-Tenant-Id` proof of identity?** No; the server must verify membership.
11. **Does `@PreAuthorize("isAuthenticated()")` verify ownership?** No.
12. **Does Spring `@PreAuthorize` take effect if method security is off?** Never assume; verify configuration.
13. **What can self-invocation cause in Spring proxy-based method security?** Advice may be bypassed; verify with integration tests.
14. **Is owner-only mandatory in every SaaS?** No; shared-team or support delegation policies alter expected outcomes.
15. **If A2 receives 401 when probing A1's order, does that prove proper DENY?** No; the session may have expired.
16. **Which control proves A2 is truly logged in?** A2 successfully reading own order 102.
17. **What does B1 reading own order 201 yet failing to read 101 show?** Supports evidence of cross-tenant isolation on the tested route/state.
18. **Why inspect the response body?** Status 200/403/404 alone does not prove private data stayed hidden.
19. **Why inspect the DB after a write test?** A denial response may be emitted after a side effect already ran.
20. **What must you verify when an API enqueues a 202 job?** Authorization at enqueue time and output/events/files post-execution.
21. **Does patching only `GET /orders/{id}` fix list/export endpoints?** Not guaranteed; every entry path must be verified.
22. **Can an aggregate count leak another tenant's data?** Yes, if left unscoped.
23. **What can bulk APIs miss?** Per-object policies, all-or-nothing semantics, and output isolation.
24. **Do invoice download links need authorization?** Yes; issuance, access, and expiration per policy.
25. **Does a presigned URL automatically stay restricted once a user is revoked?** No; evaluate TTL, revocation, and threat model.
26. **Does GraphQL having one URL mean only one test case is needed?** No; resolvers, fields, actors, and states differ.
27. **What is the risk of caching strictly by order ID?** Serving user A's private cached response to user B.
28. **Is adding tenant to the cache key always enough?** No, if policy distinguishes owners within the same tenant.
29. **Does one DB per tenant automatically solve horizontal owner BOLA?** No.
30. **Does RLS replace all application-layer policy checks?** No; user/team/action checks and context integrity are still needed.
31. **How does BFLA differ from BOLA?** BFLA governs function invocation; BOLA governs object access.
32. **What does BOPLA verify?** Permissions to read/modify specific object properties.
33. **Why keep `state='DRAFT'` inside the `UPDATE` statement?** Reduces check-then-write race risks.
34. **When is support permitted to read another tenant's order?** Only under approved delegation, scope, and permissions.
35. **Can a Semgrep query-review rule conclude BOLA by itself?** No; it flags review sites and has FPs/FNs.
36. **Does a silent CodeQL run refute failed API DENY tests?** No; models and query suites have limits.
37. **Does ZAP Baseline automatically check a multi-user BOLA matrix?** No; passive scanning lacks an ownership oracle.
38. **Does ZAP Access Control Testing send requests and require permission?** Yes; it requires configured users, rules, and approved scope.
39. **Are two 404 responses enough to prove authZ?** Not if the own-object control also fails.
40. **Do MockMvc custom principals test real JWT signatures?** No; that is a unit/integration authZ test—test the auth adapter separately.
41. **Can a SAST scan with 0 alerts despite a missing module be called PASS?** No; `SCAN_INCOMPLETE`.
42. **Does a finding confirmed in the lab prove real customers were affected?** No; impact assessment needs separate evidence.
43. **What should you do if real data appears accidentally?** Stop, restrict evidence, and notify the incident owner rather than probing further.
44. **When can you close `FIXED_VERIFIED`?** Valid patch, ALLOW/DENY/state regressions, healthy scans, matching artifact, and reviewer sign-off.
45. **What is the core takeaway of this lesson?** Use **two identities and an object ownership oracle** to verify trust boundaries, never calling "safe" from a single account or alert count.

## 46. Checklist Before Concluding "Authorization Fixed"

- [ ] Confirmed resource/action business policy with the service owner.
- [ ] At least two users in the **same tenant** with different ownership.
- [ ] At least one user in a **different tenant**.
- [ ] Self-created synthetic fixtures with deterministic owner/tenant/state and reset capability.
- [ ] Zero production data, real credentials, or real customer object IDs used.
- [ ] Target origin and deployment digest fall inside authorized scope.
- [ ] A1 own-object ALLOW passes.
- [ ] A2 own-object ALLOW passes.
- [ ] B1 own-object ALLOW passes.
- [ ] Same-tenant cross-owner DENY verified.
- [ ] Bidirectional cross-tenant DENY verified.
- [ ] Anonymous and expired-session failure controls separated from object authorization.
- [ ] Expected and observed outcomes recorded separately for every check, never inferred.
- [ ] Explicit test authorization obtained before running ZAP Access Control Testing or active tools.
- [ ] Zero ID enumeration outside approved fixtures.
- [ ] Checked response bodies and data classes, not HTTP status alone.
- [ ] Zero private fields, headers, or metadata leaked on deny.
- [ ] For mutations, verified DB/state and async side effects stay unchanged on deny.
- [ ] Action-specific policies verified on `PATCH`/`DELETE`/`approve`/`refund`.
- [ ] Workflow state tests cover `DRAFT`/`SUBMITTED`.
- [ ] Authorization relies on trusted server identity, never raw request headers.
- [ ] Tenant membership verified, supporting revocation and context switching.
- [ ] SQL queries on private objects scoped by tenant and owner/policy.
- [ ] Parameter binding never confused with object authorization.
- [ ] List/search/count/pagination endpoints leak no cross-tenant info.
- [ ] Batch operations enforce per-object permission checks.
- [ ] File downloads, exports, and presigned URLs enforce permissions and expiry.
- [ ] GraphQL resolvers, nested fields, and mutations enforce policy.
- [ ] Cache keys and responses retain tenant/owner context.
- [ ] Warm-cache cross-user tests and invalidation checks run where relevant.
- [ ] Queue workers do not use service accounts to bypass caller policy.
- [ ] Both enqueue and job output enforce authorization per contract.
- [ ] Support delegation includes scoping, expiry, and audit logging.
- [ ] Row-level security / DB config verified if used by the product.
- [ ] Post-fix tests ran against exact patched source and deployment artifact.
- [ ] Fixture/auth health checks prevent negative tests from passing falsely.
- [ ] Regression tests not skipped merely due to transient CI failures.
- [ ] Semgrep rules, targets, parse health, and limitations documented.
- [ ] CodeQL database, source coverage, and query suite match stated conclusions.
- [ ] ZAP Baseline/passive never cited as proof against BOLA.
- [ ] Access-control scanner users and rules have owners and permission.
- [ ] Report parsers never coerce schema errors into zero findings.
- [ ] Triage separates confirmed flaws, false positives, accepted risks, and evidence gaps.
- [ ] Zero blanket suppressions hiding authorization alerts.
- [ ] Source-to-root-cause inventory covers related APIs, exports, and jobs.
- [ ] Before/after findings, test IDs, and policy revision recorded.
- [ ] Reviewer sign-off, status decision, and audit timestamp recorded.
- [ ] Known limitations and untested tenant/role/state combinations documented.
- [ ] Incident response triggered if any sign of real data exposure appears.
- [ ] Raw requests/responses, cookies, bearer tokens, and PII kept strictly in restricted stores.
- [ ] Public summaries contain minimal data and access-appropriate links.
- [ ] CI/CD gate separates `TEST_INCOMPLETE`, `SCAN_INCOMPLETE`, and `BLOCK_SECURITY`.
- [ ] Never mark `FIXED_VERIFIED` without complete expected/observed evidence.
- [ ] Did not modify `menu-detail-status.yml` or artifacts outside the assigned lesson.
- [ ] Lesson not yet passed through STEP 6 academic Content QA.

## 47. References and Implementation Limitations

These official resources help learners cross-check concepts and procedures against **your actual tool versions**:

- **OWASP API Security Top 10, API1:2023 Broken Object Level Authorization:** https://api-security.owasp.org/editions/2023/en/0xa1-broken-object-level-authorization/
- **OWASP API3:2023 Broken Object Property Level Authorization:** https://api-security.owasp.org/editions/2023/en/0xa3-broken-object-property-level-authorization/
- **OWASP API5:2023 Broken Function Level Authorization:** https://api-security.owasp.org/editions/2023/en/0xa5-broken-function-level-authorization/
- **OWASP Authorization Cheat Sheet (deny by default, authorize every request):** https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html
- **OWASP Authorization Patterns (enforce near protected resources):** https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Patterns_Cheat_Sheet.html
- **OWASP Web Security Testing Guide, authorization testing:** https://owasp.org/www-project-web-security-testing-guide/
- **Spring Security method-level authorization:** https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html
- **Spring Framework `JdbcTemplate`:** https://docs.spring.io/spring-framework/reference/data-access/jdbc/core.html
- **Semgrep rules and testing:** https://semgrep.dev/docs/writing-rules/overview
- **CodeQL Java/Kotlin query reference:** https://codeql.github.com/codeql-query-help/java/
- **ZAP Access Control Testing add-on:** https://www.zaproxy.org/docs/desktop/addons/access-control-testing/
- **ZAP Baseline Scan (passive):** https://www.zaproxy.org/docs/docker/baseline-scan/

**Important Note:** OWASP API Security Top 10 "2023" is cited to label API1/API3/API5; do not treat it as perpetually the newest edition at every future date. Class names, annotations, queries, add-ons, and statuses in examples are **teaching models**; verify exact Spring/Java/CodeQL/Semgrep/ZAP versions before deploying. Codes such as `R-DENY-02`, `FIXED_VERIFIED`, or `SCAN_INCOMPLETE` are **conventions in this lesson**, not unified outputs across all three scanners.

**Conclusion:** Authorization bugs that surface between two users or two tenants rarely hinge on whether a request **was logged in**; they hinge on whether the server **verified the actor may perform this action on that exact object, tenant, and workflow state**. An application can return exact data to each owner when tested individually yet still leak records when another user passes the same object ID, when a cache is warm, or when a background worker runs under an overly broad service account.

The reliable remedy is **confirm policy and ownership oracle → create at least two users in the same tenant and one in another tenant → test ALLOW/DENY/AUTH_FAILURE → inspect responses and side effects → patch with trusted identity and object-scoped authorization → check lists/writes/exports/caches/jobs → run regressions on the patched artifact → interpret SAST/DAST within their real boundaries**. Semgrep/CodeQL illuminate code and review paths, while ZAP and API tests observe runtime behavior when authorized—yet **a business authorization oracle with multi-identity synthetic data** is what directly answers "can user B read or alter user A's data?" Explicitly documenting every evidence gap and closing `FIXED_VERIFIED` strictly within verified scope keeps CI/CD from creating a false sense of security.

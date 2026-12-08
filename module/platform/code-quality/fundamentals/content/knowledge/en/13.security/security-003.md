# Access Control and the Principle of Least Privilege

> **Chapter:** Security  
> **Module:** Code Quality Fundamentals (`CODE_QUALITY_FUNDAMENTALS`) — understanding the properties that determine whether source code is reliable, understandable, and maintainable.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **authentication** from **authorization** and verify permissions at the function, object, and property levels.
2. Express an access policy based on **subject – resource – action – context**, without relying on a UI hiding a button.
3. Understand the roles and limits of **RBAC**, **ABAC**, **ReBAC**, organization-scoped (*tenant*) permissions, and combined policies.
4. Apply the **principle of least privilege**, **deny by default**, and **separation of duties** from APIs and services down to database accounts and background jobs.
5. Write Java logic checking per-object permissions; understand why repository filtering, atomic writes, and minimal-field DTOs also matter.
6. Build a test matrix defending against cross-account access, cross-tenant access, role escalation, and access in invalid business states.
7. Explain the limitations of an authorization test: testing a policy function does not by itself prove every API path invokes that function.

## 1. A Feature That Works Correctly Can Still Be Insecure

Suppose an API returns order details:

~~~http
GET /orders/42 HTTP/1.1
Authorization: Bearer <valid-token>
~~~

User A can view their own order #42. That is correct behavior **in the authorized case**. However, if user B changes the ID in the URL to `42` and also receives A's order data, the application has breached security even though both users are logged in.

There are two independent questions:

- **Authentication:** Which identity does the request represent? Is the login proof or token valid?
- **Authorization:** Is that identity permitted to perform the **specific action** on the **specific resource** in the **current context**?

Successful authentication does not automatically grant permission to view all data. Nor can you infer from whether a user sees or does not see a button in the UI that the backend will reject unauthorized operations.

Within code quality scope, sound access control makes systems **reliable** because data and actions are protected, **understandable** because policies have clear places of responsibility, and **maintainable** because permissions can be updated without missing call paths.

### Three Control Levels to Distinguish

| Level | Question | Common Bug |
| --- | --- | --- |
| **Function-level** | Is the user allowed to invoke refund, admin, or export operations? | Regular user successfully calls a staff-only endpoint |
| **Object/record-level** | Is the user allowed to read/edit **order 42**? | Changing the ID to view someone else's order (*BOLA/IDOR*) |
| **Property/field-level** | Which **fields** of the object may the user read or edit? | Returning internal payment details or allowing edits to `paid=true` |

An API can pass function-level checks yet fail at the object level: the `CUSTOMER` role is allowed to call `GET /orders/{id}`, yet should only view their own orders. Similarly, having permission to read an order does not automatically grant permission to view all internal fields of that order.

## 2. Permission Decision Model: Subject, Action, Resource, Context

Permission checks can be expressed through one consistent question:

> **Is subject S permitted to perform action A on resource R in context C?**

| Component | Example in an Order System |
| --- | --- |
| **Subject / principal** | Customer `alice`; staff `support-7`; order-sync service |
| **Action** | `order:read`, `order:update-address`, `order:refund`, `order:export` |
| **Resource** | Order `42` owned by customer `alice`, tenant `shop-a` |
| **Context** | Active tenant, order status, assigned support shift, permission expiration |
| **Decision** | Allow, deny; sometimes additional obligations like audit/approval |

A policy can be stated in natural language:

> "Customers may read summaries of orders belonging to the same tenant and owned by them. Support staff with `orders:read:tenant` may read orders within their assigned tenant; no one automatically views another tenant's orders."

This policy is clearer than "if role `USER`, allow read." It identifies the **object**, **action**, and **tenant boundary**. If a refund feature exists, a **separate policy** must govern that action, potentially depending on payment status, limits, and approvals.

### Illustrative Permission Matrix

| Subject | Read own order | Read another's order in same tenant | Edit own order address in DRAFT status | Issue refund |
| --- | :---: | :---: | :---: | :---: |
| Authenticated customer | Yes | No | Yes | No |
| Support staff with tenant read permission | Per permission | Yes | Not by default | Not by default |
| Authorized refund staff | Per permission | Per permission and scope | Not by default | Conditional, bounded, and audited |
| Subject from another tenant | No | No | No | No |
| Unauthenticated | No | No | No | No |

This is only an illustrative policy; real systems must define permissions based on business requirements and applicable regulations. **A role label does not by itself spell out object or operation boundaries.**

## 3. Deny by Default and the Principle of Least Privilege

**Deny by default:** Without valid evidence of permission, do not perform the operation. A connection failure to an authorization service must never accidentally turn into "allow" (*fail open*).

**Least privilege:** Grant only the permissions needed to complete a defined task, within the necessary resource scope, time window, and conditions.

**Check on every access path:** REST APIs, background jobs, admin interfaces, exports, webhooks, GraphQL resolvers, or batch operations must all adhere to appropriate policies. Protecting one controller while leaving another method going straight to the repository creates a bypass.

**Separation of duties:** For high-impact actions, one person should not necessarily both create and approve the same transaction. This goes beyond merely reducing permission counts; it may require confirmation from two independent subjects.

Examples of least privilege:

| Grantee | Overly Broad Permission | Narrowing Direction |
| --- | --- | --- |
| Customer | Read all orders once logged in | Only orders within their own access scope |
| Support staff | View all tenants and edit every field | Only assigned tenants/cases; read-only required fields by default |
| Email-sending service | DB account with full write/delete on orders | Read only data needed to build notifications; no permission to alter prices |
| Report export job | Read all personal data across all environments | Only permitted datasets/report scope and required time window |
| Deployment account | Permanent admin across all environments | Per-environment, time-bounded deployment rights; high privileges controlled |
| API token | Broad non-expiring permissions | Narrow scopes, reasonable lifetime, revocation mechanism, and monitoring |

"Granting the least privilege" does not mean denying everything until the system becomes unusable. Permissions must be **sufficient for valid business tasks**, without expanding them "just in case" without oversight.

## 4. RBAC, ABAC, and ReBAC: Choosing How to Model Permissions

### 4.1. RBAC — Role-Based Access Control

**Role-Based Access Control** assigns permissions to roles, and assigns roles to users.

~~~text
alice → CUSTOMER → order:read-own
support-7 → SUPPORT → order:read-assigned
refund-2 → REFUND_AGENT → order:refund-limited
~~~

RBAC helps group permissions and simplifies administering familiar job functions. However, if you only check the `SUPPORT` role without knowing which tenant or orders a staff member is assigned to, RBAC can be too coarse-grained.

### 4.2. ABAC — Attribute-Based Access Control

**Attribute-Based Access Control** evaluates attributes of the subject, resource, action, and context.

Example:

~~~text
ALLOW order:update-address
WHEN actor.id == order.ownerId
 AND actor.tenantId == order.tenantId
 AND order.status == DRAFT
 AND actor.isActive == true
~~~

ABAC policies express state-dependent and scope-dependent permissions. In return, attribute sources must be managed reliably: if `actor.tenantId` is arbitrarily supplied by the client, a strict-looking policy remains insecure.

### 4.3. ReBAC — Relationship-Based Access Control

**Relationship-Based Access Control** evaluates established relationships, such as `user → member-of → organization`, `agent → assigned-to → ticket`, or `document → shared-with → team`.

ReBAC works well for shared documents, organizational trees, and hierarchical permissions. However, relationships change: update timing, revocation, and permission data consistency must be defined.

### 4.4. Practical Combination

A system can use **RBAC to determine action categories**, **ABAC to check record attributes**, and **ReBAC to verify assignment relationships**. Do not choose a model just for its name; start from actual policies.

| Need | Often Useful Model | What Must Be Checked |
| --- | --- | --- |
| Only accountants can issue invoices | RBAC | Is the role assigned to the right people? |
| Customer edits address only on own DRAFT order | ABAC | Are owner, tenant, and status verified server-side? |
| Staff view only assigned tickets | ReBAC or ABAC | Is the assignment relationship still active? |
| Tenant admin manages only current tenant | RBAC + tenant condition | Can admin rights spill across tenants? |
| Approve refunds above limit | Combined policy and approval workflow | Limits, approver identity, and independence |

## 5. Placing Controls at Trust Boundaries

Consider a request flow:

~~~mermaid
flowchart LR
    C["Untrusted client"] --> A["API: authenticate request"]
    A --> P["Policy: check action/resource"]
    P --> S["Service: preserve business invariants"]
    S --> R["Repository: scope query by tenant/permission"]
    R --> D[("Database")]
    S --> O["DTO: return only permitted fields"]
    O --> C
    P -. "Controlled audit" .-> L["Log / monitoring"]
~~~

Controls at each layer have different responsibilities:

1. **API/ingress:** Verify tokens/sessions, check endpoint access permissions, validate basic inputs.
2. **Application/service:** Decide whether an **action on a specific object** is permitted; keep policy close to the use case.
3. **Repository/data access:** Constrain tenant and record scope directly in the query; avoid loading or modifying broadly and filtering haphazardly afterward.
4. **Response mapping:** Never return an entire entity containing internal fields or secrets when the client only needs a summary.
5. **Infrastructure:** Restrict database/service account privileges, manage secrets, monitor access, and handle revocation.

This is **defense in depth**, not a reason to duplicate divergent versions of the same policy everywhere. Business decisions should have a **consistent rule source**, while other layers reinforce appropriate boundaries.

**Critical trust boundary:** `userId`, `tenantId`, `role`, and `isAdmin` placed in URLs/bodies/arbitrary headers can be altered by the client. They must never become identity or permissions on their own. Client input is only a request; identity and permission scope must come from a **server-verified authentication context**, potentially combined with authorization data from a trusted source.

## 6. Java Example: Order and Tenant Authorization

Suppose a Java application is multi-tenant. Each order belongs to a tenant and has an owner. The "View order summary" API must ensure:

- Users only view orders belonging to their authorized tenant.
- Order owners can view their own order summaries.
- Staff with the `orders:read:tenant` permission can view order summaries within the same tenant, **not automatically across all tenants**.
- The response includes only order ID and amount due; shipping address and internal data must not be returned at this endpoint.
- When a resource does not exist or lacks permission, the public response may intentionally avoid disclosing order existence, per API policy.

### 6.1. Types and Service with Clear Contracts

Java 17 example:

~~~java
import java.util.Objects;
import java.util.Optional;
import java.util.Set;

record Actor(String userId, String tenantId, Set<String> permissions) {
    Actor {
        Objects.requireNonNull(userId, "userId");
        Objects.requireNonNull(tenantId, "tenantId");
        if (userId.isBlank() || tenantId.isBlank()) {
            throw new IllegalArgumentException("Invalid authenticated identity");
        }
        permissions = Set.copyOf(permissions); // Non-null, immutable snapshot.
    }
}

record Order(
        long id,
        String tenantId,
        String ownerId,
        long amountDueVnd
) {}

record OrderSummary(long id, long amountDueVnd) {}

interface OrderRepository {
    Optional<Order> findByIdAndTenant(long orderId, String tenantId);
}

final class OrderReader {
    private final OrderRepository repository;

    OrderReader(OrderRepository repository) {
        this.repository = Objects.requireNonNull(repository);
    }

    Optional<OrderSummary> read(Actor actor, long orderId) {
        Objects.requireNonNull(actor, "actor");

        return repository.findByIdAndTenant(orderId, actor.tenantId())
                .filter(order ->
                        actor.tenantId().equals(order.tenantId())
                        && (actor.userId().equals(order.ownerId())
                        || actor.permissions().contains("orders:read:tenant")))
                .map(order ->
                        new OrderSummary(order.id(), order.amountDueVnd()));
    }
}
~~~

In the example:

1. `Actor` is a **server-side authenticated/trusted object**. Never build `Actor` by directly trusting `userId`, `tenantId`, or `permissions` sent by the client in JSON.
2. The repository has a `findByIdAndTenant` contract to exclude cross-tenant records at the data layer. The service then verifies owner or permission per policy.
3. The `orders:read:tenant` permission **only applies within the Actor's tenant**, not as a system-wide read permission.
4. `OrderSummary` controls output fields; adding new fields must be reviewed against data-disclosure goals.
5. `Optional.empty()` merges "not found / not disclosed" at the **public read interface** under an existence-hiding policy; internally, a separate audit mechanism is needed if denied accesses must be distinguished.
6. `Actor` has an immutable reference to its permission set, yet **does not by itself handle mid-session permission revocation**. Source and validity lifetime of permissions must be explicitly designed.

The snippet illustrates core contracts and does not itself implement token authentication, HTTP status codes, auditing, or databases. Those parts must be integrated and tested at real boundaries.

### 6.2. Data Queries Must Constrain Scope Themselves

The implementation of `findByIdAndTenant` must ensure tenant filtering is actually applied. With parameterized SQL:

~~~sql
SELECT id, tenant_id, owner_id, amount_due_vnd
FROM orders
WHERE id = ? AND tenant_id = ?;
~~~

The `tenant_id` value must come from the verified context. Never do this:

~~~java
// Wrong: tenantId is taken directly from the caller's query parameter
// and used instead of the actual tenant they are authorized for.
String tenantId = request.getParameter("tenantId");
return repository.findByIdAndTenant(orderId, tenantId);
~~~

Using `PreparedStatement` or parameterized query APIs reduces SQL injection in value positions, yet **does not replace authorization**. A parameterized query can still read the wrong tenant if the tenant parameter comes from an untrusted source.

For **listing or searching multiple records**, tenant and permission scopes must be applied directly in the query before pagination. Fetching 100 orders and filtering in memory can corrupt total pages, record counts, or statistics while having already loaded unauthorized data.

### 6.3. Permissions Are Action-Conditioned, Not Static User Properties

Permission to **read an order** does not mean permission to **edit the address**, **approve a refund**, or **delete the order**. An action may also depend on state:

~~~text
ALLOW order:update-address
IF actor.id == order.ownerId
 AND actor.tenantId == order.tenantId
 AND order.status == DRAFT
~~~

For refund actions, conditions might add a dedicated permission, amount limits, time windows, `PAID` status, and an independent approver. Never turn `orders:read:tenant` into a "blanket permission for every action on orders."

## 7. Testing Authorization Code: Allow When Permitted, Deny When Not

Unit tests can verify the **policy logic** of `OrderReader` in the example. The test uses a fake repository, which must preserve the contract's tenant policy:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import java.util.List;
import java.util.Set;

class OrderReaderTest {
    private final List<Order> orders = List.of(
            new Order(42L, "shop-a", "alice", 240_000L),
            new Order(43L, "shop-a", "bob", 150_000L),
            new Order(42L, "shop-b", "carol", 990_000L)
    );

    private final OrderRepository fakeRepository = (orderId, tenantId) ->
            orders.stream()
                    .filter(order -> order.id() == orderId)
                    .filter(order -> order.tenantId().equals(tenantId))
                    .findFirst();

    private final OrderReader reader = new OrderReader(fakeRepository);

    @Test
    void ownerCanReadOwnOrder() {
        Actor alice = new Actor("alice", "shop-a", Set.of());

        assertEquals(
                new OrderSummary(42L, 240_000L),
                reader.read(alice, 42L).orElseThrow());
    }

    @Test
    void anotherCustomerInSameTenantCannotReadIt() {
        Actor bob = new Actor("bob", "shop-a", Set.of());

        assertTrue(reader.read(bob, 42L).isEmpty());
    }

    @Test
    void supportPermissionDoesNotCrossTenant() {
        Actor support = new Actor(
                "support-1", "shop-b", Set.of("orders:read:tenant"));

        assertEquals(
                new OrderSummary(42L, 990_000L),
                reader.read(support, 42L).orElseThrow());
        assertTrue(reader.read(support, 43L).isEmpty());
    }

    @Test
    void sameTenantSupportCanReadOtherOwnersOrder() {
        Actor support = new Actor(
                "support-2", "shop-a", Set.of("orders:read:tenant"));

        assertTrue(reader.read(support, 42L).isPresent());
    }
}
~~~

The test `supportPermissionDoesNotCrossTenant` shows that `orderId = 42` can repeat across tenants in the example; tenant-scoped querying selects the right record. It also verifies that staff in `shop-b` cannot read order `43` which exists only in `shop-a`.

**Limitations:** This test does not prove that:

- The API builds `Actor` from a valid token rather than a spoofed body/header.
- Every endpoint, job, and export goes through `OrderReader` or an equivalent policy.
- The real repository implementation includes `WHERE tenant_id = ?`.
- JSON responses do not accidentally return an entity with sensitive fields.
- Permission revocation takes effect at the right time.

Therefore, API/integration tests with a real database and two identities/tenants are essential for real boundaries. Those tests complement rather than replace policy unit tests.

## 8. Controlling Write Operations and State Races

Permission decisions often depend on **resource state**: only orders in `DRAFT` allow address edits. If a service reads state, checks permissions, and writes later, state may have changed due to another request. This is a **time-of-check/time-of-use (TOCTOU)** risk.

A complementary technique is attaching the relevant conditions directly to an **atomic database update**:

~~~sql
UPDATE orders
SET shipping_address = ?
WHERE id = ?
  AND tenant_id = ?
  AND owner_id = ?
  AND status = 'DRAFT';
~~~

`tenant_id` and `owner_id` must come from the verified authentication context, not directly from a client-claimed payload. When affected rows equal 0, the application must handle it per contract: it may not exist, lack permission, or no longer be in an allowed state.

This suits **simple owner and single-status policies**. For staff permissions, two-step approvals, or complex relationships, `UPDATE` conditions and transactions must be designed accordingly; no single SQL template fits every system.

Additional concerns:

- **Mass assignment:** Never bind raw JSON directly onto an entity if the client is only allowed to edit `shippingAddress`; fields such as `ownerId`, `paid`, and `amountDueVnd` must be controlled separately.
- **Checks on PUT/PATCH/DELETE:** Many systems protect `GET` while overlooking write operations or batch endpoints.
- **Concurrent updates:** Depending on policy, version/optimistic locking may be needed to keep one request from overwriting newer data.
- **Side effects outside the DB:** If a payment request or email has already been sent, rolling back the DB will not undo external systems; appropriate state tracking and compensation are required.
- **Mid-processing permission revocation:** Define when permissions are checked and how long-running jobs behave; checking only at the start may not suffice.

## 9. Tenant Boundaries Are Not UI Filters

In multi-tenant systems, a common error is assuming that because a user selected a tenant in the UI, they have been granted that tenant.

For example, the client sends:

~~~json
{
  "tenantId": "shop-b",
  "orderId": 42
}
~~~

If the server uses this `tenantId` to look up and return the order without verifying the identity's permissions on `shop-b`, users can simply pick another organization to access data.

Safe approach:

1. Authenticate identity.
2. Verify the user or service **is authorized for the selected tenant**.
3. Build the permission context from verified data, never taking payload permissions as truth.
4. Force every query/write to use that tenant.
5. Ensure background flows, caches, exports, and attachments also enforce the right scope.
6. Test with at least two tenants and data sharing identical or similar IDs.

**Database Row-Level Security (RLS)** can increase defense if appropriate and properly configured. However, you must inspect DB role privileges, RLS policies, per-connection tenant context, and **connection pool reuse** to avoid leaking a previous request's tenant context. Never treat enabling a DB feature as proof that the entire application isolates tenants.

## 10. Least Privilege Across Services, Databases, and Infrastructure

Access control does not apply solely to end users. Every service account, background process, and database privilege is a **subject** needing its own policy.

### 10.1. Service and Database Accounts

Suppose a confirmation-email service only needs to read order ID, email address, and delivery status. Granting its database account full `SELECT/INSERT/UPDATE/DELETE` across all tables lets a compromise of that one component spread to unrelated data.

Depending on architecture, you can:

- Grant read-only access or read via a view containing only permitted fields.
- Omit delete/modify permissions on business data if the service does not need them.
- Use separate identities for runtime, migrations, administration, and support tasks.
- Separate permissions between test environments and production.
- Limit resources, network reach, and secrets accessible to the workload.

Conceptual DB privilege example (exact syntax and enforcement depend on the DBMS):

~~~sql
-- Illustrates permission intent, not a script to apply verbatim.
GRANT SELECT ON order_notification_view TO notification_service;
-- Do not grant UPDATE/DELETE on orders to notification_service.
~~~

Do not apply an illustrative `GRANT` directly without checking inherited roles, schemas, views, and the actual DBMS permission model.

### 10.2. Token Scopes and Validity Lifetime

An access token may carry a scope like `orders:read`, yet scope **is insufficient** to conclude all orders can be read. Subject, tenant, ownership, and business policy checks are still needed.

For tokens/credentials:

- Verify signatures or corresponding auth mechanisms, issuer, audience, expiration, and usage constraints per contract.
- Issue the narrowest scopes; distinguish read, write, export, and admin privileges.
- Avoid reusing one privileged token across multiple services that do not need the same permissions.
- Design revocation/rotation and handle locked accounts, staff transfers, or ended assignments.
- Never place tokens and secrets in logs, public URLs, or unnecessary responses.

**An unexpired JWT does not by itself prove its embedded permissions remain valid** if the system requires immediate revocation. Define how permission decisions are fetched or refreshed, cache durations, and acceptable revocation latency.

### 10.3. Temporary Elevated Privileges and Emergency Situations

Some tasks need elevated privileges, such as incident response. Sound design typically limits **who**, **what they can do**, **for how long**, and **why**, alongside appropriate approval/audit trails. Temporary elevated access (*just-in-time access*) or well-defined emergency paths (*break-glass*) can be used.

Do not create a shared "super admin" account with no access history just for operational convenience. Equally, do not eliminate needed incident-recovery capability; the principle is **purposeful, time-bounded, and traceable privilege**.

## 11. Returning Errors and Logging Access Without Leaking Data

When unauthorized, the server must deny the action. Yet **what to return to the client** and **what to log internally** are two distinct questions.

| Case | Common HTTP Handling | Considerations |
| --- | --- | --- |
| No valid identity | `401 Unauthorized` with appropriate auth mechanism | Do not leak tokens or credentials |
| Valid identity lacking permission | `403 Forbidden` | May indicate the action is forbidden |
| Resource missing or existence should not be revealed | `404 Not Found` per policy | Prevent ID enumeration and owner inference |
| Action invalid due to business state | `409 Conflict` or contract-defined code | Do not confuse with auth failure or not-found |
| Authorization service unavailable | Handled per fail-safe policy | Never default to allowing access to "keep service up" |

Choosing `403` or `404` depends on API goals and data-leakage minimization policy. Keep observable behavior consistent; if preventing resource enumeration, do not merely mask the message while leaking existence through other channels.

### What Should Audit Logs Record?

An event can record:

- Request or operation correlation ID.
- Verified identity (or appropriate reference), action, and resource type.
- Allow/deny decision and server-controlled reason code.
- Timestamp, tenant scope, and policy enforcement point.
- Approval or temporary-privilege details if business rules require.

Do not log full tokens, passwords, payloads containing personal data, or shipping addresses just to "have enough logs." Read access, retention periods, and exports of audit logs must also be controlled.

**Auditing does not replace authorization:** logging an unauthorized action after letting it happen does not prevent damage. **Authorization does not replace auditing:** for high-value operations, knowing who did what is necessary for investigations and compliance.

## 12. A System with Multiple Paths Needs One Consistent Policy

A correct policy inside a service that goes uncalled from a secondary endpoint remains a vulnerability. Paths to inspect:

| Access Path | Commonly Overlooked Details |
| --- | --- |
| REST/GraphQL API | Other resolvers or routes missing resource-level checks |
| Lists, search, statistics | Filtering only after pagination; total counts disclosing out-of-scope data |
| CSV/PDF/report exports | View permission does not imply permission to export all fields |
| File attachments | Direct download links bypassing parent order permission checks |
| Batch operations | Permitted on one ID while failing to check every element in the list |
| Background jobs/webhooks | Lacking clear service identity, using overly broad admin rights |
| Cache | Cache keys missing tenant or permission; serving cached data to another subject |
| Events/notifications | Emitting events with inappropriate data to unauthorized consumers or channels |
| Admin/debug endpoints | Relying on hidden paths without real authentication and authorization |

For instance, a cache key using only `orderId` can be dangerous if the same ID exists across tenants or output depends on field-level permissions. Design cache keys and lifetimes around **data scope and permission policy**, or cache only subject-independent content via demonstrably safe mechanisms.

For exports, authorize **before running large queries**, rather than exporting everything and filtering part of the file at the end. When a list mixes permitted and unpermitted items, the contract must specify whether to **reject the whole request** or process item-by-item without leaking information.

## 13. Risk-Matrix Authorization Testing

Do not only test "admin calls API successfully." Access testing must cover **denied scenarios** and subtle boundaries.

### 13.1. Essential Matrix for an Order-Read API

| Scenario | Expectation |
| --- | --- |
| Order owner, same tenant, valid token | Receives only permitted fields |
| Another customer in same tenant knowing the order ID | Denied or not-found response per policy |
| Customer with ID belonging to another tenant | Receives no data and no sensitive fields leaked |
| Staff with read permission in tenant A | Reads within A per policy; cannot read tenant B |
| Staff with export permission only, not order-read permission | Does not implicitly inherit read permission unless granted by policy |
| Invalid, expired, or revoked token/session | Not accepted as a valid identity per design |
| Client sends `isAdmin=true` or another `tenantId` | Does not alter server-verified permissions |
| Permission check service errors out | Does not grant unauthorized access; logs error for handling |
| API returns an error | Does not leak sensitive information/internal details |
| API succeeds | Contains no unpermitted fields; no cross-tenant data mixed in |

### 13.2. Matrix for Write Operations and Permission Lifecycle

| Scenario | Expectation |
| --- | --- |
| Owner edits address when order is DRAFT | Succeeds if all conditions met |
| Owner edits address when order is PAID/SHIPPED | Rejected per state rule |
| Another user edits address by changing `orderId` | Rejected |
| Client includes `paid=true` or `ownerId` in DTO | Unauthorized writes to these fields are blocked |
| Two requests race to change state | Permission/state conditions are not bypassed at commit time |
| Staff permission just revoked | New permission decision follows validity/revocation policy |
| Batch call with multiple IDs, one out of scope | Behaves per all-or-nothing or partial policy |
| Policy changes while background job still runs | Clear re-check point or permission lifetime |
| Downloading attachment via direct URL | Corresponding permission checked, or scoped/expiring link used |
| Calling API via secondary integration path | Policy is not bypassed |

### 13.3. Choosing the Right Test Level

- **Unit tests:** verify policy matrices like `owner/tenant/action/status`, boundary cases, and deny-by-default.
- **API/integration tests:** verify middleware builds a trusted identity, services enforce checks, repositories filter the right tenant, and status codes and DTOs match contracts.
- **Database tests:** verify real queries, transactions, update constraints, and RLS configurations if present.
- **Contract tests:** verify clients understand `401/403/404` and returned data; permissions may evolve across API versions.
- **Authorized security assessments:** high-risk flows may require deeper testing or independent review per organizational process.

**High code coverage does not prove absence of BOLA/IDOR.** A test suite can execute every statement without including a second account, second tenant, or ID-swapping scenario. What must be verified is the **real effect of the policy across access paths**.

## 14. Combining Security with Understandable Code Structure

In a code quality module, security should not become a tangled web of scattered `if` conditions that are hard to locate or verify. Good structure typically features:

1. **Clear action contracts:** `readOrder`, `updateShippingAddress`, and `refundOrder` are distinct operations rather than one `isAdmin` flag bypassing all rules.
2. **Trusted identity source:** a single place normalizing authentication data instead of each controller guessing from the request.
3. **Centralized policy at reasonable scope:** permission decisions are named and tested independently; avoid overbuilding a hard-to-understand "mega policy engine" while the system is still simple.
4. **Data-scope-protecting repositories:** queries include verified tenant and constraints; writes manage concurrency.
5. **Intentional DTOs and serializers:** return only fields needed for the use case.
6. **Measured audit logging:** supports investigation without leaking sensitive data.
7. **Tests targeting forbidden behavior:** create opposing data and identities, not just happy paths.

For example, a method like this is hard to review:

~~~java
// Anti-pattern: multiple shortcut flags untied to specific resources.
if (isAdmin || trusted || bypassCheck || userLoggedIn) {
    return orderRepository.findById(orderId);
}
~~~

Names like `trusted` or `bypassCheck` do not explain **who granted access**, **what permission**, or **for which resource**. In a fix, define a policy taking clear authenticated inputs, resource, and action; every exception must have a documented reason and controlled scope.

### Questions to Ask in Code Review

- "Is this `ADMIN` role **system-wide** or tenant-only?"
- "Where do `userId` and `tenantId` come from—verified or client-claimed?"
- "Is permission checked on the **specific record** or only at the endpoint?"
- "Do export, update, batch, and file-download routes pass through equivalent policies?"
- "If the permission service times out, does the application deny access?"
- "Are revoked permissions cached in tokens/caches for too long?"
- "When two requests run concurrently, does the service check still hold at write time?"
- "Which test proves one customer cannot read/edit another customer's order?"

Asking concrete questions makes reviews verifiable, instead of merely commenting "needs better security."

## 15. Common Misconceptions

**"Logged in means allowed to use the API."** Authentication only identifies the subject; authorization governs each action on each resource.

**"Frontend hiding a button is enough."** Clients can send arbitrary HTTP requests. Permission decisions must be enforced server-side.

**"Just needing the `USER` or `SUPPORT` role."** Roles alone often omit object, tenant, state, and limit boundaries.

**"Using `PreparedStatement` prevents cross-tenant access."** Parameterized queries prevent SQL injection in values; they do not verify the caller is allowed to use the supplied tenant.

**"Admins must have permission for everything."** There are different admin types and scopes. A tenant admin is not automatically a global admin; elevated rights must be explicitly defined.

**"Returning no secret fields means no permission check needed."** Even an order ID, amount, or status can be unauthorized data.

**"Checking permissions only on GET is enough."** PATCH, DELETE, batch, export, and background tasks can have greater impact.

**"Caches and background jobs don't need authorization since they run on the backend."** They still handle scoped identities and data; lacking controls can expose data or perform over-privileged actions.

**"Policy tests are green, so every endpoint is safe."** HTTP boundaries, authentication, real repositories, and all relevant call paths must still be checked.

**"When authorization fails, temporarily allow access to avoid downtime."** Failing open turns operational glitches into unauthorized access. Pre-designed safe fallback policies are needed.

## 16. Case Studies

### Case A — Order Detail API

A controller verifies a token, then calls `orderRepository.findById(orderId)` and returns the full entity.

Identify: what object-level flaw can occur; what extra data could be leaked; what source should provide the tenant; and **two test levels** that should be added.

### Case B — Multi-Store Support Staff

A staff member is granted the `SUPPORT` role to assist store A. They change parameter `tenantId=B` and read store B's orders.

Propose a policy covering subject, action, resource, and context. Which decision must be enforced at the API/service? Which filter must exist in the data query? Which test proves the role does not cross tenants?

### Case C — Raced State Update

Users may edit the address of a `DRAFT` order. After the service checks, another request transitions the order to `SHIPPED`; the first request still writes the address.

Explain the TOCTOU risk and propose a conditional database operation protecting the rule at write time. How should a 0-row update result be handled?

### Case D — Over-Privileged Service Account

An email-sending service has a database account permitted to delete the orders table and read the entire users table.

List the permissions truly needed, permissions to remove, how to control secrets, and monitoring signals that help detect abuse.

## 17. Self-Check Questions

1. How do authentication and authorization differ? Why does verifying a valid token not replace checking ownership?
2. A customer is permitted to call `GET /orders/{id}`. What condition is still missing before concluding they may read order `42`?
3. Distinguish RBAC, ABAC, and ReBAC with one example each.
4. Why must the `SUPPORT` role be paired with a tenant scope or assigned task?
5. In the Java example, why must `Actor` be built from a verified context rather than the request body?
6. Does SQL `WHERE tenant_id = ?` guarantee safety if the parameter comes from the client?
7. What can go wrong if the service checks `status == DRAFT` and writes after another request changed the status?
8. When might returning 404 instead of 403 be appropriate? Why must this decision be consistent per contract?
9. Why is a token with scope `orders:read` insufficient to read all orders?
10. Name three access paths outside regular controllers where authorization can be missed.
11. Design three negative tests to catch cross-account, cross-tenant, and role-escalation bugs.
12. A service needs to read order summaries to send emails. How does least privilege affect its database account?
13. What should happen when the permission-checking mechanism is unavailable so infrastructure faults do not become new privileges?
14. How can you verify a policy is actually enforced at the repository/API, rather than only passing in a unit test?

## Key Takeaways

**Secure access control must decide "who can do what to which resource, under what conditions" right at the boundaries executing actions.** Authentication is an entry condition, not a blanket grant. Deny by default, grant least privilege, constrain tenants and records, control exposed fields, and cover writes, background jobs, caches, and exports. Write explicit policies, test denied paths, and keep permission decisions observable — that makes code reliable, understandable, and maintainable.

# Granting Permissions by Application Role and Required Data Scope

## 1. Problem to Solve

In Java applications accessing MongoDB, Redis, Cassandra, or Neo4j, **successful login does not mean being permitted to read every record the application connects to**. A backend database connection can usually access data belonging to many accounts, teams, or organizations. Therefore, if an API only checks that the user is logged in and then calls `findById(id)`, a user can substitute the ID to access data outside their permissions. This is a **Broken Object Level Authorization (BOLA/IDOR)** vulnerability.

For example, an order management system serving multiple enterprises (tenants):

- Sales staff may view orders they are responsible for within the tenant they are working in.
- Team leads may view orders belonging to the team they manage, but do not by default see all tenants.
- Auditors may only read necessary data fields within an assigned time range or scope.
- Background services may update delivery status without needing permission to read customer personal information.

The goal of this lesson is to design **operation permissions by application role** along with **the permitted data scope**, and enforce them at the Java layer and in NoSQL queries. Decisions must be based on verified identity and attributes, adhering to the principles of **least privilege** and **deny by default**.

## 2. Distinguishing Authentication, Operation Permissions, and Data Scope

| Question | Concept | Example |
| --- | --- | --- |
| Who is calling? | Authentication | The caller is `user-42`, with a valid, unexpired token. |
| Are they allowed to perform this action? | Authorization by permission/role | The caller has the `orders.read` or `orders.updateStatus` permission. |
| Which data may they act on? | Data scope / resource authorization | Only orders with `tenantId = tenant-A` and `ownerId = user-42`. |
| Which fields may they view or edit? | Field-level authorization and data minimization | View `status`, `amount` but do not read `internalRiskNote`. |

The condition for allowing an operation can be expressed as follows:

```text
ALLOW(subject, action, resource, context)
  = identity_valid(subject)
  AND has_permission(subject, action)
  AND in_authorized_scope(subject, resource, context)
  AND satisfies_constraints(subject, action, resource, context)

All other cases: DENY.
```

Where:

- **Subject:** user or service account; identity obtained from an authenticated session/token.
- **Action:** `orders.read`, `orders.updateStatus`, `customer.export`... Permissions express specific actions; do not use a vague `admin` permission for all operations.
- **Resource:** order, customer, graph node/relationship, cache key, or record set to be accessed.
- **Context:** active tenant, owning team, purpose of use, time, approval conditions.

Roles determine **what kinds of actions a user can perform**; data scope determines **which objects those actions can be performed on**. Both must be checked. For example, having `orders.read` while requesting an order outside the tenant must still be denied.

## 3. Designing Permissions: RBAC Combined with Conditions on Data

**Role-Based Access Control (RBAC)** binds users to roles and roles to permission sets. This model is convenient for administering stable business permissions. However, roles alone are insufficient to distinguish between user A's orders and user B's orders. Constraints by tenant, owner, team, status, or time range often require **Attribute-Based Access Control (ABAC)** or checking relationships between subject and resource.

A sample policy matrix:

| Business Role | Operation Permissions | Object Scope | Field Scope |
| --- | --- | --- | --- |
| `SALES` | `orders.read`, `orders.create` | Their own orders within the authenticated tenant | Information serving sales |
| `TEAM_LEAD` | `orders.read`, `orders.assign` | Orders belonging to the team they are assigned to manage within the tenant | Fields needed for team management |
| `AUDITOR` | `orders.readAudit` | Records within the scope of an approved audit engagement | Data with unnecessary information masked |
| `DELIVERY_WORKER` | `orders.updateDeliveryStatus` | Orders assigned for delivery | Order ID, minimal delivery address, status |

The roles above are only design examples. The application must define actual policies together with data owners and review them whenever business logic changes.

Apply the following steps sequentially:

1. List resources and business operations. Separate permissions for reading, creating, updating a single field, deleting, exporting data, and administrative tasks.
2. Identify who needs to act, on which tenant/team/owner, with which data fields, and under what conditions.
3. Assign operation permissions to roles; store tenant membership, team membership, and assignment relationships in an authoritative data source.
4. Write machine-checkable policies: `permission + tenant + ownership/membership + constraints`.
5. Enforce policies before data is returned or modified; check independently in the service layer and query data appropriately.
6. Test permitted cases, out-of-scope cases, revoked permissions, and non-existent data.

**Do not take roles, `tenantId`, `ownerId`, `teamId`, or permission lists from a JSON request or query parameter and implicitly trust them.** For switchable tenants, the server must verify that the user is a member of the selected tenant; tokens/sessions must come from a trusted authentication component. Authorization relationship data such as `teamMembership` must also be verified from an authoritative source, not solely from client-declared information.

## 4. Where to Place Permission Checks?

```mermaid
flowchart TD
    A[HTTP request / consumer event] --> B[Verify token or service identity]
    B --> C{Has operation permission?}
    C -- No --> D[403 Forbidden]
    C -- Yes --> E[Obtain trusted tenant and scope attributes]
    E --> F[Evaluate ownership / membership / constraints]
    F --> G[Scope-constrained NoSQL query]
    G --> H{Matching resource exists?}
    H -- No --> I[404 or denial response per policy]
    H -- Yes --> J[Return only permitted fields]
```

Treat permission checking as part of the **operation execution flow**, not a step that only exists in the UI:

- **API/controller:** authentication, preliminary permission checks, rate limiting, and input validation; do not treat hiding buttons on the frontend as a security control.
- **Service/use case:** business decisions based on principal, roles, tenant, and relationship to the resource. This check must be present even when the operation is invoked from an API, job, or message handler.
- **Repository/query:** push tenant, owner, team, or permitted ID-set conditions into read/write predicates directly at the data store. Avoid loading system-wide data and filtering afterward in Java.
- **Database/service account:** restrict allowed commands, collections, keyspaces, labels, or key sets according to product capabilities; each service uses its own credentials with appropriate privilege levels. DB permissions are an additional guardrail, not a replacement for business policy.
- **Output:** return a DTO/projection with selected fields; do not directly serialize the entire document containing sensitive fields.

For requests targeting out-of-scope objects, many APIs return `404 Not Found` just like for non-existent IDs to avoid leaking data existence. If the user lacks permission to perform the action in the first place, `403 Forbidden` is usually appropriate. Choose a consistent error policy; do not assume `404` by itself protects the data.

## 5. Java Example: Spring Security and Spring Data MongoDB

Suppose the application uses Spring Boot 3, Spring Security 6, and Spring Data MongoDB. The JWT is signed by a trusted issuer, with signature, issuer, audience, expiration, and permission applicability already verified. The token has `sub = user-42`, claim `tenant_id = tenant-A`, and OAuth2 scope `orders.read`.

With Spring Security Resource Server's default scope conversion configuration, `orders.read` is typically represented as authority `SCOPE_orders.read`. `@EnableMethodSecurity` must be configured; if the application uses another role/authority mapping mechanism, the permission check expression must match the configured mapping exactly.

```java
// Abbreviated example omitting imports and JWT authentication configuration.
@Document("orders")
record OrderDocument(
    @Id String id,
    String tenantId,
    String ownerId,
    String status,
    BigDecimal amount,
    String internalRiskNote
) {}

interface OrderRepository extends MongoRepository<OrderDocument, String> {
    Optional<OrderDocument> findByIdAndTenantIdAndOwnerId(
        String id, String tenantId, String ownerId
    );
}

record OrderView(String id, String status, BigDecimal amount) {}

@Service
class OrderService {
    private final OrderRepository orders;

    OrderService(OrderRepository orders) {
        this.orders = orders;
    }

    @PreAuthorize("hasAuthority('SCOPE_orders.read')")
    public OrderView getMyOrder(String orderId, Jwt jwt) {
        String userId = jwt.getSubject();
        String tenantId = jwt.getClaimAsString("tenant_id");

        if (userId == null || userId.isBlank()
                || tenantId == null || tenantId.isBlank()) {
            throw new AccessDeniedException("Missing trusted identity context");
        }

        OrderDocument order = orders
            .findByIdAndTenantIdAndOwnerId(orderId, tenantId, userId)
            .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND));

        return new OrderView(order.id(), order.status(), order.amount());
    }
}

@RestController
@RequestMapping("/api/orders")
class OrderController {
    private final OrderService service;

    OrderController(OrderService service) {
        this.service = service;
    }

    @GetMapping("/{orderId}")
    OrderView get(@PathVariable String orderId,
                  @AuthenticationPrincipal Jwt jwt) {
        return service.getMyOrder(orderId, jwt);
    }
}
```

Key points to note in the example:

1. `@PreAuthorize` checks **operation permission**, while `findByIdAndTenantIdAndOwnerId` enforces **resource scope**. Using only one of the two leaves a gap.
2. `tenantId` and `userId` come from the verified JWT and must not be arbitrarily read from the HTTP request. The token issuer only includes the tenant in the token after verifying membership.
3. The repository uses **AND** across ID, tenant, and owner. Non-matching results are handled the same as a non-existent resource.
4. `OrderView` includes only permitted return fields; `internalRiskNote` is excluded from the response. For large queries, use database projection to avoid even reading unnecessary fields.
5. This is the policy for **staff viewing their own orders**. Team leads need a different use case and query that checks team membership; do not fall back to `findById` when seeing a higher role.

> Implementation note: method security must be enabled and Resource Server/JWT validation properly configured for the application. If the principal comes from a session or another auth provider, adjust attribute extraction accordingly. Service-level permissions must be invoked through a Spring bean proxy for annotations to take effect.

### Updates: Binding Scope Directly in Write Operations

Reading an order and checking permissions, then updating only by `_id`, can allow data conditions to change between the two operations. Bind the scope directly into the update predicate:

```java
Query query = Query.query(
    Criteria.where("_id").is(orderId)
        .and("tenantId").is(trustedTenantId)
        .and("ownerId").is(authenticatedUserId)
);

Update update = new Update().set("status", "CONFIRMED");
UpdateResult result = mongoTemplate.updateFirst(
    query, update, OrderDocument.class
);

if (result.getMatchedCount() == 0) {
    throw new ResponseStatusException(HttpStatus.NOT_FOUND);
}
```

This snippet only illustrates **the data-condition part**. Before calling it, the service must still check the `orders.updateStatus` permission, valid state transitions, and business requirements. Fields to update are fixedly chosen by server logic; never accept an entire document/field map from the client to prevent **mass assignment**. For concurrent writes, consider adding a version condition (`@Version`/optimistic locking) and handling conflicts properly.

In MongoDB, consider indexes supporting frequent filter fields such as `tenantId`, `ownerId`, `id`, or appropriate business filter fields. Measure against actual queries: indexes are a performance optimization, not a replacement for permission checks.

## 6. Applying Data Scope Across NoSQL Models

| Data Store | How to Attach Scope Conditions to Access | Common Pitfalls |
| --- | --- | --- |
| **MongoDB (document)** | Query/write conditions include `_id`, `tenantId`, `ownerId`, or assignment attributes; use projection. | Calling `findById()` and forgetting to check owner; filtering after reading everything; unscoped update/delete. |
| **Redis (key-value)** | Build keys via a canonicalizing function from the verified tenant, e.g. `tenant:tenant-A:order:123`; check permissions before GET/SET/DEL; configure Redis ACL appropriate to service credentials. | Letting clients send Redis keys directly; inferring permissions solely from key prefixes; using an all-powerful Redis account. |
| **Cassandra (wide-column)** | Design partition keys containing tenant and scope identifiers; bind all key components in CQL; restrict credentials to needed keyspaces/tables. | Querying or writing by global ID without tenant; treating Cassandra table permissions as row-level permissions. |
| **Neo4j (graph)** | Constrain tenant and permitted relationships in `MATCH`; use parameters; consider database privileges at an appropriate level. | Traversing the graph freely from a node with a known ID; returning entire paths or out-of-scope properties. |

### Redis: Namespaced Keys Do Not Create Access Permissions on Their Own

```java
String tenantId = trustedTenantContext();
requirePermission("orders.read");
requireOrderAccess(tenantId, authenticatedUserId(), orderId);

String key = "tenant:" + validatedKeyPart(tenantId)
           + ":order:" + validatedKeyPart(orderId);
String cachedValue = redisTemplate.opsForValue().get(key);
```

`validatedKeyPart(...)` is a hypothetical helper to block invalid characters/formats when constructing keys. `requireOrderAccess(...)` is an authoritative business permission check; do not treat the key name as proof of the caller's permission. If the cache stores per-user or per-role data, the cache key must also include the corresponding context or re-verify permissions on every read. Set a TTL and an invalidation strategy when membership permissions change. Redis ACLs reduce blast radius if credentials are leaked, but a single credential shared across multiple tenants does not enforce fine-grained per-request authorization on its own.

### Cassandra: Partition Keys Support Scoping but Do Not Replace Policy

```sql
CREATE TABLE orders_by_customer (
    tenant_id text,
    customer_id text,
    order_id uuid,
    status text,
    PRIMARY KEY ((tenant_id, customer_id), order_id)
);

SELECT order_id, status
FROM orders_by_customer
WHERE tenant_id = ? AND customer_id = ?;
```

`tenant_id` must come from a trusted context; `customer_id` must be a customer the subject is permitted to access, determined by business policy/relationships. `PreparedStatement` and parameter binding prevent arbitrary CQL concatenation; this **does not replace authorization checks**. Partition key design must satisfy both query patterns and actual data scale; do not assume Cassandra automatically provides row-level authorization just because a table contains `tenant_id`.

### Neo4j: Checking Permitted Relationships Directly in Queries

```cypher
MATCH (actor:User {id: $actorId, tenantId: $tenantId})
      -[:CAN_VIEW]->
      (order:Order {id: $orderId, tenantId: $tenantId})
RETURN order.id AS id, order.status AS status
```

Parameters `$actorId` and `$tenantId` must be bound to the authenticated principal and tenant. The `CAN_VIEW` relationship must be created/revoked by controlled business workflows; if users can create this relationship themselves, the policy is defeated. If permissions are determined indirectly via teams or projects, the query must check valid relationship paths and bound traversal scope. Avoid returning entire nodes or paths when only a few properties are needed.

## 7. How Do Application Permissions and Database Permissions Differ?

A MongoDB account can be granted read permission on the `orders` collection; a Cassandra account can be granted `SELECT` on a table; Redis ACLs can permit command groups on key patterns; Neo4j has resource-based privileges supported by the deployed edition. However, applications typically use **a single shared connection credential** for many end users. The database therefore does not automatically know who is calling the API or which project team they belong to.

Two layers of permissions should be established:

**Application layer:** principal → permission → permitted objects and data fields. This is where roles, tenants, owners, assignments, and approval workflows are understood.

**Infrastructure layer:** service identity → minimal required operations and data regions. For example, a lookup service has read-only credentials; a status-update worker does not need data-deletion permissions; schema migration/admin tasks use separate credentials enabled only when needed.

Never use superuser/database admin accounts for normal requests. Store secrets in a secrets manager, rotate them when needed, use TLS, and isolate environments. If a shared credential must be used, every read/write path in the application must still enforce policy per caller.

## 8. Real-World Pitfalls to Avoid

1. **Checking only the role:** `@PreAuthorize("hasRole('SALES')")` followed by `findById(id)` still exposes other people's orders if they share the same role.
2. **Trusting tenant/owner parameters from the client:** `GET /orders/123?tenantId=other-tenant` must not switch scope merely because the caller sent a new ID.
3. **Checking only in the UI or controller:** other call paths from jobs/message handlers can bypass the check. Place policies in shared use cases/services.
4. **Unconstrained write operations:** checking permissions on read while running `updateOne({_id: id}, ...)` or `deleteById(id)` can update/delete out of scope when code evolves.
5. **Record-level authorization while forgetting fields:** DTOs returning internal notes, PII, or identity data even though the caller only needs status.
6. **Cache containing another user's results:** unscoped cache keys or shared caches storing role-filtered results causing another user to read the wrong data.
7. **Revoked permissions remaining effective:** long-lived JWTs, stale group claims, permission caches, or sessions not invalidated according to policy.
8. **Over-trusting administrative roles:** a role managing one team is not by default permitted to access all tenants, all sensitive data, or all bulk exports.

For listing, pagination, search, and data export features, **scope predicates must be applied before counting totals, sorting, paginating, or exporting**. If global data is counted first and filtered afterward, even the count can leak out-of-scope data.

## 9. Testing Authorization and Operational Observability

Use at least two users and two tenants, create data with similar ID/identifier patterns, and verify both API responses and database effects.

| Scenario | Expected Result |
| --- | --- |
| `user-42` has `orders.read`, views their own order in `tenant-A` | Allowed; returns only required fields. |
| `user-42` has `orders.read`, views `user-99`'s order in the same tenant | Denied per policy; does not leak content. |
| `user-42` has `orders.read`, tries an ID from `tenant-B` | Denied, even if the ID is guessed accurately. |
| User belongs to the right tenant but lacks `orders.read` | `403`; does not execute unnecessary business queries. |
| User modifies `tenantId` or `ownerId` in the request | Scope is still taken from trusted context; permissions are not expanded. |
| Read-only user sends an update/delete command | Denied; DB check confirms data is unchanged. |
| List, count, cache, and export queries | Include only records within scope and permitted fields. |
| Role/team/tenant membership revoked | Permissions expire according to designed TTL and revocation mechanisms. |
| Two concurrent write requests or permissions changed before write | Write conditions and conflict handling prevent out-of-scope updates. |

Log access decisions with timestamp, principal/service identity, action, tenant, resource ID (may be hashed/truncated), outcome, and correlation ID. Avoid logging tokens, secrets, raw documents, or unnecessary personal data. Monitor spikes in denials, ID enumeration behavior, cross-tenant access attempts, and sensitive permission usage. Logs assist investigation; allow/deny decisions must rely on currently active policies, not on logs.

## 10. Practice Exercise

Design the APIs `GET /customers/{id}/orders` and `PATCH /orders/{id}/status` for a Java system with MongoDB as the primary data source and Redis as the cache:

1. Define roles, permissions, and scopes for sales staff, team leads, and delivery workers. Indicate the authoritative data source determining which tenant/team a user belongs to.
2. Write repository queries to list and update only permitted orders. Updates must embed the scope directly in the write condition rather than relying on a prior read result.
3. Define DTOs for each operation and how Redis keys are constructed so results are never mixed between users/tenants.
4. Write at least six tests, mandatory coverage including cross-tenant access, another user's ID, missing operation permission, cached entries after permission revocation, and concurrent updates.

**Completion criteria:** Every read/write path identifies the caller using trusted information, checks both operation permission and record scope, uses only necessary data fields, and includes tests proving out-of-scope requests neither leak nor modify data.

# Tenants in Partition Keys and Access Control Checks

## Learning Objectives

After this lesson, you will be able to:

- Distinguish **tenant**, **principal**, **role**, **resource owner**, **partition key**, and **authorization boundary** in a multi-tenant SaaS application.
- Explain why adding `tenant_id` to the partition key organizes data/queries by tenant scope yet **does not equal row-level security** enforced automatically by Cassandra.
- Design query-driven tables with keys such as `((tenant_id, order_id))` and `((tenant_id, customer_id, month_bucket), created_at, order_id)`; avoid single-`tenant_id` designs that create giant partitions.
- Extract tenant context from an **authenticated identity** and verify tenant access permissions rather than trusting headers, path variables, query parameters, or request bodies as proof of authorization.
- Prevent **IDOR/BOLA** (Insecure Direct Object Reference / Broken Object Level Authorization), cross-tenant queries, cache-key collisions, wrong-tenant upserts, and data leaks via jobs, events, or exports.
- Write CQL using prepared statements and complete partition keys, avoiding `ALLOW FILTERING`/indexes or querying by `order_id` alone to bypass tenant scoping.
- Implement `@PrimaryKeyClass` and `CassandraRepository`/`CassandraTemplate` or `CqlSession` so every read/write path receives an authorized tenant ID.
- Apply RBAC/ABAC for **both tenants and resources**; secure APIs, batch/background jobs, reactive pipelines, token claims, and caches.
- Distinguish Cassandra database roles/grants at the keyspace/table level from **per-partition permissions** that the application layer must enforce; recognize when stronger isolation models are warranted.
- Build a cross-tenant test matrix, adversarial cases, auditing, monitoring, and a migration plan when existing tables lack tenant IDs in their keys.

This lesson belongs to the **Application Design** chapter of **SPRING_DATA_CASSANDRA**: using Apache Cassandra via entity mapping, repositories, `CassandraTemplate`, and CQL queries, alongside query-driven table design, partition keys, consistency, paging, and performance control in a distributed data store. In multi-tenant environments, partition key choices also impact **data access security**. Therefore, storage design and authorization architecture must be reviewed as **two distinct yet complementary layers**.

> **Core rule:** `tenant_id` in the key is a prerequisite for many tenant-scoped queries, **not an access permit**. Only use a tenant ID derived from an authenticated **and authorized** caller context. Every read, write, update, delete, batch, cache, and job must preserve this boundary.

## 1. Why Multi-Tenancy Is an Application Problem, Not Just a Cassandra Key

An order management service serves three organizations:

~~~text
Tenant A / shop-alpha
  ├── User Alice: order administrator
  └── User Bob: can only view assigned orders

Tenant B / shop-beta
  └── User Carol: order administrator

Tenant C / shop-gamma
  └── Batch import worker with restricted permissions
~~~

Alice might know or guess an `order_id` belonging to Tenant B, yet **must not read that order**. Bob has access to Tenant A, yet may not be permitted to view **every** order in Tenant A. A background worker may process Tenant C's data without being an interactive logged-in user.

There are two separate requirements:

1. **Data locality / access pattern:** Can the SELECT/UPDATE locate the exact partition using tenant and business keys?
2. **Authorization:** Is the caller permitted to perform **this specific action** on **that tenant and resource**?

If you solve only requirement 1 in the schema, an API can still leak data if it binds a client-declared tenant ID without verifying permissions.

### 1.1. Concepts That Should Not Be Equated

| Concept | Example | Role |
| --- | --- | --- |
| Tenant | `tenant-a`, organization UUID | Customer/data boundary |
| Principal | User ID or service identity | Who is calling? |
| Authentication | Validating JWT signature, issuer, audience, expiry | Is the caller authenticated? |
| Tenant membership | Which organizations the user belongs to, whether still active | Which tenants can this user participate in? |
| Authorization | `orders:read`, `orders:write`, ownership rules | What can the caller do on which resource? |
| Cassandra partition key | `(tenant_id, order_id)` | Where does Cassandra locate/distribute data? |
| Resource identifier | `order_id` | Identifies a business object; does not grant access |
| Database role | Role/GRANT in Cassandra | CQL permissions per keyspace/table, not a tenant-row policy |
| Tenant context | Validated object carrying tenant and actor | Carries safe access scope across layers |

**Knowing a tenant ID is not proof of membership.** Nor is a hard-to-guess UUID an access-control policy. Never rely on ID randomness to mask missing authorization.

### 1.2. Visualizing the Boundaries

~~~mermaid
flowchart TD
    U["Caller: JWT / service identity"] --> A["Spring Security authenticates"]
    A --> B["Select tenant and verify membership/permission"]
    B --> C["Authorized TenantContext"]
    C --> S["Service: check resource/operation"]
    S --> R["Tenant-scoped Repository/DAO"]
    R --> D["Cassandra: PRIMARY KEY contains tenant_id"]
    D --> X["Matching replica/partition"]
    W["Untrusted path/header/body tenant_id"] -. "Not proof of permission" .-> B
~~~

Cassandra executes CQL and distributes rows by key; it **knows nothing about the business roles** of Alice, Bob, or Carol when the application connects via a shared database account.

## 2. Three Multi-Tenant Data Layout Options

Not every SaaS system is forced to share tables. Common models include:

| Model | Data Layout | Advantages | Trade-Offs |
| --- | --- | --- | --- |
| **Shared keyspace/table, tenant in key** | `orders_by_tenant_id` with `tenant_id` | Centralized schema management, fits many small tenants | Application must enforce tenant isolation, noisy-neighbor limits, quotas |
| **Keyspace per tenant** | `tenant_a.orders`, `tenant_b.orders` | Stronger Cassandra namespace/role boundaries per keyspace | Complex schema migrations, keyspace counts, ops/backup/RF |
| **Isolated cluster or infra account** | Dedicated Cassandra per tenant/tier | Stronger operational/security isolation | Higher cost and admin overhead; requires routing/connection lifecycle |

No single model wins every scenario. Choose based on contractual obligations, residency, security, scale, cost, and operational capacity. This lesson focuses on **shared tables with tenant ID in the primary key**, as it is the most common approach in multi-tenant Spring Data Cassandra services.

### 2.1. Is Putting tenant_id in the Key Enough for Security?

No. Consider:

~~~sql
SELECT *
FROM orders_by_tenant_id
WHERE tenant_id = ?
  AND order_id = ?;
~~~

The CQL statement only ensures the query goes to the partition matching the bound tenant ID. **Who decides the bound value of `tenant_id`?**

- If the frontend sends any UUID and the backend passes it straight through, a caller can probe other tenants' UUIDs.
- If the backend extracts it from a signed token without checking resource permissions, a user can still read a colleague's orders within the same tenant.
- If the backend derives it from an authenticated session, checks membership and permissions, and forces the query key to use that exact tenant, BOLA risk drops sharply.

**Schema is a structural defense layer**, never a replacement for authorization policy.

## 3. Do Not Use tenant_id as the Sole Partition Key for Everything

A schema that looks "tenant-aware" yet easily creates wide partitions:

~~~sql
-- Anti-pattern if a tenant has millions of orders:
CREATE TABLE orders_by_tenant_unbounded (
    tenant_id uuid,
    order_id uuid,
    created_at timestamp,
    status text,
    PRIMARY KEY ((tenant_id), order_id)
);
~~~

In this table, **all orders for a tenant sit in a single partition**. A large tenant with millions of orders creates a wide partition, driving up query cost, compaction, and replica load. Having `tenant_id` in the partition key is no reason to lump **all tenant data** into one partition.

### 3.1. Looking Up One Order by ID

If the API is:

~~~text
GET /tenants/{tenantId}/orders/{orderId}
~~~

and both tenant and order ID are always known, one option is:

~~~sql
CREATE TABLE IF NOT EXISTS orders_by_tenant_id (
    tenant_id uuid,
    order_id uuid,
    customer_id uuid,
    status text,
    amount_minor bigint,
    created_at timestamp,
    PRIMARY KEY ((tenant_id, order_id))
);
~~~

Here, the **composite partition key** is `(tenant_id, order_id)`; each pair is its own partition. Two different tenants can even share an `order_id` yet reside in separate partitions.

Read query:

~~~sql
SELECT tenant_id, order_id, customer_id,
       status, amount_minor, created_at
FROM orders_by_tenant_id
WHERE tenant_id = ?
  AND order_id = ?;
~~~

Key points to remember:

- Tenant ID is a **mandatory component of the access key**.
- Order ID sits alongside it in the partition key, avoiding a giant tenant-wide partition.
- One small row/partition works well for lookups; it does not mean arbitrary list queries are supported.
- `PRIMARY KEY ((tenant_id, order_id))` differs from `PRIMARY KEY ((tenant_id), order_id)`: in the second form `order_id` is a clustering column and all tenant orders share one partition.

### 3.2. Querying a Customer's Order List

Another API:

~~~text
GET /tenants/{tenantId}/customers/{customerId}/orders
    ?month=2026-11
~~~

Should have a **query-driven table**, such as:

~~~sql
CREATE TABLE IF NOT EXISTS orders_by_customer_month (
    tenant_id uuid,
    customer_id uuid,
    month_bucket text,
    created_at timestamp,
    order_id uuid,
    status text,
    amount_minor bigint,
    PRIMARY KEY (
        (tenant_id, customer_id, month_bucket),
        created_at, order_id
    )
) WITH CLUSTERING ORDER BY (
    created_at DESC, order_id DESC
);
~~~

CQL:

~~~sql
SELECT created_at, order_id, status, amount_minor
FROM orders_by_customer_month
WHERE tenant_id = ?
  AND customer_id = ?
  AND month_bucket = ?
LIMIT 50;
~~~

Why include `customer_id` and `month_bucket` in the partition key?

- A tenant with many customers does not pile all orders into one partition.
- Scoping by customer and month keeps partition sizes well bounded.
- The API can predict the exact partition to read.
- `created_at, order_id` disambiguate same-millisecond events and support ordered paging within the partition.

**This is read-pattern denormalization**, not a database join. When order status changes, the application must synchronize both read-model tables via a designed workflow.

### 3.3. Listing All Orders for a Tenant

If the API requires "latest orders across the tenant regardless of customer," `orders_by_customer_month` cannot answer efficiently on its own. You can add a read model:

~~~sql
CREATE TABLE IF NOT EXISTS orders_by_tenant_month_shard (
    tenant_id uuid,
    month_bucket text,
    shard_id int,
    created_at timestamp,
    order_id uuid,
    customer_id uuid,
    status text,
    PRIMARY KEY (
        (tenant_id, month_bucket, shard_id),
        created_at, order_id
    )
) WITH CLUSTERING ORDER BY (
    created_at DESC, order_id DESC
);
~~~

`shard_id` must be selected deterministically under a controlled rule; readers query multiple shards, merge/sort, and maintain an appropriate cursor. **Adding shards trades read fan-out for write/load distribution**, not authorization.

### 3.4. Decision Table by Access Pattern

| API | Suitable Partition Key | Read Path |
| --- | --- | --- |
| Order detail by orderId within tenant | `(tenant_id, order_id)` | Exact single-partition lookup |
| Customer's orders by month | `(tenant_id, customer_id, month_bucket)` | Range by clustering timestamp |
| Recent tenant orders by month | `(tenant_id, month_bucket, shard_id)` | Fan-out shards, merge cursor |
| Invoice by invoiceId within tenant | `(tenant_id, invoice_id)` | Tenant-scoped lookup |
| User by email within tenant | `(tenant_id, normalized_email)` | Tenant-local uniqueness |
| Global audit by internal admin | Dedicated model/authorized query path | Never bypass tenant authorization on public APIs |

**Do not design multi-tenant tables purely around repository method convenience.** Start from queries, partition sizes, isolation, and update policies.

## 4. Access Key Mistakes That Cause Data Leaks

### 4.1. Order ID Only, Without Tenant

~~~java
// RISKY when looking up by global business ID
// and assuming knowing the ID grants read permission:
Order order = globalOrderRepository.findById(orderId)
    .orElseThrow();
return toDto(order);
~~~

If the API fails to verify tenant/owner, a user who guesses an order ID can access another tenant's order. This is a classic **BOLA/IDOR** vulnerability.

A safer design constructs queries **tenant-scoped from the start**:

~~~java
OrderKey key = new OrderKey(
    authorizedTenantId,
    requestedOrderId
);
Order order = repository.findById(key)
    .orElseThrow();
~~~

You must still check **resource-level permissions**: a user within the same tenant might only be allowed to view orders assigned to them.

### 4.2. Using Request Body tenant_id to Decide Where to Write

~~~json
{
  "tenantId": "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb",
  "orderId": "11111111-1111-4111-8111-111111111111",
  "status": "PAID"
}
~~~

If the backend takes `tenantId` from JSON and writes directly to Cassandra, a caller from Tenant A can attempt to write into Tenant B. Even with CQL prepared statements, **the bound parameter can still be an unauthorized tenant**.

How to handle it:

- Select the active tenant via path/header if the API supports multiple tenants, but verify membership/role against the authenticated principal.
- **Ignore** `tenantId` in the body or verify it strictly matches the authorized tenant—never treat it as the source of truth.
- The Service constructs entities with `tenantId=authorizedContext.tenantId()`, never from arbitrary DTO fields.
- Object owners, `customerId`, and other business references must also be verified to belong to this tenant.

### 4.3. Using ALLOW FILTERING to Omit tenant_id

~~~sql
-- Anti-pattern:
SELECT * FROM orders_by_tenant_id
WHERE order_id = ?
ALLOW FILTERING;
~~~

Cassandra does not turn a query missing part of its partition key into an efficient lookup. `ALLOW FILTERING` is not a safe way to bypass schema or authorization: it can trigger costly scans depending on data distribution, and returning rows by ID without tenant scoping risks exposing data.

If the business **truly requires** lookup by order ID alone, design a dedicated lookup path with appropriate authority (e.g., an explicitly privileged internal service) and **never skip tenant checks when reading the target resource**.

### 4.4. Secondary Indexes Are Not Row-Level Security

An index on `tenant_id` or `order_id` only changes how data is accessed (with performance overhead). It does not validate JWTs, membership, resource owners, or permissions. Nor do SAI/2i or external search engines replace authorization; every returned result must be bounded by tenant and policy.

## 5. Distinguishing Authentication, Tenant Selection, and Authorization

For applications where one user can belong to multiple organizations:

~~~text
User U is granted:
  tenant-a: orders:read
  tenant-b: orders:read + orders:write
  tenant-c: no access
~~~

A request may select a tenant via URL:

~~~http
GET /tenants/aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa/orders/11111111-1111-4111-8111-111111111111
Authorization: Bearer <verified-access-token>
~~~

**The UUID in the URL is only the requested tenant**, not proof the user belongs to that tenant. The Security/Service layer must:

1. Validate the access token via standard mechanisms: signature, issuer, audience, expiry, allowed algorithms/keys, and related controls.
2. Identify the principal subject and identity type (user/service).
3. Identify the requested tenant.
4. Verify active membership and `orders:read` or `orders:write` permissions within that tenant.
5. Enforce specific resource bounds, such as assigned customer, department, or owner.
6. Pass the **authorized `TenantContext`** down to services/repositories; never pass raw request bodies as policy.
7. Use the tenant from that context when constructing partition keys and cache/event keys.

### 5.1. A JWT with a tenant_id Claim Still Needs Policy Checks

A validly signed token might contain:

~~~json
{
  "sub": "user-123",
  "tenant_id": "tenant-a",
  "scope": "orders:read"
}
~~~

Ensure the token has the **right issuer/audience** and the tenant claim was issued by a trusted identity provider. When membership is revoked while a token remains valid, authorization may need to verify live membership status or enforce short token TTLs/revocation/cached authorization invalidation.

If a user belongs to multiple tenants, a single `tenant_id` claim may represent an **active tenant** or fail to express all permissions. Never infer from that claim alone that the user can access every resource in the tenant.

### 5.2. RBAC and ABAC

**RBAC** checks roles/permissions: a tenant admin can read many orders; a viewer can only read.

**ABAC** checks additional attributes: which sales team the user belongs to, who the order is assigned to, whether order state permits edits, transaction time, or customer tier.

Example:

~~~text
CanReadOrder =
    Authenticated
    AND MembershipActive(principal, tenant)
    AND HasPermission(principal, tenant, "orders:read")
    AND (
        HasRole(principal, tenant, "tenant-admin")
        OR order.assigneeId == principal.userId
    )
~~~

With Cassandra, you cannot push all of this logic into partition-key predicates. The partition key locates the **right tenant**, while row/resource policies remain enforced by the application/service layer or a trusted policy engine.

## 6. Creating an Authorized TenantContext

One way to reduce the chance of developers accidentally binding the wrong tenant is to separate the **requested tenant ID** from the **authorized tenant context**.

### 6.1. A Dedicated Object Carrying Authority

~~~java
import java.util.Set;
import java.util.UUID;

public record TenantContext(
    UUID tenantId,
    String actorId,
    Set<String> permissions
) {
    public TenantContext {
        if (tenantId == null || actorId == null
                || actorId.isBlank() || permissions == null) {
            throw new IllegalArgumentException(
                "Invalid authorized tenant context");
        }
        permissions = Set.copyOf(permissions);
    }

    public boolean hasPermission(String permission) {
        return permissions.contains(permission);
    }
}
~~~

Here `TenantContext` is **verified data**, not an arbitrary object deserialized from client JSON. Controllers must never accept a client-supplied `TenantContext` and skip verification.

An authorization API can declare:

~~~java
import java.util.UUID;
import org.springframework.security.oauth2.jwt.Jwt;

public interface TenantAuthorization {

    TenantContext require(
        Jwt verifiedJwt,
        UUID requestedTenantId,
        String requiredPermission
    );
}
~~~

A proper implementation of `require` must:

1. Assume the token **has already been verified by Spring Security Resource Server** with appropriate issuer/audience/keys/expiry configuration, or perform equivalent checks at a trusted boundary.
2. Extract the caller's `sub` and identity type.
3. Look up tenant membership/roles from an authoritative source (or trusted claims with explicit freshness policies).
4. Verify membership is not suspended/revoked and scopes include the required action.
5. Return a `TenantContext` containing the **authorized `requestedTenantId`**.
6. Reject a `requestedTenantId` outside the valid tenant set without probing business data.
7. For service identities, verify machine-to-machine permissions per tenant/workload; never assume "service account = full access."

This interface intentionally **does not assume** a specific membership storage model in this module; membership may live in an IAM system, a dedicated database, or a policy service.

### 6.2. Spring Security Resource Server as the Authentication Layer

An application can configure Spring Security to verify JWT access tokens in the filter chain. Key conditions include:

- Token signature is valid against accepted keys and algorithms.
- `iss`, `aud`, `exp`, `nbf`, and required claims are validated per contract.
- Do not accept an **ID token** as an API access token when your OIDC setup separates them.
- Never accept unverified JWTs or manually Base64-decode claims and trust them.
- Never treat `X-Tenant-Id` or body `tenantId` as authoritative without verified token authorization.
- If roles/memberships can be revoked during an access token's lifetime, define token lifetimes, live permission checks, or revocation/cache invalidation mechanisms.

**Keep boundaries sharp:** Spring Security authenticates identity; `TenantAuthorization.require` verifies tenant access; `OrderPolicy` checks permissions on a **specific order**.

### 6.3. Controller Extracts Tenant from Path, Then Verifies

~~~java
import java.util.UUID;

import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/tenants/{tenantId}/orders")
public class OrderController {

    private final TenantAuthorization authorization;
    private final OrderService orderService;

    public OrderController(
            TenantAuthorization authorization,
            OrderService orderService) {
        this.authorization = authorization;
        this.orderService = orderService;
    }

    @GetMapping("/{orderId}")
    public ResponseEntity<OrderDto> find(
            @AuthenticationPrincipal Jwt jwt,
            @PathVariable UUID tenantId,
            @PathVariable UUID orderId) {

        TenantContext context = authorization.require(
            jwt, tenantId, "orders:read"
        );

        return orderService.findAuthorized(context, orderId)
            .map(ResponseEntity::ok)
            .orElseGet(() -> ResponseEntity.notFound().build());
    }
}
~~~

Here, `tenantId` in the path is only the **requested scope**. Only after `require` validates permissions does it become `context.tenantId()`, trusted by the service to build Cassandra keys.

In a real API, add exception mapping to distinguish unauthenticated (401), unauthorized tenant/permission (403, or 404 under hiding policies), and resource not found in scope (404). Never expose another tenant's data in error payloads.

## 7. Spring Data Cassandra with Tenant-Aware Composite Keys

### 7.1. Key Class Matching CQL Composite Partition Key

Given the table:

~~~sql
CREATE TABLE orders_by_tenant_id (
    tenant_id uuid,
    order_id uuid,
    customer_id uuid,
    status text,
    amount_minor bigint,
    created_at timestamp,
    PRIMARY KEY ((tenant_id, order_id))
);
~~~

You can define a `@PrimaryKeyClass`:

~~~java
import java.io.Serializable;
import java.util.Objects;
import java.util.UUID;

import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyType;

@PrimaryKeyClass
public class OrderKey implements Serializable {

    @PrimaryKeyColumn(
        name = "tenant_id",
        ordinal = 0,
        type = PrimaryKeyType.PARTITIONED
    )
    private UUID tenantId;

    @PrimaryKeyColumn(
        name = "order_id",
        ordinal = 1,
        type = PrimaryKeyType.PARTITIONED
    )
    private UUID orderId;

    public OrderKey() {}

    public OrderKey(UUID tenantId, UUID orderId) {
        this.tenantId = Objects.requireNonNull(tenantId);
        this.orderId = Objects.requireNonNull(orderId);
    }

    public UUID getTenantId() { return tenantId; }
    public UUID getOrderId() { return orderId; }

    public void setTenantId(UUID tenantId) {
        this.tenantId = tenantId;
    }

    public void setOrderId(UUID orderId) {
        this.orderId = orderId;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof OrderKey key)) return false;
        return Objects.equals(tenantId, key.tenantId)
            && Objects.equals(orderId, key.orderId);
    }

    @Override
    public int hashCode() {
        return Objects.hash(tenantId, orderId);
    }
}
~~~

`@PrimaryKeyColumn(type=PARTITIONED)` on both tenant and order ID maps **the same composite partition key**, rather than making tenant the partition key and order ID a clustering column. `equals`/`hashCode` include all key components to avoid inconsistent map/cache behavior.

### 7.2. Entity Bound to the Composite Key

~~~java
import java.time.Instant;
import java.util.UUID;

import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("orders_by_tenant_id")
public class OrderByTenantId {

    @PrimaryKey
    private OrderKey key;

    @Column("customer_id")
    private UUID customerId;

    @Column("status")
    private String status;

    @Column("amount_minor")
    private Long amountMinor;

    @Column("created_at")
    private Instant createdAt;

    public OrderByTenantId() {}

    public OrderKey getKey() { return key; }
    public void setKey(OrderKey key) { this.key = key; }

    public UUID getCustomerId() { return customerId; }
    public String getStatus() { return status; }
    public Long getAmountMinor() { return amountMinor; }
    public Instant getCreatedAt() { return createdAt; }

    // Remaining business field setters...
}
~~~

The entity's `@PrimaryKey` is an object combining **tenant + order**. This is a useful structural guard: standard repository methods cannot simply accept a bare `UUID orderId` as the ID when typed with `OrderKey`.

### 7.3. Repository Typed with the Composite Key ID

~~~java
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface OrderByTenantIdRepository
        extends CassandraRepository<OrderByTenantId, OrderKey> {
}
~~~

Proper lookup:

~~~java
OrderKey key = new OrderKey(
    context.tenantId(), requestedOrderId
);

return repository.findById(key);
~~~

Even so, **the repository does not verify caller permissions itself**. If a developer builds `new OrderKey(otherTenantId, orderId)` from unverified input, the repository can still read another tenant using the service's database credentials.

Hence we add the service/policy layer.

### 7.4. Service Carries Tenant Context and Checks Resource Access

~~~java
import java.util.Optional;
import java.util.UUID;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final OrderByTenantIdRepository repository;
    private final OrderPolicy orderPolicy;

    public OrderService(
            OrderByTenantIdRepository repository,
            OrderPolicy orderPolicy) {
        this.repository = repository;
        this.orderPolicy = orderPolicy;
    }

    public Optional<OrderDto> findAuthorized(
            TenantContext context, UUID orderId) {

        if (!context.hasPermission("orders:read")) {
            throw new SecurityException("Access denied");
        }

        OrderKey key = new OrderKey(
            context.tenantId(), orderId
        );

        return repository.findById(key)
            .filter(order -> orderPolicy.canRead(context, order))
            .map(OrderDto::fromEntity);
    }
}
~~~

`OrderPolicy.canRead` must verify resource-level rights, such as customer, team, or assigned user. It must not simply check `context.tenantId() == order.key.tenantId` and let every tenant member read everything.

For highly sensitive data, consider **checking policy against tenant-scoped metadata** before loading large payloads, or returning permission-restricted projections. **Reading and then filtering in the service is acceptable only when the payload never crosses a trust boundary and every output path passes through policy**; never stream unfiltered lists or cached DTOs beforehand.

### 7.5. Enforcing Entity Tenant on Writes

~~~java
public void create(
        TenantContext context,
        UUID orderId,
        CreateOrderRequest request) {

    if (!context.hasPermission("orders:write")) {
        throw new SecurityException("Access denied");
    }

    // Validate customerId belongs to context.tenantId() before writing.
    validateCustomerInTenant(
        context.tenantId(), request.customerId()
    );

    OrderByTenantId entity = new OrderByTenantId();
    entity.setKey(new OrderKey(context.tenantId(), orderId));
    entity.setCustomerId(request.customerId());
    entity.setStatus("CREATED");

    repository.save(entity);
}
~~~

This is a skeleton: setters and `validateCustomerInTenant` must be implemented in the real service. The key point is **never taking `tenantId` from the request body**; tenant comes from the verified context. `repository.save` uses Cassandra upsert semantics and does not prevent duplicates or state conflicts on its own. When create-only behavior is needed, consider `IF NOT EXISTS`/LWT and inspect `[applied]`; when version locking is needed, use appropriate conditions.

## 8. CqlSession and Prepared Statements: Every Mutation Must Include the Tenant Key

On write paths requiring explicit CQL control, use the Spring-injected `CqlSession` with prepared queries.

### 8.1. SELECT by Tenant + ID

~~~java
import java.util.UUID;
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

public final class OrderCqlDao {

    private final CqlSession session;
    private final PreparedStatement byTenantAndId;

    public OrderCqlDao(CqlSession session) {
        this.session = session;
        this.byTenantAndId = session.prepare(
            "SELECT tenant_id, order_id, customer_id, status, " +
            "amount_minor, created_at " +
            "FROM orders_by_tenant_id " +
            "WHERE tenant_id = ? AND order_id = ?"
        );
    }

    public Row findRow(TenantContext ctx, UUID orderId) {
        return session.execute(
            byTenantAndId.bind(ctx.tenantId(), orderId)
        ).one();
    }
}
~~~

The example returns `Row` to keep bound values obvious; a production DAO should map to an internal domain/DTO type and never return `Row` directly to web clients. Check `Row == null` and field nullability before reading columns.

### 8.2. UPDATE and DELETE Scoped by Tenant

~~~sql
UPDATE orders_by_tenant_id
SET status = ?
WHERE tenant_id = ?
  AND order_id = ?;
~~~

~~~sql
DELETE FROM orders_by_tenant_id
WHERE tenant_id = ?
  AND order_id = ?;
~~~

Before executing:

1. Identify principal, tenant, and permission.
2. Verify the resource exists **within the tenant** and the caller is permitted to modify/delete it.
3. Bind `tenant_id=context.tenantId()`, never letting the body alter it.
4. When enforcing valid state transitions, use `IF status = ?` or version/CAS rather than plain upserts.
5. Handle timeouts and readbacks within tenant scope; never fall back to global ID lookups when users hold only tenant-scoped permissions.

### 8.3. INSERT IF NOT EXISTS Prevents Key Overwrites, Not Unauthorized Access

~~~sql
INSERT INTO orders_by_tenant_id (
    tenant_id, order_id, customer_id,
    status, amount_minor, created_at
)
VALUES (?, ?, ?, ?, ?, ?)
IF NOT EXISTS;
~~~

`IF NOT EXISTS` lowers the risk of two requests creating the same order key, yet **does not check membership or roles**. If an unauthorized caller manages to bind Tenant B, LWT can still create a row in Tenant B because Cassandra does not know the caller's business rights. LWT uses serial consistency and carries overhead, and timeouts leave indeterminate outcomes; handle via request ID/idempotency workflows.

### 8.4. Prepared Statements Are Not Tenant Authorization Checks

~~~java
// Anti-pattern: a prepared query can still leak data
// if tenantId comes straight from an unauthorized request.
session.execute(prepared.bind(request.tenantId(), orderId));
~~~

**Bind markers prevent CQL injection in values**, not unauthorized access to those values. Injection defense and authorization are two separate layers; both are mandatory.

## 9. CassandraTemplate: Always Include Tenant in Queries

With `CassandraTemplate`, build `Query` criteria using both tenant and order ID:

~~~java
import org.springframework.data.cassandra.core.query.Criteria;
import org.springframework.data.cassandra.core.query.Query;

Query query = Query.query(
    Criteria.where("tenant_id").is(context.tenantId())
        .and("order_id").is(orderId)
);

OrderByTenantId order = cassandraTemplate.selectOne(
    query, OrderByTenantId.class
);
~~~

Avoid doing this:

~~~java
// Unacceptable: query lacks tenant scope.
Query unsafe = Query.query(
    Criteria.where("order_id").is(orderId)
);

// Adding ALLOW FILTERING does not make it safe.
~~~

In Cassandra, a query missing part of a composite partition key is typically invalid or inefficient without another access path; if a schema/index change makes it "start working," **authorization is still missing**. Code reviews must catch tenantless queries even if small test datasets make them look fine.

### 9.1. Avoid Ambiguous Repository Methods

A method like:

~~~java
findByOrderId(UUID orderId)
~~~

cannot know which tenant is authorized without context. Method names do not create security boundaries. Instead of letting controllers call raw repositories directly, expose a service method like:

~~~java
findAuthorized(TenantContext context, UUID orderId)
~~~

and encapsulate raw data access behind an adapter. For list queries, ensure `tenant_id` is in the CQL **before paging or fetching projections**.

### 9.2. Internal Admins Querying Multiple Tenants

Never open a public endpoint with `tenantId="*"` and drop the partition predicate. If operations require operators authorized across multiple tenants:

- Verify admin privileges in a dedicated layer, with auditing and approvals where appropriate.
- Enumerate the specific authorized tenants and query partitions per tenant.
- Or use a dedicated read model/audit index built for that purpose.
- Cap fan-out, throughput, sensitive fields, and export scope.
- Never reuse normal user tenant-scoped requests for a "superuser mode."

A user holding an `admin` role **inside Tenant A** is not automatically an admin for any other tenant.

## 10. Managing Resource-Level Authorization, Not Just Tenant-Level

### 10.1. Tenant Access Does Not Mean Every Order Is Visible

Suppose Bob is a sales rep in Tenant A allowed to see only his assigned orders. When reading an order:

1. Verify Bob is a member of Tenant A with `orders:read`.
2. Query by `(tenantA, orderId)`.
3. Evaluate `assigneeId` / customer ownership / department in domain policy.
4. Return only fields Bob is allowed to view (e.g., hiding payment details).
5. Emit an audit record with actor, tenant, action, decision, and correlation ID.

Step 3 cannot be solved solely by putting `tenant_id` in the partition key. If queries frequently filter by assignee, build a read model `orders_by_assignee_month` with **tenant + assignee + bucket** in the partition key—and still verify the authorized assignee.

### 10.2. Never Use Client-Supplied customerId to Bypass Permissions

Example API:

~~~http
GET /tenants/{tenantId}/customers/{customerId}/orders
~~~

Having a valid `tenantId` **does not prove** the user can access `customerId`. The Service must verify that the customer belongs to the tenant and the user has read permission on that customer before querying:

~~~sql
SELECT ...
FROM orders_by_customer_month
WHERE tenant_id = ?
  AND customer_id = ?
  AND month_bucket = ?;
~~~

Because Cassandra lacks RDBMS foreign-key constraints, ensuring `customerId` never references another tenant's customer is an application/workflow responsibility.

### 10.3. Field-Level Authorization

Not every `orders:read` role may view addresses, payment details, or PII. Return tailored DTOs per permission or use explicit projections:

~~~text
Viewer:
  orderId, status, createdAt

Manager:
  orderId, status, createdAt, customerId

Finance:
  orderId, status, amountMinor, invoiceStatus
~~~

**Do not `SELECT *` and serialize the raw entity**, as newly added schema columns can accidentally leak. Use permission-based DTO/mapper allowlists and test when adding columns.

## 11. Pagination, Cursors, and Search Must Also Be Tenant-Scoped

In list APIs, bugs often creep in when developers optimize paging and forget **the tenant predicate on every fetch**.

~~~sql
SELECT created_at, order_id, status, amount_minor
FROM orders_by_customer_month
WHERE tenant_id = ?
  AND customer_id = ?
  AND month_bucket = ?
LIMIT 50;
~~~

The application must verify permissions for **tenant and customer** before binding. Never query globally and filter in Java, because unauthorized rows would already traverse logs, caches, metrics, or serializers.

### 11.1. Paging State Is Not an Authorization Token

Cassandra and the Java Driver provide paging state to resume the same query. Paging state **does not prove** the caller is authorized to continue reading a tenant.

~~~text
Page 1:
  tenant A, customer X, query A
  -> server returns cursor/paging-state

Page 2:
  caller switches to tenant B or customer Y
  -> must never reuse paging-state from query A
~~~

On every subsequent page request:

1. Re-authenticate the principal and verify current tenant permissions.
2. Bind the query to the **authorized** tenant/customer/filters.
3. Verify the cursor matches the same tenant, actor/scope, query shape, sort order, and schema version.
4. Enforce limits on page size, partitions/buckets scanned, and request duration.
5. Never treat an older cursor as proof permissions remain valid after membership revocation.

An opaque cursor should have **integrity protection** (HMAC signature or server-side state), expiration, and query scope/hash binding. If it contains secrets or PII, encrypt it or store state server-side. Never use CQL `OFFSET` for random page jumps, and never treat page size as a total query row limit.

### 11.2. Reading Across Multiple Shards/Buckets

If `orders_by_tenant_month_shard` uses multiple shards, query each shard for the **authorized** tenant, merge by `(created_at, order_id)`, track per-shard progress, and limit fan-out. Never return a cursor containing only `lastOrderId` expecting Cassandra to handle global ordering.

### 11.3. Search Indexes Also Need Tenant Filters

When using an external search engine, apply the tenant filter **inside the search query itself**, not merely post-filtering after fetching top K hits. Still pass hits through resource policy when scopes are fine-grained. Cassandra SAI/2i secondary indexes are likewise not a row-level authorization mechanism.

## 12. Cache Keys, Idempotency Keys, and File Exports

### 12.1. Beware of Cross-Tenant Caching

Anti-pattern:

~~~text
cache key = orderId
~~~

If Tenant A and B share an `orderId` (or a DTO is cached before authorization checks), Tenant B can receive A's data without hitting Cassandra. A safer key:

~~~text
order-details:v2:{tenantId}:{orderId}:{policyVersion}
~~~

Still, tenant in a cache key **does not replace resource-level permission checks**. When orders are visible only to assigned staff, either cache raw tenant-scoped data inside a trusted service and apply policy every time, or cache per carefully managed actor/scope.

Additional checks:

- Invalidate caches when user permissions are revoked or data changes.
- Never mix public summaries and private finance views under the same key.
- Always take `tenantId` from the authorized context for cache lookups.
- Background preloads must never take arbitrary tenants from untrusted messages.
- Exclude PII from cache keys if prohibited by policy.
- Scope rate limits and quotas per tenant as well to contain noisy neighbors.

### 12.2. Idempotency Keys Must Be Scoped by Tenant and Operation

A client-supplied key like `request-123` can collide across tenants. If a deduplication store keys solely on that string, Tenant B's retry could receive Tenant A's response. Use a contextual key:

~~~text
(tenantId, operationType, idempotencyKey)
~~~

Verify identical payloads (or payload hashes), principal/scope per contract, TTL, and lifecycle. Similarly, source event IDs that are not globally unique must be scoped by tenant/producer.

### 12.3. Invoice Exports and Object Storage

Before generating a pre-signed download URL:

1. Authenticate caller and verify the selected tenant.
2. Verify caller holds `invoice:download` on the specific invoice.
3. Look up the object key **from tenant-scoped metadata**; never accept raw storage keys chosen by the caller.
4. Issue short-lived, least-privilege URLs and audit as needed.
5. Never allow export caches or object-storage URLs to become a bypass around Cassandra authorization.

## 13. Background Jobs, Events, and Service Identities

Not every write originates from an HTTP Controller. Schedulers, message consumers, data migrations, and admin tools often hold stronger database credentials than end users.

### 13.1. Event Payloads Do Not Grant Permission

~~~json
{
  "eventId": "11111111-1111-4111-8111-111111111111",
  "tenantId": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
  "orderId": "22222222-2222-4222-8222-222222222222",
  "type": "OrderPaid",
  "schemaVersion": 2
}
~~~

Consumers must verify **producer identity and event origin**, whether that producer may write for the target tenant, whether event IDs/sources are valid, and whether order/customer belong to the same tenant. `tenantId` inside an untrusted message is an **unverified claim**, not authority.

### 13.2. Do Not Rely on ThreadLocal/MDC as a Job's Tenant Source

Anti-pattern:

~~~java
CompletableFuture.runAsync(() -> repository.save(order));
~~~

If `order` took its tenant from the request body or code falls back to a "default tenant" when the worker thread lacks a security context, writes can land in the wrong tenant. A safer path passes an explicit authorized context/command:

~~~java
TenantContext authorized = context;
VerifiedOrderCommand command = verifiedCommand;

taskExecutor.execute(() ->
    orderWriter.writeForTenant(
        authorized.tenantId(), command
    )
);
~~~

This example assumes `VerifiedOrderCommand` was validated before scheduling and the job holds workflow permission. For long-delayed jobs, **re-verify** membership/service authorization at execution time. `ThreadLocal`/MDC is suited for managed logging/correlation only, never as an access-control store.

### 13.3. System-Wide Jobs Must Hold Dedicated Permissions

A billing export spanning multiple tenants needs:

- An explicitly privileged, audited service identity.
- A tenant list obtained from a trusted source.
- Each iteration explicitly scoped to one tenant; never let `tenant=null` silently mean "all."
- Per-tenant throughput/bucket limits to protect other tenants.
- Retry/idempotency plans and reconciliation outcomes.
- Never add `skipTenantCheck=true` to public-facing services; use a separate privileged interface.

## 14. Reactive Spring Data Cassandra and Reactor Context

In reactive pipelines, execution can hop threads during subscription/execution. **Never** rely on a static `ThreadLocal tenantId` hoping it follows `Mono`/`Flux`.

### 14.1. Reactive Repository

~~~java
import org.springframework.data.cassandra.repository.ReactiveCassandraRepository;

public interface ReactiveOrderRepository
        extends ReactiveCassandraRepository<OrderByTenantId, OrderKey> {
}
~~~

Tenant-aware service:

~~~java
import java.util.UUID;
import reactor.core.publisher.Mono;

public Mono<OrderDto> findAuthorizedReactive(
        TenantContext ctx, UUID orderId) {

    if (!ctx.hasPermission("orders:read")) {
        return Mono.error(
            new SecurityException("Access denied"));
    }

    OrderKey key = new OrderKey(ctx.tenantId(), orderId);

    return reactiveRepository.findById(key)
        .filter(order -> orderPolicy.canRead(ctx, order))
        .map(OrderDto::fromEntity);
}
~~~

`reactiveRepository` and `orderPolicy` are injected dependencies. `orderPolicy.canRead` is safe here only if **non-blocking**; if checking policy requires DB/HTTP calls, use reactive APIs with `flatMap` rather than blocking the event loop.

### 14.2. Reactor Context Propagates Data, Not Authorization

`Reactor Context` can carry `TenantContext` across async boundaries, yet whatever is stored there must originate from authentication/authorization; client-supplied values do not become trusted merely by living in Reactor Context.

~~~text
Verified principal + requested tenant
  -> authorization service
  -> verified TenantContext
  -> reactive query with WHERE tenant_id = ctx.tenantId()
  -> resource policy -> DTO
~~~

If context is missing, **fail closed**; never fall back to a query omitting `tenant_id`. Reactive backpressure and paging do not enforce authorization: an unscoped query filtered at the end of a stream still risks fetching or caching unauthorized rows.

## 15. Cassandra Roles/Grants: Protecting Keyspaces/Tables, Not Partitions by Default

Cassandra supports authentication and role/permission authorization when configured. For example:

~~~sql
GRANT SELECT
ON TABLE orders_by_tenant_id
TO app_orders_reader;
~~~

This role can select from the table per CQL grants, yet Cassandra does not check which `tenant_id` in each row matches a JWT user. When all tenants share one connection pool and database role, Cassandra sees only **the service identity**, not HTTP callers Alice or Bob.

### 15.1. Least Privilege

- Reader roles only get `SELECT` on tables they read.
- Writer roles only get write privileges on tables they write.
- Migrations/DDL use a separate role; never run runtime traffic as superuser.
- Never hardcode credentials or secrets in repositories or logs.
- Use TLS suited to topology and encryption-at-rest if supported/required by your environment.
- Audit backups, snapshots, object storage, audit logs, and exports.
- Restrict direct cqlsh/admin access, as those paths bypass all application tenant filters.

### 15.2. When Stronger Isolation Is Needed

Certain compliance, residency, or enterprise customer requirements may demand **keyspace-per-tenant** or **dedicated clusters**. The trade-off is more schema objects, migrations, and more complex connection/routing/backup/repair operations.

If using dynamic keyspace/table identifiers, **never** concatenate raw names from requests. Identifiers are not standard CQL value bind markers; maintain an explicit mapping/allowlist between authorized tenant IDs and configured identifiers. Even with separate keyspaces, the application still enforces resource and operation authorization.

### 15.3. Service Account Does Not Equal Global Business Admin

A Cassandra database role may hold `SELECT` across tables to serve runtime traffic. That **does not mean** every HTTP request may view every tenant. During threat modeling, separate service credentials/permissions from end-user business authority.

## 16. Tenant Lifecycle: Onboarding, Revocation, and Data Deletion

**Onboarding** includes assigning a unique tenant ID, owner, memberships/roles, data retention, quotas, cache namespaces, event isolation, and cross-tenant tests. Never reuse deleted tenant IDs; entity tenants must always come from authorized context.

When a user's membership is revoked, existing access tokens or cached permissions may remain valid briefly. Define token lifetimes, refresh/revocation handling, membership cache TTLs, and handling of running background jobs. Cassandra does not revoke row access automatically just because application membership changed.

### 16.1. Offboarding Is Not a Partial-Key DELETE

With `PRIMARY KEY ((tenant_id, order_id))`:

~~~sql
-- Missing order_id, so this cannot delete all orders for a tenant:
DELETE FROM orders_by_tenant_id WHERE tenant_id = ?;
~~~

A tenant deletion workflow requires:

1. Blocking new writes for the tenant before cleanup.
2. Inventorying all tables, denormalized read models, events, caches, search indexes, exports, snapshots, and backups.
3. Enumerating all order IDs and buckets/shards via valid access patterns; never run global `ALLOW FILTERING` in request paths.
4. Deleting with rate limits, checkpoints/idempotency, and monitoring tombstones/compaction/repair.
5. Verifying APIs return no data; handling backup retention and export access per policy.
6. Never claiming physical erasure completed the instant CQL DELETE returns success.

If strict isolation or clean offboarding is required, consider separate keyspaces or clusters in the initial design rather than retrofitting during an incident.

## 17. Consistency, LWT, and Referential Integrity Do Not Replace Authorization

`LOCAL_QUORUM` only controls replica acknowledgments. `IF NOT EXISTS` enforces a data condition at the primary key; neither **checks tenant membership**.

~~~sql
INSERT INTO orders_by_tenant_id (tenant_id, order_id, status)
VALUES (?, ?, 'CREATED')
IF NOT EXISTS;
~~~

Before executing, the application must still authenticate the principal and verify `orders:write` on the tenant. On an LWT timeout, the outcome is indeterminate; retries and readbacks must preserve tenant scope and request ID rather than falling back to global lookups.

When writing an order to both `orders_by_tenant_id` and `orders_by_customer_month`, the tables can diverge temporarily if one write fails; Cassandra does not provide workflow-wide ACID transactions. Use events/outbox, idempotent projections, and appropriate reconciliation.

Cassandra also provides no foreign-key constraints verifying a customer belongs to the order's tenant. In the service:

~~~text
order.tenantId == authorizedContext.tenantId
customer.tenantId == authorizedContext.tenantId
assignee.tenantId == authorizedContext.tenantId (if applicable)
invoice.tenantId == authorizedContext.tenantId (if applicable)
~~~

Never check merely that a customer ID exists anywhere in the cluster; look it up **within the authorized tenant**.

## 18. Migrating from an Old Table Keyed Only by Order ID

Suppose you previously had:

~~~sql
CREATE TABLE orders_by_id_old (
    order_id uuid PRIMARY KEY,
    customer_id uuid,
    status text
);
~~~

Simply adding a regular `tenant_id` column does not change the primary key structure or block old repository lookups across tenants. You need new tables and a controlled migration:

1. Inventory and **verify tenant ownership of every legacy record**.
2. Create tables keyed by `((tenant_id, order_id))` and query-driven read models.
3. Update write paths to use the authorized tenant context.
4. Backfill with checkpoints, idempotency, and throttling/compaction awareness.
5. If dual-writing, include reconciliation and event IDs.
6. If dual-reading, fall back to old data only through a **verified ownership mapping**, never via arbitrary `findById(orderId)`.
7. Test two tenants sharing the same business ID across CRUD, cache, and cursors.
8. Cut over, disable legacy global access paths, handle retention/backups, and keep rollbacks from reopening vulnerabilities.

### 18.1. Fallback Mistake

~~~text
newRepo.find(tenantA, O123) -> not found
oldRepo.find(O123) -> found
return oldRecord immediately -> might actually belong to tenantB
~~~

When tenant ownership cannot be proven, **fail closed**; route the record to a remediation queue rather than returning data and checking rights afterward.

## 19. Threat Model and Cross-Tenant Test Matrix

| Case | Risk | Control |
| --- | --- | --- |
| User A changes tenant in URL to B | BOLA/IDOR | Membership + permission validation |
| Body specifies tenant B while path says A | Wrong-partition write | Bind tenant from authorized context |
| User in A guesses colleague's orderId | Intra-tenant BOLA | Resource ownership/ABAC |
| Cache key uses orderId only | Cross-tenant cached data | Tenant/scope-aware cache keys |
| Cursor from tenant A reused on B | Mixed page data | Signed/scoped cursor + re-authorization |
| Event for tenant B sent by producer A | Wrong-tenant mutation | Producer scope validation |
| ThreadLocal lost in reactive job | Default/global query | Explicit verified context; fail closed |
| Search index omits tenant filter | Leaked search hits | Filter before retrieval |
| Unaudited global admin | Bulk data exposure | Separate privileged workflow |
| Old JWT after user revoked | Stale authorization | Short expiry/cache freshness/revocation |
| Global migration fallback | Legacy order leak | Proven owner mapping |
| Cassandra role has table SELECT | Direct-read policy bypass | Least privilege and access audit |

### 19.1. Fixture with Two Tenants Sharing the Same Order ID

~~~text
Tenant A: O123 => PAID
Tenant B: O123 => CANCELLED

Alice: member of Tenant A, orders:read
Carol: member of Tenant B, orders:read
Bob: member of Tenant A, not allowed to read O123
~~~

Tests must prove:

1. Alice GET A/O123 → `PAID`, not `CANCELLED`.
2. Alice GET B/O123 → denied, zero Tenant B payload.
3. Carol GET B/O123 → `CANCELLED`.
4. Carol GET A/O123 → denied.
5. Bob GET A/O123 → denied by resource policy.
6. Alice PATCH A with body B → does not write B.
7. DELETE A does not affect B.
8. Cache populated by Alice is never wrongly served to Carol.
9. A's cursor cannot be used on B.
10. Jobs/events lacking producer authorization are rejected.
11. Revoked membership strips permissions on subsequent requests within freshness SLA.
12. Migration fallback succeeds only with verified ownership.
13. Export/finance views do not leak out-of-scope fields.

### 19.2. MockMvc Test Example (Skeleton)

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;

class OrderIsolationWebTest {
    @Test
    void cannotReadOtherTenantEvenKnowingOrderId() throws Exception {
        // Inject mockMvc, tenantB, orderId, and JWT test helper.
        mockMvc.perform(
            get("/tenants/{tenantId}/orders/{orderId}", tenantB, orderId)
                .with(jwtForAliceOfTenantA())
        ).andExpect(status().isForbidden());
    }
}
~~~

This is a skeleton without fixtures, not an executed test. If your API deliberately returns 404 to hide resource existence, adjust the assertion accordingly while still verifying no payload leaks. Test write side effects as well, not just status codes.

### 19.3. DAO Tests with Composite Keys

~~~text
Given: authorized ctx tenantA, order O123
When: repository.findById(...)
Then: key == (tenantA, O123)

Given: ctx tenantA, request body tenantB
When: create order
Then: reject request or persist key using tenantA

Given: ctx tenantA, customer belonging to tenantB
When: create order
Then: reject cross-tenant reference
~~~

Never run deletion or unauthorized-access tests against production; use isolated keyspace fixtures and realistic test policies.

## 20. Auditing, Metrics, and Leak Incident Response

An audit event might record:

~~~json
{
  "requestId": "trace-123",
  "actorId": "user-456",
  "requestedTenantId": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
  "authorizedTenantId": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
  "action": "orders:read",
  "resourceType": "order",
  "decision": "ALLOW",
  "policyVersion": "v3"
}
~~~

Logs must obey privacy rules: never log full JWTs, credentials, PII, or unnecessary object payloads. Distinguish the **requested** tenant from the **authorized** tenant to aid investigations.

Metrics should include deny rates, path/body mismatches, cursor scope failures, cached-view invalidations, tenantless background messages, privileged exports, foreign-reference validation failures, per-tenant QPS, and p95/p99/hot partitions.

### 20.1. Incident Runbook

1. Block the faulty access path via feature flag, gateway, or policy.
2. Preserve controlled audit logs and traces.
3. Identify affected tenants, actors, resources, timeframe, operations, and export scope.
4. Inspect authN/authZ, query bindings, cache keys, cursors, job/event pipelines, and search.
5. If wrong-tenant writes occurred, halt writers and reconcile data before modifying/deleting.
6. Fix at the authorization boundary **and** DAO/query layer, not just in the UI.
7. Run the two-tenant colliding-ID regression matrix.
8. Handle notifications/legal obligations per organizational policy and regulations.
9. Monitor post-rollout and update threat models and code review checklists.

## 21. Self-Check Questions

**Question 1.** Does having `tenant_id` in the partition key make Cassandra perform row-level authorization automatically?

*Answer:* No. The tenant key enables lookups and grouping; the application checks permissions.

**Question 2.** How does `PRIMARY KEY ((tenant_id,order_id))` differ from `PRIMARY KEY ((tenant_id),order_id)`?

*Hint:* The second form groups all tenant orders into one partition clustered by `orderId`.

**Question 3.** Why is `tenantId` in the request body not authoritative?

*Hint:* Callers can modify it without holding permissions for that tenant.

**Question 4.** Can a member of Tenant A automatically read every order in Tenant A?

*Answer:* Not necessarily; roles and resource ownership still apply.

**Question 5.** Prepared statements prevent injection; do they also enforce tenant checks?

*Answer:* No.

**Question 6.** Why does a global `findById(orderId)` easily cause BOLA?

*Hint:* It does not enforce tenant scope or owner permissions.

**Question 7.** Can paging state from tenant A serve as an access token for tenant B?

*Answer:* No; cursors require scope and permission checks on every request.

**Question 8.** What is dangerous about a cache key containing only `orderId`?

*Hint:* It can serve another tenant's DTO.

**Question 9.** In reactive pipelines, should you rely on a `ThreadLocal` tenant?

*Answer:* No; use an explicit authorized context or Reactor Context and fail closed.

**Question 10.** Does `GRANT SELECT ON TABLE` restrict rows by tenant automatically?

*Answer:* No.

**Question 11.** What is required for offboarding when the partition key is `(tenantId,orderId)`?

*Hint:* Enumerating keys/read models and performing controlled cleanup.

**Question 12.** Do `LOCAL_QUORUM` or `IF NOT EXISTS` replace authorization?

*Answer:* No, they are consistency and data-conditional mechanisms.

**Question 13.** Why is a global fallback dangerous during migration?

*Hint:* It can return records whose tenant owner has not been verified.

**Question 14.** Is an event carrying `tenantId` from a broker automatically authorized to write?

*Answer:* No; producer identity and permissions must be verified.

## 22. Production Checklist

- **AuthN:** Verify tokens/identities, issuer/audience/expiry, and service credentials.
- **Tenant scope:** Check membership/permissions before CQL; never trust path/header/body in isolation.
- **Resource policy:** Enforce RBAC/ABAC, ownership, and field-level access.
- **Partition keys:** Include tenant in keys; avoid oversized tenant-only partitions.
- **Read models:** Tenant-scoped composite keys and buckets/shards aligned to access patterns.
- **Data access:** SELECT/INSERT/UPDATE/DELETE/CAS receive tenant from authorized context.
- **Spring Data:** Composite key classes with exact ID types; never expose raw repositories publicly.
- **Cache/search:** Tenant-aware keys, pre-retrieval filtering, permission-driven cache invalidation.
- **Cursors:** Bind query/tenant/actor/sort and revalidate on every page.
- **Async/reactive:** Never fall back globally when context is missing; enforce valid service identities.
- **References:** Verify customer, assignee, invoice, and files belong to the tenant before linking.
- **DB roles:** Least privilege, no runtime superusers, GRANTs do not replace row policies.
- **Exports:** Dedicated permissions, load caps, storage IAM, and auditing.
- **LWT/CL:** Never treat consistency or `IF NOT EXISTS` as access permissions.
- **Offboarding:** Inventory all data and copies, plus retention/repair/compaction plans.
- **Migration:** Proven ownership, controlled dual-reads, no global fallback.
- **Testing:** Colliding order IDs across tenants; CRUD/cache/cursor/events/revocation/exports.
- **Monitoring:** Cross-tenant deny rates, admin access, per-tenant QPS, and p99 latency.
- **QA:** STEP_4 lesson; academic content QA round runs later in the workflow.

## References

- [Apache Cassandra — Data Modeling](https://cassandra.apache.org/doc/latest/cassandra/developing/data-modeling/): partition and clustering keys.
- [Apache Cassandra — CQL](https://cassandra.apache.org/doc/latest/cassandra/developing/cql/index.html): queries, keys, and conditional writes.
- [Apache Cassandra — Security](https://cassandra.apache.org/doc/latest/cassandra/operating/security.html): database authentication/authorization.
- [Spring Data Cassandra Reference](https://docs.spring.io/spring-data/cassandra/reference/): composite key mapping, repositories, `CassandraTemplate`, reactive.
- [Spring Security Reference](https://docs.spring.io/spring-security/reference/): JWT Resource Server, method security, and reactive security.
- [OWASP API Security — Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/): object-level access control.
- [Apache Cassandra Java Driver](https://apache.github.io/cassandra-java-driver/): prepared CQL, paging, and driver config.

## Conclusion

**Putting the tenant in the partition key is a vital design decision for multi-tenant Cassandra applications**: queries can scope data by tenant right from the key, avoiding global lookups and supporting query-driven design. Yet `tenant_id` **does not enforce authentication or authorization on its own**. If callers can bind arbitrary tenant IDs, or services skip resource-level permission checks, cross-tenant reads and writes remain possible.

With **SPRING_DATA_CASSANDRA**, combine composite tenant keys, a verified and authorized `TenantContext`, Spring Security, repositories/`CassandraTemplate`/prepared CQL, and resource-level policies. Enforce that exact same scope across caches, cursors, search, background jobs, reactive pipelines, exports, migrations, and offboarding. Database roles/GRANTs enforce least privilege at the keyspace/table level but do not replace business authorization. **Only when partition design, access controls, adversarial tests, and monitoring are built together** does the data boundary between tenants become trustworthy in distributed Cassandra.

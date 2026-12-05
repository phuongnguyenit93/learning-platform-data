# Tenant in Keys and Preventing Cross-Tenant Data Access

In multi-tenant **Spring Data Cassandra** applications, a critical vulnerability occurs when a user in tenant A can read, modify, or delete tenant B's data merely by knowing a record identifier. This usually falls under **Broken Object Level Authorization (BOLA/IDOR)**: the backend accepts a client-supplied `orderId` and queries data without binding the record to the caller's tenant.

**Including `tenant_id` in the Cassandra primary key is an important data-design measure, but the partition key itself is not an authorization mechanism.** You must combine query-driven table design, deriving the tenant from a trusted authentication context, application-layer authorization checks, protecting every read/write path, and testing against real data.

This article belongs to the **Security** chapter of the **SPRING_DATA_CASSANDRA** module. It connects entity mapping, `CassandraRepository`, `CassandraTemplate`, and Java Driver/CQL with partition keys, consistency, paging, performance, and data governance in a distributed Cassandra system.

## 1. Distinguishing Data Location from Access Decisions

Consider the API:

```http
GET /api/orders/7b8d09fd-42bd-4e60-a3d7-91d5fc1b48d3
Authorization: Bearer <access-token>
```

Suppose the access token is valid for tenant A, while `orderId` belongs to tenant B. If the backend looks up the record using only `orderId`, having a valid token **does not guarantee the caller is authorized for that order**.

A safe flow requires two distinct steps:

1. **Authenticate and determine the authorized tenant:** validate the token/session, derive the tenant from a verified claim or mapping, and verify membership if the user belongs to multiple tenants.
2. **Scope queries and actions by tenant:** include the valid tenant in keys/CQL across every operation, and enforce action permissions (`read`, `create`, `update`, `delete`) on the resource.

```text
Client request + credential
            |
            v
Authentication: verify token / session
            |
            v
Authorization: is actor authorized for this tenant?
            |
            v
Trusted tenant context
            |
            v
Service: tenantId + resourceId / filters
            |
            v
Repository / CassandraTemplate / CqlSession
            |
            v
CQL WHERE with full partition key + valid query predicates
            |
            v
Only data within the authorized tenant scope
```

Receiving "not found" when querying with key `(tenant A, B's orderId)` is generally the expected outcome. However, **never treat "not found" as the sole proof of authorization**; you must still verify how the tenant was selected, action permissions, and every other access path.

| Mechanism | Addresses | Does Not Solve by Itself |
| --- | --- | --- |
| Partition key containing tenant | Partitions/locates data by access pattern, reducing the risk of missing tenant filters when the API is designed properly | Which tenant is the caller authorized to choose? |
| Spring Security / identity provider | Authenticates actor, verifies claims, roles, and memberships | Cassandra automatically binding every query to a tenant |
| Service/repository boundary | Forces a valid tenant onto every operation; rejects unauthorized access | Stopping arbitrary CQL executed directly if bypass paths exist |
| Cassandra RBAC | Grants database account permissions by keyspace/table per config | Row-level tenant policies inside a shared table |
| TLS, secret management, encryption at rest | Protects transport, credentials, and stored data | Fixing BOLA bugs in the API |
| Multi-tenant testing | Verifies read/write/delete paths do not cross boundaries | Replacing runtime access controls |

**Core design takeaway:** the tenant is part of both the *security context* and the *data access key*, not merely a column added for reporting.

## 2. Choosing the Right Tenant Isolation Model

Cassandra does not force every multi-tenant system into one layout. Three patterns are common:

| Model | Characteristics | Pros | Trade-offs |
| --- | --- | --- | --- |
| Shared cluster, shared keyspace/tables, tenant per row | Partition key usually includes `tenant_id` | Simple to share schemas, manage many tenants, optimize operations | Requires strict tenant scoping in the app; hot tenants can skew load |
| Shared cluster, separate keyspace or table per tenant | Data separated at schema level | Easier RBAC/database object separation and some per-tenant retention policies | Schemas, migrations, metadata, connections, and object counts grow sharply with many tenants |
| Dedicated cluster per tenant group | Higher infrastructure and resource isolation | Flexibility for capacity, maintenance, and policies | Higher cost, operations, backup, and upgrade overhead |

This article focuses on **shared tables with the tenant in the key**, the common model when serving many tenants with the same access pattern. For regulatory isolation, massive tenant scale, or strict blast-radius limits, dedicated keyspaces/clusters and separate risk assessments may be warranted.

Do not pick a lone `tenant_id` as the single partition key for *every* table. Cassandra requires **query-driven design**: detail lookup by ID, monthly listing, and status lookup may need different partition keys, yet all must preserve tenant scoping.

## 3. Two CQL Tables for Two Different Access Patterns

Suppose a multi-tenant order management product needs:

- **Detail:** fetch an exact order by `tenantId + orderId`.
- **List:** list orders within a month, newest first, up to a bounded number of rows/page.

### 3.1. Detail Lookup Table

```sql
CREATE TABLE orders_by_tenant_id (
    tenant_id  uuid,
    order_id   uuid,
    state      text,
    amount     decimal,
    created_at timestamp,
    PRIMARY KEY ((tenant_id, order_id))
);
```

Here, the entire tuple `(tenant_id, order_id)` is the **composite partition key**. Each tenant/order pair forms a partition; there are no clustering columns. The same `order_id` could appear in two tenants and still remain **two distinct keys**.

Proper query:

```sql
SELECT tenant_id, order_id, state, amount, created_at
FROM orders_by_tenant_id
WHERE tenant_id = ?
  AND order_id = ?;
```

Query pattern to avoid in applications using this table:

```sql
-- Missing tenant_id; not a standard access path for this schema.
SELECT *
FROM orders_by_tenant_id
WHERE order_id = ?;
```

Cassandra enforces partition-key restrictions; omitting a key component normally makes the query invalid or pushes toward expensive filtering/scanning if schemas/indexes change. **The security goal is not waiting for Cassandra to throw an error**, but designing the application so it never constructs queries lacking tenant scope.

### 3.2. Monthly Listing Table

```sql
CREATE TABLE orders_by_tenant_month (
    tenant_id    uuid,
    month_bucket int,
    created_at   timestamp,
    order_id     uuid,
    state        text,
    amount       decimal,
    PRIMARY KEY (
        (tenant_id, month_bucket),
        created_at,
        order_id
    )
) WITH CLUSTERING ORDER BY (
    created_at DESC,
    order_id ASC
);
```

Query:

```sql
SELECT order_id, created_at, state, amount
FROM orders_by_tenant_month
WHERE tenant_id = ?
  AND month_bucket = ?
  AND created_at <= ?
LIMIT ?;
```

This design scopes by tenant while **bucketing by time** to avoid unbounded partitions as a tenant accumulates orders. `created_at` is a clustering column enabling range queries and ordering within the partition.

You cannot assume "because the tenant is in the key" you can omit `month_bucket`: the table has a composite partition key `(tenant_id, month_bucket)`, so queries must supply the required components. Queries spanning multiple months need logic to determine buckets, bound query count, and merge results accurately.

**Operational safety note:** using multiple query-driven tables increases the number of write paths. One order record may appear in both tables; the backend must maintain business consistency across tables, handle partial writes, and recognize that Cassandra does not turn multi-table writes into relational ACID transactions.

## 4. Entity Mapping: Tenant Inside Repository Identity

For `orders_by_tenant_id`, declare a Spring Data Cassandra composite key. The following example uses Java 17+ and Spring Data Cassandra 4.x; standard imports are abbreviated to focus on mapping.

```java
// TenantOrderKey.java
// Imports: java.io.Serializable, java.util.UUID, java.util.Objects;
// org.springframework.data.cassandra.core.mapping.*;

@PrimaryKeyClass
public class TenantOrderKey implements Serializable {

    @PrimaryKeyColumn(
            name = "tenant_id",
            ordinal = 0,
            type = PrimaryKeyType.PARTITIONED)
    private UUID tenantId;

    @PrimaryKeyColumn(
            name = "order_id",
            ordinal = 1,
            type = PrimaryKeyType.PARTITIONED)
    private UUID orderId;

    public TenantOrderKey() {}

    public TenantOrderKey(UUID tenantId, UUID orderId) {
        this.tenantId = Objects.requireNonNull(tenantId);
        this.orderId = Objects.requireNonNull(orderId);
    }

    public UUID getTenantId() { return tenantId; }
    public UUID getOrderId() { return orderId; }

    public void setTenantId(UUID tenantId) { this.tenantId = tenantId; }
    public void setOrderId(UUID orderId) { this.orderId = orderId; }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof TenantOrderKey key)) return false;
        return Objects.equals(tenantId, key.tenantId)
                && Objects.equals(orderId, key.orderId);
    }

    @Override
    public int hashCode() {
        return Objects.hash(tenantId, orderId);
    }
}
```

```java
// TenantOrder.java
// Imports: java.math.BigDecimal, java.time.Instant;
// org.springframework.data.cassandra.core.mapping.*;

@Table("orders_by_tenant_id")
public class TenantOrder {

    @PrimaryKey
    private TenantOrderKey key;

    @Column("state")
    private String state;

    @Column("amount")
    private BigDecimal amount;

    @Column("created_at")
    private Instant createdAt;

    public TenantOrder() {}

    public TenantOrder(
            TenantOrderKey key,
            String state,
            BigDecimal amount,
            Instant createdAt) {

        this.key = key;
        this.state = state;
        this.amount = amount;
        this.createdAt = createdAt;
    }

    public TenantOrderKey getKey() { return key; }
    public String getState() { return state; }
    public BigDecimal getAmount() { return amount; }
    public Instant getCreatedAt() { return createdAt; }

    // Add setters (or appropriate constructor mapping)
    // for all fields according to your Spring Data configuration.
}
```

Repository:

```java
public interface TenantOrderRepository
        extends CassandraRepository<TenantOrder, TenantOrderKey> {
}
```

`findById` now requires **`TenantOrderKey`**, making it obvious in code that the tenant key is an essential part of detail access:

```java
repository.findById(new TenantOrderKey(trustedTenantId, orderId));
```

This is an **error-reducing API design**, not yet a complete security boundary. If a caller can pass any arbitrary `tenantId`, it can still access the corresponding record. The composite key only helps when `trustedTenantId` genuinely comes from an authorized context.

### Avoiding Confusion Between Partition Key and Clustering Key

The following two definitions are **not equivalent**:

```sql
-- Both tenant_id and order_id form one composite partition key
PRIMARY KEY ((tenant_id, order_id))

-- tenant_id is the partition key; order_id is a clustering column
PRIMARY KEY (tenant_id, order_id)
```

The second layout puts every order of a tenant into a single partition, which can grow huge as a tenant scales. Therefore, beyond security, key design must consider **partition size, hotspots, time bounds, and required queries**. Putting the tenant in part of the key does not automatically solve load balancing.

## 5. Where Does a Trusted Tenant Source Come From?

An API often receives `orderId` from the URL or body; however, **never trust a client-asserted `tenantId`**, such as an `X-Tenant-Id` header, `?tenantId=...` query parameter, or `{"tenantId":"..."}` body field, unless that value is validated against the actor's permissions.

A trusted tenant source can be:

1. A claim inside an access token **whose signature, issuer, audience, expiration, and required security checks have been verified**.
2. A server-side session bound to the logged-in actor, looking up membership in an authoritative store.
3. Context forwarded by a trusted gateway over an authenticated internal channel and verified by the backend; never allow Internet clients to supply that header directly.

**Do not treat parsing a JWT as validating the token.** Token verification must be performed by a properly configured authentication mechanism. A syntactically valid `tenant_id` claim still requires verification against real authorization policies when users span multiple tenants or tokens can be revoked per policy.

### Separating the Tenant Source from API Parameters

Define a port to read the current tenant:

```java
public interface CurrentTenant {
    UUID requiredTenantId();
}
```

Example adapter using Spring Security resource server and `JwtAuthenticationToken`:

```java
// JwtCurrentTenant.java — imports abbreviated
@Component
public final class JwtCurrentTenant implements CurrentTenant {

    @Override
    public UUID requiredTenantId() {
        Authentication auth =
                SecurityContextHolder.getContext().getAuthentication();

        if (!(auth instanceof JwtAuthenticationToken jwtAuth)
                || !auth.isAuthenticated()) {
            throw new AccessDeniedException(
                    "Valid authentication context required");
        }

        String tenantClaim =
                jwtAuth.getToken().getClaimAsString("tenant_id");

        if (tenantClaim == null || tenantClaim.isBlank()) {
            throw new AccessDeniedException(
                    "No authorized tenant present");
        }

        try {
            return UUID.fromString(tenantClaim);
        } catch (IllegalArgumentException ex) {
            throw new AccessDeniedException(
                    "Invalid tenant claim");
        }
    }
}
```

This example assumes **Spring Security filters have already verified the access token** and system policy guarantees `tenant_id` claims are issued only by a trusted identity provider. It **does not replace** `oauth2ResourceServer(...).jwt(...)` configuration, issuer/audience validation, or membership policies. Use the Spring Security version and APIs matching your project.

For systems allowing users to switch tenants within a session, you may accept `selectedTenantId` in the URL/context, provided you verify:

```text
selectedTenantId ∈ allowedTenants(authenticatedActor)
                  AND actor has the corresponding action permission
```

Only after verifying membership and permissions do you construct a **trusted tenant context**. If the user lacks permission for the selected tenant, reject the request before executing CQL. Never blindly copy `tenantId` from the request into `SecurityContext`.

### Protecting Context Across Asynchronous Processing

`SecurityContextHolder` normally uses thread-locals in standard servlet applications. When crossing into `@Async`, executors, callbacks, Reactor, or background message processing, the context does not automatically follow the work. Use framework-supported context propagation or pass a verified **TenantScope** object explicitly, bounding the scope's lifetime.

Never store `currentTenantId` in a mutable field on a singleton repository/service: one request can overwrite another's tenant, causing hard-to-reproduce data leaks.

## 6. The Service Is the Mandatory Tenant Scoping Boundary

An order read/write service can accept only `orderId` and business payload from the controller, fetching the authenticated tenant itself:

```java
// Example service class; imports and exception mapping omitted.
@Service
public final class TenantOrderService {

    private final TenantOrderRepository repository;
    private final CurrentTenant currentTenant;

    public TenantOrderService(
            TenantOrderRepository repository,
            CurrentTenant currentTenant) {

        this.repository = repository;
        this.currentTenant = currentTenant;
    }

    public OrderView get(UUID orderId) {
        UUID tenantId = currentTenant.requiredTenantId();

        TenantOrder row = repository.findById(
                new TenantOrderKey(tenantId, orderId))
                .orElseThrow(OrderNotFoundException::new);

        return new OrderView(
                row.getKey().getOrderId(),
                row.getState(),
                row.getAmount(),
                row.getCreatedAt());
    }

    public OrderView create(CreateOrderCommand command) {
        UUID tenantId = currentTenant.requiredTenantId();

        UUID orderId = UUID.randomUUID();
        TenantOrder row = new TenantOrder(
                new TenantOrderKey(tenantId, orderId),
                command.state(),
                command.amount(),
                Instant.now());

        repository.save(row);
        return new OrderView(
                orderId, row.getState(), row.getAmount(),
                row.getCreatedAt());
    }

    public void delete(UUID orderId) {
        UUID tenantId = currentTenant.requiredTenantId();
        repository.deleteById(new TenantOrderKey(tenantId, orderId));
    }
}

// DTO without client-controlled tenantId
public record CreateOrderCommand(String state, BigDecimal amount) {}
public record OrderView(
        UUID orderId, String state, BigDecimal amount, Instant createdAt) {}
```

**This example focuses on tenant scoping:** production code also needs business validation, role/action permission checks, and appropriate error mapping. When business rules require verifying existence before deletion, read by the scoped key first; note that read-then-delete does not provide atomicity under concurrent updates.

The controller passes only the order ID:

```java
@RestController
@RequestMapping("/api/orders")
public final class OrderController {

    private final TenantOrderService service;

    public OrderController(TenantOrderService service) {
        this.service = service;
    }

    @GetMapping("/{orderId}")
    public OrderView get(@PathVariable UUID orderId) {
        return service.get(orderId);
    }

    @PostMapping
    public OrderView create(@RequestBody CreateOrderCommand request) {
        return service.create(request);
    }

    @DeleteMapping("/{orderId}")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void delete(@PathVariable UUID orderId) {
        service.delete(orderId);
    }
}
```

This way, endpoints expose no "arbitrary tenant" parameter that could accidentally pass straight to the repository. Still, **`create`/`delete` permissions must be protected**. For example, if an actor only has read permission on tenant A, `requiredTenantId()` returning A is not enough to permit deletion; check `OrderPermission.DELETE` in the authorization layer.

### Never Return Details That Help Probe Other Tenants' Resources

When tenant A requests tenant B's `orderId`, querying key `(A, orderId)` returns no data. Returning a consistent response (typically `404 Not Found` for out-of-scope resources) avoids disclosing whether an object exists in another tenant. For attempts to select a tenant where the actor lacks membership, `403 Forbidden` is typically appropriate per API contract.

Never tell the client "this order exists, but belongs to tenant B" when the actor is not authorized to know that. Internal logging may record the denial reason at an appropriate level, protecting sensitive data and adhering to audit policies.

## 7. Repository Fragments, CassandraTemplate, and Java Driver Must All Preserve the Tenant

`CassandraRepository.findById` is not the only path needing protection. The same codebase may contain custom fragments, `@Query` methods, `CassandraTemplate`, `CqlSession` calls, or migration/consumer tasks. Every read/write path for tenant data must obey the same scoping contract.

### 7.1. Fragments with Explicit Tenant Parameters

```java
public interface TenantOrderLookupFragment {

    Optional<OrderView> findForTenant(
            UUID tenantId, UUID orderId);
}
```

The method signature makes clear that the key requires both tenant and resource. **Do not expose this fragment directly to controllers**; the service passes `tenantId` from verified `CurrentTenant`. If a large codebase risks callers passing arbitrary tenants from many places, replace the UUID parameter with an `AuthorizedTenantScope` type constructed only in the authorization layer with restricted instantiation.

### 7.2. CQL with Prepared Statements

```java
// TenantOrderLookupFragmentImpl.java — imports omitted
public final class TenantOrderLookupFragmentImpl
        implements TenantOrderLookupFragment {

    private static final String READ_CQL = """
            SELECT order_id, state, amount, created_at
            FROM orders_by_tenant_id
            WHERE tenant_id = ?
              AND order_id = ?
            """;

    private final CqlSession session;
    private final PreparedStatement readStatement;

    public TenantOrderLookupFragmentImpl(CqlSession session) {
        this.session = session;
        this.readStatement = session.prepare(READ_CQL);
    }

    @Override
    public Optional<OrderView> findForTenant(
            UUID tenantId, UUID orderId) {

        Objects.requireNonNull(tenantId, "tenantId");
        Objects.requireNonNull(orderId, "orderId");

        Row row = session.execute(
                readStatement.bind(tenantId, orderId)).one();

        if (row == null) return Optional.empty();

        return Optional.of(new OrderView(
                row.getUuid("order_id"),
                row.getString("state"),
                row.getBigDecimal("amount"),
                row.getInstant("created_at")));
    }
}
```

The CQL binds the **entire composite partition key** and parameters via bind markers. Prepared statements prevent string-concatenation/injection issues from values; however, **prepared statements do not authenticate the tenant**. If the service passes tenant B for actor A, the query will still return B's data.

CQL missing the tenant:

```sql
-- Do not use as a default multi-tenant API:
SELECT *
FROM orders_by_tenant_id
WHERE order_id = ?
ALLOW FILTERING;
```

`ALLOW FILTERING` is not a security measure and can cause terrible performance. If an administrative workflow genuinely needs to look up `orderId` across tenants, build a **separately authorized administrative API** with its own table/access pattern and full auditing—never silently broaden regular tenant endpoints.

### 7.3. Using CassandraTemplate / Criteria

For the monthly listing table, a fragment using `CassandraOperations` can accept a verified tenant and build a query:

```java
public List<TenantMonthOrder> recentForTenant(
        UUID tenantId, int monthBucket,
        Instant before, int limit) {

    if (tenantId == null || before == null
            || limit < 1 || limit > 100) {
        throw new IllegalArgumentException("Invalid parameters");
    }

    Query query = Query
            .query(Criteria.where("tenant_id").is(tenantId))
            .and(Criteria.where("month_bucket").is(monthBucket))
            .and(Criteria.where("created_at").lte(before))
            .limit(limit);

    return cassandraOperations.select(
            query, TenantMonthOrder.class);
}
```

Assuming `TenantMonthOrder` maps cleanly to `orders_by_tenant_month` and `cassandraOperations` is an injected dependency. Queries must be tested against real Cassandra to verify keys and mappings; mocking `CassandraOperations` only verifies the Java call.

A bug that easily appears when building dynamic queries:

```java
// Dangerous: tenant filter is optional
if (request.tenantId() != null) {
    query = query.and(
            Criteria.where("tenant_id").is(request.tenantId()));
}
```

For tenant-scoped data, the tenant condition must be **mandatory from a trusted context**, never an optional flag toggled by the client. Prevent cases where a caller passes `null`, skips the filter, or falls back to running a broad query under a privileged database role.

## 8. Writes, Updates, and Deletes Can Also Cross Tenant Boundaries

Many teams audit `SELECT` carefully while overlooking `UPDATE`/`DELETE`. In Cassandra, writes target rows by **full primary key** and generally exhibit **upsert semantics**. A `save(entity)` with the wrong `tenantId` risks writing a duplicate record under another tenant's key, even when the original record cannot be read.

### 8.1. Never Trust Keys Inside the Request Body

The following is an anti-pattern:

```java
// Do not use: client controls both tenantId and write key.
@PostMapping
public TenantOrder save(@RequestBody TenantOrder entity) {
    return repository.save(entity);
}
```

Replace it with a DTO containing only fields the caller is permitted to supply; the backend builds `TenantOrderKey(trustedTenantId, generatedOrValidatedOrderId)`. On update endpoints, take the tenant from context and the ID from the path—**never let clients indirectly alter `tenantId` or primary keys**.

### 8.2. Updates Must Distinguish Existence, Permissions, and Upserts

Example CQL:

```sql
UPDATE orders_by_tenant_id
SET state = ?
WHERE tenant_id = ?
  AND order_id = ?;
```

The statement is tenant-scoped, yet in Cassandra writing to a nonexistent key can create a new partial row (upsert). If business rules require "update only when the order already exists," consider a conditional update with `IF EXISTS`:

```sql
UPDATE orders_by_tenant_id
SET state = ?
WHERE tenant_id = ?
  AND order_id = ?
IF EXISTS;
```

`IF EXISTS` uses **lightweight transactions (LWT)**, carrying different cost and operational trade-offs than normal reads/writes. It **does not replace authorization** and should not be used everywhere without evaluating latency, concurrency, and consistency. Additional business-state conditions, permission checks, and contention strategies may be needed.

### 8.3. Deletes and Background Jobs

`DELETE` must also bind the tenant key. Expiration jobs, sync workers, imports/exports, message consumers, or scheduled jobs typically lack an HTTP request principal; they need an **explicit system tenant scope**, authenticated event/queue sources, permission checks, and strict limits on which tenants are processed.

Never assume a job "running internally" is automatically entitled to access every tenant. When genuine cross-tenant jobs exist (aggregate billing, maintenance, compliance), isolate their permissions, execution paths, auditing, and queries from normal tenant APIs.

## 9. Pagination, Caching, Search, and Exports: Easily Overlooked Leak Paths

### 9.1. Paging State Carries No Access Authorization

With `orders_by_tenant_month`, the endpoint returns a cursor for the next page. **Cassandra's paging state only describes read progress**, not proof that the actor is authorized for the tenant.

When receiving a cursor:

1. Authenticate the actor and determine the current tenant scope.
2. Verify the cursor was issued by the server, has not expired, and has not been tampered with.
3. Validate that the cursor matches the tenant, query type, filters, bucket, sort, and API version.
4. Only then reconstruct the query with mandatory tenant scope and valid paging state.

A common design is a signed/MAC-protected cursor token or an opaque reference to server-stored state. Never let clients arbitrarily swap the tenant in a cursor, and never assume the driver's paging state prevents switching tenants. If a user loses membership after receiving a cursor, the next-page request must re-check authorization.

Cassandra paging has limitations under concurrent writes; **it does not guarantee an immutable snapshot** across pages. Tests must document API guarantees regarding stability and duplicates/omissions during concurrent writes or deletes.

### 9.2. Cache Keys Must Include the Tenant

A dangerous bug:

```java
// Wrong if orderId can collide or belong to another tenant
@Cacheable(cacheNames = "orders", key = "#orderId")
public OrderView get(UUID orderId) { ... }
```

With a shared cache, tenant B could receive an object cached for tenant A if keys collide or if the cache path bypasses authorization. Wrap caching on a method accepting an explicit trusted tenant:

```java
@Cacheable(
    cacheNames = "orders",
    key = "#tenantId.toString() + ':' + #orderId.toString()")
public OrderView loadScoped(UUID tenantId, UUID orderId) {
    // Call only from a service that has verified tenantId.
    ...
}
```

Ensure invalidation policies evict the exact scoped cache key on updates/deletes. Scoped caching still does not decide permissions: the actor must be authorized before reading from cache, even on a cache hit.

### 9.3. Batches, Reports, and Full-Text Search

Lookup tables by `state` or `event_type` are often denormalized or synced to a search engine. **Indexes/search engines must also receive and enforce verified tenant filters**, not just the source Cassandra table. Reports and exports carry high risk because they return bulk data; enforce tenant scoping in every query, cap record counts, stream/page safely, and check download authorization on exported files.

If a `GET /orders/count` or aggregate analytics endpoint omits the tenant predicate, it can leak metadata or activity volumes of other tenants even without exposing individual order details.

## 10. Cassandra Roles, Network, and Secret Management

Application-layer security and database security reinforce each other.

- **Cassandra authentication/authorization:** configure authentication and RBAC per version, create dedicated application roles, and grant only required keyspace/table permissions. Never use superuser accounts for everyday applications.
- **Network restrictions:** allow only authorized services/hosts to reach the cluster; control internal connection paths.
- **Transport encryption:** enable and verify TLS for driver ↔ Cassandra connections per policy, validating certificates without arbitrarily disabling certificate/hostname checks.
- **Credentials/secrets:** use a secret manager or managed environment variables, rotate credentials, and never hardcode passwords in repositories or logs.
- **Encryption at rest:** choose appropriate mechanisms (storage/volume/managed platform and compliance requirements), protecting backups/snapshots and file access.
- **Query/audit logging:** log permission denials, sensitive actions, and correlation IDs while keeping raw tokens, credentials, PII, and customer payloads out of logs.

**Standard Cassandra RBAC operates at the role/resource level such as keyspaces/tables, and does not automatically enforce per-partition tenant barriers inside a shared table.** When all tenants share one database account and shared tables, tenant isolation is the responsibility of the application/authorization layers and API design. If users connect directly via CQL and require DB-level isolation, evaluate a different isolation model.

### Rules for Multi-Service Systems

Service-to-service calls may forward end-user tokens, use scoped exchanged tokens, or authenticate with explicit service identities. **Never accept a `"tenant_id"` sent by an upstream service as an unverified string** if the backend cannot verify its source and corresponding permissions. Every hop needs an explicit trust contract, access control, and audit trail.

## 11. Consistency in Multi-Tenant Tables Related to Security

Cassandra is a distributed database; read/write consistency levels affect how quickly recent changes become visible. However, **consistency does not replace authorization**:

- `LOCAL_QUORUM` or `LOCAL_ONE` controls how many replicas participate within the local datacenter per configuration; it does not decide which tenant an actor can read.
- Reading stale data can cause a service to enforce outdated decisions if memberships/permissions are stored only in Cassandra and cached or read at insufficient consistency.
- Revoking user access requires dedicated design: token expiration, membership invalidation, cache TTLs, permission versioning, or online checks depending on sensitivity.
- Multi-table denormalization can lag temporarily. Therefore, never rely on a lagging read-model replica as the sole source of truth for sensitive access decisions.

**Example:** a user was just removed from tenant A, yet an older token still carries `tenant_id=A`. If the backend trusts valid claims blindly while policy requires immediate revocation, the user can keep accessing data until the token expires. You need revocation or live membership verification per security requirements; placing the tenant in the partition key does not solve this scenario.

## 12. Real Testing with at Least Two Tenants

Unit tests mocking repositories check whether the service builds the right key, but do not verify entity mapping, CQL, or partition keys in Cassandra. Use **real Cassandra / Testcontainers** for integration tests, alongside HTTP/Spring Security tests for authentication boundaries.

### 12.1. Intentional Test Dataset

Create two distinct tenants intentionally sharing the **same `orderId`** to catch missing scope bugs:

| Record | tenant_id | order_id | state |
| --- | --- | --- | --- |
| A | `tenantA` | `sameOrderId` | `CREATED` |
| B | `tenantB` | `sameOrderId` | `CANCELLED` |
| A2 | `tenantA` | `anotherOrderId` | `PAID` |

If the repository queries with the right tenant key, tenant A sees `CREATED` for `sameOrderId`, while tenant B sees `CANCELLED`. If an API caches solely by `orderId` without tenant scoping, this dataset catches the bug immediately.

Sketch of an integration test (after configuring schema, real Spring Data repository, and Cassandra container):

```java
@Test
void compositeKeyPhanBietHaiTenantCungOrderId() {
    UUID a = UUID.randomUUID();
    UUID b = UUID.randomUUID();
    UUID sameId = UUID.randomUUID();
    Instant now = Instant.parse("2026-11-25T00:00:00Z");

    repository.save(new TenantOrder(
            new TenantOrderKey(a, sameId),
            "CREATED", BigDecimal.TEN, now));

    repository.save(new TenantOrder(
            new TenantOrderKey(b, sameId),
            "CANCELLED", BigDecimal.ONE, now));

    TenantOrder fromA = repository.findById(
            new TenantOrderKey(a, sameId)).orElseThrow();
    TenantOrder fromB = repository.findById(
            new TenantOrderKey(b, sameId)).orElseThrow();

    assertEquals("CREATED", fromA.getState());
    assertEquals("CANCELLED", fromB.getState());
    assertNotEquals(fromA.getKey(), fromB.getKey());
}
```

This test proves **keys and mappings work against real Cassandra**; it does not yet prove JWT/role validation. Add separate service/API tests where a tenant A actor sends tenant B's ID or attempts to alter headers/body/cursors.

### 12.2. Cross-Tenant Prevention Test Matrix

| Scenario | Setup | Expected Outcome |
| --- | --- | --- |
| Read own tenant | Token A, ID belonging to A | Succeeds when actor has `read` permission |
| Read another tenant's ID | Token A, ID belonging only to B | Does not return B's data or disclose B's record exists |
| Two tenants with colliding IDs | Token A/B, same `orderId` | Each tenant receives only its own record |
| Write with spoofed tenant | Token A, body has `tenantId=B` | Field rejected or ignored; record belongs solely to tenant A |
| Update/delete another tenant | Token A, ID belonging to B | B's record remains unchanged |
| Switch tenant via header/query | Token A, `X-Tenant-Id=B` | Does not switch scope unless actor is authorized |
| Revoked tenant membership | Old token/session for A | Enforced per defined revocation policy |
| Bucketed listing | Token A, multiple months and tenants | No rows from B mixed into any page/bucket |
| Cursor swapped across tenants | A's cursor used by B | Rejected; never leaks A's data |
| Shared cache | Two tenants with same ID | Cache never returns the wrong tenant's object |
| Export/report/search | Token A, bulk query | Only A's data or authorized scope |
| Async/background job | Event with tenant and actor/service identity | Job accesses only authorized tenant; context never leaks across tasks |

### 12.3. Unit Test Verifying the Tenant Source

For a service using `CurrentTenant`, mock both `repository` and `currentTenant` to confirm:

```java
@Test
void serviceLuonDungTenantDaXacThuc() {
    UUID trustedTenant = UUID.randomUUID();
    UUID orderId = UUID.randomUUID();

    CurrentTenant currentTenant = mock(CurrentTenant.class);
    TenantOrderRepository repository =
            mock(TenantOrderRepository.class);

    when(currentTenant.requiredTenantId()).thenReturn(trustedTenant);
    when(repository.findById(
            new TenantOrderKey(trustedTenant, orderId)))
            .thenReturn(Optional.empty());

    TenantOrderService service =
            new TenantOrderService(repository, currentTenant);

    assertThrows(OrderNotFoundException.class,
            () -> service.get(orderId));

    verify(repository).findById(
            new TenantOrderKey(trustedTenant, orderId));
}
```

The example assumes `OrderNotFoundException` is an application-defined exception. Without `equals/hashCode` on `TenantOrderKey`, `verify` with a new key instance may fail even with identical fields—another reason entity keys need proper equality.

Mock tests above **do not replace** Spring Security tests: in API tests, simulate valid and invalid tokens/roles or use real test token issuance, verifying the security chain validates issuer/audience and membership. If tests replace the entire security filter with a mock principal, they only prove the controller/service handles that principal.

## 13. Common Attack Scenarios and Implementation Bugs

### Case 1 — IDOR via findById

An API reads an ID from the URL and queries a table keyed solely by `order_id`, returning the record without checking tenant. Actor A guesses or obtains B's ID and reads it. **Fix:** check resource permissions and/or design queries to always include a trusted tenant scope, and test for BOLA.

### Case 2 — Free-Form Tenant Header

A gateway sets `X-Tenant-Id`, yet the backend also accepts that header from the Internet and uses it directly to filter. An actor changes the header to switch query scope. **Fix:** obtain context only through backend-trusted authentication; lock down network/gateway boundaries; cross-check actor membership.

### Case 3 — Listing Filters by Tenant, Detail Does Not

`findRecentByTenantId(...)` is safe, yet `findByOrderId(...)` omits the tenant. QA checks only the list screen and misses the detail endpoint. **Fix:** audit all read and mutation paths, annotate tenant-scoped APIs, and write cross-tenant tests for every route.

### Case 4 — Background Job Retains Stale Tenant

A singleton service stores `currentTenantId` in a mutable field; two concurrent requests overwrite each other. **Fix:** use proper request/security context propagation or an immutable per-task scope; never use mutable global tenant state.

### Case 5 — Unscoped Cursor or Cache

Page 1 is secure, yet the API accepts another tenant's paging state or caches by `orderId`. **Fix:** bind cursors/cached entries to tenant, filters, and verified permissions; test colliding IDs/cursors across two tenants.

### Case 6 — Authorization Queries Relying on a Lagging Read Model

Membership was just revoked, yet a denormalized table or cache is out of sync. **Fix:** treat permissions as decision data with dedicated consistency and freshness requirements; use token lifetimes, live checks, or policy-driven invalidation.

### Case 7 — Assuming Cassandra Native Users Isolate Tenants

The application shares one database role granted `SELECT` on a multi-tenant table. Actor B exploits an arbitrary-CQL API or an internal service missing scope checks and reaches other data. **Fix:** restrict CQL execution rights, never expose multi-tenant query consoles to end users, enforce checks in APIs, and consider separate keyspaces/clusters when DB-level isolation is required.

## 14. Security Design and Review Checklist

- [ ] Every shared-tenant table has intentionally designed access patterns and partition keys; tenant scope appears on every appropriate read path.
- [ ] Tenant comes from trusted identity/session or verified membership; request headers/bodies/queries never self-grant access.
- [ ] Repository IDs and custom CQL require tenant; fragments/Templates/Driver paths cannot bypass tenant scoping.
- [ ] All **reads, creates, updates, deletes, counts, searches, exports, and background jobs** enforce the same tenant isolation rules.
- [ ] **Action permissions** are checked in addition to resolving the tenant.
- [ ] Entities are constructed with backend-supplied tenant IDs; clients cannot alter partition keys.
- [ ] Cache keys, paging cursors, messages, and exported files are all bound to the tenant.
- [ ] When an actor belongs to multiple tenants, switching tenants checks membership/permissions; revocation enforces freshness policies.
- [ ] Database roles follow least privilege; TLS/secrets/backups/audits are properly managed.
- [ ] Tests use **at least two tenants with colliding order IDs**, covering detail, listing, update/delete, cache, cursors, and admin paths.
- [ ] Integration tests execute real CQL/repositories against Cassandra; API tests verify real authentication and authorization.
- [ ] `ALLOW FILTERING`, secondary indexes, or knowing a partition key are never treated as proof of authorization.

## 15. Practical Exercises

**Exercise 1 — IDOR Bug:** build a detail endpoint taking `orderId`, write a test where tenant A's token accesses B's ID. Then fix it to use `TenantOrderKey(trustedTenant, orderId)` and add action-permission checks.

**Exercise 2 — Query-Driven Tables:** for "20 newest orders in 7 days" and "detail lookup by ID," design at least two Cassandra tables. Specify partition keys, clustering keys, appropriate CQL queries, and how all tables preserve tenant scoping.

**Exercise 3 — Writing a Safe Fragment:** implement `TenantOrderLookupFragment` using `CqlSession` and `CassandraOperations`. Compare APIs with and without tenant context; add unit tests verifying correct tenant usage and integration tests against real data.

**Exercise 4 — Cursors and Caching:** simulate two tenants sharing the same `orderId` and two distinct query cursors. Design the cache-key format and cursor validation logic so cross-tenant reads are impossible; test what happens when an old token loses membership.

**Exercise 5 — Reviewing Background Workloads:** a CSV export job for a tenant and a consumer processing order-update events. Describe the trusted tenant source in each flow, permission checks, safeguards against context leakage under concurrency, and required auditing.

**Remember:** in **Spring Data Cassandra**, placing `tenant_id` in the partition key locates data and makes tenant scope explicit in repositories, entities, and CQL. Yet **tenant isolation is a property of the entire flow—authentication → authorization → querying → cache/paging → writes/deletes**—not an automatic side effect of a key column. When the tenant is always verified and enforced across every access pattern, the application drastically reduces cross-tenant data access risks while respecting Cassandra's table design, consistency, and performance model.

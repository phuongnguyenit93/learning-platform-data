# Evaluating Data Isolation When Multiple Tenants Share a Model

A SaaS application may serve hundreds or thousands of organizational customers (**tenants**) on the same Java system. They share source code, entity models, repositories, database tables, database clusters, or parts of the infrastructure. That design saves cost and enables uniform deployment, yet creates a critical security requirement: **tenant A's data must not be read, modified, exported, deleted, or inferred without authorization from tenant B**.

In JPA, merely adding a `tenantId` field to an entity is **not enough**. A `findById(id)` method, a JPQL query missing a predicate, native SQL, a batch job, an association join, a wrong cache key, a CSV export, or a database connection reused in the wrong context can all break the tenant boundary.

The lesson **"Evaluating Data Isolation When Multiple Tenants Share a Model"** belongs to the **Data Security** chapter in the **Data Persistence Relational Access ORM JPA** module, presenting a method to design and **evidence-verify** a multi-tenant system sharing a domain/entity model.

Key questions:

- What levels of data/infrastructure sharing exist? When should tenants share tables, separate schemas, or separate databases?
- Where does tenant identity come from, is it trustworthy, and how is it propagated across `EntityManager`/transactions?
- Where can a JPA query, bulk update, native SQL statement, or relationship accidentally cross a tenant boundary?
- Which layers do Hibernate multitenancy, application predicates, and PostgreSQL row-level security (RLS) protect?
- How should composite keys, unique constraints, foreign keys, and version columns be designed?
- Do caches, search indexes, message consumers, scheduled jobs, backups, logging, and report exports preserve tenant isolation?
- Which criteria and integration tests establish that isolation **meets requirements**, rather than relying solely on code review impressions?

> **Principle:** Tenant isolation is not an occasional `WHERE tenant_id = ?` scattered across code. It is a **system-wide security contract**: authenticating the tenant, restricting permissions on every operation, enforcing data constraints, managing persistence contexts, guarding secondary access paths, and verifying with independent tests.

---

## 1. Who Is a Tenant?

In a multi-tenant model, a **tenant** is typically an organization/paying customer with its own data scope and configuration:

```text
Tenant ACME:
    Users: Alice, Bob
    Orders: 100, 101
    Products: 20, 21

Tenant BETA:
    Users: Carol
    Orders: 200, 201
    Products: 30, 31
```

Tenants may share:

- Application and business logic.
- JPA entity classes.
- Database server.
- Schema or tables.
- Cache cluster.
- Message broker and search index.

However, **access rights** must be restricted by tenant and by user/role within that tenant.

A tenant is not necessarily a single user. Within tenant ACME, Alice might only be allowed to view Orders she manages, while Bob may be a manager allowed to view the entire tenant. Therefore:

```text
Right tenant
    ≠
Authorized to view every resource in the tenant
```

**Tenant isolation** and **object-level authorization** are two layers that must work together.

## 2. Isolation Dimensions to Evaluate

| Dimension | Question |
|---|---|
| **Logical/data** | Does every row/document have a clear, mandatory tenant owner? |
| **Read authorization** | Are all queries/lookups/counts/exports scoped to the tenant? |
| **Write authorization** | Do INSERT/UPDATE/DELETE prevent affecting another tenant? |
| **Referential integrity** | Can a child in tenant A reference a parent in tenant B? |
| **Transaction/context** | Is the EntityManager/connection bound to the right tenant throughout the unit of work? |
| **Cache** | Do cache keys/entries distinguish tenants? |
| **Async/integration** | Do jobs, messages, and consumers carry a trusted tenant context? |
| **Operational** | Do backup/restore, migrations, support, and analytics cross boundaries? |
| **Physical** | Are resources, schemas, databases, or encryption keys separated? |
| **Availability** | Can a high-load tenant disrupt other tenants? |

A system may achieve **logical isolation** without having **physical isolation**. Never advertise "completely separated data" if in reality only tenant predicates exist.

## 3. Typical Threat Model

Consider these actors/incidents:

1. A legitimate user of tenant A guesses an Order ID belonging to tenant B.
2. A repository developer forgets the tenant predicate in a new method.
3. An endpoint accepts `tenantId` directly from URL/body and trusts it as authority.
4. A native SQL/bulk JPQL `UPDATE` lacks tenant scoping.
5. A dynamic filter/sort API allows searching on another tenant's sensitive field.
6. A worker reads a message missing a tenant and reuses a stale `ThreadLocal` tenant.
7. An L2/Redis cache key is only `orderId`, while IDs collide across tenants.
8. A DBA/migration runs an `UPDATE` without a `WHERE tenant` clause.
9. A support/admin endpoint has broad permissions without auditing.
10. A backup of tenant A contains rows from other tenants.
11. A shared search index lacks a tenant filter.
12. An aggregate reporting system returns counts across all tenants.

The goal of evaluation is to find **boundary-crossing paths** in both code and operations, not merely prove that one specific repository method runs properly.

## 4. Data "Leakage" Is Not Only SELECT Returning Rows

Manifestations of violations:

- Viewing the contents of another tenant's Order.
- Changing the status of or deleting another tenant's Order.
- Creating an OrderLine referencing another tenant's Product.
- Exporting the entire database.
- Counting another tenant's Orders via an aggregate endpoint.
- Sorting/filtering on an internal field and inferring information.
- A cache returning another tenant's DTO by mistake.
- Logs/traces containing payloads of other customers' data.
- Restoring the wrong backup and overwriting another organization's data.
- Duplicate/late event messages modifying an aggregate in the wrong tenant.

**Evaluation must cover confidentiality, integrity, and operational capability**, not just preventing one form of SQL injection.

---

## 5. Three Common Isolation Models

Three ways to organize relational data:

1. **Shared database, shared schema, shared tables**: multiple tenants share tables, typically using a `tenant_id` column.
2. **Shared database, separate schemas**: each tenant has its own schema.
3. **Separate database per tenant**: each tenant has its own database/logical database, possibly still on the same cluster.

A system can be hybrid: small tenants share tables while large tenants get dedicated schemas/databases.

## 6. Model 1: Shared Tables with tenant_id

```sql
CREATE TABLE purchase_orders (
    id BIGINT PRIMARY KEY,
    tenant_id UUID NOT NULL,
    status VARCHAR(20) NOT NULL,
    total_amount DECIMAL(18,2) NOT NULL
);
```

Data:

```text
id   tenant_id   status
100  ACME        NEW
101  ACME        PAID
200  BETA        NEW
201  BETA        CANCELLED
```

Advantages:

- Easier schema sharing and migrations.
- Simpler connection pooling.
- Cost-effective for many small tenants.
- Controlled cross-tenant aggregation is possible when needed.

Risks:

- Missing a `tenant_id` predicate can immediately read/write across tenants.
- Improperly scoped constraints cause tenants to interfere with each other.
- A large tenant can cause noisy-neighbor effects in the same table/index.
- Backing up/deleting/restoring a single tenant requires exact filtering by ownership.
- SQL outside JPA must also be protected.

This is a **logical isolation** model requiring explicit layers of defense.

## 7. Model 2: One Schema per Tenant

```text
Database: saas_db
    schema acme:
        purchase_orders
        products
    schema beta:
        purchase_orders
        products
```

Advantages:

- Clearer schema boundary.
- Per-schema backup/export/migration can be convenient depending on DBMS.
- Some access permissions can be granted per schema.

Risks:

- Connections must select the proper schema before every query.
- Wrong or leftover `search_path`/schema switching in the pool can switch to the wrong tenant.
- Migrations must be executed and verified across many schemas.
- Object counts, schema versions, and operational work grow quickly.
- A DB admin or broadly privileged role can still access all schemas.

**Separate schemas do not equate to separate databases, nor do they guarantee the application routes to the right schema.**

## 8. Model 3: One Database per Tenant

```text
Tenant ACME → Database acme_db
Tenant BETA → Database beta_db
```

Advantages:

- Stronger data-plane separation.
- Backup/restore, scaling, quotas, and maintenance can be tuned per tenant.
- Easier to define database-level roles and encryption/key policies for certain requirements.
- Failures in one database may be better isolated, depending on topology.

Risks:

- Complex provisioning/migrations/monitoring.
- Connection pools can grow with tenant count.
- Wrong tenant routing can target the wrong database.
- If all databases sit on the same host/cluster, physical infrastructure is still shared.
- Cross-tenant analytics are harder and require authorized pipelines.

A separate database does not prevent **IDOR/BOLA** on its own if the application holds credentials to multiple databases and routes incorrectly.

## 9. Model Comparison Table

| Criterion | Shared Tables | Separate Schemas | Separate Databases |
|---|---|---|---|
| Cost per tenant | Usually low | Medium | Usually higher |
| Migrations | One primary schema | Multiple schemas | Multiple databases |
| Risk of missing tenant WHERE | Very significant | Reduced, though routing remains critical | Reduced inside one DB; routing remains critical |
| Physical isolation | Low | Still shares database | Can be higher |
| Per-tenant backup/restore | Harder | DBMS-dependent, can be easier | Usually easier |
| Number of database objects | Low | Grows per tenant | Grows per tenant |
| Pool/resource management | Relatively simple | Requires schema context hygiene | Requires per-tenant routing/pooling |
| Noisy neighbor | Shared tables/indexes | Shared DB resources | Better resource separation possible |
| Cross-tenant reporting | Technically easy; must be guarded | Requires consolidation | Requires aggregation pipelines |
| Compliance/residency | Needs dedicated evaluation | Needs dedicated evaluation | Configurable per tenant/region |

This provides **architectural guidance**, not an absolute evaluation. Actual security depends on DB permissions, connection routing, roles, logging, backups, tests, and operations.

## 10. Choosing Isolation Level Based on Requirements

A decision process:

1. Classify data (regular, sensitive, payment information, trade secrets...).
2. Identify customer requirements for data residency, backup, deletion, audit, and isolation.
3. Estimate tenant count, data/traffic volume, and SLAs.
4. Assess trustworthiness of writers and DB enforcement capabilities.
5. Analyze provisioning/migration/monitoring costs.
6. Identify where strong physical isolation is required.
7. Test leak scenarios and operational procedures.
8. Choose a model or hybrid route with clear policies.

Do not assume "larger customers automatically require a separate database"; the decision must tie to the actual threat model, SLA, infrastructure, and contracts.

---

## 11. The Concept of Tenant Ownership

All tenant-owned data needs an explicit owner:

```text
PurchaseOrder → Tenant
Product → Tenant
OrderLine → PurchaseOrder + Tenant
PaymentAttempt → Order + Tenant
Attachment → Tenant + owning resource
AuditEvent → Tenant + actor
```

System-wide shared tables such as country codes or a public product catalog may lack a tenant owner, but they must be **explicitly declared as global data**.

Avoid situations where some entities are implicitly treated as global merely because they lack a `tenant_id` column.

## 12. Classifying Entities by Tenancy

| Entity Type | Examples | Rule |
|---|---|---|
| Tenant-owned | Order, Invoice | Mandatory tenant owner |
| Shared immutable reference | Country, CurrencyCode | Can be global; read-only for ordinary users |
| Tenant configuration | TenantSettings | Tenant-scoped; internal tenant admin permission |
| Cross-tenant platform metadata | BillingPlan, PlatformFeature | Platform permissions; not via shared tenant repositories |
| Platform audit/operations | JobRun, Deployment | Needs dedicated access control |
| Cross-tenant analytics | Aggregated metrics | De-identification/consent/policy as required |

Do not force every entity to use the same tenant predicate if global data genuinely has different semantics. Exceptions, however, must be deliberate and reviewed.

## 13. Tenant ID Is Identifying Data, Not Proof of Authorization

Request:

```http
GET /api/orders/200
X-Tenant-Id: beta
```

If the server trusts raw `X-Tenant-Id`, an ACME user can try switching tenants simply via header.

A tenant ID chosen in a request can only serve as **input for permission verification**, never as authority.

Required:

- Authenticate identity (session/JWT/service identity).
- Verify the identity's tenant membership/assignment.
- If a user belongs to multiple tenants, verify whether the selected tenant is permitted.
- Wrap into a trusted tenant context.
- Never use an unverified header/body field as the final tenant scope.

## 14. Users May Belong to Multiple Tenants

A user may be a consultant for both ACME and BETA.

Model:

```text
User U
  membership tenant=ACME role=EDITOR
  membership tenant=BETA role=VIEWER
```

When BETA is selected:

- Queries are scoped to BETA.
- WRITEs must evaluate the `VIEWER` role and may be denied.
- Caches/keys/transactions use BETA.
- Never merge the `EDITOR` role from ACME into BETA.

**Tenant membership and roles are evaluated within the selected tenant**, not merely by checking whether the user exists system-wide.

## 15. TrustedTenantContext

An abstraction:

```java
public record TenantContext(
    UUID tenantId,
    String principalId,
    Set<String> roles
) {
    public TenantContext {
        Objects.requireNonNull(tenantId);
        Objects.requireNonNull(principalId);
        roles = Set.copyOf(roles);
    }
}
```

A service receives an **authenticated and authorized context**:

```java
public OrderView findOrder(
        Long orderId,
        TenantContext actor) {
    // Build query using actor.tenantId(), never a request tenant.
}
```

Never let controllers arbitrarily construct `new TenantContext(headerTenantId, ...)` without verifying membership.

## 16. Fail Closed When Tenant Is Missing

A dangerous bug:

```java
UUID tenantId = TenantHolder.get();

if (tenantId == null) {
    return repository.findAll(); // Wrong: returns all tenants.
}
```

Replace with:

```java
UUID tenantId = requireTrustedTenant();
```

and fail when context is absent. For platform-level operations requiring cross-tenant access, use **separate APIs/services/roles**—never default a missing tenant to "all tenants".

## 17. Tenant Context Must Be Immutable Within a Unit of Work

Avoid:

```text
Transaction T1 begins for ACME
Loads ACME's Order
Mid-transaction switches TenantHolder to BETA
Loads BETA's Product inside the same EntityManager
```

That mixes data from two scopes inside a single persistence context.

Safer design:

- Determine the tenant before opening the `EntityManager`/transaction.
- Never change tenants mid-transaction.
- Never reuse one tenant's `EntityManager` for another tenant.
- For authorized cross-tenant operations, use explicit orchestration and transaction boundaries.
- Enforce immutable tenant state or comparison guards at request/transaction boundaries.

## 18. ThreadLocal Is Not an Identity Provider

A convenient approach in imperative Spring:

```java
public final class TenantHolder {
    private static final ThreadLocal<UUID> CURRENT =
        new ThreadLocal<>();

    public static UUID requireTenant() {
        UUID tenant = CURRENT.get();
        if (tenant == null) {
            throw new IllegalStateException("Missing tenant");
        }
        return tenant;
    }

    public static void set(UUID tenant) {
        CURRENT.set(Objects.requireNonNull(tenant));
    }

    public static void clear() {
        CURRENT.remove();
    }

    private TenantHolder() {}
}
```

If used, it must be populated from the trusted authorization layer and **always cleared in `finally`**.

```java
try {
    TenantHolder.set(authorizedTenantId);
    chain.doFilter(request, response);
} finally {
    TenantHolder.clear();
}
```

`ThreadLocal` is merely a **way to pass context within the current thread**, not an authentication or authorization mechanism.

## 19. @Async, Thread Pools, and Tenant Context

`@Async` and executors run on different threads. `ThreadLocal` may:

- Fail to propagate to the worker.
- Be missing, causing queries without a tenant if fallback code is unsafe.
- Retain a leftover tenant from a prior task if not cleared.
- Leak when thread pools reuse threads.

Solutions:

- Pass tenant ID/authorization scope explicitly into jobs.
- Authenticate job source/service identity where needed.
- Set context at the worker entrypoint with `try/finally` cleanup.
- With executor wrappers, propagate deliberately without over-copying sensitive details.
- Never use `InheritableThreadLocal` as a general solution for thread pools.

## 20. Reactive Stacks Have Different Context Semantics

In reactive programming, a request can hop across threads. `ThreadLocal` is not a reliable way to bind a tenant across reactive operators.

When using Reactor or reactive transaction management, use the appropriate context propagation model (e.g., Reactor Context) and reactive-stack APIs.

Do not copy a `ThreadLocal` solution from imperative JPA to reactive code and assume it protects every query.

## 21. Transactions Must Open After Selecting the Tenant

Especially with tenant-aware session/connection routing:

```mermaid
sequenceDiagram
    participant C as HTTP Client
    participant A as Auth/Tenant Resolver
    participant S as Service
    participant EM as EntityManager
    participant DB as Database
    C->>A: Request + authenticated identity
    A->>A: Validate membership and selected tenant
    A->>S: Trusted TenantContext
    S->>EM: Begin tenant-scoped unit of work
    EM->>DB: Query/UPDATE under selected tenant
    DB-->>EM: Authorized tenant data
    EM-->>S: Result
    S-->>C: Scoped DTO
```

If the application creates a Hibernate Session or acquires a pooled connection **before the tenant is determined**, changing `ThreadLocal` afterward may be too late, depending on provider/connection strategy.

---

## 22. Schema for the Shared-Table Model

A PostgreSQL example (syntax and UUID type depend on DBMS):

```sql
CREATE TABLE tenants (
    id UUID PRIMARY KEY,
    display_name VARCHAR(150) NOT NULL
);

CREATE TABLE purchase_orders (
    id BIGINT PRIMARY KEY,
    tenant_id UUID NOT NULL REFERENCES tenants(id),
    external_reference VARCHAR(100) NOT NULL,
    status VARCHAR(20) NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    version BIGINT NOT NULL DEFAULT 0,

    CONSTRAINT uq_order_tenant_id
        UNIQUE (tenant_id, id),
    CONSTRAINT uq_order_external_reference
        UNIQUE (tenant_id, external_reference),
    CONSTRAINT ck_order_status
        CHECK (status IN ('NEW','PAID','CANCELLED'))
);
```

Here:

- `id` is globally unique in the table.
- `tenant_id` is mandatory.
- `UNIQUE(tenant_id,id)` provides a composite referenced key for tenant-safe FKs.
- `external_reference` can repeat **across tenants** but is unique **within a tenant**.
- `version` supports optimistic concurrency.

A composite primary key `(tenant_id,id)` can be used instead of a globally unique ID; both options require evaluating mapping/identifier strategies and query patterns.

## 23. Why Must UNIQUE Be Scoped by Tenant?

Suppose two customers share invoice code `INV-001`:

```text
ACME / INV-001
BETA / INV-001
```

If you create:

```sql
UNIQUE (external_reference)
```

BETA cannot use a valid code just because ACME already used it.

Usually you want:

```sql
UNIQUE (tenant_id, external_reference)
```

However, some IDs such as external provider transaction IDs may be globally unique by provider contract; classify **business uniqueness** rather than blindly prepending tenant to every unique index.

## 24. Composite Foreign Keys Prevent Cross-Tenant Links

An OrderLine has:

```sql
CREATE TABLE order_lines (
    id BIGINT PRIMARY KEY,
    tenant_id UUID NOT NULL,
    order_id BIGINT NOT NULL,
    product_id BIGINT NOT NULL,
    quantity INTEGER NOT NULL,

    CONSTRAINT fk_line_order_tenant
        FOREIGN KEY (tenant_id, order_id)
        REFERENCES purchase_orders (tenant_id, id)
);
```

If tenant ACME attempts to create an OrderLine pointing to BETA's Order, the composite FK **fails to match**, even if the Order ID exists.

With only:

```sql
FOREIGN KEY (order_id)
REFERENCES purchase_orders(id)
```

the DB still allows an ACME child to reference a BETA Order if the individual IDs are valid.

**Tenant-aware FKs are a crucial integrity defense layer in shared-table multitenancy.**

## 25. Product FK Also Needs Tenant Alignment

If `product_id` is a tenant-owned Product, add:

```sql
CREATE TABLE products (
    id BIGINT PRIMARY KEY,
    tenant_id UUID NOT NULL REFERENCES tenants(id),
    name VARCHAR(150) NOT NULL,
    CONSTRAINT uq_product_tenant_id UNIQUE (tenant_id, id)
);

ALTER TABLE order_lines
ADD CONSTRAINT fk_line_product_tenant
FOREIGN KEY (tenant_id, product_id)
REFERENCES products (tenant_id, id);
```

Thus an OrderLine cannot link to a Product belonging to another tenant, regardless of whether a JPA service forgot to check.

If Product is intentionally a global catalog, design the FK differently and document the exception; do not add a fake `tenant_id` to global data without business semantics.

## 26. Multiple Columns Sharing the Same Tenant Must Align

An association might contain:

```text
OrderLine.tenantId = ACME
OrderLine.orderId = Order belonging to BETA
OrderLine.productId = Product belonging to ACME
```

Even though `OrderLine.tenantId` is right on the Java object, the relationship still leaks tenants.

Checklist:

- Child → parent FKs are tenant-scoped.
- Parent → tenant FKs exist.
- Joins include both tenant and ID where needed.
- Never let users assign arbitrary parent IDs from another tenant.
- Test direct SQL `INSERT`/`UPDATE` to prove the DB blocks cross-tenant references.

## 27. The tenant_id Column Must Be Mandatory

Do not allow:

```sql
tenant_id UUID NULL
```

in a tenant-owned table if `NULL` could be interpreted uncontrollably as "global" or "any tenant".

A row with an undefined owner makes queries/authorization ambiguous.

Good design:

- `NOT NULL` in the DB.
- FK to `tenants` where appropriate.
- No default fallback owner.
- Tenant owner assigned from trusted context on `INSERT`.
- Consider DB triggers/constraints/privileges if ownership must never change.

## 28. Should Tenant ID Be Mutable?

An application may map:

```java
@Column(
    name = "tenant_id",
    nullable = false,
    updatable = false
)
private UUID tenantId;
```

`updatable=false` keeps the provider from including the column in normal managed `UPDATE`s, but **does not stop privileged JDBC/native SQL from altering `tenant_id`**.

If data cannot transfer owners:

- Services expose no tenant-changing operation.
- Database privileges or triggers/constraints enforce immutability where required.
- Audit any special migration/tenant transfer.
- For legitimate transfers, treat them as a dedicated workflow checking all dependent rows/FKs and caches.

Do not mistake a mapping annotation for a DB security policy.

## 29. Composite Primary Key or Global ID?

**Globally unique ID + `tenant_id`:**

- Simple `@Id Long/UUID` mapping.
- URLs can take a single ID.
- Still requires `tenant_id` in `WHERE` to check authorization.
- FKs should enforce tenant alignment.

**Composite PK `(tenant_id, local_id)`:**

- Tighter tenant-scoped identity constraints.
- Can use `@EmbeddedId`/`@IdClass`.
- More complex associations and APIs.
- Requires examining Hibernate/JPA identity maps, key generators, and foreign keys.

Do not choose composite keys merely as a substitute for authorization; even when a key contains the tenant, the server must still verify the caller owns that tenant.

---

## 30. Illustrative JPA Entity

```java
import jakarta.persistence.*;
import java.time.Instant;
import java.util.UUID;

@Entity
@Table(
    name = "purchase_orders",
    uniqueConstraints = @UniqueConstraint(
        name = "uq_order_external_reference",
        columnNames = {"tenant_id", "external_reference"}
    )
)
public class PurchaseOrder {

    @Id
    private Long id;

    @Column(
        name = "tenant_id",
        nullable = false,
        updatable = false
    )
    private UUID tenantId;

    @Column(
        name = "external_reference",
        nullable = false
    )
    private String externalReference;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private OrderStatus status;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @Version
    private Long version;

    protected PurchaseOrder() {}

    public static PurchaseOrder create(
            Long id,
            UUID trustedTenant,
            String externalRef,
            Instant now) {
        PurchaseOrder order = new PurchaseOrder();
        order.id = id;
        order.tenantId = trustedTenant;
        order.externalReference = externalRef;
        order.status = OrderStatus.NEW;
        order.createdAt = now;
        return order;
    }

    public Long getId() { return id; }
    public UUID getTenantId() { return tenantId; }
    public OrderStatus getStatus() { return status; }
}
```

```java
public enum OrderStatus {
    NEW, PAID, CANCELLED
}
```

This snippet illustrates identity/tenancy, not a complete example of ID generation, validation, or authorization. A factory accepting `trustedTenant` **does not automatically ensure the caller passed a trusted identity**; validation must happen at the service boundary.

## 31. @Version Is Not Tenant Isolation

```java
@Version
private Long version;
```

helps detect optimistic concurrency conflicts when multiple writers update the same row while adhering to the version policy.

It **does not** prevent:

- An ACME user from loading BETA's Order.
- Updating the wrong tenant if `WHERE` only filters by ID and permissions are overly broad.
- Cross-tenant associations.
- A cache returning another tenant's DTO.

Version protection and tenant ownership protection solve two distinct problem classes.

## 32. @Column(nullable=false) Does Not Prove the Real Schema

An annotation:

```java
@Column(name = "tenant_id", nullable = false)
private UUID tenantId;
```

can influence DDL generation, yet does not fix an existing physical production schema by itself.

Use migrations and schema verification to confirm:

- The actual column is `NOT NULL`.
- FK/unique constraints exist.
- Legacy data has no `NULL` owners.
- External writers cannot arbitrarily bypass constraints.

Do not treat the JPA model as the sole evidence of database integrity.

---

## 33. JPA Queries Must Scope by Trusted Tenant

Wrong:

```java
public PurchaseOrder get(Long id) {
    return em.find(PurchaseOrder.class, id);
}
```

In a shared table without tenant-aware JPA provider enforcement, a PK-only lookup can return another tenant's entity.

An explicit query service:

```java
public Optional<PurchaseOrder> findOwnedOrder(
        Long id,
        TenantContext actor) {

    return em.createQuery(
        """
        select o
        from PurchaseOrder o
        where o.id = :id
          and o.tenantId = :tenant
        """,
        PurchaseOrder.class
    )
    .setParameter("id", id)
    .setParameter("tenant", actor.tenantId())
    .getResultStream()
    .findFirst();
}
```

Note: if an object was already managed in the persistence context under the wrong tenant beforehand, that context must not be reused; the tenant is established before opening the unit of work.

## 34. Object-Level Authorization Remains Essential

Even when `o.tenantId = :tenant` is correct:

```text
Alice belongs to ACME, role SALESPERSON
Order#100 belongs to ACME, but is assigned to Bob
```

Alice may still not be allowed to view it.

The query might need:

```jpql
where o.tenantId = :tenant
  and o.assignedUserId = :authorizedUser
```

or an appropriate role/relationship policy.

**Tenant equality is a necessary condition, not a sufficient one for every user.**

## 35. BOLA/IDOR via Guessable IDs

An endpoint:

```http
GET /api/orders/200
```

must not rely on `id=200` being "hard to guess". Nor do UUIDs replace access checks.

Tests must prove an ACME user receives the security-policy response when requesting an Order belonging to tenant B—not merely rely on the UI hiding links.

Apply this to every read/write/export/download endpoint involving the resource.

## 36. Inherited Spring Data Repository Methods Carry Risk

A repository:

```java
interface OrderRepository
        extends JpaRepository<PurchaseOrder, Long> {
}
```

exposes `findById()`, `findAll()`, `deleteById()`...

If these methods are called directly from an API service in a shared-table setup without provider/DB tenant enforcement, ownership is easily bypassed.

You can define:

```java
interface OrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    Optional<PurchaseOrder> findByIdAndTenantId(
        Long id, UUID tenantId
    );

    Page<PurchaseOrder> findByTenantIdAndStatus(
        UUID tenantId,
        OrderStatus status,
        Pageable pageable
    );
}
```

Yet **merely renaming query methods does not solve authorization**: `tenantId` must come from a trusted context, and inherited methods can still be called elsewhere.

Consider custom repository facades, static analysis/code review, or database RLS to reduce the impact of forgotten predicates.

## 37. Do Not Accept tenantId from the Request as a Trusted Query Value

Wrong:

```java
@GetMapping("/orders")
public List<OrderView> list(@RequestParam UUID tenantId) {
    return service.listOrders(tenantId);
}
```

without verifying permission on the selected tenant.

Better:

```java
@GetMapping("/orders")
public List<OrderView> list(
        @AuthenticationPrincipal Principal principal) {

    TenantContext tenant =
        authorizedTenantResolver.resolve(principal);

    return service.listOrders(tenant);
}
```

`authorizedTenantResolver` is an illustrative service that must authenticate membership and selected tenant. Never extract `tenantId` from a JWT claim without verifying signature, issuer, audience, expiry, and actual permissions.

## 38. Dynamic Queries Must Preserve Mandatory Predicates

Criteria example:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<PurchaseOrder> cq =
    cb.createQuery(PurchaseOrder.class);
Root<PurchaseOrder> root =
    cq.from(PurchaseOrder.class);

Predicate tenantGuard = cb.equal(
    root.get("tenantId"),
    actor.tenantId()
);

Predicate statusFilter = cb.equal(
    root.get("status"),
    validatedStatus
);

cq.select(root);
cq.where(cb.and(tenantGuard, statusFilter));
```

If an API supports dynamic filtering/sorting, fields/operators must come from a server allowlist, while the tenant guard must be **ANDed outside user-supplied expressions**.

Never allow clients to pass raw JPQL `where` clauses or alter operators to bypass the tenant guard.

## 39. OR Precedence Can Leak Tenants

Wrong:

```sql
WHERE tenant_id = :tenant AND status = 'NEW'
   OR status = 'PAID'
```

Due to precedence, every `PAID` row from other tenants may be returned.

Right:

```sql
WHERE tenant_id = :tenant
  AND (status = 'NEW' OR status = 'PAID')
```

In Criteria:

```java
Predicate requestedStatuses = cb.or(
    cb.equal(root.get("status"), OrderStatus.NEW),
    cb.equal(root.get("status"), OrderStatus.PAID)
);

cq.where(cb.and(tenantGuard, requestedStatuses));
```

Tests must seed multiple tenants with each status to catch this bug.

## 40. Counts and Aggregates Must Also Be Tenant-Scoped

An API:

```http
GET /api/orders/summary
```

returning:

```json
{"totalOrders": 5000, "totalRevenue": 150000000}
```

If `COUNT`/`SUM` lacks tenant scoping, users can infer platform-wide revenue even without reading individual Orders.

Queries must enforce tenant scope across data queries, count queries, summaries, charts, exports, and search suggestions.

## 41. Bulk Update/Delete Are Also Write-Permission Entrypoints

Dangerous:

```java
em.createQuery(
    """
    update PurchaseOrder o
    set o.status = :status
    where o.createdAt < :cutoff
    """
).executeUpdate();
```

In a shared table where the tenant guard is not automatically enforced by provider/DB on bulk DML, this statement can alter every tenant.

Safer:

```java
int changed = em.createQuery(
    """
    update PurchaseOrder o
    set o.status = :status
    where o.tenantId = :tenant
      and o.createdAt < :cutoff
    """
)
.setParameter("status", OrderStatus.CANCELLED)
.setParameter("tenant", actor.tenantId())
.setParameter("cutoff", cutoff)
.executeUpdate();
```

Also add business-state preconditions, `@Version` handling, auditing, and cache invalidation; bulk DML does not automatically trigger per-entity callbacks/dirty checking.

## 42. Native SQL, JDBC, and Stored Procedures

These paths can bypass provider-level tenant mechanisms.

SQL example:

```sql
UPDATE purchase_orders
SET status = 'CANCELLED'
WHERE tenant_id = :trusted_tenant
  AND id = :order_id
  AND status = 'NEW';
```

A stored procedure must likewise:

- Receive/resolve a trusted tenant context.
- Check permissions and business conditions.
- Scope all `SELECT`/`UPDATE`/`DELETE` statements.
- Verify cross-tenant relationships.
- Disallow caller-supplied arbitrary schema/table identifiers.
- Write audits per policy.

Precisely because multiple writers exist, database constraints/RLS and least privilege form a valuable defense-in-depth layer.

## 43. INSERT Must Also Validate Tenant Ownership

A buggy `INSERT`:

```java
PurchaseOrder order = new PurchaseOrder();
order.setTenantId(body.tenantId()); // Do not trust body.
em.persist(order);
```

The tenant owner must come from a trusted context. An appropriate database policy with `WITH CHECK` helps reject `INSERT`s specifying a different tenant in a shared-table environment.

If an endpoint supports creating data **on behalf of another tenant** (platform admin), it requires authorization, auditing, and explicit target-tenant semantics—never as a general fallback.

## 44. Updating tenant_id Counts as a Data Transfer

Changing:

```sql
UPDATE purchase_orders
SET tenant_id = :other_tenant
WHERE id = :id;
```

is not just editing a field. It **transfers ownership**; it can affect Orders, Lines, Payments, Attachments, Events, caches, billing, encryption keys, and audits.

It should normally be blocked by application/DB policies. If a legitimate ownership-transfer workflow exists, design it as a dedicated operation with approvals/consistency checks and a rollback plan.

## 45. DELETE Must Scope by Tenant

```java
repository.deleteById(id);
```

can be dangerous without tenant-aware enforcement at the provider/DB level.

A clearer method:

```java
@Transactional
public void deleteOwnedOrder(Long id, TenantContext actor) {
    PurchaseOrder order = findOwnedOrder(id, actor)
        .orElseThrow(NotFoundException::new);

    policy.assertCanDelete(actor, order);
    em.remove(order);
}
```

If using soft deletes, preserve the tenant filter both when updating `deletedAt` and when querying active data.

---

## 46. Hibernate Multitenancy Is a Provider-Specific Feature

Jakarta Persistence does not define a complete portable annotation/API to automatically partition all queries by tenant across every provider/version.

Hibernate provides multitenancy approaches such as:

- Tenant discriminator in shared tables.
- Schema-per-tenant.
- Database-per-tenant.
- Tenant identifier resolution and multi-tenant connection handling.
- In supported Hibernate ORM versions, `@TenantId` for discriminator mapping.

API/configuration names and behavior change across Hibernate versions. Always check the documentation for the **exact version in use** and test specific operations rather than assuming enabling one setting protects every SQL/ORM path.

## 47. @TenantId in Hibernate

An illustrative mapping in Hibernate versions that support it:

```java
@Entity
public class TenantOwnedOrder {
    @Id
    private Long id;

    @org.hibernate.annotations.TenantId
    private String tenantId;

    private String status;
}
```

When discriminator multitenancy is properly configured, the provider can use the session tenant identifier to restrict data and assign the tenant for new entities.

Still verify:

- Hibernate version and how the tenant identifier is resolved.
- `TenantId` field type and mapping.
- When the Session/`EntityManager` tenant is determined.
- Behavior of `find()`, JPQL, Criteria, and associations.
- Bulk DML, native SQL, stored procedures, filters, and caches.
- Session/context reuse and cross-tenant admin operations.
- Whether the system fails closed when the tenant identifier is missing.

**`@TenantId` is a provider feature, not a guarantee that every external SQL statement is tenant-safe.**

## 48. Tenant Identifier Resolver

Hibernate offers extension points for resolving the tenant identifier, such as `CurrentTenantIdentifierResolver` in appropriate configurations.

A resolver must pull from a **trusted tenant context**, never from a raw request header.

Issues to evaluate:

- Is the resolver called at session creation or on each query?
- Can a session be opened before the context is established?
- Can a transaction switch tenants?
- Is there context leakage through a thread pool?
- Are missing tenants, invalid tenants, and workspace switching tested?

Never use a default `"public"` tenant to rescue a missing context on tables containing customer data.

## 49. Schema/Database Routing Requires Connection Hygiene

When Hibernate/JPA uses a connection provider to switch schemas/databases:

- Determine the target tenant before acquiring a connection/running a query.
- Set the schema or choose the datasource properly.
- Reset all session state when returning connections to the pool.
- Never leave the previous tenant lingering in `search_path`.
- Test pool reuse, transaction rollback, exceptions, and timeouts.
- Never share an `EntityManager` across tenants.
- Maintain pool/tenant health metrics and bound connection growth.

A buggy routing function can send even a safe query to the **wrong database**. In that case, an entity query whose `WHERE` logic looked right under the old tenant context still fails.

## 50. Hibernate @Filter Is a Utility, Not an Absolute Barrier

A Hibernate filter can add a tenant predicate to certain ORM queries when properly enabled.

However, you must know exactly which access paths it covers:

- `EntityManager.find()`/identifier loading.
- Lazy collections.
- Entity associations.
- Bulk JPQL/HQL DML.
- Native SQL/JDBC.
- Second-level cache.
- Stored procedures.

Depending on version and path, filters may not apply automatically as developers expect. **An enabled request filter does not prove all read/write paths are tenant-safe.**

If using filters, write integration tests for every path and add DB-level defense-in-depth when the threat model calls for it.

## 51. A Single EntityManager Must Not Mix Tenants

The persistence context manages an entity identity map; an `EntityManager` holding an Order loaded under tenant A must never switch tenant contexts and continue serving tenant B.

Risks:

- Reusing A's managed reference inside B.
- Initializing association proxies in the wrong context.
- Hard-to-reason cache keys/lookup semantics.
- Flushing pending changes from A while serving B.
- Failing to re-run tenant validation performed at Session creation.

Design: **one unit of work bound to one tenant**; cross-tenant operations have separate orchestration and explicit permissions.

---

## 52. Database RLS Is an Additional Defense Layer

With PostgreSQL, **Row-Level Security (RLS)** can place policies directly on tables to restrict rows according to database session/transaction context.

Especially valuable in shared-table models: an SQL query missing `WHERE tenant_id` can still be filtered by DB policy.

Yet RLS is only safe when:

- Policies are defined correctly.
- The application DB role does not bypass policies.
- The tenant context is set reliably.
- Connection pool/session state cannot leak.
- All relevant tables and commands are covered.
- Tests run using the **actual application database role**.

## 53. Illustrative PostgreSQL RLS Policy

PostgreSQL example:

```sql
ALTER TABLE purchase_orders
    ENABLE ROW LEVEL SECURITY;

ALTER TABLE purchase_orders
    FORCE ROW LEVEL SECURITY;

CREATE POLICY orders_tenant_policy
ON purchase_orders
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
```

Meaning:

- `USING` restricts which rows the application can see or act on per command semantics.
- `WITH CHECK` restricts rows created or modified to new values.
- `current_setting(..., true)` returns `NULL` if the setting does not exist; `NULLIF` handles empty strings.
- Comparing with `NULL` yields no match, creating default-deny when tenant is missing.
- `FORCE ROW LEVEL SECURITY` subjects even the table owner to the policy, though it does not change superuser or `BYPASSRLS` privileges.

This is a **PostgreSQL-specific design**, not JPQL. Schemas/roles must exist and grants must be configured properly.

## 54. Set Tenant Context Per Transaction

PostgreSQL supports transaction-local configuration via `set_config(..., true)`.

JDBC example inside an active transaction:

```java
String observed = jdbcTemplate.queryForObject(
    "select set_config('app.tenant_id', ?, true)",
    String.class,
    trustedTenantId.toString()
);
```

Conditions:

- Executed **inside the exact DB transaction/connection** that JPA SQL will use.
- Set before the first query/`INSERT`/`UPDATE`.
- Never called in an autocommit statement assuming context remains for the next statement.
- With Spring JPA + JDBC, verify both operations actually share the same transaction/connection.
- Never put a raw request tenant into the setting.
- Test across exceptions/rollbacks/connection pool reuse.

A service needs the transaction open before setting the RLS variable, yet tenant identity must be determined before the transaction begins so the wrong datasource/session is never chosen.

## 55. RLS Does Not Replace Authentication on Its Own

If an application lets users control SQL or invoke arbitrary `set_config('app.tenant_id', ...)` using a shared DB role, a user can set a different tenant context.

RLS relying on a custom session variable **does not inherently know which tenants an application user is authorized for**. It is a defense-in-depth layer against queries missing predicates, **not an independent security boundary against arbitrary SQL execution under the app role**.

Required:

- Server-side trusted membership resolution.
- No raw user-submitted SQL/JPQL.
- Parameterized queries and allowlisted identifiers.
- Least-privilege DB role.
- Never grant `BYPASSRLS` to the application role.
- If the threat model includes resisting full application compromise, consider stronger isolation/DB role mapping instead of relying solely on a custom variable.

## 56. RLS Policies Also Depend on Role Ownership

Important PostgreSQL RLS caveats:

- Table owners bypass RLS by default unless `FORCE` is set.
- Superusers and roles with `BYPASSRLS` can bypass RLS.
- Migration/admin roles may intentionally bypass, but must be audited.
- When multiple policies exist, permissive/restrictive combinations affect the outcome.
- Table privileges (`GRANT`) still apply in parallel.
- Functions with elevated privileges or `SECURITY DEFINER` behavior change the threat model.

Never test RLS solely as a database superuser and conclude the application is protected.

## 57. WITH CHECK Prevents INSERT/UPDATE with Wrong Owner

Suppose the app role currently has:

```text
app.tenant_id = ACME
```

An SQL statement attempting:

```sql
INSERT INTO purchase_orders (
    id, tenant_id, external_reference, status, created_at
)
VALUES (
    300, :betaTenantId, 'X-1', 'NEW', CURRENT_TIMESTAMP
);
```

should be rejected by the `WITH CHECK` policy when `tenant_id` differs from the active context and the role is subject to RLS.

Likewise, an `UPDATE` transferring `tenant_id` to another tenant must be blocked. However, RLS alone does not guarantee **immutability so that `tenant_id` can never be moved to another owner if a privileged actor also changes the session tenant**; enforce immutable ownership via privileges/triggers/workflow controls.

## 58. RLS Must Apply Across Related Tables

Protecting `purchase_orders` while leaving `order_lines` without RLS can still allow:

```sql
SELECT * FROM order_lines;
```

to return all tenants.

Inventory all tenant-owned tables:

- Orders, Lines, Products, Payments.
- Attachment metadata and content pointers.
- Notifications, Audits, Jobs.
- Custom fields/configuration.
- Search/index projections.

Never trust "joining with Orders already protects it" if a repository can query Lines directly.

## 59. Composite FKs and RLS Are Two Different Layers

**Composite FKs** ensure child and parent share the same tenant, even if an app bug attempts a cross-tenant link.

**RLS** controls which rows an application DB role may view or modify under the current context.

Both are needed in many shared-table systems:

```text
RLS right, FK wrong:
    An elevated writer can create a cross-tenant relationship.

FK right, RLS missing:
    A user can read another tenant's Order via an unscoped SELECT.
```

They protect **access control** and **relational integrity**, and cannot substitute for each other.

## 60. Testing RLS Directly with SQL

Mandatory cases:

1. Set tenant ACME using a transaction-local setting.
2. `SELECT` from `purchase_orders` without a tenant `WHERE`.
3. Receive only ACME rows.
4. `UPDATE` BETA's Order by ID; verify 0 rows affected or policy rejection per command.
5. `INSERT` with tenant BETA; verify rejection.
6. Clear/omit tenant context; verify default deny/error.
7. Reuse pooled connection after commit/rollback; verify old tenant is gone.
8. Run with the app role, not owner/superuser.
9. Test new policies whenever adding tenant-owned tables.

If `SELECT` passes yet `UPDATE` still modifies another tenant, the RLS setup has not met its goal.

---

## 61. JPA First-Level Cache and Tenant Boundaries

The persistence context (L1) holds managed entities by identity. If an `EntityManager` is improperly reused across tenants, the same entity instance can be seen or flushed in the wrong scope.

Anti-pattern example:

```text
Request ACME:
    EntityManager loads Order#100

Application retains EntityManager across requests
Request BETA:
    Reuses the old EntityManager
```

Solutions:

- One `EntityManager` per unit of work/request per transaction strategy.
- Never manually make an `EntityManager` instance a singleton.
- Never switch tenants during an `EntityManager`'s lifespan.
- Never store managed entities long-term in session/application caches.
- Never share an `EntityManager` across threads.
- Close the transaction/context on errors.

**The L1 cache is not a safe mechanism for sharing across tenants.**

## 62. L2 Cache Must Have Tenant-Aware Identity

If tenants use local numeric IDs:

```text
ACME Order#100
BETA Order#100
```

A cache key of only:

```text
Order:100
```

causes the two objects to overwrite each other.

In multi-tenancy provider configurations, Hibernate supports tenant-aware cache key behavior on appropriate paths, but you must verify the exact provider/version/cache setup. For **custom application caches**, the server must scope keys itself:

```text
tenant=ACME:Order:100
tenant=BETA:Order:100
```

Do not assume Redis/Spring Cache automatically understands `@TenantId`.

## 63. Spring Cache Key Missing Tenant

Dangerous:

```java
@Cacheable(
    cacheNames = "orderViews",
    key = "#orderId"
)
public OrderView findOrder(
        UUID tenantId, Long orderId) {
    // ...
}
```

If Order IDs collide across tenants, or if a method restricts which users can see an Order within the same tenant, the cache can return an unauthorized value.

A better option:

```java
@Cacheable(
    cacheNames = "orderViews",
    key = "#tenantId.toString() + ':' + #orderId"
)
public OrderView findOrder(
        UUID tenantId, Long orderId) {
    // ...
}
```

Yet `tenantId` must still be **authenticated/authorized**, and cache keys may need a permission-sensitive representation version when different user roles see different fields.

If the cache stores role-redacted DTOs, tenant + ID alone may still **not be enough** to keep a lower-privileged user from receiving a DTO cached by an admin.

## 64. Query Caches and Aggregations

Caching a query like:

```jpql
select o
from PurchaseOrder o
where o.status = 'PAID'
```

without tenant scope can return wrong data straight from the DB query or from the query result cache.

Custom cache keys should contain:

- Trusted tenant.
- Query/filter/sort signature.
- Authorization/visibility scope when responses depend on role.
- Page/cursor.
- Data version/TTL/invalidation policy.

Never cache cross-tenant dashboard results and serve them to a tenant-scoped endpoint simply because they share the same response type.

## 65. Cache Invalidation Must Be Properly Scoped

If tenant ACME updates Order#100:

```text
EVICT Order:100
```

can mistakenly evict BETA or confuse keys.

Key:

```text
Order:ACME:100
```

makes invalidation accurate.

If the backend supports provider-level tenant-aware cache APIs, verify eviction/refresh targets the right tenant and leaves no stale managed entities in L1. External database writers also need their own invalidation policy.

---

## 66. Search Indexes and Object Storage

Tenant-owned data does not live only in the RDBMS.

**Search index:**

```text
documents: order-search
fields: tenantId, orderId, customerName, total
```

Search queries must include a trusted tenant filter or an authorized per-tenant index/alias. Never trust a client-supplied `tenantId`.

**Object storage:**

```text
tenant/acme/orders/100/invoice.pdf
tenant/beta/orders/100/invoice.pdf
```

A tenant-prefixed path does not protect access on its own if storage credentials/presigned URLs are misused. Check permissions before issuing signed URLs, bound TTLs, and verify ownership of attachment metadata.

The tenant boundary must extend across **DB → search → files → cache → export**.

## 67. Background Jobs Also Have Tenant Scope

A scheduled job:

```java
@Scheduled(fixedDelay = 60000)
void expireOldOrders() {
    repository.expireOldOrders();
}
```

can update all tenants if the SQL is unscoped when the job was only meant to operate per tenant.

Two valid patterns:

- **Per-tenant job:** iterate authorized tenants, running each tenant in its own context/transaction.
- **Platform job:** holds explicit multi-tenant authorization, uses a dedicated service/role, and audits actions.

Never let a missing `TenantHolder` inside a scheduler silently turn into "all tenants".

## 68. Propagating Tenant via Messages

A message:

```json
{
  "eventId": "evt-204",
  "tenantId": "a98b2fd4-85a5-4f99-b7b4-d56354e2f49b",
  "orderId": 100,
  "type": "OrderConfirmed"
}
```

Consumers must:

- Authenticate the message/service source.
- Verify the Order's tenant association in the DB.
- Never use an untrusted message tenant to read arbitrary data.
- Scope caches/queries/updates by tenant.
- Deduplicate by event ID and business operation ID.
- Set context per message and clear it in `finally`.
- Never reuse an `EntityManager` across message processing for different tenants.

A message with a tampered `tenantId` can turn into a cross-tenant write if the consumer fails to verify ownership.

## 69. External Callbacks/Webhooks

If a Payment Provider sends a webhook containing an external payment ID:

```json
{"providerPaymentId":"pay_xyz","status":"SUCCEEDED"}
```

Never take a self-declared `tenantId` from a webhook and update an arbitrary Order.

Safe path:

1. Verify webhook signature/authenticity and guard against replay.
2. Resolve `PaymentAttempt` by the **stored** external reference.
3. Read the tenant owner from `PaymentAttempt` in the DB.
4. Verify the related Order shares the same tenant.
5. Apply an idempotent state transition scoped by owner.
6. Record audit/outbox entries per policy.

A callback without a tenant owner must be treated as missing context rather than defaulting to global permission.

## 70. Cross-Tenant Admin/Reporting Must Be a Dedicated Capability

A platform admin may need system-wide visibility. That is an **intentional exception**, not a fallback when tenant is null.

Design:

- Dedicated endpoint/service.
- Privileged role and purpose of access.
- Strong authentication, plus review/approval for sensitive data.
- Read-only role whenever possible.
- Audit query, actor, tenant scopes, timestamp, and exports.
- Rate limits and bounded selection.
- Never reuse privileged cache results on tenant endpoints.
- Dedicated database role/connection may be used when RLS bypass is legitimately required.

Cross-tenant analytics should favor aggregation/de-identification per product policy rather than exposing raw tenant data to every operator.

## 71. Support Impersonation

Support may need to "view as the customer" during incident troubleshooting.

Distinguish:

```text
actor = support-agent-17
effectiveTenant = ACME
reason = ticket-482
```

Do not log audits as if the ACME user performed the action themselves. Record:

- Actual actor.
- Effective tenant.
- Delegation/impersonation mode.
- Reason/ticket.
- Allowed actions and expiry.
- Approval if required.

Restrict write access far more tightly than read access; never grant blanket cross-tenant privileges without logging.

---

## 72. Migrations Must Account for Every Tenant

In shared tables:

```sql
UPDATE purchase_orders
SET status = 'CANCELLED'
WHERE status = 'LEGACY';
```

may intentionally span all tenants during a platform-wide migration, yet must have:

- Reviewed scope.
- Batching/locks/rollback.
- Data invariants.
- Version/audit/cache protocol.
- Pre/post counts by tenant.
- Canary or staging verification.
- Authorized migration role.

A migration intended for a single tenant must carry an explicit tenant predicate; never use an RLS-bypassing admin role and forget `WHERE`.

## 73. Schema-per-Tenant Migration Drift

With 1,000 schemas, a migration can succeed on 999 schemas and fail on one.

Needed:

- Tenant → schema version registry.
- Per-tenant migration status.
- Retry/recovery with idempotent scripts.
- Quarantine for mismatched tenant schemas.
- Deployment compatibility checks across app versions.
- Reporting on which tenants are unmigrated.
- Blocking routing of tenants to incompatible app versions.

Separate schemas improve per-tenant operations while increasing drift risk.

## 74. Database-per-Tenant Migration Orchestration

When each tenant has its own DB:

- Bootstrap schemas for new tenants.
- Run migrations per DB with locks and version metadata.
- Verify routing to the correct DB.
- Monitor per-tenant pool/connectivity.
- Never leak credentials.
- Support per-tenant rollback/roll-forward during incidents.
- Maintain policies for offline tenant DBs.
- Never execute global destructive SQL across all DBs without review/approval.

A migration script working on one DB does not prove orchestration works cleanly across all tenant DBs.

## 75. Per-Tenant Backup and Restore

Shared-table backups typically contain many tenants. Restoring **only ACME** cannot simply overwrite production with the full backup without affecting BETA.

You need a plan to:

- Identify all tables/assets belonging to ACME.
- Preserve referential integrity.
- Choose a consistent point-in-time snapshot.
- Prevent overwriting newer state outside the intended scope.
- Protect IDs, unique keys, versions, and audit/outbox tables.
- Refresh caches/search projections after restore.
- Verify files/object storage and external references.
- Audit the operator and approval.

With database-per-tenant, single-tenant restore can be simpler, yet cross-system dependencies still apply.

## 76. Tenant Deletion/Offboarding

"Deleting a tenant" is not merely:

```sql
DELETE FROM tenants WHERE id = :id;
```

Data may reside in:

- Orders, Lines, Payments.
- Object storage.
- Search indexes.
- Caches.
- Logs/metrics/audits.
- Backups.
- Outbox/inbox tables.
- Data warehouses.
- External SaaS integrations.

Define retention/legal-hold policies per contract/applicable law, a deletion schedule, and execution evidence. Never claim complete data deletion if backups/logs still retain copies under retention policies.

## 77. Encryption and Keys

Encryption at rest protects data on storage, yet **does not replace tenant row authorization** once the application holds permission to decrypt/read the database.

Depending on requirements, you may:

- Use shared DB/storage encryption.
- Use per-tenant encryption keys.
- Encrypt selected sensitive fields at the application layer.
- Enforce key-management access controls.
- Support per-tenant rotation/revocation.
- Track backup and recovery key dependencies.

Per-tenant keys strengthen cryptographic isolation while raising operational/restore complexity. Evaluation must explicitly state which layer is protected (disk, backup, runtime access, administrator, app compromise).

## 78. Data Residency and Replication

A tenant requiring data storage within a specific geographic region may need tenant-aware routing across:

- Primary database.
- Read replicas.
- Backups.
- Search indexes.
- Object storage.
- Analytics warehouses.
- Logs/telemetry.
- Third-party processors.

Do not conclude residency compliance merely because the primary database sits in the right region. Specific requirements depend on contracts/regulations evaluated per project.

---

## 79. Isolation and Noisy Neighbor

Even without leaking a single row, a high-traffic tenant can cause:

- Slow queries for other tenants.
- DB connection exhaustion.
- Cache eviction thrashing.
- Search index overload.
- Message queue backlogs.
- Long-running migrations/locks.

Measures:

- Per-tenant rate limits and quotas.
- Query timeouts/statement budgets.
- Tenant-prefixed indexes where query plans benefit.
- Bounded exports/report jobs.
- Resource pools/bulkheads.
- Dedicated resources for large tenants.
- Monitoring per-tenant latency/throughput using safe telemetry.

**Confidentiality isolation** and **performance isolation** are two distinct criteria, both needing coverage in the evaluation.

## 80. Designing Indexes for Shared Tables

Common query:

```sql
SELECT *
FROM purchase_orders
WHERE tenant_id = :tenant
  AND status = 'PAID'
ORDER BY created_at DESC, id DESC
LIMIT 50;
```

An index to consider:

```sql
CREATE INDEX idx_orders_tenant_status_created
ON purchase_orders (
    tenant_id,
    status,
    created_at DESC,
    id DESC
);
```

Actual indexes must align with the database planner, cardinality, query mix, and write cost. Leading with `tenant_id` in composite indexes can help many tenant-scoped queries, though it is not always optimal for every workload.

Never trade correctness for performance: queries still require tenant scope even if the planner picks a different index.

## 81. Keyset Pagination Requires a Tenant Predicate

Example:

```sql
SELECT id, created_at, status
FROM purchase_orders
WHERE tenant_id = :trusted_tenant
  AND (
      created_at < :cursor_created_at
      OR (
          created_at = :cursor_created_at
          AND id < :cursor_id
      )
  )
ORDER BY created_at DESC, id DESC
LIMIT :page_size;
```

A cursor cannot self-declare a tenant and be trusted by the server. If a cursor created in ACME is re-submitted while the user is in BETA, the server must reject it or verify tenant/cursor scope and apply BETA's tenant predicate properly.

You can sign/HMAC cursors and bind a filter/sort fingerprint to resist tampering; never mistake cursor signing for authorization.

---

## 82. Tenant Isolation Testing Must Cover Both Reads and Writes

A test proving only:

```java
findByTenantId(ACME)
```

returns ACME Orders is not enough.

Test easily overlooked entrypoints:

- `findById`, `getReference`/lazy associations.
- Paginated lists.
- Counts/aggregates/search.
- Exports/downloads.
- Create/update/delete.
- JPQL bulk/native SQL.
- Stored procedures.
- Child insert/update relationships.
- Cache hits/misses.
- Background workers.
- Database RLS policies.
- Support/admin endpoints.
- Backup/restore/migrations.

**The test suite should prove a user cannot access data outside their tenant even when knowing the exact ID.**

## 83. Seeding Data to Catch Real Bugs

Create two tenants with deliberate IDs:

```text
ACME:
    Order id=101, status=PAID
    Product id=201

BETA:
    Order id=102, status=PAID
    Product id=202
```

For schemas supporting tenant-local IDs, create:

```text
ACME Order localId=7
BETA Order localId=7
```

to test cache/identity collisions.

Include at least:

- Matching statuses across tenants (to catch counts/queries missing tenant).
- Child rows.
- Soft-deleted rows.
- Multi-role users.
- Support/admin roles.
- Cross-tenant foreign key attempts.
- Cache populated with both tenants.

## 84. Testing Reads of Another Tenant's ID

Given:

```text
Actor Alice ∈ ACME
Order#102 ∈ BETA
```

When:

```http
GET /api/orders/102
```

Then:

- Do not return BETA's Order.
- Response is 404 or 403 per security policy.
- Do not leak sensitive details in errors.
- Logs identify the request/actor without printing BETA's data.
- Data/counts/caches remain uncontaminated.

Do not test only with nonexistent Order IDs; there must **actually exist a resource owned by the other tenant**.

## 85. Testing Writes to Another Tenant's ID

Operations:

```http
PATCH /api/orders/102
DELETE /api/orders/102
POST /api/orders/102/lines
```

with an ACME actor.

Expectations:

- BETA's Order is unchanged.
- No cross-tenant Line is created.
- No domain event/outbox effect is emitted for BETA.
- Transaction rolls back cleanly.
- BETA's state/version remains intact.

For bulk/native endpoints, assert affected row counts per tenant.

## 86. Testing Direct SQL Breaking FKs

Test against DB constraints:

```sql
INSERT INTO order_lines (
    id, tenant_id, order_id, product_id, quantity
)
VALUES (
    999, :tenant_acme, :order_beta, :product_acme, 1
);
```

Expect the composite FK `(tenant_id,order_id)` to block it. If application validation blocks first while the database permits direct insertion, the integrity layer is insufficient against external writers/migration mistakes.

## 87. Testing Multi-Tenant Unique Keys

Seed:

```text
ACME external_reference=INV-001
BETA external_reference=INV-001
```

Expect both to succeed when uniqueness is tenant-scoped.

Then attempt creating a second `INV-001` inside ACME; the DB must reject it.

This proves **legitimate tenants do not block each other** while invariants hold within each tenant.

## 88. Testing JPQL Bulk Updates

Seed `NEW` Orders in both ACME and BETA.

Have an ACME actor invoke a bulk cancel of old orders before a cutoff.

Expectations:

- Only ACME rows change.
- BETA statuses/versions stay intact.
- Affected row count matches the scope.
- Cache invalidation and audits follow policy.
- When testing DB RLS, a query intentionally omitting the tenant `WHERE` under the app role must also fail to modify BETA.

## 89. Testing Counts and OR Grouping

Query requirement:

```text
tenant=ACME AND (status=NEW OR status=PAID)
```

Seed BETA with `NEW`/`PAID` orders.

Expect data, total count, and dashboard summaries to **exclude BETA**. This test is especially helpful for dynamic AND/OR builders where precedence bugs commonly hide.

## 90. Testing Shared Cache Collisions

Two tenants use local Order ID=7.

1. Read ACME Order#7; cache the response.
2. Read BETA Order#7.
3. Read ACME again.
4. Switch roles and re-read if DTOs depend on permissions.
5. Invalidate ACME Order#7.
6. Verify BETA's cache was neither altered nor mis-served.

Even with global IDs, test wrong-tenant cache hits using identical public URLs/resource keys when authorization changes.

## 91. Testing ThreadLocal Contamination

A thread pool executes:

```text
Task 1: tenant ACME, ends with an exception
Task 2: tenant BETA, reuses the same thread
```

Expect tenant context to be reset in `finally` so BETA's task inherits neither ACME's tenant nor its security roles.

Also test:

- Missing tenant.
- `@Async`.
- Duplicate messages.
- Schedulers without request context.
- Transaction suspend/resume.

Do not test only the happy path; exceptions are what expose missed cleanup.

## 92. Testing Hibernate Session Routing

For schema/database multitenancy:

1. Create an `EntityManager`/Session for ACME.
2. Query and commit/roll back.
3. Release the pooled connection.
4. Create a Session for BETA that may reuse the connection.
5. Verify SQL hits the right schema/database.
6. Test mid-transaction timeouts/exceptions.
7. Attempt creating a session without a tenant; must fail closed.

Run against a real connection pool under controlled multi-threaded load.

## 93. Testing RLS with the Real Application

Do not unit-test only a policy string.

- Use the app database role without `BYPASSRLS`.
- Open a transaction and set trusted tenant ACME.
- `SELECT` without `WHERE`; see only ACME.
- `UPDATE` BETA is blocked.
- `INSERT` BETA is blocked.
- Clear the tenant setting; observe deny/error.
- Reset across commit/rollback/pool reuse.
- Test `OrderLine` and `Product` tables as well.
- Test app role grants and triggers/functions with special privileges.

If tests run as owner/superuser, results do not reflect runtime behavior.

## 94. Testing Cross-Tenant Exports/Search/Files

- CSV export for ACME contains only ACME rows.
- Search index queries for ACME return zero BETA documents.
- Downloading a BETA attachment by ID is denied.
- Signed URLs are not issued to unauthorized users.
- Dashboard charts/counts match the tenant.
- Outbox/notifications never deliver BETA data to ACME subscribers.

These leaks can still happen even when ordinary Order repositories are safe.

## 95. Testing Support/Admin Exceptions

Verify:

- Regular users cannot access cross-tenant endpoints.
- Support requires the proper role and ticket/reason if policy demands it.
- Impersonation records the real actor/`effectiveTenant`.
- Cross-tenant exports are audited and bounded.
- Privileged cache/responses are never reused on tenant-scoped endpoints.
- Admin DB roles are restricted to controlled code paths.

Avoid tests that merely check whether the UI hides the admin button.

## 96. Property-Based and Regression Tests

A general property:

```text
For all tenants A != B,
every resource r belonging to B,
every actor u authorized only in A,
every read/write entrypoint must cause
zero unauthorized effects on r.
```

You can generate tenant/resource/role combinations, while still keeping concrete integration tests against a real database.

Every cross-tenant bug discovered should become a regression test at the offending entrypoint, rather than fixing one repository method and stopping.

---

## 97. Maturity-Level Evaluation Rubric

An example scorecard from 0 to 3 per domain:

| Level | Description |
|---|---|
| **0 — Uncontrolled** | No enforcement or evidence; easy cross-tenant escape |
| **1 — By code convention** | `tenant_id`/`WHERE` exists but is easily forgotten; few tests |
| **2 — Enforced and tested** | Trusted context, DB constraints, centralized predicates, integration tests |
| **3 — Defense in depth + operations** | DB RLS/physical separation where needed, cross-path tests, audit/monitoring, recovery/controls |

Score each area:

- Identity/membership resolution.
- Row ownership/constraints.
- Read query authorization.
- Write/bulk/native access.
- Entity associations.
- JPA context/connection routing.
- Cache/search/files.
- Background jobs/events.
- Admin/support.
- Migration/backup/deletion.
- Observability/auditing.
- Resource fairness/availability.

This is an **internal assessment tool**, not a security certification standard. A high average score cannot compensate for one critical vulnerability on an endpoint reading all data.

## 98. Set Pass/Fail Gates Instead of Only Averages

Example minimum gates for shared-table SaaS:

1. **Zero cross-tenant reads/writes across all known entrypoints.**
2. Tenant context is authenticated; missing context fails closed.
3. DB `NOT NULL` and tenant-aware FK/unique constraints on appropriate tables.
4. No public repository/admin API bypasses tenant checks.
5. Native SQL/bulk/ETL audited for ownership enforcement.
6. Cache keys/DTO visibility properly scoped.
7. Tests run against real DB/provider runtime.
8. RLS enabled and tested with the app role if required by architecture.
9. Cross-tenant privileged operations audited.
10. Incident response process exists for suspected tenant data exposure.

If a critical gate fails, never declare the system safe merely because many other criteria passed.

## 99. Component Audit Checklist Template

Example review of `OrderRepository`:

| Question | Evidence to Collect |
|---|---|
| Does list query have tenant predicate? | SQL logs/ACME+BETA test dataset |
| Can `findById` bypass? | Service call inventory + integration test |
| Do Update/Delete scope tenant? | Test asserting BETA row unchanged |
| Does bulk DML have a guard? | Generated SQL + affected row counts |
| Are cache keys tenant-aware? | Cache test with ID collision |
| Do associations have tenant FKs? | Schema introspection + negative `INSERT` |
| Are admin exceptions permission-checked? | Security test + audit sample |
| Is RLS enforced? | App-role SQL test |
| Are exports/counts scoped properly? | Cross-tenant seed + endpoint test |

The best evidence is **reproducible behavioral results**, not just a `"filter by tenant"` code comment.

## 100. Risk Finding Report Template

A finding should document:

```text
ID: TENANT-007
Severity: Critical
Affected path: GET /api/orders/{id}
Condition:
    Alice (ACME) requests Order#200 belonging to BETA
Observed:
    HTTP 200 with BETA order fields
Root cause:
    Service calls JpaRepository.findById(id) without tenant enforcement
Impact:
    Unauthorized cross-tenant read
Containment:
    Disable endpoint / add policy guard / revoke exposed tokens if needed
Permanent fix:
    Tenant-scoped repository boundary + authorization
    DB-level defense where applicable
Regression:
    Integration test ACME → BETA Order#200
Owner:
    Order service team
```

This is a **review template**; actual severity must be assessed by data sensitivity, blast radius, and the incident response process.

## 101. Prioritizing Fixes by Impact

| Risk | Typical Priority |
|---|---|
| Reading entire other tenant via public API | Very high |
| Writing/deleting another tenant | Very high |
| Cross-tenant attachment/download | Very high |
| Unscoped background job causing bulk corruption | Very high |
| Cache leak due to key collision | Very high |
| Count/sort inference on sensitive fields | High depending on data |
| Missing FK tenant alignment | High, especially with multiple writers |
| Missing runbook for tenant-specific migration/restore | High per operational needs |
| Noisy-neighbor query latency | Per SLA/availability impact |
| Suboptimal index on tenant field | Per performance evidence |

Do not assume every tenant bug carries equal severity; evaluate exposure, data sensitivity, exploitability, blast radius, and existing controls.

---

## 102. Anti-Pattern 1: "Having tenantId on the Entity Is Enough"

Mistake:

```java
@Entity
class Order {
    UUID tenantId;
}
```

while APIs still use `findAll()`/`findById()` unguarded.

The owner column is just data; **without query enforcement, it restricts no permissions**. Add repository/service policies, DB constraints/RLS, or a tested tenant-aware provider strategy.

## 103. Anti-Pattern 2: Tenant from HTTP Header Equals Authorization

Mistake:

```java
UUID tenant = UUID.fromString(
    request.getHeader("X-Tenant-Id")
);
```

and querying directly.

Better: a selected tenant is accepted only after the authenticated user's membership/role in that tenant is verified.

## 104. Anti-Pattern 3: Falling Back to All Tenants

Mistake:

```java
if (tenantId == null) {
    return repository.findAll();
}
```

Missing context must be rejected. Platform-wide queries require a **separate authorized capability**, never an exploited `null` bug.

## 105. Anti-Pattern 4: Treating Hibernate Filters as DB Security

A `@Filter` can apply to ORM queries, yet JDBC/migrations/native SQL and some provider paths behave differently.

Solution: inventory all writers, test every path, and use DB-level constraints/RLS when required by the threat model.

## 106. Anti-Pattern 5: Cache Key Is Only the Resource ID

Wrong:

```text
cache: "Order:100"
```

if IDs can collide or responses vary by tenant/role.

Better:

```text
cache: "Order:tenantACME:100:visibilityV2"
```

yet never treat a cache key as a substitute for authorization when creating/reading stored responses.

## 107. Anti-Pattern 6: Child FK Does Not Constrain Tenant

Wrong:

```sql
FOREIGN KEY (order_id) REFERENCES purchase_orders(id)
```

when `OrderLine.tenant_id` must match the Order. Use composite FKs `(tenant_id,order_id)` aligned with the schema.

## 108. Anti-Pattern 7: Unscoped Count APIs

Data lists filter by tenant while dashboard counts sum the entire system.

Counts/aggregates can also leak information. Reuse the same mandatory authorization predicates and test them.

## 109. Anti-Pattern 8: RLS Using an App Role with BYPASSRLS

Enabling policies while the app connects as owner/superuser/bypass role can leave queries unfiltered contrary to expectations.

Test using the production-equivalent application role, schema grants, and pooled connections.

## 110. Anti-Pattern 9: Unaudited Support Actions

Support opens tenant BETA to investigate, while logs attribute actions as if BETA's own user performed them.

Record the true actor, `effectiveTenant`, reason, and actions; tightly constrain impersonation.

## 111. Anti-Pattern 10: Shared-Schema Backup Restored System-Wide

Wanting to restore one tenant yet restoring the whole shared DB into production alters other tenants.

Design a tenant-scoped snapshot/restore pipeline or isolated restore + selective migration with checksums, verification, and rollback.

---

## 112. Production Readiness Checklist for Multi-Tenant JPA

**Architecture and Ownership**

- Shared-table/schema/database choice and rationale clearly documented?
- Inventory of tenant-owned vs. global entities maintained?
- Every tenant-owned row has a `NOT NULL` owner?
- Unique constraints scoped appropriately?
- Cross-tenant FKs prevented?
- Dedicated policy for tenant transfers?
- Sensitive data needing physical/cryptographic separation identified?

**Authentication and Authorization**

- Tenant obtained from trusted identity/membership?
- Multi-membership roles checked correctly?
- Missing tenant fails closed?
- Users prevented from viewing other tenants' or unauthorized objects?
- Support/admin exceptions have role, reason, and audit trail?
- No client-controlled tenant overrides exist?

**JPA/SQL**

- Every list/find/count/export query includes the tenant guard?
- `findById`/`deleteById` controlled?
- Bulk/native/stored procedures/JDBC honor tenant-safe contracts?
- Hibernate tenant identifier resolver/router tested for exact version?
- One `EntityManager` per unit of work bound to one tenant?
- No mixing of tenants inside a transaction?
- RLS/DB roles aligned if used?

**Caches and Integrations**

- L1/L2/query/application caches tenant-aware?
- Role-sensitive cache entries scoped?
- Search/indexes/blobs/downloads authorized?
- Messages/webhooks resolve trusted tenant owners?
- `@Async`/`ThreadLocal` properly set and cleared?
- Scheduled jobs never fall back globally?
- Outbox/events never carry the wrong tenant?

**Operations**

- Migrations run within the right tenant scope?
- Tenant-specific backup/restore runbook documented?
- Deletion/retention covers backups/logs/search?
- Per-tenant quotas and noisy-neighbor telemetry in place?
- Tenant data residency/keys verified end-to-end across the pipeline?
- Incident response includes steps to determine blast radius?

**Testing and Evidence**

- At least two tenants seeded with similar data?
- Cross-tenant read/write/delete blocked?
- Negative FK tests present?
- RLS tested using the app role?
- Cache collision/async contamination tested?
- Export/count/search/download tested?
- Admin bypass regression tests present?
- Tests executed against real DB/provider/configuration?

## 113. Selection and Evaluation Diagram

```mermaid
flowchart TD
    A[Classify data and threat model] --> B{What isolation level is needed?}
    B -->|Logical shared tables| C[tenant_id + scoped queries]
    B -->|Schema boundary| D[Tenant schema + routing]
    B -->|Database boundary| E[Tenant DB + routing]
    C --> F[FK/UNIQUE/CHECK + RLS where appropriate]
    D --> G[Schema grants + connection hygiene]
    E --> H[DB roles + pools + provisioning]
    F --> I[Trusted tenant context + authorization]
    G --> I
    H --> I
    I --> J[JPA/SQL/cache/async/export inventory]
    J --> K[Cross-tenant integration tests]
    K --> L{Any leak or bypass?}
    L -->|Yes| M[Block release + remediation]
    M --> K
    L -->|No| N[Operational controls + evidence report]
```

This high-level diagram does not replace a concrete threat model and compliance assessment. Systems requiring high isolation can combine database-per-tenant **and** application access controls rather than picking one layer and neglecting the rest.

## 114. Conclusion

**Multiple tenants sharing one JPA entity model** is a widespread architecture, yet security depends on whether tenant boundaries are **enforced across every data path**.

Key takeaways:

1. **A tenant is an ownership scope**, not synonymous with a single user; object-level authorization still applies after the tenant check.
2. **Shared-table, schema-per-tenant, and database-per-tenant are distinct models**, carrying trade-offs in cost, routing, migrations, blast radius, and physical isolation.
3. **`tenant_id` on an entity does not automatically restrict `SELECT`/`UPDATE`.** Query predicates, provider configuration, or verified database enforcement are required.
4. **Trusted tenant context must originate from identity/membership**, not arbitrary headers/bodies; missing tenant must fail closed.
5. **Each `EntityManager`/transaction should bind to one tenant**, never reusing contexts across tenants.
6. **Composite foreign keys and tenant-scoped unique constraints safeguard data integrity**, particularly in shared tables.
7. **JPA `findById`, bulk/native SQL, JDBC, stored procedures, and background jobs are easy bypass paths** requiring dedicated enforcement and testing.
8. **Hibernate `@TenantId`/filters/schema routing are provider-specific features**; verify exact versions and never assume they protect every external writer.
9. **PostgreSQL RLS can add defense-in-depth**, provided the app role cannot bypass it, session settings are trusted, and connection pool hygiene is maintained.
10. **Cache keys, search indexes, files, exports, count queries, and messages all belong to the tenant boundary**, not only the database.
11. **Cross-tenant admin/support access must be an explicit, audited capability**, never a fallback when tenant is null.
12. **Backup/restore, migrations, deletion, encryption, and data residency must be evaluated across the entire data lifecycle**.
13. **Noisy-neighbor/resource isolation is a distinct risk**, calling for quotas, indexes, rate limits, and monitoring.
14. **Use integration tests with two or more tenants and real behavioral evidence**, not just reading annotations or checking one query.
15. **A high average score cannot excuse a critical cross-tenant vulnerability**; enforce pass/fail gates and regression tests.

The most effective evaluation method is to **trace the entire lifecycle of a tenant-owned resource**: from row creation, parent/child linking, querying, caching, events, and exports through backup and deletion—proving at each point that tenant B cannot view or modify tenant A's data without explicitly granted cross-tenant authorization. Only when permissions, ownership, transaction routing, database enforcement, and operations are verified together does a shared-JPA-model architecture achieve **trustworthy, auditable data isolation**.

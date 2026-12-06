# Separating Sessions, Transactions, and Caches

## 1. Context: Multiple Organizations Sharing One Application

In a *multi-tenancy* system, a single application serves multiple organizations (*tenants*), such as companies, schools, or stores. Each organization owns an isolated dataset. Users belonging to organization A must never accidentally see orders, invoices, or personnel details belonging to organization B.

Example:

```text
An order management application
  Tenant A: Alpha Company
    Order #17 -> Alpha customer
    Order #18 -> Alpha customer

  Tenant B: Beta Company
    Order #17 -> Beta customer
    Order #21 -> Beta customer
```

Two organizations can even share the **exact same numeric ID `17`** if the primary key design allows it. Thus, an operation "read Order #17" does not uniquely identify the target entity without organization context.

Hibernate offers several mechanisms to implement multi-tenancy. Yet protecting data goes beyond adding a `tenant_id` column. Three boundaries must be clearly defined and tested:

1. **Session/persistence context:** Which tenant does a Hibernate `Session` belong to, which entity instances does it manage, and is the tenant context kept fixed throughout the unit of work?
2. **Transaction:** Which tenant's changes commit or roll back together? Could a transaction accidentally execute SQL across multiple data sources or tenants?
3. **Cache:** Could a cache entry for tenant A be mistakenly returned to tenant B when both tenants share the same entity ID or query parameters?

**Goal:** every read and write path must carry a trustworthy tenant identity, preserved consistently from request through `Session`, transaction, JDBC connection, cache key, and database.

## 2. What Is a Tenant, and Which Data Boundaries Are We Protecting?

In this document, `tenantId` is the identifier of the organization owning the business data—for example `alpha` and `beta`.

Distinguish:

| Concept | Question to answer | Example |
|---|---|---|
| User identity | Who is executing the request? | User 812 |
| Tenant identity | Whose organization's data is it? | `alpha` |
| Authorization | Does the user have permission on this tenant and resource? | User 812 belongs to `alpha` |
| Persistence unit | Which set of entity mappings is managed? | Orders EMF |
| JDBC resource | Which database/schema is connected? | `orders_db` / schema `alpha` |
| Transaction scope | Which operations commit together? | Create Order + Outbox row for `alpha` |

Tenant ID is a **security input**. Merely because a client sends header `X-Tenant-Id: alpha` does not mean the user is allowed to view Alpha's data. The server must authenticate the session/token and verify the user has permission to select that tenant.

One user may belong to multiple organizations, yet **each unit of work** must still have a clear tenant context. Switching tenants in the UI should trigger a new request or unit of work, not mutate a global variable mid-transaction.

## 3. Three Common Data Partitioning Models

In Hibernate applications, three physical models are typically considered:

| Model | How data is separated | Benefits | Key risks |
|---|---|---|---|
| **Shared schema / discriminator** | Tenants share tables; each row has `tenant_id` | Easy schema operations, shared pool | Risk of missing tenant predicates, uniqueness/FKs |
| **Schema-per-tenant** | Each tenant has separate schema/tables in one DBMS | Namespace separation, per-schema migrations | Schema switching, migrations, pool/reset |
| **Database-per-tenant** | Each tenant has its own database or cluster | Stronger operational/backup/privilege isolation | Pool/connection counts, cost, provisioning |

Example:

```text
SHARED SCHEMA
  one database
    orders(tenant_id, id, ...)
    customers(tenant_id, id, ...)

SCHEMA PER TENANT
  one database
    alpha.orders / alpha.customers
    beta.orders  / beta.customers

DATABASE PER TENANT
  Alpha DB -> orders, customers
  Beta  DB -> orders, customers
```

These models do not automatically decide which service can access which tenant, nor do they automatically create a transaction spanning multiple databases. Authentication/authorization and Hibernate tenant context must still be designed.

## 4. Why Separate Sessions by Tenant?

A Hibernate `Session` (or JPA `EntityManager` backed by Hibernate) is a **unit of work** owning a persistence context. The persistence context is the identity map and state tracker for dirty checking.

When handling tenant A:

```text
Request A (authorized tenant = alpha)
                |
                v
          Session for alpha
                |
                +-- Order(alpha, 17)
                +-- Customer(alpha, 8)
                |
                v
          Transaction A
```

When handling tenant B:

```text
Request B (authorized tenant = beta)
                |
                v
           Session for beta
                |
                +-- Order(beta, 17)
                +-- Customer(beta, 9)
                |
                v
           Transaction B
```

Never reuse one `Session` while switching `currentTenant` from `alpha` to `beta` expecting Hibernate to automatically flush out all managed state, swap JDBC resources, and redefine every entity key.

**Whichever tenant a `Session` was opened for, that `Session`'s tenant identity must be treated as fixed for its entire lifetime.**

## 5. Session Identity and Entity Identity Are More Than Numeric IDs

In an ordinary persistence context, an entity is identified by its mapping type and identifier; when multi-tenancy is properly configured, Hibernate must also ensure tenant context participates appropriately in identification/loading.

Example:

```text
Tenant alpha: Customer(id=5, name="An")
Tenant beta:  Customer(id=5, name="Binh")
```

If an application stores an app-wide `Map<Long, Customer>`:

```java
Map<Long, Customer> customerCache = new ConcurrentHashMap<>();
customerCache.put(5L, alphaCustomer);
```

and later calls `customerCache.get(5L)` while processing Beta, data leaks even if Hibernate multi-tenancy itself is configured correctly.

An application-level key must carry tenant scope:

```java
public record TenantEntityKey(String tenantId, Long entityId) {}

Map<TenantEntityKey, CustomerView> cache =
    new ConcurrentHashMap<>();

cache.put(
    new TenantEntityKey("alpha", 5L),
    alphaView);
```

Hibernate's L2 cache has its own tenant-aware key mechanism when multi-tenancy is configured, yet every hand-rolled application cache or Spring Cache must manage tenant keys itself.

## 6. Never Pass a `Session` Across Requests or Threads

A concrete Hibernate `Session` is not an object to be freely shared across threads.

Anti-pattern:

```java
public final class UnsafeSessionHolder {
    static Session sharedSession; // Never do this.
}
```

Risks:

- Two requests mutate the same persistence context.
- Tenant contexts collide.
- Entity instances from prior requests linger.
- Dirty checking/flushing writes unexpected changes.
- JDBC connection and transaction lifecycles become unmanageable.

In Spring, `@PersistenceContext` typically injects a **shared `EntityManager` proxy**. The proxy can be a dependency of a singleton service, yet it routes calls to the `EntityManager` bound to the current transaction; it does not mean one concrete `EntityManager` is shared across requests.

Safe rule:

```text
Each request/command
      -> resolve trusted tenant
      -> open/acquire EntityManager for that tenant
      -> execute transaction
      -> commit/rollback
      -> close/release resources
```

## 7. Resolve the Tenant Before Opening the `Session`

Crucial timing sequence:

```text
1. Authenticate user
2. Authorize user for requested tenant
3. Establish tenant context
4. Start transaction / open Hibernate Session
5. Execute repository operations
6. Commit or rollback
7. Close Session / clear tenant context
```

If by step 4 the Session has already opened for `alpha` and code switches tenant context to `beta` at step 5, changing context does not turn the Session into a `beta` Session.

Never use a default tenant like `public` or `master` to handle missing context on requests needing tenant data. Missing a trusted tenant identity should fail early, unless it is an explicitly modeled system/admin flow with specific permissions.

## 8. Tenant Resolution in Hibernate

Hibernate offers `CurrentTenantIdentifierResolver` to determine the current tenant identifier when Hibernate needs to create a `Session` in supported configurations.

Conceptual example for Hibernate versions with the generic API:

```java
import org.hibernate.context.spi.CurrentTenantIdentifierResolver;

public final class TenantIdentifierResolver
        implements CurrentTenantIdentifierResolver<String> {

    @Override
    public String resolveCurrentTenantIdentifier() {
        String tenant = TenantContext.currentOrNull();
        if (tenant == null || tenant.isBlank()) {
            throw new IllegalStateException(
                "No tenant selected for persistence");
        }
        return tenant;
    }

    @Override
    public boolean validateExistingCurrentSessions() {
        return true;
    }
}
```

`TenantContext` is an application abstraction, not a built-in Hibernate class. Generic signatures and resolver registration differ across Hibernate branches; check Javadocs/APIs for your major version before adopting.

### 8.1. `validateExistingCurrentSessions()`

`validateExistingCurrentSessions()` instructs Hibernate to verify tenant identity when reusing an existing "current Session" in supported mechanisms.

It is a useful mismatch detector, **not a replacement for authorization**. Nor does it turn an `alpha` Session into a `beta` Session or solve switching tenants mid-transaction.

### 8.2. System Jobs Need Explicit Tenant Scope

A scheduled job has no HTTP request:

```text
Nightly job
    |
    +-- tenant alpha -> separate Session/transaction
    +-- tenant beta  -> separate Session/transaction
    +-- tenant gamma -> separate Session/transaction
```

The job should pull the tenant list from a trusted configuration/registry and process each tenant per policy—never using a leftover tenant from a thread pool's `ThreadLocal`.

## 9. Opening a `Session` with an Explicit Tenant ID

In Hibernate's native API, you can bind a tenant ID when opening a Session:

```java
SessionFactory sessionFactory = ...;
String tenantId = "alpha";

try (Session session = sessionFactory
        .withOptions()
        .tenantIdentifier(tenantId)
        .openSession()) {

    Transaction tx = session.beginTransaction();
    try {
        Order order = session.find(Order.class, 17L);
        // Operate only within tenant alpha.
        tx.commit();
    } catch (RuntimeException ex) {
        if (tx.isActive()) {
            tx.rollback();
        }
        throw ex;
    }
}
```

The code above illustrates raw Hibernate `Session` API and transaction management; in Spring Boot you normally should not open Sessions/commit manually inside a `@Transactional`-managed service. In Spring, let the tenant resolver/integration open the right tenant-scoped `EntityManager` at the transaction boundary.

Never let a controller pass `tenantIdentifier(request.getParameter("tenant"))` without authorization.

## 10. A `Session` Binds to a Tenant, Not a Tenant Permanently to a Thread

Some systems store tenant context in `ThreadLocal`:

```java
public final class TenantContext {
    private static final ThreadLocal<String> CURRENT =
        new ThreadLocal<>();

    private TenantContext() {}

    public static void set(String tenant) {
        CURRENT.set(tenant);
    }

    public static String currentOrNull() {
        return CURRENT.get();
    }

    public static void clear() {
        CURRENT.remove();
    }
}
```

`ThreadLocal` can work for synchronous servlet/thread-per-request models **if set before the transaction and always cleared in `finally`**:

```java
try {
    TenantContext.set(authorizedTenantId);
    chain.doFilter(request, response);
} finally {
    TenantContext.clear();
}
```

This snippet illustrates the core of a filter running after authentication/authorization; it is not a complete filter or full security setup.

The major risk when forgetting `clear()`: the servlet container reuses the thread for another tenant's request. A stale `ThreadLocal` can make Hibernate's resolver select the wrong tenant.

### 10.1. Async and Reactive Differ from Synchronous Servlets

When work moves across threads via `@Async`, `CompletableFuture`, executors, or reactive models:

- `ThreadLocal` does not propagate automatically.
- One thread can serve multiple logical requests over time.
- Blindly copying context can preserve an expired tenant or revoked permissions.

Use context propagation aligned with your framework/runtime, pass explicit tenant parameters at job boundaries, and verify transactions/`EntityManager`s use the right tenant. Never rely on a simple `ThreadLocal` as a blanket fix across reactive pipelines.

## 11. A Tenant Resolver Is Not an Access-Control Mechanism

A resolver returning `alpha` only tells Hibernate to operate in tenant `alpha`; it does not prove the user has rights to `alpha`.

Anti-pattern:

```java
String tenantId = request.getHeader("X-Tenant-Id");
TenantContext.set(tenantId);
```

Without validation, a Beta user can forge an Alpha header. A proper flow:

```text
JWT/session principal -> user ID
Requested tenant ID   -> input to verify
Membership/role check -> is user allowed on tenant?
                       /           \
                     NO            YES
                     |              |
                   403             TenantContext.set(...)
```

For tokens carrying an active tenant claim, verify signature, expiration, audience, and issuer. Never read tenant identity from a raw unverified decoded JWT.

## 12. Shared Schema with a `tenant_id` Column

Shared-table model:

```sql
CREATE TABLE purchase_orders (
    tenant_id VARCHAR(80) NOT NULL,
    id BIGINT NOT NULL,
    order_number VARCHAR(80) NOT NULL,
    total_amount NUMERIC(19, 2) NOT NULL,
    PRIMARY KEY (tenant_id, id)
);
```

Data:

```text
tenant_id   id   order_number
alpha       17   AL-0017
beta        17   BE-0017
alpha       18   AL-0018
```

Running:

```sql
SELECT *
FROM purchase_orders
WHERE id = 17;
```

can return **two rows**. The right condition when processing Alpha is:

```sql
SELECT *
FROM purchase_orders
WHERE tenant_id = :tenantId
  AND id = :id;
```

`tenantId` must originate from an authorized context. This predicate is the core of shared-schema partitioning.

## 13. `@TenantId` in Supporting Versions

In Hibernate 6.x supporting discriminator-based multi-tenancy, `org.hibernate.annotations.TenantId` marks the property representing the entity's tenant identifier:

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import org.hibernate.annotations.TenantId;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    private Long id;

    @TenantId
    @Column(name = "tenant_id", nullable = false)
    private String tenantId;

    @Column(name = "order_number", nullable = false)
    private String orderNumber;

    protected PurchaseOrder() {}
}
```

With mappings and a tenant-aware Session properly configured, Hibernate can automatically populate the tenant ID on persist and apply tenant restrictions on supported ORM access paths.

**Version note:** `@TenantId` and multi-tenancy APIs/limitations are Hibernate-specific extensions, not part of standard Jakarta Persistence. Never copy them into older Hibernate versions or other provider projects without verifying support.

### 13.1. `@TenantId` Is Not a User-Editable Field

Never let an API accept JSON:

```json
{"tenantId": "beta", "orderNumber": "BE-0017"}
```

assuming the object will stay safe when executed under an Alpha Session. Tenant ID must be managed by authenticated persistence infrastructure; mutating the tenant of a persisted entity is high-risk and may be unsupported by Hibernate.

An order creation command should carry only business data:

```java
public record CreateOrderRequest(
    String orderNumber,
    BigDecimal totalAmount) {}
```

Tenant context comes from authentication + authorization, not a client-editable field.

## 14. `tenant_id` Must Participate in Key and Index Design

When IDs are unique only within each tenant:

```sql
PRIMARY KEY (tenant_id, id)
```

prevents duplicates within a tenant while allowing both `alpha` and `beta` to have `id=17`.

Still, Hibernate/JPA entity identifier mappings must match the real key. Merely putting `@Id` on `id` and `@TenantId` on `tenantId` does not guarantee **all JPA composite ID mechanisms** automatically map a composite primary key in every version. Align mappings, ID generation, and DDL; when JPA composite identifiers are required, review `@EmbeddedId`/`@IdClass` compatibility with `@TenantId` in your Hibernate version.

Another option uses globally unique IDs while keeping `tenant_id` for isolation:

```sql
CREATE TABLE purchase_orders (
    id BIGINT PRIMARY KEY,
    tenant_id VARCHAR(80) NOT NULL,
    order_number VARCHAR(80) NOT NULL
);
```

Even with globally unique IDs, business SQL and access control must still restrict by tenant. ID uniqueness does not replace tenant isolation.

## 15. Unique Constraints Must Include Tenant Scope

Suppose two organizations both want order number `ORD-001`. If uniqueness is scoped per tenant:

```sql
CREATE UNIQUE INDEX uq_orders_tenant_number
ON purchase_orders (tenant_id, order_number);
```

Do not use:

```sql
UNIQUE (order_number)
```

if the domain allows different organizations to use the same order number.

Conversely, truly global fields like external registry identifiers may require system-wide uniqueness. Never blindly prepend `tenant_id` to every unique key; determine each entity's real invariant.

With soft deletes, you may need to combine `tenant_id` with an active-only unique index depending on the DBMS:

```sql
-- PostgreSQL example:
CREATE UNIQUE INDEX uq_active_tenant_order_number
ON purchase_orders (tenant_id, order_number)
WHERE deleted = FALSE;
```

The SQL above assumes the table has a `deleted` column. This is a PostgreSQL example, not directly portable across all DBMSs.

## 16. Foreign Keys Must Prevent Cross-Tenant References

Suppose:

```text
alpha: Customer #9
beta:  Customer #9
```

Alpha's Order must never reference Beta's Customer just because both IDs match.

At the relational schema level with tenant-scoped composite keys:

```sql
CREATE TABLE customers (
    tenant_id VARCHAR(80) NOT NULL,
    id BIGINT NOT NULL,
    name VARCHAR(255) NOT NULL,
    PRIMARY KEY (tenant_id, id)
);

CREATE TABLE purchase_orders (
    tenant_id VARCHAR(80) NOT NULL,
    id BIGINT NOT NULL,
    customer_id BIGINT NOT NULL,
    PRIMARY KEY (tenant_id, id),
    FOREIGN KEY (tenant_id, customer_id)
        REFERENCES customers (tenant_id, id)
);
```

A foreign key containing `tenant_id` lets the database enforce referential integrity even when hand-written SQL is wrong. Using `FOREIGN KEY (customer_id) REFERENCES customers(id)` in a per-tenant ID model cannot even identify the right tenant.

JPA/association mappings must also align with composite keys/joins. Putting `@TenantId` on two entities does not prove every database foreign key is tenant-aware.

## 17. Schema-per-Tenant and Tenant-Scoped Sessions

In schema-per-tenant:

```text
PostgreSQL server
  schema alpha
    purchase_orders
    customers

  schema beta
    purchase_orders
    customers
```

Java entity mappings can share the same table name:

```java
@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {
    @Id
    private Long id;
}
```

When Hibernate opens a Session for tenant Alpha, the JDBC connection must access schema `alpha`; for Beta, schema `beta`. Hibernate provides multi-tenant connection provider mechanisms for this.

Do not hardcode:

```java
@Table(schema = "alpha", name = "purchase_orders")
```

if the same mapping must serve all schemas dynamically. Hardcoding a schema usually locks the entity to one fixed schema.

## 18. What Does `MultiTenantConnectionProvider` Do?

Hibernate supports the `MultiTenantConnectionProvider` SPI for multi-database or multi-schema setups that select JDBC resources per tenant.

Conceptually, the provider must:

- Supply a tenantless connection when Hibernate needs initial metadata in supported scenarios.
- Supply a connection for a specific tenant ID.
- Release the connection and restore state before returning it to the pool.
- Indicate whether it supports aggressive release consistent with transaction/connection handling modes.

Diagram:

```text
Hibernate Session(tenant=alpha)
              |
              v
MultiTenantConnectionProvider
              |
        tenant lookup
            /    \
           /      \
          v        v
      schema A   schema B
          |        |
          +--- JDBC connection / pool
                         |
                         v
                      Database
```

This is a Hibernate-level SPI. Spring Boot `DataSource` routing and `AbstractRoutingDataSource` are separate mechanisms; they can be combined, yet do not replace ensuring proper tenant context, transaction boundaries, and connection lifecycles.

## 19. Conceptual Schema-Selection Example

One way to implement schema-per-tenant is acquiring a connection from a shared pool and setting the schema before Hibernate uses it:

```java
Connection connection = sharedDataSource.getConnection();
connection.setSchema(authorizedSchemaName);
// Use connection for the corresponding tenant Session.
```

When finished:

```java
try {
    connection.setSchema(defaultSchemaName);
} finally {
    connection.close(); // Return connection to pool.
}
```

This is **explanatory code**, not a full `MultiTenantConnectionProvider` implementation. A real provider must handle:

- Tenant ID → schema mapping via a trusted allowlist/registry.
- `getAnyConnection()`/`releaseAnyConnection()` and tenant-specific acquire/release per SPI.
- Exceptions when setting the schema fails.
- Never handing a connection carrying Alpha's schema to a Beta request.
- Resetting any other transaction/session settings if present.
- Target database SQL metadata/DDL.

**Critically important:** never concatenate an untrusted schema name from an HTTP request into `SET search_path = ...`. Identifiers cannot be bound like ordinary value parameters; use allowlists and proper DBMS quoting.

## 20. Schema Switching Is Stateful on the Connection

Picture this:

```text
Pool has physical connection C1

Request alpha:
  borrow C1
  set schema = alpha
  query alpha.orders
  release C1

Request beta:
  borrow C1
  must set schema = beta
  query beta.orders
  release C1
```

If the provider forgets to set Beta's schema or forgets to reset/validate state, a reused connection can continue executing against Alpha's schema.

In PostgreSQL setups using `search_path` or session variables for Row-Level Security, connection state semantics must be understood clearly:

- Session-scoped settings can persist across transactions.
- Transaction-local settings apply only within the current transaction.
- Connection pools reuse physical connections.
- Exceptions must never skip cleanup steps.

This calls for integration tests running **two tenants alternating on the same pool**, not single-tenant tests alone.

## 21. Database-per-Tenant and Routing to the Right Pool

In database-per-tenant:

```text
tenant alpha -> DataSource A -> Alpha database
tenant beta  -> DataSource B -> Beta database
tenant gamma -> DataSource C -> Gamma database
```

`MultiTenantConnectionProvider` can select a connection pool by tenant ID. Each database can have separate credentials, backups, migrations, and pool settings.

Advantages:

- Better isolation at the DB permission and storage layers.
- Large tenants can scale or migrate independently.
- Per-tenant backup/restore is easier in some architectures.

Costs:

- N tenants can lead to many pools/connections and metadata overhead.
- Automated provisioning and pool lifecycle management are required.
- Migrations must be orchestrated across every database.
- Individual tenant DBs may be temporarily unavailable.
- Moving a tenant to another DB requires preserving routing consistency.

Creating a permanent pool per tenant across tens of thousands of tenants can exhaust connection and memory limits. Adopt bounded pooling, lazy initialization, or resource management suited to your scale.

## 22. `@TenantId` and Connection Providers Solve Different Problems

| Mechanism | Separation point | Meaning |
|---|---|---|
| `@TenantId` discriminator | Rows within a shared table | Tenant identified via mapped property/SQL predicate |
| Schema-per-tenant provider | JDBC connection/schema | Shared mappings, separate physical schemas |
| Database-per-tenant provider | JDBC connection/database | Connection routed to tenant-specific database |
| `CurrentTenantIdentifierResolver` | Tenant context resolution step | Tells Hibernate which tenant is active |

Do not put `@TenantId` on an entity thinking Hibernate created separate schemas/databases. Likewise, do not configure a schema provider and skip tenant authorization.

For hybrid topologies (e.g., multiple clusters each hosting shared-schema tenants), clearly separate the routing layer and discriminator layer, and verify support in your actual Hibernate version.

## 23. A Transaction for Tenant A Is Not a Transaction for Tenant B

Suppose:

```java
@Transactional
public void createOrder(...) {
    // Hibernate tenant context = alpha
}
```

This transaction is initiated by the transaction manager and an `EntityManager` bound to Alpha. Never switch to Beta mid-method and reuse the same transaction to write Beta:

```java
TenantContext.set("alpha");
Order a = em.find(Order.class, 17L);

TenantContext.set("beta"); // Anti-pattern.
Order b = em.find(Order.class, 17L);
```

The `EntityManager` may still be an Alpha Session and return `Order alpha#17` from the first-level cache. This is unsafe and outside any supported contract for switching a Session's tenant.

If two tenants must be processed, treat them as **two separate units of work** with clear authorization and transaction policies; if data spans two databases, no single local transaction guarantees atomic commits across both.

## 24. Relationship Between Spring `@Transactional` and Tenant Context

In Spring Boot using `JpaTransactionManager`, a typical flow:

```text
HTTP filter resolves and authorizes tenant
                 |
                 v
TenantContext.set("alpha")
                 |
                 v
Spring AOP intercepts @Transactional method
                 |
                 v
Transaction manager acquires/associates EntityManager
                 |
                 v
Hibernate resolves tenant / opens Session
                 |
                 v
Repository calls + flush + commit
                 |
                 v
Filter finally clears TenantContext
```

Because the transaction manager can create/bind the `EntityManager` **right when the transaction begins**, the tenant context must be set before invoking the `@Transactional` method through its Spring proxy.

Setting the tenant context inside the method after the first repository query is already too late to guarantee the Session picked the right tenant.

### 24.1. OSIV Complicates Boundaries Further

If Open EntityManager in View is enabled, the `EntityManager` may be opened/bound in web request scope before the service transaction starts. Tenant resolution must therefore be ready **before OSIV creates the `EntityManager`**, not only before the service method.

For multi-tenant REST APIs, consider disabling OSIV and mapping entities to DTOs inside the transaction:

```properties
spring.jpa.open-in-view=false
```

This is a helpful architectural choice, though it does not automatically eliminate all tenant bugs. You still need proper filter/security ordering and real request tests.

## 25. A Transaction Is Safe Only When All Operations Belong to the Same Tenant

Example command creating an `Order` and an `OutboxEvent`:

```text
Tenant alpha transaction
   |
   +-- INSERT orders(alpha, ...)
   +-- INSERT outbox_events(alpha, ...)
   |
   v
COMMIT same local database transaction
```

If `OutboxEvent` accidentally hit tenant Beta's `DataSource`, transactional outbox semantics break. An outbox guarantees business changes and durable events commit atomically only when both share **the same local transaction resource**.

In shared-schema models, each outbox row also typically needs a tenant identity or an envelope identifying the tenant safely. Consumers must verify the tenant before updating read models.

## 26. Cross-Tenant Operations Are Not Automatically Atomic

An admin job may need to transfer data from Alpha to Beta:

```text
Transaction A:
  read/mark Source record in alpha

Transaction B:
  create Target record in beta
```

If A commits and B fails, the system ends up half-done. If B commits before A, the reverse occurs.

Do not fix this by flipping a `ThreadLocal` tenant between two repository calls inside one `@Transactional`.

Options:

1. Design an idempotent workflow with source/target states and retries.
2. Use outbox/event-driven integration when eventual consistency is acceptable.
3. Use a Saga with compensation for multi-step workflows.
4. Consider JTA/XA/2PC only when genuine atomic commits across multiple XA resources are needed and supported by infrastructure.
5. When data sits in the same database/connection and domain rules allow, design an atomic DB operation while still enforcing clear authorization.

Even when both tenants live in a shared schema, normal services should not perform cross-tenant mutations. That is a specialized administrative capability requiring strict auditing and access controls.

## 27. Switching Tenants in the Same Request: How Should It Work?

Suppose the UI allows users to switch from Alpha to Beta. The safest approach is issuing a new request with an authenticated/authorized tenant so Hibernate opens a matching Session.

```text
GET /alpha/orders
  authenticated alpha membership
  Session(alpha) -> commit/close

Switch organization in UI

GET /beta/orders
  authenticated beta membership
  Session(beta) -> commit/close
```

If an admin screen needs aggregated data from two tenants, design a read-only aggregator with **two separate sessions/transactions**, returning DTOs tagged with their source tenant rather than mixing managed entities from two tenants into one persistence context.

## 28. First-Level Cache Is Always Session-Scoped

Hibernate's first-level cache (L1) is the persistence context:

```java
Order first = em.find(Order.class, 17L);
Order second = em.find(Order.class, 17L);
```

Inside the same Alpha tenant Session, `first` and `second` can be the exact same managed object and the second read issues no SQL.

Key points:

- L1 is **not** a shared cache across requests.
- L1 is **not** a shared data table across tenants.
- L1 retains managed state for the Session's bound tenant.
- L1 can become stale if another writer mutates the DB outside the persistence context.

If a benchmark calls `find()` 100 times in one Session and concludes "tenant B got Alpha's cache hit," it misunderstands L1. To verify tenant separation, open **two independent Sessions** with identical entity IDs across two tenants.

## 29. Why Never Switch Tenants While L1 Holds Entities?

Suppose:

```text
Session opened for alpha
  L1 contains Order(id=17, customer="Alpha Co")

Application changes ThreadLocal to beta
  L1 still contains Order(id=17, customer="Alpha Co")
```

If code calls `find(Order.class, 17)` again, Hibernate can return Alpha's already-managed entity. The tenant resolver is not designed as a switch to "swap data inside an open Session."

Solution:

1. End Alpha's transaction.
2. Close/release Alpha's Session.
3. Authenticate and authorize Beta.
4. Open a new Beta Session.
5. Operate only on Beta entities inside that Session.

Do not treat `entityManager.clear()` as a full solution for "switching tenants" in the same Session. Clearing removes managed entities from L1, yet does not change the tenant identity bound to the Session or JDBC resource.

## 30. Second-Level Cache Shares the Factory Yet Must Distinguish Tenants

Hibernate's L2 cache is typically `SessionFactory`-scoped. When multiple tenants share one factory, Sessions for different tenants share cache backends/regions.

```text
SessionFactory
   |
   +-- Session(alpha) -> L2 Product(alpha, id=17)
   |
   +-- Session(beta)  -> L2 Product(beta, id=17)
   |
   v
Shared cache provider / regions
```

In properly configured Hibernate multi-tenancy, domain-data cache keys must include the tenant identifier alongside entity type/ID. Thus `Product(alpha, 17)` and `Product(beta, 17)` never collide despite sharing an ID.

Distinguish two facts:

- Hibernate provides tenant-aware L2 keys when using multi-tenancy through supported APIs.
- **Hand-rolled application caches, Spring `@Cacheable`, and custom `CacheKeysFactory` implementations are not automatically safe just because Hibernate is present.**

If you customize `CacheKeysFactory` or cache providers, preserve tenant identity in keys and test for cross-tenant collisions.

## 31. A Conceptual L2 Cache Key Example

Suppose:

```text
Entity class: Product
Entity ID:    100

Tenant alpha -> name="Product Alpha"
Tenant beta  -> name="Product Beta"
```

Unsafe cache key:

```text
Product:100
```

Tenant-scoped key:

```text
alpha:Product:100
beta:Product:100
```

This is an **explanatory key model**, not Hibernate's mandatory serialized key representation. Hibernate may use internal key objects containing entity type, ID, tenant, and cache factory metadata.

If a developer inspects Redis/Ehcache keys and does not see a literal `"alpha:"` prefix, that **does not by itself prove the cache is not tenant-aware**; keys may be serialized or encoded. Verify behavior by reading Alpha and Beta with identical IDs across separate Sessions.

## 32. Configuring L2 Cache for Entities

Example when an appropriate cache provider is configured:

```java
@Entity
@Table(name = "products")
@Cacheable
@org.hibernate.annotations.Cache(
    usage = CacheConcurrencyStrategy.READ_WRITE)
public class Product {
    @Id
    private Long id;

    @TenantId
    private String tenantId;

    private String displayName;
}
```

Hibernate config:

```properties
spring.jpa.properties.hibernate.cache.use_second_level_cache=true
spring.jpa.properties.hibernate.generate_statistics=true
```

These two properties alone **are not enough** for a working L2 cache: you still need a cache provider/region factory, mappings, and concurrency strategy compatible with your Hibernate version.

Do not cache every entity blindly. One region holding data for many rarely active tenants wastes RAM, increases evictions, and hurts locality.

## 33. Tenant A's L2 Cache Hit Must Never Authorize Tenant B

Test case:

```text
Step 1:
  Tenant alpha Session
  find(Product, 100) -> Product Alpha
  L2 put/hit depending on warm state

Step 2:
  Tenant beta Session
  find(Product, 100) -> Product Beta

Expected:
  Never receive Product Alpha inside Beta's Session.
```

Both Sessions can share an L2 region. Splitting regions per tenant is not strictly required by Hibernate when keys already carry the tenant ID, though separating regions/capacities can help performance or policy isolation.

What matters is **the tenancy logic of cache keys and access paths**, not just region names.

## 34. Query Cache Also Needs Tenant Identity

Hibernate's query cache stores results of queries marked cacheable.

Example:

```java
List<Product> products = session
    .createSelectionQuery("""
        select p
        from Product p
        where p.categoryCode = :category
        order by p.id
        """, Product.class)
    .setParameter("category", "BOOKS")
    .setCacheable(true)
    .getResultList();
```

Both Alpha and Beta query `category=BOOKS`. If the query result cache keyed entries solely by query string + parameter `BOOKS` without separating tenants, wrong tenant IDs/results would be served.

Hibernate's multi-tenancy/query-cache implementation must preserve tenant scope per supporting version and mapping. Never build a cross-tenant query cache outside Hibernate keyed only by SQL + parameters.

### 34.1. Testing the Query Cache with Overlapping Keys

```text
Alpha BOOKS:
  Product(id=1, name="Alpha Book")

Beta BOOKS:
  Product(id=1, name="Beta Book")

Same HQL + same category parameter

Run Alpha query -> warm cache
Run Beta query  -> must return Beta Book
Run Alpha again -> must return Alpha Book
```

This test must verify actual returned values, not merely check a hit counter.

## 35. Why a Query Cache Hit Does Not Guarantee a Query Is Safe

A query may have:

- Proper tenant discriminator mapping.
- Proper entity L2 cache keys.
- Proper query cache strategy.

Yet if the query runs via **hand-written native SQL** missing a `tenant_id` predicate, logic can still return unauthorized data. Caching merely serves the wrong data faster.

Furthermore, a query cache hit may hydrate entities from L2 or the DB depending on Hibernate version/result layout. Therefore:

1. Verify tenant isolation by checking actual result values.
2. Inspect generated SQL or native statements.
3. Inspect cache keys/regions per implementation.
4. Check L2/query hits, misses, and puts.
5. Test correctness under data updates and tenant switching.

A system with "99% cache hits" can still harbor isolation vulnerabilities if authorization is broken.

## 36. Spring `@Cacheable` Very Easily Omits Tenant ID

Dangerous example:

```java
@Cacheable(cacheNames = "productView", key = "#productId")
public ProductView getProduct(Long productId) {
    return repository.getRequired(productId);
}
```

With the same product ID `17`:

```text
Request alpha -> cache[17] = Alpha Product
Request beta  -> cache[17] -> Alpha Product!
```

Spring Cache has no awareness of the Hibernate Session's tenant if the key contains only `productId`.

A clearer design:

```java
@Cacheable(
    cacheNames = "productView",
    key = "#tenantId + ':' + #productId")
public ProductView getProduct(
        String tenantId, Long productId) {
    authorizeTenant(tenantId);
    return repository.getRequired(productId);
}
```

This is conceptual; `authorizeTenant` must genuinely check permissions and the service must ensure the Hibernate Session runs in the same `tenantId`. The `tenantId` put into the cache key **must never be unvalidated arbitrary input**.

Even better: construct an immutable `TenantEntityKey` holding `tenantId` and `entityId`, use a consistent key generator, and avoid sharing cached sensitive objects across security scopes.

## 37. Invalidation Must Be Tenant-Scoped

When Alpha updates Product #17:

```text
cache key: alpha:product:17
```

If the application evicts only:

```text
product:17
```

while entries actually use tenant-qualified keys, Alpha's stale entry remains.

Conversely, if the application clears the entire cache region for all tenants whenever one tenant changes data, correctness holds at the cost of cache churn and poor performance.

Therefore:

- Cache writes and evictions must use the same tenant-aware key scheme.
- Broker events must carry a verified tenant identity.
- Never let a Beta event evict Alpha data due to matching IDs.
- Test that updating one tenant never alters another tenant's results.
- For cross-tenant maintenance, explicitly evict all affected tenant keys/regions per policy.

## 38. One Region Shared by Many Tenants Can Create a Noisy Neighbor

Suppose an L2 cache has capacity 10,000 entries:

```text
Tenant alpha: 100 hot products read continuously
Tenant beta: import/report scanning 500,000 products once
```

With a shared region and an eviction policy lacking per-tenant quotas, Beta's scan can evict Alpha's hot entries, raising Alpha's latency.

This is a **performance isolation** issue, distinct from security isolation:

- Cache keys still distinguish tenants cleanly.
- Yet capacity/evictions may be unfair across tenants.

Mitigations:

- Cache only read-mostly/hot reusable data.
- Tune region capacities and expirations.
- Separate workloads or cache regions when needed.
- Limit scans that uselessly churn cache warming.
- Track per-tenant metrics at the application layer with controlled cardinality.

Do not add per-tenant metric labels across hundreds of thousands of tenants; that causes cardinality explosion. Track top tenants, tiers, or appropriate cohorts.

## 39. First-Level, L2, and Query Caches Differ in Tenant Scope

| Layer | Scope | How tenants are separated | Risks |
|---|---|---|---|
| L1/persistence context | One Session | Session bound to a fixed tenant | Switching tenant context while Session is alive |
| Hibernate L2 | Multiple Sessions in one `SessionFactory` | Hibernate tenant-aware cache keys in supported multi-tenancy | Custom keys/providers or misconfiguration |
| Hibernate query cache | Cacheable query results per factory/provider | Tenant-aware query context/keys per integration | Native/custom query cache bypass, mismatched mappings |
| Spring Cache | Method result cache | Application key generator must include tenant | Key contains only `entityId` |
| Redis/custom cache | Application-dependent | Key/namespace + tenant/authorization | Cross-tenant data, wrong eviction |

Do not lump all of them under "Hibernate cache." Each layer has its own lifecycle, isolation, and invalidation mechanics.

## 40. Native SQL Easily Bypasses Tenant Isolation

Shared-schema example:

```java
List<?> rows = em.createNativeQuery("""
    SELECT id, order_number
    FROM purchase_orders
    WHERE status = :status
    """)
    .setParameter("status", "PAID")
    .getResultList();
```

No `tenant_id` appears in the SQL. Without DB RLS or another view policy, this query returns orders across every tenant.

Fix:

```java
List<?> rows = em.createNativeQuery("""
    SELECT id, order_number
    FROM purchase_orders
    WHERE tenant_id = :tenantId
      AND status = :status
    """)
    .setParameter("tenantId", authorizedTenantId)
    .setParameter("status", "PAID")
    .getResultList();
```

**Bind `tenantId` as a data parameter**; never concatenate user input into SQL strings. Native SQL does not automatically inherit all predicate guarantees of ORM discriminator mappings.

For schema-per-tenant, native SQL must also ensure the connection points to the right schema and never uses unallowlisted client identifiers/schemas.

## 41. HQL/Criteria and Bulk Mutations

Standard HQL on a tenant-aware entity:

```hql
select o
from PurchaseOrder o
where o.status = :status
```

can receive Hibernate tenant restrictions via supported multi-tenancy mappings.

However, bulk HQL:

```hql
update PurchaseOrder o
set o.status = :cancelled
where o.createdAt < :cutoff
```

and:

```hql
delete from PurchaseOrder o
where o.expiredAt < :now
```

have different semantics from entity-by-entity operations. Hibernate version, tenant strategy, inheritance mappings, filters, and query translators determine the actual SQL.

Never guess that all bulk operations inject tenant predicates across every version. Run an integration test:

1. Insert matching data into tenants A and B.
2. Run the bulk mutation inside tenant A's Session.
3. Inspect generated SQL.
4. Assert only A changed and B stayed untouched.
5. Check L1/L2/cache invalidation.

When using native bulk SQL, tenant predicates and authorization must be explicitly enforced.

## 42. Database Row-Level Security (RLS) Is Another Layer of Protection

In shared-schema PostgreSQL, RLS lets the database restrict rows using a reliably set session context:

```sql
ALTER TABLE purchase_orders ENABLE ROW LEVEL SECURITY;

CREATE POLICY tenant_orders_policy
ON purchase_orders
USING (
    tenant_id = current_setting('app.tenant_id', true)
);
```

This is a directional PostgreSQL example. Production also requires controlling owner/`BYPASSRLS` roles, `INSERT`/`UPDATE`/`DELETE` policies, session setting set/reset handling, and `NULL` behavior.

RLS can protect native SQL too when properly configured without bypass privileges. Still:

- Hibernate `@TenantId` and RLS are two independent layers.
- Tenant context must be set on the database connection at the right time.
- Pooled connections must reset context or use proper transaction-local settings.
- Privileged DB accounts can bypass policies.
- The app still needs authorization; RLS does not authenticate end users itself.

Never claim "we have RLS so we don't need cross-tenant leak unit tests."

## 43. Connection Pools and Tenant-Specific Session Variables

When a pooled connection is reused:

```text
Connection C1 reused:
  alpha request -> SET app.tenant_id='alpha'
  release C1
  beta request  -> must set app.tenant_id='beta'
```

If context is not reset, Beta's request can encounter Alpha's RLS policy. Depending on SQL/driver:

- Session-scoped `SET` persists outside transactions.
- Transaction-scoped `SET LOCAL` requires an active transaction.
- Pools may reset certain standard attributes without resetting custom session variables.

Routing/provider infrastructure must manage state from borrow to release, including exception and rollback paths.

Missing tenant context must fail closed—never "temporarily query as superuser" just to keep startup or jobs running.

## 44. One Transaction Can Span Multiple SQL Statements for the Same Tenant

```java
@Transactional
public void placeOrder(CreateOrderCommand command) {
    PurchaseOrder order = PurchaseOrder.create(command);
    orders.persist(order);

    reservationService.reserve(order);

    outboxRepository.persist(
        OutboxEvent.orderCreated(order.getId()));
}
```

This pattern is tenant-safe only when:

- All repositories use the right persistence unit/connection for that tenant.
- All entities/association references belong to the selected tenant.
- The outbox row carries the right tenant ID.
- Services never mutate `TenantContext`.
- Transaction manager and security scopes are clear.

If `reservationService` uses a database from another system, it does not automatically join the local transaction just by sharing the call stack.

## 45. `@Transactional(readOnly = true)` Is Not Tenant Protection

Example:

```java
@Transactional(readOnly = true)
public OrderView getOrder(long id) {
    return repository.readView(id);
}
```

`readOnly=true` can influence flush modes/hints and transaction configuration, yet it does not pick a tenant, check membership, or guarantee B's data stays out of the response.

Proper read-only tenant scoping requires:

1. Authenticated principal.
2. Authorized tenant ID.
3. Correct tenant Session resolver/routing.
4. SQL tenant restriction or database isolation.
5. Tenant-aware cache keys.
6. Testing results with duplicate IDs across multiple tenants.

Never use transaction annotations as a substitute for security design.

## 46. Cross-Tenant Foreign Keys in Shared-Schema

Broken model:

```text
Order(tenant_id=alpha, customer_id=9)
Customer(tenant_id=beta, id=9)
```

If the DB checks only `customer_id` and customer IDs are not globally unique, Alpha's Order can accidentally link to Beta's Customer.

A tenant-scoped constraint:

```sql
FOREIGN KEY (tenant_id, customer_id)
REFERENCES customers (tenant_id, id)
```

prevents cross-tenant references. When JPA associations use `@ManyToOne`, configure join columns and constraints accordingly. Do not rely solely on `SELECT` filters to paper over broken relational data.

With schema-per-tenant/database-per-tenant, DB foreign keys generally operate **within the same tenant schema/database**. Cross-database references must be modeled via IDs and explicit integration policies.

## 47. Entity Associations When a Target Moves Tenants

Suppose Alpha's Order #10 references Alpha's Customer #5. Changing `customer.tenantId` to Beta is not a normal property update:

- It can invalidate Order foreign keys.
- It can corrupt Hibernate identity/cache keys.
- It can violate authorization.
- It can expose Alpha's history/data to Beta.

An "organization ownership transfer" must be designed as an audited **business workflow**:

1. Verify permissions on both source and destination.
2. Identify records to move or copy.
3. Establish destination ID mappings.
4. Write data inside a destination transaction.
5. Sync/delete/mark source records per policy.
6. Reconcile partial failures.

Never arbitrarily edit `tenant_id` on a managed entity and call `save()`.

## 48. One Request Containing Multiple Org IDs: A Special Requirement

Suppose an admin endpoint:

```text
GET /reports?tenantIds=alpha,beta,gamma
```

Never pass three tenant IDs into a single Session expecting Hibernate to combine a multi-tenant model automatically.

Instead:

- Verify access permissions for each tenant.
- Read each tenant in a separate Session/transaction or an authorized aggregated read model.
- Convert results to DTOs tagged with tenant labels.
- Enforce per-tenant limits/pagination to avoid memory exhaustion.
- Define consistency/freshness guarantees for cross-tenant reports.
- Never reuse managed objects across Sessions.

A dedicated "global reporting" service can run against a data warehouse with distinct access policies rather than bypassing `@TenantId` inside the transactional application.

## 49. Multiple `DataSource`s Do Not Equal Multiple Tenants

An application with two `DataSource`s:

```text
ordersDataSource
billingDataSource
```

is not necessarily tenant isolation: both DBs might serve two bounded contexts for the **same tenant**.

Conversely, one shared-schema `DataSource` can hold thousands of tenants. Thus:

- Tenant boundary = **business ownership/security boundary**.
- DataSource boundary = **database connection/resource boundary**.
- Transaction boundary = **atomic commit/rollback boundary**.
- Persistence unit boundary = **mapping/`SessionFactory` boundary**.

They may coincide, yet are distinct concepts.

## 50. Do Two Separate `EntityManagerFactory` Instances Help Cache Isolation?

If each tenant has its own `EntityManagerFactory`, each factory owns a separate persistence context and cache infrastructure. This provides stronger factory-level isolation, at the expense of:

- Multiplied metadata and connection resources.
- Heavy RAM usage per factory when tenant counts grow.
- More complex schema migrations/provisioning.
- Factory lifecycle and restart management.

A shared `SessionFactory` with supported Hibernate multi-tenancy is an alternative that saves metadata memory. Neither fits every case; balance isolation requirements, tenant count, DB layout, and resources.

**Never create an `EntityManagerFactory` per request.** A factory is a long-lived resource; a `Session` is the short-lived unit of work.

## 51. Schema Migrations in Multi-Tenancy

### 51.1. Shared Schema

One shared schema has one shared migration:

```text
Migrate orders table
  add column / index / constraint
  validate mapping
```

Migrations must still:

- Backfill `tenant_id` for legacy data.
- Apply `NOT NULL`/foreign keys appropriately.
- Convert unique indexes to tenant-scoped if business rules require.
- Check query plans against per-tenant data distributions.
- Never allow tenantless rows to become "shared by everyone" outside policy.

### 51.2. Schema-per-Tenant

```text
for each tenant schema:
  acquire migration lock
  apply versioned migrations
  record schema version
  validate
```

If tenant Alpha is on schema version 12 while Beta is on 11, application code must know whether it can serve both. Rollouts need backward compatibility or migration orchestration so thousands of tenants do not sit in an uncontrolled mixed state.

### 51.3. Database-per-Tenant

Migrations must run against each tenant's database with retries, metrics, and concurrency controls. Do not assume Spring Boot's default `spring.flyway.*` automatically migrates all dynamic `DataSource`s.

## 52. Monitoring: Do Not Measure Only One Overall Hit Ratio

Useful signals:

| Group | Metric/signal |
|---|---|
| Session | Tenant mismatch errors, Session open/close counts, open contexts |
| Transaction | Commit/rollback counts, duration, failed transactions |
| JDBC | Pool active/idle/pending, schema reset failures, connection errors |
| SQL | Queries/request, DB time, rows scanned, missing-tenant-predicate incidents |
| L2 | Hits/misses/puts, evictions, working set, region memory |
| Query cache | Hits/misses/puts, invalidations, query reuse |
| Security | Cross-tenant access denials, unauthorized tenant switch attempts |
| Jobs | Per-tenant backlog, retries, partial failures |
| Migrations | Tenant schema versions, failed migration counts |

To avoid data leaks or metric cardinality explosions:

- Never tag every metric with raw user IDs or tenant IDs at high tenant counts.
- Use top-N tenants, plan tiers, or cohorts.
- Keep correlation IDs in controlled traces/logs with redaction.
- Never log sensitive JDBC credentials or full SQL bind parameters in production.

## 53. Why Can an Aggregate Cache Hit Ratio Be Misleading?

Suppose:

```text
Tenant Alpha:
  L2 hits   = 90,000
  L2 misses = 10,000

Tenant Beta:
  L2 hits   = 100
  L2 misses = 9,900
```

Overall hit ratio:

```text
(90,000 + 100) /
(90,000 + 10,000 + 100 + 9,900)
≈ 81.9%
```

Yet Beta's hit rate is roughly 1%, starkly different from Alpha's 90%. If Beta is a high-revenue or latency-sensitive tenant, looking only at the aggregate ratio hides the problem.

Measure by traffic class, tenant cohort, or targeted sampling; `SessionFactory`-level Hibernate `Statistics` do not automatically provide exact per-tenant breakdowns across all APIs/versions. Never infer per-tenant cache behavior from aggregate counters alone.

## 54. Data Isolation and Resource Isolation Are Two Distinct Goals

There are two forms of isolation:

1. **Data isolation:** Beta can never read/write Alpha's data without permission.
2. **Resource isolation:** Beta's heavy workload cannot starve Alpha's pool/cache/CPU and breach SLOs.

A shared DB and L2 cache with tenant-aware keys can achieve data isolation while still suffering from noisy neighbors.

Resource isolation tools include:

- Database-per-tenant for large customers.
- Pool quotas or routing by tenant tier.
- Read replicas/reporting databases separate from OLTP.
- Rate limits/concurrency limits for batch jobs.
- Workload-tuned cache capacities/eviction policies.
- Query timeouts and statement cost guardrails.

Never assume security is sound just because performance looks stable, or that performance is isolated just because tenant data stays separate.

## 55. Never Use `tenantId` as a Nullable Option

Dangerous example:

```java
String tenant = TenantContext.currentOrNull();
if (tenant == null) {
    return allOrders(); // Anti-pattern.
}
return ordersFor(tenant);
```

A request lacking a tenant context must never automatically become an admin request seeing everything.

Right design:

- Tenant-scoped endpoint: no tenant → reject.
- Admin endpoint: dedicated role/capability check, dedicated service/repository, audit.
- Background job: configured with explicit tenant/system scope.
- Public/reference data: separate mappings/endpoints from tenant business data.

Any "root tenant" or special tenant identifier supported by Hibernate must be treated as a privileged administrative capability, never a default fallback.

## 56. Public/Shared Reference Data vs. Tenant Data

An application may contain:

```text
Global Country table:
  VN, US, JP

Tenant-scoped Customer table:
  alpha customers
  beta customers
```

Not every entity needs `tenant_id`. Classify clearly:

- Global, read-only/shared entities.
- Tenant-scoped entities.
- Tenant-customized entities inheriting defaults.
- System-role-only administrative entities.

An association from a tenant entity to a global entity can be valid by model. An association between an Alpha entity and a Beta entity is normally invalid.

When using a tenant-contextualized `SessionFactory`, inspect mappings of both shared and tenant-scoped entities; never slap `@TenantId` onto every table without evaluating domain ownership.

## 57. Tenant Identity in Events and Background Workers

An outbox event:

```json
{
  "eventId": "e-123",
  "tenantId": "alpha",
  "aggregateType": "Order",
  "aggregateId": "17",
  "eventType": "OrderCreated"
}
```

The consumer must:

1. Verify event source/broker credentials.
2. Check tenant registry/processing permissions.
3. Establish tenant context **before opening the transaction**.
4. Process idempotently using a tenant-scoped key.
5. Commit the transaction under the right tenant.
6. Clear context in `finally`.

Idempotency key example:

```java
public record ProcessedEventKey(
    String tenantId, UUID eventId) {}
```

If an inbox keys on `eventId` alone and sources can emit colliding IDs across tenants, valid events may be wrongly dropped. Align unique constraints/ID policies with system guarantees.

## 58. Tenant Context on Retry

A batch job:

```text
Attempt 1:
  tenant alpha
  transaction fails, retry scheduled

Attempt 2:
  worker thread reused from tenant beta job
```

If the retry task lacks an explicit tenant identity and trusts a stale `ThreadLocal`, it can write to the wrong database.

A retry command should persist:

```java
public record RetryableTenantCommand(
    String tenantId,
    String operationId,
    long aggregateId) {}
```

The worker receives the command, verifies system permissions, sets tenant context, starts a fresh transaction, and clears in `finally`.

Never carry a Hibernate `Session`/`EntityManager` across retries. A failed transaction/persistence context is not clean state for reuse.

## 59. Consistency When Changing Tenant Database Routing

With database-per-tenant, routing can change:

```text
Before migration:
  tenant alpha -> Cluster 1

After migration:
  tenant alpha -> Cluster 3
```

If the routing registry flips while an Alpha Session is active:

- The active Session may still hold an old connection.
- A new request may acquire a connection to the new cluster.
- Concurrent writes to two clusters can cause split-brain.

Moving a tenant requires a clear procedure:

1. Block/throttle writes or guarantee consistent replication cutover.
2. Copy and reconcile data.
3. Update the routing registry atomically per policy.
4. Drain/close old Sessions and connection pools as needed.
5. Reset/invalidate corresponding caches.
6. Verify read-after-write and rollback strategies.

Never merely swap a value in `Map<tenantId, DataSource>` mid-production-traffic assuming all transactions transition cleanly.

## 60. Attack Scenarios and Easily Overlooked Bugs

### 60.1. Cross-Tenant IDOR

User Beta learns Alpha's Order ID 17 and requests:

```text
GET /orders/17
```

With Hibernate Session/authorization properly scoped to Beta, Alpha's order must never be returned even when entity IDs match or look similar. Test IDOR across both shared-schema and cache-warmed scenarios.

### 60.2. Tenant Context Leaked via Thread Pool

Alpha's request leaves `ThreadLocal` behind; Beta's next request on the same thread inherits Alpha's context. Prevent with `finally remove()`, proper filter ordering, and sequential alternating-tenant tests.

### 60.3. Connection Pool Retains Prior Schema

Alpha's connection returns to the pool unreset. Beta borrows it and hits Alpha's schema. Prevent via trusted schema routing, proper setup/cleanup, and connection-reuse tests.

### 60.4. Cache Entry Missing Tenant

`@Cacheable(key="#id")` serves Alpha's DTO to Beta. Prevent with tenant-qualified keys and tests using identical entity IDs.

### 60.5. Native SQL Missing Tenant Predicate

A report executing `SELECT * FROM orders` returns all tenants. Prevent with code review, query abstractions, DB RLS where suitable, and integration tests.

### 60.6. Cross-Tenant Association

Alpha's Order links to Beta's Customer when foreign keys check only ID or authorization is missing. Prevent with composite tenant-aware FKs and validation.

## 61. Test Case 1: Identical IDs, Different Tenant Data

Fixture:

```text
Alpha:
  Product #17, name="Alpha Product"

Beta:
  Product #17, name="Beta Product"
```

Pseudo-test:

```java
String alphaName = inTenant("alpha", session ->
    session.find(Product.class, 17L).getDisplayName());

String betaName = inTenant("beta", session ->
    session.find(Product.class, 17L).getDisplayName());

assertEquals("Alpha Product", alphaName);
assertEquals("Beta Product", betaName);
```

`inTenant(...)` is an application test helper that opens a fresh tenant-scoped Session/transaction and closes resources cleanly. Execute in both Alpha→Beta and Beta→Alpha orders, with L2/query caching both enabled and disabled.

## 62. Test Case 2: `Session` Does Not Switch Tenants When `ThreadLocal` Changes

Scenario:

```text
1. Set tenant alpha.
2. Begin transaction / open Session alpha.
3. Find Product #17 -> Alpha Product.
4. Change ThreadLocal tenant to beta (test only).
5. Attempt another find in same Session.
6. Assert implementation does not automatically become beta.
7. Ensure mismatch is rejected/detected where configured.
```

This test clarifies the contract. Never put mid-Session tenant switching into real business code; it exists as a defensive verification and mental-model check.

If `CurrentTenantIdentifierResolver.validateExistingCurrentSessions()` is enabled, verify exact behavior for your Hibernate version/session context. Do not hardcode assertions against a single exception message across all integrations.

## 63. Test Case 3: Two-Tenant Transaction Separation

Schema-per-tenant or database-per-tenant example:

```text
Transaction Alpha:
  INSERT Order A
  COMMIT

Transaction Beta:
  INSERT Order B
  ROLLBACK

Expected:
  Alpha Order persists
  Beta Order absent
```

If the app has an "orchestration method" calling both services, intentionally inject a failure between the two commits to prove no shared transaction exists and verify recovery handling.

Never annotate the entire test with `@Transactional` relying on default test rollbacks; that masks real commit boundaries. Use real transactions and verify with reads from independent Sessions/Connections.

## 64. Test Case 4: Query Cache and Native SQL

Enable query caching, same HQL and parameters:

```text
1. Alpha query(category="BOOKS") -> result A.
2. Beta  query(category="BOOKS") -> result B.
3. Alpha query again -> still A.
4. Update Beta Product -> Alpha cache/result unchanged.
5. Run native SQL without tenant predicate in test-only path:
   verify it demonstrates why direct SQL must be guarded.
```

When testing unsafe native SQL, run only against fake data in an isolated test environment; the goal is catching and fixing bugs, never shipping unprotected queries to production.

Also check cache invalidation when one tenant mutates state: stale data must not outlive policy and must never mix across tenants.

## 65. Test Case 5: Connection Reuse and Schema Reset

With connection pool size 1:

```text
1. Open alpha Session -> read alpha.orders.
2. Commit/close -> return connection to pool.
3. Open beta Session  -> read beta.orders.
4. Commit/close.
5. Open alpha Session -> read alpha.orders.
```

Small pool sizes force physical connection reuse, exposing missing schema/session-variable resets. Assert database-level schema/tenant context on each pass if the DBMS allows.

Also test an Alpha query throwing an exception right after schema selection, followed by Beta, to verify failure-path cleanup.

## 66. Test Case 6: Background Jobs Alternating Tenants

Single-thread executor:

```text
Job Alpha -> success
Job Beta  -> exception
Job Alpha -> retry
Job Gamma -> success
```

Each job needs an explicit tenant ID and `finally clear()`; Beta's failure must never cause Gamma to execute under Beta's context.

When using `@Async`, test context propagation under the actual threading model; never assume the request thread's `ThreadLocal` survives onto worker threads.

## 67. Test Case 7: Shared-Schema FKs and Uniqueness

Database tests:

```text
Alpha Customer #9 exists.
Beta  Customer #9 exists.

Alpha Order references Alpha Customer #9 -> allowed.
Alpha Order attempts to reference Beta Customer #9 -> rejected
  by schema/domain policy.

Alpha order_number "A-001" -> allowed.
Beta  order_number "A-001" -> allowed if scoped per tenant.
Alpha duplicate "A-001" -> rejected.
```

This is a boundary where Hibernate tenant predicates alone are insufficient if native SQL or migrations accidentally write invalid FKs. Tenant-aware database constraints reduce reliance on every single application code path behaving perfectly.

## 68. Test Case 8: Authorized Cross-Tenant Administration

An admin endpoint needs to aggregate two tenants:

- Regular Beta user cannot request Alpha's list.
- Authorized admin creates separate Sessions.
- Resulting DTOs carry tenant labels so IDs are never confused.
- Audit log records who read cross-tenant data.
- Managed entities from Alpha are never held in Beta's Session.
- Never apply one local transaction across two databases claiming atomicity.

If tests only verify controllers reject unauthorized users while internal services allow reading any tenant, add authorization at service boundaries or stronger guards.

## 69. A Spring Service Pattern with Clear Tenant Scope

Example:

```java
@Service
public class ProductReadService {

    private final ProductRepository products;
    private final TenantAuthorization authorization;

    public ProductReadService(
            ProductRepository products,
            TenantAuthorization authorization) {
        this.products = products;
        this.authorization = authorization;
    }

    @Transactional(readOnly = true)
    public ProductView getProduct(long productId) {
        String tenantId = TenantContext.currentOrNull();
        if (tenantId == null) {
            throw new IllegalStateException("Missing tenant");
        }

        authorization.requireAccess(tenantId);

        Product product = products.findById(productId)
            .orElseThrow();

        return new ProductView(
            product.getId(),
            product.getDisplayName());
    }
}
```

This example assumes the request filter authenticated/authorized and set the tenant **before the transaction started**. Re-checking inside the service is defense in depth; if context was set late after Session creation, checking here does not fix a Session already bound to another tenant.

`ProductView`, `ProductRepository`, and `TenantAuthorization` are application-defined classes. Never treat this snippet as a complete multi-tenancy setup without resolvers, providers, schemas, and DB policies.

## 70. Common Bugs and Resolutions

| Symptom | Cause | Resolution |
|---|---|---|
| Tenant Beta sees Alpha's data | Wrong context, SQL, or cache key | Test duplicate IDs, auth, Session binding |
| Switched tenant context yet queries still read Alpha | Alpha Session already open and L1 holds entity | Close Session, open a new Session |
| After failed request, next tenant is wrong | `ThreadLocal` not cleared | `finally remove()`; test thread reuse |
| Beta connection reads Alpha schema | Schema/session settings not reset | Provider setup/cleanup and pool reuse tests |
| `@TenantId` not recognized | Hibernate version/provider unsupported | Verify runtime Hibernate version and mappings |
| Unique constraint blocks another tenant's key | Unique index missing `tenant_id` | Migrate to tenant-scoped uniqueness |
| Order links wrong tenant's Customer | FK omits `tenant_id` | Composite tenant-aware FK |
| Native report returns all tenants | SQL lacks tenant restriction | Bind trusted `tenantId` / DB RLS |
| Spring `@Cacheable` leaks data | Key uses entity ID alone | Tenant-qualified keys and invalidation |
| Query cache returns wrong tenant | Query/cache integration lacks tenant scope | Check provider/version, test identical params |
| High L2 hit ratio yet large tenant is slow | Aggregate metrics mask noisy neighbor | Track per-region/workload cohorts |
| Pool per tenant exhausts connections | Unbounded resource growth | Pool lifecycle/quotas or another architecture |
| `@Transactional` does not apply | Self-invocation or wrong proxy boundary | Invoke via Spring proxy, test transactions |
| Cross-tenant write commits only one side | Two independent local DB transactions | Outbox/Saga/XA or redesign workflow |
| Retried job runs on wrong tenant | Context not passed explicitly | Explicit tenant command, fresh retry scope |
| OSIV opens Session before tenant resolution | Misordered filters | Resolve before OSIV or disable OSIV |
| Hibernate cache works yet Redis leaks | App cache not tenant-aware | Separate key/namespace and security policy |
| New migration applied to only one schema | Missing tenant migration orchestration | Per-tenant schema versions and monitoring |

## 71. Process for Implementing Multi-Organization Data Separation

**Step 1 — Define business tenant boundaries.** Which tenant owns each resource? Is there global data? Who holds cross-tenant privileges?

**Step 2 — Choose the database model.** Shared schema, schema-per-tenant, or database-per-tenant per isolation, scale, and operational needs.

**Step 3 — Configure tenant-aware Hibernate.** Use `@TenantId` or tenant connection providers/resolvers aligned with mappings and Hibernate version.

**Step 4 — Establish trusted tenant context.** Authenticate/authorize before opening Sessions; fail closed on missing tenants.

**Step 5 — Lock down Session lifecycles.** One `Session`/`EntityManager` per tenant; never switch contexts mid-unit-of-work.

**Step 6 — Lock down transaction boundaries.** One tenant's transaction does not commit another tenant's resources by default; design workflows/compensations when needed.

**Step 7 — Protect database schemas.** Tenant-scoped unique keys, FKs, indexes, RLS, and pool/schema resets where applicable.

**Step 8 — Protect caches.** Verify L1, Hibernate L2, query cache, and Spring/custom cache keys when IDs collide across tenants.

**Step 9 — Audit every SQL path.** HQL, Criteria, bulk mutations, native SQL, JDBC, ETL, background jobs, and read models.

**Step 10 — Inject real failures.** Reused threads, pool size 1, cleanup exceptions, warm caches, cross-tenant IDs, admin permissions, partial commits.

**Step 11 — Operate.** Monitor tenant-related failures, pools, DB latency, L2/query cache churn, migrations, and reconciliation.

## 72. Tenant → Session → Transaction → Cache Boundary Diagram

```text
                    Authenticated request
                             |
                             v
                 Authorized tenant identity
                             |
                             v
                     Tenant context
                             |
                             v
                  Open Session for tenant T
                             |
          +------------------+------------------+
          |                  |                  |
          v                  v                  v
   Persistence Context  Transaction       JDBC routing
    L1: tenant T        for tenant T      tenant T schema/DB
          |                  |                  |
          +------------------+------------------+
                             |
                             v
                    Hibernate ORM SQL
                             |
                  +----------+-----------+
                  |                      |
                  v                      v
             L2 entity cache        Query cache
            tenant-aware key      tenant-aware context
                  |                      |
                  +----------+-----------+
                             |
                             v
                        DB query
                             |
                             v
                   Commit or rollback T
                             |
                             v
                Close Session, clear context
```

L1/L2/query cache branches illustrate boundaries; actual lookup order varies by operation, query type, and Hibernate version. Do not treat the diagram as a strict SQL execution order.

## 73. Short Checklist for Multi-Tenant Code Reviews

When reviewing a repository or service, ask:

1. Where does `tenantId` come from, and who verifies the user has permission?
2. Is `tenantId` set **before** the transaction/Session opens?
3. Does code alter `TenantContext` mid-transaction or pass Sessions across threads?
4. Do native SQL/bulk statements carry proper tenant restrictions?
5. Do any associations/FKs permit cross-tenant ID collisions?
6. Do unique constraints enforce the right uniqueness scope?
7. Do cache keys include the tenant across all custom/Spring caches?
8. Does cache invalidation use the same tenant scope as cache puts/reads?
9. Does the connection pool reset schema/session variables even on exceptions?
10. Do jobs, retries, and outbox consumers carry explicit tenant contexts?
11. Are there tests with colliding IDs and colliding query parameters across two tenants?
12. Are cross-tenant admin workflows, partial commits, and migrations planned?

Without clear answers to these questions, a passing CRUD test for one tenant is not sufficient proof of multi-tenancy isolation.

## 74. Summary

In Hibernate applications serving **multiple organizations**, data boundaries must span from authorization all the way to persistence:

- **Session/persistence context:** each Session opens for one authenticated tenant and keeps a stable tenant identity throughout the unit of work. Never mutate `ThreadLocal` to "switch tenants" on a live Session. L1 cache is the Session's identity map and can retain old-tenant entities.
- **Transaction:** `@Transactional` coordinates resources of the configured transaction manager only. Two tenants on separate databases/connections do not share an atomic transaction automatically; cross-tenant workflows need idempotency, retries, outbox/Saga, or true distributed transactions where appropriate.
- **Cache:** Hibernate L2/query caches in supported multi-tenancy must use tenant-aware contexts/keys; Spring Cache and hand-rolled caches need dedicated tenant-qualified keys and invalidation. Identical entity IDs or query parameters must never cause Alpha to receive Beta's data.

Shared schemas require tenant discriminators, composite constraints, and proper SQL predicates. Schema-per-tenant and database-per-tenant require accurate connection routing and pooled-connection state cleanup. Across all three models, native SQL, bulk mutations, background jobs, and admin access must be tested independently.

**Core rule:** tenant is part of identity and access scope, never an optional variable to flip mid-flight. Session, transaction, and cache separation succeeds only when **identical IDs, identical queries, shared pools, and shared cache backends still cannot mix data between two organizations**, even during errors, retries, or rapid consecutive tenant switches.

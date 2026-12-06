# `@TenantId` in Discriminator-Based Multi-Organization Models

A SaaS application may serve hundreds of organizations (**tenants**) on the same Java and Hibernate system. Organization A and Organization B share the same codebase and the same "Orders" screen, yet **must never view, modify, or link each other's data**.

For example, two organizations share a data table:

| tenant_id | id | order_number | amount |
| --- | ---: | --- | ---: |
| `alpha` | 101 | `SO-001` | 250.00 |
| `beta` | 102 | `SO-001` | 400.00 |
| `alpha` | 103 | `SO-002` | 125.00 |

For a user belonging to `alpha`, the order-listing API must return only rows 101 and 103. Even if the user manually changes the URL to `/orders/102`, the system must never return `beta`'s order.

In a multi-tenant model with **shared tables and a discriminator column** (*shared schema / discriminator-based multitenancy*), Hibernate provides the `org.hibernate.annotations.TenantId` annotation. This annotation identifies the property storing the tenant identifier so Hibernate handles **assigning the tenant ID on persist** and **restricting data to the Session's tenant** across supported ORM operations.

```java
@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @TenantId
    @Column(name = "tenant_id", nullable = false)
    private String tenantId;

    @Column(name = "order_number", nullable = false)
    private String orderNumber;

    protected PurchaseOrder() {}

    public String getTenantId() {
        return tenantId;
    }
}
```

With an `alpha` Session, Hibernate scopes queries to `alpha` and populates the tenant ID for new entities. However, **`@TenantId` is not an all-powerful security mechanism**: hand-written SQL, JDBC, jobs outside ORM, tenant identity control, foreign key constraints, and custom application caches can still leak data if poorly designed.

This lesson belongs to the **Multi-Tenancy** chapter, focusing on `@TenantId` semantics, binding tenants to Sessions, entity mapping and database constraints, paths not filtered automatically, and security, testing, and operations strategies in multi-tenant systems.

> **Version scope:** `@TenantId` appeared in Hibernate ORM 6.0. Primary examples use Hibernate 6.x, Jakarta Persistence (`jakarta.persistence`), and modern Java. Hibernate 7.x adds/documents cases such as tenant-root and composite identifiers in greater detail; HQL `INSERT`/`UPDATE` behavior and custom SQL handling must be checked against the **User Guide for your running version**. Hibernate 5.x lacks `@TenantId` under this modern SPI and typically uses filters or other approaches.

---

## 1. A Tenant Is a Data Partitioning Unit, Not Necessarily a User

A **tenant** can be:

- A company subscribing to the system.
- A school or branch with an independent data space.
- A customer organization with hundreds of employees.
- A workspace/project if the architecture defines the project as the data ownership boundary.
- An accounting/legal entity with its own governance policies.

A **user** is an authenticated principal; a user can belong to one or more tenants.

Example:

```text
User u-42
  Membership:
    - alpha / role=ADMIN
    - beta  / role=VIEWER

Current request:
  activeTenant=beta
  action=GET /orders
```

The Session's tenant must be the **selected and authorized tenant** of the current request, never implicitly the user ID. Even an admin of tenant `alpha` has no automatic permission to access tenant `beta`.

### Tenant Isolation and Authorization Are Two Separate Layers

- **Isolation:** view only data belonging to the active tenant.
- **Authorization:** within that tenant, whether the user has permission to view/edit a specific object.

`@TenantId` supports the **isolation** layer across supported ORM operations. It does not replace role-based permissions, ownership checks, approval workflows, or rules like "only the creator may edit."

## 2. Three Main Multi-Tenancy Models

Hibernate describes three common data separation approaches.

| Model | Data per tenant | How ORM selects tenant | `@TenantId` |
| --- | --- | --- | --- |
| **Database per tenant** | One database per tenant | Connection/`DataSource` per tenant | Not the core mechanism |
| **Schema per tenant** | Separate schema per tenant | Connection/schema mapping | Not the core mechanism |
| **Shared schema / discriminator** | Shared tables; each row has `tenant_id` | Session tenant + `@TenantId` mapping | **Direct target** |

### 2.1. Separate Database

```text
Database alpha                 Database beta
  purchase_orders               purchase_orders
  customers                     customers
  invoices                      invoices
```

The application must choose the right connection for the tenant; `MultiTenantConnectionProvider` and `DataSource` mapping tools depending on Hibernate version may participate.

Advantage: clear physical database boundary. Trade-off: provisioning, migrations, backups, and per-tenant pool management are more complex.

### 2.2. Separate Schema

```text
One database
  schema alpha.purchase_orders
  schema beta.purchase_orders
```

ORM must pick the right schema or connection. Depending on Hibernate version, `MultiTenantConnectionProvider` and schema mapping APIs are available. Connection state must be properly reset when returned to the pool.

### 2.3. Shared Tables

```text
One database / one schema

purchase_orders
  id | tenant_id | order_number | amount
 101 | alpha     | SO-001       | 250
 102 | beta      | SO-001       | 400
 103 | alpha     | SO-002       | 125
```

Hibernate can attach tenant predicates to ORM operations on entities carrying `@TenantId`. Applications typically share one `DataSource`; `MultiTenantConnectionProvider` is not needed solely for column-based filtering.

**Common mistake:** adding `@TenantId` to an entity and assuming Hibernate automatically creates separate databases or schemas per tenant. This annotation targets **in-table data partitioning**.

## 3. `@TenantId` Is a Hibernate-Specific Annotation

```java
import org.hibernate.annotations.TenantId;
```

It is not part of standard Jakarta Persistence. Another persistence provider is not obligated to understand this annotation.

In Hibernate ORM 6+, basic usage:

```java
@Entity
public class TenantDocument {

    @Id
    private Long id;

    @TenantId
    private String tenantId;

    private String title;

    protected TenantDocument() {}
}
```

Hibernate treats `tenantId` as a discriminator owned by the Session's tenant context.

Key guarantees:

1. When an entity is persisted through ORM, Hibernate assigns the tenant ID from the Session.
2. When querying/loading an entity belonging to a tenant-partitioned mapping, Hibernate uses the Session's tenant to restrict data via supported ORM mechanisms.
3. The tenant is bound to the **Session**, not an arbitrary per-query parameter.
4. `@TenantId` does not automatically govern every SQL statement executed over the same JDBC connection.
5. A tenant field is generated/controlled by Hibernate; business code should not use setters to transfer row ownership to another tenant.

Hibernate 7.x Javadocs also document differing semantics for non-ID tenant fields versus tenant fields inside composite identifiers. Check your exact ORM version when using those cases.

## 4. Sample Entity Model: Customer and Purchase Order

Let us use two simple entities.

### 4.1. `Customer`

```java
package com.example.saas.domain;

import jakarta.persistence.*;
import org.hibernate.annotations.TenantId;

@Entity
@Table(name = "customers")
public class Customer {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @TenantId
    @Column(name = "tenant_id", nullable = false)
    private String tenantId;

    @Column(nullable = false)
    private String name;

    @Column(nullable = false)
    private String email;

    protected Customer() {}

    public Customer(String name, String email) {
        this.name = name;
        this.email = email;
    }

    public Long getId() { return id; }
    public String getTenantId() { return tenantId; }
    public String getName() { return name; }
    public String getEmail() { return email; }
}
```

### 4.2. `PurchaseOrder`

```java
package com.example.saas.domain;

import jakarta.persistence.*;
import org.hibernate.annotations.TenantId;

import java.math.BigDecimal;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @TenantId
    @Column(name = "tenant_id", nullable = false)
    private String tenantId;

    @Column(name = "order_number", nullable = false)
    private String orderNumber;

    @Column(nullable = false, precision = 19, scale = 2)
    private BigDecimal amount;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    protected PurchaseOrder() {}

    public PurchaseOrder(
            String orderNumber,
            BigDecimal amount,
            Customer customer) {
        this.orderNumber = orderNumber;
        this.amount = amount;
        this.customer = customer;
    }

    public Long getId() { return id; }
    public String getTenantId() { return tenantId; }
    public String getOrderNumber() { return orderNumber; }
    public BigDecimal getAmount() { return amount; }
    public Customer getCustomer() { return customer; }
}
```

**Note:** the `@ManyToOne` mapping above only shows how ORM expresses the association. To prevent an `alpha` order from pointing to a `beta` Customer even when data is written via native SQL/ETL, we will need **tenant-scoped composite foreign keys in the database**, covered later.

## 5. Tenant ID Is Assigned on Persist

A Session created for tenant `alpha`:

```java
try (Session session = sessionFactory
        .withOptions()
        .tenantIdentifier("alpha")
        .openSession()) {

    Transaction tx = session.beginTransaction();

    Customer customer = new Customer(
        "Alpha Company",
        "info@alpha.example"
    );

    session.persist(customer);
    session.flush();

    System.out.println(customer.getTenantId()); // alpha

    tx.commit();
}
```

Hibernate reads the Session's tenant identifier and assigns it to the mapped `@TenantId` property when the entity becomes persistent.

Illustrative SQL:

```sql
INSERT INTO customers (
    id,
    tenant_id,
    name,
    email
) VALUES (
    ?, 'alpha', ?, ?
);
```

Actual SQL may use bind parameters, generate IDs via sequence/identity, and order columns differently; do not treat the illustrative output as a fixed SQL contract.

### Do Not Copy `tenantId` from Request DTOs into Entities

Avoid:

```java
@PostMapping("/customers")
public void create(@RequestBody CreateCustomerRequest req) {
    Customer customer = new Customer();
    customer.setTenantId(req.tenantId()); // Bad practice.
    repository.save(customer);
}
```

Reasons:

- Clients can spoof `tenantId="beta"`.
- Hibernate already gets the tenant from the Session.
- May cause mismatches or exceptions depending on mapping/ORM version.
- APIs should never grant row ownership selection via a body field.

Use only a tenant from a **security-validated application context**. For non-identifier `@TenantId`, newer Hibernate docs state that manually assigned values mismatching the Session tenant are rejected for regular tenants; never rely on this instead of server-side authorization.

## 6. HQL/JPQL Queries Are Scoped by Tenant

The application writes:

```java
List<PurchaseOrder> orders = em.createQuery(
        """
        select o
        from PurchaseOrder o
        where o.amount >= :minAmount
        order by o.id
        """,
        PurchaseOrder.class
    )
    .setParameter("minAmount", new BigDecimal("100.00"))
    .getResultList();
```

In an `alpha` tenant Session, Hibernate applies tenant discrimination to the mapped query. Conceptually the SQL looks like:

```sql
SELECT o.*
FROM purchase_orders o
WHERE o.tenant_id = ?
  AND o.amount >= ?
ORDER BY o.id;
```

With the tenant parameter = `alpha`, `beta`'s two rows do not appear in the mapped entity result set.

### No Need to Pass Tenant into Every Repository Query

When using ORM multi-tenancy properly:

```java
List<PurchaseOrder> findByOrderNumber(String orderNumber);
```

still runs within the Session's tenant scope. That is a major advantage over risking forgetting `tenantId` in every repository method.

However, **not all SQL the application sends passes through mapped query paths**. Native queries, stored procedures, and JDBC are critical exceptions.

## 7. `EntityManager.find` Must Also Be Tested per Tenant

With tenant `alpha`:

```java
PurchaseOrder order =
    entityManager.find(PurchaseOrder.class, orderId);
```

For an entity with `@TenantId`, Hibernate supports tenant-aware identifier loading. If `orderId` belongs to another tenant, the caller must not read that entity via `alpha`'s Session under the multi-tenancy contract.

At the API level, returning 404 or an error with an anti-enumeration policy is usually better than disclosing "this ID exists but belongs to tenant `beta`."

### A Tenant Predicate Alone Does Not Prove User Permission

If an Order belongs to `alpha` yet only the project owner may view it, `@TenantId` is not enough. The service must still enforce authorization:

```java
@Transactional(readOnly = true)
public OrderDto getOrder(Long id, Principal actor) {
    PurchaseOrder order = repository.findById(id)
        .orElseThrow(NotFoundException::new);

    orderPolicy.requireCanView(actor, order);

    return toDto(order);
}
```

`orderPolicy` is an illustrative domain/application authorization component, not a Hibernate API.

## 8. Tenant Binds to the Session, Not Switching Between Two Queries

This can be illustrated as:

```text
Session S1:
  tenant = alpha
  query A -> alpha's rows
  query B -> alpha's rows

Session S2:
  tenant = beta
  query A -> beta's rows
```

**Never open a Session for tenant `alpha` and then change a thread-local to `beta` to query `beta`.**

```java
TenantContext.set("alpha");

EntityManager em = createEntityManagerSomehow();

TenantContext.set("beta");

// Does not mean em now serves beta.
```

Hibernate selects the tenant when the `Session`/`EntityManager` opens. Changing an application context or calling `entityManager.clear()` only clears persistence-context managed state—it **does not retarget the Session to a new tenant**.

### Always Open a Fresh Persistence Context When Switching Tenants

In a workflow authorized to read two tenants:

1. Explicitly authorize each tenant.
2. End the current transaction/Session.
3. Create a new transaction/Session for the second tenant.
4. Never reuse managed entities across the two scopes.
5. Never retain lazy proxies/collections from the old Session.

Never build a default "admin cross-tenant transaction" by flipping a global variable between repository calls.

## 9. Supplying the Tenant Directly When Opening a Hibernate Session

This is the clearest approach in standalone examples:

```java
import org.hibernate.Session;
import org.hibernate.Transaction;

public void createFor(
        SessionFactory sessionFactory,
        String tenant) {

    try (Session session = sessionFactory
            .withOptions()
            .tenantIdentifier(tenant)
            .openSession()) {

        Transaction tx = session.beginTransaction();

        try {
            session.persist(new Customer(
                "New Customer",
                "demo@example.test"
            ));

            tx.commit();
        } catch (RuntimeException ex) {
            if (tx.isActive()) {
                tx.rollback();
            }
            throw ex;
        }
    }
}
```

Assumes `createFor` is called only after the tenant string has been validated/authorized. Never pass an HTTP query parameter straight into `tenantIdentifier(...)`.

### Getting the Current Tenant from a Session

Depending on Hibernate version, `Session` offers an API such as:

```java
String tenant = session.getTenantIdentifier();
```

Modern Hibernate releases also offer typed tenant identifier accessors. Do not use a `tenantId` extracted from the request as a substitute for checking which tenant is actually bound to the Session.

## 10. Using Jakarta `EntityManager` with the Hibernate Tenant Hint

Hibernate introduces a hint to select the tenant when creating an `EntityManager`:

```java
import org.hibernate.jpa.HibernateHints;

EntityManager em =
    entityManagerFactory.createEntityManager(
        Map.of(
            HibernateHints.HINT_TENANT_ID,
            "alpha"
        )
    );

try {
    em.getTransaction().begin();

    // Entity operations on tenant alpha.
    List<Customer> customers =
        em.createQuery(
            "from Customer c order by c.id",
            Customer.class
        ).getResultList();

    em.getTransaction().commit();
} finally {
    em.close();
}
```

This example uses resource-local transactions. With Spring/JTA, the container/transaction manager typically manages the `EntityManager` and transactions; do not call `getTransaction().begin()` manually on a container-managed `EntityManager`.

`HibernateHints.HINT_TENANT_ID` is **Hibernate-specific**: it is not a portable standard that all JPA providers must support.

## 11. `CurrentTenantIdentifierResolver`

In Spring/SaaS applications, services rarely open Sessions manually. Hibernate provides:

```java
org.hibernate.context.spi.CurrentTenantIdentifierResolver<T>
```

Implement it to return the application context's tenant:

```java
import org.hibernate.context.spi
    .CurrentTenantIdentifierResolver;

public final class SecurityTenantResolver
        implements CurrentTenantIdentifierResolver<String> {

    private final TenantContextProvider contextProvider;

    public SecurityTenantResolver(
            TenantContextProvider contextProvider) {
        this.contextProvider = contextProvider;
    }

    @Override
    public String resolveCurrentTenantIdentifier() {
        return contextProvider.requireValidatedTenant();
    }

    @Override
    public boolean validateExistingCurrentSessions() {
        return true;
    }
}
```

`TenantContextProvider` is an application-implemented abstraction that retrieves a tenant **already verified via authentication/membership**, not a Hibernate class.

### `validateExistingCurrentSessions()`

When returning `true`, Hibernate can verify whether an existing **current Session**'s tenant identifier matches the resolver in supported current-session mechanisms. Hibernate docs note this check ties into current-session context rather than acting as a rule that blocks every `ThreadLocal` mutation in every integration.

Do not use this flag as a substitute for proper context lifecycles.

### Never Return a Default Tenant for Unauthenticated Requests

Risky example:

```java
return tenant == null ? "alpha" : tenant;
```

If a tenant is missing due to a security filter bug, requests could silently land in tenant `alpha`. A safer policy is to **fail closed** when a request requires a tenant but context is missing:

```java
String tenant = context.requireValidatedTenant();
if (tenant == null || tenant.isBlank()) {
    throw new IllegalStateException("Missing tenant");
}
return tenant;
```

Public tenantless operations or migrations/background jobs must use dedicated, explicitly designed execution paths rather than hitchhiking on an arbitrary production tenant.

## 12. Configuring the Resolver in Hibernate

Common property name:

```properties
hibernate.tenant_identifier_resolver
```

An instance can be registered via bootstrap APIs or framework integration.

With Spring Boot and Spring Data JPA, a common approach is:

```java
import org.springframework.boot.autoconfigure.orm.jpa
    .HibernatePropertiesCustomizer;

@Bean
HibernatePropertiesCustomizer tenantResolverCustomizer(
        SecurityTenantResolver resolver) {

    return properties -> properties.put(
        "hibernate.tenant_identifier_resolver",
        resolver
    );
}
```

For this pattern to run, the resolver must be created as a Spring bean alongside `TenantContextProvider` and Spring Boot must manage Hibernate bootstrapping. Avoid forcing this exact snippet onto newer/older Spring Boot versions that have different integration contracts.

You can use the constant:

```java
org.hibernate.cfg.MultiTenancySettings
    .MULTI_TENANT_IDENTIFIER_RESOLVER
```

in Hibernate versions that define it, instead of memorizing the string key.

### Configuring a Resolver Does Not Grant Users Permission to Pick Any Tenant

The resolver identifies the active tenant for the Session. It is not an access-control service. Authenticated requests must pass membership/authorization checks before the resolver is called.

## 13. Establishing Tenant at the HTTP Security Boundary

A sound flow:

```mermaid
sequenceDiagram
    participant U as API Client
    participant G as Auth / Tenant filter
    participant S as Service
    participant H as Hibernate
    participant DB as Database
    U->>G: GET /orders (tenant=alpha)
    G->>G: Authenticate user and verify alpha membership
    G->>S: Call service with validated tenant context
    S->>H: Open Session/transaction for tenant alpha
    H->>DB: SELECT ... WHERE tenant_id=alpha
    DB-->>H: Alpha rows only
    H-->>S: Entities / DTO
    S-->>U: Authorized data
```

**The tenant filter must establish context before the transaction/`EntityManager` opens.**

In Spring, a `@Transactional` method can trigger Session creation before business code runs. Setting the active tenant **inside** that method is usually already too late.

### Tenant Header Is a Selection Hint, Not Proof of Permission

Request:

```http
GET /api/orders
X-Tenant-Id: beta
Authorization: Bearer ...
```

The server must authenticate the principal and check permissions on `beta`. Never trust that sending a valid-looking header grants access.

For apps using per-tenant hosts/subdomains, also validate the tenant-domain mapping; never trust an unverified `Host` or forwarded header from an untrusted proxy.

## 14. Context Propagation and `ThreadLocal`

A `ThreadLocal`-based design:

```java
public final class TenantContext {

    private static final ThreadLocal<String> CURRENT =
        new ThreadLocal<>();

    private TenantContext() {}

    public static void set(String tenant) {
        CURRENT.set(tenant);
    }

    public static String require() {
        String tenant = CURRENT.get();

        if (tenant == null || tenant.isBlank()) {
            throw new IllegalStateException(
                "No validated tenant context"
            );
        }

        return tenant;
    }

    public static void clear() {
        CURRENT.remove();
    }
}
```

When used in a servlet filter, ensure the context is set **after auth** and cleared with `finally`:

```java
try {
    TenantContext.set(validatedTenant);
    filterChain.doFilter(request, response);
} finally {
    TenantContext.clear();
}
```

**This is only a technical skeleton**, not a complete security filter. In real applications using Spring Security or another framework, prefer controlled context abstractions aligned with the request lifecycle.

### Why Must `remove()` Be Called?

Thread pools reuse threads. If `alpha` remains in `ThreadLocal` when a `beta` request runs on the same thread, the subsequent request can pick up the wrong tenant.

### Async/Reactive

`ThreadLocal` does not automatically propagate across:

- `CompletableFuture`.
- `@Async`.
- Schedulers/background workers.
- Kafka/message consumers.
- Reactive pipelines switching threads.

For async work, each task needs its tenant context **passed via authenticated work metadata**, established before opening a Session, and cleaned up at the end of the task. For reactive stacks, use appropriate context propagation instead of relying on plain `ThreadLocal`.

## 15. Transaction Boundaries and Tenant Context

A service:

```java
@Service
public class OrderService {

    private final PurchaseOrderRepository repository;

    public OrderService(PurchaseOrderRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    public List<OrderDto> list() {
        return repository.findAll()
            .stream()
            .map(this::toDto)
            .toList();
    }

    // toDto illustrates mapping loaded data.
}
```

Once the resolver is configured and context holds a valid tenant before the method call, the Session serves the transaction for that tenant.

Points to understand:

- `@Transactional` does not pick a tenant from HTTP headers.
- A transactional service does not replace membership authorization.
- Nested service calls normally share the persistence context/transaction; never switch tenants mid-way.
- `REQUIRES_NEW` starts a new transaction, yet does not automatically enable safe tenant switching if context/Session lifecycle is mishandled.
- Do not open multiple Sessions for different tenants in the same flow without a clear transaction/reconciliation policy.

### When a Batch Job Needs to Process Multiple Tenants

Place the loop at the **boundary outside** transactions:

```java
for (String authorizedTenant : tenantCatalog.activeTenants()) {
    tenantJobRunner.runForTenant(authorizedTenant);
}
```

Inside `runForTenant`, set the tenant before calling the `@Transactional` bean, then clear the context after the transaction ends. Never wrap 100 tenants in one big transaction while changing the resolver variable.

## 16. Repository Queries Need Not Accept Tenant as an Explicit Parameter

With Spring Data JPA:

```java
public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    List<PurchaseOrder> findByOrderNumber(String number);
}
```

When the Hibernate Session is properly configured for tenant `alpha`, mapped ORM queries apply tenant discrimination per configuration.

A design benefit:

```java
repository.findByOrderNumber("SO-001");
```

does not require:

```java
repository.findByOrderNumberAndTenantId(
    "SO-001",
    request.getParameter("tenant")
);
```

However, for auditability in high-risk systems, keeping `tenantId` in query/service signatures as a business constraint or audit context is acceptable—**provided user-supplied tenants are never trusted**. The Session's tenant source must still remain valid.

## 17. DTO Projection and Pagination

An order-listing API should return DTOs rather than exposing raw managed entities.

```java
public record OrderListDto(
    Long id,
    String orderNumber,
    BigDecimal amount,
    String customerName
) {}
```

Query:

```java
@Query("""
    select new com.example.saas.api.OrderListDto(
        o.id, o.orderNumber, o.amount, c.name
    )
    from PurchaseOrder o
    join o.customer c
    where o.amount >= :minimum
    order by o.id
    """)
Page<OrderListDto> listForCurrentTenant(
    @Param("minimum") BigDecimal minimum,
    Pageable pageable
);
```

Inside a tenant-aware Session, mapped entities `PurchaseOrder` and `Customer` must be filtered per tenant according to your Hibernate version's semantics.

Ensure:

- Tenant context is established before the repository call.
- `Page`'s count query is also scoped by tenant.
- Sort fields are allowlisted and page size is bounded.
- DTOs never carry entities/proxies from another tenant.
- ORM query projections are not confused with native SQL projections.

### Why Are DTOs Still Valuable?

`@TenantId` handles ORM data partitioning, while DTOs help:

- Avoid exposing internal fields like `tenantId` unnecessarily.
- Avoid lazy-loading associations outside transactions.
- Prevent N+1 issues via targeted projections.
- Control which fields a user/role may see.
- Maintain stable API contracts when DB mappings evolve.

`@TenantId` and DTOs solve different problems and should be combined.

## 18. Global Primary Keys: `id` Need Not Collide Across Tenants

With the mapping:

```java
@Id
@GeneratedValue(strategy = GenerationType.SEQUENCE)
private Long id;

@TenantId
private String tenantId;
```

`tenantId` **does not automatically become part of the `PRIMARY KEY`**. The database PK is usually `id`, so IDs must be unique **across the entire table**.

DDL example:

```sql
CREATE TABLE customers (
    id BIGINT PRIMARY KEY,
    tenant_id VARCHAR(64) NOT NULL,
    name VARCHAR(255) NOT NULL
);
```

Two rows:

```text
alpha, id=1
beta,  id=1
```

**cannot** coexist under `PRIMARY KEY(id)`. ORM filtering on `tenant_id` does not alter physical database uniqueness rules.

### Why Are Global IDs Often Simpler?

- Standard repository `findById(Long)` fits naturally.
- Foreign keys use a single `id` column simply.
- Entity equality/identity is simpler than composite identifiers.
- Shared sequence/identity generators can issue unique IDs.

Still, **tenant-scoped relationships and business uniqueness** must be protected with proper constraints.

## 19. Business Keys Usually Need Uniqueness Only Within Each Tenant

The same order number `SO-001` can appear in two tenants.

Wrong:

```sql
UNIQUE (order_number)
```

on a shared-schema table, because tenant `beta` would be blocked from using a number already taken by `alpha`.

Better when the business contract is "order number unique per tenant":

```sql
CONSTRAINT uk_order_number_per_tenant
    UNIQUE (tenant_id, order_number)
```

Similarly:

- `UNIQUE(tenant_id, email)` if email need only be unique per tenant.
- `UNIQUE(tenant_id, sku)` for products.
- `UNIQUE(tenant_id, reference_code)` for order/voucher codes.
- `UNIQUE(tenant_id, external_system, external_id)` if external keys are partitioned per organization.

### Do Not Enforce Global Uniqueness When the Domain Wants Per-Tenant Uniqueness

An API may allow the same project name or order number across different organizations. The wrong constraint both breaks functionality and inadvertently reveals that a value is already taken in another tenant.

## 20. Foreign Keys Must Prevent Cross-Tenant Links

Invalid data example:

```text
customers
  id=10, tenant_id=beta

purchase_orders
  id=101, tenant_id=alpha, customer_id=10
```

If the database only has:

```sql
FOREIGN KEY (customer_id)
    REFERENCES customers(id)
```

then an `alpha` Order row can point to a `beta` Customer—valid by PK, yet **invalid by tenant ownership**.

Hibernate may apply tenant predicates in ORM operations, yet the database should still prevent invalid links created via native SQL, external writers, or application bugs.

### Composite Foreign Key Design

Suppose `Customer` has global PK `id`. Add a unique constraint:

```sql
ALTER TABLE customers
    ADD CONSTRAINT uk_customers_tenant_id
    UNIQUE (tenant_id, id);
```

Order table:

```sql
CREATE TABLE purchase_orders (
    id BIGINT PRIMARY KEY,
    tenant_id VARCHAR(64) NOT NULL,
    customer_id BIGINT NOT NULL,
    order_number VARCHAR(64) NOT NULL,
    amount DECIMAL(19,2) NOT NULL,

    CONSTRAINT fk_order_customer_same_tenant
        FOREIGN KEY (tenant_id, customer_id)
        REFERENCES customers(tenant_id, id),

    CONSTRAINT uk_order_number_per_tenant
        UNIQUE (tenant_id, order_number)
);
```

With this constraint, an `alpha` Order cannot reference a `beta` Customer.

### Corresponding Hibernate Mapping Must Avoid Duplicate Column Writes

When an entity already maps `tenant_id` via `@TenantId`, an association sharing that column in a composite join must configure consistent insert/update ownership:

```java
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumns({
    @JoinColumn(
        name = "customer_id",
        referencedColumnName = "id"
    ),
    @JoinColumn(
        name = "tenant_id",
        referencedColumnName = "tenant_id",
        insertable = false,
        updatable = false
    )
})
private Customer customer;
```

This example illustrates mapping structure only; verify mapping metadata, column names, and DDL against your running ORM version and dialect. Real systems should integration-test that Hibernate-generated joins align with the composite FK constraint.

### This Is Defense in Depth

- ORM scopes queries.
- DB composite FKs protect relationship integrity.
- Authorization protects operation permissions.
- RLS (if used) protects database-role access.

No single layer suffices to replace all the others.

## 21. Local IDs with Composite Primary Keys

Some systems want IDs allocated **within each tenant**:

```text
alpha, invoice_id=1
beta,  invoice_id=1
```

Here a global `@Id Long id` does not fit. One option is a composite identifier `(tenant_id, id)`.

Hibernate 7.x Javadocs describe `@TenantId` participating as part of a composite key when the field is also annotated with `@Id`.

Declaration example:

```java
import jakarta.persistence.*;
import org.hibernate.annotations.TenantId;

@Entity
@IdClass(LocalInvoiceKey.class)
@Table(name = "local_invoices")
public class LocalInvoice {

    @Id
    private Long localId;

    @Id
    @TenantId
    @Column(name = "tenant_id")
    private String tenantId;

    @Column(nullable = false)
    private String title;

    protected LocalInvoice() {}

    public LocalInvoice(Long localId, String title) {
        this.localId = localId;
        this.title = title;
    }
}
```

ID class:

```java
import java.io.Serializable;
import java.util.Objects;

public class LocalInvoiceKey implements Serializable {

    private Long localId;
    private String tenantId;

    public LocalInvoiceKey() {}

    public LocalInvoiceKey(
            Long localId,
            String tenantId) {
        this.localId = localId;
        this.tenantId = tenantId;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof LocalInvoiceKey key)) return false;

        return Objects.equals(localId, key.localId)
            && Objects.equals(tenantId, key.tenantId);
    }

    @Override
    public int hashCode() {
        return Objects.hash(localId, tenantId);
    }
}
```

Corresponding DDL:

```sql
CREATE TABLE local_invoices (
    tenant_id VARCHAR(64) NOT NULL,
    local_id BIGINT NOT NULL,
    title VARCHAR(255) NOT NULL,
    PRIMARY KEY (tenant_id, local_id)
);
```

### When the Tenant Field Is Part of `@Id`

Modern Hibernate versions document generation behavior for `@Id @TenantId` differently from regular tenant fields: the tenant component in a composite identifier may be assigned from the Session on insert; do not assume an application-supplied value is retained or rejected identically to non-ID fields.

This is an **advanced, version-dependent case**. Let Hibernate populate the tenant component, implement the ID class accurately, and test persist/find/merge across multiple tenants. Do not rely on standard JPA supporting `@TenantId` natively.

### Per-Tenant Allocated IDs Need a Proper Allocator

If `localId` runs 1..N per tenant, you need an allocator/sequence guaranteeing per-tenant uniqueness—never `SELECT MAX(local_id)+1` without locking. A shared-table database with a composite PK must pick an ID strategy compatible with concurrency and indexing.

## 22. Comparing Global IDs and Composite IDs

| Criterion | Global surrogate ID | Composite `(tenant_id, local_id)` |
| --- | --- | --- |
| Primary key | `id` | `tenant_id, local_id` |
| Can local IDs repeat across tenants? | No, if `id` is PK | Yes |
| API path | `/orders/101` | Possibly `/tenants/alpha/orders/101`, still requires authorization |
| Foreign key | Usually simpler | Must carry tenant component |
| Tenant integrity | Needs extra composite FK/constraints | PK carries tenant scope; associations still must match |
| Index/SQL | Narrower keys | Wider composite keys |
| ORM mapping | Simple | `@IdClass`/`@EmbeddedId`, trickier equality |
| Merge/identity | By global ID | By tenant + local ID pair |

Neither option is universally optimal. If local ID reuse is unnecessary, global surrogates generally reduce complexity. If the database/tenant model mandates local IDs, composite identifiers can fit.

## 23. Entity Inheritance Can Share Tenant Mapping

Many entities share `tenant_id`. You can use `@MappedSuperclass`:

```java
import jakarta.persistence.*;
import org.hibernate.annotations.TenantId;

@MappedSuperclass
public abstract class TenantOwnedEntity {

    @TenantId
    @Column(name = "tenant_id", nullable = false)
    private String tenantId;

    public String getTenantId() {
        return tenantId;
    }
}
```

Entity:

```java
@Entity
@Table(name = "products")
public class Product extends TenantOwnedEntity {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    private String sku;

    protected Product() {}
}
```

Benefits:

- Consistent tenant mapping.
- Less chance of forgetting the tenant field on new entities.
- Reduced mapping boilerplate.
- Easier common tenant-aware validation/logging.

However:

- Do not accidentally make **global reference data** entities inherit the tenant field.
- Inheritance/JPA access types must remain consistent.
- Systems needing composite IDs may not fit a simple shared mapped superclass.
- Superclass audit/entity callbacks do not replace tenant authorization.

## 24. Global Reference Entities Belong to No Tenant

For example, a `country_codes` table shared by all tenants:

```java
@Entity
@Table(name = "country_codes")
public class CountryCode {

    @Id
    private String code;

    private String displayName;
}
```

Not every entity must carry `@TenantId`. **Truly global** tables need no tenant discrimination.

Still, clarify:

- Can a tenant modify `CountryCode`?
- Is global data mixed with per-tenant overrides?
- Which tenant/role is permitted to create/edit shared references?
- Should read-only global data be separated from tenant-specific custom data?

If a single table mixes global rows (`tenant_id=NULL`) and tenant rows, plain `@TenantId` does not automatically implement "tenant rows OR global rows" semantics. Design dedicated read models/filters/global entities instead of overloading `NULL` as an implicit "special tenant."

## 25. Never Arbitrarily Reassign the Tenant of a Persisted Row

An entity belongs to tenant `alpha` from creation. Moving it to `beta` is not like renaming a Customer.

Do not do:

```java
customer.setTenantId("beta");
```

or mutate the private field via reflection to "transfer organization."

This changes an **ownership/security boundary**, affecting:

- Foreign keys and collections.
- Events/history/audits.
- External integrations.
- Cache keys.
- Tenant-scoped unique constraints.
- Data retention/consent.
- Permissions/authorization.
- Composite key identity.
- Billing/contractual boundaries.

If the domain genuinely requires transfers, design an **authorized migration/transfer workflow** with dedicated transactions, constraints, reconciliation, and auditing. Never treat tenant ID as an ordinary editable field.

## 26. `@TenantId` Does Not Replace Row-Level Security

`@TenantId` operates at the ORM layer. The database may still be accessed via:

- Plain JDBC.
- Admin SQL consoles.
- ETL.
- Reporting tools.
- Stored procedures.
- Native SQL.
- Migration jobs.
- Other applications sharing the database.

An additional layer is DBMS **row-level security** (RLS) where available. Conceptual PostgreSQL example:

```sql
ALTER TABLE purchase_orders
    ENABLE ROW LEVEL SECURITY;

CREATE POLICY order_tenant_policy
ON purchase_orders
USING (
    tenant_id = current_setting('app.tenant_id', true)
)
WITH CHECK (
    tenant_id = current_setting('app.tenant_id', true)
);
```

This SQL is **PostgreSQL-specific**. For the policy to work properly:

1. The application must set `app.tenant_id` to an authorized value on the **actual connection/transaction**.
2. Tenant variables must be reset/scoped when connections return to the pool, such as via appropriate transaction-local settings.
3. The database role must not have RLS-bypass privileges if used as a security layer.
4. Account for table-owner bypasses, `FORCE ROW LEVEL SECURITY`, and DBA privileges.
5. Test `SELECT`, `INSERT`, `UPDATE`, `DELETE`, foreign key behaviors, and schema migrations.

Hibernate `@TenantId` **does not configure RLS or set PostgreSQL session variables automatically**. When combining both layers, the application must implement proper binding and prevent users from picking arbitrary DB tenants via SQL.

---

## 27. Native SQL Is the Most Critical Boundary

Hibernate documentation emphasizes: **native SQL does not automatically receive a tenant predicate** via `@TenantId`.

Wrong:

```java
List<Object[]> rows = em.createNativeQuery(
    """
    select id, order_number
    from purchase_orders
    order by id
    """
).getResultList();
```

That query can return rows across multiple tenants if the database role allows it.

Better:

```java
List<Object[]> rows = em.createNativeQuery(
    """
    select id, order_number
    from purchase_orders
    where tenant_id = :tenantId
    order by id
    """
)
.setParameter("tenantId", validatedTenant)
.getResultList();
```

`validatedTenant` must come from a trusted tenant context, never straight from query parameters or request bodies.

### Do Not Trust Native Entity Mapping to Inject `WHERE`

```java
em.createNativeQuery(
    "select * from purchase_orders",
    PurchaseOrder.class
);
```

Mapping results to `PurchaseOrder` **does not mean Hibernate rewrites the SQL text to add `WHERE tenant_id`**. Treat native SQL as a boundary requiring independent auditing.

### Other Paths That Must Be Reviewed

- `Session.doWork(...)` and `doReturningWork(...)`.
- `JdbcTemplate`.
- Stored procedures and database functions.
- `@SQLSelect` / custom loaders.
- Custom mutation SQL (`@SQLInsert`, `@SQLUpdate`, `@SQLDelete` depending on version).
- Native bulk updates/deletes.
- Bulk imports/ETL and schedulers using JDBC.
- Database triggers and scripts.

Do not place these APIs in a "safe zone" merely because they are called from a `@Transactional` method holding a tenant Session.

## 28. Hand-Written SQL `UPDATE`/`DELETE` Must Carry a Tenant Predicate

Accidental deletion example:

```sql
DELETE FROM purchase_orders
WHERE status = 'CANCELLED';
```

If the intent is cleaning up tenant `alpha`, this statement can wipe out all tenants.

Required constraint:

```sql
DELETE FROM purchase_orders
WHERE tenant_id = :tenant_id
  AND status = 'CANCELLED';
```

Similarly:

```sql
UPDATE purchase_orders
SET amount = :amount
WHERE tenant_id = :tenant_id
  AND id = :id;
```

If a job must process multiple tenants, loop over authorized tenants with audits/metrics rather than dropping the tenant predicate arbitrarily.

### Bulk HQL/JPQL Differs from Bulk Native SQL

Modern Hibernate versions apply tenant-aware restrictions to mapped HQL/Criteria updates and deletes when using `@TenantId`. Still, bulk mutations have different semantics from entity-by-entity mutations (stale L1 cache, callbacks, versioning, Envers, cascades).

Because bulk writes are high-risk, inspect the generated SQL **on your running Hibernate version**; do not extrapolate HQL update/delete behavior to native SQL or HQL `INSERT` without testing.

### HQL `INSERT` Is a Special Case

Modern Hibernate docs note that HQL `insert ... select` and `insert ... values` do not go through the same tenant-value generation/validation as `persist(entity)`. When using these commands, provide the appropriate tenant attribute in the `INSERT` target and verify DB constraints/RLS.

Do not run:

```hql
insert into PurchaseOrder(orderNumber, amount)
select ...
```

assuming `@TenantId` automatically assigns the tenant just like `session.persist(new PurchaseOrder(...))` across all versions.

## 29. Preventing SQL Injection in Tenant Predicates

Even after the tenant ID is validated, always bind parameters:

```java
query.setParameter("tenantId", validatedTenant);
```

Never concatenate SQL:

```java
String sql =
    "select * from purchase_orders where tenant_id='" +
    requestTenant + "'";
```

For DB/schema-per-tenant, schema/table identifiers cannot be bound as normal parameters; use an allowlisted tenant → schema mapping/trusted configuration, never concatenating raw user input into SQL identifiers.

**Tenant isolation and SQL injection are two distinct security boundaries**: both must be addressed.

## 30. HQL/Criteria Queries and Associations

In mapped entity models:

```hql
select o
from PurchaseOrder o
join fetch o.customer c
where o.amount > :minimum
```

ORM queries use the metadata of Order and Customer, so Hibernate can apply tenant discrimination to the relevant entities per contract.

Still, associations need **integrity constraints**:

- If `Customer` has no tenant discriminator, it may be a shared global entity; that is a data modeling decision.
- If `Customer` has `@TenantId`, foreign keys should prevent Order from pointing to the wrong tenant.
- If raw SQL already introduced bad data, ORM queries may skip mismatched associations or behave unexpectedly; do not treat that as fixing the data.
- Bulk operations can bypass entity callbacks.

**The ORM layer filters; the database must enforce relational integrity.**

## 31. Lazy Loading After the Session Closes

`@TenantId` does not remove Hibernate's normal lazy loading rules.

```java
OrderDto dto = orderService.get(id);
```

If a controller returns a `PurchaseOrder` entity directly and a JSON serializer calls `getCustomer().getName()` after the Session closes, `LazyInitializationException` can still happen.

Solutions:

1. Fetch needed associations within the transaction.
2. Map to DTOs containing only scalars/nested DTOs.
3. Return DTOs independent of the Session.
4. Measure N+1 queries when fetching many Orders.

Do not enable Open Session in View or scatter `EAGER` everywhere just to hide errors, as that triggers queries during serialization and raises data-leak risk if tenant context is misconfigured.

## 32. L1/L2 and Query Caches Must Carry Proper Tenant Scope

### L1 — Persistence Context

A Session has its own identity map and selected tenant. Never reuse a Session across two tenants.

### L2 — Second-Level Cache

In multi-tenancy, Hibernate constructs L2 cache keys carrying tenant information so entity states from two tenants sharing an identifier do not collide when mappings support it.

However:

- Cache provider and Hibernate version must be configured properly.
- Custom cache interceptors do not automatically inherit all Hibernate semantics.
- External SQL can leave the cache stale without proper invalidation.
- Multi-tenant schema/database strategies have different cache namespaces/lifecycles.

### Query Cache

The query cache must tie to the tenant context of mapped ORM queries. Still, a query cache hit does not replace authorization and does not guarantee SQL paths outside ORM invalidated the cache.

### Application/Redis Cache

Wrong:

```java
@Cacheable(cacheNames = "orders", key = "#id")
public OrderDto getOrder(Long id) {
    return repository.findById(id).map(this::toDto).orElseThrow();
}
```

If IDs are only unique per tenant or the same ID can appear across tenant databases/schemas, a key containing only ID can mix data.

Better:

```text
order:{validatedTenant}:{orderId}
```

with the tenant taken from a trusted context. If data is per-user or per-role, keys/policies also need those permission dimensions. Never place entire JWTs or raw PII into cache keys or logs.

### Warning When Session Tenant Changes

Clearing the Persistence Context does not "switch the cache key tenant"; open a new Session for the right tenant. Mutating context at the application layer while retaining an old Cache/Session can produce subtle bugs.

## 33. Indexing for Multi-Tenant Queries

Mapped queries commonly add a condition on `tenant_id`. Consider indexes leading with the tenant ID for major access patterns.

Example listing recent orders:

```sql
SELECT id, order_number, amount
FROM purchase_orders
WHERE tenant_id = ?
  AND status = ?
ORDER BY created_at DESC, id DESC
LIMIT 20;
```

Candidate index:

```sql
CREATE INDEX ix_orders_tenant_status_created
ON purchase_orders(
    tenant_id,
    status,
    created_at DESC,
    id DESC
);
```

Actual impact depends on DBMS, cardinality, distribution, and execution plans; do not create every imaginable index.

### Why Is a Tenant-Leading Index Helpful?

When a table holds millions of rows across hundreds of tenants, querying one tenant usually narrows the search space early. Still, one huge tenant behaves differently from thousands of tiny ones; benchmark on representative data.

### Unique Indexes Must Also Reflect Tenant Scope

`UNIQUE(tenant_id, order_number)` both enforces a business rule and supports tenant-scoped lookups. Avoid duplicate indexes if a unique index already covers the access pattern.

## 34. Tenant Context in Logs and Tracing

When a request fails:

```text
requestId=req-123
tenantId=alpha
principalId=user-42
operation=OrderService.list
sqlCount=3
```

Tenant context aids performance and security incident investigation.

Watch out for:

- `tenantId` comes from the validated context.
- Never log credentials, secrets, or raw authorization headers.
- Avoid using arbitrary tenant IDs as high-cardinality metric labels when tenant count is huge and monitoring policies disallow it.
- Propagate correlation IDs across async jobs.
- Audit tenant switching by privileged users.
- Never log SQL bind values containing sensitive data unconditionally in production.

### Tenant Context Differs from Transaction Context

A log line showing `tenant=alpha` does not prove the Session opened under `alpha`. Integration tests should verify both resolved tenant and SQL/result isolation.

## 35. Testing with Two Tenants Must Include Colliding Data

A minimal fixture:

```text
Tenant alpha:
  Order#101, order_number=SO-001, amount=100

Tenant beta:
  Order#102, order_number=SO-001, amount=200
```

Verify:

- In an `alpha` Session, querying `SO-001` returns only `alpha`.
- In a `beta` Session, querying `SO-001` returns only `beta`.
- `find(Order.class, 102)` from `alpha` cannot read `beta`'s Order.
- Creating an Order in an `alpha` Session auto-populates `tenant_id=alpha`.
- Native SQL queries are **not** implicitly restricted without a predicate.
- With composite FK, inserting an `alpha` Order pointing to a `beta` Customer fails.
- Repository pagination/count match the tenant.
- Aggregate `SUM`/`COUNT` queries do not sum across tenants.
- No stale cross-tenant values remain in application caches.

**A single-tenant test will fail to catch many critical bugs.**

## 36. Testing That Tenant Context Does Not Leak Across Thread Pools

A test targeting `ThreadLocal` leaks:

```text
Thread worker-1:
  Request A -> tenant alpha -> success
  finally clear tenant context

Thread worker-1 reused:
  Request B -> tenant beta -> success
  Query must return only beta
```

Also test:

- Requests throwing exceptions mid-filter chain.
- Authentication failures.
- Cancelled/timed-out async tasks.
- Scheduled jobs with no HTTP request context.
- Transactions inside proxied service methods.
- Nested calls switching the active tenant (must fail or be blocked).
- Background listeners receiving messages with unauthenticated tenant IDs.

### Never Use a Resolver with a Mutable Global Variable

Test-only anti-example:

```java
class UnsafeResolver
        implements CurrentTenantIdentifierResolver<String> {

    volatile String currentTenant;

    // ...
}
```

Even though `volatile` makes updates visible across threads, it still holds **one current tenant for the whole JVM**. Concurrent requests will overwrite each other.

Use properly scoped request/security/task contexts or pass the tenant explicitly to the Session builder at authorized boundaries.

## 37. Testing Bulk HQL, Native SQL, and Custom SQL

Beyond `find` and standard queries, intentionally test:

- HQL `UPDATE`/`DELETE`.
- Criteria mutations if used.
- HQL `INSERT` (if supported by your Hibernate version).
- Native `SELECT`/`UPDATE`/`DELETE`/`INSERT`.
- `@SQLInsert`/custom loaders if used.
- Stored procedures.
- `Session.doWork`.
- `JdbcTemplate`.
- ETL/jobs.
- Database RLS if used.

### Negative Test Example with Native SQL

Do not only assert row counts returned by ORM queries.

In an isolated test environment, execute:

```sql
SELECT COUNT(*)
FROM purchase_orders;
```

via raw JDBC to demonstrate that SQL missing a predicate sees rows across multiple tenants when the DB role lacks RLS. This test serves as a reminder to review native-SQL boundaries, **not a feature to expose to users**.

Then run SQL with `tenant_id = ?` or an RLS policy and assert zero leakage.

---

## 38. Notes on Schema Migrations

When adding `@TenantId` to an existing single-tenant system, a clear migration process is required.

Initial table example:

```sql
CREATE TABLE purchase_orders (
    id BIGINT PRIMARY KEY,
    order_number VARCHAR(64) NOT NULL
);
```

Expand:

```sql
ALTER TABLE purchase_orders
ADD COLUMN tenant_id VARCHAR(64);
```

Backfill according to verified tenant ownership:

```sql
UPDATE purchase_orders
SET tenant_id = 'legacy-tenant'
WHERE tenant_id IS NULL;
```

This example is valid only if **all legacy rows genuinely belong to the same tenant**. With pre-existing multi-customer data mixed together, proper ownership mapping is required; never assign a dummy value out of convenience.

Next:

1. Validate every row has an accurate tenant.
2. Add `NOT NULL` constraints.
3. Convert business unique constraints to tenant-scoped.
4. Update foreign keys to same-tenant constraints where needed.
5. Add indexes for access patterns.
6. Deploy resolver and tenant-aware mappings.
7. Test rolling deployments and legacy writers.
8. Block or make null-safe legacy jobs that do not supply a tenant.
9. Ensure backups/replicas/reporting pipelines understand tenants.
10. Close compatibility windows only once all data and traffic are valid.

**Never enable `@TenantId` while many rows still have `tenant_id=NULL` assuming they will appear in the right tenant automatically.** The ORM filters by the current tenant; rows without valid tenant mappings can become "invisible" or trigger `INSERT` errors.

## 39. Rolling Deployments and Mixed-Version Writers

Suppose the old version does not know `tenant_id`, while the new version requires the tenant column.

While both run concurrently:

- Old app may `INSERT` rows missing a tenant.
- New app cannot see those rows.
- `NOT NULL` may break old app `INSERT`s.
- Legacy jobs may continue writing unpartitioned data.
- Old app native queries can still read all rows.

An expand–migrate–contract strategy:

1. Add nullable column and soft constraints.
2. Identify and guard legacy write paths during the rollout window.
3. Roll out compatible writers or controlled DB mechanisms.
4. Backfill and reconcile.
5. Shut down all old non-tenant-scoped writers/readers.
6. Enforce `NOT NULL`, composite FKs, and RLS/permissions if used.
7. Enable tenant-aware features for all traffic.
8. Prevent rolling back to non-tenant-safe versions.

No automatic process from a Hibernate annotation replaces this deployment architecture.

## 40. Multi-Tenant Admin and Cross-Organization Access

Support staff may need to view data across multiple tenants.

**Never** build a resolver returning a default `"all"` tenant for any user sending a special header.

Hibernate's `CurrentTenantIdentifierResolver` docs include `isRoot(tenantId)` to identify a privileged root tenant in corresponding versions. Root behavior affects visibility across partitions in shared-table mode.

When using it:

- Only privileged accounts/services may select the root tenant.
- Enforce dedicated authorization and access auditing.
- Restrict exported fields/PII.
- Never use a root Session as a convenient default for jobs.
- Do not confuse Hibernate's root tenant with a DB superuser; database RLS/permissions may still restrict access.
- Never let clients pass `"root"` and gain privileges.

An alternative is orchestrating across permitted tenants using separate Sessions—costing more round trips while preserving clear responsibility boundaries.

## 41. `@TenantId` and Hibernate Filters

Older Hibernate systems may use:

```java
@FilterDef(
    name = "tenantFilter",
    parameters = @ParamDef(
        name = "tenantId",
        type = String.class
    )
)
@Filter(
    name = "tenantFilter",
    condition = "tenant_id = :tenantId"
)
```

and enable the filter manually:

```java
session.enableFilter("tenantFilter")
    .setParameter("tenantId", validatedTenant);
```

This helps with dynamic query conditions, but carries the risk of forgetting to enable the filter on a Session, easily causing leaks.

`@TenantId` is the dedicated mechanism for discriminator multitenancy in Hibernate 6+, binding the tenant directly to the Session. You do not need to enable `@Filter` on every repository method to replicate the same predicate when `@TenantId` is used properly.

### When Should `@Filter` Still Be Used?

- Soft/business visibility rules: active records, statuses.
- Filtering rules depending on projects/permissions inside a tenant.
- Effective date ranges.
- Reading data with business conditions beyond the tenant.

Never use a filter as a replacement for authorization or RLS. On Hibernate 5 without `@TenantId`, custom tenant filters require reviewing enable/disable paths and special loading paths.

## 42. Soft Delete Is Not Tenant Partitioning

Example:

```java
@SoftDelete
@Entity
public class PurchaseOrder {
    // ...
}
```

Hibernate `@SoftDelete` supports certain soft-deletion patterns in supporting Hibernate versions, yet it answers "Has this record been soft-deleted?", not "Which organization owns it?".

Both may be needed simultaneously:

```text
tenant_id = :currentTenant
AND deleted = false
```

Never use `deleted=false` instead of a tenant filter; likewise, never use tenant isolation in place of authorization or soft-delete rules.

## 43. `@TenantId` Does Not Automatically Ensure Report Consistency

An ORM query:

```hql
select count(o), sum(o.amount)
from PurchaseOrder o
```

in a tenant-aware Session can be tenant-scoped.

However, a standalone SQL report:

```sql
SELECT COUNT(*), SUM(amount)
FROM purchase_orders;
```

can aggregate all tenants if missing filters/RLS.

Easy-to-miss paths:

- CSV exports run via `JdbcTemplate`.
- BI dashboards querying a read replica directly.
- Scheduled monthly billing.
- Search indexes built from CDC.
- Data lake imports.
- Materialized views.
- Distributed aggregate caches.
- Admin reports bypassing repositories.

Every pipeline needs **independent** tenant scoping/cross-tenant authorization, never relying on `@TenantId` placed on an entity.

## 44. Search Indexes and External Projections

If Order data is synced to Elasticsearch/OpenSearch or another search engine:

```json
{
  "id": "101",
  "tenantId": "alpha",
  "orderNumber": "SO-001"
}
```

Search queries must filter by `tenantId` (or use index-per-tenant/equivalent security mechanisms).

`@TenantId` on a JPA entity **does not automatically add filters to search queries, Kafka streams, or Redis keys**.

If a search index returns IDs across multiple tenants and the app calls `EntityManager.find` to hydrate them, Hibernate may withhold cross-tenant entities, yet raw data or hit metadata may already leak at the search layer. Filter early at the source.

## 45. Events, Outbox, and Background Jobs

An event:

```java
public record OrderCreatedEvent(
    String tenantId,
    Long orderId,
    String eventId
) {}
```

uses the tenant ID so workers know their operating scope.

However:

- The event's tenant must be signed/verified or travel via a trusted messaging path per your threat model.
- The worker must validate the sender and tenant permissions.
- Open a Session for the tenant before querying.
- Never pass Hibernate entities/proxies inside messages.
- Never rely on a leftover `ThreadLocal` from the previous message.
- Consumer idempotency keys should account for tenant scope.
- Tenants and event IDs must not over-expose data in logs/metrics.

### One Worker Processing Multiple Tenants

```text
Message alpha/order101
  -> validate envelope
  -> set tenant alpha
  -> begin transaction
  -> handle
  -> commit/rollback
  -> clear context

Message beta/order102
  -> set tenant beta
  -> new transaction
  -> handle
  -> clear
```

Never pack two tenant requests into the same transaction/persistence context merely because they arrived in the same Kafka batch.

## 46. Audit/Envers in Multi-Tenant Environments

When using Hibernate Envers on tenant-partitioned entities, history may be stored in shared audit tables. Evaluate:

- Do audit rows carry enough tenant context to authorize queries?
- Does revision metadata accurately record actor, tenant, and request ID?
- Are Envers `AuditReader` queries tenant-scoped as needed by your version/mapping?
- Does native SQL querying `*_AUD` include a tenant predicate?
- Can a user view another tenant's history by guessing an ID?
- Do backup/retention policies distinguish tenants?

Do not assume `@TenantId` on the current entity automatically gives **every audit table, history query, or third-party audit tool** equivalent isolation. Write integration tests and enforce tenant authorization at application/audit boundaries.

## 47. Do Not Blame Everything on `@TenantId`

If a user sees another tenant's data, the root cause may be:

- Tenant resolver reading an unvalidated header.
- Session opened before tenant context was set.
- Session reused after switching tenants.
- Native SQL missing `WHERE tenant_id`.
- Application cache keyed by ID without tenant.
- Search index/query omitting the tenant filter.
- DB table holding a wrong-tenant row from an external writer.
- Association lacking a composite FK.
- Report/export pipeline reading across all tenants.
- Root-tenant privilege wrongly granted.
- Missing tenant filter in an older Hibernate version.
- Temporary object cached and serialized after switching contexts.
- RLS session setting leaked across pooled connections.

`@TenantId` eliminates a common class of bugs but cannot cover every boundary by itself.

## 48. When Is Shared-Schema Unsuitable?

Shared-schema saves operational overhead for many small tenants, yet involves trade-offs:

- Hard to restore a single tenant from a shared backup.
- A bad query or index can impact all tenants.
- Requires enforcing tenant predicates across every system.
- One huge tenant causes noisy-neighbor CPU/I/O/lock contention.
- Custom retention and data residency are harder.
- DBA/admin privileges on a shared DB have wide blast radius.
- Schema migrations impact all tenants simultaneously.

With strict legal or SLA isolation requirements, database-per-tenant or schema-per-tenant may fit better. `@TenantId` is not a reason by itself to pick shared schema.

## 49. An Architectural Decision Framework

| Requirement | Shared schema + `@TenantId` | Separate schema/database |
| --- | --- | --- |
| Very many small tenants | Usually streamlined operations | Provisioning overhead |
| Legitimate cross-tenant queries/reports | Easy at DB level, must guard against abuse | Must aggregate across sources |
| Per-tenant restore | Can be hard | Usually easier to isolate |
| Database privilege isolation | Needs RLS/roles/controls | More natural per DB/schema |
| Schema updates | One shared migration | Multiple schemas/databases |
| Data residency | Needs advanced partitioning/routing | Easy physical partitioning |
| Risk of missing tenant predicate | `@TenantId` reduces risk on ORM paths | Connection routing is a separate boundary |
| SQL/JDBC outside Hibernate | Must partition manually | Still must pick the right DB/schema |

Many systems combine models: small tenants in shared schema, large or regulated tenants in dedicated databases. That requires managing both tenant → storage routing and tenant → row scoping, rather than treating them as a single uniform mechanism.

## 50. Common Mistakes

### Mistake 1: Thinking `@TenantId` Means Database-per-Tenant

Incorrect; it serves discriminator-based sharing.

**Fix:** pick the right model and connection strategy.

### Mistake 2: Reading Tenant from Request Header Without Checking Membership

Users can spoof other tenants.

**Fix:** authenticate and authorize before creating tenant context.

### Mistake 3: Setting `tenantId` Manually in the Entity Constructor

Hibernate owns the tenant value on persist.

**Fix:** construct the entity from business data and let the Session assign the tenant.

### Mistake 4: Exposing a Setter to Change the Tenant of a Persisted Row

Breaks isolation, FKs, and audits.

**Fix:** do not expose a setter; transfers require a dedicated workflow.

### Mistake 5: Tenant Resolver Returning a Hardcoded Fallback When Context Is Missing

Auth bugs become default-tenant access.

**Fix:** fail closed; handle tenantless jobs separately.

### Mistake 6: Mutating `ThreadLocal` After the Session Opens

The Session still belongs to the old tenant.

**Fix:** open a new Session for the new tenant.

### Mistake 7: Not Clearing `ThreadLocal` After Requests

Thread pools leak tenant context to the next request.

**Fix:** `try/finally` and proper context lifecycles.

### Mistake 8: Using a Mutable Global Variable as Current Tenant

Concurrent requests overwrite each other.

**Fix:** request/task-scoped context or explicit tenant Sessions.

### Mistake 9: Assuming Native SQL Is Filtered Like JPQL

Native SQL does not automatically rewrite predicates.

**Fix:** explicit `tenant_id` filters/RLS.

### Mistake 10: Bulk JDBC `DELETE` Without Tenant Restriction

Can wipe rows across all tenants.

**Fix:** mandatory tenant predicates and DB/job guardrails.

### Mistake 11: Treating HQL `INSERT` Like `persist`

May bypass tenant value generation/validation.

**Fix:** check your version and bind tenant explicitly in `INSERT` source/target.

### Mistake 12: Mapping `@TenantId` Without `NOT NULL` in the DB

External writers can insert ownerless rows.

**Fix:** backfill, then enforce `NOT NULL`.

### Mistake 13: Assuming `@TenantId` Automatically Forms a Composite PK

False unless the field is also `@Id`.

**Fix:** explicitly decide between global or composite PKs.

### Mistake 14: Composite ID with Broken `equals`/`hashCode`

Breaks entity identity, caching, and collections.

**Fix:** immutable/consistent ID class with tests.

### Mistake 15: Global Business Uniqueness Configured by Mistake

Tenant `beta` blocked by `alpha`'s code.

**Fix:** `UNIQUE(tenant_id, business_key)`.

### Mistake 16: Foreign Key Only on `customer_id`

Can link an `alpha` Order to a `beta` Customer.

**Fix:** composite FK `(tenant_id, customer_id)`.

### Mistake 17: Mapping the Same `tenant_id` Twice as Writable

Causes duplicate column mapping errors.

**Fix:** designate write ownership and mark `insertable=false, updatable=false` on the joined column.

### Mistake 18: Putting a Tenant Discriminator on Global Entities

Global reference data becomes "invisible" to tenants or unnecessarily duplicated.

**Fix:** classify global vs. tenant-owned entities.

### Mistake 19: Redis Cache Keyed Only by ID

Can mix tenants when IDs collide or data scopes differ.

**Fix:** cache keys containing validated tenant and permissions if needed.

### Mistake 20: Exports/Search Forgetting the Tenant

Hibernate does not protect external engines.

**Fix:** apply scoping and authorization at export/search sources.

### Mistake 21: Sharing an `EntityManager` Between Two Tenants

Persistence context and fixed tenant must not be reused.

**Fix:** scope Session lifecycle per tenant.

### Mistake 22: Using Root Tenant for Convenience

Accidentally bypasses isolation.

**Fix:** restrict, audit, and review root privileges.

### Mistake 23: RLS Policy Present While DB Role Bypasses It

RLS fails to protect as expected.

**Fix:** test roles, `FORCE` RLS/ownership, and transaction-local context.

### Mistake 24: Thinking `@Transactional` Partitions Tenants Automatically

The annotation manages transactions, not tenant authentication.

**Fix:** set resolver/context before the transaction opens.

### Mistake 25: Using Legacy `@Filter` and Forgetting to Enable It

A Session can read all data.

**Fix:** use `@TenantId` where appropriate and test on your Hibernate version.

### Mistake 26: Testing Only One Tenant

Cannot detect cross-tenant leaks.

**Fix:** two-tenant fixtures, colliding data, and negative assertions.

### Mistake 27: Mixing Soft Delete with Tenant Scoping Incorrectly

Two predicates solve two distinct problems.

**Fix:** test tenant scope, deleted state, and authorization separately.

### Mistake 28: Overlooking Envers/History Tables

Audit APIs can expose another tenant's history.

**Fix:** inspect audit schemas and authorization.

### Mistake 29: Migration Assigning a Dummy Tenant to All Rows

Can grant ownership of data to the wrong organization.

**Fix:** map ownership and reconcile before backfilling.

### Mistake 30: Removing Tenant Predicate from Raw SQL Because "ORM Handles It"

A code review confusing HQL and JDBC can introduce a critical leak.

**Fix:** classify query paths and enforce rules per layer.

---

## 51. Practice 1 — Creating Two Tenants

Create entities:

```text
Customer alpha: "A Corp"
Customer beta:  "B Corp"
```

Open two Hibernate Sessions for different tenants and persist each Customer. Use SQL/ORM queries to verify `tenant_id` is populated accurately.

## 52. Practice 2 — Automatically Partitioned HQL Queries

Create Order `SO-001` in both `alpha` and `beta`; query:

```hql
from PurchaseOrder where orderNumber = :number
```

in both Sessions. Each Session must see only its own row.

## 53. Practice 3 — Accessing Another Tenant's ID

Use `EntityManager.find` from `alpha` with an ID belonging to `beta`, asserting `beta`'s data cannot be read per configured ORM semantics. Run the test with a fresh Persistence Context.

## 54. Practice 4 — Per-Tenant Unique Codes

Create constraint:

```sql
UNIQUE(tenant_id, order_number)
```

Verify both `alpha` and `beta` can create `SO-001`, while `alpha` cannot create two Orders with the same code.

## 55. Practice 5 — Composite Foreign Key

Add `FOREIGN KEY(tenant_id, customer_id) REFERENCES customers(tenant_id, id)`.

Attempt via SQL in a test to insert an `alpha` Order linked to a `beta` Customer and verify the DB rejects it. Then test the ORM relation mapping under the same constraints.

## 56. Practice 6 — Tenant Resolver and Context Lifecycle

Write a `CurrentTenantIdentifierResolver<String>` reading the tenant from a validated context.

Create a request lifecycle using `try/finally`. Test an `alpha` request followed by `beta` on the same pooled thread without cross-contamination.

## 57. Practice 7 — Transaction Boundary

Attempt setting the tenant in:

1. A web filter before the service.
2. Inside the `@Transactional` method after the repository has already been used.
3. Another thread inside `CompletableFuture`.

Explain why only the first approach fits the request/Session lifecycle when the framework executes per this model.

## 58. Practice 8 — Native SQL Bypass

In a test database without RLS enabled, run an unfiltered native `SELECT` and observe multi-tenant results. Add `tenant_id=:tenantId` and assert correctness. Never expose the unfiltered test query in a production API.

## 59. Practice 9 — Bulk Updates

Run HQL `UPDATE` and raw SQL `UPDATE` across two tenants' data in a test environment. Inspect Hibernate-generated SQL, tenant scoping, stale L1 caches, and post-commit results.

## 60. Practice 10 — Composite ID

Design `@IdClass` with `@Id @TenantId` (on a supporting version), insert local ID 1 for both `alpha` and `beta`, and test composite keys, lookups, and associations.

## 61. Practice 11 — Cache Keys

Create a custom cache keyed solely by Order ID and demonstrate the leak risk when local IDs collide. Fix it to tenant + ID and test cached DTOs across two tenants.

## 62. Practice 12 — Async Jobs

Put `tenantId` and `orderId` into a verified message and process on a worker thread. Each message needs a fresh context/Session; verify no tenant leaks on errors/retries.

## 63. Practice 13 — Reporting Aggregates

Compare `COUNT`/`SUM` via an ORM tenant-scoped query versus native SQL. For raw SQL, add a tenant predicate or DB RLS; verify `beta` data is never included in `alpha`'s report.

## 64. Practice 14 — RLS Defense in Depth

On a PostgreSQL test DB:

- Create an RLS policy based on a transaction tenant variable.
- Use a role without RLS bypass.
- Test SQL `SELECT`/`INSERT`/`UPDATE`/`DELETE`.
- Test connection pool reuse, missing tenant setting, and tenant switching.

Note that this DB policy must be configured separately and is not deployed automatically by `@TenantId`.

## 65. Practice 15 — Tenant Migration

Add `tenant_id` to a legacy table, backfill from real owner mappings, add constraints/indexes, deploy the resolver, and test rollbacks/mixed-version writers in staging.

## 66. Self-Check Questions

**1. Which multi-tenant model does `@TenantId` serve?**

Shared-schema/discriminator-based, where rows in the same table are separated by a tenant column.

**2. Is it a portable Jakarta Persistence annotation?**

No. It is a Hibernate API.

**3. Since which Hibernate version has `@TenantId` existed?**

Hibernate ORM 6.0.

**4. When is `TenantId` assigned?**

When the entity becomes persistent through the corresponding ORM mechanism, from the Session's tenant.

**5. Should the tenant be taken directly from a JSON body to populate an entity?**

No; authenticate and authorize the active tenant, and let ORM assign the field.

**6. Is the tenant bound to a query or to a Session?**

Bound to the `Session`/`EntityManager`; mapped operations apply the Session's tenant.

**7. Does changing `ThreadLocal` retarget an existing Session?**

No.

**8. Does `clear()` change the tenant?**

No, it only clears the persistence context.

**9. How do you open a Session directly for a tenant?**

`sessionFactory.withOptions().tenantIdentifier(tenantId).openSession()`.

**10. How is the tenant selected when a container creates the Session?**

Configure `CurrentTenantIdentifierResolver` backed by a trusted context.

**11. What is the Hibernate property name for the resolver?**

`hibernate.tenant_identifier_resolver`.

**12. Is the resolver an authorization service?**

No. It resolves tenant context; principal permissions must be checked separately.

**13. Does native SQL automatically receive a tenant `WHERE` clause?**

No.

**14. Does native entity result mapping make raw SQL tenant-safe automatically?**

Never assume so; the SQL text must restrict the tenant itself or rely on proper DB policies.

**15. Are HQL bulk `UPDATE`/`DELETE` identical to native bulk SQL?**

No. Modern Hibernate provides tenant-aware mapped mutation semantics; native SQL must be guarded manually. Test on your exact version.

**16. Does HQL `INSERT` automatically assign `@TenantId` like `persist`?**

Never assume so. Modern Hibernate distinguishes HQL `INSERT` from entity persist and requires supplying the tenant in the target.

**17. If the tenant field is not `@Id`, does it automatically become a composite PK?**

No.

**18. When is a composite PK needed?**

When tenant-local identifiers are desired, the same local ID can appear across multiple tenants, and mappings support it.

**19. Is `UNIQUE(order_number)` right if order numbers are unique only per tenant?**

No. You need `UNIQUE(tenant_id, order_number)`.

**20. Why are composite foreign keys useful?**

They prevent an `alpha` record from pointing to a `beta` entity even when non-ORM SQL creates the association.

**21. Does `@TenantId` replace RLS?**

No. RLS protects at the database level when implemented properly; Hibernate protects only its ORM paths.

**22. Where must the tenant variable in PostgreSQL RLS come from?**

From a validated application context, set on the right transaction/connection without letting clients pick arbitrarily.

**23. Does Hibernate's L2 cache account for tenant scope?**

Hibernate multi-tenancy designs tenant-aware cache keys, but custom caches must be scoped manually.

**24. Why can a Redis key using only ID be dangerous?**

Identical IDs may exist across tenants, or cache entries may have incompatible data scopes.

**25. Does `@TenantId` prevent N+1 queries and `LazyInitializationException`?**

No. Standard fetch plans/DTO mappings are still required.

**26. What is a root tenant?**

A privileged tenant context marked by the resolver per Hibernate's API to access multiple partitions when supported. Not a default privilege for every admin.

**27. How do `@Filter` and `@TenantId` differ?**

A filter is a dynamic condition that may need enabling; `@TenantId` is Hibernate 6+'s Session-level tenant-specific mechanism.

**28. Why does soft-delete not replace tenant isolation?**

Soft delete only selects non-deleted rows; it does not distinguish organizations.

**29. Can two tenants sharing a table have the same business key?**

Yes, if constraints are scoped per tenant, such as `UNIQUE(tenant_id, sku)`.

**30. Why does an export job using `JdbcTemplate` need auditing?**

Because JDBC does not automatically inherit Hibernate tenant predicates.

**31. What must a background worker do before querying?**

Validate the tenant from the message/task, set context, open a new Session/transaction, and clear afterward.

**32. Why is a test with only tenant `alpha` insufficient?**

It cannot detect leaks from `beta`, tenant switching bugs, or cache collisions.

**33. Can the tenant be read from a URL supplied by the user?**

Only after authenticating and verifying permission on the selected tenant.

**34. When migrating an old table, can the same tenant be assigned to all rows?**

Only when domain/data evidence confirms all rows truly belong to that tenant.

**35. What is the single most important safety rule?**

The tenant must be authenticated/authorized before the Session opens; ORM mappings, database constraints, and all non-ORM access paths must preserve tenant scope.

## 67. Production Checklist

Before deploying `@TenantId`:

1. [ ] Shared-schema model explicitly chosen and tenant-owned entities identified.
2. [ ] Running a Hibernate version supporting the annotation.
3. [ ] `tenant_id` has proper schema type, `NOT NULL`, and indexes.
4. [ ] Tenant ID type is consistent across mappings.
5. [ ] Resolver/Session creation pulls tenant from a validated identity context.
6. [ ] No unsafe default tenant for unauthenticated requests.
7. [ ] Tenant context created before transaction/`EntityManager` and cleaned up per lifecycle.
8. [ ] Sessions are never reused across tenants.
9. [ ] No entities or relationships missing tenant scope.
10. [ ] PK model is intentionally global or composite.
11. [ ] Business uniqueness is scoped per tenant.
12. [ ] Foreign keys prevent cross-tenant references.
13. [ ] Native SQL, `JdbcTemplate`, stored procedures, and custom SQL reviewed.
14. [ ] Bulk HQL/Criteria `INSERT`/`UPDATE`/`DELETE` tested on the real version.
15. [ ] In-tenant authorization enforced, not isolation alone.
16. [ ] RLS/DB privileges configured if required by threat model.
17. [ ] Cache keys, search indexes, and reports are tenant-scoped.
18. [ ] DTOs do not leak entities/proxies or unnecessary sensitive fields.
19. [ ] Async jobs propagate tenants safely and clean context after retries/exceptions.
20. [ ] Audit/Envers/history APIs do not leak other tenants.
21. [ ] Migrations/backfills handle legacy data and old writers safely.
22. [ ] Integration tests include at least two tenants and negative assertions.
23. [ ] Monitoring alerts on cross-tenant mismatches and test coverage.
24. [ ] Operational plan exists for large tenants, archive/restore, and data residency.
25. [ ] Root-tenant privileges are strictly protected and audited.

## 68. Summary

- **`@TenantId` is a Hibernate 6+ annotation** for entities sharing tables while partitioning rows by tenant.
- Hibernate **assigns the tenant ID from the Session on persist** and restricts supported mapped ORM operations to the current tenant.
- **Tenant is Session context**, not an arbitrary parameter switchable between queries inside the same persistence context.
- `CurrentTenantIdentifierResolver` integrates a verified tenant into Session creation; `hibernate.tenant_identifier_resolver` is a key setting.
- **Tenant headers, subdomains, or message fields are not proof of permission.** Membership/authorization must be checked first.
- **Native SQL, JDBC, stored procedures, and custom SQL do not automatically receive `@TenantId` predicates**; use tenant-aware SQL or DB policies like RLS.
- A **non-ID `@TenantId` does not automatically add the tenant to the PK**. Choose global or composite IDs with appropriately scoped constraints.
- **Composite foreign keys and tenant-scoped unique constraints** prevent invalid relational data inside the DB even when writers bypass ORM.
- L1/L2/caches and external projections need accurate tenant context; custom application caches must partition themselves.
- **Async context, rolling deployments, reporting, auditing, and migrations** are areas where tenant scope is easily forgotten.
- Test with at least two tenants sharing colliding business keys, wrong-tenant IDs, native SQL, relationships, bulk writes, and caching.
- `@TenantId` is one part of **defense in depth**, never replacing authorization, schema constraints, or database protection.

**Final takeaway:** tenant isolation does not live in a single annotation. `@TenantId` helps Hibernate automate partitioning **across supported ORM operations**, yet the correctness of a multi-organization system still depends on trustworthy tenant identity, Session lifecycle management, database constraints, and guarding every non-ORM read/write path.

---

## Official References

1. [Hibernate ORM 6.6 — Introduction, Multi-tenancy](https://docs.hibernate.org/orm/6.6/introduction/html_single/#multitenancy): `@TenantId` examples, opening tenant-scoped Sessions, and native SQL limitations.
2. [Hibernate ORM 6.6 User Guide — Multitenancy](https://docs.hibernate.org/orm/6.6/userguide/html_single/Hibernate_User_Guide.html#multitenancy): discriminator mapping, resolvers, connection providers, and L2 cache.
3. [Hibernate ORM 6.0 Migration Guide — Multitenancy simplification](https://docs.hibernate.org/orm/6.0/migration-guide/migration-guide/#multitenancy): `@TenantId` and removal of legacy `MultiTenancyStrategy`/`hibernate.multiTenancy`.
4. [Hibernate ORM 7.2 Javadocs — @TenantId](https://docs.hibernate.org/orm/7.2/javadocs/org/hibernate/annotations/TenantId.html): generation semantics and composite identifiers.
5. [Hibernate ORM 7.2 Javadocs — CurrentTenantIdentifierResolver](https://docs.hibernate.org/orm/7.2/javadocs/org/hibernate/context/spi/CurrentTenantIdentifierResolver.html): tenant resolution, existing Session validation, and root tenants.
6. [Hibernate ORM User Guide 8.0 — Multi-tenancy](https://docs.hibernate.org/orm/8.0/userguide/html_single/#multitenancy): detailed coverage of mapped operations, HQL `INSERT`, RLS, database constraints, and Session tenant lifecycle.

Read the **exact guide for your running Hibernate version** when deciding production configurations: core `@TenantId` functionality has remained fairly stable since Hibernate 6, while specific APIs and edge cases are expanded and documented in more detail across releases.

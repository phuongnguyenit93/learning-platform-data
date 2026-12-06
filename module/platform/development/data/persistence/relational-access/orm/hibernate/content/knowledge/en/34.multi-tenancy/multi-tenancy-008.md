# HQL Queries, Native SQL, and Operations Outside Hibernate Require Scope Control

In a **multi-tenancy** system, a single application may serve many independent customers or organizations, each called a **tenant**. What matters is not merely authenticating logins, but ensuring **every read path, write path, aggregate query, data export, and background job is strictly bounded to the authorized tenant**.

A classic failure mode: an application uses Hibernate to read entities so HQL queries have tenant isolation, yet a new report using native SQL or a Spring Data `@Modifying` method is added without a tenant condition. The SQL reads or modifies multiple organizations at once. Even without returning individual sensitive rows, an unfiltered `COUNT(*)` or `SUM(total_amount)` leaks business intelligence belonging to other tenants.

Example of a shared table:

~~~text
orders
+----+-----------+------------+---------+
| id | tenant_id | order_code | status  |
+----+-----------+------------+---------+
| 10 | alpha     | A-001      | NEW     |
| 20 | beta      | B-001      | NEW     |
| 30 | alpha     | A-002      | PAID    |
+----+-----------+------------+---------+
~~~

Tenant `alpha` may see only rows 10 and 30. Under a shared-table strategy, the condition:

~~~sql
select id, tenant_id, order_code
from orders
where tenant_id = :authorizedTenantId;
~~~

is part of the **security boundary**, not just a convenient filter.

This lesson belongs to the **Multi-Tenancy** chapter in the *Data Persistence Relational Access ORM Hibernate* module. We distinguish database-per-tenant, schema-per-tenant, and shared-table tenancy; Hibernate-managed HQL/JPQL/Criteria; native SQL, bulk DML, JDBC, and non-Hibernate systems; along with additional defenses such as Row-Level Security (RLS), tenant-aware foreign keys, cache keys, transaction contexts, and integration tests. Examples target Hibernate ORM 6.x, Jakarta Persistence, and Spring Boot; RLS sections use PostgreSQL and are not portable SQL.

## 1. What Is Tenant Scope?

**Tenant scope** is the dataset a request, transaction, `Session`, or background job is permitted to read or modify. Data can be:

- **Tenant-scoped:** orders, customers, contracts, invoices, inventory, organization members.
- **Global/shared:** countries, currencies, or system-wide reference codes.
- **Cross-tenant administrative:** data accessible only to explicitly authorized administrative roles.
- **Shared-by-policy:** resources with clear ownership and a list of collaborating tenants.

Not every table requires a `tenant_id` column, yet every query must know which tables are tenant-scoped and constrain scope accordingly.

### 1.1. Tenant ID Differs from User ID

One tenant has many users; one user can belong to many tenants. The active tenant must be selected **after authenticating the principal and checking membership**, never taken blindly from a header or request body.

~~~mermaid
flowchart TD
    A["HTTP request / background job"] --> B["Authenticate principal / service"]
    B --> C["Authorize tenant selection"]
    C --> D["Trusted tenant scope"]
    D --> E["Hibernate Session / EntityManager"]
    D --> F["JDBC / SQL / external services"]
    E --> DB[("Database")]
    F --> DB
~~~

For instance, header `X-Tenant-Id: beta` only indicates the requested tenant; it does not prove the user is authorized for `beta`.

### 1.2. Tenant Isolation and Authorization Are Two Layers

An `alpha` user may only be allowed to view orders in their own department. The predicate `tenant_id = 'alpha'` only blocks data outside `alpha`; it does not check roles or per-resource permissions.

A complete authorization decision typically checks:

~~~text
Does the principal have access to this tenant?
    AND
Is the principal allowed to perform action X on resource Y in that tenant?
~~~

Never read a row outside the tenant first and accidentally leak its name or status in an error message.

## 2. Three Multi-Tenant Data Storage Strategies

### 2.1. Database-per-Tenant

Each tenant has a separate database:

~~~text
alpha -> alpha_db -> orders, customers
beta  -> beta_db  -> orders, customers
~~~

Tenant isolation relies on **selecting the right connection to the right database**. When databases are genuinely separated and roles lack access to other databases, SQL does not need a `tenant_id` column to distinguish rows.

Main risks: wrong connection routing, datasource fallback, batch jobs hitting the wrong database, migrations/backups targeting the wrong DB, or connection providers holding stale tenant mappings.

### 2.2. Schema-per-Tenant

Tenants share a database with separate schemas:

~~~text
Database
  alpha.orders
  alpha.customers
  beta.orders
  beta.customers
  shared.countries
~~~

Unqualified table names in SQL usually resolve against the current schema/`search_path`. Correct scoping depends on Hibernate's connection provider, schema selection, and DB grants.

Main risks: a connection retaining schema `alpha` is returned to the pool unreset and reused by a `beta` request; native SQL explicitly referencing `beta.orders` regardless of current schema; DB roles having overly broad cross-schema privileges.

### 2.3. Shared-Table/Discriminator

Tenants share tables, each row carrying a tenant key:

~~~text
orders
  id | tenant_id | order_code | status | customer_id
~~~

Tenant isolation can be enforced by Hibernate via `@TenantId`, consistently applied filters, or directly at the database via RLS. If an app merely adds a plain `tenantId` field with no scoping mechanism, HQL is not automatically safe.

### 2.4. Responsibility Matrix

| Model | Primary boundary | HQL/ORM | Native SQL/JDBC |
| --- | --- | --- | --- |
| Database-per-tenant | Database connection | Session routed to right database | Must select right datasource/connection |
| Schema-per-tenant | Current schema and grants | Session routed to right schema | Needs right schema; avoid wrong qualified SQL |
| Shared table + `@TenantId` | ORM tenant discriminator | Supported ORM paths are tenant-scoped | SQL must restrict itself or use RLS |
| Shared table with plain `tenant_id` | Hand-written predicates/auth | No automatic scope by default | Every statement must check tenant |

You cannot judge query safety simply by checking for `WHERE tenant_id`: you must know the strategy, routing, mappings, and DB privileges. Conversely, never assume every HQL query is safe merely because the app uses Hibernate.

## 3. Resolving Tenant via a Trusted Context

Suppose a request arrives:

~~~http
GET /api/orders
Authorization: Bearer ...
X-Tenant-Id: alpha
~~~

The service should:

1. Authenticate the principal/service identity.
2. Load memberships and grants from a trusted source.
3. Verify the requested tenant is in the permitted set.
4. Bind an immutable tenant scope for the request/use case.
5. Open a `Session`/DB connection with that scope.
6. Record audit actor and operation ID.
7. Clean up the context upon completion.

An abstraction:

~~~java
public interface TrustedTenantContext {
    String requireAuthorizedTenantId();
}
~~~

This is an illustrative application interface, not a Hibernate API. The method must **fail closed** when the tenant is missing rather than falling back to a default tenant holding real data.

### 3.1. Never Take Ownership from the Request Body

Wrong:

~~~java
public record CreateOrderRequest(
        String tenantId,
        String orderCode
) {}
~~~

if the service copies `request.tenantId()` straight into the entity. Callers can claim any tenant.

Take ownership server-side:

~~~java
@Transactional
public Long createOrder(CreateOrderRequest request) {
    String tenantId =
            tenantContext.requireAuthorizedTenantId();

    // tenantId comes from trusted context/authorized principal.
    // Use a Hibernate tenant Session or proper mapping.
    return saveForCurrentTenant(tenantId, request);
}
~~~

`saveForCurrentTenant` is illustrative. With `@TenantId`, Hibernate normally manages the entity's tenant value from the Session; never assign it via a client-supplied setter.

### 3.2. Entity IDs Are Not Authorization Tokens

Sequential IDs are guessable; even UUIDs can leak via logs, URLs, or emails. Knowing an ID does not grant access to another tenant's resource.

## 4. Hibernate `Session` Binds to a Tenant Identifier

Opening a Session with a tenant ID in Hibernate:

~~~java
try (Session session = sessionFactory
        .withOptions()
        .tenantIdentifier(authorizedTenantId)
        .openSession()) {

    // ORM operations within the Session's tenant scope.
}
~~~

The tenant identifier is a Session-level property and must not be changed mid-lifecycle by mutating a `ThreadLocal`.

### 4.1. One `Session` Must Not Alternate Tenants

The Persistence Context holds managed entities, snapshots, proxies, and the identity map. If the Session already loaded an `alpha` Product, changing `ThreadLocal` to `beta` does not transform those managed objects into `beta` data.

Rule: **create a separate `Session`/`EntityManager` for the right tenant scope**—never share across requests or threads.

### 4.2. `CurrentTenantIdentifierResolver`

Conceptual example:

~~~java
public final class AppTenantResolver
        implements CurrentTenantIdentifierResolver<String> {

    private final TrustedTenantContext context;

    public AppTenantResolver(TrustedTenantContext context) {
        this.context = context;
    }

    @Override
    public String resolveCurrentTenantIdentifier() {
        return context.requireAuthorizedTenantId();
    }

    @Override
    public boolean validateExistingCurrentSessions() {
        return true;
    }
}
~~~

Register the resolver in your real Hibernate/bootstrap configuration. `validateExistingCurrentSessions()` checks for mismatches when retrieving the current Session in supported mechanisms, yet does not decide principal permissions.

Spring transactions can open an `EntityManager` before a service method executes. Hence the trusted tenant context must be established **before** the Session is created; setting it afterward can leave the wrong tenant identifier bound.

### 4.3. Transaction Propagation

An inner `@Transactional(REQUIRED)` method normally joins the outer transaction; it cannot arbitrarily pick a new tenant. `REQUIRES_NEW` opens a separate transaction, yet still must bind an authenticated tenant identity. Never use propagation to pretend a single Session can switch tenants.

## 5. Shared-Table Strategy with `@TenantId`

Hibernate ORM 6.x provides `org.hibernate.annotations.TenantId` for tenant discriminators:

~~~java
package com.example.sales;

import jakarta.persistence.*;
import org.hibernate.annotations.TenantId;

@Entity
@Table(name = "orders")
public class PurchaseOrder {

    @Id
    private Long id;

    @TenantId
    @Column(name = "tenant_id", nullable = false)
    private String tenantId;

    @Column(name = "order_code", nullable = false)
    private String orderCode;

    @Enumerated(EnumType.STRING)
    private OrderStatus status;

    protected PurchaseOrder() {}
}
~~~

Once Hibernate is configured properly and the Session carries a tenant identifier, ORM applies the discriminator across supported entity operations. This differs from a plain field named `tenantId`.

### 5.1. `@Column` Is Not Equivalent to `@TenantId`

~~~java
@Column(name = "tenant_id")
private String tenantId;
~~~

alone **does not tell Hibernate to tenant-scope every query**. Without a filter, RLS, DB routing, or manual predicates, HQL `from PurchaseOrder` returns rows across all tenants.

### 5.2. Never Populate `@TenantId` from User Input

In the discriminator model, the tenant value should be populated from the trusted Session tenant identifier. Never write:

~~~java
order.setTenantId(request.tenantId());
em.persist(order);
~~~

treating it as secure. If the app uses a manual tenant field, the service must use a trusted server context alongside database constraints.

### 5.3. `@TenantId` Has Limitations

The annotation does not rewrite arbitrary native SQL strings, JDBC statements, stored procedures, or external writers. Bulk HQL mutations also have different semantics from managed updates; for destructive operations, inspect generated SQL on your Hibernate version/mapping or apply explicit guards/RLS. Never assert a bulk `DELETE` is safe merely because `SELECT` on an entity has `@TenantId`.

## 6. HQL/JPQL and Criteria

HQL example:

~~~java
List<PurchaseOrder> orders = em.createQuery(
        """
        select o from PurchaseOrder o
        where o.status = :status
        order by o.id
        """,
        PurchaseOrder.class
    )
    .setParameter("status", OrderStatus.NEW)
    .getResultList();
~~~

This query is safe if a multi-tenancy strategy is properly bound to the Session/mapping:

- Database-per-tenant: right database selected.
- Schema-per-tenant: right current schema and matching permissions.
- Shared-table `@TenantId`: Hibernate applies ORM tenant restrictions per supported mechanism.
- Shared-table manual field: **unsafe without a predicate, filter, or RLS**.

### 6.1. Manual Tenant Predicate

~~~java
String tenantId =
        tenantContext.requireAuthorizedTenantId();

List<PurchaseOrder> orders = em.createQuery(
        """
        select o from PurchaseOrder o
        where o.tenantId = :tenantId
          and o.status = :status
        order by o.id
        """,
        PurchaseOrder.class
    )
    .setParameter("tenantId", tenantId)
    .setParameter("status", OrderStatus.NEW)
    .getResultList();
~~~

The predicate must appear on every relevant query path. Never take an arbitrary tenant ID from the request.

### 6.2. Criteria Is Type-Safe, Not Self-Authorizing

~~~java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<PurchaseOrder> cq =
        cb.createQuery(PurchaseOrder.class);

Root<PurchaseOrder> o = cq.from(PurchaseOrder.class);

cq.select(o).where(
    cb.equal(o.get("status"), OrderStatus.NEW),
    cb.equal(
        o.get("tenantId"),
        tenantContext.requireAuthorizedTenantId()
    )
);

List<PurchaseOrder> rows =
        em.createQuery(cq).getResultList();
~~~

Under a manual shared-table strategy, every Criteria tree must include an appropriate tenant predicate. With Hibernate `@TenantId`/DB routing, you can rely on the configured mechanism while still verifying business logic and actual query shapes.

### 6.3. Spring Data Derived Queries

~~~java
public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    List<PurchaseOrder> findByStatus(OrderStatus status);
}
~~~

The method name `findByStatus` carries no authorization. If the ORM does not scope automatically:

~~~java
List<PurchaseOrder> findByTenantIdAndStatus(
        String tenantId,
        OrderStatus status
);
~~~

still requires the caller to pass a verified tenant. Watch out for generic repository methods like `findAll`, `findById`, and custom JPQL.

### 6.4. A `Specification` Can Be Forgotten

~~~java
static Specification<PurchaseOrder> forTenant(
        String authorizedTenantId
) {
    return (root, query, cb) ->
        cb.equal(root.get("tenantId"), authorizedTenantId);
}
~~~

If a repository call omits this `Specification`, the restriction disappears. A convention to "remember to attach the filter" is weaker than fail-closed ORM/DB defaults and integration tests.

## 7. `JOIN`s and Subqueries Need the Same Scope

Suppose both `alpha` and `beta` customers have local ID `10`:

~~~text
customers
tenant_id | id | name
alpha     | 10 | Alice
beta      | 10 | Bob

orders
tenant_id | id | customer_id
alpha     | 50 | 10
~~~

Broken query:

~~~sql
select o.id, c.name
from orders o
join customers c
  on c.id = o.customer_id
where o.tenant_id = :tenantId;
~~~

This can pair Alice and Bob. Properly scoped query:

~~~sql
select o.id, c.name
from orders o
join customers c
  on c.id = o.customer_id
 and c.tenant_id = o.tenant_id
where o.tenant_id = :tenantId;
~~~

### 7.1. `LEFT JOIN` and Predicate Placement

~~~sql
select o.id, c.name
from orders o
left join customers c
  on c.id = o.customer_id
where o.tenant_id = :tenantId
  and c.tenant_id = :tenantId;
~~~

Putting `c`'s predicate in `WHERE` filters out orders lacking a customer (`NULL`), altering the `LEFT JOIN` semantics. When the association is optional:

~~~sql
select o.id, c.name
from orders o
left join customers c
  on c.id = o.customer_id
 and c.tenant_id = o.tenant_id
where o.tenant_id = :tenantId;
~~~

This both enforces tenant isolation and preserves owner rows without a matching relation.

### 7.2. Subqueries Can Leak Metrics Even When Outer `SELECT` Is Scoped

Wrong:

~~~sql
select o.id,
       (select avg(total_amount) from orders) as average_amount
from orders o
where o.tenant_id = :tenantId;
~~~

Each outer order belongs to the current tenant, yet the average computes across **all tenants**. Correct:

~~~sql
select o.id,
       (
           select avg(i.total_amount)
           from orders i
           where i.tenant_id = o.tenant_id
       ) as tenant_average
from orders o
where o.tenant_id = :tenantId;
~~~

`EXISTS`, CTEs, grouped queries, and window functions must also inspect their own source relations. An outer `WHERE` never automatically scopes an uncorrelated subquery.

## 8. Native SQL: A Boundary That Must Be Written Explicitly

Native SQL executes directly and **is not automatically rewritten by Hibernate to inject all tenant predicates**.

Unsafe on shared tables:

~~~java
List<?> rows = em.createNativeQuery(
        "select id, order_code from orders"
    )
    .getResultList();
~~~

### 8.1. Tenant-Scoped Native `SELECT`

~~~java
String tenantId =
        tenantContext.requireAuthorizedTenantId();

@SuppressWarnings("unchecked")
List<Object[]> rows = em.createNativeQuery(
        """
        select id, order_code, status
        from orders
        where tenant_id = :tenantId
        order by id
        """
    )
    .setParameter("tenantId", tenantId)
    .getResultList();
~~~

Bind parameters instead of concatenating raw user input.

### 8.2. Mapping Native Results to Entities Does Not Add a Filter

~~~java
List<PurchaseOrder> orders = em.createNativeQuery(
        """
        select o.*
        from orders o
        where o.tenant_id = :tenantId
        """,
        PurchaseOrder.class
    )
    .setParameter("tenantId", tenantId)
    .getResultList();
~~~

`PurchaseOrder.class` only specifies result mapping; it never makes `SELECT * FROM orders` without `WHERE` filter automatically. Never rely on Hibernate's hydration of another tenant's entity as a security guard; block at the SQL/DB layer.

### 8.3. Native `UPDATE` Needs Both Tenant and Entity ID

Wrong:

~~~sql
update orders
set status = 'CANCELLED'
where id = :id;
~~~

If IDs are tenant-scoped, this updates multiple rows; if IDs are globally unique, callers can mutate another tenant's row simply by knowing its ID.

Correct:

~~~sql
update orders
set status = :nextStatus
where tenant_id = :tenantId
  and id = :id;
~~~

Illustrative service:

~~~java
@Transactional
public void cancelOrder(Long orderId) {
    String tenantId =
            tenantContext.requireAuthorizedTenantId();

    int affected = em.createNativeQuery(
            """
            update orders
            set status = :status
            where tenant_id = :tenantId
              and id = :id
            """
        )
        .setParameter("status", "CANCELLED")
        .setParameter("tenantId", tenantId)
        .setParameter("id", orderId)
        .executeUpdate();

    if (affected != 1) {
        throw new EntityNotFoundException(
                "Order unavailable in current tenant"
        );
    }
}
~~~

With native bulk SQL, Orders held in Hibernate L1 can become stale. Deliberately manage flush/clear/refresh rather than continuing to use old managed objects assuming their state updated.

### 8.4. Native `DELETE` Must Be Strictly Controlled

~~~sql
delete from orders
where tenant_id = :tenantId
  and status = 'ARCHIVED';
~~~

A `DELETE` missing a tenant predicate can wipe data across all organizations. DB cascades can also ripple into child rows; hence tenant-aware relationships and constraints are vital.

## 9. Bulk HQL/JPQL and Spring Data `@Modifying`

Bulk `UPDATE`/`DELETE` differs from loading managed entities and mutating each object.

~~~java
int changed = em.createQuery(
        """
        update PurchaseOrder o
        set o.status = :next
        where o.status = :previous
        """
    )
    .setParameter("next", OrderStatus.ARCHIVED)
    .setParameter("previous", OrderStatus.CANCELLED)
    .executeUpdate();
~~~

With a manual tenant field, this affects all tenants. With `@TenantId`, inspect generated SQL behavior for mutation queries on your Hibernate version; destructive operations should never rely on guesswork.

Add an explicit guard:

~~~java
String tenantId =
        tenantContext.requireAuthorizedTenantId();

int changed = em.createQuery(
        """
        update PurchaseOrder o
        set o.status = :next
        where o.tenantId = :tenantId
          and o.status = :previous
        """
    )
    .setParameter("next", OrderStatus.ARCHIVED)
    .setParameter("previous", OrderStatus.CANCELLED)
    .setParameter("tenantId", tenantId)
    .executeUpdate();
~~~

### 9.1. `@Modifying` Does Not Scope Automatically

~~~java
public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    @Modifying(
        flushAutomatically = true,
        clearAutomatically = true
    )
    @Query("""
        update PurchaseOrder o
        set o.status = :status
        where o.tenantId = :tenantId
        """)
    int updateForTenant(
            @Param("tenantId") String tenantId,
            @Param("status") OrderStatus status
    );
}
~~~

- `flushAutomatically` flushes pending changes before the bulk statement.
- `clearAutomatically` prevents stale managed state afterward.
- **Neither attribute enforces tenant permissions**; the caller must pass a trusted tenant and the query must hold the right predicate.

### 9.2. Beyond Tenant Scope, Bulk Operations Have Specific Limitations

Bulk DML normally skips per-entity `@PreUpdate`/`@PreRemove`, Bean Validation, JPA cascades, Envers revisions, and optimistic locking. It can also leave the Persistence Context stale.

A common pattern when bulk DML is needed:

~~~java
em.flush(); // Pending managed changes before bulk.

int affected = em.createQuery(
        """
        update PurchaseOrder o
        set o.status = :next
        where o.tenantId = :tenantId
        """
    )
    .setParameter("next", OrderStatus.ARCHIVED)
    .setParameter("tenantId", tenantId)
    .executeUpdate();

em.clear(); // Detach stale managed entities.
~~~

This pattern handles L1 synchronization in part, **does not add tenant predicates to other queries**, and does not restore per-entity events bypassed by bulk DML.

## 10. Database Constraints Must Protect Same-Tenant Relationships

A shared-table schema can use composite keys:

~~~sql
create table customers (
    tenant_id varchar(80) not null,
    id bigint not null,
    name varchar(150) not null,
    primary key (tenant_id, id)
);

create table orders (
    tenant_id varchar(80) not null,
    id bigint not null,
    customer_id bigint not null,
    order_code varchar(80) not null,
    primary key (tenant_id, id),
    constraint fk_orders_customer_tenant
        foreign key (tenant_id, customer_id)
        references customers (tenant_id, id),
    constraint uk_orders_tenant_code
        unique (tenant_id, order_code)
);
~~~

The composite FK prevents an `alpha` Order from pointing to a Customer existing only in `beta`, even when rows are written via SQL outside Hibernate. Composite `UNIQUE` allows identical `order_code` values across different tenants when domain rules permit.

In JPA, composite IDs need matching `@EmbeddedId`/`@IdClass` and `@JoinColumns` mappings. An alternative design uses global UUID/sequence IDs while retaining tenant-aware FK/unique constraints. Global IDs simplify uniqueness; they **do not replace authorization**.

### 10.1. Do Not Rely Solely on Service-Layer Checks

A service may check `customer.tenantId == order.tenantId` before inserting, yet an ETL script bypasses that service. When the invariant "order and customer must share the same tenant" must hold across all writers, a DB composite FK provides stronger protection.

## 11. Counts, Pagination, and Aggregates Must Also Be Scoped

Wrong:

~~~sql
select count(*), sum(total_amount)
from orders;
~~~

Right under shared-table:

~~~sql
select count(*), sum(total_amount)
from orders
where tenant_id = :tenantId;
~~~

Even when a query returns no individual order details, row counts and revenue totals remain sensitive data.

### 11.1. Data Queries and Count Queries Need the Same Tenant Boundary

~~~java
List<PurchaseOrder> page = em.createQuery(
        """
        select o from PurchaseOrder o
        where o.tenantId = :tenantId
          and o.status = :status
        order by o.id desc
        """,
        PurchaseOrder.class
    )
    .setParameter("tenantId", tenantId)
    .setParameter("status", OrderStatus.NEW)
    .setFirstResult(offset)
    .setMaxResults(size)
    .getResultList();

Long total = em.createQuery(
        """
        select count(o) from PurchaseOrder o
        where o.tenantId = :tenantId
          and o.status = :status
        """,
        Long.class
    )
    .setParameter("tenantId", tenantId)
    .setParameter("status", OrderStatus.NEW)
    .getSingleResult();
~~~

If `content` contains only `alpha` yet `total` counts the entire system, the UI still leaks order volumes of other tenants. Both queries may differ in `JOIN` shape yet must share identical business filters and tenant scope.

### 11.2. Application Caches Must Be Tenant-Aware

Dangerous:

~~~java
@Cacheable("recentOrders")
public List<OrderDto> recentOrders() {
    return repository.findRecent();
}
~~~

If the default key omits tenant context, `beta` can receive `alpha`'s cached list.

Better example:

~~~java
@Cacheable(
    cacheNames = "recentOrders",
    key = "#tenantId"
)
public List<OrderDto> recentOrdersForTenant(
        String tenantId
) {
    // tenantId must be authorized at the service boundary.
}
~~~

If results also depend on role/user permissions, a tenant-only key may still be insufficient. Hibernate multi-tenant caching and custom application caching are two separate mechanisms.

## 12. Hibernate `@Filter`: Know Its Limitations

Some applications use dynamic filters:

~~~java
@Entity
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
public class PurchaseOrder {
    // ...
}
~~~

When opening a Session:

~~~java
Session session = em.unwrap(Session.class);

session.enableFilter("tenantFilter")
       .setParameter(
           "tenantId",
           tenantContext.requireAuthorizedTenantId()
       );
~~~

Filters are useful, yet consider their limitations:

- A Session that forgets to enable the filter can return rows from all tenants.
- An entity/association missing the filter annotation can bypass the intent.
- Direct ID lookups, lazy associations, and bulk operations behave differently by mapping/version.
- Native SQL does not receive filter conditions automatically.
- Code can call `session.disableFilter("tenantFilter")` if permitted.
- Disabling a filter for an admin report must never turn a public request into a cross-tenant query.

Thus, **never use manual `@Filter` as the sole security boundary** when proper Hibernate multi-tenancy and DB policies can be used.

## 13. PostgreSQL Row-Level Security (RLS)

Shared-table multi-tenancy can be reinforced with RLS so the database enforces row policies on `SELECT`, `INSERT`, `UPDATE`, and `DELETE` for governed roles.

PostgreSQL example:

~~~sql
create table orders (
    id bigint primary key,
    tenant_id text not null,
    order_code text not null,
    status text not null
);

alter table orders enable row level security;

create policy orders_tenant_isolation
on orders
for all
using (
    tenant_id = current_setting('app.tenant_id', true)
)
with check (
    tenant_id = current_setting('app.tenant_id', true)
);
~~~

`current_setting('app.tenant_id', true)` returns `NULL` if unset, making `tenant_id = NULL` evaluate non-true and failing closed under this policy.

### 13.1. `USING` and `WITH CHECK` Differ

- `USING` governs which existing rows are visible or modifiable under the policy/operation.
- `WITH CHECK` validates new row values during `INSERT` or `UPDATE`.

A policy restricting only reads without checking ownership on writes could still allow `INSERT`/`UPDATE` of wrong-tenant rows per DB grants.

### 13.2. Transaction-Local Tenant Setting

On the transaction's own connection:

~~~sql
select set_config('app.tenant_id', :tenantId, true);
~~~

Argument `true` sets the variable transaction-locally.

~~~text
BEGIN on connection C
  -> set_config('app.tenant_id', authorizedTenant, true)
  -> SQL on connection C
COMMIT / ROLLBACK
  -> transaction-local setting ends
  -> connection can safely return to pool
~~~

If the setting executes on a different connection, subsequent SQL on connection C lacks the expected tenant context. Verify transaction managers, datasources, and connection handling modes—especially for JDBC helpers outside JPA.

### 13.3. RLS Can Be Bypassed by Privileged Roles

In PostgreSQL, superusers and roles with `BYPASSRLS` bypass policies. Table owners have special behavior; `FORCE ROW LEVEL SECURITY` may be needed depending on your threat model.

Rules:

- Runtime applications must not run as superuser.
- Never grant `BYPASSRLS` to the app role.
- Audit grants and table ownership.
- Test with a production-equivalent role, not a DBA account.
- Policies must cover all tenant-scoped tables.
- Never let clients set arbitrary tenant contexts outside authenticated permissions.

RLS reduces the risk of native SQL forgetting `WHERE`, **yet does not replace role-based authorization or protect against abused DB credentials**.

## 14. Schema-per-Tenant and Connection Pools

A tenant-aware connection provider can set the schema when borrowing a connection:

~~~java
Connection acquireFor(String tenantId)
        throws SQLException {

    String schema =
            trustedRegistry.requireAllowedSchema(tenantId);

    Connection connection = dataSource.getConnection();

    try {
        connection.setSchema(schema);
        return connection;
    } catch (SQLException | RuntimeException ex) {
        connection.close();
        throw ex;
    }
}

void release(Connection connection) throws SQLException {
    try {
        connection.setSchema(defaultSchema);
    } finally {
        connection.close(); // Return connection to pool.
    }
}
~~~

This is only a **pseudo-skeleton**, not a full `MultiTenantConnectionProvider` implementation. Real providers must also implement metadata connection acquisition/release, exception semantics, and match JDBC driver capabilities.

### 14.1. Never Take Raw Schemas from Clients

Wrong:

~~~java
statement.execute("set search_path to " + requestTenant);
~~~

SQL identifiers cannot be bound like ordinary values in most DBMSs, and raw concatenation introduces SQL injection and wrong-schema bugs. Use a tenant registry/allowlist mapping trusted tenant IDs to valid schema names, matching driver APIs, and restricted DB grants.

### 14.2. Pool Reuse Can Leak Schemas

If an `alpha` connection returns to the pool still pointing to schema `alpha`, a `beta` request reusing it can read `alpha`. Therefore:

1. Always set the schema on every acquisition.
2. Reset schema/session state inside `finally` on release.
3. Handle errors during set/reset.
4. Restrict cross-schema permissions.
5. Test `alpha → beta → alpha` on the same pool.

### 14.3. Qualified SQL Overrides Current Schema

~~~sql
select * from beta.orders;
~~~

can still run while current schema is `alpha` if the DB role has privileges. `search_path` is not a full security guard if credentials allow cross-schema reads.

## 15. Database-per-Tenant and `DataSource` Routing

A routing component selects the datasource for an authenticated tenant:

~~~java
DataSource forTenant(String tenantId) {
    DatabaseConfig cfg =
            trustedRegistry.requireTenantDatabase(tenantId);

    return dataSourceRegistry.get(cfg.databaseKey());
}
~~~

This is architectural pseudocode.

Ensure:

- Never accept JDBC URLs from clients.
- Never fall back to a shared database when a tenant is missing.
- Connections never get assigned to the wrong tenant.
- Migrations and backups run against the right databases.
- Each DB's role is appropriately restricted.
- System-wide analytics run via a dedicated privileged path.
- Connection pool capacity and lifecycles scale cleanly as tenant counts grow.

Native SQL omitting `tenant_id` can be safe when DBs are genuinely isolated, yet **wrong routing turns that safety into a critical vulnerability**.

## 16. Spring JDBC and Write Paths Outside Hibernate

A service uses Hibernate for CRUD and `JdbcTemplate` for reporting:

~~~java
public long countOrders() {
    String tenantId =
            tenantContext.requireAuthorizedTenantId();

    return jdbcTemplate.queryForObject(
        """
        select count(*)
        from orders
        where tenant_id = ?
        """,
        Long.class,
        tenantId
    );
}
~~~

With shared tables, a tenant predicate is mandatory unless DB RLS enforces it. With schema/database strategies, `JdbcTemplate` must use the **right tenant-aware datasource/connection**, never implicitly inheriting the Session tenant just because JPA runs in the same method.

### 16.1. `@Transactional` Does Not Align All Resources to the Same Tenant

Spring `@Transactional` is coordinated by the configured transaction manager. If `EntityManager` uses a tenant-aware provider while a JDBC helper opens a connection from a different datasource, they may differ in:

- Physical database.
- Selected schema.
- Transaction boundary.
- Connection-local RLS settings.
- Authentication/role.

Verify exact resource ownership; never treat sharing an annotation as proof that external connectors share the same scope.

### 16.2. External Writers

These paths do not automatically apply Hibernate tenant isolation:

- DBA SQL scripts.
- ETL/import jobs.
- Stored procedures.
- JDBC batch loaders.
- Flyway/Liquibase data migrations.
- Legacy applications.
- Other microservices sharing the database.
- Scheduled jobs outside Spring/JPA.

They require tenant-aware DB permissions/RLS, predicates/connection selection, audit operation IDs, and affected-row checks. Never grant bypass privileges "so scripts run easily" and forget to revoke them.

## 17. Scheduled Jobs and Batch Processing

A scheduled task:

~~~java
@Scheduled(cron = "0 0 * * * *")
public void archiveOldOrders() {
    repository.archiveOldOrders();
}
~~~

has no HTTP security context by default. Without a trusted tenant, **fail or run an explicitly designed privileged workflow**—never pick a default tenant.

### 17.1. Single-Tenant Job

~~~java
public void archiveForTenant(String tenantId) {
    tenantJobRunner.runForAuthorizedTenant(
        tenantId,
        () -> archiveService.archiveOldOrders()
    );
}
~~~

`tenantJobRunner` is a hypothetical abstraction that verifies service identity, installs context, opens a dedicated transaction/Session, and cleans up.

### 17.2. Job Sweeping All Tenants

~~~text
for each tenantId from trusted registry:
    1. Create separate tenant scope.
    2. Open matching transaction and Session.
    3. Run job solely within that tenant.
    4. Commit or roll back.
    5. Close Session and clear tenant context.
    6. Proceed to next tenant.
~~~

Never flip `ThreadLocal` between iterations while reusing the same `EntityManager`. Across multi-database tenants needing system-wide all-or-nothing guarantees, one local JDBC transaction is insufficient; design orchestration/compensation explicitly.

### 17.3. Cross-Tenant Admin Is a Special Capability

A system-wide report or migration requires:

- A dedicated privileged service principal/role.
- Explicit tenant registry and scope.
- Review/audit workflows.
- Resource/batch limits.
- Matching DB permissions.
- Tests preventing regular users from calling privileged endpoints.

Never simply call `disableFilter("tenantFilter")` and run public repository APIs as if that were authorization.

## 18. Async, Thread Pools, and Tenant Context Leakage

`@Async` or Executor tasks are not guaranteed to inherit the originating request's `ThreadLocal` or transaction context.

~~~java
@Async
public void generateReport(Long reportId) {
    // Never assume the tenant ThreadLocal holds the right value.
}
~~~

Risks:

- Worker lacks a tenant ID.
- Thread pool reuses a thread holding the previous job's tenant.
- Tenant context changes while a Hibernate Session remains open on the old tenant.
- Passing a non-thread-safe `EntityManager` across threads.

### 18.1. Use Explicit Context Propagation

~~~java
public void generate(
        AuthorizedTenantScope scope,
        Long reportId
) {
    tenantRunner.run(scope, () -> {
        reportService.generate(reportId);
    });
}
~~~

`AuthorizedTenantScope` and `tenantRunner` are application-built abstractions. When using `ThreadLocal`, set and clean up inside `try/finally`. Pass immutable IDs/DTOs, never `Session`s or managed entity graphs across threads.

Reactive contexts use propagation mechanisms distinct from imperative `ThreadLocal`s; never force blocking Hibernate/JPA assumptions onto reactive pipelines.

## 19. Search, Storage, Caching, and Message Brokers

Hibernate does not govern the application's entire data plane.

### 19.1. Search Indexes

Document:

~~~json
{
  "tenantId": "alpha",
  "orderId": 120,
  "text": "customer note"
}
~~~

must be queried with a tenant filter or equivalent index/role isolation. Elasticsearch/OpenSearch do not automatically understand Hibernate's `@TenantId` annotation.

### 19.2. Object Storage

Keys can use namespaces:

~~~text
tenants/alpha/orders/120/invoice.pdf
tenants/beta/orders/120/invoice.pdf
~~~

Yet prefixes do not replace authorization. APIs issuing presigned URLs or downloading files must verify principal and ownership rather than accepting arbitrary object keys and returning blobs.

### 19.3. Message Payloads and Idempotency

~~~json
{
  "tenantId": "alpha",
  "orderId": 120,
  "eventType": "ORDER_CONFIRMED"
}
~~~

Consumers must verify message provenance, permissions/ownership, and include tenant in dedup keys if IDs are scoped. Untrusted clients or producers could spoof `tenantId`.

### 19.4. CSV/PDF Exports

Export jobs sometimes use JDBC/native SQL or analytics connectors. Tenant scope must be enforced in queries, report renderers, and file download authorization. A file sent to the wrong tenant cannot be rolled back like a DB transaction.

## 20. Defense in Depth

~~~mermaid
flowchart TD
    A["Authenticated request / approved job"] --> B["Authorize tenant membership"]
    B --> C["Trusted TenantContext"]
    C --> D["Hibernate ORM-scoped queries"]
    C --> E["Native/JDBC tenant predicates"]
    C --> F["DB transaction-local tenant setting"]
    D --> G["DB roles / RLS / tenant-aware constraints"]
    E --> G
    F --> G
    G --> H[("Tenant-scoped data")]
~~~

| Layer | Role |
| --- | --- |
| Authentication | Identifies principal/service |
| Membership/role checks | Permitted tenant selection and permitted actions |
| Trusted tenant context | Propagates verified identity |
| Hibernate `@TenantId`/routing | Scopes supported ORM operations |
| Scoped native/bulk SQL | Guards query paths outside entity lifecycle |
| RLS and DB grants | Blocks wrong-row access inside the database |
| Tenant-aware PK/FK/UNIQUE | Prevents cross-tenant relationships |
| Cache/search/storage scoping | Prevents non-ORM data leaks |
| Audit/monitoring | Tracks admin/cross-tenant access |
| Integration tests | Proves zero cross-tenant reads/writes |

No single layer absolves the others of their responsibilities. For instance, RLS does not work as intended if the app connects as superuser, and `@TenantId` does not protect an unscoped JDBC CSV export.

## 21. Testing with at Least Two Tenants

Single-tenant tests do not prove isolation. Create fixtures:

~~~text
Tenant alpha:
  customer externalCode C-001
  order id=100, code=SHARED-001, amount=100

Tenant beta:
  customer externalCode C-001
  order id=200, code=SHARED-001, amount=900
~~~

If a composite-key or schema model allows it, use identical local IDs to test `JOIN`s. With global IDs, attempt accessing `beta`'s ID from `alpha`'s context.

### 21.1. Testing Out-of-Tenant Reads

~~~java
@Test
void alphaCannotReadBetaOrder() {
    tenantTestScope.runAs("alpha", () -> {
        Optional<OrderDto> result =
                orderService.findById(betaOrderId);

        assertTrue(result.isEmpty());
    });
}
~~~

`tenantTestScope` is a hypothetical fixture opening the proper Session/transaction. Use a real ORM/database rather than mocking repositories alone.

### 21.2. Testing Out-of-Tenant Writes

- Invoke native/JPQL `UPDATE`/`DELETE` with `betaOrderId` inside `alpha` context.
- Expect zero `beta` rows altered.
- Read the `beta` row from a **fresh** `beta` tenant Session/connection.
- Verify affected row counts and error semantics.
- Never verify using the same stale L1 entity.

### 21.3. Testing Aggregates

Alpha total=100, Beta total=900. Alpha's `SUM` must return 100, not 1000. Test `COUNT`, `AVG`, joins, CTEs, and subqueries.

### 21.4. Testing Missing Tenant Context

Invoke a tenant-scoped API with no context. It must fail closed: throw an exception or have DB policy block reads/writes—never fall back to a real tenant.

### 21.5. Testing Connection/Thread Reuse

Run `alpha → beta → alpha` on the same pool. Verify schema resets, transaction-local RLS settings, and `ThreadLocal` cleanup. For database-per-tenant, verify datasource routing never hits the wrong target.

### 21.6. Testing RLS with the App Role

Superusers or table owners can bypass policies. Test using a role matching production, not a DB admin account.

### 21.7. Testing Paths Outside Hibernate

Beyond `findById`/HQL, test `JdbcTemplate`, native SQL, Spring Data `@Modifying`, scheduled jobs, report exports, search, storage, caches, and queue consumers whenever they touch tenant data.

## 22. Common Bugs and Resolutions

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| HQL works, native SQL leaks rows | Native statement missing tenant `WHERE` | Bind trusted tenant or apply DB RLS |
| `findById` sees `beta` under `alpha` | Missing ORM/DB isolation | Check mappings, Session tenant, filters, RLS |
| Job updates all tenants | Missing trusted tenant context | Explicit per-tenant job scope |
| `@Modifying` updates too many rows | Bulk `UPDATE` missing tenant predicate | Scope DML, check row count, test |
| `COUNT` exposes system-wide total | Count query forgot tenant | Keep identical tenant/business scope |
| `JOIN` returns `beta` customer | Join missing tenant key | Tenant-aware `JOIN` and composite FK |
| `alpha` schema leaks to `beta` | Pool failed to reset schema | Set/reset connection state |
| RLS fails to block | App role bypasses or bad policy | Restrict grants, `FORCE` RLS where needed |
| `@Async` sees stale tenant | `ThreadLocal` leak | Explicit propagation + cleanup |
| Cache serves `alpha` content to `beta` | Cache key lacks tenant | Keys with tenant/security context |
| Native `INSERT` creates wrong-tenant row | Ownership taken from client | Trusted server context + `WITH CHECK` |
| `@Filter` forgotten | Weak convention | Strong Session boundaries + DB guards |
| Migration modifies multiple tenants | Unscoped non-ORM script | Review SQL, audit, test DB |
| Exported file leaks data | Unscoped non-ORM query/storage permissions | Scope entire export pipeline |

## 23. Review Checklist for Every New Query

1. Are participating tables global or tenant-scoped?
2. Does tenant identity come from a trusted principal/service or raw request?
3. Is the strategy database, schema, `@TenantId`, `@Filter`, or RLS?
4. Is this HQL/Criteria query shape genuinely scoped?
5. Do native SQL/`JDBC` paths have tenant predicates or DB guards?
6. Do `JOIN`s preserve matching tenant ownership?
7. Do subqueries/CTEs/aggregates filter by tenant?
8. Do data queries and count queries share the same tenant scope?
9. Do `UPDATE`/`DELETE` limit affected rows to the right tenant?
10. Are affected counts checked and "not found" handled properly?
11. Could clients spoof `tenant_id` on `INSERT`?
12. Do DB PK/FK/`UNIQUE` constraints block cross-tenant references?
13. Does bulk DML bypass callbacks/versioning/auditing?
14. Do cache keys include tenant and permission dimensions?
15. Could `Session`/`EntityManager` be reused across tenants?
16. Does the connection pool reset schema/tenant session state?
17. Do async/scheduled paths carry explicit context?
18. Are external search/storage/queue/report exports scoped?
19. Does cross-tenant admin access have a privileged boundary and audit trail?
20. Do tests cover at least two tenants with negative read/write cases?

## 24. Practice Exercises

### Exercise 1 — HQL

An entity has a `tenantId` field without `@TenantId`, `@Filter`, or RLS:

~~~java
em.createQuery(
    "from PurchaseOrder o where o.status = :status",
    PurchaseOrder.class
);
~~~

Is this query safe? Rewrite it with a trusted tenant predicate.

### Exercise 2 — Native Result Mapping

~~~java
em.createNativeQuery(
    "select * from orders",
    PurchaseOrder.class
);
~~~

Why does passing the entity class not automatically apply a tenant `WHERE` clause?

### Exercise 3 — Bulk `DELETE`

~~~sql
delete from orders where status='CANCELLED';
~~~

If the table is shared across multiple tenants, what happens? Rewrite as a scoped `DELETE` and propose an integration test verifying `beta` remains untouched.

### Exercise 4 — Aggregate Leak

An outer `SELECT` filters `alpha`, while a subquery computes `AVG` across all orders. Does it leak `beta`'s data? Fix the subquery.

### Exercise 5 — `JOIN`

Customers `alpha` and `beta` both have local ID `10`, and an `alpha` Order references `customer_id = 10`. What can a `JOIN` by ID alone return? Add the tenant predicate and composite FK.

### Exercise 6 — Schemas and Pools

A connection retaining current schema `alpha` is borrowed by a `beta` request. Describe the risk and how to set/reset safely.

### Exercise 7 — PostgreSQL RLS

Write an RLS policy using `current_setting('app.tenant_id', true)`; distinguish `USING` and `WITH CHECK`; explain why testing as superuser is unreliable.

### Exercise 8 — Spring Data `@Modifying`

Does `clearAutomatically=true` guarantee only the current tenant is updated? Why or why not?

### Exercise 9 — Caching

A `@Cacheable` method returns recent orders, yet the cache key omits the tenant. `alpha` calls first, `beta` second. What can happen?

### Exercise 10 — Async

Why can `@Async` lose tenant context? Design a way to pass verified scope and clean up `ThreadLocal`.

### Exercise 11 — Cross-Tenant Admin

Why should you never disable a tenant filter inside a public service? Propose a privileged reporting path with separate auditing.

### Exercise 12 — Database-per-Tenant

When the schema has no `tenant_id` column, what does native SQL safety depend on? Name three connection routing bugs worth testing.

### Exercise 13 — Client Spoofing Tenant

A principal belongs to `alpha` yet the HTTP body carries `tenantId=beta`. How should the service respond? How does DB RLS `WITH CHECK` help?

### Exercise 14 — Multi-Tenant Backfill

A job runs across 100 tenants. Describe a loop giving each tenant a separate Session/transaction, tenant registry lookup, and affected-row logging.

### Exercise 15 — Negative Tests

Design integration tests proving `alpha` cannot read, update, or delete `betaOrderId`. Why is testing `SELECT` alone insufficient?

**Hints:** (1) unsafe without scoping; (2) result mapping does not rewrite SQL; (3) add tenant `WHERE`; (4) yes, needs correlated aggregate; (5) composite tenant/id; (6) schema state leak; (7) use restricted app role; (8) only clears L1; (9) tenant-aware cache key; (10) explicit worker scope; (11) privileged boundary; (12) datasource routing; (13) never trust input; (14) independent per tenant; (15) test both reads and writes.

## 25. References

- [Hibernate ORM 6.6 User Guide](https://docs.hibernate.org/orm/6.6/userguide/html_single/Hibernate_User_Guide.html): multi-tenancy, `@TenantId`, Hibernate filters, Session, and query handling.
- [Hibernate ORM 6.6 HQL Reference](https://docs.hibernate.org/orm/6.6/querylanguage/html_single/Hibernate_Query_Language.html): `JOIN`, subqueries, aggregates, and bulk DML.
- [Hibernate ORM 6.6 Javadocs](https://docs.hibernate.org/orm/6.6/javadocs/): `CurrentTenantIdentifierResolver`, `MultiTenantConnectionProvider`, and Session builder APIs.
- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/): JPQL/Criteria, bulk queries, and persistence contexts.
- [Spring Data JPA Reference](https://docs.spring.io/spring-data/jpa/reference/jpa/query-methods.html): repository queries, native SQL, and `@Modifying`.
- [Spring Framework Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative.html): transaction boundaries and resource coordination.
- [PostgreSQL Row Security Policies](https://www.postgresql.org/docs/current/ddl-rowsecurity.html): RLS `USING`/`WITH CHECK` and bypass privileges.
- [PostgreSQL Configuration Functions](https://www.postgresql.org/docs/current/functions-admin.html): `current_setting` and `set_config`.
- [OWASP API Security](https://owasp.org/API-Security/): broken object-level authorization.

**Conclusion:** tenant isolation cannot rely on reminders to "remember `WHERE`." HQL/JPQL/Criteria can be properly scoped when Hibernate multi-tenancy is configured correctly, yet **native SQL, bulk DML, JDBC, background jobs, and external services do not automatically inherit every entity restriction**. With shared tables, use trusted tenant contexts, scoped predicates/joins/subqueries, tenant-aware database constraints, and consider RLS. With schema/database-per-tenant, guard connection routing, privileges, and pool cleanup. Above all, test with at least two tenants across every read, write, aggregate, and export path; access lacking a tenant context must **fail safely** rather than inadvertently exposing all data.

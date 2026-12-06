# Distinguishing Shared Tables, Separate Schemas, and Separate Databases for Multiple Organizations

A SaaS application typically serves multiple **organizations**, such as multiple companies using the same order management system. Each organization has its own users, orders, customers, and configuration. In a **multi-tenancy** architecture, each organization is commonly called a **tenant**.

The same business use case—"retrieving a list of orders"—can be implemented using three very different storage approaches:

1. **Shared tables (discriminator-based)**: all organizations are stored in the same tables, with each row having a `tenant_id`.
2. **Schema-per-tenant**: organizations reside in the same database, but each organization has its own schema with separate tables.
3. **Database-per-tenant**: each organization has its own database, and the application selects the corresponding connection source.

Hibernate supports all three approaches, but **how tenants are distinguished in SQL, how JDBC connections are provisioned, the level of data isolation, and operational costs** are not the same. Choosing a model is not just changing a single property: it affects foreign keys, unique constraints, indexes, transactions, caching, migrations, backups, provisioning new tenants, and security.

The goal of this lesson is to help accurately distinguish the three models, understand how Hibernate ORM handles `tenantIdentifier`, know where to implement `@TenantId` or `MultiTenantConnectionProvider`, and choose an approach based on workload characteristics rather than customer count alone.

---

## 1. What Is a Tenant, and How Does a Tenant Differ from a User?

Suppose a SaaS has three companies:

```text
Tenant: company-a
  User: alice
  User: bob
  Orders: A-001, A-002, ...

Tenant: company-b
  User: bob
  Orders: B-001, B-002, ...

Tenant: company-c
  User: carol
  Orders: C-001, ...
```

A `User` can belong to one or more tenants, and two tenants can have the same username. Therefore:

- **User identity** answers "who is performing the operation?".
- **Tenant identity** answers "whose organization's data is being accessed?".
- **Authorization** answers "is this person allowed to operate on this specific tenant and object?".
- **Database isolation** determines by what mechanism data is stored and separated.

An HTTP header `X-Tenant-Id: company-b` **does not prove by itself** that the sender is authorized to access `company-b`. The system must resolve the tenant from an authenticated source, verify membership/roles, and only then open a Hibernate session with the corresponding tenant.

### 1.1. Multi-Tenancy Is Not Synonymous with Many Users

An application with 100,000 users where all data belongs to a single organization may not be multi-tenant. Conversely, an application with three organizations, each with only one user, still has tenant data isolation requirements.

### 1.2. A Tenant Does Not Necessarily Equal a Legal Company

One customer may have multiple workspaces/tenants; one tenant may contain multiple branches. What matters is that the **data isolation boundary** is clearly defined by the product contract, not merely naming a field `organizationId`.

### 1.3. A Query Request

Service logic:

```java
public List<PurchaseOrder> recentOrders() {
    return entityManager.createQuery(
        """
        select o
        from PurchaseOrder o
        order by o.createdAt desc
        """,
        PurchaseOrder.class
    )
    .setMaxResults(20)
    .getResultList();
}
```

HQL code does not necessarily hardcode the tenant name into the query text. Hibernate will use the tenant context according to the configured model; however, how the tenant condition is applied **differs across the three models**, and special attention is required for native SQL.

## 2. Viewing the Three Models on One Diagram

```mermaid
flowchart TD
    U["SaaS Application + Tenant Resolver"] --> A["Shared table"]
    U --> B["Schema per tenant"]
    U --> C["Database per tenant"]
    A --> A1["DB saas"]
    A1 --> A2["orders: tenant_id + columns"]
    B --> B1["DB saas"]
    B1 --> B2["schema company_a / orders"]
    B1 --> B3["schema company_b / orders"]
    C --> C1["DB company_a / orders"]
    C --> C2["DB company_b / orders"]
```

### 2.1. Shared-Table Model

```text
database: saas
schema: public

orders
+----+-----------+----------+--------+
| id | tenant_id | code     | amount |
+----+-----------+----------+--------+
|  1 | company-a | A-001    | 100.00 |
|  2 | company-b | B-001    | 220.00 |
|  3 | company-a | A-002    |  80.00 |
+----+-----------+----------+--------+
```

Logical SQL requiring isolation:

```sql
SELECT *
FROM orders
WHERE tenant_id = :tenantId
ORDER BY id DESC;
```

If a tenant condition is forgotten in a query path not protected by Hibernate, there is a risk of reading another organization's data by mistake.

### 2.2. Schema-per-Tenant Model

```text
database: saas

company_a.orders
+----+------+--------+
| id | code | amount |
+----+------+--------+
|  1 | A-001| 100.00 |
+----+------+--------+

company_b.orders
+----+------+--------+
| id | code | amount |
+----+------+--------+
|  1 | B-001| 220.00 |
+----+------+--------+
```

The application uses connection/query context pointing to the tenant's right schema. The SQL can still be:

```sql
SELECT * FROM orders ORDER BY id DESC;
```

However, `orders` is resolved to `company_a.orders` or `company_b.orders` based on connection/schema selection. Data does not reside in the same physical table.

### 2.3. Database-per-Tenant Model

```text
database: saas_company_a
  schema: public
  table: orders

database: saas_company_b
  schema: public
  table: orders
```

Hibernate selects a connection to the database of `company-a` or `company-b`. The SQL table name can be identical, while the connection source is completely different.

**Key takeaway:** *shared-table* isolates via row predicates; *schema-per-tenant* isolates via table namespaces; *database-per-tenant* isolates via database connection targets.

## 3. Overview Comparison Table

| Criterion | Shared table | Schema-per-tenant | Database-per-tenant |
|---|---|---|---|
| Physical tables | One set of tables | One set of tables per schema | One set of tables per database |
| Tenant column in business tables | Usually required | Usually not needed | Usually not needed |
| JDBC connection | Can use a shared pool | Shared pool or schema management per connection | Usually routes to the tenant's pool/database |
| Cost of a new tenant | Low | Create schema + tables/migrations | Provision DB + credentials/pool + migrations |
| Migrations | One shared schema | N schemas must stay in sync | N databases must stay in sync |
| Data isolation level | Logical/row-level | Namespace/schema-level | Database-level |
| Risk of missing tenant predicate | High in hand-written SQL | Lower, but still risks wrong schema selection | Lower, but still risks wrong routing |
| Per-tenant backup/restore capability | Harder | Moderate, depends on DBMS | Usually more convenient |
| Scaling many small tenants | Usually good | Must account for many schemas/objects | Easily leads to too many pools/DBs |
| Scaling one very large tenant | Possible noisy-neighbor | Shared database resources | Can allocate dedicated resources |
| Cross-tenant reporting | Can query the same table with controls | Requires cross-schema queries or result aggregation | Requires cross-DB / data warehouse |
| Per-tenant configuration tuning | More limited | Partial | More flexible |
| DBMS portability | Tenant predicate is universal | Schema semantics vary across DBMSs | DataSource routing is fairly universal |
| Hibernate mechanism | `@TenantId` (Hibernate 6+) | `MultiTenantConnectionProvider` on Hibernate 6.x; mapper in 7.1+ | `MultiTenantConnectionProvider` |

No column is inherently "best." A SaaS with thousands of small tenants will prioritize operations differently from a platform serving a few enterprise customers with strict legal isolation requirements.

## 4. Important Boundary: One Hibernate Session Is Bound to One Tenant

Hibernate identifies a tenant via the **tenant identifier** of a `Session`/`EntityManager`. A Session is opened for a specific tenant and must not be switched to another tenant mid-lifecycle.

Native Hibernate example:

```java
try (Session session = sessionFactory
        .withOptions()
        .tenantIdentifier("company-a")
        .openSession()) {

    List<PurchaseOrder> orders =
        session.createSelectionQuery(
            "from PurchaseOrder",
            PurchaseOrder.class
        ).getResultList();
}
```

JPA API example with a Hibernate-specific hint:

```java
import org.hibernate.jpa.HibernateHints;

EntityManager em = entityManagerFactory.createEntityManager(
    Map.of(
        HibernateHints.HINT_TENANT_ID,
        "company-a"
    )
);

try {
    // JPA operations in tenant company-a.
} finally {
    em.close();
}
```

Here `HibernateHints.HINT_TENANT_ID` is a Hibernate extension, not a portable JPA constant across all providers.

### 4.1. Tenant Identifier Must Be Known Before the Session Opens

Do not:

1. Open a default EntityManager.
2. Load a `company-a` entity.
3. Change a ThreadLocal `tenantId` to `company-b`.
4. Continue querying in the same EntityManager.

The identity map, pending changes, collections, and JDBC routing may still be bound to the old tenant. A new tenant identifier does not mean all managed entities "move house."

**Every business operation must use a fixed tenant from the start of the transaction/session.** To access another tenant, open the appropriate context/transaction properly with explicit authorization.

### 4.2. Tenant Context and Security Context Are Two Separate Things

A tenant resolver can read an authenticated tenant, but it does not replace checking:

- Does the user belong to that tenant?
- Do they have permission to view that data?
- Do they have cross-tenant admin privileges?
- Is the tenant active or suspended?

A `company-a` Session is a data boundary, not proof that all queries are authorized at the record/role level.

## 5. Hibernate 6: Three Models and Practical APIs

Hibernate ORM 6.0 simplified multi-tenancy configuration:

- When using `MultiTenantConnectionProvider`, Hibernate understands that selecting a connection per tenant is the provider's responsibility. For this mechanism, schema- and database-based multitenancy work similarly.
- When using `@TenantId`, Hibernate recognizes the discriminator/row-based multitenancy model.
- Hibernate 5 examples using `hibernate.multiTenancy` or the `MultiTenancyStrategy` enum **should not be copied to Hibernate 6**; those old settings/types have been removed or ignored.

Key settings in Hibernate 6:

```properties
hibernate.tenant_identifier_resolver=...
hibernate.multi_tenant_connection_provider=...
```

In Spring Boot applications, instances are typically passed via `HibernatePropertiesCustomizer` or the corresponding configuration mechanism rather than arbitrarily typing class names in properties.

**Version note:** Hibernate **7.1+** additionally introduces `TenantSchemaMapper` and the `hibernate.multi_tenant.schema_mapper` setting for schema-based multitenancy. This does not mean Hibernate 6.x has the same API or that 7.x must use a provider for schemas the same way 6.x does.

## 6. Shared-Table: One Table Containing Data for Multiple Organizations

With the shared-table model, nearly every tenant-owned entity must have a `tenant_id` column.

Conceptual DDL:

```sql
CREATE TABLE purchase_orders (
    id BIGINT PRIMARY KEY,
    tenant_id VARCHAR(64) NOT NULL,
    order_code VARCHAR(40) NOT NULL,
    status VARCHAR(24) NOT NULL,
    created_at TIMESTAMP NOT NULL
);

CREATE INDEX ix_orders_tenant_created
    ON purchase_orders (tenant_id, created_at);

CREATE UNIQUE INDEX uk_orders_tenant_code
    ON purchase_orders (tenant_id, order_code);
```

Data for `company-a` and `company-b` are mixed in the table, yet different tenants can use the same `order_code` because uniqueness is enforced on the `(tenant_id, order_code)` pair.

### 6.1. Hibernate 6 `@TenantId`

Hibernate 6 provides the annotation:

```java
import org.hibernate.annotations.TenantId;

@Entity
@Table(
    name = "purchase_orders",
    uniqueConstraints = {
        @UniqueConstraint(
            name = "uk_orders_tenant_code",
            columnNames = {"tenant_id", "order_code"}
        )
    },
    indexes = {
        @Index(
            name = "ix_orders_tenant_created",
            columnList = "tenant_id, created_at"
        )
    }
)
public class PurchaseOrder {
    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @TenantId
    @Column(name = "tenant_id", nullable = false, updatable = false)
    private String tenantId;

    @Column(name = "order_code", nullable = false, length = 40)
    private String orderCode;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    protected PurchaseOrder() {}
}
```

`@TenantId` designates the property holding the tenant identifier. When a new entity is persisted, Hibernate populates it with the Session's tenant ID value. When querying entities through supported ORM mechanisms, Hibernate applies tenant restrictions for those entities.

HQL example:

```java
List<PurchaseOrder> orders = session
    .createSelectionQuery(
        "from PurchaseOrder o order by o.createdAt desc",
        PurchaseOrder.class
    )
    .getResultList();
```

Conceptual SQL:

```sql
SELECT ...
FROM purchase_orders o
WHERE o.tenant_id = ?
ORDER BY o.created_at DESC;
```

The `?` placeholder receives the Session's tenant ID. Actual SQL depends on the Hibernate version, mapping, query shape, and Dialect.

### 6.2. Do Not Populate `tenantId` from a Request DTO

Wrong across the trust boundary:

```java
PurchaseOrder order = new PurchaseOrder();
order.setTenantId(request.tenantId());
entityManager.persist(order);
```

If the request sends a different tenant ID, it can cause an error or a cross-tenant security issue in a self-managed tenant field mechanism. With `@TenantId`, the field should be managed according to the Session tenant; do not expose a setter from user input.

### 6.3. `@TenantId` Is Not Standard Jakarta Persistence

`@TenantId` belongs to `org.hibernate.annotations`, not `jakarta.persistence`. If the application needs to migrate to another JPA provider, the discriminator mechanism must be redesigned using filters, query predicates, DB row-level security, or a repository abstraction.

Prefer direct Hibernate support when the application commits to Hibernate ORM; however, you must verify the behavior of every query path that bypasses ORM.

## 7. Shared-Table: Primary Keys and Uniqueness

There are two common ID strategies.

### 7.1. Table-Wide Unique ID

```sql
CREATE TABLE customers (
    id BIGINT PRIMARY KEY,
    tenant_id VARCHAR(64) NOT NULL,
    customer_code VARCHAR(40) NOT NULL,
    UNIQUE (tenant_id, customer_code)
);
```

If `id` is a globally unique sequence/UUID, `Customer#100` is physically a single unique row. Still, **lookup by ID must respect the tenant context**, because an ID is not an access permission.

Advantages:

- Simple `@Id Long id` mapping.
- Foreign keys can use `customer_id`.
- ID uniqueness does not collide across tenants.

Drawbacks: a schema FK solely on `customer_id` **does not enforce that the Order's tenant matches the Customer's tenant** if the application writes buggy SQL.

### 7.2. Composite Key per Tenant

DDL:

```sql
CREATE TABLE customers (
    tenant_id VARCHAR(64) NOT NULL,
    local_id BIGINT NOT NULL,
    customer_code VARCHAR(40) NOT NULL,
    PRIMARY KEY (tenant_id, local_id),
    UNIQUE (tenant_id, customer_code)
);

CREATE TABLE purchase_orders (
    tenant_id VARCHAR(64) NOT NULL,
    local_id BIGINT NOT NULL,
    customer_local_id BIGINT NOT NULL,
    PRIMARY KEY (tenant_id, local_id),
    FOREIGN KEY (tenant_id, customer_local_id)
        REFERENCES customers (tenant_id, local_id)
);
```

An FK containing `tenant_id` lets the DB block an order belonging to `company-a` from referencing a customer of `company-b` even if there is an application bug. This is an important integrity safeguard.

However, composite PK/FKs make JPA mappings (`@EmbeddedId`, `@MapsId`, `@JoinColumns`), indexes, joins, and integration contracts more complex.

### 7.3. Using Global IDs While Still Having Tenant-Aware FKs

You can keep `id` globally unique while declaring a unique key `(tenant_id, id)` on the parent table to create a composite FK from the child table. This keeps Hibernate identity mapping simpler in some places while the DB schema FK still guarantees the same tenant.

Illustrative SQL:

```sql
ALTER TABLE customers
ADD CONSTRAINT uk_customers_tenant_id UNIQUE (tenant_id, id);

ALTER TABLE purchase_orders
ADD CONSTRAINT fk_orders_customer_same_tenant
FOREIGN KEY (tenant_id, customer_id)
REFERENCES customers (tenant_id, id);
```

`@JoinColumns` and `updatable`/`insertable` flags must be designed carefully if a tenant column participates in multiple mappings. Do not merely add a composite FK in a migration while skipping mapping ownership/cascade tests.

### 7.4. Business Keys Must Be Scoped per Tenant

For example, an email is unique **within each tenant**:

```sql
UNIQUE (tenant_id, email)
```

which differs from:

```sql
UNIQUE (email)
```

The second option prevents two organizations from having the same email, which may be incorrect for the business domain. Conversely, a key that needs to be globally unique across the entire system (such as a public slug) must have an explicit global constraint.

## 8. Shared-Table: Indexes Almost Always Need Tenant as the Leading Key

If a common query is:

```sql
SELECT id, order_code
FROM purchase_orders
WHERE tenant_id = ?
  AND status = ?
ORDER BY created_at DESC
LIMIT 20;
```

a composite B-tree index can be:

```sql
CREATE INDEX ix_orders_tenant_status_created
ON purchase_orders (tenant_id, status, created_at DESC);
```

The tenant column should usually be near the front of a composite index when most queries always filter by tenant; however, this is **not a rigid rule for every index**. Workloads with cross-tenant admin reporting, different filter cardinalities, and specific DB optimizers may require different indexes.

### 8.1. Some Consequences of Shared-Table

- One large tenant can occupy the majority of rows/index pages.
- Vacuum/reindex/stats run on the shared DB.
- A query missing a tenant condition can scan a massive amount of data.
- Partitioning by tenant or time can help at large scale but increases operational complexity.
- `tenantId` type and collation affect index size; UUID vs `VARCHAR` has trade-offs.

### 8.2. Do Not Create One Index per Tenant When Tenant Count Is Large

Creating a separate partial index per tenant can cause DDL/object count explosion. Shared composite indexes, proven partitioning strategies, or moving extremely large tenants to dedicated storage are generally preferred.

### 8.3. Database RLS as an Additional Defense Layer

PostgreSQL supports Row-Level Security (RLS) and `CREATE POLICY`:

```sql
-- Illustrative PostgreSQL code, not yet a complete production configuration.
ALTER TABLE purchase_orders ENABLE ROW LEVEL SECURITY;

CREATE POLICY tenant_isolation_policy
ON purchase_orders
USING (
    tenant_id = current_setting('app.tenant_id', true)
);
```

For RLS to be effective, you must design how tenant session variables are set, configure database roles, and handle connection reuse/transaction scope. Do not trust `SET app.tenant_id` from an untrusted client, and do not assume an application DB role with owner/bypass RLS privileges will be blocked by the policy.

**RLS is defense in depth**; it does not replace `@TenantId`/authorized tenant resolution or the responsibility to test.

## 9. Shared-Table: Limitations of `@TenantId`

A crucial statement in the Hibernate documentation: **native SQL is not automatically filtered by tenant ID** via `@TenantId`.

Dangerous example:

```java
List<Object[]> rows = entityManager.createNativeQuery(
    "select id, order_code from purchase_orders"
).getResultList();
```

If using shared tables and relying solely on `@TenantId`, a native query can return rows from multiple tenants.

You must proactively add the tenant condition, for example:

```java
List<Object[]> rows = entityManager.createNativeQuery(
    """
    select id, order_code
    from purchase_orders
    where tenant_id = :tenantId
    """
)
.setParameter("tenantId", trustedTenantId)
.getResultList();
```

`trustedTenantId` must match the authenticated tenant identity of the Session/transaction.

### 9.1. Write Paths That Bypass the Entity Lifecycle

Be careful with:

- Native SQL `UPDATE`, `DELETE`, `INSERT`.
- Shared `JdbcTemplate` usage.
- Stored procedures/functions.
- Bulk imports, migrations, ETL jobs.
- Reporting tool queries.
- DB admin scripts.
- Another service writing to the same database.

These paths can bypass Hibernate `@TenantId` completely.

### 9.2. Bulk HQL/Criteria DML

Do not infer from SELECT behavior that every variant of bulk HQL/Criteria UPDATE/DELETE and every Hibernate version are equally protected across custom query paths. For bulk DML, always inspect the generated SQL for your ORM version, tenant predicate binding, row count, and transactional correctness.

For critical business operations, you can write an explicit tenant condition with a trusted ID as an extra safety layer when the query design allows; avoid confusing the active tenant context.

### 9.3. Entities Without `@TenantId`

A tenant-specific entity missing `@TenantId` may not receive discriminator filtering automatically as expected. Review the entire model: entities, associations, join tables, and global/reference tables.

Not every table is tenant-specific. For instance, `countries` is a global reference table that can be shared. Clearly distinguish intentional **global data** from **tenant data** so sensitive data is not overlooked.

## 10. Shared-Table: Join Tables and Many-to-Many Relationships

For example, users belonging to multiple tenants and multiple groups:

```text
users
groups
user_groups
```

If `groups` is tenant-specific, the `user_groups` table must ensure it does not link a user/group from the wrong tenant.

A schema could use:

```sql
CREATE TABLE tenant_groups (
    tenant_id VARCHAR(64) NOT NULL,
    group_id BIGINT NOT NULL,
    PRIMARY KEY (tenant_id, group_id)
);

CREATE TABLE tenant_user_groups (
    tenant_id VARCHAR(64) NOT NULL,
    user_id BIGINT NOT NULL,
    group_id BIGINT NOT NULL,
    PRIMARY KEY (tenant_id, user_id, group_id),
    FOREIGN KEY (tenant_id, group_id)
        REFERENCES tenant_groups(tenant_id, group_id)
);
```

If `user_id` is a global identity, separate FK/authorization rules for tenant membership must be designed. Do not assume Hibernate many-to-many relationships automatically add tenant conditions to every junction table when the schema/association mapping lacks the necessary information.

With the shared-table model, **cross-tenant references** are a dreaded class of data bugs: a query might filter the root by tenant yet join to a row of another tenant if the FK/association is misdesigned. Testing relationships and DB constraints is vital.

## 11. Schema-per-Tenant: Each Tenant Has Its Own Namespace

PostgreSQL example:

```sql
CREATE SCHEMA company_a;
CREATE SCHEMA company_b;

CREATE TABLE company_a.purchase_orders (
    id BIGINT PRIMARY KEY,
    order_code VARCHAR(40) NOT NULL
);

CREATE TABLE company_b.purchase_orders (
    id BIGINT PRIMARY KEY,
    order_code VARCHAR(40) NOT NULL
);
```

Both tables can have the same PK `id=1` without collision because they reside in different schemas.

In this model, Java entities usually **do not need `@TenantId`** on every table, because Hibernate connects and queries against the tenant's schema.

### 11.1. Advantages

- Data is separated by schema namespace.
- Each schema has its own indexes, sequences, and constraints.
- The same identifiers or business keys can be used across tenants.
- Some database tools allow permission management per schema.
- No need to add tenant predicates to every ordinary business query.

### 11.2. Trade-offs

- Object count grows with the number of tenants: tables, indexes, sequences, constraints.
- Migrations must run for each schema.
- DB-level shared CPU/memory/storage/locks still create noisy-neighbor effects.
- Cross-schema/reporting queries require deliberate design and permissions.
- Some DBMSs define "schema" differently; for example, MySQL treats database and schema nearly synonymously.
- Connection/schema state leaks between tenants if the provider does not reset properly.

### 11.3. Do Not Hardcode Schema in Entity Mappings

If all tenants share the same Java entity class:

```java
@Table(name = "purchase_orders")
public class PurchaseOrder { /* ... */ }
```

Do not attach:

```java
@Table(schema = "company_a", name = "purchase_orders")
```

because doing so pins the entity to one schema and prevents routing `company-b` dynamically according to the Session tenant.

Hibernate needs to know how to select the right schema on the JDBC connection or via a mapper depending on the version.

## 12. Schema-per-Tenant in Hibernate 6.x

In Hibernate 6.x, documentation describes `MultiTenantConnectionProvider` as usable for **schema-based** or **database-based** multitenancy. Hibernate requests a connection corresponding to the tenant; the provider can select the schema on the same DataSource.

Diagram:

```mermaid
sequenceDiagram
    participant A as Application
    participant H as Hibernate Session
    participant P as MultiTenantConnectionProvider
    participant Pool as JDBC Pool
    participant DB as DB / schemas
    A->>H: Open Session tenant=company-a
    H->>P: getConnection(company-a)
    P->>Pool: Borrow Connection
    P->>DB: Select schema company_a
    P-->>H: Connection pointing to correct schema
    H->>DB: SELECT purchase_orders
    DB-->>H: Rows from company_a
    H->>P: releaseConnection(company-a, conn)
    P->>DB: Restore/reset schema
    P->>Pool: Return Connection
```

### 12.1. The `MultiTenantConnectionProvider` Interface

Key methods of the contract in Hibernate 6.x include:

```java
getAnyConnection()
releaseAnyConnection(Connection connection)

getConnection(tenantIdentifier)
releaseConnection(tenantIdentifier, Connection connection)

supportsAggressiveRelease()
```

It also includes methods from `Wrapped`/SPI that implementations must satisfy. The interface may have generic type/return signatures that vary by release; the listing above illustrates **API intent**, not a complete compilable class.

### 12.2. What Is `getAnyConnection` Used For?

Hibernate needs a connection during bootstrap to read `DatabaseMetaData` and configure providers. At this point, there may **not be a tenant ID yet**.

`getAnyConnection()` returns a suitable connection for reading metadata, and `releaseAnyConnection()` releases it. Do not blindly read a tenant context from an HTTP ThreadLocal during application startup.

For tenants with differing DB schemas/types, using a single sample tenant to fetch metadata may be insufficient. Single-`SessionFactory` multi-tenancy generally assumes tenants have compatible schemas.

### 12.3. Selecting Schema on a JDBC Connection

One JDBC approach:

```java
String oldSchema = connection.getSchema();
connection.setSchema(mappedSchemaName);
```

`mappedSchemaName` must be mapped from the tenant ID by a **server-side tenant registry**, never taken directly from a request header. The driver/DBMS must support `setSchema` appropriately.

When returning the connection to the pool:

```java
connection.setSchema(originalSchema);
```

or reset it to a deterministic default schema for the pool. If not reset, a `company-a` connection could be reused for `company-b` on the next borrow.

### 12.4. Do Not Concatenate Arbitrary Schema Names into SQL Strings

Dangerous:

```java
statement.execute(
    "SET search_path TO " + request.getHeader("X-Tenant")
);
```

A schema name is an SQL identifier and cannot be protected simply with bind parameters like ordinary data values. You need an **ID → provisioned schema name whitelist/registry**, proper DBMS quoting or appropriate JDBC APIs, and input validation.

### 12.5. Mandatory Connection Cleanup

If a business query throws an exception:

1. The connection must still be released/reset.
2. Never return a connection with `company-a`'s schema to the shared pool while state has not been reset.
3. If resetting fails, the connection may need to be discarded/evicted rather than returned to another tenant.
4. Tests should run multiple requests alternating tenants on a small pool size to detect bugs.

This is a **security isolation** issue, not just a memory leak.

## 13. Hibernate 7.1+: `TenantSchemaMapper`

Hibernate 7.1 includes the `TenantSchemaMapper` API along with the setting:

```properties
hibernate.multi_tenant.schema_mapper=...
```

Its purpose is to map from a tenant identifier to a schema name. According to Hibernate 7.1 documentation, Hibernate can use `Connection.setSchema(String)` on newly acquired JDBC connections based on that mapping.

**Conceptual** example, not code for Hibernate 6.x:

```text
tenantId = "company-a"
       |
       v
TenantSchemaMapper
       |
       v
schemaName = "company_a"
       |
       v
Connection.setSchema("company_a")
```

Points to remember:

- `TenantSchemaMapper` is an API **from 7.1 onward**; Hibernate 6.6 does not have this same interface.
- Do not combine a custom schema-changing connection provider and a schema mapper without reading the release's coordination contract.
- Verify how schema state is reset, driver support, tenant registry, and the JDBC pool.
- Do not confuse `TenantSchemaMapper` with `CurrentTenantIdentifierResolver`: one maps tenant → schema, the other determines the current tenant.

When upgrading Hibernate 6 to 7.1+, a schema-per-tenant implementation can consider the new API, though it does not necessarily have to be rewritten if the current provider still works and is thoroughly tested.

## 14. Database-per-Tenant: Each Organization Has Its Own Database

Example:

```text
Tenant company-a
  JDBC URL: jdbc:postgresql://db-a:5432/app
  Pool A: 10 connections

Tenant company-b
  JDBC URL: jdbc:postgresql://db-b:5432/app
  Pool B: 10 connections
```

In Hibernate, `MultiTenantConnectionProvider` is responsible for:

1. Receiving the Session's `tenantIdentifier`.
2. Looking up the trusted configuration/registry.
3. Selecting the right `DataSource` or connection pool.
4. Returning the connection to Hibernate.
5. Upon release, returning it to the right pool.

A tenant column does not need to be added to every table if the database contains only one tenant's data; however, tenant metadata can still be stored in some tables to support tracing, export, or business rules.

### 14.1. Routing Diagram

```mermaid
flowchart LR
    R["HTTP / Job"] --> T["Trusted Tenant Resolver"]
    T --> H["Hibernate SessionFactory"]
    H --> P["MultiTenantConnectionProvider"]
    P --> A["DataSource company-a"]
    P --> B["DataSource company-b"]
    A --> DA["DB company-a"]
    B --> DB["DB company-b"]
```

### 14.2. Provider Blueprint (Pseudocode)

```java
// Logic sketch: exact signatures depend on Hibernate release.
class TenantDatabaseConnectionProvider {

    private final Map<String, DataSource> dataSources;

    Connection getConnection(String tenantId) throws SQLException {
        DataSource dataSource = dataSources.get(tenantId);

        if (dataSource == null) {
            throw new IllegalArgumentException(
                "Unknown tenant"
            );
        }
        return dataSource.getConnection();
    }

    void releaseConnection(
            String tenantId,
            Connection connection) throws SQLException {
        connection.close(); // Return to the originating pool.
    }
}
```

This is **not** a complete implementation of `MultiTenantConnectionProvider`: a real class must implement every method, serve bootstrap metadata, handle `supportsAggressiveRelease`, unwrap/Service SPI, and manage pools/resources properly.

The critical principle is that **the tenant ID selects a validated DataSource**, rather than constructing JDBC URLs directly from user-supplied strings.

### 14.3. Advantages

- Each tenant can use a separate DB instance/cluster.
- Easy to provision dedicated CPU/storage/replica resources for large tenants.
- Usually easier to back up/restore an individual tenant independently.
- Maintenance/upgrades can be performed per tenant.
- Stronger isolation of failures, resources, and DB permissions than shared models if infrastructure is genuinely separated.

### 14.4. Trade-offs

- Must provision databases, users/credentials, secrets, and run migrations when onboarding a tenant.
- Per-tenant pools can cause connection count explosion.
- Migrations must be applied across many databases.
- Monitoring metrics, health, versions, and backups across many places.
- Cross-tenant reporting usually requires a warehouse/ETL or query fan-out.
- Cannot easily form a simple ACID transaction across multiple databases if a business operation requires both simultaneously.

### 14.5. Separate Database Does Not Necessarily Mean Separate Server

Two databases can run on the same DB server/cluster. That creates **logical database isolation** while still sharing CPU, I/O, and failure domains. If contracts require dedicated resources or geographic regions, underlying infrastructure must be separated accordingly; merely naming databases differently is not enough.

## 15. One `SessionFactory` or Multiple `SessionFactory` Instances?

In many Hibernate multi-tenancy models, applications use **one `SessionFactory` with unified mappings** and let the provider/resolver select the tenant when opening a Session.

Advantages:

- Shared entity model, HQL, and mapping metadata.
- Lower `SessionFactory` creation overhead.
- Connections can be managed through the provider.

However, if tenants have significantly different schemas, different dialects, or feature flags making entity mappings incompatible, a single shared `SessionFactory` may no longer fit.

### 15.1. Key Conditions for a Shared `SessionFactory`

- Compatible tables/columns/mappings across tenants.
- SQL Dialect matches the connection targets.
- Compatible identifier strategies.
- Shared structure for caches and entity metadata.
- Coordinated migrations to prevent dangerous schema drift.

Do not use one `SessionFactory` generating PostgreSQL SQL and then route another tenant to MySQL with a different Dialect expecting Hibernate to translate per connection on the fly.

### 15.2. When Multiple Persistence Units/`SessionFactory` Instances Are Needed

Tenants with different DBMS types, mappings, or schema versions may require multiple persistence units/`SessionFactory` instances or another abstraction layer. This choice increases complexity and memory usage; clearly determine the number of tenants/features before adopting it.

### 15.3. Do Not Create a `SessionFactory` per HTTP Request

`SessionFactory` is designed as a heavy, long-lived object. Opening/closing a `SessionFactory` per request to switch schemas/databases incurs massive overhead and is not an appropriate multi-tenancy pattern.

## 16. `CurrentTenantIdentifierResolver`: Determining the Current Tenant

When you do not want to pass the tenant ID manually everywhere a Session is opened, Hibernate provides the SPI:

```java
org.hibernate.context.spi.CurrentTenantIdentifierResolver<T>
```

Example for Hibernate 6.x:

```java
import org.hibernate.context.spi.CurrentTenantIdentifierResolver;

public final class AppTenantResolver
        implements CurrentTenantIdentifierResolver<String> {

    @Override
    public String resolveCurrentTenantIdentifier() {
        String tenantId = TrustedTenantContext.currentTenant();

        if (tenantId == null) {
            throw new IllegalStateException(
                "No trusted tenant selected"
            );
        }

        return tenantId;
    }

    @Override
    public boolean validateExistingCurrentSessions() {
        return true;
    }
}
```

`TrustedTenantContext` is an **application-defined** abstraction, not a built-in Hibernate class; it returns only a tenant ID already verified by authentication/authorization.

`validateExistingCurrentSessions()` is useful with current-session infrastructure: when Hibernate finds an existing Session in scope, it can verify that the tenant ID matches the current resolver rather than silently reusing the wrong tenant.

### 16.1. The Resolver Does Not Perform Authorization Itself

A resolver that reads `X-Tenant-Id` from HTTP and returns it directly is **not secure enough**. The application must verify that the user has access to that tenant before writing the tenant into the context.

### 16.2. Fail Closed When Tenant Is Missing

Returning a default tenant such as `"public"` for every request without a context can mask bugs and lead to cross-tenant reads/writes.

A safer policy for tenant-specific endpoints is **fail closed**: do not open a Session if a valid tenant has not been determined.

If global/system data exists, design a separate Session/connection policy instead of implicitly "falling back to an admin tenant."

### 16.3. Root Tenant Is a Special Privilege

In some Hibernate releases, `CurrentTenantIdentifierResolver` includes the concept of a root tenant via `isRoot(...)`. This mechanism can relate to accessing across multiple partitions in discriminator-based multitenancy.

Do not allow ordinary users to pick a special tenant ID to become root; tightly restrict admin/cross-tenant query functionality and test it thoroughly. A root tenant query is not a substitute for authorization.

## 17. Integrating the Resolver in Spring Boot

For a Spring Boot project using Hibernate, the resolver can be registered using `HibernatePropertiesCustomizer`.

```java
import java.util.Map;
import org.springframework.boot.autoconfigure.orm.jpa.HibernatePropertiesCustomizer;
import org.springframework.stereotype.Component;

@Component
public class TenantHibernateCustomizer
        implements HibernatePropertiesCustomizer {

    private final AppTenantResolver tenantResolver;

    public TenantHibernateCustomizer(
            AppTenantResolver tenantResolver) {
        this.tenantResolver = tenantResolver;
    }

    @Override
    public void customize(Map<String, Object> properties) {
        properties.put(
            "hibernate.tenant_identifier_resolver",
            tenantResolver
        );
    }
}
```

`AppTenantResolver` must be declared as a Spring bean according to the application configuration, and must not hold mutable state shared across requests.

For schema/database models, add the provider:

```java
properties.put(
    "hibernate.multi_tenant_connection_provider",
    multiTenantConnectionProvider
);
```

`multiTenantConnectionProvider` is an implementation configured to select the correct tenant connection.

### 17.1. Avoid Configuring Two Overlapping Mechanisms

Do not blindly configure both tenant-aware `SessionFactory` multi-tenancy and custom `DataSource` routing without understanding:

- Which resolver selects the tenant.
- Which provider selects the connection/schema.
- Which transaction manager acquires the connection.
- Whether `JdbcTemplate` outside Hibernate uses the same tenant routing.
- How L2/query caches are partitioned.

A project with two unsynchronized routing mechanisms can end up with Hibernate querying tenant A while `JdbcTemplate` queries tenant B.

### 17.2. Do Not Rely on `@Transactional` to Set the Tenant After the Session Opens

The tenant context must exist before the transaction manager/Hibernate opens the persistence context. If an interceptor sets the tenant after the service transaction has started, it may be too late.

Define the ordering:

```text
Authenticate request
  -> Resolve/authorize tenant
  -> Open tenant context
  -> Enter @Transactional service
  -> Use Hibernate
  -> Transaction commit/rollback
  -> Clear tenant context
```

## 18. Tenant Context Propagation and `ThreadLocal`

A common implementation in synchronous servlet applications is a controlled `ThreadLocal`.

```java
public final class TrustedTenantContext {

    private static final ThreadLocal<String> CURRENT =
        new ThreadLocal<>();

    private TrustedTenantContext() {}

    public static Scope open(String trustedTenantId) {
        String previous = CURRENT.get();
        CURRENT.set(trustedTenantId);

        return () -> {
            if (previous == null) {
                CURRENT.remove();
            } else {
                CURRENT.set(previous);
            }
        };
    }

    public static String currentTenant() {
        return CURRENT.get();
    }

    @FunctionalInterface
    public interface Scope extends AutoCloseable {
        @Override
        void close();
    }
}
```

A service invocation:

```java
try (var ignored =
         TrustedTenantContext.open(authorizedTenantId)) {
    orderCommandService.confirmOrder(orderId);
}
```

`orderCommandService`'s transaction must start while the scope is open.

### 18.1. Why Must `remove` Be Called?

Servlet/thread pools reuse threads. Forgetting cleanup can cause a new request to inherit the previous request's tenant:

```text
Request 1 on thread-7: company-a
ThreadLocal not cleared
Request 2 on thread-7: company-b
Resolver still returns company-a
```

This is a severe cross-tenant data bug.

### 18.2. `ThreadLocal` Does Not Propagate Automatically Across `@Async`

A job on another thread does not automatically receive the caller's `TenantContext`. You must pass the tenant ID explicitly into the validated job/message payload, or use controlled context propagation.

Do not pass Hibernate `Session` or managed entities across a thread pool to "preserve the tenant." `Session` is not thread-safe.

### 18.3. Scheduled Jobs and Message Consumers

A job running for tenant A:

```java
try (var ignored =
         TrustedTenantContext.open("company-a")) {
    tenantOrderService.processExpiredOrders();
}
```

A multi-tenant job should iterate over a **tenant registry** and open a separate transaction/context per tenant, never changing context mid-flight within a running transaction.

### 18.4. Reactive Stacks

WebFlux/Reactor has a different execution model from standard thread-bound JPA. Do not copy a `ThreadLocal` tenant context design into reactive pipelines and assume it always works. Hibernate Reactive/R2DBC requires context/transaction propagation suited to that stack.

## 19. Tenant Is Part of Cache Identity

In multitenant Hibernate, entity ID `42` in `company-a` and `42` in `company-b` can both be valid, especially with schema/database-per-tenant.

If a cache key is only:

```text
PurchaseOrder#42
```

there is a risk of reading the wrong state. Hibernate-managed caching mechanisms must include the appropriate tenant in cache keys/scopes. Applications must still verify the cache provider and custom integrations for their release.

### 19.1. Hibernate L1

One Session is bound to a tenant; do not switch tenants within that Session. The identity map is normally not shared between Sessions of different tenants.

### 19.2. Hibernate L2

Hibernate second-level cache multi-tenancy is designed to distinguish tenants in entity/collection cache keys appropriately. However, **application-managed caches** do not automatically have this behavior.

Dangerous example:

```java
@Cacheable("orders")
public OrderDto load(Long id) {
    return repository.findById(id).map(this::toDto).orElseThrow();
}
```

If the Spring Cache key is only `id` and both `company-a` and `company-b` have `Order#42`, results can be shared across the wrong tenants.

A safe cache key must include the tenant:

```java
@Cacheable(
    cacheNames = "orders",
    key = "#tenantId + ':' + #orderId"
)
public OrderDto load(
        String tenantId,
        Long orderId) {
    // Must ensure tenantId has been authorized.
}
```

This usage still requires checking arguments/authorization and consistency; a tenant-qualified cache key is only one layer of protection.

### 19.3. Query Cache

The query-result cache must separate results by tenant/session context; cached query results from `company-a` must never be served to `company-b`.

Even though Hibernate-managed query caching includes multi-tenancy logic, custom caches such as Redis keys, CDN caches, GraphQL DataLoaders, and HTTP response caches must be designed to be tenant-aware.

### 19.4. Eviction and Monitoring

When flushing/evicting caches for tenant A, verify whether the cache API/provider supports per-tenant eviction or whether region eviction affects all tenants. Avoid frequent "evict all" operations in systems with many large tenants without considering performance.

## 20. Transactions: One Unit of Work per Tenant

The transaction model should be bound to a tenant:

```java
@Transactional
public void confirmOrder(Long orderId) {
    PurchaseOrder order =
        repository.findById(orderId).orElseThrow();

    order.confirm();
}
```

The tenant context is determined before the service transaction starts. A transaction should not switch mid-way:

```text
Tenant A -> load OrderA -> switch tenant B -> persist OrderB
```

to try to commit cross-tenant within the same EntityManager.

### 20.1. Shared-Table

One transaction can manipulate rows in the same table, but tenant predicates/entity mappings must prevent cross-tenant changes. If the app needs a cross-tenant admin transaction, design dedicated permissions and query paths rather than temporarily disabling filters in regular code.

### 20.2. Schema-per-Tenant

The connection has selected the schema for tenant A. Switching schemas mid-transaction can cause subsequent SQL to touch a different namespace while the persistence context holds tenant A's entities. Never do this in application business flows.

### 20.3. Database-per-Tenant

One DB transaction normally applies to **one database/connection**. A business workflow requiring simultaneous atomic updates across `company-a` DB and `company-b` DB may require distributed transactions or eventual consistency/outbox/saga designs.

Do not assume a normal `@Transactional` automatically commits with ACID guarantees across multiple independent DBs.

## 21. Hibernate Session Tenant Does Not Mean `JdbcTemplate` Is Protected

A Spring application may use both:

```java
entityManager.createQuery(...)

jdbcTemplate.queryForList(...)

namedParameterJdbcTemplate.update(...)
```

If Hibernate multi-tenancy is configured via `@TenantId`, `JdbcTemplate` SQL queries do not automatically receive the tenant filter.

With schema/database routing, `JdbcTemplate` might use a different `DataSource` than Hibernate's `MultiTenantConnectionProvider`. Build a shared routing layer or clearly define how all data-access APIs determine the tenant.

### 21.1. Using Spring `AbstractRoutingDataSource`?

`AbstractRoutingDataSource` can select a `DataSource` by an application-defined routing key. It is useful in some database-per-tenant designs, but it is not a complete Hibernate multitenancy setup by itself:

- When is the tenant context set?
- Is the connection acquired before or after the routing key is set?
- Does the Hibernate Session tenant identifier match the selected `DataSource`?
- Does the transaction manager use the same routing `DataSource`?
- Is there a dangerous fallback `DataSource`?
- Are there sufficient tenant isolation tests?

Do not merely use `AbstractRoutingDataSource` while omitting Session tenant checks or treating it as a replacement for security authorization.

### 21.2. Never Route Using an Unvalidated `tenantId`

When a user can supply an arbitrary string, never build a JDBC URL or schema name using string concatenation. Route only through a provisioned and authorized tenant registry.

## 22. Tenant Registry: Coordination Table Outside Tenant Data

Regardless of the chosen model, a SaaS usually has a **tenant registry/control plane**:

```text
tenant_id
display_name
status (ACTIVE, SUSPENDED, DELETING)
storage_mode
schema_name
database_key
region
schema_version
plan
created_at
```

This is coordination system data and does not necessarily live inside each tenant database.

A request flow:

```text
Authenticated user + tenant membership
      |
      v
Tenant Registry
      |
      v
Resolve ACTIVE tenant and storage location
      |
      v
Open tenant-aware transaction / Session
```

### 22.1. Tenant ID and Schema/Database Name Are Not the Same

A tenant ID is a stable business identifier, such as `"org-f2b..."`. A schema name might be `"tenant_01872"`. Avoid deriving schema names directly from an organization's display name:

```text
"Company A - Production" -> ?? SQL identifier
```

Display names can change, contain special characters, or conflict. A stable registry mapping avoids depending on how users name their organization.

### 22.2. Managing Tenant Status

A suspended tenant should no longer accept writes. A deleting tenant requires backup/retention/purge policies. The resolver should check status at the appropriate point; do not let clients select a tenant ID that is no longer active.

### 22.3. Control Plane Failure

If the registry is unavailable, do not fall back to a default tenant just to keep requests "working." Fail closed or use a reliable registry cache with TTL/invalidation and a clear outage policy.

## 23. Onboarding a New Tenant

### 23.1. Shared-Table

Steps might include:

1. Create the tenant registry record.
2. Set up memberships/roles.
3. Create default configuration with the correct `tenant_id`.
4. Test access/authorization.
5. Mark the tenant `ACTIVE`.

No new physical tables need to be created, so tenant creation cost is low.

### 23.2. Schema-per-Tenant

In addition to registry/membership:

1. Allocate a non-colliding schema name.
2. Run `CREATE SCHEMA` using a migration account.
3. Run all migrations into the new schema.
4. Seed reference data if needed.
5. Verify constraints/indexes/sequence generators.
6. Confirm provider routing/`setSchema` works properly.
7. Mark the tenant `ACTIVE`.

If provisioning fails midway, clean up or support resumable provisioning with checkpoints; never mark a tenant `ACTIVE` before its schema is ready.

### 23.3. Database-per-Tenant

Additional steps:

1. Provision a database/cluster or logical DB.
2. Create credentials/secrets and a `DataSource` pool.
3. Configure network/roles/permissions.
4. Run migrations.
5. Configure backup/monitoring/retention.
6. Verify health/connection routing.
7. Update the tenant registry.
8. Mark the tenant `ACTIVE`.

Onboarding and operational costs are higher, but it can provide stronger isolation.

## 24. Schema Migrations Across the Three Models

An entity change:

```java
@Column(name = "shipping_region", length = 80)
private String shippingRegion;
```

has different impacts.

### 24.1. Shared-Table

Adding a column to a shared table:

```sql
ALTER TABLE purchase_orders
ADD COLUMN shipping_region VARCHAR(80);
```

One migration applies to all tenants at once. However, if the shared table has billions of rows, backfill/constraints can consume heavy resources and impact many tenants.

### 24.2. Schema-per-Tenant

Migrations must be applied in:

```text
company_a.purchase_orders
company_b.purchase_orders
company_c.purchase_orders
...
```

If one tenant migration fails, schema versions can drift out of sync. You need:

- Per-tenant migration history.
- Retry/resume support.
- Per-tenant observability.
- Compatibility windows between new app versions and older schemas.
- Tenant provisioning running the proper baseline migration.

### 24.3. Database-per-Tenant

Each database has its own migration history and may reside in a different region/cluster. This makes phased rollouts by customer group easier, but requires orchestration and preventing new app code from using features absent in unmigrated tenant DBs.

### 24.4. Do Not Enable `ddl-auto=update` as a Fleet Migration Tool

For production, choose Flyway/Liquibase or a versioned migration tool. Hibernate `validate`/`none` is usually more appropriate to detect schema drift after migrations.

`ddl-auto=update` does not handle well:

- Backfilling millions of rows.
- Safe column renames.
- Online/concurrent index creation.
- Zero-downtime rollouts across app/schema versions.
- Per-tenant migration checkpoints.
- Tracking failed migrations.

### 24.5. Expand–Migrate–Contract

A rollout path:

```text
Expand: add nullable column, old app still runs
Migrate: backfill per tenant/chunk
Switch: new app starts using field
Contract: add constraints, drop old field
```

Especially important for schema/database-per-tenant when migrations do not complete simultaneously for every tenant.

## 25. Backup, Restore, and the Right to Delete Data

### 25.1. Shared-Table

Standard backups contain rows for multiple tenants. Restoring `company-a` alone may require:

- Exporting data by `tenant_id`.
- Restoring into a staging/scratch DB.
- Transferring related rows across multiple tables while preserving FKs.
- Synchronizing sequences/identifiers if needed.
- Verifying no other tenant's data is mixed in.
- Handling point-in-time consistency.

This is typically the hardest operation among the three models.

### 25.2. Schema-per-Tenant

Some DBMSs support dumping/restoring individual schemas, but FKs to global schemas, extensions, ownership, large objects, and transaction snapshots can complicate restores. Actual restores must be tested rather than assuming "having a separate schema makes restore easy."

### 25.3. Database-per-Tenant

Backup/restore at the database unit is usually more convenient, especially when a tenant has a dedicated DB/cluster. However, logical databases on the same server still require ensuring snapshot isolation, retention, and control plane dependencies.

### 25.4. Per-Tenant Deletion Rights

A request to delete `company-a`'s data:

- Shared-table: delete/anonymize `tenant-a` rows across multiple tables while preserving audit/retention obligations.
- Schema-per-tenant: may drop the schema when genuinely permitted, while accounting for shared/global data and backups.
- Database-per-tenant: may drop the database/credentials after approval and retention workflows.

Never run a direct `DROP` command without audit/backup/legal-hold checks merely because the tenancy model allows it.

## 26. Noisy Neighbor and Performance

**Noisy neighbor** occurs when one tenant consumes excessive CPU, I/O, connections, memory, or query budget, degrading other tenants.

### 26.1. Shared-Table

All tenants share tables/indexes, query plans, and DB pools. A single tenant writing 100 million rows can bloat indexes and increase maintenance load, affecting all tenants.

You may need:

- Tenant-aware indexes.
- Query quotas and rate limiting.
- Proven partitioning.
- Tenant-specific workload monitoring.
- Archiving/retention.
- Moving large tenants to dedicated storage when necessary.

### 26.2. Schema-per-Tenant

Each tenant has separate tables/indexes but still shares the same database instance CPU/I/O/WAL/connection resources. One tenant running heavy reports can still affect other tenants.

### 26.3. Database-per-Tenant

If each tenant runs on a dedicated DB instance/cluster, resource isolation is strong. If multiple logical DBs share the same instance, noisy-neighbor effects still exist.

### 26.4. Connection Pools

With 2,000 tenants, a Hikari pool per tenant with a minimum of 5 connections can demand **10,000 connections** if all pools are initialized. Avoid creating fixed pools upfront for inactive tenants.

Strategies:

- Lazy pool initialization.
- Evicting pools of infrequently used tenants.
- External connection proxy/pooler.
- Grouping tenants into DB shards.
- Limiting active connections per tenant.
- Dedicated resources for large tenants.

Measure real concurrency and pool/driver behavior; never create/close a pool per HTTP request.

## 27. Cross-Tenant Reporting and Administrative Operations

A product administrator may need a report of "total revenue across all tenants." Approaches differ.

### 27.1. Shared-Table

Cross-tenant aggregate queries are possible:

```sql
SELECT tenant_id, SUM(total_amount)
FROM purchase_orders
GROUP BY tenant_id;
```

However, this is a **privileged cross-tenant query** and should not be run from an ordinary tenant Session by arbitrarily disabling filters. It requires dedicated authorization, isolation, auditing, and workload controls.

### 27.2. Schema-per-Tenant

Requires querying across multiple schemas, dynamic SQL/unions, or ETL into a warehouse. Dynamic schema identifiers must come from a registry with proper DBMS quoting, never concatenated from user input.

### 27.3. Database-per-Tenant

Reports can run against a warehouse/data lake fed by export pipelines from each DB, or via bounded fan-out queries. Do not expect a normal JPA `EntityManager` to automatically JOIN across independent databases.

### 27.4. Common Pattern Recommendation

For large cross-tenant reports, a dedicated analytical store/read model is generally better than having OLTP ORM query directly across thousands of tenants. It also enables masking or aggregating sensitive data according to access policies.

## 28. Tenant Isolation and Global Data

Not every table must belong to a tenant.

Examples:

```text
global_countries
global_currencies
global_product_taxonomy

tenant_customers
tenant_orders
tenant_invoices
```

Distinguish between:

- **Global read-only reference data**: intentionally shared.
- **Tenant-owned data**: isolation is mandatory.
- **Platform operational data**: billing, tenant registry, tenant health.
- **Cross-tenant analytics**: aggregated data with separate permissions.

### 28.1. Shared-Table

Global tables may omit `tenant_id` and `@TenantId`; access must be explicitly designed so global tables do not accidentally hold tenant-specific data.

### 28.2. Schema-per-Tenant

Global reference tables can reside in a shared schema with read permissions granted, while tenant tables reside in separate schemas. Control `search_path`, schema qualification, and DB privileges.

### 28.3. Database-per-Tenant

Global reference data can be synced into each tenant DB or served from a separate control-plane service/database. A single transaction does not automatically join across DBs if this data is split.

### 28.4. Do Not Turn Global Data into a Vulnerability

If a `GlobalUser` links to tenant-owned `Order` records, associations/queries must ensure they never expose orders belonging to another tenant simply because the user/global data exists across all tenants.

## 29. Security Threat Model: Common Data-Leak Bugs

### 29.1. Tenant Spoofing

User A sends `tenantId=B` in a request without membership validation. Authenticate the token/principal and verify tenant authorization before opening a Session.

### 29.2. Insecure Direct Object Reference

An API receives `GET /orders/42`. Even if `orderId` is guessable, `company-a`'s Session must never return `Order#42` belonging to `company-b`. For shared-table, verify `@TenantId` and native paths; for schema/database, verify correct provider routing.

### 29.3. Missing Tenant Predicate

Native SQL, `JdbcTemplate`, or reporting scripts forget `WHERE tenant_id`. Use controlled query templates, policies/RLS where appropriate, and integration tests that intentionally place identical IDs across multiple tenants.

### 29.4. Connection State Leak

The connection pool returns a connection retaining the previous tenant's schema. Restore/reset session state, test pool reuse, and fail closed when cleanup fails.

### 29.5. Cache Key Collision

Redis/Spring Cache keys use only entity IDs. Include the tenant, include permissions when needed, and perform tenant-aware invalidation.

### 29.6. Search/Analytics Leakage

An Elasticsearch/OpenSearch index or BI warehouse contains multi-tenant data while the application only filters the relational DB. Enforce tenant filters/authorization across **every store**, not just Hibernate.

### 29.7. Object Storage Leakage

File attachments in S3/object storage use non-tenant-aware keys or wrongly issued presigned URLs. Hibernate multi-tenancy does not automatically protect object storage.

### 29.8. Log and Audit Leakage

Exception logs and SQL bind parameters can contain tenant-specific data. Do not place `tenantId` into log contexts while omitting actor/authorization/PII policies; apply data minimization.

## 30. Testing Isolation with Two Tenants Sharing Identical IDs

An essential test uses **two tenants** with identical business identifiers, because single-tenant tests easily miss bugs.

Fixture example:

```text
company-a:
  order id=42, code="COMMON-001", amount=100

company-b:
  order id=42, code="COMMON-001", amount=900
```

With shared-table using global surrogate IDs, physical primary keys may not collide; in that case create identical **business keys** or tenant-local IDs and verify query isolation using tenant-scoped codes.

### 30.1. Testing Reading the Correct Tenant

```java
try (Session a = sessionFactory.withOptions()
        .tenantIdentifier("company-a")
        .openSession()) {

    List<PurchaseOrder> orders =
        a.createSelectionQuery(
            "from PurchaseOrder",
            PurchaseOrder.class
        ).getResultList();

    // Expect only rows from company-a.
}
```

Do the same for `company-b` and compare contents. All critical query paths must respect the tenant boundary.

### 30.2. Testing Writing the Correct Tenant

In shared-table, persist an Order in a `company-a` Session and verify `tenant_id` is populated correctly. In schema/database-per-tenant, verify the row appears in the right physical schema/DB and does not appear in any other tenant.

### 30.3. Testing Missing/Unauthorized Tenants

- No tenant context.
- Non-existent tenant ID.
- Suspended tenant.
- A `company-a` user attempting to select `company-b`.
- Admin/root tenant contexts must not grant unprivileged escalation.
- Tenant context changed mid-transaction.

The system should fail closed according to policy.

### 30.4. Testing Native SQL

For shared-table, intentionally run an unfiltered native query in a test sandbox to demonstrate the risk; fix the production query path to bind the tenant properly. Never put an "unsafe query" in a production application endpoint.

### 30.5. Testing Connection Reuse

For schema-per-tenant:

1. Limit the pool to a small number of connections.
2. Execute request A.
3. Release the connection.
4. Execute request B.
5. Verify data comes from schema B, not A.
6. Execute request A again to catch state leaks.
7. Trigger an exception mid-transaction to verify reset behavior.

### 30.6. Testing Caching

Warm the cache for `company-a`, then query `company-b` with the same logical ID and HQL. It must never return a DTO/entity from `company-a`. Test both Hibernate L2/query caches and custom Redis/Spring Caches.

## 31. Do Not Let `@Transactional` Tests Mask Routing Bugs

If a test method has an outer `@Transactional`, the `EntityManager`/connection may already be opened **before the test sets the tenant context**. When switching tenants inside the same test transaction, the resolver may not be consulted again and the test may yield false results or mask bugs.

Test design:

- Seed each tenant in a separate transaction.
- Close `Session`/`EntityManager` between tenants.
- Execute service requests inside a tenant context wrapping the transaction boundary.
- Do not switch tenants inside an active `EntityManager`.
- Use direct JDBC verification against the right schema/database when needed.
- Use runtime configuration resembling production, not only a single-schema H2 database.

### 31.1. Testing Against the Target DBMS

Schema switching differs across PostgreSQL, MySQL, Oracle, and SQL Server. Test `Connection.setSchema`, permissions, `search_path`, transactions, and connection pooling on a real DBMS or production-like Testcontainer.

Do not treat a green H2 test as proof that schema routing works on production PostgreSQL.

## 32. Schema/Database Tenancy and Connection Lifecycle

The provider must handle:

- Tenant ID validation.
- Tenant registry lookup.
- Connection acquisition.
- Schema/database routing.
- Failure handling.
- Release/reset.
- Bootstrap metadata connection.
- Pool metrics and timeouts.

A failure case:

```text
getConnection(company-a)
  -> borrow pooled connection
  -> setSchema(company_a)
  -> JDBC error mid-flight
```

must ensure the connection is neither leaked nor returned to the pool with an unclear schema state.

### 32.1. `supportsAggressiveRelease`

`MultiTenantConnectionProvider.supportsAggressiveRelease()` relates to whether the provider can reacquire the exact connection semantics when Hibernate releases early and reacquires later, depending on connection management/environment. Do not return `true` by default just to reduce resource usage.

### 32.2. Connection Reset Differs from Transaction Rollback

Rolling back a transaction does not guarantee that all session-level variables/schema/`search_path` are reset to defaults across every DBMS/driver. The provider must understand and reset necessary state, even when a transaction ends abnormally.

### 32.3. Credentials and Rotation

Database-per-tenant may use separate credentials. Secret rotation must coordinate the `DataSource`/pool and the tenant registry; never open connections with user-supplied passwords. When a tenant is deprovisioned, connections must be closed/revoked appropriately.

## 33. Schema-Based Portability: "Schema" Means Different Things per DBMS

On PostgreSQL, one database has multiple schemas; a connection can select its current schema/`search_path`. On MySQL, "schema" usually corresponds to a database namespace, and many operations changing the default database have different semantics from PostgreSQL. Oracle ties schemas to users/owners in its own way, while SQL Server has schemas inside a database with distinct permissions.

Therefore:

- `Connection.setSchema("company_a")` must be tested on the driver.
- Do not assume `SET search_path` works in Oracle/MySQL.
- Do not embed schema names in entity `@Table` annotations if you want dynamic routing through a shared mapping.
- Do not treat schema-level isolation as equivalent to security isolation if the DB account can read multiple schemas.
- Understand schema/catalog properties and Hibernate naming strategies for the target DBMS.

If multiple DBMSs must be supported, a connection provider abstraction may need separate implementations, or choose database-per-tenant routing to avoid DBMS-specific schema switching.

## 34. Monitoring Multi-Tenant Operations

Useful metrics:

- Active tenants and tenants per storage mode.
- Request throughput, p95/p99 latency by tenant tier (avoid overly high cardinality).
- JDBC pool active/pending/timeouts per shard/database.
- SQL count, slow queries, locks, and deadlocks.
- DB CPU/IO/storage per tenant where measurable.
- Migration version and failed migrations per tenant.
- Provisioning/deprovisioning failures.
- Cache hit/miss and evictions.
- Count of missing tenant context or unauthorized tenant attempts.
- Connection schema-reset failures.
- Backup freshness and restore test status.

### 34.1. Tenant ID in Logs/Traces

You can attach `tenantId` to logging MDC/tracing tags after authentication. Ensure MDC/`ThreadLocal` cleanup on thread reuse and avoid putting PII into unbounded high-cardinality metrics.

### 34.2. Do Not Log SQL Bind Values Unchecked in Production

Hibernate bind logging can contain tenant data such as emails, accounts, and tokens. If SQL tracing is needed, apply redaction, sampling, and appropriate access controls.

### 34.3. Detecting Cross-Tenant Access

Security auditing can record attempts to select unauthorized tenants, unknown tenant IDs, or root/admin operations. This differs from entity state auditing; both play roles in SaaS operations.

## 35. Choosing a Model Based on Product Requirements

### 35.1. Many Small Tenants, Shared Feature Set

**Shared-table** is often an effective starting point when:

- Thousands of small tenants.
- Same schema and release cadence.
- Read/write load can be shared.
- Strong engineering discipline protects tenant predicates.
- Per-tenant backup/restore is not a hard requirement.

In return, every developer must remain vigilant about tenant isolation across every query and data store.

### 35.2. Dozens or Hundreds of Medium Tenants

**Schema-per-tenant** can make sense when:

- Separate table/index namespaces are desired.
- Same DBMS and mappings are used.
- Migrations across N schemas are acceptable.
- A shared DB instance still handles throughput.
- An operations team can manage the schema fleet.

With tens of thousands of schemas, metadata/DDL/migration overhead can become a major bottleneck.

### 35.3. Large Tenants, Dedicated SLAs or Compliance

**Database-per-tenant** is usually a better fit when:

- Customers require dedicated isolation/backups.
- Specific regional data residency is required.
- Dedicated resources must be allocated.
- Different maintenance/upgrade schedules exist.
- Independent per-tenant restore is required.
- Provisioning/pooling/monitoring costs are acceptable.

Do not assume database-per-tenant automatically satisfies all compliance requirements; verify DB permissions, regions, backups, encryption, auditing, keys, and actual infrastructure.

### 35.4. Hybrid Model

A system may place:

```text
SMB tenants -> shared tables / shared DB
Mid-tier     -> dedicated schema
Enterprise   -> dedicated database
```

This is **hybrid tenancy**. It helps scale and tier services, but introduces additional requirements:

- Tenant registry storing `storageMode` and routing location.
- Unified repository/service contracts.
- Migrations across multiple storage modes.
- Data movement/cutover when upgrading a tenant.
- Consistent cache namespaces/tenant-aware keys.
- Schema versions and backup policies per mode.

Do not choose hybrid tenancy if the team lacks the capacity to operate and test three distinct code paths.

## 36. Moving a Tenant from Shared-Table to a Dedicated Database

A growing customer may need to move from shared-table to a dedicated database without changing the API.

Conceptual roadmap:

1. **Prepare the tenant registry:** store current storage location and migration status.
2. **Provision the new database:** schema, constraints, indexes, ID generators.
3. **Snapshot tenant data:** all tenant-specific tables, associations, attachment references.
4. **Backfill/copy:** preserve referential integrity, audit metadata, and ID mappings.
5. **Catch up on new changes:** CDC, controlled dual-write, or a brief write pause.
6. **Verify:** row counts, checksums, referential integrity, and business invariants.
7. **Freeze/cutover:** block writes or use fencing tokens, switch registry routing atomically by design.
8. **Monitor:** compare queries, latency, correctness.
9. **Rollback window:** retain old data per policy, avoiding dual authoritative writers.
10. **Cleanup:** delete/anonymize the old source once retention expires and verification passes.

### 36.1. ID and Foreign Key Issues

If the source uses global surrogate IDs while the target uses tenant-local IDs, ID remapping may be needed across all foreign keys, audit histories, and external references. Preserving global IDs in the target DB is usually simpler, though sequence starting values and future IDs must be handled.

### 36.2. Do Not Blindly Dual-Write

Two databases can commit differently. If the application writes to both source and target without idempotency, reconciliation, and a cutover strategy, data loss or two out-of-sync authoritative sources can occur.

### 36.3. Schema Version Compatibility

The target DB must have a schema compatible with the running application. Cutover is not just swapping a JDBC URL; Hibernate mappings, generators, caches, migrations, and SQL Dialects must all be verified.

## 37. Practical Checklist for a Tenant-Aware Endpoint

Suppose `GET /api/orders/{id}`:

1. Authenticate principal.
2. Resolve the tenant from validated principal/membership/request context.
3. Verify the tenant is active and the role has permission to view the order.
4. Set the trusted tenant context **before** the transaction.
5. Open a tenant-aware Session/EntityManager.
6. Query the order according to the tenant isolation model.
7. Use a fetch plan/DTO to avoid lazy loading outside the transaction.
8. Never use native SQL missing a tenant predicate in shared-table.
9. Never use an application cache key missing the tenant.
10. Commit/close the transaction/Session.
11. Clear `ThreadLocal`/logging context and release/reset the connection.
12. Return a DTO without leaking data from other tenants.
13. Record appropriate metrics/audits without logging secrets.

```mermaid
flowchart TD
    R["HTTP Request"] --> A["Authenticate user"]
    A --> B{"Authorize tenant membership?"}
    B -- "No" --> X["Reject"]
    B -- "Yes" --> C["Trusted tenant context"]
    C --> D["Open tenant-aware transaction"]
    D --> E{"Storage model"}
    E -- "Shared-table" --> F["@TenantId / tenant-aware SQL"]
    E -- "Schema" --> G["Select correct schema"]
    E -- "Database" --> H["Select correct DataSource"]
    F --> I["Query + DTO"]
    G --> I
    H --> I
    I --> J["Commit / release resources"]
    J --> K["Clear context"]
    K --> L["HTTP response"]
```

## 38. Common Misconceptions

### 38.1. "Multi-tenant means one database per tenant"

False. Shared-table, schema-per-tenant, and database-per-tenant are all multi-tenancy.

### 38.2. "Having `@TenantId` makes native SQL filter automatically"

False. Hibernate documentation explicitly states native SQL is not automatically filtered by `@TenantId`.

### 38.3. "Reading Tenant ID from a header is enough"

False. User/tenant membership must be verified, and clients must not be able to spoof tenants.

### 38.4. "`CurrentTenantIdentifierResolver` checks permissions automatically"

No. It resolves the tenant identifier; it does not replace business authorization.

### 38.5. "Hibernate 6 requires setting `hibernate.multiTenancy=SCHEMA`"

False. Hibernate 6 removed the legacy `multiTenancy` strategy configuration; configure the provider/`@TenantId` according to the model.

### 38.6. "`TenantSchemaMapper` exists in every Hibernate version"

False. The schema mapper API was introduced in Hibernate 7.1; Hibernate 6.x typically requires a connection provider for the schema model.

### 38.7. "A separate schema means a separate database"

Not on DBMSs that host multiple schemas in one database, such as PostgreSQL.

### 38.8. "A separate database always means a separate server"

No. Logical databases can share a DB server/cluster, still sharing resources and failure domains.

### 38.9. "Entity ID is globally unique, so no tenant check is needed"

False. ID uniqueness is not authorization; queries must still be tenant-scoped.

### 38.10. "Hibernate `@TenantId` protects every JDBC writer"

False. `JdbcTemplate`, stored procedures, ETL, and external writers do not automatically pass through Hibernate filtering.

### 38.11. "Calling `Connection.setSchema` once at startup is enough"

Not if pooled connections are reused across tenants. State must be set/reset upon acquire/release for the right context.

### 38.12. "Switching a ThreadLocal tenant mid-transaction is safe"

False. The Session/persistence context/connection may remain bound to the initial tenant.

### 38.13. "Cache keys only need the entity ID"

False for custom application caches, especially when IDs collide across tenants. Hibernate-managed caches have tenant-aware logic, but custom caches must be designed manually.

### 38.14. "`@Transactional` commits across multiple databases automatically"

Not with standard JPA transactions. Multi-DB atomicity requires other mechanisms or eventual consistency.

### 38.15. "Schema-per-tenant has no noisy neighbor"

False. Schemas on the same DB instance still share CPU, I/O, locks, and connection capacity.

### 38.16. "Database-per-tenant makes migrations simpler"

It allows per-tenant rollouts, but increases the number of databases to migrate, verify, and monitor.

### 38.17. "Shared-table can never be secure"

Not strictly true. It can be secure when tenant scoping, authorization, FK constraints, RLS, testing, and all data-access paths are engineered rigorously; however, the attack surface of missing a tenant predicate is higher.

### 38.18. "One Hibernate `SessionFactory` can use any DBMS Dialect"

False. `SessionFactory` metadata/SQL dialect is typically fixed to one SQL dialect; do not arbitrarily route PostgreSQL and MySQL through the same mapping expecting SQL to always work.

## 39. Case Study: Order Management System for 2,000 Businesses

Requirements:

- 2,000 tenants, 10–50 users each.
- Most tenants have a few thousand orders.
- A few large tenants have millions of orders.
- UI and API share the same Java codebase.
- Enterprise customers can purchase a dedicated database tier.
- Must test tenant isolation and support aggregate reporting.

### 39.1. Initial Phase

Shared-table can reduce object counts and migration overhead:

```text
orders(tenant_id, id, ...)
customers(tenant_id, id, ...)
order_lines(tenant_id, id, ...)
```

Requirements:

- `@TenantId` for tenant-owned entities on Hibernate 6+.
- Tenant-aware unique/FK/index policy.
- Tenant resolver sourced from authenticated membership.
- Controls on native SQL/`JdbcTemplate`.
- Scoped cache keys and cross-tenant tests.
- Observability by tenant tier.

### 39.2. When Large Tenants Exceed Shared Resources

Instead of endlessly tuning one shared table, you can:

- Add appropriate indexes/partitioning.
- Move large tenants to dedicated databases.
- Keep the same API/service contracts.
- Use a tenant registry to select the storage mode.
- Define a data migration/cutover pipeline.

### 39.3. Reporting

Do not force the OLTP application to fan out thousands of DB queries during UI requests. Use an aggregated warehouse/read model with cross-tenant authorization and clear data freshness SLAs.

### 39.4. A Conclusion from the Case Study

The tenancy model can evolve with growth. Keeping **tenant identity**, authorization, event schemas, and API contracts as independent as possible from physical storage reduces future migration costs.

## 40. Conclusion

**The three multi-tenancy models differ in their unit of data isolation**:

- **Shared-table:** all tenants share the same tables; rows have `tenant_id`, and Hibernate 6+ provides `@TenantId` to discriminate tenants automatically for supported ORM operations. Fits many small tenants but demands high discipline in security, SQL, FKs, and caching.
- **Schema-per-tenant:** one database holds multiple sets of tables by schema; Hibernate 6.x uses a tenant-aware connection provider, while Hibernate 7.1+ adds `TenantSchemaMapper`. Reduces row-mixing risk but requires managing many schemas/migrations and resetting connection state.
- **Database-per-tenant:** each tenant has its own database; `MultiTenantConnectionProvider` routes to the right `DataSource`. Stronger isolation and customization, but provisioning, pools, migrations, backups, and reporting are more complex.

Technical rules to always remember:

1. The tenant must be **authenticated and authorized before opening a Session**.
2. A `Session`/`EntityManager` and transaction should have a stable tenant identity.
3. `@TenantId` does not automatically filter **native SQL**, and Hibernate multi-tenancy does not automatically protect `JdbcTemplate`, search indexes, or object storage.
4. Schema/database routing requires a trusted registry, pool lifecycle management, and explicit connection resets.
5. Hibernate 6 removed legacy `MultiTenancyStrategy` properties/enums; Hibernate 7.1 added a schema mapper API.
6. Unique keys, FK constraints, indexes, and cache keys must be designed to be **tenant-aware**.
7. Backup/restore, migrations, noisy-neighbor effects, latency, data residency, and compliance drive model choice—not ORM code alone.
8. Tests must proactively create two tenants with identical IDs/business keys, warmed caches, native queries, and connection reuse to uncover vulnerabilities.

Start with the business question: "**To what degree must each organization be isolated, how many organizations exist, and what dedicated resources and operational autonomy does each require?**" Then choose shared-table, schema, or database accordingly. Hibernate helps implement the strategy, but **multi-tenant security and operational boundaries must be enforced throughout the entire system**.

### References

- [Hibernate ORM 6.6 — Introduction: Multi-tenancy](https://docs.hibernate.org/orm/6.6/introduction/html_single/#multitenancy) — the three models, `@TenantId`, `tenantIdentifier`, and `MultiTenantConnectionProvider`.
- [Hibernate ORM 6.6 — User Guide: Multi-tenancy](https://docs.hibernate.org/orm/6.6/userguide/html_single/#multitenancy) — connection provider, resolver, session, and configuration.
- [Hibernate ORM 6.0 Migration Guide — Multitenancy simplification](https://docs.hibernate.org/orm/6.0/migration-guide/migration-guide/#multitenancy) — removal of `hibernate.multiTenancy`/`MultiTenancyStrategy`, addition of `@TenantId`.
- [Hibernate ORM 6.6 Javadocs — @TenantId](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/annotations/TenantId.html) — discriminator-based multitenancy.
- [Hibernate ORM 6.6 Javadocs — CurrentTenantIdentifierResolver](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/context/spi/CurrentTenantIdentifierResolver.html) — tenant resolution and session validation.
- [Hibernate ORM 6.6 Javadocs — MultiTenantConnectionProvider](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/engine/jdbc/connections/spi/MultiTenantConnectionProvider.html) — tenant-aware JDBC connections.
- [Hibernate ORM 7.1 — Introduction: Multi-tenancy](https://docs.hibernate.org/orm/7.1/introduction/html_single/#multitenancy) — database/schema/shared-table and `TenantSchemaMapper`.
- [Hibernate ORM 7.1 Javadocs — MultiTenancySettings](https://docs.hibernate.org/orm/7.1/javadocs/org/hibernate/cfg/MultiTenancySettings.html) — `MULTI_TENANT_SCHEMA_MAPPER` available from 7.1.
- [Spring Boot Reference — Data Access](https://docs.spring.io/spring-boot/reference/data/sql.html) — JPA/DataSource integration and Hibernate configuration.
- [Spring Framework Reference — Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html) — transaction boundaries, resource binding, and proxies.
- [PostgreSQL Documentation — Schemas](https://www.postgresql.org/docs/current/ddl-schemas.html) — schema namespaces, search path, and privileges.
- [PostgreSQL Documentation — Row Security Policies](https://www.postgresql.org/docs/current/ddl-rowsecurity.html) — RLS as an additional defense layer.
- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/) — entity lifecycle, `EntityManager`, and transaction semantics; Hibernate-specific tenant APIs are not part of standard JPA.

When implementing, check your exact **Hibernate ORM version, JDBC driver, DBMS/Dialect, Spring transaction manager, and connection pool architecture**. All SQL examples and tenant routing code must be tested on real infrastructure, especially around security, caching, schema switching, and migration boundaries.

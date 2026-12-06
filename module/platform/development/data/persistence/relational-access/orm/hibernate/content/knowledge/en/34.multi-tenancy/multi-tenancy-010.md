# Anti-Leak Testing and Multi-Organization Schema Changes in Hibernate

A SaaS application may serve hundreds of organizations (*tenants*): Company A stores contracts, Company B stores invoices, and Company C manages orders. The same Java entity such as `Invoice` or `Document` serves multiple organizations, yet **users of A must never read, modify, count, or infer information belonging to B**.

Hibernate supports multi-tenant data layouts such as discriminator columns, separate schemas, or separate databases. However, choosing a mapping strategy and creating a `Session` is only the first step. The system also needs tests covering every data access path and a consistent schema upgrade process when some tenants have migrated while others have not.

This lesson answers two major questions:

1. **Anti-leak testing:** How do we prove root queries, direct load-by-ID, associations, native SQL, bulk mutations, caches, background jobs, connection pools, and export APIs never read or write the wrong tenant?
2. **Multi-organization schema changes:** How do we roll out migrations across dozens or thousands of tenant schemas/databases, track per-tenant versions, handle failed tenants, support rolling deployments, and recover without losing data?

> **Core principle:** *Tenant isolation is a cross-layer security invariant, whereas schema migration is a stateful operational process.* Neither can be proven solely by a single repository filter for the former, nor by enabling Hibernate `ddl-auto=update` for the latter.

Examples use Java, Spring, Jakarta Persistence, Hibernate ORM, and PostgreSQL for illustration. APIs, property names, and support levels for each multi-tenancy model depend on your Hibernate, Spring Boot, Dialect, and driver versions; verify against your running versions. PostgreSQL-specific SQL is marked where applicable and is not assumed to run verbatim on MySQL, Oracle, or SQL Server.

---

## 1. Why Are "Create and Read Data" Tests Insufficient?

A typical test:

```java
@Test
void saveAndFindInvoice() {
    Invoice invoice = repository.save(newInvoice("A", "INV-001"));
    assertThat(repository.findById(invoice.getId())).isPresent();
}
```

only proves one tenant's workflow can read back what it wrote. It **does not prove** tenant B cannot read that same ID. An implementation could strip out every tenant condition and this test would still pass.

Security testing requires **negative assertions**:

- Tenant A reads B's ID → must not receive B's content.
- Tenant A calls `existsById(idB)` → must not reveal existence if the contract requires hiding it.
- Tenant A updates/deletes B's ID → must not alter B's row.
- Tenant A calls search/count/export → must exclude B, including metadata.
- Cache already holds B's DTO → A must not retrieve that DTO.
- Async job targets tenant A while connection/session holds B's context → must not execute against B.
- Tenants A and B share a business key → unique constraint must not block the other tenant wrongly.
- Migration of schema A fails → schema B must not be marked migrated or hit the wrong connection.

These invariants must be defined upfront, not checked only after a data leak occurs.

## 2. Three Multi-Tenancy Storage Models

| Model | Example | Physical isolation | What to test |
|---|---|---|---|
| **Shared tables + tenant discriminator** | `invoice(tenant_id, id, ...)` | Tenants share tables | Every query/mutation preserves the tenant predicate |
| **Schema per tenant** | `tenant_a.invoice`, `tenant_b.invoice` | Tables separated by schema | Right schema/`search_path`/connection, per-schema migrations |
| **Database per tenant** | `db_tenant_a`, `db_tenant_b` | Separate databases | Right `DataSource`, credentials, pool, and per-DB migrations |

These models do not rule out isolating demanding tenants separately. A SaaS can place small tenants on shared tables and large tenants on dedicated databases, though that increases routing/migration complexity.

### 2.1. An Overview Diagram

```mermaid
flowchart TD
    A["Authenticated request / background job"] --> B["Tenant authorization + context"]
    B --> C["Service transaction"]
    C --> D["Hibernate Session/EntityManager"]
    D --> E{"Storage model"}
    E --> F["Shared table: tenant_id"]
    E --> G["Schema per tenant"]
    E --> H["Database per tenant"]
    F --> I["Isolation tests + tenant predicates/RLS"]
    G --> J["Schema routing + reset + migration version"]
    H --> K["Connection pool routing + migration version"]
```

### 2.2. Separating "Tenant Identity" from "Access Permission"

A request targeting path:

```text
GET /tenants/123/invoices/9001
```

does not mean the caller is allowed to pick any `tenantId=123`. The system must verify:

1. Caller is authenticated.
2. Caller belongs to organization 123 or holds valid administrative permissions.
3. Tenant 123 is active, not suspended or deleted per policy.
4. Tenant maps to a valid datasource/schema.
5. All downstream operations use the exact verified tenant.

**A request-supplied tenant ID is untrusted input until authorized.**

## 3. Threat Model: Data-Leak Vectors to Consider

Multi-tenant data leaks go far beyond a `SELECT *` missing `WHERE tenant_id`.

| Attack/bug vector | Example | Consequence |
|---|---|---|
| IDOR/direct object reference | A guesses B's invoice ID | Reads/modifies B's object |
| Search/list | Forgot tenant filter in dynamic query | B's rows leak into A's list |
| Count/exists | Returns total document count across DB | Leaks existence/operational scale |
| Association | A loads B's child via broken FK | Exposes B's graph |
| Native SQL/JDBC | Raw query lacks tenant | Bypasses ORM restrictions |
| Bulk update/delete | `UPDATE ... WHERE status=?` | Modifies/deletes rows across all tenants |
| Caching | Cache key contains only `documentId` | Serves B's DTO to A |
| Thread reuse | Uncleared `ThreadLocal` tenant | Next request inherits prior context |
| Connection pool | `search_path` not reset | A's SQL executes on B's schema |
| Async/events | Message missing tenant context | Worker picks wrong default tenant |
| Logging/exports | Logs/CSV include another tenant's rows | Indirect leak |
| Migration routing | Migrator picks wrong schema/DB | DDL or backfill hits wrong tenant |

A sound design combines defense layers: **application authorization, tenant-aware ORM/data access, properly scoped constraints, DB privileges/RLS where suitable, and integration/security tests**.

## 4. Define Test Invariants Before Writing Code

Suppose a request is authorized for tenant A. At minimum:

**Read invariant:** Every API returns only A's data or permitted shared resources. Never return B's objects, even via nested associations, pagination metadata, or exports.

**Write invariant:** Transaction A's effect on B's private data is zero, even when A knows B's exact primary key.

**Routing invariant:** The `EntityManager`/connection used for A always points to A's storage partition per protocol; never retains the schema/tenant of a prior request.

**Cache invariant:** Caches never allow A's query to consume B's private results.

**Migration invariant:** A tenant is marked schema version `Vn` only after corresponding changes complete and are verified per the migration contract.

**Recovery invariant:** A failed migration on A never causes the runner to "skip ahead" recording `Vn` for B or falsely marking A complete.

**Admin invariant:** Cross-tenant super-admin access exists only on explicitly authorized, audited paths and never weakens normal user access paths.

These invariants form the baseline for test matrices and deployment gates.

## 5. Shared-Table Schema Example

Suppose two tables:

```sql
CREATE TABLE invoice (
    id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    invoice_number VARCHAR(80) NOT NULL,
    amount NUMERIC(18, 2) NOT NULL,
    status VARCHAR(24) NOT NULL,
    CONSTRAINT uk_invoice_tenant_number
        UNIQUE (tenant_id, invoice_number),
    CONSTRAINT uk_invoice_tenant_id
        UNIQUE (tenant_id, id)
);

CREATE TABLE invoice_line (
    id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    invoice_id BIGINT NOT NULL,
    description VARCHAR(200) NOT NULL,
    CONSTRAINT fk_invoice_line_same_tenant
        FOREIGN KEY (tenant_id, invoice_id)
        REFERENCES invoice (tenant_id, id)
);
```

This DDL illustrates a **same-tenant FK** strategy: a line carrying tenant A cannot reference an invoice belonging to tenant B when the composite FK is enforced.

### 5.1. Why Is `invoice_id` Alone Insufficient?

If `invoice_line(invoice_id)` references `invoice(id)` without checking `tenant_id`, a mapper bug can create a tenant-A line pointing to B's invoice. Join queries along that FK can pull B's object into A's graph or create invalid links.

Composite FKs or suitable domain constraints prevent the bug in the database, even when an ORM service misses a check.

### 5.2. Unique Constraints Must Match Business Scope

If two organizations are permitted to share invoice number `INV-001`, then:

```sql
UNIQUE (invoice_number)
```

has the wrong scope. Constraint:

```sql
UNIQUE (tenant_id, invoice_number)
```

allows A and B to share the same invoice number while blocking duplicates inside one tenant. Conversely, truly global keys requiring system-wide uniqueness keep their own global scope.

## 6. Entity with Tenant Discriminator

Simplified example using Hibernate `@TenantId` support for tenant-partitioned models:

```java
import jakarta.persistence.*;
import org.hibernate.annotations.TenantId;
import java.math.BigDecimal;

@Entity
@Table(name = "invoice")
public class Invoice {

    @Id
    private Long id;

    @TenantId
    @Column(name = "tenant_id", nullable = false)
    private Long tenantId;

    @Column(name = "invoice_number", nullable = false)
    private String invoiceNumber;

    @Column(nullable = false, precision = 18, scale = 2)
    private BigDecimal amount;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private InvoiceStatus status;

    protected Invoice() {}

    public Long getId() { return id; }
    public Long getTenantId() { return tenantId; }
    public String getInvoiceNumber() { return invoiceNumber; }
}
```

`@TenantId` is **Hibernate-specific**, not a standard Jakarta Persistence annotation. How Hibernate handles tenant discriminators, ID/generator requirements, collections, and tenant resolvers must be checked for your ORM version. Entities may use global `id` keys as shown or composite keys, depending on architecture.

### 6.1. Do Not Replace `@TenantId` with a Plain `tenantId` Field Expecting Auto-Filtering

With only:

```java
@Column(name = "tenant_id")
private Long tenantId;
```

Hibernate does not treat it as a tenant discriminator with multi-tenancy enforcement. You must use an explicit mechanism: `@TenantId` per version, tenant-aware query guards, `@Filter`, DB RLS, or a combination suited to your threat model.

### 6.2. Support Boundaries Across Hibernate Series

Hibernate versions differ in:

- How multi-tenant mode bootstraps.
- Configuring `CurrentTenantIdentifierResolver`.
- `@TenantId` support.
- Tenant ID types.
- Database/schema routing APIs.
- Cache tenant isolation.
- HQL bulk, native SQL, and direct-key lookup behavior.

Never copy an example from another version verbatim without testing on your running library.

## 7. Where Does Tenant Context Come From?

Safe flow for an HTTP request:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Security filter
    participant T as Tenant context
    participant A as Service
    participant H as Hibernate
    participant DB as Database
    C->>S: Request + credentials + requested tenant
    S->>S: Authenticate and authorize membership
    S->>T: Establish verified tenant context
    S->>A: Invoke application service
    A->>H: Open tenant-aware Session/transaction
    H->>DB: Query target tenant's data
    DB-->>A: Scoped rows
    A-->>C: DTO
    S->>T: Clear context in finally
```

**Never** grab a tenant from an untrusted header and feed it straight into a `Session`:

```java
String tenantId = request.getHeader("X-Tenant-Id");
tenantContext.set(tenantId); // Wrong without permission checks.
```

Authorize tenant access before setting context; when a caller holds permissions for multiple tenants, pick from the permitted set.

### 7.1. Fail-Closed Principle

When context lacks a tenant or the tenant is invalid:

- Reject operations on tenant data; never pick a "default tenant" unconditionally.
- Never fall back to `public` schema or a shared database simply because the resolver returned null.
- For background jobs, tenant must be a mandatory field from verified metadata.
- Administrative cross-tenant mode must exist only under explicit protocols and permissions.

Unsafe defaults turn a missing-context bug into widespread data exposure.

## 8. `CurrentTenantIdentifierResolver`

Hibernate provides an interface to determine the current tenant when initializing a `Session` under configured multi-tenancy modes. Conceptual example:

```java
import org.hibernate.context.spi.CurrentTenantIdentifierResolver;

public class TenantResolver
        implements CurrentTenantIdentifierResolver<String> {

    private final TenantContext context;

    public TenantResolver(TenantContext context) {
        this.context = context;
    }

    @Override
    public String resolveCurrentTenantIdentifier() {
        return context.requireAuthorizedTenant();
    }

    @Override
    public boolean validateExistingCurrentSessions() {
        return true;
    }
}
```

`TenantContext` is an application-defined abstraction; `requireAuthorizedTenant()` must throw if no authorized tenant is present. Generic types and how the resolver is supplied to Hibernate vary across Hibernate series.

### 8.1. What Does `validateExistingCurrentSessions()` Help With?

In configurations using current-session context, depending on implementation, Hibernate checks whether an existing Session's tenant matches the current tenant resolver. This helps catch switching tenant context while reusing an old Session.

Yet it does not replace tenant-aware connection routing, constraints, API authorization, or cache testing. Never treat this boolean as "multi-tenant security is enabled for all queries."

### 8.2. Tenant ID Is the Session's Identity, Not an Arbitrary Query Parameter

A Hibernate `Session` opened for tenant A should not be treated as tenant B simply by changing a `ThreadLocal`.

To work with another tenant, close the current unit of work and create a matching `Session`/transaction for the new tenant per framework contracts.

## 9. Schema-per-Tenant: Connection Routing

With one database holding multiple schemas, Hibernate can use `MultiTenantConnectionProvider` to acquire connections and select the tenant's schema.

Diagram:

```text
Tenant A -> Connection -> schema tenant_a -> invoice
Tenant B -> Connection -> schema tenant_b -> invoice
Tenant C -> Connection -> schema tenant_c -> invoice
```

An implementation must handle carefully:

- Returning the right connection for the tenant.
- Switching schema before running queries (if driver/DBMS supports it).
- Resetting schema when returning the connection to the pool.
- Never using tenant ID directly as an SQL identifier without allowlisting.
- Ensuring metadata/DDL bootstrap connections do not run against the wrong schema.
- Controlling transaction isolation and pool reuse.

### 9.1. Routing Pseudocode

```java
Connection getConnection(String tenantId) throws SQLException {
    String schema = registry.requireAllowedSchema(tenantId);
    Connection connection = dataSource.getConnection();

    try {
        connection.setSchema(schema);
        return connection;
    } catch (SQLException ex) {
        connection.close();
        throw ex;
    }
}

void releaseConnection(
        String tenantId, Connection connection) throws SQLException {
    try {
        connection.setSchema("app_default");
    } finally {
        connection.close();
    }
}
```

This is **connection-provider-level pseudocode**, not a complete `MultiTenantConnectionProvider` implementation. Some DBMSs/drivers support `Connection.setSchema` differently; connection pools have specific behaviors. In real applications, test reset behavior under errors, transaction rollbacks, timeouts, and reuse.

### 9.2. Never Concatenate Schema Names from Requests

Wrong:

```java
statement.execute("SET search_path TO " + requestTenant);
```

A tenant ID or schema name is an **identifier**, normally unbindable as a `?` value in SQL. Map server-side from an authorized tenant ID to a **registered and validated/quoted** schema name.

Example:

```text
tenantId="org-42" -> registry.schemaName="tenant_000042"
```

Never let clients supply `tenant_000042` or arbitrary SQL strings as schema identifiers.

## 10. Database-per-Tenant: `DataSource` Routing

Separate-database model:

```text
Tenant A -> Pool A -> DB A
Tenant B -> Pool B -> DB B
Tenant C -> Pool C -> DB C
```

Characteristics:

- Easier to define per-tenant backups, restores, and migrations.
- Stronger physical isolation than shared schemas.
- Resource overhead managing pools, connections, secrets, and monitoring.
- Harder cross-tenant analytics.
- Schema upgrades require per-DB version tracking.
- Risk of misrouting if registry/mapping caches contain bugs.

### 10.1. The Registry Is a Critical Component

Example metadata:

| tenant_id | storage_mode | target | schema_version | state |
|---|---|---|---|---|
| org-10 | DATABASE | db_customer_10 | V12 | ACTIVE |
| org-20 | SCHEMA | shared/tenant_20 | V11 | MIGRATING |
| org-30 | SHARED | app/shared | V12 | ACTIVE |

The `target` column must be protected from unauthorized modification, validated, and must never point to another owner's database/schema.

**The tenant registry is a control plane, not arbitrary request data.**

## 11. Hazards of Duplicate Tenant IDs and the Identity Map

If a shared-table model makes `invoice.id` unique only per `(tenant_id, id)` rather than globally, Hibernate must recognize entity identity and tenant cleanly via the mapping/multi-tenancy strategy.

A `Session` must never treat:

```text
Tenant A, invoice ID 7
Tenant B, invoice ID 7
```

as the same business object. Align entity keys/multi-tenancy identifiers with your Hibernate version.

With schema/database-per-tenant, having `id=7` across multiple tenants is normal, yet **never share one `Session` across tenants**.

### 11.1. Never Rely on Hard-to-Guess IDs for Security

Using random UUIDs instead of sequential IDs hinders guessing, yet never replaces authorization. Users can still learn B's UUID via logs, emails, events, URLs, or accidental sharing.

A good test uses **B's real ID** and exercises every access path from A.

## 12. Required Test Fixture Set

Create at least three tenants:

```text
Tenant A (org-a):
    invoice A1: id=101, number=INV-001, amount=100
    invoice A2: id=102, number=INV-002, amount=200
    line A1-L1 -> invoice A1

Tenant B (org-b):
    invoice B1: id=201, number=INV-001, amount=9000
    invoice B2: id=202, number=INV-003, amount=8000
    line B1-L1 -> invoice B1

Tenant C (org-c):
    empty tenant, no invoices
```

With separate schemas/databases, you can intentionally use **the same `id=101`** in A and B to test routing; in shared-table examples with global primary keys, keep IDs distinct while testing duplicate business numbers.

### 12.1. Why Are Duplicate Business Keys Needed?

When both A and B have `invoice_number=INV-001`, tests catch unscoped queries like:

```sql
SELECT * FROM invoice WHERE invoice_number='INV-001';
```

instead of accidentally passing because values happened to be unique across a tiny fixture.

### 12.2. Why Is an Empty Tenant Needed?

Tenant C acts as a negative fixture for counts/lists. If a request for C returns A/B data, routing/query policy is clearly broken rather than disguised by C having its own rows.

## 13. First Test: Root Queries See Only the Current Tenant

Conceptual integration test:

```java
@Test
void tenantAOnlySeesItsInvoices() {
    List<InvoiceView> result =
        runAsTenant("org-a", () -> invoiceQuery.list());

    assertThat(result)
        .extracting(InvoiceView::invoiceNumber)
        .containsExactlyInAnyOrder("INV-001", "INV-002");

    assertThat(result)
        .allMatch(row -> row.tenantId().equals("org-a"));
}
```

`runAsTenant` is a **custom test helper** that sets an authenticated tenant context and opens a proper transaction/`Session`. Never simply mutate a global variable inside an already-open Session.

### 13.1. Also Test Counts

```java
long aCount = runAsTenant("org-a", invoiceQuery::count);
long bCount = runAsTenant("org-b", invoiceQuery::count);
long cCount = runAsTenant("org-c", invoiceQuery::count);

assertThat(aCount).isEqualTo(2L);
assertThat(bCount).isEqualTo(2L);
assertThat(cCount).isZero();
```

Counts can leak organizational scale if queries omit scope. Never test lists while skipping summary metrics.

### 13.2. Never Mask Bugs by Filtering in Test Assertions

If a service returns all 4 invoices and the test writes:

```java
result.stream()
      .filter(x -> x.tenantId().equals("org-a"))
      .toList();
```

before asserting, the test passes despite an API leak. **Assert directly on the real response**, never filtering on behalf of the code under test.

## 14. Access by ID: Testing for IDOR

A common bug in many systems:

```java
@GetMapping("/invoices/{id}")
public InvoiceDto getInvoice(@PathVariable Long id) {
    return mapper.toDto(repository.findById(id).orElseThrow());
}
```

If `findById` is not properly tenant-scoped in your strategy/provider, A can request B's ID.

Mandatory test:

```java
@Test
void tenantACannotGetTenantBInvoiceByKnownId() {
    assertThatThrownBy(() ->
        runAsTenant("org-a", () -> invoiceService.get(201L))
    ).isInstanceOf(NotFoundOrForbiddenException.class);
}
```

`NotFoundOrForbiddenException` is an illustrative application exception; APIs may return HTTP 404 to conceal existence or 403 per policy. What matters is **never returning B's data**.

### 14.1. Check Variants

- `repository.findById(idB)`.
- `entityManager.find(Invoice.class, idB)`.
- `getReferenceById(idB)` followed by accessing a field.
- `existsById(idB)`.
- `getByInvoiceNumber("INV-001")` when A and B share that number.
- `SELECT` by ID in `@Query`.
- Graph traversal from an A entity across an association whose FK points to B.
- Admin/reconciliation service paths.

Results across these APIs are not necessarily identical across multi-tenant strategies. **Test against your security contract instead of guessing Hibernate's behavior.**

## 15. Correctness of `getReference` and Lazy Loading

`getReferenceById`/`EntityManager.getReference` may return a proxy without firing SQL immediately. Therefore:

```java
Invoice reference = repository.getReferenceById(201L);
```

neither proves tenant A can view B's invoice nor proves B is blocked.

Tests must **trigger the proxy**:

```java
assertThatThrownBy(() ->
    runAsTenant("org-a", () -> {
        Invoice ref = repository.getReferenceById(201L);
        return ref.getInvoiceNumber();
    })
).isInstanceOfAny(
    EntityNotFoundException.class,
    SecurityException.class
);
```

The assertion is conceptual: exception types vary by strategy/provider; standardize them into an API contract. Tests verifying lazy loading must not end immediately after grabbing a reference.

### 15.1. Load Timing Matters

When serializing DTOs after the service transaction closes, lazy loading can trigger `LazyInitializationException` before tenant policies are checked. Fetch required data inside a tenant-scoped transaction and return DTOs rather than letting serializers traverse managed graphs.

## 16. Testing That Associations Do Not Bridge Across Tenants

An `Invoice` has many `InvoiceLine`s. If the FK checks invoice ID without checking tenant, a cross-tenant link can be created.

Intentional negative fixture:

```text
Invoice A1 (tenant=A)
Line X (tenant=B, invoice_id=A1.id)
```

With the composite FK from Section 5, the database must reject this. If the schema lacks such a constraint, service/query tests must catch and reject the invalid link.

### 16.1. Both To-One and To-Many Must Be Checked

- `invoice.getCustomer()` may load an unscoped target if mis-mapped.
- `customer.getInvoices()` may load child rows from another tenant if FKs/tenant filters are missing.
- Many-to-many link tables can bridge A–B.
- Eager join fetches and lazy collection loads can emit different SQL.
- Native queries loading object graphs can bypass ORM rules.

Never test only root `Invoice`; test **paths through the object graph**.

## 17. `LEFT JOIN`, `COUNT`, and Paging Can Leak Indirectly

Example listing invoices with line counts:

```hql
select i.id, count(l.id)
from Invoice i
left join i.lines l
group by i.id
```

If line joins/filters are mis-scoped, lines from another tenant could enter the aggregate even without returning individual lines.

Tests:

1. A has an invoice with zero lines → count must be `0`.
2. A has an invoice with two lines → count `2`.
3. B has lines with numbers matching A's → never alters A's count.
4. Empty tenant C → count `0`.
5. `Page.totalElements` counts root invoices accurately, not joined rows.
6. Sorting/pagination returns the right tenant across multiple pages.

### 17.1. Never Let SQL Filters Alter `LEFT JOIN` Unintentionally

A child predicate placed in `WHERE` turns an outer join into inner-like behavior, dropping roots without children. When preserving roots, use `ON` or subqueries carefully and inspect SQL. You must prevent leaks while preserving business logic.

## 18. Native SQL and JDBC: Bypass Paths Must Be Tested

Dangerous example:

```java
em.createNativeQuery(
    "SELECT id, amount FROM invoice WHERE id = :id"
)
.setParameter("id", invoiceId)
.getResultList();
```

With shared-table discriminators, Hibernate **does not automatically rewrite** this native query to inject a tenant predicate in all cases.

Safer with explicit scoping:

```java
em.createNativeQuery(
    """
    SELECT id, amount
    FROM invoice
    WHERE tenant_id = :tenantId
      AND id = :id
    """
)
.setParameter("tenantId", authorizedTenantId)
.setParameter("id", invoiceId)
.getResultList();
```

`authorizedTenantId` must come from a valid identity/authorization context. With RLS on shared tables, the database adds an extra layer of enforcement.

### 18.1. SQL Without a Tenant Column Can Still Be "Right" in Schema-per-Tenant

`SELECT * FROM invoice` reads only the current tenant if the connection truly binds to `tenant_a`'s schema and cannot see others. Yet if `search_path` retains `tenant_b` from the pool, it leaks even though the SQL itself has no `tenant_id`.

Therefore, native SQL tests must reflect the **storage model**, not merely grep for `WHERE tenant_id`.

## 19. Bulk `UPDATE`/`DELETE`: Testing Against Mutating the Wrong Tenant

A job might write:

```java
em.createQuery(
    "update Invoice i set i.status = :status"
)
.setParameter("status", InvoiceStatus.CANCELLED)
.executeUpdate();
```

Without a tenant guard, an HQL bulk mutation can affect beyond the intended scope. Mutation paths have distinct semantics from row-by-row managed entity updates; Hibernate filters, callbacks, and `@Version` do not apply identically by default.

An explicitly guarded query:

```java
int affected = em.createQuery(
    """
    update Invoice i
    set i.status = :status
    where i.tenantId = :tenantId
      and i.id = :id
    """
)
.setParameter("status", InvoiceStatus.CANCELLED)
.setParameter("tenantId", authorizedTenantId)
.setParameter("id", invoiceId)
.executeUpdate();
```

### 19.1. Verify Write Conditions Against Fresh Database State

From tenant A:

1. Snapshot B's invoices before the mutation.
2. Run bulk `UPDATE`/`DELETE` in A's context, attempting to pass B's ID.
3. Commit or roll back per scenario.
4. Open a **fresh** Session/transaction under tenant B.
5. Compare all mutable fields on B.
6. Expect B unchanged.
7. Check affected row counts, auditing/side effects, and optimistic version policies.

Never assert only that a controller threw an error while ignoring post-request database state.

## 20. Database Row-Level Security as an Extra Defense Layer

In PostgreSQL, **Row-Level Security (RLS)** enforces tenant policy at the database layer even if a query omits `WHERE tenant_id`.

Illustrative example for a shared table:

```sql
ALTER TABLE invoice ENABLE ROW LEVEL SECURITY;
ALTER TABLE invoice FORCE ROW LEVEL SECURITY;

CREATE POLICY invoice_tenant_policy
ON invoice
USING (
    tenant_id = NULLIF(
        current_setting('app.tenant_id', true), ''
    )::bigint
)
WITH CHECK (
    tenant_id = NULLIF(
        current_setting('app.tenant_id', true), ''
    )::bigint
);
```

Assumes a numeric tenant ID and a securely set DB session variable `app.tenant_id`. Predicates must be reviewed against PostgreSQL version, role ownership, other policies, and admin needs. RLS **does not replace authentication**: if an app user can arbitrarily set the tenant variable from an unverified request, the policy can still be bypassed.

### 20.1. DB Roles Must Be Configured Properly

- Runtime roles must not have `BYPASSRLS`.
- Table owners have bypass privileges unless `FORCE ROW LEVEL SECURITY` is set; verify exact role/ownership behavior.
- Migration/admin roles use separate credentials from app runtime.
- `USING`/`WITH CHECK` policies apply per operation/role.
- Never open native SQL superuser connections for application code.

### 20.2. `SET LOCAL` and Connection Pooling

Within a PostgreSQL transaction, set context:

```sql
SELECT set_config('app.tenant_id', '10', true);
```

Argument `true` makes it local to the current transaction. Use bind parameters:

```java
entityManager.createNativeQuery(
    "select set_config('app.tenant_id', :tenant, true)"
)
.setParameter("tenant", authorizedTenantId.toString())
.getSingleResult();
```

Ensure setting context and running queries happen in **the exact same transaction/connection**, before data access. Without a transaction, a connection pool might issue a different connection where context is absent. Test commit, rollback, and connection reuse.

## 21. Testing Pool Leaks Between Tenant A and Tenant B

With schema-per-tenant or RLS session context, test the sequence:

```text
1. Borrow physical connection #1
2. Set tenant A / schema tenant_a
3. Query A
4. Return connection
5. Borrow same physical connection #1
6. Set tenant B / schema tenant_b
7. Query B
8. Assert no A remains
```

Additional test cases:

- A's query throws `SQLException` before release.
- A's transaction rolls back.
- A's request times out or cancels.
- Connection eviction/reconnect/failover.
- Prepared statement/cache reuse.
- Async task hopping threads.
- Tiny pool, max 1 connection to force reuse.
- Large pool under concurrent load.

### 21.1. Test Instrumentation Should Verify Real SQL Context

With schema strategies, tests can query DB metadata like `current_schema()` (PostgreSQL) to confirm the connection sits on the right schema. Never use this introspection as a production authorization mechanism; it is strictly an observation tool.

With RLS, test an unfiltered raw `SELECT` under the runtime role to prove the database policy blocks other tenants' rows.

## 22. First-Level Cache and Changing Tenant Context

An `EntityManager`/Hibernate `Session` maintains an identity map. Loading an Invoice for tenant A and then flipping a `ThreadLocal tenant` to B on the same Session causes unsafe behavior: the ORM returns the already-managed object from context without issuing new SQL.

Therefore:

- Never switch the tenant of a running unit of work.
- Never reuse the same persistence context across requests of different tenants.
- Never treat `EntityManager` as a stateful singleton.
- In isolation tests, open a fresh transaction/`Session` when switching tenants.
- Current-session tenant checks in Hibernate help where supported, yet never replace these invariants.

**Tenant context is part of the `Session` lifecycle, not merely a request decoration.**

## 23. Cache Keys: Never Mix Data Across Tenants

Caches exist at multiple layers:

| Cache | Risk |
|---|---|
| Hibernate first-level | Reusing the same Session with a different tenant context |
| Hibernate second-level | Keys/provider config incompatible with tenant separation |
| Hibernate query cache | Query cache keys/filter parameters and tenant must align |
| Spring `@Cacheable` | Method key holds only ID without tenant |
| Distributed cache (Redis, etc.) | Namespace/key collisions across tenants |
| CDN/API cache | Auth/tenant-scoped responses cached publicly |

Suspicious example:

```java
@Cacheable("invoice-view")
public InvoiceDto loadInvoice(long invoiceId) {
    return repository.findById(invoiceId)
        .map(mapper::toDto)
        .orElseThrow();
}
```

If invoice IDs can collide across tenant DBs/schemas, an ID-only cache key is clearly broken. Even with global IDs, tenant authorization and visible fields can differ.

### 23.1. How to Test Cache Poisoning

1. From B, call B's invoice endpoint; verify the cache holds the result.
2. From A, call the same ID.
3. Expect A never receives B, even when queries do not hit the DB.
4. Reverse A→B order and switch contexts across threads.
5. Verify invalidation after deletions or role changes.
6. Test null/not-found cache entries per scope as well.

Add the tenant to cache keys **and** enforce authorization on every request or cache only tenant-scoped DTOs; never rely on cache keys as the sole defense against unauthorized access.

## 24. Background Jobs, Events, and Async

An HTTP filter can establish tenant context, yet a worker receiving a message:

```json
{"jobId":"job-12","tenantId":"org-b","invoiceId":201}
```

has no authenticated HTTP security context automatically.

Requirements:

1. Message provenance is verified or comes from a trusted internal queue.
2. Tenant ID exists and is authorized for the job.
3. Registry points to the right storage partition.
4. Worker creates a `Session`/transaction for that tenant.
5. Context clears in `finally`.
6. Retries retain exact tenant ID and idempotency key.
7. Logs/metrics never leak PII beyond policy.

### 24.1. `ThreadLocal` Does Not Auto-Propagate Across `@Async`

Across thread pools, Reactor, or `CompletableFuture`, `ThreadLocal` may fail to propagate, or old threads may retain stale context on faulty cleanup.

Never work around this with a global static `currentTenant`. Use explicit tenant parameters in job payloads/transaction runners or context propagation designed and tested for your concurrency model.

## 25. Multi-Tenant Tests Must Use Real Transactions

A `@DataJpaTest` often wraps the test in an outer transaction that rolls back at the end. Switching tenant context inside that single transaction leaves the Hibernate `Session` bound to the first tenant without rerouting.

For isolation tests:

- Use a helper that opens a fresh transaction per tenant.
- Separate fixture setup and assertions into committed transactions.
- Never let an outer test transaction join tenant sessions.
- With `TransactionTemplate`, remember `REQUIRED` propagation joins outer transactions.
- Invoke services via Spring proxies or directly through the transaction manager.
- Verify database state post-commit/rollback using a fresh `EntityManager`.

### 25.1. Why Can Same-Context Tests Pass Falsely?

If setup persisted Invoice B inside the same Session and assertion A calls `findById(idB)`, the first-level cache returns B's object even if SQL filtering would block it in a new Session. That represents a real bug if production reuses contexts, while preventing tests from distinguishing SQL routing from cache state.

Write **two separate test groups**: isolation under fresh Sessions, and negative failure tests when contexts are improperly reused. Never lump them into one ambiguous test.

## 26. Testing Concurrent Requests Across Different Tenants

Example scenario:

```text
Thread 1: tenant A, loops reading invoice A1 100 times
Thread 2: tenant B, loops reading invoice B1 100 times
Thread 3: tenant C, loops asserting count = 0
Thread 4: admin job importing invoices for B
```

Use concurrency barriers so requests interleave while connections and worker threads are reused. Assertions:

- Zero responses contain data from another tenant.
- A/B counts remain exact.
- B's writes never alter A.
- Connection schemas/contexts never leak.
- Exception paths never leave tenant context behind.
- Subsequent thread pool tasks never inherit prior tenants.

Never run sequential A→B in one test and consider concurrency tested.

## 27. Cross-Tenant IDOR in APIs and Authorization

High-risk endpoints:

```text
GET /invoices/{id}
PATCH /invoices/{id}
DELETE /invoices/{id}
GET /customers/{id}/invoices
POST /files/{id}/download
GET /reports?invoiceId={id}
```

Test using **valid IDs from another tenant**. Include:

- Path IDs.
- Nested path IDs.
- Query parameters.
- Request body IDs.
- GraphQL node IDs.
- CSV export requests.
- Webhook callbacks.
- Search filters.
- Attachment signed URLs.
- Batch APIs mixing IDs from A and B.

For batch APIs, define whether to reject the entire batch or return only allowed IDs—avoid "silently skipping B's ID" if callers can infer existence from counts or error details.

### 27.1. Response Status and Timing

One product returns 404 for another tenant's object to hide existence; another returns 403 per security policy. Keep semantics consistent without leaking details in verbose error messages or unnecessary response differences.

Timing side-channels are difficult to eliminate completely, yet count/search/debug endpoints leak far more directly and deserve priority testing.

## 28. Repository Convenience Is Not Authorization

`JpaRepository<Invoice, Long>` provides `findAll`, `findById`, `deleteById`, and `count`. It has no awareness of which tenant a caller may access unless the data-access layer/ORM/DB is properly configured and used.

A clear pattern for shared-table:

```java
public interface InvoiceRepository
        extends JpaRepository<Invoice, Long> {

    Optional<Invoice> findByIdAndTenantId(
        Long id, Long tenantId
    );

    Page<Invoice> findByTenantId(
        Long tenantId, Pageable pageable
    );

    long countByTenantId(Long tenantId);
}
```

And the service obtains the tenant ID from the authenticated context, never arbitrary input.

Still, **never conclude** that adding `AndTenantId` to a few methods suffices. Inherited methods like `findAll` can still be called elsewhere; native/bulk/custom queries and association traversals need a unified policy.

## 29. Inspecting Query Logs Without Exposing Sensitive Data

In test environments, enable Hibernate SQL logging/statistics:

```properties
spring.jpa.show-sql=true
spring.jpa.properties.hibernate.format_sql=true
spring.jpa.properties.hibernate.generate_statistics=true
```

Tests can verify SQL targets the right table/schema/tenant predicate per model. Still, query logs are **secondary observations**; assertions must still verify actual persisted data and responses.

### 29.1. Safe Operational Logging

Helpful fields:

```text
requestId=req-42
tenantAlias=org-a
sessionTenant=org-a
storageTarget=shared/tenant_0001
queryCategory=invoice-list
rowsReturned=2
```

Never log customer emails, detailed invoice amounts, tokens, JDBC passwords, or raw SQL bind params containing arbitrary PII. Tenant identifiers themselves can be sensitive in some domains; use safe aliases or hashing/retention controls.

## 30. Isolation Test Matrix by Strategy

| Test | Discriminator shared table | Schema per tenant | Database per tenant |
|---|---|---|---|
| Root HQL query | Check `tenant_id` scope | Check selected schema | Check selected datasource |
| Direct `findById` | Check tenant-aware load | Same ID in A/B returns respective row | Same ID in A/B returns respective row |
| Native SQL | Explicit tenant/RLS | Right schema/`search_path` | Right DB |
| Bulk DML | Explicit tenant guard/RLS | Right schema | Right DB |
| Cross-tenant FK | Composite FK/guards | FK scoped inside schema | Cross-DB FKs generally unavailable |
| Cache | Tenant-aware keys/provider | Tenant-aware keys/provider | Tenant-aware keys/provider |
| Pool reuse | DB session tenant/RLS context | Schema reset on release | Pool/datasource routing |
| Migration | One shared schema with tenant data backfill | Migrate every tenant schema | Migrate every tenant DB |
| Restore | Per-tenant logical restore can be hard | Schema restore depends on DB features | DB-level restore often simpler |

**No strategy lets you skip security testing.** Bugs merely shift from query predicates to connection routing or the tenant registry.

## 31. Designing Test Helpers at the Right Boundary

A helper may accept a tenant and a lambda, opening a tenant-scoped `Session`/transaction **after** setting context:

```java
public <T> T runAsTenant(
        AuthorizedTenant tenant,
        Supplier<T> work) {

    tenantContext.set(tenant);
    try {
        return transactionTemplate.execute(status -> work.get());
    } finally {
        tenantContext.clear();
    }
}
```

This is only a skeleton. Default `transactionTemplate` may join an outer transaction; ensure no stale Session or extraneous transaction exists. `AuthorizedTenant` should be constructed post-authorization (trusted fixture in tests). With per-connection tenant routing, the provider must see the tenant identifier at the right moment.

### 31.1. Never Use Test Helpers to Bypass the Security Layer

A unit test calling `setTenant("A")` directly does not prove HTTP auth middleware works. You need all four:

- **Repository/ORM tests** checking data-layer tenant semantics.
- **HTTP integration tests** checking membership/role/header/path handling.
- **Database policy tests** if using RLS.
- **End-to-end tests** checking responses, caches, and exports.

## 32. Testing RLS as an Independent Component

When using PostgreSQL RLS, write tests using the **runtime DB role**, never a migration or superuser role:

1. Set `app.tenant_id=A` inside a transaction.
2. Run `SELECT * FROM invoice` without a tenant predicate.
3. Expect only A.
4. Attempt `UPDATE invoice SET amount=0 WHERE id=idB`.
5. Expect B unchanged.
6. Attempt `INSERT` of a row with `tenant_id=B` from context A.
7. Expect `WITH CHECK` rejection.
8. Reset transaction, switch to context B.
9. Verify B's results.
10. Without setting tenant context → fail closed.

If tests run as a role with `BYPASSRLS`, they fail to verify real user policy enforcement.

### 32.1. Separating Migration Role Privileges

Migration runners may require RLS-bypass or elevated DDL privileges. They must use a distinct identity from the runtime role and run only inside deployment pipelines. Never let a controller inject the migration `DataSource` and run user queries as superuser.

## 33. Why Are Multi-Tenant Migrations More Complex Than Single-Schema?

In a single database, a release runs:

```text
V12__add_payment_reference.sql
```

once and starts the application. With schema-per-tenant:

```text
tenant_a: V12 complete
tenant_b: V11 (migration failed)
tenant_c: V12 complete
tenant_d: V10 (offline, waiting)
```

A new app version may receive requests for an unmigrated tenant. Hence you need **per-tenant schema versions**, **compatibility windows**, and **ways to prevent traffic/routing to incompatible tenants**.

With database-per-tenant, the problem is similar while each DB carries its own connection and migration history.

### 33.1. Multi-Tenancy Has Two Kinds of Versions

- **Application release version:** the running service build.
- **Tenant schema version:** the set of migrations applied to that tenant's storage.

They do not always match. One release may need to support both V11 and V12 schemas during rollouts.

## 34. Tenant Registry and Migration State

An illustrative control-plane table:

```sql
CREATE TABLE tenant_registry (
    tenant_id VARCHAR(100) PRIMARY KEY,
    storage_mode VARCHAR(24) NOT NULL,
    storage_locator VARCHAR(500) NOT NULL,
    schema_name VARCHAR(100),
    tenant_state VARCHAR(24) NOT NULL,
    desired_schema_version VARCHAR(30) NOT NULL,
    observed_schema_version VARCHAR(30),
    last_migration_at TIMESTAMP,
    last_error_code VARCHAR(100)
);
```

Possible states:

```text
ACTIVE
PROVISIONING
MIGRATING
MIGRATION_FAILED
PAUSED
SUSPENDED
```

This table coordinates orchestration; the **source of migration truth** also includes Flyway/Liquibase history inside each tenant schema/DB when configured that way.

### 34.1. Never Mark Versions Optimistically

Wrong:

```text
On dispatching V12 migration -> registry.version=V12
```

If migration fails midway, the registry claims the upgrade succeeded while the schema remains incomplete.

Safer:

1. Claim/lock the tenant.
2. Execute migrations.
3. Inspect migration tool state and DB schema.
4. Confirm the target version applied cleanly.
5. Update the registry's observed version.
6. Open traffic per compatibility policy.

If the registry lives outside the tenant DB, never assume atomicity across both updates. Use reconciliation and an idempotent control plane.

## 35. Flyway/Liquibase: Per-Tenant Version Management

With schema-per-tenant, one option runs Flyway/Liquibase individually per schema.

Pseudo-flow:

```text
for each tenant in registry:
    validate storage locator
    acquire tenant migration lock
    create tenant-specific migration configuration
    target the tenant schema or datasource
    inspect current migration history
    migrate to desired compatible version
    validate schema/migration history
    record observed version and timestamp
    release lock
```

**Never merely enable Hibernate `ddl-auto=update` and assume migrations are solved.** Hibernate does not reliably manage renames, data backfills, cross-release compatibility, or per-tenant versioned history in the sense of Flyway/Liquibase.

### 35.1. PostgreSQL Schema-per-Tenant Conceptual API Example

```java
for (TenantDescriptor tenant : registry.activeTenants()) {
    Flyway flyway = Flyway.configure()
        .dataSource(adminDataSource)
        .schemas(tenant.requireValidatedSchemaName())
        .defaultSchema(tenant.requireValidatedSchemaName())
        .locations("classpath:db/migration/tenant")
        .load();

    flyway.migrate();
}
```

This illustrates the concept only (production needs imports, locks, retries, status tracking, error handling, validation, and DB privileges). Verify schema history table placement, `defaultSchema`, placeholders, current schema/`search_path`, and identifier quoting against your Flyway/DBMS versions.

### 35.2. Where Does the Migration History Table Live?

Two designs:

- **Each tenant schema/DB keeps its own history:** clear per-tenant version visibility and isolated changes.
- **Centralized history keyed by tenant:** requires custom orchestration/modeling not natively supported out-of-the-box by all migration tools.

When using Flyway's default per-schema setup, verify it places the history table in the intended schema. Never run all tenant migrations against one shared history table assuming every schema was upgraded.

## 36. Shared-Table Schema Changes Differ from Schema-per-Tenant

With a shared-table discriminator, a new column is typically added **once**:

```sql
ALTER TABLE invoice
ADD COLUMN payment_reference VARCHAR(100);
```

Yet **data migrations** may still need per-tenant execution:

```sql
UPDATE invoice
SET payment_reference = invoice_number
WHERE tenant_id = :tenantId
  AND payment_reference IS NULL;
```

Splitting by tenant bounds scope and tracks progress; still manage transactions and chunks to avoid long-running `UPDATE`s across millions of rows.

### 36.1. Distinguishing Schema Version from Data Version

A shared schema having the V12 column does not mean every tenant has finished backfilling `payment_reference`. You may need:

- Shared schema version V12.
- Per-tenant data migration status: `PENDING/BACKFILLING/COMPLETE`.
- Compatibility code falling back when backfill is incomplete.
- Per-tenant validation before tightening `NOT NULL`.

This is why multi-tenant migrations often require more state dimensions than a single version number.

## 37. When One Tenant's Migration Fails: Continue or Halt All?

Suppose migration V13 adds `payment_schedule`. Tenant B fails due to missing grants or bad legacy data.

Three common policies:

1. **Fail whole rollout:** halt the campaign to fix B; fits changes unable to tolerate version skew.
2. **Isolate failure:** mark B `MIGRATION_FAILED`; continue C/D while keeping B on the older app/schema or in maintenance mode.
3. **Canary first:** upgrade a chosen subset of tenants first, expanding once metrics/tests pass.

No single policy fits every organization. Base the choice on application compatibility with older schemas and blast radius.

### 37.1. Never Use Tenant Migration State to Mask Broken Data

If B sits at V11 while the app requires V12+, never flip B to `ACTIVE` on V11 just to "keep the system up." Route B to a compatible app version, keep it in maintenance, or complete its migration.

## 38. Migrations Need Resumability and Idempotency

A worker can crash halfway through 1,000 tenant schemas. On restart, it must:

- Know which tenants completed migrations.
- Know which tenants have failed/incomplete migrations.
- Avoid blindly re-running unsafe DDL.
- Avoid creating duplicate tables/indexes.
- Never mark a tenant complete without validation.
- Never lose track of tenants that never received a job.

Flyway/Liquibase history and checksums help manage migrations, yet **do not fully replace** checking idempotency, backfill state, DBMS DDL transaction behavior, and recovery procedures.

### 38.1. DDL Does Not Always Roll Back Atomically

PostgreSQL supports transactional DDL for many commands, while other DBMSs and operations have different semantics. A migration can apply partially before failing.

With MySQL/Oracle or special commands, evaluate implicit commits and repair/forward-fix policies. Never assume every migration script rolls back as one clean transaction across all databases.

## 39. Tenant Onboarding and Migration Races

An easily missed race:

```text
T1: Migrator fetches tenant list A..Z
T2: System creates tenant NEW
T3: Migrator finishes A..Z
T4: NEW is unmigrated yet traffic opens
```

You need a **tenant provisioning protocol**:

1. Insert registry row with status `PROVISIONING`.
2. Create database/schema.
3. Run migrations up to the minimum compatible version.
4. Seed baseline/reference data.
5. Verify indexes/constraints and run tenant smoke tests.
6. Transition to `ACTIVE`.
7. Only then allow traffic routing.

During an active migration campaign, newly onboarded tenants must enter the orchestration or provision straight to the target version. Never mark `ACTIVE` before the schema-ready gate passes.

## 40. Concurrent Migration Workers and Locking

Two migrators may pick up tenant A due to retries or duplicate jobs. Without coordination:

- Both see the table missing.
- Both run `CREATE TABLE`.
- One fails or leaves half-finished state.
- The registry records inconsistent versions.

Safeguards:

- Use migration tool locking at the appropriate scope.
- Add claim/lease/owner tracking on tenant migration jobs.
- Use optimistic versioning or database locks on the registry.
- Configure bounded retries with backoff.
- Enforce fencing when a lease expires while an old worker lingers.
- Re-check version/history after acquiring the lock.

**Leases only reduce contention; they do not replace idempotent migrations and recovery.**

## 41. Expand-and-Contract During Rolling Deployments

Suppose V12 renames `invoice.customer_name` to `invoice.buyer_name`. Dropping or renaming immediately breaks running old app instances.

Safer workflow:

```mermaid
flowchart TD
    A["V11: customer_name"] --> B["Expand: add nullable buyer_name"]
    B --> C["Deploy code reading fallback / dual-writing per policy"]
    C --> D["Backfill buyer_name per tenant/chunk"]
    D --> E["Validate tenant-by-tenant"]
    E --> F["Switch read path to buyer_name"]
    F --> G["Contract: drop customer_name when all apps/tenants are compatible"]
```

### 41.1. Add First, Remove Last

Expand migration:

```sql
ALTER TABLE invoice
ADD COLUMN buyer_name VARCHAR(200);
```

Illustrative backfill inside a tenant schema or with an explicit `WHERE tenant_id`:

```sql
UPDATE invoice
SET buyer_name = customer_name
WHERE buyer_name IS NULL;
```

Only after every tenant and app instance is synchronized, drop the old column. In shared tables, backfill in chunks/per tenant to control load.

### 41.2. Why Is a Compatibility Matrix Needed?

| App version | Schema V11 | Schema V12-expanded | Schema V13-contracted |
|---|---|---|---|
| Old app reading only `customer_name` | Yes | Yes if column stays | No |
| Transitional app reading fallback | Yes if mapping compatible | Yes | Must verify |
| New app reading only `buyer_name` | No | Yes after backfill | Yes |

This table is illustrative. Release pipelines must explicitly define supported code/schema combinations rather than calling every pairing compatible merely because startup succeeds.

## 42. Per-Tenant Data Backfills Must Be Metered and Checkpointed

A large migration:

```sql
UPDATE invoice
SET buyer_name = customer_name
WHERE buyer_name IS NULL;
```

on a table with hundreds of millions of rows causes heavy locking/transaction bloat and impacts users.

A backfill worker should:

- Resolve tenant scope from the registry.
- Process by ID/keyset or range in short transactions.
- Persist checkpoints and progress metrics.
- Include idempotent conditions like `WHERE buyer_name IS NULL` where appropriate.
- Apply bounded retries for deadlocks/timeouts.
- Never mark a tenant `COMPLETE` until all target rows are validated.
- Emit metrics for last progress and failed rows.

### 42.1. A Checkpoint Is More Than "Scanned Up to ID N"

If source data mutates during backfill, an ID cursor can miss rows inserted/updated behind the cursor. Use high watermarks/snapshots, dual-writes during compatibility windows, or CDC to capture ongoing changes.

For shared tables, checkpoints should include at least `tenantId` plus cursor. Sharing one cursor across A and B can skip data for B if ID ranges differ.

## 43. Migrating Each Tenant Database Separately

With database-per-tenant, orchestration looks like:

```text
Tenant A -> DB A -> Flyway history V12
Tenant B -> DB B -> Flyway history V11
Tenant C -> DB C -> Flyway history V12
```

Benefit: rollbacks/backups can be isolated per tenant depending on the DBMS. Requirements:

- Resolve the right datasource/secret.
- Bound concurrent connections.
- Avoid scanning all databases with superuser credentials when possible.
- Ensure migration scripts match each tenant's DBMS version.
- Monitor downtime and canary tenants.
- Reconcile registry versions against actual migration history.
- Test restoring a tenant backup before risky changes.

### 43.1. Never Run Migrations on the HTTP Request Transaction Manager

Migration jobs carry high DDL privileges and independent lifecycles. Isolate the runner, credentials, resource limits, and scheduling from app request paths—never let an HTTP request open a transaction and "upgrade schemas mid-query."

## 44. Schema Drift Between Tenant A and Tenant B

Two tenants both recorded as `V12` can still diverge due to manual hotfixes, skipped migrations, or permission errors:

```text
A: V12, index idx_invoice_buyer exists
B: V12, index idx_invoice_buyer missing
```

Migration version is only one signal. Implement drift detection:

- Check migration history and checksums.
- Compare normalized DDL metadata.
- Check critical columns, types, nullability, constraints, and indexes.
- Inspect query plans on large tenants.
- Verify roles/grants and RLS policies on shared DBs.
- Detect tenants pointing to the wrong storage locator/schema.

**Never use `ddl-auto=update` to auto-repair production drift**; it creates untracked schema changes lacking migration history and hides root causes.

## 45. Hibernate `validate` in Multi-Tenant Environments

`hibernate.hbm2ddl.auto=validate` catches some mismatches between mappings and the schema Hibernate checks during bootstrap.

However, with schema/database-per-tenant, **do not assume startup validation of one schema validates all tenant schemas**. Know which connection/tenant Hibernate uses at bootstrap and what your strategy/provider checks.

A stronger migration pipeline:

```text
for tenant:
    inspect Flyway/Liquibase history
    apply migrations
    verify required schema objects
    run tenant-scoped smoke queries
    compare compatibility version
    mark tenant ready
```

Separate schema-diff/validation tools or per-tenant mapping checks can be used where supported, while avoiding Hibernate `create`/`update` modifying schemas unexpectedly at bootstrap.

## 46. Schema Permissions and Security During Migrations

A typical privilege separation:

| Role | Privileges | Where used |
|---|---|---|
| Application runtime | `SELECT`/`INSERT`/`UPDATE`/`DELETE` per policy | HTTP/workers |
| Migration runner | DDL on assigned tenant schemas/DBs | Deployment jobs |
| Tenant provisioning | `CREATE` schema/DB and setup roles | Control plane |
| Read-only auditor | Restricted `SELECT` | Audits/reports |
| Emergency administrator | Special privileges with approval workflow | Incident response |

Prevent runtime app roles from executing `DROP TABLE`/`ALTER TABLE`. With shared tables + RLS, ensure the runtime role never bypasses policies; keep migration/admin roles separate and monitored.

### 46.1. Never Feed Unvalidated Identifiers into Migration SQL

If a schema name in the registry is tampered with, dynamic SQL:

```text
ALTER TABLE <schemaName>.invoice ...
```

can misroute or inject SQL. Use a controlled tenant registry, identifier allowlisting/quoting via a trusted DB library, and never build SQL from headers or client strings.

## 47. Canary Rollouts and Large Tenants

A SaaS has 1,000 tenants where 5 tenants hold 80% of all data. The exact same migration SQL can finish in seconds on a small tenant and take hours on a large one.

Strategy:

1. Pick representative canary tenants first.
2. Monitor migration duration, locks, errors, and query latency.
3. Limit concurrency per DB instance, not merely by tenant count.
4. Schedule large tenants during maintenance/low-traffic windows if needed.
5. Track versions across tenants.
6. Gate new app features requiring schema `Vn` when a tenant is still at `V(n-1)`.
7. Keep kill switches/feature flags and safe pause/resume controls.

Feature flags do not replace migrations. If a schema lacks a new column, enable the flag only after verifying tenant readiness.

## 48. Rollbacks, Restores, and Point-in-Time Recovery

Schema and data changes are often not reversible simply by running reverse SQL:

- Dropping a column loses old data.
- Backfills can perform irreversible transformations.
- Renaming can break older app versions.
- Indexes/constraints can hold long locks or fail mid-way.
- Partial migrations on DBMSs with implicit DDL commits.

Prepare:

- Verified backups/snapshots.
- Tested per-tenant restores.
- Point-in-time recovery (PITR) if DBMS supports it and RPO/RTO require it.
- Forward-fix/rollback plans compatible with app releases.
- Reconciliation for writes occurring after snapshots.
- Audit trails recording who ran migrations, code version, tenant, and timestamp.
- Contingencies for stale registry versions.

### 48.1. Differences Across Models

Shared-table tenant restores are harder because multiple tenants share a database and a full DB restore disrupts healthy tenants. Schema-per-tenant also depends on selective restore features of the DBMS. Database-per-tenant isolates restores more cleanly, yet is still not fully automatic when external services/events are shared.

## 49. Testing Migrations from Old Schemas with Realistic Data

A migration passing against an empty database proves nothing about production safety. Test fixtures must include:

- `NULL` values in columns becoming `NOT NULL`.
- Duplicate values before adding `UNIQUE`.
- Orphan foreign-key cases.
- Legacy enum strings.
- Tenants with huge row counts.
- Tenants with empty tables.
- Concurrent writes occurring during backfill.
- A tenant schema missing an index/constraint due to drift.
- A tenant missing an earlier migration.
- A tenant suspended mid-migration.

Run `V(n-1) → Vn`, then verify:

1. Data counts and invariants.
2. Tenant isolation.
3. Old/new app compatibility against the matrix.
4. Read/write queries.
5. Migration history.
6. Rollback/restore or forward-fix.
7. Never rely solely on `EntityManagerFactory` starting without error.

## 50. Fault Injection for the Migration Runner

Scenarios to rehearse:

| Failure point | Expected outcome |
|---|---|
| Process crashes before claiming tenant | Tenant remains pending |
| Crashes after claim, before DDL | Lease/recovery allows resuming |
| Crashes mid-backfill | Checkpoint/version never skips ahead |
| DDL fails due to missing grant | Tenant marked `FAILED`, never marked `Vn` |
| DB failover after commit before ACK | Inspect history/schema to confirm outcome |
| Two workers claim same tenant | Locking/fencing prevents double migration |
| New tenant created mid-campaign | Provisioned to minimum version before `ACTIVE` |
| A succeeds, B fails | Never corrupts A's or C's version |
| Registry connection drops after migration | Reconcile registry against tenant DB history |
| New app receives old-schema tenant | Compatibility gate blocks feature/routing |
| Connection pool retains schema A | Test confirms B never reads A |
| Tenant B restored from backup | Registry and migration history resynchronized |

**Never test only the happy path of one Flyway script on an empty DB.**

## 51. End-to-End Pre-Release Test Matrix

A pipeline can be structured into four layers:

### Layer A — ORM/JPA Integration

- Tenant-scoped root HQL queries.
- Direct `findById`, proxies, lazy associations.
- Joins, collections, counts, pagination.
- Updates, deletes, bulk DML, native SQL.
- Correct `@TenantId` or schema routing.
- First-level and second-level cache isolation.

### Layer B — API/Security

- Authenticated user A tries every ID belonging to B.
- Header/path tenant spoofing.
- Search, filters, exports, reports.
- Nested resources and file downloads.
- Admin permission boundaries.
- 403/404/error bodies leak zero metadata.

### Layer C — Infrastructure

- Connection pool reuse and schema resets.
- RLS policies under runtime role if used.
- Async/queue/scheduler tenant propagation.
- Tenant registry routing.
- Concurrent requests and failover.

### Layer D — Schema Migration

- Tenant schema `V(n-1) → Vn`.
- Empty tenant onboarding → `Vn`.
- Drifted tenant.
- Partial failures and resume.
- App/schema compatibility during rolling deploys.
- Per-tenant backfill.
- Canary/large-tenant performance.
- Backup restore/reconciliation.

All four layers complement each other. Infrastructure bugs will not surface in unit tests mocking repositories.

## 52. Example HTTP Integration Test Against IDOR

Spring MVC test pseudocode:

```java
@Test
void orgACannotReadOrgBInvoice() throws Exception {
    mockMvc.perform(get("/invoices/201")
            .with(authenticatedUserOf("org-a")))
        .andExpect(status().isNotFound());
}

@Test
void orgBCanReadItsOwnInvoice() throws Exception {
    mockMvc.perform(get("/invoices/201")
            .with(authenticatedUserOf("org-b")))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.invoiceNumber").value("INV-001"));
}
```

`authenticatedUserOf` is a project-defined test helper. Expecting `404` is an illustrative policy; `403` may be used if specified by your system. Tests must confirm real principals flow through middleware into an authorized tenant context.

### 52.1. Write-Denial Tests Must Re-Read the Database

```java
@Test
void orgACannotModifyOrgBInvoice() throws Exception {
    BigDecimal before =
        loadAmountAsTenant("org-b", 201L);

    mockMvc.perform(patch("/invoices/201")
            .with(authenticatedUserOf("org-a"))
            .contentType(APPLICATION_JSON)
            .content(validUpdateBody()))
        .andExpect(status().isNotFound());

    BigDecimal after =
        loadAmountAsTenant("org-b", 201L);

    assertThat(after).isEqualByComparingTo(before);
}
```

Do not assert only HTTP 404; confirm B's resource remained unchanged in case code wrote to the DB before throwing or transaction propagation failed.

## 53. Observing Migrations Without Leaking Tenant Data

Metrics:

- Tenant schema versions (distribution of `Vn`).
- Counts of `ACTIVE`/`MIGRATING`/`FAILED` tenants.
- Migration successes, failures, and latency.
- Committed backfill rows and cursor per tenant.
- Lock waits, deadlocks, and connection pool load.
- Application errors by schema compatibility.
- Query latency/plans by tenant size.
- Cross-tenant access denial alerts.
- Security exception counts and suspicious IDOR patterns.

Log correlation:

```text
campaign=rollout-2026-11
tenantAlias=org-a
targetSchema=tenant_0001
fromVersion=V11
toVersion=V12
operation=backfill-buyer-name
attempt=2
status=COMPLETED
```

Never log secrets or raw SQL bind values holding PII, and never send customer data across tenants to unauthorized dashboards.

## 54. Common Design Mistakes

| Symptom | Cause | Resolution |
|---|---|---|
| A reads B via `findById` | Direct load path not tenant-aware | Test `find`/proxies; add mapping/guard/DB policy |
| List accurate, count wrong | Count query missing tenant scope | Count tests and explicit predicates |
| Cache returns B's invoice to A | Key lacks tenant/security context | Tenant-aware keys and authorization |
| Native report includes B's data | SQL bypasses ORM filter | Explicit tenant predicate or RLS |
| Bulk `UPDATE` modifies all tenants | Missing `WHERE`/RLS | Explicit tenant guard + tests |
| A uses schema B after prior request | Pool failed to reset schema | Release/borrow verification |
| Async worker uses prior tenant | `ThreadLocal` not cleared/propagated | Explicit tenant job context |
| FK links A's line to B's invoice | Constraint omits tenant component | Composite FK and integration tests |
| New app errors on one tenant | Tenant schema unmigrated | Compatibility gate/version registry |
| Migrator marks `Vn` before DDL | Registry updated too early | Verify actual history, then reconcile |
| Two migrators run on same tenant | Missing lock/claim | Migration lock + fencing |
| New tenant lacks tables | Onboarding race | Provision/migrate before `ACTIVE` |
| `validate` passes yet tenant B drifted | Startup validated only one schema | Per-tenant verification |
| Cannot roll back DDL | DBMS implicit commit/data transform | Backups, forward-fix, incident plan |
| Report leaks tenant via export | Export path lacks policy | Security-test all output channels |
| Untested UUIDs assumed secure | Confused obscurity with auth | Test with known valid foreign-tenant IDs |

## 55. Practice A — Designing Anti-Leak Tests

Tenants A and B each have two invoices sharing invoice number `INV-001`. B owns invoice ID `201`.

**Requirements:**

1. Write a test proving A's root list sees only A's two invoices.
2. Write a test proving counts A=2, B=2, empty tenant C=0.
3. Write a test proving `findById(201)` from A does not return B's invoice.
4. Write a test proving `existsById(201)` does not leak per policy.
5. Write a test proving `PATCH /invoices/201` from A leaves B unchanged.
6. Write a test proving `GET /invoices/201` from B returns B's invoice.
7. Add tests for native SQL and bulk DML.
8. Add a B→A cache poisoning test.

**Hint:** Verify real API responses and database state inside a fresh transaction. Never filter results inside test assertions to cover up leaks.

## 56. Practice B — Schema-per-Tenant Connection Leak

An application uses `setSchema(tenantSchema)` on a pool with size=1.

**Scenario:**

```text
A request selects tenant_a.invoice
A request throws SQLException
Connection returned
B request selects invoice without schema qualifier
```

**Questions:**

1. What can B see if the schema is not reset?
2. Why does using a single-connection pool in tests reproduce this?
3. Where must the reset happen?
4. How should the system react if resetting fails?
5. Why must the tenant schema name come from the registry instead of the request?
6. Must this be tested on the real target DBMS/driver?

**Hint:** Connection state outlives requests under pool reuse; reset must sit in the release/cleanup path with `finally`, and broken connections must be evicted from the pool if clean state cannot be guaranteed.

## 57. Practice C — Migrating 1,000 Tenants

Given:

```text
600 tenants at V10
350 tenants at V11
50 tenants at V12
Desired version V12
```

Migration V11 adds a nullable column; V12 backfills and creates an index.

**Requirements:**

1. Design a tenant batching plan.
2. Pick canary tenants by data size.
3. Avoid pointlessly re-migrating verified V12 tenants.
4. Ensure V10 tenants apply V11 before V12.
5. Design registry states and migration locks.
6. If tenant 17 fails V11, how are other tenants handled?
7. Verify version history and schema drift.
8. Test app compatibility with V10/V11/V12 during rollout.
9. Never mark `COMPLETE` merely because a migration job was dispatched.
10. Include metrics and recovery after a worker crash.

**Hint:** Choose fail-all vs. partial rollout based on the compatibility contract; every tenant needs durable progress and a recovery path.

## 58. Practice D — Expand-and-Contract

Schema V1 has `customer_name NOT NULL`. The new schema wants `buyer_name NOT NULL`.

**Questions:**

1. Why is renaming/dropping immediately dangerous during rolling deploys?
2. How should the expand step add the column?
3. How should transitional code read and write?
4. How should backfills be scoped per tenant and chunked?
5. When can `NOT NULL` be enforced?
6. When can the old column be dropped?
7. If B is at V1 while A is at V2, how must the app behave?
8. If backfill crashes at 40%, how does it resume?

**Hint:** Use compatibility windows, dual-write/fallback per policy, checkpoints, and verification; feature-gate by tenant schema version.

## 59. Practice E — RLS and Native SQL

A shared-table system uses PostgreSQL. The runtime app role has RLS on `app.tenant_id`.

**Requirements:**

1. Write `USING` and `WITH CHECK` policies for `invoice`.
2. Set tenant context inside the same DB transaction.
3. Test `SELECT * FROM invoice` without a tenant `WHERE`.
4. Test `UPDATE`/`DELETE` targeting another tenant's invoice.
5. Test `INSERT` of a row carrying another tenant is blocked.
6. Test no data is visible when context is unset.
7. Test pool reuse A→B and transaction rollbacks.
8. Verify the runtime role cannot bypass RLS.

**Hint:** RLS is defense in depth, not a replacement for validating tenant input; keep migration roles separate from runtime roles.

## 60. Multi-Tenant Release Checklist

### Isolation and Security

- [ ] Tenant ID is verified from authenticated identity/membership.
- [ ] No unverified default tenant fallback.
- [ ] Root query/list/count/exists match the right tenant.
- [ ] Direct `findById`, `getReference`, and association loads tested.
- [ ] Native SQL/`JdbcTemplate`/bulk HQL tenant-scoped or DB-policy blocked.
- [ ] FK/unique constraints have proper scope.
- [ ] Cache keys and invalidations never mix tenants.
- [ ] Session/persistence context never switches tenants mid-unit-of-work.
- [ ] Connection pool resets cleanly after success/error/rollback.
- [ ] Async jobs/queues pass tenant context explicitly and clean up.
- [ ] HTTP API IDOR/exports/search/files/metrics do not leak.
- [ ] Cross-tenant admin paths have dedicated authorization and auditing.
- [ ] RLS tested under the runtime role if used.
- [ ] Concurrency tested on target DBMS/driver.

### Migrations and Operations

- [ ] Registry tracks storage locator and schema compatibility per tenant.
- [ ] Migration tool manages history/checksums per schema/DB.
- [ ] Runtime app has no unnecessary DDL privileges.
- [ ] New tenants provision/migrate before turning `ACTIVE`.
- [ ] Migration workers use locks/leases/fencing and bounded retries.
- [ ] Clear `FAILED` state and resume/reconciliation procedures exist.
- [ ] Never mark `Vn` before verifying history + schema.
- [ ] Upgrades tested from old schemas populated with edge-case data.
- [ ] Expand-and-contract workflow ready for rolling deployments.
- [ ] Backfills chunked/checkpointed without missing concurrent writes.
- [ ] Canary plan, concurrency limits, and large-tenant plan ready.
- [ ] All tenant schemas validated, not only the bootstrap schema.
- [ ] Backup/PITR/restore rehearsals and forward-fix plans ready.
- [ ] Metrics cover migration progress, errors, and DB load.
- [ ] Gate prevents new app code from serving incompatible tenant schemas.

## 61. Conclusion

**Anti-leak testing and schema migrations in multi-organization systems are two inseparable halves of correctness.** A tenant routed correctly today can still hit data corruption if its schema lags behind, caches collide, or native SQL lacks scope; a migration succeeding on one tenant does not prove every other tenant is safe.

Remember ten principles:

1. **Multi-tenancy is a security boundary**; test every entry path with negative tests using real IDs from another tenant.
2. **Discriminator, schema, and database** models have distinct leak surfaces: query predicates, connection schemas, and datasource routing.
3. **Passing root/list tests is insufficient**: verify direct IDs, proxies, associations, counts, pagination, bulk/native SQL, exports, and caches.
4. **Tenant context must be verified and fixed per `Session`/transaction**, never relying on unverified headers or uncleaned `ThreadLocal`s.
5. **DB constraints and RLS** guard paths bypassing ORM, provided roles, context, and connection pools are configured cleanly.
6. **Per-tenant migration tools and history** enable version control; Hibernate `ddl-auto=update` cannot replace them.
7. **Schema versions can skew across tenants**; app rollouts need compatibility matrices, feature gates, and schema readiness checks.
8. **Onboarding, retries, and concurrent migrators require a protocol**: claim/lock, verify, reconcile, and resume—never bump versions optimistically.
9. **Backfills with real data need chunking, checkpoints, and concurrent-write handling**; expand-and-contract makes rolling deployments safer.
10. **Reliability must be proven on the real DBMS** through integration/security tests, fault injection, observability, and backup/restore rehearsals.

The most valuable testing question is: **"If tenant A actively sends B's exact ID, takes a different API path, gets a connection just returned by B, or hits an unmigrated schema, does the system still preserve its data boundary and consistent state?"** Only when answered by repeatable tests and operational safeguards does a multi-organization Hibernate application rest on a trustworthy foundation.

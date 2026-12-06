# `MultiTenantConnectionProvider` for Capability-Aware Connection Isolation

In a **multi-tenant** system (multiple organizations or customers sharing one application), a request to read orders for tenant A **must never** accidentally run against tenant B's database or schema. This is a data isolation requirement, not merely code organization.

Hibernate ORM supports extending JDBC connection acquisition via `MultiTenantConnectionProvider`. This component helps Hibernate acquire a **tenant-appropriate connection** when using **database-per-tenant** or **schema-per-tenant**, depending on the capabilities of the database, JDBC driver, and connection provider. It works alongside tenant identifier resolution, `Session`/`EntityManager` lifecycles, transactions, and connection pools.

This lesson focuses on key points:

- What does `MultiTenantConnectionProvider` do and not do?
- Distinguishing `getAnyConnection()` from `getConnection(tenantId)`.
- How to choose a `DataSource` per tenant or switch schemas on a shared connection?
- When is `CurrentTenantIdentifierResolver` needed versus specifying a tenant explicitly?
- How to **avoid returning a connection still carrying tenant A's state** to the pool and serving it to tenant B?
- Why does `supportsAggressiveRelease()` relate to transactions and safety?
- Differences between schema/database multi-tenancy and `tenant_id` column isolation.
- Limitations around Dialects, uniform schemas, migrations, caching, auditing, native SQL, and security.
- How to test isolation, connection cleanup, mid-flight errors, and concurrency.

The goal is not merely a code snippet showing "schema switching succeeds," but designing a **safe connection provisioning contract**: never picking the wrong tenant, never leaking context, never letting tenants specify arbitrary schemas, and handling cases where the driver/pool lacks a required capability.

## 1. What Is Multi-Tenancy in Hibernate?

A multi-tenant application serves multiple independent data groups, often called tenants, organizations, or accounts.

Example:

```text
                      Application
                           |
           +---------------+---------------+
           |               |               |
        Tenant A        Tenant B        Tenant C
         "acme"          "beta"          "gamma"
           |               |               |
     A's Orders      B's Orders      C's Orders
```

Tenants can share entity classes and business logic, while data must be partitioned under a clear policy.

**Tenant identity** must be determined server-side from authenticated/authorized information. Never read a tenant ID from a query parameter and immediately trust that the requester is allowed to access that tenant.

Multi-tenancy also involves:

- Cross-organization authorization.
- Transaction boundaries.
- Connections and connection pools.
- Migrations when onboarding new tenants.
- Second-level/query caching.
- Background jobs and asynchronous tasks.
- Observability and audit trails.
- Disaster recovery and tenant deletion.

`MultiTenantConnectionProvider` handles **one specific slice** of the problem: selecting/preparing the JDBC connection for a tenant when Hibernate needs to talk to the database.

## 2. Three Common Data Partitioning Models

| Model | How data is stored | Data selection path | Role of `MultiTenantConnectionProvider` |
|---|---|---|---|
| Database per tenant | Each tenant has its own database | Select connection/`DataSource` for the tenant DB | Central to routing |
| Schema per tenant | Multiple schemas in one DB/catalog | Connect to tenant schema, or set schema on connection | Central if driver/DB supports schema switching |
| Shared schema, discriminator column | Shared tables with `tenant_id` | SQL predicates, ORM tenant mapping/RLS | Does not automatically add `WHERE tenant_id = ?` |

Database-per-tenant example:

```text
App -> tenant acme -> DataSource A -> database_acme
    -> tenant beta -> DataSource B -> database_beta
```

Schema-per-tenant example:

```text
App -> common DataSource -> one database
                           +-- schema acme
                           +-- schema beta
```

Shared-schema example:

```sql
select *
from purchase_orders
where tenant_id = ?;
```

**A `MultiTenantConnectionProvider` cannot automatically inject tenant predicates into SQL.** If the system chooses a shared-schema discriminator strategy, you need ORM mappings/filters/`@TenantId` (depending on Hibernate version), database Row-Level Security, or controlled queries with tenant conditions. Do not expect a connection-routing provider to handle row-level isolation.

## 3. Scope of the Lesson: Provisioning a Connection Is Not Authorization

Suppose the server receives:

```http
GET /organizations/acme/orders/100
Authorization: Bearer <access-token>
```

The request contains `acme`, yet the identity token only grants access to `beta`. If the application passes the `acme` path segment straight to `MultiTenantConnectionProvider`, a connection to `acme`'s database may open, **violating security**.

Correct workflow:

```text
Authenticate user
     |
Authorize organization membership / permission
     |
Resolve a canonical tenant identifier
     |
Open tenant-bound Hibernate Session
     |
MultiTenantConnectionProvider gets tenant connection
     |
Run domain operations within transaction
```

The provider should require a canonicalized, registry-authorized tenant ID. Authorization belongs in the application/security layer; the provider is an additional defense layer, not the sole line of control.

## 4. Overall Architecture

```mermaid
flowchart TD
    A["HTTP job / message"] --> B["Authentication + authorization"]
    B --> C["Tenant resolver / explicit tenant ID"]
    C --> D["Hibernate Session / EntityManager"]
    D --> E["MultiTenantConnectionProvider"]
    E --> F{"Isolation model"}
    F -->|Database per tenant| G["Tenant DataSource registry"]
    F -->|Schema per tenant| H["Shared DataSource + schema selection"]
    G --> I["Tenant database"]
    H --> J["Tenant schema"]
    D --> K["Entity mapping / SQL generation"]
    K --> E
```

**Note:** SQL generation and connection routing are two separate operations. Hibernate resolves entity/table/column mappings and generates SQL; the provider handles acquiring the right tenant's connection. If schemas are not uniform, SQL generated from the same entity mapping may succeed on schema A yet fail on B.

## 5. The `MultiTenantConnectionProvider` Contract

In modern Hibernate versions, the interface lives at:

```java
org.hibernate.engine.jdbc.connections.spi.MultiTenantConnectionProvider
```

Common signature (illustrating a version supporting a type parameter):

```java
public interface MultiTenantConnectionProvider<T> {

    Connection getAnyConnection() throws SQLException;

    void releaseAnyConnection(Connection connection)
        throws SQLException;

    Connection getConnection(T tenantIdentifier)
        throws SQLException;

    void releaseConnection(
        T tenantIdentifier,
        Connection connection
    ) throws SQLException;

    boolean supportsAggressiveRelease();

    // Also includes unwrap /
    // isUnwrappableAs methods per service contracts.
}
```

This is a **description of key methods**, not the full interface source. Superclasses/interfaces, generic parameters, and bootstrapping can differ across Hibernate 5, 6, and 7.

Before copying an implementation, check the Javadocs for your specific version: a `MultiTenantConnectionProvider<String>` snippet valid on generic versions may need adjustment on older non-generic versions.

## 6. What Role Does `getAnyConnection()` Play?

`getAnyConnection()` provides a connection **not tied to a specific tenant ID in that call**. Hibernate may need it when bootstrapping `SessionFactory` to read JDBC metadata, determine Dialect capabilities, or validate schema depending on configuration.

Example:

```java
@Override
public Connection getAnyConnection()
        throws SQLException {
    return bootstrapDataSource.getConnection();
}
```

At this time, there may be no request user, tenant context, or HTTP authentication. Therefore, **do not implement `getAnyConnection()` by reading a required tenant from a `ThreadLocal`**.

Conceptually wrong implementation:

```java
@Override
public Connection getAnyConnection()
        throws SQLException {
    String tenant = RequestTenantContext.requireTenant();

    return getConnection(tenant);
}
```

`SessionFactory` can start outside an HTTP request with no tenant context; bootstrap will fail.

### What Should the Bootstrap Connection Represent?

It should point to a database/schema whose metadata is compatible with the tenants (e.g., same DBMS family, version, and SQL Dialect). With database-per-tenant, the bootstrap datasource can point to a template database or a provisioned sample tenant.

Never use `getAnyConnection()` to inadvertently grant normal requests read access across all tenant schemas.

## 7. `releaseAnyConnection()`

Connections returned by `getAnyConnection()` must be released properly:

```java
@Override
public void releaseAnyConnection(
        Connection connection) throws SQLException {
    connection.close();
}
```

When a connection comes from a pool, `close()` normally returns the logical connection to the pool rather than closing the physical TCP session.

Ensure `getAnyConnection` and `releaseAnyConnection` form a consistent pair. Do not use a tenant-specific release path if it runs custom reset protocols that a bootstrap connection does not carry.

## 8. `getConnection(tenantIdentifier)`

This is the tenant-facing connection acquisition operation:

```java
@Override
public Connection getConnection(String tenantId)
        throws SQLException {

    DataSource source = registry.requiredDataSource(tenantId);
    return source.getConnection();
}
```

Idea:

1. Hibernate supplies a tenant identifier.
2. The provider looks up the controlled registry.
3. The registry returns the datasource or routing parameters for that tenant.
4. The provider returns a `Connection` for Hibernate to use within the transaction.

**Never silently fall back to a default tenant if a tenant does not exist.** If `"acm"` is mistyped for `"acme"`, failing loudly is far better than reading the wrong organization.

Tenant IDs need a canonical representation: `acme`, `ACME`, and `acme/` must not turn into different schema names if the system treats them as one identity.

## 9. `releaseConnection(tenantIdentifier, connection)`

Hibernate calls this method when returning a tenant-aware connection:

```java
@Override
public void releaseConnection(
        String tenantId,
        Connection connection) throws SQLException {
    connection.close();
}
```

With **a dedicated `DataSource` per tenant**, closing the logical connection normally returns it to its originating datasource/pool.

With **schema switching on a shared pool**, an additional step must reset tenant state before the logical connection is reused. This is a critical isolation concern analyzed in the sections below.

### Never Swap Connection Providers Arbitrarily at Release Time

`tenantId` and `connection` must correspond. Do not look up a fresh tenant registry entry and close the connection against a different pool, or assume the datasource has not changed while tenant provisioning rotates pools.

A connection wrapper typically knows which pool it belongs to. Registry lifecycle design must handle pool rotation and in-flight connections cleanly.

## 10. What Does `supportsAggressiveRelease()` Mean?

Hibernate can apply different connection release modes. With **aggressive release**, a connection can be released after a JDBC statement and reacquired later in the same session/transaction, depending on the environment.

The provider must answer whether that is safe:

```java
@Override
public boolean supportsAggressiveRelease() {
    return false;
}
```

`false` is the conservative choice until the provider/transaction manager is proven capable of reacquiring an equivalent connection with the exact right tenant and transactional context.

If returning `true`, ensure:

- Hibernate can reacquire a connection for the **same tenant**.
- The transaction context stays accurate.
- Schema/catalog/role/session variables are set properly on every acquisition.
- The pool/transaction manager supports release/reacquire semantics per your integration.
- Required temporary session state is not accidentally lost.
- Tenant A's connection never turns into tenant B's connection.

**`supportsAggressiveRelease()=true` is not an unconditional performance booster.** It is a claim about connection infrastructure capabilities. Enable it only when proven by the provider, transaction manager, and integration tests.

## 11. A Session Must Bind to One Stable Tenant

A `Session`/`EntityManager` should never start with tenant A and switch to B mid-flight.

Dangerous example:

```text
Session opened: tenant A
  |
load Order#10 from A
  |
request context changed to B
  |
next SELECT uses B connection
  |
L1 cache still contains Order#10 from A
```

The persistence context holds the identity map, dirty-checking state, and association proxies. If the tenant changes mid-transaction, object identities and the SQL connection may no longer belong to the same data scope.

Principles:

- The tenant ID is determined **before the Session opens**.
- The tenant ID remains stable throughout the Session/transaction.
- Never change context until the Session/transaction ends.
- A business operation spanning multiple tenants requires explicit orchestration across multiple Sessions/transactions, not "switching tenants" on one Session.
- When using a tenant resolver, never assume updating a `ThreadLocal` later safely switches the current Session's tenant.

## 12. What Does `CurrentTenantIdentifierResolver` Add?

In Hibernate, the interface typically resides at:

```java
org.hibernate.context.spi.CurrentTenantIdentifierResolver
```

For versions supporting generic ID types, e.g.:

```java
public final class TenantResolver
        implements CurrentTenantIdentifierResolver<String> {

    @Override
    public String resolveCurrentTenantIdentifier() {
        return TenantContext.requireTenantId();
    }

    @Override
    public boolean validateExistingCurrentSessions() {
        return true;
    }
}
```

`TenantContext` is an application-defined abstraction. It must return an authenticated, canonicalized tenant, never raw client input.

### Roles of the Two Interfaces

| Component | Question answered |
|---|---|
| `CurrentTenantIdentifierResolver` | "When opening the current Session, which tenant identifier is chosen?" |
| `MultiTenantConnectionProvider` | "For the chosen tenant identifier, which connection is appropriate?" |

The two components collaborate without replacing each other.

### `validateExistingCurrentSessions()`

In Hibernate current-session contexts, this setting enables checking whether the resolver's tenant ID matches an already bound current Session, per the version's contract. It helps catch cases where tenant context changed while a current Session remained bound to a different tenant.

Do not treat this as a complete security policy. Authorization must be enforced separately.

## 13. Tenant Context in Blocking Spring MVC Applications

A `ThreadLocal` pattern can work in synchronous servlet applications **if cleaned up properly**:

```java
public final class TenantContext {

    private static final ThreadLocal<String> CURRENT =
        new ThreadLocal<>();

    private TenantContext() {}

    public static void set(String tenantId) {
        if (tenantId == null || tenantId.isBlank()) {
            throw new IllegalArgumentException("Missing tenant");
        }
        CURRENT.set(tenantId);
    }

    public static String requireTenantId() {
        String tenant = CURRENT.get();
        if (tenant == null) {
            throw new IllegalStateException(
                "No authorized tenant in context"
            );
        }
        return tenant;
    }

    public static void clear() {
        CURRENT.remove();
    }
}
```

A request filter after authentication and authorization:

```java
try {
    String authorizedTenant =
        tenantAuthorization.resolveAndCheck(request);

    TenantContext.set(authorizedTenant);
    filterChain.doFilter(request, response);
} finally {
    TenantContext.clear();
}
```

This is an illustrative flow; `tenantAuthorization` is an application-defined component.

### Why Must `finally remove()` Be Used?

Servlet thread pools reuse threads. If request A sets `tenant=acme` without clearing it, request B running on the same thread could inherit the stale tenant if the resolver does not fail closed.

That is **cross-tenant data leakage**, not merely a memory leak.

## 14. `ThreadLocal` Limitations in Asynchronous/Reactive Code

With `@Async`, `CompletableFuture`, virtual threads, Reactor/WebFlux, or message processing, the request context may not reside on the same thread when Hibernate opens a Session.

Example:

```text
HTTP thread: TenantContext = acme
         |
       @Async
         v
worker thread: TenantContext = null / stale
         |
    Hibernate opens Session
```

Never work around this by returning a default tenant. Use:

- Tenant ID as an explicit parameter to the job/service.
- Controlled security context propagation.
- Scoped context mechanisms suited to the execution model.
- A message envelope carrying an authenticated/authorized tenant ID.
- Reactor Context/reactive integration if supported by the framework.
- Cleanup in `finally` for blocking thread-bound tasks.

Tenant propagation is an application architecture concern; `MultiTenantConnectionProvider` does not inherently know the tenant of a coroutine or reactive signal.

## 15. Declaring an Explicit Tenant When Opening a Session

When an explicit tenant ID is available, Hibernate provides an API like:

```java
try (Session session = sessionFactory
        .withOptions()
        .tenantIdentifier("acme")
        .openSession()) {

    Transaction tx = session.beginTransaction();
    try {
        PurchaseOrder order =
            session.find(PurchaseOrder.class, 10L);

        tx.commit();
    } catch (RuntimeException e) {
        tx.rollback();
        throw e;
    }
}
```

Exact builder method syntax must match your Hibernate version. This approach works well for batch jobs, admin tasks, or services with an explicit tenant ID.

**Never take `"acme"` from unauthorized client data.** The example illustrates only API binding.

In JPA `EntityManager`, Hibernate also provides tenant identifier hints/properties depending on version. When using Spring JPA, inspect how transaction-scoped `EntityManager` instances are opened and tenants resolved, rather than assuming mutating a `ThreadLocal` mid-service-method switches a bound `EntityManager`.

## 16. Model A — Separate Database per Tenant

```text
                             +-----------------------+
                             | Tenant DataSource Map |
                             +-----------------------+
                              |         |           |
                           acme       beta        gamma
                              |         |           |
                              v         v           v
                          Database A Database B Database C
```

Each tenant has its own database or logical JDBC endpoint. A registry maps canonical tenant IDs to a `DataSource`:

```java
public interface TenantDataSourceRegistry {

    DataSource requireDataSource(String tenantId);
}
```

Implementations may rely on:

- Static configuration.
- Service discovery/control plane.
- A tenant metadata table in an admin database.
- A secrets manager holding credentials.
- Pools created/provisioned per tenant lifecycle.

**The registry must fail closed:** non-existent or inactive tenants must be rejected, never falling back to a default connection.

## 17. Example Provider Selecting a `DataSource` per Tenant

Below is an illustrative pattern for Hibernate versions with `MultiTenantConnectionProvider<String>`:

```java
import java.sql.Connection;
import java.sql.SQLException;
import javax.sql.DataSource;

import org.hibernate.engine.jdbc.connections.spi
    .MultiTenantConnectionProvider;

public final class DatabaseTenantConnectionProvider
        implements MultiTenantConnectionProvider<String> {

    private final TenantDataSourceRegistry registry;
    private final DataSource bootstrapDataSource;

    public DatabaseTenantConnectionProvider(
            TenantDataSourceRegistry registry,
            DataSource bootstrapDataSource) {
        this.registry = registry;
        this.bootstrapDataSource = bootstrapDataSource;
    }

    @Override
    public Connection getAnyConnection()
            throws SQLException {
        return bootstrapDataSource.getConnection();
    }

    @Override
    public void releaseAnyConnection(Connection c)
            throws SQLException {
        c.close();
    }

    @Override
    public Connection getConnection(String tenantId)
            throws SQLException {
        return registry.requireDataSource(tenantId)
            .getConnection();
    }

    @Override
    public void releaseConnection(
            String tenantId,
            Connection c) throws SQLException {
        c.close();
    }

    @Override
    public boolean supportsAggressiveRelease() {
        return false;
    }

    @Override
    public boolean isUnwrappableAs(Class<?> type) {
        return type.isInstance(this);
    }

    @Override
    public <T> T unwrap(Class<T> type) {
        if (type.isInstance(this)) {
            return type.cast(this);
        }
        throw new IllegalArgumentException(
            "Unsupported unwrap type: " + type
        );
    }
}
```

**Version note:** imports, generic ID types, and SPI wrapping contracts must be verified on your Hibernate major version. This example focuses on routing and release responsibilities; a production implementation also requires tenant registry lifecycle management, monitoring, secrets rotation, and error handling.

### Why Is This Easier to Isolate Than Schema Switching?

Connections from pool A always point to database A. On `close()`, they return to pool A without toggling schemas across a shared pool. However, pool counts can grow rapidly and become a substantial operational cost.

## 18. The Registry Should Not Create a New `DataSource` per Request

A broken implementation:

```java
DataSource requireDataSource(String tenantId) {
    return new HikariDataSource(
        configurationFor(tenantId)
    );
}
```

If called on every statement/transaction, the application continuously creates pools, causing:

- Connection explosion.
- Unclosed pools exhausting database max connections.
- Elevated memory/thread overhead.
- Repeated recreation of secrets/connection properties.
- Difficulty closing pools when tenants go inactive.
- High connection-opening latency.

The registry should manage pools along the tenant lifecycle, with bounded capacity, idle eviction, and explicit shutdown:

```text
Tenant enabled
    -> create/reuse a bounded pool
Tenant active
    -> borrow and return connections
Tenant disabled
    -> stop new acquisition
    -> drain in-flight work
    -> close pool and revoke credentials
```

With tens of thousands of tenants, **one pool per tenant** may be infeasible; design pool routing/caching for scale or choose another isolation model.

## 19. Metadata Bootstrap in Database-per-Tenant

`getAnyConnection()` can point to `bootstrapDataSource`. However, tenant databases must remain compatible with Hibernate `SessionFactory` metadata and Dialect.

Example:

- Hibernate mapping uses PostgreSQL JSON types.
- Tenant A runs PostgreSQL 16.
- Tenant B runs a different DBMS that does not support the same SQL.
- Hibernate bootstrapped a single Dialect from database A.

Do not assume a single `SessionFactory` can dynamically switch Dialects and SQL generation per tenant connection. With single-`SessionFactory` multi-tenancy, tenants must stay compatible on:

- DBMS/dialect features.
- Table/column names.
- Schema mappings.
- Identifier generators/sequences.
- SQL types and custom converters.
- Stored procedure/function availability.
- Important collation or timezone behavior.

If tenants genuinely use different DBMSs, multiple `SessionFactory` instances per compatible group, separate service boundaries, or a dedicated multi-database architecture may be required.

## 20. Model B — Separate Schemas Within the Same Database

```text
                  One JDBC DataSource
                         |
                    one database
                         |
             +-----------+-----------+
             |           |           |
          schema A     schema B    schema C
          purchase_    purchase_   purchase_
          orders       orders      orders
```

A shared connection pool can open connections to the same database. The provider selects the tenant's schema using a JDBC API or a database-specific session command.

Advantages:

- Fewer `DataSource`/pool objects than database-per-tenant.
- Can share one DBMS instance.
- Tenant provisioning can create schemas and run migrations.

Risks:

- **Connections are stateful sessions.** A selected schema can linger on a connection.
- The JDBC driver may not support `Connection.setSchema`.
- Native SQL can use fully qualified names bypassing the default schema.
- DB user permissions might allow accessing multiple schemas if unrestricted.
- Schema migrations must run across many tenants.
- Cross-schema FKs/objects can introduce complex constraints.

## 21. Selecting a Schema with `Connection.setSchema()`

JDBC provides:

```java
connection.setSchema("tenant_acme");
```

This requires the JDBC driver/database to support switching the default schema in the connection/session context.

**Not every driver or DBMS supports `setSchema` with the same semantics.** On some systems, changing schemas uses `SET search_path`, `ALTER SESSION`, or another vendor command, which requires managing injection, quoting, transactions, and state resets.

Never assume that merely because the method exists on `Connection`, it works completely against your production database. Check:

- Whether `Connection.setSchema` is implemented or throws `SQLFeatureNotSupportedException`.
- Its effect on statement resolution and `search_path`.
- Whether it takes effect before/after transaction start.
- How the schema is restored on rollback/close.
- Whether the pool resets schemas automatically.
- Whether the driver caches prepared statement/server-side statement state across schema changes.

## 22. Tenant ID Must Not Mean an Arbitrary SQL Schema Name

If a request URL contains:

```text
tenant = acme
```

the registry should map it to a trusted schema:

```text
acme -> tenant_0042
beta -> tenant_0087
```

Never use raw input as an SQL fragment:

```java
statement.execute(
    "SET search_path TO " + requestTenantId
);
```

This opens SQL injection and privilege escalation vulnerabilities. Identifiers generally cannot be bound with `PreparedStatement.setString` like ordinary values, so you must use Dialect-appropriate identifier quoting/validation or trusted driver APIs.

A better solution:

- Tenant ID must be authorized and normalized.
- The registry looks up the schema name from server-owned metadata.
- Schema names follow a controlled allowlist/format.
- Use JDBC `setSchema` when properly supported by the driver.
- If an SQL fallback command is unavoidable, construct identifiers with verified quoting rules, never raw request concatenation.
- DB credentials have privileges restricted by isolation policy.

## 23. Example Provider Switching Schemas on a Shared `DataSource`

The following example is a **minimal model to explain the acquire and release paths**, not a complete pool-hardening implementation.

```java
import java.sql.Connection;
import java.sql.SQLException;
import javax.sql.DataSource;

import org.hibernate.engine.jdbc.connections.spi
    .MultiTenantConnectionProvider;

public final class SchemaTenantConnectionProvider
        implements MultiTenantConnectionProvider<String> {

    private final DataSource dataSource;
    private final TenantSchemaRegistry registry;
    private final String baselineSchema;

    public SchemaTenantConnectionProvider(
            DataSource dataSource,
            TenantSchemaRegistry registry,
            String baselineSchema) {
        this.dataSource = dataSource;
        this.registry = registry;
        this.baselineSchema = baselineSchema;
    }

    @Override
    public Connection getAnyConnection()
            throws SQLException {
        return dataSource.getConnection();
    }

    @Override
    public void releaseAnyConnection(Connection c)
            throws SQLException {
        c.close();
    }

    @Override
    public Connection getConnection(String tenantId)
            throws SQLException {

        String schema =
            registry.requireSchemaFor(tenantId);

        Connection c = dataSource.getConnection();

        try {
            c.setSchema(schema);
            return c;
        } catch (SQLException | RuntimeException e) {
            try {
                c.close();
            } catch (SQLException closeFailure) {
                e.addSuppressed(closeFailure);
            }
            throw e;
        }
    }

    @Override
    public void releaseConnection(
            String tenantId,
            Connection c) throws SQLException {

        try {
            c.setSchema(baselineSchema);
        } finally {
            c.close();
        }
    }

    @Override
    public boolean supportsAggressiveRelease() {
        return false;
    }

    @Override
    public boolean isUnwrappableAs(Class<?> type) {
        return type.isInstance(this);
    }

    @Override
    public <T> T unwrap(Class<T> type) {
        if (type.isInstance(this)) {
            return type.cast(this);
        }
        throw new IllegalArgumentException(
            "Unsupported unwrap type: " + type
        );
    }
}
```

`TenantSchemaRegistry` is an application-defined abstraction; it must **not** return schemas from raw request parameters.

### Important Warning About Reset Failures

In the snippet above, if `setSchema(baselineSchema)` fails, `close()` is still called. With some connection pools, closing can **return a connection retaining the wrong tenant schema** back to the pool. That is a data isolation risk.

A production implementation must have a **failure path to invalidate/evict the physical connection instead of reusing a dirty connection**, using your pool's actual API. Also set the right schema **on every acquisition**, rather than relying solely on reset-on-release.

Do not copy this snippet verbatim into production without integrating pool-specific discard/eviction and proving reset semantics with integration tests.

## 24. Other Connection States to Consider

Schema is not the only state that can persist on a physical JDBC connection.

| Connection/session state | Risk upon reuse |
|---|---|
| Current schema/`search_path` | `SELECT` targets the wrong tenant tables |
| Catalog/database selection | Queries the wrong database |
| Current role/authorization | Tenant A's privileges remain while handling B |
| Session variables | Stale tenant ID/RLS context |
| Auto-commit | Operations run outside expected transactions |
| Transaction isolation | Wrong policy isolation level |
| Read-only mode | Write queries fail or behave unexpectedly |
| Timezone/date settings | Incorrect temporal data |
| Temporary tables | Previous tenant's data remains |
| Advisory locks | Unreleased lock state |
| Prepared statement/session caches | Name resolution tied to previous schema |
| `search_path` with fallback schemas | Unqualified SQL reads wrong objects |

A pool may reset standard JDBC attributes without knowing about custom SQL session variables or `SET ROLE`. You must define **who is responsible for restoring every modified state**.

Defense-in-depth rule: reset on connection return, reassert tenant state on acquisition, and **never return an uncleanable connection to the pool**.

## 25. Why Set the Tenant Schema on Every Acquisition?

Suppose:

```text
Connection C1 acquired for tenant A
    -> setSchema(A)
    -> run SELECT

Release encounters reset failure
    -> C1 returns to pool still on schema A

Request for tenant B gets C1
    -> if it just trusts the pool reset: reads A
```

A safer implementation calls **`setSchema(B)` before handing C1 to Hibernate**. And if `setSchema(B)` fails, abort—never run queries in schema A.

This still **does not solve everything** if statement caches or role/session state remain; pool-specific resets and connection eviction are still required.

If the infrastructure cannot guarantee cleanup/verification, database-per-tenant pools or another isolation architecture may be more trustworthy than schema-switching on a shared pool.

## 26. Database-Specific Schema Switching

Common mechanisms:

- **PostgreSQL:** `search_path` governs schema resolution order for unqualified names; verify JDBC `setSchema`/driver behavior.
- **Oracle:** has a current schema concept via session settings; not equivalent to changing the database user or granted privileges.
- **SQL Server:** schema resolution also depends on user/default schema and how database/catalog is selected; generic JDBC schema switching may behave differently from PostgreSQL.
- **MySQL:** "schema" is largely synonymous with database/catalog; `setCatalog`, JDBC URL, or datasource routing may fit better depending on the driver.

Never use one generic `SET SCHEMA tenant` implementation across all DBMSs. Pick an approach tailored to your production driver/DBMS and test DDL, `SELECT`, `INSERT`, transaction commit/rollback, and pool resets.

Notably, schema-per-tenant alone does not stop a database account from using fully qualified SQL to read another schema. SQL privileges and application query reviews must still hold.

## 27. When Should Each Tenant Have Its Own `DataSource`?

Database-per-tenant with separate datasources is typically considered when:

- Tenants have differing data residency or backup requirements.
- Separate database credentials are required.
- Easy migration of a tenant to another instance is needed.
- Independent resource quotas are desired.
- Tenant count is small or bounded and manageable.
- Data volume or workload has dedicated scale needs.
- Higher isolation than shared-schema is required.

In return:

- Each pool consumes connections, threads, and memory.
- Migrations run across many databases.
- Monitoring and disaster recovery are more complex.
- Hibernate `SessionFactory` metadata must remain compatible.
- Tenant provisioning/rotation needs a safe lifecycle.

**Do not choose one pool per tenant merely because routing code is easy to write**, when the system could grow to tens of thousands of small tenants.

## 28. When Should a Shared `DataSource` with Schema Switching Be Used?

Schema-per-tenant can fit when:

- The DBMS supports true schemas and clean schema switching.
- Tenants share identical DDL/models.
- Privileges, `search_path`, and isolation testing can be enforced.
- Reducing the number of database connection pools is desirable.
- A process exists to migrate all tenant schemas.
- The pool allows resetting/evicting faulty connections.

The special risk is **stateful connection reuse**. If the team cannot prove cleanup across releases, exceptions, pool timeouts, and concurrent requests, prefer a simpler model even at higher cost.

## 29. When Is `MultiTenantConnectionProvider` Not Enough?

With shared-schema row-level isolation:

```sql
create table purchase_orders (
    tenant_id varchar(80) not null,
    id bigint not null,
    status varchar(30) not null,
    primary key (tenant_id, id)
);
```

A connection to the right database can still query every tenant if SQL lacks a tenant predicate.

Other options:

- Hibernate `@TenantId` in versions supporting discriminator multi-tenancy.
- Hibernate filters with controlled enable/disable lifecycles.
- Database Row-Level Security.
- Repository-built SQL always carrying a tenant condition.
- Tenant-aware keys/unique constraints and privilege isolation.

`MultiTenantConnectionProvider` only performs **connection selection**; it does not automatically inject `WHERE tenant_id = :tenant` into SQL, especially native SQL/stored procedures.

## 30. `@TenantId` and Discriminator Multi-Tenancy

In Hibernate versions supporting `org.hibernate.annotations.TenantId`, an entity can declare a tenant discriminator:

```java
@Entity
public class Invoice {

    @Id
    private Long id;

    @TenantId
    private String tenantId;

    private BigDecimal amount;
}
```

The idea is that Hibernate manages the tenant field/filtering for appropriate ORM operations. Exact capabilities vary by Hibernate major version, mapping, and SQL path.

Key points:

- `@TenantId` does not mean each tenant gets its own schema.
- Shared-table entities and schema routing solve two different problems.
- Native SQL, stored procedures, and raw JDBC are not automatically protected by all ORM tenant predicates.
- Never rely on this annotation as the sole authorization layer.
- Check key design: whether two tenants can share IDs or need globally unique IDs.

Data requiring strong security can combine ORM tenant mapping with database RLS and API-level authorization.

## 31. Bootstrap Configuration in Hibernate

An application must register the provider with the corresponding Hibernate settings. Conceptual example:

```properties
hibernate.multi_tenant_connection_provider=<provider-instance-or-class>
hibernate.tenant_identifier_resolver=<resolver-instance-or-class>
```

With Spring Boot, beans can be registered and attached to Hibernate properties:

```java
@Configuration
public class TenantHibernateConfiguration {

    @Bean
    HibernatePropertiesCustomizer tenantCustomizer(
            DatabaseTenantConnectionProvider provider,
            TenantResolver tenantResolver) {

        return hibernateProperties -> {
            hibernateProperties.put(
                "hibernate.multi_tenant_connection_provider",
                provider
            );
            hibernateProperties.put(
                "hibernate.tenant_identifier_resolver",
                tenantResolver
            );
        };
    }
}
```

Property names and integration APIs must be verified against your Hibernate/Spring Boot version. Especially when upgrading Hibernate 5 to 6/7, do not blindly retain legacy `MultiTenancyStrategy` enums/properties without reading the migration guide: how multi-tenancy is enabled in Hibernate changed across versions.

### Warning About Bean Creation Timing

The provider/tenant resolver must be ready before `EntityManagerFactory`/`SessionFactory` bootstraps. If the provider needs to read tenant metadata from the very `EntityManagerFactory` being initialized, a circular dependency can occur.

Use a separate control-plane datasource/registry or a bootstrap metadata mechanism independent of the tenant-aware `SessionFactory` starting up.

## 32. Tenant Resolver and `SessionFactory` Bootstrap Differ

The two methods operate in different contexts:

```text
SessionFactory startup
    -> getAnyConnection()
    -> JDBC metadata / Dialect
    -> releaseAnyConnection()

Request for tenant acme
    -> resolve tenant / Session tenantIdentifier=acme
    -> getConnection("acme")
    -> SQL for acme
    -> releaseConnection("acme", connection)
```

If `getAnyConnection` depends on a request `ThreadLocal`, startup can fail. If `getConnection` picks a "default tenant" when no ID is present, requests can hit the wrong data.

Correct design: **bootstrap path is tenant-independent**, whereas the **runtime tenant path requires a valid tenant identity**.

## 33. A Tenant Should Have a Canonical ID Separate from Schema/Database Names

Avoid tight coupling:

```text
tenantId = schemaName = databaseName
```

Because:

- Tenant branding may rename.
- Schema names have character/length limits.
- A tenant may move to a different database.
- User-entered organization slugs may contain invalid SQL identifier characters.
- Data residency may change the JDBC endpoint.
- Tenant IDs appear in logs/APIs, whereas schemas are internal.

A better model:

```java
public record TenantDescriptor(
    String tenantId,
    String schemaName,
    String datasourceKey,
    boolean active
) {}
```

Server-owned registry lookup:

```text
Tenant acme -> tenantId=org_42
             -> schemaName=tenant_0042
             -> datasourceKey=cluster_east_1

Tenant beta -> tenantId=org_87
             -> schemaName=tenant_0087
             -> datasourceKey=cluster_east_1
```

The provider receives `tenantId` and resolves the connection route from the registry. A tenant can migrate databases without changing the identity used in application events.

## 34. The Tenant Registry Must Check Status and Limits

Not every tenant with a record in the registry is allowed to receive a connection.

Possible statuses include:

- `PROVISIONING` — schema/database not yet ready.
- `ACTIVE` — runtime operations allowed.
- `SUSPENDED` — may restrict writes or all access.
- `MIGRATING` — moving database/schema.
- `DELETING` — no new requests accepted.
- `DELETED` — no longer issues connections.

If a tenant is not active, the provider should generally **fail closed** or return a clear error per policy. Never route to another database.

Suspending a tenant to write-only/read-only may require service/DB permission policies rather than just the provider, because the provider does not know whether the upcoming statement is a `SELECT` or `UPDATE` when simply asked for a `Connection`.

## 35. Transaction Boundaries and Tenant Isolation

A business transaction typically follows:

```text
BEGIN tenant A
  read Order A
  update Order A
  insert Audit A
COMMIT tenant A
```

The tenant must be fixed before the transaction opens a connection or persistence context.

In Spring:

```java
@Transactional
public void confirmOrder(Long orderId) {
    PurchaseOrder order =
        entityManager.find(PurchaseOrder.class, orderId);

    order.confirm();
}
```

If the tenant context is set in a filter **after** the transaction interceptor already opened the `EntityManager`/connection, it may be too late. Check the actual ordering of filters, interceptors, Open-EntityManager-in-View, and transaction setup.

### Open Session in View and Tenant Context

If a web application keeps the `EntityManager` open until the end of the request, lazy loads can fire while rendering the response. The tenant context must remain accurate and transaction/read policies must still hold. For security and performance reasons, many applications turn off Open Session in View and fetch full DTOs inside the service transaction.

Do not assume connection routing happens "once and for all" and forget that Hibernate can acquire a connection during a lazy query.

## 36. Can One Transaction Span Multiple Tenants?

A multi-tenant Hibernate `Session` usually binds to one tenant ID. If a use case needs to transfer funds or move data between A and B:

```text
Read tenant A
Write tenant B
Update central registry
```

Do not attempt to change the tenant context in the middle of a `Session` managing A's entities.

Architectural options:

- Two separate Sessions/`EntityManager`s, each bound to its respective tenant.
- Explicit transaction orchestration.
- Saga/outbox when cross-database atomicity is infeasible.
- XA/distributed transactions only when infrastructure and requirements genuinely support them.
- Tenant export/import services via APIs instead of direct table access.

A provider that routes individual connections **does not automatically provide ACID transactions across multiple tenant databases**.

## 37. Connection Pools and Transaction Managers

A tenant-aware provider must cooperate with the pool/transaction manager:

- If using one datasource per tenant, each connection must belong to the right tenant's pool.
- If using a shared pool, schema/session state must be set/reset safely.
- If using JTA, the provider must align with enlistment and connection release contracts.
- If using local JDBC transactions, transaction/connection lifecycles must be consistently managed by Hibernate.
- If the pool automatically resets isolation/autocommit/schema, verify exactly which properties it resets.
- If a connection becomes broken or reset fails, provide a path to invalidate the physical resource.

### Never Close Hibernate's Active Connection Yourself

In application services, never call `connection.close()` arbitrarily after each repository call. Hibernate/the transaction manager coordinates the lifecycle. The provider's `releaseConnection` runs when Hibernate returns the connection.

When using `Session.doWork()`/`doReturningWork()`, the connection is lent for direct JDBC work inside the Hibernate session; do not close that connection yourself.

## 38. Ensuring Schema Selection with Prepared Statements

On some DBMSs/drivers, prepared statement/session caches may depend on the schema/`search_path` at prepare time. When switching schemas on the same physical connection, confirm:

- Does SQL name resolution happen at prepare time or execute time?
- Does the server-side statement cache require invalidation when the schema changes?
- Does the driver cache plans bound to the old schema/role?
- Do stored procedures use fully qualified object names?
- Does native SQL hardcode `public.` or a specific tenant schema?

You cannot infer from `setSchema` returning without error that all prepared statement cache behavior is safe. Testing alternating tenant A/B on the **same physical connection** is essential.

## 39. Naming Strategies and Schema-per-Tenant

Hibernate entity mapping:

```java
@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {
    @Id
    private Long id;
}
```

When using schema-per-tenant via the connection's default schema, SQL can reference the unqualified table `purchase_orders`. If an annotation hardcodes:

```java
@Table(schema = "tenant_acme", name = "purchase_orders")
```

then SQL may always target schema A, ignoring the schema selected on the connection. This is a major hazard.

For runtime schema switching to work, table qualifiers and mappings must match your actual multi-tenancy strategy. Never hardcode tenant-specific schema names in annotations or custom native queries if one entity model must serve all schemas.

Sequence names, functions, and tables inside stored procedures follow the same rule.

## 40. Identifier Generation and Tenant Isolation

Database-per-tenant or schema-per-tenant usually has separate sequences/`IDENTITY` generators.

Example:

```java
@Id
@GeneratedValue(
    strategy = GenerationType.SEQUENCE,
    generator = "order_seq"
)
@SequenceGenerator(
    name = "order_seq",
    sequenceName = "order_id_seq",
    allocationSize = 50
)
private Long id;
```

Confirm that the sequence resolves in the right tenant schema/database rather than accidentally hitting a global sequence or another qualified schema.

Operational questions:

- Does every tenant have `order_id_seq`?
- Does sequence state match that tenant's data table?
- Does Hibernate optimizer/sequence allocation cache values requiring tenant-aware behavior?
- Did schema migrations create the sequence before the tenant went active?
- Could naming strategies change the sequence name after a Hibernate upgrade?
- Can two tenants share the same ID without the API confusing identities?

ID `42` in tenant A and ID `42` in tenant B is normal in many models. Application authorization and API references must carry the right tenant context.

## 41. Second-Level Cache and Tenant ID

The L2 cache is shared across Sessions in one `SessionFactory`. With multi-tenancy, a cache key cannot consist solely of `entityType + id` when two tenants can share entity IDs.

Hibernate has tenant-aware cache key mechanisms in properly configured multi-tenant setups, though this must be verified for your version/provider and how L2/query caching is configured.

Mandatory test:

```text
Tenant A: PurchaseOrder#10.status = NEW
Tenant B: PurchaseOrder#10.status = CANCELLED

Read A -> NEW
Read B -> CANCELLED
Read A -> NEW (even with L2 hits)
Read B -> CANCELLED
```

If a custom application cache uses:

```java
Map<Long, PurchaseOrderDto> cache;
```

it is **unsafe** in an environment where IDs can collide. Keys should include the canonical tenant ID:

```java
record TenantOrderKey(
    String tenantId,
    Long orderId
) {}
```

Beyond entity caching, query caches, collection caches, and natural-id caches must also be checked for tenant isolation.

## 42. Query Cache, Hibernate Filters, and Native SQL

An ORM HQL/JPQL query can use mapped table names and route to the tenant connection. Other paths require verification:

| Query path | Risks to evaluate |
|---|---|
| HQL/JPQL | Table/schema qualifiers, Session tenant ID |
| Criteria API | Same mapping rules, joined associations |
| Native SQL | Hardcoded schema/catalog or missing tenant filter |
| Stored procedures | Procedures may use fixed schemas or dynamic SQL |
| `Session.doWork()` | Direct JDBC lacks automatic tenant predicates |
| Bulk HQL DML | Updates many rows in tenant schema; bypasses lifecycle callbacks |
| L2/query cache | Isolation when multiple tenants share entity IDs |
| Custom JDBC templates | May use datasources bypassing Hibernate provider |

If the application has a `JdbcTemplate` or SQL client connecting directly to a shared datasource, it **can bypass `MultiTenantConnectionProvider`**. Implement corresponding tenant-aware JDBC routing or forbid that path for tenant tables.

## 43. Database Privileges Are an Important Layer of Defense

Schema switching only changes the default schema for SQL resolution; it **does not necessarily reduce database privileges**.

If the same DB user can execute:

```sql
select * from tenant_acme.purchase_orders;
select * from tenant_beta.purchase_orders;
```

then an improperly qualified query can cross the default schema selection.

Security models:

- One DB principal/credential per tenant, if infrastructure allows.
- DB roles and grants restricting cross-schema access.
- Row-Level Security in shared-table models.
- Never run application tenant queries using administrator credentials.
- Code review native SQL and stored procedures.
- Audit database access to cross-tenant objects.
- Test negative paths: tenant A attempting to read B must be denied.

Application routing isolation is necessary, but insufficient if DB privileges permit crossing boundaries.

## 44. Schema Provisioning for a New Tenant

For schema-per-tenant:

```text
Tenant registration
    |
Create tenant metadata in control plane
    |
Allocate schema name and DB privileges
    |
Create schema/database
    |
Apply migrations
    |
Seed required reference data
    |
Health-check schema + generator
    |
Mark tenant ACTIVE
```

The provider must not serve connections to an incompletely migrated schema. If a tenant is `PROVISIONING`, the registry should reject runtime traffic or route to an explicit pending state.

### Never Use Hibernate `auto-update` Instead of Migrations

With hundreds of tenant schemas, running `hbm2ddl.auto=update` at app startup easily causes schema drift. Flyway/Liquibase or a migration orchestrator tracking per-tenant versions is far more controllable.

A tenant schema needs:

- Tables/columns/constraints.
- Sequences/ID generators.
- Indexes.
- Stored procedures/functions if required by mappings.
- Grants and role policies.
- Audit tables/Envers metadata if applicable.

## 45. Fleet-Wide Migrations Across Many Tenants

A new release needs to add column `tax_code` to all tenant schemas.

With schema-per-tenant:

```text
acme -> schema version 21
beta -> schema version 20
gamma -> schema version 21
```

During a rolling migration, new app code may query a column that does not yet exist in `beta`.

You need a strategy:

1. Backward-compatible DDL changes first.
2. Migrate tenants with retries/checkpoints.
3. Track schema version separately per tenant.
4. Enable features only after the tenant is migrated.
5. Roll out app code compatible with both old and new schemas during transitions if needed.
6. Monitor tenant migration failures.
7. Restrict `ACTIVE` tenants when their schema has not met the minimum version.

`MultiTenantConnectionProvider` does not resolve schema drift across tenants. It only routes connections.

## 46. L2 Cache and Tenant Migrations

After schema/data migrations or provisioning, caches may contain stale tenant data.

Requirements:

- Tenant-specific cache key and region strategy.
- Eviction after out-of-band data changes outside ORM.
- Per-tenant cache warm-up planning.
- Never use a custom region name with data collisions.
- Care with serialization during rolling Hibernate upgrades.
- Authorization on cache admin APIs (never let tenant A flush/inspect B's cache).

If a migration executes raw SQL, Hibernate L2 cache may remain unaware that data changed. Eviction—or disabling L2 for tables with heavy external writes—may be required.

## 47. Envers and Multi-Tenancy

If an entity is `@Audited`, Envers audit writes must also land in the right tenant database/schema.

Verify:

- `*_AUD` audit tables exist in every tenant.
- Revision tables/sequences have the right tenant scope.
- `AuditReader` queries use a Session/connection for the right tenant.
- Revision metadata actor/tenant is recorded when required.
- Native audit/reporting SQL does not bypass routing.
- Retention and GDPR deletion policies apply per tenant.
- Tenant A's data never appears when querying history for tenant B with the same entity ID.

In schema-per-tenant, if the revision metadata table sits in one fixed global schema, you need a clear, tested architecture. Do not assume default Envers mappings fit every multi-tenant topology automatically.

## 48. Monitoring and Logging

A production provider should expose metrics such as:

- Connection acquisition latency per tenant or tenant tier.
- Pool active/idle/pending connections.
- Failed/unknown tenant lookup counts.
- Schema switch timing and switch failures.
- Connection reset failures/evictions.
- Transaction timeouts.
- Number of active tenant pools.
- Migration version/readiness per tenant.
- Cross-tenant negative test/alert events.

### Avoid Logging Sensitive Data

Tenant IDs can be commercially sensitive; consider opaque canonical IDs or hashed labels in metrics. Never log passwords, JDBC URLs with credentials, tokens, or SQL bind values containing PII.

Attaching tenant labels directly to metrics can create **high cardinality** with many tenants. Consider sampling/aggregating by tier/cluster while retaining traceable logs via correlation IDs when needed.

## 49. Common Pitfall: Lost Tenant Context

A request via `@Async` starts in tenant A, but the new job has a null `ThreadLocal`. If the resolver returns `"public"`:

```java
@Override
public String resolveCurrentTenantIdentifier() {
    return Optional.ofNullable(CURRENT.get())
        .orElse("public");
}
```

it can read the wrong tenant without raising an error.

Replace with fail-closed behavior:

```java
@Override
public String resolveCurrentTenantIdentifier() {
    String tenant = TenantContext.requireTenantId();
    return tenant;
}
```

Background jobs must pass the tenant explicitly or establish a verified context, followed by cleanup.

## 50. Common Pitfall: Connection Retaining Stale Schema

A sequential test:

```text
Request A -> schema A
Request B -> schema B
```

might pass because the pool hands out two different connections. In production when the pool holds only one physical connection, the bug surfaces:

```text
Borrow C -> setSchema(A)
Return C -> reset fails
Borrow C -> skips setSchema(B)
Query -> A
```

Tests must **deliberately force physical connection reuse**, switch tenants repeatedly, and inject failures during release/reset.

If reset fails, the connection must be marked unusable and evicted, never returned to the pool as a clean resource.

## 51. Common Pitfall: Using `schemaName` from Client Input

Wrong:

```java
public Connection getConnection(String tenant) {
    Connection c = datasource.getConnection();
    statement.execute("SET search_path TO " + tenant);
    return c;
}
```

Problems:

- SQL/identifier injection.
- No authorization.
- No cleanup if `execute` fails.
- No state reset.
- No driver-specific quoting.
- Cross-schema privilege abuse risk.

Better: the registry supplies an allowlisted schema name, uses `Connection.setSchema` when truly supported; if an SQL fallback is used, identifier quoting and reset/eviction must be thoroughly designed.

## 52. Common Pitfall: Returning `supportsAggressiveRelease=true` by Gut Feeling

If Hibernate releases a connection after a statement and reacquires it mid-transaction, the provider must ensure the connection preserves the right transactional context.

Mistake:

```java
@Override
public boolean supportsAggressiveRelease() {
    return true; // Assuming it will be faster.
}
```

If the datasource is not transaction-aware or schema selection state is not restored, the session can suffer hard-to-reproduce bugs.

Returning `false` is usually safer for custom providers until infrastructure proves aggressive release support. Performance benchmarks do not replace consistency proofs.

## 53. Common Pitfall: One `SessionFactory` with Tenants on Different DBMSs

Tenant A uses PostgreSQL; tenant B uses SQL Server. Hibernate bootstraps its Dialect from `getAnyConnection()` and generates SQL for both.

Even if the provider routes the JDBC URL correctly, SQL may be incompatible with dialects, identity/sequences, pagination, JSON syntax, or locking semantics.

The usual fix is grouping tenants by compatible DBMS/dialect with separate `SessionFactory`/connection architectures. Never treat `MultiTenantConnectionProvider` as an automatic SQL dialect router.

## 54. Common Pitfall: Using Fully Qualified Names

A mapping or native SQL:

```sql
select *
from tenant_acme.purchase_orders
where id = ?;
```

will access schema `acme` even when the connection has `setSchema` set to `beta`, if the DB user has permission. This is why schema routing requires **SQL mappings that do not hardcode tenant schemas**.

Check:

- `@Table(schema=...)`.
- `@SequenceGenerator(sequenceName=...)` with schema qualifiers.
- Named native queries.
- Views and stored procedures.
- DB functions calling other schemas.
- SQL fragments in Hibernate custom types.

## 55. A Basic Isolation Integration Test

Set up identical IDs in two tenants:

```text
Tenant acme:
  purchase_orders(id=10, status=NEW)

Tenant beta:
  purchase_orders(id=10, status=CANCELLED)
```

Test:

```java
@Test
void sameEntityIdIsIsolatedByTenant() {
    OrderStatus statusA =
        readStatusWithTenant("acme", 10L);

    OrderStatus statusB =
        readStatusWithTenant("beta", 10L);

    assertEquals(OrderStatus.NEW, statusA);
    assertEquals(OrderStatus.CANCELLED, statusB);
}
```

`readStatusWithTenant` is a test helper opening a separate Session with an explicit tenant ID, managing its own transaction, and returning scalar state.

Run the test in both directions, multiple times, with pool size = 1 or a setup forcing physical connection reuse. Testing two tenants only with different IDs can miss cache-key collisions.

## 56. Testing Connection Release/Reuse Across Tenants

A meaningful test:

1. Borrow a connection for tenant A.
2. Query A's distinctive table.
3. Release back to the pool.
4. Borrow the same physical connection for tenant B.
5. Query B's distinctive table.
6. Verify A's data is not visible.
7. Repeat many times, alternating `UPDATE` and rollback.
8. Inject an exception during A's query and verify cleanup.
9. Inject a schema-reset failure and verify the physical connection is discarded, not reused.
10. Exercise the `getAnyConnection`/`releaseAnyConnection` path outside request context.

If the framework/pool offers no deterministic way to pin a physical connection in tests, use a datasource proxy or pool-specific instrumentation.

## 57. Testing Transaction Rollback and Schema Reset

Scenario:

```text
Begin transaction for tenant A
  -> getConnection(A)
  -> setSchema(A)
  -> UPDATE
  -> exception
  -> rollback
  -> releaseConnection(A)
  -> reset schema
Next transaction for tenant B
  -> getConnection(B)
  -> setSchema(B)
  -> SELECT must see only B
```

Rollback usually reverts database data changes; **never assume it resets all session-level configuration**. DBMSs differ in transaction-local versus session-local settings.

Test commit, rollback, timeout, broken connections, and releases when the transaction manager destroys connections.

## 58. Testing Concurrency and Thread Reuse

A load test:

- 20 workers alternating A/B/C.
- Each worker loops 1,000 small reads/writes.
- IDs intentionally overlap across tenants.
- All operations open/close tenant-bound Sessions.
- Pool is constrained to force connection reuse.
- Record correlation IDs to reconcile expected vs. actual tenant.
- Assert zero rows from another tenant.
- Assert connection counts do not grow uncontrollably.
- Assert no tenant context remains after each task.

Do not merely assert HTTP "200 OK"; verify **tenant-correct content** in the database and responses.

## 59. Testing Negative Authorization Paths

Important cases:

- User belonging to `acme` sends header `X-Tenant: beta`.
- User sends a non-existent tenant ID.
- Tenant is suspended/deleted.
- Tenant ID contains injection characters or unusual Unicode.
- Background job missing tenant context.
- Session already open for A while code switches context to B.
- Raw JDBC query attempting to reference another schema.
- L2 cache with identical IDs across different tenants.

Expected outcome: explicit rejection or DB-enforced isolation. Never fall back to a default tenant.

## 60. Testing Schema Migrations and ID Generators

A new tenant must have:

- Domain tables.
- Audit tables if Envers is enabled.
- Sequences/identities.
- Constraints/indexes.
- Required functions/views.
- Permissions.
- Schema version marker.

Test provisioning → migration → activation → persist → query → deletion. With schema-per-tenant, create the same sequence name in two schemas and verify Hibernate does not accidentally hit a global sequence.

With database-per-tenant, test that bootstrap connection metadata is compatible with every tenant database.

## 61. Quick Troubleshooting

| Symptom | Likely cause | Where to check |
|---|---|---|
| "No tenant identifier" | Resolver lacks context | `ThreadLocal`, async propagation, session open timing |
| Hibernate startup fails | `getAnyConnection` depends on tenant | Bootstrap datasource/metadata path |
| Query for tenant B sees A's data | Schema not set/reset properly | Pool reuse, `search_path`, mapping qualifiers |
| Table not found only for tenant C | Schema unmigrated or naming drift | Tenant schema version, DDL |
| Wrong Dialect SQL | Heterogeneous tenant DBMSs | `SessionFactory` bootstrap/Dialect |
| Pool exhausted | Too many per-tenant pools or leaks | Pool sizing, release, lifecycle |
| Transaction fails after aggressive release | Reacquire lost tenant/tx context | `supportsAggressiveRelease` |
| Insert sequence not found | Generator points to wrong schema | Sequence names, schema resolution |
| L2 returns wrong tenant entity | Cache key/custom cache collision | Tenant-aware keys, identical-ID tests |
| Native query leak | Hardcoded schema/bypassed provider | SQL audit, permissions |
| Async job reads default tenant | Lost tenant context | Explicit tenant parameter, fail closed |
| Connection reset exception | Driver unsupported or pool state issue | Discard connection, integration tests |
| Migration runs in default schema | Runner not tenant-aware | Per-schema migration routing |
| Envers history wrong tenant | Audit table/revision routing | `AuditReader` Session tenant ID, qualifiers |

## 62. Pre-Production Checklist

### Isolation Model

- Explicitly choose DB-per-tenant, schema-per-tenant, or shared-table.
- Understand `MultiTenantConnectionProvider` only routes connections, not tenant predicates.
- DBMS/JDBC driver supports the chosen connection/schema selection method.
- Database privileges and tenant isolation rules are defined.

### Tenant Identity

- Tenant is authenticated/authorized before opening a Session.
- Tenant ID is canonical and mapped via a server-owned registry.
- Unknown/suspended tenants fail closed.
- No default tenant fallback.
- Never trust raw request headers/paths as schema names.

### Provider Contract

- `getAnyConnection` works without a tenant context.
- `getConnection(tenantId)` routes accurately.
- `releaseAnyConnection` and `releaseConnection` do not leak.
- Schema switch failure never returns a wrong connection.
- Reset failure invalidates the connection instead of reusing it.
- `supportsAggressiveRelease` reflects actual infrastructure capability.

### Hibernate/Transactions

- Tenant ID stays fixed throughout the Session.
- Transaction manager and pool are compatible.
- Connection/schema state is not unexpectedly switched between statements.
- Naming/sequence/schema mappings never hardcode another tenant.
- Shared `SessionFactory` only serves compatible DBMSs/schemas.
- Hibernate version/SPI signatures are verified.

### Operations

- Tenant provisioning/migrations are versioned.
- Pool capacity, idle eviction, and graceful shutdown are handled.
- L2/query caches are tenant-aware.
- Native SQL/Stored Procedures/JDBC templates have isolation policies.
- Audit/Envers and retention apply per tenant.
- Metrics/logs provide observability without leaking secrets/PII.

### Testing

- Identical IDs in two tenants yield distinct data.
- Pool reuse forces A→B→A execution.
- Commit/rollback/timeout/reset failures are tested.
- Multiple concurrent workers.
- Missing tenant/unauthorized tenant negative tests.
- Production-like DBMS/driver/Dialect.
- Cache/audit/migration tests.

## 63. Isolation Model Selection Diagram

```mermaid
flowchart TD
    A["Multiple tenants in one application"] --> B{"Need physical database separation?"}
    B -->|Yes| C["Database-per-tenant"]
    B -->|No| D{"DBMS supports schema per tenant?"}
    D -->|Yes and safe pool reset| E["Schema-per-tenant"]
    D -->|No or unsuitable| F["Shared-schema discriminator / RLS"]
    C --> G["MultiTenantConnectionProvider routes DataSources"]
    E --> H["MultiTenantConnectionProvider selects schema"]
    F --> I["ORM tenant predicates / @TenantId / RLS"]
    G --> J["Tenant resolver + authorization"]
    H --> J
    I --> J
    J --> K["Transaction, cache, migration, testing"]
    K --> L{"Isolation tests pass?"}
    L -->|No| M["Fail closed / fix architecture"]
    L -->|Yes| N["Deploy + monitor"]
```

Do not pick schema-per-tenant merely because the DB has a `SET search_path` command. You must prove the pool, session state, privileges, and SQL patterns all preserve isolation.

## 64. Summary

`MultiTenantConnectionProvider` is a key SPI of Hibernate ORM for routing and preparing JDBC connections in multi-tenant systems.

Key takeaways:

1. **Database-per-tenant:** the provider selects the appropriate `DataSource` or endpoint for the tenant.
2. **Schema-per-tenant:** the provider selects the schema on the connection if the DBMS/driver and pool support those semantics.
3. **Shared-table with `tenant_id`:** the provider does not add tenant predicates automatically; ORM mapping/`@TenantId`, RLS, or another solution is required.
4. **`getAnyConnection()`** serves bootstrap/metadata when no tenant context exists; it must not depend on HTTP requests.
5. **`getConnection(tenantId)`** must receive a canonical tenant ID, look up a server-owned registry, and fail closed.
6. **`releaseConnection()`** does more than return a connection; with a shared pool it must clean up tenant state and discard the resource if reset fails.
7. **`supportsAggressiveRelease()`** is a statement about transaction/reacquire capabilities, not a harmless performance knob.
8. **`CurrentTenantIdentifierResolver`** determines the tenant when opening a current Session; the provider uses that ID to choose a connection.
9. **The tenant ID must stay stable throughout the Session/transaction.** Never change tenants via `ThreadLocal` while the persistence context still holds entities of the old tenant.
10. **`ThreadLocal` requires cleanup and does not auto-propagate across async/reactive tasks.** Background jobs should pass tenants explicitly.
11. **Database/schema privileges, native SQL, stored procedures, and non-Hibernate JDBC** are paths that can bypass routing if uncontrolled.
12. **One `SessionFactory` normally assumes compatible metadata/Dialect/schema mappings across tenants.**
13. **Caches, Envers, ID generators, and migrations** also require tenant-aware design.
14. **Test with duplicate IDs, pool reuse, rollbacks, and reset failures**, not just happy-path `SELECT`s across two tenants.
15. **Never choose a solution just for short code.** Pick the model based on isolation strength, tenant count, DBMS/driver capabilities, and real operational readiness.

The right mindset is: **tenant identity is verified upfront, the Session binds to a fixed tenant, the provider supplies a matching connection, every data layer respects tenant boundaries, and the pool never reuses a connection carrying another tenant's state**. When infrastructure cannot guarantee these conditions, change the isolation model or limit capabilities instead of silently relying on an unsafe fallback connection.

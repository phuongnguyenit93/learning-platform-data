# Isolating Provider Dependencies and Vendor-Specific SQL When Designing Repositories

In applications using JPA, the Repository is often viewed as a layer that hides data access operations. However, simply placing all queries into an interface named Repository is not enough to decouple an application from its storage technology. A method with a clean signature can still depend on Hibernate, PostgreSQL syntax, Oracle data types, proprietary SQL functions, or assumptions about how the database handles locking.

The goal of **isolating provider dependencies and vendor-specific SQL** is to keep business logic focused on expressing *what data needs to be retrieved or changed*, while the infrastructure layer decides *which JPA provider, SQL dialect, and JDBC driver executes it*. When switching providers or database management systems (DBMS), most changes should remain confined to adapters and persistence configuration with clear scope.

## 1. Identifying the Exact Types of Dependencies

Two concepts are frequently confused:

- **JPA provider:** the library implementing Jakarta Persistence, such as Hibernate ORM or EclipseLink. The provider manages the persistence context, dirty checking, lazy loading, SQL generation, and JPA lifecycle rules.
- **Database/SQL dialect:** the syntax and rules supported by the database itself, such as PostgreSQL or Oracle. Hibernate's dialect helps Hibernate generate appropriate SQL, but it does not automatically translate every *developer-written native SQL* query.

An application might need to switch from Hibernate to EclipseLink while staying on PostgreSQL, or keep Hibernate while migrating from PostgreSQL to Oracle. These are two distinct axes of change.

| Component | Example | Dependency scope and handling approach |
| --- | --- | --- |
| Standard Jakarta Persistence | EntityManager, JPQL, Criteria API, LockModeType | Generally portable across providers, though behavior and generated SQL still need verification |
| Provider-specific features | Hibernate Session, @Formula, @JdbcTypeCode, proprietary query hints | Keep inside persistence adapters or infrastructure mappings |
| DBMS-specific native SQL | ILIKE, ON CONFLICT, MERGE, RETURNING, FETCH FIRST | Place inside adapters or per-DBMS SQL strategies |
| Proprietary data types | PostgreSQL jsonb, ARRAY; Oracle-specific object types | Convert to neutral types and contracts at the Repository boundary |
| DDL, indexes, migrations | GIN index, function-based index, sequence, identity | Manage via corresponding database migrations |
| Errors and transaction handling | SQLSTATE, Oracle error codes, deadlock, unique constraint | Classify in infrastructure, return meaningful application errors |

**Do not promise absolute portability.** Standard JPA reduces coupling, but it does not unify collation, numeric and datetime precision, transaction isolation levels, locking behavior, or execution plans across database engines.

## 2. Setting Boundaries Between Business Logic and Persistence

A maintainable organization separates the **port** (the contract business logic needs) from the **adapter** (how data is read/written):

~~~text
Application Service
       |
       v
OrderReportReader (port in application/domain)
       |
       +-- JpaOrderReportReader   -> EntityManager -> JPA provider
       |
       +-- JdbcOrderReportReader  -> OrderPageSql  -> SQL PostgreSQL
                                                   -> SQL Oracle
~~~

Suppose the system needs to read a customer's most recent orders:

~~~java
package com.example.orders.application;

import java.util.List;

public record OrderRow(long id, String status) {}

public interface OrderReportReader {
    List<OrderRow> findRecent(long customerId, int offset, int limit);
}
~~~

The interface above expresses only the read requirement. It does not expose EntityManager, Hibernate Session, java.sql.ResultSet, PGobject, or Oracle-specific types. The returned object is a projection serving the use case, not necessarily an entity with managed state.

In a project using Spring Data JPA, a separate technical interface can still be kept:

~~~java
package com.example.orders.infrastructure.jpa;

import org.springframework.data.jpa.repository.JpaRepository;

interface SpringDataOrderRepository
        extends JpaRepository<OrderEntity, Long> {

    boolean existsByCustomerIdAndStatus(long customerId, String status);
}
~~~

This Spring Data interface belongs to **infrastructure**. The Application Service calls the business port, while the adapter can use SpringDataOrderRepository or EntityManager to implement it. If an application only has simple CRUD and no need to swap adapters, using Spring Data directly in the application layer is also a pragmatic choice; be explicit about the accepted coupling rather than creating empty abstractions.

### Contract design principles

1. Name methods after business needs: findRecent, reserveStock, findEligibleInvoices; avoid technical names like executeNativePostgresQuery.
2. Use parameter, return, and error types the caller understands. JDBC, provider, or database types must not cross the port boundary.
3. Explicitly specify ordering, pagination, null handling, timezones, uniqueness, and consistency semantics. This is the contract that must be preserved when switching adapters.
4. Do not build one giant port for all operations. Split query groups with different requirements and optimization levels.
5. Keep transaction boundaries in the use case/service when a transaction spans multiple operations; the adapter is responsible for statements and data mapping.

## 3. Preferring Standard JPA for Common Queries

If a query can be expressed in JPQL or the Criteria API, prefer that approach before introducing native SQL. Example adapter using EntityManager:

~~~java
package com.example.orders.infrastructure.jpa;

import com.example.orders.application.OrderReportReader;
import com.example.orders.application.OrderRow;
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Repository;

import java.util.List;

@Repository
@Profile("jpa")
public class JpaOrderReportReader implements OrderReportReader {

    @PersistenceContext
    private EntityManager em;

    @Override
    public List<OrderRow> findRecent(
            long customerId, int offset, int limit) {
        validatePage(offset, limit);

        return em.createQuery(
                """
                select o
                from OrderEntity o
                where o.customerId = :customerId
                order by o.createdAt desc, o.id desc
                """,
                OrderEntity.class)
            .setParameter("customerId", customerId)
            .setFirstResult(offset)
            .setMaxResults(limit)
            .getResultStream()
            .map(o -> new OrderRow(o.getId(), o.getStatus()))
            .toList();
    }

    private static void validatePage(int offset, int limit) {
        if (offset < 0 || limit < 1 || limit > 200) {
            throw new IllegalArgumentException("Invalid page bounds");
        }
    }
}
~~~

The example assumes OrderEntity has customerId, createdAt, id, and status attributes with corresponding table mappings. In a real project, constructor projection can be used to select only required columns, avoiding loading the full entity. A JPQL constructor projection requires a DTO class with a matching constructor and its fully qualified class name in the JPQL statement.

Advantages of the JPA version:

- Queries reference **entity attribute names**, not physical table or column names directly.
- EntityManager translates setFirstResult/setMaxResults into the corresponding dialect's pagination mechanism.
- Parameters are bound via API instead of concatenating user data into SQL strings.
- Changes required when migrating DBMS are typically smaller than with native SQL.

However, ensure the ORDER BY clause establishes a **stable ordering**: here createdAt descending and id descending as a tie-breaker handle orders sharing the same timestamp. OFFSET can be slow on large datasets and prone to shifting results under concurrent writes; if high stability is required, switch to keyset/cursor pagination with a clear contract.

Other standard features such as Criteria API, @Convert, Jakarta Persistence EntityGraph, and LockModeType can be used as appropriate. Note that Spring Data's `@EntityGraph` annotation is a Spring Data convenience; do not confuse it with a framework-independent API.

## 4. When Native SQL Is Required: Separating Strategies by DBMS

Some use cases require native SQL for complex reports, specific index hints, full-text search, bulk writes, or execution plan tuning. When that happens, do not cram vendor checks into a single Repository method.

Suppose reading orders requires JDBC and native SQL for reporting. Keep the OrderReportReader port intact and create an internal contract that provides only the SQL statement:

~~~java
package com.example.orders.infrastructure.sql;

interface OrderPageSql {
    String findRecentByCustomer();
}
~~~

PostgreSQL strategy:

~~~java
package com.example.orders.infrastructure.sql;

import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Component;

@Component
@Profile("postgres")
class PostgresOrderPageSql implements OrderPageSql {

    @Override
    public String findRecentByCustomer() {
        return """
            SELECT o.id, o.status
            FROM orders o
            WHERE o.customer_id = :customerId
            ORDER BY o.created_at DESC, o.id DESC
            LIMIT :limit OFFSET :offset
            """;
    }
}
~~~

Oracle 12c+ strategy:

~~~java
package com.example.orders.infrastructure.sql;

import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Component;

@Component
@Profile("oracle")
class OracleOrderPageSql implements OrderPageSql {

    @Override
    public String findRecentByCustomer() {
        return """
            SELECT o.id, o.status
            FROM orders o
            WHERE o.customer_id = :customerId
            ORDER BY o.created_at DESC, o.id DESC
            OFFSET :offset ROWS FETCH NEXT :limit ROWS ONLY
            """;
    }
}
~~~

Both queries return the same columns in the same order. LIMIT/OFFSET syntax is PostgreSQL-specific; OFFSET ... FETCH applies to Oracle within the stated version range. That is an intentional dependency.

Execution adapter using Spring JDBC:

~~~java
package com.example.orders.infrastructure.sql;

import com.example.orders.application.OrderReportReader;
import com.example.orders.application.OrderRow;
import org.springframework.context.annotation.Profile;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.stereotype.Repository;

import java.util.List;
import java.util.Map;

@Repository
@Profile("native")
public class JdbcOrderReportReader implements OrderReportReader {

    private final NamedParameterJdbcTemplate jdbc;
    private final OrderPageSql sql;

    public JdbcOrderReportReader(
            NamedParameterJdbcTemplate jdbc,
            OrderPageSql sql) {
        this.jdbc = jdbc;
        this.sql = sql;
    }

    @Override
    public List<OrderRow> findRecent(
            long customerId, int offset, int limit) {
        if (offset < 0 || limit < 1 || limit > 200) {
            throw new IllegalArgumentException("Invalid page bounds");
        }

        return jdbc.query(
            sql.findRecentByCustomer(),
            Map.of(
                "customerId", customerId,
                "offset", offset,
                "limit", limit),
            (rs, rowNum) -> new OrderRow(
                rs.getLong("id"),
                rs.getString("status")));
    }
}
~~~

Imports and DataSource configuration are omitted to focus on design boundaries. The SQL uses named parameters, which NamedParameterJdbcTemplate translates into JDBC driver bind parameters; customerId, offset, and limit are never concatenated directly into SQL.

In this example, activate **only one adapter** for the port:

~~~yaml
# Run with PostgreSQL and native SQL
spring:
  profiles:
    active: native,postgres
~~~

For Oracle, use profile `native,oracle`. If choosing plain JPA, use profile `jpa` and no `OrderPageSql` bean is needed. Profiles are an example mechanism; production systems can use property-based conditional configuration paired with startup checks against the JDBC URL or database metadata. Enabling multiple unintended beans simultaneously should fail fast on startup.

**Note:** OrderPageSql is an application-defined SQL strategy, not `org.hibernate.dialect.Dialect`. Do not subclass Hibernate Dialect arbitrarily just to store a few native SQL queries.

### Where should dependencies live?

A possible directory structure:

~~~text
orders/
  application/
    OrderReportReader.java
    OrderRow.java
    OrderService.java
  infrastructure/
    jpa/
      OrderEntity.java
      SpringDataOrderRepository.java
      JpaOrderReportReader.java
    sql/
      JdbcOrderReportReader.java
      OrderPageSql.java
      PostgresOrderPageSql.java
      OracleOrderPageSql.java
  config/
    PersistenceConfiguration.java
~~~

Long native SQL statements can live in separate resource files instead of Java text blocks. Wherever they reside, they belong to the adapter, are versioned alongside schema migrations, and are tested against the corresponding DBMS.

## 5. Isolating JPA Provider-Specific Features

Native SQL is not the only source of coupling. A common Hibernate example:

~~~java
import org.hibernate.Session;

Session session = entityManager.unwrap(Session.class);
session.setJdbcBatchSize(50);
~~~

This is a Hibernate API, not behavior guaranteed by Jakarta Persistence. Calling it inside a business service couples that service to Hibernate if you ever switch providers.

Appropriate handling:

- Only call `unwrap`, vendor query hints, `StatelessSession`, or proprietary batch APIs inside an infrastructure class with an explicit name and responsibility.
- Configure provider options in the persistence setup layer rather than scattering them across business logic.
- For provider-specific annotations such as Hibernate `@Formula`, `@SQLRestriction`, `@JdbcTypeCode`, or `@BatchSize`, keep entity mappings in the infrastructure module. If their semantics affect business outcomes, document them clearly and verify them in alternative adapters.
- Prefer standard APIs such as `AttributeConverter`, JPQL, Criteria API, or `EntityManager.flush` when they express the requirement accurately; do not force-replace vendor features with standard APIs at all costs if the semantics differ.

Example with a logical status attribute:

~~~java
import jakarta.persistence.AttributeConverter;
import jakarta.persistence.Converter;

@Converter
public class ActiveFlagConverter
        implements AttributeConverter<Boolean, String> {

    @Override
    public String convertToDatabaseColumn(Boolean value) {
        if (value == null) {
            return null;
        }
        return value ? "Y" : "N";
    }

    @Override
    public Boolean convertToEntityAttribute(String dbValue) {
        if (dbValue == null) {
            return null;
        }
        return switch (dbValue) {
            case "Y" -> true;
            case "N" -> false;
            default -> throw new IllegalArgumentException(
                "Unknown active flag: " + dbValue);
        };
    }
}
~~~

`AttributeConverter` is a standard JPA mechanism for mapping simple values. However, it does **not** solve every case involving JSONB, arrays, Oracle object types, or specialized operators. When queries need native operators on a proprietary type, both the query and type conversion belong inside the corresponding adapter.

## 6. Distinguishing Technical Capabilities from Business Semantics

Having "similar-looking" statements in two DBMSs does not prove they share identical semantics. Consider overwriting stock quantity by SKU key:

~~~sql
-- PostgreSQL, assuming sku has a UNIQUE constraint
INSERT INTO inventory_stock (sku, quantity)
VALUES (:sku, :quantity)
ON CONFLICT (sku)
DO UPDATE SET quantity = EXCLUDED.quantity;
~~~

~~~sql
-- Oracle, assuming sku has a UNIQUE constraint
MERGE INTO inventory_stock dst
USING (
    SELECT :sku AS sku, :quantity AS quantity
    FROM dual
) src
ON (dst.sku = src.sku)
WHEN MATCHED THEN
    UPDATE SET dst.quantity = src.quantity
WHEN NOT MATCHED THEN
    INSERT (sku, quantity)
    VALUES (src.sku, src.quantity);
~~~

Both can implement `saveLatestQuantity(sku, quantity)` under normal conditions, but **must not be assumed equivalent under all write contention**. `MERGE` and `ON CONFLICT` differ in conflict detection and locking behavior; Oracle `MERGE` can encounter unique constraint violations under certain concurrent races. You must define how the application expects idempotency, retries, event ordering, and isolation to behave.

Similarly, the following capabilities often require dedicated adapters or design adjustments:

| Need | Dependency point | What to standardize in the contract |
| --- | --- | --- |
| Case-insensitive search | ILIKE, LOWER, collation, accent handling | Casing, diacritics, and sort order rules |
| Full-text search | PostgreSQL tsvector/tsquery; Oracle Text | Tokenization, language, ranking, and fallback |
| JSON queries | jsonb operators; Oracle JSON functions | JSON paths, result types, missing-value handling |
| Pagination | LIMIT/OFFSET; OFFSET/FETCH; keyset | Stable ordering, page size, behavior during writes |
| Retrieving generated keys | IDENTITY, SEQUENCE, RETURNING | When IDs are populated, batch inserts |
| Locking/claiming rows for workers | FOR UPDATE, SKIP LOCKED, NOWAIT | Wait vs skip locked; claim order; timeouts |
| String sorting and NULLs | Collation, NULLS FIRST/LAST | Canonical externally observable order |

For example, with full-text search, replacing PostgreSQL full-text search with a `LIKE` condition on Oracle can alter both search behavior and performance. The contract should clearly specify expected outcomes and supported capabilities. If a platform lacks an equivalent feature, the application should report an unsupported capability or use a clearly defined fallback; never silently change the meaning of a feature.

Capabilities can be expressed via dedicated interfaces:

~~~java
public interface ProductTextSearch {
    List<ProductHit> search(String phrase, int limit);
}
~~~

Infrastructure can provide `PostgresTextSearch` and `OracleTextSearch`. `ProductHit` is a neutral result; `tsvector`, `CONTAINS`, indexes, and query syntax remain confined to the adapter. Do not expose vendor-specific ranking scores in the contract unless a stable conversion is defined.

## 7. Managing Mappings, Configuration, and Schemas Along the Same Boundary

### Entity mapping and data types

An Entity is a persistence model and may differ from the domain model. When the schema contains proprietary column types, avoid putting `PGobject`, `oracle.sql.*`, or Hibernate annotations directly onto domain objects. Convert data in the mapping layer:

~~~text
Domain Value Object
       |
       v
Persistence Mapper / AttributeConverter
       |
       v
Entity field / JDBC value / database-specific column
~~~

In particular, establish consistent rules for storing `Instant`/`OffsetDateTime`, timestamp precision, UUID types, decimal precision, enums, and empty strings. For example, Oracle treats empty `VARCHAR2` strings as `NULL` in many cases; business code that distinguishes empty strings from `null` may not preserve identical semantics if the storage design remains unchanged.

### Provider and dialect configuration

Hibernate can typically infer the dialect from JDBC metadata when a valid connection is available. If setting the dialect manually, use the class name and version matching your Hibernate version, such as `org.hibernate.dialect.PostgreSQLDialect` or `org.hibernate.dialect.OracleDialect`. Switching providers requires reviewing all related configuration; do not treat `spring.jpa.database-platform` as a universal contract across all providers.

Avoid placing `if (isOracle)` or `if (isPostgres)` inside domain services. Adapter selection belongs in configuration, and mismatches between adapter configuration, driver, DBMS, and schema should be detected early.

### Migrations and indexes

JPA schema generation does not replace controlled migrations in production. Manage DDL using Flyway, Liquibase, or your project's migration tool, with separate scripts where syntax differs. For instance, a PostgreSQL GIN index for `jsonb`/full-text cannot be copied verbatim to Oracle.

Migrations, native SQL, and entity mappings must evolve together. If you add a column, change a type, or alter an index on one database, evaluate the other adapter's functionality and contract alignment.

## 8. Keeping Transactions, Exceptions, and Performance Consistent

**Transactions:** with Spring, place `@Transactional` on the service/use case when a business action requires multiple operations in one transaction. Do not rely on each Repository opening independent transactions. When combining JPA and JDBC in one transaction, verify both share the same DataSource and appropriate transaction manager; a JPA transaction does not automatically enlist unrelated external connections.

**Locking:** `LockModeType.PESSIMISTIC_WRITE` is a standard JPA API, but its effect depends on generated SQL and isolation level. If business rules require `NOWAIT`/`SKIP LOCKED`, specific wait timeouts, or deterministic job claiming order, make that capability an explicit contract and implement/test it per DBMS.

**Exceptions:** the application should not handle raw `SQLSTATE` or vendor error codes everywhere. Adapters can translate unique violations, optimistic lock conflicts, or connection errors into appropriate application exceptions. Spring `DataAccessException` is a helpful translation layer, though it is also a Spring dependency; if a port must remain framework-independent, map to application exceptions. Do not blindly retry every database error; only retry classified transient failures when the operation is safe to re-execute.

**Performance:** changing providers or DBMSs can change query counts, batching, fetch strategies, execution plans, and index utilization. Watch out for N+1 queries, collection fetch joins during pagination, batch sizes, and count queries. Functional equivalence in results does not guarantee equivalence in latency or memory footprint.

**SQL safety:** bind all data values. SQL identifiers such as table names, column names, or `ORDER BY` directions usually cannot be bound as regular parameters; if dynamic sorting is needed, map from an allowlist of permitted fields to fixed column names. Never concatenate client-supplied strings directly into native SQL, even inside isolated adapters.

## 9. Contract Testing Across Adapters

Isolating dependencies only pays off when all adapters satisfy the same observable contract. Use a shared **contract test** suite for every implementation of `OrderReportReader`:

| Scenario | Expected consistent outcome |
| --- | --- |
| Customer has no orders | Returns empty list |
| Multiple orders share createdAt | Ordered by id descending for stability |
| offset = 0, limit = 2 | Returns at most the first two results |
| Negative offset, limit = 0, or exceeds cap | Rejects invalid parameters |
| Data contains Unicode, null, timezones | Preserves defined semantics |
| Concurrent transaction writes | Maintains consistency per declared isolation level |
| Unique constraint violation or deadlock | Returns appropriate error and follows retry policy |

Illustrative JUnit test outline:

~~~java
abstract class OrderReportReaderContract {

    protected abstract OrderReportReader reader();
    protected abstract void insertOrder(
        long id, long customerId, String status,
        java.time.Instant createdAt);

    @org.junit.jupiter.api.Test
    void usesStableOrderWhenTimestampsMatch() {
        var timestamp = java.time.Instant.parse(
            "2026-01-01T00:00:00Z");

        insertOrder(10L, 7L, "NEW", timestamp);
        insertOrder(11L, 7L, "PAID", timestamp);

        var ids = reader().findRecent(7L, 0, 10).stream()
            .map(OrderRow::id)
            .toList();

        org.junit.jupiter.api.Assertions.assertEquals(
            java.util.List.of(11L, 10L), ids);
    }
}
~~~

This is an illustrative skeleton: each adapter suite must configure persistence, schema, test data, and independent state resets. Testing JPA on H2 can be useful for basic logic, but it **does not prove** PostgreSQL native SQL runs on Oracle or vice versa.

For DBMS-specific SQL features, run integration tests against the actual target DBMS version (e.g., a PostgreSQL container and a suitable Oracle test instance/container). Verify SQL execution, returned data, atomicity, concurrency behavior, and execution plans with representative datasets. Mocking `OrderPageSql` and asserting raw SQL strings does not prove the SQL executes properly.

## 10. Step-by-Step Extraction from a Vendor-Locked Repository

Suppose an existing Spring Data repository contains:

~~~java
public interface OrderRepository
        extends JpaRepository<OrderEntity, Long> {

    @Query(
        value = """
            SELECT *
            FROM orders
            WHERE customer_id = :customerId
            ORDER BY created_at DESC, id DESC
            LIMIT :limit
            """,
        nativeQuery = true)
    List<OrderEntity> findRecentNative(
        @Param("customerId") long customerId,
        @Param("limit") int limit);
}
~~~

This query locks the SQL to `LIMIT` and embeds technical choices inside the interface. If you only need a standard list read, first consider moving to JPQL with `setMaxResults`/`Pageable`. If native SQL is genuinely required:

1. Define the business contract, such as `OrderReportReader.findRecent`, including pagination bounds, ordering, and error policies.
2. Write an adapter implementing current behavior, preserving observable use-case outputs.
3. Move native SQL into a strategy for the active DBMS; keep column names, hints, and vendor operators inside that adapter.
4. Add a second DBMS adapter only if truly supported; do not create fake implementations or fallbacks that silently alter semantics.
5. Select the adapter via centralized configuration, ensuring configuration errors surface clearly at startup.
6. Run the shared contract tests and integration tests against real DBMS instances, and inspect execution plans for critical queries.
7. Once callers migrate to the new port, remove the old entry point to avoid two access paths with diverging semantics.

A well-isolated Repository design has three traits: **callers depend only on data/business contracts; every proprietary SQL statement and API has a specific owner; correctness is verified against the actual provider and DBMS the application deploys**. This keeps storage technology swaps scoped and verifiable instead of causing sweeping edits across services and domain code.

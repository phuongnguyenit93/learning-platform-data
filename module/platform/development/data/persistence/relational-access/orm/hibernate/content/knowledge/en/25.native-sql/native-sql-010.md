# Portability, Parameter Security, and Target-DBMS Testing

## 1. Why Does Native SQL in Hibernate Need Three Layers of Assurance?

Hibernate provides HQL/JPQL, the Criteria API, and raw SQL (*native SQL*). HQL expresses queries over the entity model and lets Hibernate generate SQL per dialect. Native SQL lets developers write the exact SQL statement that runs on the database management system (DBMS)—from simple queries to JSON, window functions, upserts, CTEs, and specialized commands.

The benefit of native SQL is control over syntax, query plans, and database-specific features. In exchange, the application must explicitly address three concerns:

1. **Portability:** Do the syntax and semantics run accurately if the DBMS, version, schema, driver, or configuration changes?
2. **Parameter security:** Is input always passed as data rather than interpreted as part of the SQL statement?
3. **Target-DBMS testing:** Are results, data types, transactions, locks, and execution plans verified on the actual engine used in production?

Example:

```sql
SELECT id, order_number, total_amount
FROM orders
WHERE tenant_id = :tenantId
  AND status = :status
ORDER BY created_at DESC, id DESC;
```

Even a straightforward SQL query raises questions about physical column names, the type of `status`, parameter binding, tenant access control, the timezone of `created_at`, and ordering when two rows share the same timestamp.

**Native SQL passing on a developer's machine is not enough to declare it correct and safe in production.**

## 2. Boundary Between HQL and Native SQL

HQL:

```hql
select o
from Order o
where o.status = :status
```

Native SQL:

```sql
SELECT o.id, o.order_number, o.status
FROM orders o
WHERE o.status = :status;
```

In HQL, `Order` and `o.status` are Java entity/property names. In native SQL, `orders` and `o.status` must be physical table/column names. Hibernate still participates in transactions, JDBC, parameter binding, and result mapping, yet does not automatically translate PostgreSQL native SQL syntax into MySQL or Oracle.

```text
Java service / repository
          |
          +-- HQL / Criteria
          |       |
          |       v
          |  Hibernate translation + Dialect
          |       |
          +-- Native SQL -----------------+
                                         |
                                         v
                               JDBC driver / connection
                                         |
                                         v
                             PostgreSQL, MySQL, Oracle ...
```

Queries centered on the entity lifecycle, associations, filters, and portability fit HQL well. Native SQL fits when database-specific features, analytical queries, or critical optimizations are hard to express in HQL.

## 3. Portability Is Not Just Syntax

A query can parse cleanly on two DBMSs yet produce different outcomes:

| Layer | Portability Question | Scenario |
|---|---|---|
| Syntax | Does the DBMS recognize the operator/function? | `LIMIT`, `RETURNING`, JSON operators |
| SQL types | Are Java/JDBC types compatible? | UUID, JSON, Boolean, Decimal |
| Semantics | Do comparisons and results match? | NULLs, collation, timezones |
| DDL/schema | Do table names, keys, and indexes exist? | sequences, identity, generated columns |
| Transactions | Do isolation/locks behave the same? | gap locks, serialization failures |
| JDBC driver | Do binding and reading results match? | timestamps, arrays |
| ORM mapping | Do result columns suffice to hydrate entities? | discriminators, composite IDs |
| Operations | Is the query efficient on real data? | index statistics, query plans |

Thus, specifying “supports PostgreSQL 16” is more meaningful than claiming “supports SQL.” When a product supports multiple engines, maintain an explicit DBMS/major-version matrix rather than calling a query portable just because its keywords look familiar.

## 4. What Does Hibernate `Dialect` Do—and Not Do?

Hibernate's `Dialect` supplies knowledge of DBMS capabilities when Hibernate **generates SQL** from HQL, Criteria, entity persistence, and other ORM operations. With native SQL, however, the author controls most of the SQL text directly.

Native PostgreSQL example:

```sql
SELECT id, payload ->> 'customerId' AS customer_id
FROM event_log
WHERE payload @> CAST(:filter AS jsonb);
```

Merely switching the `Dialect` setting to MySQL will not make Hibernate convert JSONB `->>` or `@>` operators into equivalent MySQL expressions.

When changing DBMSs:

- HQL queries can be translated to suitable SQL via the `Dialect`.
- Vendor-specific native SQL must be replaced or given a dedicated variant.
- Semantics must still be re-verified, because identical SQL syntax does not guarantee identical results or performance.

Using vendor-specific SQL is not inherently wrong. The key is isolating that dependency in a repository/adapter and testing every supported DBMS.

## 5. Comparing Common SQL Constructs

| Need | Common in PostgreSQL | Common in MySQL | Key Checks |
|---|---|---|---|
| Pagination | `LIMIT ... OFFSET ...` | `LIMIT ... OFFSET ...` | Other DBMSs use different syntax |
| Upsert | `ON CONFLICT ... DO UPDATE` | `ON DUPLICATE KEY UPDATE` | Conflict key choice and affected count |
| Returning rows after DML | `RETURNING` | Not same level of support/syntax | API used to receive result set |
| JSON | `jsonb` and dedicated operators | JSON functions and distinct return types | Indexes, casts, and null handling |
| Locking | `FOR UPDATE` | `FOR UPDATE` | Gap/row locks and isolation |
| Generated IDs | identity/sequence | auto-increment | Generators and returned keys |
| Date arithmetic | Intervals/dedicated operators | Dedicated date functions | Timezones and precision |

These are directional examples; exact support depends on version. Oracle and SQL Server have their own pagination, casting, upsert, and locking syntax. Never assemble a “generic SQL” query ignoring the target DBMS.

## 6. Prefer Standard SQL, While Accepting Intentional Vendor-Specificity

A simple query:

```sql
SELECT id, order_number
FROM orders
WHERE status = :status
ORDER BY created_at DESC, id DESC;
```

can be easier to maintain than one using proprietary features unnecessarily.

Conversely, if a system uses PostgreSQL JSONB indexes for large datasets, native JSONB can be the right choice. In that case:

1. Explicitly document that only tested PostgreSQL versions are supported.
2. Isolate vendor-specific SQL inside a repository/adapter.
3. Include migrations creating required indexes and extensions.
4. Maintain integration tests running against real PostgreSQL.
5. Capture benchmarks/execution plans when performance drove the choice of native SQL.

Do not sacrifice correctness and performance for hypothetical portability to a database that is never in product scope.

## 7. Physical Naming, Reserved Words, and Schemas

Native SQL uses actual table and column names. Java entity:

```java
@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {
    @Id
    private Long id;

    @Column(name = "order_number")
    private String orderNumber;
}
```

corresponds to native SQL:

```sql
SELECT id, order_number
FROM purchase_orders
WHERE id = :id;
```

Do not write `FROM PurchaseOrder` or `SELECT orderNumber` as in HQL unless physical tables/columns actually bear those names.

Portability pitfalls include:

- Identifiers colliding with reserved keywords like `order`.
- Naming strategies converting camelCase into snake_case.
- Different default schemas across environments.
- Case sensitivity/quoted identifier behavior differing by DBMS.
- Per-tenant schemas or table prefixes.

Identifier quoting syntax also varies across DBMSs. For easier portability, prefer simple, clear physical names that avoid reserved keywords. When a schema uses quoted names, create and reference exact casing per the target DBMS.

**Parameters cannot replace table names, column names, or schemas.** Choose dynamic identifiers only through an application-defined whitelist.

## 8. Java Types, SQL Types, and JDBC Types

Identically structured SQL:

```sql
SELECT id, total_amount, active, created_at
FROM invoices
WHERE id = :id;
```

can differ in how drivers return columns:

- `DECIMAL/NUMERIC` should normally map to `BigDecimal`; never use `double` for money.
- `BOOLEAN` may be a true boolean type or numeric in another DBMS/schema.
- `UUID` may be native, string, or binary.
- `TIMESTAMP` may or may not include a timezone.
- `BIGINT` can appear as different numeric classes in scalar results depending on driver.

HQL knows property mappings. For native scalar queries, Hibernate may rely on JDBC metadata to infer types. Do not cast results without verifying the contract.

### 8.1. Decimal

```sql
CREATE TABLE invoices (
    id BIGINT PRIMARY KEY,
    total_amount DECIMAL(19, 2) NOT NULL
);
```

Read money as `BigDecimal`, verifying scale/rounding on writes and aggregates. With:

```sql
SELECT SUM(total_amount)
FROM invoices
WHERE customer_id = :customerId;
```

the aggregate can return `NULL` when no rows match. Drivers and databases can also change aggregate precision/types.

### 8.2. UUID

```java
query.setParameter("id", documentId);
```

When `documentId` is a `UUID`, JDBC binding depends on column type and provider. PostgreSQL native `uuid` may need compatible typing/casts; MySQL storing binary or varchar binds differently. Test both DDL and Java type conversions.

## 9. Timestamps, Timezones, and Time Boundaries

Distinguish clearly:

| Java Type | Primary Meaning |
|---|---|
| `LocalDate` | Date without time |
| `LocalDateTime` | Local date and time without offset |
| `Instant` | Point on the UTC timeline |
| `OffsetDateTime` | Date and time with an offset |

Example querying data within a month:

```sql
SELECT id
FROM orders
WHERE created_at >= :fromTime
  AND created_at < :toTime;
```

Java:

```java
Instant from = Instant.parse("2026-11-01T00:00:00Z");
Instant to = Instant.parse("2026-12-01T00:00:00Z");

var query = entityManager.createNativeQuery("""
    SELECT id FROM orders
    WHERE created_at >= :fromTime
      AND created_at < :toTime
    """);
query.setParameter("fromTime", from);
query.setParameter("toTime", to);
```

These are Hibernate named native parameters; if JPA portability is required, follow positional parameter APIs/provider rules. Use half-open intervals `[from, to)` to avoid computing `23:59:59.999` incorrectly across differing DB precisions.

Test timezones of JDBC connections, the JVM, the DB server, column types, and daylight-saving transitions if supporting multiple timezones. Never assume `TIMESTAMP WITHOUT TIME ZONE` inherently carries UTC semantics.

## 10. Unicode, Collation, and NULL Sorting

Native query:

```sql
SELECT id, full_name
FROM customers
WHERE full_name = :name
ORDER BY full_name;
```

is compared by the DBMS according to collation. Two DBMSs or differently configured databases may:

- Be case-sensitive or case-insensitive.
- Handle Vietnamese diacritics differently.
- Sort Unicode characters differently.
- Handle normalization and special characters differently.

When an API needs deterministic pagination, add ID as a tie-breaker:

```sql
ORDER BY full_name ASC, id ASC
```

`NULL` sorting defaults also differ. Some DBMSs support `NULLS LAST`; for a more portable expression:

```sql
ORDER BY
    CASE WHEN completed_at IS NULL THEN 1 ELSE 0 END,
    completed_at DESC,
    id DESC;
```

`CASE` makes semantics explicit, though it can affect index usage. Test both the SQL and execution plan on the target DB.

## 11. Pagination: Syntax and Consistency

Some DBMSs support:

```sql
SELECT id, created_at
FROM orders
WHERE status = :status
ORDER BY created_at DESC, id DESC
LIMIT :pageSize OFFSET :offset;
```

However, not every DBMS accepts the same `LIMIT/OFFSET` syntax. You can let Hibernate/JPA apply `setFirstResult()`/`setMaxResults()` for native selects where supported, or write per-DBMS SQL variants.

Beyond syntax, offset pagination over changing data can produce duplicate or skipped rows across pages. For large datasets, keyset pagination works well when a deterministic sort key exists:

```sql
SELECT id, created_at
FROM orders
WHERE status = :status
  AND (
      created_at < :cursorTime
      OR (created_at = :cursorTime AND id < :cursorId)
  )
ORDER BY created_at DESC, id DESC;
```

Applications must cap page size, validate cursors, and test rows sharing identical timestamps.

## 12. Vendor Features: JSON, Upsert, RETURNING

### 12.1. PostgreSQL Upsert

```sql
INSERT INTO daily_metrics (metric_date, metric_key, metric_value)
VALUES (:metricDate, :metricKey, :metricValue)
ON CONFLICT (metric_date, metric_key)
DO UPDATE SET metric_value = EXCLUDED.metric_value;
```

MySQL has different upsert syntax; constraint semantics and affected counts can also differ. Hibernate does not automatically translate native `ON CONFLICT`.

### 12.2. RETURNING

```sql
INSERT INTO orders (order_number, total_amount)
VALUES (:number, :total)
RETURNING id;
```

This is a PostgreSQL pattern. `RETURNING` support and how result sets are retrieved from DML depend on the DBMS and Hibernate/JDBC APIs. Never call `executeUpdate()` expecting to capture a returned result set without verifying the API contract.

### 12.3. JSONB

```sql
SELECT id
FROM event_log
WHERE payload @> CAST(:filterJson AS jsonb);
```

`filterJson` must still be bound as a parameter and the JSONB type must align. Some drivers/Hibernate mappings require explicit JDBC typing; plain string binding may not auto-convert to JSONB. Test the SQL and type against real PostgreSQL.

### 12.4. CTEs, Window Functions, and Recursion

Many DBMSs support window functions and CTEs, yet differ on SQL grammar, materialization, recursion depth, and null/collation semantics. Test both outputs and execution plans; keyword portability does not guarantee performance portability.

## 13. SQL Injection: Caused by Turning Data into Syntax

Unsafe code:

```java
String sql = "SELECT id FROM orders WHERE order_number = '"
        + orderNumber + "'";

List<?> rows = entityManager
        .createNativeQuery(sql)
        .getResultList();
```

When input contains quotes and SQL keywords, it can alter the condition structure. A string like:

```text
' OR '1'='1
```

can turn the query into a different predicate when concatenated directly. Do not try to fix this by manually stripping a few quotes. The foundational solution is prepared/bound parameters.

## 14. Binding Parameters Properly in Hibernate/JPA

Hibernate native queries support named parameters:

```java
String sql = """
    SELECT id
    FROM orders
    WHERE order_number = :orderNumber
    """;

List<?> rows = entityManager
    .createNativeQuery(sql)
    .setParameter("orderNumber", orderNumber)
    .getResultList();
```

The parameter is passed as data to JDBC/the DBMS, never spliced into SQL text. SQL-like characters in the input remain comparison data.

**JPA Portability:** Jakarta Persistence does not guarantee named parameters for all native queries/providers; Hibernate supports them, while portable code should use positional parameters matching the API.

```java
List<?> rows = entityManager.createNativeQuery("""
    SELECT id FROM orders
    WHERE order_number = ?1
    """)
    .setParameter(1, orderNumber)
    .getResultList();
```

Follow the exact placeholder numbering supported by your JPA/Hibernate version. In direct JDBC, `PreparedStatement` normally uses unnumbered `?` placeholders in SQL and 1-based setter indices.

```java
try (PreparedStatement ps = connection.prepareStatement(
        "SELECT id FROM orders WHERE order_number = ?")) {
    ps.setString(1, orderNumber);
    try (ResultSet rs = ps.executeQuery()) {
        // Read results.
    }
}
```

Key consequence: input containing quotes, slashes, keywords, or Unicode is still transmitted safely as a value. Binding does not remove the need for business validation, yet it cleanly separates **SQL structure** from **data values**.

## 15. Parameters Protect Values, Not Dynamic Identifiers

You cannot bind table/column names, sort directions, or arbitrary WHERE fragments as value parameters.

Wrong example:

```java
String sql = "SELECT id FROM orders ORDER BY " + sortBy;
```

Putting `sortBy` into `ORDER BY :sortBy` also fails to select a column: a parameter is a value, not a SQL identifier.

The solution is whitelisting fixed fragments:

```java
private static final Map<String, String> SORT_COLUMNS = Map.of(
        "createdAt", "o.created_at",
        "total", "o.total_amount",
        "id", "o.id");

static String orderBy(String userKey, boolean descending) {
    String column = SORT_COLUMNS.get(userKey);
    if (column == null) {
        throw new IllegalArgumentException("Unsupported sort key");
    }
    return column + (descending ? " DESC" : " ASC");
}
```

Here user input merely chooses one of the developer-defined fragments. Never accept raw SQL from requests. When stable ordering is required, add an appropriate ID tie-breaker (avoiding duplicate ORDER BY columns if ID is already chosen).

Likewise, if an API allows selecting a report table or schema name, the mapping must live server-side via a validated whitelist/configuration. Never splice a tenant schema directly from a request body.

## 16. `LIKE`: Injection and Wildcards Are Separate Concerns

Parameter binding does not escape the wildcard meaning of `%` and `_` in `LIKE`.

```sql
SELECT id, customer_name
FROM customers
WHERE customer_name LIKE :pattern;
```

If `pattern = "%"`, the query may match huge numbers of rows. That is wildcard semantics, not SQL injection.

To search literally for substrings containing the keyword:

```java
static String escapeLike(String input) {
    return input
        .replace("!", "!!")
        .replace("%", "!%")
        .replace("_", "!_");
}

String pattern = "%" + escapeLike(keyword) + "%";

List<?> rows = entityManager.createNativeQuery("""
    SELECT id, customer_name
    FROM customers
    WHERE customer_name LIKE :pattern ESCAPE '!'
    """)
    .setParameter("pattern", pattern)
    .getResultList();
```

The escape character `!` is declared explicitly; escape `!` itself before escaping wildcards. Test `ESCAPE` and collation on the target DBMS. If a product intentionally lets users enter wildcards, that is a different contract; bound pattern length and inspect execution plans, as leading wildcards often prevent normal index seeks.

## 17. `IN`, Parameter Lists, and Empty Sets

Query with an ID set:

```sql
SELECT id, order_number
FROM orders
WHERE id IN (:ids);
```

Never concatenate raw lists:

```java
String sql = "SELECT id FROM orders WHERE id IN (" + rawIds + ")";
```

With Hibernate `NativeQuery`, you can use the collection-binding API:

```java
import org.hibernate.query.NativeQuery;

NativeQuery<?> query = entityManager.createNativeQuery("""
    SELECT id, order_number
    FROM orders
    WHERE id IN (:ids)
    """).unwrap(NativeQuery.class);

query.setParameterList("ids", List.of(10L, 20L, 30L));
List<?> rows = query.getResultList();
```

This is a Hibernate feature, not portable list binding across all JPA providers/JDBC drivers. An alternative is generating the right number of placeholders from a **validated element count** and binding each value individually, never concatenating values as raw SQL.

### 17.1. Empty Lists

```sql
WHERE id IN ()
```

is non-portable and usually a syntax error. If business logic defines “IN empty set” as no matches, return `List.of()` before querying:

```java
if (ids.isEmpty()) {
    return List.of();
}
```

For `NOT IN`, an empty list has the opposite semantics and needs explicit handling.

### 17.2. `NULL` in `NOT IN`

If a list or right-hand subquery contains `NULL`, `NOT IN` can evaluate to UNKNOWN instead of TRUE. In anti-join queries, `NOT EXISTS` is usually easier to reason about. Filter out `NULL`s if that matches required semantics.

### 17.3. Very Large Lists

DBMSs/drivers limit bind parameter counts and SQL length. Lists of thousands of IDs may belong in staging tables, chunks, database arrays, or table-valued parameters (depending on DBMS); never assume huge lists work cleanly with high performance.

## 18. Multi-Tenancy: Proper Binding Can Still Leak Data

The query:

```sql
SELECT id, total_amount
FROM invoices
WHERE id = :invoiceId;
```

can resist SQL injection yet leak another tenant's invoice if access relies only on a client-supplied ID.

Instead:

```sql
SELECT id, total_amount
FROM invoices
WHERE tenant_id = :tenantId
  AND id = :invoiceId;
```

`tenantId` must come from a trusted authentication/security context, never verbatim from the request body. When using database Row-Level Security (RLS), test how session context is set and reset when connections return to the pool.

When each tenant has its own schema, never bind schema names as values; use server-controlled tenant-to-schema mapping and properly configured Hibernate/connection-provider multi-tenancy.

Beyond parameter binding:

- Enforce least privilege on the DB user.
- Never grant broad DDL privileges to read/report connections.
- Select only needed columns; avoid returning unnecessary sensitive data.
- Enforce authorization on SELECT, UPDATE, and DELETE alike.
- Audit sensitive mutations.

## 19. Native Query Result Mapping Also Needs Portability

JPA allows:

```java
List<?> ids = entityManager.createNativeQuery("""
    SELECT id FROM orders WHERE status = :status
    """)
    .setParameter("status", status)
    .getResultList();
```

For scalar queries, Java types can depend on driver metadata. Never assume `id` is always `Long`; reading via `Number` or explicit mapping may be necessary.

### 19.1. Entity Mapping

```java
List<Order> orders = entityManager.createNativeQuery("""
    SELECT o.*
    FROM orders o
    WHERE o.status = :status
    """, Order.class)
    .setParameter("status", status)
    .getResultList();
```

The result set must include all columns Hibernate needs to hydrate the entity: ID, required mapped attributes, discriminators, and related columns for complex mappings. A native query selecting only two scalar fields will not hydrate a complete entity.

### 19.2. DTOs via `SqlResultSetMapping`

JPA supports `@SqlResultSetMapping` and `@ConstructorResult`:

```java
public record OrderBrief(Long id, String orderNumber) {}

@SqlResultSetMapping(
    name = "OrderBriefMapping",
    classes = @ConstructorResult(
        targetClass = OrderBrief.class,
        columns = {
            @ColumnResult(name = "id", type = Long.class),
            @ColumnResult(name = "order_number", type = String.class)
        }
    )
)
@Entity
public class Order {
    @Id
    private Long id;
    // Other properties...
}
```

```java
List<?> rows = entityManager.createNativeQuery("""
    SELECT o.id AS id,
           o.order_number AS order_number
    FROM orders o
    WHERE o.status = :status
    """, "OrderBriefMapping")
    .setParameter("status", status)
    .getResultList();
```

Mappings must be properly registered, aliases must match the result set, and constructor types must align with JDBC conversions. If a driver returns unexpected timestamp or numeric types, adjust the mapping deliberately.

### 19.3. `Object[]` Is Not Type-Safe

```java
for (Object value : rows) {
    Object[] columns = (Object[]) value;
    Long id = ((Number) columns[0]).longValue();
    String orderNumber = (String) columns[1];
}
```

This snippet is safe only for a verified result shape. A single-column query can return a scalar instead of `Object[]`, and types may change across DBMSs/drivers. Prefer DTOs/explicit mappings for important queries.

## 20. Native Mutations and Stale Persistence Context

Native UPDATE/DELETE executes directly against the database:

```java
Order order = entityManager.find(Order.class, orderId);

entityManager.createNativeQuery("""
    UPDATE orders
    SET status = :newStatus
    WHERE id = :id
    """)
    .setParameter("newStatus", "CANCELLED")
    .setParameter("id", orderId)
    .executeUpdate();

// order.getStatus() may still return the pre-update value.
```

Hibernate does not automatically sync fields on managed instances after native SQL. One handling pattern:

```java
entityManager.flush();

int changed = entityManager.createNativeQuery("""
    UPDATE orders SET status = :status
    WHERE id = :id
    """)
    .setParameter("status", "CANCELLED")
    .setParameter("id", orderId)
    .executeUpdate();

entityManager.refresh(order);
```

- Flush beforehand if pending changes must be written.
- Refresh specific managed entities still in use.
- Clear the persistence context if the mutation affects many entities and work proceeds with fresh state.
- Clear/refresh can discard unflushed changes, so keep transaction boundaries clean.

Native SQL can also affect second-level/query caches. Hibernate `NativeQuery` offers synchronized query spaces:

```java
import org.hibernate.query.NativeQuery;

NativeQuery<?> query = entityManager.createNativeQuery("""
    UPDATE orders SET status = :status
    WHERE id = :id
    """).unwrap(NativeQuery.class);

query.addSynchronizedEntityClass(Order.class);
query.setParameter("status", "CANCELLED");
query.setParameter("id", orderId);
int affected = query.executeUpdate();
```

Query-space info helps Hibernate manage synchronization/caching per mapping. It **does not** automatically refresh stale managed entities in the first-level cache. Test behavior against your exact Hibernate version and cache provider.

## 21. Native SQL and Lifecycle/Cascades

A native UPDATE or DELETE is not equivalent to loading an entity and invoking domain methods, `EntityManager.remove()`, or dirty checking.

| Mechanism | Managed Entity Operations | Native Bulk SQL |
|---|---|---|
| Java entity callbacks | Run per lifecycle | Do not run per entity |
| JPA cascade / orphan removal | Follow mappings | Do not traverse object graph |
| Bean Validation lifecycle | Per configuration | Do not run per entity |
| Database FK/CHECK/triggers | Enforced | Enforced |
| Persistence context state | Tracked by ORM | Can become stale |
| Transactions/isolation | Enforced | Enforced |
| DB permissions/RLS | Enforced | Enforced |

When domain events must fire per Order or graphs must cascade-delete via ORM mappings, native mutations may be insufficient. Consider managed entity workflows or dedicated DB audit/outbox designs.

With bulk DELETEs, FK constraints can block deleting parents. Database `ON DELETE CASCADE` deletes child rows without calling JPA callbacks on each child. That is a major difference between database cascades and ORM cascades.

## 22. DBMS-Dependent Transactions and Locking

Example:

```sql
SELECT id, available
FROM inventory_items
WHERE id = :id
FOR UPDATE;
```

Multiple DBMSs recognize `FOR UPDATE`, yet lock scope, wait behavior, gap locks, deadlocks, and isolation semantics differ. Never infer from H2 behavior that concurrency works identically on PostgreSQL or MySQL/InnoDB.

A conditional UPDATE is often helpful:

```sql
UPDATE inventory_items
SET available = available - :quantity
WHERE id = :id
  AND available >= :quantity;
```

The predicate and subtraction run in one statement. The application must still validate positive `quantity`, inspect affected row counts, enforce versioning if needed, and use proper transactions/constraints.

When an invariant spans multiple rows or a predicate, a single row lock will not block every phantom insert. You may need unique constraints, parent-lock protocols, `SERIALIZABLE` isolation, or DBMS-specific predicate/range locking.

## 23. Never Log Sensitive Bind Parameters

When debugging native queries, SQL and bind-parameter logging help greatly. However, parameters can contain:

- Emails, phone numbers, payment info.
- Tokens, session identifiers, personal data.
- Tenant/user identifiers or sensitive business figures.

Enable detailed logging in test environments using synthetic data. In production, use masking and correlation IDs; never print raw secrets or JDBC URLs with credentials. SQL injection protection does not prevent data leaks via logs.

## 24. Why Cannot H2 Replace Target-DBMS Integration Tests?

H2 or SQLite are helpful for testing Java logic and simple cases, but they do not prove vendor-specific native SQL works on PostgreSQL/MySQL/Oracle. Differences include:

- DDL, schemas, indexes, and constraints.
- UUID/JSON/Boolean/timestamp types.
- Collation, `NULL` sorting, and Unicode.
- Row/gap/predicate locking.
- Sequences and identity columns.
- Upsert, `RETURNING`, CTEs, and JSON functions.
- JDBC drivers and query planners.

A test passing in H2 compatibility mode can still fail in production. The **target DBMS** should match the actual engine and major version supported. If production runs PostgreSQL 16, critical integration tests must run on PostgreSQL 16, not merely an “in-memory SQL-compatible database.”

## 25. Layering Native SQL Tests

| Test Layer | Goal | Needs Target DB? |
|---|---|---|
| Unit tests | Whitelists, validation, query-variant selection | Not necessarily |
| Repository integration | SQL parsing, parameter binding, result mapping | Yes |
| Migration integration | DDL/indexes/constraints accuracy | Yes |
| Transaction/concurrency | Lock waits, rollbacks, deadlocks, isolation | Yes, multiple connections |
| Performance smoke | Plans, indexes, representative data | Yes |
| API/end-to-end | Tenants, auth, pagination, retries | Ideally production-like |

Never assert only “does not throw an exception.” Assert returned data, mapped types, post-mutation database state, and behavior on adversarial inputs.

## 26. Running Real PostgreSQL in Testcontainers

JUnit 5 + Spring Boot + Testcontainers example:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@SpringBootTest
class NativeOrderRepositoryIT {

    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("app_test")
            .withUsername("app_test")
            .withPassword("app_test");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired
    NativeOrderRepository repository;

    @Test
    void findByNumberUsesBoundParameter() {
        // Prepare migrations + fixtures before testing.
        // Execute repository query and assert results.
    }
}
```

This is an illustrative skeleton assuming JUnit 5, Spring Boot Test, Testcontainers PostgreSQL/JUnit Jupiter dependencies, and a container runtime. Real tests must set up fixtures and assert outcomes; empty test methods prove nothing.

Avoid uncontrolled `latest` image tags; pin the production DBMS major version. In plain Hibernate projects without Spring Boot, obtain the JDBC URL from the container to build the `SessionFactory`. The goal is matching the **database engine**, not any single test framework.

### 26.1. Using Production Migrations in Tests

```text
Start DB container
        |
        v
Run Flyway/Liquibase migrations
        |
        v
Validate Hibernate mappings
        |
        v
Load fixture rows
        |
        v
Execute native query through repository
        |
        v
Assert result + DB state + constraints
```

If production schemas are managed by migrations, tests should not rely solely on Hibernate `ddl-auto=create` and assume production schema parity. Run real migrations to catch column renames, missing indexes, and constraint errors.

## 27. A Safe Native SQL Repository

Suppose an application needs recent Orders by tenant and status:

```java
@Repository
public class NativeOrderRepository {

    @PersistenceContext
    private EntityManager em;

    public List<OrderBrief> findRecent(
            long tenantId,
            String status,
            int limit) {

        if (limit < 1 || limit > 200) {
            throw new IllegalArgumentException("Invalid limit");
        }

        List<?> raw = em.createNativeQuery("""
            SELECT o.id, o.order_number
            FROM orders o
            WHERE o.tenant_id = :tenantId
              AND o.status = :status
            ORDER BY o.created_at DESC, o.id DESC
            """)
            .setParameter("tenantId", tenantId)
            .setParameter("status", status)
            .setMaxResults(limit)
            .getResultList();

        return raw.stream()
            .map(value -> {
                Object[] row = (Object[]) value;
                return new OrderBrief(
                    ((Number) row[0]).longValue(),
                    (String) row[1]);
            })
            .toList();
    }
}

public record OrderBrief(long id, String orderNumber) {}
```

This snippet assumes Java 17+, Hibernate as JPA provider, and a matching schema. Controls applied:

- `tenantId` must come from a trusted context, never arbitrarily from the client.
- `status` is bound.
- `limit` is validated and enforced via API.
- `ORDER BY` has a tie-breaker.
- No entity graphs/proxies leak to the API.
- Column types and result shapes must still be confirmed by integration tests.

For complex mappings, use `@SqlResultSetMapping` or a DTO mapper with explicit type conversion instead of scattered manual casts.

## 28. Mandatory Edge Cases to Test

A thorough suite should verify:

| Case | What to Prove |
|---|---|
| Strings with single quotes | Query syntax is unbroken |
| Input containing SQL-like text | Treated purely as data; predicates unaltered |
| Wildcards `%` and `_` in `LIKE` | Escaped properly for literal searches |
| Vietnamese Unicode | Accurate encoding and collation |
| Empty `IN` list | No invalid SQL generated |
| `NOT IN` with `NULL` | Matches required semantics |
| `NULL` sorting | Matches expected order |
| Timestamps at day boundaries | No timezone or precision skew |
| Rows with identical sort keys | Stable pagination |
| Cross-tenant IDs | Zero cross-tenant leakage |
| Sort key outside whitelist | Rejected |
| Unique/FK violations | Transaction rolls back and error maps properly |
| Alternate JDBC result types | Mapping avoids unexpected `ClassCastException` |

Example injection-safe equality test:

```java
@Test
void sqlLookingOrderNumberIsOnlyData() {
    String unusualNumber = "' OR '1'='1";

    // Seed fixture Order with exact order_number unusualNumber,
    // plus other Orders that must not match.
    List<OrderBrief> result =
        repository.findByNumber(tenantId, unusualNumber);

    assertThat(result)
        .extracting(OrderBrief::orderNumber)
        .containsExactly(unusualNumber);
}
```

This is an illustrative test assuming `findByNumber` and seeded fixtures. Assertions must verify that adversarial input does not return extra rows beyond the filter.

## 29. Testing Transactions and Concurrency

To test locking, use at least two independent transactions/connections:

```text
Initial: inventory.available = 1

Transaction A                 Transaction B
-------------                 -------------
BEGIN                         BEGIN
UPDATE available = available-1
WHERE available >= 1
                              UPDATE available = available-1
                              WHERE available >= 1
COMMIT                        waits/re-evaluates condition
                              affected rows = 0
                              COMMIT/ROLLBACK

Expected: inventory.available = 0
          never negative
```

Tests must coordinate two threads/transactions deliberately and assert final DB state. Key scenarios:

- Two transactions updating the same row.
- `SELECT FOR UPDATE`, lock waits, and timeouts.
- Deadlocks when locking multiple rows in reverse order.
- Serialization failures under `SERIALIZABLE` isolation.
- Concurrent insert races hitting unique constraints.
- Phantom rows during non-existence checks.

Never extrapolate concurrency from H2 to PostgreSQL or MySQL. Test the target DBMS with matching isolation, indexes, and connection settings.

## 30. Integrating Query Tests with Migrations

Native SQL depends on physical table and column names. If a migration renames:

```sql
ALTER TABLE orders
RENAME COLUMN order_number TO external_number;
```

HQL can adapt via entity mapping changes, whereas stale native queries referencing `order_number` will fail at runtime. Therefore:

1. Run migrations on an empty database.
2. Run native repository integration tests right after migrations.
3. If supporting upgrades from older schemas, test upgrade paths with existing data.
4. Review indexes/constraints accompanying modified queries.
5. Test with the real application DB user privileges; running tests as a superuser can hide permission bugs.

If migration rollbacks exist, verify both schema and data rollback safety too.

## 31. Testing Exact Target Database Versions and Configurations

Describing an environment simply as “PostgreSQL” leaves out critical details:

- Major version.
- Enabled extensions.
- Collation/locale.
- Server/session timezone.
- JDBC driver and Hibernate versions.
- Migration version.
- Isolation and connection-pool settings.

If production performs a rolling upgrade between major versions, test both versions during the transition window.

Example matrix:

| Environment | DBMS | Goal |
|---|---|---|
| Local | Container matching DBMS | Fast debugging |
| CI integration | Production major version | Verify SQL/mappings |
| CI compatibility | Committed supported versions | Catch version differences |
| Staging | Production-like config, extensions, migrations | Validate deployment |
| Production | Real DBMS | Monitor plans, locks, and errors |

If a product supports only one DBMS, state that explicitly rather than faking portability. Deep testing on the real DBMS beats unverified claims of broad compatibility.

## 32. Checking Performance with Query Plans

Testcontainers with 20 rows proves syntax and result mapping, not performance on 20 million rows.

Example:

```sql
SELECT id, order_number
FROM orders
WHERE tenant_id = :tenantId
  AND created_at >= :fromTime
ORDER BY created_at DESC, id DESC;
```

Candidate index:

```sql
CREATE INDEX idx_orders_tenant_created_id
ON orders (tenant_id, created_at DESC, id DESC);
```

Effectiveness depends on data distribution, selectivity, statistics, and the DBMS optimizer. Use `EXPLAIN`/execution plans to inspect scans, sorts, joins, estimated vs. actual rows, and index usage. `EXPLAIN ANALYZE` normally **executes the query**; on mutations it modifies data, so run it only inside controlled test environments/transactions.

Also watch lock waits, replication lag, memory usage, and network round trips. Optimize queries **within their full use-case context**, not based on a single isolated run.

## 33. Common Mistakes

| Symptom | Cause | Resolution |
|---|---|---|
| Query passes PostgreSQL, fails MySQL | Vendor JSONB, casts, upsert, or syntax | Isolate DBMS-specific queries or use HQL |
| Shifted timestamps | Different timezone/precision/JDBC type | Define timestamp contract and test boundaries |
| Unicode search discrepancies | Different collation and normalization | Configure/test collation |
| Pagination duplicates/skips rows | Missing sort tie-breaker | Add ID or stable unique key |
| `ClassCastException` reading scalars | Different JDBC result type | Explicit result mapping/conversion |
| Native named parameter not portable | Non-Hibernate provider | Use positional parameters or adapter |
| SQL injection | Concatenating raw input into SQL | Bind all values |
| `ORDER BY` injection | Unvalidated dynamic identifier | Whitelist |
| `LIKE` returns too many rows | `%`/`_` interpreted as wildcards | Escape per business contract |
| `IN ()` SQL error | Empty parameter list | Handle empty lists upfront |
| `NOT IN` returns wrong rows | `NULL` present in set | Use `NOT EXISTS` or filter `NULL`s |
| Cross-tenant data leak | Missing tenant/authorization predicate | Server-bound tenant context, RLS |
| Entity retains stale state | Native DML did not sync persistence context | Flush, `refresh`/`clear` |
| FK violation on DELETE | Dependent rows remain | Adjust deletion flow/constraints |
| Stale query cache | Missing query-space synchronization | Declare query spaces/evict properly |
| H2 tests pass, production fails | Engine differences | Test against target database |
| Very slow query on real data | Different indexes/plans | Run `EXPLAIN` with representative data |
| Parameters leaked in logs | Bind logging enabled with secrets | Mask or disable in production |

## 34. Architecture for Keeping Native SQL Maintainable

Confine native SQL inside repositories or infrastructure adapters:

```text
API / Controller
       |
       v
Application Service
  - business validation
  - tenant + authorization context
  - transaction
       |
       v
Native SQL Repository
  - fixed SQL templates
  - bound parameters
  - whitelist SQL fragments
  - typed result mapping
       |
       v
Hibernate / JDBC / DBMS
```

If multiple DBMSs must be supported, isolate database-specific variants in one place:

```java
interface OrderSearchSql {
    String selectRecentOrders();
}

final class PostgreSqlOrderSearchSql implements OrderSearchSql {
    @Override
    public String selectRecentOrders() {
        return """
            SELECT id, order_number
            FROM orders
            WHERE tenant_id = :tenantId
            ORDER BY created_at DESC, id DESC
            """;
    }
}
```

Do not add heavy abstractions for a single simple query if the product only ever supports one DBMS. The goal is making DBMS dependencies visible and covered by contract tests.

## 35. Step-by-Step Workflow for Deploying a Safe Native Query

**Step 1 — Identify the target DBMS.** Record engine, major version, driver, Dialect, timezone, collation, and extensions.

**Step 2 — Separate portable SQL from vendor-specific parts.** Prefer HQL if expressive enough; if native-specific, isolate variants.

**Step 3 — Verify schema and mappings.** Table names, columns, constraints, indexes, and JDBC types must match migrations.

**Step 4 — Bind values.** Never concatenate input into SQL. Follow the right placeholder convention for Hibernate/JPA/JDBC.

**Step 5 — Control dynamic syntax.** Identifiers, sort keys, directions, and schemas must come from server-side whitelists/configs.

**Step 6 — Handle edge cases.** `LIKE` wildcards, empty `IN`, `NOT IN NULL`, timezone boundaries, Unicode, and deterministic pagination order.

**Step 7 — Enforce authorization.** Take tenant ID from a trusted context; enforce DB privileges and RLS where used.

**Step 8 — Define mappings and transactions.** Use exact DTO/entity mappings; handle flush/clear/refresh after native DML when needed.

**Step 9 — Test on the target DBMS.** Run real migrations, seeded fixtures, injection-safe tests, concurrency tests, and result-type checks.

**Step 10 — Evaluate performance and operations.** Inspect `EXPLAIN`, indexes, metrics, safe logging, and upgrade compatibility across DBMS versions.

## 36. Decision Flow

```text
               Need to execute persistence query
                             |
                             v
                    Is HQL/JPQL sufficient?
                       /           \
                     YES            NO
                      |              |
                      v              v
                  Prefer HQL     Native SQL
                                     |
                                     v
                         Uses vendor-specific syntax?
                              /           \
                            NO            YES
                             |             |
                             v             v
                      Standard SQL   DBMS adapter/variant
                             \             /
                              \           /
                               v         v
                         Bound parameters
                         Whitelisted identifiers
                         Tenant/authorization
                                   |
                                   v
                         Result mapping, transactions
                         Persistence context/cache
                                   |
                                   v
                         Integration tests on target
                         DBMS and version
                                   |
                                   v
                         EXPLAIN, rollout, monitoring
```

## 37. Summary

Native SQL in Hibernate unlocks database-specific features and fine-grained query control, but does not automatically carry HQL's portability. Syntax, SQL/JDBC types, timezones, collation, schemas, locks, isolation, and optimizers can all vary across databases. Document supported DBMS/versions explicitly, use standard SQL where suitable, and isolate vendor-specific code.

Parameter safety starts with **never concatenating input into SQL syntax**. Bind values with parameters; handle `IN` lists, `LIKE` wildcards, and dynamic identifiers according to exact semantics. Column names, table names, sort directions, and schemas cannot be bound as data; use server-side whitelists. Enforce tenant and authorization checks too, because prepared statements do not block unauthorized cross-tenant reads.

To trust native queries, test against the real target database engine/version, run real schema migrations, and assert edge cases for `NULL`, Unicode, timestamps, mappings, concurrency, and constraints. H2 helps unit tests, yet never replaces PostgreSQL/MySQL/Oracle integration tests. For critical queries, verify execution plans against representative data.

**Good native SQL must be accurate on the real database, safe against all inputs, and explicit about its DBMS dependencies.** When all three layers are verified, raw SQL becomes a reliable, long-term maintainable persistence tool.

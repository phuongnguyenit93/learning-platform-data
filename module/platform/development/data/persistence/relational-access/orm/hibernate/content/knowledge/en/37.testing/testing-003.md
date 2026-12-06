# Limitations of Replacing the Target DBMS with an In-Memory Database When Testing Hibernate ORM

## 1. Tests Pass on H2 Yet Production Fails Immediately on Deploy

A Spring Boot project uses Hibernate ORM and PostgreSQL. To make tests run fast, the development team configures in-memory H2:

~~~yaml
spring:
  datasource:
    url: jdbc:h2:mem:testdb;DB_CLOSE_DELAY=-1
    driver-class-name: org.h2.Driver
    username: sa
    password:
  jpa:
    hibernate:
      ddl-auto: create-drop
~~~

Repository tests all pass. However, upon deploying to PostgreSQL, a migration fails because of a partial index; a native query using PostgreSQL syntax fails to run; a timestamp column with timezone reads differently than expected; and a constraint that H2 does not emulate like production allows invalid data.

This is not necessarily a Hibernate bug. H2 and PostgreSQL are **two different database management systems**, with separate parsers, dialects, data types, transaction behaviors, locking, constraint implementations, and optimizers.

An in-memory database is very useful for fast testing of persistence logic. Yet if used as a complete substitute for the production database, tests may prove a condition on H2 without proving the corresponding behavior on the target DBMS.

This lesson belongs to the **Testing** chapter, focusing on the question:

> When can H2/HSQLDB/SQLite be used to test Hibernate, what differences can skew test results, and when must integration tests run against the actual production database?

### Learning Objectives

After this lesson, you can:

1. Distinguish unit tests, repository slice tests, and integration tests with a real database.
2. Explain why a Hibernate dialect does not make different databases equivalent.
3. Identify differences in DDL, SQL types, JSON, UUID, timestamps, collations, and generated IDs.
4. Understand the limitations of H2 compatibility modes like `MODE=PostgreSQL`.
5. Recognize differences in constraints, indexes, transactions, isolation, locking, and sequences.
6. Understand why testing native queries, migrations, and execution plans requires the target DBMS.
7. Configure Spring Boot so tests use the right database without being replaced by an embedded database.
8. Use Testcontainers with PostgreSQL or the matching production database.
9. Design fast tests and high-fidelity tests following the test pyramid.
10. Avoid shared test data, race conditions, and in-memory database lifecycle pitfalls.
11. Choose which parts need real-database testing based on risk.
12. Structure CI to catch migration/schema/query errors before deployment.

Examples use Java 17+, Spring Boot 3.x, Jakarta Persistence, Hibernate ORM 6.x, Spring Data JPA, H2, and PostgreSQL. Configuration syntax, driver versions, and Testcontainers must match the project's actual dependencies.

## 2. What Problem Does an In-Memory Database Solve?

An in-memory database stores the database in process memory instead of a standalone database server. With H2, for example:

~~~properties
spring.datasource.url=jdbc:h2:mem:orders-test
spring.datasource.driver-class-name=org.h2.Driver
spring.datasource.username=sa
spring.datasource.password=
~~~

Pros:

- Fast startup, no need to install a database server for each developer.
- Tests can create schemas and fixture data in seconds.
- Easy to isolate databases per test suite.
- Suitable for checking basic mappings, repository methods, dirty checking, and simple transaction flows.
- Can run in CI environments without external database services.

Cons:

- Not the same engine as PostgreSQL/MySQL/SQL Server/Oracle.
- May lack support for production SQL extensions, types, or DDL.
- Different optimizer, execution plans, and index behavior.
- Locking, isolation, sequences, and generated values may differ.
- Migrations may pass on H2 yet fail on the target database.
- Some bugs only appear with the production driver, connection pool, or server configuration.

### 2.1. "In-Memory" Does Not Mean "No SQL"

Hibernate still generates SQL and the JDBC driver still executes SQL. H2 has its own parser, type system, optimizer, and transaction engine. Lacking an external database server process does not make it understand all PostgreSQL SQL.

### 2.2. "Testing with Hibernate" Is Not Synonymous with "Testing on the Target Database"

Hibernate generates SQL based on mappings, queries, and dialect; the database receives the SQL and executes it per its own semantics:

~~~text
Entity / JPQL / Criteria
       |
       v
Hibernate ORM + Dialect
       |
       v
SQL + JDBC parameters
       |
       v
Database engine
       |
       v
Rows / locks / constraints / transaction result
~~~

Testing with H2 only verifies the entire path on **H2**. It does not automatically prove PostgreSQL will yield the same result.

## 3. Four Layers of Differences to Distinguish

| Layer | Examples | How can an in-memory DB differ? |
|---|---|---|
| ORM mapping | `@Column`, `@JoinColumn`, `@Version`, fetch strategy | Basic mappings may work, yet generated DDL/types differ |
| SQL dialect | JSON operators, upsert, sequence syntax, pagination | Incompatible parser or functions |
| Database semantics | Isolation, locks, constraints, collations, generated IDs | Same SQL yet different result/exception/timing |
| Operations | Migrations, pools, permissions, extensions, replication | H2 does not simulate server topology/configuration |

A test can be thorough at the mapping layer yet still insufficient at the migration/SQL semantics layer. Therefore, do not label something an "integration test" and assume all production behavior is verified.

### 3.1. Dialect Only Translates SQL, It Does Not Emulate the Engine

Hibernate's `PostgreSQLDialect` can choose suitable sequence syntax, limit/offset, and DDL types. It does not turn H2 into PostgreSQL:

- H2 still parses SQL with the H2 parser.
- H2 still applies H2 transaction/locking rules.
- H2 still uses H2's type system and optimizer.
- PostgreSQL extensions do not magically appear inside H2.

### 3.2. Misconfiguring the Dialect Can Make Tests Even Less Representative

Do not force:

~~~properties
spring.jpa.database-platform=org.hibernate.dialect.PostgreSQLDialect
~~~

when the JDBC URL points to H2 and then conclude PostgreSQL was tested. Forcing the dialect can cause Hibernate to emit PostgreSQL-style SQL that H2 does not support, or DDL that conflicts with what H2 auto-detects. **The dialect and actual database must be configured consistently.**

In typical configurations, Hibernate detects the dialect from JDBC metadata. Only configure the dialect explicitly with a specific reason and after verifying version/provider.

## 4. H2 Compatibility Mode Is Not a Miniature PostgreSQL

H2 has compatibility modes, for example:

~~~properties
spring.datasource.url=jdbc:h2:mem:orders-test;MODE=PostgreSQL
~~~

This mode helps H2 accept or emulate certain PostgreSQL-like syntax/behaviors. It **does not fully implement all PostgreSQL features and semantics**.

### 4.1. What Compatibility Mode Can Help With

- Some common SQL syntax.
- Certain naming/data-type rules.
- Some compatible functions or syntax depending on the H2 version.
- Reducing friction when testing simple repositories.

The exact scope depends on the H2 version and enabled mode.

### 4.2. What Compatibility Mode Does Not Guarantee

- All PostgreSQL operators, extensions, and casts.
- JSONB semantics/indexes.
- Partial indexes and all advanced DDL.
- RLS, role privileges, and PostgreSQL-specific policies.
- Exact PostgreSQL locking, MVCC, and isolation edge cases.
- Query planner and execution plans.
- PL/pgSQL, triggers/functions, and extension-specific types.
- Production-matching error codes, SQLSTATE, and exception timing.

### 4.3. Compatibility Mode Can Mask Bugs Dangerously

A test passing in H2 PostgreSQL mode may merely prove the H2 parser accepts that SQL statement. It does not prove the SQL runs on PostgreSQL or shares the same query plan/locking.

Never use compatibility mode as sole evidence for a migration or production-specific native query.

## 5. H2 In-Memory Databases Have Their Own Lifecycle

An H2 URL:

~~~text
jdbc:h2:mem:orders-test
~~~

typically creates an in-memory database bound to the lifecycle of connections to that database. When the last connection closes, the database may be dropped depending on the URL/configuration.

### 5.1. DB_CLOSE_DELAY=-1

~~~text
jdbc:h2:mem:orders-test;DB_CLOSE_DELAY=-1
~~~

keeps the database alive until JVM shutdown even when no connections remain. This helps when connection pools open/close connections during tests, but also means data/schemas can persist across tests in the same JVM if the same database name is reused.

### 5.2. Shared Database Names Can Contaminate Tests

If every test class uses `orders-test` and the schema is not reset:

- Previous tests leave rows behind.
- Sequences/identities do not reset as fixtures expect.
- Subsequent tests depend on run order.
- Parallel tests overwrite or see each other's data.

Use distinct database names per test context, or actively reset schemas/transactions using a clear strategy.

### 5.3. Parallel Tests

Two tests using the same in-memory database name can share the same database. Even if each test has its own transaction, DDL, commits, or data cleanups can collide.

Do not enable parallel execution without designing isolation for databases, schemas, fixtures, and connection pools.

### 5.4. In-Memory Databases Do Not Automatically Create One Database Per Test Method

Spring TestContext can cache the ApplicationContext/DataSource across test classes. If the URL and context are reused, the database may also be reused. `@Transactional` rollback per test does not automatically roll back non-transactional operations, DDL, or commits made by other code.

## 6. Different DDL and Data Types

Entity:

~~~java
@Entity
@Table(name = "orders")
public class PurchaseOrder {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "total_amount", precision = 19, scale = 2)
    private BigDecimal totalAmount;

    @Column(name = "created_at")
    private Instant createdAt;
}
~~~

Hibernate may generate different DDL per dialect:

- Decimal numeric types.
- Timestamp/date/time.
- Boolean.
- UUID.
- Identity/sequence.
- Binary/text.
- Enum mappings.
- JSON or database-specific types.

An H2 schema auto-generated by Hibernate `create-drop` does not prove real PostgreSQL migrations create the right schema.

### 6.1. ddl-auto=create Can Mask Broken Migrations

If tests always use:

~~~yaml
spring:
  jpa:
    hibernate:
      ddl-auto: create-drop
~~~

Hibernate builds the schema from entity metadata and skips testing whether production migrations can run. A migration missing an index, using a wrong type, or containing invalid syntax goes undetected.

### 6.2. Production Schemas Are Usually Owned by Flyway/Liquibase

In systems with migrations, critical tests should run:

1. A clean database.
2. Migrations from the initial version to current.
3. Hibernate schema validation.
4. Repository/service integration tests.

Hibernate `ddl-auto=validate` only checks part of schema/mapping compatibility; it does not verify all indexes, triggers, RLS policies, grants, functions, or query plans.

### 6.3. Do Not Let Hibernate Mutate Production Schemas

With migration-managed schemas, tests typically use:

~~~yaml
spring:
  jpa:
    hibernate:
      ddl-auto: validate
~~~

in corresponding integration tests. `update` is not a migration tool with full versioning, review, and rollback.

## 7. SQL Types: Timestamp, Timezone, and Precision

A common bug-inducing difference:

~~~java
private Instant createdAt;
private LocalDateTime scheduledAt;
private OffsetDateTime submittedAt;
~~~

Java time types have different meanings:

- `Instant`: a point on the UTC timeline.
- `LocalDateTime`: date and time without timezone/offset.
- `OffsetDateTime`: date and time with a UTC offset.

PostgreSQL has `timestamp without time zone` and `timestamp with time zone` (`timestamptz`); storage/display and conversions differ from H2.

### 7.1. H2 May Not Expose Timezone Bugs

Tests running under a default UTC JVM timezone may pass. Production running in a different timezone or session timezone may display/convert values differently than expected.

### 7.2. Different Precision

Databases can round/truncate fractional seconds at different precisions. Test:

~~~java
Instant original = Instant.parse(
    "2026-03-01T10:20:30.123456789Z");
~~~

may not read back exact nanoseconds after persist/flush/refresh. Do not assert exact nanosecond equality if database column precision is lower; define the precision contract and normalize expectations.

### 7.3. Test with Explicit Timezones

- Choose one time storage policy, usually UTC/`Instant` for absolute timestamps.
- Configure JVM and JDBC timezones explicitly.
- Test against the production database.
- Verify conversions when querying local-date ranges.
- Never use `LocalDateTime` as a global instant if the business needs timezones.

### 7.4. Date Ranges and DST

H2 and PostgreSQL can differ in casts/date arithmetic or environment timezone rules. Reports by local date must test real timezones, including daylight-saving time if business operates in DST regions.

## 8. Decimal, Numeric, and Rounding

An entity:

~~~java
@Column(precision = 19, scale = 2, nullable = false)
private BigDecimal amount;
~~~

Do not only test:

~~~java
assertEquals(new BigDecimal("10.00"), entity.getAmount());
~~~

also test:

- Maximum values within precision/scale.
- Values exceeding precision.
- Extra decimal places.
- Rounding/truncation.
- SQL arithmetic.
- Casts between NUMERIC and other types.

### 8.1. Comparing BigDecimal

`BigDecimal.equals()` compares scale too; `10.0` and `10.00` are unequal by equals. When business logic compares money amounts, use `compareTo` or normalize scale per contract.

### 8.2. Databases May Reject or Round Differently

H2 may handle certain values differently from PostgreSQL; production NUMERIC precision overflow can cause errors that only surface upon deployment. Use Testcontainers to check real constraints/precision.

### 8.3. Money Is Not Just BigDecimal

If an amount needs a currency, the model must hold the currency code and currency-specific scale/rounding rules. Do not expect a single DECIMAL column to determine decimal places per currency automatically.

## 9. UUID, Identity, and Sequence

Generated ID behavior differs by database/generator.

### 9.1. IDENTITY

~~~java
@Id
@GeneratedValue(strategy = GenerationType.IDENTITY)
private Long id;
~~~

The database generates the ID on INSERT. Hibernate often needs to execute INSERT early to retrieve the generated key, affecting flush timing and JDBC insert batching.

### 9.2. SEQUENCE

~~~java
@Id
@GeneratedValue(strategy = GenerationType.SEQUENCE,
                generator = "order_seq")
@SequenceGenerator(
    name = "order_seq",
    sequenceName = "purchase_order_seq",
    allocationSize = 50
)
private Long id;
~~~

PostgreSQL has sequences; H2 also has sequences, yet allocation/DDL/behavior is not proof for every other database.

### 9.3. ID Gaps Are Normal

Rollbacks, sequence allocation/pooling, and database behavior can leave gaps. Do not test that IDs are always consecutive 1, 2, 3 or reset to a fixed number unless specifically testing a reset mechanism.

### 9.4. UUID Type

PostgreSQL has native `uuid`; H2 has its own type/representation. Native query casts, index sizes, ordering, and driver bindings can differ. If using UUIDs in native SQL, test on PostgreSQL to verify parameter binding and casts.

### 9.5. Assigned IDs and Spring Data isNew

With application-assigned IDs, Spring Data JPA detects new entities via ID/version/Persistable. H2 does not alter `isNew` logic; however, H2-only tests do not prove production generators/migrations work properly. Test assigned IDs separately against real entity metadata and DB constraints.

## 10. Boolean, Enum, and String Semantics

### 10.1. Boolean Representation

One DB stores native BOOLEAN, while another may use BIT/NUMBER or a different mapping. Native SQL and migration tests should not assume every dialect shares the same literal/DDL.

### 10.2. ORDINAL Enums Are Dangerous

~~~java
@Enumerated(EnumType.ORDINAL)
private OrderStatus status;
~~~

ORDINAL stores the enum's position. Adding/reordering enum constants can change data meaning. This is a domain risk independent of H2; testing a real database does not solve it on its own. Usually use STRING or a converter with stable codes per the business contract.

### 10.3. Case Sensitivity and Collation

Databases differ on:

- Case-sensitive/insensitive comparisons.
- Accent sensitivity.
- Unicode normalization.
- Trailing spaces.
- LIKE/ILIKE.
- Sort order.

For example, `where email = 'User@example.com'` can return different results depending on collation/case semantics. H2 passing does not prove production PostgreSQL collation/extensions match.

### 10.4. Unique Emails and Normalization

If business logic wants case-insensitive emails, design explicitly: normalize in the application, create a unique index on `lower(email)`, `citext` (PostgreSQL extension), or an appropriate policy. Test migrations/indexes on the target database.

## 11. JSON, Arrays, Native Enums, and Database Extensions

PostgreSQL has JSON/JSONB, arrays, range types, enums, full-text search, operators, and extensions. H2 does not fully reproduce these features.

### 11.1. JSONB

Native query:

~~~sql
SELECT id
FROM purchase_orders
WHERE metadata ->> 'source' = 'web';
~~~

The `->>` operator is PostgreSQL-specific. H2 mode does not guarantee the same semantics. Test the query on real PostgreSQL.

### 11.2. JSON Containment and Indexes

~~~sql
SELECT *
FROM purchase_orders
WHERE metadata @> '{"channel":"web"}'::jsonb;
~~~

`@>`, `::jsonb` casts, and GIN indexes are PostgreSQL features. H2 tests do not verify those queries or indexes.

### 11.3. PostgreSQL Arrays

~~~sql
SELECT *
FROM product_catalog
WHERE tags @> ARRAY['fragile'];
~~~

Type binding, operators, and array indexes require the target database.

### 11.4. Extensions

Features like `pg_trgm`, `PostGIS`, `citext`, `pgcrypto` require extensions installed and migrations running properly. PostgreSQL containers must use an image containing the needed extensions or a controlled custom image.

### 11.5. Domain Mapping Tests Can Still Use H2

If an entity only has portable scalar fields, testing mapper/business behavior on H2 remains useful. However, any test relying on native types/operators/extensions must run on a database supporting that feature.

## 12. Identity, Generated Columns, and Default Values

Production DDL may use:

~~~sql
CREATE TABLE purchase_orders (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_number TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    normalized_code TEXT GENERATED ALWAYS AS
        (upper(btrim(order_number))) STORED
);
~~~

H2 may partially support identity/generated columns, but syntax, restrictions, and JDBC metadata differ.

### 12.1. Database Default Values

If mapped as:

~~~java
@Column(name = "created_at",
        insertable = false,
        updatable = false)
private Instant createdAt;
~~~

Hibernate may omit the column when writing and need generated-value handling/refresh to read the DB default per mapping. Testing on H2 does not guarantee the PostgreSQL driver returns generated values the same way.

### 12.2. Generated Columns

If native queries depend on a generated column, test the migration and generated expression on the target DB. Hibernate schema validation may not fully verify expressions.

### 12.3. Do Not Manually Set IDs in Tests and Conclude Identity Generation Works

An SQL fixture inserting fixed IDs is handy for test data, but does not test the generated identity path. A separate test is needed that creates an ID-less entity, persists/flushes, and verifies an ID is generated and readable.

## 13. Constraints: UNIQUE, FOREIGN KEY, CHECK, and Deferred Checks

H2 and PostgreSQL can differ in constraint details, error timing, and advanced features.

### 13.1. UNIQUE and NULL

UNIQUE semantics with NULL differ across databases and can be adjusted using PostgreSQL `NULLS NOT DISTINCT` on supported versions. If business logic requires uniqueness even for NULL values, test on the target DB and design explicit NOT NULL/partial indexes/constraints.

### 13.2. Partial Unique Indexes

~~~sql
CREATE UNIQUE INDEX uq_active_order
ON purchase_orders(organization_id, order_number)
WHERE deleted_at IS NULL;
~~~

Partial indexes are an important PostgreSQL feature. H2 may not support the exact required syntax/semantics. Test migrations and concurrent insert conflicts with PostgreSQL.

### 13.3. CHECK Constraints

~~~sql
CHECK (total_amount >= 0)
~~~

H2 may enforce simple constraints, yet complex functions/casts/collations/NULL behaviors can differ. Check on the target DB if integrity depends on expressions.

### 13.4. Composite Foreign Keys

~~~sql
FOREIGN KEY (organization_id, customer_id)
REFERENCES customers(organization_id, id)
~~~

This ensures an Order and Customer belong to the same organization. H2 tests only make sense if the schema/engine truly supports the constraint as expected; for production PostgreSQL, have direct tests on PostgreSQL to verify DDL and SQLSTATE.

### 13.5. Deferrable Constraints

PostgreSQL supports certain UNIQUE/FOREIGN KEY constraints being DEFERRABLE, allowing checks at transaction end rather than per statement. H2 does not necessarily emulate this identically. If the application relies on:

~~~sql
SET CONSTRAINTS ALL DEFERRED;
~~~

tests must run on PostgreSQL.

### 13.6. Exception Timing

A constraint violation can be caught on INSERT/UPDATE, at flush, or at commit depending on constraint type/database. A test asserting an exception on the exact `save()` line on H2 may fail on PostgreSQL. Assert the transaction outcome and constraint violation type per contract, avoiding overly specific timing assumptions if the DB allows deferred checks.

## 14. Indexes, Partial Indexes, and Query Plans

H2 has its own optimizer; it does not produce execution plans like PostgreSQL.

### 14.1. A Declared Index May Not Be Used

~~~sql
CREATE INDEX idx_orders_org_status
ON purchase_orders(organization_id, status);
~~~

H2 might pick the index on a small fixture while PostgreSQL picks a sequential scan due to low selectivity or different statistics. The reverse can also happen.

### 14.2. Partial Indexes

~~~sql
CREATE INDEX idx_active_orders
ON purchase_orders(organization_id, created_at DESC)
WHERE deleted_at IS NULL;
~~~

If production queries depend on a partial index, verify:

- The migration creates the index cleanly.
- Query predicates match the index predicate.
- The PostgreSQL planner selects the index with representative data.
- Write overhead/size is acceptable.

### 14.3. EXPLAIN Differs Across Databases

Do not use an H2 execution plan to conclude a PostgreSQL query is fast. On PostgreSQL:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT ...
FROM purchase_orders
WHERE organization_id = 7
  AND deleted_at IS NULL;
~~~

`ANALYZE` executes the query. With DML, be mindful of side effects. Run against an appropriate test database/fixture.

### 14.4. Data Distribution Matters

A test database with 10 rows does not reflect production with 10 million rows and tenant skew. Index/plan tests need fixtures with realistic distributions or a dedicated performance environment.

## 15. Transactions and Isolation Differ

An in-memory database may support transactions, yet not share the same isolation/locking semantics as production.

### 15.1. READ COMMITTED and Snapshots

PostgreSQL READ COMMITTED creates a new snapshot per statement. A transaction running two SELECTs can see different committed data if another transaction commits between the two queries.

Another database may implement snapshots/isolation differently. H2 tests do not suffice to prove PostgreSQL concurrent behavior.

### 15.2. REPEATABLE READ

PostgreSQL REPEATABLE READ has specific MVCC semantics; update conflict/serialization behavior differs from many databases. If a service relies on consistent snapshots, run concurrent tests on the production DB.

### 15.3. SERIALIZABLE

Serializable can abort transactions to prevent anomalies; applications must handle retries. Retry counts and specific SQLSTATEs must be tested on the target engine.

### 15.4. Pessimistic Locks

JPA:

~~~java
@Lock(LockModeType.PESSIMISTIC_WRITE)
@Query("select o from PurchaseOrder o where o.id = :id")
Optional<PurchaseOrder> findForUpdate(@Param("id") Long id);
~~~

Hibernate emits lock SQL per dialect. PostgreSQL has `FOR UPDATE`, `NOWAIT`, `SKIP LOCKED`, and lock modes; behavior when a row does not exist, lock timeouts, and deadlocks differ by database.

### 15.5. Lock Tests Must Use Multiple Connections/Transactions

A single-threaded test with one transaction does not prove pessimistic locking works. Two independent transactions, coordination via latches/barriers, and controlled timeouts running on the target DB are required.

## 16. Optimistic Locking and @Version

~~~java
@Version
private long version;
~~~

Hibernate usually places the version in the UPDATE/DELETE WHERE clause to detect stale state. This is a JPA/Hibernate mechanism, yet SQL, row-count handling, and concurrency timing remain subject to the database/driver.

### 16.1. Basic Test

1. Transactions A and B both load Order version 4.
2. A updates and commits, version becomes 5.
3. B updates and flushes/commits.
4. B receives an optimistic-lock conflict.

### 16.2. Why Is a Real DB Needed?

Tests must verify two transactions truly run concurrently across two connections. In-memory DBs can differ in scheduling, lock behavior, and exception timing; if production is PostgreSQL, include a concurrency integration test with PostgreSQL.

### 16.3. Do Not Only Assert a Specific Exception Class at One Layer

Hibernate may throw `OptimisticLockException` or a provider-specific exception; Spring exception translation may convert it to `ObjectOptimisticLockingFailureException`/`DataAccessException`. Tests should place assertions at the application boundary and verify final row state.

## 17. SQL Functions, Operators, and Syntax

JPQL/HQL is more portable than native SQL, yet still has function/provider-specific extensions. Native SQL depends directly on the database.

### 17.1. PostgreSQL-Specific Syntax

Example:

~~~sql
INSERT INTO reference_codes(code, label)
VALUES (:code, :label)
ON CONFLICT (code)
DO UPDATE SET label = EXCLUDED.label;
~~~

This is a PostgreSQL UPSERT. H2 has MERGE or specific compatibility syntax, but cannot fully replace ON CONFLICT, unique index inference, and concurrency semantics.

### 17.2. JSON Operators

~~~sql
metadata ->> 'channel'
metadata @> '{"channel":"web"}'::jsonb
~~~

require PostgreSQL.

### 17.3. String/Date Functions

`ILIKE`, `date_trunc`, `AT TIME ZONE`, `FILTER (WHERE ...)`, `DISTINCT ON`, window functions, and casts have different semantics/dialects. Some databases support similar functions whose names, null handling, collations, and type coercions differ.

### 17.4. HQL Function Registration

Hibernate can render functions per dialect or function registry. H2 tests may invoke a different function implementation. If the application registers custom SQL functions, check the generated SQL and execute on the production DB.

## 18. Pagination and Ordering Are Not Fully Portable

Hibernate usually translates `setFirstResult`/`setMaxResults` into dialect pagination syntax. However:

- Ordering can differ by collation.
- `NULLS FIRST/LAST` defaults can differ.
- Large offsets have different costs.
- Tie-breaking is unstable if ORDER BY is non-unique.
- Native pagination syntax can be database-specific.

### 18.1. Always Have a Stable Order

~~~sql
ORDER BY created_at DESC, id DESC
~~~

If ordering only by `created_at` and multiple rows share a timestamp, their relative order is not guaranteed. H2 and PostgreSQL may return different orders.

### 18.2. NULL Ordering

If business logic relies on `NULLS LAST/FIRST`, declare it explicitly in the query/appropriate dialect or use a tested portable expression. Do not rely on database defaults.

### 18.3. Keyset Pagination

If using tuple comparison:

~~~sql
WHERE (created_at, id) < (:createdAt, :id)
~~~

verify the target database supports matching semantics/casts. Portable OR-form queries can substitute, yet still require plan/index testing.

## 19. Collation, Case Sensitivity, and Unicode

Testing with:

~~~text
ABC-001
abc-001
Ánh
Anh
é
e + combining accent
~~~

can yield different results between H2 and PostgreSQL depending on collation/locale/extensions.

### 19.1. Case-Insensitive Uniqueness

A case-insensitive business key can be enforced via:

- Application normalization.
- PostgreSQL functional unique index on `lower(...)`.
- The `citext` extension.
- Database-specific collation/case-insensitive types.

If production uses `citext` or a custom collation, H2 cannot verify it.

### 19.2. Unicode Normalization

Two visually identical strings can have different code points. Database collations/normalizations do not always normalize identically. If business keys need a canonical form, normalize before persisting and test with representative Unicode data.

### 19.3. LIKE and Wildcard Escaping

Escaping `%`, `_`, and escape characters in LIKE must be tested under real SQL/dialect rules. Do not assume H2's parser and collation emulate production.

## 20. Stored Procedures, Triggers, and Generated Columns

If production uses:

- Audit triggers.
- Timestamp-updating triggers.
- Stored procedures.
- Pricing functions.
- Generated columns.
- Materialized views.

H2 tests are only helpful if they have an equivalent implementation, which is usually absent.

### 20.1. Trigger Order and Transactions

PostgreSQL triggers have BEFORE/AFTER/INSTEAD OF timing and row/statement-level semantics. Triggers can call functions and write audit tables within the same transaction. A failing trigger can roll back the statement/transaction.

Test on PostgreSQL to verify real triggers; do not swap triggers for Hibernate callbacks when DB triggers are the target.

### 20.2. Hibernate Lifecycle Callbacks Are Not Equivalent to DB Triggers

JPA `@PreUpdate` does not run when native SQL/JDBC writers update directly. DB triggers can apply to any writer with table write permissions. Substituting callbacks in H2 strips tests of the exact property needing verification.

### 20.3. Migrations Must Create Triggers/Functions

Migration tests must confirm functions and triggers exist with proper owners/permissions and execute. `ddl-auto=validate` is insufficient to check all of them.

## 21. Migration Portability: Flyway/Liquibase

A migration:

~~~sql
CREATE INDEX idx_active_orders
ON purchase_orders(organization_id, created_at)
WHERE deleted_at IS NULL;
~~~

may run on PostgreSQL yet fail on H2.

### 21.1. Two Migration Testing Strategies

**Strategy A — Portable migrations:** keep SQL in a common subset, running across multiple DBs. Even then, target DB tests are needed to check real DDL.

**Strategy B — Database-specific migrations:** use dedicated Flyway locations/profiles or Liquibase contexts/labels for PostgreSQL-specific DDL, while testing the exact deployed changelog.

Do not try to fake portable SQL migrations with obscure branching if a feature only exists on the target database.

### 21.2. Testing Databases from a Clean Schema

A good migration test:

1. Initializes an empty database of the exact engine/version.
2. Runs all migrations from the start.
3. Checks schema/constraints/indexes/triggers.
4. Runs Hibernate schema validation.
5. Executes key inserts/queries/updates.
6. Verifies data/constraint behavior.

### 21.3. Testing Upgrades from Old Versions

Production usually does not deploy onto an empty database. Test:

- Schema snapshot from the previous release.
- Representative data containing edge cases.
- Running the upgrade migration.
- Confirming old data remains intact/backfilled.
- Running the new app version against the migrated schema.

### 21.4. Online Migrations and Locks

PostgreSQL `CREATE INDEX CONCURRENTLY` has transaction restrictions; ALTER TABLE has varying lock levels; large backfills can cause WAL/replication lag. H2 does not simulate these operational constraints.

Migration tests on PostgreSQL verify syntax/behavior, while performance/lock impact needs a production-like data environment.

## 22. Hibernate Schema Generation and ddl-auto

### 22.1. create-drop

Suitable for fast mapping tests:

~~~yaml
spring:
  jpa:
    hibernate:
      ddl-auto: create-drop
~~~

However, the schema is freshly generated by Hibernate and does not prove production migrations.

### 22.2. validate

~~~yaml
spring:
  jpa:
    hibernate:
      ddl-auto: validate
~~~

Useful for checking entity mappings partially match the migration-created schema. Does not fully verify indexes, triggers, policies, grants, or stored procedures.

### 22.3. none

In production, the schema may be managed by a migration tool while Hibernate neither creates nor alters the schema. Tests with `none` must ensure migrations ran before `SessionFactory` starts.

### 22.4. Do Not Use create-drop to "Test Migrations"

If Hibernate creates the schema before Flyway, Flyway may see an unexpected baseline or fail to run along the real path. Migration tests should let the migration tool build the schema from scratch, followed by Hibernate validate.

## 23. Spring Boot Tests: @DataJpaTest Can Replace DataSource

Spring Boot `@DataJpaTest` is a JPA slice test. By default configuration, auto-configuration may replace the DataSource with an embedded database if H2/HSQL/Derby is found on the classpath.

Example:

~~~java
@DataJpaTest
class PurchaseOrderRepositoryTest {
    @Autowired
    PurchaseOrderRepository repository;
}
~~~

If the build has an H2 dependency, the test can run on H2 even though application runtime uses PostgreSQL.

### 23.1. Do Not Guess Which Database the Test Uses

Inspect:

- Actual JDBC URL in the test context.
- Driver class.
- Database product/version via JDBC metadata.
- Detected Hibernate dialect.
- Flyway/Liquibase logs.

A `@DataJpaTest` annotation alone does not tell you the final engine if test configuration overrides it.

### 23.2. Do Not Replace the Database When Testing a Real Engine

With supported Spring Boot versions:

~~~java
@DataJpaTest
@AutoConfigureTestDatabase(
    replace = AutoConfigureTestDatabase.Replace.NONE
)
class PurchaseOrderRepositoryTest {
}
~~~

`replace = NONE` tells Boot to preserve the configured DataSource. It **does not automatically create PostgreSQL**; you must supply the DataSource URL/container for the test.

### 23.3. Verify Configuration Per Spring Boot Version

Property/annotation behavior can change across Spring Boot versions. Do not copy old annotations blindly and assume they disable every test database replacement. Check effective test configs/logs when upgrading the framework.

## 24. Configuring an Isolated H2 Test Profile

A profile:

~~~yaml
# application-test-h2.yml
spring:
  datasource:
    url: jdbc:h2:mem:orders-h2;DB_CLOSE_DELAY=-1
    driver-class-name: org.h2.Driver
    username: sa
    password:
  jpa:
    hibernate:
      ddl-auto: create-drop
    properties:
      hibernate:
        show_sql: false
~~~

Test:

~~~java
@ActiveProfiles("test-h2")
@DataJpaTest
class CustomerRepositoryFastTest {
}
~~~

Use separate profiles so `application-test` never accidentally points to a production-like database or vice versa. Never put production credentials in a test profile.

### 24.1. Database Names and Isolation

If parallel tests or context caches share the same URL, consider unique database names per suite/worker. However, random database names prevent Spring context cache reuse; pick a clear trade-off between isolation and startup cost.

### 24.2. Cleaning Up Data

Transaction rollback can be used for repository tests, yet:

- DDL may commit/not roll back depending on engine.
- Code using `REQUIRES_NEW` commits independently.
- Async/background workers can write outside the test transaction.
- Migration tests need isolated databases/schemas.

Do not treat `@Transactional` on tests as a universal cleanup.

## 25. Testcontainers: Running the Exact Engine in a Container

Testcontainers starts a real database in Docker for integration tests. PostgreSQL example:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@SpringBootTest
class OrderPostgresIntegrationTest {
    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("orders_test")
            .withUsername("test")
            .withPassword("test");

    @DynamicPropertySource
    static void databaseProperties(
            DynamicPropertyRegistry registry) {
        registry.add(
            "spring.datasource.url",
            postgres::getJdbcUrl
        );
        registry.add(
            "spring.datasource.username",
            postgres::getUsername
        );
        registry.add(
            "spring.datasource.password",
            postgres::getPassword
        );
        registry.add(
            "spring.datasource.driver-class-name",
            postgres::getDriverClassName
        );
    }

    @Test
    void contextStartsAgainstPostgres() {
        // Integration assertions.
    }
}
~~~

This pattern uses Testcontainers JUnit Jupiter and Spring Boot. Testcontainers dependencies, Docker environment, and PostgreSQL image version must be configured accurately in the project.

### 25.1. Pick an Image Matching the Production Major Version

If production runs PostgreSQL 16, testing on PostgreSQL 16 minimizes discrepancies. Pin specific version tags; avoid `latest`, which can change tests unexpectedly.

### 25.2. ServiceConnection in Newer Spring Boot

With Spring Boot supporting `@ServiceConnection`, configuration can be shorter:

~~~java
@Testcontainers
@SpringBootTest
class OrderIntegrationTest {
    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");
}
~~~

`@ServiceConnection` depends on the Spring Boot version and Testcontainers integration module. If unsupported, use `@DynamicPropertySource` as in the earlier example.

### 25.3. Testcontainers Is Not Only for PostgreSQL

You can run MySQL, MariaDB, SQL Server, Oracle-compatible images, or other services if image/license/runtime match. Pick the **exact production engine**, not just any database container.

### 25.4. Docker Is a Test Dependency

Testcontainers needs a Docker-compatible runtime. CI runners must provide the Docker daemon/socket/permissions. If absent, tests fail before Spring context initialization; this is an unready test environment, not a Hibernate mapping bug.

## 26. Testing Migrations with Testcontainers

A migration test should let Flyway/Liquibase run against a clean database container:

~~~yaml
spring:
  flyway:
    enabled: true
  jpa:
    hibernate:
      ddl-auto: validate
~~~

### 26.1. Why Does Order Matter?

~~~text
Start PostgreSQL container
  -> Create database/schema
  -> Flyway migrate
  -> Hibernate build SessionFactory
  -> Validate mapping
  -> Run repository/service tests
~~~

If Hibernate `create-drop` creates the schema first, tests may not follow the production path.

### 26.2. Inspecting Database Objects

Beyond Hibernate validation, query PostgreSQL catalogs to verify:

- Constraint names and definitions.
- Indexes and partial predicates.
- Triggers/functions.
- RLS enabled/policies.
- Column types/nullability/defaults.
- Extensions.

### 26.3. Migrating from an Old Version

You can start a container, run migrations up to an old version, seed legacy data, then run the latest migrations and verify data. This tests a more realistic upgrade path than running only on an empty database.

### 26.4. Avoid Unintended Migration Checksum Changes

Flyway versioned migrations should be immutable once applied in shared/production environments. Upgrade tests from a prior release must use the exact prior artifacts/versions to verify the upgrade, not edit old migration files and re-run on an empty DB thinking the deployment path was tested.

## 27. Feature Comparison Between H2 and PostgreSQL

| Feature | H2 in-memory | PostgreSQL | Recommended test approach |
|---|---|---|---|
| Basic scalar entity mapping | Good for fast tests | Production engine | H2 + some Postgres integration |
| Simple JPQL/HQL | Usually good | Production engine | Fast H2, PostgreSQL smoke/integration |
| PostgreSQL native SQL | Incomplete | Supported per version | Real PostgreSQL |
| JSONB operators/indexes | Not fully equivalent | Native | Real PostgreSQL |
| Partial indexes | Different support/non-equivalent | Native | Real PostgreSQL |
| PostgreSQL extensions | Not built-in by default | Available if installed | Image/container with extension |
| RLS/policies | Non-equivalent | Native | Real PostgreSQL + runtime role |
| PL/pgSQL triggers | Non-equivalent | Native | Real PostgreSQL |
| Flyway PostgreSQL DDL | May fail or misbehave semantically | Native | Migration Testcontainers |
| Basic UNIQUE/FK/CHECK | Useful | Production semantics | Fast H2 + PostgreSQL constraint tests |
| Deferrable constraints | Not fully equivalent | Available | Real PostgreSQL |
| MVCC/locking concurrency | Different engine | Production semantics | Real PostgreSQL |
| Query plan/index performance | Non-representative | Production optimizer | PostgreSQL with representative data |
| Basic generated IDs | Useful | Production generator | Fast H2 + real DB |
| Timezone/type precision | Can differ | Production type semantics | Real PostgreSQL |

## 28. How to Split Unit, Slice, and Integration Tests

Not every test needs Docker. A sensible test pyramid:

~~~mermaid
flowchart TD
    A[Unit tests: domain, validation, mapping] --> B[Repository slice tests]
    B --> C[Integration tests: production DB]
    C --> D[Performance / migration / concurrency suites]
    style A fill:#d9ead3,stroke:#38761d
    style B fill:#fff2cc,stroke:#bf9000
    style C fill:#cfe2f3,stroke:#0b5394
    style D fill:#f4cccc,stroke:#990000
~~~

### 28.1. Unit Tests

Verify:

- Domain invariants.
- Business key normalization.
- Validation.
- DTO mapping.
- State transitions.
- Service orchestration via mocks/fakes when DB semantics are unnecessary.

Do not involve H2 for pure Java tests.

### 28.2. Repository Slice Tests

Verify:

- Spring Data derived queries.
- JPQL/HQL.
- Entity mappings.
- Cascade/orphan behavior.
- Dirty checking.
- Basic transaction rollback.

H2 helps keep runs fast, though database-sensitive queries/types/constraints still need re-testing on the real engine.

### 28.3. Integration Tests with Production DB

Verify:

- Real migrations.
- Native SQL and database-specific functions.
- Constraints/indexes/triggers/RLS.
- Generated columns/defaults.
- Locking/isolation/concurrency.
- Query semantics and driver binding.

### 28.4. Performance Tests

Verify:

- Execution plans.
- Index selection.
- Query latency under large datasets.
- Connection pool/lock contention.
- Batch/stream behavior.

Do not put overly time-sensitive performance assertions into everyday unit tests; run a dedicated suite in a stable environment.

## 29. Spring Boot @DataJpaTest with Testcontainers

A configuration:

~~~java
@DataJpaTest
@AutoConfigureTestDatabase(
    replace = AutoConfigureTestDatabase.Replace.NONE
)
@Testcontainers
class PurchaseOrderRepositoryPostgresTest {
    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired
    PurchaseOrderRepository repository;

    @Test
    void findsOrderByOrganization() {
        // Persist fixture, flush, query and assert.
    }
}
~~~

### 29.1. Test Slices May Not Load Full App Config

`@DataJpaTest` only loads components needed for the JPA slice. If the project has Flyway, tenant configs, converters, or custom Hibernate properties, check whether they are imported into the slice test or need explicit `@Import`/test config.

### 29.2. Did Migrations Run?

Confirm Flyway/Liquibase auto-configuration is active inside the test slice. Do not assume migrations ran just because the DataSource works.

### 29.3. @ServiceConnection and replace=NONE

The two settings serve different roles:

- `@ServiceConnection` supplies connection details from the container.
- `replace=NONE` prevents automatic test database replacement per configuration.

Do not treat them as interchangeable alternatives.

### 29.4. Default Test Transaction Rollback

`@DataJpaTest` normally wraps test methods in a transaction and rolls back afterward. If you need to verify commit behavior, after-commit events, transaction visibility, or concurrent transactions, create independent transaction boundaries (e.g., `TransactionTemplate`/service proxy) rather than letting one test transaction wrap everything.

## 30. Testcontainers Lifecycle and Runtime

### 30.1. Static Container

A static `@Container` normally lives across test methods within a test class. It avoids restarting the container for every method, yet database state still must be managed.

### 30.2. Containers Shared Across Multiple Classes

You can use a singleton container pattern or Spring context lifecycle to reduce startup cost. Watch out for:

- Spring ApplicationContext holding a DataSource after the container stops.
- Parallel test classes sharing the same database.
- Test fixtures contaminating one another.
- Container lifecycle needing to outlive all open connections/sessions.

### 30.3. Do Not Use Reusable Containers Unconsciously

Testcontainers reusable containers can retain database state across local runs. This speeds up runs but reduces reproducibility without strict cleanup. CI should favor clean, reproducible test environments.

### 30.4. Dedicated Database Name/Schema

Databases/schemas can be split per suite or worker. If using separate schemas, all migrations/`search_path`/connection settings must target the right schema. With PostgreSQL RLS/session variables, verify contexts do not leak across pooled connections.

## 31. Testing Multiple Database Vendors When Supported

If the software officially supports both PostgreSQL and MySQL, do not use H2 as a proxy for both.

### 31.1. Vendor-Specific Test Matrix

~~~text
Fast domain tests       -> no DB needed
Portable repository    -> H2 or PostgreSQL, depending on goal
PostgreSQL native SQL   -> PostgreSQL Testcontainers
MySQL-specific behavior -> MySQL Testcontainers
Migration per vendor   -> matching vendor/version
Performance            -> production-like environment
~~~

### 31.2. Avoid One Suite Using Vendor A Syntax Expecting Vendor B

If a query is tailored to PostgreSQL, tag the test in the PostgreSQL suite. If the application claims multi-vendor support, provide separate abstractions/query implementations and corresponding tests.

### 31.3. Dialect Selection

Do not select a dialect based on a profile named "test" without inspecting the actual JDBC URL. When a container runs MySQL, Hibernate must use an appropriate MySQL dialect; when running PostgreSQL, a PostgreSQL dialect. Usually let Hibernate detect from metadata unless an override is justified.

### 31.4. Database Version Also Matters

PostgreSQL 13 vs. 16, MySQL 5.7 vs. 8.4 have feature/optimizer differences. Pin test versions to the production support matrix, not only the vendor.

## 32. Testing Transactions and Locking with Multiple Connections

A concurrent test example:

~~~java
ExecutorService pool = Executors.newFixedThreadPool(2);
CountDownLatch bothLoaded = new CountDownLatch(2);
CountDownLatch allowCommit = new CountDownLatch(1);

// Each task calls a Spring service method creating a separate transaction.
// Both transactions load the same entity, signal bothLoaded,
// and only then are allowed to update/commit.
~~~

This is a coordination skeleton; never share one EntityManager across two threads. Each transaction must have its own persistence context/connection.

### 32.1. Do Not Put @Transactional on Every Concurrency Test Method

If the test method holds an outer transaction, the two service transactions may join or behave differently under propagation than intended. Design explicit transaction boundaries and confirm two independent connections.

### 32.2. Testing Pessimistic Locks

1. T1 acquires `PESSIMISTIC_WRITE`.
2. T2 attempts to acquire the same row.
3. T2 must wait or time out per lock policy.
4. T1 commits/rolls back.
5. T2 proceeds or receives an error.

Run on the target database; H2 is not proof for PostgreSQL lock behavior.

### 32.3. Testing SKIP LOCKED

If an outbox worker uses PostgreSQL `FOR UPDATE SKIP LOCKED`, execute that exact SQL on PostgreSQL. H2 compatibility mode does not prove two workers claim non-overlapping rows.

## 33. Testing SQL Exceptions and Spring Exception Translation

Databases return different SQLState/vendor error codes. Spring/Hibernate translates exceptions through layers:

~~~text
Database error
  -> JDBC SQLException (SQLState/vendor code)
  -> Hibernate JDBC exception
  -> Spring DataAccessException translation
  -> Application error mapping
~~~

### 33.1. Do Not Assert Overly Specific Database Messages

Avoid:

~~~java
assertEquals(
    "Unique index or primary key violation",
    exception.getMessage()
);
~~~

Messages can change across versions/locales. Asserting exception categories/constraint behavior is more resilient.

### 33.2. SQLState Can Be an Internal Contract

If code relies on PostgreSQL SQLSTATE `23505` to map duplicate keys, H2 tests do not cover this branch. Write tests with real PostgreSQL.

### 33.3. Exceptions May Surface at Flush or Commit

JPA may defer SQL until flush; deferred constraints may be checked at commit. Tests should execute real transactions and check final outcomes rather than assuming `repository.save()` throws immediately.

### 33.4. Aborted Transactions After SQL Errors

PostgreSQL normally marks a transaction aborted after a statement error; normal queries cannot continue inside that transaction without proper rollback/savepoint handling. H2 may behave differently. Test error recovery/retries on the target DB.

## 34. Testing Upserts and Idempotency

PostgreSQL:

~~~sql
INSERT INTO reference_codes(code, label)
VALUES (:code, :label)
ON CONFLICT (code)
DO UPDATE SET label = EXCLUDED.label;
~~~

Do not use H2 MERGE as proof that PostgreSQL ON CONFLICT shares the same concurrency semantics.

### 34.1. Two Requests with the Same Key

Test:

1. T1 and T2 concurrently insert the same unique business key.
2. Confirm a single final row exists.
3. Check whether the row updates or the second request receives a conflict per contract.
4. Confirm side effects do not fire twice.

### 34.2. Idempotency Keys

If a table has:

~~~sql
UNIQUE (organization_id, idempotency_key)
~~~

test the unique constraint and retries on PostgreSQL. H2 passing only proves H2 enforced the constraint.

## 35. Native Queries and Stored Procedures Must Be Tested on the Target Engine

A repository:

~~~java
@Query(value = """
    SELECT id, order_number
    FROM purchase_orders
    WHERE metadata ->> 'source' = :source
    """, nativeQuery = true)
List<Object[]> findByJsonSource(
    @Param("source") String source
);
~~~

can compile in Java yet run only on PostgreSQL.

### 35.1. Repository Startup Does Not Prove SQL Executes

Some native queries are only evaluated when the method is called; a Spring context booting cleanly does not verify parsers/columns/functions.

### 35.2. Stored Procedures

JPA `@NamedStoredProcedureQuery` and `StoredProcedureQuery` depend on existing procedures. Tests need migrations creating the procedure on the target database, executing with real parameters/outputs/transaction semantics.

### 35.3. Result Mapping

Drivers can return UUID, JSON, arrays, numeric, or timestamp columns as different Java/JDBC types. Test DTO/`SqlResultSetMapping` with the exact production driver.

## 36. Testing Database Permissions and RLS

A test container running as superuser can make security policies appear inactive.

### 36.1. Create a Runtime Role Like the Application

~~~sql
CREATE ROLE app_runtime LOGIN PASSWORD 'test-password';
GRANT CONNECT ON DATABASE orders_test TO app_runtime;
GRANT USAGE ON SCHEMA public TO app_runtime;
GRANT SELECT, INSERT, UPDATE, DELETE
ON ALL TABLES IN SCHEMA public TO app_runtime;
~~~

Sequence/default privileges may also be required. Use realistic, appropriately scoped roles—do not copy broad illustrative grants into production.

### 36.2. RLS Tests

If production uses PostgreSQL Row-Level Security:

- Enable RLS in migrations.
- Run tests as `app_runtime`.
- Set organization context on the connection/transaction.
- Attempt cross-tenant SELECT/INSERT/UPDATE.
- Test behavior when context is unset.
- Test that cache/first-level context does not bypass fresh reads.

### 36.3. Table Owners and BYPASSRLS

Owner roles or roles with `BYPASSRLS` can bypass policies depending on configuration. Testing as superuser will not prove `app_runtime` is properly restricted. Consider `FORCE ROW LEVEL SECURITY` where appropriate and test with the right role.

## 37. Testing Caches Against a Real DB

In-memory tests may not match production cache topology.

### 37.1. First-Level Cache

L1 is Hibernate's persistence context; H2 tests also have L1. However, security/query semantic tests must distinguish:

- Already managed entity.
- Newly SQL-loaded entity.
- Entity from L2.
- DTO from Spring Cache.

### 37.2. Second-Level Cache

If production uses Redis/Ehcache/Infinispan or Hibernate L2, H2 repository tests do not automatically check invalidation/serialization/tenant isolation. Test the cache provider and database integration when this is a risk.

### 37.3. Cache Keys

A cache key missing the tenant ID can mix data across organizations even if database queries are properly scoped. Test cache hits for two tenants sharing the same business key.

### 37.4. Warm/Cold Cache

Database/query benchmarks should not run only on a warm cache. Measure cold and warm paths separately.

## 38. Database Cleanup and Fixture Strategies

### 38.1. Transaction Rollback

For repository slice tests, `@Transactional` and post-method rollback provide simple data isolation. However, sequence values may still advance, and out-of-transaction operations do not roll back.

### 38.2. @Sql

Spring `@Sql` can run setup/cleanup scripts. Define execution phase/transaction mode explicitly; DDL or truncate scripts can affect other test contexts if the DB is shared.

### 38.3. TRUNCATE and Identity Reset

PostgreSQL:

~~~sql
TRUNCATE TABLE order_items, purchase_orders
RESTART IDENTITY CASCADE;
~~~

`RESTART IDENTITY`, CASCADE, and locking have database-specific semantics. Do not take a PostgreSQL cleanup script and run it unchanged on H2.

### 38.4. Test Fixtures Should Describe the Domain

Use fixture builders:

~~~java
PurchaseOrder order = OrderFixture.activeFor(
    organization, customer
);
~~~

yet fixture builders should not hide tests needing generated IDs, constraint violations, or migration schemas. For those cases, use direct JDBC/SQL when intentionally bypassing application validation.

### 38.5. Avoid Order-Dependent Tests

Do not assume incrementing IDs; do not depend on data from a prior test method; do not share static mutable entities/EntityManagers; do not share one DB name across parallel suites without isolation.

## 39. CI: Running Fast Tests and Target-Database Tests

A pipeline:

~~~mermaid
flowchart TD
    A[Commit / Pull request] --> B[Unit tests]
    B --> C[Fast repository tests]
    C --> D[Production DB Testcontainers]
    D --> E[Migration + schema validation]
    E --> F[Native SQL / constraints / transaction tests]
    F --> G[Build artifact]
    G --> H[Staging smoke tests]
~~~

### 39.1. Pull Request Checks

Can run:

- Fast unit tests.
- H2 tests for portable repository behavior.
- PostgreSQL Testcontainers for migrations, native SQL, and critical constraints.
- Static/build checks.

### 39.2. Nightly/Extended Tests

- Concurrency/locking suites.
- Large datasets and performance.
- Migration upgrades from old versions.
- RLS/permissions.
- Multi-vendor matrix if the product supports multiple DBs.

### 39.3. Docker Unavailable

If a CI runner lacks a Docker-compatible runtime, do not silently fall back from PostgreSQL integration tests to H2 and mark the suite passed. Split the job, use an ephemeral managed DB/service, or use a Docker-enabled runner; report clearly any tests that did not run.

### 39.4. Pin Versions

Pin:

- PostgreSQL image major/minor policy.
- JDBC driver.
- Hibernate ORM.
- Spring Boot.
- Testcontainers.
- Migration tool.

Version upgrades are changes requiring re-testing because dialects, generated SQL, type mappings, and engine behaviors can change.

## 40. When Is H2 Still a Reasonable Choice?

You do not need to eliminate H2 from every project.

### 40.1. Basic Mappings

- Scalar entity persist/find.
- Basic one-to-many/many-to-one.
- Simple cascades.
- Basic dirty checking.
- Portable JPQL queries.
- Derived repository methods.

### 40.2. Simple Transactional Service Logic

H2 helps verify quickly that:

- A service saves multiple entities.
- Runtime validation works.
- Transactions roll back in ordinary cases.
- DTO mapping and repository orchestration are right.

### 40.3. Fast Developer Feedback

H2 has low startup cost, making it useful for frequent IDE runs. Keep test scope explicit: these tests prove business/persistence logic on H2, not full production database compatibility.

### 40.4. Conditions for Trustworthiness

- No production-specific native SQL in H2 tests.
- Migrations/database-specific DDL have tests on the exact engine.
- Critical constraint/transaction behaviors have tests on the exact engine.
- A production-DB integration suite runs in CI.
- Test data and transaction isolation are managed explicitly.

## 41. When Must the Production Database Be Prioritized?

Prioritize the exact engine when testing:

1. Flyway/Liquibase migrations with vendor-specific syntax.
2. Native SQL, stored procedures, triggers, or functions.
3. JSONB, arrays, native enums, extensions, spatial data.
4. Partial indexes, expression indexes, deferrable constraints.
5. RLS, grants, roles, and permissions.
6. Locking, `SKIP LOCKED`, `NOWAIT`, and concurrent transactions.
7. Optimistic/pessimistic locking behavior with production requirements.
8. UPSERT and idempotency under concurrency.
9. Query plans, index selection, latency, and performance.
10. Timezone/timestamp/precision-sensitive behavior.
11. Collation/case-sensitive business keys.
12. Generated columns/defaults and driver-specific type bindings.
13. Exception SQLSTATE/vendor codes used in application mapping.
14. Partitioning, sharding, or database-specific features.
15. Behaviors enforced across all writers outside Hibernate.

## 42. Example Testing Migrations and Repositories with PostgreSQL

### 42.1. Conceptual Dependencies

The project needs:

- Spring Boot test/JPA dependencies.
- PostgreSQL JDBC driver.
- Testcontainers PostgreSQL module.
- Testcontainers JUnit integration.
- Flyway or Liquibase if the application uses migrations.

Dependency coordinates and BOM versions must match the current build; do not hard-code conflicting versions across Testcontainers modules if the project manages them via a BOM.

### 42.2. Migration Creating Constraints

~~~sql
CREATE TABLE organizations (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY
);

CREATE TABLE customers (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    organization_id BIGINT NOT NULL
        REFERENCES organizations(id),
    customer_code VARCHAR(50) NOT NULL,
    UNIQUE (organization_id, customer_code),
    UNIQUE (organization_id, id)
);

CREATE TABLE purchase_orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    organization_id BIGINT NOT NULL,
    customer_id BIGINT NOT NULL,
    order_number VARCHAR(50) NOT NULL,
    UNIQUE (organization_id, order_number),
    FOREIGN KEY (organization_id, customer_id)
        REFERENCES customers(organization_id, id)
);
~~~

### 42.3. Same-Organization Test Succeeds

~~~java
@Test
void acceptsOrderForCustomerInSameOrganization() {
    // Persist Organization 7 and Customer 21.
    // Persist Order organization 7, customer 21.
    // Flush and confirm Order is saved.
}
~~~

### 42.4. Cross-Organization Test Blocked by DB

~~~java
@Test
void databaseRejectsCrossOrganizationForeignKey() {
    // Seed org 7, org 8, Customer of org 8.
    // Use JdbcTemplate/native SQL to INSERT Order org 7
    // referencing org 8's customer.
    // Assert data-integrity exception.
}
~~~

If tested via a constructor/service that already rejects cross-org, it only checks the application guard. Using JDBC in the constraint test proves the **database FK really protects** when application validation is bypassed.

### 42.5. Schema Validation Test

Start the Spring context with migrations running before Hibernate and:

~~~yaml
spring:
  jpa:
    hibernate:
      ddl-auto: validate
~~~

This catches basic column/type mismatches between entity mappings and the post-migration schema. Constraint/index/trigger semantics still need separate SQL assertions.

## 43. A Test Strategy for Multi-Database Projects

If the product runs PostgreSQL in production yet developers want fast H2:

| Suite | Engine | Goal | Where can it run? |
|---|---|---|---|
| Unit | No DB | Domain rules, validation, mapping | Every commit |
| Fast persistence | H2 | Basic portable mapping/queries | Every commit |
| PostgreSQL integration | PostgreSQL container | Migrations, native SQL, constraints, type semantics | Pull request/CI |
| PostgreSQL concurrency | PostgreSQL container | Locks, isolation, upsert, optimistic conflicts | CI/extended |
| Performance | Production-like PostgreSQL | Plans, indexes, throughput, pool | Nightly/release |
| Staging smoke | Deployment-like PostgreSQL | Credentials, extensions, configuration, migrations | Pre-release |

If the product also supports MySQL, add a matching MySQL suite for the behaviors guaranteed to be supported. Never treat H2 as a vendor-neutral oracle.

## 44. Common Issues and Fixes

| Symptom | Cause | Fix |
|---|---|---|
| H2 test passes, PostgreSQL migration fails | Different DDL dialect/features | Test migrations with a PostgreSQL container |
| `@DataJpaTest` silently uses H2 | Boot embedded database replacement | Inspect JDBC URL; use `Replace.NONE` when needed |
| `PostgreSQLDialect` with H2 URL | Dialect and engine mismatch | Configure database properly or let it auto-detect |
| `MODE=PostgreSQL` still fails JSONB | Compatibility mode is not the PostgreSQL engine | Run real PostgreSQL |
| Schema test passes yet production lacks index | `ddl-auto=create-drop` bypasses migrations | Flyway/Liquibase migration tests + schema assertions |
| Production timestamp offset mismatch | Timezone/type conversion differences | Test `Instant`/`timestamptz` on target DB |
| Decimal overflow appears only at deploy | Precision/scale behavior differs | Boundary tests on production DB |
| Native query runs on H2, fails PostgreSQL | Syntax/functions/operators differ | Test native SQL on exact engine |
| Unique key test misses NULL case | NULL uniqueness semantics differ | NOT NULL/constraint policy and DB-specific test |
| Partial unique index migration fails | H2 lacks equivalent support | PostgreSQL Testcontainers |
| RLS test passes yet production leaks data | Test used owner/superuser or lacked context | Test runtime role and connection settings |
| Lock test fails to reproduce production | Engine/isolation differs or single connection | Concurrent transactions on target DB |
| Upsert race creates duplicates | H2 MERGE differs from ON CONFLICT | Test PostgreSQL unique/upsert concurrency |
| Query count test artificially low | Warm L1/L2 cache or tiny data | New context, cold cache, large dataset |
| Test data contamination | H2 `DB_CLOSE_DELAY=-1`/shared context | Isolated DB/schema and explicit cleanup |
| Parallel tests flake | Shared in-memory DB/schema | Isolate database names/schemas/transactions |
| Flyway runs after Hibernate `create-drop` | Wrong schema ownership order | Migrations first, Hibernate validate |
| Exception message test breaks | Vendor/version message differences | Assert exception category/SQLSTATE contract |
| Hibernate validate passes yet trigger missing | Validate does not check triggers | Query database catalogs/assert migration |
| Performance test fast on H2, slow in prod | Different optimizer/indexes/scale | Benchmark real DB with representative data |
| Testcontainers fails before test runs | Docker runtime/permissions unavailable | Provide Docker-compatible runner; report unrun suite |
| Container stops while Spring context uses it | Lifecycle out of sync | Keep container alive longer than context/connections |
| UUID test passes yet native cast fails | Driver/type binding differs | PostgreSQL UUID integration test |

## 45. Hands-On Exercises

### Exercise A — Comparing H2 and PostgreSQL

1. Create a Spring Boot JPA project using PostgreSQL in production.
2. Configure an H2 test profile and a PostgreSQL Testcontainers profile.
3. Run the same repository tests on both.
4. Record JDBC URL, driver, dialect, product/version.
5. Try portable JPQL queries and PostgreSQL native queries.
6. Categorize which tests can stay on H2 and which must move to PostgreSQL.

### Exercise B — Real Migrations

1. Write a Flyway migration creating a partial unique index.
2. Run on H2 and observe compatibility.
3. Run on a PostgreSQL container.
4. Inspect the index predicate via PostgreSQL catalogs.
5. Insert duplicates across active/deleted records.
6. Verify conflict behavior per business contract.

### Exercise C — Timestamps and Decimals

1. Map `Instant` to `timestamptz`.
2. Persist a value with nanoseconds.
3. Read back via PostgreSQL JDBC.
4. Check the precision contract.
5. Try different JVM/session timezones.
6. Try `BigDecimal` exceeding scale/precision.
7. Compare H2 and PostgreSQL results.

### Exercise D — JSONB and Native SQL

1. Create a `jsonb` column via migration.
2. Write queries using `->>` and `@>`.
3. Create a GIN index.
4. Run PostgreSQL Testcontainers.
5. Verify parameter binding/result mapping.
6. Use `EXPLAIN` to verify index usage on a large enough dataset.

### Exercise E — Concurrency

1. Create two independent transactions.
2. Test optimistic locking `@Version`.
3. Test `PESSIMISTIC_WRITE`.
4. Test `SKIP LOCKED` for outbox.
5. Test concurrent inserts with the same unique key.
6. Verify retry/rollback behavior on PostgreSQL.

### Exercise F — Spring Test Configuration

1. Write a `@DataJpaTest` with H2 on the classpath.
2. Inspect which database gets chosen.
3. Add `Replace.NONE` and a PostgreSQL container.
4. Verify JDBC metadata shows PostgreSQL.
5. Ensure Flyway runs before Hibernate validate.
6. Check the test profile cannot accidentally point to production credentials.

### Exercise G — Data Cleanup and Parallelism

1. Enable `DB_CLOSE_DELAY=-1` for H2.
2. Run two tests sharing the same database name and observe contamination.
3. Use a separate database/schema per suite.
4. Run tests in parallel.
5. Check sequences, commits, and cleanup.
6. Pick an appropriate balance between context reuse and isolation.

### Exercise H — CI Matrix

1. Create a unit/fast H2 job.
2. Create a PostgreSQL Testcontainers job.
3. Pin image versions.
4. Run migrations from a clean schema.
5. Add an upgrade job from an older release schema.
6. Add a concurrency suite.
7. Report explicitly if Docker is unavailable; do not switch to H2 and treat it as passing.

## 46. Checklist Before Trusting a Database Test

1. Which database product/version is the test running against?
2. Are the JDBC URL, driver, and Hibernate dialect consistent?
3. Does `@DataJpaTest` auto-replace the DataSource with an embedded DB?
4. Is the test forcing `PostgreSQLDialect` while actually running H2?
5. Is DDL created by Hibernate or production migrations?
6. Did Flyway/Liquibase run the exact migrations on a clean database?
7. Is Hibernate schema validation enabled in appropriate integration tests?
8. Are database-specific types/functions/operators tested on the exact engine?
9. Have timezone, precision, and decimal boundaries been verified?
10. Are UNIQUE/FK/CHECK/partial/deferrable constraints tested on the exact engine?
11. Have native SQL, stored procedures, triggers, and extensions actually executed?
12. Do transaction isolation, locking, and concurrency tests use multiple connections/transactions?
13. Have upsert/idempotency race conditions been tested on the target DB?
14. Are query plans/index performance measured with representative data distributions?
15. Do RLS/permissions run under the runtime role rather than superuser?
16. Could L1/L2/application caches skew test results?
17. Does H2 database lifecycle/`DB_CLOSE_DELAY` cause data contamination?
18. Do parallel tests use isolated databases/schemas or controlled cleanup?
19. Do exception assertions depend unnecessarily on vendor messages/codes?
20. Are Testcontainers image versions pinned to production?
21. Does CI have a Docker-compatible runtime and clearly report unexecuted suites?
22. Are migration upgrades from older versions tested?
23. Are H2 tests clearly scoped as fast/portable tests?
24. Does a production-database integration suite run before merge/release?

## 47. Summary: In-Memory Databases Are Speed Boosters, Not Production Clones

~~~mermaid
flowchart TD
    A[Choose behavior to test] --> B{Domain logic needs no DB?}
    B -->|Yes| C[Unit test]
    B -->|No| D{Basic portable mapping/query?}
    D -->|Yes| E[H2/HSQL fast repository test]
    D -->|No| F{Vendor-specific SQL, migration, type, lock, RLS?}
    F -->|Yes| G[Exact production DB via Testcontainers]
    F -->|Unclear| H[Analyze risk and run on target DB]
    G --> I[CI migration + integration checks]
    E --> I
    C --> I
~~~

Principles to remember:

1. **H2/HSQLDB/SQLite are different databases from production**, even when all run under Hibernate/JDBC.
2. **Hibernate dialects do not turn one engine into another.** Dialects generate matching SQL; the database still parses and executes SQL under its own semantics.
3. **`MODE=PostgreSQL` only increases compatibility in selected features**, not reproducing JSONB, extensions, RLS, planner, locking, or all PostgreSQL DDL.
4. **`ddl-auto=create-drop` does not test production migrations.** Run Flyway/Liquibase on the right database engine, then Hibernate validate.
5. **Types, precision, timezones, generated IDs, collations, and constraints can differ.** Test edge cases on the target database.
6. **Native SQL, triggers, procedures, partial indexes, RLS, and vendor-specific functions must be tested on the exact vendor.**
7. **Transactions/isolation/locking/concurrency are not proven by a single-threaded H2 test.** Use multiple transactions/connections on the production engine.
8. **Execution plans and performance are only meaningful when measured on production-like database/version/data.**
9. **`@DataJpaTest` may automatically replace the DataSource.** Check JDBC metadata and use `Replace.NONE` when keeping a container DataSource.
10. **Testcontainers lets you run the exact database engine in CI**, verifying real migrations, drivers, native SQL, and constraints.
11. **H2 remains useful for fast feedback** on domain logic, portable mappings, and portable queries, provided you do not claim it proves production compatibility.
12. **Layer tests**: fast unit tests, repository slices, exact-DB integration, then performance/migration/concurrency suites.

The goal is not to replace every H2 test with slow containers. The goal is knowing exactly **what each test is proving**. Use in-memory databases for fast feedback on portable pieces; use the exact target DBMS to verify migrations, specialized SQL, constraints, transactions, locks, and performance. With clear boundaries, the test suite stays both fast and low-risk against "green on dev, red in production."

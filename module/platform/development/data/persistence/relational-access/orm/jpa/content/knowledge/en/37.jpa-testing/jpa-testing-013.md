# Evaluating Differences Between Embedded Databases and Target Environments

> **Module:** Data Persistence Relational Access ORM JPA  
> **Chapter:** JPA Testing  
> **Lesson:** Evaluating Differences Between Embedded Databases and Target Environments

Jakarta Persistence (JPA) projects often use H2 or HSQLDB to run fast repository tests. An embedded database starts inside the JVM without installing PostgreSQL or MySQL and can recreate the schema on every test run. As a result, developer feedback loops stay short.

However, **a JPA test passing on an embedded database does not automatically prove the same mappings, SQL statements, data, and transactions will behave identically on the production database**. The exact same `PaymentRecord` entity may save cleanly on H2 yet fail on PostgreSQL due to stale schema migrations, differing `NUMERIC` types, column naming mismatches, dialect-specific SQL, missing constraints, sequences, or transaction isolation. Conversely, H2 may reject syntax that PostgreSQL supports; a failing test in that situation does not necessarily indicate a bug in the target production system.

This lesson explains how to evaluate the **gap between embedded-DB test environments and real deployment DBMSs**, recognize risks, design a test matrix, and verify against Testcontainers and migrations while retaining the speed benefits of fast tests.

**Key takeaway:** An embedded database is valuable when asking **“do basic mappings and repository logic work?”**; the target database is necessary when asking **“do SQL dialects, data types, constraints, transactions, locking, and the real schema behave properly on the system we deploy?”** Do not force every test onto a heavy database, yet never treat H2 as proof of PostgreSQL, MySQL, Oracle, or SQL Server semantics.

---

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **embedded database**, **in-memory database**, **database server**, and **database container**.
2. Explain why H2/HSQLDB/Derby are useful in JPA testing yet differ from the target database.
3. Understand SQLite's distinct embedded characteristics and why it does not automatically share JPA dialect/support parity with H2.
4. Separate **dialect differences** from **runtime/transaction engine differences**.
5. Spot risks involving `@GeneratedValue`, sequences, identity columns, data types, and naming rules.
6. Understand how `BigDecimal` precision/scale can be checked differently across DBMSs.
7. Recognize why dates, time zones, `Instant`, `OffsetDateTime`, and timestamp mappings require testing on the target system.
8. Identify differences in collation, case sensitivity, Unicode handling, and unique constraints.
9. Understand why null semantics, booleans/enums, and native SQL are not universally portable.
10. Evaluate JSON, arrays, UUIDs, CLOB/BLOBs, and vendor-specific SQL.
11. Distinguish `hibernate.hbm2ddl.auto=create-drop` from versioned schema migrations.
12. Explain why H2 compatibility mode does not turn H2 into real PostgreSQL or MySQL.
13. Write fast mapping smoke tests alongside PostgreSQL Testcontainers integration tests.
14. Verify persisted data via `persist → flush → clear → find`.
15. Test database constraints via negative tests against the target DBMS.
16. Design tests that genuinely verify optimistic locking and transaction isolation across multiple contexts.
17. Understand why lock behavior, deadlocks, and concurrency are not fully simulated in embedded tests.
18. Validate native SQL queries, DDL, and migration syntax against the target dialect.
19. Separate correctness tests from query-plan and performance tests.
20. Avoid using H2 benchmarks to predict index usage or query latency in production.
21. Organize CI across unit, embedded JPA, target-DB integration, and migration/upgrade tiers.
22. Assemble fixture datasets targeting key engine differences.
23. Recognize the risk of `@DataJpaTest` silently replacing the datasource with an embedded DB.
24. Use `@AutoConfigureTestDatabase(replace = NONE)` or equivalent mechanisms when testing the target DB.
25. Build a risk-based test matrix clearly documenting what H2 proved and left unproven.
26. Structure tests to run independently, deterministically, and isolated from production data.
27. Know when staging or production-like topologies beyond containers are required.
28. Articulate a trustworthy JPA testing strategy for a real-world project.

---

## 2. Do Not Equate “Embedded” With “In-Memory”

These terms are frequently used interchangeably despite having distinct meanings.

| Term | Characteristics | Examples |
|---|---|---|
| Embedded database | Engine runs in-process inside the application/test JVM without a separate server | H2 embedded, HSQLDB embedded, SQLite |
| In-memory database | Primary data resides in memory in an operational mode | H2 `jdbc:h2:mem:...`, HSQLDB mem |
| File-backed embedded DB | Engine remains in-process while data persists in a local file | H2 file mode, SQLite file |
| Server DBMS | Engine runs in an independent server process; clients connect over network | PostgreSQL, MySQL, Oracle, SQL Server |
| Containerized server DB | Real server DBMS running inside a test container | PostgreSQL Testcontainers |
| Production-like database | Matching engine, version, config, and schema close to target deployment | Postgres container or staging Postgres |
| Mock / Fake repository | Simulates storage API without running any DB engine | In-memory Map fake |

### 2.1. H2 In-Memory Example

```properties
spring.datasource.url=jdbc:h2:mem:jpa_test
```

Database lifetime follows H2 connection/lifecycle semantics and options such as `DB_CLOSE_DELAY` when multiple connections or contexts participate in a test.

### 2.2. File-Backed H2 Is Still H2

```properties
spring.datasource.url=jdbc:h2:file:./build/testdb
```

A file-backed database survives across runs, yet its SQL dialect, constraint engine, and transaction semantics remain H2—**it does not become PostgreSQL**.

### 2.3. Containerized PostgreSQL Is Not an Embedded Database

`PostgreSQLContainer<?>` boots a **real PostgreSQL server** inside a container, accessed via JDBC over mapped networking/ports. It differs from in-memory H2 in both architecture and SQL semantics. Containers increase fidelity at the cost of startup time and runtime resources.

### 2.4. SQLite Is Not H2

Embedded SQLite commonly uses a single file and enforces distinctive typing, locking, and DDL rules. Using SQLite with Hibernate/JPA requires compatible JDBC drivers and Hibernate dialect/provider support; never assume it is a portable drop-in test substitute for all JPA applications.

---

## 3. Two Different Testing Goals

### 3.1. When an Embedded Database Fits

An H2 test suite quickly catches:

- Entities omitted from scanning or registration.
- Missing `@Id` or invalid JPA mappings.
- Wrong JPQL attribute names.
- Repository methods generating unexpected queries.
- Misconfigured basic cascading persists.
- `@Embedded` roundtrips with standard types.
- Basic Java invariants and data access logic.
- Simple logical pagination, sorting, and filtering.

### 3.2. When the Target Database Is Required

Requirements demanding verification on the target DBMS or matching environment:

- Native SQL, PostgreSQL `ON CONFLICT`, `JSONB`, arrays, and vendor functions.
- MySQL `AUTO_INCREMENT`, collations, and implicit DDL commits.
- PostgreSQL sequences, native enums, and check constraints.
- Oracle identity/sequence semantics and string/null handling.
- SQL Server `IDENTITY`, `rowversion`, and datetime handling.
- Transaction isolation, row locks, and deadlocks.
- Index creation, online DDL, and execution plans.
- Schema migrations upgrading deployed versions.
- Critical decimal precision, time zones, Unicode, and collations.
- Database-specific error codes and concurrency behavior.

### 3.3. “More Realistic” Is Not Automatically Better for Every Test

For a pure Java `Money.plus` test, booting a Postgres container adds latency and unrelated failure modes. Every test should use the **lightest environment capable of proving what it claims to test**.

---

## 4. Test Boundary Diagram

```text
                    APPLICATION CODE
                  domain model / service
                           |
                           v
                      JPA PROVIDER
               entity mapping + JPQL
                           |
                  JDBC + dialect SQL
                           |
           +---------------+--------------+
           |                              |
           v                              v
      H2 IN MEMORY                POSTGRESQL SERVER
      quick feedback               actual DB engine
           |                              |
           v                              v
    Same JPA code may             Distinct SQL, constraints,
    run cleanly on H2             locks, and schema
           |                              |
           +---------------+--------------+
                           |
                           v
               COMPARE TEST CONTRACTS
         What was actually proven?
         What was merely assumed?
```

A common mistake is **testing on H2 and labeling the result “PostgreSQL verified.”** Explicitly document the engine, version, schema source, and remaining untested boundaries.

---

## 5. SQL Dialects: Identical JPQL Can Generate Different SQL

JPA lets you write:

```jpql
SELECT p
FROM PaymentRecord p
WHERE p.status = :status
ORDER BY p.createdAt DESC, p.id DESC
```

The provider translates the query according to the configured dialect.

### 5.1. Syntax Differences

Some DBMSs use `LIMIT/OFFSET`, while others use `FETCH FIRST`/`OFFSET FETCH` or other constructs depending on version. The Hibernate Dialect generates the matching SQL.

### 5.2. DDL Differences

An identity column may map to:

```sql
-- PostgreSQL:
id BIGINT GENERATED BY DEFAULT AS IDENTITY
```

or:

```sql
-- MySQL:
id BIGINT AUTO_INCREMENT
```

A Java entity annotated with `@GeneratedValue(strategy=IDENTITY)` does not automatically guarantee DDL compatibility across every target DBMS just because it runs on H2.

### 5.3. When Is JPQL Portable?

JPQL abstracts away many SQL dialect quirks and improves portability. Still:

- Built-in function support varies across providers and DBs.
- Physical column types and constraints still differ.
- Generated SQL can differ substantially.
- Query planners differ.
- Isolation and locking sit outside JPQL syntax.

**Valid portable JPQL** does not prove identical performance or transaction semantics.

---

## 6. H2 Compatibility Mode: Useful Yet Limited

H2 provides syntax compatibility modes such as:

```properties
spring.datasource.url=jdbc:h2:mem:testdb;MODE=PostgreSQL
```

This helps H2 accept or emulate certain PostgreSQL syntax and semantics within H2's supported subset.

### 6.1. What It Does *Not* Do

It does not turn H2 into a PostgreSQL engine sharing the same:

- MVCC engine and row-level locking.
- Server-side cursors or PostgreSQL JDBC driver behavior.
- Catalogs, extensions, roles, and grants.
- Full `JSONB` internals and operators.
- WAL, replication, or vacuum mechanics.
- Index/DDL locking and online DDL rules.
- Query optimizer and cost statistics.
- Collation and ICU configurations.
- Transaction isolation corner cases.

### 6.2. Passing Tests Can Hide Real Bugs

For instance, a native SQL query might happen to pass under H2 mode while differing on production schemas, collations, or extensions. Passing a small functional check does not guarantee deployment works.

### 6.3. Failing Tests Can Also Be False Negatives

PostgreSQL supports syntax like `CREATE INDEX CONCURRENTLY` or tailored `ON CONFLICT` clauses that H2 rejects or mis-emulates. Never rewrite valid production PostgreSQL SQL into broken workarounds just to make H2 tests green.

### 6.4. Rule for Using Compatibility Mode

Use compatibility mode for convenience in mostly vendor-neutral tests. When testing PostgreSQL-specific features, execute against real PostgreSQL.

---

## 7. H2 Version Affects Test Outcomes

Never say simply “H2” without noting its version. H2 releases introduce major shifts in SQL parsing, type coercion, and compatibility modes.

### 7.1. Watch Out for Test Dependency Upgrades

Upgrading H2 without updating the Hibernate dialect or test scripts can trigger failures that never existed before—which do not necessarily reflect production DB failures.

### 7.2. Pin Dependency Versions in CI

Use dependency management/lockfiles so tests stay reproducible, and record the H2 version in bug reports.

### 7.3. Never Treat “Earlier H2 Allowed It” as Correctness

Permissive behavior in an older H2 release can mask schema or JPQL bugs for years. Compare against the target DBMS's actual contract.

---

## 8. Identity, Sequences, and Generated Identifiers

Entity:

```java
@Id
@GeneratedValue(strategy = GenerationType.IDENTITY)
private Long id;
```

### 8.1. SQL Impact

H2, PostgreSQL, MySQL, and SQL Server implement `IDENTITY` syntax and behaviors differently. With `GenerationType.SEQUENCE`, the database must supply a matching sequence or provider-managed generator.

### 8.2. `AUTO` Does Not Imply Every DB Picks the Same Strategy

`GenerationType.AUTO` lets the provider choose a strategy per environment and dialect, which can diverge between embedded and target DBs.

### 8.3. JDBC Batch INSERT Behavior Varies Too

`IDENTITY` typically forces immediate single-row inserts to retrieve IDs, whereas `SEQUENCE` allows pre-allocating IDs and batching inserts. H2 results never predict PostgreSQL/MySQL JDBC batch throughput.

### 8.4. Scenarios to Test

- Persisting an entity yields a non-null ID.
- `persist → flush → clear → find` by generated ID.
- Never hardcoding `ID = 1`.
- Multi-session sequence allocation if relevant.
- Constraint violations surfacing at `persist`, `flush`, or `commit`.
- Bulk inserts and parent-child cascades under the chosen ID strategy.
- Schema migrations physically creating the sequences or identity columns.

---

## 9. `BigDecimal`, `NUMERIC`, `DECIMAL`, and Precision

In JPA:

```java
@Column(
    name = "amount",
    nullable = false,
    precision = 19,
    scale = 2)
private BigDecimal amount;
```

### 9.1. What the Annotation Describes

It conveys numeric precision and scale metadata to the provider and schema generator. How the database enforces bounds, rounds, truncates, or errors depends on physical DDL and DBMS rules.

### 9.2. H2 and PostgreSQL Are Not Identical

Corner cases around scale handling, overflow, numeric casts, and parameter binding can differ. Saving `12.50` on H2 does not prove production handles near-overflow or excess-scale inputs properly.

### 9.3. Boundary Values to Exercise

| Test Case | What to Verify |
|---|---|
| `0.00` | Zero representation |
| `12.50` | Value and scale after roundtrip |
| `99999999999999999.99` (or overflow above limit) | DB rejection / precision behavior |
| `12.345` | Rounding vs. rejection policy |
| Negative values | Domain guard and `CHECK` constraint if required |
| `NULL` | Nullability |
| Arithmetic / query filters | Comparison and binding semantics |

With `NUMERIC(19,2)`, total precision is **19 digits** with scale 2, leaving at most 17 integer digits. Choose valid and invalid boundary numbers accordingly.

### 9.4. `BigDecimal.equals` vs. `compareTo`

`new BigDecimal("12.50").equals(new BigDecimal("12.5"))` returns `false` because scales differ, whereas `compareTo` returns `0` for numerical equality. Decide whether tests enforce fixed scale or numerical equality rather than accidentally coupling assertions to driver scale choices.

---

## 10. Timestamps, `Instant`, and Time Zones

Common Java temporal types:

- `LocalDate`.
- `LocalDateTime`.
- `Instant`.
- `OffsetDateTime`.
- `ZonedDateTime` (requires specific mapping).

### 10.1. Mapping Risks

- PostgreSQL `timestamp with time zone` vs. `timestamp without time zone` carry distinct semantics.
- MySQL `TIMESTAMP` and `DATETIME` differ in timezone conversion and range.
- JDBC drivers may convert using JVM or session timezones.
- Fractional-second precision differs across engines.
- Some DBMSs normalize instants without preserving original offsets.
- Session settings and DST transitions introduce edge cases.

### 10.2. Unit Tests Are Not Enough

`Instant.parse(...)` tests Java/JDK behavior. Proving DB persistence requires `persist → flush → clear → find` on the target DB.

### 10.3. Boundary Fixtures

```java
Instant winter = Instant.parse(
    "2026-01-15T00:00:00Z");

Instant nearMidnight = Instant.parse(
    "2026-11-15T23:59:59.123456Z");
```

Compare at the precision guaranteed by contract rather than asserting nanosecond equality on a microsecond-precision column.

### 10.4. Do Not Infer Timestamp Behavior From H2

A test may pass on H2 under a developer laptop's `+07` timezone while failing under production PostgreSQL UTC sessions. Test the target DB with matching driver, session timezone, and configuration.

---

## 11. `EnumType.STRING` and Native Enums

Portable mapping:

```java
@Enumerated(EnumType.STRING)
@Column(name = "status", length = 20)
private PaymentStatus status;
```

### 11.1. H2 Stores Strings Easily

A smoke test verifies basic Java enum roundtrip.

### 11.2. Target DBs Often Enforce Extra Constraints

- PostgreSQL `CHECK` constraints or native enum types.
- MySQL `ENUM` columns.
- Database migrations restricting allowed values.
- Column collation and case sensitivity.

### 11.3. Renaming Enums Requires Testing Legacy Data

If Java renames `SETTLED` to `COMPLETED` while legacy DB rows still contain `SETTLED`, the new app crashes reading old rows. Embedded `create-drop` tests lack legacy data and miss this completely—add migration upgrade tests.

### 11.4. `ORDINAL` Is Sensitive to Reordering

Inserting or reordering enum constants silently shifts numeric meanings in `ORDINAL` columns. `STRING` is easier to audit, though renaming constants still requires careful data migrations.

---

## 12. UUIDs, JSON, Arrays, and Custom Types

Not every SQL type shares a single cross-vendor representation.

### 12.1. UUID

PostgreSQL has a native `uuid` type; H2 supports UUIDs, yet drivers, DDL, and dialect handling still vary. MySQL often stores UUIDs as `CHAR` or `BINARY`. Test roundtrips and physical schemas on the target DB whenever UUIDs serve as primary or foreign keys.

### 12.2. JSON

PostgreSQL `jsonb` provides specialized operators and indexes. Storing JSON strings in H2 tests Java JSON serialization, yet cannot verify:

- JSON path queries.
- `jsonb` containment operators.
- GIN indexes.
- JSON constraints and functions.
- Database-level sorting and comparison.

### 12.3. Arrays

PostgreSQL arrays and JDBC array bindings differ widely across DBMSs. H2 array support does not guarantee entity converters or native array queries will work in production.

### 12.4. LOB / CLOB / BLOB

Inline thresholds, streaming, driver buffering, character encoding, and transaction lifetime constraints vary by DBMS. For large files or LOBs, target-DB/driver tests matter far more than H2 smoke checks.

### 12.5. Custom Types / Converters

Pure Java `AttributeConverter` unit tests check in-memory conversion; JPA integration tests verify the provider actually invokes the converter and stores the right SQL column type.

---

## 13. Identifiers: Case Sensitivity, Quoting, and Reserved Words

Consider:

```java
@Table(name = "Order")
@Column(name = "User")
```

Depending on dialect, `ORDER` and `USER` can be reserved keywords, and unquoted identifier case-folding differs.

### 13.1. Database Object Naming Differs

- PostgreSQL folds unquoted identifiers to lowercase.
- Other DBMSs differ on case sensitivity, catalog/schema rules, quoted identifiers, and OS filesystem case rules.
- Hibernate physical naming strategies can convert `createdAt` into `created_at`.

### 13.2. H2 Can Mask or Expose Different Naming Errors

`MODE=PostgreSQL` or `DATABASE_TO_LOWER` alters H2 behavior without guaranteeing full parity with PostgreSQL catalog case rules.

### 13.3. Practical Rules

- Use clear table and column names avoiding reserved SQL keywords.
- Standardize one naming strategy.
- Keep schema migrations and entity mappings aligned on physical names.
- Test startup with `ddl-auto=validate` on the target DB.
- Test native SQL directly on the target DB.

---

## 14. Collation, Case Sensitivity, and `UNIQUE`

Example emails:

```text
Alice@example.com
alice@example.com
```

Does a database `UNIQUE` constraint reject the second one? That depends on column collation, type, functional indexes, and the DBMS.

### 14.1. PostgreSQL

A standard `VARCHAR` column with a regular unique index behaves differently from a case-insensitive collation or `citext` extension. Case-insensitive uniqueness must be explicitly designed.

### 14.2. MySQL

Default collations are frequently case-insensitive depending on installation/schema/column settings. Two values may collide in MySQL even when an H2 test accepts both.

### 14.3. Unicode and Normalization

Vietnamese diacritics, Unicode normalization forms, and Turkish dotted/dotless `I` sort and compare differently across collations. `LOWER(...)` alone is not universal Unicode normalization across all languages.

### 14.4. Target-DB Tests

- Insert two values differing only in case.
- Test diacritics and Unicode characters.
- Verify the expected unique violation fires.
- Test `LIKE`/`ILIKE`/`LOWER` queries.
- Record collation and index settings.
- Never equate Java `String.equalsIgnoreCase` with SQL collation rules.

---

## 15. `NULL` Semantics and Sort Ordering

SQL uses three-valued logic: `TRUE`, `FALSE`, `UNKNOWN`. `NULL = NULL` does not yield `TRUE`; always check nulls with `IS NULL`.

Additionally, DBMSs differ on:

- Default placement of `NULL` in `ORDER BY ASC/DESC`.
- Syntax/support for `NULLS FIRST` / `NULLS LAST`.
- `UNIQUE` constraint behavior on multiple `NULL`s.
- Empty string `""` vs. `NULL` semantics.
- Indexing nullable columns.

### 15.1. Sorting Passes on H2 Yet Differs in Production

When paging `ORDER BY shipped_at` with many unshipped (`NULL`) rows, default NULL placement can flip across DBMSs.

### 15.2. Explicit Sort Contracts

If UX requires nulls last:

```jpql
ORDER BY
  CASE WHEN p.shippedAt IS NULL THEN 1 ELSE 0 END,
  p.shippedAt ASC,
  p.id ASC
```

This conceptual JPQL assumes `shippedAt` is mapped; native SQL offers `NULLS LAST`, though portable code should check provider/query support and verify on the target DB.

### 15.3. Empty Strings vs. `NULL`

Some DBMSs treat empty strings specially—Oracle notably treats empty character strings as `NULL` in many contexts. Never extrapolate this behavior from H2, MySQL, or PostgreSQL.

---

## 16. Boolean Types and Parameter Binding

In Java:

```java
@Column(name = "active", nullable = false)
private boolean active;
```

Databases may store this as:

- PostgreSQL `boolean`.
- MySQL `BOOLEAN` aliases/tinyint representations depending on engine/version.
- `BIT`, `NUMBER`, or `CHAR` mappings in other stacks.

### 16.1. JPQL Improves Portability

```jpql
SELECT p
FROM PaymentRecord p
WHERE p.active = true
```

The provider translates literals/bindings per dialect. In contrast, native SQL `WHERE active = TRUE` may not port cleanly everywhere.

### 16.2. Test Mappings and Native Queries Separately

A JPQL test passing on H2 does not verify native SQL boolean syntax on the target DB.

### 16.3. Nullability Matters

Primitive `boolean` cannot hold `null` in Java, whereas nullable DB columns from legacy schemas can contain `NULL`. Migration and data tests should check for legacy nulls.

---

## 17. Database Constraints: Where H2 Is Rarely Enough Proof

Production applications rely on:

- `PRIMARY KEY`.
- `FOREIGN KEY`.
- `UNIQUE`.
- `NOT NULL`.
- `CHECK`.
- `DEFAULT`.
- Generated columns.
- Partial/expression indexes.
- Deferrable constraints where supported.

### 17.1. JPA Roundtrip Tests Are Not Constraint Tests

Inserting a valid `PaymentRecord` and reading it back proves nothing about whether the DB rejects negative amounts or duplicate `external_ref` values.

### 17.2. Negative DB Tests

Directly submit invalid rows and assert the exact constraint/root cause on the target DB.

### 17.3. DBMS Constraint Enforcement Varies

Older MySQL versions historically parsed yet ignored `CHECK` constraints, whereas newer versions enforce them; H2 enforces differently again. Match your test engine and version to production.

### 17.4. FKs Can Be Disabled in Some Setups

Never assume every engine enforces foreign keys by default without checking config—SQLite notably requires explicit foreign-key pragma enforcement, and other engines have configuration flags too.

---

## 18. Transaction Isolation: Embedded DBs Easily Miss Races

A business flow:

```text
Thread A: SELECT balance = 100
Thread B: SELECT balance = 100
Thread A: UPDATE balance = 70
Thread B: UPDATE balance = 40
```

Outcome depends on locking, isolation, update predicates, and optimistic versioning.

### 18.1. H2 and PostgreSQL Have Different Engines

Even when both advertise `READ COMMITTED`, MVCC internals, lock acquisition, timeouts, and snapshot behavior differ.

### 18.2. MySQL InnoDB Differs From PostgreSQL

Default isolation levels, gap/next-key locks, deadlock detection, and phantom/locking reads differ by DBMS and config. Never infer concurrency correctness from sequential H2 tests.

### 18.3. Two-Session / Two-Transaction Testing

To test optimistic locking, lost updates, or row locks:

1. Seed and commit data.
2. Open two independent `EntityManager`s and transactions.
3. Load the same row.
4. Coordinate operation and commit ordering.
5. Assert the conflict and final committed state.
6. Clean up via rollback/reset.
7. Verify on the target DBMS and version.

### 18.4. Domain Unit Tests Are Necessary Yet Insufficient

Unit tests prove `withdraw(30)` forbids negative balances, yet cannot prove DB isolation stops two concurrent transactions from overdrawing the account.

---

## 19. `@Version` and Optimistic Locking

```java
@Version
private long version;
```

### 19.1. Functional Mapping Check

Persist, mutate, flush, and inspect version increments as a basic mapping test. Exact increment timing depends on provider and flush behavior.

### 19.2. Concurrency Test

Two persistence contexts load version `V0`; one commits an update, and the second tries to commit stale data—expecting an optimistic conflict.

### 19.3. Never Use One `EntityManager`

A single persistence context maintains an identity map, so two `find` calls return the exact same Java object rather than two independent stale snapshots.

### 19.4. Target DB Matters

Row locks, visibility rules, and exception wrapping vary across DBs. H2 checks basic provider mechanics without verifying production concurrency behavior.

---

## 20. Pessimistic Locks and `SKIP LOCKED`

JPA supports lock modes like `PESSIMISTIC_WRITE`. Generated SQL, lock timeouts, and supported features vary by DBMS.

### 20.1. H2 Tests Do Not Prove Production Lock Behavior

H2 may accept syntax or serialize accesses differently without matching PostgreSQL row locks/`SKIP LOCKED` or MySQL next-key locks.

### 20.2. Cases Requiring the Target DB

- Two writers updating the same row concurrently.
- Lock timeouts.
- Deadlocks and victim rollbacks.
- Pessimistic lock modes.
- Native `SELECT ... FOR UPDATE`.
- `SKIP LOCKED` worker queues.
- Lock scope across `JOIN`s.
- Transaction cancellation.

### 20.3. Do Not Test Concurrency Purely Sequentially

Coordinate concurrency tests with barriers/latches and bounded timeouts to avoid hangs, while ensuring each thread opens its own independent transaction and `EntityManager`.

---

## 21. Transactional DDL and Migration Engines

A migration:

```sql
ALTER TABLE payment_records ADD COLUMN source VARCHAR(20);
UPDATE payment_records SET source = 'WEB' WHERE source IS NULL;
ALTER TABLE payment_records ALTER COLUMN source SET NOT NULL;
```

This syntax leans toward PostgreSQL and is not strictly portable across all DBMSs.

### 21.1. PostgreSQL

Most DDL statements are transactional, with notable exceptions such as `CREATE INDEX CONCURRENTLY`, which cannot run inside a regular transaction block.

### 21.2. MySQL

Many DDL operations trigger implicit commits or follow version-specific atomic DDL rules; do not assume a multi-statement migration rolls back like PostgreSQL.

### 21.3. H2

H2 handles DDL transactions differently, so running migrations on H2 cannot prove rollback or partial-failure recovery on PostgreSQL or MySQL.

### 21.4. Test on the Target DB

Verify the migration tool, schema history, failed-migration state, and recovery paths against the production DBMS and version.

---

## 22. Hibernate `create-drop` Does Not Replace Migrations

A typical H2 test config:

```yaml
spring:
  datasource:
    url: jdbc:h2:mem:testdb
  jpa:
    hibernate:
      ddl-auto: create-drop
```

This generates a schema from current entity mappings—great for disposable smoke DBs.

Production, however, deploys versioned scripts:

```text
db/migration/
  V1__create_payment_records.sql
  V2__add_payment_source.sql
  V3__create_payment_indexes.sql
```

### 22.1. Common Bug

A developer adds field `source` to an entity; H2 `create-drop` automatically creates the column and integration tests pass. Production PostgreSQL lacks the column in Flyway migrations, so deployment breaks.

### 22.2. Migration-Aligned Tests

```yaml
spring:
  jpa:
    hibernate:
      ddl-auto: validate
  flyway:
    enabled: true
```

Migrations own schema creation; Hibernate validates partial mapping/schema compatibility. Never enable `ddl-auto: update` in tests claiming to verify migrations.

### 22.3. Fresh Install vs. Upgrade Path

Fresh install applies all migrations to an empty DB. Upgrade starts from an older schema populated with rows and applies pending migrations. Both paths need explicit tests once production holds data.

---

## 23. Native SQL: High Vendor Coupling Risk

PostgreSQL example:

```sql
INSERT INTO payment_records (
    external_ref, amount, status, created_at, version
) VALUES (
    ?, ?, ?, ?, 0
)
ON CONFLICT (external_ref)
DO UPDATE SET status = EXCLUDED.status;
```

### 23.1. H2 `MODE=PostgreSQL` Is Insufficient

It emulates select syntax without verifying exact conflict targets, locking contention, and atomicity like real PostgreSQL.

### 23.2. MySQL Uses a Different Upsert Strategy

`INSERT ... ON DUPLICATE KEY UPDATE` differs in syntax and edge cases. Never test a native query on H2 and claim cross-DB portability.

### 23.3. Test Native SQL Where It Will Actually Run

Use target-DB integration tests covering both fresh inserts and conflicts, multiple concurrent transactions where atomicity matters, final DB state, and error handling.

### 23.4. Prefer JPQL/Criteria When Appropriate

JPA abstracts SQL dialects for many standard queries. Still, do not twist vendor-specific features into awkward JPQL if semantics or performance suffer—isolate them in a target-DB integration suite instead.

---

## 24. JSON, Partial Indexes, and Views

PostgreSQL:

```sql
CREATE INDEX idx_payments_metadata
ON payment_records
USING GIN (metadata);
```

or:

```sql
CREATE UNIQUE INDEX uq_active_ref
ON payment_records (external_ref)
WHERE archived_at IS NULL;
```

These are advanced engine/index features; migrations and native queries must run on PostgreSQL. H2 does not faithfully reproduce GiST/GIN, JSONB, and partial indexes.

### 24.1. Annotation-Generated DDL Is Insufficient

JPA's `@Index` covers only basic standard indexes. Specialized database indexes belong in migration SQL or dedicated tooling.

### 24.2. Views, Functions, and Triggers

If queries hit views or rely on DB functions/triggers, tests must execute the migrations defining them. Hibernate schema validation does not catch all gaps here.

---

## 25. SQL Query Planners Differ

Identical JPQL:

```jpql
SELECT p
FROM PaymentRecord p
WHERE p.status = :status
ORDER BY p.createdAt DESC
```

can produce equivalent SQL while each DBMS picks a different execution plan:

- Sequential scan.
- Index scan.
- Bitmap scan.
- Nested loop / hash / merge join.
- Sort / hash aggregate.
- Parallel plan.
- Temporary disk spill.

### 25.1. H2 Benchmarks Never Predict PostgreSQL Performance

H2 runs in-process with tiny data, different caching, and zero network overhead. Fast H2 SELECTs never prove Postgres uses indexes effectively.

### 25.2. Performance Tests Need Representative Data

A 10-row query tells you nothing about a 10-million-row plan. Supply realistic cardinality, skew, indexes, updated statistics, concurrency, and row widths.

### 25.3. `EXPLAIN` on the Target DB

PostgreSQL example:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, external_ref
FROM payment_records
WHERE status = 'SETTLED'
ORDER BY created_at DESC;
```

`EXPLAIN ANALYZE` executes the query—run it only in authorized environments and volumes. On other DBMSs, use their native EXPLAIN tools.

### 25.4. Measure Both DB and Application Layers

Statement count, rows returned, network payload, p95/p99 latency, entity hydration, heap/GC pressure, pool wait, and row locks all shape request latency.

---

## 26. Connection Pools and Runtime Environments

In-memory H2 bypasses network hops, server auth, and TCP drops.

The target DBMS environment introduces:

- Connection pool limits.
- TLS/SSL authentication.
- Proxies / load balancers.
- Connection acquisition timeouts.
- Database failover.
- Server-side prepared statements.
- Socket timeouts.
- Replication lag / read replicas.
- Transaction session settings.

### 26.1. Mapping Tests Are Not Operational Tests

Passing a repository query on H2 proves nothing about production retry, failover, or pool exhaustion behavior.

### 26.2. How Container Tests Help

They exercise a real networked DBMS and real JDBC driver, surfacing connection and dialect issues early. Topology still differs from production—lacking PgBouncer, replicas, or managed TLS policies.

### 26.3. Staging or Specialized Environments

Validating failover, pooling, read/write routing, replicas, and TLS requires staging or specialized topologies beyond a single test container.

---

## 27. Matching Test Form to the Question

| Goal | Fast H2/HSQLDB | Target DB Container | Staging / Prod-Like |
|---|---|---|---|
| Domain arithmetic | No DB needed | Not needed | Not needed |
| Entity boot + basic CRUD | Good | Good | Not needed routinely |
| JPQL attribute validation | Good | Good | Rarely needed |
| Cascade / orphan baseline | Helpful | Recommended for high risk | Rarely needed |
| Native PostgreSQL SQL | Insufficient | **Required** | Based on risk |
| JSONB / GIN / partial index | Insufficient | **Required** | Rehearse at scale |
| DB timezone / precision | Partial | **Required** | When domain-critical |
| Unique / collation rules | Insufficient if DB differs | **Required** | If custom ICU/collation |
| `@Version` conflicts | Partial | **Required** | Under high concurrency |
| Deadlocks / pessimistic locks | Insufficient | **Required** | When load/topology matters |
| Flyway fresh install | Smoke only | **Required** | Deployment rehearsal |
| Upgrade migration w/ legacy data | Insufficient | **Required** | Large-data rehearsal |
| Query plans / latency | Unrepresentative | Helpful | **Required** for prod tuning |
| Backups / failover | Unsuitable | Limited | **Required** |

---

## 28. Prevent `@DataJpaTest` From Silently Swapping the DataSource

Spring Boot `@DataJpaTest` optimizes for JPA slices. Depending on version and auto-configuration, it may replace your configured datasource with an embedded DB if an embedded driver is present on the classpath.

### 28.1. The Trap

You wire up `PostgreSQLContainer` without checking the final Spring `DataSource`; the framework swaps in H2 anyway, tests pass, yet **zero tests actually touched PostgreSQL**.

### 28.2. Guard Configuration

Common safeguard:

```java
@AutoConfigureTestDatabase(
    replace = AutoConfigureTestDatabase.Replace.NONE)
```

### 28.3. Explicitly Assert the Runtime Target

Check JDBC metadata:

```java
String productName =
    connection.getMetaData().getDatabaseProductName();

assertEquals("PostgreSQL", productName);
```

Run this inside integration tests with `DataSource` and proper resource cleanup to confirm PostgreSQL is actually connected rather than guessing from properties.

### 28.4. Log Product Version

```java
String version =
    connection.getMetaData().getDatabaseProductVersion();
```

Include engine and driver metadata in diagnostics whenever behavior is version-sensitive.

---

## 29. Sample Entity for `PaymentRecord` Case Study

```java
package demo.payments;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.Objects;

@Entity
@Table(name = "payment_records")
public class PaymentRecord {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(
        name = "external_ref",
        nullable = false,
        unique = true,
        length = 80)
    private String externalRef;

    @Column(
        name = "amount",
        nullable = false,
        precision = 19,
        scale = 2)
    private BigDecimal amount;

    @Enumerated(EnumType.STRING)
    @Column(
        name = "status",
        nullable = false,
        length = 20)
    private PaymentStatus status;

    @Column(
        name = "created_at",
        nullable = false)
    private Instant createdAt;

    @Version
    @Column(name = "version", nullable = false)
    private long version;

    protected PaymentRecord() {}

    public PaymentRecord(
            String externalRef,
            BigDecimal amount,
            Instant createdAt) {

        if (externalRef == null
            || externalRef.isBlank()) {
            throw new IllegalArgumentException(
                "Reference required");
        }

        Objects.requireNonNull(amount);
        Objects.requireNonNull(createdAt);

        if (amount.signum() < 0) {
            throw new IllegalArgumentException(
                "Amount must not be negative");
        }

        this.externalRef = externalRef.trim();
        this.amount = amount;
        this.createdAt = createdAt;
        this.status = PaymentStatus.NEW;
    }

    public void settle() {
        if (status != PaymentStatus.NEW) {
            throw new IllegalStateException(
                "Only NEW payments can settle");
        }
        status = PaymentStatus.SETTLED;
    }

    public Long getId() { return id; }
    public String getExternalRef() {
        return externalRef;
    }
    public BigDecimal getAmount() { return amount; }
    public PaymentStatus getStatus() {
        return status;
    }
    public Instant getCreatedAt() {
        return createdAt;
    }
    public long getVersion() { return version; }
}
```

Enum:

```java
package demo.payments;

public enum PaymentStatus {
    NEW,
    SETTLED,
    FAILED
}
```

### 29.1. Two Layers of Responsibility

- Constructor / `settle`: pure domain rules, unit-testable without a DB.
- Annotations: identity, unique column, `NUMERIC` precision, string enum, timestamp, and optimistic version—must be tested against provider and schema.

### 29.2. PostgreSQL Is Used Here as the Target Example

If deploying to MySQL, Oracle, or SQL Server, adapt the migration SQL, JDBC driver, container type, and query/constraint tests accordingly. Never copy PostgreSQL DDL blindly as universal SQL.

---

## 30. PostgreSQL Migration for `PaymentRecord`

Example `V1__create_payment_records.sql`:

```sql
CREATE TABLE payment_records (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,

    external_ref VARCHAR(80) NOT NULL,
    amount NUMERIC(19, 2) NOT NULL,
    status VARCHAR(20) NOT NULL,
    created_at TIMESTAMP(6) WITH TIME ZONE NOT NULL,
    version BIGINT NOT NULL DEFAULT 0,

    CONSTRAINT uq_payment_records_external_ref
        UNIQUE (external_ref),

    CONSTRAINT ck_payment_records_amount
        CHECK (amount >= 0),

    CONSTRAINT ck_payment_records_status
        CHECK (status IN ('NEW', 'SETTLED', 'FAILED'))
);

CREATE INDEX idx_payment_records_status_created
    ON payment_records(status, created_at, id);
```

### 30.1. Why Explicit Schema Migrations?

They control properties Java domains cannot guarantee alone: physical SQL types, `CHECK` constraints, indexes, and schema history.

### 30.2. Hibernate `validate` Has Limits

`spring.jpa.hibernate.ddl-auto=validate` is a useful guardrail, yet cannot replace negative tests for `CHECK`/`UNIQUE` or checks on indexes and collations.

### 30.3. Timestamp Mapping Risks

Target dialects/providers may map `Instant` to a specific timestamp variant. This migration SQL is illustrative; confirm full compatibility by booting the real provider against the migrated DDL and fixing any type mismatches.

### 30.4. Do Not Treat the Demo `CHECK` as Universal for All Payment Domains

Real systems may allow refunds, negative adjustments, or additional statuses. Write constraints matching concrete business rules rather than copying blindly.

---

## 31. Testing Mapping on H2: Value and Limits

```java
@DataJpaTest(properties = {
    "spring.jpa.hibernate.ddl-auto=create-drop",
    "spring.flyway.enabled=false"
})
class PaymentRecordH2Test {

    @PersistenceContext
    EntityManager em;

    @Test
    void basicRoundTrip() {
        PaymentRecord payment =
            new PaymentRecord(
                "REF-001",
                new BigDecimal("12.50"),
                Instant.parse("2026-11-15T03:00:00Z")
            );

        em.persist(payment);
        em.flush();

        Long id = payment.getId();
        em.clear();

        PaymentRecord loaded =
            em.find(PaymentRecord.class, id);

        assertNotNull(loaded);
        assertEquals(
            "REF-001",
            loaded.getExternalRef());
        assertEquals(
            0,
            loaded.getAmount().compareTo(
                new BigDecimal("12.50")));
    }
}
```

### 31.1. Prerequisites

Requires Spring Data JPA, test dependencies, H2 JDBC driver on the test classpath, and proper entity scanning. Imports and project config are omitted here for brevity.

### 31.2. What Did the H2 Test Prove?

- Hibernate bootstrapped the mapping.
- Entity persisted and reloaded on H2.
- Basic scalar fields round-tripped.
- Provider emitted valid SQL for H2.
- L1 cache didn't mask basic reload after `clear()`.

### 31.3. What Remains Unproven?

- Full PostgreSQL Flyway migrations.
- Edge-case `NUMERIC` and timestamp behavior on PostgreSQL.
- PostgreSQL case sensitivity, uniqueness, and collations.
- PostgreSQL `CHECK` and partial indexes.
- Production locking, isolation, and deadlock mechanics.
- Native PostgreSQL SQL.
- Production query plans.
- Networked JDBC and connection pool behavior.

Label this suite **H2 smoke**, never “PostgreSQL integration proof.”

---

## 32. PostgreSQL Testcontainers With Spring Data JPA

Test slice targeting the real DBMS:

```java
package demo.payments;

import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;

import org.junit.jupiter.api.Test;

import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.boot.test.autoconfigure.jdbc.AutoConfigureTestDatabase;

import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import java.math.BigDecimal;
import java.time.Instant;

import static org.junit.jupiter.api.Assertions.*;

@DataJpaTest(properties = {
    "spring.jpa.hibernate.ddl-auto=validate",
    "spring.flyway.enabled=true"
})
@AutoConfigureTestDatabase(
    replace = AutoConfigureTestDatabase.Replace.NONE)
@Testcontainers
class PaymentRecordPostgresTest {

    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16");

    @DynamicPropertySource
    static void registerDb(
            DynamicPropertyRegistry registry) {

        registry.add(
            "spring.datasource.url",
            postgres::getJdbcUrl);
        registry.add(
            "spring.datasource.username",
            postgres::getUsername);
        registry.add(
            "spring.datasource.password",
            postgres::getPassword);
    }

    @PersistenceContext
    EntityManager em;

    @Test
    void schemaFromMigrationsSupportsRoundTrip() {
        PaymentRecord payment =
            new PaymentRecord(
                "PG-REF-001",
                new BigDecimal("12.50"),
                Instant.parse("2026-11-15T03:00:00Z")
            );

        em.persist(payment);
        em.flush();

        Long id = payment.getId();
        em.clear();

        PaymentRecord loaded =
            em.find(PaymentRecord.class, id);

        assertNotNull(loaded);
        assertEquals(
            PaymentStatus.NEW,
            loaded.getStatus());
        assertEquals(
            "PG-REF-001",
            loaded.getExternalRef());
        assertEquals(
            0,
            loaded.getAmount().compareTo(
                new BigDecimal("12.50")));
    }
}
```

### 32.1. Dependencies

Requires Spring Data JPA, test starter, PostgreSQL JDBC driver, Testcontainers JUnit5/PostgreSQL, Flyway, and the Flyway PostgreSQL database module if required by your Flyway version.

### 32.2. Why `validate`?

The provider will not alter the schema; if an entity expects a column missing from migrations, startup validation catches the drift immediately.

### 32.3. Why Not `create-drop`?

Because the goal is **testing the PostgreSQL schema produced by migrations**, not letting Hibernate invent its own schema matching Java metadata.

### 32.4. Match the Container Version to Production

`postgres:16` is illustrative. Pin the exact version family running in production, and re-run migrations whenever upgrading images.

---

## 33. Confirming the Test Actually Hits PostgreSQL

Configurations can be overridden by profiles or auto-configuration—verify the live `DataSource` directly.

```java
@Autowired
DataSource dataSource;

@Test
void usesPostgreSqlNotH2() throws SQLException {
    try (Connection connection =
             dataSource.getConnection()) {

        DatabaseMetaData meta =
            connection.getMetaData();

        assertEquals(
            "PostgreSQL",
            meta.getDatabaseProductName());
    }
}
```

Imports:

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.SQLException;

import org.springframework.beans.factory.annotation.Autowired;
```

### 33.1. Why Is This Necessary?

If a test accidentally falls back to H2, basic assertions can stay green while failing the entire purpose of target-DB verification.

### 33.2. Do Not Rely on Connection URL Strings Alone

Driver metadata, active schema, and database product name confirm the actual runtime engine. Log DB version, schema, and key settings in complex environments.

### 33.3. Do Not Confuse `javax.sql` With `javax.persistence`

`javax.sql.DataSource` is standard Java SE JDBC API still used alongside Jakarta Persistence. Modern entity annotations live under `jakarta.persistence.*`; those two packages do not follow the same migration rules.

---

## 34. `@ServiceConnection` Is Optional, Not Mandatory

Supporting Spring Boot versions offer `@ServiceConnection` for Testcontainers:

```java
@Container
@ServiceConnection
static PostgreSQLContainer<?> postgres =
    new PostgreSQLContainer<>("postgres:16");
```

### 34.1. Do Not Mix Wiring Styles Unintentionally

Pick either `@DynamicPropertySource` or `@ServiceConnection` fitting your Spring Boot version. Defining both obscures property precedence.

### 34.2. Version-Dependent

`@ServiceConnection` is not present in older Spring Boot releases and requires matching modules and auto-configuration. On older stacks, `@DynamicPropertySource` works cleanly.

### 34.3. No Need to Rewrite Whole Projects Just for One Annotation

What matters is **actually running against the target DB**, not syntactic novelty.

---

## 35. Test Physical Constraints, Not Only ORM Roundtrips

PostgreSQL amount `CHECK` example:

```sql
INSERT INTO payment_records (
    external_ref, amount, status, created_at, version
) VALUES (
    'BAD-AMOUNT',
    -1.00,
    'NEW',
    CURRENT_TIMESTAMP,
    0
);
```

The database must reject it via `ck_payment_records_amount`.

### 35.1. Why Not Construct It Through the Entity?

`PaymentRecord`'s constructor already rejects negative amounts. To verify the **database constraint**, bypass domain checks using JDBC or native SQL in the test DB.

### 35.2. Negative Tests Must Assert the Right Cause

Never assert bare `RuntimeException`, which passes on missing tables or connection drops. Inspect SQLState, constraint names, or provider/JDBC root causes.

### 35.3. PostgreSQL Transactions After Errors

A PostgreSQL transaction hitting a SQL error enters an aborted state and must roll back. Run each negative test in its own transaction rather than executing further assertions in the failed transaction.

### 35.4. `UNIQUE` and Case Sensitivity

Test two references differing only by case:

```text
Pay-ABC
pay-abc
```

Expectations follow schema business rules: case-sensitive or case-insensitive uniqueness. Align expectations with real DB collations and indexes.

---

## 36. Generated IDs and Transaction Tests

With `GenerationType.IDENTITY`:

1. Persist the payment.
2. Flush if necessary.
3. Assert ID is non-null.
4. Never hardcode `assertEquals(1L, id)`.
5. Clear persistence context.
6. Find by ID.
7. Open another transaction to verify commit visibility when contracted.
8. Test multi-insert and unique-conflict behavior per DBMS.

### 36.1. Do Not Extrapolate Sequence Behavior From H2

Under `SEQUENCE`, PostgreSQL sequence increments do not roll back with aborted transactions; never expect gapless IDs. H2 has its own sequence semantics too—verify the application contract (unique IDs, FK integrity) rather than internal sequence continuity.

### 36.2. JDBC Batching Depends on ID Strategy

If bulk throughput matters, benchmark the target DB using production identity/sequence strategies and Hibernate batching settings. H2 microbenchmarks mislead badly.

---

## 37. Testing Precision and Timestamp Boundaries on PostgreSQL

### 37.1. Precision

Seed:

```text
amount = 0.00
amount = 12.50
amount = 99999999999999999.99 (edge of NUMERIC(19,2))
```

Notice 17 integer digits and 2 decimal digits hit precision 19 / scale 2; exceeding 17 integer digits must trigger DB rejection/error handling. Test rounding/overflow either via domain-allowed inputs or direct SQL.

### 37.2. Timestamps

Test `Instant` values crossing UTC midnight/dates:

```java
Instant t = Instant.parse(
    "2026-11-15T23:59:59.123456Z");
```

Verify after `persist/clear/find` at the column's microsecond precision rather than asserting nanoseconds the DB truncates.

### 37.3. Session / JVM Timezones

Run with explicit timezone configuration; where timezones belong to the domain contract, exercise representative JVM/session zones or offsets and state expected `Instant` semantics clearly.

### 37.4. Never Let H2 Dictate Production Column Types

When production deploys migrations, those DDL scripts are the source of truth—Hibernate's auto-generated H2 DDL can differ subtly.

---

## 38. Testing Migrations on the Target DB

At minimum, maintain both paths:

**Fresh install:**

```text
Empty PostgreSQL container
        |
        v
Run all Flyway/Liquibase migrations
        |
        v
JPA validate
        |
        v
Persist/read representative entities
        |
        v
Check important constraints
```

**Upgrade path:**

```text
Schema V1 + representative legacy data
        |
        v
Apply pending V2/V3 migrations
        |
        v
Check data backfill / column transformations
        |
        v
JPA validate new mapping
        |
        v
Read/update old and new rows
```

### 38.1. H2 `create-drop` Replaces Neither Path

It builds a brand-new schema without legacy rows or historical DDL transitions.

### 38.2. Never Edit Already-Applied Versioned Migrations

If migration V2 has a bug after deployment, append V3/V4 rather than mutating V2 across shared environments so migration history and checksums stay intact.

### 38.3. Verify Data Migrations With Explicit Assertions

For instance, adding `source NOT NULL` to historical payments requires backfilling first, checking zero rows were lost, and testing compatibility. You cannot infer safe backfill from `@Column(nullable = false)`.

---

## 39. Building a Risk-Based Test Strategy

A layered pyramid:

```text
                   CODE CHANGE
                       |
                       v
             UNIT TEST - NO DATABASE
              fast domain logic tests
                       |
                       v
           EMBEDDED JPA MAPPING SMOKE
           H2/HSQLDB CRUD, JPQL basics
                       |
                       v
         TARGET DB INTEGRATION TESTS
          PostgreSQL Testcontainers
          types, constraints, JPQL,
           native SQL, transactions
                       |
                       v
            MIGRATION INTEGRATION
          fresh install + old upgrade
                       |
                       v
          STAGING/PERFORMANCE REHEARSAL
          locks, indexes, concurrency,
         real row volumes, topology
```

### 39.1. Every PR Does Not Need Full Staging Runs

Fast suites run on every commit; target-DB integration suites run in CI; heavy migration/data/load suites run on merge, release, or targeted risk triggers. Critical target-DB checks should always gate deployment.

### 39.2. Do Not Skip Target-DB Tests Because Containers Feel Slow

Reuse containers cleanly per class/suite, isolate schemas, and use cached images on CI workers while strictly preventing cross-test data leakage.

### 39.3. Never Test Against the Production Database

Use disposable DBs/containers, isolated schemas, or properly anonymized staging datasets. Negative constraint tests and `create-drop` runs must never touch production.

---

## 40. Classifying Test Cases

| Case Type | H2 | PostgreSQL Container | Notes |
|---|---|---|---|
| Simple persist/find | Yes | Representative cases | Runs fast on H2 |
| Named JPQL queries | Yes | When critical | Validates dialect/SQL |
| DTO projections | Yes | Representative cases | Constructors and types |
| Cascade + orphan removal | Yes | High-risk cases | Real FKs and DDL |
| Numeric precision | Smoke | **Mandatory if sensitive** | Boundary values |
| Timestamp + timezone | Smoke | **Mandatory if sensitive** | Driver and DB semantics |
| Enum `STRING` | Yes | Yes, with migrations | Legacy enum rows |
| `UNIQUE` / collation | Limited | **Mandatory** | Case sensitivity and Unicode |
| JSONB native SQL | Unreliable | **Mandatory** | Vendor-specific |
| `@Version` concurrency | Basic | **Mandatory per policy** | Two independent transactions |
| Pessimistic locking | Limited | **Mandatory** | Lock modes and waits |
| Flyway migrations | Insufficient | **Mandatory** | Real dialect SQL |
| Query plans / performance | Unrepresentative | Helpful | Staging with large data |
| Failover / replication | No | Single container insufficient | Dedicated environment |

---

## 41. Writing Accurate Test Reports

A complete test report captures:

```text
Test suite: PaymentRecordPostgresTest
ORM provider: Hibernate <version>
JDBC driver: PostgreSQL JDBC <version>
DBMS: PostgreSQL <version>
Schema source: Flyway migrations V1..Vn
ddl-auto: validate
Transaction strategy: Spring @DataJpaTest rollback
Fixtures: 100 payment records + boundary cases
Scenarios: roundtrip, CHECK, UNIQUE, enum, timestamp
Pass/Fail: ...
Known gaps:
  - No 10m-row query performance
  - No failover/recovery test
  - No production-specific collation rehearsal
```

### 41.1. Never Overstate Claims

“100 H2 repository tests passed” is meaningful. “100 H2 tests prove PostgreSQL production readiness” overreaches the evidence.

### 41.2. Record Key Configuration

Hibernate version, dialect, JDBC driver, SQL migrations, timezones, collations, isolation levels, container image tags, and feature flags all alter test outcomes.

---

## 42. When Does an H2 Test Create a False Positive?

Example:

1. A new mapping introduces column `payment_source`.
2. H2 tests configure `ddl-auto=create-drop`.
3. Hibernate generates the column from metadata.
4. Entities persist and reload cleanly.
5. Production migrations forgot `payment_source`.
6. Production PostgreSQL `ddl-auto=validate` or `INSERT` fails with missing column.

H2 passed because it tested **schema generated by the current ORM**, leaving the missing migration hidden.

Another example:

1. H2 collation accepts two emails differing by case.
2. Production MySQL collation treats them as duplicates.
3. H2 unit/integration tests assume inserting both succeeds.
4. Production throws a unique violation.

**Fix:** test high-risk differences on the target DBMS and lock schema creation to real migrations.

---

## 43. When Does an H2 Test Create a False Negative?

Example:

1. The app uses a PostgreSQL-native JSONB operator.
2. The native SQL works cleanly on PostgreSQL.
3. H2 cannot parse or emulate it accurately.
4. The H2 test fails.
5. A developer mistakenly believes production SQL is broken.

Here H2 simply **lacks the capability** to evaluate the feature.

### 43.1. Never Corrupt Valid Production Features to Appease H2

If PostgreSQL needs GIN/`jsonb` operators, run those integration tests on PostgreSQL while keeping H2 for vendor-neutral domain/smoke tests.

### 43.2. Separate Profiles and Suites Clearly

`PaymentH2SmokeTest` and `PaymentPostgresNativeSqlTest` answer different questions. Do not force vendor-specific SQL tests to execute on every engine.

---

## 44. Mismatches Caused by Test Setup Rather Than the DB Engine

Not every discrepancy between H2 and PostgreSQL stems from SQL dialect.

Common config differences:

- H2 uses `create-drop` while PostgreSQL runs migrations.
- Suites seed different fixture rows.
- Differing `spring.jpa.hibernate.ddl-auto` settings.
- Differing naming strategies or SQL logging configs.
- Differing JVM timezones or locales.
- Single-threaded H2 vs. concurrent PostgreSQL runs.
- Rollback-only tests vs. committed transactions.
- Caching enabled on H2 yet disabled on Postgres.
- Different PostgreSQL JDBC driver versions.

### 44.1. Fair Comparison

When isolating DBMS engine differences, hold entity code, business rules, fixture data, and assertions constant, documenting intentional test-specific overrides explicitly.

### 44.2. Yet Never Force Wrong Configs Just for Symmetry

Never replace PostgreSQL migrations with H2 auto-DDL just to make two runs “identical”—some differences are **deliberate and essential**.

---

## 45. Choosing Representative Test Fixtures

A dataset holding one payment of `amount=10.00` catches very little. Include:

- `0.00`, near-precision boundaries, and out-of-policy decimal scales.
- Long `externalRef` near the 80-character limit.
- `NULL` and empty strings if legacy data paths exist.
- Two references differing only in letter case.
- Strings with Vietnamese diacritics and broader Unicode.
- Timestamps straddling UTC midnight and carrying fractional seconds.
- New and legacy enum constants.
- Duplicate keys exercising `UNIQUE` constraints.
- Both valid and broken FK targets.
- Tied sort keys verifying tie-breakers.
- Concurrent writers hitting the same row.
- Large tables when query plans/performance are in scope.

### 45.1. Move Beyond Happy Paths

Boundary and invalid values expose cross-engine divergences far faster than ordinary records.

### 45.2. Never Put Real PII Into CI

Use synthetic or governed anonymized fixtures; never copy raw production dumps holding sensitive personal data onto developer laptops or CI logs.

---

## 46. Test Lifecycles and Cleanup

### 46.1. H2 In-Memory

Data disappears when connections close or the process stops depending on settings such as `DB_CLOSE_DELAY`. Reusing the same in-memory DB name unintentionally across suites leaks fixtures.

### 46.2. `PostgreSQLContainer`

A static container is shared across test methods in a class per JUnit/Testcontainers annotations. Spring's test rollback isolates single-transaction data, whereas committed fixtures and independent transactions require explicit cleanup.

### 46.3. Running Tests in Parallel

Multiple classes sharing one container/schema and identical business keys will race. Isolate by database, schema, distinct test prefixes, or explicit resets—never assume test rollback handles cross-transaction writes.

### 46.4. Restrict Destructive Operations to Disposable DBs

Run `ddl-auto=create-drop`, `TRUNCATE`, and destructive constraint tests strictly against dedicated disposable test databases protected by strict credential boundaries.

---

## 47. Testing Real Transaction Rollbacks

Simply persisting an entity and inspecting it before commit does not prove rollback.

Scenario:

```text
Tx A:
  insert PaymentRecord
  attempt second operation -> fails
  rollback

Tx B:
  query by external_ref
  should return no committed payment from Tx A
```

### 47.1. Spring `@DataJpaTest` Default Rollback

Convenient for isolation, yet stops tests from exercising real commits. To verify cross-transaction visibility and rollback, manage explicit transactions via `TransactionTemplate` or `TestTransaction` appropriately.

### 47.2. Never Reuse a Failed PostgreSQL Transaction

Aborted PostgreSQL transactions reject subsequent SQL until rolled back. Verify final DB state from a fresh context.

### 47.3. DB Isolation Differs From Sequential Local Tests

Evaluating target isolation requires controlled concurrent transactions rather than sequential calls on one thread/context.

---

## 48. Testing Legacy-Schema Upgrade Migrations

Suppose `PaymentRecord` V1 lacked `source`, and a new release adds `source NOT NULL`.

### 48.1. Fresh Install

Creates an empty DB and runs all migrations—proving nothing about existing V1 rows.

### 48.2. Upgrade Path

1. Apply V1.
2. Insert representative legacy payments with varied amounts, statuses, and timestamps.
3. Apply V2 adding nullable/defaulted `source`.
4. Backfill legacy rows.
5. Assert zero NULLs and accurate business values.
6. Apply V3 enforcing `NOT NULL`.
7. Boot new Hibernate mappings under `validate`.
8. Read and update legacy rows.
9. Verify schema history and checksums.

### 48.3. H2 Does Not Replace Target Migration Engines

When V2/V3 use PostgreSQL `ALTER TABLE` or index syntax, test upgrades on a PostgreSQL container (or MySQL when targeting MySQL).

---

## 49. Testing Runtime Errors on the Target Driver

Error details vary across drivers and engines:

- `SQLState` codes.
- Constraint violation causes and constraint names.
- Query timeout exceptions.
- Lock timeout and deadlock exceptions.
- Dropped connections.
- Generated key retrieval errors.
- Batch statement failure reporting.

### 49.1. Do Not Build Error Mapping Solely Against H2

If the API maps PostgreSQL unique violations to HTTP `409`, unit-test exception translation and write PostgreSQL integration tests proving the real driver exception translates accurately.

### 49.2. Do Not Expect Identical Provider Exception Classes

Spring `DataIntegrityViolationException` wraps driver errors; JPA `PersistenceException` and Hibernate exceptions differ again. Assert contract semantics and root causes without assuming portable stack traces.

---

## 50. Separating Data Correctness From Performance Tests

Functional tests ask “is the answer right?” Performance tests ask “is it fast enough within resource limits on target workloads?”

### 50.1. Embedded Tests Suit Basic Functional Checks

A 100-row H2 test verifies a JPQL filter selects the intended Orders.

### 50.2. Target DB Performance Requires More

- Representative data distributions.
- Production indexes.
- Updated table statistics.
- Real execution plans.
- Query timings.
- Network round-trip overhead.
- Concurrent query traffic.
- Connection pool behavior.
- N+1 / row multiplication checks.
- Warm vs. cold cache regimes.

### 50.3. Never Assert Tight Wall-Clock Latency in Unit Tests

Asserting `query < 50ms` flakes constantly under CI jitter. Use dedicated performance suites with statistical methodology, p95/p99 thresholds, and controlled infrastructure.

---

## 51. Practice Lab A — H2 Smoke Test

1. Configure in-memory H2 in a test profile.
2. Let Hibernate build a disposable schema.
3. Instantiate a valid `PaymentRecord`.
4. Run `persist`, `flush`, `clear`, `find`.
5. Assert status, amount, and ID.
6. Execute a JPQL filter query.
7. Log database product and driver names.
8. List what this test left unproven for PostgreSQL.

---

## 52. Practice Lab B — Compatibility Mode

1. Run H2 in default mode.
2. Run H2 with `MODE=PostgreSQL`.
3. Experiment with SQL syntax differences.
4. Observe identifier case and column names.
5. Exercise JSON/cast/function calls supported by H2.
6. Note unsupported or unemulated features.
7. Run the same native query on real PostgreSQL.
8. Compare semantics beyond syntax parsing.
9. Summarize where compatibility mode helps and where it hits hard limits.

---

## 53. Practice Lab C — PostgreSQL Testcontainers

1. Add Testcontainers PostgreSQL and JUnit dependencies.
2. Boot `PostgreSQLContainer` matching production's version family.
3. Wire the datasource via `@DynamicPropertySource`.
4. Disable test datasource auto-replacement.
5. Execute Flyway migrations.
6. Enable `ddl-auto=validate`.
7. Run `persist/flush/clear/find`.
8. Assert DB product name equals `PostgreSQL`.
9. Record JDBC driver and DB versions.
10. Compare coverage against the H2 test.

---

## 54. Practice Lab D — `NUMERIC` Precision and Scale

1. Map `amount` as `BigDecimal` to `NUMERIC(19,2)`.
2. Test `12.50`.
3. Test boundary value with 17 integer digits and 2 fractional digits.
4. Test overflow past precision.
5. Test inputs with 3 decimal digits.
6. Contrast `BigDecimal.equals` vs. `compareTo`.
7. Run across both H2 and PostgreSQL.
8. Document where each engine rounds, rejects, or errors.
9. Align business policy and DB constraint.

---

## 55. Practice Lab E — Timezones

1. Map `Instant createdAt`.
2. Seed timestamps carrying fractional seconds.
3. Run under JVM timezone `UTC`.
4. Test under `Asia/Ho_Chi_Minh`.
5. Run `persist/flush/clear/find`.
6. Compare `Instant` up to expected column precision.
7. Inspect SQL column values and DB session timezone.
8. Contrast H2 and PostgreSQL behavior.
9. Document offset/normalization policy.
10. Cover DST transition edge cases where applicable.

---

## 56. Practice Lab F — Collation and `UNIQUE`

1. Create `UNIQUE(external_ref)` on PostgreSQL.
2. Insert `Pay-ABC`.
3. Insert `pay-abc`.
4. Observe current collation behavior.
5. Design case-insensitive uniqueness if business logic demands it.
6. Test diacritics and Unicode variations.
7. Run on H2/MySQL if available.
8. Compare discrepancies.
9. Inspect root cause on unique violations.
10. Never assume Java case-folding matches SQL collations.

---

## 57. Practice Lab G — Enums and Native Types

1. Persist `PaymentStatus.NEW` via `STRING` mapping.
2. Inspect raw SQL string stored.
3. Seed a legacy value removed from the Java enum.
4. Observe read behavior.
5. Design data migration or transitional mapping code.
6. Test a `CHECK` constraint restricting allowed values.
7. If using PostgreSQL native enums, test dialect/migration differences explicitly.
8. Never rely solely on H2 `create-drop`.

---

## 58. Practice Lab H — Concurrency and Locking

1. Seed and commit a `PaymentRecord`.
2. Open two independent `EntityManager`s.
3. Load the same version.
4. Commit an update in Transaction A.
5. Update the stale entity in Transaction B.
6. Assert optimistic conflict.
7. Test `PESSIMISTIC_WRITE` if required by the app.
8. Observe lock timeout/deadlock behavior per DBMS.
9. Compare H2 vs. PostgreSQL.
10. Assert final committed DB state.

---

## 59. Practice Lab I — Native SQL Upsert

1. Write PostgreSQL `ON CONFLICT` upsert SQL.
2. Test fresh insert.
3. Test update on conflict.
4. Test transaction rollback.
5. Test concurrent upserts under high risk.
6. Execute on PostgreSQL container.
7. Try H2 compatibility mode to see its limitations.
8. Never alter valid production SQL solely to pass H2.
9. Define clean repository/API boundaries for native queries.

---

## 60. Practice Lab J — Migration Drift

1. Build an H2 mapping test with `create-drop`.
2. Add JPA field `source`.
3. Confirm the H2 test stays green.
4. Run the PostgreSQL migration suite with `validate`.
5. Deliberately omit adding `source` to migrations.
6. Confirm the migration suite fails.
7. Add the Flyway migration.
8. Test fresh install.
9. Test upgrade from V1 with legacy data.
10. Document why H2 gave a false positive.

---

## 61. Practice Lab K — Query Plans

1. Seed substantial `PaymentRecord` rows on PostgreSQL.
2. Create an index on `(status, created_at)`.
3. Run `EXPLAIN` / `EXPLAIN ANALYZE` safely.
4. Record rows, scan operators, sorts, and buffers.
5. Compare against the query without an index in a disposable DB.
6. Compare query latencies.
7. Run the same logic on H2.
8. Explain why PostgreSQL query plans cannot be inferred from H2.
9. Measure p95/p99 under load testing if available.

---

## 62. Practice Lab L — Risk-Based Test Matrix

1. Inventory all entity mappings.
2. Annotate basic fields, associations, and converters.
3. List all native SQL and vendor-specific features.
4. List constraints, data migrations, and concurrency requirements.
5. Rank risks by business impact and likelihood of DB drift.
6. Assign DB-free unit tests.
7. Assign fast H2 tests.
8. Assign PostgreSQL container tests.
9. Assign upgrade and staging tests.
10. Configure CI gates.
11. Document known gaps and owners.

---

## 63. Troubleshooting Table

| Symptom | Likely Cause | Fix |
|---|---|---|
| H2 passes; PostgreSQL fails with missing column | ORM `create-drop` hid missing migration | Use Flyway + `validate` |
| JPQL passes on H2; native SQL fails Postgres | Dialect/schema discrepancy | Test native SQL on target |
| JSONB operator fails on H2 | H2 lacks full support | Run PostgreSQL integration test |
| Unique violation differs across DBs | Collation / case sensitivity differences | Design explicit constraint semantics |
| `BigDecimal` scale differs | Numeric mapping / DB conversion | Test precision boundaries on target |
| Timestamp shifts hours | Timezone / session / JDBC mismatch | Standardize and test `Instant` |
| Generated IDs behave differently | `IDENTITY` vs. `SEQUENCE` differences | Test ID strategy on target DB |
| Optimistic conflict never triggers | Test shares EM/tx or misconfigured `@Version` | Use two contexts/transactions |
| Pessimistic lock test behaves oddly | Engine / isolation difference | Run target concurrency suite |
| H2 rejects PostgreSQL DDL | Vendor-specific DDL syntax | Do not run prod DDL through H2 |
| Testcontainers boots yet H2 runs | `@DataJpaTest` replaced datasource | Set `Replace.NONE` + assert metadata |
| Hibernate `validate` passes yet `CHECK` missing | `validate` ignores `CHECK` rules | Write DB negative tests |
| Post-failure SQL fails in PostgreSQL | Transaction in aborted state | Roll back and open fresh context |
| CI tests flake under parallel DB use | Shared schema or business keys | Isolate schemas and fixtures |
| Fast in H2, slow in production | Differing query plans, data volume, network | Use `EXPLAIN` + staging |
| In-memory DB vanishes mid-test | H2 lifecycle settings | Configure `DB_CLOSE_DELAY` properly |
| PostgreSQL container fails to boot | Docker / image / env issue | Inspect CI/Testcontainers diagnostics |
| Flyway checksum mismatch | Edited already-applied migration | Add new version / reconcile history |
| App crashes on deploy startup | Unapplied or misordered migration | Add deployment gate / `validate` |
| SQL error translation fails | JDBC driver / vendor code differences | Test error paths on target driver |

---

## 64. Checklist Before Claiming “JPA Is Tested”

| Question | Requires Clear Answer |
|---|---|
| Which DBMS ran the tests? | H2 / PG / MySQL / ... |
| Exact DBMS and JDBC driver versions? | Recorded |
| Embedded or in-memory? | Never conflated |
| How was the schema built? | `create-drop` vs. migrations |
| Hibernate / JPA provider version? | Recorded |
| Active SQL dialect? | Recorded |
| Did tests use the production engine? | Required if claiming target compatibility |
| Did Spring silently swap the datasource? | Verified via metadata |
| Did CRUD roundtrips `flush` and `clear`? | Yes |
| Were generated IDs tested? | Yes |
| Were precision/scale boundaries tested? | Where applicable |
| Were timestamps and timezones tested? | Where applicable |
| Were UUID/JSON/array/native types checked? | Target DB test |
| Were collation, Unicode, and case checked? | Target DB test |
| Were nullable/`UNIQUE`/`CHECK`/`FK` checked? | Negative tests |
| Were fresh-install migrations tested? | Yes |
| Were legacy-data upgrade migrations tested? | Yes, if prod holds existing data |
| Did migration tests avoid ORM auto-DDL? | Yes |
| Were two-transaction locks/conflicts tested? | Where concurrency matters |
| Were SQL query plans/latency checked? | Where SLAs apply |
| Were fixture distributions representative? | Yes |
| Is CI reproducible? | Versions pinned |
| Are test data and cleanup isolated? | Yes |
| Are destructive tests barred from prod DB? | Yes |
| Are limitations and known gaps documented? | Yes |

---

## 65. Misconceptions to Avoid

### 65.1. “In-Memory and Embedded Mean the Same Thing”

False. An embedded DB can be file-backed; a server DBMS also maintains memory caches. Process deployment model and storage persistence are orthogonal axes.

### 65.2. “H2 `MODE=PostgreSQL` Means We Are Testing PostgreSQL”

False. Syntax compatibility omits PostgreSQL's engine, JDBC driver, isolation, index types, and extension semantics.

### 65.3. “Portable JPQL Guarantees Identical Behavior on Every DB”

Not completely. Column types, collations, NULL ordering, functions, constraints, and transaction semantics still diverge.

### 65.4. “Passing `create-drop` Mapping Tests Means Migrations Are Valid”

False. The ORM can silently generate columns absent from production Flyway migrations.

### 65.5. “Hibernate `validate` Checks Every Constraint and Index”

False. Dedicated DB constraint and index tests remain necessary.

### 65.6. “An H2 Integration Test Proves Concurrency Safety”

False. H2 transaction isolation and locking do not represent all DBMSs.

### 65.7. “Testcontainers Is Too Slow, So Skip It”

Not necessarily. Keep fast unit/H2 suites separate while running targeted container suites in CI.

### 65.8. “Declaring `PostgreSQLContainer` Guarantees Tests Use PostgreSQL”

Not if datasource auto-replacement or misconfiguration swaps in H2. Verify runtime JDBC metadata.

### 65.9. “Rewrite Native SQL to Be H2-Compatible So Tests Pass”

Never compromise valid vendor-specific features—run those tests on the intended engine instead.

### 65.10. “10 Rows Are Enough to Benchmark Query Performance”

False. Cardinality, query plans, and locking change dramatically with scale.

### 65.11. “`@DataJpaTest` Default Rollback Proves Real Commit Behavior”

False. Some defects surface only at commit or across separate transactions.

### 65.12. “`BigDecimal` Works in Java, So SQL Precision Doesn't Matter”

False. `NUMERIC` precision/scale and JDBC bindings must be verified on the target DB.

### 65.13. “String Uniqueness on H2 Matches MySQL Collations”

False. Collations and case sensitivity differ significantly.

### 65.14. “Using UTC `Instant` in Java Guarantees Zero DB Shift”

False. Column types, driver/session timezones, and precision still matter.

### 65.15. “One Target-DB Container Perfectly Simulates Production”

False. Replicas, TLS, load, optimizer statistics, data skew, failover, and network topology still differ.

### 65.16. “Any H2 Test Failure Means Production Code Is Broken”

Not necessarily. H2 may simply lack support for valid target dialect syntax or features.

---

## 66. Review Questions

1. How does an embedded database differ from an in-memory database?
2. Does H2 file mode become PostgreSQL?
3. Does `PostgreSQLContainer` run the real PostgreSQL DB engine?
4. Why not use a single database type for every test?
5. When does a domain unit test need a database?
6. What does an H2 JPA smoke test prove?
7. What does an H2 test leave unproven for production?
8. What are the limits of H2 compatibility mode?
9. Why do providers generate different SQL per dialect?
10. How does `IDENTITY` differ from `SEQUENCE`?
11. Should tests assert generated IDs equal `1`?
12. What is the maximum integer digit count for `NUMERIC(19,2)`?
13. How does `BigDecimal.equals` differ from `compareTo`?
14. How do `timestamp with time zone` and `timestamp without time zone` differ in intent?
15. Why must timezones and precision be tested on the target DB?
16. Does Java `EnumType.STRING` automatically build complete DB `CHECK` constraints?
17. When does renaming an enum value require data migration?
18. Why is H2 insufficient for testing PostgreSQL `JSONB`?
19. What mapping tests do UUIDs and native arrays require?
20. Why can table and column naming differ across DBMSs?
21. How does collation affect `UNIQUE` constraints?
22. Why can `'Alice'` and `'alice'` behave differently in H2 vs. MySQL?
23. Is default `NULL` ordering identical across all DBs?
24. Is an empty SQL string always equivalent to `NULL`?
25. Are boolean column literals portable in native SQL?
26. Why do `CHECK` constraints require negative DB tests?
27. Does a Java constructor rejecting negative amounts prove a DB `CHECK` exists?
28. Does `READ COMMITTED` behave identically across two DBMSs?
29. Why do concurrency tests require two `EntityManager`s?
30. Which engine must pessimistic locking tests target?
31. What transaction restriction applies to PostgreSQL `CREATE INDEX CONCURRENTLY`?
32. Does MySQL DDL rollback behave identically to PostgreSQL?
33. Where should native PostgreSQL `UPSERT` queries be tested?
34. Why can't H2 query plans predict PostgreSQL plans?
35. When can `@DataJpaTest` swap out your datasource?
36. How do you prevent datasource auto-replacement?
37. How do you prove the runtime DB product is actually PostgreSQL?
38. Why are migrations + `validate` better than `create-drop` for checking production schemas?
39. How do fresh-install and upgrade-path migration tests differ?
40. How can an H2 test produce a false positive?
41. How can an H2 test produce a false negative?
42. When is even a single PostgreSQL container insufficient?
43. Which versions and configs belong in test reports?
44. How must negative constraint tests handle transaction cleanup?
45. Why never run destructive schema/constraint tests on production DBs?
46. How do you keep suites fast while verifying dialect-specific behavior?
47. Which test tier evaluates connection pools and failover?
48. What precautions apply when running SQL `EXPLAIN ANALYZE`?
49. How does a risk-based test matrix help teams?
50. Design three suites for `PaymentRecord`: pure Java, H2 mapping smoke, and PostgreSQL migrations/concurrency, listing assertions and known gaps.

---

## 67. Summary

| What Needs Verification | Appropriate Evidence Source |
|---|---|
| Domain logic / `BigDecimal` math | Pure Java unit tests, no DB |
| Basic JPA bootstrap / repository CRUD | Fast embedded DB |
| Deployment-faithful provider mapping | Target DB container |
| PostgreSQL/MySQL/Oracle-specific SQL | Matching target DBMS |
| `NUMERIC`/timezone/UUID/JSON behavior | Target driver + DB |
| `UNIQUE`/`FK`/`CHECK`/collation | Negative DB integration tests |
| Concurrency / locks / isolation | Multi-transaction target DB |
| Production schema compatibility | Real migrations + Hibernate `validate` |
| Legacy data upgrades | Upgrade-path integration tests |
| Query plans / index latency | Target DB with representative volumes |
| Failover / replication / topology | Staging / specialized environment |

### Closing Decision Diagram

```text
             NEED TO TEST JPA / DATABASE
                            |
                            v
                 Pure Java domain rule only?
                      /               \
                    YES                NO
                     |                  |
                     v                  v
                UNIT TEST          Depends on SQL,
                  NO DB         provider, or relations?
                                   /         \
                                 NO          YES
                                  |           |
                                  v           v
                            Fake/mock     BASIC CRUD ONLY?
                            if suitable     /        \
                                          YES         NO
                                           |           |
                                           v           v
                                      H2 smoke     TARGET DB
                                           |      integration
                                           |           |
                                           v           v
                                 Involves migrations, native SQL,
                                  locks, types, or collations?
                                           |
                                          YES
                                           |
                                           v
                                    Real PostgreSQL /
                                     MySQL / ... in
                                       container
                                           |
                                           v
                                 Involves production scale,
                                  failover, or online DDL?
                                     /            \
                                   YES             NO
                                    |               |
                                    v               v
                                 Staging       CI covers
                                rehearsal        per risk
                                            |
                                            v
                                  Document known gaps,
                                  engine/version/config
```

**Final principle:** Embedded DBs like H2 provide rapid verification of basic mappings and repository logic, yet their results must never be extrapolated to another DBMS without evidence. Differences between embedded and target databases span **SQL dialects, data types, numeric precision, timezones, collations, constraints, generated IDs, transaction isolation, locking, DDL, and query optimizers**. Sound JPA test design never forces one database to answer every question: use **DB-free unit tests** for domain rules, **embedded smoke tests** for quick feedback, **Testcontainers with the target DBMS** for mappings/SQL/migrations/concurrency, and **staging rehearsals** for large-scale operational risks. Before declaring “tests pass,” always ask: **which engine passed, how was the schema built, which versions and configs ran, and what remains unproven?**

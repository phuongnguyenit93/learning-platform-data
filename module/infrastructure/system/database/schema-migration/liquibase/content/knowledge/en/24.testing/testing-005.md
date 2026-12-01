# Limitations of Using H2 Instead of Production Databases

## 1. Why Is Testing Liquibase Only with H2 Insufficient?

In the `DATABASE_SCHEMA_MIGRATION_LIQUIBASE` module, Liquibase manages schema and data changes through changelogs, changesets, preconditions, checksums, and deployment history. When integrating with Spring Boot, teams need to verify migrations across multiple environments and in CI/CD. H2 is a lightweight, fast-starting relational database written in Java, so it is commonly used in test profiles to boot the application context and test repositories.

However, if production runs PostgreSQL, MySQL, Oracle, or SQL Server, a migration passing on H2 **does not prove the migration will pass on the production DBMS**. Each database engine has its own SQL syntax, data types, DDL handling, transactions, locking, metadata, and default behaviors. H2 is only partially compatible with other engines.

For example, a changeset creating a `JSONB` column, using a PostgreSQL partial index, or invoking an Oracle-specific function may succeed in production yet fail on H2. The reverse also happens: SQL accepted by H2 may be rejected or interpreted differently by the production DBMS.

This lesson explains the appropriate scope for H2, differences that commonly break migrations, the limits of compatibility modes, and how to supplement testing with the actual production DBMS. After this lesson, you will be able to:

- Choose the right test types for H2 versus production databases.
- Identify risks across SQL, DDL, transactions, data types, constraints, and locking.
- Design Liquibase tests using Testcontainers or a same-engine database.
- Verify both empty databases and upgrades from older schema versions.
- Structure CI/CD to catch migration bugs prior to release.

## 2. Which Test Types Suit H2?

H2 offers clear strengths:

- Fast startup with no per-developer database server installation needed.
- Can run in-memory, making it convenient to create a fresh database per test.
- Integrates smoothly with Java, JDBC, and Spring frameworks.
- Useful for verifying Spring context wiring, basic ORM mappings, and portable SQL queries.
- Supports fast testing of simple Liquibase changesets using common, DBMS-agnostic change types.

H2 is suitable for verifying:

1. Whether Spring Boot reads the right root changelog configuration.
2. Whether the root changelog and included files exist on the classpath.
3. Whether portable changesets create basic tables and columns.
4. Whether repositories perform standard CRUD operations.
5. Whether services process data properly once the test schema initializes.
6. Whether tests isolate data between test cases.

H2 is most useful when the question is **whether application logic works with a basically compatible relational database**. When the question is **whether Liquibase builds the right schema and data on PostgreSQL/MySQL/Oracle/SQL Server**, you must test on that actual engine.

### 2.1. Distinguishing Application Testing from Migration Testing

| Objective | Can H2 Help? | Production DBMS Required? |
|---|---|---|
| Pure service tests without specific SQL dependencies | Yes | Usually no |
| Repository tests using portable SQL | Potentially | Supplemental tests recommended |
| Verifying root changelog loads | Potentially | Production artifact verification required |
| Verifying simple `createTable`/`addColumn` | Potentially | Yes, before accepting a release |
| Verifying `JSONB`, sequences, DBMS-specific functions | Insufficient | Yes |
| Verifying DDL transactions and implicit commits | Insufficient | Yes |
| Verifying real locking and concurrency | Insufficient | Yes |
| Verifying execution plans, indexes, and performance | Insufficient | Yes |
| Verifying migration from an older schema version | Partial simulation | Real DBMS required |
| Verifying production privileges, schemas, and metadata | Insufficient | Yes |

You do not need to abandon H2 simply because it does not mirror production perfectly. Use it for fast tests within its proper scope, alongside a dedicated testing layer on a real DBMS.

## 3. H2 Is Not a Complete Emulation of a Production DBMS

A database management system is not just an SQL executor. It also contains its own parser, type system, transaction manager, optimizer, catalog metadata, locking, and compatibility rules.

```text
Application / Liquibase
        |
        v
JDBC driver + SQL / metadata API
        |
        v
Real DBMS
  - parser and type system
  - transactions / DDL
  - catalogs / schemas
  - locks / concurrency
  - optimizer / execution plan

H2 compatibility mode simulates only part of the behavior
and does not replace the production DBMS.
```

Two databases may accept the exact same SQL statement yet produce different outcomes in data types, defaults, locks, or transactions. A test passing on H2 is proof for H2; it is only indirect evidence for production.

## 4. Differences in SQL and DDL Syntax

DBMS engines differ in:

- Identity and auto-increment declarations.
- Sequence creation and sequence value retrieval.
- Syntax for renaming columns, tables, indexes, or constraints.
- Syntax for conditional/partial or concurrent indexes.
- Syntax for adding constraints with immediate vs. deferred validation.
- Defining views, materialized views, triggers, and stored procedures.
- Writing upserts/merges.
- Handling schemas, catalogs, and quoted identifiers.

SQL accepted by H2 is not necessarily valid on the target DBMS. PostgreSQL-specific SQL may fail on H2 even when the changelog is valid for production.

### 4.1. Examples of DBMS-Specific Syntax

PostgreSQL supports engine-specific types and syntax such as `JSONB`, `ON CONFLICT`, and specialized index options. MySQL has its own auto-increment syntax, collations, and DDL behaviors. Oracle has its own type system, sequences, and packages. SQL Server has its own identity syntax, schemas, and functions.

Standard Liquibase change types abstract many common changes, yet cannot eliminate all differences. When using `sql` or `sqlFile` changes, teams must test the SQL on the target DBMS.

### 4.2. Compatibility Mode Does Not Prove Compatibility

Example H2 URL:

```properties
spring.datasource.url=jdbc:h2:mem:liquibase-test;MODE=PostgreSQL;DB_CLOSE_DELAY=-1
```

`MODE=PostgreSQL` can make H2 accept extra syntax or alter certain rules. It does not provide PostgreSQL's full parser, types, catalogs, functions, transactions, or optimizer. The same applies to other compatibility modes.

Treat modes as a convenience that minimizes tweaks for some tests, not as a substitute for PostgreSQL in CI.

## 5. Differences in Data Types and Data Conversions

The type system is a frequent source of bugs when migrations move from H2 to a production DBMS.

| Group | Examples | What to Verify |
|---|---|---|
| Strings | `VARCHAR`, `TEXT`, `CLOB`, collation | Length, comparisons, encoding, and limits |
| Numbers | `NUMERIC`, `DECIMAL`, `NUMBER`, `BIGINT` | Precision, scale, rounding, and overflow |
| Temporal | `TIMESTAMP`, `TIMESTAMP WITH TIME ZONE`, `DATE` | Time zones, precision, and storage |
| Boolean | `BOOLEAN`, `BIT`, substitute types | Values and JDBC mapping |
| JSON | `JSON`, `JSONB` | Native types, operators, and indexes |
| Binary | `BLOB`, `BYTEA`, `VARBINARY` | Size limits and read/write behavior |
| UUID | `UUID`, `CHAR(36)`, `RAW` | Native types, formatting, and indexes |
| Arrays/enums | Arrays, native enums, or lookup tables | Syntax, mapping, and constraints |

For example, H2 might accept an approximate type while PostgreSQL requires a specific native type. If a migration uses `JSONB`, H2 tests cannot verify PostgreSQL JSON operators or GIN indexes.

Similarly, tests using simple date/time values may miss timezone or precision issues when production uses different timestamp semantics. Create boundary fixtures such as `NULL` values, large numbers, offset timestamps, and Unicode strings to test on a real DBMS.

### 5.1. Data Types Are More Than Names

Even when two DBMS engines both support `VARCHAR(100)`, collation, case sensitivity, trailing whitespace, and encoding rules can differ. `NUMERIC(10,2)` may handle rounding or overflow differently in certain expressions.

Never conclude a migration is compatible merely because a schema diff shows matching column names and type labels. Test actual data, constraints, and query results.

## 6. Differences in DDL and Transactions

A Liquibase change is typically executed per changeset and can run inside a transaction when both the DBMS and statement types allow it. However, **not all DBMS engines share the same transaction behavior for DDL**.

Examples:

- PostgreSQL supports transactional DDL for many common operations, though special statements have restrictions inside transaction blocks.
- MySQL implicitly commits many DDL operations; do not assume DDL can be rolled back like DML.
- Oracle enforces implicit commits around many DDL statements.
- SQL Server supports transactional DDL for many operations, though behavior depends on statement type and system state.
- H2 may behave differently from the production DBMS, so H2 transaction tests do not prove DDL rollback works in production.

### 6.1. `runInTransaction` Does Not Wrap the Entire Changelog

Example:

```yaml
databaseChangeLog:
  - changeSet:
      id: 100-add-customer-status
      author: migration-team
      runInTransaction: true
      changes:
        - addColumn:
            tableName: customer_account
            columns:
              - column:
                  name: status_code
                  type: varchar(20)
```

`runInTransaction` governs the individual changeset's transaction within engine limits. It does not turn the entire changelog into a single transaction. Earlier changesets may already be committed when a later changeset fails.

When setting `runInTransaction: false`, know exactly which statements may have committed before a failure. Never use this flag to bypass an uninvestigated DDL error.

### 6.2. Testing Partial Failures on the Exact DBMS

An important test is intentionally failing a changeset after several statements have already run. Afterward, confirm:

- Which changesets were recorded in `DATABASECHANGELOG`.
- Which objects remain in the actual schema.
- Whether data was partially updated.
- Whether the lock was released.
- Where the next run resumes and whether it is safe.

H2 may not reproduce production partial DDL or implicit commit behavior. Run this test on the target engine or an equivalent test environment.

## 7. Differences in Constraints and Data Integrity

DBMS engines can vary in:

- When foreign keys and check constraints are evaluated.
- Support for deferring constraints until transaction end.
- `NULL` semantics inside unique indexes.
- Handling duplicates when creating unique constraints.
- Cascade rules on delete/update.
- Validating constraints on large tables.
- Constraint naming and identifier length limits.

A migration creating a unique index might pass on H2 yet fail in production because real data contains duplicates or `NULL` semantics differ. Small test datasets also hide issues that appear across millions of production rows.

Example precondition before adding a unique constraint:

```yaml
databaseChangeLog:
  - changeSet:
      id: 110-add-unique-customer-email
      author: migration-team
      preConditions:
        - onFail: HALT
        - sqlCheck:
            expectedResult: "0"
            sql: |
              SELECT COUNT(*)
              FROM (
                SELECT email
                FROM customer_account
                WHERE email IS NOT NULL
                GROUP BY email
                HAVING COUNT(*) > 1
              ) duplicates
      changes:
        - addUniqueConstraint:
            tableName: customer_account
            columnNames: email
            constraintName: uq_customer_email
```

The query and change type must be tested on the target DBMS. If `NULL` semantics or collations differ, duplicate detection queries must also align with business requirements and the real engine.

## 8. Differences in Identifiers, Schemas, and Metadata

An often overlooked issue is how DBMS engines store table/column names and metadata:

- Case-folding rules and quoted identifiers.
- Default schemas and search paths.
- Auto-generated constraint/index names.
- Identifier length limits.
- Catalog metadata returned by the JDBC driver.
- Visibility permissions for tables, views, sequences, and constraints.
- Privileges to create/alter objects inside specific schemas.

An unquoted table name may be stored according to engine-specific folding rules. A query using quoted uppercase identifiers might work on H2 yet fail to locate the object on PostgreSQL, or vice versa.

Liquibase `snapshot`, `diff`, `status`, and creating `DATABASECHANGELOG`/`DATABASECHANGELOGLOCK` all depend on database metadata. Testing on H2 does not verify production account privileges or schema metadata.

### 8.1. Inspecting the Actual Schema

Do not check only whether a table exists. Confirm the right schema/catalog, column names and types, nullability and defaults, primary keys, unique constraints, foreign keys, check constraints, indexes and column ordering, views, sequences, dependent objects, and the location/privileges of Liquibase metadata tables.

Metadata queries against `information_schema` can vary across DBMS engines. Write target-engine queries or use JDBC metadata where appropriate, while still verifying outcomes on a real database.

## 9. Indexes, Locking, and Performance Cannot Be Inferred from H2

H2 does not reflect production load, concurrency, or execution plans. Critical differences include:

- Index creation methods and table lock modes during builds.
- Conditional/partial indexes, expression indexes, or specialized index types.
- Lock escalation, deadlocks, and timeouts.
- Isolation levels and MVCC.
- Optimizer statistics and execution plans.
- Table rewrite costs when adding columns/defaults or changing types.
- Support for online/concurrent DDL execution.

A migration adding an index on a large table may complete near-instantaneously on H2 due to tiny test data, yet take minutes and hold locks in production. Migration performance testing therefore requires near-realistic datasets and a real DBMS.

For example, PostgreSQL offers `CREATE INDEX CONCURRENTLY`, which carries special transaction limits. You cannot determine `runInTransaction` settings or failure behavior for this statement from H2 tests alone.

## 10. Compatibility Modes: Benefits and Limits

H2 supports modes simulating common syntax and behaviors of other databases. They can be helpful when migrating legacy test suites closer to production configuration, sanity-checking common SQL syntax, or smoothing obvious SQL differences.

However, modes do not reproduce full DBMS parsers and syntax, native types/functions/operators/extensions, DDL transactions/implicit commits, locking/concurrency, catalogs/schemas/JDBC metadata, optimizers/execution plans/performance, or roles/grants/security behavior.

Therefore, never treat a mode as the sole proof of compatibility. If a migration contains engine-specific SQL, run it against the real DBMS.

### 10.1. Do Not Make Production Changelogs Depend on H2 Just to Pass Tests

A harmful anti-pattern is adding an H2-specific changeset to avoid test failures while production runs a different changeset with diverging logic. This creates two distinct schema paths, making green tests fail to validate the real deployment path.

When a change genuinely differs per DBMS, declare the `dbms` attribute intentionally and test each branch on its matching DBMS. When syntax differs but semantics match, prefer portable change types where possible or isolate reviewed engine-specific SQL.

## 11. Configuring H2 for Fast Testing with Spring Boot

Example `application-test.yaml`:

```yaml
spring:
  datasource:
    url: jdbc:h2:mem:liquibase-test;DB_CLOSE_DELAY=-1;DB_CLOSE_ON_EXIT=FALSE
    username: sa
    password:
    driver-class-name: org.h2.Driver
  liquibase:
    enabled: true
    change-log: classpath:/db/changelog/db.changelog-master.yaml
  jpa:
    hibernate:
      ddl-auto: validate
```

Meaning:

- `jdbc:h2:mem` creates an in-memory database.
- `DB_CLOSE_DELAY=-1` keeps the database alive after the last connection closes during the JVM lifetime.
- `DB_CLOSE_ON_EXIT=FALSE` prevents H2 from closing via shutdown hooks when tests need explicit lifecycle control.
- Liquibase still executes the changelog against H2.
- Hibernate validates entity mappings against the Liquibase-created schema.

This setup is handy for fast checks, provided its limitations are understood:

1. Databases can outlive individual tests when sharing a name in the same JVM.
2. Parallel tests can collide on the same database if sharing a URL.
3. H2 may accept SQL that production rejects.
4. Changesets with `dbms: postgresql` will not run on H2; tests may silently miss objects without careful assertions.
5. Tests do not prove DDL, transactions, or indexes behave like production.

To isolate tests, assign distinct database names per suite/context or reset cleanly. Avoid sharing a single in-memory database across unrelated tests.

### 11.1. Do Not Disable Liquibase in Migration Tests

If a test's goal is checking migrations, never set `spring.liquibase.enabled=false` and generate the schema via Hibernate `ddl-auto=create`. Doing so bypasses the changelog and fails to test the real deployment path.

You may disable Liquibase in pure unit tests that need no database, whereas migration tests must enable Liquibase and verify the changelog's actual results.

## 12. Testcontainers: Running the Real DBMS in Integration Tests

Testcontainers launches real databases in containers for testing. For PostgreSQL, tests use a PostgreSQL image; for MySQL, a matching MySQL image. This tests Liquibase with the exact production engine and automates cleanly in CI.

Advantages:

- SQL and DDL execute on the real DBMS.
- Native types, constraints, sequences, functions, and metadata match production closely.
- Locking, transactions, and rollbacks can be tested on the target engine.
- Fresh databases are created per test run, reducing dependency on developer machine setups.
- CI runs the exact same workflow as local machines wherever a container runtime is available.

Testcontainers still does not guarantee an exact production clone: image versions, extensions, collations, tuning, memory, storage, networking, and data volumes can differ. Pin images/versions close to production and configure required extensions.

### 12.1. PostgreSQL Integration Test Example

Example using JUnit 5, Spring Boot, and Testcontainers:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@SpringBootTest
class LiquibaseMigrationIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired
    JdbcTemplate jdbcTemplate;

    @Test
    void migrationCreatesStatusColumn() {
        Integer count = jdbcTemplate.queryForObject(
            """
            SELECT COUNT(*)
            FROM information_schema.columns
            WHERE table_schema = current_schema()
              AND table_name = 'customer_account'
              AND column_name = 'status_code'
            """,
            Integer.class
        );

        assertThat(count).isEqualTo(1);
    }
}
```

This is an illustrative skeleton; projects must add compatible Testcontainers JUnit Jupiter and PostgreSQL dependencies. `@DynamicPropertySource` is supported by Spring Test; newer Spring Boot versions may choose `@ServiceConnection`. Pin images to the production version or an approved digest rather than floating `latest` tags.

### 12.2. Checking `DATABASECHANGELOG` Alongside Schema

Beyond checking the column, tests should confirm the changeset was recorded:

```java
@Test
void liquibaseRecordsAppliedChangeset() {
    Integer count = jdbcTemplate.queryForObject(
        """
        SELECT COUNT(*)
        FROM databasechangelog
        WHERE id = '100-add-customer-status'
          AND author = 'migration-team'
        """,
        Integer.class
    );

    assertThat(count).isEqualTo(1);
}
```

This example assumes the default metadata table in the current schema. If your project configures a custom schema or table name, adjust queries accordingly. Checking history alone is insufficient; verify both schema and data effects.

## 13. Testing Migrations from Empty Databases and Older Versions

Running a changelog from an empty database is necessary but insufficient. Production typically upgrades from an existing schema carrying data and history.

### 13.1. Fresh Install

1. Provision an empty production-engine DBMS.
2. Run the root changelog from scratch.
3. Confirm all expected changesets applied.
4. Inspect schemas, constraints, indexes, views, and metadata.
5. Inspect seed/reference data if applicable.
6. Run representative application queries.

Fresh install catches include-order errors, missing files, dependencies, and initial schema assumptions.

### 13.2. Upgrade Path

1. Provision a database from an older release or prepared snapshot.
2. Load representative data with `NULL` values, duplicates, legacy codes, and foreign-key relationships.
3. Run Liquibase using the new release's changelog.
4. Verify mappings and post-backfill data.
5. Verify new constraints and indexes.
6. Verify changeset history and checksums.
7. Run application compatibility smoke tests.

Upgrade paths commonly catch bugs invisible to fresh installs, such as backfills choking on legacy data, unique constraints hitting duplicates, or orphaned FKs.

### 13.3. Testing Multiple Releases

For major changes, test upgrade paths from multiple supported schema versions rather than a single baseline. If production may still sit on release N-2, verify the new changelog upgrades cleanly from that state or document explicit upgrade prerequisites.

You do not need to enumerate every theoretical release combination; choose realistic supported states per rollout policy.

## 14. Testing Preconditions and Realistic Data

Preconditions form part of migration logic. Tests should cover:

- Passing precondition: changeset runs and produces expected effects.
- Failing precondition with `HALT`: migration stops without falsely marking the changeset executed.
- `CONTINUE` or `MARK_RAN`: behavior matches the designed policy.
- `NULL` values, duplicates, orphans, and unmapped codes.
- Boundary large datasets, Unicode strings, timestamps, and high-precision numbers.

Example precondition checking for orphans prior to adding an FK:

```yaml
databaseChangeLog:
  - changeSet:
      id: 120-add-customer-status-fk
      author: migration-team
      preConditions:
        - onFail: HALT
        - sqlCheck:
            expectedResult: "0"
            sql: |
              SELECT COUNT(*)
              FROM customer_account c
              WHERE c.status_code IS NOT NULL
                AND NOT EXISTS (
                  SELECT 1
                  FROM account_status s
                  WHERE s.code = c.status_code
                )
      changes:
        - addForeignKeyConstraint:
            constraintName: fk_customer_status
            baseTableName: customer_account
            baseColumnNames: status_code
            referencedTableName: account_status
            referencedColumnNames: code
```

The precondition query must run cleanly on the target DBMS. Testing only on H2 can yield different outcomes due to SQL, schema, or collation differences. Test custom SQL preconditions on the production engine.

## 15. Testing Rollbacks and Mid-Execution Failures

Rollbacks also depend on the DBMS. A `DROP COLUMN`, `ALTER TABLE`, or DML rollback can exhibit different transactional behavior between H2 and production.

A rollback suite should verify:

1. Rollback SQL is generated properly via the appropriate preview command.
2. Rollback operations execute cleanly on the target DBMS.
3. Post-rollback schema matches expected state.
4. Data is restored accurately or irreversible parts are documented.
5. `DATABASECHANGELOG` reflects post-rollback history per Liquibase semantics.
6. The older application works with the post-rollback schema if that is a goal.

Additionally, simulate a failing changeset after an earlier changeset succeeded. Inspect history, partial DDL/DML, and locks. H2 cannot substitute for this test when production uses implicit commits or engine-specific DDL behavior.

Do not assume rolling back multiple changesets forms a global transaction. Evaluate per changeset and DBMS.

## 16. Testing Concurrency, Locking, and Multiple Instances

In-memory H2 rarely mirrors how a production database handles multiple clients, concurrent processes, network drops, and server-side locks. To test migration concurrency:

- Use the production DBMS inside a container or lab environment.
- Launch two Liquibase processes in a controlled manner against the same database.
- Observe `DATABASECHANGELOGLOCK`.
- Confirm two processes do not run the same changeset concurrently.
- Simulate timeouts or killed processes in a lab environment.
- Confirm stale locks are handled safely only after verifying no active process remains.

Concurrency tests must examine more than the Liquibase lock; also consider whether external DBAs or scripts can alter schemas concurrently. Liquibase locks do not coordinate tools that bypass Liquibase.

If the system runs multiple Spring Boot replicas, evaluate running a dedicated migration job prior to rollout. Single-context H2 tests cannot demonstrate multi-replica lock contention and wait times.

## 17. Two-Tier Database Strategy for Spring Boot

A practical strategy keeps H2 for fast checks while adding integration tests on the production DBMS:

| Tier | Database | Scope |
|---|---|---|
| Unit tests | None or mocks | Pure logic, domain mapping |
| Fast integration | H2 | Basic wiring, portable repositories, rapid startup |
| Migration integration | Testcontainers or real DBMS | Running changelogs, preconditions, DDL/DML |
| Upgrade/rollback tests | Production DBMS, representative data | Legacy upgrades, rollbacks, partial failures |
| Staging validation | Production-like configuration | Privileges, extensions, dataset scale, and timing |

You do not need to run every test against a real database. Place engine-specific and migration tests in the appropriate tier to balance speed and reliability.

### 17.1. Test Profiles Must Be Explicit

Example `application-test.yaml` for fast tests:

```yaml
spring:
  datasource:
    url: jdbc:h2:mem:fast-test;DB_CLOSE_DELAY=-1
    username: sa
    password:
  liquibase:
    enabled: true
    change-log: classpath:/db/changelog/db.changelog-master.yaml
```

Example `application-migration-test.yaml`:

```yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:/db/changelog/db.changelog-master.yaml
```

Testcontainers integration tests supply the real DBMS URL, username, and password via dynamic properties. Never allow the migration test profile to silently fall back to H2 if a container fails to start; tests must fail explicitly rather than switching engines.

### 17.2. Avoid Silent H2 Fallbacks

Misconfigurations can let Spring Boot auto-select H2 when H2 is on the classpath and the production-test URL fails to bind. Tests then pass while actually running against H2.

In migration tests, assert the actual URL, driver, and DBMS product from logs or metadata checks. If targeting PostgreSQL, verify database product metadata equals PostgreSQL rather than trusting the profile name alone.

## 18. CI/CD: Verifying the Right DBMS Before Release

A pipeline can enforce the following gates:

```text
Commit changelog
      |
      v
Parse / validate / code review
      |
      v
Fast tests (H2)
      |
      v
Start production DBMS engine (ephemeral)
      |
      v
Fresh install + upgrade path
      |
      v
Precondition / data migration / rollback tests
      |
      v
Verify schema + DATABASECHANGELOG
      |
      v
Review SQL / duration / locks / permissions
      |
      v
Approve release
      |
      v
Deploy to staging / production
```

Principles:

1. **Pin DBMS version:** use an image/instance matching production, including required extensions and settings.
2. **Use the exact artifact:** test the changelog packaged in the deployable artifact, not a separate copy.
3. **Test both fresh and upgrade:** empty databases and old-release snapshots.
4. **Test representative data:** include duplicates, `NULL` values, orphans, and realistic volumes.
5. **Review SQL previews:** inspect `update-sql` and rollback previews with matching version/config.
6. **Verify privileges:** ensure migration and runtime accounts hold appropriate grants.
7. **Check locks/timeouts:** especially for DDL on large tables.
8. **No silent fallbacks:** if the real DBMS container fails to start, fail the pipeline instead of falling back to H2.
9. **Post-checks:** verify schema, data, history, and application readiness.
10. **Keep logs secure:** never leak credentials into artifacts or console output.

If production uses a managed database service with specialized extensions or settings, standard containers may still fall short. Include validation on a production-like staging or equivalently configured ephemeral database.

## 19. Common Bugs When Testing Only with H2

| Symptom | Possible Cause | Improvement |
|---|---|---|
| H2 test passes, production syntax error | SQL/DDL differs by DBMS | Run migration integration on the real engine |
| H2 rejects `JSONB` or custom functions | Native features unemulated | Use Testcontainers with the target DBMS |
| Migration passes yet locks production | Small H2 dataset and different locking | Test with representative data; measure duration and locks |
| H2 rollback passes, production fails to revert DDL | Transaction semantics differ | Test rollback on the production engine |
| Test skips `dbms: postgresql` changesets | H2 fails DBMS filter | Run dedicated PostgreSQL tests; assert expected schema |
| Test schema differs from production | Hibernate `ddl-auto=create` or Liquibase disabled | Enable Liquibase and verify real changelog |
| Test passes despite accidentally hitting H2 | Profile fallback or unbound URL | Assert database product name and driver |
| Constraint fails in production | Real data has duplicates/orphans/`NULL` | Run upgrade tests with representative legacy data |
| Table/column naming mismatch | Different identifier/schema folding rules | Inspect metadata on the real DBMS |
| Migration runs too slowly | Index/rewrite/locking behavior not simulated | Benchmark on production-like engine and scale |
| Multiple replicas contend on locks | Single-instance H2 test | Test concurrency against a real DBMS server |
| Staging diverges from production | Differing versions, extensions, collations, or configs | Standardize environments and track differences |

Passing H2 tests is a healthy signal for the fast test tier. It should never serve as the sole criterion for approving a production migration.

## 20. Hands-On Exercise: Comparing H2 and PostgreSQL on the Same Changelog

**Objective:** Run one root changelog on both H2 and PostgreSQL to observe key differences. Execute on test databases only, never production.

### Step 1. Create Portable Changesets

Create basic changesets using `createTable`, `addColumn`, primary keys, and unique constraints. Ensure the root changelog is packaged on the classpath.

### Step 2. Run on H2

- Configure a test profile using in-memory H2.
- Enable Liquibase.
- Boot the Spring context.
- Verify tables, columns, constraints, and `DATABASECHANGELOG` records.
- Note which change types ran.

### Step 3. Run the Same Artifact on PostgreSQL

- Use Testcontainers or a PostgreSQL test instance.
- Pin the image/version to match production.
- Pass URL and credentials via dynamic properties.
- Execute the exact same root changelog.
- Inspect schema and history.

### Step 4. Add a DBMS-Specific Change

For example, use PostgreSQL `JSONB`, an expression index, or a custom function. Run on PostgreSQL and observe that H2 cannot validate this change. If the changelog uses `dbms` filters, confirm changesets are selected properly per engine.

### Step 5. Test Legacy Data

Load rows with `NULL` values, duplicates, and unmapped status codes. Run preconditions and backfills. Verify results on PostgreSQL and compare with business expectations.

### Step 6. Test Rollback and Failures

Test rollback on the PostgreSQL lab instance; build an intentionally failing changeset and inspect partial application, history, and locks. Document any behavioral differences from H2.

### Step 7. Verify CI

Ensure the pipeline never skips the PostgreSQL tier if containers are unavailable. If production uses another DBMS, add that engine to the migration test matrix.

**Completion criteria:** You can explain what H2 verifies versus what it cannot verify; the same changelog is tested on the production DBMS; and migration, data, rollback, and history results are backed by evidence.

## 21. Checklist for Choosing Between H2 and Production DBMS

- [ ] H2 is used strictly for clearly scoped fast tests.
- [ ] Compatibility modes are never used as full proof of DBMS compatibility.
- [ ] Migration tests enable Liquibase and execute the real root changelog.
- [ ] Hibernate never generates schemas in place of changelogs during migration tests.
- [ ] Tests run against the exact production DBMS or equivalent engine environment.
- [ ] DBMS, driver, extensions, collations, and production-like settings are pinned/documented.
- [ ] DDL, transactions, partial application, and rollback are tested on the target engine.
- [ ] Data types, identifiers, schemas, constraints, indexes, and native features are tested.
- [ ] Representative legacy data covers preconditions and backfills.
- [ ] Both fresh installs and upgrades from older releases are tested.
- [ ] Lock/concurrency tests run when architecture involves multiple processes/replicas.
- [ ] Tests assert the exact DBMS/driver to prevent silent H2 fallbacks.
- [ ] CI runs migration tests before release; failures block rollout.
- [ ] Post-migration schema, data, and `DATABASECHANGELOG` checks pass.
- [ ] Staging or an equivalent environment validates remaining configuration differences.

**Conclusion:** H2 accelerates Spring Boot, repository, and basic portable changeset testing, but it cannot faithfully emulate a production DBMS. Differences in SQL, data types, DDL transactions, constraints, metadata, locking, and performance can let migrations pass on H2 yet fail in live deployment. Keep H2 in the fast testing tier and add migration integration tests against the true production engine via Testcontainers or equivalent test databases. Only when fresh installs, upgrade paths, data, rollbacks, and history are verified on the target DBMS does a team hold strong enough evidence to release a migration.

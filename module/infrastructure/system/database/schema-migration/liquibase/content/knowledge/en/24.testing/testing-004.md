# Testing with Testcontainers Against Real DBMS Engines

A Liquibase migration may execute cleanly on H2 or a mocked database yet fail on a production DBMS. Differences in data types, DDL syntax, transactions, indexes, constraints, sequences, locking, and catalog metadata often surface only when running on the actual DBMS. Therefore, migration testing requires an integration layer using a **real database inside a container**, created and torn down automatically with the test lifecycle.

**Testcontainers** enables Java tests to start PostgreSQL, MySQL, MariaDB, and other services via containers, point the application or Liquibase at the container-provided endpoint, and inspect schema, data, and migration history. This verifies behaviors that mocks or H2 cannot adequately represent.

This lesson belongs to the **Testing** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module. The goal of the module is to understand how to manage schema and data changes with changelogs, changesets, preconditions, checksums, and deployment history; and to practice verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. This lesson focuses on testing Liquibase using Testcontainers with real DBMS engines—covering container setup, Spring Boot integration, verifying fresh installs and upgrades, failure testing, rollbacks, locking, and data isolation across tests.

## 1. Why Do We Need a Real DBMS in Migration Testing?

H2 is useful for fast checks or simple application logic, but it cannot guarantee behavior matching PostgreSQL, MySQL, Oracle, or SQL Server. For example:

- Data types, numeric precision, timestamps, and booleans differ.
- `ALTER TABLE`, identity/sequence, index, and constraint syntax differ.
- Some DBMS engines support transactional DDL while certain DDL statements commit implicitly.
- PostgreSQL's `CREATE INDEX CONCURRENTLY` has special transaction constraints.
- Identifier naming, schema, catalog, and case-sensitivity rules differ.
- Lock handling, deadlocks, timeouts, and isolation levels differ.
- JDBC drivers return differing metadata and types.
- SQL functions, triggers, procedures, and delimiters depend on the DBMS.

A migration working on H2 is not guaranteed to run on PostgreSQL. Conversely, SQL valid on PostgreSQL may have no direct syntactic equivalent on MySQL.

| Testing Approach | What It Verifies Well | Limitations |
|---|---|---|
| Unit test with mocks | Configuration selection logic, result handling, mapping | Executes no real DDL/DML |
| H2 in-memory | Fast schema smoke checks and repository logic | Does not accurately represent production DBMS |
| Testcontainers with real DBMS | SQL, datatypes, constraints, indexes, JDBC, Liquibase runtime | Requires Docker/container runtime and startup time |
| Testing on staging | Integration close to deployment environment | Consumes resources, data, and time; slower feedback |

You do not necessarily need to remove H2 from all tests. Use each layer for its intended purpose, but critical changesets must be verified on the real DBMS where the system will be deployed.

## 2. How Does Testcontainers Work?

Testcontainers provides a Java API to launch and manage containers for testing. For a PostgreSQL test:

1. JUnit starts a PostgreSQL container from the chosen image.
2. The container creates a dedicated test database and user.
3. Testcontainers exposes the JDBC URL, username, and password.
4. Spring Boot configures its `DataSource` from those connection details.
5. Liquibase executes the changelog during Spring context initialization.
6. Tests query the database to verify schema, data, and `DATABASECHANGELOG`.
7. After the test suite, the container is stopped and removed according to its lifecycle.

~~~mermaid
flowchart TD
    A["JUnit starts integration test"] --> B["Testcontainers starts DBMS"]
    B --> C["Provides JDBC URL and credentials"]
    C --> D["Spring Boot creates DataSource"]
    D --> E["Liquibase runs changelog"]
    E --> F["Test checks schema, data, history"]
    F --> G["JUnit finishes"]
    G --> H["Container cleaned up per lifecycle"]
~~~

The key point is that both the application and Liquibase connect to **the database inside the container**, not a local database or H2 configured by default in another profile.

## 3. Preparing Test Dependencies

For a Maven project using JUnit 5, dependencies typically include:

- Spring Boot test starter.
- Testcontainers JUnit Jupiter integration.
- The Testcontainers module matching the DBMS, e.g. PostgreSQL.
- The matching DBMS JDBC driver on the runtime/test classpath.
- Liquibase core already used by the application.

Example Testcontainers dependencies:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.testcontainers</groupId>
            <artifactId>testcontainers-bom</artifactId>
            <version>TESTCONTAINERS_VERSION</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>

    <dependency>
        <groupId>org.testcontainers</groupId>
        <artifactId>junit-jupiter</artifactId>
        <scope>test</scope>
    </dependency>

    <dependency>
        <groupId>org.testcontainers</groupId>
        <artifactId>postgresql</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

`TESTCONTAINERS_VERSION` is a placeholder; replace it with a pinned Testcontainers version compatible with your project's Java, JUnit, and Spring Boot versions. Manage modules via the Testcontainers BOM to prevent version drift between `junit-jupiter` and `postgresql`.

If the project uses Spring Boot dependency management, avoid overriding individual module versions already managed by the BOM. The JDBC driver must exist on the application or test runtime classpath according to how `DataSource` is configured.

## 4. Selecting a DBMS Image Matching Production

PostgreSQL example:

~~~java
@Testcontainers
class LiquibasePostgresIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16.4-alpine")
            .withDatabaseName("liquibase_test")
            .withUsername("test_user")
            .withPassword("test_password");
}
~~~

The image in the example is an illustration. Projects should pick the exact major/minor version or approved image digest matching production and security update policy.

Avoid the `latest` tag for critical migration tests, because the underlying image can shift over time and cause the same commit to yield different results. Record DBMS and Testcontainers versions in test configuration for reproducibility.

### 4.1. Use the Exact DBMS, Not Just the Same SQL Family

If production runs PostgreSQL, use a PostgreSQL container. If production runs MySQL, use a MySQL container; if it runs MariaDB, test MariaDB rather than assuming complete MySQL equivalence.

When supporting multiple DBMS engines, each DBMS needs its own test suite or test matrix. A passing PostgreSQL test does not prove SQL changesets targeting Oracle or SQL Server are correct.

### 4.2. Starting Containers Requires Docker or a Compatible Runtime

Developer workstations and CI runners must have Docker Engine or a Testcontainers-supported container runtime configured properly. If the daemon is unreachable, tests fail before Liquibase ever runs.

Never silently skip tests in CI pipelines tasked with validating migrations. If local machines lack Docker, developers may run other test groups locally, while release-gating pipelines must run real-DBMS integration tests.

## 5. Connecting Spring Boot to a PostgreSQL Container

A common approach uses the Testcontainers JUnit 5 extension and Spring `@DynamicPropertySource` to inject the JDBC URL into Spring Boot:

~~~java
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
class LiquibasePostgresIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16.4-alpine")
            .withDatabaseName("app_test")
            .withUsername("test_user")
            .withPassword("test_password");

    @DynamicPropertySource
    static void configureDatasource(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
        registry.add("spring.liquibase.enabled", () -> true);
        registry.add(
            "spring.liquibase.change-log",
            () -> "classpath:/db/changelog/db.changelog-master.yaml"
        );
    }

    @Autowired
    JdbcTemplate jdbcTemplate;

    @Test
    void migrationCreatesCustomerTable() {
        Boolean exists = jdbcTemplate.queryForObject(
            "SELECT to_regclass('public.customer') IS NOT NULL",
            Boolean.class
        );

        assertThat(exists).isTrue();
    }
}
~~~

In this example:

- The container is declared `static`, scoping its lifetime to the test class.
- `@DynamicPropertySource` registers datasource properties once Testcontainers exposes the endpoint.
- Liquibase shares the application's `DataSource` unless a dedicated Liquibase datasource is configured.
- Spring Boot runs Liquibase before test methods execute, following auto-configuration lifecycle.
- `JdbcTemplate` queries the exact database the migration just updated.

Ensure the test class sits under the application's component-scan scope or points to the appropriate Spring Boot configuration. The changelog must actually reside on the test classpath.

### 5.1. Spring Boot 3.1+ and `@ServiceConnection`

Spring Boot 3.1 and later can integrate with Testcontainers via `@ServiceConnection` when `spring-boot-testcontainers` is added. Example:

~~~java
@Container
@ServiceConnection
static final PostgreSQLContainer<?> postgres =
    new PostgreSQLContainer<>("postgres:16.4-alpine");
~~~

This allows Spring Boot to generate connection details directly from the container. When using `@ServiceConnection`, you do not need to duplicate corresponding datasource properties via `@DynamicPropertySource` in the same configuration if the service connection already provides them.

Choose one connection style clearly and consistently. Do not configure the same properties via both dynamic properties and service connections in ways that obscure final effective values.

## 6. Fresh Install Testing: A Completely Empty Database

Fresh install tests the path from an empty database to the schema/data required by the release.

A test should verify much more than Spring context startup:

- Required tables exist.
- Columns have exact types, nullability, and defaults.
- Primary keys, foreign keys, and unique/check constraints are accurate.
- Indexes have valid definitions and states.
- Required views/sequences/functions exist.
- Reference data is loaded properly.
- `DATABASECHANGELOG` records expected changesets.
- `DATABASECHANGELOGLOCK` is released after migration.

Example assertion:

~~~java
@Test
void migrationCreatesExpectedSchemaAndHistory() {
    Boolean tableExists = jdbcTemplate.queryForObject(
        "SELECT to_regclass('public.customer') IS NOT NULL",
        Boolean.class
    );
    assertThat(tableExists).isTrue();

    Integer columnCount = jdbcTemplate.queryForObject(
        "SELECT COUNT(*) FROM information_schema.columns " +
        "WHERE table_schema = 'public' " +
        "AND table_name = 'customer' " +
        "AND column_name = 'email'",
        Integer.class
    );
    assertThat(columnCount).isEqualTo(1);

    Integer changesetCount = jdbcTemplate.queryForObject(
        "SELECT COUNT(*) FROM databasechangelog " +
        "WHERE id = ? AND author = ?",
        Integer.class,
        "001-create-customer",
        "database-team"
    );
    assertThat(changesetCount).isEqualTo(1);
}
~~~

Table, column, changeset, and schema names in the example must be replaced with your project's actual names. On PostgreSQL, unquoted identifiers fold to lowercase; if your project uses quoted identifiers or custom schemas, adjust queries accordingly.

## 7. Verifying Data Types, Constraints, and Indexes

Testcontainers is valuable because tests can query real DBMS catalogs rather than checking entity mappings alone.

PostgreSQL example checking columns:

~~~sql
SELECT column_name, data_type, is_nullable,
       column_default
FROM information_schema.columns
WHERE table_schema = 'public'
  AND table_name = 'customer'
ORDER BY ordinal_position;
~~~

Checking constraints:

~~~sql
SELECT conname, contype
FROM pg_constraint
WHERE conrelid = 'public.customer'::regclass
ORDER BY conname;
~~~

Checking indexes:

~~~sql
SELECT indexname, indexdef
FROM pg_indexes
WHERE schemaname = 'public'
  AND tablename = 'customer'
ORDER BY indexname;
~~~

For unique indexes, check not only the index name; verify columns, column order, predicate, and unique flag. For foreign keys, check referenced tables/columns as well as `ON DELETE`/`ON UPDATE` actions if business logic relies on them.

Do not blindly compare full catalog dumps if the DBMS auto-generates constraint names or metadata varies slightly across versions. Assert the attributes meaningful to the application.

## 8. Testing Data Migrations and Seed Data

Migrations do more than build schemas. Changesets may run `loadData`, `loadUpdateData`, or SQL backfills.

Example checking reference data after Liquibase runs:

~~~java
@Test
void seedDataIsLoaded() {
    Integer count = jdbcTemplate.queryForObject(
        "SELECT COUNT(*) FROM country WHERE code IN ('VN', 'JP', 'US')",
        Integer.class
    );

    assertThat(count).isEqualTo(3);

    String name = jdbcTemplate.queryForObject(
        "SELECT name FROM country WHERE code = 'VN'",
        String.class
    );

    assertThat(name).isEqualTo("Viet Nam");
}
~~~

For data migrations, verify:

- Before/after row counts under business conditions.
- No duplicate primary/unique keys.
- No orphaned foreign key references.
- Accurate transformed values, including `NULL`, empty strings, and timezones.
- Old data not lost unintentionally.
- Re-running normal `update` does not duplicate rows.
- New data satisfies invariants the application relies upon.

A test checking only `count == 3` is insufficient if those three rows could hold wrong codes. Assertions must verify both keys and critical values.

## 9. Testing Upgrades from a Previous Version

Fresh install and upgrade are distinct paths. A production database typically carries years of changeset history and data; testing only from an empty database misses bugs triggered by legacy data.

A reliable upgrade test should:

1. Start a clean DBMS container.
2. Apply the previous release's changelog or restore a fixture created from the prior release database.
3. Load representative data, including edge cases and legacy records.
4. Run the current release's changelog on the same database.
5. Verify new changesets apply properly.
6. Verify old data is preserved or transformed as required.
7. Verify new constraints/indexes do not fail on legacy data.
8. Inspect `DATABASECHANGELOG` to ensure history was neither re-run nor lost.

Key point: when running the previous release followed by the new release, **identities of old changesets must remain stable**. Do not create two master changelogs at different paths that cause Liquibase to treat the same changeset as a distinct identity. Use the exact historical artifacts/paths or fixtures prepared per project convention.

### 9.1. Legacy Data Needed in Fixtures

For example, a pre-migration `customer` table might contain:

- `NULL` emails if the old schema allowed them.
- Duplicate emails if no unique constraint existed yet.
- Empty strings or whitespace.
- Unicode strings.
- Timestamps across different timezones.
- Missing reference records because the old system lacked FKs.

If the new release adds `NOT NULL` or unique constraints, tests must prove cleanup/backfill happens prior to adding those constraints. An empty database will not catch these bugs.

## 10. Testing Preconditions

Preconditions guard changesets against running in unsuitable database states. Testcontainers lets you test conditions against real DBMS catalogs and data.

Example precondition requiring a table to exist:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 010-add-customer-status
      author: database-team
      preConditions:
        - onFail: HALT
        - onError: HALT
        - tableExists:
            tableName: customer
      changes:
        - addColumn:
            tableName: customer
            columns:
              - column:
                  name: status
                  type: VARCHAR(20)
~~~

Tests should cover at least two scenarios:

- Table exists: changeset runs and the `status` column appears.
- Table does not exist: migration stops under `HALT` policy rather than falsely marking success.

With `onFail=MARK_RAN`, test both branches: when the precondition passes, the change executes; when the precondition fails, the changeset is recorded per policy while the change itself is skipped. Never check only that `DATABASECHANGELOG` has a row; verify the matching schema state.

## 11. Testing Rollbacks on a Real DBMS

Rollback behavior can depend on transactions and DBMS DDL capabilities. Testcontainers verifies reversal SQL on the exact engine.

A test workflow:

1. Start a container and run `update` up to the tag/changeset under test.
2. Verify post-migration schema/data.
3. Run rollback SQL preview or target rollback scope.
4. Execute rollback on the dedicated test database.
5. Verify objects were reverted.
6. Verify data was not unexpectedly lost.
7. Where meaningful, run `update` again to test re-applicability.

Commonly used Liquibase commands:

~~~bash
liquibase validate
liquibase update
liquibase rollback-count-sql --count=1
liquibase rollback-count --count=1
~~~

Commands must be configured with the container's JDBC URL and matching changelog. Command names/options depend on the Liquibase version. Run `rollback-count` only on confirmed test databases; never treat this command as a default for production.

### 11.1. Do Not Assume Every DBMS Rolls Back DDL Identically

PostgreSQL supports transactional DDL for many operations, yet `CREATE INDEX CONCURRENTLY` carries transaction restrictions. Some DBMS engines auto-commit DDL or behave differently on rollback. Thus, rollback tests should also cover mid-changeset errors when a migration contains multiple operations.

For data changes that cannot be inverted cleanly, test backups/forward-fixes instead of writing reversal SQL that looks symmetric yet corrupts business data.

## 12. Testing Checksums and Changeset History

Liquibase uses `DATABASECHANGELOG` to identify applied changesets and track checksums/execution types.

Tests can verify:

- New changesets record accurate `ID`, `author`, and `filename`.
- Old changesets do not re-execute during normal updates.
- Checksums do not drift unintentionally across released artifacts.
- `runAlways`/`runOnChange` behave as intended.
- `mark-next-changeset-ran` or `onFail=MARK_RAN` writes expected history without executing changes.
- History and actual schema state do not diverge.

Example:

~~~sql
SELECT id, author, filename, md5sum,
       exectype, dateexecuted, orderexecuted
FROM databasechangelog
ORDER BY orderexecuted;
~~~

Do not assert checksums by hard-coding literal `MD5SUM` strings in tests unless there is a very specific, version-controlled reason. Typically verify changeset identity, `EXECTYPE`, and update behavior; checksum formats are managed by Liquibase across versions.

A history row alone does not prove SQL created the expected schema. Always pair `DATABASECHANGELOG` assertions with schema/data assertions.

## 13. Testing Locking and Concurrent Migration Processes

`DATABASECHANGELOGLOCK` coordinates Liquibase processes sharing a lock scope. Testcontainers can run two processes against the same database container to verify lock waiting and error handling.

A controlled concurrency test should:

- Use the same database, changelog identity, and lock table.
- Launch two Liquibase runners near-simultaneously.
- Observe one process acquiring the lock while the other waits.
- Verify changesets apply only once during normal update flow.
- Verify the lock is released upon successful completion.
- Simulate process failure in a separate test and inspect state before retrying.

Avoid fixed sleeps to assert timing. Use latches/barriers, logs, or state signals to synchronize tests. Never assert that process B waited an exact number of milliseconds; timing varies with CI load and environment.

Concurrency tests become flaky if multiple test methods share one schema simultaneously. Run them separately, isolate databases/schemas, and limit parallelism when testing lock behavior.

## 14. Isolating Databases and Data Across Tests

A fresh container per test method maximizes isolation but can be slow due to repeated DBMS startups. A `static` container per test class runs faster, though tests share schema and data.

Common strategies:

| Strategy | Advantages | Risks / Usage |
|---|---|---|
| One container per class | Starts once; fits tests sharing a migration set | Must clean up data between tests |
| One container per method | High isolation | Slow; heavy CPU/RAM usage |
| One container, separate database per test | Strong history and schema isolation | Requires managing database creation/deletion |
| One container, separate schema per test | Lighter than separate databases | Must configure default schema and isolated history/lock tables |
| Suite-wide shared container | Fast | Requires careful lifecycle, Spring context caching, and concurrency management |

For migration tests, giving each scenario a clean database is usually clearer than running multiple tests on an accumulated `DATABASECHANGELOG`.

### 14.1. Data Cleanup Must Not Arbitrarily Wipe Migration History

If you only need to reset business data between tests, use transaction rollback for test data or `TRUNCATE` appropriate tables. Never delete `DATABASECHANGELOG` to make a database "look fresh" while the schema still exists.

To test fresh install, create a new database or container. To test upgrade, rebuild the prior version's state. Never reuse a migrated schema with mismatched history.

## 15. Container Lifecycle and Spring TestContext Caching

Testcontainers JUnit Jupiter supports static containers (one per class) and instance containers (one per test instance). Spring TestContext caches `ApplicationContext` instances to speed up execution across test classes.

This creates a pitfall: a cached Spring context may retain a `DataSource` pointing at the previous class's container, which was stopped when that class finished. A subsequent test class reusing the cached context will then hit a dead endpoint.

Mitigations depend on architecture:

- Use a base test class sharing container and context with compatible lifecycles.
- Manage containers via Spring beans / Spring Boot Testcontainers integration.
- Configure context caching and lifecycle explicitly.
- Use `@DirtiesContext` only when context refresh is truly necessary; avoid overusing it since it slows tests down.
- Never shut down a container while a cached context still holds connections to it.

If tests run in parallel, specify which containers/databases are shared and which data could contend. Unclear lifecycles frequently create intermittent bugs that surface only in CI.

## 16. Testing Multiple DBMS Engines via a Test Matrix

If a module supports multiple DBMS engines, maintain a test matrix by DBMS/version:

| DBMS | Container/Module | Test Focus |
|---|---|---|
| PostgreSQL | `PostgreSQLContainer` | DDL, JSON/UUID, sequences, indexes, concurrent DDL |
| MySQL | `MySQLContainer` | Data types, `AUTO_INCREMENT`, constraints, DDL behavior |
| MariaDB | `MariaDBContainer` | MariaDB-specific compatibility and driver behavior |
| Oracle | Approved Oracle container/image | Sequences, identity, PL/SQL, schemas/identifiers |
| SQL Server | `MSSQLServerContainer` | T-SQL, schemas, identity, and transactions |

Image usage may be subject to licensing, registry access, CPU architecture, or configuration constraints. Use organization-approved images pinned near production versions.

Do not run every DBMS in every single test method. Partition tests by changeset scope and DBMS support; PostgreSQL-only changes can use `dbms=postgresql` filters, while shared invariants should be verified on every supported engine.

## 17. Testing DBMS-Specific SQL and Extensions

Some migrations rely on database extensions or engine-specific features. For instance, PostgreSQL may use extensions, functions, partial indexes, or expression indexes.

Testcontainers verifies real SQL, though standard images might lack required extensions. Use an approved custom image or install the extension inside the test fixture, provided tests faithfully replicate production.

Questions to verify:

- Is the extension available at the right version?
- Does the migration user hold `CREATE EXTENSION` privileges?
- Is the extension enabled before dependent changesets?
- Are index expressions/partial predicates defined accurately?
- Are functions/triggers created and invoked cleanly?
- Does rollback handle extension dependencies?
- Does the test image share the production major version?

Never casually install extensions in tests and assume production grants or configuration match.

## 18. Testing Failed Migrations and Partial States

Tests must verify how the DBMS and Liquibase behave when a changeset fails.

Scenarios worth testing:

- Invalid SQL syntax.
- Missing DDL privileges.
- Unique, FK, or `NOT NULL` violations.
- Lock timeout/deadlock.
- Missing `sqlFile` or CSV file.
- Multi-statement changeset failing halfway through.
- `runInTransaction=false` or non-transactional DDL.
- Container connection loss mid-migration.

After failure, do not merely assert that the Spring context throws an exception. Inspect:

1. Whether `DATABASECHANGELOG` recorded the failed changeset.
2. Whether `DATABASECHANGELOGLOCK` was released or remains locked.
3. Whether partial schema changes persisted.
4. Whether partial data writes persisted.
5. Whether retrying is safe or hits object-already-exists/duplicate-key errors.
6. Whether rollback, restore, or forward-fix is needed.

Transaction rollback behavior varies by DBMS and statement type. Tests should verify actual database outcomes rather than assuming every failed changeset leaves zero changes behind.

## 19. Testing Preconditions, Contexts, and Labels Across Profiles

Spring Boot can select datasources or changelogs by profile. Liquibase also uses contexts and labels to filter changesets. Testcontainers lets you run the same artifact under multiple configurations:

- `test` context loads test-only data.
- `prod` context skips dev-only seed data.
- `dbms=postgresql` changesets run only on PostgreSQL.
- Labels select migration groups per rollout wave.

Each test must declare the exact filters applied. If a test profile accidentally activates both `dev` and `prod` contexts, results will diverge from the production pipeline.

Include a dedicated test with a production-like configuration, excluding dev-only seeds or changesets. Inspect `DATABASECHANGELOG` and data after each profile runs to prove filters took effect.

## 20. Testing Migrations Packaged Inside an Executable JAR

IDE tests running against classpath sources verify resources in test runtime, yet do not prove the released JAR contains all changelogs, `sqlFile` scripts, CSVs, and rollback files.

Add an artifact verification step:

1. Build the executable JAR in CI.
2. List resources inside the JAR and verify every migration file is present.
3. Launch the JAR itself against a Testcontainers or test database.
4. Confirm Liquibase locates the master changelog and child files.
5. Inspect schema/data/history once the application boots.
6. Verify with the exact packaged Java/Spring Boot/Liquibase dependencies.

Example archive check:

~~~bash
jar tf target/application.jar
~~~

In a Spring Boot executable JAR, application resources typically live under `BOOT-INF/classes` and dependencies under `BOOT-INF/lib`. Check not only the master changelog, but every indirectly referenced resource.

This step is especially valuable when IDE tests pass yet containerized production reports a missing `sqlFile` or CSV.

## 21. Optimizing Integration Test Speed and Stability

Testcontainers starts real DBMS engines, making it slower than unit tests. Keep suites responsive and stable by:

- Grouping tests into unit, DBMS integration, migration upgrade, and concurrency suites.
- Sharing static containers per class or suite where lifecycles are clear.
- Running the full DBMS matrix in appropriate CI stages rather than every local unit run.
- Caching images in CI while pinning versions/digests.
- Limiting parallelism to avoid overloading the host or database container.
- Keeping data fixtures compact yet covering edge cases.
- Avoiding fixed sleeps and timing-sensitive assertions.
- Capturing container logs on test failure.
- Setting reasonable startup and migration timeouts.
- Avoiding global container reuse when tests require clean databases and deterministic history.

Container reuse speeds up local iteration but persists database state across runs. If enabled, reset databases/schemas deterministically; never let stale `DATABASECHANGELOG` rows cause new test runs to skip migrations.

## 22. Running Testcontainers in CI/CD

Pipelines need a container runtime and proper daemon access. Typical sequence:

1. Fast compile/unit tests.
2. Testcontainers integration suite matching the production DBMS.
3. Fresh install run.
4. Upgrade run from prior-release fixtures.
5. Verify schema, data, and `DATABASECHANGELOG`.
6. Run rollback tests on disposable databases when appropriate.
7. Retain logs, test reports, and image versions.
8. Promote the artifact only once mandatory checks pass.

If CI uses Docker-in-Docker or a remote Docker host, Testcontainers configuration must point to the right daemon and network. Docker connectivity errors occur before Liquibase is invoked; distinguish them from migration failures.

Never allow tests to accidentally connect to production due to misconfigured environment variables. Target dedicated test container endpoints and verify database identity before running destructive operations.

## 23. Troubleshooting Common Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Docker daemon unreachable | CI runner lacks runtime or permissions | Check Docker socket/runtime and Testcontainers config |
| Container fails to start | Image pull failure, wrong architecture, insufficient resources | Check image, registry, RAM/CPU, and container logs |
| Spring Boot connects to wrong DB | Profile datasource overrides dynamic properties | Inspect effective properties and JDBC URL |
| Liquibase does not run | `spring.liquibase.enabled=false` or missing dependency | Check profile, dependencies, and startup logs |
| Changelog not found | Wrong classpath path or resource missing from test runtime | Check `src/main/resources` and includes |
| Migration runs on H2 instead of container | Test config still loads H2 datasource | Check driver, URL, and dependencies |
| Unique/FK violation only on PostgreSQL | Real DBMS enforces constraints unlike H2, or bad fixture data | Inspect data prior to migration |
| Tests flaky in parallel | Multiple tests share schema/history/data | Isolate databases/schemas and coordinate concurrency |
| Spring context hits stopped container | `TestContext` cache mismatches container lifecycle | Align shared container lifecycle or refresh context |
| Rollback leaves objects behind | Incompatible DDL/transaction or rollback SQL | Check catalogs and transaction behavior |
| Passes locally, fails in production | Image/version/extension/privilege mismatch | Align DBMS version and production-like config |
| No changes seen after `update` | Changeset already in `DATABASECHANGELOG` or filtered out | Check history, `context`, `label`, and `dbms` |
| Lock held after failure | Process/connection open or stale lock state | Inspect lock holder and `DATABASECHANGELOGLOCK` before retry |

When investigating, follow the chain: **container alive and ready → correct JDBC URL → Spring profile → Liquibase startup → changelog/resources → SQL/DBMS → transaction/history → assertions**. Never manually edit `DATABASECHANGELOG` just to turn tests green.

## 24. Checklist for a Testcontainers Liquibase Suite

| Question | Required Evidence |
|---|---|
| Does the container use the exact production DBMS? | Pinned image and version |
| Is the matching JDBC driver in test/runtime? | Verified dependency |
| Do tests connect to the container endpoint? | Container-provided JDBC URL |
| Does Spring Boot enable Liquibase during tests? | Effective properties and startup logs |
| Are root changelog and child files on classpath? | Verified resources/test artifact |
| Does fresh install pass? | Schema, constraint, index, and seed assertions |
| Does upgrade from prior release pass? | Historical fixture and legacy data |
| Are preconditions/contexts/labels tested? | Both passing and failing branches tested |
| Is `DATABASECHANGELOG` accurate? | `ID`/`author`/`filename`/`EXECTYPE` verified |
| Is `DATABASECHANGELOGLOCK` released? | Lock state verified post-run |
| Are rollbacks tested on a real DBMS? | SQL preview and post-rollback state |
| Are mid-migration failures tested? | Post-failure schema/data/history inspected |
| Are concurrency tests isolated? | No unintended shared state |
| Do containers and Spring context lifecycles align? | No cached context hitting stopped containers |
| Is execution tested from the executable JAR? | Real artifact tested against test database |
| Does CI provide a container runtime? | Pipeline logs and test reports |
| Are secrets and test data safe? | No production credentials/PII used |

**Final principle:** Testcontainers lets you test migrations on the exact database engine your application will run against. Pin images/versions, wire Spring Boot and Liquibase to container endpoints, test both fresh installs and upgrades, verify schema/data/history, exercise rollbacks and failure scenarios, and isolate databases between tests. A test suite that only passes on H2 or merely checks Spring context startup is insufficient proof that a migration is safe on a production DBMS.

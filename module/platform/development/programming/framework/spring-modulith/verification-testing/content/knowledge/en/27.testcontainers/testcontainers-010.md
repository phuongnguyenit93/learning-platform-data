# Running Tests When Docker Is Unavailable

## 1. Making the Right Call: Run, Report Skipped, or Fail?

In the **Testcontainers** chapter of **SPRING_MODULITH_VERIFICATION_TESTING**, architectural checks via `ApplicationModules`, module tests via `@ApplicationModuleTest`, event tests, database tests, and integration tests have **different infrastructure needs**. When Docker is unavailable, the right response is neither always "skip all tests" nor always "fail the entire build."

First, determine the **contract of each test group**.

| Test Group | Examples | Docker Unavailable Locally | Docker Unavailable in Mandatory CI |
| --- | --- | --- | --- |
| **Unit/domain** | Shipping fee rules, order validation | **RUN** and pass/fail on code | **RUN** |
| **Architecture verification** | `ApplicationModules.of(Application.class).verify()` | **RUN**; no Docker needed | **RUN**, mandatory quality gate |
| **Containerless module tests** | `@ApplicationModuleTest` with collaborators mocked at boundaries | **RUN** | **RUN** |
| **Optional local Docker integration** | PostgreSQL smoke test with JUnit `@Testcontainers(disabledWithoutDocker = true)` | **SKIPPED**, reports reason, never masquerades as pass | **Never use this skip mechanism for a gate** |
| **Required Docker integration** | `@ApplicationModuleTest` using real PostgreSQL/Kafka | Excluded from fast suite; when explicitly invoked, **FAIL** if Docker is missing | **FAIL** fast, never turn into skipped |

**Three distinct outcomes:**

- **PASSED**: the test *ran* and assertions succeeded.
- **SKIPPED / DISABLED**: the test *did not run*. This is not proof the code was verified.
- **FAILED**: the test was requested to run, yet setup or assertions failed. If Docker is a mandatory CI dependency, missing Docker is an **environment failure that must block merge/release**.

Principle of this lesson: **local runs may skip optional infrastructure checks; CI must prove infrastructure tests ran or report failure**. Architectural and containerless module checks must always continue running normally.

## 2. Diagnosing What "Docker Is Unavailable" Actually Means

Testcontainers for Java needs a **Docker-API-compatible container runtime** reachable by the JUnit process. Common failures go beyond "Docker isn't installed."

| Symptom | Possible Meaning | Check |
| --- | --- | --- |
| `docker: command not found` | CLI missing from `PATH` | Install/configure CLI on runner or switch runners |
| `Cannot connect to the Docker daemon` | Docker Engine/Desktop stopped, wrong socket/endpoint, or missing permissions | `docker info`, runtime/socket configuration |
| `Could not find a valid Docker environment` | Testcontainers Java cannot detect a compatible Docker API | Inspect Testcontainers logs, `DOCKER_HOST`/TLS/socket |
| `Permission denied` accessing socket | User/JVM lacks Docker permissions | Check socket permissions, user groups, runner policy |
| `docker info` works yet Java fails | JVM/container runs in another namespace/host or differs from CLI's Docker API config | Compare `DOCKER_HOST`, Java's runtime, Docker context, Testcontainers logs |
| Docker runs yet image pull fails | Registry/network/auth/rate limit, **not** an absent daemon | Manually pull exact image tag and inspect registry |
| Docker runs yet Ryuk fails | Resource reaper helper failed to start or access Docker | Check permissions/runtime and Ryuk logs; **never disable blindly** |
| Container starts yet JDBC throws `Connection refused` | Mapped host/port, readiness, or container lifecycle | Check `getJdbcUrl()`, wait strategy, context cache |
| `relation "shipments" does not exist` | DB is ready yet migrations/schema are missing or wrong | Check Flyway/Liquibase and actual datasource |

### Diagnostic Commands Before Editing Tests

Linux/macOS/CI shell:

```bash
docker version
docker info
docker context ls
docker ps
```

Windows PowerShell:

```powershell
docker version
docker info
docker context ls
Get-ChildItem Env:DOCKER_HOST -ErrorAction SilentlyContinue
```

Distinguish clearly:

1. **Does the CLI exist?** `docker version` can print client info even without reaching a server.
2. **Is the daemon reachable?** `docker info` must succeed with server details.
3. **Where is the JVM running?** IDE/Windows host, WSL, Docker container, or CI runner may see different endpoints.
4. **Does the runtime support required features?** Container networking, port mapping, resource reaper, and image pulls may need specific configuration.
5. **Is this truly "no Docker" or a failure after Docker worked?** If Docker works while migrations/SQL/Kafka topics fail, tests must fail—never skip on arbitrary `Exception`s.

**Security warning:** Docker daemon/socket access is sensitive. Never expose an unencrypted TCP Docker API without TLS or mount a production host's Docker socket into untrusted jobs just to turn tests green.

## 3. Always Maintain a Suite That Runs Without Docker

Good test separation starts from the **contract to prove**, not from which runtime happens to be up.

### 3.1. Containerless Architecture Test

Illustrative file `src/test/java/com/acme/ModuleBoundariesTests.java`:

```java
package com.acme;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleBoundariesTests {

    @Test
    void noModuleBreaksItsBoundary() {
        ApplicationModules.of(Application.class).verify();
    }
}
```

`Application.class` is the real Spring Boot application class in `com.acme`. `ApplicationModules.verify()` checks module dependencies, API package access, and declared architectural rules; **it requires no `DataSource`, Spring application context, or Docker**.

When architectural verification catches `shipping` importing `order.internal.*`, lacking Docker is **no excuse** to delay catching that bug.

### 3.2. Unit Tests Keep Running Without Fake Containers

Example pure logic inside the `shipping` module:

```java
package com.acme.shipping;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;

class ShippingFeeRulesTests {

    @Test
    void freeShippingStartsAtThreshold() {
        assertThat(ShippingFeeRules.feeFor(500_000))
                .isZero();
        assertThat(ShippingFeeRules.feeFor(499_999))
                .isPositive();
    }
}
```

`ShippingFeeRules` is a domain class **provided by the application**. This test simply shows pure Java rule checks **have zero Docker dependency**; they do not prove SQL, migrations, or brokers.

### 3.3. `@ApplicationModuleTest` Does Not Inherently Need Docker

`@ApplicationModuleTest` scopes Spring beans by module (default `STANDALONE`). A module that uses no external datasource/broker—or whose outer-boundary collaborators are properly replaced with `@MockitoBean`—can bootstrap and run without Testcontainers.

**Never do this:** attach a `@TestConfiguration` creating a `PostgreSQLContainer` to **every** `@ApplicationModuleTest` via a global base class, forcing you to skip all module tests when Docker is off. Only import container configurations into tests needing real DB/broker contracts.

```mermaid
flowchart TD
    A["JUnit suite on a machine without Docker"] --> B["Unit / domain"]
    A --> C["ApplicationModules.verify"]
    A --> D["@ApplicationModuleTest without external infra"]
    A --> E["Docker-dependent tests"]
    B --> F["RUN"]
    C --> F
    D --> F
    E --> G{"Is the test optional locally?"}
    G -->|"Yes"| H["SKIPPED with report"]
    G -->|"No: mandatory gate"| I["FAILED / fix runner"]
```

## 4. Optional Locally: `@Testcontainers(disabledWithoutDocker = true)`

Testcontainers' JUnit 5 extension offers **`disabledWithoutDocker = true`**. When no compatible Docker environment is present, the extension can **disable the test instead of failing**. This is the official mechanism for integration tests that are **optional on developer machines**.

PostgreSQL smoke test example using Testcontainers Java **2.x**:

```java
package com.acme.shipping;

import static org.assertj.core.api.Assertions.assertThat;

import java.sql.DriverManager;

import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.postgresql.PostgreSQLContainer;

@Tag("docker-optional")
@Testcontainers(disabledWithoutDocker = true)
class OptionalPostgresSmokeTests {

    @Container
    static final PostgreSQLContainer postgres =
            new PostgreSQLContainer("postgres:17-alpine")
                    .withDatabaseName("shipping_smoke")
                    .withUsername("test")
                    .withPassword("test");

    @Test
    void jdbcConnectionActuallyWorks() throws Exception {
        try (var connection = DriverManager.getConnection(
                postgres.getJdbcUrl(),
                postgres.getUsername(),
                postgres.getPassword());
             var statement = connection.createStatement();
             var rows = statement.executeQuery("SELECT 1")) {

            assertThat(connection.getMetaData()
                    .getDatabaseProductName())
                    .isEqualTo("PostgreSQL");
            assertThat(rows.next()).isTrue();
            assertThat(rows.getInt(1)).isEqualTo(1);
        }
    }
}
```

**Key points to understand:**

- `@Testcontainers` activates the extension managing `@Container` lifecycles.
- `disabledWithoutDocker = true` marks the test **skipped** when Docker is missing; this is an **infrastructure-level** decision, not catching exceptions after failure.
- When Docker is available, the container starts; the test opens a **real JDBC** connection and checks `SELECT 1`.
- `@Tag("docker-optional")` lets build tools filter optional groups. Tags **do not** check for Docker themselves.
- This class is purely a standalone smoke test; it does **not** use a Spring `ApplicationContext` or `@ServiceConnection`.

**Dependencies:** `spring-boot-starter-test` or equivalent JUnit/AssertJ, `org.testcontainers:testcontainers-postgresql`, `org.testcontainers:testcontainers-junit-jupiter` (Testcontainers 2.x), and `org.postgresql:postgresql`. If using Testcontainers 1.x, artifacts/imports differ; never mix 1.x and 2.x.

### You Must Verify the SKIPPED Branch

Practice on a machine **intentionally without Docker**:

1. Run `OptionalPostgresSmokeTests` **alone**.
2. Inspect JUnit/Test reports: the test is **disabled/skipped** stating Docker is unavailable.
3. Never report that the PostgreSQL smoke test "PASSED."
4. Turn Docker on, rerun, and confirm **executed + PASSED**.
5. Deliberately break the SQL assertion when Docker is up to prove real business errors **fail the test**, rather than being masked by `disabledWithoutDocker`.

### Critical Limitation

Never use `@Testcontainers(disabledWithoutDocker = true)` on an integration class that **CI requires to run**. If CI lacks Docker, the result will be **SKIPPED**, the build can report green, and nobody catches SQL/broker regressions.

**Never replace it with `Assumptions.assumeTrue(...)` inside the method** to "skip if Docker is missing": with `static @Container`, the Testcontainers extension tries to start the container **before the `@Test` body executes**, making an in-method assumption **too late** to prevent setup failure.

## 5. Mandatory Integration: `@ApplicationModuleTest` Must Fail When Docker Is Missing

For a quality gate that must prove PostgreSQL dialects, constraints, and migrations, **do not enable auto-skip**. Simply tag it `docker-required` and run this class only in a Docker-enabled stage so Testcontainers/Spring Boot **fails** if the dependency is unavailable.

### 5.1. `PostgreSQLContainer` as a Spring Bean in the Test Context

File `src/test/java/com/acme/shipping/ShippingPostgresRequiredConfig.java`:

```java
package com.acme.shipping;

import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.testcontainers.postgresql.PostgreSQLContainer;

@TestConfiguration(proxyBeanMethods = false)
class ShippingPostgresRequiredConfig {

    @Bean
    @ServiceConnection
    PostgreSQLContainer postgres() {
        return new PostgreSQLContainer("postgres:17-alpine")
                .withDatabaseName("shipping_required")
                .withUsername("test")
                .withPassword("test");
    }
}
```

`@Bean @ServiceConnection` lets Spring Boot tie the container to the Spring `ApplicationContext` lifecycle. This suits `@ApplicationModuleTest` suites using context caching: the container will not be stopped prematurely by a JUnit `static @Container` when one class finishes.

### 5.2. Mandatory Test Verifying PostgreSQL and Schema

File `src/test/java/com/acme/shipping/ShippingDockerRequiredTests.java`:

```java
package com.acme.shipping;

import static org.assertj.core.api.Assertions.assertThat;

import javax.sql.DataSource;

import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.annotation.Import;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.modulith.test.ApplicationModuleTest;

@Tag("docker-required")
@ApplicationModuleTest
@Import(ShippingPostgresRequiredConfig.class)
class ShippingDockerRequiredTests {

    @Autowired DataSource dataSource;
    @Autowired JdbcTemplate jdbc;

    @Test
    void bootsWithRealPostgreSql() throws Exception {
        try (var connection = dataSource.getConnection()) {
            assertThat(connection.getMetaData()
                    .getDatabaseProductName())
                    .isEqualTo("PostgreSQL");
            assertThat(connection.isValid(2)).isTrue();
        }

        assertThat(jdbc.queryForObject(
                "SELECT 1", Integer.class))
                .isEqualTo(1);
    }

    @Test
    void migrationCreatedShipmentsTable() {
        Boolean present = jdbc.queryForObject("""
                SELECT to_regclass('public.shipments') IS NOT NULL
                """, Boolean.class);

        assertThat(present).isTrue();
    }
}
```

**Prerequisites before running:** the project has compatible Spring Boot + Spring Modulith BOMs, test starter, Spring JDBC/JPA, PostgreSQL JDBC driver, `spring-boot-testcontainers`, `testcontainers-postgresql`, and Flyway/Liquibase migrations creating `public.shipments` in the test database. If the schema is not `public`, adjust the query to match the real schema.

**Meaningful outcomes:**

- Docker **unavailable** → Spring fails to start the container bean → **test FAILS**, never auto-skips.
- Docker present yet PostgreSQL **not ready** → setup/test FAILS; inspect waits/connections.
- Docker/PostgreSQL ready yet **migration did not create table** → `migrationCreatedShipmentsTable` FAILS.
- Docker, driver, datasource, and migrations all valid → both methods **executed and PASSED**.

**Never add `@Testcontainers(disabledWithoutDocker = true)` or `@EnabledIfEnvironmentVariable` to this required class** unless CI enforces validation of that run condition. Otherwise, a missing environment variable can silently turn the gate into a skip.

### 5.3. When You Need to Verify Post-Commit Event Flows

If the `shipping` module has `OrderPaid`, `ShippingHandler @ApplicationModuleListener`, and `ShipmentRepository.statusOf(UUID)`, extend the required test with a `Scenario` check:

```java
@Test
void orderPaidIsCommittedToPostgres(Scenario scenario) {
    UUID orderId = UUID.randomUUID();

    scenario.publish(new OrderPaid(orderId))
            .andCleanup(() ->
                    transactions.executeWithoutResult(tx ->
                            shipments.deleteByOrderId(orderId)))
            .andWaitAtMost(Duration.ofSeconds(8))
            .forStateChange(
                    () -> shipments.statusOf(orderId),
                    status -> status.filter("READY"::equals)
                            .isPresent())
            .andVerify(status ->
                    assertThat(status).contains("READY"));
}
```

This is an **additional method** inside an `@ApplicationModuleTest` class injecting `ShipmentRepository shipments` and `TransactionTemplate transactions`, with `UUID`, `Duration`, `Scenario`, and the application's `OrderPaid` imported. It is not runnable verbatim if the app lacks the corresponding event/repository/listener and migrations.

**Goal:** prove PostgreSQL received and committed state after the event, not merely that the container started. `@ApplicationModuleListener` runs in its own transaction, so test `@Transactional` rollback **does not replace** cleaning up committed side effects.

## 6. Grouping Maven/Gradle Tests So the Fast Suite Still Runs Offline

Tags prevent Spring contexts/containers from even initializing for **unselected** tests. That differs from waiting for a bootstrap failure and skipping afterward.

### 6.1. Maven Surefire / JUnit Platform

Apply tags:

```java
@Tag("docker-required")
class ShippingDockerRequiredTests { /* ... */ }

@Tag("docker-optional")
class OptionalPostgresSmokeTests { /* ... */ }
```

Command for **Docker-free fast suite**:

```bash
./mvnw -B -DexcludedGroups=docker-required,docker-optional test
```

Command for **Docker-required tests only** on a Docker-enabled runner:

```bash
./mvnw -B -Dgroups=docker-required test
```

Maven Surefire supports JUnit tags via `groups` and `excludedGroups`. `*Tests` classes match Surefire's discovery convention; if your project uses `*IT` with Maven Failsafe, configure and invoke the right phase/plugin such as `verify`, rather than expecting `mvn test` to find everything.

**Build config note:** if `pom.xml` already configures `groups`/`excludedGroups` or runs multi-module builds, verify CLI flags take effect for the active provider and required classes are discovered. Without Docker, the fast suite can **PASS** because it **intentionally excludes** Docker tests; the CI Docker stage must still run.

### 6.2. Gradle (Groovy DSL)

Example splitting two tasks in the build script:

```groovy
tasks.named('test', Test) {
    useJUnitPlatform {
        excludeTags 'docker-required', 'docker-optional'
    }
}

tasks.register('dockerTest', Test) {
    group = 'verification'
    description = 'Runs integration tests that require Docker'

    testClassesDirs = sourceSets.test.output.classesDirs
    classpath = sourceSets.test.runtimeClasspath

    useJUnitPlatform {
        includeTags 'docker-required'
    }

    shouldRunAfter tasks.named('test')
}
```

Run locally without Docker:

```bash
./gradlew test
```

Run Docker integration stage:

```bash
./gradlew dockerTest
```

**Important:** this example illustrates a build with the Java plugin, JUnit Platform, and test classes in `sourceSets.test`. If the project already has a dedicated `integrationTest` task/test suite, wire the tag there instead of creating a duplicate task. Running a `docker-required` class directly from an IDE on a machine without Docker **must fail**—tags do not auto-skip in the IDE.

### Inspecting Executed Test Counts

| Scenario | Fast Suite | Docker-Required Stage | Expected Pipeline Status |
| --- | --- | --- | --- |
| Local without Docker | Non-Docker tests run | Not selected | Fast suite passes/fails on code; **do not conclude integration passed** |
| Local with Docker, manually running optional | Fast suite may still run fast tests only | Optional can RUN | Report separates optional run/skip |
| CI with Docker | Fast suite runs | Required **RUNS** | Both layers must pass |
| Mandatory CI without Docker | Fast suite may still pass | **FAILS** in preflight or test setup | Entire pipeline **FAILS**, no merge |

## 7. CI Quality Gate: Fail-Fast and Detecting "All Skipped"

A CI job requiring Docker must **prove at least three things**:

1. **The runner has a Docker API** and proper permission policy.
2. **The build genuinely discovers and executes** mandatory integration tests.
3. **Infrastructure and business tests succeed**; never replaced by skips/fallbacks.

### 7.1. Preflight Script for POSIX Runners

Illustrative snippet for a **required CI stage** on a runner with Docker CLI and `mvnw`:

```bash
#!/usr/bin/env sh
set -eu

if [ "${RUN_REQUIRED_DOCKER_TESTS:-}" != "true" ]; then
    echo "CI configuration error: required Docker stage not enabled" >&2
    exit 2
fi

if ! docker info >/dev/null 2>&1; then
    echo "Required Docker tests cannot run: Docker API unavailable" >&2
    exit 3
fi

./mvnw -B -Dgroups=docker-required -DfailIfNoTests=true test
```

In this job's CI configuration, set `RUN_REQUIRED_DOCKER_TESTS=true`. The environment variable serves as a **stage configuration check**, *not* a switch to skip required tests. If the runner lacks Docker → exits non-zero **before** wasting time bootstrapping Spring.

**Limitation:** `docker info` checks the Docker client/server from the shell, without guaranteeing the JUnit JVM and Testcontainers use the exact same endpoint/network. When real tests still fail Docker discovery, inspect `DOCKER_HOST`, sockets, TLS, Java env, and logs.

### 7.2. Preventing Green CI When Zero Tests Ran

A job can pass even though every test was filtered out, disabled, or skipped. Verify:

- Test reports for the **exact task/phase** (`Surefire XML`, `Gradle Test reports`).
- At least **one** `docker-required` test was **executed**, not merely discovered.
- **Skipped/disabled** count in the Docker-required stage is **0**, barring approved, explained exceptions.
- No `@Testcontainers(disabledWithoutDocker = true)` or `Assumptions.assumeTrue(...)` on required classes.
- When adding new required tests, discovery conventions actually pick up the new classes.
- `-DfailIfNoTests=true` catches **zero tests selected**, yet is **insufficient** to detect tests **discovered and then skipped**; inspect executed/skipped counts in reports.

### 7.3. Mandatory Negative Testing

A practical CI verification worth running on a test runner:

1. Run the required stage with Docker working: **executed + pass**.
2. Run the required stage on a **test runner without Docker access**: preflight or test setup **fails**.
3. Temporarily bypass preflight in an isolated trial to confirm the required class **does not auto-skip**, instead failing on missing Docker.
4. Confirm the Docker-free fast suite still runs when Docker is off.
5. Inspect reports to distinguish **skipped**, **passed**, and **failed**.

**Never turn off Docker on a host serving teammates or other pipelines** to practice. Use a dedicated runner, VM container, or sandbox environment you own.

## 8. Opting In via Environment Variables Instead of Probing Docker

Some teams prefer developers to **explicitly opt in** to Spring integration tests rather than waiting for Docker detection on every JUnit discovery run.

JUnit provides:

```java
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;

@Tag("docker-optional")
@EnabledIfEnvironmentVariable(
        named = "RUN_LOCAL_DOCKER_IT",
        matches = "true")
class LocalOnlyDockerIntegrationTests {
    // Optional integration test, intentionally enabled.
}
```

**Very different from `disabledWithoutDocker = true`:**

| Mechanism | Decision Basis | When Enabled Without Docker |
| --- | --- | --- |
| `@Testcontainers(disabledWithoutDocker = true)` | Testcontainers checks Docker availability | **SKIPPED** |
| `@EnabledIfEnvironmentVariable` | Environment variable value (regex) | Test **RUNS and FAILS** if it needs Docker |
| `@Tag` + build filter | Whether test is selected at discovery | If selected without Docker, test **FAILS** unless skipped elsewhere |

For example:

- `RUN_LOCAL_DOCKER_IT` unset → local-only class is **DISABLED**, even if Docker is running.
- `RUN_LOCAL_DOCKER_IT=true` and Docker running → test executes.
- `RUN_LOCAL_DOCKER_IT=true` yet Docker stopped → test executes and container bootstrap **FAILS**, never auto-skipping.

**Never put this environment annotation on a CI Docker-required class** unless the job validates the mandatory flag: one pipeline mistake (forgetting the env var) can silently skip all required tests while keeping the build green.

### Avoid Late Skipping

```java
@Test
void unsafeManualSkip() {
    // Too late if static @Container was already started by the extension
    // before the test body is invoked.
    Assumptions.assumeTrue(checkDockerSomehow());
    // ...
}
```

`Assumptions` is a JUnit API, while `checkDockerSomehow()` is an **anti-pattern placeholder**, not a built-in method. Never catch every `Exception` from `postgres.start()` and call `assumeTrue(false)`: migration, auth, image, or repository errors would silently become skips, hollowing out the quality gate.

## 9. Remediation Paths When Docker Truly Fails

Fix the **failing layer**, rather than editing test code at random:

| Failing Layer | Proper Remediation | Avoid |
| --- | --- | --- |
| Dev machine lacks Docker Desktop/Engine | Start/install an org-supported runtime; or run only the fast suite | Faking PostgreSQL and calling it "PostgreSQL tested" |
| Docker CLI exists yet daemon/socket unreachable | Fix Docker context, daemon, user/socket permissions | Disabling all tests or setting `disabledWithoutDocker=true` on required ones |
| JVM inside container / CI job | Configure Docker API access and mapped host matching runtime | Hardcoding `localhost:2375` without TLS or exposing public Docker sockets |
| Testcontainers misses Docker while CLI works | Check `DOCKER_HOST`, TLS, `DOCKER_CERT_PATH`, Java process env, Testcontainers logs | Ignoring all `IllegalStateException`s |
| Image pull fails | Check registry/proxy/auth and image tag | Calling it "Docker unavailable" and skipping |
| Ryuk / resource reaper fails to start | Check permissions, runtime, and cleanup policy | Blindly setting `TESTCONTAINERS_RYUK_DISABLED` |
| DB container ready yet migrations fail | Fix Flyway/Liquibase/schema/datasource | Replacing wait strategy with port-only and faking a pass |
| Kafka broker ready yet consumer misses messages | Check topics, groups/offsets, serializers, listeners | Asserting Spring `PublishedEvents` alone to hide broker flows |

### Docker Desktop, WSL, and Remote Daemons

- **Windows/macOS:** verify Docker Desktop/Engine is running and on the right context.
- **Linux:** verify the Docker daemon and socket permissions for the build user.
- **WSL / remote Docker:** verify the endpoint reachable by the **Java process**; mapped hosts/ports may differ from where the Docker CLI runs.
- **CI:** use runners with a supported container runtime and proper permissions; if an org runner lacks Docker, move the **Docker-required stage** to another runner or fix job config—never convert it to skipped.

Never assume an alternative runtime is 100% compatible across every feature (networking, Ryuk, bind mounts, host mapping) solely because it exposes a Docker-compatible API. Check Testcontainers documentation for that specific runtime.

### Debug Logs to Collect

- Testcontainers startup and Docker discovery logs;
- Docker CLI/server versions, context, and permissions (never print secrets);
- Container IDs and logs on failure;
- Image pull errors;
- `DataSource` URL/metadata without **logging passwords**;
- Spring context bootstrap / module scope;
- Test reports: passed, failed, skipped, and executed test counts.

**Never recommend running blanket Docker deletion commands on a shared daemon** to fix environment errors. Clean up resources by owner/job and use disposable CI runners when possible.

## 10. Checklist, Practice Exercises, and References

### Checklist for Designing Dockerless Mode

- [ ] Clearly classified unit, architecture, infra-free module, optional Docker, and required Docker tests.
- [ ] Unit tests and `ApplicationModules.verify()` run **even when Docker is absent**.
- [ ] Testcontainers configuration is not implicitly imported into every `@ApplicationModuleTest`.
- [ ] Optional local tests use `@Testcontainers(disabledWithoutDocker = true)` or justified opt-in flags.
- [ ] Optional tests report **SKIPPED** rather than PASSED.
- [ ] Required CI tests have **no** auto-disable annotations/assumptions when Docker is absent.
- [ ] Maven/Gradle clearly separate fast suite and Docker stage via tasks/tags.
- [ ] Docker-required jobs fail fast when the Docker API is unreachable.
- [ ] Test reports confirm required tests **actually executed** with zero unexpected skips.
- [ ] `@ServiceConnection`/`@DynamicPropertySource` target live containers with aligned lifecycles.
- [ ] DB tests verify SQL/schemas; broker tests verify messages across the broker, not just Spring events.
- [ ] Missing Docker is distinguished from image pull, readiness, migration, and business failures.
- [ ] No uncontrolled Docker socket/host API exposure to patch CI errors.
- [ ] Verified negatively: required CI **FAILS** when Docker is unavailable.
- [ ] CI architecture/module boundary gate continues running alongside the integration gate.

### Practice Exercises

1. **Classification:** One test calls `ApplicationModules.verify()` and one `@ApplicationModuleTest` uses `PostgreSQLContainer`. Which must still run when Docker is off? Why?
2. **Optional JUnit:** Use `@Testcontainers(disabledWithoutDocker = true)` with `PostgreSQLContainer` and `SELECT 1`. When Docker is absent, what is the right JUnit status?
3. **Never confuse skipped/pass:** Run the optional smoke test on a Dockerless runner and inspect the XML report. Why does build exit code 0 not mean PostgreSQL was verified?
4. **Setup error:** Write a `@Container static` test with `Assumptions.assumeTrue(...)` inside the method. Why may it be too late to skip?
5. **Required Spring test:** Create `@TestConfiguration @Bean @ServiceConnection PostgreSQLContainer` and import it into an `@ApplicationModuleTest` tagged `docker-required`. When the daemon is stopped, what is the expected outcome?
6. **Migrations:** Docker is up and PostgreSQL starts, yet `to_regclass('public.shipments')` returns null. Is this a Docker availability error or a migration/schema error?
7. **Maven:** Write the command to run the fast suite excluding both tags, and the command to run only `docker-required`. What must you verify in the Surefire report?
8. **Gradle:** Create a `dockerTest` task with `includeTags("docker-required")` and configure `test` with `excludeTags(...)`. When does each task run?
9. **Preflight:** Write a POSIX shell check running `docker info` and returning non-zero if Docker is missing; why not trust CLI installation alone?
10. **Misconfigured CI:** Required tests all carry `@EnabledIfEnvironmentVariable`, yet CI forgot to set the variable. Why can the quality gate report a false green?
11. **Image pull:** `docker info` succeeds, yet pulling `postgres:17-alpine` fails. Why must you not treat this as "Docker unavailable → skip"?
12. **Remote daemon:** Docker CLI works on host A, while a Java test inside container B cannot find Docker. List the endpoints, permissions, and env vars to compare.
13. **Spring Modulith:** When Docker is absent, architecture verification and DB-free module tests run. Which SQL and event externalization risks still need a dedicated CI stage?
14. **Negative check:** Design two runs of the Docker-required stage—one with Docker and one on an isolated Dockerless runner—and state expected passed/failed/skipped counts.
15. **Security:** Why must you never expose the Docker daemon over unencrypted TCP without TLS just to fix a CI Testcontainers failure?

**Answer guidance:** (1) architecture still runs; (2) skipped/disabled; (3) not executed; (4) extension starts before method body; (5) fail; (6) migrations; (7) tag filter + report counts; (8) fast vs. integration stage; (9) daemon/server must be reachable; (10) all disabled; (11) registry/network error; (12) `DOCKER_HOST`/socket/TLS/host mapping; (13) needs real DB/broker; (14) required must never skip; (15) Docker privileges are highly sensitive.

### References

- [Testcontainers Java — JUnit 5 Quickstart](https://java.testcontainers.org/quickstart/junit_5_quickstart/): `@Testcontainers(disabledWithoutDocker = true)` and disabling when Docker is unavailable.
- [Testcontainers Java — JUnit 5 Integration](https://java.testcontainers.org/test_framework_integration/junit_5/): static/instance `@Container`, lifecycle, and extension behavior.
- [Testcontainers Java — Supported Docker Environments](https://java.testcontainers.org/supported_docker_environment/): Docker discovery, compatible runtimes, and endpoint configuration.
- [Testcontainers Java — Custom Configuration](https://java.testcontainers.org/features/configuration/): Docker host, registries, resource reaper, and Testcontainers settings.
- [Spring Boot — Testcontainers](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html): `@ServiceConnection`, Spring-managed container beans, and lifecycle with TestContext caching.
- [JUnit 5 — EnabledIfEnvironmentVariable](https://docs.junit.org/5.14.2/api/org.junit.jupiter.api/org/junit/jupiter/api/condition/EnabledIfEnvironmentVariable.html): class/method conditions based on environment variables and regexes.
- [Maven Surefire — JUnit Platform and Tags](https://maven.apache.org/surefire/maven-surefire-plugin/examples/junit-platform.html): `groups`, `excludedGroups`, and test discovery.
- [Gradle — Testing in Java & JVM Projects](https://docs.gradle.org/current/userguide/java_testing.html): `useJUnitPlatform`, `includeTags`, and `excludeTags`.
- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): `@ApplicationModuleTest`, `Scenario`, and module testing.
- [Spring Modulith — Verification](https://docs.spring.io/spring-modulith/reference/verification.html): `ApplicationModules.verify()` for maintaining a Docker-independent architectural quality gate.

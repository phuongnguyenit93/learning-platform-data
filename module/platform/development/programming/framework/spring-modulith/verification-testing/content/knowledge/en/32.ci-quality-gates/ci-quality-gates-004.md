# Caching Dependencies and Container Images

A Spring Modulith pipeline may have Maven/Gradle caching configured, yet an `@ApplicationModuleTest` using PostgreSQL Testcontainers still pulls the Docker image on every CI run. This **is not necessarily a cache bug**: Java libraries, build outputs, and Docker images belong to **three distinct data categories**, each with its own storage scope and restoration mechanism. Conversely, a cache hit does not prove that the architecture remains valid or that JUnit actually ran.

The lesson **"Caching Dependencies and Container Images"** belongs to the **CI and quality gates** chapter of `SPRING_MODULITH_VERIFICATION_TESTING`. The goal is to shorten verification time for `ApplicationModules.verify()`, `@ApplicationModuleTest`, database, event, and integration tests **without weakening test evidence**, without reusing stale artifacts to fake green results, and without letting untrusted caches influence code running in CI.

We will distinguish precisely which cache optimizes which stage, write verifiable Maven/Gradle and Testcontainers configurations, observe cold/warm runs, and apply security, invalidation, and cleanup rules. Illustrative code uses Java 21, compatible Spring Boot/Spring Modulith versions, JUnit Jupiter, and PostgreSQL Testcontainers; adjust versions to match your project's actual build.

## 1. Four Non-Interchangeable Cache Types

| Data Type | Examples | Where Is It Stored? | What Gets Sped Up | What Is **Not** Automatically Sped Up |
| --- | --- | --- | --- | --- |
| **Dependency cache** | Maven `~/.m2/repository`; Gradle dependency artifacts | Build tool / GitHub Actions cache | Downloading JARs, POMs, plugins, metadata | Docker pulls, JUnit execution, Spring bootstrap |
| **Build/task cache** | Compile outputs, Gradle task outputs | Local/remote build cache | Recomputing from source when inputs don't change | Guaranteeing fresh integration tests execute |
| **Docker image store** | `postgres:16.6-alpine`, Kafka images, Testcontainers helper images | **Runner's** Docker daemon | Skipping re-download of existing image layers | Maven resolution, database migrations, container startup |
| **Docker BuildKit cache** | Layers during `docker buildx build` of the app image | BuildKit local/registry/`gha` backend | Rebuilding Dockerfile images | Loading a `postgres` image into the daemon used by Testcontainers |

```mermaid
flowchart LR
    PR["Pull request"] --> BUILD["Maven / Gradle"]
    BUILD --> DEP[("Dependency cache<br/>JAR / plugin")]
    BUILD --> CLASS["Compiled classes"]
    CLASS --> JUNIT["JUnit / Spring Modulith tests"]
    JUNIT --> TC["Testcontainers"]
    TC --> DOCKER[("Docker daemon image store")]
    DOCKER --> PG["PostgreSQL container"]
    BUILD -.-> TASK[("Task output cache")]
    DOCKER -.-> BKC[("BuildKit cache if building app image")]
```

**Exact causal chain:**

1. Maven cache restores → `spring-modulith-starter-test` and the PostgreSQL driver may skip re-downloading.
2. JUnit starts → Spring builds the test context and Testcontainers asks Docker to create a container.
3. The Docker daemon checks the image by name/tag/digest and **pulls if the local image is absent** or the pull policy demands it.
4. Container starts → PostgreSQL becomes ready → migrations run → SQL/transaction tests execute.
5. Steps 2–4 still incur cost even with a **100% dependency cache hit**.

Never cache the entire `target/` or `build/` directory and claim Java tests were "verified" on a new commit. Compile/task outputs are only valid when the build tool properly asserts all inputs; integration tests also depend on external state, database schemas, and container images.

### How to Identify the Bottleneck Before Optimizing

| Observed in CI | Where Is It Slow? | Direction to Address |
| --- | --- | --- |
| Heavy "Downloading from Maven Central" / Gradle downloading logs | Dependency resolution | Dependency cache, repository mirror, locking/verification |
| `docker pull postgres...` takes a long time | Image download, registry latency | Image layer locality, mirror, sensible pinning and prefetching |
| Image is local, yet `waiting for database` is slow | Container startup/readiness/migrations | Fixture/DB startup, schema/migrations |
| Dependency download is fast, yet JUnit stays slow | Spring context/test execution | Optimize bootstrap scopes and data isolation, don't blindly add caches |
| `test` task reports `FROM-CACHE`/`UP-TO-DATE` | Fresh tests may not have executed | Check test execution policy, reports, and cacheability |

**Measure each phase separately**; a cache miss can be slow, yet sometimes the network is faster than downloading/extracting an oversized cache archive. Never assume "more caching is always better".

## 2. Maven: Caching the Right Dependencies and Version Keys

In GitHub Actions, `actions/setup-java` offers `cache: maven`. With modern versions, the action manages caching for the local Maven repository itself (and can manage Maven wrapper/JDK caches depending on inputs), **without requiring** a separate `actions/cache` for all of `~/.m2`.

### Minimal Maven Workflow

```yaml
# Steps snippet inside a GitHub Actions job running Maven.
steps:
  - uses: actions/checkout@v7

  - name: JDK and Maven dependency cache
    id: java
    uses: actions/setup-java@v6
    with:
      distribution: temurin
      java-version: '21'
      cache: maven
      cache-dependency-path: |
        **/pom.xml
        **/.mvn/wrapper/maven-wrapper.properties
        **/.mvn/extensions.xml
      cache-read-only: ${{ github.ref != 'refs/heads/main' }}

  - name: Observe dependency cache
    run: echo "Maven dependency cache hit: ${{ steps.java.outputs.cache-hit }}"

  - name: Run architecture + fast module tests
    run: ./mvnw -B -ntp test
```

**Meaning of the cache key:**

- `pom.xml` represents dependencies/plugins and version management across Maven modules.
- `.mvn/wrapper/maven-wrapper.properties` describes the selected Maven Wrapper distribution.
- `.mvn/extensions.xml` can affect how Maven resolves/builds.
- `setup-java` computes the key from environment/architecture and hashes dependency inputs; changing `pom.xml` produces a different key so stale caches aren't trusted as fresh.
- `cache-read-only` on non-`main` branches allows consuming trusted pre-built caches without writing new caches from PRs.

`cache-dependency-path` is an **override of the input path set**, so if the project has other files affecting dependency resolution (such as custom configurations or parent POMs in special locations), include them in the key per policy. Never hash `src/main/java/**` into the dependency key: editing Java source does not change dependency lists and causes pointless cache misses.

### Don't Cache Secrets and Don't Treat Cache as a Lockfile

Do not restore/save all of `~/.m2` if it contains `settings.xml` with access tokens or credentials. The `cache: maven` mechanism primarily targets the local repository, **not separately caching settings/secrets**. Use GitHub Secrets/appropriate permissions for private artifact repositories.

**Version pinning** and integrity checks remain necessary:

- Manage Spring Boot/Spring Modulith BOM and plugin versions using reviewed releases.
- Control dynamic/SNAPSHOT dependencies; caching does not turn a time-varying dependency into a reproducible release.
- When suspecting stale metadata or missing new snapshots, diagnose intentionally with `./mvnw -U ...`; never leave unconditional updates on just to mask loose version configuration.
- Do not use `-o` (offline mode) unconditionally for every PR: a newly added dependency may not be in the cache yet; the pipeline needs controlled registry access.

### A Maven Build in a Monorepo

```text
repo/
├── pom.xml                 # parent/aggregator
├── shop-app/pom.xml
├── inventory-lib/pom.xml
└── shared-test/pom.xml
```

With this layout, `**/pom.xml` invalidates the key whenever any module's dependencies change. Still, **the job running the verifier must target the exact Maven module** containing `ArchitectureVerificationTest` and its report; a cache hit does not prove that test is on the classpath.

**Limitations:** illustrative action names/tags are based on current compatible action versions; in repositories with strict security policies, pin to **reviewed full commit SHAs**. Cache key invalidation does not automatically fail a test: the test must still actually run and exit non-zero on violations.

## 3. Gradle: Dependency Cache Differs from Build Cache and Configuration Cache

A common way to optimize Gradle CI is `gradle/actions/setup-gradle`. It selectively manages the Gradle User Home cache, cleanup, and cache policy. **Do not enable both** `actions/setup-java` with `cache: gradle` or `actions/cache` pointing at `~/.gradle` in the same workflow when already using `setup-gradle`.

### Gradle Workflow Without Overlapping Caches

```yaml
# Steps snippet inside a GitHub Actions job running Gradle.
steps:
  - uses: actions/checkout@v7

  - name: Install Java
    uses: actions/setup-java@v6
    with:
      distribution: temurin
      java-version: '21'
      # Do not set cache: gradle here.

  - name: Configure Gradle cache
    uses: gradle/actions/setup-gradle@v4
    with:
      cache-read-only: ${{ github.ref != 'refs/heads/main' }}

  - name: Run fast tests
    run: ./gradlew test --no-daemon
```

Gradle cache categories:

| Mechanism | Effect | Limitation |
| --- | --- | --- |
| **Dependency cache** | Avoids re-downloading artifacts and metadata on a valid cache hit | Does not speed up PostgreSQL or Kafka queries |
| **Gradle build cache** | Can reuse outputs of cacheable tasks with accurate inputs/outputs | Must not be used as proof that integration tests against external state always re-ran |
| **Configuration cache** | Reuses Gradle configuration phase results when inputs support it | Does not replace task execution, unrelated to Docker images |
| **Gradle daemon** | Reuses the JVM in suitable environments | `--no-daemon` in CI trades off startup/cleanup; not a persistent cache across GitHub jobs |

### Build Cache Configuration Is a Separate Decision

```properties
# gradle.properties, illustrative example requiring build policy review.
org.gradle.caching=true
```

`org.gradle.caching=true` enables the Gradle build cache where tasks support it. It **does not force** every task to use the cache, and it is **unsafe** to infer "`Test` task reported `FROM-CACHE` ⇒ SQL assertions ran against a fresh DB".

If a quality gate requires **executing** database/event/HTTP tests on the current commit, configure those test tasks not to pull outputs from the cache, or use CI procedures requiring fresh execution rather than accepting stale XML reports. Gradle Groovy DSL example:

```groovy
// Example for an integrationTest task that actually exists in the project.
tasks.named('integrationTest', Test) {
    // Disallow fetching this Test task's outputs from remote/local build cache.
    outputs.cacheIf('External infrastructure tests must execute') {
        false
    }
    // Never treat the task as up-to-date across runs on the same workspace.
    outputs.upToDateWhen { false }
}
```

This is a **configuration snippet** that must be attached to an actual project task; it does not create `integrationTest` by itself. For purely deterministic tests, task output caching can be suitable once inputs/outputs are fully declared; for **infrastructure integration tests**, guaranteeing fresh test execution usually outweighs modest time savings.

### Locking Dependencies, Verifying Sources

Gradle supports **dependency locking** and **dependency verification** to enforce versions/checksums/metadata per policy. When modifying `libs.versions.toml`, `build.gradle(.kts)`, the wrapper, or lockfiles, caches should be invalidated or re-verified appropriately. Never store `gradle.properties` containing passwords in shared caches. A build script change can cause module tests to bootstrap incorrectly, so `ApplicationModules.verify()` and critical tests must still run.

## 4. Docker Image Cache: Understanding Runner Scope and Testcontainers

With Testcontainers, a declaration like:

```java
PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16.6-alpine");
```

**does not download the image into the Maven cache**. It talks to the Docker daemon. Docker reuses existing layers in **that daemon's image store** if the image matches and the pull policy does not demand a re-pull. An image pulled in one job can be reused by multiple test classes on the **same Docker daemon**, but **does not persist automatically** onto a fresh GitHub-hosted runner in another job/run.

### Cold and Warm Are Relative Concepts

```text
PR #18 / job A / GitHub-hosted runner A:
  - Restore Maven cache: HIT
  - docker image inspect postgres:16.6-alpine: NOT FOUND
  - Testcontainers pull postgres image: DOWNLOAD
  - Start PostgreSQL + Flyway + JUnit assertions
  - Job finishes, ephemeral runner is reclaimed

PR #19 / job B / GitHub-hosted runner B:
  - Restore Maven cache: HIT
  - Different Docker daemon, postgres image: NOT FOUND
  - Testcontainers may have to pull postgres again
```

An image **warm on a laptop or self-hosted runner** does not mean warm on a fresh GitHub-hosted runner. When inspecting CI dashboards, record the runner type, image digest, and cache state before concluding an optimization worked.

### Inspecting Docker Images on the Right Runner

Read-only Docker image inspection commands:

```bash
# Check whether the image already exists in the current Docker daemon:
docker image inspect postgres:16.6-alpine \
  --format '{{.Id}}'

# View names and digests associated with the local image:
docker image inspect postgres:16.6-alpine \
  --format '{{json .RepoDigests}}'
```

If inspect fails because the image is missing, Testcontainers will typically need to pull it (or use an appropriate registry mirror/private image). Even with the image present locally, startup still needs **container creation, volumes/networks, and health/readiness**; caching does not eliminate that cost.

**Do not cache `/var/lib/docker` with `actions/cache`** as a zip archive in GitHub Actions: Docker daemon metadata, permissions, overlay filesystems, and storage drivers make this an unportable and unsafe image-caching approach. It is not equivalent to caching JARs.

### What Does Pre-Pulling an Image Do and Not Do?

```yaml
# Steps inside the same job that will run Testcontainers.
- name: Inspect image already on runner
  run: |
    docker image inspect postgres:16.6-alpine \
      --format '{{.Id}}' || echo 'PostgreSQL image not local'

- name: Pre-pull PostgreSQL image
  run: docker pull postgres:16.6-alpine

- name: Confirm image after pre-pull
  run: docker image inspect postgres:16.6-alpine \
       --format '{{.Id}}'
```

Once `docker pull` loads the image into **the same Docker daemon**, subsequent Testcontainers steps typically find it locally and skip re-downloading those layers. The benefit is **surfacing registry/network errors early, separating download logs from test logs, and cleanly measuring pull time**; it does not necessarily reduce total duration on a **cold hosted runner**, since the download still happens during pre-pull. Pre-pulling in job A **does not make the image appear in job B's Docker daemon**.

With Testcontainers, there are also **helper images** for resource/network management (depending on version), not only the PostgreSQL image. If logs still show pulls after pre-pulling PostgreSQL, check **image name/digest, helper images, and pull policy** before blaming Docker caching.

## 5. Pinning Images and Choosing a Safe Distribution Strategy

**A local image is a cache, not a security or reproducibility standard.** A registry tag can be updated to point to a different digest, while a self-hosted runner's local store may hold an old image. Therefore, **versioning and refresh strategy** is part of the quality gate.

### Tags, Digests, and Policy

| Reference Style | Pros | Risks |
| --- | --- | --- |
| `postgres:latest` | Quick to write | Unstable; runtime/schema behavior changes outside PRs |
| `postgres:16` | Fixes major version | Minor/patch may shift over time |
| `postgres:16.6-alpine` | Explicit minor/patch control via tag | Tag can still be republished |
| `postgres@sha256:<digest>` | Selects a verified content-addressed manifest | Requires manual digest/platform policy updates |

The string `<digest>` in the table is **illustrative notation**, not a valid digest to copy into Java. If real digest pinning is needed, take a digest verified by the team from the registry/Image SBOM for the runner's exact platform, and update it via tested PRs. Never invent a dummy `sha256:...` string and expect Docker to accept it.

### Don't Let Java and CI Pull Different Images

```java
// Image name must align with CI rules.
static final String POSTGRES_IMAGE = "postgres:16.6-alpine";

PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>(POSTGRES_IMAGE);
```

```bash
# In the job, use the exact same reviewed value:
docker pull postgres:16.6-alpine
```

If tests use `postgres:16.6-alpine` while CI pre-pulls `postgres:16-alpine`, the local cache of **a different image name** does not guarantee tests avoid registry calls; even with shared layers, metadata lookups still happen per name/tag.

### Avoid Unnecessary AlwaysPull

Testcontainers supports `ImagePullPolicy`. For example, **only when explicitly required** to check the latest image for a tag in a specific test/job:

```java
// NOT recommended unconditionally in fast PR tests.
PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16.6-alpine")
                .withImagePullPolicy(PullPolicy.alwaysPull());
```

Import `org.testcontainers.images.PullPolicy`. With `alwaysPull()`, Docker/Testcontainers actively checks/pulls images per policy, **undermining local image caching**, especially on self-hosted runners. With controlled digest-pinned images, a local-if-present strategy typically cuts unnecessary downloads while still requiring a dependency/CVE/digest update cadence. API/policy must be verified against your project's Testcontainers version.

### Choosing Strategy by Environment

| Environment | Sensible Strategy | Controls Needed |
| --- | --- | --- |
| GitHub-hosted ephemeral runner | Dependency cache + pre-pull when observability needed; image from nearby registry/mirror | Never assume images persist across runs |
| Self-hosted runner | Preload/prefetch pinned images, leverage local daemon cache | Prune old images, CVE scanning, job isolation |
| Private registry/mirror | Use approved digests/tags and configure Testcontainers image substitution/prefix | Permissions/credentials, source image verification |
| App building its own Docker image | Use BuildKit `cache-from/cache-to` or registry cache | **Distinct from** pulling the PostgreSQL image |

Docker BuildKit `type=gha` applies to **layers when building images** with `docker buildx build` or `docker/build-push-action`; it does not load an externally built PostgreSQL image into Testcontainers' Docker daemon. For Testcontainers needs, higher-leverage solutions are usually a fast registry mirror, pre-provisioned runners, or sharing the daemon **within the same job**, rather than adding BuildKit cache to a workflow that never runs `docker build`.

### Don't Use Reusable Testcontainers as a Docker Image Cache

`TESTCONTAINERS_REUSE_ENABLE=true` with `withReuse(true)` is **experimental reusable containers**, completely different from **reusing image layers**. Testcontainers documentation explicitly states container reuse **is not suitable for CI**, as containers stay running after tests and data state is not cleaned up normally.

A good image cache **still creates a fresh container** with controlled data fixtures. Never enable container reuse or disable cleanup mechanisms like Ryuk just to shave a few seconds off startup in required CI: it raises state-leak and false-result risks.

## 6. Java/JUnit Example: Cached Images While Still Verifying Real DB and Module Boundaries

We use a small Spring Modulith app with two modules: `orders` and `inventory`. Architecture tests need no Docker; database tests in `inventory` must **run real `JdbcTemplate` and PostgreSQL**. The `postgres:16.6-alpine` image is merely a chosen infrastructure input, not something mocked or a cached test result.

### 6.1. Application Root and Public API

```java
// src/main/java/com/acme/shop/ShopApplication.java
package com.acme.shop;

import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {
}
```

```java
// src/main/java/com/acme/shop/inventory/StockAvailability.java
package com.acme.shop.inventory;

public interface StockAvailability {
    boolean available(String sku, int quantity);
}
```

Real repository in the `inventory` module:

```java
// src/main/java/com/acme/shop/inventory/internal/JdbcStockAvailability.java
package com.acme.shop.inventory.internal;

import com.acme.shop.inventory.StockAvailability;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
class JdbcStockAvailability implements StockAvailability {

    private final JdbcTemplate jdbc;

    JdbcStockAvailability(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Override
    public boolean available(String sku, int quantity) {
        Integer result = jdbc.queryForObject(
                "SELECT available_quantity FROM inventory_stock " +
                "WHERE sku = ?",
                Integer.class,
                sku);
        return result != null && result >= quantity;
    }
}
```

Migration applied to the test PostgreSQL instance:

```sql
-- src/main/resources/db/migration/V1__create_inventory_stock.sql
CREATE TABLE inventory_stock (
    sku VARCHAR(80) PRIMARY KEY,
    available_quantity INTEGER NOT NULL
        CHECK (available_quantity >= 0)
);
```

This is an **illustrative code sample** to explain caching and verification, not a request to create extra files in the repository. Real projects need version-compatible Spring Boot JDBC, PostgreSQL driver, Flyway and Flyway PostgreSQL module dependencies, plus the Spring Modulith test starter.

### 6.2. Fast Architecture Gate

```java
// src/test/java/com/acme/shop/ArchitectureVerificationTest.java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

import static org.assertj.core.api.Assertions.assertThat;

class ArchitectureVerificationTest {

    @Test
    void boundariesAreValidAndModulesDiscovered() {
        ApplicationModules modules =
                ApplicationModules.of(ShopApplication.class);

        assertThat(modules.getModuleByName("inventory")).isPresent();
        assertThat(modules.getModuleByName("orders")).isPresent();

        modules.verify();
    }
}
```

`ApplicationModules.of(...).verify()` runs in JUnit **without bootstrapping a Spring `ApplicationContext`**. The Maven cache speeds up downloading test libraries, yet **you cannot use an old JUnit XML report in place of running this call on a new commit**. Asserting expected modules prevents scenarios where modules disappear from the model while `verify()` still passes on the remaining graph.

### 6.3. @ApplicationModuleTest + @ServiceConnection

```java
// src/test/java/com/acme/shop/inventory/InventoryJdbcModuleTest.java
package com.acme.shop.inventory;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.testcontainers.containers.PostgreSQLContainer;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@ApplicationModuleTest
@Import(InventoryJdbcModuleTest.DatabaseFixture.class)
class InventoryJdbcModuleTest {

    private static final String POSTGRES_IMAGE = "postgres:16.6-alpine";

    @Autowired
    StockAvailability stock;

    @Autowired
    JdbcTemplate jdbc;

    @TestConfiguration(proxyBeanMethods = false)
    static class DatabaseFixture {

        @Bean
        @ServiceConnection
        PostgreSQLContainer<?> postgres() {
            return new PostgreSQLContainer<>(POSTGRES_IMAGE);
        }
    }

    @AfterEach
    void cleanupRows() {
        // Test fixture uses an isolated DB container, not production DB.
        jdbc.update(
                "DELETE FROM inventory_stock WHERE sku LIKE 'TEST-CACHE-%'");
    }

    @Test
    void usesRealJdbcAndMigratedSchema() {
        jdbc.update(
                "INSERT INTO inventory_stock " +
                "(sku, available_quantity) VALUES (?, ?)",
                "TEST-CACHE-7", 5);

        assertThat(stock.available("TEST-CACHE-7", 4)).isTrue();
        assertThat(stock.available("TEST-CACHE-7", 6)).isFalse();
    }

    @Test
    void rejectsInvalidQuantityInPostgres() {
        assertThatThrownBy(() -> jdbc.update(
                "INSERT INTO inventory_stock " +
                "(sku, available_quantity) VALUES (?, ?)",
                "TEST-CACHE-NEG", -1
        )).isInstanceOf(DataIntegrityViolationException.class);
    }
}
```

**Why `@Bean @ServiceConnection`?** With Spring Boot Testcontainers integration configured, Spring creates the container bean and manages it **alongside the `ApplicationContext` lifecycle**. `@ServiceConnection` supplies `JdbcConnectionDetails` to auto-configuration; `JdbcStockAvailability` is loaded for real inside `inventory`, not replaced by `@MockitoBean`. JUnit can cache Spring contexts; using a Spring-managed container avoids `static @Container` stopping after one test class while a cached context's `DataSource` still points to the old endpoint.

**What the code actually checks:**

1. The PostgreSQL image was found/pulled by the Docker daemon and the container started.
2. Flyway created the `inventory_stock` table with constraints in the test DB.
3. `JdbcStockAvailability` runs real SQL and returns results matching seeded data.
4. PostgreSQL rejects `available_quantity = -1` and Spring translates it to the appropriate exception.
5. `@AfterEach` cleans up committed test rows by prefix on the isolated DB.

**What the code does not check:** whether a cache hit occurred, whether the Docker image passed security scanning, or whether `orders` calls `StockAvailability` properly. Cache hits must be observed **in CI/cache logs and the Docker image store**, not inferred from a passing database test.

### 6.4. Illustrative Dependencies

```groovy
// Gradle Groovy DSL snippet; versions managed by appropriate BOM.
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-jdbc'
    implementation 'org.flywaydb:flyway-core'
    runtimeOnly 'org.flywaydb:flyway-database-postgresql'
    runtimeOnly 'org.postgresql:postgresql'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.modulith:spring-modulith-starter-test'
    testImplementation 'org.springframework.boot:spring-boot-testcontainers'
    testImplementation 'org.testcontainers:postgresql'
}
```

These dependencies **are not the entire build**: you still need the Spring Boot plugin, compatible Spring Modulith BOM/dependency management, and application configuration. For a JDBC-only service, do not add the JPA starter just for testing. `@ServiceConnection` tests on a Spring container bean **do not require** JUnit Jupiter's `@Testcontainers`/`@Container`.

### 6.5. Breaking Things to Prove Caches Don't Hide Bugs

- Change the query in `JdbcStockAvailability` from `available_quantity` to a nonexistent column, keeping the Maven cache and Docker image untouched: the test must **FAIL**.
- Change the migration `CHECK (available_quantity >= 0)` to allow negative values, keeping the local image: `rejectsInvalidQuantityInPostgres()` must **FAIL** because the exception disappears.
- Introduce a cycle or internal package import between `orders` and `inventory`, keeping caches: `ArchitectureVerificationTest` must **FAIL**.
- Revert the faults: the same caches remain in use, yet JUnit returns to PASS.

**What this proves:** caches only save **artifact/image downloads**; they must never allow **old test results** to mask source or migration changes.

## 7. Complete CI Workflow: Two Caches, Two Checks, and a Required Gate

The workflow below targets a **single Maven application** containing the illustrative classes and migrations from section 6. An architecture job runs without Docker; a PostgreSQL integration job uses dependency caching and inspects the local image before pulling. Both must **run on the current commit**, produce JUnit reports, and feed into one required gate.

```yaml
# .github/workflows/modulith-cache-quality.yml
name: modulith-cache-quality

on:
  pull_request:
  merge_group:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  architecture:
    name: architecture
    runs-on: ubuntu-latest
    timeout-minutes: 12
    steps:
      - uses: actions/checkout@v7

      - name: Install Java and restore Maven dependencies
        id: java
        uses: actions/setup-java@v6
        with:
          distribution: temurin
          java-version: '21'
          cache: maven
          cache-read-only: ${{ github.ref != 'refs/heads/main' }}

      - name: Show dependency cache status
        run: echo "Maven cache exact hit: ${{ steps.java.outputs.cache-hit }}"

      - name: Run module architecture verifier
        run: >-
          ./mvnw -B -ntp
          -Dtest=ArchitectureVerificationTest
          -Dsurefire.failIfNoSpecifiedTests=true
          test

      - name: Preserve JUnit report
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: junit-architecture
          path: target/surefire-reports/TEST-*.xml
          if-no-files-found: error

  postgres-module:
    name: postgres-module
    needs: architecture
    runs-on: ubuntu-latest
    timeout-minutes: 30
    steps:
      - uses: actions/checkout@v7

      - name: Install Java and restore Maven dependencies
        id: java
        uses: actions/setup-java@v6
        with:
          distribution: temurin
          java-version: '21'
          cache: maven
          cache-read-only: ${{ github.ref != 'refs/heads/main' }}

      - name: Inspect image locality and prepare Postgres
        shell: bash
        run: |
          if docker image inspect postgres:16.6-alpine >/dev/null 2>&1; then
            echo 'DOCKER_IMAGE_LOCAL_HIT=true'
          else
            echo 'DOCKER_IMAGE_LOCAL_HIT=false'
            docker pull postgres:16.6-alpine
          fi
          docker image inspect postgres:16.6-alpine \
            --format '{{.Id}}'

      - name: Run real JDBC module test
        run: >-
          ./mvnw -B -ntp
          -Dtest=InventoryJdbcModuleTest
          -Dsurefire.failIfNoSpecifiedTests=true
          test

      - name: Preserve JUnit report
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: junit-postgres-module
          path: target/surefire-reports/TEST-*.xml
          if-no-files-found: error

  modulith-quality-gate:
    name: modulith-quality-gate
    needs: [architecture, postgres-module]
    if: always()
    runs-on: ubuntu-latest
    steps:
      - name: Require all expected verification jobs
        env:
          ARCHITECTURE_RESULT: ${{ needs.architecture.result }}
          POSTGRES_RESULT: ${{ needs.postgres-module.result }}
        run: |
          test "$ARCHITECTURE_RESULT" = "success"
          test "$POSTGRES_RESULT" = "success"
```

### Reading the Workflow Accurately

1. `setup-java@v6` manages the **Maven dependency cache**; `cache-read-only` prevents PRs from writing new caches. Fresh GitHub-hosted runners still clone, compile, and run tests.
2. `architecture` runs `ArchitectureVerificationTest` with fail-if-no-specified-tests; it **does not start Docker**.
3. `postgres-module` may find the Docker image locally or need to pull it, using the **exact same tag** `postgres:16.6-alpine` as Java Testcontainers.
4. `docker image inspect` checks the image in the **PostgreSQL job's daemon**, not a cross-job "GitHub Actions Docker cache".
5. `./mvnw ... test` still runs real JUnit. `-Dtest` targets the class explicitly; `surefire.failIfNoSpecifiedTests` reduces the chance of green runs when a class is renamed or missing.
6. `upload-artifact` preserves JUnit XML so reviewers can verify tests executed versus infrastructure failure; artifact names differ by job.
7. `modulith-quality-gate` uses `if: always()` and checks that **both jobs have `result = success`**. Failed/cancelled/skipped jobs never turn into PASS.

**Prerequisites before copying:** Maven Surefire and JUnit Jupiter must be compatibly configured, the project root must contain the test classes, and PostgreSQL integration dependencies/migrations must exist. In multi-module Maven, `-Dtest=...` from the reactor root can fail modules lacking that test; target **the exact module owning the JUnit class** and verify the report path. This workflow example is instructional configuration, not an auto-written workflow in the repository.

### The Required Gate Must Be Configured on the Repository

In GitHub **Settings → Rules → Rulesets** or branch protection, enable **Require status checks to pass before merging**, add `modulith-quality-gate` to the required list, and test with a PR containing an SQL/schema error. When using a merge queue, `merge_group` must produce the check on the corresponding merge-group commit.

If you only create the workflow without enabling branch protection, PRs can still be merged depending on repository permissions even when tests are red. Furthermore, a standalone job skipped via `if` can count as a satisfied status in some setups; a required aggregator explicitly checking job results as shown prevents that bug.

### Why Not "Cache the Docker Image Across Both Jobs" in the Example?

`architecture` doesn't need the image; `postgres-module` has its own Docker daemon. We **do not add an image download step** to `architecture` hoping `postgres-module` reuses it: that only wastes time and does not populate the next job's daemon. When running multiple infrastructure tests within the same job, pre-pulling **once at the start of the job** avoids duplicate pulls across those test classes.

### Fast Feedback vs. Cost

`needs: architecture` ensures the PostgreSQL job starts only when architecture passes: avoiding container cost when a PR already violates module boundaries, while increasing end-to-end latency compared to parallel runs. Teams optimizing wall-clock time can run both jobs in parallel—**still keeping the required aggregator and fail-on-missing-test**. That is a scheduling choice, not a caching mechanism.

## 8. Cache Security: Checksums, Trust Sources, and Poisoning Risks

Caching **distributes artifacts faster**, meaning if an artifact or cache is tampered with, risk also spreads faster. Never equate a cache hit with "safe artifact".

### Risk Matrix

| Risk | How It Happens | Practical Mitigation |
| --- | --- | --- |
| Cache poisoning from untrusted PRs | Workflow lets fork code write to a shared cache restored by protected branches | Use **read-only** caches on PRs, restrict tokens/permissions, isolate scopes |
| Modified Maven/Gradle artifacts | SNAPSHOT/dynamic versions, compromised repository/mirror | Pin versions, use lockfiles where suitable, verify checksums |
| Docker tag drift | `postgres:16` points to a new digest while a self-hosted runner keeps the old image | Pin approved patches/digests, image refresh workflow, verify digests |
| Cache accidentally captures secrets | Caching `~/.m2/settings.xml`, Gradle properties, credential files | Cache only needed dependency paths; supply secrets from runner/secret store |
| Reusing old test results | Restoring `target/surefire-reports` or `build/test-results` and skipping JUnit | Never use cached test reports as evidence; fail if tests didn't run |
| Reusable container retains data | Using `withReuse(true)` in CI | Fresh containers and fixture isolation; reuse **layers** only |
| Image contains CVEs | "Already cached" so old image is never updated | Security scanning, patch cadence, approved digests/SBOMs |
| Multiple platform architectures | Cache/digest for `amd64` incompatible on `arm64` | Key by OS/arch; select matching manifests/platforms |

### Rules for Pull Requests from Forks

- `permissions: contents: read` is a sound baseline for test jobs.
- Never pass production secrets into untrusted PR jobs; never use `pull_request_target` to run PR code with write-privileged tokens.
- Restrict cache writes from PRs; restore caches according to branch/repository scoping and GitHub Actions keys.
- Never allow caches to point to directories containing JDK trust stores, credentials, or test signing keys modifiable in PRs without controls.
- On self-hosted runners, isolate the Docker daemon/workspace and prune risky images/containers per policy; running untrusted PRs on a runner with access to internal production networks is a severe risk.

### Invalidation Must Have a Verifiable Path

| Change | What Must Be Invalidated / Refreshed? |
| --- | --- |
| `pom.xml` changes dependencies/plugins | Corresponding Maven dependency key |
| `build.gradle(.kts)`/version catalog/lockfile changes | Gradle dependency/config cache per inputs |
| App `Dockerfile` changes | BuildKit image build cache for relevant layers/context |
| `POSTGRES_IMAGE` changes tag/digest | Local Docker image matching and pre-pull with same reference |
| Flyway SQL migration changes while Docker tag stays same | **No image cache miss needed**; must **re-run migrations/JUnit** |
| Java business code changes while POM stays same | Dependency cache HIT is valid; **JUnit must re-run** |

**Important:** source changes may **not invalidate the Maven cache**, and that is expected behavior. "Unchanged cache" does not mean "unchanged test result"; JUnit still runs against the newly compiled classes.

## 9. Measuring Cache Effectiveness and Diagnosing Real Bottlenecks

Never evaluate caching via a single run that "looked faster after adding YAML". Compare **in the same environment and record evidence**: same JDK, runner type, dependency set, Docker image tag/digest, test classes, registry state, and JUnit assertion count.

### Breaking Down Time by Phase

| Phase | Start / End of Measurement | Signals and What to Record |
| --- | --- | --- |
| Restore dependency cache | `setup-java`/`setup-gradle` start → finish | `cache-hit`, bytes restored, action duration |
| Maven/Gradle resolve & compile | Wrapper command start → before JUnit test execution | Download logs, build scan/summary if allowed by project |
| Docker pull | `docker image inspect`/`pull` start → completion | Local hit/miss, pull duration, image ID/digest |
| Container startup + migrations | Testcontainers create → readiness → Flyway migration | Container logs/test timeline, context count |
| JUnit execution | Test class start → assertions finish | JUnit XML testcase count, failures, test duration |
| Save cache | Post-step cache upload | Size, duration, eviction/success status |

**Cache hit is metadata; test pass is behavioral proof.** A tracking table should capture both:

| CI Run | Maven Cache | Local Docker Image | `ArchitectureVerificationTest` | `InventoryJdbcModuleTest` |
| --- | --- | --- | --- | --- |
| Cold-run (illustrative) | MISS | MISS | Executed + PASS | Executed + PASS |
| Warm dependencies, cold Docker (illustrative) | HIT | MISS | Executed + PASS | Executed + PASS |
| Warm both on self-hosted runner (illustrative) | HIT | HIT | Executed + PASS | Executed + PASS |
| Regression after editing SQL (illustrative) | HIT | HIT | Executed + PASS | **Executed + FAIL** |

These are **illustrative scenarios**, not live measurements from a repository. The final row is especially critical: **hits on both caches must still let the fresh SQL test report FAIL** when a change introduces a violation.

### How to Run a Controlled Cold/Warm Experiment

1. Record runner OS/architecture, Java version, Maven/Gradle version, image reference, and test class count.
2. Run a baseline without the dependency cache or image store (in a permitted test environment). Do not wipe production/shared caches to simulate "cold"; use a separate test key or fresh runner.
3. Re-run the exact same commit keeping all other factors constant; log cache hit/miss and Docker image ID.
4. Compare **total job duration** and each individual phase. Remember restoring/uploading caches also takes time.
5. Make a Java edit without altering the POM, verifying Maven cache still hits while JUnit **re-runs**.
6. Make a SQL migration edit (without changing the Docker image), verifying the DB test re-runs on the new schema and catches regressions.
7. Run the full test suite per policy to surface failures caused by context caching, data cleanup, or image sharing.

### Don't Turn Measurement into Cache Churn

Never wipe all of `~/.m2`, `~/.gradle`, or Docker images on a **shared self-hosted runner** while other jobs are running. To evaluate cold starts, use an isolated experimental runner/namespace or reviewed experimental cache key. Image cleanup belongs to runner administration on a clear storage schedule/policy, not arbitrary `docker system prune -af` commands inside PR jobs.

### Diagnostic Table When CI Is Slow or Results Look Suspicious

| Symptom | Common Cause | Where to Investigate |
| --- | --- | --- |
| Maven cache misses on every commit | Wrong/frequently changing `cache-dependency-path`, branch scope, key | Inspect action summary, hash inputs, scope, write permissions |
| Gradle job is slow despite `setup-gradle` cache HIT | Slow compile, tests, or container startup; not dependency resolution | Measure each phase; don't add overlapping caches |
| Both `setup-java` and `setup-gradle` restore `~/.gradle` | Two cache managers interfering on the same Gradle User Home | Remove one cache manager |
| `docker image inspect` returns NOT FOUND despite Maven cache HIT | Two separate caching systems; fresh hosted runner | Check the Docker daemon's image locality and registry |
| Image was pre-pulled yet Testcontainers still pulls | Different tag/digest, helper image, or `alwaysPull` policy | Compare image names, image logs, pull policy |
| On self-hosted runner, image tag misses new patch | Local tag holds stale image or local-preference policy | Pin new digest and refresh per policy |
| Docker image is local yet tests stay slow | PostgreSQL startup/migrations/readiness, Spring context bootstrap | Check test/container logs, optimize fixtures |
| `test` reports `FROM-CACHE` with no fresh execution | Task-output caching or skipped task | Verify test task policy, XML reports, and build logs |
| PostgreSQL test only fails in full suite | Context cache, container lifecycle, or leftover fixture data | Check container owner, transactions/cleanup |
| Green PR yet `ArchitectureVerificationTest` missing from reports | Wrong Surefire/Gradle filter, naming, or source set | Fail-on-missing-test, required report guard |
| CI auto-retries to PASS after first-run FAIL | Flaky test masked | Preserve first-run results, fix race/timeout |

### In What Order Should You Optimize?

The effective order is usually: **eliminate redundant dependency downloads**, measure actual Docker image downloads, organize test classes to reuse **valid Spring contexts within a job**, trim expensive migrations/fixtures, and only then consider upgrading runners, registry mirrors, or remote caches. Never start with shared container reuse or dropping required integration tests just to "hit a time target".

## 10. Hands-on Exercise, Verification Questions, and Operational Checklist

### Scenario

A team has two CI jobs:

```text
Job A: architecture-fast
  - Java 21, Maven dependency cache
  - ArchitectureVerificationTest
  - OrdersFastModuleTest (@ApplicationModuleTest + @MockitoBean)
  - No Docker

Job B: postgres-integration
  - Java 21, Maven dependency cache
  - PostgreSQLContainer("postgres:16.6-alpine")
  - InventoryJdbcModuleTest + Flyway migration
  - Test runner: ephemeral GitHub-hosted runner
```

After enabling `cache: maven`, Job A gets faster, yet Job B still pulls the PostgreSQL image on the next run. Someone suggests caching `target/` and enabling `TESTCONTAINERS_REUSE_ENABLE=true` to "avoid running tests repeatedly".

### Exercise 1 — Diagnose and Fix Configuration

Explain why a Maven cache HIT does not make the PostgreSQL image appear in Job B. Then fix the **strategy**, without weakening test assertions:

1. Use `docker image inspect postgres:16.6-alpine` in **Job B** to observe local hits/misses.
2. Ensure the image in Java and Job B's pre-pull match the reviewed tag/digest.
3. Keep the Maven dependencies cache; do not cache `target/` or JUnit XML as fresh test results.
4. Do not enable reusable Testcontainers in CI; containers need proper cleanup and data isolation.
5. If cold image pulls dominate runtime, consider a registry mirror or self-hosted runners with preloaded images, while accounting for security/isolation.
6. The required gate must still run `ArchitectureVerificationTest` and `InventoryJdbcModuleTest`, never skipped.

### Exercise 2 — Verify Correctness When Caches HIT

**Test A:** keep the POM and Docker tag unchanged, break the SQL query:

```java
// Intentional error for testing, never merge.
"SELECT quantity_available FROM inventory_stock WHERE sku = ?"
```

Since the migration only has `available_quantity`, `InventoryJdbcModuleTest` must **FAIL** even though both Maven and Docker caches HIT. If JUnit doesn't execute because test results were cached/skipped, the quality gate is broken.

**Test B:** keep caches, alter the constraint:

```sql
-- Intentional error: removes nonnegative check.
available_quantity INTEGER NOT NULL
```

`rejectsInvalidQuantityInPostgres()` must **FAIL** because PostgreSQL no longer rejects `-1`. This verifies the new migration actually ran on a fresh/isolated test DB.

**Test C:** keep caches, add an import to `inventory.internal` from another module (assuming Java visibility permits). `ArchitectureVerificationTest` must **FAIL** when `ApplicationModules.verify()` catches the broken module boundary. Valid dependency caches must never mask this result.

### 12 Self-Check Questions

| Question | Key Answer |
| --- | --- |
| 1. Does `cache: maven` cache Docker images? | **No**, it caches the local Maven repository/artifacts |
| 2. What does `setup-java` output `cache-hit=true` prove? | An exact-match dependency cache was restored; **does not** prove JUnit ran |
| 3. Why does a Docker image HIT on a laptop yet MISS on a GitHub-hosted runner? | Two different Docker daemons/image stores |
| 4. Does pre-pulling an image before Testcontainers always shorten a cold job? | **No**; often it just shifts the download into an earlier step |
| 5. Why not cache `/var/lib/docker` like `~/.m2/repository`? | Docker store/overlay metadata is not a portable or safe archive cache |
| 6. Does `BuildKit type=gha` automatically cache `postgres:16.6-alpine` for Testcontainers? | **No**; it caches build layers when building Docker images |
| 7. Should `PullPolicy.alwaysPull()` be enabled on every PR? | Not by default; it negates local image caching |
| 8. Is a specific image tag immutable enough? | Not always; pin a verified digest if strict reproducibility is needed |
| 9. Is `withReuse(true)` suitable for required CI? | **No**, per Testcontainers guidance on experimental reusable containers |
| 10. Should JUnit XML be cached as a PASS result for a new commit? | **No**; require fresh execution and fresh test reports |
| 11. When should the Maven/Gradle dependency cache invalidate? | When dependency/build inputs in the cache key change, not on every Java source edit |
| 12. Is letting fork PRs freely write to shared caches safe? | No; require read-only caches, strict permissions, and provenance policies |

### Quality Gate Acceptance Checklist

- [ ] Clearly distinguishes **dependency cache, task-output cache, Docker image store, and BuildKit cache**.
- [ ] Maven/Gradle cache managers do not overlap; keys reflect dependency inputs and environment properly.
- [ ] Neither settings/secrets nor test results are cached to replace JUnit execution.
- [ ] Logs capture `cache-hit` and Docker image inspection in **the job using containers**.
- [ ] Testcontainers image name/digest matches reviewed pre-pull/mirror configuration.
- [ ] No `latest`/dynamic image tags are used for required integration tests.
- [ ] Image CVEs/digests have a refresh and approval schedule, never frozen indefinitely in caches.
- [ ] Experimental reusable containers are not enabled and cleanup is never disabled just to save time.
- [ ] `ApplicationModules.verify()` executes on the compiled classes of the current PR.
- [ ] `@ApplicationModuleTest` with PostgreSQL uses real repositories/migrations, without mocking the verification target.
- [ ] Negative tests performed: broken SQL/constraints/module boundaries fail tests **even on cache HITS**.
- [ ] JUnit XML proves executed testcases exist—not stale restored reports or zero tests.
- [ ] Required status check aggregates all mandatory jobs accurately, never treating skipped/failed jobs as PASS.
- [ ] CI measures **restore time, image pull time, startup time, and test duration** rather than total duration alone.
- [ ] Self-hosted runner/registry mirror strategies enforce storage limits, isolation, and access controls.

**Remember:** dependency caching reduces JAR downloads for Maven/Gradle; Docker image locality reduces layer downloads for Testcontainers; BuildKit caching serves building custom images. **No caching mechanism replaces verifying architecture, databases, events, or integrations on the current commit.** A well-designed quality gate is both **fast on cache HITs** and **red on regressions**, while safely governing versions, lifecycles, cache sources, and artifact provenance.

### References

- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Boot — Testcontainers and Service Connections](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html)
- [GitHub Actions — actions/setup-java: dependency cache, cache-hit, cache-read-only](https://github.com/actions/setup-java)
- [Gradle GitHub Actions — setup-gradle caching, read-only cache, and avoiding duplicate mechanisms](https://github.com/gradle/actions/blob/main/docs/setup-gradle.md)
- [Gradle — Build Cache](https://docs.gradle.org/current/userguide/build_cache.html)
- [Gradle — TaskOutputs cacheIf/doNotCacheIf API](https://docs.gradle.org/current/javadoc/org/gradle/api/tasks/TaskOutputs.html)
- [Testcontainers for Java — Image Pull Policies](https://java.testcontainers.org/features/advanced_options/)
- [Testcontainers for Java — Reusable Containers: experimental, not for CI](https://java.testcontainers.org/features/reuse/)
- [Testcontainers for Java — Configuration](https://java.testcontainers.org/features/configuration/)
- [Docker — GitHub Actions BuildKit Cache](https://docs.docker.com/build/cache/backends/gha/)
- [Docker — External Build Cache Backends](https://docs.docker.com/build/cache/backends/)
- [GitHub Actions — Caching dependencies to speed up workflows](https://docs.github.com/en/actions/using-workflows/caching-dependencies-to-speed-up-workflows)
- [GitHub — Required Status Checks](https://docs.github.com/en/pull-requests/how-tos/merge-and-close-pull-requests/troubleshooting-required-status-checks)

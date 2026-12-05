# Ensuring CI and Developer Machines Use Compatible Configurations

## 1. Which Environment Contract Drift Is Behind "It Works on My Machine"?

A developer runs `./gradlew test` locally: every `orders` test turns green. On the exact same commit, CI fails creating the `ApplicationContext` due to a missing `shop.orders.currency`. Or both pass green, yet the developer ran JDK 17/H2 while CI ran JDK 21/PostgreSQL; a mapping or transaction bug only manifests in one environment. The problem is not merely different machines, but **critical test assumptions that were never standardized or verified**.

In the **CI and quality gates** chapter of `SPRING_MODULITH_VERIFICATION_TESTING`, we already have checks like `ApplicationModules.verify()`, `@ApplicationModuleTest`, event, database, and integration tests. Those checks serve as trustworthy quality gates only when **the same commit is verified under meaningfully equivalent configurations** on developer machines and CI.

**Compatible does not mean identical hardware.** A laptop may run macOS/Windows while CI runners run Linux; RAM, workspace paths, and Docker daemons differ. What must hold is that those differences **never alter the contracts the tests claim to verify**.

| Contract Group | What Must Be Equivalent | Drift Symptoms to Catch |
| --- | --- | --- |
| **Toolchain** | Java version for compiling/running tests, Gradle wrapper, dependency resolution | Local uses JDK 17 while CI uses 21; system `gradle` used instead of wrapper |
| **Spring runtime** | Active profiles, effective properties, bean conditions, module bootstrap scope | Local has a hidden env var missing in CI; different adapters enabled |
| **Module contract** | `ApplicationModules` scans the same application root and dependency graph | Local skips architecture test while CI runs it, or vice versa |
| **Behavior/events** | Test fixtures, mock scope, event payloads, transaction phases | Local mocks collaborator while CI tests real provider under the same "module test" name |
| **Infrastructure** | Database engine/schema/migrations, broker protocol and version when contracted | Local H2 vs. CI PostgreSQL for the same SQL test |
| **Determinism** | Timezone/locale, charset, clock/IDs, parallelism, and test data ordering | Test passes in UTC but fails in Vietnam time; state reused across tests |
| **Evidence** | Mandatory test set executed and reported | CI reports `BUILD SUCCESSFUL` despite `@Disabled` tests or zero-match filters |

**Lesson goal:** lock down conditions that affect outcomes, write Java/JUnit tests **observing effective configuration**, and fail CI whenever unexpected configuration appears or mandatory tests fail to execute.

### Acceptance Criteria

| ID | What Must Hold | Evidence |
| --- | --- | --- |
| `PARITY-01` | Test JDK is 21; Gradle comes from repository wrapper | Gradle toolchain, version reports, JUnit assertions |
| `PARITY-02` | Local and CI share `test` profile and `orders` policy | `@ActiveProfiles` + assertions on actual `@ConfigurationProperties` |
| `PARITY-03` | Missing/invalid config is rejected at bootstrap | `ApplicationContextRunner` negative tests |
| `PARITY-04` | SQL integration actually uses PostgreSQL 16 in both environments | `@Testcontainers` + JDBC assertions |
| `PARITY-05` | Architecture and module contracts are never skipped | `ApplicationModules.verify()`, `PublishedEvents`, JUnit XML evidence |
| `PARITY-06` | Config edits causing drift must turn the gate red | Negative drills and required CI status check |

## 2. Locking the Toolchain: JDK, Gradle Wrapper, and Dependency Versions

When local uses a system-installed Gradle while CI uses the wrapper, or a developer runs a different JVM from the test JVM, comparing outcomes is unreliable. Establish **one canonical source** in the repository:

1. Commit `gradlew`, `gradlew.bat`, and wrapper JAR/properties per repository policy.
2. Run `./gradlew` on Unix/macOS and `gradlew.bat` on Windows; **never mix with a separately installed `gradle` command**.
3. Specify the Java toolchain for both sources and tests.
4. Manage Spring Boot/Spring Modulith versions via compatible BOM/dependency management; consider dependency locking and checksum verification if adopted by the organization.
5. In CI, log JDK/Gradle versions to reconcile against local runs.

Example **`build.gradle` (Groovy DSL, excerpt)**:

```groovy
// Assumes project applies Java/Spring Boot plugins
// and has a compatible Spring Boot + Spring Modulith BOM.

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}

tasks.withType(Test).configureEach {
    useJUnitPlatform()

    // Passed to the test JVM regardless of runner
    // default timezone/locale.
    systemProperty 'user.timezone', 'UTC'
    systemProperty 'user.language', 'en'
    systemProperty 'user.country', 'US'
}

dependencies {
    implementation(
        'org.springframework.modulith:spring-modulith-starter-core')
    implementation(
        'org.springframework.boot:spring-boot-starter-validation')

    testImplementation(
        'org.springframework.boot:spring-boot-starter-test')
    testImplementation(
        'org.springframework.modulith:spring-modulith-starter-test')
}
```

On the CLI, developers check:

```bash
java -version
./gradlew --version
./gradlew --no-daemon --console=plain test
```

`java -version` prints the shell's Java, which **may differ from Gradle's test toolchain Java**. Hence we still need assertions inside the test JVM in section 4. With Java toolchains, Gradle uses a discovered JDK 21 or downloads one per toolchain resolver settings; the academic requirement is **tests actually run on JDK 21**, not forcing identical `JAVA_HOME` paths on every machine.

### Dependency Drift Even When JDK Matches

Two Gradle runs can still diverge due to dynamic versions like `1.+`, shifting SNAPSHOTs, or different BOMs. When investigating, run:

```bash
./gradlew dependencies --configuration testRuntimeClasspath

./gradlew dependencyInsight \
  --dependency spring-modulith \
  --configuration testRuntimeClasspath
```

Commit version catalogs/lockfiles and wrapper metadata if the project uses them. Never pass `--refresh-dependencies` on one side and compare against the other as if under identical conditions. If dependencies need updates, update them **in a tested PR** rather than letting two environments resolve differently behind the scenes.

### Don't Equate Runtime Parity with Absolute Immutability

CI may run `temurin 21` while a developer uses another JDK 21 vendor; for many Java contracts that is compatible enough, yet if the project relies on native libraries, TLS providers, or GC-specific behavior, pin the vendor in policy. State **explicitly which conditions must match**, rather than merely saying "both run Java".

## 3. A Single Test Profile Source and Clear Precedence Rules

To prevent "machine A has an env var, machine B lacks it", place **non-sensitive test values** into the same repository.

Example `src/test/resources/application-test.yml`:

```yaml
shop:
  orders:
    currency: VND
    reservation-ttl: 15m
    max-attempts: 3
  notifications:
    external-enabled: false
```

This is a **lesson configuration sample**, not a file created by this task. Local and CI use the exact commit-versioned test file. Values like currency, TTL, and feature flags must be asserted by tests to catch environment variable overrides.

In Spring Test:

```java
@org.springframework.modulith.test.ApplicationModuleTest
@org.springframework.test.context.ActiveProfiles("test")
class OrdersConfigurationParityTest {
    // Assertions appear in section 4.
}
```

`@ActiveProfiles("test")` intentionally selects the profile regardless of whether a developer enabled `dev` in their IDE. However, profiles **do not lock down every property**: environment variables, system properties, `@TestPropertySource`, and `@DynamicPropertySource` can override them per Spring Boot/TestContext precedence.

Example environment override bound via relaxed binding:

```bash
# COUNTER-EXAMPLE: if tests expect VND, this override introduces drift.
export SHOP_ORDERS_CURRENCY=USD
./gradlew test
```

Therefore, **having `application-test.yml` alone is insufficient**. Tests must assert **resolved/bound effective values**, not merely compare YAML contents in Git.

### Recommended Configuration Sources

| Category | Recommended Source | How to Protect |
| --- | --- | --- |
| Business rules used in tests | Versioned `application-test.yml` | Assert exact effective values |
| Integration secrets | CI secrets/local secret store, never committed | Test presence/connectivity; never log values |
| Testcontainers JDBC URL | `@DynamicPropertySource` | Assert real dialect/version/schema |
| Override for one specific scenario | `@TestPropertySource` on **that specific test** | Never apply broadly to parity smoke tests |
| Production feature flags | Dedicated deployment config | Smoke tests or pre-rollout validation gates |
| Local IDE settings | IDE run configurations | Must never quietly alter expectations of required tests |

**A common mistake:** putting `@TestPropertySource(properties = "shop.orders.currency=VND")` directly on the "parity test". The assertion always sees VND even if `application-test.yml` or the environment drifts; the test **masked the very config source it meant to check**. Reserve `@TestPropertySource` for scenarios needing overrides, while the main parity test reads the shared profile without overriding business keys.

## 4. JUnit Module Test Observing Effective Configuration and Real Behavior

The sample app has two application modules: `catalog` exposes a pricing API, and `orders` uses that API alongside its own config.

```text
com.example.shop/
├── ShopApplication.java
├── catalog/
│   ├── CatalogPrices.java
│   └── internal/StaticCatalogPrices.java
└── orders/
    ├── package-info.java
    ├── QuotePrepared.java
    ├── OrderQuoteService.java
    └── internal/
        ├── OrdersSettings.java
        └── OrdersConfiguration.java

src/test/java/com/example/shop/
├── ModuleArchitectureTest.java
└── orders/
    ├── OrdersConfigurationParityTest.java
    └── OrdersSettingsValidationTest.java
```

Root application and public API:

```java
// src/main/java/com/example/shop/ShopApplication.java
package com.example.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {
    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
```

```java
// src/main/java/com/example/shop/catalog/CatalogPrices.java
package com.example.shop.catalog;

public interface CatalogPrices {
    long priceMinor(String sku, String currency);
}
```

A minimal provider implementation so a full context can start when integration tests don't use mocks:

```java
// src/main/java/com/example/shop/catalog/internal/StaticCatalogPrices.java
package com.example.shop.catalog.internal;

import com.example.shop.catalog.CatalogPrices;
import org.springframework.stereotype.Service;

@Service
class StaticCatalogPrices implements CatalogPrices {

    @Override
    public long priceMinor(String sku, String currency) {
        if ("SKU-1".equals(sku) && "VND".equals(currency)) {
            return 125_000L;
        }
        throw new IllegalArgumentException(
            "Unsupported SKU or currency");
    }
}
```

Core configuration internal to `orders`:

```java
// src/main/java/com/example/shop/orders/internal/OrdersSettings.java
package com.example.shop.orders.internal;

import java.time.Duration;
import jakarta.validation.constraints.AssertTrue;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties(prefix = "shop.orders")
public record OrdersSettings(
    @NotBlank String currency,
    @NotNull Duration reservationTtl,
    @Min(1) @Max(5) int maxAttempts
) {
    @AssertTrue(message = "reservationTtl must be positive")
    public boolean isReservationTtlPositive() {
        return reservationTtl != null
            && reservationTtl.compareTo(Duration.ZERO) > 0;
    }
}
```

```java
// src/main/java/com/example/shop/orders/internal/OrdersConfiguration.java
package com.example.shop.orders.internal;

import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
@EnableConfigurationProperties(OrdersSettings.class)
class OrdersConfiguration {
}
```

`OrdersSettings` lives in an internal package so other modules don't adopt it as a contract. Registration via `@EnableConfigurationProperties` must stay within the module test's scan scope. `@Validated` requires a Jakarta Bean Validation provider; the validation dependency was declared in section 2.

Event/result and service definitions:

```java
// src/main/java/com/example/shop/orders/QuotePrepared.java
package com.example.shop.orders;

import java.time.Duration;

public record QuotePrepared(
    String orderId,
    String currency,
    long amountMinor,
    Duration reservationTtl
) {
}
```

```java
// src/main/java/com/example/shop/orders/OrderQuoteService.java
package com.example.shop.orders;

import com.example.shop.catalog.CatalogPrices;
import com.example.shop.orders.internal.OrdersSettings;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderQuoteService {

    private final CatalogPrices catalog;
    private final OrdersSettings settings;
    private final ApplicationEventPublisher events;

    public OrderQuoteService(
            CatalogPrices catalog,
            OrdersSettings settings,
            ApplicationEventPublisher events) {
        this.catalog = catalog;
        this.settings = settings;
        this.events = events;
    }

    public QuotePrepared prepare(String orderId, String sku) {
        if (orderId == null || orderId.isBlank()
                || sku == null || sku.isBlank()) {
            throw new IllegalArgumentException(
                "Invalid orderId/sku");
        }

        long amount = catalog.priceMinor(
            sku, settings.currency());

        if (amount <= 0) {
            throw new IllegalStateException(
                "Catalog price must be positive");
        }

        var event = new QuotePrepared(
            orderId, settings.currency(),
            amount, settings.reservationTtl());

        events.publishEvent(event);
        return event;
    }
}
```

Dependency restriction:

```java
// src/main/java/com/example/shop/orders/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "catalog"
)
package com.example.shop.orders;
```

### Right-Targeted Test: Effective Values + Beans + Events

```java
// src/test/java/com/example/shop/orders/
// OrdersConfigurationParityTest.java
package com.example.shop.orders;

import com.example.shop.catalog.CatalogPrices;
import com.example.shop.orders.internal.OrdersSettings;
import java.time.Duration;
import java.time.ZoneId;
import java.util.Locale;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.core.env.Environment;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.BDDMockito.given;

@ApplicationModuleTest
@ActiveProfiles("test")
class OrdersConfigurationParityTest {

    @Autowired
    Environment environment;

    @Autowired
    OrdersSettings settings;

    @Autowired
    OrderQuoteService orders;

    @MockitoBean
    CatalogPrices catalog;

    @Test
    void testProfileAndEffectivePolicyAreIdentical(
            PublishedEvents events) {

        assertThat(environment.getActiveProfiles())
            .containsExactly("test");

        assertThat(settings.currency()).isEqualTo("VND");
        assertThat(settings.reservationTtl())
            .isEqualTo(Duration.ofMinutes(15));
        assertThat(settings.maxAttempts()).isEqualTo(3);

        // Assertions run inside the test JVM, not just java -version
        // in the developer's shell.
        assertThat(Runtime.version().feature()).isEqualTo(21);
        assertThat(ZoneId.systemDefault().getId())
            .isEqualTo("UTC");
        assertThat(Locale.getDefault()).isEqualTo(Locale.US);

        given(catalog.priceMinor("SKU-1", "VND"))
            .willReturn(125_000L);

        QuotePrepared result =
            orders.prepare("ORD-1", "SKU-1");

        assertThat(result).isEqualTo(new QuotePrepared(
            "ORD-1", "VND", 125_000L,
            Duration.ofMinutes(15)));

        assertThat(events.ofType(QuotePrepared.class))
            .singleElement()
            .satisfies(event ->
                assertThat(event).isEqualTo(result));
    }
}
```

What this test proves:

- Same `test` profile and **bound** `@ConfigurationProperties` values; an env var altering currency makes the assertion fail.
- Actual test JVM is Java 21, and timezone/locale match conventions.
- Real `orders` service runs with effective properties while the public `CatalogPrices` port is intentionally mocked in `STANDALONE`.
- `PublishedEvents` captures the exact domain event; **does not** infer Kafka/broker receipt.

**Version caveat:** `@MockitoBean` is provided from Spring Framework 6.2+ and requires compatible Boot/Spring Modulith. Older stacks can use the matching `@MockBean`. The test does not necessarily prove every bean in a full production context works; that is the job of dedicated integration/smoke tests.

## 5. Negative Configuration Tests and Catching Developer-Machine Overrides

An `@ApplicationModuleTest` with intentionally broken properties normally fails during context initialization before any JUnit method executes. To turn **"missing/invalid config must fail-fast"** into an explicit assertion, use Spring Boot's `ApplicationContextRunner`.

```java
// src/test/java/com/example/shop/orders/
// OrdersSettingsValidationTest.java
package com.example.shop.orders;

import com.example.shop.orders.internal.OrdersSettings;
import org.junit.jupiter.api.Test;
import org.springframework.boot.autoconfigure.AutoConfigurations;
import org.springframework.boot.autoconfigure.validation.ValidationAutoConfiguration;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.boot.test.context.runner.ApplicationContextRunner;
import org.springframework.context.annotation.Configuration;

import static org.assertj.core.api.Assertions.assertThat;

class OrdersSettingsValidationTest {

    private final ApplicationContextRunner runner =
        new ApplicationContextRunner()
            .withConfiguration(AutoConfigurations.of(
                ValidationAutoConfiguration.class))
            .withUserConfiguration(PropertiesOnly.class);

    @Test
    void completePolicyBindsSuccessfully() {
        runner.withPropertyValues(
            "shop.orders.currency=VND",
            "shop.orders.reservation-ttl=15m",
            "shop.orders.max-attempts=3"
        ).run(context -> {
            assertThat(context.getStartupFailure()).isNull();

            OrdersSettings policy =
                context.getBean(OrdersSettings.class);

            assertThat(policy.currency()).isEqualTo("VND");
            assertThat(policy.reservationTtl())
                .isEqualTo(java.time.Duration.ofMinutes(15));
        });
    }

    @Test
    void blankCurrencyIsRejected() {
        runner.withPropertyValues(
            "shop.orders.currency=",
            "shop.orders.reservation-ttl=15m",
            "shop.orders.max-attempts=3"
        ).run(context ->
            assertThat(context.getStartupFailure()).isNotNull());
    }

    @Test
    void zeroTtlIsRejected() {
        runner.withPropertyValues(
            "shop.orders.currency=VND",
            "shop.orders.reservation-ttl=0s",
            "shop.orders.max-attempts=3"
        ).run(context ->
            assertThat(context.getStartupFailure()).isNotNull());
    }

    @Test
    void invalidAttemptBudgetIsRejected() {
        runner.withPropertyValues(
            "shop.orders.currency=VND",
            "shop.orders.reservation-ttl=15m",
            "shop.orders.max-attempts=0"
        ).run(context ->
            assertThat(context.getStartupFailure()).isNotNull());
    }

    @Configuration(proxyBeanMethods = false)
    @EnableConfigurationProperties(OrdersSettings.class)
    static class PropertiesOnly {
    }
}
```

**Why pass explicit invalid values in negative tests?** A "missing property test" that merely omits the key from `withPropertyValues(...)` could accidentally receive a value from an environment variable on a laptop. Setting `currency=` or `reservation-ttl=0s` ensures the bad scenario does not depend on external machine variables. Meanwhile, `OrdersConfigurationParityTest` omits key overrides so it **detects** external variables altering shared configuration.

Verification scope:

| Test | Proves | Does Not Prove |
| --- | --- | --- |
| `OrdersSettingsValidationTest` | Binding/validation and fail-fast | Module component scan/service wiring |
| `OrdersConfigurationParityTest` | Profile and effective values inside module context | SQL dialect, broker, full production configuration |
| Full-context smoke test | Bean conditions/adapters of target environment | Every network/transaction failure case |
| Testcontainers integration | Real DB/broker per contract | Every production-specific setting |

**Never "fix" missing-property CI errors by mocking `OrdersSettings` or adding fake defaults.** Fix the config/validation source while keeping tests covering both good and bad cases. If a project needs to fail when *a key is literally absent*, add a negative test in a fully isolated environment stripped of external property sources, rather than assuming the process environment is always empty.

## 6. Identical Database Semantics: Testcontainers Instead of Assuming H2 Equals PostgreSQL

An app may use H2 in fast module tests, yet H2 tests **cannot prove** PostgreSQL SQL dialects, isolation, unique constraints, or production migrations will succeed. When contracts involve the DB, local and CI should run **the exact database engine being verified**.

PostgreSQL integration test example using `@Testcontainers` with a pinned image tag and `@DynamicPropertySource` to inject dynamic JDBC URL/credentials:

```java
// src/test/java/com/example/shop/DatabaseParityTest.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@SpringBootTest
@ActiveProfiles("test")
class DatabaseParityTest {

    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16.4");

    @DynamicPropertySource
    static void datasource(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.datasource.url", postgres::getJdbcUrl);
        registry.add(
            "spring.datasource.username", postgres::getUsername);
        registry.add(
            "spring.datasource.password", postgres::getPassword);
    }

    @Autowired
    JdbcTemplate jdbc;

    @Test
    void databaseEngineIsPostgres16() {
        String version = jdbc.queryForObject(
            "select version()", String.class);

        assertThat(version)
            .startsWith("PostgreSQL 16.");
    }
}
```

**Conditions for the example:** test runtime has Docker/Testcontainers, JDBC starter, and PostgreSQL driver. `@DynamicPropertySource` supplies real container properties. Never print JDBC passwords to logs; never use production secrets. **Local setups missing Docker must receive a precondition error**, never mark the test `@Disabled` to fake compatibility.

Additional dependency snippet for projects with a compatible BOM:

```groovy
dependencies {
    // Only if the app/tests actually use JDBC.
    implementation(
        'org.springframework.boot:spring-boot-starter-jdbc')

    testImplementation('org.testcontainers:junit-jupiter')
    testImplementation('org.testcontainers:postgresql')
    testRuntimeOnly('org.postgresql:postgresql')

    // If keeping an embedded DB for module tests that
    // don't verify SQL dialect, document the scope clearly.
    testRuntimeOnly('com.h2database:h2')
}
```

With H2 on the test classpath, Spring Boot can auto-configure an embedded `DataSource` for module tests that don't specify a JDBC URL; that **does not violate** module-test isolation, provided those tests never claim to verify PostgreSQL. In `DatabaseParityTest`, `@DynamicPropertySource` overrides URL/credentials to target PostgreSQL. If the real app uses Flyway/Liquibase migrations, enable migrations in the integration profile and verify post-migration schemas via matching repository/JDBC assertions.

**`select version()` only proves the engine/version**, not DDL, constraints, transactions, or the event publication registry. To protect those contracts, add real read/write, flush/commit/rollback, and migration-from-prior-dataset tests. If production runs PostgreSQL 16 while `postgres:16.4` here differs in patch level, state explicitly that parity is at **major version** level; pin image digests when stricter reproducibility is needed.

### Don't Confuse `@ApplicationModuleTest` with Real Integration Environments

`@ApplicationModuleTest(STANDALONE)` may mock cross-module APIs; that is right for testing isolated services. `DatabaseParityTest` intentionally uses `@SpringBootTest` because it loads a real JDBC datasource. Pick the right tier rather than **turning every module test into full context + containers**, which slows CI and breeds flakiness.

## 7. Timezone, Locale, Clock, Parallel Tests, and OS Differences

Two machines on different OSes can still run the exact same test contracts if accidental environment dependencies are eliminated.

### 7.1. Pinning Timezone/Locale on the Test JVM

In section 2, `tasks.withType(Test)` set:

```groovy
systemProperty 'user.timezone', 'UTC'
systemProperty 'user.language', 'en'
systemProperty 'user.country', 'US'
```

And `OrdersConfigurationParityTest` asserts `ZoneId.systemDefault().getId() == "UTC"` and `Locale.getDefault() == Locale.US`. This protects tests relying on date formatting, currency formatting, or case conversions.

**However:** tests should not rely on `LocalDateTime.now()` for business timestamps when deterministic outcomes are required. Prefer injecting `Clock` into services, with a fixed test clock:

```java
// Pure Java/JUnit, for services with a Clock dependency.
java.time.Clock fixed = java.time.Clock.fixed(
    java.time.Instant.parse("2026-01-01T00:00:00Z"),
    java.time.ZoneOffset.UTC);

assertThat(java.time.Instant.now(fixed))
    .isEqualTo(
        java.time.Instant.parse("2026-01-01T00:00:00Z"));
```

This is a **fragment**, not a clock already wired into the main example's `OrderQuoteService`. When a real service depends on `Clock`, use properly scoped `@TestConfiguration`/bean overrides to supply the clock to the Spring context and assert event timestamps.

### 7.2. Never Hardcode Paths or Line Endings

```java
// Prefer solutions portable across operating systems.
java.nio.file.Path path =
    java.nio.file.Path.of("build", "test-output", "result.json");
```

Avoid asserting path strings like `C:\\workspace\\...` on Windows vs. `/home/runner/...` on Linux. For text files, specify explicit `StandardCharsets.UTF_8` rather than relying on platform defaults; normalize newlines when line endings are not part of the contract.

### 7.3. Parallelism and Context Caching

A test may pass standalone yet fail when CI runs concurrently due to shared `orderId`, ports, Kafka topics, or database rows. Ensure:

- Unique test data IDs and post-test fixture cleanup.
- No excessive static mutable state shared across module tests.
- Intentional `maxParallelForks`/JUnit parallel execution settings; record these settings when comparing CI vs. local.
- With Testcontainers, keep lifecycles explicit; never reuse stopped container endpoints from cached Spring contexts.
- When testing async listeners, await **business conditions** with Awaitility/`Scenario` and bounded timeouts, never fixed `Thread.sleep`.
- When testing **post-commit** event handling, perform real commits/rollbacks; `PublishedEvents` does not prove transaction completion.

**Boundary:** CI having more CPUs than a laptop is not a parity bug. What must match are **business assertions and specified test conditions**. Performance/reliability regressions should be measured separately against budgets if needed; never use timing variance as an excuse to drop architecture, event, or DB gates.

## 8. Gradle Tasks: Same Command with Per-Test Evidence for Mandatory Checks

CI's goal is not merely running `./gradlew test`, but proving **architecture contracts** and **configuration parity contracts** were selected and executed. Use an explicit task; keep database integration in a separate task to make Docker requirements explicit.

Sample `build.gradle` Groovy DSL:

```groovy
tasks.register('parityContractTest', Test) {
    group = 'verification'
    description = 'Verify module boundaries and effective test config'

    dependsOn tasks.named('testClasses')
    testClassesDirs = sourceSets.test.output.classesDirs
    classpath = sourceSets.test.runtimeClasspath

    useJUnitPlatform()

    filter {
        includeTestsMatching(
            'com.example.shop.ModuleArchitectureTest')
        includeTestsMatching(
            'com.example.shop.orders.OrdersConfigurationParityTest')
        includeTestsMatching(
            'com.example.shop.orders.OrdersSettingsValidationTest')
        failOnNoMatchingTests = true
    }

    reports {
        junitXml.required = true
        html.required = true
    }
}

tasks.register('databaseParityTest', Test) {
    group = 'verification'
    description = 'Verify PostgreSQL integration via Testcontainers'

    dependsOn tasks.named('testClasses')
    testClassesDirs = sourceSets.test.output.classesDirs
    classpath = sourceSets.test.runtimeClasspath

    useJUnitPlatform()

    filter {
        includeTestsMatching(
            'com.example.shop.DatabaseParityTest')
        failOnNoMatchingTests = true
    }

    reports {
        junitXml.required = true
        html.required = true
    }
}

tasks.named('check') {
    dependsOn tasks.named('parityContractTest')
    dependsOn tasks.named('databaseParityTest')
}
```

Architecture test in the root package:

```java
// src/test/java/com/example/shop/ModuleArchitectureTest.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTest {

    @Test
    void boundariesAreValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

Run **identically** in CI and developer machines (use `gradlew.bat` on Windows):

```bash
./gradlew --no-daemon --console=plain \
  parityContractTest databaseParityTest
```

Points to verify:

- `parityContractTest` loads the contract test classes from the `test` source set; no full Spring context is needed just to run `ApplicationModules.verify()`.
- `databaseParityTest` runs the exact `DatabaseParityTest` using PostgreSQL Testcontainers in both CI and local; requires Docker available.
- `check` depends on both tasks, yet **`-x parityContractTest` or `enabled=false` can still skip them**. CI policy must forbid such shortcuts.
- `failOnNoMatchingTests=true` rejects **zero tests matching**, yet does **not** guarantee every class in the filter ran if others still match. CI must inspect **per-class** reports.
- Since the tests also live in the default `test` source set, `./gradlew test` may run them again. For large suites, separate source sets/test suites can be organized while preserving required gates.
- `UP-TO-DATE`/`FROM-CACHE` status does not automatically mean tests were skipped; verify input/cache validity, and pass `--rerun-tasks` **only when investigating**, as it slows builds.

**Lesson on cost:** module parity tests focus on properties and events; DB parity tests use containers and full Spring contexts. Splitting tasks simplifies failure classification without altering contract commitments.

## 9. GitHub Actions: Checking Versions, Running the Gate, and Reading JUnit XML

A CI workflow using the exact Gradle wrapper, Java 21, and the tasks from section 8:

```yaml
# Example: .github/workflows/modulith-config-parity.yml
name: Modulith configuration parity

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  parity:
    name: Configuration parity gate
    runs-on: ubuntu-latest
    timeout-minutes: 35

    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'

      - uses: gradle/actions/setup-gradle@v4

      - name: Record toolchain metadata
        shell: bash
        run: |
          mkdir -p evidence
          java -version 2> evidence/java-version.txt
          ./gradlew --version > evidence/gradle-version.txt

      - name: Run the same contract tasks as local
        run: >
          ./gradlew --no-daemon --console=plain
          parityContractTest databaseParityTest

      - name: Verify every required test actually ran
        shell: bash
        run: |
          for entry in \
            parityContractTest:com.example.shop.ModuleArchitectureTest \
            parityContractTest:com.example.shop.orders.OrdersConfigurationParityTest \
            parityContractTest:com.example.shop.orders.OrdersSettingsValidationTest \
            databaseParityTest:com.example.shop.DatabaseParityTest; do

            task="${entry%%:*}"
            klass="${entry#*:}"
            xml="build/test-results/$task/TEST-$klass.xml"

            test -s "$xml"
            grep -Eq 'tests="[1-9][0-9]*"' "$xml"
            grep -q 'skipped="0"' "$xml"
            grep -q 'failures="0"' "$xml"
            grep -q 'errors="0"' "$xml"
          done

      - name: Keep reports for parity investigation
        if: ${{ always() }}
        uses: actions/upload-artifact@v4
        with:
          name: modulith-configuration-parity-evidence
          path: |
            evidence/
            build/test-results/parityContractTest/
            build/reports/tests/parityContractTest/
            build/test-results/databaseParityTest/
            build/reports/tests/databaseParityTest/
          if-no-files-found: warn
          retention-days: 7
```

**What the workflow actually protects:**

1. Sets up Java 21 and runs the commit's wrapper; tests also assert `Runtime.version().feature()`.
2. `test` profile and effective settings share identical expectations locally and in CI.
3. PostgreSQL tests are never silently replaced by H2 in CI.
4. If a class is renamed, `@Disabled`, or filtered out, the JUnit evidence step fails.
5. If Testcontainers lacks Docker at runtime, the test FAILS: that is a **missing integration precondition**, never a test PASS.
6. Artifacts preserve Java/Gradle versions and JUnit reports for cross-checking, without exposing full environments or secrets.
7. Workflow uses neither `continue-on-error: true` on the quality gate nor `-x test`.

**Practical limitation:** the `grep` snippet assumes JUnit XML follows standard Gradle layouts, fitting individual classes in the example. For multi-project/custom formats, use a proper XML parser counting tests/skipped/failures/errors. `failOnNoMatchingTests` does not replace per-class evidence. And **workflow YAML does not become a required check automatically**: repository owners must mark **Configuration parity gate** as required in matching branch rulesets/protection, blocking merges on failure or skip.

### Be Careful When Changing Production Configurations

The test profile can be 100% consistent between local and CI while production lacks secrets, Kafka topics, or migrations. That is **a separate contract**. If a service requires external adapters in production, add smoke/integration gates against approved deployment configs; never connect real brokers to every module test just for a false sense of parity.

## 10. Negative Drills, Investigating Environment Drift, and Definition of Done

To confirm the parity gate has teeth, **intentionally induce environment drift** on a test branch or local test session, then revert.

### Negative Drills

| Drill | Action | Expected Outcome |
| --- | --- | --- |
| **N1: Property override** | Set `SHOP_ORDERS_CURRENCY=USD` before running `parityContractTest` | `OrdersConfigurationParityTest` FAILS because effective currency is no longer VND |
| **N2: Invalid setting** | Set `shop.orders.reservation-ttl=0s` in validation scenario | Negative `ApplicationContextRunner` proves bootstrap fails |
| **N3: Wrong timezone** | Temporarily set test JVM `user.timezone` to `Asia/Ho_Chi_Minh` | Runtime parity assertion FAILS |
| **N4: Different JDK** | Temporarily run tests with a non-21 toolchain if config allows | JUnit `Runtime.version().feature()` assertion FAILS |
| **N5: Missing test class** | Rename `OrdersConfigurationParityTest` without updating Gradle filter/CI evidence | Missing class XML; gate FAILS |
| **N6: Disabled test** | Add `@Disabled` to a required class/test | `skipped>0`; evidence step FAILS |
| **N7: No Docker** | Run `databaseParityTest` in an environment without container support | Test FAILS on precondition; never silently skips |
| **N8: Wrong DB** | Temporarily point integration datasource to H2 | PostgreSQL version assertion FAILS |
| **N9: Bad dependency** | `orders` imports `catalog.internal` or creates a cycle | `ModuleArchitectureTest` FAILS |
| **N10: Wrong event payload** | Service publishes `QuotePrepared` with an amount differing from returned quote | `PublishedEvents` assertion FAILS |

**To run N1 on Unix/macOS:**

```bash
SHOP_ORDERS_CURRENCY=USD \
  ./gradlew --no-daemon parityContractTest
```

**On PowerShell:**

```powershell
$env:SHOP_ORDERS_CURRENCY = 'USD'
.\gradlew.bat --no-daemon parityContractTest
Remove-Item Env:SHOP_ORDERS_CURRENCY
```

In both cases, test failure **is the expected result of the negative drill**, not a reason to change expectations to USD or remove `@Validated`. Be sure to clean up the variable afterward.

### Triage Workflow When Local PASSES Yet CI FAILS

1. **Confirm same commit and same test tasks.** `./gradlew test` and `./gradlew parityContractTest databaseParityTest` are not identical test sets.
2. **Read the first error.** Compile/classpath errors, property binding errors, missing beans, failed assertions, Docker failures, and timeouts must be classified separately.
3. **Compare versions.** Test JVM JDK, Gradle wrapper/distribution, Boot/Modulith BOM, and resolved dependencies.
4. **Inspect effective config**, profiles, and property sources. Never print secret values to logs; inspect only keys and non-sensitive values.
5. **Inspect module scope:** did `@ApplicationModuleTest(STANDALONE)` mock the right public collaborator while one side accidentally ran full `@SpringBootTest`?
6. **Inspect infrastructure:** PostgreSQL image, DB URL, migrations/schemas, Docker availability, networking, and permissions.
7. **Inspect determinism:** UTC/locale, file paths, encoding, test IDs, parallelism, context caches, and Testcontainers lifecycles.
8. **Reproduce with the exact wrapper/command/profile**; never patch over with `@Disabled` or fake environments.
9. **Preserve evidence:** JUnit XML, stack traces, Gradle/JDK metadata, sanitized container logs.
10. **Fix the single source of truth / versioned contract**, then re-run locally and in CI.

### Checklist Before Considering the Parity Gate Complete

- [ ] Gradle wrapper and version management are committed in the repository.
- [ ] Java toolchain for tests is pinned and verified via JUnit assertion.
- [ ] Local and CI run the exact same test tasks without skipping architecture/module tests.
- [ ] Shared `application-test.yml` is in source control containing only safe test data.
- [ ] `@ActiveProfiles("test")` is intentionally applied; effective properties are asserted.
- [ ] `@TestPropertySource` is never placed directly on parity smoke tests masking config source drift.
- [ ] Missing/invalid settings have `ApplicationContextRunner` tests.
- [ ] `@ApplicationModuleTest` tests the real service, mocking only cross-module collaborators.
- [ ] `ApplicationModules.verify()` runs as an independent quality gate.
- [ ] `PublishedEvents` asserts payload/quantity without inferring Kafka/transaction commits.
- [ ] DB integration in both local and CI uses PostgreSQL 16 Testcontainers rather than claiming H2 parity.
- [ ] Docker/credentials/datasource prerequisites are explicit; never silently skipped.
- [ ] JVM timezone/locale and clock policies are explicit; file paths/encodings are portable.
- [ ] Test state/parallelism/context caching do not yield divergent results across environments.
- [ ] Gradle filters and per-class JUnit XML verification block "0-test PASS".
- [ ] **Configuration parity gate** job is a required status check; failure artifacts are complete.
- [ ] Negative drills N1, N5, N6, and N7 were executed in a test environment and reverted.
- [ ] No production secrets/PII written into YAML or CI artifacts.
- [ ] Production-specific adapters have separate smoke/integration gates; test parity is never mistaken for full production config proof.

### Definition of Done

A quality gate ensuring **CI and developer machines use compatible configurations** is complete when:

1. **Canonical source exists:** toolchain, wrapper/BOM, and test profile are managed together in the commit.
2. **Runtime verification exists:** JUnit asserts Java version, timezone/locale, and actual effective configuration.
3. **Negative validation exists:** missing/invalid values fail before reaching business logic.
4. **Tier-appropriate infrastructure exists:** module tests can stay isolated; DB integration targets the same engine/schema.
5. **Zero silent skips:** JUnit XML for every mandatory test is verified and the job is a required check.
6. **Drift tests exist:** intentionally altering env/profile/toolchain or dropping a test turns the quality gate red.

**Remember:** "compatibility between CI and local" does not mean copying every laptop environment variable onto the runner. **Lock down toolchains and profiles, verify effective configuration via Java/JUnit, use real infrastructure where contracts demand it, and reject skipped or mis-scoped tests.** Only then do `ApplicationModules.verify()`, `@ApplicationModuleTest`, `PublishedEvents`, and database/integration gates hold the exact same meaning on developer machines and in CI.

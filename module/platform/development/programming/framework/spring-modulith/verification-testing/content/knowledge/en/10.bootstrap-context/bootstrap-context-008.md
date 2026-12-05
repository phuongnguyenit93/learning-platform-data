# Auto-Configuration Enabled or Excluded

## 1. Core Question in Module Tests

When writing `@ApplicationModuleTest`, a module may be tested standalone while `ApplicationContext` still creates a `DataSource`, transaction manager, Jackson `ObjectMapper`, or numerous other infrastructure beans. In another project, the exact same test reports a missing `DataSource`, fails to find a repository, or attempts to connect to a real database. Why?

The reason usually lies in **Spring Boot auto-configuration**: auto-configuration classes evaluated by Spring Boot based on classpath, properties, profiles, bean conditions, and application type. `@ApplicationModuleTest` restricts the scope of bootstrapped **application modules**, which does not mean all Spring Boot auto-configurations are disabled. Some configurations remain active to support beans in the module under test.

This lesson belongs to the **Bootstrap context** chapter of `SPRING_MODULITH_VERIFICATION_TESTING`. We will learn how to identify which auto-configurations are actually active, how to exclude them deliberately in module tests, and how to preserve data, event, and integration testing. The goal is supporting CI quality gates: catching architectural dependency errors with `ApplicationModules.verify()`, while catching runtime configuration regressions with appropriate `@ApplicationModuleTest` tests.

**First principle:** an auto-configuration being **evaluated** does not mean all of its beans are **created**. A configuration can be imported yet excluded by conditions, or take partial effect because required beans were registered elsewhere.

## 2. How Spring Boot Automatically Activates Configuration

`@SpringBootApplication` includes auto-configuration activation. In Spring Boot 3.x, libraries normally declare auto-configuration candidates in:

```text
META-INF/spring/org.springframework.boot.autoconfigure.AutoConfiguration.imports
```

Spring Boot reads the candidate list, applies exclusion directives, and evaluates conditions. This is **not** ordinary component scanning looking for `@Component` across all application packages.

Common conditional annotations:

| Condition | Meaning | Impact in module tests |
| --- | --- | --- |
| `@ConditionalOnClass` | One or more classes are on the classpath | Adding `spring-boot-starter-jdbc` can make a JDBC configuration a matching candidate |
| `@ConditionalOnMissingBean` | No matching bean exists in the context at evaluation time | Auto-configuration can back off in favor of beans provided by the app or test |
| `@ConditionalOnBean` | A related bean is present | Auto-configured bean depends on an already-registered component |
| `@ConditionalOnProperty` | Property has a matching value | Test properties or profiles can toggle a feature on/off |
| `@ConditionalOnWebApplication` | Context is of a matching web type | Do not assume every module test loads full web infrastructure |
| `@ConditionalOnResource` | Required resource is present | A resource on the classpath can change configuration outcomes |

For example, `DataSourceAutoConfiguration` only takes effect when the environment meets its conditions. Even with JDBC libraries on the classpath, Spring Boot may skip creating a `DataSource` if a user-provided bean exists, a driver/URL is missing, or another condition branch does not match.

```mermaid
flowchart TD
    A[@ApplicationModuleTest] --> B[Select module scope]
    C[Spring Boot auto-configuration] --> D[Read candidates + exclusions]
    E[Classpath + Environment + existing beans] --> F[Evaluate conditions]
    D --> F
    F -->|Match| G[Register matching infrastructure beans]
    F -->|No match| H[Do not register beans for that branch]
    B --> I[Test ApplicationContext]
    G --> I
    I --> J[Inject dependencies, run test]
```

This diagram illustrates responsibilities. In practice, configuration evaluation and bean creation order depend on Spring's lifecycle; do not think of Spring as finishing all application beans before evaluating all auto-configurations.

## 3. Distinguishing Three Groups of Configuration That Can Appear

Classify before diagnosing:

| Group | Origin | Example | How to control |
| --- | --- | --- | --- |
| **Business beans/modules** | Application components, `@Bean` methods, or registrations | `OrderService`, `OrderRepository` | Module scope, component scan, `@Profile`, bean conditions, test doubles |
| **Spring Boot / library auto-configuration** | Auto-configurations imported and conditionally evaluated by Boot | `DataSourceAutoConfiguration`, `JacksonAutoConfiguration`, `HibernateJpaAutoConfiguration` | Classpath, conditions, properties, exclude mechanisms |
| **Supplemental test configuration** | `@TestConfiguration`, `@Import`, mock overrides | Fake payment gateway, fixed `Clock`, `@MockitoBean` | Test class placement, annotations, explicit imports/overrides |

A `DataSource` bean can be created by auto-configuration or by manual configuration. Therefore, **excluding `DataSourceAutoConfiguration` does not guarantee every `DataSource` disappears**: another configuration can still supply a bean of the same type.

Similarly, if a project `@Configuration` manually declares a `PaymentGateway` bean, adding that class name to `spring.autoconfigure.exclude` is not a reliable way to disable it, because that property targets **auto-configuration candidates**. To control manual configurations, inspect component scanning, `@Import`, profiles, conditions, or how application beans are organized.

## 4. Sample Application: `orders` Module and Its Dependencies

Suppose the layout is:

```text
src/main/java/com/example/shop/
├── ShopApplication.java                // @SpringBootApplication
├── orders/
│   ├── OrderPolicy.java                // @Component, pure logic
│   ├── CheckoutService.java            // @Service
│   └── persistence/
│       └── OrderJpaRepository.java     // Spring Data repository in integration test
├── inventory/
│   ├── StockReader.java                // public API
│   └── internal/
│       └── JdbcStockReader.java        // database-backed adapter
└── notifications/
    └── OrderSubmittedListener.java     // event listener

src/test/java/com/example/shop/orders/
└── OrdersModuleTest.java
```

Under standard module rules, `orders`, `inventory`, and `notifications` are application modules. A test class in `com.example.shop.orders` using `@ApplicationModuleTest` selects `orders` as the target module.

```mermaid
flowchart LR
    O[orders] -->|StockReader API| I[inventory]
    O -.->|publishes OrderSubmitted| N[notifications]
    D[(DataSource / JPA)]
    I --> D
    O -. when repository exists .-> D
```

Distinguish three scenarios:

1. **Testing `OrderPolicy` only:** no database access needed yet. If the system still attempts to initialize a DataSource due to dependencies and auto-configuration, understand why before excluding anything.
2. **Testing `CheckoutService` with a mocked `StockReader`:** keep real `orders` business beans, supply a mock at the boundary, and avoid running `inventory`'s JDBC adapter.
3. **Testing a real repository/JPA:** requires a `DataSource`, schema, migrations, transactions, and properly prepared data. Excluding JDBC auto-configuration may legitimately cause an integration test to fail.

The task is choosing the context to match **the test objective**—there is no universal list of auto-configurations to disable for every test.

## 5. `@ApplicationModuleTest` Does Not Turn Off All Auto-Configurations

Default test example:

```java
package com.example.shop.orders;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class OrdersModuleTest {

    @Test
    void startsModuleContext() {
        // Reaching here means the context bootstrapped successfully.
    }
}
```

The default mode is `STANDALONE`: application modules outside `orders` are not automatically loaded as business modules. However, the application still starts via Spring Boot test infrastructure. Relevant auto-configurations are evaluated against dependencies and `Environment` conditions.

This has two consequences:

- **You cannot infer from a `DataSource` existing that `inventory` was bootstrapped.** `DataSource` is an infrastructure bean Boot can create even when `inventory` business beans are absent.
- **You cannot assume `STANDALONE` always starts effortlessly.** If a repository or service genuinely requires unconfigured infrastructure, Spring can fail right at bootstrap.

Expanding to `DIRECT_DEPENDENCIES` or `ALL_DEPENDENCIES` changes the set of bootstrapped **application modules**, not an auto-configuration on/off switch.

| `BootstrapMode` | Selected modules | Auto-configuration |
| --- | --- | --- |
| `STANDALONE` | Target module | Still evaluated conditionally by Boot |
| `DIRECT_DEPENDENCIES` | Target module and direct dependencies | May require extra infrastructure due to beans in dependent modules |
| `ALL_DEPENDENCIES` | Target module and transitive dependencies | Context is usually larger; auto-configuration remains conditional |

## 6. Excluding an Auto-Configuration Only for a Specific Test

Spring Boot supports the `spring.autoconfigure.exclude` property, taking a list of fully qualified auto-configuration class names to exclude.

Example of an `orders` module with pure logic that does not require JPA/JDBC in a specific test:

```java
package com.example.shop.orders;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationContext;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.TestPropertySource;

import javax.sql.DataSource;

import static org.assertj.core.api.Assertions.assertThat;

@ApplicationModuleTest
@TestPropertySource(properties = {
    "spring.autoconfigure.exclude=" +
        "org.springframework.boot.autoconfigure.jdbc.DataSourceAutoConfiguration"
})
class OrdersWithoutAutoConfiguredDataSourceTest {

    @Autowired
    ApplicationContext context;

    @Test
    void doesNotGetAutoConfiguredDataSource() {
        assertThat(context.getBeansOfType(DataSource.class))
            .isEmpty();
    }
}
```

**Assumption of this example:** the sample application has no manual `@Bean DataSource` or other configuration creating a DataSource, and the `orders` module beans in this test do not require JDBC/JPA. The assertion confirms the actual result under that assumption. If a manual `DataSource` bean exists, `spring.autoconfigure.exclude` does not guarantee `getBeansOfType(DataSource.class)` is empty.

The example also shows that **not registering a bean** is the outcome of a deliberate test configuration; never use exclusion annotations merely to avoid fixing a module that depends on the database improperly.

### Why Use `@TestPropertySource`?

`@TestPropertySource` lets you define properties scoped to a single test class without editing application-wide configuration. It can override values from `application.yml` or `application-<profile>.yml`. If many tests share the same configuration set, a test profile or dedicated test resource reduces repetition.

Note that `spring.autoconfigure.exclude` is a list of class names. If other exclusions already exist and you **override the entire property** in a test, earlier exclusions may stop applying. When combining multiple entries, declare the full desired list and inspect the effective `Environment`.

YAML example if using a dedicated profile:

```yaml
# Example application-module-test.yml content, not created as a file in this lesson.
spring:
  autoconfigure:
    exclude:
      - org.springframework.boot.autoconfigure.jdbc.DataSourceAutoConfiguration
```

In a real project, ensure the `module-test` profile is active, the file is on the classpath, and no higher-precedence property source overrides this setting.

## 7. Ways to Exclude: Pick the Right Change Scope

| Approach | Scope | When appropriate | Risk |
| --- | --- | --- | --- |
| `spring.autoconfigure.exclude` via `@TestPropertySource` | One test configuration | Disabling an auto-configuration solely for the test under review | Can leave needed beans/repositories without infrastructure |
| `spring.autoconfigure.exclude` in a test profile config file | Tests activating that profile | Multiple module tests sharing identical infrastructure conditions | Other tests reusing the profile may unexpectedly lose auto-configuration |
| `@SpringBootApplication(exclude = ...)` | Main application configuration | Application intentionally avoids an auto-configuration in all environments | Affects both production and many tests |
| `@EnableAutoConfiguration(exclude = ...)` on a suitable Boot config | Configurations where applied | Cases requiring bootstrap control at configuration level | Misplacing it can alter the context drastically |
| `@ImportAutoConfiguration` | Auto-configurations explicitly imported by that annotation | Typically used in test slices / specialized configs | Not a general exclude switch for all application auto-configurations |

Example of application-level exclusion:

```java
package com.example.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.autoconfigure.jdbc.DataSourceAutoConfiguration;

@SpringBootApplication(exclude = DataSourceAutoConfiguration.class)
public class ShopApplication {

    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
```

This configuration **affects every bootstrap using `ShopApplication`**, which is inappropriate if only one module test skips JDBC while production still uses a database. In that situation, prefer test-specific exclusions or separating configurations/test behavior appropriately.

`@ImportAutoConfiguration` supports selectively importing certain auto-configurations in specialized setups, yet `@ImportAutoConfiguration(exclude = ...)` should not be treated as an equivalent replacement for `spring.autoconfigure.exclude` across all auto-configurations brought in by `@SpringBootApplication`.

## 8. How to Confirm Whether an Auto-Configuration Matched or Was Excluded

Do not guess from dependency names or bean counts. Spring Boot provides the **Conditions Evaluation Report**, detailing which auto-configuration conditions matched or failed to match.

### 8.1. Enabling Condition Logs

Enable debug logging for a module test:

```java
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.TestPropertySource;

@ApplicationModuleTest
@TestPropertySource(properties = "debug=true")
class OrdersAutoConfigurationDiagnosticsTest {
    // Add @Test to execute the test needing diagnostics.
}
```

When Spring Boot prints the condition evaluation report at debug level, logs show which auto-configurations matched/did not match and why. `debug=true` is a diagnostic tool—do not leave it enabled globally across CI if it creates excessive logs, and avoid printing sensitive configuration values.

You can also configure logging related to auto-configuration according to your Spring Boot version. Look for **which condition enabled or skipped a configuration**, not just “Spring had no bean”.

### 8.2. Querying `ConditionEvaluationReport` from the Test Context

In Spring Boot tests you can inject `ConfigurableApplicationContext` and inspect the report:

```java
package com.example.shop.orders;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.autoconfigure.condition.ConditionEvaluationReport;
import org.springframework.context.ConfigurableApplicationContext;
import org.springframework.modulith.test.ApplicationModuleTest;

import static org.assertj.core.api.Assertions.assertThat;

@ApplicationModuleTest
class OrdersConditionReportTest {

    @Autowired
    ConfigurableApplicationContext context;

    @Test
    void canInspectAutoConfigurationConditions() {
        var report = ConditionEvaluationReport.get(
            context.getBeanFactory());

        var matchingSources = report
            .getConditionAndOutcomesBySource()
            .keySet().stream()
            .filter(source -> source.contains("DataSourceAutoConfiguration"))
            .toList();

        // Use matchingSources for diagnostics in a test environment.
        // Do not infer that having a source name means all beans were created.
        assertThat(report).isNotNull();
    }
}
```

`getConditionAndOutcomesBySource()` provides the conditions that were evaluated. Its entries can vary across Boot versions, classpaths, and configurations; hence this example only illustrates **how to retrieve the report**, without hardcoding counts or names of every branch. While investigating, review each source alongside its match/negative outcome and cross-check actual beans.

For stable test assertions, prefer asserting **behavior or the presence/absence of required beans** rather than coupling tests to report text strings. Configuration names and conditions may shift across Spring Boot upgrades.

## 9. JPA Auto-Configuration and the Risk of Misguided Exclusions

Suppose the `orders` module has a Spring Data JPA repository:

```java
package com.example.shop.orders.persistence;

import org.springframework.data.jpa.repository.JpaRepository;

public interface OrderJpaRepository
        extends JpaRepository<OrderEntity, Long> {
}
```

`OrderEntity` in this example is an illustrative JPA entity annotated with `@Entity` and a `Long` key. An integration test using a real repository typically requires:

- JPA entities discovered within entity scanning scope.
- Repository interfaces registered by Spring Data.
- A `DataSource` connected to a test database.
- Hibernate/JPA configuration, schema/migrations, and matching transactions.
- Data fixtures and a reliable rollback/cleanup strategy.

In this situation, excluding `DataSourceAutoConfiguration` can prevent dependent auto-configurations from matching or prevent beans/repositories from instantiating. A bootstrap failure is a signal that **the test still requires real persistence**.

If you only want to test internal calculation rules, structure services to separate domain logic from persistence adapters and mock at the repository/port boundary when appropriate. When you need to verify real SQL/JPA, **keep valid database configuration** and use test infrastructure like Testcontainers instead of disabling DataSource to turn tests green.

| Goal | Exclude JDBC/JPA auto-configuration? | Why? |
| --- | --- | --- |
| Testing rules in a persistence-independent `@Component` | Worth considering if context needs no data beans | Cuts unnecessary infrastructure; verify no remaining bean depends on it |
| Testing a service mocking an external repository port | Worth considering depending on context | Mocking one API does not remove other repositories inside the module |
| Testing real `JpaRepository` / transactions | Normally no | Needs `DataSource` and JPA infrastructure |
| Testing migrations/schemas/SQL with PostgreSQL | No | Requires running against a real test database |
| Testing event publication registry stored in DB | No if using a real JDBC/JPA registry | Needs proper persistence backend and transactions |

## 10. Auto-Configuration Is Not the Same as Module Bean Scanning

A common mistake is blaming “Modulith blocked component scanning” when a bean is missing, whereas in reality an auto-configuration condition was not met.

Example:

```java
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class ExternalNotificationConfiguration {

    @Bean
    @ConditionalOnProperty(
        prefix = "notifications",
        name = "remote-enabled",
        havingValue = "true")
    NotificationClient notificationClient() {
        return new NotificationClient();
    }
}
```

This is a **conditional application configuration**, not a Boot auto-configuration candidate merely because it uses `@ConditionalOnProperty`. `NotificationClient` is an illustrative type. If the configuration class is neither scanned nor imported, setting `notifications.remote-enabled=true` will not load it. If the class is processed yet the property mismatches, the bean is not created.

Separate three layers of questions:

1. **Was the configuration brought into the context for evaluation?** Check component scan, `@Import`, and auto-configuration imports.
2. **Were the conditions satisfied?** Check profiles, properties, classpath, and existing beans.
3. **Did bean instantiation succeed?** Check constructors, bean definitions, connections, and migrations.

Do not fix a Layer 1 issue by changing a Layer 2 property, or fix a Layer 3 issue by scanning every application package.

## 11. `@TestConfiguration`, `@MockitoBean`, and Auto-Configuration Back-Off

Some auto-configurations carry `@ConditionalOnMissingBean`. If a test provides a matching bean before the condition is evaluated, the auto-configuration can **back off** (skipping its default bean).

Example of a test configuration creating a fixed `Clock`:

```java
package com.example.shop.orders;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class OrdersWithFixedClockTest {

    @TestConfiguration(proxyBeanMethods = false)
    static class FixedTimeConfiguration {

        @Bean
        Clock clock() {
            return Clock.fixed(
                Instant.parse("2026-01-01T00:00:00Z"),
                ZoneOffset.UTC);
        }
    }
}
```

Here `Clock` is created by the test configuration; the example **does not claim Spring Boot has a built-in `ClockAutoConfiguration`**. Its takeaway is that test beans can be registered without belonging to another module's package.

For business collaborators outside `orders`, `@MockitoBean` (Spring Framework 6.2+) or `@MockBean` on older Boot stacks provides mocks to the Spring context. Understand that mock/override mechanisms are **distinct** from excluding auto-configurations. Mocking a `PaymentGateway` substitutes a service dependency, without disabling JDBC, messaging, or web auto-configurations.

Conversely, adding `@Primary` to a fake only sets preference during type-based injection; it does not stop other beans from being instantiated and does not resolve duplicate bean-definition name collisions.

## 12. Event Testing: Which Auto-Configurations Are Actually Needed?

Spring Framework provides `ApplicationEventPublisher` for publishing events inside the context. Spring Modulith adds advanced event capabilities, such as persisting event publications and testing events via `PublishedEvents`. Persistence/registry features and integration adapters can depend on **library modules, auto-configurations, and infrastructure** present in the project.

Distinguish three targets:

| What to prove | Recommended scope | Configuration note |
| --- | --- | --- |
| `orders` publishes the right `OrderSubmitted` | `@ApplicationModuleTest` for `orders` with `PublishedEvents` | Do not assume external listeners executed |
| Real listener in `notifications` handles the event | Test containing the real listener bean | Check module scope, profiles, transactions, external provider mocks |
| Event registry/adapter persists and processes via DB/broker | Integration test with real infrastructure or test containers | Do not exclude auto-configuration for the very infrastructure under test |

An `@ApplicationModuleListener` in a module outside `STANDALONE` scope will not appear automatically just because an event is published. That is a **module scope issue**, not necessarily an auto-configuration issue. Conversely, if the listener is in the context yet needs a transaction manager or event publication repository whose infrastructure was excluded, failure comes from configuration conditions.

Never interpret a passing event-publication test as proof that emails, message brokers, or listeners in other modules work.

## 13. Integration Testing with Dynamic Infrastructure Instead of Disabling Auto-Configuration

When the goal is verifying persistence, the right approach is usually supplying **real test infrastructure properties**. For example, registering a JDBC URL from PostgreSQL Testcontainers:

```java
package com.example.shop.orders;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@ApplicationModuleTest(
    mode = BootstrapMode.DIRECT_DEPENDENCIES)
class OrdersJpaIntegrationTest {

    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void databaseProperties(
            DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Test
    void verifiesPersistenceWithRealRepository() {
        // Create fixtures, call real repository/service, and assert outcomes.
        // Illustrative skeleton: not a complete integration test yet.
    }
}
```

This example requires Testcontainers/JUnit/PostgreSQL dependencies and a compatible container runtime. It uses `@DynamicPropertySource` to provide dynamic infrastructure properties, allowing Boot auto-configuration to build a `DataSource` when other conditions hold. An actual test needs entities, repositories, migrations, and assertions matching your project's data model.

**Don't mix two goals:** if you need real JDBC/JPA, keep the matching configuration; if you only need pure logic, consider mocking adapters and trimming unnecessary infrastructure beans. Switching `BootstrapMode` alone does not supply URLs, schemas, or test data.

## 14. How Do You Know When an Exclusion Succeeded Yet a Bean Still Exists?

Suppose you configured `spring.autoconfigure.exclude` for `DataSourceAutoConfiguration`, yet `ApplicationContext` still contains a `DataSource` bean. Possible reasons:

1. An application-authored `@Configuration` declares `@Bean DataSource`.
2. A `@TestConfiguration` or `@Import` registers a DataSource in the test.
3. Another bean registration mechanism in the project supplies the same type.
4. You are inspecting a different context than the one where the exclusion property took effect.
5. The property was overridden by a higher-precedence property source.

To diagnose, inject `ApplicationContext` and inspect beans by type:

```java
package com.example.shop.orders;

import javax.sql.DataSource;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationContext;
import org.springframework.core.env.Environment;
import org.springframework.modulith.test.ApplicationModuleTest;

import static org.assertj.core.api.Assertions.assertThat;

@ApplicationModuleTest
class DataSourceVisibilityTest {

    @Autowired
    ApplicationContext context;

    @Autowired
    Environment environment;

    @Test
    void inspectsEffectiveConfiguration() {
        String exclusions = environment.getProperty(
            "spring.autoconfigure.exclude", "");

        String[] beanNames =
            context.getBeanNamesForType(DataSource.class);

        // During diagnostics, inspect exclusions and beanNames.
        // Do not assert beanNames is empty if the application has a manual DataSource.
        assertThat(exclusions).isNotNull();
        assertThat(beanNames).isNotNull();
    }
}
```

This snippet demonstrates how to **observe**, without jumping to conclusions about an uninspected project configuration. With `ConfigurableApplicationContext`, you can query `BeanDefinition` to trace registration origins if needed. If the test fails before context startup completes, read the stack trace and condition report/bootstrap logs since `@Test` cannot run yet.

## 15. Safe Exclusion Principles So Regressions Aren't Masked

Every exclusion decision must correspond to **risk acceptable to omit at that test tier**.

- If a module test only checks pricing arithmetic, skipping JDBC is fine provided no context bean requires it.
- If a module test checks transactional event publication stored in the database, excluding JDBC defeats the very thing being verified.
- If a `@Service` depending on a real repository fails due to a missing DataSource, the fix is either preparing a test database or decoupling business logic from adapters, depending on the goal.
- If an auto-configuration tries to reach an external service, check which bean initiates the connection, review related profiles/properties, and mock the gateway at the boundary instead of blindly excluding configurations.
- When build dependencies change, a new auto-configuration can activate via `@ConditionalOnClass`. When CI suddenly fails, check the classpath and condition report.

### Common Failure Table

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Test attempts unexpected DB connection | JDBC/JPA auto-configuration matched conditions; bean requires DB | Review test goal, `DataSource` bean, and profile/property setup |
| Missing repository or transaction manager after excluding DataSource | Test actually requires persistence | Restore test infrastructure or replace service dependency when appropriate |
| Exclude property has no effect | Wrong auto-configuration class name, overridden property, or manually registered bean | Inspect `Environment`, condition report, and `BeanDefinition` |
| Multiple beans of the same type | Auto-configuration and test config/other beans both create candidates | Check back-off conditions, bean names, and qualifiers/primary |
| Event published cleanly, yet listener does not run | Listener outside module scope or excluded by condition/profile | Inspect bootstrapped modules and real listener beans |
| Same code yields different results locally vs. CI | Different profiles, classpath, properties, or test DB/containers | Lock down explicit test profiles, properties, and dependencies |
| Module test passes while code dependencies are invalid | Mocks/fakes hide usage of internal APIs | Add `ApplicationModules.verify()` to CI |

## 16. Architecture and Auto-Configuration Are Two Distinct Quality Gates

Verify architecture with Spring Modulith:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureVerificationTest {

    @Test
    void respectsModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

This test validates the application module model and dependency rules **without starting a Spring Boot test context** to stand up JDBC, JPA, or brokers. It catches, for instance, `orders` directly accessing an internal class in `inventory` in violation of design rules.

Meanwhile, `@ApplicationModuleTest` reveals whether the selected module bootstraps under realistic `Environment` conditions and whether behavior matches assertions. Disabling necessary auto-configurations causes module tests to fail; mocking too broadly lets tests pass while hiding integration bugs.

A CI quality gate should combine:

1. **Architecture verification:** `ApplicationModules.verify()` protects boundaries and dependency rules.
2. **Module behavior tests:** `@ApplicationModuleTest` with explicit test doubles and auto-configuration scope verifies core logic.
3. **Persistence/event integration tests:** enable required infrastructure and verify transactions, repositories, listeners, and event publication per use case.
4. **Configuration checks:** when changing important dependencies, profiles, or properties, check condition reports and actual beans in sensitive contexts.

By separating responsibilities, an auto-configuration failure is investigated as a runtime/configuration issue, whereas an `ApplicationModules.verify()` failure is an architectural dependency issue. There is no need to widen component scanning or bulk-exclude auto-configurations to paper over either category.

## 17. Step-by-Step Diagnostic Workflow

When a module test fails to bootstrap or loads unexpected beans:

1. **Locate the module:** which package is the test in? What `BootstrapMode` does `@ApplicationModuleTest` use?
2. **Identify the failing bean:** is it a business bean, repository, `DataSource`, transaction manager, listener, or another adapter?
3. **Inspect the classpath:** did a new dependency cause a candidate auto-configuration to be evaluated?
4. **Check conditions:** what do active profiles, `@ConditionalOnClass`, `@ConditionalOnBean`, `@ConditionalOnMissingBean`, and `@ConditionalOnProperty` evaluate to?
5. **Read effective properties:** are `spring.autoconfigure.exclude`, JDBC URLs, feature flags, and property sources accurate for the test?
6. **Inspect the condition report:** was the configuration explicitly excluded, unmatched, or matched yet failed during bean instantiation?
7. **Trace bean origin:** was the bean registered by auto-configuration, component scan, `@Bean`, `@Import`, `@TestConfiguration`, or mock override?
8. **Fix at the right level:** exclude per-test if infrastructure is out of scope; configure real infrastructure if integration is required; replace collaborators at the boundary if only testing logic.
9. **Verify behavior:** include business or infrastructure-state assertions matching the goal, not merely checking that the context started.
10. **Run architecture checks:** run `ApplicationModules.verify()` to ensure no invalid dependencies are hidden by test configuration.

### Common Misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| “`STANDALONE` turns off all Spring Boot auto-configurations.” | `STANDALONE` constrains application modules; Boot still evaluates relevant auto-configurations. |
| “Having JDBC libraries on the classpath guarantees a DataSource.” | Bean-creation conditions and configuration must still be satisfied. |
| “Excluding `DataSourceAutoConfiguration` removes every DataSource.” | Manual beans or other configuration sources can still supply one. |
| “Putting any `@Configuration` class name into `spring.autoconfigure.exclude` disables it.” | That property targets auto-configuration candidates, not manual configurations. |
| “Activating a profile auto-loads dependent modules.” | Profiles govern conditional configurations, not `BootstrapMode`. |
| “Disabling JDBC makes JPA tests run fast and pass.” | Real JPA/repositories require persistence infrastructure; excluding it can break bootstrap. |
| “A passing module test with mocks proves valid architecture.” | Dedicated `ApplicationModules.verify()` is needed to verify module dependencies. |

## 18. Self-Check Exercise

Suppose `orders` is the target module using `@ApplicationModuleTest` in `STANDALONE`. The project has Spring Data JPA on the classpath; `orders` has pure services, while `inventory` has a JDBC adapter and another test exercises a real repository.

1. Why can the `orders` context still instantiate Spring Boot infrastructure beans even though only `orders` is selected?
2. What are two differences between an **auto-configuration being evaluated** and a **bean being created**?
3. If you want to exclude `DataSourceAutoConfiguration` only within a single test class, which annotation/property can you use?
4. If you excluded `DataSourceAutoConfiguration` yet still find a manual `@Bean DataSource`, is that a contradiction?
5. If a test verifies real JPA queries, should you exclude JDBC/JPA auto-configuration to boot faster? Why or why not?
6. Which tool shows why an auto-configuration matched or did not match?
7. When a test contains a mocked `StockReader` bean, can you conclude the real `inventory` module was bootstrapped?
8. A listener in `notifications` does not run in `orders`'s `STANDALONE` test: which cause should you check before blaming auto-configuration?
9. Why is `spring.autoconfigure.exclude` not the right control for arbitrary `@Configuration` classes?
10. Which two test groups must work together in CI to catch both invalid module dependencies and runtime/persistence/event regressions?

**Reference answers:** (1) module scope and auto-configuration are separate mechanisms; (2) Boot must pick candidates and conditions determine registration, and bean instantiation itself can still fail; (3) `@TestPropertySource(properties = "spring.autoconfigure.exclude=...")`; (4) no, excluding auto-configuration does not remove manual beans; (5) no, when verifying real persistence you must prepare database/schema/fixtures/transactions; (6) Conditions Evaluation Report or `ConditionEvaluationReport`; (7) no, the bean may be a test-supplied mock; (8) module scope and whether the listener bean is registered, then profiles/conditions and event setup; (9) because exclude targets auto-configuration candidates; (10) `ApplicationModules.verify()` alongside `@ApplicationModuleTest` and integration tests with real assertions.

**Takeaway:** When asking “which auto-configurations are enabled or excluded in a module test?”, inspect **module scope, classpath, active profiles, effective properties, conditions, and bean registration origins**. Exclude configurations only when confirmed out of test scope; keep real infrastructure for integration tests; and run `ApplicationModules.verify()` to guard architecture in parallel with runtime checks.

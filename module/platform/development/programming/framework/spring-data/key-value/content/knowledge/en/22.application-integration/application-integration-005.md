# Separating Test Storage Configuration from Production Environment Configuration

A Spring Data KeyValue application often requires multiple storage configurations across environments. When running unit tests or repository integration tests, the in-memory Map adapter provides fast testing without external infrastructure dependencies. When running in staging or production, the application may require an adapter connecting to a real store, with its own endpoint, credentials, and resource limits.

These two configurations must be kept strictly separate so tests do not accidentally connect to production, and production does not boot with an in-memory-only Map adapter. Spring Profiles, separate Java configurations, and environment-specific property sources are appropriate mechanisms for selecting the right adapter when the `ApplicationContext` is created.

In the `SPRING_DATA_KEY_VALUE` module, entities are mapped to keyspaces and manipulated through `KeyValueTemplate` or repositories. This lesson shows how to use Map repositories in tests, configure a real adapter in deployment environments, activate profiles, isolate test data, and verify that the application loaded the intended configuration.

## 1. Separating Configuration by Responsibility

An application can split its configuration into three parts:

| Configuration Part | Contents | Examples |
|---|---|---|
| Common configuration | Environment-independent beans and components | Services, controllers, validation, mapping |
| Test configuration | Adapter and repositories used during testing | `MapKeyValueAdapter`, in-memory keyspaces |
| Production configuration | Adapter and connection details for the real store | Endpoints, credentials, timeouts, pools, and retries |

Never put production connection details inside test configuration. Nor should you use a single `KeyValueOperations` bean and swap its underlying adapter at runtime based on test state. Choosing configurations explicitly determines the adapter as soon as Spring builds the `ApplicationContext`.

A package structure can be organized as follows:

```text
com.example.keyvalue
├── application
│   └── ProductService.java
├── domain
│   └── Product.java
├── repository
│   └── ProductRepository.java
└── config
    ├── CommonConfiguration.java
    ├── TestKeyValueConfiguration.java
    └── ProductionKeyValueConfiguration.java
```

`CommonConfiguration` holds shared beans. The two storage configuration classes are activated by their respective profiles and both expose the contract needed by the service—for example, `ProductRepository` or `KeyValueOperations`.

## 2. Using Spring Profiles to Select the Adapter

Spring Profiles allow beans or configuration classes to be registered only when the corresponding profile is active. You can use `@Profile("test")` for the Map configuration and `@Profile("prod")` for the production adapter configuration.

Example Map configuration for tests:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration(proxyBeanMethods = false)
@Profile("test")
@EnableMapRepositories(basePackageClasses = ProductRepository.class)
public class TestKeyValueConfiguration {
}
```

`@EnableMapRepositories` activates the Map repository infrastructure within the package containing `ProductRepository`. The Map adapter provides an in-memory store so tests exercise real repositories.

For production, use a separate configuration for the chosen adapter. If the adapter builds on the generic KeyValue abstraction, you can register `KeyValueOperations` via `KeyValueTemplate`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;
import org.springframework.data.keyvalue.core.KeyValueAdapter;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.keyvalue.repository.config.EnableKeyValueRepositories;

@Configuration(proxyBeanMethods = false)
@Profile("prod")
@EnableKeyValueRepositories(basePackageClasses = ProductRepository.class)
public class ProductionKeyValueConfiguration {

    @Bean
    KeyValueTemplate keyValueTemplate(KeyValueAdapter productionAdapter) {
        return new KeyValueTemplate(productionAdapter);
    }
}
```

`productionAdapter` is the `KeyValueAdapter` bean provided by the real store integration. The bean is named `keyValueTemplate` matching the default reference used by KeyValue repository configuration. This example is vendor-agnostic; when implementing, add the corresponding adapter dependency and configuration, and check the adapter's guidance on transactions, mapping, queries, and connection lifecycles.

The two configurations must be designed so they never simultaneously register two sets of repositories/adapters for the same repository interface in one `ApplicationContext`. If a specific store integration has its own repository-enabling annotation, use the exact annotation required by that integration and restrict package scanning to prevent duplicate registrations.

## 3. Setting Properties by Environment

Spring Boot automatically loads profile-specific configuration files such as `application-test.yml` when the `test` profile is active. Common configuration can hold non-sensitive defaults:

```yaml
# application.yml
spring:
  application:
    name: keyvalue-sample

app:
  keyvalue:
    # Shared properties; must not contain production credentials.
    log-operations: false
```

The test file can specify values for testing:

```yaml
# application-test.yml
app:
  keyvalue:
    mode: map
    seed-test-data: false

logging:
  level:
    org.springframework.data: INFO
```

The production file references environment variable names for connection details:

```yaml
# application-prod.yml
app:
  keyvalue:
    mode: external
    endpoint: ${KEYVALUE_ENDPOINT}
    username: ${KEYVALUE_USERNAME:}
    password: ${KEYVALUE_PASSWORD}
```

The `app.keyvalue.*` properties in this example take effect only when the application binds and consumes them, such as via `@ConfigurationProperties`. Do not add descriptive properties that no code consumes. Real credentials are supplied via environment variables or the deployment environment's secret manager; never commit secret values to the repository.

Do not declare `spring.profiles.active` inside `application-test.yml` or `application-prod.yml`. Profiles should be selected outside profile-specific files—for instance, via `@ActiveProfiles` in tests, the `SPRING_PROFILES_ACTIVE` environment variable, command-line arguments, or deployment platform settings.

## 4. Activating the Test Profile in Spring Test

For repository integration tests, `@ActiveProfiles("test")` instructs Spring Test to build the `ApplicationContext` with the `test` profile:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
@ActiveProfiles("test")
class ProductRepositoryIntegrationTest {

    @Autowired
    private ProductRepository repository;

    @Test
    void shouldSaveAndLoadProduct() {
        Product product = new Product("p-test-01", "Keyboard");

        repository.save(product);

        assertEquals(
                "Keyboard",
                repository.findById("p-test-01").orElseThrow().getName()
        );
    }
}
```

`@SpringBootTest` loads a broader Spring Boot application configuration, suited to verifying services, repositories, and related beans together. If you only need a minimal Spring context for repositories, you can use `@SpringJUnitConfig(TestKeyValueConfiguration.class)` combined with `@ActiveProfiles("test")`; this avoids starting the full Boot application.

`@ActiveProfiles` applies to Spring TestContext. When running the application from a terminal or container, the profile is usually selected via the environment:

```text
SPRING_PROFILES_ACTIVE=prod
```

Or via command-line arguments:

```text
java -jar app.jar --spring.profiles.active=prod
```

Do not rely on IDE defaults to determine the production adapter. Deployment configurations must specify the active profile explicitly.

## 5. Using @TestConfiguration When Only Tests Need Extra Beans

`@TestConfiguration` is suited for declaring test-only beans without altering application component scanning. This class must be imported or declared as a nested test configuration under Spring Boot Test conventions.

Example:

```java
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Profile;

@TestConfiguration(proxyBeanMethods = false)
@Profile("test")
public class ProductTestSupportConfiguration {

    @Bean
    ProductFixtureFactory productFixtureFactory() {
        return new ProductFixtureFactory();
    }
}
```

Import the support configuration in tests:

```java
@SpringBootTest
@ActiveProfiles("test")
@Import(ProductTestSupportConfiguration.class)
class ProductServiceIntegrationTest {
}
```

`@TestConfiguration` is not picked up by component scanning like normal application configuration. Explicit importing tells readers which beans are added solely for tests. Never place a production adapter inside test configuration, and do not use `@Primary` to mask two coexisting adapters when the design should only have one.

## 6. Overriding Properties in Individual Tests

When only a single test needs to adjust properties, you can use `@TestPropertySource`:

```java
@SpringBootTest
@ActiveProfiles("test")
@TestPropertySource(properties = {
        "app.keyvalue.seed-test-data=false",
        "app.keyvalue.log-operations=true"
})
class ProductDiagnosticsTest {
}
```

These inline properties take precedence over standard configuration files loaded for the test context. Override only the values the test needs to change; avoid duplicating all of `application-test.yml` across many test classes.

If a test needs a dynamically assigned endpoint—such as when running a real store in a container—use `@DynamicPropertySource` to register properties before the `ApplicationContext` initializes:

```java
@DynamicPropertySource
static void registerStoreProperties(DynamicPropertyRegistry registry) {
    registry.add("app.keyvalue.endpoint", storeContainer::getEndpoint);
}
```

This is a skeleton example; `storeContainer` must be started by test infrastructure and expose a real endpoint. `@DynamicPropertySource` is useful for integration tests against an external store and is unnecessary for the in-memory Map adapter.

## 7. Isolating Data and Map Store Lifecycle

The Map adapter stores data in process memory. During tests, data typically lives in the same adapter/Map instance created inside the `ApplicationContext`. Spring Test may cache and reuse contexts across multiple test classes, so do not assume every test method receives a fresh Map.

You can clear the keyspace before each test:

```java
@BeforeEach
void clearProducts() {
    productRepository.deleteAll();
}
```

Or generate test-specific IDs to avoid collisions. When multiple repositories share a store, call `deleteAll()` only on the repository for the corresponding entity; avoid wiping data used by other tests.

`@DirtiesContext` can instruct Spring to evict the context from its cache and recreate it after a test, though recreating contexts is slow. Use it only when a test mutates configuration or bean state that cannot be safely restored via cleanup. For ordinary Map data, clearing the keyspace is usually simpler.

If parallel test execution is enabled, tests sharing the same context and Map can read/write the same data concurrently. Use separate stores/contexts or namespace test data explicitly. Supporting concurrent operations in a `Map` implementation does not make an entire CRUD sequence or business rule atomic.

## 8. Ensuring Tests Do Not Accidentally Load Production Configuration

Checks can be added to tests to catch a misconfigured profile immediately on startup:

```java
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.core.env.Environment;
import org.springframework.core.env.Profiles;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;

@SpringBootTest
@ActiveProfiles("test")
class ActiveProfileTest {

    @Autowired
    Environment environment;

    @Test
    void shouldRunWithTestProfile() {
        assertTrue(environment.acceptsProfiles(Profiles.of("test")));
    }
}
```

Beyond the profile, you can assert the bean type or injected adapter if the application exposes it. For Map repositories, the goal is to confirm test repositories use the Map adapter within the same context. For production-like integration tests, the goal is to confirm the real adapter is configured against the test environment's endpoint.

Do not assume the `test` profile is active solely because `application-test.yml` exists. Profile-specific files are loaded only when the corresponding profile is activated. If no profile is enabled, Spring may fall back to default configuration or another configuration on the classpath.

## 9. Separating Fast Tests from Real-Store Integration Tests

Not every test needs the same adapter:

| Test Group | Adapter | Goal |
|---|---|---|
| Service unit tests | Mock/fake repository | Verify business decisions quickly |
| Repository integration tests | Map adapter | Verify repositories, basic mapping, and in-memory CRUD |
| Adapter integration tests | Real adapter/store, typically in a dedicated test environment | Verify queries, durability, transactions, timeouts, and store errors |
| Deployment smoke tests | Production-like configuration | Verify connectivity, credentials, and proper bean initialization |

Map tests are fast and useful, but they do not prove that a production adapter supports the same query keywords, sorting, paging, transactions, or concurrency behavior. Those characteristics must be tested against the real adapter.

If the production adapter requires a container, run integration tests against a dynamic endpoint with isolated data. Never point integration tests at production data just to verify connectivity; use a dedicated test instance or database/keyspace.

## 10. Managing Secrets and Connection Configuration

The following details must never appear in committed configuration files:

- Passwords or store access tokens.
- Private keys, certificates, or cloud credentials.
- Internal production-only endpoints if they are sensitive.
- Service account credentials.

Instead, use environment variables or the platform's secret manager. You can bind values with `@ConfigurationProperties` and enable validation so the application fails fast if production lacks required settings.

Example property binding:

```java
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties(prefix = "app.keyvalue")
public record KeyValueConnectionProperties(
        String endpoint,
        String username,
        String password
) {
}
```

Register the record using `@ConfigurationPropertiesScan` on the application class or `@EnableConfigurationProperties(KeyValueConnectionProperties.class)` on the corresponding configuration class. For production, add `@NotBlank` on required endpoints and store credentials. For Map tests, do not require production credentials when the Map adapter does not use them. If validation currently applies across all profiles, separate the property classes or validation conditions so tests do not have to declare dummy values just to pass production checks.

## 11. Common Pitfalls

**Forgetting to activate the test profile.** `application-test.yml` does not take effect automatically if `test` is not active. Use `@ActiveProfiles("test")` or explicit test runner configuration.

**Putting `spring.profiles.active` inside profile-specific files.** Select profiles from the runtime environment, `@ActiveProfiles`, or command-line arguments; do not let `application-test.yml` activate itself.

**Having both test and production configurations register repositories.** Restrict profiles and package scanning so only one repository infrastructure exists per interface in each context.

**Using Map tests to conclude a production store is durable.** Map holds data in memory; restarting the process loses all data. Durability must be verified against the real adapter/store.

**Using `@DirtiesContext` on every test.** Recreating the context slows down the test suite. Prefer data cleanup whenever possible.

**Committing credentials into YAML.** Use environment variables or a secret manager, and never log sensitive values.

**Running parallel tests against the same keyspace.** Use isolated stores/contexts or namespaced data; never call `deleteAll()` concurrently on a shared store.

**Assuming every adapter shares identical query semantics.** Verify keywords, sorting, paging, transactions, and concurrency on the production adapter with dedicated integration tests.

## 12. Environment Setup Workflow

When adopting Spring Data KeyValue in an application, you can implement the setup in this order:

1. Create common configuration for services, controllers, and store-independent components.
2. Create `TestKeyValueConfiguration` with `@Profile("test")` and `@EnableMapRepositories`.
3. Create separate production configuration with `@Profile("prod")`, the real adapter, and the corresponding `KeyValueOperations`/`KeyValueTemplate`.
4. Restrict repository scanning so each `ApplicationContext` registers only one appropriate repository infrastructure.
5. Separate `application-test.yml` and `application-prod.yml`; keep credentials out of source control.
6. Use `@ActiveProfiles("test")` in repository integration tests.
7. Clear keyspaces or isolate the Map store between test methods/classes.
8. Add tests verifying the active profile and adapter in use.
9. Run separate integration tests against a real store when you need to verify queries, transactions, durability, or connection behavior.
10. Configure the production profile explicitly in deployment environments and verify the application fails fast when required properties are missing.

## 13. Pre-Deployment Checklist

- [ ] Test profile is always activated explicitly.
- [ ] Map adapter is registered only in test contexts or appropriate environments.
- [ ] Production profile registers the real adapter and matching repository infrastructure.
- [ ] The two configurations do not create duplicate repository beans.
- [ ] Repository scanning covers only the intended packages.
- [ ] Map data is cleaned up or isolated between tests.
- [ ] Tests do not rely on transaction rollback as the default cleanup mechanism for Map.
- [ ] Credentials are supplied via environment variables or a secret manager.
- [ ] Real-adapter integration tests use dedicated test stores and data.
- [ ] Queries, sorting, paging, concurrency, and durability are verified on the target adapter.
- [ ] Production profile is explicitly specified when running the application.

Separating test configuration from production configuration lets repositories be tested rapidly with the Map adapter while production connects to the chosen real store. Profiles, property sources, and repository scanning must work together consistently; each adapter must still be verified against its own capabilities and limitations.

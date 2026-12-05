# Testing Precedence with Multiple PropertySources

Spring Boot can receive the same property from multiple sources: `application.yml` files, profile-specific files, configuration from Spring Cloud Config Server, environment variables, Java system properties, command-line arguments, and sources created in tests. When the same key appears in multiple places, the application only uses the value from the highest-priority source according to the `PropertySource` order in the `Environment`.

Precedence testing verifies that the application selects the expected value, catches configuration sources that unintentionally override centralized config, and ensures profiles or test environments do not skew results. This lesson covers testing both the **effective value** and the **winning source**, from small unit tests to integration tests with Config Server.

## 1. PropertySource and the First-Match Rule

The Spring `Environment` holds an ordered list of `PropertySource` instances. Each source can contain one or more keys. When `environment.getProperty("app.payment.timeout")` is called, Spring searches from the highest-priority source down to the lowest and returns the first value found.

For example, the same key appears in three sources:

```text
commandLineArgs: app.payment.timeout = 2s
application-prod.yml: app.payment.timeout = 3s
application.yml: app.payment.timeout = 5s
```

If the order in the Environment places `commandLineArgs` before the configuration files, the effective value is `2s`. Lower-priority values still exist in those sources, but they are not selected when resolving that key.

```mermaid
flowchart TD
    A[Resolve app.payment.timeout] --> B{Key in highest priority source?}
    B -->|Yes| C[Return value from this source]
    B -->|No| D[Check next PropertySource]
    D --> E{Key found?}
    E -->|Yes| C
    E -->|No| F[Continue through sources]
    F --> G[Use default or report missing]
```

Important rule: **the first source containing the key wins**. Scalar values from multiple sources are not summed or automatically merged. Some data types such as lists/maps have specific binding rules, so when testing nested structures, verify the actual binding result rather than looking at a single key alone.

## 2. Common Configuration Sources

In a Spring Boot application, typical participating sources include:

| Source | Example | Role in Testing |
|---|---|---|
| Default properties | `SpringApplication.setDefaultProperties(...)` | Low-priority fallback values. |
| Config Data | `application.yml`, `application-prod.yml` | Application- and profile-specific configuration files. |
| Spring Cloud Config | Remote property sources from Config Server | Centralized configuration by application/profile/label. |
| OS environment | `APP_PAYMENT_TIMEOUT=2s` | Deployment environment override following binding rules. |
| Java system properties | `-Dapp.payment.timeout=1500ms` | JVM-level override. |
| Command-line arguments | `--app.payment.timeout=1s` | Typically high priority in a Boot application. |
| Test properties | `@SpringBootTest(properties=...)`, `@TestPropertySource` | Force values for test isolation. |
| Dynamic test properties | `@DynamicPropertySource` | Supply dynamic endpoints/ports from Testcontainers or test resources. |

The full list can also include servlet, JNDI, JSON application, `@PropertySource`, and framework-added sources. Detailed ordering varies by Spring Boot version and application environment. When writing tests for a specific version, inspect `Environment.getPropertySources()` directly instead of relying on a memorized list.

## 3. Distinguishing Source Order from File Order

In Config Server, configuration can be assembled from multiple files/contexts:

```text
application.yml
application-prod.yml
orders-service.yml
orders-service-prod.yml
```

These files are resolved by Config Server according to application, profile, and label, then returned in the Environment response as multiple `PropertySource` entries. The client then adds those remote sources to its Environment.

There are two separate layers to test:

1. **Inside the Config Server response:** which property source appears first in the `propertySources` list and wins when the same key appears across remote files?
2. **In the client's Environment:** where does the remote property source sit relative to local config data, environment variables, system properties, and command-line arguments?

Do not infer precedence solely from filename order in Git. Inspect both the Config Server response and the client's actual Environment. This is especially important when using profile groups, multiple active profiles, different labels, or composite repositories.

## 4. Differences Between the Config Data API and Legacy Bootstrap

Spring Cloud Config has two common configuration loading models.

### Config Data API

Modern applications typically declare:

```yaml
spring:
  application:
    name: orders-service
  config:
    import: "configserver:http://config-server:8888"
```

The Config Data API loads remote configuration during the Config Data phase. Values from imports generally take precedence over the document declaring the import; when there are multiple imports, import order also affects precedence. External sources such as command-line arguments, system properties, and environment variables still follow Spring Boot's own precedence rules.

### Legacy Bootstrap Context

Legacy applications may use `bootstrap.yml` and a bootstrap context. In this model, the flags `spring.cloud.config.allowOverride`, `overrideNone`, and `overrideSystemProperties` control the placement of remote property sources. These flags must be supplied from the remote property source according to bootstrap rules; setting them only in a local file does not grant override permissions.

Do not use a bootstrap precedence test to draw conclusions about Config Data API behavior, or vice versa. Tests must boot the exact mechanism used by the production application and the matching Spring Cloud release train version.

## 5. Writing Unit Tests for PropertySource Order

You can test the first-match rule independently of Config Server using `StandardEnvironment` and `MapPropertySource`. This is suitable for testing basic resolution logic and the ordering of application-added sources.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.core.env.MapPropertySource;
import org.springframework.core.env.StandardEnvironment;

class PropertySourcePrecedenceTest {

    @Test
    void firstPropertySourceContainingKeyWins() {
        StandardEnvironment environment = new StandardEnvironment();

        environment.getPropertySources().addLast(
            new MapPropertySource("remote-config", Map.of(
                "app.payment.timeout", "3s"
            ))
        );

        environment.getPropertySources().addFirst(
            new MapPropertySource("deployment-override", Map.of(
                "app.payment.timeout", "2s"
            ))
        );

        assertEquals("2s", environment.getProperty("app.payment.timeout"));
    }
}
```

`addFirst` places the source at the head of the list, while `addLast` places it at the tail. This test proves how Spring resolves the constructed list; it does **not** prove that Config Server is placed in the same position in a real application. To verify framework behavior, an integration test booting Spring Boot and Spring Cloud Config Client is required.

## 6. Verifying Both the Value and the Winning Source

Asserting only the final value may not be enough. Two different configurations can occasionally share the same value, or a test might pass because a test override masks an error in remote config. You should also verify the first source containing the key.

Example helper to find the winning PropertySource:

```java
import java.util.Optional;

import org.springframework.core.env.PropertySource;
import org.springframework.core.env.ConfigurableEnvironment;

static Optional<String> winningSourceName(
        ConfigurableEnvironment environment, String key) {

    return environment.getPropertySources().stream()
        .filter(source -> source.containsProperty(key))
        .map(PropertySource::getName)
        .findFirst();
}
```

The test can verify:

```java
assertEquals("2s", environment.getProperty("app.payment.timeout"));
assertEquals(
    "deployment-override",
    winningSourceName(environment, "app.payment.timeout").orElseThrow()
);
```

When testing with Config Server, remote source names may contain the application/profile name or repository name depending on the version. Avoid hard-coding internal strings that are prone to change unless necessary; check the source name by pattern or use metadata/origin if provided by the framework.

## 7. Testing Precedence in Spring Boot Tests

Spring Boot tests allow adding properties to isolate tests. For example:

```java
@SpringBootTest(properties = {
    "app.payment.timeout=1s"
})
class PaymentPropertiesTest {

    @Autowired
    Environment environment;

    @Test
    void testPropertyOverridesApplicationConfig() {
        assertEquals("1s", environment.getProperty("app.payment.timeout"));
    }
}
```

`@SpringBootTest(properties=...)` and `@TestPropertySource` create high-priority test property sources so tests do not depend on default file values. This is useful for unit/integration tests, but carries a risk: test overrides can mask Config Server precedence bugs.

If the goal is to test remote config, do not set the same key in `@SpringBootTest(properties=...)` or `@TestPropertySource` unless intentionally testing override behavior. Assert the remote value and source name first, then write a separate test for local overrides.

## 8. Using DynamicPropertySource for Dynamic Test Endpoints

`@DynamicPropertySource` is commonly used to register ports or URIs provided by Testcontainers:

```java
@Testcontainers
@SpringBootTest
class ConfigServerIntegrationTest {

    @Container
    static GenericContainer<?> configServer =
        new GenericContainer<>("example/config-server:test")
            .withExposedPorts(8888);

    @DynamicPropertySource
    static void registerConfigServer(DynamicPropertyRegistry registry) {
        registry.add("spring.config.import", () ->
            "configserver:http://" + configServer.getHost() + ":" +
                configServer.getMappedPort(8888));
    }
}
```

This is a structural example; the Config Server image should be replaced with an actual test image containing a fixture configuration repository. Dynamic properties have high precedence in the test environment, so use them only to supply dynamic endpoints or intentional test values. Do not re-register business keys whose precedence is under test.

With Testcontainers, the container must be ready before the Spring context needs to read properties. Configure an appropriate wait strategy/health check to avoid flaky tests caused by Config Server not finishing startup.

## 9. Testing @ConfigurationProperties Binding

`Environment.getProperty()` checks the resolved scalar value. Real applications typically bind multiple keys into an object with `@ConfigurationProperties`; therefore, test the bound result as well.

Example:

```java
@ConfigurationProperties(prefix = "app.payment")
public class PaymentProperties {
    private Duration timeout = Duration.ofSeconds(5);

    public Duration getTimeout() {
        return timeout;
    }

    public void setTimeout(Duration timeout) {
        this.timeout = timeout;
    }
}
```

Test:

```java
@SpringBootTest(properties = "app.payment.timeout=2s")
class PaymentBindingTest {

    @Autowired
    PaymentProperties properties;

    @Test
    void bindsEffectivePropertyValue() {
        assertEquals(Duration.ofSeconds(2), properties.getTimeout());
    }
}
```

When multiple sources declare `app.payment.timeout`, verify the bound value. Binding can apply relaxed binding, type conversion, validation, and specific rules for collections. Do not assert only raw strings if the actual application consumes `Duration`, `DataSize`, enums, or nested objects.

## 10. Testing Application/Profile/Label with Config Server

Integration tests should have clear fixtures for each selector. Example test repository:

```text
test-config-repo/
├── application.yml
├── application-test.yml
├── orders-service.yml
└── orders-service-test.yml
```

Set the same key with different values to verify the outcome:

```yaml
# application.yml
app:
  payment:
    timeout: 9s
```

```yaml
# application-test.yml
app:
  payment:
    timeout: 7s
```

```yaml
# orders-service.yml
app:
  payment:
    timeout: 5s
```

```yaml
# orders-service-test.yml
app:
  payment:
    timeout: 3s
```

Start the test Config Server with the fixture repository, then call the Environment API for the corresponding application/profile/label. Verify:

1. The response contains the expected property sources.
2. The `propertySources` ordering matches the rules of the version in use.
3. `app.payment.timeout` has the value from the highest-priority source.
4. The label/commit in the response matches the requested fixture.
5. The client loads the same application/profile/label and ends up with the expected effective value.

Do not write tests assuming `orders-service-test.yml` always wins merely because its filename is more specific. Verify the actual property source order returned by Config Server in the release train being used.

## 11. Testing Remote Config vs. Local Override

A useful integration test can cover two cases:

**Case A — no local override:** the client receives the remote value. The test confirms that the remote property source supplies the value and is the winning source.

**Case B — intentional local override:** add an environment variable, system property, or command-line argument with the same key. The test confirms that the local source is allowed to override according to the Config Data API model or the configured legacy bootstrap policy.

Example when launching the application:

```bash
java -jar orders-service.jar \
  --spring.config.import=configserver:http://localhost:8888 \
  --app.payment.timeout=1s
```

If command-line properties are supported and take higher priority than Config Data sources in the Boot version in use, the effective value will be `1s`. The test should assert both the value and the source name to prove the command-line source won.

For legacy bootstrap, write separate tests for combinations of `allowOverride`, `overrideNone`, and `overrideSystemProperties`. These flags must come from the remote property source; inspect the response/Environment to ensure the test is actually running with the expected flag values.

## 12. Inspecting Origin and Diagnostics When Actuator Is Present

Spring Boot Actuator can expose the `env` endpoint to inspect property sources and property origins when enabled. Example internal configuration:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,env
```

This endpoint can expose source names, file paths, configuration values, or sensitive information if sanitization is not properly configured. Enable it only in protected environments and access scopes; never expose `env` to the public Internet or print the entire response into CI logs.

In tests, you can inspect the winning source directly through `ConfigurableEnvironment`. When detailed origin information is needed, Spring Boot provides the `OriginLookup` API for certain `PropertySource` types such as those created from Config Data. Availability of origin details depends on source type and version.

## 13. Common Precedence Testing Pitfalls

| Symptom | Cause | Resolution |
|---|---|---|
| Test passes but production gets the wrong value | `@SpringBootTest(properties=...)` masks remote config. | Separate precedence tests from business tests; do not override the key under test. |
| Value assertion passes but source is wrong | Two sources happen to contain the same value. | Assert both `getProperty()` and the name of the first source containing the key. |
| Config Server test returns values different from fixture | Wrong application/profile/label or server uses a different branch/cache. | Check request selectors, response `version`, and repository fixture. |
| Local file unexpectedly beats remote | Misconfigured import/precedence or bootstrap policy differs from assumption. | Determine whether Config Data or bootstrap is used; inspect actual property source order. |
| Environment variable does not override remote | Incorrect variable name mapping or bootstrap policy disallows override. | Check relaxed binding and remote flags in legacy mode. |
| Raw value is right but bean binds wrong value | Conversion, validation, collection merging, or bean captures stale value. | Assert the bound object and inspect consumer lifecycle. |
| Flaky integration test | Config Server/container not ready or repository fetch incomplete. | Use a wait strategy, fixed fixture, and appropriate timeout. |
| Test depends on developer machine | Reads real environment variables/system properties from the host. | Use an isolated test environment; clear or control external sources. |

## 14. Minimum Recommended Test Set

For each critical property, appropriate tests should be in place:

1. **Default test:** with no override, the default or remote baseline value is selected.
2. **Profile test:** a specific profile provides the expected value.
3. **Application test:** application-specific configuration is resolved properly.
4. **Remote/local test:** remote config and local sources have the right precedence for the model in use.
5. **Override test:** environment/system/command-line overrides only take effect when permitted.
6. **Binding test:** `@ConfigurationProperties` receives the right type and value.
7. **Missing-key test:** behavior when a property is missing matches the required/default policy.
8. **Label/version test:** the client fetches the specified configuration revision.

Not every key needs eight separate tests. Group keys by contract and risk level; prioritize thorough tests for properties affecting connectivity, security, resources, and production behavior.

## 15. Summary

- Spring resolves keys by searching `PropertySource` entries in priority order; the first source containing the key determines the effective value.
- Test the property source order inside the Config Server response separately from the order of remote sources relative to local sources in the client Environment.
- The Config Data API and legacy bootstrap have different precedence mechanisms; do not extrapolate test results from one model to the other.
- Unit tests with `StandardEnvironment`/`MapPropertySource` verify the first-match rule; integration tests are required to confirm actual Config Client behavior.
- Assert both the effective value and the winning source; check origin when needed.
- Test properties and `@DynamicPropertySource` carry high priority, so avoid accidentally masking the key under test.
- Verify both `Environment.getProperty()` and binding into `@ConfigurationProperties`.
- Use fixed fixtures for application/profile/label and verify the response version from Config Server.
- Protect Actuator `env` and never leak sensitive values into logs or CI artifacts.

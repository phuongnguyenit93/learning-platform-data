# Testing Binding and Validation with ApplicationContextRunner

Spring Cloud Config provides centralized configuration for multiple Spring Boot applications. After the Config Client loads property sources from the Config Server, Spring Boot places the values into the `Environment`; `@ConfigurationProperties` binds them into typed objects for business beans to use. A minor error such as a misspelled property name, wrong time unit, missing required value, or out-of-range value might only surface when the application starts.

`ApplicationContextRunner` lets you test the Spring context creation, binding, and validation process in isolation without starting the entire application. Each test creates a small context with selected configuration, verifies the beans, and closes the context after the callback completes. This approach is suitable for verifying the configuration contract of a component before running Config Server integration tests or deploying to production.

## 1. What Problem Does ApplicationContextRunner Solve?

`ApplicationContextRunner` belongs to Spring Boot Test. It creates a minimal `ApplicationContext`, allowing you to add configuration classes, auto-configurations, and property values per test.

A test typically performs these steps:

1. Register a configuration class with `@EnableConfigurationProperties` or the component to be tested.
2. Add property values using `withPropertyValues(...)`.
3. Call `run(...)` for Spring to create the context and bind the configuration.
4. Check whether the context starts successfully or fails.
5. Retrieve the bean and assert the bound values or validation failure reason.

Compared to `@SpringBootTest`, the runner is lighter because it does not automatically start the entire application, web server, or all integration components. Each test can provide a different set of property values without modifying shared configuration files.

| Tool | Appropriate Scope |
| --- | --- |
| `ApplicationContextRunner` | Binding, validation, conditional beans, and configuration of a group of components |
| `WebApplicationContextRunner` | Testing configuration inside a web application context |
| `@SpringBootTest` | Broader integration testing with an actual application context |
| Testcontainers/HTTP test | Testing interactions with Config Server, Git, Vault, or external services |

## 2. Adding Testing Dependencies

With Maven, use `spring-boot-starter-test` in test scope. If Jakarta Bean Validation is needed, add `spring-boot-starter-validation` for the validation API and provider.

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-validation</artifactId>
    </dependency>
</dependencies>
```

With Gradle:

```kotlin
dependencies {
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    implementation("org.springframework.boot:spring-boot-starter-validation")
}
```

Dependency versions should be managed by the project's Spring Boot BOM/plugin. Do not manually add a Spring Framework or Hibernate Validator version from a different line than the Spring Boot version in use.

With Spring Boot 3.x, constraints are imported from `jakarta.validation.constraints`:

```java
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
```

Spring Boot 2.x projects use the `javax.validation.constraints` namespace. Do not mix the two namespaces in the same application; choose the package matching the Spring Boot and validator versions in use.

## 3. Declaring the Configuration Class to Test

Suppose the `billing-api` service needs an endpoint, retry count, timeout, and a few provider endpoints. We define a `@ConfigurationProperties` class:

```java
@ConfigurationProperties(prefix = "acme.billing", ignoreUnknownFields = false)
@Validated
public class BillingProperties {

    @NotBlank
    private String endpoint;

    @Min(1)
    private int maxAttempts = 3;

    @NotNull
    private Duration connectTimeout = Duration.ofSeconds(2);

    private Map<String, URI> providerEndpoints = new LinkedHashMap<>();

    public String getEndpoint() {
        return endpoint;
    }

    public void setEndpoint(String endpoint) {
        this.endpoint = endpoint;
    }

    public int getMaxAttempts() {
        return maxAttempts;
    }

    public void setMaxAttempts(int maxAttempts) {
        this.maxAttempts = maxAttempts;
    }

    public Duration getConnectTimeout() {
        return connectTimeout;
    }

    public void setConnectTimeout(Duration connectTimeout) {
        this.connectTimeout = connectTimeout;
    }

    public Map<String, URI> getProviderEndpoints() {
        return providerEndpoints;
    }

    public void setProviderEndpoints(Map<String, URI> providerEndpoints) {
        this.providerEndpoints = providerEndpoints;
    }
}
```

Key annotations:

- `@ConfigurationProperties(prefix = "acme.billing")` groups properties sharing the same namespace into a single object.
- `@Validated` instructs Spring to apply Bean Validation during binding.
- `@NotBlank` requires the endpoint to have non-whitespace content.
- `@Min(1)` prevents the retry count from being 0 or negative.
- `@NotNull` prevents the timeout from being null.
- `ignoreUnknownFields = false` instructs the binder to report an error if a property cannot be mapped to the configuration class.

Fields with initializers provide defaults when the property is absent. Defaults must have safe operational meaning; do not set a dummy value for a required endpoint or credential just to let the application start.

## 4. Registering the Configuration Class in the Runner

`@ConfigurationProperties` only describes how to bind. The bean still must be registered in the test context. `@EnableConfigurationProperties` can be used:

```java
@Configuration(proxyBeanMethods = false)
@EnableConfigurationProperties(BillingProperties.class)
class BillingPropertiesConfiguration {
}
```

Then create a runner using this configuration class:

```java
class BillingPropertiesTests {

    private final ApplicationContextRunner contextRunner =
            new ApplicationContextRunner()
                    .withUserConfiguration(BillingPropertiesConfiguration.class)
                    .withConfiguration(AutoConfigurations.of(
                            ValidationAutoConfiguration.class));
}
```

`ValidationAutoConfiguration` registers the validator following Spring Boot's mechanism when a validation provider is present. If the project already provides a custom `Validator` bean, configure the runner to use that exact validator.

Main imports in the test:

```java
import org.springframework.boot.autoconfigure.AutoConfigurations;
import org.springframework.boot.autoconfigure.validation.ValidationAutoConfiguration;
import org.springframework.boot.test.context.runner.ApplicationContextRunner;
import org.springframework.context.annotation.Configuration;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
```

The runner is declared once as a fixture; each `run` call still creates a separate context. Do not retain beans retrieved inside the callback for use after the callback completes because the context has already been closed.

## 5. Testing Valid Property Binding

`withPropertyValues` accepts strings in the `key=value` format. Tests can verify relaxed binding, type conversion, and map binding:

```java
@Test
void bindsPropertiesFromEnvironment() {
    contextRunner
            .withPropertyValues(
                    "acme.billing.endpoint=https://billing.internal",
                    "acme.billing.max-attempts=5",
                    "acme.billing.connect-timeout=750ms",
                    "acme.billing.provider-endpoints.fast=https://fast.internal")
            .run(context -> {
                assertThat(context).hasNotFailed();

                BillingProperties properties =
                        context.getBean(BillingProperties.class);

                assertThat(properties.getEndpoint())
                        .isEqualTo("https://billing.internal");
                assertThat(properties.getMaxAttempts()).isEqualTo(5);
                assertThat(properties.getConnectTimeout())
                        .isEqualTo(Duration.ofMillis(750));
                assertThat(properties.getProviderEndpoints())
                        .containsEntry("fast", URI.create("https://fast.internal"));
            });
}
```

This test confirms:

- The property prefix is mapped correctly.
- `max-attempts` is bound to the `maxAttempts` field via relaxed binding.
- The string `750ms` is converted to a `Duration`.
- The subkey `provider-endpoints.fast` is bound as a map entry.
- The bean is registered and can be retrieved from the context.

Each important value should be asserted individually. Simply checking that the context did not fail is not enough to prove properties were bound properly; a property could be ignored if misspelled while `ignoreUnknownFields` is still enabled.

## 6. Testing Default Values

When a property is not provided, the binder retains the default declared in the configuration class. Tests should prove that defaults match the contract:

```java
@Test
void usesSafeDefaultsWhenOptionalPropertiesAreMissing() {
    contextRunner
            .withPropertyValues(
                    "acme.billing.endpoint=https://billing.internal")
            .run(context -> {
                assertThat(context).hasNotFailed();

                BillingProperties properties =
                        context.getBean(BillingProperties.class);

                assertThat(properties.getMaxAttempts()).isEqualTo(3);
                assertThat(properties.getConnectTimeout())
                        .isEqualTo(Duration.ofSeconds(2));
                assertThat(properties.getProviderEndpoints()).isEmpty();
            });
}
```

This test only omits properties that have defaults. `endpoint` is still provided because the configuration class marks it as required. If defaults change, the test will catch unexpected contract changes.

Do not use defaults to hide missing required configuration. For example, a database URL, signing key, or credential should be handled via a fail-fast policy or dedicated secret management.

## 7. Testing Validation for Invalid Values

An invalid configuration must cause context startup to fail. For example, `max-attempts=0` violates `@Min(1)`:

```java
@Test
void rejectsInvalidRetryCount() {
    contextRunner
            .withPropertyValues(
                    "acme.billing.endpoint=https://billing.internal",
                    "acme.billing.max-attempts=0")
            .run(context -> {
                assertThat(context).hasFailed();
                assertThat(context.getStartupFailure())
                        .hasStackTraceContaining(
                                "must be greater than or equal to 1");
            });
}
```

Similarly, a blank `endpoint` must be rejected by `@NotBlank`:

```java
@Test
void rejectsBlankEndpoint() {
    contextRunner
            .withPropertyValues("acme.billing.endpoint=   ")
            .run(context -> {
                assertThat(context).hasFailed();
                assertThat(context.getStartupFailure())
                        .hasStackTraceContaining("must not be blank");
            });
}
```

Default validation messages can vary by provider or locale. If the project uses a custom message bundle, assert messages according to the project's contract or inspect the root cause/constraint violation instead of relying on the entire stack trace.

## 8. Testing Missing Required Properties

With `@NotBlank`, an unprovided endpoint also causes validation to fail:

```java
@Test
void rejectsMissingRequiredEndpoint() {
    contextRunner
            .run(context -> {
                assertThat(context).hasFailed();
                assertThat(context.getStartupFailure())
                        .hasStackTraceContaining("endpoint");
            });
}
```

Distinguish between two cases:

- **Missing:** the property does not exist in any source.
- **Blank:** the property exists, but is an empty string or contains only whitespace.

`@NotNull`, `@NotEmpty`, and `@NotBlank` have different semantics. Choose the annotation based on the data type and business requirement. For collections, `@NotEmpty` checks that the collection is non-empty; for strings, `@NotBlank` also rejects whitespace-only strings.

## 9. Testing Type Conversion Errors

The binder needs to convert strings from the `Environment` into Java types. A malformed value must cause binding to fail rather than silently producing an incorrect configuration.

For example, timeout must be a valid `Duration`:

```java
@Test
void rejectsMalformedDuration() {
    contextRunner
            .withPropertyValues(
                    "acme.billing.endpoint=https://billing.internal",
                    "acme.billing.connect-timeout=not-a-duration")
            .run(context -> {
                assertThat(context).hasFailed();
                assertThat(context.getStartupFailure())
                        .hasStackTraceContaining("connect-timeout");
            });
}
```

Spring Boot supports converting `Duration` formats such as `10s`, `500ms`, or numeric values using the configured default unit. Explicit suffixes should be used so readers do not have to infer the unit.

Similarly, test URI, enum, `DataSize`, boolean, and integer types with both valid and invalid values if those types directly affect system behavior.

## 10. Testing Typos and Unknown Fields

A common mistake is misspelling a property name:

```text
acme.billing.max-attemps=5
```

The correct name is `max-attempts`. If `ignoreUnknownFields` is left at its default `true`, the misspelled property can be ignored and the field keeps its default, causing tests that only check for context startup success to miss the error.

Set `ignoreUnknownFields = false` to instruct the binder to report an error when an unmapped property exists. Then test a misspelled property:

```java
@Test
void rejectsUnknownPropertyNames() {
    contextRunner
            .withPropertyValues(
                    "acme.billing.endpoint=https://billing.internal",
                    "acme.billing.max-attemps=5")
            .run(context -> {
                assertThat(context).hasFailed();
                assertThat(context.getStartupFailure())
                        .hasStackTraceContaining("max-attemps");
            });
}
```

A policy rejecting unknown fields is useful for namespaces clearly owned by one team. However, if the same prefix contains properties extended by another module, define appropriate binding boundaries so valid properties of other components are not rejected.

## 11. Testing Nested Properties and Cascaded Validation

With nested configuration, `@Valid` must be placed on the parent field to trigger validation on the child object. For example:

```java
@ConfigurationProperties(prefix = "acme.billing")
@Validated
public class BillingProperties {

    @NotBlank
    private String endpoint;

    @Valid
    private Retry retry = new Retry();

    public static class Retry {
        @Min(1)
        private int maxAttempts = 3;

        public int getMaxAttempts() {
            return maxAttempts;
        }

        public void setMaxAttempts(int maxAttempts) {
            this.maxAttempts = maxAttempts;
        }
    }

    // Getters/setters for endpoint and retry are declared accordingly.
}
```

Corresponding properties:

```yaml
acme:
  billing:
    endpoint: https://billing.internal
    retry:
      max-attempts: 4
```

Tests should verify both correct binding of `retry.max-attempts` and validation when the value is 0. Without `@Valid`, constraints on the child object may not cascade as expected.

## 12. Testing Conditional Configuration

Some beans are only created when a property is enabled:

```java
@Configuration(proxyBeanMethods = false)
class PaymentClientConfiguration {

    @Bean
    @ConditionalOnProperty(
            prefix = "acme.payment",
            name = "enabled",
            havingValue = "true")
    PaymentClient paymentClient() {
        return new PaymentClient();
    }
}
```

The same `ApplicationContextRunner` can be used to test both branches:

```java
private final ApplicationContextRunner paymentRunner =
        new ApplicationContextRunner()
                .withUserConfiguration(PaymentClientConfiguration.class);

@Test
void createsClientWhenEnabled() {
    paymentRunner.withPropertyValues("acme.payment.enabled=true")
            .run(context -> assertThat(context)
                    .hasSingleBean(PaymentClient.class));
}

@Test
void doesNotCreateClientWhenDisabled() {
    paymentRunner.withPropertyValues("acme.payment.enabled=false")
            .run(context -> assertThat(context)
                    .doesNotHaveBean(PaymentClient.class));
}
```

This is an important example for Config Client: a property might be loaded properly, yet the conditional bean still fails to be created if the name, value, or `havingValue` does not match.

## 13. Separating Binding Tests from Config Server Tests

`ApplicationContextRunner.withPropertyValues(...)` injects properties directly into the test context. It **does not automatically read `application.yml`, connect to Config Server, clone Git, or verify TLS/authentication**.

Testing should be split into layers:

| Layer | Objective | Appropriate Tool |
| --- | --- | --- |
| Unit/binding test | Check type conversion, defaults, and validation | `ApplicationContextRunner` |
| Auto-configuration test | Check conditional beans and module configuration | `ApplicationContextRunner` + `AutoConfigurations` |
| Config Data test | Check import locations, profiles, and property sources | Test context with `ConfigDataApplicationContextInitializer` or appropriate Spring Boot test |
| Config Server integration | Check endpoints, application/profile/label, and responses | `@SpringBootTest`, HTTP test, or Testcontainers |
| End-to-end | Check client startup, binding, and behavior with real backend | Integration/staging environment |

Do not mock Config Server in a binding test and conclude that Config Server integration works. Conversely, there is no need to spin up a Git server or real Config Server for every small test of `@Min`, `@NotBlank`, or `Duration` conversion.

## 14. Testing Property Source Precedence

Binding tests can check the final value after multiple sources provide the same property. For example, create two property sources in an environment initializer:

```java
private final ApplicationContextRunner precedenceRunner =
        new ApplicationContextRunner()
                .withInitializer(context -> context.getEnvironment()
                        .getPropertySources()
                        .addFirst(new MapPropertySource(
                                "test-override",
                                Collections.<String, Object>singletonMap(
                                        "acme.billing.max-attempts", "7"))))
                .withUserConfiguration(BillingPropertiesConfiguration.class);
```

Then supply another value via `withPropertyValues` and verify which value is bound. `addFirst` places the test property source ahead of the remaining sources. Such a test confirms that the component reads the resolved value from the `Environment`, though it does not prove the ordering of Config Server property sources in a real deployment; that requires a dedicated Config Data/integration test.

Do not write tests that depend on undocumented internal framework ordering. Verify precedence through the `PropertySources` API or use a deliberate initializer as in the example to control the fixture.

## 15. Inspecting Startup Failures and Root Causes

When binding or validation fails, the context runner still invokes the callback with a context containing a startup failure. Tests should verify that the context failed and that the cause information is sufficiently specific.

Common failure types:

| Error Type | Cause |
| --- | --- |
| `BindException` | The binder cannot bind or convert the property |
| `BindValidationException` | The value was bound but violated a validation constraint |
| Unknown/unbound property error | An unmapped key is present when `ignoreUnknownFields=false` |
| Bean creation failure | A configuration class or dependent bean failed during initialization |
| Missing bean | `@ConfigurationProperties` is not registered or a condition is not satisfied |

Do not assert the entire stack trace because it changes across Spring Boot and validator versions. Prefer checking the exception type, property name, or stable constraint message according to the application's contract.

## 16. Structuring Tests to Avoid State Leakage

Each `run` call creates and closes a context. To keep tests independent:

- Declare property values directly inside the test; do not modify shared YAML files.
- Do not use static mutable beans or caches shared across contexts.
- Do not retain beans after the callback ends.
- Use an immutable runner fixture and create variants via `withPropertyValues`/`withUserConfiguration`.
- Do not make network calls in binding tests; replace external dependencies with stubs if bean wiring needs to be verified.
- If a test uses real system properties or environment variables, restore the state after the test and avoid parallel execution that could cause conflicts.

## 17. Checklist for Configuration Properties Test Suites

- [ ] Explicitly register the `@ConfigurationProperties` bean in the runner.
- [ ] Include a validation provider and `ValidationAutoConfiguration` when testing Bean Validation.
- [ ] Test binding of valid values.
- [ ] Test defaults of optional properties.
- [ ] Test missing required properties.
- [ ] Test empty/blank strings and numeric constraints.
- [ ] Test conversion of `Duration`, `DataSize`, URI, enum, or other used types.
- [ ] Test nested properties with cascaded `@Valid`.
- [ ] Test maps/lists and relaxed binding if used by the component.
- [ ] Test unknown fields to catch typos if required by policy.
- [ ] Test conditional beans for both enabled and disabled states.
- [ ] Test property source precedence using intentional fixtures.
- [ ] Separate binding tests from Config Server/Git/HTTP integration tests.
- [ ] Check that failure causes are specific enough without depending on the full stack trace.

## 18. References

- [Spring Boot — Testing Auto-configuration](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html): `ApplicationContextRunner` and testing auto-configuration.
- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): `@ConfigurationProperties`, binding, conversion, and validation.
- [Spring Boot — Configuration Metadata](https://docs.spring.io/spring-boot/specification/configuration-metadata/index.html): property metadata to assist IDEs and operators.

`ApplicationContextRunner` enables fast, isolated testing of each component's configuration contract: which properties are bound, which defaults are applied, which values are rejected, and which beans are created. Combining positive, negative, and conditional tests with separate integration tests for Config Data/Config Server produces a layered test suite that catches configuration errors early without making every test depend on external infrastructure.

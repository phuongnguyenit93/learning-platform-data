# Testing Configuration Binding and Validation

A ConfigMap with valid YAML can still contain a timeout in the wrong unit, a typo in a property name, or a value that violates the application's requirements. An already-created Secret also does not prove the application loads the right key and uses that value properly. Testing binding and validation catches configuration-contract errors before you have to debug a failing Pod startup.

In the **Automated Testing** chapter of the **SPRING_CLOUD_KUBERNETES** module, this lesson focuses on the segment from properties in the Spring `Environment` to the constraint-validated configuration object. That segment directly relates to ConfigMaps, Secrets, and client parameters; meanwhile, DiscoveryClient, Spring Cloud LoadBalancer, Configuration Watcher, and RBAC require additional targeted integration tests.

After this lesson, you will be able to:

- Define a configuration contract with `@ConfigurationProperties` and Jakarta Bean Validation.
- Test default values, type conversion, nested configuration, and cross-field rules.
- Distinguish binding failures from validation failures.
- Write small context tests without depending on the Kubernetes API or the runner's kubeconfig.
- Test YAML payloads and environment variable mappings without confusing them with loading configuration from a cluster.

## 1. Identifying the Segment Under Test

The processing flow can be viewed in steps:

~~~mermaid
flowchart LR
    K["ConfigMap, Secret, file, or environment variable"] --> L["Loading mechanism and source selection"]
    L --> E["Spring Environment"]
    E --> B["Binding and type conversion"]
    B --> V["Validation"]
    V --> P["Valid configuration bean"]
    P --> U["Component consuming configuration"]
~~~

Each segment can fail differently:

| Layer | Failure Example | Appropriate Test |
| --- | --- | --- |
| Source loading | Wrong namespace, missing permissions, wrong ConfigMap name | Loading mechanism integration or cluster test |
| Source selection | Environment variable overrides a value intended from ConfigMap | Precedence test along the actual loading path |
| Binding | String `abc` cannot be converted to `Duration` | Binder/context test |
| Validation | Timeout converts cleanly but exceeds allowed budget | Constraint test and context test |
| Usage | Configuration bean is right, yet HTTP client still uses old timeout | Consumer component test |
| Refresh | Watcher detects change, yet one replica has not applied it | Per-instance refresh integration test |

You do not need a real cluster to test every row in the table. Choosing a small context for the configuration contract keeps tests stable and pinpoints the root cause on failure.

Conversely, passing a `MapPropertySource` named `configMapFixture` into a test only simulates already-loaded properties. That name does not make the test call the Kubernetes API.

## 2. Setting Up the Example and Configuration Contract

The examples use **Java 17 or higher, Spring Boot 3.5.x, JUnit Jupiter, and AssertJ**. Imports are written for this Spring Boot line; when using another line, cross-check the corresponding APIs. The application's Spring Cloud Kubernetes version should match the project's compatible version set—do not add an arbitrary version just to run binding tests.

Suppose the `catalog` application has a client with this contract:

| Property | Type | Rules |
| --- | --- | --- |
| `catalog.client.service-id` | `String` | Required, non-blank |
| `catalog.client.connect-timeout` | `Duration` | Default `2s`, from `100ms` to `30s`, inclusive |
| `catalog.client.max-in-flight` | `int` | Default `20`, from `1` to `100` |
| `catalog.client.retry.enabled` | `boolean` | Default `false` |
| `catalog.client.retry.max-attempts` | `int` | Default `1`, from `1` to `5` |
| Retry relationship | Cross-field rule | If retry is enabled, `max-attempts` must be `2` or higher |

In the example, `max-attempts` includes the initial attempt. The limits above are design decisions for this lesson, not Spring Cloud Kubernetes defaults.

The `catalog.client` prefix is also application-defined. These properties do not automatically configure DiscoveryClient or Spring Cloud LoadBalancer; client construction code must consume them explicitly.

### 2.1. Required Dependencies

In a project using Spring Boot dependency management, the relevant Maven dependencies are:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-validation</artifactId>
</dependency>

<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
</dependency>
~~~

The validation starter provides an implementation for Jakarta Bean Validation. Having annotations in source code alone does not ensure validation runs at runtime.

The tests below do not need a Kubernetes client, web server, DiscoveryClient, or Configuration Watcher. Those components are kept out of the test context.

### 2.2. Typed and Constrained Configuration Class

~~~java
package com.example.catalog.config;

import java.time.Duration;

import jakarta.validation.Valid;
import jakarta.validation.constraints.AssertTrue;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;

import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.boot.context.properties.bind.DefaultValue;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties(
    prefix = "catalog.client",
    ignoreUnknownFields = false
)
public record CatalogClientProperties(
    @NotBlank
    String serviceId,

    @NotNull
    @DefaultValue("2s")
    Duration connectTimeout,

    @Min(1)
    @Max(100)
    @DefaultValue("20")
    int maxInFlight,

    @Valid
    @NotNull
    @DefaultValue
    Retry retry
) {

    @AssertTrue(message = "connect-timeout must be between 100ms and 30s")
    public boolean isConnectTimeoutWithinBudget() {
        return connectTimeout == null
            || (connectTimeout.compareTo(Duration.ofMillis(100)) >= 0
                && connectTimeout.compareTo(Duration.ofSeconds(30)) <= 0);
    }

    @AssertTrue(message = "enabled retry requires at least 2 attempts")
    public boolean isRetryPolicyConsistent() {
        return retry == null
            || !retry.enabled()
            || retry.maxAttempts() >= 2;
    }

    public record Retry(
        @DefaultValue("false")
        boolean enabled,

        @Min(1)
        @Max(5)
        @DefaultValue("1")
        int maxAttempts
    ) {
    }
}
~~~

Choices to understand:

- `@ConfigurationProperties` declares the prefix and data-binding model.
- `@Validated` instructs Spring Boot to validate the configuration bean upon binding.
- `@NotBlank` catches missing, empty, or whitespace-only `serviceId`.
- `@DefaultValue` declares default values for constructor binding; the valueless annotation on `retry` tells the binder to instantiate the nested object with its own defaults.
- `@Valid` cascades validation into nested configuration.
- Two `@AssertTrue` `is...` getters express rules that single numeric annotations cannot capture.

The relational validation getters return `true` when the checked value is `null`, leaving `@NotNull` responsible for reporting missing data. This avoids a `NullPointerException` masking the configuration error.

`ignoreUnknownFields = false` is an intentional choice to catch leftover keys within the application's prefix. It does not inspect every key in the entire `Environment`; also weigh this carefully if multiple beans share a prefix or backward compatibility with extension keys is required.

Constructor binding, defaults, and bean registration are described in [Spring Boot — Type-safe Configuration Properties](https://docs.spring.io/spring-boot/3.5/reference/features/external-config.html#features.external-config.typesafe-configuration-properties). Constraint semantics and nested validation are covered in [Jakarta Bean Validation](https://jakarta.ee/specifications/bean-validation/3.0/jakarta-bean-validation-spec-3.0.html).

### 2.3. Registering the Bean in the Application

In the real application, it can be registered explicitly:

~~~java
package com.example.catalog.config;

import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
@EnableConfigurationProperties(CatalogClientProperties.class)
public class CatalogClientConfiguration {
}
~~~

Place this configuration in a package scanned by the application. If the project uses `@ConfigurationPropertiesScan`, pick the appropriate registration style and avoid redundant duplicate registration.

Calling `new CatalogClientProperties(...)` directly only invokes the Java constructor. It does not execute Spring's binding pipeline or trigger Bean Validation. Therefore, a test that constructs the record with `new` and calls accessors does not prove that configuration from a ConfigMap will be validated at startup.

## 3. Building a Small Test Context and Isolating External Sources

`ApplicationContextRunner` creates a fresh context for each `run`, letting you supply properties and assert both successful startup and startup failures. Usage is presented in [Spring Boot — Testing your Auto-configuration](https://docs.spring.io/spring-boot/3.5/reference/features/developing-auto-configuration.html#features.developing-auto-configuration.testing).

The test class below reuses `CatalogClientConfiguration`. It loads only the configuration under test and validation auto-configuration. The initializer removes system properties and environment variables **from the test context's Environment**, without mutating `System.getProperties()` or the process's real environment.

~~~java
package com.example.catalog.config;

import java.time.Duration;
import java.util.List;
import java.util.regex.Pattern;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import org.junit.jupiter.params.provider.ValueSource;

import org.springframework.boot.autoconfigure.AutoConfigurations;
import org.springframework.boot.autoconfigure.validation.ValidationAutoConfiguration;
import org.springframework.boot.context.properties.bind.BindException;
import org.springframework.boot.context.properties.bind.UnboundConfigurationPropertiesException;
import org.springframework.boot.context.properties.bind.validation.BindValidationException;
import org.springframework.boot.test.context.runner.ApplicationContextRunner;
import org.springframework.core.convert.ConversionFailedException;
import org.springframework.core.env.StandardEnvironment;
import org.springframework.validation.FieldError;

import static org.assertj.core.api.Assertions.assertThat;

class CatalogClientPropertiesTest {

    private final ApplicationContextRunner runner =
        new ApplicationContextRunner()
            .withConfiguration(AutoConfigurations.of(
                ValidationAutoConfiguration.class))
            .withUserConfiguration(CatalogClientConfiguration.class)
            .withInitializer(context -> {
                var sources = context.getEnvironment().getPropertySources();
                sources.remove(
                    StandardEnvironment.SYSTEM_ENVIRONMENT_PROPERTY_SOURCE_NAME);
                sources.remove(
                    StandardEnvironment.SYSTEM_PROPERTIES_PROPERTY_SOURCE_NAME);
            });

    private ApplicationContextRunner validRunner() {
        return runner.withPropertyValues(
            "catalog.client.service-id=catalog");
    }

    @Test
    void bindsExplicitValues() {
        validRunner()
            .withPropertyValues(
                "catalog.client.connect-timeout=750ms",
                "catalog.client.max-in-flight=8",
                "catalog.client.retry.enabled=true",
                "catalog.client.retry.max-attempts=3")
            .run(context -> {
                assertThat(context).hasNotFailed();
                assertThat(context).hasSingleBean(
                    CatalogClientProperties.class);

                var properties =
                    context.getBean(CatalogClientProperties.class);

                assertThat(properties.serviceId()).isEqualTo("catalog");
                assertThat(properties.connectTimeout())
                    .isEqualTo(Duration.ofMillis(750));
                assertThat(properties.maxInFlight()).isEqualTo(8);
                assertThat(properties.retry().enabled()).isTrue();
                assertThat(properties.retry().maxAttempts()).isEqualTo(3);
            });
    }

    @Test
    void appliesDefaultsWhenOptionalKeysAreMissing() {
        validRunner().run(context -> {
            assertThat(context).hasNotFailed();

            var properties =
                context.getBean(CatalogClientProperties.class);

            assertThat(properties.connectTimeout())
                .isEqualTo(Duration.ofSeconds(2));
            assertThat(properties.maxInFlight()).isEqualTo(20);
            assertThat(properties.retry()).isNotNull();
            assertThat(properties.retry().enabled()).isFalse();
            assertThat(properties.retry().maxAttempts()).isEqualTo(1);
        });
    }

    @Test
    void rejectsMissingRequiredServiceId() {
        runner.run(context -> {
            assertThat(context).hasFailed();
            assertValidationError(
                context.getStartupFailure(), "serviceId", "NotBlank");
        });
    }

    @ValueSource(strings = {"", "   "})
    @ParameterizedTest
    void rejectsBlankServiceId(String value) {
        runner
            .withPropertyValues("catalog.client.service-id=" + value)
            .run(context -> {
                assertThat(context).hasFailed();
                assertValidationError(
                    context.getStartupFailure(), "serviceId", "NotBlank");
            });
    }

    @Test
    void rejectsUnconvertibleTimeout() {
        validRunner()
            .withPropertyValues("catalog.client.connect-timeout=abc")
            .run(context -> {
                assertThat(context).hasFailed();

                findCause(
                    context.getStartupFailure(), BindException.class);
                findCause(
                    context.getStartupFailure(),
                    ConversionFailedException.class);
            });
    }

    @CsvSource({
        "catalog.client.max-in-flight=0, maxInFlight, Min",
        "catalog.client.max-in-flight=101, maxInFlight, Max",
        "catalog.client.connect-timeout=0ms, connectTimeoutWithinBudget, AssertTrue",
        "catalog.client.connect-timeout=31s, connectTimeoutWithinBudget, AssertTrue",
        "catalog.client.retry.max-attempts=0, maxAttempts, Min",
        "catalog.client.retry.max-attempts=6, maxAttempts, Max",
        "catalog.client.retry.enabled=true, retryPolicyConsistent, AssertTrue"
    })
    @ParameterizedTest
    void rejectsConstraintViolations(
            String override, String field, String code) {
        validRunner()
            .withPropertyValues(override)
            .run(context -> {
                assertThat(context).hasFailed();
                assertValidationError(
                    context.getStartupFailure(), field, code);
            });
    }

    @CsvSource({
        "100ms, 1",
        "30s, 100"
    })
    @ParameterizedTest
    void acceptsInclusiveBoundaries(String timeout, int maxInFlight) {
        validRunner()
            .withPropertyValues(
                "catalog.client.connect-timeout=" + timeout,
                "catalog.client.max-in-flight=" + maxInFlight)
            .run(context -> {
                assertThat(context).hasNotFailed();

                var properties =
                    context.getBean(CatalogClientProperties.class);

                assertThat(properties.connectTimeout())
                    .isEqualTo(Duration.parse(
                        timeout.equals("100ms") ? "PT0.1S" : "PT30S"));
                assertThat(properties.maxInFlight())
                    .isEqualTo(maxInFlight);
            });
    }

    @Test
    void rejectsUnknownKeyInsideThePrefix() {
        validRunner()
            .withPropertyValues("catalog.client.connect-timeot=750ms")
            .run(context -> {
                assertThat(context).hasFailed();

                var failure = findCause(
                    context.getStartupFailure(),
                    UnboundConfigurationPropertiesException.class);

                assertThat(failure.getUnboundProperties())
                    .extracting(property ->
                        property.getName().toString())
                    .contains("catalog.client.connect-timeot");
            });
    }

    private static void assertValidationError(
            Throwable failure, String leafField, String code) {
        var validation = findCause(
            failure, BindValidationException.class);

        List<FieldError> errors = validation.getValidationErrors()
            .getAllErrors()
            .stream()
            .filter(FieldError.class::isInstance)
            .map(FieldError.class::cast)
            .toList();

        assertThat(errors).anySatisfy(error -> {
            assertThat(error.getField()).matches(
                "(?:.*\\.)?" + Pattern.quote(leafField));
            assertThat(error.getCode()).isEqualTo(code);
        });
    }

    private static <T extends Throwable> T findCause(
            Throwable failure, Class<T> expectedType) {
        for (Throwable current = failure;
                current != null;
                current = current.getCause()) {
            if (expectedType.isInstance(current)) {
                return expectedType.cast(current);
            }
        }

        throw new AssertionError(
            "Missing failure type: " + expectedType.getName(),
            failure);
    }
}
~~~

In the boundary test, the two expected values are written independently in ISO-8601 form to verify the conversion results from `100ms` and `30s`. This tests the unit and allowed-boundary contract.

## 4. Reading the Meaning of Assertions Correctly

### 4.1. Success Cases Must Inspect the Resulting Object

`hasNotFailed()` only proves the context did not fail. If the configuration bean is not registered, an empty context can still start up without failing.

Therefore, the first test also verifies:

- There is a single configuration bean.
- The service ID string is preserved accurately.
- `750ms` becomes a `Duration` with the exact expected value.
- Numbers and booleans are bound.
- The nested retry object holds the expected data.

The defaults test intentionally supplies only the required property. If a fixture always supplies every key, the test will not catch removed or altered default values.

### 4.2. Failure Tests Must Pinpoint the Target Cause

A test with only `hasFailed()` can pass due to a missing class, missing bean, or unintended initialization error. Each negative test above starts from a valid input, mutates one part, and looks for the exact failure type.

| Input | Failure Type to Identify |
| --- | --- |
| `connect-timeout=abc` | Binding/type conversion |
| `connect-timeout=31s` | Converts cleanly, but violates validation |
| Missing `service-id` | Required-field validation |
| `retry.max-attempts=0` | Nested-object validation |
| Retry enabled while keeping default 1 attempt | Cross-field relationship validation |
| Key `connect-timeot` | Unbound property when strict mode is enabled |

Spring Boot's `BindException` lives in `org.springframework.boot.context.properties.bind`; do not confuse it with similarly named exceptions in other packages. It may appear in the cause chain of a bean creation failure. [BindException API](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/context/properties/bind/BindException.html) provides the property name and binding target details to aid diagnosis.

Validation has its own exception type, [BindValidationException](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/context/properties/bind/validation/BindValidationException.html). The example checks the error code rather than matching the entire English message, since messages can change across locales or versions.

The helper accepts either the leaf field name or a path ending in that name. In the current fixture, leaf names do not collide across branches; in a larger model with multiple `maxAttempts` fields, add prefix and full-path checks so assertions do not match the wrong field.

### 4.3. Do Not Turn Validation into Network Calls

A rule like “retry count must be valid” is a local check determinable from configuration data. “Does the Service have Ready endpoints?” or “Does the target system accept the Secret?” are external observations.

Do not call the Kubernetes API, a database, or a downstream service from an `@AssertTrue` getter. Doing so couples binding tests to the network and makes configuration errors hard to distinguish from infrastructure failures.

## 5. Testing the Exact ConfigMap YAML Payload

Suppose the manifest uses embedded configuration:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-config
  namespace: spring-cloud-lab
data:
  application.yaml: |-
    catalog:
      client:
        service-id: catalog
        connect-timeout: 750ms
        max-in-flight: 8
        retry:
          enabled: true
          max-attempts: 3
~~~

There are two YAML layers:

1. The Kubernetes resource YAML, containing `apiVersion`, `kind`, `metadata`, `data`.
2. The application YAML string inside `data["application.yaml"]`.

Spring's binder does not automatically extract application configuration from `data.application.yaml` if you feed the whole manifest into a standard YAML loader. The binding test must receive the actual payload or the exact property set produced by the loading mechanism.

To add a payload test to `CatalogClientPropertiesTest`, add these imports:

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;

import org.springframework.boot.env.YamlPropertySourceLoader;
import org.springframework.core.io.ByteArrayResource;
~~~

Then add the method:

~~~java
@Test
void bindsRepresentativeConfigMapPayload() throws IOException {
    String yaml = """
        catalog:
          client:
            service-id: catalog
            connect-timeout: 750ms
            max-in-flight: 8
            retry:
              enabled: true
              max-attempts: 3
        """;

    var resource = new ByteArrayResource(
        yaml.getBytes(StandardCharsets.UTF_8));

    var sources = new YamlPropertySourceLoader()
        .load("configmap-payload", resource);

    assertThat(sources).hasSize(1);

    runner
        .withInitializer(context -> {
            var propertySources =
                context.getEnvironment().getPropertySources();

            sources.forEach(propertySources::addLast);
        })
        .run(context -> {
            assertThat(context).hasNotFailed();

            var properties =
                context.getBean(CatalogClientProperties.class);

            assertThat(properties.serviceId()).isEqualTo("catalog");
            assertThat(properties.connectTimeout())
                .isEqualTo(Duration.ofMillis(750));
            assertThat(properties.maxInFlight()).isEqualTo(8);
            assertThat(properties.retry().enabled()).isTrue();
            assertThat(properties.retry().maxAttempts()).isEqualTo(3);
        });
}
~~~

Use `runner` instead of `validRunner()` here so `service-id` must come from the payload. If the test always re-supplies the same key via test properties, a YAML payload missing that key can be masked by the fixture.

[YamlPropertySourceLoader](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/env/YamlPropertySourceLoader.html) loads YAML into one or more property sources. The example intentionally uses a single document. Manually adding sources does not execute all Config Data rules for profiles, imports, or activation.

This test proves the representative payload parses, binds, and validates properly inside the constructed context. It does not yet prove:

- The ConfigMap actually exists in the namespace.
- The application selects the right ConfigMap name and content key.
- The ServiceAccount has been granted required permissions.
- Spring Cloud Kubernetes loaded that source at startup.
- Mounted files or a configuration change have been observed at runtime.

When moving from examples to a real project, obtain the payload from rendered output or a representative fixture managed alongside the deployment source. If you copy a “clean” config into tests while release manifests use another version, tests stay green while the release can break.

## 6. Testing Environment Variable Names and Precedence

### 6.1. Simulating the Right Property Source Type

For the prefix in the example, the corresponding canonical environment variable names are:

| Property | Environment Variable Name |
| --- | --- |
| `catalog.client.service-id` | `CATALOG_CLIENT_SERVICEID` |
| `catalog.client.connect-timeout` | `CATALOG_CLIENT_CONNECTTIMEOUT` |
| `catalog.client.max-in-flight` | `CATALOG_CLIENT_MAXINFLIGHT` |
| `catalog.client.retry.max-attempts` | `CATALOG_CLIENT_RETRY_MAXATTEMPTS` |

The canonical rule turns dots into underscores, drops hyphens, and converts to uppercase. Do not simply assume every hyphen in a key becomes an underscore.

To test the environment variable mapping path, use `SystemEnvironmentPropertySource` with an appropriately recognized name. An arbitrary `MapPropertySource` with uppercase keys does not faithfully represent the OS environment.

Add imports to the test class:

~~~java
import java.util.Map;

import org.springframework.core.env.MapPropertySource;
import org.springframework.core.env.SystemEnvironmentPropertySource;
~~~

Add the test:

~~~java
@Test
void environmentFixtureOverridesLowerPriorityFixture() {
    Map<String, Object> configMapValues = Map.of(
        "catalog.client.service-id", "from-configmap",
        "catalog.client.connect-timeout", "2s",
        "catalog.client.max-in-flight", "20"
    );

    Map<String, Object> environmentValues = Map.of(
        "CATALOG_CLIENT_SERVICEID", "from-env",
        "CATALOG_CLIENT_CONNECTTIMEOUT", "750ms",
        "CATALOG_CLIENT_MAXINFLIGHT", "8"
    );

    runner
        .withInitializer(context -> {
            var sources =
                context.getEnvironment().getPropertySources();

            sources.addLast(new MapPropertySource(
                "configMapFixture", configMapValues));

            sources.addFirst(new SystemEnvironmentPropertySource(
                "fixture-systemEnvironment", environmentValues));
        })
        .run(context -> {
            assertThat(context).hasNotFailed();

            var properties =
                context.getBean(CatalogClientProperties.class);

            assertThat(properties.serviceId()).isEqualTo("from-env");
            assertThat(properties.connectTimeout())
                .isEqualTo(Duration.ofMillis(750));
            assertThat(properties.maxInFlight()).isEqualTo(8);
        });
}
~~~

A source name ending in `-systemEnvironment` matches Spring Boot's detection mechanism. The example tests both environment variable naming and binding results when that source is placed ahead of a lower-priority source.

### 6.2. Understanding the Limits of Test-Constructed Ordering

In the method above, the test itself calls `addFirst` and `addLast`. The result proves the binder respects the constructed order; it does not prove Spring Cloud Kubernetes inserts its property source in the exact same position in the real application.

When you need to test the Config Data path, profiles, or `spring.config.import`, use a separate test that loads configuration via that mechanism. [ConfigDataApplicationContextInitializer](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/test/context/ConfigDataApplicationContextInitializer.html) is a utility for loading Config Data in a test context.

When extending tests in this direction:

1. Specify fixture sources and profiles explicitly.
2. Avoid accidentally loading production configuration from the classpath or working directory.
3. Clearly decide whether you are actually loading `kubernetes:` or replacing that source with test data.
4. If loading via the Kubernetes API, prepare a test API and matching identity rather than relying on a personal kubeconfig.
5. Assert values on the resulting bean, not merely whether a value exists in `Environment`.

Spring Cloud Kubernetes source precedence depends on the integration path and version. Do not assume “Secret always beats ConfigMap”, or that every remote source beats environment variables. Check [Spring Cloud Kubernetes — Property source precedence](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config.html#_property_source_precedence) for the mechanism in use.

A common mistake is setting valid values with `withPropertyValues` for every key and expecting the test to catch a real ConfigMap with a bad key. Test properties can alter effective values. Only supply through test properties the inputs that the scenario genuinely intends to simulate.

## 7. Designing Validation Around Business Data

### 7.1. Distinguishing Missing, Empty, and Malformed

The three situations below need clear expectations:

~~~text
Missing catalog.client.service-id
catalog.client.service-id=
catalog.client.service-id=   
~~~

With `@NotBlank` in the example, all three are rejected. For another property, the outcome also depends on the Java type, converter, defaults, and constraints.

A primitive `int` can hold `0` if defaults are not designed carefully; an `Integer` can hold `null`. Therefore, choose data types and constraints according to the contract instead of assuming “missing key” is always equivalent to “invalid value”.

For `Duration`, test at least:

- Intended units, such as `750ms` or `2s`.
- Values at both boundaries.
- Values outside the boundaries.
- Unconvertible strings.
- Behavior when the key is absent or empty if operators could create that situation.

If the system accepts unitless numbers, explicitly document and test the default unit or use `@DurationUnit` as designed. Avoid letting operators and code interpret the same number in two different units.

### 7.2. Testing Multi-Field Relationships

A single `@Min(1)` constraint cannot fully express “if retry is enabled, at least two attempts are required”. Tests can cover these cases:

| `enabled` | `max-attempts` | Contract Outcome |
| --- | --- | --- |
| `false` | `1` | Valid |
| `true` | `1` | Invalid |
| `true` | `2` | Valid |
| `true` | `6` | Invalid |

In a larger model, you can write a class-level constraint and a dedicated `ConstraintValidator` to attach errors to the right location. In that case, include local tests for complex rules and some context tests to confirm the rule actually participates in the configuration pipeline.

Do not only unit-test the validation function and skip the bean startup path. A working function that the framework never invokes still leaves the application unprotected at startup.

### 7.3. Using Strict Key Mode Intentionally

A mistyped key can leave the application running with an unintended default value:

~~~properties
catalog.client.connect-timeot=750ms
~~~

The unknown-key test in the example catches this because the prefix is configured in strict mode. If the project allows ignoring unknown keys for compatibility, update the test expectation and document that choice; do not let tests and operational contracts contradict one another.

For complex configuration lists or maps, add tests for index formatting, dotted keys, and override behavior across sources. Only add cases that the application's model genuinely supports, rather than re-testing every capability of the framework.

## 8. Applying This to Secrets Without Leaking Secrets in Test Output

Binding data loaded from a Secret still needs checks for types, key names, and constraints. However, storing data in a Secret does not automatically mask values across every assertion, exception, or log.

Guidelines for fixtures:

- Only use dummy values meant for tests; never copy real tokens or passwords.
- Assert failures by exception type, constraint code, and property path whenever possible.
- Do not print entire property sources or credential-holding beans for diagnostics.
- Check how the assertion framework displays failing values too.

Java records auto-generate `toString()` from their components. The record in this lesson only holds non-sensitive data. If you add credentials to a record or JavaBean, design appropriate masking; overriding `toString()` alone still does not eliminate every way a rejected value can appear in binding error reports.

When a Secret uses `data`, the Kubernetes manifest encodes values in base64. That is the Kubernetes resource representation layer. Binder tests after source loading must receive the application-ready value, rather than arbitrarily passing base64 strings and expecting the binder to decode every `String` field.

Situations to test separately:

| Situation | What to Verify |
| --- | --- |
| Secret missing a required key | Configuration contract rejects missing data |
| Wrong property name after mapping step | Bean receives the right key or clearly reports it missing |
| User/ServiceAccount lacks permission | API loading path reports error per policy |
| Well-formed credential rejected by target system | Integration test with target system or suitable substitute |

Local validation should not attempt to authenticate against the target system. That mixes configuration data errors with external network or policy failures.

## 9. Valid Startup Does Not Guarantee Safe Refresh

The `ApplicationContextRunner` tests above create a fresh context for each scenario. They test binding and validation during bean creation. They do not simulate an already-serving context receiving new configuration.

With Configuration Watcher, add integration tests for the update path:

~~~text
Valid configuration version A
    -> application is actively using A
    -> source changes to B
    -> watcher detects and notifies
    -> application refresh/rebind mechanism processes it
    -> observe actual configuration and behavior of each instance
~~~

Questions that must be answered for both valid B and invalid B:

1. Does the change event reach the right application?
2. Which beans or components can be updated under the active strategy?
3. Does validation run along that update path?
4. If updating fails, does the application keep using A, report an error, or require a restart?
5. Has one instance updated while another replica still holds the old version?
6. Do HTTP clients, pools, or caches consuming the configuration update accordingly?

Do not assume a constructor-bound record in this lesson can be mutated in place during a refresh. The update strategy must match immutability, bean scope, and how consuming components are constructed.

Also do not treat Bean Validation throwing an error as proof that the system transactionally rolls back configuration. If you must guarantee keeping the last valid version, design that mechanism explicitly and test post-rejection state.

Watcher notification and refresh mechanisms are described in [Spring Cloud Kubernetes — Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html). Only include the watcher in tests when the application requires dynamic updates; applications loading configuration at startup can rely on rollouts with versioned configuration.

## 10. Connecting Config Tests to DiscoveryClient, LoadBalancer, and Pod Health

A `service-id=catalog` property passing `@NotBlank` only proves it contains text. Proving DiscoveryClient finds the service requires testing the right namespace, discovery source, and access permissions.

Similarly:

| Binding Test Result | Next Thing to Verify If Used by the Application |
| --- | --- |
| Valid service ID | DiscoveryClient finds the right instance set |
| Timeout is a valid `Duration` | HTTP client actually receives and applies that timeout |
| Retry count is within range | Call-path retry mechanism enforces the policy |
| Load-balancing mode is valid type | Client uses the expected call path and backends |
| Bean initializes cleanly | Readiness and business probes reflect actual serving capability |
| New config binds cleanly | Which consumers and replicas applied which version |

Do not use `UP` health status as a substitute for configuration bean assertions. Conversely, do not conclude that successful binding alone is enough for a Pod to be Ready or for every downstream service to be reachable.

Test layers can be organized as:

- **Configuration contract tests:** small context like in this lesson, run on every relevant change.
- **Component tests:** verify client-building code passes values from the configuration bean accurately.
- **Source integration tests:** verify Config Data, Spring Cloud Kubernetes, source names, and RBAC.
- **Deployment tests:** verify startup, readiness, updates, and failures on Pods in an appropriate environment.

Each layer adds a distinct kind of evidence. There is no need to turn contract tests into a full Kubernetes deployment.

## 11. Diagnosing Unexpected Test Results

| Symptom | Cause to Inspect |
| --- | --- |
| Invalid values still do not fail the context | Bean not registered, missing `@Validated`, missing validation provider, or constraint not applied properly |
| Default test fails because retry is `null` | Nested object instantiation and `@DefaultValue` |
| Negative test passes due to an unrelated error | Assertion only checks `hasFailed()`, without checking the failure type |
| YAML test passes even when payload misses a key | Another fixture re-supplied the same key |
| Uppercase variables do not bind properly | Property source type/name and environment variable naming rules |
| Test passes locally but fails in CI | External source, profile, dependency, or version not pinned clearly |
| Small context test unexpectedly calls API server | Extra Config Data/import or out-of-scope configuration loaded |
| Exception exposes sensitive values | Fixture used real secrets or logs/assertions printed too much data |
| Startup test passes while refresh fails | The two tests exercise two different lifecycles |
| Binding succeeds yet client behavior stays unchanged | Consumer still holds previously created values or objects |

When changing the configuration model, update fixtures and assertions to match the new contract. If converting a `@ConfigurationProperties` record into a JavaBean or changing the refresh path, re-check assumptions around defaults and bean lifecycles.

## 12. Exercise and Completion Criteria

Implement this in a sample project matching your chosen version set:

1. Add the configuration model and register the bean per the example.
2. Create a small context test; confirm valid-data and defaults tests assert exact bean values.
3. Add cases for missing, blank, wrong type, and out-of-range values.
4. Test nested errors, retry consistency rules, and mistyped keys.
5. Parse a representative YAML payload and bind it using the application's actual configuration class.
6. Simulate environment variables with the proper property source type and verify override behavior.
7. Document what these tests do not prove yet: Kubernetes source loading, RBAC, downstream calls, and refresh.
8. If the application uses dynamic updates, design a separate test for invalid updated configuration and the effective state after rejection.

A test suite meets its goal when configuration bugs can be caught from deterministic inputs, tests pinpoint the cause category, and assertions prove the configuration object receives the right data. Evidence for Kubernetes sources and runtime behavior belongs in the corresponding integration layer.

# ConfigurationProperties and Typed Configuration Mapping

A Spring application typically receives configuration from multiple sources: `application.yml`, `application.properties`, environment variables, command-line arguments, profile-specific configurations, or external configuration sources. As the number of options grows, reading each value individually with `@Value` scatters configuration across many classes and makes consistency hard to verify.

Spring Boot provides `@ConfigurationProperties` to group keys sharing a common prefix into a typed Java object. Instead of reading isolated strings, the application describes the configuration structure using a class or record; Spring Boot's `Binder` maps property sources into the object, converts types, and can combine this with validation before the bean is used.

This is a declarative programming style: the configuration class describes the values the application needs and their expected types; the framework handles locating sources, binding, conversion, and reporting errors. The quality of the model depends on key names, types, defaults, ranges, validation, and precedence rules across sources.

## 1. Why Group Configuration with ConfigurationProperties?

Suppose a service calling a payment system needs a URL, timeouts, retry count, and pool settings:

```yaml
payment:
  gateway:
    base-url: https://payments.example.internal
    connect-timeout: 2s
    read-timeout: 5s
    max-retries: 3
    pool:
      max-connections: 20
      pending-acquire-timeout: 500ms
```

If each class reads individual keys with `@Value`, property names and conversion logic can end up scattered everywhere. A key rename must be searched for and updated in many places. It is also difficult to validate relationships between fields, such as `max-retries` being non-negative or the URL having a valid scheme.

With `@ConfigurationProperties`, we group them into a single model:

```java
@ConfigurationProperties(prefix = "payment.gateway")
public record PaymentGatewayProperties(
    URI baseUrl,
    Duration connectTimeout,
    Duration readTimeout,
    int maxRetries,
    Pool pool
) {
    public record Pool(
        int maxConnections,
        Duration pendingAcquireTimeout
    ) {}
}
```

Consuming components receive an already-bound object:

```java
@Service
public class PaymentGatewayClient {
    private final PaymentGatewayProperties properties;

    public PaymentGatewayClient(PaymentGatewayProperties properties) {
        this.properties = properties;
    }
}
```

The client class does not have to look up property names or parse strings itself. It depends on a typed Java contract that can be verified and tested independently.

## 2. Prefix and Key Mapping Rules

`@ConfigurationProperties` specifies a prefix to group related keys:

```java
@ConfigurationProperties(prefix = "payment.gateway")
public class PaymentGatewayProperties {
    private String baseUrl;
    private int maxRetries;
    // getters and setters
}
```

Properties under `payment.gateway` are bound to the corresponding fields. Spring Boot supports *relaxed binding*: multiple equivalent key spellings can map to the same Java property.

For example, the `maxRetries` property can be represented in YAML in canonical kebab-case:

```yaml
payment:
  gateway:
    max-retries: 3
```

Kebab-case is recommended in configuration files because it is readable, stable, and follows Spring Boot conventions. Avoid creating unnecessary aliases for the same key; canonical names should be documented to prevent fragmented configuration.

### 2.1. Mapping from Environment Variables

The common rule when converting a property to a Spring Boot environment variable name is:

1. Replace hierarchical dots with underscores.
2. Remove dashes.
3. Convert to uppercase.

Examples:

| Property | Environment Variable |
|---|---|
| `payment.gateway.base-url` | `PAYMENT_GATEWAY_BASEURL` |
| `payment.gateway.max-retries` | `PAYMENT_GATEWAY_MAXRETRIES` |
| `server.port` | `SERVER_PORT` |

For lists, element indices are placed between underscores according to Spring Boot's environment variable naming rules, such as `MY_SERVICE_0_NAME` for the first element of `my.service`.

Environment variable names may be case-insensitive on some operating systems, but do not rely on that behavior to create variant names. Standardize canonical property names and environment mappings in deployment manifests.

## 3. Registering a ConfigurationProperties Bean

Declaring `@ConfigurationProperties` defines metadata and binding rules, but the application must still register the configuration class so Spring creates the bean.

### 3.1. EnableConfigurationProperties

You can explicitly register the class to bind from a configuration class:

```java
@Configuration
@EnableConfigurationProperties(PaymentGatewayProperties.class)
public class PaymentConfiguration {
}
```

This suits situations where you want explicit control over which properties classes are brought into the application context.

### 3.2. ConfigurationPropertiesScan

For applications with many properties classes, scanning can be used:

```java
@SpringBootApplication
@ConfigurationPropertiesScan
public class PaymentApplication {
    public static void main(String[] args) {
        SpringApplication.run(PaymentApplication.class, args);
    }
}
```

Spring Boot scans `@ConfigurationProperties` classes within the selected package scope and its subpackages. Specific packages can be targeted using annotation attributes if the project structure requires it.

### 3.3. Registering as a Component

A properties class can also be registered as a component in some application layouts:

```java
@Component
@ConfigurationProperties(prefix = "payment.gateway")
public class PaymentGatewayProperties {
    // fields, getters and setters
}
```

Do not simultaneously use multiple registration mechanisms for the same class. Choose one consistent approach to avoid duplicate beans or hard-to-trace configuration. With centralized configuration, `@EnableConfigurationProperties` or `@ConfigurationPropertiesScan` usually makes intent clearer.

Note: constructor binding requires Spring Boot to instantiate the properties object using its binding mechanism. Therefore, a class using constructor binding should not be registered with `@Component` or an ordinary `@Bean` method; use `@EnableConfigurationProperties` or `@ConfigurationPropertiesScan`. Component registration fits mutable JavaBean binding.

## 4. JavaBean Binding vs. Constructor Binding

Spring Boot supports different binding styles depending on the properties class design.

### 4.1. Mutable JavaBean with Setters

The traditional style uses a no-arg constructor, fields, and setters:

```java
@ConfigurationProperties(prefix = "payment.gateway")
public class PaymentGatewayProperties {
    private URI baseUrl;
    private int maxRetries = 3;

    public URI getBaseUrl() {
        return baseUrl;
    }

    public void setBaseUrl(URI baseUrl) {
        this.baseUrl = baseUrl;
    }

    public int getMaxRetries() {
        return maxRetries;
    }

    public void setMaxRetries(int maxRetries) {
        this.maxRetries = maxRetries;
    }
}
```

The `Binder` creates an instance and assigns properties via setters or the corresponding binding mechanism. This style is familiar from JavaBeans and convenient for property-by-property binding, though the object can exist in a partially populated state during initialization.

### 4.2. Immutable Configuration with Records

With Java records and modern Spring Boot, constructor binding can be used:

```java
@ConfigurationProperties(prefix = "payment.gateway")
public record PaymentGatewayProperties(
    URI baseUrl,
    Duration connectTimeout,
    int maxRetries
) {}
```

A record makes the list of configuration values clear and provides an immutable object after creation. For a record with only a canonical constructor, Spring Boot 3 automatically detects constructor binding; `@ConstructorBinding` is generally not needed in normal cases.

If a class has multiple constructors, specify which constructor is used for binding according to the rules of the Spring Boot version in use. The `@ConstructorBinding` annotation and its package have changed across major versions; check the exact version's documentation before applying it.

### 4.3. Which One to Choose?

| Criterion | JavaBean/setter | Constructor/record |
|---|---|---|
| Instantiation | Create object then assign properties | Bind through constructor |
| Immutability | Usually mutable | Naturally suited for immutability |
| Optional fields | Can retain field initializer values | Needs defaults or suitable representation |
| Validation | Can be checked after binding | Can be checked via validation and constructor |
| Best suited for | JavaBean compatibility, setter-based mutation | Stable configuration wanting a complete object after bind |

For application configuration typically read only at startup, an immutable record is easy to reason about. If dynamic updates are needed, still create and validate a new configuration object and swap it atomically instead of mutating individual fields while other components might observe a half-updated state.

## 5. Mapping Nested Objects

Hierarchical keys can be mapped into nested objects:

```yaml
payment:
  gateway:
    base-url: https://payments.example.internal
    retry:
      max-attempts: 4
      backoff: 250ms
```

```java
@ConfigurationProperties(prefix = "payment.gateway")
public record PaymentGatewayProperties(
    URI baseUrl,
    Retry retry
) {
    public record Retry(
        int maxAttempts,
        Duration backoff
    ) {}
}
```

`retry.max-attempts` binds into `Retry.maxAttempts`, and `retry.backoff` converts to `Duration`. Nested objects make the Java structure mirror the configuration namespace and group options that share a responsibility.

### 5.1. Nested Validation Requires Cascading

When using Bean Validation on nested objects, enable cascade validation with `@Valid` on the nested property:

```java
@ConfigurationProperties(prefix = "payment.gateway")
@Validated
public record PaymentGatewayProperties(
    @NotNull URI baseUrl,
    @Valid Retry retry
) {
    public record Retry(
        @Min(1) int maxAttempts,
        @NotNull Duration backoff
    ) {}
}
```

Without `@Valid`, the validator may inspect the `retry` property itself without descending into constraints on inner fields as expected. If `retry` is required, also add `@NotNull` on the property itself.

### 5.2. Metadata Annotation for Nested Objects

`@NestedConfigurationProperty` can be used to help the configuration metadata processor recognize a property as a nested configuration group in certain Java structures. This annotation primarily supports metadata/documentation; it is not a universal requirement for `Binder` to bind nested objects.

## 6. Mapping `List`, `Set`, and `Map`

Spring Boot can bind collections from YAML or properties.

### 6.1. `List`

```yaml
payment:
  gateway:
    endpoints:
      - https://primary.example.internal
      - https://backup.example.internal
```

```java
@ConfigurationProperties(prefix = "payment.gateway")
public record PaymentGatewayProperties(List<URI> endpoints) {}
```

A `List` preserves element order. When a profile or higher-precedence property source supplies a list value, Spring Boot generally replaces the entire list rather than merging elements across sources. Thus, a profile declaring only the first endpoint can wipe out the remaining default endpoints.

### 6.2. `Map`

```yaml
payment:
  gateway:
    providers:
      bank-a:
        base-url: https://a.example.internal
        enabled: true
      bank-b:
        base-url: https://b.example.internal
        enabled: false
```

```java
@ConfigurationProperties(prefix = "payment.gateway")
public record PaymentGatewayProperties(Map<String, Provider> providers) {
    public record Provider(URI baseUrl, boolean enabled) {}
}
```

A `Map` fits when subkeys are dynamic identifiers such as provider names, regions, or tenant IDs. When multiple property sources are combined, maps are generally merged by key; nested values can be overridden according to precedence. Test the actual merge result, especially when the map holds complex objects.

### 6.3. `List` and `Map` Do Not Have the Same Merge Semantics

Do not assume all collections merge identically. The typical Spring Boot external configuration rules are:

- A `List` in a higher-precedence source replaces a `List` in a lower-precedence source.
- A `Map` can combine entries by key, with values in higher-precedence sources overriding matching entries.

If business logic requires appending lists, build an explicit configuration mechanism or merge step and test it; do not rely on an implicit merge that does not match the desired contract.

## 7. Type Conversion: `Duration`, `DataSize`, `URI`, and `Enum`

A major benefit of `@ConfigurationProperties` is that `Binder` can convert property strings into appropriate Java types.

```yaml
service:
  connect-timeout: 1500ms
  cache-ttl: 10m
  max-payload: 8MB
  endpoint: https://api.example.internal/v1
  mode: READ_ONLY
```

```java
@ConfigurationProperties(prefix = "service")
public record ServiceProperties(
    Duration connectTimeout,
    Duration cacheTtl,
    DataSize maxPayload,
    URI endpoint,
    Mode mode
) {
    public enum Mode { READ_ONLY, READ_WRITE }
}
```

Types like `Duration`, `DataSize`, `URI`, and enums express semantic meaning instead of storing everything as `String`. Malformed or unconvertible values cause binding failures.

### 7.1. `Duration` Units

`Duration` supports suffixes such as `ns`, `us`, `ms`, `s`, `m`, `h`, and `d`. Without a suffix, the default rule is milliseconds unless the property is configured with another default unit via `@DurationUnit`.

```java
@ConfigurationProperties(prefix = "service")
public record ServiceProperties(
    @DurationUnit(ChronoUnit.SECONDS)
    Duration timeout
) {}
```

```yaml
service:
  timeout: 5
```

In this example, the number `5` is interpreted as seconds thanks to the annotation. Even so, writing `5s` in the file is usually easier to read and less error-prone.

### 7.2. `DataSize` Units

`DataSize` supports units such as `B`, `KB`, `MB`, `GB`, and corresponding binary units according to parser rules. Without a suffix, the default is bytes; a default unit can be declared with `@DataSizeUnit`.

Consistently use explicit unit suffixes in configuration files, such as `8MB`, to avoid confusing bytes with megabytes or binary units.

### 7.3. Enums and Unsupported Values

Enums restrict options to a finite set. If configuration specifies `mode: READ_ONLY` while the Java enum lacks that value, binding fails. This is usually beneficial: the application catches incompatible configuration at startup rather than silently choosing a different behavior.

Do not automatically map arbitrary unknown values to a default enum if doing so could alter permissions, write modes, or security policies.

## 8. Default Values and Missing Keys

A property absent from property sources can receive a default value depending on how the properties class is designed. Distinguish "not provided" from "provided as empty or null" according to the schema and `Binder` rules.

With JavaBeans, initial field values can be set:

```java
@ConfigurationProperties(prefix = "service")
public class ServiceProperties {
    private int maxRetries = 3;
    private Duration timeout = Duration.ofSeconds(5);

    // getters and setters
}
```

If no property overrides it, the initial value can be preserved. Verify behavior for the specific binding style and configuration, especially for nested objects or collections.

With constructor binding, Spring Boot supports `@DefaultValue` on constructor parameters in modern versions:

```java
@ConfigurationProperties(prefix = "service")
public record ServiceProperties(
    @DefaultValue("3") int maxRetries,
    @DefaultValue("5s") Duration timeout
) {}
```

`@DefaultValue` and constructor binding differ across Spring Boot versions. If a project uses an older version, check the corresponding API or apply defaults in a constructor/record compact constructor.

### 8.1. Defaults Must Have Operational Meaning

A default of `max-retries = 3` can amplify external service calls; a default of `timeout = 0` may be interpreted as unlimited or immediate expiration depending on the API. Do not choose defaults merely for binding convenience.

Every default needs a rationale: resource limits, acceptable latency, safe behavior when configuration is missing, and the impact of changing it in future versions.

## 9. Validation with Jakarta Bean Validation

Binding only guarantees that values can be converted to Java types. It does not automatically guarantee that every value is valid from a business/operational standpoint. For example, `maxRetries = -5` is a valid integer by type, yet may be meaningless.

You can combine `@Validated` with Jakarta Bean Validation constraints:

```java
@ConfigurationProperties(prefix = "payment.gateway")
@Validated
public record PaymentGatewayProperties(
    @NotNull URI baseUrl,
    @NotNull Duration connectTimeout,
    @Min(0) @Max(10) int maxRetries
) {}
```

For validation to run, the application must have a Bean Validation implementation on the classpath, typically supplied through an appropriate validation starter. When binding or validation fails, Spring Boot normally fails context initialization so the application does not run with invalid configuration.

### 9.1. Domain Value Checks

Common constraints:

| Annotation | Example Condition |
|---|---|
| `@NotNull` | Value is not null |
| `@NotBlank` | String has at least one non-whitespace character |
| `@NotEmpty` | String/collection is not empty |
| `@Min` / `@Max` | Integer bounds |
| `@Positive` / `@PositiveOrZero` | Positive or non-negative number |
| `@Size` | Length or element count within range |
| `@Pattern` | String matches regular expression |

Choose constraints that match the data type. For instance, `@NotBlank` is for strings; for `Duration`, use `@NotNull` plus a custom constraint or constructor check to ensure a positive duration.

### 9.2. Cross-Field Validation

Some rules involve multiple properties:

- `min-connections <= max-connections`.
- `connect-timeout < read-timeout`.
- If `tls.enabled = true`, certificate and key must be configured.

These can be checked via class-level custom constraints, a dedicated validator, or a record compact constructor. Place rules close to the configuration model and return messages containing the property path or name so operators know how to fix them.

Example using a compact constructor:

```java
@ConfigurationProperties(prefix = "payment.gateway")
public record PaymentGatewayProperties(
    int minConnections,
    int maxConnections
) {
    public PaymentGatewayProperties {
        if (minConnections < 0 || maxConnections < 1
                || minConnections > maxConnections) {
            throw new IllegalArgumentException(
                "expected 0 <= minConnections <= maxConnections"
            );
        }
    }
}
```

## 10. Handling Unknown Keys and Binding Failures

By default, `@ConfigurationProperties` typically ignores unknown properties (`ignoreUnknownFields = true`). This supports compatibility in some situations, but can hide typos.

For tightly managed configuration groups, you can require rejecting unknown keys:

```java
@ConfigurationProperties(
    prefix = "payment.gateway",
    ignoreUnknownFields = false
)
public record PaymentGatewayProperties(
    URI baseUrl,
    int maxRetries
) {}
```

With this setting, a key like `max-retrys` can fail binding instead of being silently ignored. The `ignoreInvalidFields` option has a different meaning: it governs handling values that fail to bind; do not enable ignoring type errors if configuration affects correctness or security.

### 10.1. Common Binding Errors

- Wrong prefix or bean is not registered.
- Typo in key name, such as `max-retrys`.
- Value cannot convert to `Duration`, `DataSize`, `URI`, or enum.
- Missing required property.
- Nested object is uninitialized or lacks required values.
- Validation failed because value is out of bounds.
- Multiple configuration sources override each other unexpectedly.
- Environment variable formatted incorrectly against mapping rules.

Startup binding errors usually include the property path and the reason conversion/validation failed. Avoid logging the entire object if any fields contain passwords, tokens, or sensitive information.

## 11. Precedence Across Configuration Sources

Spring Boot can pull properties from many `PropertySource`s. The effective value depends on source precedence order, not just the YAML file contents.

Common sources include:

- Application defaults.
- `application.yml` or `application.properties`.
- Profile-specific files such as `application-prod.yml`.
- Process/container environment variables.
- Java system properties.
- `SPRING_APPLICATION_JSON`.
- Command-line arguments.
- Properties supplied by tests or integrated configuration sources.

Some sources take higher precedence than others. The complete order varies by version, application type, and integration mechanism; consult the documentation for the exact Spring Boot version rather than memorizing an abbreviated list as an absolute rule.

For example, the default file has:

```yaml
payment:
  gateway:
    max-retries: 3
```

The container has an environment variable:

```text
PAYMENT_GATEWAY_MAXRETRIES=5
```

If the environment property source has higher precedence than the configuration file, the bound value will be `5`. When diagnosing, inspect the effective property and winning source instead of reading only the YAML file.

### 11.1. Profile-Specific Configuration

Values can be set per environment:

```yaml
# application.yml
payment:
  gateway:
    connect-timeout: 2s
    max-retries: 3
```

```yaml
# application-prod.yml
payment:
  gateway:
    connect-timeout: 1s
```

When the `prod` profile is active, profile-specific values can override corresponding properties. For lists, values from a higher-precedence source usually replace the entire list; for maps, entries can be combined by key. Always test the effective configuration for important profiles.

## 12. Configuration from Environment Variables, Command Line, and External Sources

Each deployment environment can supply the same configuration model through different sources:

- Developers use `application-local.yml`.
- Containers receive environment variables.
- Launch commands can pass `--payment.gateway.max-retries=5`.
- Deployment platforms can mount secrets or import external configuration.

The advantage of a typed model is that Java classes do not need to know where values came from. `Binder` resolves property sources and converts types before injecting the properties bean.

Do not pass secrets on the command line if the environment can record process arguments. Passwords, tokens, and private keys should come from a secret manager or controlled secret mount mechanism.

## 13. Secrets and Config Trees

Spring Boot supports importing config-tree configuration in environments such as Kubernetes secret mounts. For example, a directory containing individual files:

```text
/run/secrets/payment/
  api-key
  client-secret
```

The directory can be imported as a configuration source:

```properties
spring.config.import=optional:configtree:/run/secrets/payment/
```

Filenames become property names according to config-tree rules; file contents become values. Verify the exact prefix and mapping against the mounted directory structure.

A properties class can receive secret values as `String` fields, but access should be restricted, `toString()` should not expose secrets, and the entire object should not be logged. For secrets that must rotate while the application runs, there must be a reload or restart mechanism per deployment policy; `@ConfigurationProperties` itself does not guarantee hot reload.

## 14. IDE Metadata and Configuration Documentation

Spring Boot can generate metadata so IDEs suggest key names, types, descriptions, and default values. The `spring-boot-configuration-processor` library reads properties classes and related annotations during build.

With Gradle, the dependency is typically declared in the annotation processor configuration:

```kotlin
dependencies {
    annotationProcessor("org.springframework.boot:spring-boot-configuration-processor")
}
```

With Maven, configure the processor according to the project's build setup. The metadata artifact is typically generated at `META-INF/spring-configuration-metadata.json` in the build output.

Descriptions and examples can be added to fields using `@Description` or appropriate supplementary metadata. Metadata improves the authoring experience, but does not replace runtime validation: accurate IDE suggestions do not guarantee that actual deployments always provide valid values.

## 15. Comparing ConfigurationProperties and `@Value`

`@Value` suits injecting a single standalone value or using a SpEL expression at one specific site. `@ConfigurationProperties` suits having a structured group of settings needing typed binding.

| Criterion | `@Value` | `@ConfigurationProperties` |
|---|---|---|
| Scope | Usually one value at one injection point | A group of properties under a prefix |
| Nested structure | Can access paths individually, but easily scattered | Naturally supports nested objects |
| Types | Conversion service can convert values | Binder supports binding structured objects and collections |
| Validation | Usually needs separate checks or method validation | Can combine `@Validated` and Bean Validation |
| IDE metadata | Limited per injection point | Can generate configuration metadata |
| SpEL | Supports `#{...}` expressions | Does not use SpEL as a normal configuration mechanism |
| Testing | Test the bean holding the value | Can test the properties object and Binder independently |

There is no need to replace every `@Value` in the application. Use `@ConfigurationProperties` when settings form a meaningful group, have multiple related fields, or need an explicit schema and validation.

## 16. Testing Binding and Validation

A properties class should be tested like a data contract. Tests should verify key names, type conversions, defaults, nested objects, collections, and validation failures.

### 16.1. Testing with `ApplicationContextRunner`

`ApplicationContextRunner` is useful for spinning up a lightweight context, registering a properties class, and supplying test properties:

```java
class PaymentGatewayPropertiesTest {
    private final ApplicationContextRunner contextRunner =
        new ApplicationContextRunner()
            .withUserConfiguration(TestConfiguration.class)
            .withPropertyValues(
                "payment.gateway.base-url=https://pay.example.test",
                "payment.gateway.connect-timeout=2s",
                "payment.gateway.max-retries=4"
            );

    @Configuration(proxyBeanMethods = false)
    @EnableConfigurationProperties(PaymentGatewayProperties.class)
    static class TestConfiguration {}

    @Test
    void bindsTypedProperties() {
        contextRunner.run(context -> {
            assertThat(context).hasNotFailed();

            PaymentGatewayProperties properties = context.getBean(
                PaymentGatewayProperties.class
            );
            assertThat(properties.maxRetries()).isEqualTo(4);
            assertThat(properties.connectTimeout())
                .isEqualTo(Duration.ofSeconds(2));
        });
    }
}
```

This is an illustrative example; imports and AssertJ, JUnit, and Spring Boot test setups must match the project version. When `AutoConfigurations` are unnecessary, a minimal runner with only user configuration can be used.

### 16.2. Testing Invalid Values

Write tests for:

- Missing required property.
- Malformed URL or missing scheme per contract.
- Negative or zero `Duration` when disallowed.
- Negative or out-of-range `max-retries`.
- Nonexistent enum value.
- Nested object with an invalid child field.
- Unknown property when `ignoreUnknownFields = false`.
- Two property sources overriding each other.
- Profiles unexpectedly replacing lists or merging maps.

Verifying that the context fails startup in the right cases catches configuration errors before deployment.

### 16.3. Testing `Binder` Directly

If you want to test binding rules independently of the full application context, you can use `Binder` and `ConfigurationPropertySource` in Spring Boot. This is useful for libraries or modules verifying property mapping without starting the whole application.

However, direct `Binder` tests do not test bean registration, profiles, auto-configuration, or the full property source precedence order of the application. Include at least one integration test in a real context for critical configurations.

## 17. Diagnosing When Configuration Does Not Bind as Expected

When a properties bean has null, default, or unexpected values, check in order:

1. Does the class have `@ConfigurationProperties` with the right prefix?
2. Is the bean registered via `@EnableConfigurationProperties`, scanning, or the corresponding mechanism?
3. Does package scanning cover that class?
4. Do key names in files use canonical kebab-case?
5. Do environment variables follow the conversion rules?
6. Which profile is active and was the profile file loaded?
7. Which property source has higher precedence and is overriding the value?
8. Can the data type be converted; do duration and data size use the right units?
9. Are nested objects, lists, or maps structured properly?
10. Did validation fail or is a validation provider missing?
11. Was an unknown key ignored due to `ignoreUnknownFields`?
12. Is there confusion between missing values, defaults, nulls, or a replaced list?

When debugging, inspect the effective property per key and its source if application tooling permits. Avoid printing the whole configuration object if it holds passwords, tokens, or sensitive data.

## 18. Binding Timing and Runtime Configuration Changes

In the typical model, `@ConfigurationProperties` is bound when the application context initializes. The properties bean is injected into services and used throughout the bean's lifecycle.

If a file or environment variable changes after the application is already running, bound objects do not automatically update simply because an external source changed. Some platforms add refresh mechanisms or recreate the context, but that is integration-system behavior and requires understanding lifecycle, proxies, consistency, and thread safety.

If dynamic updates are required:

- Load the new configuration into a separate object.
- Validate the entire configuration before publishing it.
- Replace the effective configuration only after validation succeeds.
- Avoid mutating individual fields while threads may be reading concurrently.
- Identify which components need to be recreated or re-synchronized.
- Test behavior when refresh fails mid-way.

For configuration that changes rarely, restarting/redeploying can be simpler and safer. Do not design hot reload just because a configuration source supports updates.

## 19. Checklist for Designing ConfigurationProperties

1. Are keys sharing a responsibility grouped under a clear prefix?
2. Do property names follow stable kebab-case conventions?
3. Is the properties class registered properly?
4. Should JavaBean binding or immutable constructor/record binding be used?
5. Do nested objects, `List`, and `Map` accurately reflect the business structure?
6. Are list/map merge rules across profiles and property sources understood and tested?
7. Do values use appropriate types such as `Duration`, `DataSize`, `URI`, and enums?
8. Are default units clear; should explicit suffixes be written in YAML?
9. Do defaults have a sound rationale and behave safely when settings are missing?
10. Are `@Validated`, field constraints, and necessary cross-field validations present?
11. Should unknown keys be rejected using `ignoreUnknownFields = false`?
12. Is precedence across files, profiles, environment, system properties, and command line clear?
13. Are secrets supplied from a secure source and kept out of logs?
14. Is configuration metadata generated to assist IDEs and documentation?
15. Are there tests for valid binding, invalid binding, profiles, precedence, nested collections, and context startup?
16. When is configuration bound; is refresh/hot reload truly required?

`@ConfigurationProperties` turns a scattered set of properties into a typed configuration contract. Prefixes define namespaces; classes or records describe structure; `Binder` converts and maps data; validation guards value domains; property-source precedence determines effective values. When these parts are clearly designed and tested, Spring configuration becomes a readable, changeable declarative specification capable of catching mistakes as soon as the application starts.

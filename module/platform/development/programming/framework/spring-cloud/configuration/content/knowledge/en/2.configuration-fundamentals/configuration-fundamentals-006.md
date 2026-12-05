# Validating Configuration Constraints with Bean Validation

Spring Cloud Config distributes configuration to multiple Spring Boot applications by application name, profile, and label. However, successfully fetching a value from Config Server or Git does not guarantee that the value is valid for the application receiving it. A timeout might be zero, a URL might be malformed, a retry count might be negative, or a required property might be left blank.

Bean Validation enables an application to verify these conditions as soon as configuration is bound into Java objects. As a result, configuration errors are caught early during startup or when configuration is reloaded, rather than surfacing later as hard-to-trace connection failures or business logic errors.

## Learning Objectives

After this lesson, you can:

- Explain where Bean Validation sits in the Spring Boot and Spring Cloud Config loading flow.
- Declare `@ConfigurationProperties` combined with `@Validated` and common constraints.
- Validate nested properties using `@Valid`.
- Distinguish type-binding errors from constraint-violation errors.
- Design validation for profile-specific and refreshed configuration.
- Write tests for valid and invalid configuration while preventing secrets from appearing in error logs.

## Where Does Bean Validation Fit in the Configuration Flow?

When an application uses Spring Cloud Config, Config Client retrieves property sources from Config Server. These sources are combined with local configuration, environment variables, and other sources according to Spring Boot's precedence rules. Spring Boot then binds properties sharing a prefix into `@ConfigurationProperties` beans.

Bean Validation checks the bound object against declared constraints. If the data fails to satisfy the rules, creating the configuration bean can fail and the application will not start successfully. This establishes a validation gate directly inside the consuming application.

```mermaid
flowchart TD
    G[Git configuration repository] --> S[Config Server]
    S --> C[Config Client fetches property sources]
    L[Local config, environment variables] --> M[Merge into Environment]
    C --> M
    M --> B[Bind to ConfigurationProperties]
    B --> V[Bean Validation]
    V -->|Valid| A[Application continues startup]
    V -->|Invalid| E[Bean creation fails with error]
```

Config Server is responsible for serving configuration. Bean Validation usually runs on the client side, where the application understands the semantics and limits of each property. Therefore, the same configuration repository can be shared by multiple applications while each application still enforces constraints appropriate to its own configuration contract.

## Preparing Dependencies and Registering Configuration Properties

With Spring Boot, a Jakarta Bean Validation implementation must be on the classpath. In a Maven project using Spring Boot 3, you can add the following starter:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-validation</artifactId>
</dependency>
```

Spring Boot 3 uses the `jakarta.validation` namespace. Older Spring Boot 2 projects typically use the `javax.validation` namespace; do not mix the two namespaces in the same application configuration.

For Spring to manage strongly typed configuration classes, you can enable scanning with `@ConfigurationPropertiesScan`:

```java
@SpringBootApplication
@ConfigurationPropertiesScan
public class OrderServiceApplication {
    public static void main(String[] args) {
        SpringApplication.run(OrderServiceApplication.class, args);
    }
}
```

Another option is registering individual classes with `@EnableConfigurationProperties(GatewayProperties.class)` on a configuration class. Choose a registration approach suited to your project structure to avoid duplicate registration.

## Declaring Constraints on Properties

For example, an order service needs the payment gateway URL, access key, and timeout duration. We group those related settings into a configuration class with the `payment.gateway` prefix:

```java
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@ConfigurationProperties(prefix = "payment.gateway")
@Validated
public class GatewayProperties {

    @NotBlank
    private String baseUrl;

    @NotBlank
    private String apiKey;

    @Min(1)
    @Max(10)
    private int connectTimeoutSeconds = 3;

    // getters and setters
}
```

`@Validated` instructs Spring to perform validation on the configuration bean. Annotations such as `@NotBlank`, `@NotNull`, `@Min`, and `@Max` describe the conditions values must satisfy:

| Constraint | Meaning | Use Case |
|---|---|---|
| `@NotNull` | Value must not be `null` | Required object or value |
| `@NotBlank` | String must be non-`null` and contain at least one non-whitespace character | Names, string URLs, identifiers |
| `@NotEmpty` | String, collection, or array must not be empty | List that must contain elements |
| `@Min` / `@Max` | Numeric value within bounds | Timeout in seconds, worker count, retry count |
| `@Positive` / `@PositiveOrZero` | Numeric value must be positive or non-negative | Sizes, counts, or numeric thresholds |
| `@Size` | Length or size within a range | Strings, lists, sets |
| `@Pattern` | String matches a regular expression | Region codes, naming formats, or patterned values |
| `@Email` | String has a valid email format accepted by the provider | Contact email addresses |

Choose constraints that match the data type and business rules. For example, `@NotBlank` fits required strings, whereas `@NotNull` fits objects. `@NotEmpty` only ensures elements or characters exist, not that a string contains meaningful non-whitespace content.

In the example above, `connectTimeoutSeconds` is a primitive `int`, so Java's default value is `0` if unbound. The `@Min(1)` constraint will reject that value. If you need to distinguish a missing property from an explicit `0`, use the wrapper type `Integer` together with `@NotNull` and `@Min(1)`.

## Validating Nested Properties

Configuration is often hierarchical. For example, the payment gateway might include a retry group with attempt counts and backoff intervals. For constraints inside child objects to be validated, mark the parent property with `@Valid`:

```java
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotNull;

@ConfigurationProperties(prefix = "payment.gateway")
@Validated
public class GatewayProperties {

    // Properties baseUrl, apiKey, and connectTimeoutSeconds as in the previous example

    @NotNull
    @Valid
    private Retry retry = new Retry();

    public static class Retry {
        @Min(0)
        @Max(5)
        private int maxAttempts = 3;

        @NotNull
        private Duration backoff;

        // getters and setters
    }

    // getters and setters
}
```

`@Valid` tells the validator to cascade into the child object. Without `@Valid`, constraints placed on `Retry` may not be evaluated when validating `GatewayProperties`. Combine `@NotNull` with `@Valid` when the nested configuration group itself must be present.

For collections, element-level validation can be used. For example, `List<URI>` can be declared as `List<@NotNull URI>` and annotated with `@NotEmpty` if the list must contain at least one address. When each element is an object with its own constraints, use `List<@Valid EndpointProperties>` or `@Valid` on the collection property depending on declaration style and Jakarta Validation version.

## Profile-Specific Configuration from Config Server

Bound values can come from configuration files in Git served by Config Server. For example:

```yaml
# order-service-prod.yml in the config repository
payment:
  gateway:
    base-url: https://payments.example.com
    api-key: ${PAYMENT_GATEWAY_API_KEY}
    connect-timeout-seconds: 4
    retry:
      max-attempts: 3
      backoff: 250ms
```

In the application, `spring.application.name=order-service` and the `prod` profile allow Config Client to receive the corresponding configuration set. When values are bound into `GatewayProperties`, Bean Validation checks them against the declared constraints.

Different profiles can have different values, yet they must all satisfy the application's configuration contract. For example, `dev` might use a 2-second timeout while `prod` uses 4 seconds; both must fall within 1 to 10 seconds. If a profile forgets to declare a required property, the application can fail at startup unless that value has a valid default or is supplied by another configuration source.

Do not store real API keys, passwords, or tokens in plaintext in Git. The YAML example only declares the URL and non-sensitive parameters; secrets should be injected from environment variables, a secret manager, or an appropriate protection mechanism. You can apply `@NotBlank` to require that the application receives the key from a secure source, but never include the key value in validation messages or logs.

## Constraints for Compound Rules

Built-in annotations handle many single-field conditions. When a rule involves multiple properties—such as `minPoolSize` not exceeding `maxPoolSize`—you can use a custom class-level constraint.

Another simple approach is validating inside the constructor or configuration initialization method:

```java
public PoolProperties(int minPoolSize, int maxPoolSize) {
    if (minPoolSize < 0 || maxPoolSize < 1 || minPoolSize > maxPoolSize) {
        throw new IllegalArgumentException(
            "Pool size must satisfy 0 <= minPoolSize <= maxPoolSize"
        );
    }
    this.minPoolSize = minPoolSize;
    this.maxPoolSize = maxPoolSize;
}
```

For rules that need to be reused or integrated uniformly into Bean Validation, create a class-level constraint annotation, implement `ConstraintValidator`, and apply the annotation to the `@ConfigurationProperties` class. Error messages should name the violated property or rule without containing secret values.

Some data types require semantic checks of their own. `@NotNull` on `URI` only verifies the object exists; it does not ensure the scheme is HTTPS. Similarly, `@NotNull` on `Duration` does not guarantee a positive duration. For such rules, use custom constraints or invariant checks in the constructor, with messages clear to operators.

## Distinguishing Binding Errors from Validation Errors

These two error types often occur close together, but their causes differ:

| Error Type | Example | How to Resolve |
|---|---|---|
| Binding / conversion error | `connect-timeout-seconds: fast` cannot be converted to an integer | Fix the type or format of the value in the configuration source |
| Bean Validation error | `connect-timeout-seconds: 0` converts to a number successfully but violates `@Min(1)` | Adjust the value to satisfy the constraint |
| Missing required property | `base-url` is not provided and has no default value | Supply the value from the appropriate configuration source or profile |
| Compound rule violation | `minPoolSize` is greater than `maxPoolSize` | Adjust the related values to satisfy the invariant |

Binding determines whether the data can be converted into Java types. Bean Validation checks whether the bound object satisfies the defined conditions. Read the root cause and property path in the exception so you fix the right place.

## Testing Valid and Invalid Configuration

Do not only test that the application starts with a single default configuration file. Test boundary values and critical profiles as well. Here is an example of testing binding and validation using `ApplicationContextRunner`:

```java
class GatewayPropertiesTests {

    private final ApplicationContextRunner contextRunner =
        new ApplicationContextRunner()
            .withUserConfiguration(TestConfiguration.class);

    @Test
    void startsWhenConfigurationIsValid() {
        contextRunner
            .withPropertyValues(
                "payment.gateway.base-url=https://payments.example.com",
                "payment.gateway.api-key=test-key",
                "payment.gateway.connect-timeout-seconds=4",
                "payment.gateway.retry.backoff=250ms"
            )
            .run(context -> assertThat(context).hasNotFailed());
    }

    @Test
    void failsWhenTimeoutIsOutsideAllowedRange() {
        contextRunner
            .withPropertyValues(
                "payment.gateway.base-url=https://payments.example.com",
                "payment.gateway.api-key=test-key",
                "payment.gateway.connect-timeout-seconds=0",
                "payment.gateway.retry.backoff=250ms"
            )
            .run(context -> assertThat(context).hasFailed());
    }

    @Configuration(proxyBeanMethods = false)
    @EnableConfigurationProperties(GatewayProperties.class)
    static class TestConfiguration {
    }
}
```

This test snippet assumes `GatewayProperties` has getters/setters, includes the `retry` property as in the nested example above, and has Spring Boot, JUnit, and AssertJ test dependencies declared. The tests supply `retry.backoff` so the nested object also satisfies its `@NotNull` constraint. You can add cases for missing `base-url`, minimum/maximum boundary timeout values, negative `maxAttempts`, or missing nested configuration. For each profile, load the corresponding property set to ensure no profile accidentally violates the contract.

When testing constraints in isolation, you can inject `jakarta.validation.Validator` and call `validator.validate(properties)`. This is useful for custom constraints, though it does not replace integration tests covering Spring Boot's binding from property sources.

## Validation During Configuration Refresh

Spring Cloud Config enables clients to fetch updated configuration. Spring Boot Actuator's refresh endpoint or Spring Cloud Bus can trigger configuration updates across instances. When configuration is bound or rebound, constraints must still be enforced so new values adhere to the contract.

For example, suppose `connect-timeout-seconds` is `4` and gets changed to `0` in Git. Once the client receives the new value, validation must detect the `@Min(1)` violation. The exact outcome of a refresh operation depends on how beans are managed, the Spring Boot/Spring Cloud versions, and the refresh scope. Do not assume every bean updates atomically or that every failed refresh automatically rolls back the entire system to the previous configuration version.

Because refresh can affect instances serving live traffic, your change process should include pre-release checks: review configuration, test with the target profile, roll out to subsets of instances where appropriate, monitor validation errors, and keep a plan to revert to a stable label or commit. If the new configuration is invalid, resolve the error and restore a valid configuration source before continuing the refresh.

## Validation Design Guidelines

- **Validate according to business semantics:** timeouts must be positive, connection counts must not exceed resource limits, and endpoint lists must be non-empty if the application requires them.
- **Choose explicit data types:** use `Duration`, `URI`, `DataSize`, or domain-specific types when they accurately represent intent, and add constraints for rules the type alone cannot enforce.
- **Define defaults intentionally:** defaults help the application operate when an optional property is omitted; do not use defaults to hide a forgotten required property.
- **Verify across all profiles:** `dev`, `test`, `staging`, and `prod` must satisfy the same contract or have explicitly designed separate contracts.
- **Never expose secrets:** error messages must not include tokens, passwords, private keys, or the entire configuration object.
- **Keep validation operable:** write clear messages naming the prefix and offending property; record the profile and configuration version where appropriate to trace changes.
- **Coordinate contract changes:** when adding new constraints, audit existing configuration files and release pipelines to avoid breaking running environments simultaneously.

## Conclusion

Bean Validation adds business-level validity checks on top of configuration bound by Spring Boot into `@ConfigurationProperties`. `@Validated` enables validation, constraints express bounds on individual properties, and `@Valid` enables deep validation of nested configuration groups.

In a system using Spring Cloud Config, Config Server distributes values while each Config Client verifies that those values meet the application's requirements. Combining validation with profile-based testing, Git governance, and controlled refresh workflows catches misconfigurations early, reduces operational failures across services, and keeps configuration changes traceable.

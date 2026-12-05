# Binding Data Types, Duration, Lists, and Nested Structures

In a system using Spring Cloud Config, configuration is typically stored centrally in Git and then distributed to multiple Spring Boot applications. Config Client fetches property sources by application name, profile, and label; Spring Boot loads them into Environment. The binding step converts keys in Environment into strongly typed Java objects for business code to consume.

This lesson focuses on the binding step: grouping configuration into structured classes, converting strings into Java types, representing time lengths with Duration, declaring lists and nested structures, and validating data before the application uses it. The examples use Spring Boot 3.x and Java 17 or later.

## 1. From Property Keys to Java Objects

A configuration file can contain simple keys:

```yaml
orders:
  retry-max-attempts: 4
  connect-timeout: 1500
  allowed-origins: https://shop.example.vn
```

If each value is read individually with @Value, configuration classes quickly accumulate scattered expressions. Data types and relationships among properties also become hard to see in one place. For a group of settings sharing a common purpose, use @ConfigurationProperties:

- Defines a prefix scoping the properties, such as orders.
- Properties are bound into corresponding fields, setters, or constructors.
- Spring Boot performs type conversion from configuration sources.
- Data can be validated using Jakarta Bean Validation.
- The configuration group becomes an explicit contract between deployment configuration and application code.

@Value remains useful for a few standalone values. @ConfigurationProperties is better suited when there are multiple related properties, nested structures, or a need for consistent configuration validation.

## 2. Declaring Structured Configuration

The example below models configuration for an order service. It includes a retry policy, HTTP timeouts, an allowed-origins list, and named endpoints.

```yaml
orders:
  retry:
    max-attempts: 4
    initial-delay: 5
    max-delay: 2m
  http:
    connect-timeout: 1500ms
    read-timeout: PT10S
  allowed-origins:
    - https://shop.example.vn
    - https://admin.example.vn
  endpoints:
    catalog:
      base-url: https://catalog.internal.example
      timeout: 3s
    inventory:
      base-url: https://inventory.internal.example
      timeout: 5s
```

Using kebab-case in YAML makes key names easy to read. Spring Boot supports relaxed binding, so the key orders.retry.max-attempts can bind to the Java property maxAttempts. When converting property names to environment variables, dots become underscores, dashes are removed, and the entire name is uppercased; for example, ORDERS_RETRY_MAXATTEMPTS.

This structure can be represented with records:

```java
package com.example.orders.config;

import java.net.URI;
import java.time.Duration;
import java.time.temporal.ChronoUnit;
import java.util.List;
import java.util.Map;

import jakarta.validation.Valid;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotNull;

import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.boot.convert.DurationUnit;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties(prefix = "orders")
public record OrdersProperties(
        @Valid @NotNull Retry retry,
        @Valid @NotNull Http http,
        List<URI> allowedOrigins,
        Map<String, @Valid Endpoint> endpoints) {

    public OrdersProperties {
        allowedOrigins = allowedOrigins == null
                ? List.of()
                : List.copyOf(allowedOrigins);
        endpoints = endpoints == null
                ? Map.of()
                : Map.copyOf(endpoints);
    }

    public record Retry(
            @Min(1) int maxAttempts,
            @NotNull
            @DurationUnit(ChronoUnit.SECONDS)
            Duration initialDelay,
            @NotNull Duration maxDelay) {
    }

    public record Http(
            @NotNull Duration connectTimeout,
            @NotNull Duration readTimeout) {
    }

    public record Endpoint(
            @NotNull URI baseUrl,
            @NotNull Duration timeout) {
    }
}
```

Register the configuration class using @ConfigurationPropertiesScan on the application class:

```java
@SpringBootApplication
@ConfigurationPropertiesScan
public class OrdersApplication {
    public static void main(String[] args) {
        SpringApplication.run(OrdersApplication.class, args);
    }
}
```

Another option is declaring @EnableConfigurationProperties(OrdersProperties.class) on a @Configuration class. Choose the registration approach that fits your application structure so Spring creates the configuration bean.

For a record with a single canonical constructor, Spring Boot 3 supports constructor binding without requiring @ConstructorBinding. Immutable structures let other components read configuration without accidentally mutating lists or maps. The compact constructor in the example above normalizes missing values to empty collections and creates unmodifiable copies.

If using validation, add the spring-boot-starter-validation dependency. @Validated enables validation on the configuration class; @Valid cascades validation to nested objects; @NotNull and @Min are concrete constraints. Define constraints according to real requirements: maxAttempts must be at least 1, and retry and http must be present. If a required field is missing or has the wrong type, the application should fail at startup so errors are caught before receiving traffic.

## 3. Binding Duration and Time Units

Timeouts, retry delays, and backoff intervals should use java.time.Duration instead of unitless integers. A Duration value carries its time unit, so readers do not have to guess whether a number represents milliseconds, seconds, or minutes.

Spring Boot supports common formats:

| Configuration Value | Meaning |
| --- | --- |
| 500ms | 500 milliseconds |
| 30s | 30 seconds |
| 5m | 5 minutes |
| 2h | 2 hours |
| PT1M30S | 1 minute 30 seconds in ISO-8601 format |

Example in YAML:

```yaml
orders:
  http:
    connect-timeout: 750ms
    read-timeout: 10s
  retry:
    initial-delay: 2s
    max-delay: 1m
```

If a plain number is used for Duration, the default unit is milliseconds. Therefore, the value 5 is normally interpreted as 5 milliseconds, not 5 seconds. This is a configuration mistake that is easy to overlook because the application can still start normally.

You can change the default unit for a numeric property using @DurationUnit. In the record above, initialDelay is annotated with @DurationUnit(ChronoUnit.SECONDS), so the numeric value 5 is interpreted as 5 seconds. Values with suffixes like 500ms still express the unit explicitly and are easier to read. For configuration shared across teams, prefer always writing explicit suffixes rather than relying on a default unit.

Once a Duration is bound, application code can pass it directly to APIs expecting Duration or convert it to the desired unit:

```java
Duration timeout = properties.http().connectTimeout();

httpClientBuilder.connectTimeout(timeout);
long timeoutMillis = timeout.toMillis();
```

Validate value ranges as well, not just data types. Negative Durations are typically invalid for timeouts or wait intervals; a zero Duration has specific semantics depending on the API. Jakarta Bean Validation does not provide a single built-in positive-number constraint applicable directly to every Duration. You can check it in the constructor or write a custom constraint:

```java
if (connectTimeout.isNegative() || connectTimeout.isZero()) {
    throw new IllegalArgumentException(
            "orders.http.connect-timeout must be greater than 0");
}
```

Do not assume every library handles timeouts the same way. Clearly verify whether zero means disabling the timeout, not waiting, or an invalid value according to the API your application uses.

## 4. Binding Lists

When a property holds multiple values of the same type, represent it as a YAML sequence and bind it to a List with a specific element type:

```yaml
orders:
  allowed-origins:
    - https://shop.example.vn
    - https://admin.example.vn
```

Spring Boot converts each element into a URI when binding to List<URI>. The equivalent representation in application.properties is:

```properties
orders.allowed-origins[0]=https://shop.example.vn
orders.allowed-origins[1]=https://admin.example.vn
```

Lists can hold simple types or structured objects. For example, if each route has name, path, and timeout, you can declare List<Route> with a separate Route record. In YAML, each list item then defines those nested properties.

An important detail when combining multiple configuration sources: a list in a higher-precedence property source usually replaces the entire list from a lower-precedence source, rather than automatically appending elements. For example, if application.yml declares three origins while application-prod.yml declares only one origin, the effective list in the prod profile may contain only the element declared in the higher-precedence source. Therefore, when overriding a list in a profile or environment-specific configuration, declare the complete desired list.

Do not confuse lists with maps. Lists fit when element order matters or elements form a sequential collection. If each entry has a stable key name such as catalog or inventory, a Map is usually easier to govern.

## 5. Binding Maps and Nested Structures

Maps suit configuration whose number of keys varies by environment or service. In the example, endpoints is Map<String, Endpoint>. The keys catalog and inventory become map keys, and each key holds an Endpoint object.

```yaml
orders:
  endpoints:
    catalog:
      base-url: https://catalog.internal.example
      timeout: 3s
    inventory:
      base-url: https://inventory.internal.example
      timeout: 5s
```

You can access settings by key:

```java
OrdersProperties.Endpoint catalog =
        properties.endpoints().get("catalog");

URI catalogUri = catalog.baseUrl();
Duration catalogTimeout = catalog.timeout();
```

Check whether a key is present before using it if an endpoint is optional. If an endpoint is required, verify key existence during configuration validation or when initializing the dependent component. For a map containing objects, you can place @Valid on the value type to cascade validation to every entry.

Nested classes or records help reflect domain structure. For example, orders.retry.max-attempts binds to Retry.maxAttempts; orders.http.connect-timeout binds to Http.connectTimeout. Group properties by responsibility such as retry, http, security, or endpoints. Clear structure helps operators locate the right section to edit and reduces the risk of misplacing keys.

Maps can be combined with nested structures, but avoid using Map<String, Object> for everything. Object erases the type contract, causing errors to surface only when code reads and casts values. Use concrete records or classes when the structure is known; reserve dynamic maps for keys genuinely determined by the environment or operators.

## 6. Putting Configuration into Spring Cloud Config

Suppose Config Server reads from a Git repository. The repository can contain shared configuration as well as application-specific configuration, such as:

```text
application.yml
orders-service.yml
orders-service-prod.yml
```

Config Client declares the application name and the connection to Config Server in the application's own application.yml:

```yaml
spring:
  application:
    name: orders-service
  config:
    import: "configserver:http://localhost:8888"
```

The application name lets Config Server locate the matching configuration. The profile selects environment-specific settings such as dev, staging, or prod. The label selects the repository branch, tag, or commit depending on backend configuration. When pinning an application to a controlled configuration version, specify an explicit label rather than relying on the default branch.

Config Server returns an Environment containing property sources matching the application, profile, and label. Spring Boot combines them according to property source precedence and binds the orders prefix into OrdersProperties. Therefore, if a value differs from expectations, check the key name, active profile, label in use, and which source wins by precedence. Do not assume that a YAML file seen in Git is guaranteed to be the final value received by a bean.

You can use Actuator endpoints such as env and configprops in development environments to inspect property sources and binding results. These endpoints can reveal sensitive information; enable them and grant access strictly under control, especially in production. If you need the client to continue starting when Config Server is temporarily unreachable, you can use optional:configserver: in spring.config.import. Use optional only when the application genuinely has safe defaults and can tolerate running without remote configuration.

Fetching configuration at startup does not mean beans will automatically update as soon as Git changes. With Spring Cloud Context, refreshes can be triggered through a configured refresh mechanism; Spring Cloud Bus can broadcast refresh events to multiple instances. Stateful beans or beans caching copies of configuration values must be carefully reviewed for lifecycle and refresh behavior. For configuration affecting critical behavior, test refresh on a single instance before broadcasting to the entire system.

## 7. Change Governance and Securing Configuration

Centralized configuration is part of system operations. Every change in Git should have an accountable owner, readable diffs, and the ability to roll back to a previous version. Pull requests, reviews, branches, or tags can be used to govern changes; a Config Client's label should point to a version approved by the deployment process.

Do not store passwords, tokens, private keys, or credentials in plaintext inside the configuration repository. Use a secret manager or an appropriate encryption mechanism; restrict read permissions to the repository and Config Server; protect management and refresh endpoints using authentication, authorization, and internal networking. Encrypted values still require secure decryption key management. Avoid logging secrets in logs, error messages, or broadly accessible diagnostic endpoints.

When rolling out configuration, test first in a staging/test environment, confirm that the application binds and validates successfully, and only then apply to production. For changes that may increase load or alter retry, timeout, or endpoint behavior, monitor logs, metrics, and connection errors after refresh. Git history helps trace who made a change and restore content, but it does not replace verifying runtime impact when configuration is applied.

## 8. Common Errors and Diagnostics

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Configuration bean is not created | Missing @ConfigurationPropertiesScan or @EnableConfigurationProperties | Check where the configuration class is registered |
| Property always receives null or default value | Wrong prefix, wrong key name, or file does not match running application/profile/label | Inspect Environment and file names in Git |
| Application fails during binding | Value cannot convert to Java type or invalid YAML structure | Read binding error, check types and indentation |
| Unusually short timeout | Plain number in Duration is interpreted as milliseconds | Specify an explicit unit such as 500ms or 5s |
| List misses elements after switching profiles | List in a higher-precedence source replaces lower-precedence list | Declare the full list for that profile |
| Nested properties are not validated | Missing @Valid on nested object or missing validation dependency | Check annotations and spring-boot-starter-validation |
| Value in Git differs from runtime value | Profile, label, or precedence causes another property source to win | Check client settings and effective property sources |
| Instance has not received new configuration | No refresh event triggered or bean does not support updates in its current lifecycle | Check refresh/Bus endpoints and how the bean holds configuration |

## 9. Workflow for Adding a New Property

When adding a configuration setting to a service, you can follow this sequence:

1. Determine which group the property belongs to and name it under a stable prefix.
2. Choose a Java type that accurately expresses intent: Duration for time intervals, URI for addresses, List for ordered collections, Map for keyed collections.
3. Add the property to the shared configuration file or application/profile-specific file in Git.
4. Add the corresponding field or record component to the @ConfigurationProperties class.
5. Add validation constraints for required fields and valid value ranges.
6. Verify binding with the actual profile and label, including overrides from higher-precedence sources.
7. Test refresh and rollback if the property can be updated while the application is running.

A strongly typed configuration class catches errors early, keeps configuration documentation readable, and maintains a shared contract across deployment environments. When @ConfigurationProperties, Duration, collections, nested structures, and validation are combined properly, Spring Cloud Config can distribute centralized configuration while each application consumes data safely and predictably.

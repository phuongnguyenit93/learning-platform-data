# Spring Environment and PropertySource Classes

In a Spring Boot system, configuration can come from many places: `application.yml` files, environment variables, command-line arguments, JVM properties, profile-specific configuration, or a remote Spring Cloud Config Server. The application needs a unified way to read those values and a clear rule to decide which value is used when multiple sources declare the same key.

Spring provides `Environment` to solve this problem. `Environment` represents the runtime environment of the application, supporting property lookup and determining which profiles are active. The actual values are wrapped in `PropertySource` objects. Understanding the relationship between these two components is the foundation for designing centralized configuration, predicting override behavior, and operating Spring Cloud Config Client safely.

## Learning Objectives

After this lesson, you can:

- Explain the roles of `Environment`, `PropertyResolver`, and `ConfigurableEnvironment`.
- Describe `PropertySource` and how Spring resolves values in precedence order.
- Distinguish Spring Framework configuration from Spring Boot's configuration loading mechanism.
- Read configuration using `Environment`, `@Value`, and `@ConfigurationProperties`.
- Explain how profiles and Spring Cloud Config Client populate configuration into `Environment`.
- Investigate an overridden configuration value without exposing secrets.

## 1. Why Do We Need Environment?

Suppose `catalog-service` needs to know the search system's API address and the connection timeout. When running on a developer's machine, the service calls a local API; when running in the test environment, the service calls the test API; when running in production, the service calls the production API.

If the source code reads files, environment variables, and command-line arguments directly in multiple places, configuration logic becomes scattered. One class might read `SEARCH_URL`, another class `search.url`, and a third might use a hardcoded default value. In operations, it becomes very difficult to know which source is determining the final value.

`Environment` consolidates property lookup behind a unified interface. Application code asks `Environment` for a key such as `catalog.search.base-url`; Spring searches that key across the registered configuration sources and returns the value with the highest precedence.

```text
application.yml ────────┐
application-prod.yml ───┤
Environment variables ──┤
JVM properties ─────────┼──> Environment ──> Application code
Command-line arguments ─┤
Spring Cloud Config ────┘
```

## 2. What Is Environment?

In Spring Framework, `Environment` is the interface that models the environment in which the current `ApplicationContext` is running. It combines two sets of capabilities:

1. **Property resolution:** looking up values by key, performing basic type conversion, and resolving placeholders such as `${catalog.search.base-url}`.
2. **Profile management:** indicating which profiles are active and checking whether a configuration applies to the current profiles.

`Environment` extends `PropertyResolver`, so it provides common lookup methods:

| Method | Purpose |
|---|---|
| `getProperty(key)` | Retrieves the value as a `String`; returns `null` if not found. |
| `getProperty(key, defaultValue)` | Retrieves the value or uses the default value. |
| `getProperty(key, TargetType.class)` | Retrieves the value and converts it to the target type. |
| `getRequiredProperty(key)` | Retrieves a required value; throws an exception if missing. |
| `containsProperty(key)` | Checks whether the key exists. |
| `resolvePlaceholders(text)` | Substitutes `${...}` placeholders if found; unresolved placeholders may be left as-is. |
| `resolveRequiredPlaceholders(text)` | Resolves placeholders and throws an error if a required key is not found. |

Example of reading configuration in a bean:

```java
import org.springframework.core.env.Environment;
import org.springframework.stereotype.Component;

@Component
public class CatalogRuntimeSettings {
    private final String searchBaseUrl;
    private final int connectTimeoutSeconds;

    public CatalogRuntimeSettings(Environment environment) {
        this.searchBaseUrl = environment.getRequiredProperty(
            "catalog.search.base-url"
        );
        this.connectTimeoutSeconds = environment.getProperty(
            "catalog.search.connect-timeout-seconds",
            Integer.class,
            3
        );
    }
}
```

Here, the bean does not need to know whether the value comes from a YAML file, an environment variable, or Config Server. It depends only on the `Environment` lookup contract.

### Environment and ConfigurableEnvironment

`Environment` primarily provides read access to properties and profile checks. When you need to configure the environment object itself, Spring provides `ConfigurableEnvironment`, an extended interface with additional capabilities:

- Accessing the list of property sources via `getPropertySources()`.
- Adding or changing active profiles and default profiles.
- Accessing system properties and environment variables.
- Merging environments in certain `ApplicationContext` creation or nesting scenarios.

In a Spring Boot application, the concrete environment is created during startup. The environment type depends on the application type, such as a servlet web application or a non-servlet application. When writing business code, injecting `Environment` is usually sufficient; use `ConfigurableEnvironment` only in infrastructure components that need to participate in initialization.

## 3. PropertySource Encapsulates a Configuration Source

`PropertySource<T>` is an abstract class representing a source of properties. Each instance has:

- A name to identify the source.
- An underlying data source object, such as a `Map`, `Properties`, JVM properties, or environment variables.
- A way to look up a key in that data source.

An `Environment` typically contains multiple `PropertySource` instances. This list is managed by `MutablePropertySources`. The sources are ordered; when multiple sources contain the same key, the source appearing earlier in the list is checked first and supplies the chosen value.

For example, suppose multiple sources declare `catalog.search.connect-timeout-seconds`:

```text
1. commandLineArgs: 8
2. systemEnvironment: 5
3. applicationConfig: [classpath:/application.yml]: 3
```

The lookup result is `8`, because the `commandLineArgs` source has higher precedence than the other two. Spring does not automatically add or merge values with the same key; for a single key, the first source that contains the key determines the result.

### Common PropertySource Types

| Source Type | Typically Wrapped Data |
|---|---|
| `MapPropertySource` | A `Map<String, Object>`, useful for configuration created in code or tests. |
| `PropertiesPropertySource` | A `java.util.Properties` object. |
| `SystemEnvironmentPropertySource` | Process environment variables. |
| `StubPropertySource` | A placeholder source used during certain initialization stages before real data is available. |
| `CompositePropertySource` | Multiple child sources grouped into a single composite source. |

In addition, Spring provides `EnumerablePropertySource` for sources capable of listing key names. Not every source supports enumerating all keys; therefore, you should not assume every `PropertySource` can be iterated like a `Map`.

### Illustrating a Custom PropertySource

```java
import java.util.Map;
import org.springframework.core.env.MapPropertySource;

Map<String, Object> overrides = Map.of(
    "catalog.search.connect-timeout-seconds", 6,
    "catalog.search.enabled", true
);

MapPropertySource source = new MapPropertySource(
    "catalogLocalOverrides",
    overrides
);
```

The snippet above only creates the data source. For the source to participate in lookups, an infrastructure component must register it into `ConfigurableEnvironment` before the beans requiring the configuration are initialized. You should not add arbitrary override sources from business code because it makes configuration order hard to observe and control.

## 4. Precedence Order and Override Rules

The order of `PropertySource` instances determines the final value when multiple sources declare the same key. There are two things to distinguish:

- Spring Framework provides the mechanism for ordering and looking up sources.
- Spring Boot decides which configuration sources are created during startup and how they are added to `Environment`.

For a typical Spring Boot application, you can think of common sources in order from lowest to highest precedence as follows. This is a conceptual map; the exact order also depends on the Boot version, application type, test environment, and how Config Data is loaded.

| Relative Precedence | Common Source | Example |
|---|---|---|
| Low | Default properties set by the application | `SpringApplication.setDefaultProperties(...)` |
| | `@PropertySource` | Properties file declared on a Spring configuration class |
| | Config Data | `application.yml`, `application.properties`, and profile-specific files |
| | OS environment variables | `CATALOG_SEARCH_CONNECTTIMEOUTSECONDS=5` |
| | JVM system properties | `-Dcatalog.search.connect-timeout-seconds=7` |
| | JNDI data or servlet parameters, if used by the application | Properties supplied by the container |
| | `SPRING_APPLICATION_JSON` | JSON passed via an environment variable or JVM property |
| High | Spring Boot command-line arguments | `--catalog.search.connect-timeout-seconds=9` |
| Very high in tests | Test-specific property sources | `@DynamicPropertySource`, `@TestPropertySource`, or `@SpringBootTest` properties |

Test sources can be ordered further according to Spring Test's own rules. Do not use this table to infer the exact order among all custom sources; when discrepancies arise, inspect the actual `PropertySource` list of the running application.

Example of the same key set in three places:

```yaml
# application.yml
catalog:
  search:
    connect-timeout-seconds: 3
```

```powershell
# Environment variable
$env:CATALOG_SEARCH_CONNECTTIMEOUTSECONDS = "5"
```

```bash
# Command-line argument
java -jar catalog-service.jar --catalog.search.connect-timeout-seconds=9
```

In this scenario, the effective value is typically `9`. The YAML file remains a useful default configuration, the environment variable can vary by deployment environment, and the command-line argument can be used to intentionally override it for a single run.

### Impact of Source Position Order

`MutablePropertySources` provides operations such as:

- `addFirst(source)`: adds a source at the beginning of the list, giving it high precedence.
- `addLast(source)`: adds a source at the end of the list, giving it low precedence.
- `addBefore(name, source)` and `addAfter(name, source)`: inserts a source before or after a known source.
- `replace(name, source)` and `remove(name)`: replaces or removes a source by name.

The following example illustrates adding a high-precedence source:

```java
import java.util.Map;
import org.springframework.core.env.ConfigurableEnvironment;
import org.springframework.core.env.MapPropertySource;

void addLocalOverride(ConfigurableEnvironment environment) {
    var source = new MapPropertySource(
        "localOverride",
        Map.of("catalog.search.enabled", false)
    );
    environment.getPropertySources().addFirst(source);
}
```

This is an API example, not advice to mutate `Environment` after the application has started. If an additional configuration source is needed, register it during the appropriate initialization phase and clearly document its purpose, scope, and precedence.

## 5. Config Data, Configuration Files, and Profiles in Spring Boot

Spring Boot loads externalized configuration through the Config Data mechanism. Common files are `application.properties` and `application.yml`. They can reside on the classpath or at locations external to the application.

Base configuration example:

```yaml
# application.yml
spring:
  application:
    name: catalog-service

catalog:
  search:
    base-url: http://localhost:9080
    connect-timeout-seconds: 3
```

Profiles allow selecting a configuration group suited to the runtime environment. For example, `application-prod.yml` only applies when the `prod` profile is active:

```yaml
# application-prod.yml
catalog:
  search:
    base-url: https://search.internal.example
    connect-timeout-seconds: 2
```

A profile can be activated using the `spring.profiles.active` property, for example via the environment variable `SPRING_PROFILES_ACTIVE=prod` or the argument `--spring.profiles.active=prod`. When activated, profile-specific configuration is combined with the common configuration; overlapping keys in the profile configuration typically override the corresponding values in the common configuration. Higher-precedence sources, such as command-line arguments or environment variables following Boot rules, can still override file-based configuration.

Related properties:

- `spring.profiles.active`: selects active profiles.
- `spring.profiles.default`: specifies the default profile when no profile is active.
- `spring.profiles.include`: adds profiles to the active profile set.
- `spring.profiles.group`: groups multiple profiles under a named group.
- `spring.config.location`: replaces the default Config Data locations.
- `spring.config.additional-location`: adds extra Config Data locations; configuration in additional locations can override previously loaded configuration.

Profiles are a configuration selection mechanism, not a security boundary. Do not put production passwords into a file just because it is named `application-prod.yml`; the file can still be copied or committed to Git.

## 6. Spring Cloud Config Client Loads Remote Configuration into Environment

In a multi-service system, storing configuration separately in each deployment package easily leads to drift. Spring Cloud Config solves this by storing configuration centrally, typically in a Git repository, and serving it via Config Server.

At startup, Config Client requests configuration matching the application name, profile, and label. Remote configuration sources are added to the application's `Environment`. Consequently, business code still reads `catalog.search.base-url` via `Environment` or `@ConfigurationProperties`; it does not need to call Git or make direct HTTP requests to Config Server.

With the modern Config Data mechanism of Spring Boot and Spring Cloud, the client typically declares an import as follows:

```yaml
# application.yml of catalog-service
spring:
  application:
    name: catalog-service
  config:
    import: "optional:configserver:http://localhost:8888"
```

The `optional:` prefix allows the application to continue starting if Config Server is unavailable or cannot supply configuration for the import condition. If remote configuration is required for the service to operate properly, omit `optional:` and design appropriate startup failure handling. The URL and connection properties can also be provided via external configuration sources.

Config Server typically combines shared configuration such as `application.yml` with application- and profile-specific configuration, such as `catalog-service-prod.yml`. A label can point to a branch, tag, or configuration version supported by the server. Config Client receives property sources from the server response and registers them into `Environment`'s unified lookup mechanism.

The exact precedence between remote and local sources is affected by the Spring Cloud version, whether Config Data import or the legacy bootstrap mechanism is used, and override options. Therefore, do not assume that every value from Config Server always wins over every local value. When designing override rules, check the documentation for the release train in use and inspect the actual list of sources.

In older systems, Spring Cloud Config Client may use `bootstrap.yml` and a bootstrap context to load remote configuration before the main context. In modern Config Data-based versions, `spring.config.import` is the standard integration approach. Do not mix instructions from both mechanisms without confirming the project's Spring Boot and Spring Cloud versions.

### Startup Configuration and Runtime Updates

Fetching configuration from Config Server at startup does not mean the application will automatically pick up subsequent changes. To update running configuration, the system needs an appropriate refresh mechanism, such as a secured refresh endpoint or Spring Cloud Bus to broadcast notifications to multiple instances. Beans holding configuration values may need `@RefreshScope` to be recreated after a refresh. This is the refresh lifecycle; `Environment` is simply the lookup layer for values loaded into the application.

## 7. Reading Configuration in Application Code

Spring provides multiple ways to read properties. Choose the approach that fits the number of keys and the level of structure in your configuration.

### Using Environment for Flexible Lookups

Suitable when a component needs to look up a few keys conditionally at runtime:

```java
@Component
public class FeatureDecider {
    private final Environment environment;

    public FeatureDecider(Environment environment) {
        this.environment = environment;
    }

    public boolean isNewSearchEnabled() {
        return environment.getProperty(
            "catalog.search.new-engine.enabled",
            Boolean.class,
            false
        );
    }
}
```

### Using @Value for a Single Property

```java
@Component
public class SearchEndpoint {
    private final String baseUrl;

    public SearchEndpoint(
        @Value("${catalog.search.base-url}") String baseUrl
    ) {
        this.baseUrl = baseUrl;
    }
}
```

You can declare a default value using the `${property.name:default-value}` syntax:

```java
@Value("${catalog.search.connect-timeout-seconds:3}")
private int connectTimeoutSeconds;
```

If an important property is missing, let the application fail clearly at startup rather than silently falling back to a default value that could cause operational errors.

### Using @ConfigurationProperties for Configuration Groups

For structured groups of properties, `@ConfigurationProperties` is generally easier to test and maintain than many scattered `@Value` fields.

```java
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties(prefix = "catalog.search")
public record SearchProperties(
    @NotBlank String baseUrl,
    @Min(1) int connectTimeoutSeconds,
    boolean newEngineEnabled
) {}
```

Register the configuration class with `@ConfigurationPropertiesScan` on the application class or `@EnableConfigurationProperties(SearchProperties.class)` on a configuration class. Spring Boot then binds keys with the `catalog.search` prefix to `SearchProperties`; type conversion and validation help catch misconfigurations early.

Corresponding YAML example:

```yaml
catalog:
  search:
    base-url: https://search.internal.example
    connect-timeout-seconds: 2
    new-engine-enabled: true
```

Spring Boot supports relaxed binding, so equivalent name formats can be mapped across YAML, properties files, and environment variables. When setting environment variables, follow Spring Boot's naming conversion rules: uppercase, replace dots with underscores, and remove dashes. For example, `catalog.search.connect-timeout-seconds` is typically represented as `CATALOG_SEARCH_CONNECTTIMEOUTSECONDS`.

## 8. Placeholders and Type Conversion

A property can reference another property using placeholders:

```yaml
catalog:
  search:
    host: search.internal.example
    base-url: "https://${catalog.search.host}"
```

When processed by Spring's configuration mechanism, the placeholder `${catalog.search.host}` is replaced with the corresponding value. Placeholders can have fallback values, such as `${catalog.search.port:443}`. If a key must exist, use an API or binding mechanism that fails when it is missing.

Spring also supports converting values to target types. For example, the string `5` can be converted to `Integer`, `true` to `Boolean`, and common types such as durations or data sizes can be bound through Spring Boot's conversion mechanism. Use types that accurately express configuration intent, such as `Duration` for timeouts, rather than parsing strings manually in multiple places.

## 9. Observing and Diagnosing Configuration Sources

When an application receives an unexpected value, investigate in the following sequence:

1. Identify the exact key the code is reading, including its prefix and spelling.
2. Confirm the active profiles using `Environment.getActiveProfiles()` and check the default profiles if none are active.
3. Identify the loaded Config Data files, including common configuration, profile-specific configuration, and external locations.
4. Check environment variables, JVM properties, command-line arguments, and remote configuration sources that might override the key.
5. Inspect the order of `PropertySource` instances in `ConfigurableEnvironment` to determine the first source containing the key.
6. If using Config Server, verify the application name, profile, label, server URL, and connection status.
7. Check when the configuration is loaded. Some properties controlling startup must be present before the context is created.

You can list source names without printing configuration values:

```java
import org.slf4j.Logger;
import org.springframework.core.env.ConfigurableEnvironment;

void logPropertySourceNames(
    ConfigurableEnvironment environment,
    Logger logger
) {
    environment.getPropertySources().forEach(source ->
        logger.debug("Property source: {}", source.getName())
    );
}
```

Do not log the full values of all `PropertySource` instances. Sources may contain passwords, tokens, encryption keys, or connection credentials. Management endpoints such as Actuator `env` must also have restricted access and be properly configured to mask sensitive values.

One common source of confusion is that `@PropertySource` is registered during context creation, so it may arrive too late for certain properties that Spring Boot needs to read very early, such as logging configuration or parts of `spring.main`. For bootstrap-controlling properties, prefer sources and loading mechanisms supported by Spring Boot at or before the Config Data phase.

## 10. Protecting Secrets and Change Governance

`Environment` gives multiple configuration sources a uniform lookup interface, but it does not make the data secure on its own. Apply the following principles:

- Do not commit passwords, tokens, private keys, or credentials to the configuration Git repository.
- Use an appropriate secret management system, such as Vault or your deployment platform's secret store; grant read permissions per application and environment.
- If using Spring Cloud Config's encryption feature, manage encryption keys outside the repository and strictly control decryption permissions.
- Do not write sensitive values to logs, exceptions, diagnostic endpoints, or support reports.
- Manage configuration changes with reviews, version history, and rollback procedures; production configuration changes require clear ownership.
- Use profiles to select environment-specific behavior, not as a substitute for secret access control.

A configuration change can affect all instances reading from the same source. Therefore, test changes before release, roll them out within an appropriate scope, and maintain a way to restore previous configuration versions.

## 11. End-to-End Example

Suppose `catalog-service` fetches configuration from Config Server and supports production-specific settings. The local file declares the application name and the Config Server address:

```yaml
# application.yml
spring:
  application:
    name: catalog-service
  config:
    import: "configserver:http://config-server:8888"
```

In the configuration Git repository, Config Server can provide shared configuration:

```yaml
# application.yml in the config repository
catalog:
  search:
    base-url: https://search.default.internal
    connect-timeout-seconds: 3
```

And production-specific configuration:

```yaml
# catalog-service-prod.yml in the config repository
catalog:
  search:
    base-url: https://search.prod.internal
    connect-timeout-seconds: 2
```

Start the application with the `prod` profile, for example using `--spring.profiles.active=prod`. Config Client requests configuration for `catalog-service` and that profile. The received property sources are added to `Environment`. The application's configuration class binds the `catalog.search` key group into `SearchProperties`, and components then use the bound object to create the search client.

If an instance needs temporary testing with a different timeout, the property can be passed through the deployment mechanism, such as an environment variable or a command-line argument. The final value depends on the actual precedence order of sources in the Spring Boot and Spring Cloud versions in use. Therefore, such changes should be observed and documented to avoid introducing unintended differences between instances.

## 12. Key Takeaways

- `Environment` is the property lookup and profile interface of a Spring application.
- `PropertySource` encapsulates a data source; multiple sources are ordered inside `MutablePropertySources`.
- When a key appears in multiple sources, source order determines which value is returned.
- Spring Boot loads Config Data, profiles, and external sources into `Environment` during startup.
- Spring Cloud Config Client adds remote configuration into the same lookup model, so application code does not need to know whether configuration came from Git or HTTP.
- Use `@ConfigurationProperties` for structured configuration groups, validate data, and keep secrets out of repositories.
- Always check active profiles, the source list, and override rules when the effective value differs from expectations.

Once you understand `Environment` and `PropertySource`, you can trace a value's path from its declared source to the bean that consumes it. This provides the foundation for learning how to design configuration repositories, integrate Config Server, refresh configuration, and govern changes across multiple services.

# Reading Configuration with Environment, @Value, and @ConfigurationProperties

In a Spring Boot application, configuration can come from multiple sources: YAML or properties files, environment variables, JVM arguments, command-line arguments, and Spring Cloud Config Server. Spring Boot merges these sources into the application's configuration environment. Java code reads values from that environment using `Environment`, injects individual values directly with `@Value`, or binds an entire group of properties into a typed object with `@ConfigurationProperties`.

This lesson focuses on choosing the right configuration-reading mechanism, how values are resolved when multiple sources exist, and what to keep in mind when configuration is loaded centrally from Git via Spring Cloud Config.

After this lesson, you can:

- Explain the role of `Environment` and the precedence order among configuration sources.
- Read a single value using `Environment` or `@Value`.
- Group hierarchical configuration into a `@ConfigurationProperties` class with type conversion and validation.
- Trace configuration from Config Server to Spring Boot beans and understand the limits of hot reloading.

## 1. From Configuration Sources to Java Code

Spring Boot does not require each component to open configuration files on its own. During startup, the framework loads configuration sources and exposes them through `Environment`. The application's configuration-reading mechanisms use this environment:

```mermaid
flowchart TD
    A["application.yml / application.properties"] --> E["Spring Environment"]
    B["Environment variables, JVM, command line"] --> E
    C["Spring Cloud Config Server"] --> E
    E --> D["Environment.getProperty(...)"]
    E --> V["@Value"]
    E --> P["@ConfigurationProperties"]
    D --> R["Application code"]
    V --> R
    P --> R
```

With Spring Cloud Config, the client application (Config Client) fetches configuration from Config Server during startup. Config Server typically reads a Git repository and selects files based on the application name, profile, and label. Once loaded, remote properties become part of the client's configuration environment; application code continues to read them using familiar Spring Boot mechanisms.

For example, the client-side configuration may declare:

```yaml
spring:
  application:
    name: inventory-service
  config:
    import: "optional:configserver:http://config-server:8888"
  cloud:
    config:
      profile: dev
      label: main
```

In Config Server's Git repository, a file such as `inventory-service-dev.yml` may contain:

```yaml
inventory:
  api-url: https://inventory.internal
  connect-timeout: 2s
  retry:
    max-attempts: 3
    backoff: 500ms
```

The application name, profile, and label help Config Server select the right configuration. You can think of Config Server's lookup endpoint as `/{application}/{profile}/{label}`: `inventory-service` is the application, `dev` is the profile, and `main` is the Git branch or label. Depending on backend configuration, the label can also represent a tag or commit.

The `optional:` prefix in `spring.config.import` allows the application to continue starting if Config Server is unreachable; in that case, the application may lack values that only exist in the remote source. If Config Server is a required dependency for the application to run correctly, omit `optional:` so connection failures are caught immediately at startup. Avoid using optional mode and silently relying on defaults for critical configuration.

## 2. Reading Values with Environment

`Environment` is Spring's interface for accessing the configuration environment. It is suitable when you need to look up a property by key name, check whether a property exists, or specify a default value and target data type.

```java
import java.time.Duration;

import org.springframework.core.env.Environment;
import org.springframework.stereotype.Component;

@Component
public class InventoryConfigInspector {

    private final Environment environment;

    public InventoryConfigInspector(Environment environment) {
        this.environment = environment;
    }

    public Duration connectTimeout() {
        return environment.getProperty(
            "inventory.connect-timeout",
            Duration.class,
            Duration.ofSeconds(2)
        );
    }

    public boolean hasApiUrl() {
        return environment.containsProperty("inventory.api-url");
    }
}
```

Commonly used operations:

- `getProperty("inventory.api-url")` returns a string or `null` if the key is not found.
- `getProperty("inventory.connect-timeout", Duration.class)` asks Spring to convert the value to `Duration`.
- `getProperty(key, targetType, defaultValue)` returns the default value when the key does not exist.
- `containsProperty(key)` checks whether the key is present.
- `getActiveProfiles()` returns the profiles currently active in the environment.

Spring supports type conversion for many common types, such as `Duration`, numbers, booleans, enums, and URIs. For example, `2s`, `500ms`, or `3m` can be converted to `Duration` without writing manual string parsing logic.

`Environment` is useful for conditional lookups or cases where keys must be inspected at runtime. However, if many business classes call `getProperty` with scattered key strings, renaming keys and validating configuration become difficult to manage. For a stable group of properties, consolidate them into `@ConfigurationProperties`.

## 3. Injecting Individual Values with @Value

`@Value` injects a property into a bean when Spring creates that bean. This approach is concise when a component only needs one or a few standalone values.

```java
import java.net.URI;
import java.time.Duration;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

@Component
public class InventoryClient {

    private final URI apiUrl;
    private final Duration connectTimeout;

    public InventoryClient(
            @Value("${inventory.api-url}") URI apiUrl,
            @Value("${inventory.connect-timeout:2s}") Duration connectTimeout) {
        this.apiUrl = apiUrl;
        this.connectTimeout = connectTimeout;
    }

    // Service call methods using apiUrl and connectTimeout.
}
```

In a `@Value` expression:

- `${inventory.api-url}` is a placeholder referencing a configuration key.
- `${inventory.connect-timeout:2s}` uses `2s` as the default value if the key is absent.
- If a required key does not exist and has no default value, Spring typically fails when creating the bean. This helps catch missing configuration early.

Spring also supports SpEL with the `#{...}` syntax, but you should not turn `@Value` expressions into a place for complex configuration logic. Keep business calculations in Java code and keep configuration as clear data.

Prefer constructor injection as shown above to make the bean's dependencies explicit and make testing easier. `@Value` does not automatically turn an injected value into something that dynamically changes whenever Config Server updates. Values are typically resolved when the bean is created; if a bean needs to be refreshed after a refresh event, an appropriate Spring Cloud refresh mechanism must be used.

## 4. Binding Configuration Groups with @ConfigurationProperties

When configuration involves multiple related keys, nested structures, lists, or maps, `@ConfigurationProperties` is usually the right choice. Spring Boot binds keys sharing a prefix into a typed Java object.

With the YAML shown earlier, you can declare:

```java
import java.net.URI;
import java.time.Duration;

import jakarta.validation.Valid;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotNull;

import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@ConfigurationProperties(prefix = "inventory")
@Validated
public record InventoryProperties(
        @NotNull URI apiUrl,
        @NotNull Duration connectTimeout,
        @NotNull @Valid Retry retry) {

    public record Retry(
            @Min(1) int maxAttempts,
            @NotNull Duration backoff) {
    }
}
```

Register configuration property scanning in the application:

```java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.ConfigurationPropertiesScan;

@SpringBootApplication
@ConfigurationPropertiesScan
public class InventoryApplication {

    public static void main(String[] args) {
        SpringApplication.run(InventoryApplication.class, args);
    }
}
```

Then, inject the configuration object into the component that needs it:

```java
import java.net.URI;
import java.time.Duration;

import org.springframework.stereotype.Service;

@Service
public class InventoryService {

    private final InventoryProperties properties;

    public InventoryService(InventoryProperties properties) {
        this.properties = properties;
    }

    public void inspectSettings() {
        URI endpoint = properties.apiUrl();
        Duration timeout = properties.connectTimeout();
        int attempts = properties.retry().maxAttempts();
        // Use the bound values in service processing.
    }
}
```

The example above uses Java records and syntax appropriate for Spring Boot 3.x. If you use older versions of Spring Boot, verify how constructor binding and validation namespaces are supported in that version. When using annotations such as `@NotNull` or `@Min`, the application needs a Jakarta Bean Validation implementation, typically added via `spring-boot-starter-validation`.

Key benefits of `@ConfigurationProperties`:

1. **Structured:** `inventory.*` keys are grouped into one object instead of scattered across multiple string expressions.
2. **Typed:** Spring converts strings into `URI`, `Duration`, numbers, booleans, enums, and other supported types.
3. **Supports nested configuration:** the `inventory.retry.*` group is bound into the `Retry` object.
4. **Supports validation:** `@Validated`, `@NotNull`, `@Min`, and `@Valid` help detect missing or invalid values at startup.
5. **Easy to test and maintain:** components receive a clear configuration object that can be tested independently.

Spring Boot supports relaxed binding, so YAML key names are commonly written in kebab-case such as `connect-timeout`, while Java properties use camelCase such as `connectTimeout`. Equivalent name variants are mapped by the binder according to Spring Boot rules. Even so, stick to one consistent naming style in configuration files so operators can easily search and compare settings.

## 5. Which Mechanism Should You Choose?

| Need | Suitable Mechanism | Reason |
|---|---|---|
| Look up a key conditionally or at runtime | `Environment` | Explicit lookup, existence checks, and target type selection |
| Inject one or a few standalone values into a bean | `@Value` | Concise, directly shows bean dependencies |
| Manage a structured configuration group | `@ConfigurationProperties` | Strongly typed, supports nested structures and validation |
| Configuration needed across multiple components | `@ConfigurationProperties` | Centralizes the prefix and creates a shared configuration contract |

Avoid declaring the same key across multiple Java configuration classes just because each place uses a different reading approach. Define a single configuration object as the primary access point for a shared property group; reserve `Environment` or `@Value` for genuinely simple or specialized needs.

## 6. Understanding Precedence Order When Multiple Sources Declare the Same Key

A key can appear simultaneously in local configuration files, Config Server, environment variables, JVM properties, or command-line arguments. Spring resolves conflicts based on the precedence order of property sources: the higher-precedence source provides the value that is read.

Do not memorize a single fixed precedence list and apply it blindly to every application. The exact order depends on the Spring Boot version, how configuration is loaded, the runtime environment, and how Spring Cloud Config is integrated. In particular, Config Server's remote property source has its own override rules. Properties such as `spring.cloud.config.allowOverride`, `spring.cloud.config.overrideNone`, and `spring.cloud.config.overrideSystemProperties` govern override behavior between remote and local configuration. Check the documentation for your exact Spring Cloud version; `allowOverride` must be placed in a property source provided by Config Server to take effect under that override mechanism.

Suppose the same key `inventory.connect-timeout` is declared in Git, a local file, and an environment variable. If the application receives an unexpected value, check the following in order:

1. Whether the client loaded the right Config Server URI.
2. Whether `spring.application.name`, profile, and label match the file/branch in Git.
3. Whether the key spelling and prefix are exact.
4. Which configuration sources contain that key and which source has higher precedence.
5. Whether Spring Cloud Config override flags are changing the default rules.

In development environments, Spring Boot Actuator can help inspect the `env` or `configprops` endpoints if enabled. These endpoints can expose key names and sensitive configuration details, so enable them only when needed, restrict access, and never expose them indiscriminately in production.

## 7. Centralized Configuration and Runtime Updates

Config Client typically fetches configuration during startup. When a new commit is pushed to Git, running instances do not automatically reload every change simply because the repository was updated.

Spring Cloud provides a refresh mechanism for clients to reload configuration. When the refresh endpoint is enabled and properly secured, you can send a `POST /actuator/refresh` request to an instance to trigger a refresh event. Beans marked with `@RefreshScope` are evicted from the scope cache and recreated the next time they are accessed. Spring Cloud also supports updating `@ConfigurationProperties` beans during refresh; test the behavior for your specific bean types and deployed version.

In a multi-instance system, Spring Cloud Bus can broadcast refresh events over a message broker so clients receive notifications together instead of calling each instance manually. The bus refresh endpoint is typically `POST /actuator/busrefresh`. Configure the broker, Bus dependency, and endpoint permissions, and test with a realistic number of instances before using it in operations.

Refresh does not replace change governance. A configuration change still needs review, profile-specific testing, commit/label tracking, planned rollout, and post-change monitoring. For changes affecting connections, timeouts, retry limits, or security behavior, keep a rollback plan to return to a known stable configuration label/commit.

## 8. Protecting Sensitive Configuration

Git helps track history and review changes, but secrets must not be stored in plaintext inside a repository. Passwords, tokens, private keys, and credentials should be supplied from a secret manager or a secret management mechanism suited to your deployment environment.

If using Spring Cloud Config's encryption feature, the repository can store ciphertext in the format supported by Config Server, typically prefixed with `{cipher}`. The decryption key must be managed separately on the server side; never commit this key alongside the configuration repository. Also protect transport with TLS, authenticate clients with Config Server, restrict repository read permissions, and restrict access to Actuator endpoints.

Do not log the entire `Environment`, configuration objects, or secret values for debugging. When diagnostics are needed, log only key names or masked status values.

## 9. Adoption Workflow in an Application

When adding a new configuration setting to a Spring Boot service using Spring Cloud Config, you can follow this sequence:

1. **Choose a meaningful key name:** pick a prefix aligned with the functional domain, such as `inventory.retry.max-attempts`.
2. **Choose source and scope:** decide whether the default lives locally or in Git, which profiles need overrides, and which label is deployed.
3. **Choose the reading mechanism:** use `@ConfigurationProperties` for property groups; use `@Value` for a few single values; use `Environment` for conditional lookups.
4. **Declare types and validation:** use `Duration`, `URI`, numbers, or booleans instead of arbitrary strings; set validation constraints on critical values.
5. **Verify at startup:** confirm Config Client loads the right application/profile/label and that the application fails fast if required configuration is missing.
6. **Verify overrides:** test potential overriding sources and confirm the final effective value.
7. **Verify refresh and security:** test refresh on one instance, test Bus if running multiple instances, and ensure endpoints and secrets are secured.

## 10. Common Errors

| Symptom | Common Cause | How to Check |
|---|---|---|
| `@Value` reports placeholder not found | Wrong key name or configuration source not loaded | Compare prefix, application name, profile, label, and Config Server import |
| `@ConfigurationProperties` is not injected | Class is not registered or scanned | Check `@ConfigurationPropertiesScan` or registration via `@EnableConfigurationProperties` |
| Nested properties do not bind as expected | Key names, YAML structure, or Java types do not match | Compare each prefix level and data type |
| Application uses a different value from the Git file | Higher-precedence property source or unexpected override rules | Inspect property sources and override flags |
| Git updated but instance still uses old value | Client has not received a refresh event | Perform a controlled refresh or broadcast an event via Bus |
| Application still starts when remote config is missing | Config import is marked `optional:` or key has a default | Identify which keys are required and configure appropriate fail-fast behavior |

## 11. Self-Check

1. If a bean needs three related properties such as endpoint, timeout, and retry, why is `@ConfigurationProperties` usually easier to maintain than three `@Value` fields?
2. How does `Environment.getProperty(key, Duration.class)` help compared to reading a string and parsing it manually?
3. A value in Config Server differs from an environment variable present on the host machine. What factors will you check before concluding which source wins?
4. After committing new configuration to Git, why might running instances still use the old value?
5. Why must Actuator endpoints used to inspect configuration and Config Server's decryption key be protected?

Try changing `inventory.connect-timeout` in Git, starting the client with the `dev` profile, and reading the value using both `Environment` and `InventoryProperties`. Next, define a duplicate key in a local source or environment variable, observe the result, and explain which source takes precedence in your deployment setup.

# Default Values, Placeholders, and Cross-Property References

In a system using **Spring Cloud Configuration**, multiple Spring Boot applications retrieve configuration from a Spring Cloud Config Server. The server reads configuration from Git and returns property sources keyed by application name, profile, and label. Each application can also receive configuration from local files, environment variables, JVM properties, or command-line arguments. Therefore, an application needs clear ways to use default values, resolve placeholders, and reference other properties so configuration stays reusable while final values remain predictable.

This lesson focuses on these three techniques, how they are resolved in Spring's `Environment`, and how to apply them when configuration is distributed centrally.

## 1. Distinguishing Default Values and Placeholders

A default value is used when configuration does not specify a concrete value. In Spring Boot, defaults can be set at several different layers:

| Declaration Method | Example | Meaning |
|---|---|---|
| In a configuration file | `app.timeout: 3s` | Defines a value in a property source; a higher-precedence source can still override it. |
| In Java code | `private Duration timeout = Duration.ofSeconds(3);` | Initial value on the configuration object; the binder can replace it when a matching property is found. |
| In a placeholder | `${app.timeout:3s}` | Uses `3s` when `app.timeout` is not found in the configuration sources being resolved. |

These three approaches serve similar goals but are not identical. A value in `application.yml` is still a regular configuration property and participates in property source precedence. A Java field initializer is an object-level default. The part after the `:` in a placeholder is a fallback directly at the site where the property is referenced.

For example, an application can define base settings in `application.yml`:

```yaml
app:
  region: ap-southeast-1
  timeout: 3s
  retry-count: 2
```

When running in production, a higher-precedence property source can change `app.timeout` to `1s`. If no source provides `app.retry-count`, the value `2` in the base configuration file remains in effect.

## 2. Placeholder Syntax

Placeholders allow one configuration value to reference another property. The basic syntax is:

```text
${property-name}
```

If the property might not exist, add a fallback value:

```text
${property-name:default-value}
```

Example in YAML:

```yaml
spring:
  application:
    name: orders-service

app:
  display-name: "${spring.application.name:unnamed-service}"
  region: "${APP_REGION:ap-southeast-1}"
  partner-base-url: "${PARTNER_BASE_URL:https://sandbox.example.com}"
```

The resolution result depends on `Environment` when the application loads configuration:

- If `spring.application.name` has a value, `app.display-name` receives that value. Otherwise, it receives `unnamed-service`.
- If the runtime environment provides `APP_REGION`, that value is used; otherwise, the application uses `ap-southeast-1`.
- If `PARTNER_BASE_URL` is absent, the application connects to the sandbox URL declared as the fallback.

Placeholders can appear in `.properties` files, YAML files, and values injected into Spring through corresponding configuration mechanisms. In YAML, quote placeholder values if the string contains special characters or `:` to avoid ambiguity with YAML syntax.

Placeholders can be nested to create multiple fallback tiers:

```yaml
app:
  service-id: "${APP_SERVICE_ID:${spring.application.name:unknown-service}}"
```

Spring checks `APP_SERVICE_ID` first, then tries `spring.application.name`, and finally falls back to `unknown-service`. Use multi-tier nesting only when the fallback order represents a clear rule; overly deep expressions make tracing a value's origin difficult.

If you write `${app.endpoint}` without `app.endpoint` existing in any configuration source and without declaring a fallback value, resolution can fail with an unresolved placeholder error. This is usually the desired behavior for required properties because the application fails fast instead of running with invalid configuration.

## 3. Referencing Between Properties

A property can be composed from one or more other properties. This avoids repeating hostnames, ports, service names, or URL prefixes in multiple places.

```yaml
app:
  database:
    host: "${DB_HOST:localhost}"
    port: "${DB_PORT:5432}"
    name: orders
    url: "jdbc:postgresql://${app.database.host}:${app.database.port}/${app.database.name}"
```

In the example above, `app.database.url` references `app.database.host`, `app.database.port`, and `app.database.name`. If `DB_HOST` is supplied by the environment, that host value is used to construct the URL. Otherwise, the default host is `localhost`. The same principle applies to service URLs, topic names, storage paths, or other connection parameters.

Placeholders are not restricted to the same file. Once a property exists in `Environment`, another property can reference it regardless of whether its value came from a local configuration file, Config Server, an environment variable, or another property source. The requirement is that the source has been loaded into `Environment` and the property name is spelled accurately.

Reference properties using canonical names, consistently in lowercase kebab-case, such as `app.database.connect-timeout`. Avoid circular references like `service.a: ${service.b}` and `service.b: ${service.a}`. Circular references prevent resolution from completing or produce hard-to-diagnose errors.

## 4. Final Values and Configuration Source Precedence

Spring Boot aggregates configuration sources into `Environment`. When the same key appears in multiple sources, the value from the higher-precedence source is selected. Lower-precedence sources remain useful for base defaults whenever higher-precedence sources omit that key.

For example, suppose base configuration has `app.timeout: 3s`, the `prod` profile file has `app.timeout: 1s`, and the deployment environment sets `APP_TIMEOUT=750ms`. The final value depends on the precedence order of the active property sources. In standard Spring Boot configuration, profile-specific files override non-profile files; environment variables, JVM properties, and command-line arguments also have their own precedence positions in externalized configuration.

With Spring Cloud Config, remote configuration is added to the client's `Environment` as property sources. Override rules between remote and local configuration can be adjusted using properties such as `spring.cloud.config.allowOverride`, `spring.cloud.config.overrideNone`, and `spring.cloud.config.overrideSystemProperties`. Therefore, do not assume local files always override Git configuration, or that Git configuration always beats every other source. Clearly define your system's override policy and check the actual source order whenever a value looks unexpected.

### How Profiles and Labels Affect Value Sources

Spring Cloud Config Server typically returns configuration based on three coordinates: application name, profile, and label. With client name `orders-service`, profile `prod`, and label `main`, the client requests configuration matching that combination. In a Git backend:

- `application.yml` usually holds properties shared across multiple applications.
- `orders-service.yml` holds default properties specific to the application.
- `orders-service-prod.yml` holds configuration specific to the `prod` profile.
- The `main` label selects the Git branch, tag, or revision Config Server reads from.

A modern Spring Boot client can connect to Config Server using the Config Data API:

```yaml
spring:
  application:
    name: orders-service
  cloud:
    config:
      label: main
  config:
    import: "optional:configserver:http://localhost:8888"
```

The `optional:` prefix allows the application to continue starting if Config Server is unreachable. Only use this option when the application can operate safely using the remaining configuration sources. If centralized configuration is mandatory to run, omit `optional:` so connection errors are detected immediately at startup.

You can inspect the data returned by Config Server via an endpoint of the form `/{application}/{profile}/{label}`, for example:

```text
http://localhost:8888/orders-service/prod/main
```

When a placeholder resolves to an unexpected value, check all three coordinates before concluding that the placeholder syntax is wrong.

## 5. Bringing Configuration into Application Code

For a few standalone properties, `@Value` provides a concise way to read values and supports placeholders with fallbacks:

```java
@Component
public class PartnerClientSettings {

    @Value("${app.partner-base-url:https://sandbox.example.com}")
    private URI baseUrl;

    @Value("${app.timeout:3s}")
    private Duration timeout;
}
```

When configuration consists of multiple related properties, group them using `@ConfigurationProperties`. This keeps configuration structure explicit, supports type conversion, and makes validation straightforward.

```java
@ConfigurationProperties(prefix = "app")
@Validated
public class AppProperties {

    private String region = "ap-southeast-1";
    private Duration timeout = Duration.ofSeconds(3);

    public String getRegion() {
        return region;
    }

    public void setRegion(String region) {
        this.region = region;
    }

    public Duration getTimeout() {
        return timeout;
    }

    public void setTimeout(Duration timeout) {
        this.timeout = timeout;
    }
}
```

Register configuration property scanning using `@ConfigurationPropertiesScan` on the application class:

```java
@SpringBootApplication
@ConfigurationPropertiesScan
public class OrdersApplication {
    public static void main(String[] args) {
        SpringApplication.run(OrdersApplication.class, args);
    }
}
```

In this example, `region` and `timeout` have initial values if no matching property is supplied. When configuration is bound, values provided by `Environment` replace those initial values. You can use `@Validated` alongside Jakarta Bean Validation annotations such as `@NotBlank`, `@NotNull`, or `@Min` so the application rejects missing or invalid configuration. For required properties, prefer validation rather than setting a fallback value that might mask deployment mistakes.

## 6. Configuration Changes and Refresh

Property references are resolved when Spring loads configuration or initializes the component consuming the value. When a file in Git changes, Config Server can read the new version, but running instances do not automatically pick up every change just because a commit was created.

In a Spring Cloud system, a refresh event can be triggered on a client via the appropriate Actuator endpoint, or Spring Cloud Bus can broadcast the event to multiple instances. Beans that need to be recreated with new configuration are typically placed in refresh scope using `@RefreshScope`. Management endpoints such as `/actuator/refresh` or `/actuator/busrefresh` must be properly configured and secured; expose only the endpoints needed for operations.

For example, when `app.timeout` changes from `3s` to `1s` in Git, the operational process must ensure the client fetches the right profile and label, the refresh event reaches the instances that need updating, and the component using the timeout picks up the new value. Without a refresh process, an instance may continue using the previously loaded value until it restarts.

## 7. Protecting Secrets When Using Placeholders

Placeholders separate secret values from source code, but the `${...}` syntax itself does not encrypt or protect data. Never commit passwords, tokens, or private keys in plaintext to a configuration Git repository.

Instead, retrieve secret values from a secret manager or your deployment platform's secret management mechanism, and inject them into the runtime environment with least-privilege access. The application can reference a required environment variable, such as `${DB_PASSWORD}`, so startup fails if the secret has not been provided. If using Spring Cloud Config's encryption feature, manage encryption keys separately, restrict access permissions, and ensure secrets never appear in logs or diagnostic output.

Do not set dummy passwords as default values in shared configuration. Fallback values are appropriate for non-sensitive settings that can run safely, such as default timeouts or sandbox endpoints in development environments.

## 8. Diagnosing Incorrect Values

When an application receives an unexpected value, inspect in the following order:

1. **Key name:** check spelling, prefix, and property naming across YAML, placeholders, and Java code.
2. **Configuration source:** identify whether the key is declared in a local file, Git file, environment variable, JVM property, or command-line argument.
3. **Profile and label:** confirm `spring.application.name`, active profiles, and the label requested by the client.
4. **Precedence order:** check which property source is overriding the key and verify Spring Cloud Config's override policy.
5. **Referenced values:** check each key used inside placeholders, fallback values, and potential circular references.
6. **Data type:** verify whether the value can convert to the expected Java type, such as `750ms` to `Duration`.
7. **Refresh:** if configuration was recently changed, verify the client received the refresh event and the consuming bean has been updated.

Sensible default values help applications run reliably when optional configuration is omitted. However, overly broad defaults can hide misspelled keys, wrong profiles, or missing production settings. Explicitly decide which properties may have defaults and which must always be supplied.

## 9. Summary

- Values in configuration files belong to property sources and can be overridden by higher-precedence sources.
- Initial values in `@ConfigurationProperties` are object-level defaults; values after `:` in a placeholder are fallbacks when the key is not found.
- Placeholder `${key}` references a property in `Environment`; `${key:default}` adds a fallback value.
- Multiple properties can be combined to build URLs or derived settings, while avoiding circular references and overly complex nested expressions.
- In Spring Cloud Config, application name, profile, label, and override policy determine which property sources are loaded and which values win.
- Changes in Git require an appropriate refresh workflow; secrets should be sourced from a secret management system rather than stored directly in the repository.

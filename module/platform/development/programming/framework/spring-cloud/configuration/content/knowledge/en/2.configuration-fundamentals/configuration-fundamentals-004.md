# Relaxed Binding and Mapping Property Names to Environment Variables

In a Spring Boot system running across multiple environments, the same setting can appear in several forms: `connect-timeout` in YAML, `connectTimeout` in Java, or `ACME_BILLING_CONNECTTIMEOUT` in an environment variable. Spring Boot supports **relaxed binding** to link these equivalent representations to the same strongly typed property.

This technique is especially useful when an application receives configuration from Spring Cloud Config Server. Config Server distributes property sources by application, profile, and label; Spring Boot merges them into `Environment`, and the binder then maps values into configuration beans. Understanding the naming rules helps operations teams override configuration via environment variables without accidentally introducing unintended keys.

## 1. Distinguishing Property Names from Java Field Names

In configuration files, write property names in **lowercase kebab-case**: lowercase words separated by hyphens. For example:

```yaml
acme:
  billing:
    connect-timeout: 2s
    read-timeout: 5s
    retry:
      max-attempts: 3
```

Java beans can follow standard language camelCase conventions:

```java
@ConfigurationProperties(prefix = "acme.billing")
@Validated
public record BillingProperties(
        @NotNull Duration connectTimeout,
        @NotNull Duration readTimeout,
        @NotBlank String apiKey,
        @Valid Retry retry
) {
    public record Retry(@Min(1) int maxAttempts) {}
}
```

Register the bean using `@ConfigurationPropertiesScan` on the application class or `@EnableConfigurationProperties(BillingProperties.class)`:

```java
@SpringBootApplication
@ConfigurationPropertiesScan
public class BillingApplication {
    public static void main(String[] args) {
        SpringApplication.run(BillingApplication.class, args);
    }
}
```

When the application starts, the binder maps `acme.billing.connect-timeout` to the `connectTimeout` record component. Hyphens in the property name do not need to appear in the Java field name. The binder also converts textual values into target types, such as `2s` into `Duration`, `3` into `int`, and strings into `URI` or enum types if supported by the target type's converter.

`@ConfigurationProperties` is ideal for grouping structured settings with type safety, validation, and metadata. `@Value` suits a few standalone values; however, do not rely on the full relaxed binding mechanism of `@ConfigurationProperties` when using `@Value`. For placeholders, use the canonical property name, such as `@Value("${acme.billing.connect-timeout}")`.

## 2. Rules for Converting Property Names to Environment Variables

Spring Boot maps canonical property names to environment variable names using these rules:

1. Replace each hierarchy dot (`.`) with an underscore (`_`).
2. Remove hyphens (`-`); do not replace hyphens with underscores.
3. Convert the entire name to uppercase.

Examples:

| Canonical Property Name | Environment Variable Name |
| --- | --- |
| `spring.application.name` | `SPRING_APPLICATION_NAME` |
| `acme.billing.connect-timeout` | `ACME_BILLING_CONNECTTIMEOUT` |
| `acme.billing.retry.max-attempts` | `ACME_BILLING_RETRY_MAXATTEMPTS` |
| `logging.level.com.acme` | `LOGGING_LEVEL_COM_ACME` |

A common point of confusion is that underscores in environment variables denote boundaries between property name segments. Thus, `ACME_BILLING_CONNECT_TIMEOUT` is parsed as having an extra `timeout` segment, roughly corresponding to `acme.billing.connect.timeout`; it is not the valid mapping for `acme.billing.connect-timeout`. For properties with hyphens, strip the hyphens when forming environment variables.

Deployment example for the configuration above:

```bash
export ACME_BILLING_CONNECTTIMEOUT=4s
export ACME_BILLING_READTIMEOUT=8s
export ACME_BILLING_APIKEY='secret-from-deployment'
export ACME_BILLING_RETRY_MAXATTEMPTS=5
```

On Windows PowerShell, you can set a variable for the current process using `$env:ACME_BILLING_CONNECTTIMEOUT = '4s'`. The declaration syntax depends on the runtime shell, while the variable name Spring Boot receives still follows the same rules above.

### List Properties

For list elements, treat numeric indices as separate segments surrounded by underscores. For example, `acme.billing.allowed-currencies[0]` maps to `ACME_BILLING_ALLOWEDCURRENCIES_0`:

```bash
export ACME_BILLING_ALLOWEDCURRENCIES_0=VND
export ACME_BILLING_ALLOWEDCURRENCIES_1=USD
```

The binder can use these values to build an indexed list. Verify override rules when the same list is declared across multiple sources: a higher-precedence list can replace the lower-precedence list rather than appending elements. Do not assume elements from YAML, Config Server, and environment variables are always merged into one list.

## 3. Applying This with Spring Cloud Config Client

Suppose Config Server serves configuration from Git for an application named `billing-api`. The Git repository may contain shared configuration alongside application- or profile-specific files:

```text
application.yml
billing-api.yml
billing-api-prod.yml
```

The client declares its application name, profile, and Config Server location in its startup configuration:

```yaml
spring:
  application:
    name: billing-api
  profiles:
    active: prod
  config:
    import: "optional:configserver:http://config-server:8888"
```

If Config Server is required for the application to operate, omit the `optional:` prefix so startup fails when configuration cannot be loaded. You can select a Git label using `spring.cloud.config.label`; for instance, `SPRING_CLOUD_CONFIG_LABEL=release-2026` selects that label if Config Server and the repository define it.

The client sends application name, profile, and label to retrieve an `Environment` from Config Server. Returned property sources are inserted into Spring `Environment` alongside local configuration, environment variables, and other sources. Next, the `@ConfigurationProperties` binder reads properties in canonical form and performs relaxed binding onto the bean.

These two steps have distinct responsibilities:

- **Loading and merging configuration sources** decides which value wins when multiple sources declare the same key.
- **Relaxed binding** decides which name variants can map to the target property.

Relaxed binding does not determine precedence on its own. Precedence depends on the ordering of property sources in Spring `Environment` and the override policy configured on Config Client. Therefore, do not assume environment variables always beat remote configuration in every deployment setup. When a specific precedence rule is needed, verify the source order of the running application and test with the exact Spring Boot and Spring Cloud versions in use.

For example, the same key `acme.billing.connect-timeout` might appear in `billing-api-prod.yml` in Git and in the container variable `ACME_BILLING_CONNECTTIMEOUT`. Both can bind to `BillingProperties.connectTimeout`; the final value comes from whichever property source has higher precedence under the actual configuration.

## 4. Type Conversion and Value Validation

The binder does more than normalize names. It also converts string values into Java types so configuration beans accurately capture domain semantics:

| Java Type | Example Configuration Value | Meaning |
| --- | --- | --- |
| `Duration` | `250ms`, `5s`, `PT5S` | Time interval |
| `DataSize` | `512KB`, `10MB` | Storage or payload size |
| `boolean` | `true`, `false` | Enable or disable a feature |
| `int` | `3` | Retry count |
| `List<String>` | YAML sequence items or indexed variables | List of values |
| `URI` | `https://api.example.com` | Resource address |

Declare validation on configuration beans to catch errors early. For example, `@NotNull` for a required timeout, `@Min(1)` for retry counts, and `@NotBlank` for an API key. When a value fails conversion or violates validation, the application should fail immediately at startup with an error identifying the offending property rather than continuing with invalid configuration.

Placeholders are another way to pull values from the environment:

```yaml
acme:
  billing:
    api-key: ${BILLING_API_KEY:}
```

In this example, Spring resolves the `BILLING_API_KEY` placeholder and falls back to an empty string if the variable does not exist. This is `Environment` placeholder resolution; it differs from the binder mapping the property name `acme.billing.api-key` to `ACME_BILLING_APIKEY`. Pick a consistent approach and avoid declaring the same secret in multiple places.

## 5. Managing Secrets and Configuration Changes

Environment variables are commonly used to inject sensitive data into containers or deployment platforms without committing values directly to Git. However, environment variables can still leak through container definitions, process inspection, logs, or diagnostic tools. Use your platform's secret store or an appropriate secret management mechanism, restrict read access, rotate keys, and never log secret values.

With Spring Cloud Config, the Git repository should hold shareable configuration with an auditable change history. Never commit plaintext passwords, tokens, or private keys. Use an encryption backend or secret manager integration when centralizing secret distribution; restrict access to Config Server and the repository following least-privilege principles.

Changing environment variables of a running process typically requires restarting the process or redeploying the container. Spring Cloud's refresh mechanism can update remote property sources and refresh eligible beans, but it cannot modify the operating system process environment by itself. For configuration from Config Server, enable refresh or Spring Cloud Bus only when the application genuinely requires dynamic updates; verify which beans are rebound or recreated, and clearly identify which settings still require a rollout.

## 6. Verifying Effective Configuration

When a property receives an unexpected value, check in order:

1. Confirm the canonical name expected by the bean, such as `acme.billing.connect-timeout`.
2. Convert the name to an environment variable following the exact rules; for this example, it must be `ACME_BILLING_CONNECTTIMEOUT`.
3. Verify the application uses the expected `spring.application.name`, active profiles, and Config Server label.
4. Check which property sources supply the key and which source has the highest precedence.
5. Verify whether the value converts to the Java type and passes validation.
6. Confirm whether the change requires a restart, a bean refresh, or broadcasting an event via Spring Cloud Bus.

Actuator provides endpoints such as `env` and `configprops` to inspect property sources and bound values. Enable and protect these endpoints with proper authentication, authorization, and data sanitization policies; never expose them on untrusted networks since configuration metadata can reveal system internals.

## 7. Naming Guidelines to Remember

- Use lowercase kebab-case as the canonical naming form in YAML and `@ConfigurationProperties`.
- When converting to environment variables, replace dots with `_`, remove `-`, and uppercase the entire string.
- Use `_0`, `_1`, and so on for list element indices.
- Keep property source precedence separate from property name binding rules.
- Verify profile, label, data type, validation, and restart/refresh requirements whenever configuration changes.
- Keep secrets out of Git, restrict access permissions, and secure diagnostic endpoints.

Following these rules lets development teams keep property names consistent across Java code, YAML, Git, and deployment environments. That makes centralized configuration across multiple Spring Boot applications easier to read, intentionally override, and operate reliably.

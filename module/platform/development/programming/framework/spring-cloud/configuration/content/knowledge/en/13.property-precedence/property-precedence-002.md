# Ordering Between Local Files, Imported Sources, and Profile-Specific Configuration

When Spring Boot receives the same configuration key from multiple places, the value used depends on the precedence order of `PropertySource` entries in the `Environment`. For a Spring Cloud Config Client, common sources include the local `application.yml`, profile-specific files, data imported from Config Server, environment variables, system properties, and command-line arguments. Understanding this order accurately helps explain why a value in Git differs from the value the application is actually using.

There is no simple rule that "remote configuration always wins" or "local configuration always wins." You must distinguish the ordering among Config Data documents, profile-specific rules, import ordering, and sources outside Config Data such as environment variables or the command line.

## 1. How Does the Spring Environment Choose a Value?

The Spring `Environment` holds a list of `PropertySource` entries. When the application requests a key's value, Spring searches the sources in precedence order; the first (highest-precedence) source that contains that key determines the returned value.

For example, the same key declared across three sources:

```yaml
# application.yml
acme:
  billing:
    connect-timeout: 2s
```

```yaml
# application-prod.yml
acme:
  billing:
    connect-timeout: 3s
```

```bash
ACME_BILLING_CONNECTTIMEOUT=5s
```

If the environment variable is added to the `Environment` with higher precedence than Config Data, the application uses `5s`. Without the environment variable, the `prod` profile document can override the base document and supply `3s`.

What you need to check is **which source comes first in the Environment**, not just which file contains the key. Having a value in a file does not mean it is the source ultimately selected.

## 2. Spring Boot's General Precedence Order

Spring Boot includes many configuration sources outside Config Data. Under the general precedence order, sources such as command-line arguments, `SPRING_APPLICATION_JSON`, system properties, and environment variables can typically override values in configuration files. Test sources and properties set directly in a test application can also take higher precedence depending on context.

The following table provides guidance during investigation; the full order also includes sources such as JNDI, servlet context, `@PropertySource`, and test property sources:

| Source | Example | Common Role |
| --- | --- | --- |
| Command-line arguments | `--acme.billing.connect-timeout=6s` | Overrides when running a specific process |
| `SPRING_APPLICATION_JSON` | JSON passed via environment variable or system property | Supplies multiple properties in a single payload |
| JVM system properties | `-Dacme.billing.connect-timeout=6s` | Configuration per Java process |
| OS environment variables | `ACME_BILLING_CONNECTTIMEOUT=5s` | Configuration per container, host, or deployment platform |
| Config Data | `application.yml`, profile-specific files, and imported config | Default, environment-specific, and Config Server configuration |
| Default properties | `SpringApplication.setDefaultProperties(...)` | Lowest-priority fallback values |

This is a reference guide, not a replacement for the official documentation for every application type. When a test framework, servlet environment, or `@PropertySource` is present, additional sources may participate in the order. Inspect the `Environment` of the actual running process if you need a definitive conclusion.

## 3. Ordering Between application.yml and Profile-Specific Files

Spring Boot loads the base configuration document and the documents for active profiles. Profile-specific documents have higher precedence than profile-unspecific documents within the same configuration location group.

For example:

```yaml
# application.yml
acme:
  billing:
    connect-timeout: 2s
    currency: VND
```

```yaml
# application-prod.yml
acme:
  billing:
    connect-timeout: 4s
```

When `prod` is active:

- `acme.billing.connect-timeout` gets `4s` from `application-prod.yml`.
- `acme.billing.currency` still gets `VND` from `application.yml` because the profile document does not declare this key.

A profile-specific document only overrides overlapping keys. Other keys continue to be inherited from lower-precedence sources.

If multiple profiles are activated, the profile order matters. For example, `spring.profiles.active=prod,cloud` applies a last-wins rule for overlapping properties; configuration from a profile evaluated later can override configuration from an earlier profile. Keep profile ordering consistent across deployment environments.

## 4. Where Are Imported Sources Placed in the Config Data Order?

With the Config Data API, a document can import another source using `spring.config.import`. The imported document is processed as part of Config Data and is placed immediately beneath the document that declares the import in processing order. Consequently, values from the imported source have higher precedence than the document that declared the import.

Example Config Client `application.yml`:

```yaml
spring:
  application:
    name: billing-api
  config:
    import: "configserver:http://config-server:8888"

acme:
  billing:
    connect-timeout: 2s
```

Suppose Config Server returns:

```yaml
acme:
  billing:
    connect-timeout: 4s
    currency: VND
```

Values from the imported Config Server source can override `connect-timeout: 2s` in the document declaring the import. `currency` is added to the `Environment` even though it is absent from the local file.

This rule applies at the importing document level. If the application has multiple documents, multiple locations, or multiple profiles, the final order also depends on where the import is declared and the order in which Config Data was loaded. Therefore, whenever you need to know where a specific key is coming from, inspect the actual property source list.

## 5. Ordering Among Multiple Imported Sources

An application can import multiple Config Data sources. Declaration order matters when multiple sources provide the same key. Imports are processed in the order they appear; an import processed later can take higher precedence than an earlier import within the same declaration context.

Example illustrating two locations:

```yaml
spring:
  config:
    import:
      - "optional:configserver:http://config-primary:8888"
      - "optional:configserver:http://config-secondary:8888"
```

If both locations supply the same key, do not infer the outcome merely from the order of server names. Verify the property source order produced by the Config Data loader for your Spring Boot and Spring Cloud versions. In production, avoid importing multiple independent Config Servers without a clear policy on which source is authoritative.

With a single Config Server, it is usually best to keep one clear import location and let the server manage merging Git/composite repositories. That keeps backend precedence managed in one place and makes the client easier to observe.

## 6. Combining Local Files, Config Server, and Profiles

A project may use a local file for initial connection details, Config Server for centralized configuration, and profile-specific files for environment-specific additions. For example:

```yaml
# application.yml
spring:
  application:
    name: billing-api
  config:
    import: "configserver:http://config-server:8888"

acme:
  billing:
    connect-timeout: 2s
    currency: VND
```

```yaml
# application-prod.yml
acme:
  billing:
    currency: USD
    local-diagnostic-mode: false
```

```yaml
# Config Server: billing-api-prod.yml
acme:
  billing:
    connect-timeout: 4s
    retry:
      max-attempts: 5
```

The local base file declares the import and default values. Config Server supplies centralized keys for `billing-api` and the requested profile. The local profile-specific file adds values intended for the `prod` profile. How these sources coexist depends on Config Data locations and import order; do not deduce the result solely from reading three separate YAML snippets.

When deploying, inspect at least the keys that overlap among the three places. If `currency` appears in both local profile-specific and remote profile-specific configuration, only one source can win; that source must be verified via the application's `Environment` rather than assuming that the `*-prod.yml` filename determines precedence.

## 7. Sources Outside Config Data Can Override Remote Configuration

Even when Config Server wins over the local document declaring the import, sources with higher precedence than Config Data can still alter the final value.

For example:

```bash
export ACME_BILLING_CONNECTTIMEOUT=8s
```

Or when launching the JVM:

```bash
java -Dacme.billing.connect-timeout=7s -jar billing-api.jar
```

Command-line arguments:

```bash
java -jar billing-api.jar --acme.billing.connect-timeout=9s
```

When these sources are active and no special rule changes their order, they can override the `4s` value returned by Config Server. This is useful for intentional overrides during a single deployment or test, but it can also cause discrepancies if stale environment variables remain in a container.

Do not immediately try to fix a wrong value by editing Git. First check environment variables, JVM arguments, command-line arguments, and JSON configuration to see if a higher-precedence source is supplying the value.

## 8. How to Inspect the Actual Source and Value

### Inspecting the Config Server Response

Call the endpoint with the exact application, profile, and label:

```bash
curl -sS "http://localhost:8888/billing-api/prod/main"
```

Read `name`, `profiles`, `label`, `version`, and `propertySources`. This response shows which sources Config Server returns and their order, but it does not include all local sources, OS environment variables, or command-line arguments on the client.

### Inspecting the Spring Environment

If Actuator is enabled and properly secured, the `env` endpoint can show which source provides a property. For example:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,env
```

Then query `/actuator/env/acme.billing.connect-timeout` in an environment authorized for diagnostics. This endpoint can reveal source names or sensitive values; do not expose it on untrusted networks and keep appropriate masking policies in place.

In code, you can inspect the final value using `Environment`:

```java
@Component
public class ConfigurationProbe {
    private final Environment environment;

    public ConfigurationProbe(Environment environment) {
        this.environment = environment;
    }

    public Duration connectTimeout() {
        return environment.getProperty(
                "acme.billing.connect-timeout",
                Duration.class,
                Duration.ofSeconds(2)
        );
    }
}
```

Log only non-sensitive values. Never log tokens, passwords, private keys, or the entire `Environment`.

## 9. Precedence and @ConfigurationProperties

`@ConfigurationProperties` binds from `Environment` after Config Data has been loaded. The binder does not decide which file wins; it receives the value that `Environment` has already resolved according to precedence order.

For example:

```java
@ConfigurationProperties(prefix = "acme.billing")
@Validated
public record BillingProperties(
        @NotNull Duration connectTimeout,
        @Min(1) int retryMaxAttempts,
        @NotBlank String currency
) {}
```

If the bean receives a `connectTimeout` different from the value in Git, check in this order:

1. Does the Config Server response contain the expected key and value?
2. Is the Config Client importing the right server, application, profile, and label?
3. Does another local profile-specific document or import declare the same key?
4. Is an OS environment variable, JVM system property, `SPRING_APPLICATION_JSON`, or command-line argument overriding it?
5. Could data types and validation be causing the value to be rejected or converted unexpectedly?

## 10. Common Errors

| Symptom | Cause to Check |
| --- | --- |
| Local value does not override Config Server value | The imported source is placed at higher precedence than the importing document |
| Profile-specific value is not applied | Profile is not active, filename is wrong, or the profile requested from Config Server differs from expected |
| Value from one profile overrides another profile | Active profile order and last-wins rule |
| Config Server response is right, but the app uses a different value | OS environment, system property, command line, or another Config Data source overrides it |
| Value differs between local and production | Environment variables, profiles, import URIs, labels, or source order differ |
| Key disappears after adding an import | The new source does not provide the key, optional config was skipped, or the document/profile was not loaded |

When diagnosing, capture both the Config Server response and the final source in the Config Client. These two pieces of data answer two different questions: what the server distributed, and which value the application selected after merging all sources.

## 11. Precedence Governance Workflow in a Multi-Application Environment

1. Use `application.yml` for base configuration and declare Config Data imports in a clear location.
2. Use profile-specific files for genuine differences by environment or runtime capabilities.
3. Put shared configuration and application-specific configuration in Config Server; standardize profiles and labels across services.
4. Limit declaring the same key across multiple sources unless there is an explicit reason to override.
5. Define which sources are permitted to override via environment variables or command-line arguments in each environment.
6. Verify `Environment` and Config Server responses whenever changing import structure or profiles.
7. Secure diagnostic endpoints and keep secret values out of logs.

A convention table can help the team avoid conflicts:

| Property Group | Recommended Source | Rule |
| --- | --- | --- |
| Safe default values | `application.yml` | Used as an intentional fallback |
| Values shared across services | Config Server `application.yml` | Reviewed and released centrally |
| Service-specific values | Config Server `<application>.yml` | Managed by the service-owning team |
| Environment-specific values | Profile-specific config | Override only keys that differ by environment |
| Temporary deployment values | Environment variable or command line | Time-bounded, recorded in deployment metadata |
| Secrets | Secret manager or Vault | Never commit to Git or logs |

## 12. Pre-Release Verification Checklist

- [ ] Confirm the correct `spring.application.name`, active profiles, and Config Server label.
- [ ] Check the placement of `spring.config.import` and the order of imported locations.
- [ ] List keys duplicated across local base, local profile-specific, and remote property sources.
- [ ] Confirm profile precedence rules when multiple profiles are active.
- [ ] Check container environment variables, JVM system properties, and command-line arguments.
- [ ] Compare the Config Server response against the final values in the Spring `Environment`.
- [ ] Verify `@ConfigurationProperties` beans and validation.
- [ ] Protect Actuator, logs, and sensitive configuration data.

Precedence is only easy to operate when the team knows that each key has a primary owning source and every override is intentional. Combining an understanding of local documents, imported sources, profile-specific configuration, and sources outside Config Data ensures your Spring Boot application receives consistent configuration while shortening the time needed to trace why an effective value differs from Git.

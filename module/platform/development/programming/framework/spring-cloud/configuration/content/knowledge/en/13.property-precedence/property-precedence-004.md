# Distinguishing Config Server Precedence from Client-Side Precedence

When the same property is declared in multiple places, the value used by the application depends on the precedence order of the configuration sources. With Spring Cloud Config, you must analyze two separate layers: the order of `propertySources` that Config Server aggregates from its backend, and the order of sources in the Config Client's `Environment` after receiving the remote configuration.

These two layers are related, but they are not the same. Config Server only returns the sources its backend provides for a given application, profile, and label. The client then combines those remote sources with local configuration, environment variables, JVM system properties, and command-line arguments according to Spring Boot's configuration loading mechanism and Spring Cloud Config's override policy. Therefore, the value in the Config Server response is not necessarily the final value read by a bean in the application.

## 1. Two Layers of Precedence

```mermaid
flowchart TD
    A[Git / JDBC / Vault / other backend] --> B[Config Server Environment]
    B --> C[Remote propertySources in precedence order]
    C --> D[Config Client Environment]
    E[Local application.yml and profile files] --> D
    F[Environment variables] --> D
    G[JVM system properties] --> D
    H[Command-line arguments] --> D
    D --> I[Effective value when the application reads the property]
```

**The Config Server layer** answers the question: among the remote sources found by the server, which source wins when multiple sources declare the same key?

**The Config Client layer** answers the question: once remote property sources are placed into the Spring `Environment` alongside local and startup-time sources, which value wins?

When investigating an unexpected value, identify which layer causes the discrepancy first. If the Config Server response itself is wrong, inspect the backend, application, profile, label, and remote source order. If the response is right but the client uses a different value, inspect the override policy and client-side property sources.

## 2. Precedence Among Sources at Config Server

Config Server reads configuration using three routing parameters:

```text
/{application}/{profile}/{label}
```

Example:

```bash
curl "http://localhost:8888/order-service/prod/main"
```

Suppose the repository contains the following files and each declares the same key `orders.timeout`:

```yaml
# application.yml
orders:
  timeout: 2s
```

```yaml
# application-prod.yml
orders:
  timeout: 3s
```

```yaml
# order-service.yml
orders:
  timeout: 4s
```

```yaml
# order-service-prod.yml
orders:
  timeout: 5s
```

Config Server returns an `Environment` containing a `propertySources` list. Abbreviated example:

```json
{
  "name": "order-service",
  "profiles": ["prod"],
  "label": "main",
  "propertySources": [
    {
      "name": ".../order-service-prod.yml",
      "source": { "orders.timeout": "5s" }
    },
    {
      "name": ".../order-service.yml",
      "source": { "orders.timeout": "4s" }
    },
    {
      "name": ".../application-prod.yml",
      "source": { "orders.timeout": "3s" }
    },
    {
      "name": ".../application.yml",
      "source": { "orders.timeout": "2s" }
    }
  ]
}
```

In an `Environment`'s `propertySources` list, an earlier source has higher precedence than a later source when both contain the same key. In the example response, the resolved remote value for `orders.timeout` is `5s`. Keys present only in later sources are still inherited; only overlapping keys require resolution by order.

The actual order depends on the backend, profiles, search paths, repository configuration, and Spring Cloud Config version. Do not infer the winning value solely from filenames. Inspect the `propertySources` list that the server actually returns.

### 2.1. Backends and Composite Repositories

With a Git backend, the server searches for files matching the application/profile in the selected repository and label. With JDBC, Vault, or other backends, how property sources are constructed can differ. When using a composite environment repository to combine multiple backends, the order of the component repositories also affects the order of remote sources. Configure the order explicitly and inspect the response after making changes.

A composite repository does not remove per-property-source precedence rules. When multiple backends return the same key, the backend with higher precedence in the composite configuration supplies the winning value. It does not depend on arbitrary database query order or backend startup order.

## 3. The Config Server Response Is Not the Client's Complete Environment

After the Config Client receives the remote `Environment`, Spring Boot may also include sources such as:

- `application.yml` and `application-{profile}.yml` packaged with the application.
- Environment variables from the host, container, or deployment platform.
- JVM system properties passed via `-D`.
- Command-line arguments when launching the application.
- Other configuration sources added by Spring Boot, frameworks, or the application.

These sources are organized within the Spring `Environment`. When multiple sources contain the same key, the source with higher precedence in the `Environment` determines the lookup value. The exact ordering of local sources follows Spring Boot's rules and how the Config Client loads remote configuration.

With the Config Data API, clients typically declare the remote source via `spring.config.import`. Remote property sources are integrated during Config Data loading. Spring Cloud Config also provides flags that let the remote source control the degree to which local sources can override. Therefore, do not apply a generic ordering list while ignoring the Spring Boot version, bootstrap mechanism, or project override policy.

## 4. Spring Cloud Config's Default Override Policy

By default, remote property sources from Config Server are placed at higher precedence than local configuration so centralized configuration can control application values. If you want local configuration to override remote values, the remote configuration itself must grant permission via `spring.cloud.config.allowOverride=true`.

Common control flags:

| Property | Meaning |
|---|---|
| `spring.cloud.config.allowOverride` | Allows client sources to override remote properties according to the detailed policy below |
| `spring.cloud.config.overrideNone` | When `true`, allows all client-side property sources to override remote properties |
| `spring.cloud.config.overrideSystemProperties` | When `false`, system sources such as environment variables, JVM system properties, and command-line arguments can override remote properties, while local config files do not automatically take precedence |

Set `allowOverride` in the remote configuration supplied by Config Server, for example:

```yaml
# application-prod.yml in the Config Repository
spring:
  cloud:
    config:
      allowOverride: true
      overrideNone: true
```

With this configuration, local sources are allowed to override remote properties. If you only want system sources such as environment variables, JVM system properties, and command-line arguments to override, you can use:

```yaml
spring:
  cloud:
    config:
      allowOverride: true
      overrideSystemProperties: false
```

`allowOverride` must be placed in the remote property source; setting it in the local `application.yml` does not grant override permission to the client. These flags affect how the remote property source is placed in the `Environment`, so verify the actual outcome on the client after changing them. Avoid enabling broader overrides than needed: a stale environment variable can cause instances reading the same Git label to use different values.

## 5. Example: Same Key Across Multiple Sources

Suppose Config Server returns:

```yaml
orders:
  timeout: 5s
```

The client has local configuration:

```yaml
# Client's application-prod.yml
orders:
  timeout: 6s
```

The deployment environment also sets:

```text
ORDERS_TIMEOUT=7s
```

And the application is launched with:

```bash
java -jar order-service.jar --orders.timeout=9s
```

The existing values are:

| Source | Value |
|---|---:|
| Config Server remote | `5s` |
| Client `application-prod.yml` | `6s` |
| Environment variable | `7s` |
| Command-line argument | `9s` |

The outcome must be analyzed according to the override policy:

- **Default:** the remote source retains precedence per Spring Cloud Config policy; the local file, environment variable, and command-line argument do not automatically beat the remote source.
- **`allowOverride=true`, `overrideNone=true`:** local sources are allowed to override remote values. When multiple local sources declare the key, Spring Boot continues to apply their precedence order; command-line arguments typically take higher precedence than environment variables and configuration files.
- **`allowOverride=true`, `overrideSystemProperties=false`:** system properties, environment variables, and command-line arguments are allowed to override remote values; local config files do not automatically beat remote values.

This example illustrates override scoping and does not replace inspecting the `Environment` of the running application instance. If multiple local sources contain the key, confirm the winning source via Actuator or a controlled check inside the application.

## 6. Inspecting the Config Server Layer

First, call the Environment endpoint with the exact application, profile, and label:

```powershell
$remote = Invoke-RestMethod `
    -Method Get `
    -Uri "http://localhost:8888/order-service/prod/main"

$remote | Select-Object name, profiles, label, version
```

Print the sources containing `orders.timeout` in the order returned by the server:

```powershell
foreach ($source in $remote.propertySources) {
    $property = $source.source.PSObject.Properties["orders.timeout"]
    if ($null -ne $property) {
        [PSCustomObject]@{
            Source = $source.name
            Value = $property.Value
        }
    }
}
```

Verify that:

1. `name` matches the requested application.
2. `profiles` matches the expected profiles.
3. `label` matches the branch/tag/ref or backend label.
4. `version` matches the expected commit if provided by the backend.
5. `propertySources` contains the expected sources and the higher-precedence source appears first.

If the value is already wrong here, check the backend, files, query, profile, label, search paths, or composite repository order. There is no need to investigate client-side environment variables at this step.

## 7. Inspecting the Config Client Layer

To view values after remote and local sources have been combined, you can use Spring Boot Actuator. Add the Actuator dependency and expose the `env` endpoint in a protected environment:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,env
  endpoint:
    env:
      show-values: when-authorized
```

Query information for the specific key:

```bash
curl "http://localhost:8080/actuator/env/orders.timeout"
```

The endpoint can show the property source list, which source contains the key, and the value selected by the Spring `Environment`, depending on permissions and the `show-values` setting. If the value is masked, you can still compare source names or create an internal check that only returns non-sensitive values.

Do not expose `/actuator/env` publicly. The endpoint can reveal internal configuration and sensitive information. Restrict network access, enable authentication/authorization, expose values only to authorized users, and avoid using `show-values: always` in production.

### 7.1. Inspecting Bound Beans

The Spring `Environment` shows the property lookup result. Beans consuming configuration can bind via `@Value` or `@ConfigurationProperties`:

```java
import java.time.Duration;

import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "orders")
public record OrderProperties(Duration timeout) {
}
```

Register properties with `@ConfigurationPropertiesScan` or `@EnableConfigurationProperties`. If Actuator shows the right value but the bean behaves differently, check the prefix, key name, type conversion, and whether the bean cached the value at startup. Some components copy properties into a connection pool or HTTP client at startup and do not automatically change when the `Environment` updates.

## 8. Troubleshooting by Scenario

| Symptom | Layer to Check First | Investigation Direction |
|---|---|---|
| Config Server returns the wrong value | Config Server | Check application/profile/label, backend, `propertySources`, and source order |
| Config Server is right, but client `env` differs | Config Client | Check `allowOverride`, `overrideNone`, `overrideSystemProperties`, and local sources |
| Client `env` is right, but the bean uses a different value | Binding/runtime | Check binding mechanism, code defaults, bean creation timing, and initialized resources |
| Only some instances use a different value | Per-instance environment | Compare profile, label, environment variables, JVM args, and command line across instances |
| After refresh, Environment changes but behavior does not | Bean lifecycle | Check `@RefreshScope`, rebinding, and whether the library supports reconfiguration |

A useful diagnostic workflow:

1. Record the key, application, profile, and label under investigation.
2. Call Config Server and identify the remote value and winning property source.
3. Check the override policy provided by the remote configuration.
4. Inspect property sources and effective values on the client.
5. Compare environment variables, JVM system properties, and command-line arguments across instances.
6. Verify bean binding and runtime resources using the value.
7. Record the commit/label, remote value, client value, and winning source for traceability.

## 9. Principles for Designing an Override Policy

- Use Config Server as the centralized source of truth for values that must remain consistent across multiple applications.
- Enable local overrides only when there is a clear need, such as operational parameters supplied per instance by the deployment platform.
- Place `allowOverride` in remote configuration and review changes to it as a security/operational policy.
- Do not use environment variables to silently override critical keys without a management and observability process.
- Separate required configuration from default values; validate keys and data types at application startup.
- Protect Actuator `env`, and keep secrets out of logs and diagnostic responses.
- Verify both the server response and the client `Environment` after changing backends or override policies.

When you clearly separate the ordering of remote `propertySources` from the ordering of the full client `Environment`, you can pinpoint exactly which layer alters a value. Config Server explains how remote configuration is resolved; Config Client shows how remote values interact with local sources to produce the value the application actually uses.

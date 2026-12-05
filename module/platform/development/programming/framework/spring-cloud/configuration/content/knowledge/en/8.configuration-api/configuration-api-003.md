# Distinguishing Source Order in the Response from Final Client Values

When calling Config Server, the Environment response can contain multiple `propertySources` declaring the same key. The order of these sources indicates which source takes precedence when Config Server resolves data from the repository. However, the Config Server response only describes the remote configuration returned by the server; it does not reflect the entire `Environment` of the client application.

On the client side, Spring can also receive local configuration, environment variables, JVM system properties, command-line arguments, and other sources. Spring Cloud Config's override policy determines how remote configuration and local configuration are ordered relative to each other. Therefore, it is necessary to distinguish two questions: how Config Server resolved remote configuration, and which value the application ultimately reads.

## 1. Two Layers to Inspect

The process has two separate layers:

1. **Resolution at Config Server:** the server reads Git by application, profile, and label, then returns an Environment containing metadata and the `propertySources` list.
2. **Aggregation at Config Client:** the client places remote property sources into Spring `Environment` alongside the application's other configuration sources. Spring selects values according to the precedence order of the entire Environment.

```mermaid
flowchart TD
    G[(Git repository)] --> S[Config Server]
    S -->|Environment JSON| R[Resolved remote propertySources]
    R --> C[Config Client Environment]
    L[Local application.yml / profile files] --> C
    E[Environment variables] --> C
    J[JVM system properties] --> C
    A[Command-line arguments] --> C
    C --> P[Final value when application reads property]
```

The Config Server response helps answer which remote source was selected. To know the value used by beans, you must examine the Environment after the client has aggregated all sources and applied the override policy.

## 2. `propertySources` Order in the Config Server Response

The Environment endpoint typically has the form:

```text
/{application}/{profile}/{label}
```

Example:

```bash
curl "http://localhost:8888/order-service/prod/main"
```

Suppose the repository has the following files:

```text
config-repo/
├── application.yml
├── application-prod.yml
├── order-service.yml
└── order-service-prod.yml
```

Each file declares the same `orders.timeout` key to illustrate overriding:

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

With a typical Git configuration, the Environment response might contain sources in descending order of precedence as follows:

```json
{
  "name": "order-service",
  "profiles": ["prod"],
  "label": "main",
  "version": "<git-commit-id>",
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

This is a condensed response for illustration, not a fixed JSON format for every backend or version. Actual source names can be Git URLs, file paths, or names provided by the repository implementation. In Config Server's `propertySources` list, an earlier source has higher precedence than a later source when both contain the same key.

In the example, the selected remote value for `orders.timeout` is `5s` from `order-service-prod.yml`. The values `4s`, `3s`, and `2s` still appear in lower-precedence sources but do not win when that key is looked up. Keys that appear only in lower-precedence sources can still be inherited.

The actual order depends on how the backend combines configuration, the requested profiles, search paths, composite repositories, and server configuration. Read the actual response to confirm rather than relying on file names or an order remembered from another example.

## 3. Why Might the Final Value on the Client Differ?

Config Server only knows about the configuration sources it retrieves and aggregates. The client has additional sources, for example:

- `application.yml` and `application-prod.yml` packaged inside the client artifact.
- Process or container environment variables.
- JVM system properties passed with `-D`.
- Application command-line arguments.
- Configuration JSON or sources added by frameworks, libraries, or application code.
- Default values in `@Value`, `@ConfigurationProperties`, or program logic.

Each source has its own position in Spring `Environment`. When multiple sources declare the same key, the higher-precedence source is used when the application reads the value. Because remote configuration is integrated via Config Data or the bootstrap mechanism, the relative position of remote and local sources also depends on the loading mechanism and override policy.

For example, Config Server returns `orders.timeout=5s`. At the same time, the client might be launched with environment variable `ORDERS_TIMEOUT=7s` or command-line argument `--orders.timeout=9s`. The final value cannot be concluded solely from Config Server JSON; you must check the client's actual property source order and enabled overrides.

## 4. Spring Cloud Config Override Policy

By default, remote property sources are protected from being overridden by local configuration. If you want to allow local configuration to override remote values, Config Server needs to send override control flags in the remote configuration. These flags should not be placed only in a local client file expecting the server to change how it distributes sources.

Commonly used properties:

| Property | Meaning |
|---|---|
| `spring.cloud.config.allowOverride` | Allows client-side configuration sources to override remote configuration according to the policy below |
| `spring.cloud.config.overrideNone` | When `true`, allows local property sources to override remote properties |
| `spring.cloud.config.overrideSystemProperties` | When `false`, system sources such as system properties, environment variables, and command-line arguments can override remote properties, while local configuration files do not automatically take precedence |

Example of remote configuration allowing local sources to override:

```yaml
# application-prod.yml in the Git config repository
spring:
  cloud:
    config:
      allowOverride: true
      overrideNone: true
```

Another option is to allow only system sources to override, while local configuration files remain in a controlled order:

```yaml
spring:
  cloud:
    config:
      allowOverride: true
      overrideSystemProperties: false
```

`allowOverride` needs to be placed in a remote property source so the Config Client receives this directive. How combinations of flags affect the position of remote property sources must be verified against the Spring Cloud Config version in use. Do not enable broad overrides without a clear operational need: a leftover environment variable or stale local file can cause instances to behave differently even when pulling the same Git label.

## 5. Example Comparing Remote Value and Client Value

Suppose Config Server returns:

```yaml
orders:
  timeout: 5s
```

The client has an `application-prod.yml` file:

```yaml
orders:
  timeout: 6s
```

And the process is deployed with an environment variable:

```text
ORDERS_TIMEOUT=7s
```

The result can be analyzed by policy:

| Policy | Remote property | Local file | Environment variable | What to Verify |
|---|---:|---:|---:|---|
| Default, disallow local override | `5s` | `6s` | `7s` | Remote source retains precedence per Config Client policy |
| `allowOverride=true`, `overrideNone=true` | `5s` | `6s` | `7s` | Local sources can override remote; identify the highest source in Environment |
| `allowOverride=true`, `overrideSystemProperties=false` | `5s` | `6s` | `7s` | System property/environment/command line allowed to override; local file does not automatically beat remote |

The table above describes override scope and does not replace inspecting the actual Environment. System sources have their own precedence order in Spring Boot; if multiple sources are allowed to override, the higher source in Environment determines the outcome. Additionally, the data type and binding mechanism must be compatible with the selected value.

## 6. Inspecting Remote Sources via Config Server

First, fetch the Environment from Config Server:

```powershell
$remote = Invoke-RestMethod `
    -Method Get `
    -Uri "http://localhost:8888/order-service/prod/main"

$remote | Select-Object name, profiles, label, version
```

Print only the sources containing `orders.timeout`:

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

The result helps identify which file the remote value came from and the source order returned by the server. This is the server-side check; it does not yet include the client's environment variables and local files.

## 7. Inspecting the Final Environment on the Client

To see the value after all sources have been aggregated, the application can use Spring Boot Actuator. Add the Actuator dependency and expose the `env` endpoint in the development environment:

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

After starting the client, request information for a specific key:

```bash
curl "http://localhost:8080/actuator/env/orders.timeout"
```

Or in PowerShell:

```powershell
Invoke-RestMethod "http://localhost:8080/actuator/env/orders.timeout" |
    ConvertTo-Json -Depth 20
```

The `env` endpoint can show the property sources, the source containing the key, and the value Spring Environment currently selects. Value visibility depends on the `show-values` configuration, access permissions, and Spring Boot version. If the response masks values, you can still inspect source names or use an internal diagnostic endpoint that only returns non-sensitive values.

Do not expose `/actuator/env` publicly. This endpoint can leak internal configuration and sensitive metadata. In shared environments, restrict network access, authentication, and authorization; only display values to authorized users. Avoid enabling `show-values: always` in production.

## 8. Verifying the Value Actually Used by Beans

Environment shows the result of Spring-level property lookup. To confirm that a bean receives the right data type and value, you can use `@ConfigurationProperties`:

```java
import java.time.Duration;

import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "orders")
public record OrderProperties(Duration timeout) {
}
```

Register it with `@ConfigurationPropertiesScan` or `@EnableConfigurationProperties(OrderProperties.class)`, then inject `OrderProperties` into the consuming component. You can log a non-sensitive value at startup or expose an internal health/info indicator to confirm the bound value. For secrets, only check presence/absence or an appropriate fingerprint; do not write secrets to logs or responses.

If `/actuator/env/orders.timeout` displays the expected value but the bean behaves differently, check:

- Whether the bean binds the right prefix and property name.
- Whether the value is converted to the right type and unit.
- Whether the bean holds a copy of the value from initialization or has been refreshed/rebound.
- Whether downstream components re-read the configuration or copied the value into a client, pool, or resource at startup.
- Whether code logic overwrites the value itself or applies a different default.

## 9. Diagnostic Workflow When the Two Values Differ

When the Config Server response and client behavior do not match, proceed in this order:

1. **Verify the request:** check application, profile, and label in the URL; verify `name`, `profiles`, `label`, `version` in the response.
2. **Verify remote sources:** read `propertySources`, find the key, and note the first source containing that key.
3. **Verify override policy:** check the `allowOverride`, `overrideNone`, and `overrideSystemProperties` flags in remote configuration.
4. **Verify client sources:** check the Actuator `env/{property}` endpoint or equivalent diagnostics to see the winning source.
5. **Verify runtime binding:** check the bean, data type, creation timing, and refresh mechanism.
6. **Record the findings:** save the Git label/commit, remote value, client value, and winning source for traceability.

Some common scenarios:

- **Remote value is right, but client value differs:** there is a local override, environment variable, system property, or command-line argument.
- **Config Server returns the right value, but the bean still uses the old value:** the bean was created earlier and does not support rebind/refresh.
- **Instances have different values:** environment variables or launch parameters differ, instances use different profiles/labels, or refresh has not been distributed uniformly.
- **Actuator does not display values:** `show-values` is masking data or the caller lacks permission; do not open the endpoint widely just for convenience.
- **Key not found in remote sources:** the key is in a file not read by the server, wrong application/profile/label, or not yet committed to the Git ref.

## 10. Operational Principles

- Treat the Config Server response as the resolution result of the remote repository, not the client's complete runtime configuration.
- Read the actual `propertySources` order to know which remote source has higher precedence.
- Set a clear override policy and only open override permissions when there is a valid reason.
- Use Actuator `env` or an equivalent tool to inspect the client-side Environment; secure the endpoint and mask sensitive values.
- Also inspect bean binding and runtime resources when application behavior does not match Environment.
- Record the label/commit alongside the winning source when changing production configuration to enable investigation and rollback.

When separating the remote `propertySources` order from the order of the entire client `Environment`, finding why a key has an unexpected value becomes systematic. Config Server tells you how data from the configuration repository is resolved; Config Client tells you which value actually wins after applying local sources and override policies.

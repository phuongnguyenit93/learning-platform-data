# allowOverride, overrideNone, and overrideSystemProperties in Legacy Bootstrap

A Spring Cloud Config Client can receive configuration from Config Server alongside local Spring Boot sources such as `bootstrap.yml`, `application.yml`, environment variables, JVM properties, and command-line arguments. In the legacy **bootstrap context** mechanism, remote configuration is placed into the `Environment` with high precedence so the server can control shared values. When certain local sources need to override remote configuration, Spring Cloud Config provides three properties: `allowOverride`, `overrideNone`, and `overrideSystemProperties`.

These three properties work together to determine the precedence position of the remote property source relative to local sources. Understanding where they must be declared and how each one behaves helps operations teams enforce configuration policy—for example, allowing production environment variables to override a remote value while keeping local configuration files under Config Server control.

## 1. Bootstrap Context and Remote Property Sources

In the legacy model, Spring Cloud Config Client uses a bootstrap context to fetch configuration from Config Server before finishing the main application context. The client typically declares the Config Server address and application name in `bootstrap.yml`:

```yaml
spring:
  application:
    name: orders-service
  cloud:
    config:
      uri: http://config-server:8888
```

The bootstrap context initiates fetching remote configuration. Config Server returns an `Environment` containing `PropertySource` entries; the client adds those sources to the application's `Environment`. Alongside remote sources, the application may still have local configuration such as:

```yaml
# Client's application.yml
app:
  payment:
    timeout: 5s
```

When `app.payment.timeout` exists in both remote configuration and `application.yml`, Spring must select one value according to property source precedence. Spring Cloud Config's default policy protects the remote source: local property sources do not automatically override the remote property source. The three properties covered in this lesson allow modifying that behavior under server-authorized policy.

## 2. Roles and Declaration Location of the Three Properties

Each of the three properties has a distinct meaning:

| Property | Meaning |
|---|---|
| `spring.cloud.config.allowOverride` | Gives local sources the opportunity to override remote configuration. Defaults to `false`. |
| `spring.cloud.config.overrideNone` | When `true`, all local property sources can override the remote property source. Defaults to `false`. |
| `spring.cloud.config.overrideSystemProperties` | Controls precedence between the remote source and system properties, environment variables, and command-line arguments. Defaults to `true`; when set to `false`, those system sources can override remote properties, while local configuration files still do not take precedence over remote if `overrideNone` remains `false`. |

The most important point: **`allowOverride` must be declared in the remote property source returned by Config Server**. For instance, you can place it in `application.yml` or an application-specific configuration file in the configuration Git repository. Placing `allowOverride` only in the client's local `bootstrap.yml` or `application.yml` does not grant override permission to local sources.

Example remote configuration in the Git repository:

```yaml
spring:
  cloud:
    config:
      allowOverride: true
      overrideNone: false
      overrideSystemProperties: false

app:
  payment:
    timeout: 3s
```

Config Server returns these properties for `orders-service`. Only when the client receives the remote property source can it apply the granted override policy.

## 3. Understanding allowOverride

`allowOverride` is the gate that permits local property sources to override the remote property source. Its default value `false` keeps remote configuration at higher precedence than local sources in the bootstrap mechanism.

When `allowOverride: false`:

- Values supplied by Config Server retain precedence.
- A matching key in local `application.yml` does not automatically replace the remote value.
- `overrideNone` and `overrideSystemProperties` cannot grant override permission on their own if `allowOverride` is not enabled.

When `allowOverride: true`, the client is permitted to apply one of the finer-grained policies controlled by the remaining two properties. This does not mean every local source immediately wins over remote; the outcome also depends on `overrideNone` and `overrideSystemProperties`.

For example: remote configuration sets `app.payment.timeout: 3s`, while local `application.yml` sets `5s`. If remote configuration does not grant `allowOverride`, the application continues using `3s` per bootstrap policy. Changing the value in the local file without changing the remote policy will not produce the expected result.

## 4. Understanding overrideNone

`overrideNone` defaults to `false`. When set to `true` together with `allowOverride: true`, all local property sources can override the remote property source.

Example in remote configuration:

```yaml
spring:
  cloud:
    config:
      allowOverride: true
      overrideNone: true
```

When this policy applies, local sources such as `application.yml`, environment variables, system properties, and command-line arguments can all participate in overriding remote configuration. The relative order among local sources still follows Spring Boot's precedence rules.

This mode fits when applications need high autonomy per environment or when local config is treated as the primary control source. However, enabling it broadly across many services can reduce consistency of centralized configuration because individual instances may use different local values.

## 5. Understanding overrideSystemProperties

When `allowOverride` is `true` and `overrideNone` is `false`, `overrideSystemProperties` determines whether system sources can override the remote property source.

### overrideSystemProperties = false

With `false`, system sources such as environment variables, Java system properties, and command-line arguments can override remote configuration. Local configuration files such as `application.yml` remain below the remote property source.

Example:

```yaml
spring:
  cloud:
    config:
      allowOverride: true
      overrideNone: false
      overrideSystemProperties: false
```

This mode is commonly useful when Config Server holds standard configuration while operations teams need a controlled way to override via environment variables or launch arguments.

### overrideSystemProperties = true

The default value is `true`. Under this policy, the remote property source can still take precedence over system sources. When `overrideNone` remains `false`, local configuration files are not automatically elevated above the remote source either.

This mode fits when Config Server must maintain strict control over remote values even if the runtime environment contains matching environment variables or system properties.

## 6. Precedence Decision Table

The following table summarizes the relationship between remote and local property sources in the legacy bootstrap mechanism:

| allowOverride | overrideNone | overrideSystemProperties | Outcome for Remote Source |
|---|---|---|---|
| `false` (default) | Any | Any | Remote source is protected; local sources are not permitted to override under this policy. |
| `true` | `true` | Not decisive | All local property sources can override the remote source. |
| `true` | `false` | `false` | System properties, environment variables, and command-line arguments can override remote; local config files do not override remote. |
| `true` | `false` | `true` (default) | Remote source retains precedence ahead of system properties; local config files also do not override remote. |

You can visualize the policy as follows:

```mermaid
flowchart TD
    A[Remote property source received from Config Server] --> B{allowOverride = true?}
    B -- No --> R[Remote retains precedence]
    B -- Yes --> C{overrideNone = true?}
    C -- Yes --> L[All local property sources can override]
    C -- No --> D{overrideSystemProperties = false?}
    D -- Yes --> S[System properties, environment, and CLI can override]
    D -- No --> R2[Remote retains precedence over system sources]
```

This illustrates the precedence semantics of the bootstrap flags. The exact ordering among local sources themselves continues to follow Spring Boot's externalized configuration order.

## 7. Practical Example with the Same Key

Suppose Config Server returns:

```yaml
app:
  payment:
    timeout: 3s
```

The client has a local file:

```yaml
# application.yml
app:
  payment:
    timeout: 5s
```

And the deployment environment sets a variable:

```bash
APP_PAYMENT_TIMEOUT=8s
```

If the process is launched with the argument:

```bash
java -jar orders-service.jar --app.payment.timeout=10s
```

The outcome depends on the remote policy:

| Remote Policy | Selected Value in This Scenario |
|---|---|
| `allowOverride: false` | Remote `3s` retains precedence. |
| `allowOverride: true`, `overrideNone: true` | Local sources are allowed to override; following normal local ordering, command-line argument `10s` can win. |
| `allowOverride: true`, `overrideNone: false`, `overrideSystemProperties: false` | System/environment/CLI are allowed to override; command-line argument `10s` can win, whereas local file `5s` does not beat remote unless no system source overrides it. |
| `allowOverride: true`, `overrideNone: false`, `overrideSystemProperties: true` | Remote `3s` retains precedence over system sources and local config files. |

This example only considers the stated sources and assumes all of them are loaded properly by the application. If additional profile-specific files, other command-line properties, or custom property sources exist, inspect the actual order in `Environment`.

## 8. How to Place Flags in Remote Configuration

Example Git repository layout:

```text
config-repo/
├── application.yml
├── orders-service.yml
└── orders-service-prod.yml
```

If you want the override policy to apply across multiple applications, place it in the remote `application.yml`:

```yaml
spring:
  cloud:
    config:
      allowOverride: true
      overrideNone: false
      overrideSystemProperties: false
```

If the policy applies to only one application, place the flags in that application's file, such as `orders-service.yml` or the corresponding profile file. Confirm that Config Server actually returns a property source containing those flags for the application's request.

Do not put these flags solely in the client's `bootstrap.yml` and expect them to change remote source precedence. A client cannot grant itself override permissions that Config Server has not allowed.

## 9. Legacy Bootstrap vs. Config Data API

`allowOverride`, `overrideNone`, and `overrideSystemProperties` were designed for Spring Cloud Config Client's legacy bootstrap model. That model uses a bootstrap context and `PropertySourceLocator` to load remote configuration.

In legacy applications, bootstrap can be enabled via the `spring-cloud-starter-bootstrap` dependency or the equivalent mechanism for the Spring Cloud version in use. The Config Server URL is typically declared via `spring.cloud.config.uri` in `bootstrap.yml`.

Modern Spring Boot applications typically use the Config Data API:

```yaml
spring:
  application:
    name: orders-service
  config:
    import: "configserver:http://config-server:8888"
```

The Config Data API has its own property source loading and ordering rules. Do not copy legacy bootstrap flags wholesale into an application using `spring.config.import` and assume identical behavior. When migrating from bootstrap to the Config Data API, consult the documentation for your release train, inspect the actual property source order, and test key override scenarios.

## 10. Inspecting Property Sources and Final Values

When a property has an unexpected value, check both where the flags are declared and the property source order:

1. Confirm that the application actually uses the legacy bootstrap context.
2. Call Config Server with the exact application/profile/label to verify whether the remote source includes `allowOverride`, `overrideNone`, and `overrideSystemProperties`.
3. Confirm `allowOverride` resides in the remote source returned to the client, not just in a local file.
4. Check that the boolean values are spelled properly and belong to the right application/profile.
5. Identify which property sources contain the disputed key.
6. Inspect the `Environment` order after bootstrap completes and see which source wins.
7. Check environment variables, JVM properties, and command-line arguments of the running process.

Actuator can provide the `env` endpoint if enabled and properly secured. This endpoint helps inspect property sources and selected values, though it can expose sensitive data. Only open it to authorized operators, enable sanitization, and avoid sharing responses containing secrets.

## 11. Common Mistakes and Fixes

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Local `application.yml` does not override remote | `allowOverride` is not enabled in the remote property source. | Set `spring.cloud.config.allowOverride: true` in the configuration returned by Config Server. |
| `allowOverride` is enabled, but local file still does not win | `overrideNone` is `false`; local files are not in the system properties/environment/CLI group allowed to override. | If all local sources should override, set `overrideNone: true` remotely. |
| Environment variable does not override remote | `overrideSystemProperties` is still `true`, or `allowOverride` was not granted. | Confirm `allowOverride: true` and set `overrideSystemProperties: false` if only system/environment/CLI should override. |
| Flags set in `bootstrap.yml` have no effect | Override permission flags are read from the remote property source. | Move the flags into the configuration returned by Config Server. |
| Configuration behaves differently after an upgrade | Application switched to Config Data API or Spring Cloud version changed loading behavior. | Confirm whether bootstrap is still active and check documentation for the new version. |
| Value still differs even with right flags | Multiple sources declare the key or a profile-specific source is present. | Inspect actual property sources and ordering in `Environment`. |

## 12. Guidelines for Choosing an Override Policy

No single override policy fits every service. Decide based on how much centralization the system requires and what level of tuning deployment environments are permitted:

- **Authoritative centralized configuration:** keep `allowOverride: false` so clients cannot override remote configuration on their own.
- **Allow operational overrides via environment/CLI:** set `allowOverride: true`, `overrideNone: false`, `overrideSystemProperties: false`.
- **Allow full local config autonomy:** set `allowOverride: true`, `overrideNone: true` and tightly govern local sources.
- **Let remote beat even system properties:** when overrides are granted, keep `overrideNone: false` and `overrideSystemProperties: true`.

Review this policy as a security and operational change. If local sources can override critical keys such as payment endpoints, access limits, or data protection flags, operations teams must know exactly which sources are authorized to change them.

## 13. Summary

- In the legacy bootstrap context, Config Client loads remote property sources before completing the application context.
- `allowOverride` must be declared in the remote property source; the default `false` preserves remote precedence.
- `overrideNone: true` lets all local property sources override the remote source.
- When `overrideNone: false`, `overrideSystemProperties: false` allows system properties, environment variables, and command-line arguments to override remote, while local config files do not take precedence over remote.
- `overrideSystemProperties: true` is the default and keeps the remote source ahead of system sources.
- These three flags belong to the legacy bootstrap mechanism; the Config Data API has its own configuration loading rules that must be verified during migration.
- When diagnosing issues, verify the flags in the remote source and inspect the client's actual property source order.

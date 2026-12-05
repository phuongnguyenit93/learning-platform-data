# Why Configuration Should Be Separated from Source Code and Deployment Artifacts

Imagine the `order-service` being deployed across three environments: development, testing, and production. All three environments run the same version of the source code, yet each environment needs different database addresses, payment gateways, log levels, connection limits, and timeouts. If these values are hard-coded in source code or packaged into each deployment artifact, the development team has to create and manage multiple variants of the same application. Every time an address or operational parameter changes, the team may have to modify code, rebuild, retest, and re-release.

Separating configuration from source code allows a single application build to run across multiple contexts by receiving appropriate values at startup or during runtime. This is the foundation of externalized configuration in Spring Boot and the reason Spring Cloud Config provides a centralized place to manage configuration across multiple services.

## 1. Distinguishing Source Code, Deployment Artifacts, and Runtime Configuration

These three concepts are related, but they have different change lifecycles:

| Component | Answers the question | Example |
|---|---|---|
| Source code | What behavior does the application perform? | Fee calculation rules, order validation, error handling, API structure |
| Deployment artifact | Which version of the application is deployed to the environment? | JAR, container image, version `order-service:2.4.1` |
| Runtime configuration | What values does that version operate with in the current environment? | Dependent service URLs, timeouts, connection count, log levels, feature flags |

Source code defines behavior and typically changes when there are product requirements, bug fixes, or design changes. A deployment artifact is the built and tested output from a version of source code. Configuration provides values that can vary by environment or operational need without necessarily recompiling the application.

For example, order creation logic does not change between staging and production. However, staging must call a test payment gateway, while production must call the live payment gateway. Those two addresses are configuration. If the team puts them into source code using `if (environment == ...)` branches, the source code ends up knowing too much about deployment environments and becomes hard to manage as the number of environments grows.

Separating configuration does not mean removing all default values from the application. Safe defaults suitable for development or testing can live in the `application.yml` packaged with the application. Environment-dependent values, frequently changing values, or values requiring centralized governance should be provided externally. Secrets such as passwords and API keys require a dedicated secret management mechanism.

## 2. Why Shouldn't Environment Configuration Be Tied to Source Code or Deployment Artifacts?

### One Artifact Can Be Promoted Across Multiple Environments

If each environment requires its own separate build, the team must ensure the builds are truly equivalent in source code and dependencies. A small difference during the build process can cause staging to run fine while production fails. A more reliable approach is to build a versioned artifact once, then promote that same artifact across environments while supplying the corresponding configuration at deployment time.

For example, a pipeline can build a container image `order-service:2.4.1`. Dev, staging, and production all use that exact image, while receiving different configuration values. When an incident occurs, the team can clearly identify which image is running and which configuration was applied.

### Operational Changes Do Not Always Require a New Code Release

Suppose an external payment system asks to lower a timeout from two seconds to one second, or the operations team needs to raise a service's log level to investigate an incident. If these values are externalized, authorized personnel can update the configuration following an agreed process. The application can pick up the new values on the next startup or through a supported refresh mechanism.

This shortens the operational feedback loop and reduces unnecessary builds, packaging, and releases caused solely by parameter changes. However, not every property can be changed safely while the application is running. Some values are only read at startup; some beans need to be refreshed; some changes still require a restart or redeployment. Refresh capability must be verified per property and per component that uses it.

### Avoiding Configuration Drift Between Services

In a multi-service system, shared values such as an internal platform endpoint, default timeout policies, or baseline log levels may appear in many places. If each team copies and edits separate files, configuration easily drifts out of sync: service A calls the new endpoint while service B still calls the old one.

Centralized configuration management helps enforce shared conventions, reuse default values, and track changes from one controlled source. Each service can still have its own configuration; centralization does not mean every service must share every value.

### Providing History, Reviewability, and Rollback

Configuration directly affects application behavior. An incorrect value can exhaust a connection pool, send requests to the wrong system, or disable a feature. When configuration is stored in Git, each change can be accompanied by a commit, author, review comments, and version history.

As a result, teams can answer questions such as: when did production configuration change, who changed it, which change coincided with the incident, and can we revert to the previous version? Git provides history and review mechanisms; repository access control, approval workflows, and deployment permissions still need to be designed appropriately.

## 3. How Does Spring Cloud Config Externalize Configuration?

Spring Boot already supports externalized configuration through many property sources, such as configuration files, environment variables, JVM arguments, and command-line arguments. Spring Cloud Config adds a centralized management model: a **Config Server** reads configuration from a managed source, typically Git, and **Config Clients** retrieve the configuration intended for their application.

The basic flow consists of the following steps:

1. The team stores configuration files in a dedicated Git repository or an area managed as a configuration repository.
2. Config Server is configured to read that repository and serve configuration over HTTP.
3. Each Spring Boot service declares its application name, profile, and Config Server address.
4. At startup, the Config Client requests the corresponding configuration. Spring Boot merges property sources to build the final configuration environment for the application.
5. When configuration in Git changes, the team decides when and how instances receive the new values: restarting, refreshing individual applications, or broadcasting refresh events via Spring Cloud Bus.

Example of a minimal Config Client configuration using modern Spring Boot's `spring.config.import` mechanism:

```yaml
spring:
  application:
    name: order-service
  profiles:
    active: ${APP_PROFILE:dev}
  config:
    import: "configserver:http://config-server:8888"
```

`spring.application.name` identifies the application name that Config Server uses to look up configuration. The profile is selected from the `APP_PROFILE` environment variable, defaulting to `dev` in this example. `spring.config.import` declares the configuration source from Config Server. In production environments, the actual address should use a secured connection and an appropriate authentication mechanism. You can add the `optional:` prefix before `configserver:` if the application is allowed to start when Config Server is unavailable; choose this option only when the application has safe defaults and the team understands the risk of missing remote configuration.

Example of Config Server configuration for reading Git:

```yaml
server:
  port: 8888

spring:
  cloud:
    config:
      server:
        git:
          uri: https://git.example.com/platform/config-repository.git
          default-label: main
```

Config Server must be deployed with the required dependency and enabled with the Config Server role according to Spring Cloud application setup. The YAML snippet above only illustrates the Git source and default branch; repository credentials must be provided via the environment's security mechanism, not written directly into a committed configuration file.

## 4. Profiles and Labels Help Select the Right Configuration

A configuration is typically composed of multiple layers. The application name indicates which service is requesting configuration; the profile indicates which context the service is running in; the label identifies the version of the configuration repository.

For example, the repository can be structured as follows:

```text
config-repository/
├── application.yml
├── order-service.yml
├── order-service-dev.yml
├── order-service-prod.yml
└── inventory-service.yml
```

- `application.yml` contains default values that can be shared.
- `order-service.yml` contains configuration specific to `order-service`.
- `order-service-dev.yml` and `order-service-prod.yml` contain profile-specific differences.
- `inventory-service.yml` contains configuration specific to another service.

Config Server routes requests using the triplet of application, profile, and label; the API is commonly represented as `/{application}/{profile}/{label}`. With the example above, a configuration request for `order-service`, profile `prod`, label `main` corresponds to `/order-service/prod/main`.

Profiles help avoid hard-coding environment conditions in source code. A label is usually a Git branch name, tag, or commit, allowing you to specify the configuration version to read. A branch such as `main` is convenient during development, but its contents can change over time. For environments requiring high reproducibility, teams should consider using approved tags or commits and recording the deployed label.

Configuration files are combined into property sources. The final value also depends on Spring Boot's precedence rules, import placement, and Spring Cloud Config's override options. Therefore, you should not assume that "configuration in Git always wins" or "environment variables always win" under every setup. Teams need to define which source is allowed to override which, document that rule, and avoid declaring the same property in multiple places without a clear reason.

## 5. Which Configuration Should Be Externalized?

The decision to externalize should be based on the lifecycle and sensitivity of a value, not merely on whether it resides in a YAML file.

| Value type | Example | Appropriate management approach |
|---|---|---|
| Environment-dependent addresses | Payment gateway URL, inventory endpoint | External configuration, selected by profile or environment |
| Operational parameters | Timeout, max connections, log level | Controlled configuration; define valid bounds |
| Feature toggles | `orders.new-checkout-enabled` | Configuration or a feature flag system, accompanied by a rollout process |
| Core business behavior | Tax calculation logic, order state transition rules | Source code or clearly versioned and tested rule models |
| Secrets | Database passwords, tokens, private keys | Secret manager, Vault, KMS, or platform secret injection mechanism |

Some values sit on the boundary. For example, a retry limit may be an operational parameter, yet retry policy can also affect system correctness and load. If changing a value can alter business guarantees or cause major impact, it needs to be reviewed and tested as a behavior-affecting change, even if it is stored in the configuration repository.

In particular, a Git repository should not become a place to store plain-text passwords or tokens. Git history can retain sensitive values even after the current file has been edited. Spring Cloud Config supports certain property encryption and decryption mechanisms, but teams still must manage keys, read permissions, and secure transport. For secrets requiring rotation and strict access control, use a dedicated secret manager or key management service; application configuration should only hold references or receive secrets at runtime.

## 6. Separating Configuration Introduces New Operational Responsibilities

Externalizing configuration makes deployment more flexible, while also adding another component the system must manage. Config Server, the Git repository, network connectivity, and authentication mechanisms can all affect the ability to start or update applications.

**Deciding what happens when Config Server is unreachable.** If the import is required, the application may fail to start when configuration cannot be fetched. If the import is optional, the application can continue with the remaining configuration sources, but that is only safe when defaults are sufficient for the application to work properly. The desired behavior must be clearly defined for each service.

**Deciding how new configuration is received.** A new commit in Git does not automatically change values on every running instance. Clients can pick up new configuration on the next restart. When runtime updates are needed, Spring Boot Actuator can expose a refresh endpoint for properly configured applications; Spring Cloud Bus can broadcast refresh notifications to multiple instances over a supported broker. Management endpoints must have restricted access and network protection. Only beans and properties that support refresh will update properly; verify the impact before using it for production changes.

**Controlling precedence order.** The same property can appear in packaged configuration, remote configuration, environment variables, or startup arguments. Without conventions, operators have a hard time knowing which value is in effect. Clearly define the canonical source for each property category, how overrides work in emergencies, and how to inspect effective values without exposing secrets.

**Managing changes like a release.** A configuration commit can change production behavior even without a new code commit. Therefore, configuration requires review, syntax validation, testing in an appropriate environment, approval, post-deployment monitoring, and a rollback plan. Pin labels for critical deployments so the exact combination of source code and running configuration can be reproduced.

## 7. Example: One Service, Two Environments

Suppose `order-service` has common configuration in `order-service.yml`:

```yaml
orders:
  request-timeout: 2s
  max-retry-attempts: 2

payment:
  gateway:
    connect-timeout: 1s

logging:
  level:
    com.example.orders: INFO
```

In `order-service-dev.yml`, the service can call a sandbox and enable more verbose logging:

```yaml
payment:
  gateway:
    base-url: https://sandbox-payments.example.test

logging:
  level:
    com.example.orders: DEBUG
```

In `order-service-prod.yml`, the service uses the production endpoint and an operations-appropriate log level:

```yaml
payment:
  gateway:
    base-url: https://payments.example.com

logging:
  level:
    com.example.orders: INFO
```

The files above contain no passwords or tokens. The exact same `order-service` image can receive the `dev` or `prod` profile depending on the deployment environment. When moving from one environment to another, the team selects the corresponding configuration source and credentials are supplied from the secret management system; there is no need to create a separate code branch just to change a URL.

If the team wants to reduce a timeout in production, they create a configuration change, review it, and roll it out according to process. If the change only takes effect after a restart, the team schedules an appropriate restart. If the property and beans support refresh, the team can use the secured refresh mechanism. In both cases, monitor errors, latency, and system load after the change, while keeping the previous label or commit ready for rollback.

## 8. Principles to Remember

- Keep source code focused on application behavior; move environment differences into runtime configuration.
- Build an explicitly versioned artifact and promote that artifact across environments whenever possible.
- Use application name, profile, and label to select the right configuration; choose labels intentionally for production.
- Manage configuration in Git for history and review, but do not commit plain-text secrets.
- Define precedence rules among packaged configuration, remote configuration, environment variables, and startup arguments.
- Design upfront for Config Server unavailability and how instances receive new configuration.
- Treat configuration changes as changes that can impact production: require testing, approval, observability, and rollback.

Separating configuration from source code and deployment artifacts enables the same application build to adapt to multiple environments, reduces drift across releases, and clarifies operational change history. Spring Cloud Config provides centralized configuration distribution via Config Server and Config Client, while Git, profiles, labels, precedence rules, secret protection, and refresh workflows determine whether that configuration can be governed safely and consistently.

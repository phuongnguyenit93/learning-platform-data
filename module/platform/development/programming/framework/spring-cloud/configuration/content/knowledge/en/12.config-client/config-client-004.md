# Mapping `spring.application.name` and Configuring name, profile, label

Spring Cloud Config Client must send the correct three pieces of information so Config Server can find the remote configuration set: configuration name (application name), profile, and label. These three values form the logical address of a configuration set. If the application name is wrong, the client may receive another service's configuration; if the profile is wrong, environment-specific values may be missing; if the label is wrong, the client may read the wrong configuration version.

In Spring Boot configuration, `spring.application.name` is usually the default application name Config Client uses to look up configuration. The client also has dedicated properties `spring.cloud.config.name`, `spring.cloud.config.profile`, and `spring.cloud.config.label` to precisely control the request. You must understand the difference between the running application name and the requested configuration name, and place routing values early enough for Config Data to load configuration.

## 1. The Three Configuration Routing Components

Config Server exposes the common Environment endpoint:

```text
/{application}/{profile}/{label}
```

| Component | Client-side property | Example | Role |
|---|---|---|---|
| Application name | `spring.cloud.config.name` or defaults from `spring.application.name` | `order-service` | Selects the configuration set by application |
| Profile | `spring.cloud.config.profile` or defaults from active profiles | `prod` | Selects configuration by environment or behavior group |
| Label | `spring.cloud.config.label` | `release-2026.11` | Selects the configuration version in the backend |

Example request built from the three values:

```text
GET http://config-server:8888/order-service/prod/release-2026.11
```

Config Server uses application and profile to locate matching property sources, then reads the requested label. With a Git backend, label is typically a branch, tag, or Git ref. With JDBC or another backend, label may be an organization-defined version identifier.

## 2. `spring.application.name` Determines the Default Application Name

In a Spring Boot application, declare:

```yaml
spring:
  application:
    name: order-service
```

When Config Client has no separate name configured, `spring.application.name` is used as the application name to query Config Server. Therefore, if the client is named `order-service`, Config Server will look for files such as:

```text
application.yml
application-prod.yml
order-service.yml
order-service-prod.yml
```

The `application*.yml` files usually contain shared configuration; files starting with `order-service` contain configuration specific to that application. The profile in the request determines which profile-specific files are considered.

The application name should be stable, recognizable, and consistent across client configuration, logs, service discovery, and monitoring. Avoid giving each environment a different name if they are still the same service; use profiles to distinguish environments.

## 3. Distinguishing the Running Application Name from `spring.cloud.config.name`

`spring.cloud.config.name` allows the client to request a remote configuration name different from the running application name. This is useful when multiple applications share a configuration set or when the artifact/service name differs from the naming convention in the Config Repository.

For example, the running application is named `orders-api`, while the configuration set in Git is named `order-service`:

```yaml
spring:
  application:
    name: orders-api
  cloud:
    config:
      name: order-service
```

In this case:

- The application name in Spring remains `orders-api`.
- Config Client requests configuration under the name `order-service`.
- Config Server looks for `order-service.yml`, `order-service-prod.yml`, or sources corresponding to the requested profile.

`spring.cloud.config.name` only controls the name used to fetch remote configuration; it does not change the application's `spring.application.name`. If `spring.cloud.config.name` is not declared, the client uses `spring.application.name` as the default configuration name.

Another example is two small applications sharing a base configuration set:

```yaml
spring:
  application:
    name: order-worker
  cloud:
    config:
      name: order-service
```

```yaml
spring:
  application:
    name: order-scheduler
  cloud:
    config:
      name: order-service
```

The two processes keep their own application names for observability and operations, while both request configuration named `order-service`. Only share configuration this way when both applications are genuinely compatible in keys, data types, and configuration lifecycle.

## 4. Where Is the Profile Selected From?

Spring Boot uses `spring.profiles.active` to determine the active profiles. If Config Client does not declare `spring.cloud.config.profile`, the client normally uses the active profiles as the profile requested from Config Server. If no profile is activated, Spring uses the default profile `default`.

Example:

```yaml
spring:
  application:
    name: order-service
  profiles:
    active: prod
```

The client requests configuration with profile `prod`. Config Server can return sources such as `application-prod.yml` and `order-service-prod.yml` alongside non-profile-specific sources.

You can set the active profile via an environment variable or command-line argument:

```powershell
$env:SPRING_PROFILES_ACTIVE = "prod"
.\mvnw.cmd spring-boot:run
```

Or:

```bash
java -jar order-service.jar --spring.profiles.active=prod
```

If you want to specify the profile sent to Config Server explicitly, you can use `spring.cloud.config.profile`:

```yaml
spring:
  application:
    name: order-service
  cloud:
    config:
      profile: prod
```

`spring.cloud.config.profile` is the profile for the Config Server request; `spring.profiles.active` controls the active profile of the Spring Boot application. If you set both, understand the purpose clearly and verify the actual request. Avoid setting two different values unless there is a clear need, as it can easily cause the client to fetch configuration for one profile while local beans are configured for another.

### 4.1. Multiple profiles

Spring Boot can run with multiple active profiles, for example:

```yaml
spring:
  profiles:
    active: prod,observability
```

Config Client can send the corresponding profile list so Config Server combines the configurations. The order and handling of profile sources should be verified via the Environment response; do not assume two profiles will have the same precedence across every backend or configuration setup.

Profiles should represent an environment or a meaningful group of behaviors, such as `dev`, `test`, `prod`, `observability`. Do not create a new profile just to distinguish individual machines or instances when instances need the same configuration set.

## 5. Label Selects the Configuration Version

Label is declared via `spring.cloud.config.label`:

```yaml
spring:
  cloud:
    config:
      label: release-2026.11
```

With a Git backend, label is usually a branch, tag, or commit ref. For example:

```yaml
spring:
  cloud:
    config:
      label: main
```

or:

```yaml
spring:
  cloud:
    config:
      label: release-2026.11
```

If no label is declared, Config Server may use the `default-label` configured on the backend. For reproducible deployments, production should usually use a controlled release tag or ref instead of relying on an ever-changing development branch.

The label must exist in the exact backend to which the request is routed. If using multiple Git repositories, Config Server first selects the repository by application/profile and then looks up the label in that repository. A tag existing in one repository does not mean it exists in another.

## 6. Configuring Config Client with the Config Data API

With Spring Boot 2.4 and above, the common approach is to use the Config Data API via `spring.config.import`. Complete example:

```yaml
server:
  port: 8080

spring:
  application:
    name: order-service
  profiles:
    active: prod
  config:
    import: "configserver:http://config-server:8888"
  cloud:
    config:
      name: order-service
      profile: prod
      label: release-2026.11
```

In this example, the client requests the configuration set:

```text
application = order-service
profile     = prod
label       = release-2026.11
```

Because application name, profile, and label are all declared explicitly, operators can cross-check directly against the Config Server Environment URL. In typical configurations, you can omit `spring.cloud.config.name` and `spring.cloud.config.profile` if you want to use the defaults from `spring.application.name` and active profiles.

If Config Server is mandatory for the application to operate, use an import without `optional:` as in the example above. If the local environment has complete fallback configuration and starting up when Config Server is temporarily unreachable is acceptable, you can use:

```yaml
spring:
  config:
    import: "optional:configserver:http://localhost:8888"
```

`optional:` only changes behavior when the configuration source cannot be retrieved; it cannot fix a wrong application/profile/label and does not guarantee required properties have values. Test fallbacks so the application does not start up missing critical configuration.

## 7. Placing Routing Information Early Enough

Config Client must know the Config Server URL, application name, profile, and label before it can request configuration. Therefore, properties controlling configuration lookup should be available in local configuration independent of the remote configuration being fetched.

A Config Data configuration is typically placed in `application.yml`:

```yaml
spring:
  application:
    name: order-service
  config:
    import: "configserver:http://config-server:8888"
  cloud:
    config:
      profile: prod
      label: release-2026.11
```

These values can also be supplied via environment variables, system properties, or command-line arguments at deployment time. Example:

```bash
SPRING_APPLICATION_NAME=order-service
SPRING_CLOUD_CONFIG_PROFILE=prod
SPRING_CLOUD_CONFIG_LABEL=release-2026.11
```

Do not place `spring.cloud.config.name`, profile, or label only in a remote file and expect the client to use them to find that very first remote file. That is a circular dependency: the client needs these values to build the request before reading the response from the server.

Projects using the legacy bootstrap mechanism can put connection and routing details in `bootstrap.yml` with the corresponding bootstrap starter. Use one configuration approach suitable for your project's Spring Boot/Spring Cloud version; do not mix legacy bootstrap context and Config Data API without clearly verifying loading order.

## 8. Example Mapping Different Service Name and Configuration Name

Suppose the runtime application is named `checkout-api`, while the configuration team standardized the name in the repository as `order-service`. Client configuration:

```yaml
spring:
  application:
    name: checkout-api
  config:
    import: "configserver:http://localhost:8888"
  cloud:
    config:
      name: order-service
      profile: prod
      label: release-2026.11
```

The client will request:

```text
GET http://localhost:8888/order-service/prod/release-2026.11
```

Config Server looks up files matching `order-service`, profile `prod`, and label `release-2026.11`. Meanwhile, the runtime application name remains `checkout-api`, so components like logs, metrics, or service discovery can continue using that name.

To verify, call the Environment endpoint directly:

```bash
curl -i "http://localhost:8888/order-service/prod/release-2026.11"
```

Inspect the `name`, `profiles`, `label`, `version` fields and the `propertySources` list. If `name` in the response is not `order-service`, re-check the `spring.cloud.config.name` property and the configuration loaded early by the client.

## 9. Verifying Actual Requests and Client-Side Values

You can use the following steps to confirm the client is sending the right information:

1. Read Config Client startup logs to check the Config Server address and Config Data loading process.
2. Call the Environment endpoint directly with the expected application/profile/label, then compare metadata and property sources.
3. Use Spring Boot Actuator `env` in a protected environment to inspect client-side property sources.
4. Verify `@ConfigurationProperties` bound the expected keys and data types.

Example exposing the `env` endpoint in a development environment:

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

Query information for a key:

```bash
curl "http://localhost:8080/actuator/env/orders.timeout"
```

This endpoint can expose internal configuration. Expose it only within a controlled network, require appropriate authentication/authorization, and mask sensitive values. Do not enable showing all secrets in production just for debugging convenience.

## 10. Common Errors When Mapping name, profile, and label

| Symptom | Possible cause | How to check |
|---|---|---|
| Client receives another application's configuration | Wrong `spring.application.name` or `spring.cloud.config.name` | Check names in local configuration and the response `name` field |
| Does not receive application-specific configuration | Request name does not match filenames in the repository | Compare `spring.cloud.config.name` with filenames like `order-service-prod.yml` |
| Receives configuration for the wrong environment | Active profile or `spring.cloud.config.profile` is incorrect | Check `spring.profiles.active`, the sent profile, and the `profiles` field |
| Configuration version not found | Label does not exist in the selected repository | Check `spring.cloud.config.label`, branch/tag, and `default-label` |
| Client runs a different profile than the one used to fetch config | `spring.cloud.config.profile` and `spring.profiles.active` are inconsistent | Clarify whether separating the two profiles is intentional; inspect client Environment |
| Client cannot fetch remote config at startup | Wrong `spring.config.import`, URL, DNS, or Config Server not ready | Check logs and call the Config Server endpoint from the client's environment |
| Configuration changes do not appear | Client still uses an old label or Config Server has not read the new ref | Verify label/commit and how the backend updates the repository |

## 11. Workflow for Selecting and Releasing the Configuration Routing Set

Before each deployment, check in order:

1. **Determine runtime name:** choose a stable `spring.application.name` for the service.
2. **Determine configuration name:** only set `spring.cloud.config.name` when the remote configuration set name differs from the runtime name or when sharing a configuration set is needed.
3. **Select profile:** identify the running application profile and the Config Server profile to serve; keep them aligned unless there is a reason to separate them.
4. **Select label:** pin to a branch/tag/ref appropriate for the environment; record the commit/version for traceability.
5. **Test the endpoint:** call `/{application}/{profile}/{label}` directly and verify metadata and property sources.
6. **Verify the client:** confirm remote sources were loaded, local overrides follow policy, and beans bind to the right types.
7. **Record deployment:** save application name, config name, profile, label, and commit used for reproducibility or rollback.

Name, profile, and label form the routing contract between Config Client and Config Server. When declared clearly, placed at the right time, and verified via the Environment response, every Spring Boot application can retrieve the exact configuration set for its controlled environment and version.

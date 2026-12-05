# Loading the Default Profile Followed by Active Profiles

When a Spring Boot application uses Spring Cloud Config Client, remote configuration is typically loaded in two phases in the Config Data API: the client fetches base configuration with the `default` profile, and then fetches configuration for active profiles such as `dev`, `staging`, or `prod`. This loading approach gives the application a shared base set of values before applying environment-specific values.

To understand the process properly, distinguish the `default` profile used for base configuration from Spring Boot's active profile list. When an application activates `prod`, that does not mean `default` also becomes an active profile. Config Client can still query the base `default` profile first, and then query the `prod` profile to supplement and override the appropriate values.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain why Config Client loads base configuration under the `default` profile before loading configuration for active profiles.
- Distinguish Spring Boot's default profile from active profiles such as `dev` or `prod`.
- Describe the steps from application startup, reading `spring.config.import`, determining profiles, to binding configuration into beans.
- Organize shared and profile-specific configuration files in a Git repository.
- Understand how profile-specific values override base values and how multiple active profiles interact.
- Configure Config Client using the Config Data API and handle cases where Config Server is unreachable.
- Diagnose errors when the client sends the wrong application/profile or fails to receive the expected configuration.

## 2. Two Concepts to Distinguish: default profile and active profile

### Default profile

Spring Boot has a default profile named `default`. When an application activates no profiles, the default profile is used. You can change the default profile name with the `spring.profiles.default` property.

Example:

```yaml
spring:
  profiles:
    default: local
```

If no other active profile is set, the application uses `local` as the default profile per the configuration above. This is Spring Boot's profile rule.

### Active profile

An active profile specifies the configuration group currently applied for a run. Example:

```yaml
spring:
  profiles:
    active: prod
```

The application will run with the `prod` profile. This value is typically passed via a configuration file, the `SPRING_PROFILES_ACTIVE` environment variable, or a command-line argument.

Multiple profiles can be activated:

```yaml
spring:
  profiles:
    active: prod,region-apac
```

When multiple profiles are active, Spring Boot applies configuration sources in profile order. If multiple profiles declare the same key, a profile appearing later in the active list normally has higher precedence for the duplicate key.

### Why is there still a `default` loading step when `prod` is active?

In Spring Cloud Config Client's Config Data flow, the client queries base configuration under the `default` profile first, and then queries configuration under the active profiles. This is a way of fetching multiple configuration layers from Config Server. It does not mean `default` is added to the application's active profile list.

You can think of it as:

- `default`: provides base values shared across applications.
- `prod`: provides values specific to when the application runs in production.
- `region-apac`: provides region-specific overrides or additions.

## 3. Configuration Loading Flow from Startup

With the Config Data API, an application typically declares `spring.config.import` to connect to Config Server. The overall process is as follows:

```mermaid
sequenceDiagram
    participant App as Spring Boot Config Client
    participant Boot as Spring Boot Config Data
    participant Server as Config Server
    participant Git as Git Repository
    App->>Boot: Start up, read early configuration
    Boot->>Boot: Determine application name and Config Data import
    Boot->>Server: Request configuration application/default/label
    Server->>Git: Read base configuration
    Git-->>Server: application.yml and application config
    Server-->>Boot: Base Environment
    Boot->>Boot: Determine active profiles
    Boot->>Server: Request configuration application/{active profiles}/label
    Server->>Git: Read files for active profiles
    Git-->>Server: Profile-specific configuration
    Server-->>Boot: Profile-specific Environment
    Boot->>Boot: Merge property sources and resolve effective values
    Boot->>App: Bind configuration into Environment and beans
```

Main steps:

1. The application starts up and reads the early configuration sources needed to determine the application name, Config Server address, and Config Data import.
2. Config Client fetches base configuration under the `default` profile from Config Server.
3. Spring Boot determines the active profiles after processing the relevant configuration sources.
4. Config Client requests configuration for the active profiles, such as `prod` or `prod,region-apac`.
5. Spring Boot combines property sources according to Config Data rules and precedence order.
6. Effective properties are used in `Environment`, then bound into `@ConfigurationProperties`, `@Value`, and configurable components.

Request counts and processing details may depend on the Spring Cloud Config version, how imports are configured, and which profiles are activated. When diagnosing issues, inspect Config Client logs and actual requests to Config Server rather than assuming every version makes the exact same number of requests.

## 4. Configuring Config Client with the Config Data API

With modern Spring Boot versions, the recommended configuration approach is using `spring.config.import`.

Example of `order-service` running in production:

```yaml
spring:
  application:
    name: order-service
  profiles:
    active: prod
  config:
    import: "configserver:http://localhost:8888"
```

The client uses `order-service` as the application name and connects to Config Server at `http://localhost:8888`. At startup, the client fetches base configuration and then fetches configuration for the `prod` profile.

If Config Server is not a mandatory dependency for the application to start, you can add the `optional:` prefix:

```yaml
spring:
  config:
    import: "optional:configserver:http://localhost:8888"
```

When the import is optional, the application can continue starting up if Config Server is unreachable. Use this only when the application has safe fallback configuration and still operates properly without remote configuration. For mandatory values such as payment service URLs or production database connection parameters, skipping Config Server could cause the application to start with wrong configuration; in that case, let the error be detected immediately at startup.

If timeout, retry, or label needs to be configured, place them in the `spring.cloud.config` namespace according to the Spring Cloud version in use. Values such as application name, server address, and import must be available early enough for the client to make the initial request.

## 5. Organizing Files in a Git Repository

A repository can organize base configuration and profile-specific configuration as follows:

```text
config-repo/
├── application.yml
├── application-prod.yml
├── application-region-apac.yml
├── order-service.yml
├── order-service-prod.yml
├── order-service-region-apac.yml
└── payment-service.yml
```

Meaning:

- `application.yml`: shared base properties for applications.
- `application-prod.yml`: shared properties when applications run with the `prod` profile.
- `application-region-apac.yml`: shared properties for the regional profile.
- `order-service.yml`: properties specific to `order-service`, independent of a specific profile.
- `order-service-prod.yml`: properties specific to `order-service` when running in production.
- `order-service-region-apac.yml`: region-specific properties for `order-service`.

Example `application.yml`:

```yaml
platform:
  http:
    connect-timeout: 2s
    read-timeout: 5s
  logging:
    level: INFO
```

Example `order-service.yml`:

```yaml
order:
  fulfillment:
    max-batch-size: 50
```

Example `order-service-prod.yml`:

```yaml
spring:
  datasource:
    url: jdbc:postgresql://orders-db.internal:5432/orders

platform:
  http:
    read-timeout: 8s

order:
  fulfillment:
    max-batch-size: 100
```

When `order-service` runs with the `prod` profile, shared and application-specific values are combined along with the production configuration. The `platform.http.read-timeout` value in the profile file can override the base value `5s`; `connect-timeout` continues to come from base configuration if no other source overrides it.

Do not copy the entire base configuration into every profile file. Declare only the keys that genuinely need to differ to reduce duplication and prevent drift across environments.

## 6. Example of Loading `default` Then `prod`

Suppose the client has:

```yaml
spring:
  application:
    name: order-service
  profiles:
    active: prod
  config:
    import: "configserver:http://config-server:8888"
```

During the base loading phase, the client requests configuration for `order-service` with profile `default`. The server may return sources such as `application.yml` and `order-service.yml`.

Example base configuration:

```yaml
platform:
  http:
    read-timeout: 5s
  logging:
    level: INFO

order:
  fulfillment:
    max-batch-size: 50
```

Then the client requests profile `prod`. The server additionally returns profile-specific sources such as `application-prod.yml` and `order-service-prod.yml` if they exist.

Example production configuration:

```yaml
platform:
  http:
    read-timeout: 8s

order:
  fulfillment:
    max-batch-size: 100
```

When merged, duplicate keys are resolved from the higher-precedence source. Expected result in this example:

| Key | Base value | `prod` value | Effective value |
| --- | --- | --- | --- |
| `platform.http.read-timeout` | `5s` | `8s` | `8s` |
| `platform.logging.level` | `INFO` | Not declared | `INFO` |
| `order.fulfillment.max-batch-size` | `50` | `100` | `100` |

This example illustrates the principle that profile-specific configuration overrides base values. In a real application, effective values are also affected by property source order, local configuration, environment variables, command-line arguments, and configured override policies. When conflicts occur, inspect the client's actual `Environment`.

## 7. When No Active Profile Is Declared

If the application has no active profile, Spring Boot uses the default profile. By default, that profile's name is `default`.

Example:

```yaml
spring:
  application:
    name: order-service
  config:
    import: "configserver:http://config-server:8888"
```

In this case, the client does not request configuration for `prod` or `dev`. Base values are used, along with configuration matching the default profile if any.

If you want to change the default profile:

```yaml
spring:
  profiles:
    default: local
```

When no active profile is set, `local` is used as the default profile per this setting. Align the default profile name between how the application is run and the repository structure so the client does not request one profile while the team prepared files for another.

## 8. When Multiple Active Profiles Exist

An application may need to combine an environment profile with a regional or feature profile:

```yaml
spring:
  profiles:
    active: prod,region-apac
```

Config Client sends the profile list so Config Server locates the corresponding configuration sources. Base sources can still supply shared values; activated profiles supply specific values. If both `prod` and `region-apac` declare a key, the active profile order can determine the final value, with the later profile having higher precedence under Spring Boot rules.

Example:

```yaml
# application-prod.yml
platform:
  currency:
    default: USD
```

```yaml
# application-region-apac.yml
platform:
  currency:
    default: SGD
```

With `spring.profiles.active=prod,region-apac`, the regional value can override the general production value to `SGD`. If production must always win, order the profiles or design keys/scopes so the outcome does not depend on an unintended override.

Do not create too many profiles to represent every configuration combination. As environment, region, and feature dimensions grow, the number of combinations can become unmanageable. Reserve profiles for configuration groups with clear lifecycles and purposes.

## 9. Profiles Can Be Activated from Multiple Sources

Active profiles can come from:

- `spring.profiles.active` in profile-independent local configuration.
- The `SPRING_PROFILES_ACTIVE` environment variable.
- The `--spring.profiles.active=prod` command-line argument.
- Spring Boot's profile include or profile group mechanisms.

Example using an environment variable:

```bash
SPRING_PROFILES_ACTIVE=prod,region-apac java -jar order-service.jar
```

Or using a command-line argument:

```bash
java -jar order-service.jar --spring.profiles.active=prod
```

Configuration sources have their own precedence order. Command-line arguments and environment variables can override values in configuration files. When an application unexpectedly loads `dev` instead of `prod`, check the runtime environment and startup arguments, not just the Git repository.

`spring.profiles.active` and `spring.profiles.default` are profile-controlling properties. Do not place them inside a configuration document that is only activated by a specific profile; declare them in a profile-independent source or appropriate external source to avoid profile resolution loops.

## 10. How the Application Name Affects Which Files Are Loaded

Config Client uses `spring.application.name` as the application name if no separate Config Client name is configured. Example:

```yaml
spring:
  application:
    name: payment-service
```

The server looks up shared configuration and configuration specific to `payment-service`. If the application name is wrong, the server may still return shared properties but fail to return the files dedicated to the service.

Check:

- Whether the name in `spring.application.name` matches the service-specific configuration filenames.
- Whether the application name is used consistently in logs, requests, and the repository.
- Whether applications do not accidentally share the same application name when they need separate configuration.
- Whether Config Server receives the right profile and label from the client.

Example request:

```text
GET /payment-service/prod/main
```

This request asks for `payment-service` configuration, profile `prod`, label `main`. If the client is sending `order-service`, `payment-service*.yml` files will not be selected for that request.

## 11. Remote Configuration and Effective Values

After Config Client receives base and profile-specific configuration, Spring Boot merges them with other configuration sources. These sources may include:

- Config Data from Config Server.
- `application.yml` or profile-specific files packaged inside the application.
- External configuration files outside the container or host.
- Environment variables.
- Java system properties.
- Command-line arguments.
- Default values declared in code or configuration classes.

The exact precedence order depends on how the application declares Config Data imports and the Spring Boot/Spring Cloud version. Do not assume every remote property always wins over environment variables or local files. When a value is not as expected:

1. Call the Config Server endpoint with the exact application/profile/label to inspect the property sources returned by the server.
2. Check Config Client logs to verify the base request and profile-specific request.
3. Check whether local sources, environment variables, or command-line arguments declare duplicate keys.
4. If Actuator `env` is enabled, inspect the property source in `Environment` and protect this endpoint with authentication/authorization.
5. Check data types and validation on `@ConfigurationProperties`.

For example, Git may return `platform.http.read-timeout=8s` for the `prod` profile, but an environment variable `PLATFORM_HTTP_READ_TIMEOUT=12s` or a command-line argument may result in a different effective value depending on configuration source order. Inspect the actual source rather than inferring solely from YAML contents in Git.

## 12. Binding Configuration After Loading Profiles

Once property sources have been merged, the application can read values using `@ConfigurationProperties` or `@Value`. For structured groups of properties, use `@ConfigurationProperties`.

Example:

```java
import java.time.Duration;

import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "platform.http")
public record HttpProperties(
        Duration connectTimeout,
        Duration readTimeout) {
}
```

Register the configuration with `@ConfigurationPropertiesScan` or `@EnableConfigurationProperties(HttpProperties.class)`. After binding, components using `HttpProperties` receive the effective values chosen from the configuration sources.

If the `prod` profile does not declare `connect-timeout`, the base value can still be used. If no source declares a required property, the application should catch the missing configuration via validation or startup checks instead of silently using an unsafe value.

## 13. Legacy Bootstrap and the Config Data API

Older Spring Cloud Config projects may use `bootstrap.yml` or `bootstrap.properties` with the bootstrap context mechanism. For modern Spring Boot projects, `spring.config.import` is the way to integrate Config Server through the Config Data API.

Config Data API example:

```yaml
spring:
  application:
    name: order-service
  config:
    import: "configserver:http://config-server:8888"
```

Legacy bootstrap example:

```yaml
spring:
  application:
    name: order-service
  cloud:
    config:
      uri: http://config-server:8888
```

The legacy snippet only takes effect when the project has enabled the corresponding bootstrap mechanism, such as adding the `spring-cloud-starter-bootstrap` dependency per the guide for your version. Do not arbitrarily mix the two mechanisms because they have different configuration loading lifecycles and setup rules.

When reading documentation or troubleshooting, first identify whether the project uses the Config Data API or bootstrap context. Property names and retry/fail-fast options may differ across release lines.

## 14. Handling When Config Server Is Unavailable

Config Client needs to retrieve the required properties for the application to start. There are two common policies:

- **Mandatory Config Server:** if configuration cannot be fetched, the application aborts startup. This suits cases where remote configuration is a required source and missing configuration can cause severe errors.
- **Optional import:** the application continues starting up if it cannot connect to Config Server. Only suitable when tested, safe fallback values exist.

Optional example:

```yaml
spring:
  config:
    import: "optional:configserver:http://config-server:8888"
```

Required example:

```yaml
spring:
  config:
    import: "configserver:http://config-server:8888"
```

For production environments, clearly establish whether the application can run properly without receiving fresh configuration. Do not use optional merely to ignore network errors if values like database URLs, payment endpoints, or security policies must be fetched from the server.

If using retry when Config Server is temporarily unready, configure it according to your Spring Cloud Config version's documentation and verify retry-supporting dependencies. Retry helps survive brief interruptions; it does not replace health checks, monitoring, and Config Server availability.

## 15. Diagnosing Profile Loading Errors

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| Client only receives base configuration, missing `prod` configuration | Active profile was not activated or request did not send expected profile | Check `SPRING_PROFILES_ACTIVE`, command-line arguments, and request logs |
| Client receives another service's configuration | `spring.application.name` is wrong or overridden | Check actual application name and request URL |
| `default` profile is used unexpectedly | No active profile set or environment variable was not passed into container | Check active/default profiles in `Environment` |
| Profile value does not override base value | Key is declared in a higher-precedence source or property source order differs from expected | Check property sources from Config Server and Actuator `env` |
| Certain keys have different values across runs | Active profile, label, or environment variables differ | Record application/profile/label and startup environment |
| Client cannot connect to Config Server | Wrong URI, DNS, port, TLS, authentication, or server not ready | Check logs, network, and Config Server endpoint |
| Application runs even though configuration could not be fetched | Import has `optional:` prefix or fallback mechanism is enabled | Check `spring.config.import` and fallback values |
| Configuration binding fails | Type mismatch, missing required property, or invalid YAML | Check response, data types, and validation |

When investigating, record the application name, active profile, label, Config Server URI, and Spring Boot/Spring Cloud versions. These details help reproduce the exact request sent by the client.

## 16. Workflow for Verifying the Configuration Loading Process

1. Verify that the chosen JDK and Spring Boot/Spring Cloud versions are compatible.
2. Confirm `spring.application.name` matches the service name in the repository.
3. Confirm `spring.config.import` points to the right Config Server and has the right optional/required policy.
4. Check active profiles from files, environment variables, or startup arguments.
5. Call the Config Server API for the `default` profile and active profiles to inspect returned sources.
6. Inspect shared and application/profile-specific files in the repository.
7. Start the client and observe logs to confirm the order of configuration fetching.
8. Inspect effective values in `Environment` and configuration beans.
9. Try modifying one base value and one profile-specific value to confirm overrides work properly.
10. Record application/profile/label and test results for the deployment environment.

## 17. Pre-Deployment Checklist for Config Client

- [ ] `spring.application.name` is declared accurately.
- [ ] `spring.config.import` points to the Config Server for the right environment.
- [ ] Understood that the client loads `default` base configuration before active profile configuration.
- [ ] Distinguished Spring Boot's default profile from active profiles.
- [ ] Active profile is passed explicitly in the runtime environment.
- [ ] Repository has appropriate shared and profile-specific configuration files.
- [ ] Order of multiple active profiles has been determined and tested.
- [ ] Effective values are not unexpectedly overridden by environment variables or command-line arguments.
- [ ] Optional/required policy accurately reflects how critical remote configuration is.
- [ ] Properties are bound using appropriate data types with necessary validation.
- [ ] Configuration diagnostic endpoints are protected.
- [ ] Startup logs are sufficient to identify application/profile/label without leaking secrets.

Profile-based configuration loading lets an application use shared base values and then apply configuration tailored to the running environment. When distinguishing the `default` profile from active profiles properly, declaring `spring.config.import` accurately, and verifying effective property sources, Config Client can receive consistent configuration from Config Server right during startup.

## 18. References

- [Spring Cloud Config Client — Config Data Import](https://docs.spring.io/spring-cloud-config/reference/client.html)
- [Spring Boot — Profiles](https://docs.spring.io/spring-boot/reference/features/profiles.html)
- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html)

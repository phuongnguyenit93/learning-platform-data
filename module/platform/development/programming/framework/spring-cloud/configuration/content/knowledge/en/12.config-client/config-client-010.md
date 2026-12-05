# Disabling Config Client in the Right Scope and Running the Application Standalone

## 1. When Do You Need to Disable Config Client?

In a Spring Cloud Config architecture, a Spring Boot application can fetch remote configuration through Config Server at startup. However, not every environment needs or can access Config Server. An application may need to run standalone in the following situations:

- Developers running the application on a personal machine without a VPN or internal network connection.
- Unit tests needing to start an ApplicationContext without depending on Config Server.
- CI environments running tests with mocked configuration or pipeline-specific configuration.
- A service needing to run temporarily using configuration supplied directly by the deployment environment.
- An infrastructure outage making Config Server unavailable while the operations team needs a prepared fallback operating mode.

Running standalone means Config Client does not fetch configuration from Config Server. In that case, required values must be available from local configuration files, environment variables, system properties, command-line arguments, or a secret manager accessed directly by the application.

You cannot simply disable the connection and expect the application to still have sufficient configuration. Before using standalone mode, identify mandatory properties, their replacement sources, and how to verify the application starts safely.

## 2. Disabling Config Client with spring.cloud.config.enabled

The primary property to enable/disable Config Client is:

```yaml
spring:
  cloud:
    config:
      enabled: false
```

When this property is set to `false` in configuration that Config Client reads early enough, Config Client will not fetch configuration from Config Server. The application still starts up using other configuration sources.

You can pass the property via an environment variable:

```bash
SPRING_CLOUD_CONFIG_ENABLED=false
```

Or a command-line argument:

```bash
java -jar order-service.jar --spring.cloud.config.enabled=false
```

Environment variables and command-line arguments are often convenient for CI/containers because you do not need to modify packaged configuration files. Command-line arguments have high precedence in Spring Environment, so they can override default values in configuration files.

The property must be supplied on the client side. Putting `spring.cloud.config.enabled=false` inside a Git repository that the client can only read through Config Server will not solve bootstrapping: the client needs to know whether to disable Config Client before calling the server to load that repository.

## 3. Disabling Config Client Only in a Single Profile

Typically, developers still want to use Config Server in `staging` and `prod`, while running standalone in `local`. You can place the property in the corresponding profile file:

`application-local.yml`:

```yaml
spring:
  cloud:
    config:
      enabled: false

server:
  port: 8081

logging:
  level:
    root: DEBUG
```

Run the application with the `local` profile:

```bash
java -jar order-service.jar --spring.profiles.active=local
```

In other environments, the `staging` or `prod` profile can leave Config Client active according to the deployment configuration. Ensure only the intended profile contains `enabled: false`; do not place this property in a shared file if other environments still require Config Server.

### Organizing imports by profile

A clearer approach is to declare the Config Data import only inside a configuration document activated by a profile dedicated to remote config:

```yaml
spring:
  application:
    name: order-service

---
spring:
  config:
    activate:
      on-profile: cloud-config
    import: "configserver:${CONFIG_SERVER_URI}"
```

When running with the `cloud-config` profile, the client performs the import from Config Server. When running with the `local` profile, this conditional document is not activated, so the application can use local configuration without a remote import.

Example running standalone:

```bash
java -jar order-service.jar --spring.profiles.active=local
```

Example running with centralized configuration:

```bash
java -jar order-service.jar --spring.profiles.active=cloud-config,prod
```

When using multiple profiles simultaneously, check the order and combination of configuration documents under Spring Boot rules. In particular, do not activate the local profile and the remote profile simultaneously if the application's policy does not permit both sources to participate together.

## 4. Distinguishing Disabling Config Client from Optional Config Server Import

The following two configurations solve two different problems.

| Configuration | Behavior | Does it call Config Server? |
|---|---|---|
| `spring.cloud.config.enabled=false` | Disables Config Client. | Does not fetch configuration via Config Client. |
| `spring.config.import=optional:configserver:...` | Still attempts to fetch configuration; if Config Server is unavailable, allows the application to continue starting up. | Yes, the client still attempts to connect. |

Optional import example:

```yaml
spring:
  config:
    import: "optional:configserver:http://localhost:8888"
```

`optional:` is appropriate when the application can operate with fallback configuration if Config Server is temporarily unreachable. If Config Server is running, the client can still fetch remote configuration. Therefore, `optional:` is not a way to disable Config Client.

Conversely, if the application requires centralized configuration before starting up, use a mandatory import:

```yaml
spring:
  config:
    import: "configserver:http://config-server:8888"
```

When the server is unreachable, startup fails to avoid running with incomplete configuration. The decision to use a mandatory or optional import must be based on how safe the fallback configuration is.

## 5. Do Not Confuse import-check with Disabling Config Client

Spring Cloud Config has the property:

```yaml
spring:
  cloud:
    config:
      import-check:
        enabled: false
```

The `spring.cloud.config.import-check.enabled=false` property disables the validation check related to declaring a Config Server import. It is not a general switch to prevent Config Client from fetching configuration. If `spring.config.import` still contains `configserver:`, the client can still perform the import.

Only use import-check when there is a specific reason related to how the project's bootstrap or configuration integration is structured. Do not use it in place of `spring.cloud.config.enabled=false` when the goal is running standalone.

## 6. Local Configuration Must Be Sufficient for the Application to Operate

When disabling Config Client, properties from Git or other backends will not be loaded. Therefore, the application needs replacement configuration for essential components.

Example `application-local.yml`:

```yaml
spring:
  cloud:
    config:
      enabled: false
  datasource:
    url: ${LOCAL_DB_URL:jdbc:postgresql://localhost:5432/orders}
    username: ${LOCAL_DB_USER:orders_dev}
    password: ${LOCAL_DB_PASSWORD}

orders:
  reservation-timeout: 10s
  max-items-per-request: 20

payment:
  provider: sandbox
```

Default values in the example are strictly for the local environment. The database password is still supplied via an environment variable or secret store; do not put production secrets in committed local files.

Validate configuration using `@ConfigurationProperties` and validation annotations to catch missing mandatory values right at startup:

```java
@Validated
@ConfigurationProperties(prefix = "orders")
public record OrdersProperties(
        @NotNull Duration reservationTimeout,
        @Min(1) int maxItemsPerRequest) {
}
```

If the application lacks valid `orders.reservation-timeout` or `orders.max-items-per-request` configuration, validation surfaces the error early instead of letting the service run in an unexpected state.

Do not copy the entire production configuration into local files. Provide only the values needed for development tasks, use sandbox/test endpoints, and restrict data access permissions.

## 7. Disabling Config Client via the Deployment Environment

In a container, you can set environment variables:

```yaml
services:
  order-service:
    image: example/order-service:1.0.0
    environment:
      SPRING_PROFILES_ACTIVE: local
      SPRING_CLOUD_CONFIG_ENABLED: "false"
      LOCAL_DB_URL: jdbc:postgresql://db:5432/orders
      LOCAL_DB_USER: orders_dev
```

In Kubernetes, the corresponding environment variables can be set in the Deployment or sourced from a ConfigMap/Secret per cluster policy. Do not put passwords or tokens directly into committed manifests if the repository is not secured as a secret store.

If the same image is used across multiple environments, controlling behavior via environment variables or profiles avoids building separate images for local and production. Control pipelines carefully so `SPRING_CLOUD_CONFIG_ENABLED=false` is never accidentally passed to production when a service requires centralized configuration.

## 8. When a Project Uses Legacy Bootstrap

Older Spring Cloud Config projects may use the bootstrap context with `bootstrap.yml` and the `spring-cloud-starter-bootstrap` dependency. In this model, Config Client can be initialized before the main ApplicationContext.

If the project uses legacy bootstrap, the property disabling the client must be present in a configuration source read by the bootstrap context, such as `bootstrap.yml`, an environment variable, or a system property:

```yaml
spring:
  cloud:
    config:
      enabled: false
```

Do not place the property only in a file that the bootstrap context has not read yet. If the property only appears after Config Client has already started fetching configuration, it arrives too late to prevent the initial request.

`spring.cloud.bootstrap.enabled=false` is a broader switch that can disable the bootstrap context itself and affect other bootstrap property sources or integrations. Use it only when you want to change the entire legacy bootstrap mechanism and have assessed the impact; do not treat it as an alias for `spring.cloud.config.enabled=false`.

With Spring Boot supporting Config Data, prefer the `spring.config.import` mechanism and avoid mixing legacy bootstrap with Config Data unless there is a specific compatibility requirement.

## 9. Disabling Config Client vs. Disabling Config Server

An application can contain Config Client, Config Server, or both roles. Apply the switch on the right side:

| Component | Control mechanism | Scope |
|---|---|---|
| Config Client | `spring.cloud.config.enabled=false` | Prevents the application from fetching remote configuration via Config Client. |
| Config Server | `spring-cloud-config-server` dependency and `@EnableConfigServer` | Enables endpoints serving configuration to other clients. |
| Config Data import | `spring.config.import` with or without `configserver:` | Declares remote configuration sources for the client. |
| Import check | `spring.cloud.config.import-check.enabled` | Controls the import check step, not a mechanism to disable the client. |

If the application is strictly a client, disabling Config Client does not stop Config Server on another system. If the same process has both `@EnableConfigServer` and client functionality, verify both roles separately: disabling the client does not mean removing the server endpoints.

## 10. Behavior When Running Standalone and What Changes

When Config Client is disabled:

- The application does not fetch new property sources from Config Server during startup.
- Changes in Git do not automatically appear in the running application.
- Refreshes via Config Client or Spring Cloud Bus cannot update remote values that the client did not load.
- Used values come from local files, environment variables, system properties, command-line arguments, and remaining configuration sources.
- Components requiring remote configuration may fail to work if no replacement source exists.

Therefore, standalone mode is typically suited for development, testing, or bounded contingency operations. If running production long-term without Config Server, you need an equivalent process for configuration management, auditing, secret distribution, and change releases.

## 11. Verifying the Application Truly Runs Standalone

Do not merely observe that the application started successfully. Verify that Config Client has stopped calling Config Server.

Verification steps:

1. Confirm the active profile, for example `local`.
2. Verify `spring.cloud.config.enabled=false` is loaded from local configuration or the deployment environment.
3. Verify no `configserver:` import is unexpectedly activated.
4. Start the application while Config Server is unreachable; the application should run using the prepared local configuration.
5. Check startup logs to confirm no remote configuration fetch occurred.
6. Check Config Server access logs/metrics if authorized, confirming no request arrived from that client.
7. Verify mandatory properties bound properly into `@ConfigurationProperties`.
8. Exercise a basic business flow to confirm local configuration is sufficient.

If you need to inspect `Environment` via Actuator, expose endpoints only in a protected test environment. The `env` or `configprops` endpoints can reveal sensitive data; do not expose them publicly and do not share unfiltered responses.

## 12. Common Errors

| Symptom | Causes to check | Resolution |
|---|---|---|
| Application still calls Config Server | `enabled=false` was not loaded early enough, local profile is not active, or another import is still activated. | Check profiles, property sources, and `spring.config.import` documents. |
| Application starts when server is disconnected but still makes remote requests | Using `optional:configserver:`. | Use `spring.cloud.config.enabled=false` or remove the remote import from the standalone profile. |
| Set `import-check.enabled=false` but client still connects | Import check only disables the validation step, not Config Client. | Set `spring.cloud.config.enabled=false`. |
| Application starts but fails when handling business requests | Property that originally came from Git has no local replacement value. | Add minimal local configuration and validation for mandatory keys. |
| Local profile works but CI still calls server | Pipeline activates a different profile or passes a separate URI/import. | Check CI job environment variables and command-line arguments. |
| Legacy bootstrap still calls server | Disable property is only in a configuration source loaded after bootstrap. | Place the property in a bootstrap source or an early-read environment/system property. |
| Disabled client but Config Server endpoints still run | Application also enables `@EnableConfigServer`; this is an independent role. | To stop the server, change the server's own dependency/annotation or deployment config. |

## 13. Hands-On Exercise

### Step 1: Run the application with Config Client

Declare `spring.config.import: configserver:http://localhost:8888`, and start Config Server and the client. Note a property received from Git.

**Expected result:** confirm the client can fetch centralized configuration.

### Step 2: Create a local profile

Create `application-local.yml`, set `spring.cloud.config.enabled: false`, and provide local values for mandatory properties. Start with the `local` profile.

**Expected result:** the application runs using local configuration without depending on Config Server.

### Step 3: Compare optional import

Switch to `optional:configserver:` without disabling the client. Temporarily make Config Server unreachable and observe the application starting up. Then start the server again and observe that the client still fetches remote configuration.

**Expected result:** distinguish optional import from disabling Config Client.

### Step 4: Try controlling via environment variable

Set `SPRING_CLOUD_CONFIG_ENABLED=false` when running a container or test job. Confirm the profile and local values are loaded as expected.

**Expected result:** know how to disable the client per environment without modifying the image.

### Step 5: Verify mandatory configuration sources

Disable Config Client and intentionally omit a required property. Add validation so the application reports a clear error. Then supply the property from an environment variable and confirm the application starts.

**Expected result:** understand that running standalone requires replacement sources and validation of configuration completeness.

## 14. Self-Check

1. What does `spring.cloud.config.enabled=false` do?
2. Why must the disable property be placed in a configuration source the client reads before connecting to Config Server?
3. How does `optional:configserver:` differ from disabling Config Client?
4. Does `spring.cloud.config.import-check.enabled=false` disable configuration fetching?
5. How can Config Client be disabled only in the `local` profile?
6. For a legacy bootstrap project, where must the disable property be placed?
7. Why does `spring.cloud.bootstrap.enabled=false` have a broader scope?
8. When Config Client is disabled, how do remote property sources and refreshes via Bus behave?
9. What needs to be checked to confirm the application truly runs standalone?
10. Why does local configuration need validation for mandatory properties?

Upon completing the hands-on exercise, learners can disable Config Client for the right environment, distinguish disabling the client from optional imports or disabling import check, prepare replacement configuration, and verify that a Spring Boot application can run standalone.

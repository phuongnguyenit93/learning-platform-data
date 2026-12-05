# When `bootstrap.yml` Is Read and How to Enable the Legacy Mechanism

In early Spring Cloud versions, the Config Client typically fetched configuration from the Config Server through a separate initialization mechanism called the **bootstrap context**. The `bootstrap.yml` file contains information needed before Spring Boot creates the main application context, such as the application name, profile, and Config Server address.

Starting with Spring Boot 2.4 and modern Spring Cloud release trains, the Config Data API along with `spring.config.import` became the recommended integration approach. The bootstrap context is no longer enabled automatically in newer Spring Cloud lines. However, some legacy systems still require this mechanism because they depend on bootstrap listeners, bootstrap property sources, or extension libraries built around it.

This article explains when `bootstrap.yml` is read, the conditions for enabling the bootstrap context, how the Config Client uses the information in the file to contact the Config Server, configuration precedence, and how to gradually migrate to Config Data import.

## 1. What Is the Bootstrap Context?

The bootstrap context is a parent Spring ApplicationContext created before the main application context. Its purpose is to load the settings needed to prepare the environment for the application, especially property sources from external configuration systems.

The initialization flow in traditional bootstrap mode can be illustrated as follows:

```mermaid
flowchart TD
    A[JVM starts] --> B[Bootstrap listener]
    B --> C[Create bootstrap context]
    C --> D[Read bootstrap.yml]
    D --> E[Initialize Config Client]
    E --> F[Call Config Server]
    F --> G[Receive remote PropertySources]
    G --> H[Create main application context]
    H --> I[Merge Environment]
    I --> J[Bind properties and create beans]
```

The bootstrap context prepares data before the main application completes its initialization process. The main application context inherits the environment and can use the property sources loaded during the bootstrap phase.

This parent-child organization historically enabled the Config Client to fetch centralized configuration before business beans were created. As a result, settings such as datasource URLs, timeouts, or feature flags could be bound on initial startup.

## 2. When Is `bootstrap.yml` Read?

`bootstrap.yml` is read as bootstrap configuration when the bootstrap mechanism is enabled. In older Spring Cloud projects, this mechanism was typically enabled automatically by starters in the Spring Cloud ecosystem. Starting from Spring Cloud 2020.0 onward, the bootstrap context is no longer active by default.

There are two common ways to enable the legacy mechanism in versions that still support it:

1. Add the `spring-cloud-starter-bootstrap` dependency to the application.
2. Set `spring.cloud.bootstrap.enabled=true` before Spring Boot creates the main application context, usually via a system property or environment variable.

Maven example:

```xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-bootstrap</artifactId>
</dependency>
```

The dependency version should be managed through a Spring Cloud BOM compatible with Spring Boot, avoiding specifying an arbitrary standalone starter version that does not match the release train.

Or enable via a JVM system property:

```bash
java -Dspring.cloud.bootstrap.enabled=true -jar orders-service.jar
```

Or via an environment variable:

```bash
SPRING_CLOUD_BOOTSTRAP_ENABLED=true
```

The activation setting must be present early enough for the bootstrap listener to recognize it. If `spring.cloud.bootstrap.enabled=true` is placed inside `application.yml` itself, which is read after bootstrap has finished, that setting arrives too late to enable the bootstrap mechanism for the current startup.

When the bootstrap mechanism is not enabled, do not assume Spring Boot will automatically read `bootstrap.yml` as an ordinary configuration file. For modern applications, move Config Server connection details to the appropriate Config Data configuration.

## 3. Where Should `bootstrap.yml` Be Placed?

The file is usually placed on the client application's classpath, for example:

```text
orders-service/
└── src/
    └── main/
        └── resources/
            ├── bootstrap.yml
            └── application.yml
```

A minimal bootstrap configuration:

```yaml
spring:
  application:
    name: orders-service
  cloud:
    config:
      uri: http://config-server:8888
      name: orders-service
      profile: prod
      label: release-2026.11
```

Key properties:

| Property | Meaning |
| --- | --- |
| `spring.application.name` | Application name; typically used as the application name when requesting configuration |
| `spring.cloud.config.uri` | Config Server address |
| `spring.cloud.config.name` | Requested application name; useful when the remote configuration name differs from the application name |
| `spring.cloud.config.profile` | Profile requested by the Config Client |
| `spring.cloud.config.label` | Requested Git branch, tag, or revision |

If `spring.cloud.config.name` is not declared, the Config Client typically uses `spring.application.name`. If no separate profile or label is declared, the client uses the active profile and default label according to server/client configuration.

Do not hard-code tokens, passwords, or private keys in `bootstrap.yml`. This file is usually packaged with the application and may appear in the artifact. Credentials for connecting to the Config Server should be provided via a secret manager, protected environment variables, or the platform's workload authentication mechanism.

## 4. Distinguishing `bootstrap.yml` and `application.yml`

The two files have different roles in the traditional bootstrap model.

`bootstrap.yml` typically contains settings serving the bootstrap phase:

- Application name used to look up configuration.
- Config Server address.
- Profile and label to request.
- Other bootstrap settings needed before the main application context.

`application.yml` typically contains configuration for the application itself:

- HTTP port.
- Logging configuration.
- Default settings for business components.
- Properties that can be overridden by remote configuration according to policy.

Example:

```yaml
# bootstrap.yml
spring:
  application:
    name: orders-service
  cloud:
    config:
      uri: http://config-server:8888
      profile: prod
      label: main
```

```yaml
# application.yml
server:
  port: 8080

orders:
  http:
    connect-timeout: 2s
    read-timeout: 5s
```

Separating the two files helps distinguish information needed to locate the Config Server from application configuration. If the Config Server returns `orders.http.read-timeout=10s`, the remote value can replace the local value according to precedence order and the active override policy.

## 5. Bootstrap Property Sources and Precedence Order

The bootstrap context creates property sources and adds them to the main application context's environment. Distinguish the property source coming from `bootstrap.yml` from property sources returned by the Config Server.

- Properties from `bootstrap.yml` are passed into the child context according to the bootstrap mechanism's rules. In the traditional model, local configuration of the application context such as `application.yml` can override values declared in `bootstrap.yml`.
- Remote property sources from the Config Server have their own precedence policy. By default, remote sources generally have higher precedence than local configuration; whether local overrides are permitted depends on properties sent by the server such as `spring.cloud.config.allowOverride`, `overrideNone`, and `overrideSystemProperties`.
- Environment variables, system properties, and command-line arguments still participate in the Spring Environment according to Spring Boot's precedence rules and the remote override policy.

For example, the bootstrap file specifies the server address:

```yaml
spring:
  cloud:
    config:
      uri: http://config-server:8888
```

The application file may contain a default business value:

```yaml
orders:
  http:
    read-timeout: 5s
```

Config Server returns:

```yaml
orders:
  http:
    read-timeout: 10s
```

Do not infer the final value solely from which file contains the key. Inspect the remote property source, override flags, and the client's Environment. Exact ordering details may vary depending on the Spring Cloud version and how sources are registered.

## 6. Setting Up Config Client with the Bootstrap Mechanism

A Config Client application using bootstrap can declare these dependencies:

```xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-config</artifactId>
</dependency>

<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-bootstrap</artifactId>
</dependency>
```

The first dependency provides the Config Client; the second dependency enables the bootstrap context in versions supporting this mechanism.

A more complete configuration example:

```yaml
# bootstrap.yml
spring:
  application:
    name: orders-service
  cloud:
    config:
      uri: http://config-server:8888
      name: orders-service
      profile: ${SPRING_PROFILES_ACTIVE:prod}
      label: ${CONFIG_LABEL:main}
      fail-fast: true
```

`fail-fast: true` tells the application to fail when remote configuration cannot be fetched according to the corresponding client mechanism. This is the right choice if centralized configuration is mandatory for the application to function properly.

Retry can be added if the project has configured retry dependencies and properties compatible with the Spring Cloud Config version in use. Retry helps handle cases where the Config Server is just starting up or the connection is temporarily interrupted; it does not replace checking server health and availability.

## 7. Configuring Profile, Label, and Application Name

The Config Client passes application, profile, and label so the Config Server selects the configuration set.

Example:

```text
application = orders-service
profile     = prod
label       = release-2026.11
```

The Config Server can be tested using its endpoint:

```bash
curl http://localhost:8888/orders-service/prod/release-2026.11
```

If the application name is incorrect, the server may return shared configuration while missing the application-specific file. If the profile is wrong, the client may receive dev values while running in production. If the label is not pinned, the server may use the default label and return a different revision than expected.

In legacy systems, verify which bootstrap values were loaded before the Config Client sends its request. Startup logs and the Config Server's Environment endpoint help confirm the actual request.

## 8. Verifying That Bootstrap Is Actually Working

You can verify layer by layer:

1. Check the dependency tree to see whether `spring-cloud-starter-bootstrap` is on the runtime classpath.
2. If using an activation flag, confirm the system property or environment variable is present before the JVM starts.
3. Enable appropriate logging for Spring Cloud Config Client and bootstrap in development environments.
4. Start the application and check the logs for the step that calls the Config Server.
5. Call the Config Server's Environment endpoint with the exact application/profile/label.
6. Inspect the Environment and `@ConfigurationProperties` beans on the client side.

You can check server health:

```bash
curl http://localhost:8888/actuator/health
```

And inspect the configuration returned by the server:

```bash
curl http://localhost:8888/orders-service/prod/main
```

If the application does not call the Config Server, check whether the bootstrap mechanism is enabled and the dependencies are compatible. If it does call the server but receives the wrong configuration, check the application name, profile, label, Git revision, and property source ordering.

Do not expose the full Environment or ConfigProps endpoints publicly for debugging. Those endpoints can reveal internal URLs and sensitive data; enable them only on an administrative network with proper authentication and authorization.

## 9. Common Errors

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `bootstrap.yml` is not read | Bootstrap context is not enabled in the current release train | Add a compatible starter or enable the flag from JVM/environment |
| `spring.cloud.bootstrap.enabled` has no effect | Placed in application.yml, too late for the bootstrap listener to detect | Set via system property or environment before startup |
| Config Client does not call Config Server | Missing Config Client starter, wrong URI, or bootstrap not active | Check dependencies, bootstrap settings, and logs |
| Receives another application's config | Incorrect `spring.application.name` or `spring.cloud.config.name` | Confirm the application name in the request |
| Receives unexpected profile | Active profile differs from bootstrap profile | Check actual active profile and request |
| Does not receive expected Git revision | Label is not specified or branch/tag does not exist | Check `spring.cloud.config.label` and endpoint |
| Local value does not override remote | Remote override policy does not allow it | Check override flags configured on the server side |
| Application starts with missing config | Fail-fast is disabled or remote source is optional | Determine whether configuration is a mandatory dependency |

## 10. When Should You Keep the Bootstrap Mechanism?

You can keep bootstrap during a transition period if:

- A legacy application depends on bootstrap listeners or bootstrap property sources.
- An internal library needs the bootstrap context to load configuration before the application context.
- All configuration and testing cannot yet be migrated to Config Data import in a single release.
- The current Spring Boot/Spring Cloud versions still support bootstrap according to the project's compatibility matrix.

If keeping the legacy mechanism, pin compatible Spring Boot and Spring Cloud versions, test upgrades, and explicitly document the dependency enabling bootstrap. Do not rely on legacy default behavior in a project that has upgraded its release train.

## 11. Migrating from `bootstrap.yml` to Config Data Import

For modern applications, the recommended way to integrate Config Server is declaring `spring.config.import` in `application.yml`:

```yaml
spring:
  application:
    name: orders-service
  profiles:
    active: prod
  config:
    import: "configserver:http://config-server:8888"
  cloud:
    config:
      label: release-2026.11
```

The new approach does not require a bootstrap context to call the Config Server. The Config Data loader processes the import during Spring Boot's configuration loading phase.

A safe migration path:

1. Check Spring Boot and Spring Cloud versions compatible with the Config Data API.
2. List all properties currently placed in `bootstrap.yml`.
3. Move the application name, profile, label, and Config Server URI to appropriate settings in `application.yml` or environment variables.
4. Replace the bootstrap dependency with modern Config Client configuration if no remaining libraries depend on the bootstrap context.
5. Declare `spring.config.import=configserver:...`; explicitly decide whether the Config Server is required or optional.
6. Re-verify property source ordering, remote overrides, profiles, and labels.
7. Run integration tests against the Config Server and verify bound values before deploying.
8. Remove the bootstrap starter only after confirming no components still need the bootstrap context.

Do not maintain both configuration loading mechanisms simultaneously without a clear reason. Mixing legacy bootstrap and Config Data import can cause multiple calls to the Config Server or duplicate property sources, making precedence order hard to explain.

## 12. Operational Principles

- Enable the bootstrap context only when the application or a library genuinely needs the legacy mechanism.
- Use `spring-cloud-starter-bootstrap` or an early activation flag as supported by your version.
- Place `bootstrap.yml` on the client classpath and keep only settings needed for bootstrap.
- Use explicit application name, profile, and label to identify remote configuration.
- Distinguish bootstrap property sources from remote property sources; verify actual precedence.
- Configure fail-fast and retry according to how critical the Config Server is.
- Never store plaintext credentials in `bootstrap.yml` or artifacts.
- Protect logs, Actuator, and configuration endpoints.
- Plan to migrate to `spring.config.import` when upgrading Spring Boot/Spring Cloud.

The bootstrap context is an important historical mechanism of Spring Cloud Config Client. It allowed applications to load connection information and remote configuration before the main application context was created. Understanding activation timing, property sources, and precedence order helps maintain legacy systems safely while establishing a foundation to migrate to Config Data import without unexpected configuration behavior changes.

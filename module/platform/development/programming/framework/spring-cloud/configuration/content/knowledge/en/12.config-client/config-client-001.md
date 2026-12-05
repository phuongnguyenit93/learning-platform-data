# Connecting to Config Server with spring.config.import=configserver:

Spring Cloud Config Client lets a Spring Boot application fetch configuration from a Config Server during the configuration loading phase. Using Spring Boot's Config Data mechanism, the application declares `spring.config.import` with a location starting with `configserver:`. Config Client uses this location to connect to the server, request configuration by application, profile, and label, and add the received property sources into the Spring `Environment`.

This integration approach allows the application to fetch centralized configuration early during startup, before business beans are created. As a result, beans such as `@ConfigurationProperties` can receive remote values on the very first binding pass.

## 1. Adding the Config Client Dependency

The application needs the `spring-cloud-starter-config` starter. The Spring Cloud version must be compatible with the Spring Boot version and should be managed using the `spring-cloud-dependencies` BOM.

Maven:

```xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-config</artifactId>
</dependency>
```

Gradle:

```kotlin
dependencies {
    implementation("org.springframework.cloud:spring-cloud-starter-config")
}
```

The starter provides the components that allow Spring Boot to recognize the `configserver:` location and load data from Spring Cloud Config Server. The client application does not need to add the `spring-cloud-config-server` dependency; that dependency is for the application acting as the configuration provider.

## 2. Declaring spring.config.import

In `application.yml`, declare the Config Server with `spring.config.import`:

```yaml
spring:
  application:
    name: billing-api
  config:
    import: "optional:configserver:http://localhost:8888"
```

The location has three parts to recognize:

- `configserver:` is the prefix that tells Config Data this is a configuration source from Spring Cloud Config.
- `http://localhost:8888` is the Config Server address in the example.
- `optional:` is an optional prefix that allows the application to continue starting up if the remote configuration source cannot be loaded.

If you want Config Server to be a mandatory source, omit `optional:`:

```yaml
spring:
  config:
    import: "configserver:http://config-server:8888"
```

With a mandatory import, connection failures or configuration loading errors will cause startup to fail. This is usually the right choice when the application cannot operate safely without centralized configuration. With an optional import, the application can start up using the remaining configuration sources; use it only when local defaults are safe enough and the application can operate in that state.

You do not need to create `bootstrap.yml` just to enable Config Client via Config Data import. This is the modern integration mechanism in Spring Boot. Legacy projects using bootstrap context may need a different configuration approach; avoid mixing the two mechanisms unless there is a clearly identified compatibility reason.

## 3. Config Server URI and Defaults

You can place the URI directly in the location:

```yaml
spring:
  config:
    import: "configserver:http://config-server:8888"
```

Or use `configserver:` without writing the URI and configure the address via `spring.cloud.config.uri`:

```yaml
spring:
  cloud:
    config:
      uri: http://config-server:8888
  config:
    import: "configserver:"
```

If no URI is specified in either place, Config Client typically uses the default address `http://localhost:8888`. This is convenient when running locally, but deployed environments should explicitly declare the hostname and port of the Config Server.

The address in `spring.config.import` is directly tied to the location being loaded. If you use multiple environments, you can provide the URI via an environment variable or deployment configuration:

```yaml
spring:
  config:
    import: "optional:configserver:${CONFIG_SERVER_URL:http://localhost:8888}"
```

The `CONFIG_SERVER_URL` variable can be set per runtime environment. Do not put credentials in the URL if you can configure authentication separately; URLs can appear in logs, process listings, or diagnostic information.

## 4. Selecting application, profile, and label

Config Client sends the application, profile, and label tuple so Config Server can find the right configuration set. You can declare them alongside the import:

```yaml
spring:
  application:
    name: billing-api
  profiles:
    active: prod
  cloud:
    config:
      label: release-2026
  config:
    import: "configserver:http://config-server:8888"
```

Meaning of the properties:

| Property | Meaning |
| --- | --- |
| `spring.application.name` | Default application name requested by the client, here `billing-api` |
| `spring.profiles.active` | Active profile, here `prod` |
| `spring.cloud.config.label` | Requested Git branch, tag, or revision, here `release-2026` |
| `spring.cloud.config.name` | Can override the application name used specifically for Config Server queries |
| `spring.cloud.config.profile` | Can override the profile used for Config Server queries |

If no separate name is set, the client uses `spring.application.name`. If there is no active profile, Config Server is typically queried with the `default` profile. If no label is declared, the server may use its configured default label. For production, you should choose profile and label explicitly so the result is traceable.

## 5. When Does Config Data Import Happen?

Spring Boot processes Config Data during the `Environment` preparation phase, before creating most application beans. Config Client recognizes the `configserver:` location, contacts Config Server, and loads the returned property sources. Afterward, bean creation and configuration binding continue with an `Environment` that already contains the remote data.

General startup flow:

```mermaid
sequenceDiagram
    participant App as Spring Boot Client
    participant Config as Config Server
    participant Git as Git Backend
    App->>App: Read application.yml
    App->>App: Detect spring.config.import=configserver:
    App->>Config: GET /{application}/{profile}/{label}
    Config->>Git: Read configuration by revision
    Git-->>Config: Files and property sources
    Config-->>App: Environment JSON
    App->>App: Merge Config Data and other sources
    App->>App: Create beans and bind @ConfigurationProperties
```

Because Config Server is called during the configuration loading phase, the server's address, DNS, TLS, authentication, and availability can all affect startup. With a mandatory import, the client must fetch the configuration before startup can succeed.

## 6. Precedence Between Local and Remote Configuration

When a Config Data import is declared in a configuration document, values from the imported source have higher precedence than the document that declared that import. This allows Config Server to provide centralized values to replace local defaults in the same document.

Local example:

```yaml
acme:
  billing:
    connect-timeout: 2s

spring:
  config:
    import: "configserver:http://config-server:8888"
```

If Config Server also provides `acme.billing.connect-timeout`, the value from the imported source overrides the value in this document. Higher-precedence sources in Spring Boot, such as environment variables, system properties, and command-line arguments, can still override configuration loaded remotely.

When multiple Config Data locations are imported, declaration order and document order affect which source wins on duplicate keys. Inspect the actual `Environment` rather than assuming that every value from Git always overrides every other source.

## 7. Optional or Mandatory?

Choosing `optional:` is a decision about whether the application is allowed to start up when remote configuration cannot be fetched.

| Mode | When Config Server is unavailable | Suitable when |
| --- | --- | --- |
| `optional:configserver:` | Can continue with remaining configuration sources | Remote configuration is an optional supplement and local fallback is safe |
| `configserver:` | Startup fails if the mandatory source cannot be loaded | Centralized configuration contains essential values for the application to operate properly |

For example, a payment service should not start up automatically with unverified default endpoints or security policies. For that service, a mandatory import is usually safer. A local tool or a demo application may use optional if it has a complete local configuration set.

`optional:` does not mean all configuration errors are ignored. The application can still fail due to validation, invalid data types, or missing required properties after all configuration sources are processed. Use validation on `@ConfigurationProperties` to detect missing or invalid configuration at startup.

## 8. Waiting for Config Server Readiness and Handling Connection Errors

In distributed deployments, Config Client may start up before Config Server is ready. With a mandatory import, this situation can cause the client to fail. You need to design deployment ordering, readiness probes, and retries appropriately.

Items to check:

- Can Config Server's DNS and hostname be resolved from the client's runtime environment?
- Do ports and network policies allow the connection?
- Is Config Server ready to read the Git backend or composite repository?
- Are Git credentials, TLS certificates, and repository read permissions valid?
- Do the application, profile, and label requested by the client exist?

Spring Cloud Config Client supports retry configuration when waiting for Config Server to start up or recover. The exact declaration syntax and required dependencies depend on the Spring Cloud version; check the documentation for the release train you are using. Avoid infinite retries or overly short retry intervals, as they can increase load while Config Server or Git is experiencing an outage.

If using an optional import, you should still emit an alert when the remote source fails to load. Without monitoring, the application might start up with local default values without the operations team realizing that centralized configuration is missing.

## 9. Authentication and Securing Connections

Config Server may return internal URLs, connection details, or sensitive data. The client-server connection should use TLS and an appropriate authentication mechanism. If the server requires HTTP Basic authentication, Config Client can be configured with username/password via external configuration or environment variables using the properties supported by your version.

Example passing sensitive credentials via placeholders:

```yaml
spring:
  cloud:
    config:
      username: ${CONFIG_SERVER_USERNAME}
      password: ${CONFIG_SERVER_PASSWORD}
  config:
    import: "configserver:https://config-server.internal:8888"
```

Do not commit real usernames/passwords to Git. Grant least-privilege read access to each client, protect secrets with a secret manager, and do not disable TLS certificate verification in production. You should also protect the Config Server endpoints because a client can receive all property sources that its permissions allow.

## 10. Verifying the Connection from Config Client

First, test the Config Server endpoint directly with the expected application, profile, and label:

```bash
curl -i "https://config-server.internal:8888/billing-api/prod/release-2026"
```

If the response succeeds, inspect `name`, `profiles`, `label`, `version`, and `propertySources`. Then start Config Client and observe the logs to confirm that the Config Data import was processed.

A configuration bean that can be used to verify binding:

```java
@ConfigurationProperties(prefix = "acme.billing")
@Validated
public record BillingProperties(
        @NotNull Duration connectTimeout,
        @Min(1) int retryMaxAttempts
) {}
```

Register it with `@ConfigurationPropertiesScan` or `@EnableConfigurationProperties`. If the bound values are incorrect, check in order:

1. Is the client actually using `spring.config.import` with the right URI?
2. Is the request sending the right application, profile, and label?
3. Does Config Server return a property source containing the required key?
4. Is a local source, environment variable, or command-line argument overriding the remote value?
5. Can the value be converted to the Java type and pass validation?

Do not enable or expose diagnostic endpoints such as `env` and `configprops` in untrusted environments. These endpoints can reveal key names, configuration sources, or sensitive data if not properly protected.

## 11. Common Errors

| Symptom | Causes to check |
| --- | --- |
| `No spring.config.import property has been defined` or client does not load Config Data | Missing `spring.config.import` or missing Config Client starter |
| Cannot connect to Config Server | URI, DNS, port, TLS, network policy, or authentication |
| Startup fails when server is temporarily unavailable | Mandatory import without retry or improper deployment ordering |
| Application runs but uses local values | Optional import was skipped, or a higher-precedence source overrides it |
| Application configuration not found | Incorrect `spring.application.name`, `spring.cloud.config.name`, profile, or label |
| Property is present in the response but bean does not receive it properly | Property name, relaxed binding, conversion, validation, or bean registration |

Read the root cause error and Config Data logs before changing multiple properties at once. A valid Config Server response that binds incorrectly to a bean is a client `Environment` or binder issue; conversely, a response missing property sources needs to be fixed on the server, Git repository, or query tuple.

## 12. Recommended Implementation Workflow

1. Choose compatible Spring Boot and Spring Cloud versions; import the Spring Cloud BOM.
2. Add `spring-cloud-starter-config` to Config Client.
3. Declare `spring.application.name`, profile, and label per deployment environment.
4. Declare `spring.config.import` with an explicit Config Server URI.
5. Choose optional or mandatory based on whether the application can operate safely without remote configuration.
6. Configure TLS, authentication, and secrets outside the repository.
7. Verify the Config Server endpoint before starting the client.
8. Inspect Config Data logs, response metadata, and bound values.
9. Configure retry, readiness, and alerting for when Config Server is unavailable.

With `spring.config.import=configserver:`, Config Client integrates centralized configuration fetching directly into Spring Boot's configuration loading process. When URI, application, profile, label, and optional/mandatory policy are declared clearly, the application can start with the right configuration set, detect connection errors early, and maintain consistent behavior across environments.

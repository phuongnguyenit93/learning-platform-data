# Missing `spring.config.import` or Config Client Not Enabled

When a Spring Boot application does not receive configuration from Spring Cloud Config Server, you first need to determine whether the Config Client is actually enabled. For Spring Boot 2.4 and later, the default integration method is to include `configserver:` in `spring.config.import`. Simply declaring `spring.cloud.config.uri` does not replace this import step. If the application uses the legacy Config First Bootstrap mechanism, bootstrap must be enabled separately and the Config Server address must be available in `bootstrap.yml` or environment variables.

Two situations are often confused:

- **Config Client is not enabled yet:** the dependency is missing from the runtime classpath, `spring.cloud.config.enabled=false`, `spring.config.import` is missing in Config Data mode, or legacy bootstrap has not been enabled.
- **Config Client ran but failed to fetch configuration:** the import was processed, but there is an issue with the URL, DNS, port, credentials, TLS, application name, profile, label, or Config Server/backend.

Distinguishing between these two groups avoids changing network settings or the Config Server when the application has not sent any request at all, and avoids adding dependencies or flags when the client is already running but misconfigured.

## 1. Understand the Two Ways to Enable Config Client

Spring Cloud Config Client has two main ways to load configuration. Choose one according to your application's version and architecture.

| Approach | Mechanism | Activation Configuration |
|---|---|---|
| Config Data Import | Spring Boot reads `spring.config.import` during the Config Data phase and calls Config Server | `spring.config.import=optional:configserver:` or `configserver:` |
| Legacy Config First Bootstrap | Bootstrap context is initialized before the Application Context and loads remote property sources | Enable bootstrap with `spring.cloud.bootstrap.enabled=true` or `spring-cloud-starter-bootstrap`; set the URI in `bootstrap.yml` |

With Spring Boot 2.4 and later, Config Data Import is the default approach recommended by Spring Cloud. Neither `bootstrap.yml` nor `spring-cloud-starter-bootstrap` is needed just to use `spring.config.import`. Spring Boot versions prior to 2.4 do not support Config Data import in this way; use the bootstrap mechanism compatible with the Spring Cloud version in use.

Legacy Bootstrap is an older compatibility mechanism. If you choose this approach, bootstrap must be enabled explicitly. Simply having `spring-cloud-starter-config` on the classpath does not automatically enable legacy bootstrap in current releases.

## 2. Check the Config Client Dependency

The application requires the `org.springframework.cloud:spring-cloud-starter-config` dependency. This is the starter that pulls Config Client onto the runtime classpath.

### Maven

Declare the Spring Cloud BOM compatible with the Spring Boot version in use:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.cloud</groupId>
            <artifactId>spring-cloud-dependencies</artifactId>
            <version>${spring-cloud.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-starter-config</artifactId>
    </dependency>
</dependencies>
```

Do not pick a starter version independently of the release train. Use the Spring Boot/Spring Cloud compatibility matrix, import the right BOM, and avoid mixing Spring Cloud versions from different release trains in the same runtime.

### Gradle

```groovy
dependencies {
    implementation 'org.springframework.cloud:spring-cloud-starter-config'
}
```

If using the Gradle dependency management plugin or Spring dependency management, import the corresponding Spring Cloud BOM to manage versions just like Maven.

### Verify the Dependency Is Actually on the Runtime Classpath

With Maven:

```bash
mvn dependency:tree -Dincludes=org.springframework.cloud:spring-cloud-starter-config,org.springframework.cloud:spring-cloud-config-client
```

With Gradle:

```bash
./gradlew dependencies --configuration runtimeClasspath
```

Check the dependency in the module that produces the executable JAR/container, not just in a parent POM or another module. A dependency declared in `dependencyManagement` without being added to `dependencies` is not yet present in the application. If a dependency has `test` or `provided` scope, it may not appear in the runtime artifact.

If `spring-cloud-config-client` is not visible in the dependency tree, Config Client cannot process the `configserver:` import. Check dependency exclusions, version conflicts, and fat JAR packaging.

## 3. Minimal Configuration with `spring.config.import`

Spring Boot 2.4 and later provide the Config Data API through `spring.config.import`. This is the default way recommended by Spring Cloud Config to load configuration from Config Server.

### `application.yml`

```yaml
spring:
  application:
    name: order-service
  config:
    import: "optional:configserver:http://config.internal:8888"
```

### `application.properties`

```properties
spring.application.name=order-service
spring.config.import=optional:configserver:http://config.internal:8888
```

If you omit the address after `configserver:`, Config Client defaults to calling `http://localhost:8888`:

```yaml
spring:
  config:
    import: "optional:configserver:"
```

An address written directly in the import takes precedence over `spring.cloud.config.uri`. Therefore, if a file has `spring.config.import: configserver:http://localhost:8888` while the `SPRING_CLOUD_CONFIG_URI` environment variable points to a different host, the client still uses the URL in the import.

### Distinguish `optional` from Required Import

```yaml
spring:
  config:
    import: "optional:configserver:http://config.internal:8888"
```

`optional:` allows the application to continue starting if Config Server cannot be reached or the optional config source does not exist. This is still a Config Server import; it does not disable Config Client.

```yaml
spring:
  config:
    import: "configserver:http://config.internal:8888"
```

Without `optional:`, Config Server is a required source. If configuration cannot be fetched, the application halts startup. This is appropriate when the application cannot run safely without remote configuration, such as required endpoints or credentials.

Do not use `optional:` to hide connectivity errors in production. If an application can start without certain configuration values, it must have safe defaults and validation that prevents the application from running when required values are missing.

## 4. What Does the “No spring.config.import set” Error Mean?

When Config Client is on the classpath but the application does not declare an import in Config Data mode, Spring Cloud may halt startup with a message similar to:

```text
No spring.config.import property has been defined

Action:
Add a spring.config.import=configserver: property to your configuration.
If configuration is not required add spring.config.import=optional:configserver: instead.
```

This message indicates that the Config Client dependency was detected, but the required `configserver:` declaration was not found. It does not prove that Config Server is down.

How to handle it:

1. If the application needs Config Server, add `spring.config.import=configserver:` or `optional:configserver:` with the appropriate URL.
2. If the application uses legacy bootstrap, confirm that bootstrap is actually enabled and that the two configuration loading approaches are not mixed.
3. If the application does not need Config Server in that environment, consider removing the starter from the module or configuring that environment specifically according to what the version in use supports.
4. Do not merely disable the import check just to make the application start if remote configuration is still needed; skipping the check does not create remote property sources.

Some older releases suggest the property `spring.cloud.config.import-check.enabled=false` to disable the check step. This only disables that version's guard; it is not a way to configure Config Server and does not prove the client was enabled properly. Check the documentation for your exact release train before using it; prefer declaring the import explicitly.

## 5. Where to Place the Import So Spring Boot Reads It

Config Client needs to know it must call Config Server before it can receive configuration from Config Server. Therefore, `spring.config.import` must reside in a local configuration source or a bootstrap source already available at the time Config Data is processed.

Suitable locations:

- `src/main/resources/application.yml`.
- `src/main/resources/application.properties`.
- An external config file outside the JAR passed via `spring.config.location` or `spring.config.additional-location`.
- The `SPRING_CONFIG_IMPORT` environment variable.
- Corresponding JVM/command-line arguments.

Environment variable example:

```bash
SPRING_CONFIG_IMPORT=optional:configserver:http://config.internal:8888
SPRING_APPLICATION_NAME=order-service
```

Locations that cannot trigger the initial load on their own:

- `spring.config.import` existing only in the Git repository served by Config Server.
- `spring.config.import` placed in a remote file that can only be read after Config Client has connected.
- A profile-specific file that is not activated by any profile.
- An external file outside the JAR that is not in Spring Boot's search path.

This is a dependency cycle: to read remote configuration, you must already know the address and import mechanism beforehand. Keep minimal information such as the import, Config Server URL, and initial authentication credentials in local sources or secret injection.

### Check That the YAML Structure Is Correct

Correct:

```yaml
spring:
  config:
    import: "optional:configserver:http://config.internal:8888"
```

Incorrect due to wrong nesting level:

```yaml
spring:
  cloud:
    config:
      import: "optional:configserver:http://config.internal:8888"
```

The property must be `spring.config.import`, not `spring.cloud.config.import`.

If using `application.properties`, check spelling and delimiters:

```properties
spring.config.import=optional:configserver:http://config.internal:8888
```

Do not set the import value under an arbitrary key like `config.import` or `spring.cloud.config.uri` and expect Config Data to activate automatically.

## 6. Configure Application Name, Profile, and Label

Once the import is enabled, Config Client needs to specify the resource it is requesting from Config Server.

```yaml
spring:
  application:
    name: order-service
  profiles:
    active: prod
  config:
    import: "optional:configserver:http://config.internal:8888"
  cloud:
    config:
      name: order-service
      profile: prod
      label: main
```

Default values:

| Selector | Default Value |
|---|---|
| Application | `${spring.application.name}`, falling back to `application` if missing |
| Profile | Active profiles from the Spring Environment; `default` if none are set |
| Label | Default label defined by Config Server/repository |

You can override selectors with `spring.cloud.config.name`, `spring.cloud.config.profile`, and `spring.cloud.config.label`. The application name should not start with the reserved `application-` prefix, as this can cause confusion when Config Server resolves property sources.

Check that files in the repository follow the convention, for example `order-service.yml`, `order-service-prod.yml`, and `application.yml`. If the client uses the wrong application name or profile, the request may reach Config Server successfully without returning the keys the team is looking for.

### Multiple Requests to Config Server at Startup Are Normal

With Config Data import, Spring Boot may call Config Server first with the `default` profile, and then call again with the active profiles after processing configuration that may activate profiles. Therefore, seeing two or more requests in the logs does not automatically indicate an infinite loop bug. Compare the application/profile/label in each request.

## 7. If Using Legacy Config First Bootstrap

With the legacy mechanism, `spring.config.import` is not used as the activation step. Bootstrap must be enabled before Config Client reads `bootstrap.yml`.

You can add the dependency:

```xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-bootstrap</artifactId>
</dependency>
```

Or enable it via system property/environment variable:

```bash
SPRING_CLOUD_BOOTSTRAP_ENABLED=true
```

In `bootstrap.yml`:

```yaml
spring:
  application:
    name: order-service
  cloud:
    config:
      uri: http://config.internal:8888
      name: order-service
      profile: prod
      label: main
```

The `spring.cloud.bootstrap.enabled=true` property must be available as a system property or environment variable so bootstrap is enabled early enough. If it is only placed in `application.yml`, that file may be read after the point when bootstrap needs to know this flag.

In legacy mode, `bootstrap.yml` provides the minimal properties required to connect. If Config Client is running in Config Data mode, `bootstrap.yml` is not read automatically just because the file exists; switching to legacy bootstrap must be done intentionally.

Do not add `spring-cloud-starter-bootstrap` to every project just to work around a missing import error. Determine the current mode and only use bootstrap when compatibility with a legacy architecture is required.

## 8. If Using Discovery First Lookup

Discovery First lets the client locate Config Server through a service registry instead of hardcoding a URL. In Config Data mode, you still need to declare the import:

```yaml
spring:
  application:
    name: order-service
  config:
    import: "optional:configserver:"
  cloud:
    config:
      discovery:
        enabled: true
        service-id: configserver
```

A Discovery Client implementation, such as Eureka or Consul, must be on the classpath and the registry address must be configured. `spring.cloud.config.discovery.enabled` defaults to `false`; the default service ID is `configserver`.

If Config Server registers under a different service ID, update `spring.cloud.config.discovery.service-id` to match. Verify the registry has healthy instances and the client can resolve that service ID.

Discovery First adds a network round trip to look up the service registration before calling Config Server. If the service registry is unavailable, the client may fail to find Config Server even though Config Server is running. Distinguish discovery errors from Config Server HTTP errors.

## 9. Check Whether Config Client Is Disabled

`spring.cloud.config.enabled` is the flag that enables/disables remote configuration and defaults to `true`.

```yaml
spring:
  cloud:
    config:
      enabled: true
```

Check all sources that can override this flag:

- `application.yml` and `application-<profile>.yml`.
- The `SPRING_CLOUD_CONFIG_ENABLED` environment variable.
- JVM system property `-Dspring.cloud.config.enabled=false`.
- Command-line option `--spring.cloud.config.enabled=false`.
- Config import/profile-specific documents and bootstrap configuration in legacy mode.

If the final effective flag is `false`, Config Client does not perform remote configuration according to that setting. Do not confuse `health.config.enabled=false` with `spring.cloud.config.enabled=false`: the `health.config.enabled` flag only disables the Config Client Health Indicator, not remote configuration loading.

If certain profiles do not use Config Server, define a clear strategy:

- Separate the dependency from artifacts/modules that do not need Config Client.
- Use `optional:configserver:` import if attempting to connect is acceptable without requiring the server to be available.
- Use per-environment disabling configuration if the release in use properly supports that Config Data flow; verify via logs and tests that no remote requests are issued.

Do not leave an accidental `spring.cloud.config.enabled=false` in a shared file or production environment variable.

## 10. Check URL and Connectivity After Import Is Enabled

Config Client defaults to assuming Config Server is at `http://localhost:8888`. The server only listens at that address if the configuration/deployment binds that port. Inside a container, `localhost` refers to that container itself, not the host or another Config Server container.

Verify:

```yaml
spring:
  config:
    import: "configserver:http://config-server:8888"
```

Check DNS and TCP from the actual environment where Config Client runs. For example, inside a container or pod, `config-server` must resolve to a service/host reachable by the application.

Call the Config Server endpoint directly to separate client issues from server issues:

```bash
curl -i http://config-server:8888/order-service/prod/main
```

If Config Server uses a context path or gateway prefix, the URL in the import must include that exact prefix. If the server requires HTTP Basic, OAuth2, or client TLS, Config Client must have the corresponding credentials/certificates.

HTTP Basic example:

```yaml
spring:
  config:
    import: "configserver:https://config.internal:8888"
  cloud:
    config:
      username: ${CONFIG_SERVER_USER}
      password: ${CONFIG_SERVER_PASSWORD}
```

Do not put passwords/tokens into Git or on a command line that can easily be captured in process listings. Use a secret manager or platform-managed environment variables.

## 11. Timeout, Fail-Fast, and Retry

If Config Server is a required source, use an import without `optional:` so startup fails when configuration cannot be fetched. If you want to retry when the server is temporarily unavailable, enable retry according to your version:

```yaml
spring:
  cloud:
    config:
      fail-fast: true
      retry:
        enabled: true
        max-attempts: 6
        initial-interval: 1000
        max-interval: 5000
        multiplier: 1.5
      request-connect-timeout: 2000
      request-read-timeout: 5000
```

With Config Data import, omitting `optional:` already produces the behavior of failing if Config Server is unreachable. `spring.cloud.config.fail-fast` is still used in some retry and legacy bootstrap configurations. Spring Cloud Config 5.1 documentation notes that retry uses Spring Framework's built-in support and does not require an additional Spring Retry dependency; prior to 5.1, built-in retry relied on Spring Retry. Check your exact release train before adding dependencies.

If `spring.config.import` is placed in a profile-specific file, retry parameters may need to be passed as query parameters on the import URI according to the documentation for your version:

```properties
spring.config.import=configserver:https://config.internal:8888?fail-fast=true&max-attempts=10&initial-interval=1000&max-interval=5000&multiplier=1.5
```

Retry only handles transient failures. It will not fix a wrong URL, `401/403`, a wrong application name, a non-existent label, or YAML syntax errors in the repository.

## 12. Inspect Using Logs and Actuator

### Temporarily Enable Logging

During investigation, you can raise log levels for Config Client and Config Data:

```yaml
logging:
  level:
    org.springframework.cloud.config: DEBUG
    org.springframework.boot.context.config: TRACE
```

Logs help confirm whether the Config Data resolver picked up the `configserver:` import, which URI was used, which profiles were requested, and how the request completed. `TRACE` can generate heavy logging; enable it only briefly, restrict log access, and avoid logging sensitive credentials/headers.

### Check `/actuator/env`

If the application has Actuator and the endpoint is exposed/secured, check for a `configserver:` property source:

```bash
curl -sS http://localhost:8080/actuator/env
```

If a `configserver:...` property source is present, the client loaded at least one remote configuration source. If not, go back and check dependencies, import, enablement flags, startup logs, and network requests.

`/actuator/env` may show that Config Server was called while the expected value is still absent due to a wrong application/profile/label or repository file. This endpoint reflects the client's Environment, not just the raw response from Config Server.

By default, Actuator only exposes `health` over HTTP. To use `env`, you must expose it explicitly and protect the endpoint with authentication/authorization; keep sanitization enabled for passwords, tokens, and secrets.

## 13. Quick Diagnostic Matrix

| Symptom | Common Cause | How to Verify / Fix |
|---|---|---|
| Startup reports `No spring.config.import property has been defined` | Config Client is on the classpath but `configserver:` import is missing in Config Data mode | Add `spring.config.import=optional:configserver:` or a required import |
| `spring.cloud.config.uri` is set but missing-import error still occurs | URI only sets the address; it does not enable Config Data import | Add `spring.config.import=configserver:` |
| `bootstrap.yml` exists but remote config is not loaded | Legacy bootstrap is not enabled; bootstrap files are not read in Config Data mode | Enable `spring.cloud.bootstrap.enabled` early enough or migrate to Config Data import |
| `spring.config.import` is present but no requests are made | Missing starter, `spring.cloud.config.enabled=false`, import in wrong file/profile, or unresolved URI | Check runtime dependencies, effective properties, and Config Data logs |
| App starts up but no remote property source appears | Import uses `optional:`, server is unreachable, or it returns no expected property sources | Check logs, call Config Server directly, inspect `/actuator/env` |
| Requests go to `localhost:8888` inside a container | Import has no URL and falls back to default localhost | Point to a DNS/service name reachable from inside the container |
| Client calls the right server but receives 404 | Wrong application/profile/label, context path, or server backend cannot find the resource | Check `/{application}/{profile}/{label}` endpoint and repository |
| Receives 401/403 | Wrong credentials/token/certificate or insufficient read permissions on Config Server | Check auth and TLS; do not retry indefinitely |
| Discovery First cannot find Config Server | Missing DiscoveryClient, discovery disabled, or wrong service ID | Enable discovery, verify registry and `service-id` |
| Local profile does not need Config Server yet startup still calls it | Import is in a shared file or dependency is enabled for all profiles | Structure imports per profile or disable/remove client per environment |
| Multiple requests during startup | Config Data loads the `default` profile then reloads with active profiles | Compare profiles; this can be normal behavior |
| Remote config is loaded but values do not match expectations | Wrong application/profile/label or local property source override | Check `/actuator/env/{property}` and PropertySource precedence |
| `spring.cloud.config.enabled=false` yet import error still appears | Configuration applied too late or version/import-resolver specific behavior | Check exact release behavior, import-check, and logs; do not rely on flag in remote config |

## 14. End-to-End Verification Procedure

Follow these steps in order against the exact artifact and environment experiencing the issue:

1. **Identify versions:** note Spring Boot, Spring Cloud release train, and the actual `spring-cloud-config-client` version.
2. **Check dependencies:** confirm `spring-cloud-starter-config` is on the runtime classpath.
3. **Select mode:** Config Data Import or legacy Config First Bootstrap; do not rely on `bootstrap.yml` unless bootstrap is enabled.
4. **Check import:** confirm `spring.config.import` is present in local Config Data with the `configserver:` prefix; determine optional vs. required.
5. **Check enablement:** confirm `spring.cloud.config.enabled` is not unintentionally set to `false`.
6. **Check selectors:** confirm application name, active profiles, and label.
7. **Check URL:** confirm import URI or `spring.cloud.config.uri`, context path, DNS, port, and TLS.
8. **Check server independently:** call the Config Server endpoint directly with the matching application/profile/label.
9. **Check startup logs:** verify the resolver, request, response, and specific errors.
10. **Check Environment:** if Actuator is safely exposed, confirm the `configserver:` property source and effective values.
11. **Check multiple replicas:** compare artifacts, env vars, profiles, and imports across pods/instances.
12. **Retest:** perform a clean startup with the exact deployment configuration and confirm import warnings/errors are gone.

## 15. Standard Configuration Checklist

| Item | Passing Condition |
|---|---|
| Runtime dependency | `spring-cloud-starter-config` is on the actual runtime classpath |
| BOM | Spring Cloud BOM is compatible with Spring Boot and does not mix release trains |
| Config mode | Config Data Import or Legacy Bootstrap is chosen explicitly |
| Import | `spring.config.import` includes `configserver:` in a local source when using Config Data |
| Optional policy | `optional:` is used only when remote config can genuinely be absent |
| Config enabled | `spring.cloud.config.enabled` is not unintentionally disabled |
| Legacy bootstrap | Bootstrap is enabled via starter or system property/env var; `bootstrap.yml` contains URI |
| URL | Host, port, scheme, and context path are reachable from the workload |
| Application | `spring.application.name` matches config files; avoid `application-` prefix |
| Profile | Active profiles match configuration on Config Server |
| Label | Label matches branch/tag/commit or server default |
| Authentication | Credentials/token/certificate are available before Config Data import runs |
| Discovery | DiscoveryClient is present and service ID is correct if using Discovery First |
| Logs | Resolver and requests can be verified without exposing secrets |
| Actuator | `/env` is exposed internally only, with authorization and sanitization |

## 16. Key Principles to Remember

- For Spring Boot 2.4 and later, `spring.config.import=configserver:` is the default way to enable Config Client.
- `spring.cloud.config.uri` only provides the address; it does not replace `spring.config.import` in Config Data mode.
- `optional:configserver:` still performs the import but allows the application to start if the remote Config Server is unavailable.
- `bootstrap.yml` is not needed for Config Data Import.
- Legacy Config First requires bootstrap to be enabled before bootstrap configuration is read.
- `spring-cloud-starter-config` must be on the runtime classpath and the Spring Cloud BOM must be compatible.
- `spring.cloud.config.enabled=false` disables remote configuration; `health.config.enabled=false` only disables the health indicator.
- `spring.config.import` must be available in local Config Data; it cannot be declared only inside the repository it is supposed to fetch.
- Config Data may call the server with the `default` profile and then again with active profiles; multiple startup requests can be normal.
- If Config Client already called the server but expected properties are missing, check application/profile/label and local overrides instead of continuing to edit the import.
- After fixing the issue, verify the `configserver:` property source on the exact client instance and check the final values in the Environment.

Diagnosing a missing `spring.config.import` error starts with verifying whether Config Client is on the runtime classpath and whether the application uses Config Data or legacy bootstrap. Next, check the local import, enablement flags, URL, and selectors. Once you separate “client not enabled” from “client called server but failed to retrieve the right data,” troubleshooting becomes much shorter and avoids changing the wrong layer.

## References

- [Spring Cloud Config Client — Config Data Import and Legacy Bootstrap](https://docs.spring.io/spring-cloud-config/reference/client.html)
- [Spring Cloud Config — Quick Start, Dependencies, and Client Setup](https://docs.spring.io/spring-cloud-config/reference/quickstart.html)
- [Spring Boot — Externalized Configuration and Config Data](https://docs.spring.io/spring-boot/reference/features/external-config.html)
- [Spring Cloud — Compatibility Verification](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/spring-cloud-commons.html)

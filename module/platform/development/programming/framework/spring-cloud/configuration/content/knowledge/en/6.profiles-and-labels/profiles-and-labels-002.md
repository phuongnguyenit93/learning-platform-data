# Activating One or More Profiles on the Client

Spring Cloud Config Client needs to know which context the application is running in so it can request the right configuration set from Config Server. The most important pieces of information are the application name, the list of active profiles, and the configuration repository label. The profile determines which configuration layer to apply, while the label determines which configuration version to fetch.

In this lesson, the `catalog-service` service is deployed with the `prod` profile. The service also needs the `observability` profile to enable shared monitoring settings. The client can activate both profiles in the same run; Config Server receives that list and returns the corresponding configuration sources. Beans in the application also see the list of active profiles so Spring selects the right configuration and beans.

## Learning Objectives

After this lesson, you will be able to:

- Activate a single profile or multiple profiles in a Spring Boot Config Client.
- Distinguish the active profiles on the client from the profile used in the Config Server request.
- Append profiles using `spring.profiles.include` or bundle them using profile groups.
- Understand how application name, profile, and label determine the remote configuration set.
- Use profiles in tests and in bean registration conditions.
- Inspect configuration precedence order and troubleshoot cases where a client receives the wrong profile.

## 1. Three Pieces of Information in a Configuration Request

Spring Cloud Config Server serves configuration across three dimensions:

| Component | Meaning | Example |
|---|---|---|
| Application | The service requesting configuration | `catalog-service` |
| Profile | The configuration group to apply | `prod,observability` |
| Label | The branch, tag, or revision of the configuration repository | `release-2026-11` |

The client can send the corresponding request to the endpoint:

```text
GET http://config-server:8888/catalog-service/prod,observability/release-2026-11
```

The path above illustrates Config Server's environment endpoint: `/{application}/{profile}/{label}`. If no label is specified, Config Server uses the default label configured on the server side. Therefore, two clients with the same application name and profile can still receive different configurations if they request different labels.

The `prod` profile indicates that the application runs with production configuration. The `observability` profile can add logging, metrics, or tracing settings. The `release-2026-11` label pins the configuration revision used by this deployment. The three values have distinct roles and do not replace one another.

## 2. Activating a Single Profile on Config Client

Spring Boot reads the `spring.profiles.active` property to determine active profiles. Profiles should be selected from the runtime environment or deployment parameters so the same artifact can be used across multiple environments.

### Using an environment variable

On Linux or macOS:

```bash
SPRING_PROFILES_ACTIVE=prod java -jar catalog-service.jar
```

On PowerShell:

```powershell
$env:SPRING_PROFILES_ACTIVE = "prod"
java -jar catalog-service.jar
```

Spring Boot maps the `SPRING_PROFILES_ACTIVE` variable to the `spring.profiles.active` property. When Config Client starts up, the `prod` profile becomes part of the configuration context and is used when requesting configuration from Config Server.

### Using a command-line argument

```bash
java -jar catalog-service.jar --spring.profiles.active=prod
```

Command-line arguments fit one-off test runs or cases where you want the profile visible directly in the startup command. Command-line properties have high precedence in Spring Boot's configuration mechanism, so they can override a profile value declared in a lower-precedence source.

### Using a JVM property

```bash
java -Dspring.profiles.active=prod -jar catalog-service.jar
```

The `-D` property must be placed before `-jar` because it is a JVM argument. If placed after the JAR name, it is passed to the application program and has no effect as a JVM system property.

### Declaring in application.yml

You can set a default profile in `application.yml`:

```yaml
spring:
  profiles:
    active: local
```

This is convenient for an application that only runs locally during development. For multi-environment applications, let the deployment platform choose the profile via an environment variable or deployment parameter. If you hardcode `prod` inside the artifact, running that same artifact in test or local environments may accidentally use the wrong configuration.

## 3. Activating Multiple Profiles Simultaneously

`spring.profiles.active` accepts a comma-separated list of profiles. For example, a production client needing business configuration and observability configuration:

```bash
SPRING_PROFILES_ACTIVE=prod,observability java -jar catalog-service.jar
```

Or:

```bash
java -jar catalog-service.jar \
  --spring.profiles.active=prod,observability
```

Spring Boot activates both profiles. Config Client sends this profile list in the configuration request; Config Server can combine shared sources with sources specific to `prod` and `observability`.

When multiple profiles declare the same property, profile order can affect the chosen value. In Spring Boot's profile document merging mechanism, a later profile can override values from an earlier profile. Therefore, choose the order deliberately and inspect the actual property sources whenever keys overlap.

For example, if `prod` sets log level `INFO` while `diagnostic` sets log level `DEBUG`, enabling both may cause the final value to depend on profile order and the source order Config Client receives. Avoid relying on implicit ordering when a critical key must have a single unambiguous value; place that key in a source with clearly defined precedence.

### Additional profiles via spring.profiles.include

If every run with a profile also needs to include another profile, you can declare `spring.profiles.include`:

```yaml
spring:
  profiles:
    include:
      - observability
```

When the client activates `prod`, the `observability` profile is also added to the active profile group. This approach suits supplementary profiles such as `metrics`, `tracing`, or `diagnostic` that need to be enabled alongside a base configuration.

The properties `spring.profiles.active`, `spring.profiles.default`, and `spring.profiles.include` must be declared in a non-profile-specific configuration document. Do not place them inside `application-prod.yml` or a document activated only by `prod`, because Spring needs to know the profile list before selecting profile-specific documents.

## 4. Using Profile Groups to Name a Combination

When an environment always requires multiple supplementary profiles, profile groups provide a short name for that combination:

```yaml
spring:
  profiles:
    group:
      production:
        - prod
        - observability
        - metrics
```

When running:

```bash
SPRING_PROFILES_ACTIVE=production java -jar catalog-service.jar
```

Spring activates the `production` profile group and its member profiles `prod`, `observability`, and `metrics`. Config Client uses the resolved profile group to fetch the corresponding configuration.

Profile groups help standardize profile combinations across multiple deployment manifests. Teams can change group members in one place instead of repeating long lists across each environment. The group declaration must reside in a non-profile-specific document, typically `application.yml` or an early-loaded configuration source.

Distinguishing the two mechanisms:

| Mechanism | Purpose | Typical usage |
|---|---|---|
| `spring.profiles.include` | Adds supplementary profiles to the active list | Adding `observability` for an application |
| `spring.profiles.group` | Defines a representative name for a set of profiles | `production` expands to `prod`, `metrics`, `tracing` |

Do not create a group just to hide a confusing list of profiles. Group names should reflect operational intent and member profiles should have clear purposes.

## 5. Default Profile When the Client Selects No Profile

If no profile is activated, Spring uses the default profile named `default`. Config Client may therefore request configuration for the `default` profile. Config Server typically looks up common configuration files such as `application.yml` or `catalog-service.yml` to return base values.

You can change the default profile:

```yaml
spring:
  profiles:
    default: local
```

Only use `local` as the default when that is an intentional convention for the development environment. Production should pass profiles explicitly and can validate profiles at startup to avoid connecting to the wrong resources. A default profile is not a safe way to distinguish environments for critical systems.

In application code, you can read active profiles using `Environment`:

```java
import java.util.Arrays;
import org.springframework.core.env.Environment;
import org.springframework.stereotype.Component;

@Component
public class ProfileReporter {
    public ProfileReporter(Environment environment) {
        String[] profiles = environment.getActiveProfiles();
        System.out.println("Active profiles: " + Arrays.toString(profiles));
    }
}
```

This example is only meant to illustrate how to retrieve the profile list. In a real application, use the project logger and log only profile names; do not log configuration values or secrets.

## 6. Configuring Config Client to Fetch Profiles Remotely

The application needs the `spring-cloud-starter-config` dependency compatible with the Spring Boot and Spring Cloud versions in use. With modern Config Data integration, the client declares `spring.config.import`:

```yaml
# application.yml of catalog-service
spring:
  application:
    name: catalog-service
  config:
    import: "configserver:http://config-server:8888"
  cloud:
    config:
      label: release-2026-11
```

In the configuration above:

- `spring.application.name` specifies the application name that Config Server searches for.
- `spring.profiles.active` is selected from the runtime environment or another configuration source.
- `spring.cloud.config.label` selects the branch, tag, or revision of the configuration repository.
- `spring.config.import` declares where Config Client fetches configuration at startup.

Example production startup with two profiles:

```bash
SPRING_PROFILES_ACTIVE=prod,observability \
SPRING_CLOUD_CONFIG_LABEL=release-2026-11 \
java -jar catalog-service.jar
```

If Config Server is mandatory for the service to operate, keep the import mandatory so the application fails when configuration cannot be fetched. If local runs can use default configuration when Config Server is unavailable, use the `optional:` prefix deliberately:

```yaml
spring:
  config:
    import: "optional:configserver:http://localhost:8888"
```

`optional:` affects behavior when the remote source fails to load; it does not change how profiles are activated. Do not use optional imports in production if the application cannot operate safely without remote configuration.

### Distinguishing the application profile from the remote request profile

In Config Client configuration you may encounter the `spring.cloud.config.profile` property to specify the profile used for requests to Config Server. For normal flows, let the client derive the profile from Spring Boot's active profiles list. Only set a separate remote profile when the architecture genuinely needs to decouple server-side configuration from the profile used to select beans on the client; if the two lists differ, document the reason clearly and test the outcome.

`@Profile` in the application is evaluated against `Environment`'s active profiles. Changing the profile used solely for Config Server requests does not automatically switch `@Profile` beans on the client to another profile. Therefore, normally manage `spring.profiles.active` as the single source of truth.

## 7. Config Server Combining Configuration for Multiple Profiles

Config Server uses the application name and profile list to locate matching configuration files in the backend, usually Git. For `catalog-service` and profiles `prod,observability`, the repository might have this structure:

```text
config-repo/
├── application.yml
├── application-prod.yml
├── application-observability.yml
├── catalog-service.yml
├── catalog-service-prod.yml
└── catalog-service-observability.yml
```

Meaning:

- `application.yml`: shared configuration usable across multiple applications.
- `application-prod.yml`: shared configuration for the `prod` profile.
- `application-observability.yml`: shared configuration for the `observability` profile.
- `catalog-service.yml`: default configuration specific to `catalog-service`.
- `catalog-service-prod.yml`: configuration specific to `catalog-service` when running in production.
- `catalog-service-observability.yml`: observability configuration specific to `catalog-service`.

Config Server merges the matching sources and returns a `propertySources` list. Config Client feeds those sources into Spring Boot's configuration loading process. Business code continues reading keys such as `catalog.search.base-url` via `Environment` or `@ConfigurationProperties`; code does not need to know which file in Git the value came from.

When multiple profiles contain the same key, check the order of `propertySources` returned by Config Server and the source order on the client. Merging order can be affected by Spring Boot version, Spring Cloud version, Config Data imports, and local configuration sources. Avoid assuming a remote value always overrides every local value.

## 8. Profile Order and Configuration Precedence Order

Two rules are frequently confused:

1. **Profile order:** determines how profile-specific documents are combined when multiple profiles are active at once.
2. **PropertySource order:** determines which source supplies the value when the same key appears in multiple sources.

For example, the client activates `prod,observability`. Both profiles may supply the key `logging.level.root`. If the `observability` profile is processed later and the same source layer uses a last-wins rule, its value can replace the `prod` value. Beyond that, environment variables or command-line arguments can still take higher precedence than Config Data sources under Spring Boot rules.

When important configuration gets overridden, check in this sequence:

1. Print active profile names via `Environment.getActiveProfiles()`.
2. Confirm the exact application name and label used by the client.
3. Review the files Config Server assembled for the application and each profile.
4. Inspect the order of `propertySources` in Config Server's response.
5. Check local sources such as environment variables, JVM properties, command-line arguments, and external Config Data.
6. Read the final value via `Environment.getProperty(key)` and confirm which source provides it.

Do not log the full contents of configuration sources. Sources may contain credentials or secret keys. When diagnostics are needed, prefer logging source names and profile names; use protected management endpoints to inspect details according to granted permissions.

## 9. Selecting Beans by One or More Profiles

Spring uses `@Profile` to control which beans or configuration classes are registered. For example, an HTTP adapter used only in production:

```java
@Configuration
@Profile("prod")
public class ProductionClientConfiguration {
    @Bean
    SearchClient searchClient(SearchProperties properties) {
        return new HttpSearchClient(properties.baseUrl());
    }
}
```

A bean can apply to one of several profiles using an array of names:

```java
@Component
@Profile({"local", "test"})
public class StubSearchClient implements SearchClient {
    // Returns stubbed results for local and test.
}
```

In the array form of the annotation, profiles are evaluated with OR logic: the bean is registered when `local` or `test` is active. If both profiles must be active simultaneously, use a profile expression:

```java
@Configuration
@Profile("prod & observability")
public class ProductionObservabilityConfiguration {
    // Bean is only present when both prod and observability are active.
}
```

Spring supports the `!`, `&`, and `|` operators in profile expressions. When an expression combines both `&` and `|`, use parentheses to express intent clearly. Avoid registering two implementations for the same role under the same profile combination unless a clear bean selection mechanism exists.

## 10. Activating Multiple Profiles in Tests

Spring Test supports activating one or more profiles via `@ActiveProfiles`:

```java
@SpringBootTest
@ActiveProfiles({"test", "observability"})
class CatalogServiceIntegrationTest {
    // Test uses test configuration and observability configuration.
}
```

This gives tests a fixed context that does not depend on the `SPRING_PROFILES_ACTIVE` variable on a developer's machine. If a test needs dynamic endpoints from Testcontainers, register them with `@DynamicPropertySource`:

```java
@DynamicPropertySource
static void registerProperties(DynamicPropertyRegistry registry) {
    registry.add("spring.datasource.url", postgres::getJdbcUrl);
    registry.add("spring.datasource.username", postgres::getUsername);
    registry.add("spring.datasource.password", postgres::getPassword);
}
```

This snippet is part of a method inside a test class where a `postgres` container is initialized. Dynamic properties let the test use the exact address and connection details provided by the container.

When tests run in CI, ensure the test profile never uses production endpoints or production secrets. Provision dedicated data and accounts for the pipeline, and verify the active profile list in test logs when the context starts.

## 11. Activating Profiles Programmatically in Java

In cases where a launcher needs to add an auxiliary profile based on startup logic, you can use `SpringApplication.setAdditionalProfiles` before calling `run`:

```java
public static void main(String[] args) {
    SpringApplication application =
        new SpringApplication(CatalogApplication.class);
    application.setAdditionalProfiles("observability");
    application.run(args);
}
```

`setAdditionalProfiles` appends profiles to the activated list. This fits auxiliary profiles that the launcher always needs. Environment profiles such as `local`, `test`, or `prod` should still be chosen from deployment configuration so they can be changed without modifying code or rebuilding the artifact.

Do not change active profiles after the context has initialized expecting all beans and Config Client to reload configuration automatically. Profiles participate in deciding context creation and bean selection; to change the runtime environment, you normally need to restart the application with the new profile list.

## 12. Notes on Legacy Bootstrap Context

Older versions of Spring Cloud Config Client may use `bootstrap.yml` and the bootstrap context to fetch remote configuration before creating the main context. In that setup, Config Server connection settings are usually declared via `spring.cloud.config.uri`, along with `spring.cloud.config.name`, `spring.cloud.config.profile`, or `spring.cloud.config.label` when customization is needed.

With modern versions using Spring Boot Config Data, `spring.config.import=configserver:...` is the standard integration approach. Do not copy legacy bootstrap configuration verbatim into a Config Data application without verifying the project's version and bootstrap mode. Pick one mechanism according to the release train in use, then test the profile and label actually sent to the server.

## 13. Diagnosing When Config Client Receives the Wrong Profile

When Config Client receives unexpected configuration, check step by step:

1. Inspect `Environment.getActiveProfiles()` to see which profiles are truly active.
2. Check `SPRING_PROFILES_ACTIVE`, command-line arguments, and JVM properties on the process.
3. Check `spring.application.name`; this name must match the file naming convention in the configuration repository.
4. Check `spring.cloud.config.label` and verify that the label exists in the Git backend.
5. Call Config Server's environment endpoint with the exact application, profile list, and label to inspect the returned property sources.
6. Check Config Client connection logs and whether local configuration sources are overriding the remote result.
7. Confirm whether profile groups or `spring.profiles.include` are adding unexpected profiles.

Example verification request:

```bash
curl http://localhost:8888/catalog-service/prod,observability/release-2026-11
```

The environment response shows the profiles, label, and list of `propertySources` that Config Server combined. If the response is correct but the final value in the application is wrong, continue checking PropertySource order on the client side and higher-precedence sources.

## 14. Protecting Profile-Based Configuration

Profiles select configuration, but they are not an authorization mechanism. Any client with read permission on the repository or Config Server endpoint can request the profiles its permissions allow. Therefore:

- Grant Config Server read permissions by workload identity and environment.
- Separate local, test, and production secrets; do not share accounts or tokens.
- Do not commit secrets into `application-prod.yml` or the configuration Git repository.
- Use Vault or a secret store to deliver sensitive values to the right client.
- Restrict access to management endpoints and mask sensitive values in diagnostic output.
- Record the deployed application, profile, label, and revision to trace changes.

If Config Server uses property encryption, the decryption key must be protected outside the repository and granted only to components that need it. Encryption does not replace client authentication, configuration read authorization, or label controls.

## 15. Complete Deployment Example

`catalog-service` needs to run in production with observability configuration. The client's `application.yml` file declares the application name and Config Server:

```yaml
spring:
  application:
    name: catalog-service
  config:
    import: "configserver:http://config-server:8888"
  cloud:
    config:
      label: release-2026-11
```

The deployment platform starts the application:

```bash
SPRING_PROFILES_ACTIVE=prod,observability \
SPRING_CLOUD_CONFIG_LABEL=release-2026-11 \
java -jar catalog-service.jar
```

Config Client requests configuration for `catalog-service`, the two profiles `prod` and `observability`, and the release label. Config Server reads the Git repository and returns shared configuration, per-profile configuration, and application-specific configuration. Spring Boot places the received sources into `Environment`; `@Profile` selects the corresponding beans and `@ConfigurationProperties` binds values into configuration objects.

When a rollback is needed, the operations team redeploys the artifact corresponding to a configuration label known to be stable. Recording the artifact version, active profiles, label, and Git revision makes it possible to reproduce the configuration set of that run.

## 16. Key Takeaways

- `spring.profiles.active` selects one or more profiles on Config Client.
- The profile list can be passed via `SPRING_PROFILES_ACTIVE`, command-line arguments, or JVM properties.
- `spring.profiles.include` appends profiles; profile groups bundle multiple profiles under one name.
- Config Client uses the application name, profile, and label to request configuration from Config Server.
- Profile order and PropertySource order affect the final value when keys overlap.
- `@Profile` selects beans based on active profiles; `@ActiveProfiles` pins profiles in tests.
- Choose profiles before the application starts, verify active profiles, and manage secrets with separate access permissions per environment.

When managing the client-side profile list explicitly, each instance can request the right remote configuration layer and initialize the right beans for its operational context. Combining profiles with immutable labels lets teams control both the environment and the configuration version delivered to every Spring Boot service.

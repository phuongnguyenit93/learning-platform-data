# Separating Profiles for Local, Test, and Production

A Spring Boot application typically runs in multiple environments. Developers need to connect to services on their personal machines; test suites need reproducible data; production needs service addresses, resource limits, and operational policies suited to the live system. If these values are scattered across source code or packaged into a single configuration set, deployments can easily hit the wrong environment and changes become hard to control.

Spring Profiles provide a way to name groups of configuration and beans that should only be active in specific contexts. Spring Boot combines profiles with Config Data to load both shared configuration and environment-specific configuration. In a Spring Cloud Configuration system, that same profile is also sent to Config Server to retrieve the configuration set matching the application and configuration version (label).

This lesson uses three representative profiles: `local` for a developer's machine, `test` for testing, and `prod` for production. Profile names are a project convention; you can add `dev`, `staging`, or specialized profiles when your deployment architecture requires them.

## Learning Objectives

After this lesson, you can:

- Explain the purpose of profiles and distinguish a profile from an actual deployment environment.
- Organize shared configuration and specific configuration for `local`, `test`, and `prod`.
- Activate profiles using environment variables, command-line arguments, and test configuration.
- Use `@Profile` to select beans suited to the environment.
- Combine profiles with Spring Cloud Config Server, application name, and label.
- Keep secrets out of Git, verify configuration before release, and troubleshoot misselected profiles.

## 1. What Problem Do Profiles Solve?

Suppose `catalog-service` calls a search service, uses PostgreSQL, and writes logs. Values vary depending on where it runs:

| Component | Local | Test | Production |
|---|---|---|---|
| Database | PostgreSQL on developer machine or local container | Ephemeral database for tests | Production database cluster |
| Search service | `localhost` or local container | Stub, mock server, or test container | Internal production endpoint |
| Logging | Detailed logging can be enabled during development | Logs supporting test failure investigation | Log level suitable for operations |
| Resources | Small limits | Appropriate for test volume | Scaled to cluster load and capacity |
| Secrets | Taken from local environment or secret store | Secrets dedicated to the test pipeline | Secrets provisioned by the production platform |

Profiles group these differences into named sets. When running with the `local` profile, Spring Boot loads local configuration; when running with `prod`, the application receives production configuration. Business code still uses the same keys such as `catalog.search.base-url` or `spring.datasource.url`.

A profile is a configuration choice inside the application process. It does not by itself create a network environment, a database, a user account, or a security boundary. Infrastructure and access control must still be managed by the deployment platform and secrets management system.

## 2. Naming Conventions and Configuration Splitting

Before creating files, the development team should agree on profile names and their meanings. For example:

| Profile | Purpose | Where Typically Activated |
|---|---|---|
| `local` | Running the app on a personal machine, connecting to local resources | IDE, Maven/Gradle, or local run commands |
| `test` | Running automated tests with reproducible data and services | JUnit, CI pipeline |
| `prod` | Serving live traffic, using production endpoints and secrets | Deployment manifests, container platform, or release system |

Some projects have a `dev` profile for a shared development environment. Distinguish `local` (resources on a personal machine) from `dev` (a shared environment on infrastructure). If two profiles have similar purposes yet different configurations, operational documentation should clearly explain why.

Useful organizational principles:

1. Put shared, safe values in `application.yml`.
2. Put only genuine environment-specific differences in `application-local.yml`, `application-test.yml`, and `application-prod.yml`.
3. Keep the same key names across profiles so beans do not need to know where they are running.
4. Place passwords, tokens, private keys, and private certificates in a secret store or authorized environment variables.
5. Explicitly select the profile at runtime or deployment time; record the profile and label used for each release.

Avoid creating too many profiles to represent every feature combination. When a difference is not tied to an environment, consider using feature properties or a specialized configuration instead of adding a new profile.

## 3. Shared Configuration in application.yml

Spring Boot automatically reads `application.properties` or `application.yml` from Config Data locations. The `application.yml` file typically holds settings shared across all environments.

Example:

```yaml
# application.yml
spring:
  application:
    name: catalog-service

catalog:
  search:
    connect-timeout: 3s
    enabled: true
  cache:
    enabled: true
    ttl: 60s

logging:
  level:
    root: INFO
```

The values in the example are defaults that can be shared. The database address and search endpoint are not fixed here because each environment has its own resources. The application name `catalog-service` is also important when using Spring Cloud Config: Config Client sends this name so Config Server finds application-specific configuration.

Keeping shared configuration small and stable ensures each profile only needs to declare its differences. When modifying a shared value, evaluate its impact across local, test, and production.

## 4. Creating Profile-Specific Configuration Files

Spring Boot supports files following the `application-{profile}.yml` convention. A file is loaded only when the corresponding profile is active.

### application-local.yml

```yaml
# application-local.yml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/catalog_local
    username: ${DB_USERNAME}
    password: ${DB_PASSWORD}

catalog:
  search:
    base-url: http://localhost:9080

logging:
  level:
    com.example.catalog: DEBUG
```

The local application connects to the database and search service on the developer's machine or container. Credentials are read from the runtime environment. Each developer can supply those variables through IDE settings, a local secret manager, or team development tooling.

### application-test.yml

```yaml
# application-test.yml
catalog:
  search:
    base-url: http://localhost:19080

logging:
  level:
    root: WARN
    com.example.catalog: INFO
```

The address `19080` here represents a mock server or test service started during test setup. If tests use Testcontainers, provide the actual URL from the running container using `@DynamicPropertySource` instead of assuming a fixed port.

### application-prod.yml

```yaml
# application-prod.yml
spring:
  datasource:
    url: ${CATALOG_DATABASE_URL}
    username: ${CATALOG_DATABASE_USERNAME}
    password: ${CATALOG_DATABASE_PASSWORD}
    hikari:
      maximum-pool-size: 20

catalog:
  search:
    base-url: ${CATALOG_SEARCH_BASE_URL}
    connect-timeout: 2s

logging:
  level:
    root: INFO
```

Production obtains endpoints and credentials from the deployment environment or secret store. Variables such as `CATALOG_DATABASE_PASSWORD` must be securely provided to the process; never put real values into the configuration repository.

When a key appears in both `application.yml` and a profile file, the profile value is used for that configuration. Sources with higher precedence, such as environment variables or command-line arguments, can still override values in files. Exact precedence rules should be verified against your Spring Boot version and any additional sources the application uses.

## 5. Activating a Profile When Running the Application

The active profile can be selected using the `spring.profiles.active` property. There are several ways to pass this property.

### Command-Line Arguments

```bash
java -jar catalog-service.jar --spring.profiles.active=local
java -jar catalog-service.jar --spring.profiles.active=test
java -jar catalog-service.jar --spring.profiles.active=prod
```

Command-line arguments are useful for one-off test runs or when you want the profile visible directly in the startup command. If you need to enable multiple profiles, separate them with commas, such as `--spring.profiles.active=local,diagnostic`.

### Environment Variables

Spring Boot maps `spring.profiles.active` to the `SPRING_PROFILES_ACTIVE` environment variable:

```bash
SPRING_PROFILES_ACTIVE=local java -jar catalog-service.jar
```

In PowerShell:

```powershell
$env:SPRING_PROFILES_ACTIVE = "local"
java -jar catalog-service.jar
```

In production deployments, the runtime platform should provide `SPRING_PROFILES_ACTIVE=prod` via deployment configuration. This allows the same artifact to be deployed across environments and receive its corresponding configuration externally.

### JVM Properties

```bash
java -Dspring.profiles.active=local -jar catalog-service.jar
```

The JVM property must come before `-jar`. The following command passes it incorrectly because arguments after the JAR name are passed to the application rather than the JVM:

```bash
java -jar catalog-service.jar -Dspring.profiles.active=local
```

### Running from Maven, Gradle, or an IDE

With the Spring Boot Maven Plugin, you can pass profiles via the plugin property:

```bash
./mvnw spring-boot:run -Dspring-boot.run.profiles=local
```

With Gradle:

```bash
./gradlew bootRun --args='--spring.profiles.active=local'
```

In an IDE, set `SPRING_PROFILES_ACTIVE=local` in the Run Configuration's environment variables or pass `--spring.profiles.active=local` in program arguments. Standardize how the team runs the app locally so no one accidentally uses a different profile.

## 6. Default Profile and Declaration Constraints

If no profile is activated, Spring uses the default profile named `default`. You can change the default profile name with `spring.profiles.default`, for example:

```yaml
spring:
  profiles:
    default: local
```

Only set the default to `local` when the project intentionally wants that behavior for development. For applications deployed to production, pass the profile explicitly from the operational platform and verify configuration at startup. A `local` default accidentally carried into production could cause the application to connect to the wrong resources.

Properties controlling profile activation such as `spring.profiles.active`, `spring.profiles.default`, and `spring.profiles.include` must be declared in non-profile-specific configuration documents. Do not place them inside `application-prod.yml` or a YAML document that is only activated by a profile; Boot needs to know which profiles are active before deciding to load the corresponding documents.

`spring.profiles.include` can add extra profiles to the active list. For example:

```yaml
spring:
  profiles:
    include:
      - observability
```

Profile groups combine multiple profiles under a single easy-to-activate name:

```yaml
spring:
  profiles:
    group:
      production:
        - prod
        - observability
        - metrics
```

When running with `--spring.profiles.active=production`, the member profiles are also activated. Profile groups are useful when an environment needs multiple coordinated configuration groups. Declare `include` and `group` in non-profile-specific configuration so resolution can take place from the start.

## 7. Using Multiple Documents in One YAML File

Besides splitting into multiple files, YAML can contain multiple documents separated by `---`. The `spring.config.activate.on-profile` property determines which document applies.

```yaml
# application.yml
spring:
  application:
    name: catalog-service

catalog:
  search:
    enabled: true
    connect-timeout: 3s

---
spring:
  config:
    activate:
      on-profile: local

catalog:
  search:
    base-url: http://localhost:9080

logging:
  level:
    com.example.catalog: DEBUG

---
spring:
  config:
    activate:
      on-profile: prod

catalog:
  search:
    base-url: ${CATALOG_SEARCH_BASE_URL}
    connect-timeout: 2s
```

This approach suits small modules with minimal configuration. As the number of environments grows or teams need separate reviews, `application-{profile}.yml` files are usually easier to manage. Do not declare `spring.profiles.active` inside a document with `on-profile`, because the active profile must be known before that document is selected.

## 8. Selecting Beans by Profile with @Profile

Profiles can also control which beans are registered in the `ApplicationContext`. For example, an application can use a stub search adapter locally and a real HTTP adapter in production.

```java
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Component;

@Component
@Profile({"local", "test"})
public class LocalSearchClient implements SearchClient {
    @Override
    public SearchResult search(String query) {
        return SearchResult.empty();
    }
}
```

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;

@Configuration
@Profile("prod")
public class ProductionSearchConfiguration {
    // Declare SearchClient bean using production's HTTP gateway.
}
```

`@Profile` can also be placed on a `@Configuration` class or a `@Bean` method. An expression such as `@Profile("local | test")` applies to local or test; `@Profile("!prod")` applies when the `prod` profile is not active. When multiple implementations can match conditions, design the conditions carefully to avoid creating multiple conflicting beans for the same role.

Use `@Profile` only when the component genuinely differs by environment, such as a local-only stub adapter. For values like URLs, timeouts, connection counts, or log levels, prefer configuration properties; do not create a separate Java class for each environment when only data differs.

## 9. Profiles in Automated Testing

Tests need reproducible configuration that does not depend on production. Spring Test lets you activate profiles using `@ActiveProfiles`:

```java
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;

@SpringBootTest
@ActiveProfiles("test")
class CatalogServiceIntegrationTest {
    // Tests use application-test.yml configuration.
}
```

`@ActiveProfiles("test")` instructs Spring Test to initialize the context with the `test` profile. This makes the test's intent explicit in code and independent of whatever profile a developer uses to run the application locally.

When endpoints are dynamically provisioned, such as by Testcontainers, you can register properties with `@DynamicPropertySource`:

```java
@DynamicPropertySource
static void registerProperties(DynamicPropertyRegistry registry) {
    registry.add("spring.datasource.url", postgres::getJdbcUrl);
    registry.add("spring.datasource.username", postgres::getUsername);
    registry.add("spring.datasource.password", postgres::getPassword);
}
```

This snippet is part of a test class that declares a `postgres` container. Values supplied by the container are fed into the test property system so the test does not need hardcoded ports or credentials.

You can use `@TestPropertySource` or attributes on `@SpringBootTest` for small overrides meaningful only to a specific test. Reserve `application-test.yml` for settings shared across multiple tests and use test-level properties when a single test class needs a specific scenario.

Never let automated tests call production services. The pipeline should provide a `test` profile, dedicated test accounts, and test data, while separating pipeline access permissions from production secrets.

## 10. Combining Profiles with Spring Cloud Config

Spring Cloud Config extends this organization to a centralized configuration repository. Config Client sends application identity, profile, and label to Config Server. These three parts have distinct meanings:

- **Application name:** identifies the service requesting configuration, usually set via `spring.application.name`.
- **Profile:** identifies the environment configuration group, such as `local`, `test`, or `prod`.
- **Label:** identifies the branch, tag, or revision of the configuration repository served by Config Server.

For example, `catalog-service` with profile `prod` and label `release-2026-11` requests the configuration set for that exact application, environment, and configuration version.

### Config Client-Side Configuration

```yaml
# catalog-service application.yml
spring:
  application:
    name: catalog-service
  config:
    import: "configserver:http://config-server:8888"
  cloud:
    config:
      label: release-2026-11
```

The application needs the `spring-cloud-starter-config` dependency compatible with the Spring Boot and Spring Cloud versions in use. `spring.config.import` enables Config Data integration for Spring Cloud Config Client. If Config Server is mandatory for the application to function, keep the import mandatory as in the example so the application fails when it cannot fetch configuration. Locally, if the team allows starting when Config Server is temporarily unavailable, you can use the `optional:` prefix; that decision must align with how the application handles missing configuration.

The profile is selected via `SPRING_PROFILES_ACTIVE` or `--spring.profiles.active`. The label can be configured via the `SPRING_CLOUD_CONFIG_LABEL` environment variable or another external property. For production releases, prefer immutable labels such as a release tag or specific commit so the exact deployed configuration can be reproduced.

### Configuration Repository Structure

A Git repository can organize configuration according to Config Server's file naming conventions:

```text
config-repo/
├── application.yml
├── application-local.yml
├── application-test.yml
├── application-prod.yml
├── catalog-service.yml
├── catalog-service-local.yml
├── catalog-service-test.yml
└── catalog-service-prod.yml
```

`application.yml` contains shared configuration across applications. `application-prod.yml` holds shared production profile differences. `catalog-service.yml` and `catalog-service-prod.yml` add configuration specific to `catalog-service`. Profile-specific files are used only when the corresponding profile is requested.

You do not need to create every file for every application. Add files only when there is configuration that genuinely needs to be shared or overridden. Keep key names consistent and review repository changes just like source code changes, since one edit can affect multiple instances.

### Same Artifact, Multiple Configurations

A typical deployment flow is:

```mermaid
flowchart TD
    A[Build catalog-service.jar once] --> B{Deployment environment}
    B -->|Local| C[SPRING_PROFILES_ACTIVE=local]
    B -->|CI/Test| D[SPRING_PROFILES_ACTIVE=test]
    B -->|Production| E[SPRING_PROFILES_ACTIVE=prod]
    C --> F[Config Client sends application, profile, label]
    D --> F
    E --> F
    F --> G[Config Server reads Git repository]
    G --> H[Property sources into Spring Environment]
    H --> I[Beans bind configuration and app runs]
```

This allows the team to promote the same binary across environments while configuration is supplied at startup time. To prevent drift, record the artifact version, profile, label, and configuration commit used for each deployment.

## 11. Protecting Secrets Across Environments

Each environment must have its own credentials and least-privilege access. For example, a local database account must not be used in production; a test pipeline account must not have access to live data.

Apply these principles:

- Do not store passwords, tokens, private keys, or private certificates in `application-*.yml` files committed to Git.
- Store secrets in Vault or the platform's secret store; grant them only to the intended workload and environment.
- Use placeholders to map secrets into the properties the application needs, such as `${CATALOG_DATABASE_PASSWORD}`.
- Restrict read access to the configuration repository and decryption permissions; do not treat hiding a profile as a security control.
- Do not print secret values to logs, Actuator endpoints, or error messages.
- Rotate secrets and revoke permissions when an account or workload no longer needs access.

Encrypting properties in Spring Cloud Config can add an extra layer of protection at rest or in transit. Decryption keys must be managed outside the repository and granted only to Config Server or authorized components. Encryption does not replace access control and secret lifecycle management.

## 12. Configuration Change and Release Process

Changing production configuration can affect multiple instances simultaneously. A straightforward process should include these steps:

1. Create the change in a branch or pull request of the configuration repository.
2. Review new keys, default values, applicable profiles, and impact on related applications.
3. Validate YAML syntax and run tests or smoke tests with the corresponding profile.
4. Release an explicit tag or revision to identify the exact configuration.
5. Deploy the application with the approved profile and label.
6. Monitor logs, health checks, and metrics after deployment; roll back to the previous label if issues occur.

When configuration changes while the application is running, having Config Client fetch configuration at startup does not mean beans update automatically. An appropriate refresh mechanism such as a secured refresh endpoint or Spring Cloud Bus is required. Refresh scope and how beans receive new values must be tested separately.

## 13. Diagnosing When an Application Uses the Wrong Profile

If an application connects to the wrong database or calls the wrong endpoint, check in order:

1. Inspect `Environment.getActiveProfiles()` to confirm which profile is actually active.
2. Check `SPRING_PROFILES_ACTIVE`, command-line arguments, and JVM properties on the running process.
3. Verify the exact `application-{profile}.yml` filename, Config Data directory, and key spelling.
4. Check whether environment variables or command-line arguments override file values.
5. If using Config Server, verify `spring.application.name`, profile, label, Config Server URL, and the received property sources.
6. Check startup logs and connectivity status of dependent services; avoid printing secret values while investigating.

You can log the active profile names:

```java
import java.util.Arrays;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.core.env.Environment;
import org.springframework.stereotype.Component;

@Component
public class ActiveProfileReporter {
    private static final Logger log =
        LoggerFactory.getLogger(ActiveProfileReporter.class);

    public ActiveProfileReporter(Environment environment) {
        log.info("Active profiles: {}", Arrays.toString(
            environment.getActiveProfiles()
        ));
    }
}
```

If the list is empty, check `spring.profiles.default`; Spring may be using the `default` profile. In production, include the profile in deployment configuration and verify it as part of readiness checks or the release process.

## 14. Complete Operational Example

Suppose the team releases `catalog-service` from a single JAR. Shared configuration declares the application name and default timeout:

```yaml
# application.yml
spring:
  application:
    name: catalog-service

catalog:
  search:
    enabled: true
    connect-timeout: 3s
```

Developers run locally with `SPRING_PROFILES_ACTIVE=local`, supply `DB_USERNAME` and `DB_PASSWORD`, and connect to local PostgreSQL and the local search service. CI runs tests with `@ActiveProfiles("test")`; endpoints provided by Testcontainers are registered via `@DynamicPropertySource`. When deploying to production, the platform supplies `SPRING_PROFILES_ACTIVE=prod`, the Config Server endpoint, the release label, and production secrets.

Config Client uses `spring.application.name=catalog-service` to receive shared configuration and service-specific configuration. The `prod` profile selects the production configuration slice, while the label identifies the Git revision. The application binds the keys into `@ConfigurationProperties` and validates required values immediately at startup. Operations teams can trace the artifact version, profile, and label to reproduce the configuration of any release.

## 15. Key Takeaways

- `local`, `test`, and `prod` are project-defined profile conventions used to select appropriate configuration and beans.
- `application.yml` holds shared settings; `application-{profile}.yml` holds environment-specific differences.
- Activate profiles externally using `SPRING_PROFILES_ACTIVE`, command-line arguments, or JVM properties.
- Use `@ActiveProfiles("test")` and dynamic properties for reproducible tests.
- Spring Cloud Config uses application name, profile, and label to determine which configuration set to serve.
- Keep secrets out of Git, separate access permissions per environment, and control changes with reviews and rollback-capable revisions.
- A profile is not a security boundary; infrastructure, workload identity, and the secret store remain responsible for protecting resources.

With profiles cleanly separated, the team can use the same artifact across local, test, and production while knowing exactly which configuration applies on each run. This forms the foundation for deploying Config Server, refresh, and centralized configuration change governance across multiple Spring Boot services.

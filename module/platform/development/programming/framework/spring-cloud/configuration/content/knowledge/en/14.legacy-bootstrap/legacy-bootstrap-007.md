# Migrating to Config Data Without Duplicate Configuration Loading

Spring Cloud Config previously used a bootstrap context to fetch remote configuration before creating the main `ApplicationContext`. Starting with Spring Boot 2.4, the default integration is the Config Data API via `spring.config.import`. Migrating lets the application use Spring Boot's unified configuration loading mechanism, but you must verify whether the old mechanism is disabled, where the Config Server address is declared, and which property sources are actually being loaded.

The goal of migration is for each application to have a single clearly controlled Config Server connection flow, preserve effective configuration values, and avoid accidentally enabling legacy bootstrap alongside Config Data. It is also important to distinguish multiple valid requests to the Config Server during Config Data resolution from duplicate loading of the same source: these two phenomena are not the same.

## Learning Objectives

After this lesson, you will be able to:

- Explain the difference between the bootstrap context and the Config Data API.
- Inventory dependencies, bootstrap files, environment variables, and JVM arguments that enable the legacy mechanism.
- Migrate connection settings to `spring.config.import`.
- Remove legacy bootstrap configuration from the Config Client without losing required settings.
- Recognize multiple valid requests when Config Data loads `default` and then active profiles.
- Distinguish normal property source layering from configuring the same Config Server through two mechanisms.
- Verify effective values, precedence order, logs, and rollback after migration.

## Two Configuration Loading Mechanisms

### Legacy bootstrap

In the legacy mechanism, the application enables the bootstrap context via `spring-cloud-starter-bootstrap` or via the system property/environment variable `spring.cloud.bootstrap.enabled=true`. Spring Cloud Config Client reads connection settings in bootstrap configuration, typically `bootstrap.yml`, calls the Config Server, and adds remote property sources to the Spring `Environment` before initializing the main context.

Legacy `bootstrap.yml` example:

```yaml
spring:
  application:
    name: order-service
  cloud:
    config:
      uri: https://config.internal.example
      name: order-service
      profile: prod
      label: release-2026.11
      fail-fast: true
```

The application requires the bootstrap dependency for this mechanism to activate. `spring.cloud.config.uri` specifies the Config Server; `name`, `profile`, and `label` identify the configuration set to fetch.

### Config Data API

The Config Data API was introduced in Spring Boot 2.4 and is the default way to connect to Config Server in modern versions. The application declares a `configserver:` location with `spring.config.import` in `application.yml` or an early-loaded configuration file.

```yaml
spring:
  application:
    name: order-service
  config:
    import: "configserver:https://config.internal.example"
  cloud:
    config:
      label: release-2026.11
```

`bootstrap.yml` is not needed for the Config Data flow. If the import includes a URL, that URL takes precedence over `spring.cloud.config.uri`; therefore, choose a single place to declare the address to avoid operational confusion.

| Item | Legacy bootstrap | Config Data API |
|---|---|---|
| Initialization mechanism | Bootstrap context | Spring Boot Config Data |
| Connection declaration point | `spring.cloud.config.uri` in bootstrap properties | `spring.config.import=configserver:...` |
| Typical files | `bootstrap.yml` / `bootstrap.properties` | `application.yml` / `application.properties` |
| Activation | `spring-cloud-starter-bootstrap` or `spring.cloud.bootstrap.enabled=true` | Config Data import and Config Client on classpath |
| Fail-fast | `spring.cloud.config.fail-fast=true` | Omit `optional:` from import; when using retry, configure fail-fast per client guide |

## Why Might You See Multiple Requests Without Duplicate Loading?

Spring Boot's Config Data resolution runs in two phases. First, the client fetches configuration with the `default` profile so it can detect whether remote configuration activates additional profiles. Once Spring Boot determines the active profiles, the client proceeds to fetch configuration for those profiles.

For example, an application with profile `prod` may send a request for `order-service/default` followed by a request for `order-service/prod`. This is normal Config Data API behavior. The legacy bootstrap mechanism typically performed a single earlier fetch, without the same ability to activate profiles from Config Server data during the Config Data phase.

Spring Boot also specifies that an import location is imported only once even if declared in multiple places. Therefore, seeing the same import across multiple configuration documents does not automatically mean that location is loaded repeatedly. However, declaring both legacy bootstrap and Config Data can create two separate Config Client initialization flows. Inspect which mechanism is active and the actual property sources, rather than merely counting HTTP log lines.

## Inventory Before Migrating

Before editing files, document each application's current configuration:

- `spring-cloud-starter-config` and `spring-cloud-starter-bootstrap` dependencies in Maven/Gradle.
- `bootstrap.yml`, `bootstrap.properties`, and profile-specific bootstrap files.
- Properties such as `spring.cloud.config.uri`, `name`, `profile`, `label`, `fail-fast`, `retry`, `username`, `password`, `discovery`, and related settings.
- Environment variables such as `SPRING_CLOUD_BOOTSTRAP_ENABLED`, `SPRING_CLOUD_CONFIG_URI`, and credential variables.
- JVM system properties, command-line arguments, Helm values, Kubernetes manifests, and deployment platform configuration.
- Actual active profiles and remote/local property sources received by the application.

In particular, `spring.cloud.bootstrap.enabled=true` must be set via a system property or environment variable to enable bootstrap according to Spring Cloud documentation. Therefore, merely deleting `bootstrap.yml` may not turn off the old mechanism if the environment variable, JVM option, or starter remains.

Record pre-migration effective values for critical properties such as datasource URLs, broker addresses, timeouts, feature flags, and dependent service endpoints. Do not copy passwords or tokens into inventory documents; only record the name of the secret source.

## Step-by-Step Migration to Config Data

### 1. Keep Config Client and check versions

The application still needs `spring-cloud-starter-config`. This dependency provides the Config Client for both the Config Data flow and legacy bootstrap. Check compatible Spring Boot/Spring Cloud release trains before making changes; the Config Data API requires a Spring Boot baseline that supports this mechanism.

If no other components need the bootstrap context, remove `spring-cloud-starter-bootstrap` from the module. If that dependency is still used by another legacy integration, review that integration separately and verify Config Client is no longer unintentionally triggered by bootstrap.

Post-migration Maven dependencies example:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-starter-config</artifactId>
    </dependency>
</dependencies>
```

Keep a Spring Cloud BOM compatible with Spring Boot. Do not add a standalone Config Client version just to switch to Config Data.

### 2. Move connection details into `application.yml`

Move the application name and Config Server address into configuration loaded early by Spring Boot:

```yaml
spring:
  application:
    name: order-service
  config:
    import: "configserver:https://config.internal.example"
  cloud:
    config:
      label: release-2026.11
```

If using the default URL `http://localhost:8888`, you can write `configserver:` without a host. If you choose to declare the URL in the import, remove the duplicate `spring.cloud.config.uri` to avoid representing the endpoint in two places. When a URL is present in the import, it takes higher precedence than `spring.cloud.config.uri`.

Authentication, retry, timeout, discovery, and label properties must be moved to locations appropriate for Config Data according to your version. Credentials must be supplied from environment variables, a secret manager, or the platform's security mechanism; do not place tokens in URLs or committed configuration files.

### 3. Choose mandatory or optional import

Mandatory import:

```yaml
spring:
  config:
    import: "configserver:https://config.internal.example"
```

If the Config Server is unreachable, the application fails to complete configuration loading and startup fails. This is the appropriate choice when remote values are a mandatory condition for the application to run properly.

Optional import:

```yaml
spring:
  config:
    import: "optional:configserver:https://config.internal.example"
```

The `optional:` prefix allows the application to continue when the Config Server is unreachable. Only use this when local configuration has complete safe values and skipping remote config will not connect the service to the wrong environment or violate business requirements.

### 4. Keep profile and label consistent

Profiles must be activated from an appropriate source such as an environment variable, JVM argument, or shared application configuration:

```yaml
spring:
  profiles:
    active: prod
```

Do not place `spring.profiles.active` in a profile-specific configuration document such as `application-prod.yml`; Spring Boot requires profile activation properties to reside in non-profile-specific documents. Config Data may perform a `default` fetch before fetching active profiles to support profiles activated from remote configuration.

The label can remain in `spring.cloud.config.label` or follow the declaration style supported by your client version. Ensure the label points to the same branch/tag/commit the application used before migration.

### 5. Turn off the legacy bootstrap flow

Once Config Data import is working, remove elements that activate legacy bootstrap if no longer needed:

- Remove `spring-cloud-starter-bootstrap` from the dependency graph when no integrations require it.
- Remove `SPRING_CLOUD_BOOTSTRAP_ENABLED=true` from the deployment environment.
- Remove `-Dspring.cloud.bootstrap.enabled=true` from JVM options.
- Delete or move Config Client declarations out of `bootstrap.yml` and `bootstrap.properties` after all required values have been transferred.
- Remove profile-specific bootstrap files if no legacy components use them.

If keeping a bootstrap file for another integration, do not leave old Config Client connection settings inside it. Test that integration independently to confirm keeping bootstrap does not accidentally trigger an additional Config Server fetch.

### 6. Remove duplicate declarations and legacy configuration

Locate every Config Server declaration across application files, profile files, environment variables, and JVM arguments. For a completed client migration, maintain only one explicit connection mechanism.

Avoid cases like the following:

```yaml
# Do not maintain both declaration styles as a final migration configuration
spring:
  config:
    import: "configserver:https://config.internal.example"
  cloud:
    config:
      uri: https://old-config.internal.example
```

In this example, the URL embedded in `spring.config.import` takes precedence over `spring.cloud.config.uri`; the old value can cause confusion during troubleshooting. Keep a single intentional endpoint.

Do not copy remote values already stored in the Config Server into `application.yml` just "as a backup." Doing so creates two places managing the same key and makes it hard for the team to know which source is authoritative. Only keep local defaults when explicitly designed and aligned with the optional/fallback policy.

## Distinguishing Property Source Layering from Duplicate Loading

The Config Server can aggregate multiple files such as `application.yml`, `application-prod.yml`, `order-service.yml`, and `order-service-prod.yml`. Having multiple `PropertySource` entries appear together is normal: shared files, application-specific files, and profile-specific files form a layered configuration hierarchy.

In addition, Spring Boot applies precedence rules between local sources and Config Data imports. Imported content is placed immediately below the document that declared the import in Config Data processing order, so it can override values in the declaring document. Precedence order among property sources returned by the Config Server depends on how the server aggregates backends and Spring Cloud Config's override settings.

| Observation | Normal or needs investigation? | How to verify |
|---|---|---|
| One request for `default` profile followed by a request for `prod` | Normal with two-phase Config Data | Correlate request logs with requested profiles |
| Multiple property sources from `application.yml` and `order-service-prod.yml` | Normal; this is layered configuration | Inspect property source names and order in Config Server response |
| Same `configserver:` location declared repeatedly in Config Data | Spring Boot imports a single location only once | Check actual locations and Config Data logs |
| Both legacy bootstrap and Config Data are enabled | Needs action | Check bootstrap starter, bootstrap flag, and Config Client logs |
| Two different Config Server endpoints declared simultaneously | Determine whether intentional | Check URL in import, `spring.cloud.config.uri`, and other locations |
| A key has values in both local and remote | May be normal; understand precedence | Check property source/origin and effective value |

Do not conclude duplicate loading occurred simply because request counts increased after migration. Also do not treat multiple property sources as an error when they are intentionally designed configuration layers.

## Verifying Effective Values After Migration

Testing should compare behavior before and after migration using the same application, profile, label, and backend. Suggested steps:

1. Start the old version and record effective values for a representative set of properties without saving secrets.
2. Switch to Config Data import and disable legacy bootstrap.
3. Restart with the same profile, label, and access identity.
4. Check logs to confirm the Config Data resolver calls the right Config Server; accept the `default` pass and profile-specific pass if present.
5. Compare effective values and origins for each representative property.
6. Test `dev`, `test`, `prod` profiles and the case with no explicit profile.
7. Test with Config Server unavailable to confirm optional/fail-fast works as expected.
8. Inspect the dependency tree and environment variables to ensure legacy bootstrap is turned off.

In test environments, you can use Actuator `env` to inspect the property source and origin of a key:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,env
```

Expose `env` only temporarily in a protected environment with proper authentication and authorization. This endpoint can reveal internal configuration or sensitive data. After testing, disable exposure if not needed in routine operations. You can also query the Config Server API directly in test environments to inspect the `propertySources` list without exposing management endpoints to end users.

Example Config Server queries:

```bash
curl -i https://config.internal.example/order-service/default
curl -i https://config.internal.example/order-service/prod
```

These two responses confirm per-profile data. They do not replace checking final values in the client's `Environment`, because the client also merges remote property sources with local sources and environment variables.

## Common Migration Errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| Client still connects to Config Server twice via two flows | Bootstrap starter/flag still active alongside Config Data import | Disable legacy bootstrap and check dependencies/environment/JVM options |
| Client fails to connect after deleting `bootstrap.yml` | `spring.config.import` not declared or Config Client missing | Add import to application config and keep `spring-cloud-starter-config` |
| Client connects to wrong server | Old URL remains in environment/JVM or import URL has higher precedence | Check all sources providing `spring.cloud.config.uri` and import URL |
| Values after migration differ from before | Profile, label, application name, or property source order changed | Compare request, `PropertySource`, and key origin |
| Application keeps running with local config on server error | Import still has `optional:` | Remove `optional:` if remote config is mandatory |
| Startup slows down or fails when server is temporarily unready | Retry/timeout unsuited or fail-fast not designed | Configure bounded retry, timeout, and startup budget |
| Profile not loaded as expected | Profile activation placed in a profile-specific file or different profile passed | Move profile activation to a non-profile-specific source and check Config Server request |

## Rollback Plan

Migration should be rolled out application by application or instance group by instance group for fast recovery. Before rollout, save the dependency graph and necessary legacy bootstrap values.

If Config Data does not behave properly:

1. Halt rollout of the new version.
2. Restore the single known-working legacy bootstrap flow: bootstrap dependency (if needed), bootstrap flag, and old connection configuration.
3. Remove `spring.config.import=configserver:` from the rollback configuration so both flows do not run simultaneously.
4. Restart and verify effective values, profile, label, and endpoints.
5. Investigate the Config Data issue in a test environment and re-execute the migration step by step.

Do not roll back simply by re-enabling `spring.cloud.bootstrap.enabled=true` while keeping a mandatory Config Data import; that can activate both mechanisms.

## Migration Completion Checklist

- [ ] Spring Boot/Spring Cloud release train supports the Config Data API.
- [ ] `spring-cloud-starter-config` remains on the classpath.
- [ ] `spring.config.import` points to the correct Config Server.
- [ ] Optional vs. required is chosen according to operational requirements.
- [ ] Application name, profile, label, and credentials retain their exact meanings.
- [ ] Bootstrap starter and `spring.cloud.bootstrap.enabled=true` are removed if no longer used.
- [ ] No old Config Client settings remain in bootstrap files, environment, or JVM options.
- [ ] Effective values and origins have been compared against pre-migration state.
- [ ] `default`/profile requests are properly understood and not mistaken for duplicate fetches.
- [ ] Behavior during Config Server errors, retry, and rollback has been tested.
- [ ] Sensitive Actuator endpoints are closed or secured after testing.

## Conclusion

Migrating from legacy bootstrap to Config Data shifts Config Client initialization from the bootstrap context to `spring.config.import`. A clean migration keeps `spring-cloud-starter-config`, moves the address and required options to application configuration, and disables the legacy bootstrap starter/flag when no longer used.

Config Data can make multiple valid requests—first for `default` and then for active profiles. Spring Boot also imports the same location only once. Therefore, detecting duplicate loading requires checking whether bootstrap is still active, which endpoints are called, the property source list, and effective values. Comparing origins before/after, testing each profile, and keeping a single-mechanism rollback plan make migration safe and traceable.

## References

- [Spring Cloud Config Client – Config Data Import and Bootstrap](https://docs.spring.io/spring-cloud-config/reference/client.html)
- [Spring Boot – Externalized Configuration and Config Data](https://docs.spring.io/spring-boot/reference/features/external-config.html)
- [Spring Cloud – Config First Bootstrap](https://docs.spring.io/spring-cloud/docs/current/reference/htmlsingle/spring-cloud.html)

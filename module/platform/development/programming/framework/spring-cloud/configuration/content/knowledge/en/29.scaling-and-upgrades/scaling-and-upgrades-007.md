# Migrating Legacy Bootstrap Mechanisms and Outdated Actuator Guidance

Legacy Spring Cloud Config applications typically used a bootstrap context, a `bootstrap.yml` file, and the `spring-cloud-starter-bootstrap` dependency to fetch remote configuration before creating the main application context. Since Spring Boot 2.4, the Config Data API has become the standard mechanism for importing external configuration via `spring.config.import`. When upgrading, you must accurately migrate configuration loading order, profiles, retries, and operational endpoints; simply swapping files without verifying property sources can cause applications to receive different values than before or stop refreshing.

Actuator has also changed substantially across Spring Boot generations. Older guides referencing `/refresh`, `/bus/refresh`, `management.context-path`, `management.security.enabled`, or `endpoints.*` may no longer hold in modern applications. You must verify endpoint IDs, base paths, exposure, and security for the running version, then re-verify webhooks, per-instance refreshes, and cluster-wide refreshes.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain the bootstrap context and why Spring Boot moved to the Config Data API.
- Identify `bootstrap.yml`, `spring-cloud-starter-bootstrap`, and flags enabling legacy processing.
- Migrate Config Client to `spring.config.import=configserver:`.
- Choose between mandatory imports and `optional:` and configure appropriate retries.
- Re-verify application name, profile, label, and property source precedence order.
- Identify custom bootstrap code or integrations that cannot be migrated immediately.
- Migrate legacy Actuator properties to modern namespaces.
- Distinguish `/actuator/refresh`, `/actuator/busrefresh`, and Config Server `/monitor`.
- Protect management endpoints using authentication, authorization, and network policies.
- Execute a phased migration with verification and safe rollback.

## 2. How Does the Legacy Bootstrap Context Work?

In Spring Cloud's traditional bootstrap model, an application created a bootstrap context prior to the main application context. The bootstrap context read `bootstrap.yml`, set up required configuration sources, and could call Config Server to fetch remote property sources. The main application context was then created with the bootstrap context as its parent under Spring Cloud's mechanism.

A legacy configuration typically looked like:

```yaml
# bootstrap.yml (legacy)
spring:
  application:
    name: orders
  cloud:
    config:
      uri: https://config.internal.example
      label: main
      fail-fast: true
```

The `spring-cloud-starter-bootstrap` dependency or the `spring.cloud.bootstrap.enabled=true` property can enable the bootstrap mechanism in supporting releases. Some applications upgrading past Spring Boot 2.4 also used `spring.config.use-legacy-processing=true` as a compatibility bridge to legacy Config File processing.

The bootstrap context once solved an important need: fetching remote information before the main application context finished initializing. However, it introduced a separate lifecycle, specialized override rules, and many confusing interactions when combined with other configuration sources.

## 3. What Does the Config Data API Change?

Spring Boot 2.4 introduced the Config Data API to load files and external configuration sources through a unified pipeline. Spring Cloud Config integrates via import locations using the `configserver:` scheme.

Instead of a separate bootstrap context, the application explicitly declares the configuration source to import in local configuration:

```yaml
# application.yml (Config Data API)
spring:
  application:
    name: orders
  config:
    import: "configserver:https://config.internal.example"
```

When processing Config Data, Spring Boot recognizes `configserver:` and uses Spring Cloud Config's Config Data loader to fetch remote configuration. Application name, active profiles, and label are sent per Config Client configuration.

Key differences:

| Aspect | Traditional Bootstrap | Config Data API |
| --- | --- | --- |
| Activation point | Bootstrap context and `bootstrap.yml` | `spring.config.import` |
| Enabling dependency | May require `spring-cloud-starter-bootstrap` | Config Client starter compatible with the release train |
| Loading stage | During the bootstrap phase before application context | During Config Data processing before application beans are created |
| Remote source declaration | `spring.cloud.config.uri` in bootstrap config | Import location `configserver:` |
| Optional sources | Legacy mechanism/flags depending on release | Explicit `optional:` prefix in the import |
| Precedence rules | Bootstrap parent context and override flags | Config Data import order plus Spring Boot/Config Server property source rules |
| Custom integrations | May use `BootstrapConfiguration` and `PropertySourceLocator` | Requires Config Data support or a documented integration mechanism |

The Config Data API is not just a file rename. It changes when and how sources are loaded, so effective values must be tested after migration.

## 4. Choosing Compatible Versions Before Migrating

Before editing code, verify the exact versions:

- Running Spring Boot version.
- Spring Cloud release train in use.
- Spring Cloud Config Client/Server versions.
- Additional starters such as Eureka, Consul, Vault, Bus, and Actuator.
- JDK version and custom libraries with bootstrap integrations.

The Config Data API is supported starting in Spring Boot 2.4 and compatible Spring Cloud releases. Spring Boot 3 requires a Spring Cloud release train compatible with the Boot 3 line and corresponding Jakarta dependencies. Do not upgrade `spring-cloud-config-client` individually to an arbitrary version while the project BOM manages a different release train.

Version selection steps:

1. Select the target Spring Boot version.
2. Consult the official compatibility matrix to select the matching Spring Cloud release train.
3. Use the Spring Cloud BOM to manage Cloud modules within the same release train.
4. Check compatibility of discovery, Bus, Vault, and other integration starters.
5. Run compilation and integration tests on the target JDK.

Do not treat successful compilation as proof that bootstrap migration is correct. Some differences only surface when Config Data imports run or when profiles are activated.

## 5. Migrating from `bootstrap.yml` to `application.yml`

Suppose the legacy application used:

```yaml
# bootstrap.yml
spring:
  application:
    name: orders
  cloud:
    config:
      uri: https://config.internal.example
      label: release-2026.11
      fail-fast: true
```

With the Config Data API, convert it to:

```yaml
# application.yml
spring:
  application:
    name: orders
  config:
    import: "configserver:https://config.internal.example"
  cloud:
    config:
      label: release-2026.11
```

In this example, the import is mandatory. If Config Server is unreachable or cannot load the required configuration source, startup fails with an error rather than silently running with missing configuration.

If the URL is provided by the deployment environment, you can pass the import location via an environment variable:

```text
SPRING_CONFIG_IMPORT=configserver:https://config.internal.example
```

Or use a placeholder supplied from a local source available prior to Config Data processing. Never store the Config Server URL exclusively inside the Config Server repository itself; the client needs the server address before it can call that server.

After migrating, check where legacy properties are still referenced. Do not delete `bootstrap.yml` immediately if custom integrations or other applications still rely on it; verify every consumer first.

## 6. Mandatory vs. Optional Imports

The Config Data API explicitly expresses behavior when a remote source is unavailable.

**Mandatory:**

```yaml
spring:
  config:
    import: "configserver:https://config.internal.example"
```

The application cannot proceed with startup if a mandatory configuration source fails to load. Use this when missing remote configuration could cause the application to behave incorrectly or unsafely.

**Optional:**

```yaml
spring:
  config:
    import: "optional:configserver:https://config.internal.example"
```

The application can continue when Config Server is unavailable. Use this only when local configuration has valid, tested fallbacks. Optional does not mean remote configuration will automatically appear later; an appropriate refresh or restart mechanism is still needed.

Do not switch every application to `optional:` merely to keep pipelines green during Config Server outages. This choice directly affects fail-fast behavior and configuration correctness.

## 7. Configuring Retries in the Config Data API

In legacy bootstrap, some applications configured retries using `spring.cloud.config.retry.*` and `spring.cloud.config.fail-fast`. With the Config Data API, retry parameters can be attached directly to the import URI so the Config Data loader knows how to retry while resolving the source.

Illustrative example:

```yaml
spring:
  config:
    import: "configserver:https://config.internal.example?fail-fast=true&max-attempts=6&initial-interval=1000&multiplier=1.2&max-interval=5000"
```

Parameters must be verified against the Spring Cloud Config version in use. The retry mechanism may require Spring Retry and AOP dependencies depending on the corresponding release's documentation. Configure bounded retries, increasing backoff intervals, and reasonable total timeouts.

Do not retry non-recoverable errors indefinitely, such as HTTP 401/403, hostname mismatches, untrusted certificates, or invalid application/profile/label values. Retries are only helpful for transient errors like timeouts or connection resets.

## 8. Migrating Application Name, Profile, and Label

Config Server resolves configuration based on application, profile, and label. These values must be established before the Config Data import calls the server.

Example:

```yaml
spring:
  application:
    name: orders
  profiles:
    active: dev
  config:
    import: "configserver:https://config.internal.example"
  cloud:
    config:
      label: release-2026.11
```

Checks to perform:

- `spring.application.name` matches the file/context name in the Config repository.
- Active profiles are sent accurately and are not unintentionally overridden by host/CI environment variables.
- Label points to a branch, tag, or commit that Config Server can read.
- If using profile groups or profiles activated by remote configuration, verify Config Data flow and profile activation for your Spring Boot version.
- Do not assume `bootstrap.yml` and `application.yml` share identical precedence order.

Profile-specific documents in modern Spring Boot can use `spring.config.activate.on-profile` to conditionally enable configuration documents. Do not use deprecated profile syntax in releases where it has been removed or changed.

## 9. Re-Verifying Property Source Precedence

This is one of the highest risks when migrating from bootstrap to Config Data.

Traditional bootstrap had a parent context and properties governing remote property source overrides. The Config Data API has its own import rules: imported sources are inserted into Config Data order at the import declaration point, and other property sources can override them according to Spring Boot rules and Config Server settings.

Local config example:

```yaml
spring:
  config:
    import: "configserver:https://config.internal.example"

payments:
  retry-count: 2
```

Remote config:

```yaml
payments:
  retry-count: 5
```

Do not deduce the final value from those two files alone. Check import order, profiles, other sources such as environment variables, and remote override flags published by Config Server.

Properties such as `spring.cloud.config.allowOverride`, `spring.cloud.config.overrideNone`, and `spring.cloud.config.overrideSystemProperties` belong to remote property source override controls. They must be configured on the remote side per Spring Cloud Config documentation; do not mistakenly place them on the local client expecting to alter server override authority.

Before migrating, record effective values of critical keys. After migrating, run the same test suite with identical application/profile/label and compare effective values. If any value changes, decide whether it is intentional or a regression.

## 10. Removing Legacy Bootstrap Cleanly

Once Config Data imports are working, inspect and remove legacy components if no consumers still depend on them.

| Legacy Component | Action During Migration |
| --- | --- |
| `spring-cloud-starter-bootstrap` | Remove dependency if no integration still requires the bootstrap context |
| `spring.cloud.bootstrap.enabled=true` | Remove legacy bootstrap flag once migration is complete |
| `spring.config.use-legacy-processing=true` | Remove legacy Config File processing compatibility flag when no longer needed |
| `bootstrap.yml`/`bootstrap.properties` | Move appropriate properties to `application.yml`, environment, or Config Data import |
| `BootstrapConfiguration` | Determine whether the integration is still needed or has a new Config Data integration |
| Custom `PropertySourceLocator` | Check Config Data support; do not assume legacy locators run automatically in the new pipeline |

Do not remove the bootstrap dependency simply because `bootstrap.yml` was migrated. Another library may still rely on the bootstrap context. Inspect the dependency tree and documentation for each integration, then run startup tests from a clean context.

If an integration cannot be migrated yet, you can retain legacy bootstrap as an interim step per version documentation. Avoid running both mechanisms simultaneously in a way that causes Config Server to be called twice or property sources to load twice.

## 11. Custom Integrations Requiring Separate Review

Some applications rely on the bootstrap context to initialize:

- Custom `PropertySourceLocator`.
- Custom `BootstrapConfiguration`.
- Secret manager clients or legacy Vault integrations.
- Service discovery properties needed prior to Config Server lookup.
- Custom encryption/decryption or property source post-processors.
- Shared libraries registering beans inside the bootstrap context.

For each integration, determine:

1. Does it run in the bootstrap phase or the application context?
2. Does it need to supply properties before or after Config Data import?
3. Does the newer release offer a replacement Config Data loader or extension point?
4. If still using bootstrap, which dependency enables it and does it cause duplicate loads?
5. Are there startup and precedence tests covering both standard and production profiles?

Do not mechanically convert a `PropertySourceLocator` into an `EnvironmentPostProcessor`. These are distinct extension points with different execution timings, lifecycles, and contracts.

## 12. Upgrading Legacy Actuator Properties

Spring Boot 2 changed Actuator configuration structure. Older examples may use `endpoints.*`, `management.context-path`, or `management.security.enabled`. Modern versions use the `management.endpoints.*` and `management.endpoint.*` namespaces along with dedicated Spring Security configuration.

| Common Legacy Config | Modern Approach to Review |
| --- | --- |
| `endpoints.health.enabled` | `management.endpoint.health.enabled` |
| `endpoints.refresh.enabled` | `management.endpoint.refresh.enabled` if the endpoint has an enabled property; also check dependencies and exposure |
| `management.context-path=/manage` | `management.endpoints.web.base-path=/manage` |
| `management.security.enabled=false` | Remove legacy property; configure a `SecurityFilterChain` to protect management endpoints |
| `endpoints.*.sensitive` | Use exposure, authorization, and detail-visibility configuration for the respective endpoint |
| `endpoints.health.show-details` | `management.endpoint.health.show-details` |
| Specifying endpoints via `endpoints.*` | `management.endpoints.web.exposure.include` and `management.endpoint.<id>.*` |

Do not blindly replace every old property with a new name. Some properties were removed, some moved namespaces, and some behavior shifted into Spring Security. Check configuration metadata and the reference documentation for your exact Spring Boot version.

## 13. Modern Actuator Configuration

Example exposing endpoints required for operations:

```yaml
management:
  endpoints:
    web:
      base-path: /actuator
      exposure:
        include: health,info,refresh
  endpoint:
    health:
      show-details: when-authorized
```

If the application uses Spring Cloud Bus and needs the bus refresh endpoint, add the corresponding endpoint ID for your release:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,refresh,busrefresh
```

Expose only endpoints that are actually used. Never use `include: "*"` in production just to make a new endpoint work. Sensitive endpoints such as `env`, `configprops`, `heapdump`, `logfile`, or `shutdown` should not be broadly exposed to every client.

Exposure only determines whether an endpoint is accessible over the web; it does not create authorization. Configure security to restrict who is permitted to invoke refresh, bus refresh, or view health details.

## 14. Refresh and Bus Paths Have Changed

In modern applications, Spring Cloud Context's refresh endpoint is typically accessed under the Actuator base path:

```text
POST /actuator/refresh
```

This endpoint refreshes configuration for a single client application. If the management base path is changed—for example to `/manage`—the path becomes `/manage/refresh` unless another path mapping is configured.

With Spring Cloud Bus, the bus refresh endpoint typically has endpoint ID `busrefresh`:

```text
POST /actuator/busrefresh
```

It broadcasts an event through the broker so relevant instances process a refresh. Endpoint names and URLs can differ between older and newer releases or due to custom `management.endpoints.web.path-mapping`. Inspect the application's actual endpoint mappings rather than relying on outdated guides.

Legacy paths such as `/refresh` or `/bus/refresh` should not be assumed to keep working after an upgrade. If an API gateway or webhook currently calls an old path, update the route and run end-to-end tests.

## 15. Distinguishing Config Server `/monitor` from Actuator Refresh

Three endpoints are frequently confused:

| Endpoint | Receiving Component | Purpose |
| --- | --- | --- |
| `/actuator/refresh` | A Config Client | Client reloads configuration and refreshes scoped beans |
| `/actuator/busrefresh` | An application with Spring Cloud Bus | Publishes a refresh event for multiple instances to receive via broker |
| `/monitor` | Config Server with `spring-cloud-config-monitor` | Receives webhooks from Git providers and broadcasts configuration change notifications |

`/monitor` is an endpoint of Config Server's monitor integration, not `/actuator/monitor` by default. When changing the Actuator base path, do not automatically move `/monitor` under the base path unless your monitor version prescribes it.

The typical webhook flow is Git provider calls `/monitor`; Config Server identifies changed repositories/paths and sends refresh notifications over Bus or a supported notifier. Clients then re-fetch configuration from Config Server. An accepted webhook does not mean every client has already applied the new values.

## 16. Securing Management Endpoints with Spring Security

Older guides often disabled Actuator protection with:

```yaml
management:
  security:
    enabled: false
```

This property is not a modern security practice and must not be used in new applications. Configure Spring Security, separate management endpoint access from business APIs, and restrict network access.

Illustrative example:

```java
@Bean
SecurityFilterChain managementSecurity(HttpSecurity http) throws Exception {
    return http
        .securityMatcher("/actuator/**")
        .authorizeHttpRequests(authorize -> authorize
            .requestMatchers("/actuator/health", "/actuator/health/**")
                .permitAll()
            .requestMatchers("/actuator/refresh", "/actuator/busrefresh")
                .hasRole("CONFIG_OPERATOR")
            .requestMatchers("/actuator/info")
                .hasAnyRole("CONFIG_OPERATOR", "MONITORING")
            .anyRequest().denyAll())
        .httpBasic(Customizer.withDefaults())
        .build();
}
```

This is an illustrative authorization structure; add appropriate imports, authentication providers, and CSRF policies. For POST endpoints, do not disable CSRF globally without care. If endpoints are only invoked by service-to-service automation, choose a suitable authentication mechanism such as mTLS or OAuth2 client credentials and restrict network access.

If the management server listens on a separate port via `management.server.port`, protect that listener and firewall independently. Security matchers must match the actual base path and servlet context path.

## 17. Updating Actuator Health and Info

Modern properties typically live under `management.endpoint.*`:

```yaml
management:
  endpoint:
    health:
      show-details: when-authorized
      probes:
        enabled: true
  endpoints:
    web:
      exposure:
        include: health,info
```

Liveness/readiness probes can be useful for deployment platforms. Do not let health details expose internal hostnames, secret paths, or credentials. Health indicators should also avoid triggering constant instance restarts merely because a configuration backend is temporarily slow, if restarts further degrade availability.

For Config Server, the health endpoint does not necessarily need to probe every application/profile/label. For critical backends, add synthetic checks using a least-privilege identity against a non-sensitive configuration.

## 18. Actuator Properties and Endpoints to Audit During Upgrade

| Item | Question to Answer |
| --- | --- |
| `management.endpoints.web.base-path` | Is the management base path `/actuator`, `/manage`, or a custom path? |
| `management.endpoints.web.exposure.include` | Which endpoints truly need to be exposed? |
| `management.endpoint.<id>.enabled` | Is the endpoint enabled in the current version and dependency graph? |
| `management.endpoint.health.show-details` | Who may view health details and are those details sensitive? |
| `management.server.port` | Do management endpoints share the main port or use a dedicated port? |
| `management.endpoints.web.path-mapping` | Are any endpoint IDs remapped to different URLs? |
| Spring Security | Who is authorized to call refresh, busrefresh, monitor, and view info? |
| Reverse proxy/API gateway | Have legacy routes been migrated to the new endpoints? |
| CSRF/CORS | Do internal POST requests have proper policies without overly broad exceptions? |

Do not use `/actuator/env` to verify migration in production without assessing data leakage. In tests, inject `Environment` and assert values directly; if a diagnostic endpoint is needed, protect it and restrict its output.

## 19. Phased Migration

Migrating bootstrap and Actuator simultaneously can make root-cause analysis hard if startup or refresh fails. Break migration into verifiable steps.

### Phase 1 — Inventory

- List `bootstrap.yml`, `bootstrap.properties`, and all `spring-cloud-starter-bootstrap` usages.
- Search for `spring.cloud.bootstrap.enabled` and `spring.config.use-legacy-processing`.
- List custom bootstrap configurations, `PropertySourceLocator` implementations, and third-party integrations.
- Record Config Server URI, application name, profile, label, fail-fast, and retry settings.
- List Actuator endpoints and URLs called by webhooks, gateways, and monitoring.
- Capture effective property sources/values for critical keys.

### Phase 2 — Prepare Config Data

- Upgrade Spring Boot and Spring Cloud per the compatibility matrix.
- Add/update the compatible Config Client starter.
- Add `spring.config.import` to local configuration.
- Migrate required application name, profile, label, and URI.
- Choose required/optional and retry settings.
- Retain legacy bootstrap in a migration branch if needed for comparison, without running both mechanisms concurrently in an uncontrolled manner.

### Phase 3 — Test Startup and Precedence

- Boot from a clean context with the `test` profile.
- Confirm Config Server is called only once per expected flow.
- Verify application/profile/label requests.
- Compare effective values before and after migration.
- Test Config Server down, timeout, HTTP 401/403, and HTTP 404.
- Verify replacements exist for custom bootstrap integrations.

### Phase 4 — Migrate Actuator

- Update `endpoints.*` properties to the appropriate `management.*` properties.
- Explicitly set base path and exposure.
- Configure Spring Security for management endpoints.
- Update `/refresh`, `/bus/refresh`, or legacy URLs to current paths.
- Keep `/monitor` properly routed on Config Server if used by webhook integrations.
- Test endpoints through the gateway and directly within the internal network.

### Phase 5 — Canary and Rollout

- Deploy a single canary instance or service.
- Verify startup, property values, refresh, and Actuator security.
- Compare revisions and behavior against old instances.
- Roll out in waves, monitoring startup errors, refresh failures, and backend load.
- Remove bootstrap dependencies and legacy files only once no consumer still needs them.

## 20. Mandatory Post-Migration Tests

| Scenario | Expected Result |
| --- | --- |
| Config Server available | Client loads expected configuration for application/profile/label |
| Config Server unavailable, mandatory import | Startup fails clearly after bounded retries |
| Config Server unavailable, optional import | Client continues only if fallbacks are designed and safe |
| Config Server returns 401/403 | Reports authentication/authorization error; does not retry infinitely |
| Profile changes | Client requests expected profiles and receives expected property sources |
| Overlapping local/remote keys | Effective value follows verified precedence |
| POST `/actuator/refresh` | Only target client refreshes and endpoint requires proper permissions |
| POST `/actuator/busrefresh` | Authorized instances connected to the broker receive the event |
| Git webhook calls `/monitor` | Config Server accepts webhook and sends notifications per config |
| Unauthorized user calls refresh | Receives 401/403; cannot alter runtime configuration |
| Unauthorized user views `/actuator/env` | Denied or endpoint is not exposed |
| Rollback to previous release | Configuration, endpoints, and dependencies remain compatible with rolled-back code |

Do not check only HTTP status codes. For refresh, inspect `Environment`, refresh-scoped beans, and business behavior. For Bus, verify clients receive events and reload configuration, not merely that the publish request succeeded.

## 21. Common Migration Issues

| Symptom | Possible Cause | How to Fix |
| --- | --- | --- |
| Config Client does not call Config Server | Missing `spring.config.import` or missing Config Client dependency | Check Config Data import and release train |
| `No spring.config.import property has been defined` | Mandatory import is not declared | Add `configserver:` or `optional:configserver:` per policy |
| Application calls Config Server twice | Legacy bootstrap and Config Data both active or duplicate imports | Identify which source triggers each request and remove duplicates |
| Remote values differ from before migration | Property source ordering changed | Compare effective `Environment` and remote override flags |
| Profile-specific config is not loaded | Wrong active profile/name/label or differing profile activation | Check request paths and profiles on Config Server |
| Retries do not trigger | Retry properties in wrong phase or missing dependency | Use Config Data parameters matching the release and add required dependencies |
| `/refresh` returns 404 | Actuator base path changed or endpoint not exposed | Check `/actuator/refresh`, base-path, and endpoint exposure |
| `/actuator/refresh` returns 404 | Missing Spring Cloud Context or endpoint disabled | Check dependencies and endpoint enabled/exposure |
| `/bus/refresh` returns 404 | Legacy URL is no longer valid | Check `busrefresh` endpoint ID and current path mapping |
| `/monitor` returns 404 | Config Server lacks monitor integration or route changed | Check `spring-cloud-config-monitor` and Config Server routes |
| Refresh returns 403 | Security rules or CSRF policy block POST | Grant permissions to automation identity following least privilege |
| Health details do not appear | Wrong `show-details` or authorization | Use `when-authorized` and check caller roles |
| Actuator exposes environment info | Overly broad exposure or unconfigured security | Narrow exposure and protect sensitive endpoints |

## 22. Migration Rollback Plan

Maintain a clear rollback path throughout canary and rollout:

1. Archive previous application artifacts, dependency locks/BOMs, and legacy config.
2. Record the Config repository commit/tag corresponding to the running release.
3. Document pre-migration endpoint paths and security policies.
4. If Config Data imports fail, roll back the application to the legacy artifact while bootstrap dependencies and legacy config are still retained.
5. If new Actuator routes fail, restore gateway/security mappings compatible with the rolled-back artifact.
6. Do not delete `bootstrap.yml`, bootstrap dependencies, or legacy endpoints before the rollback window closes.
7. After rolling back, verify startup, configuration loading, refresh, and Actuator permissions.

Do not maintain two configuration paths longer than necessary. Once migration stabilizes and the rollback window closes, remove unused legacy flags, dependencies, and files to avoid ambiguous operational states.

## 23. Pre-Completion Upgrade Checklist

- [ ] Spring Boot, Spring Cloud, and starters use compatible versions.
- [ ] Config Client uses modern Config Data import `configserver:`.
- [ ] Required vs. optional import choice is explicit.
- [ ] Retries are bounded and aligned with the release's Config Data loader.
- [ ] Application name, active profiles, and label are established before import.
- [ ] Property source precedence and remote override flags have been re-verified.
- [ ] Custom bootstrap configurations and third-party integrations have been audited.
- [ ] Legacy bootstrap and Config Data are no longer unintentionally enabled simultaneously.
- [ ] `spring-cloud-starter-bootstrap` and `spring.config.use-legacy-processing` are removed when no longer needed.
- [ ] Actuator uses version-appropriate `management.endpoints.*` and `management.endpoint.*`.
- [ ] Base path, endpoint exposure, and management port are documented.
- [ ] Refresh endpoint has been tested at its actual path.
- [ ] Bus refresh endpoint has been tested if the application uses Bus.
- [ ] Config Server `/monitor` remains properly routed for webhooks if needed.
- [ ] Spring Security restricts access to management endpoints.
- [ ] `/env`, `/configprops`, and sensitive endpoints are not broadly exposed.
- [ ] Required/optional, profiles, labels, retries, and precedence have been tested.
- [ ] Per-client refresh, bus refresh, and end-to-end webhooks have been tested.
- [ ] Canary, rollback artifacts, and a rollback window are in place.
- [ ] Legacy configuration has been cleaned up once migration completed and no consumers remained.

## 24. References

- [Spring Cloud Config — Config Client and Config Data Import](https://docs.spring.io/spring-cloud-config/reference/client.html)
- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html)
- [Spring Boot — Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html)
- [Spring Boot — Actuator Security](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html#actuator.endpoints.security)
- [Spring Cloud Commons — Application Context Services and Refresh Scope](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/application-context-services.html)
- [Spring Cloud Bus — Configuration and Bus Endpoints](https://docs.spring.io/spring-cloud-bus/reference/spring-cloud-bus/configuration.html)

# Distinguishing `bootstrap.yml`, `application.yml`, and `spring.config.import`

Spring Cloud Config Client has two primary integration approaches across generations of Spring Boot and Spring Cloud. The legacy approach uses the **bootstrap context** with `bootstrap.yml`; the modern approach uses the **Config Data API** via `spring.config.import=configserver:`. Both enable applications to fetch configuration from the Config Server, but they differ in loading timing, participating contexts, declaration style, and precedence rules.

Understanding the roles of `bootstrap.yml`, `application.yml`, and `spring.config.import` is critical when maintaining legacy applications or migrating to newer Spring Boot versions. If the two mechanisms are mixed unintentionally, the application may load configuration twice, make winning values hard to explain, or start differently than expected.

## 1. Two Configuration Phases in the Legacy Architecture

The **bootstrap context** is Spring Cloud's early-initialized context. It runs before Spring Boot's main context and is used to fetch the information required to set up the application, such as the Config Server address, application name, profile, and label.

In the legacy model, applications commonly have two configuration files:

| File | Context/phase | Primary role |
| --- | --- | --- |
| `bootstrap.yml` | Bootstrap context, runs early | Configures the bootstrap process and connects to remote configuration sources |
| `application.yml` | Main application context | Configures the Spring Boot application and business beans |

The bootstrap context can create a parent context for the main application context. The Spring Cloud Config Client inside the bootstrap context contacts the Config Server, retrieves remote property sources, and adds them to the application's configuration environment.

Example legacy project structure:

```text
src/main/resources/
├── bootstrap.yml
├── bootstrap-prod.yml
├── application.yml
└── application-prod.yml
```

`bootstrap-prod.yml` can supplement bootstrap configuration when the `prod` profile is active. Similarly, `application-prod.yml` contains properties for the main context specific to that profile.

## 2. What Is `bootstrap.yml` Used For?

In legacy bootstrap, `bootstrap.yml` is loaded early to identify the application and configure how to connect to the Config Server:

```yaml
spring:
  application:
    name: billing-api
  cloud:
    config:
      uri: http://config-server:8888
      label: release-2026
      profile: prod
```

Key properties:

- `spring.application.name`: the application name requested by the Config Client.
- `spring.cloud.config.uri`: the Config Server address.
- `spring.cloud.config.label`: the requested branch, tag, or revision.
- `spring.cloud.config.profile`: the profile used for querying the Config Server; if not set explicitly, the client typically relies on the application's active profile.

The bootstrap context needs these values before the main context finishes loading configuration. Therefore, bootstrap connection details are placed in `bootstrap.yml` or passed via environment variables/system properties already available before the application initializes.

To use the legacy mechanism, the project must enable bootstrap support. In newer Spring Cloud lines, the legacy bootstrap context is no longer enabled by default as in older generations. You can opt in via the `spring-cloud-starter-bootstrap` dependency or via the system property `spring.cloud.bootstrap.enabled=true` set before `SpringApplication` starts running. Check the exact release train in use because bootstrap behavior depends on the version.

## 3. `application.yml` Belongs to the Main Application Context

`application.yml` is Spring Boot's primary configuration file. It typically contains server, datasource, logging, feature flags, and properties used by business beans.

Example:

```yaml
server:
  port: 8081

acme:
  billing:
    connect-timeout: 3s
    retry:
      max-attempts: 4

management:
  endpoints:
    web:
      exposure:
        include: health,info
```

These properties are used in the main context, for example to configure the embedded server, Actuator, or bind to `@ConfigurationProperties`.

Environment-specific settings can be separated:

```yaml
# application-prod.yml
acme:
  billing:
    connect-timeout: 5s
```

When the `prod` profile is active, profile-specific documents can override properties in `application.yml` according to Spring Boot's Config Data rules. Keys that do not appear in the profile document are still inherited from lower-precedence sources.

## 4. How Is Remote Configuration Loaded into the Application in Legacy Bootstrap?

In legacy mode, the Config Client runs inside the bootstrap context to fetch configuration from the Config Server. The server returns an `Environment` containing metadata and `propertySources`; these sources are added to the application's configuration environment.

For example, the Config Server has `billing-api-prod.yml`:

```yaml
acme:
  billing:
    connect-timeout: 4s
    currency: VND
```

While local `application.yml` has:

```yaml
acme:
  billing:
    connect-timeout: 2s
    retry:
      max-attempts: 3
```

After the Config Client loads remote sources, the application can receive `connect-timeout` from the remote property source while still receiving `retry.max-attempts` from local configuration because remote does not declare that key. The exact outcome depends on property source ordering and Spring Cloud Config's override policy.

In legacy mode, remote property sources typically have high precedence. By default, local configuration cannot override remote property sources. If local overrides need to be permitted, properties such as `spring.cloud.config.allowOverride`, `spring.cloud.config.overrideNone`, and `spring.cloud.config.overrideSystemProperties` can be used according to the rules of the version in use. These override flags must be placed in the **remote configuration source** per Spring Cloud Config guidance; do not assume placing them in local `bootstrap.yml` produces the same effect.

## 5. Config Data API and `spring.config.import`

Since Spring Boot 2.4, the Config Data mechanism was introduced to standardize loading configuration from multiple locations. Spring Cloud Config integrates with this mechanism via the `configserver:` location. This is the preferred approach for new applications using compatible release trains.

Modern `application.yml` example:

```yaml
spring:
  application:
    name: billing-api
  config:
    import: "configserver:http://config-server:8888"
  cloud:
    config:
      label: release-2026
```

When Spring Boot processes Config Data, it detects the `configserver:` location, calls the Config Server, and feeds the received property sources into the configuration loading process. No legacy bootstrap context is needed solely to fetch remote configuration this way.

If using the default URI or declaring the URI in a separate property, you can write:

```yaml
spring:
  application:
    name: billing-api
  cloud:
    config:
      uri: http://config-server:8888
  config:
    import: "configserver:"
```

If no URI is set, the Config Client typically defaults to `http://localhost:8888`. Deployed environments should declare the hostname explicitly rather than relying on the local default.

## 6. Optional and Mandatory Imports

A Config Data import can be mandatory or optional:

```yaml
spring:
  config:
    import: "configserver:http://config-server:8888"
```

A mandatory import causes the application to fail startup if remote configuration cannot be loaded. This is the right choice when the application cannot operate safely without centralized configuration.

If you want the application to continue starting when the Config Server is unavailable, add the `optional:` prefix:

```yaml
spring:
  config:
    import: "optional:configserver:http://config-server:8888"
```

Optional does not mean all configuration errors are ignored. The application can still fail if validation detects missing required properties or if a value cannot be converted to its Java type. Only use `optional:` if local fallback configuration is safe and alerts are raised when the remote source fails to load.

## 7. Comparing `bootstrap.yml` and `spring.config.import`

| Criterion | Legacy bootstrap | Config Data import |
| --- | --- | --- |
| Mechanism | Separate bootstrap context running before main context | Spring Boot Config Data loader |
| Declaration | `bootstrap.yml` and bootstrap support | `spring.config.import=configserver:` in Config Data, usually in `application.yml` |
| Dependency/activation | Requires bootstrap support; newer releases usually require opt-in | `spring-cloud-starter-config` with compatible release train |
| Configuration fetch timing | During the bootstrap context phase | When Spring Boot processes Config Data |
| Optional source | Depends on legacy configuration and version | `optional:` prefix on the import location |
| Profile-specific | Can use `bootstrap-{profile}.yml` and bootstrap profiles | Config Data profile activation and profile-specific documents |
| Usage direction | Maintaining legacy apps or compatibility requirements | Preferred integration approach for new apps on modern platforms |

Both mechanisms can bring configuration from the Config Server into the `Environment`, but they should not be viewed as two names for the same feature. They use different initialization mechanisms and declaration locations.

## 8. Example of Two Equivalent Configurations

### Legacy approach

`bootstrap.yml`:

```yaml
spring:
  application:
    name: billing-api
  cloud:
    config:
      uri: http://config-server:8888
      profile: prod
      label: release-2026
```

`application.yml`:

```yaml
server:
  port: 8081

acme:
  billing:
    retry:
      max-attempts: 3
```

The application must have bootstrap support enabled for `bootstrap.yml` to be processed.

### Config Data approach

`application.yml`:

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

server:
  port: 8081

acme:
  billing:
    retry:
      max-attempts: 3
```

Both examples identify `billing-api`, fetch profile `prod`, and use Git label `release-2026`. In the Config Data approach, `spring.config.import` specifies the remote source and bootstrap properties are moved to the corresponding Config Data mechanism.

## 9. Avoid Enabling Both Mechanisms Accidentally

If a project both adds `spring-cloud-starter-bootstrap` and declares `spring.config.import=configserver:`, both the bootstrap context and Config Data import may be active. Depending on the version and configuration, the application may send multiple requests to the Config Server or load property sources that are hard to distinguish.

Common symptoms:

- Logs show Config Server being called multiple times during startup.
- The same key appears in multiple property sources with different source names.
- Local or remote values win unexpectedly.
- The profile sent in the bootstrap request differs from the profile in the Config Data request.
- The application behaves differently when the bootstrap starter is removed or added.

When maintaining legacy mode, keep bootstrap support and bootstrap configuration aligned with your version. When migrating to Config Data, plan to remove the legacy bootstrap mechanism and confirm no unnecessary legacy dependencies or activation flags remain.

## 10. Migration Path from `bootstrap.yml` to `spring.config.import`

When upgrading a legacy application, do not simply rename `bootstrap.yml` to `application.yml`. Transfer each configuration responsibility carefully and re-verify source precedence.

1. **Record the current state:** Spring Boot version, Spring Cloud release train, bootstrap dependencies, application name, profile, label, and Config Server URI.
2. **Inventory bootstrap contents:** separate properties required to connect to the Config Server from main context business configuration.
3. **Select a compatible release train:** update Spring Boot and Spring Cloud according to the compatibility matrix before switching loading mechanisms.
4. **Add Config Data import:** declare `spring.config.import` and the URI in `application.yml` or an appropriate location.
5. **Migrate query properties:** ensure `spring.application.name`, profile, and label are sent the same way as in the legacy app.
6. **Migrate optional/fail-fast policy:** determine whether the application may start when the Config Server is unavailable.
7. **Review precedence:** inspect `allowOverride`, `overrideNone`, `overrideSystemProperties`, and all participating local/environment sources.
8. **Remove bootstrap support when no longer needed:** remove legacy dependencies or activation flags according to a verified plan.
9. **Compare responses and final values:** inspect the Config Server `Environment`, client `Environment`, and `@ConfigurationProperties` beans.
10. **Test failure scenarios:** Config Server offline, invalid label, missing profile, invalid values, and local fallback configuration.

## 11. Diagnosing Errors by Loading Mechanism

| Symptom | Check in legacy bootstrap | Check in Config Data |
| --- | --- | --- |
| Config Server not called | Bootstrap support not enabled, missing starter, or bootstrap disabled | Missing `spring.config.import` or missing Config Client starter |
| Wrong server called | `spring.cloud.config.uri` in bootstrap context | URI in import location or `spring.cloud.config.uri` |
| Wrong application/profile | Properties in bootstrap context and early-activated profile | `spring.application.name`, active profiles, and Config Client overrides |
| Unexpected remote/local value | Bootstrap remote property source and override flags | Config Data import order, profile documents, and non-Config-Data sources |
| App starts when Config Server fails | Version's legacy/fail-fast policy | Presence or absence of `optional:` in import |
| Two config requests at startup | Both bootstrap and Config Data may be active | Review bootstrap starter/legacy flags and import location |

Start with startup logs and determine which mechanism the application is using. Then call the Config Server directly with `/{application}/{profile}/{label}` to verify the response. Finally inspect the client's `Environment` and bound beans. Avoid changing multiple precedence properties at the same time as it makes root-cause identification difficult.

## 12. Security and Configuration Governance

Bootstrap configuration often contains URIs, application names, profiles, or authentication details for accessing the Config Server. Config Data import may also use authentication details. In both mechanisms:

- Use TLS and authentication between the client and Config Server.
- Supply usernames, passwords, and tokens via environment variables or a secret manager.
- Never commit secrets to `bootstrap.yml`, `application.yml`, or Git repositories.
- Grant least-privilege access per client and protect configuration endpoints.
- Do not log the entire `Environment` or secret values when troubleshooting.
- Record the application, profile, label, and Git revision used in each release.

Migrating to Config Data does not replace these security requirements. It only changes the configuration loading mechanism; access control and secret management must still be designed separately.

## 13. Checklist for Selecting and Verifying the Mechanism

- [ ] Identify the Spring Boot version and Spring Cloud release train.
- [ ] Identify whether the application uses legacy bootstrap or Config Data.
- [ ] If using legacy, confirm bootstrap support is properly enabled.
- [ ] If using Config Data, confirm `spring-cloud-starter-config` and `spring.config.import` are present.
- [ ] Confirm application, profile, label, and URI match the target environment.
- [ ] Verify the ordering of remote property sources, local profile documents, and environment variables.
- [ ] Choose optional or mandatory based on application safety requirements.
- [ ] Avoid accidentally enabling both bootstrap context and Config Data import.
- [ ] Protect credentials, TLS, logs, and diagnostic endpoints.
- [ ] If migrating, compare the Config Server response and final client values before and after the switch.

`bootstrap.yml` belongs to the legacy bootstrap context model; `application.yml` is configuration for the main application context; `spring.config.import=configserver:` is the modern Config Data way to request remote configuration. Clearly distinguishing these three components helps maintain legacy Spring Cloud Config applications, migrate in a controlled manner, and prevent precedence discrepancies when multiple configuration sources coexist.

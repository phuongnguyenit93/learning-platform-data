# Naming Conventions for application.yml and Application-Specific Files

In a system with multiple Spring Boot applications, a Spring Cloud Config repository requires a clear file naming convention. This convention helps distinguish shared configuration from configuration specific to individual applications and environments. If a filename does not match the application name or profile requested by a client, Config Server may return incomplete configuration, or the application may receive an unsuitable default value.

Spring Cloud Config Server identifies configuration using three pieces of information: **application**, **profile**, and **label**. With a Git or Native backend, the server locates documents based on their filenames and corresponding directory paths. This lesson explains how to name `application.yml`, application-specific files, and profile-specific files, as well as how to organize a repository so multiple services can share configuration while retaining independent control.

## 1. The Three Identifiers of a Configuration Request

Before naming files, you need to understand the three pieces of information Config Server uses to look up configuration:

| Component | Example | Role |
|---|---|---|
| Application | `orders-service` | Identifies the application receiving configuration. Clients typically declare this using `spring.application.name`. |
| Profile | `dev`, `test`, `prod` | Identifies a configuration group by environment or runtime purpose. A single request can include multiple profiles. |
| Label | `main`, `release-2026.11` | Selects the configuration version in the backend—typically a branch, tag, or commit when using Git. |

For example, suppose a client named `orders-service` is running with the `prod` profile and requests the `main` label. Config Server uses that combination to locate the shared files and the application-specific files for `orders-service` under the `prod` profile in the `main` Git version.

Application and profile determine which group of files to read. Label determines which version of those files to read. Therefore, having the right filename is still not enough if the client requests the wrong profile or label.

## 2. Four Basic File Naming Conventions

Spring Cloud Config supports filenames following Spring Boot conventions. For YAML, the four common forms are:

| Filename | Scope | Example |
|---|---|---|
| `application.yml` | Default configuration shared across applications | Default timeouts, time zone, or default region name. |
| `application-{profile}.yml` | Shared configuration for a specific profile | Shared logging settings or connection limits in `prod`. |
| `{application}.yml` | Default configuration specific to one application | Integration URLs and processing limits for `orders-service`. |
| `{application}-{profile}.yml` | Application-specific configuration in a specific profile | Database endpoint and retry policy specific to `orders-service` in `prod`. |

Here, `{application}` is replaced by the application name sent by the client to Config Server; `{profile}` is replaced by the profile name being requested.

For example, with `orders-service` and `prod`, the files can be organized as follows:

```text
config-repo/
├── application.yml
├── application-prod.yml
├── orders-service.yml
└── orders-service-prod.yml
```

Meaning of each file:

- `application.yml`: baseline values that multiple applications can use.
- `application-prod.yml`: adjusts shared values when running in production.
- `orders-service.yml`: adds default configuration specific to the orders service.
- `orders-service-prod.yml`: specific configuration for orders when running in production.

You can use the `.properties` extension instead of `.yml`, such as `application.properties` or `orders-service-prod.properties`. Choose one primary format for the repository to make reading, reviewing, and checking changes easier. If the same key appears in multiple files, you need to understand the property source order returned by Config Server to determine which value takes precedence.

## 3. application.yml: Where to Put Shared Configuration

`application.yml` is the right starting point for values that are meaningful across multiple applications. For example:

```yaml
app:
  region: ap-southeast-1
  connect-timeout: 2s
  read-timeout: 5s
```

Applications can use these values if they do not declare their own. When an application has different requirements, its application-specific file can supplement or override the corresponding key.

Only place properties in `application.yml` that are genuinely shared. Do not put every setting from every service into this file just to reduce the number of files. Database settings, HTTP ports, partner integrations, or processing limits generally belong in the corresponding application file to avoid exposing unnecessary coupling between services.

Shared values should be safe, change infrequently, and contain no secrets. If an application cannot operate safely with a default value, ensure the required configuration is provided in an application-specific file or from a secret management system.

## 4. Application-Specific Files

The application-specific filename must match the client's `spring.application.name`. For example, the `orders-service` client:

```yaml
spring:
  application:
    name: orders-service
  config:
    import: "optional:configserver:http://localhost:8888"
```

By default, the client uses `spring.application.name` as the application name when requesting configuration. If `spring.cloud.config.name` is declared, the client can use that property to specify the application name sent to Config Server; in that case, the application-specific filename must match the value sent. In this example, `orders-service.yml` and `orders-service-prod.yml` are the corresponding application-specific files.

Example content of `orders-service.yml`:

```yaml
server:
  port: 8081

app:
  order:
    max-items-per-request: 50
    reservation-timeout: 10s
  payment:
    base-url: https://sandbox-payments.example.com
```

Another service, such as `inventory-service`, can have its own file:

```yaml
server:
  port: 8082

app:
  inventory:
    low-stock-threshold: 15
    sync-interval: 30s
```

Separating files by application name helps reviewers see which service a change affects. It also reduces the risk of an orders configuration change accidentally altering inventory behavior.

Application names should be concise, stable, and follow a consistent convention—for example, lowercase with hyphens (`orders-service`, `inventory-service`, `billing-api`). Avoid arbitrarily switching between `orders`, `orders-service`, and `order-service`, because Config Server treats these as different application names. Keep the name consistent across configuration files, `spring.application.name`, deployment documentation, and monitoring systems.

## 5. Profile-Specific Files

Profiles allow configuration to vary by environment without duplicating entire files. An application can use profiles such as `dev`, `test`, `staging`, and `prod`.

Shared profile-specific files follow the form `application-{profile}.yml`:

```yaml
# application-prod.yml
app:
  connect-timeout: 1s
  read-timeout: 3s

logging:
  level:
    root: INFO
```

Application-specific profile files follow the form `{application}-{profile}.yml`:

```yaml
# orders-service-prod.yml
server:
  port: 8081

app:
  payment:
    base-url: https://payments.internal.example.com
  order:
    max-items-per-request: 100
```

A client can activate a profile via an environment variable or runtime argument, for example:

```bash
SPRING_PROFILES_ACTIVE=prod
```

When a client requests configuration with the `prod` profile, Config Server searches for the matching default files and `prod` files. Do not name a file arbitrarily like `orders-service-production.yml` if the actual profile is `prod`; the filename suffix must match the requested profile exactly.

If an application uses multiple profiles at once, such as `prod,region-apac`, Config Server can look up configuration according to the list of profiles sent. In that case, profile order and source-merging rules can affect the outcome. Keep the number of profiles small, with each profile having a clear responsibility—for example, separating environment (`prod`) from deployment region (`region-apac`). Avoid creating too many profile combinations that make configuration difficult to predict.

## 6. Precedence Order When Multiple Files Declare the Same Key

A key can appear in all four file types. For example:

```yaml
# application.yml
app:
  timeout: 5s
```

```yaml
# application-prod.yml
app:
  timeout: 3s
```

```yaml
# orders-service.yml
app:
  timeout: 4s
```

```yaml
# orders-service-prod.yml
app:
  timeout: 1s
```

For a request with `orders-service` and profile `prod`, Config Server combines shared sources and application-specific sources according to its precedence order. The general rule is that application-specific configuration can override shared configuration, and profile-specific configuration can override default configuration. Therefore, `orders-service-prod.yml` is the right place to declare the most specific values for the service in production.

Do not guess the final value solely from filenames when a repository has multiple sources, multiple profiles, or a composite repository. Call Config Server's Environment JSON endpoint and inspect the `propertySources` list. Sources are returned in precedence order; when a key appears multiple times, the source's position indicates which value takes precedence within the remote source set.

In addition, the client has other configuration sources such as local files, environment variables, JVM properties, and command-line arguments. The final value inside the application depends on both Spring Boot's precedence order and Spring Cloud Config's remote configuration override policy. Thus, the Config Server response shows what the server found, while inspecting the client's `Environment` shows what the application actually uses.

## 7. Organizing a Repository into Directories

With a small number of applications, a flat structure at the root directory is easy to understand and inspect. As the number of applications grows, you can switch to a directory structure to reduce clutter.

For example:

```text
config-repo/
├── shared/
│   ├── application.yml
│   └── application-prod.yml
├── orders-service/
│   ├── orders-service.yml
│   └── orders-service-prod.yml
├── inventory-service/
│   ├── inventory-service.yml
│   └── inventory-service-prod.yml
└── billing-api/
    ├── billing-api.yml
    └── billing-api-prod.yml
```

Config Server can locate files inside directories declared with `search-paths`. For example:

```yaml
spring:
  cloud:
    config:
      server:
        git:
          uri: https://git.example.com/platform/config-repo.git
          default-label: main
          search-paths:
            - shared
            - '{application}'
```

`shared` is the directory containing shared configuration; `{application}` is replaced by the request's application name. For `orders-service`, the server searches in the `shared` and `orders-service` directories. You should verify how the backend combines documents across multiple search paths and inspect the property source order in the actual response, especially when the same key appears in multiple directories.

When organizing by directories, keep a consistent naming style. The example above uses the application name even inside its own directory so readers can identify the file when viewing logs, diffs, or when documents are moved. Another option is placing `application.yml` inside each application directory, but in that case you must clearly verify Config Server's search paths and lookup rules to avoid confusing shared files with application-specific files.

Avoid using one directory per environment and putting all application files inside it if that structure makes it hard for the server to distinguish shared configuration from application-specific configuration. Directory organization should help operators quickly answer two questions: which application does this file belong to, and which profile does this file apply to?

## 8. Connecting a Client to Config Server

A Spring Boot client using the Config Data API can declare:

```yaml
spring:
  application:
    name: orders-service
  config:
    import: "optional:configserver:http://localhost:8888"
  cloud:
    config:
      label: main
```

When deploying to production, the profile can be passed from the environment:

```bash
SPRING_PROFILES_ACTIVE=prod
```

`optional:` allows the application to start when Config Server is unreachable and continue using the remaining configuration sources. Use it only when the application can operate safely in that situation. If centralized configuration is mandatory, omit `optional:` so the application fails fast when it cannot fetch the required configuration.

The application name in the repository must match `spring.application.name`. The `main` label in the example selects the corresponding configuration branch; for environments requiring reproducible deployments, consider using a tag or fixed commit according to your organization's release process.

## 9. Verifying File Naming Conventions

When a client does not receive the expected configuration, check from the request down to the files:

1. Confirm that `spring.application.name` matches the filename or file prefix in the repository.
2. Confirm that the active profile, such as `prod`, matches the file suffix.
3. Confirm that the requested label contains the latest file version expected.
4. Check `search-paths` to ensure the server looks in the right directories.
5. Call the `/{application}/{profile}/{label}` endpoint and inspect `name`, `profiles`, `label`, `version`, and `propertySources`.
6. If Config Server returns the expected sources but the application still uses a different value, check property sources and precedence order on the client side.

Example direct check:

```bash
curl http://localhost:8888/orders-service/prod/main
```

Common issues:

| Symptom | Possible Cause |
|---|---|
| Only shared configuration is received | `spring.application.name` does not match the application-specific filename, or the application-specific file is outside the search path. |
| Production configuration is not received | The profile is not activated, or the filename uses a suffix different from the actual profile. |
| Recently edited configuration does not appear | The client requests a different label, the server has not updated its clone, or the commit is not on the branch/tag being used. |
| Two services receive the same application-specific configuration | Both clients are using the same `spring.application.name`, or a file is misnamed. |
| A value from the right file still does not take effect | A higher-priority property source is overriding it on the server or client. |

## 10. Naming Principles and Change Governance

An easy-to-operate repository should follow consistent principles:

- Use `application.yml` for intentional shared settings.
- Use `{application}.yml` for default configuration specific to each application.
- Use the `-{profile}` suffix to represent profile-specific configuration.
- Use the exact same application name spelling across clients, files, deployment documentation, and monitoring.
- Avoid repeating keys across multiple files unless there is a clear override reason.
- Do not store passwords, tokens, or private keys in plaintext in the repository; use a secret manager or a secure secret-provisioning mechanism.
- Review configuration changes like source code changes; record the label and commit used for critical deployments.
- After updating configuration, run the appropriate refresh workflow so running clients receive the new values.

Clear file naming not only helps Config Server locate the right documents, it also helps the team understand the impact scope of each change. When a key serves only one service, put it in that service's file. When multiple services genuinely need the same value, put it in shared configuration and allow applications to override it intentionally.

## 11. Summary

- `application.yml` holds shared default configuration; `application-{profile}.yml` holds shared profile-specific configuration.
- `{application}.yml` holds application-specific default configuration; `{application}-{profile}.yml` holds application-specific configuration for a profile.
- `{application}` must match the name sent by the client, typically declared via `spring.application.name`.
- Profile determines which environment-specific files are searched; label selects the configuration version in the backend.
- You can organize the repository into directories using `search-paths`, but check property source order when multiple paths declare the same key.
- Use the Environment API to verify that the server located the right files and inspect the client side to determine the final resolved value.
- Maintain naming conventions, reviews, versioning, secret security, and refresh workflows so configuration is distributed consistently.

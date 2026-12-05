# Loading Multiple Import Sources and Determining Precedence

A Spring Boot application can receive configuration from multiple places: an `application.yml` file packaged in the JAR, external files outside the container, mounted secret directories, Config Server, or deployment platform environment variables. Spring Boot uses the Config Data mechanism to load these sources into the Environment. When multiple sources declare the same key, processing order determines the final value the application sees.

In a Spring Cloud Config system, two layers of ordering must be understood: the order among locations declared via `spring.config.import` and the precedence policy of remote property sources from Config Server versus local configuration. These two layers are related, though not identical. This article explains how to declare multiple imports, how to determine which source wins, and how to verify effective values when deploying multiple Spring Boot applications.

## 1. Types of Configuration Sources That Can Be Imported

Config Data supports multiple location types. An application can combine them during a single startup.

| Source | Example location | Purpose |
| --- | --- | --- |
| External file outside the app | `file:./config/common.yml` | Environment-specific or instance-specific values |
| File on the classpath | `classpath:/defaults.yml` | Default values packaged with the application |
| Config tree | `configtree:/run/secrets/` | Read secrets from mounted files |
| Spring Cloud Config Server | `configserver:http://config-server:8888` | Centralized configuration by application, profile, and label |
| Optional import | `optional:file:./local.yml` | Allows skipping a location that may not exist |

The import mechanism lets the application load sources via a centralized declaration in `spring.config.import`. For Config Server, the application needs a Config Client dependency compatible with Spring Boot/Spring Cloud and a location using the `configserver:` scheme.

## 2. Declaring Multiple Sources in spring.config.import

You can declare a list of locations in YAML:

```yaml
spring:
  application:
    name: orders-service
  profiles:
    active: prod
  config:
    import:
      - "optional:classpath:/defaults.yml"
      - "optional:file:./config/common.yml"
      - "optional:file:./config/orders-service.yml"
      - "optional:configtree:/run/secrets/"
      - "configserver:http://config-server:8888"
```

Locations are processed in declaration order. For sources participating in Config Data, imports are processed sequentially, and later locations can override earlier locations when declaring the same key. Imported values also have higher precedence than the document that declared those imports.

For example, if `defaults.yml` sets `orders.http.read-timeout=5s` and `common.yml` sets the value to `8s`, the later-imported source can replace the earlier value. When Config Server also provides that key, you must additionally consider Spring Cloud Config's remote property source precedence policy, covered in a separate section.

You can write the list above as a comma-separated string in properties:

```properties
spring.config.import=optional:classpath:/defaults.yml,optional:file:./config/common.yml,optional:file:./config/orders-service.yml,optional:configtree:/run/secrets/,configserver:http://config-server:8888
```

Do not put commas inside location names unless splitting rules are handled properly. For complex configurations, a YAML sequence is usually easier to read and review.

## 3. Meaning of optional and Mandatory Imports

The `optional:` prefix marks a location as non-mandatory. For a file location, the application can continue when the file does not exist; for Config Server, this prefix allows the application to start when the server is unreachable. Syntax or parsing errors inside a file that was found still must be handled; do not treat `optional:` as a way to ignore all configuration errors.

For example, a personal configuration file that only exists on some developer machines:

```yaml
spring:
  config:
    import:
      - "optional:file:./config/developer-overrides.yml"
      - "configserver:http://config-server:8888"
```

In this example, the personal override file may be absent. Config Server remains a mandatory source; if remote configuration cannot be fetched, the application will fail during Config Data loading.

If Config Server is allowed to be temporarily unreachable and the application has safe default values, you can use:

```yaml
spring:
  config:
    import: "optional:configserver:http://config-server:8888"
```

Do not mechanically add `optional:` to every source. If a database password, service endpoint, or security policy required for proper operation is missing, starting up successfully with incomplete configuration can be more dangerous than failing clearly. Only mark a source optional when a fallback plan has been designed and tested.

## 4. Default Files, External Files, and Config Server

A practical example for an order service might split responsibilities as follows:

- `application.yml` in the JAR contains safe default configuration.
- `common.yml` outside the container contains deployment-environment values.
- `orders-service.yml` outside the container contains service-specific adjustments.
- Config Server provides centralized configuration reviewed and managed by profile/label.
- Config tree supplies secrets from files mounted by the platform.

Host directory structure:

```text
deployment/
├── config/
│   ├── common.yml
│   └── orders-service.yml
└── secrets/
    ├── orders.db.password
    └── orders.api-token
```

Example `common.yml`:

```yaml
platform:
  region: ap-southeast-1
orders:
  http:
    connect-timeout: 2s
```

Example `orders-service.yml`:

```yaml
orders:
  http:
    read-timeout: 8s
  retry:
    max-attempts: 3
```

Files in the `secrets` directory contain plain secret values supplied at runtime by a secret manager or the platform. For example, filename `orders.db.password` becomes the corresponding property key in the config tree. Do not commit secret contents to Git or Docker images.

Config Server may additionally supply `orders.http.read-timeout` for the `prod` profile. If that key is declared in multiple places, establish which source owns the key and verify the actual result after loading.

## 5. Config Tree and Mounted Secrets

Config tree is well-suited for container secrets or volumes containing small files. Each filename becomes a property name, and the file content is the property value.

Docker Compose example:

```yaml
services:
  orders-service:
    image: example/orders-service:1.0
    volumes:
      - ./secrets:/run/secrets:ro
    environment:
      SPRING_CONFIG_IMPORT: "optional:configtree:/run/secrets/"
```

If the directory contains a file `orders.db.password`, the application can bind that property into configuration:

```java
@ConfigurationProperties(prefix = "orders.db")
public record OrdersDatabaseProperties(
        String url,
        String username,
        String password) {
}
```

In production, secrets should be supplied from a secret manager or the platform's secret mechanism. Read-only mounts reduce the risk of the application modifying source files. Restrict file read permissions and avoid logging bound values. If a secret is mandatory, omit `optional:` so the application does not start when the required directory or file is missing.

## 6. Precedence Order in Config Data

There are several foundational rules to remember:

1. Imported values have higher precedence than the document declaring `spring.config.import`.
2. Multiple imports are processed in declaration order; a later import can override an earlier import for the same key.
3. Profile-specific configuration such as `application-prod.yml` is applied per active profile and can override profile-independent configuration.
4. Multiple active profiles can contribute property sources; profile order affects duplicate keys.
5. Sources outside Config Data such as command-line arguments, system properties, and environment variables have their own precedence positions in the Spring Environment.

Example of the same key declared across sources:

```yaml
# classpath:/defaults.yml
orders:
  http:
    read-timeout: 5s
```

```yaml
# file:./config/common.yml
orders:
  http:
    read-timeout: 8s
```

```yaml
# Config Server: orders-service-prod.yml
orders:
  http:
    read-timeout: 10s
```

Considering only the first two files in the import list shown earlier, `common.yml` is imported later and can replace the value from `defaults.yml`. When Config Server also supplies the key, the final value additionally depends on the remote override policy. Therefore, do not deduce the final value solely from line order in YAML or file location in the repository.

## 7. Precedence Policy for Remote Property Sources

Spring Cloud Config typically places remote property sources at higher precedence than the client's local configuration by default. This allows the operations team to control centralized properties. However, the server can be configured to allow the client to override remote property sources when needed.

The relevant flags are placed in the remote configuration returned by Config Server:

| Property | General meaning |
| --- | --- |
| `spring.cloud.config.allowOverride` | Allows local sources to override remote sources |
| `spring.cloud.config.overrideNone` | Allows local sources to take precedence before remote sources |
| `spring.cloud.config.overrideSystemProperties` | Controls the scope of system sources allowed to override |

These flags have detailed rules and must be configured according to the documentation for the Spring Cloud Config version in use. In particular, `allowOverride` must be placed in the configuration repository served by the server; setting it arbitrarily on the client does not change the policy sent by the server.

For example, if the organization wants Config Server to fully control production timeouts, do not enable a policy allowing local files to override that key. If deployment environments should be allowed to override certain properties, clearly define the key scope, allowed override sources, and approval ownership. Avoid allowing broad overrides across the entire configuration when only a few exceptions are needed.

This is the precedence layer between remote and local property sources, separate from import order among local files. When troubleshooting, inspect both layers.

## 8. spring.config.location and spring.config.additional-location

In addition to `spring.config.import`, Spring Boot has two properties to specify default configuration locations:

- `spring.config.location` replaces the default search locations.
- `spring.config.additional-location` adds new locations alongside the default locations; configuration in additional locations can override default configuration.

Example adding an external configuration directory:

```bash
SPRING_CONFIG_ADDITIONAL_LOCATION=file:./config/
```

Example specifying a custom set of locations:

```bash
SPRING_CONFIG_LOCATION=classpath:/,classpath:/config/,file:./config/
```

These two properties are not completely equivalent to `spring.config.import`. Import is suitable when you want to pull a source directly inside a document and control the order of related sources. `additional-location` supplements the locations Spring Boot searches by default; `location` replaces the default list, so you must redeclare every location you want to keep.

Locations are processed in order. When multiple locations or profile-specific files declare the same key, a location processed later can have higher precedence. If semicolons are used to create location groups, locations within the same group are processed together at the same profile level; use this only after understanding the location group rules of your Spring Boot version.

## 9. Multiple Profiles and Environment-Specific Configuration

An application can run with multiple profiles:

```yaml
spring:
  profiles:
    active:
      - prod
      - observability
```

When profiles declare the same key, the order of active profiles affects the outcome. Limit profiles to groups with clear purposes. If several related profiles need to be activated together, profile groups can help represent a composite environment name.

Config Server also receives application and profile to select files like `application-prod.yml` and `orders-service-prod.yml`. The client should resolve profiles early enough for Config Data import to request the right remote configuration set.

Do not put `spring.profiles.active` or `spring.profiles.default` inside a profile-specific document that depends on that very profile. Declare active profiles in profile-independent configuration, environment variables, or deployment arguments.

## 10. How to Verify the Final Value

When multiple sources declare the same key, inspect the result in the Environment rather than only reading individual files.

On Config Server, call the Environment endpoint:

```bash
curl http://localhost:8888/orders-service/prod/main
```

The response shows application, profile, label, revision, and property sources from the server. This confirms that the centralized portion of configuration was returned as intended.

On the client, you can enable Actuator `env` and `configprops` endpoints in test environments to inspect sources and bound beans. Example of controlled exposure configuration:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,env,configprops
```

Then access `/actuator/env/orders.http.read-timeout` or `/actuator/configprops` depending on your Actuator version and configuration. These endpoints can expose sensitive values; enable them only in managed environments, enforce authentication, and control access. Do not expose them publicly or store responses containing secrets in CI logs.

You can verify ordering with a small experiment:

1. Put the same key with different values in two imports.
2. Start the application with the exact profile to test.
3. Inspect the Environment and identify the winning property source.
4. Add Config Server to the imports and repeat the test.
5. Re-check after toggling the remote override policy.

This test helps catch differences caused by Spring Boot/Spring Cloud versions, profiles, import order, or server policies.

## 11. Handling Errors When a Source Fails to Load

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Application stops at startup | Mandatory location does not exist or Config Server is unreachable | Check import URI, network, Config Data logs |
| Application starts but is missing properties | Source is marked optional or file lacks the key | Check configuration fallback and validation |
| Value differs from expected | Import order, profile, or remote override | Inspect Environment and property sources |
| Secret is not bound | Config tree filename does not match property key or mount is wrong | Check path, filename, and read permissions |
| Config Server returns right value but client differs | Local property source, environment variable, or command-line override | Check Actuator env and remote policy |
| Only production fails | Production profile missing file or Config Server chose wrong profile/label | Check active profiles and Environment endpoint |
| Startup fails when server is slow | Missing retry or unsuitable timeout | Configure retry and timeout per Config Client version |

If Config Server is a mandatory source, keep the import without `optional:` so errors are caught early. If retry is needed when the server is temporarily unready, configure Config Client retry and add the appropriate dependency per the guide for your version. Do not use optional in place of a retry strategy if remote configuration is a mandatory requirement.

## 12. Design Principles for Multiple Import Sources

- Only import sources that are truly needed; each source should have clear ownership scope.
- Use classpath for defaults, external files for deployment overrides, config trees for secrets, and Config Server for centralized configuration.
- Use mandatory imports for indispensable sources; use optional only for sources with safe fallbacks.
- Keep import order clear and avoid duplicate key definitions across sources.
- Distinguish Config Data ordering from Spring Cloud Config's remote property source precedence policy.
- Use `spring.config.additional-location` when supplementing default locations; use `spring.config.location` only when replacing the default list.
- Inspect Environment and configuration beans after binding, especially when multiple profiles are active.
- Protect Actuator and never write secrets into logs or artifacts.
- Record profile, label, revision, and deployment configuration so results are reproducible.

Loading multiple import sources lets an application combine defaults, deployment-specific settings, secrets, and centralized configuration. For consistent results, clearly design which source owns each key, what import order applies, and what precedence Config Server has. By verifying with Environment and validating configuration at startup, development teams can catch conflicts early rather than letting discrepancies surface after the application starts serving traffic.

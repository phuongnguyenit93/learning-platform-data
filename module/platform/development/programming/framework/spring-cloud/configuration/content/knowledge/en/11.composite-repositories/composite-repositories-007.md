# Verifying Value Provenance After Aggregation

When Spring Cloud Config Server aggregates configuration from multiple repositories, a property can appear in multiple sources with different values. For example, the platform repository sets `orders.timeout` to `2s`, while the orders team repository sets the same key to `5s`. Which value the client receives depends on composite repository precedence order, property source order within each repository, and other configuration sources applied on the client side.

Therefore, verifying that the API returns `200 OK` or seeing the key in the response is not enough. The team needs to identify which repository supplied the winning value, which file and profile contained that key, which label was read, and what final value Spring Boot binds into the application. This process is called configuration provenance tracing.

## 1. How Does Composite Environment Repository Merge Configuration?

Composite Environment Repository allows Config Server to read multiple configuration backends and merge the results into one Environment. Backends can be multiple Git repositories or any repository types supported by Spring Cloud Config. The client still sends a single request by application, profile, and label; Config Server queries the configured repositories and returns the `propertySources` list.

Example Config Server using two Git repositories:

```yaml
spring:
  profiles:
    active: composite
  cloud:
    config:
      server:
        composite:
          - type: git
            uri: https://git.example.com/orders/orders-config.git
            default-label: main
          - type: git
            uri: https://git.example.com/platform/platform-config.git
            default-label: main
```

In a composite repository, declaration order determines precedence. The first repository has the highest precedence. If the same key exists in multiple repositories, the value in the earlier repository beats the value in the later repository. In the example above, `orders-config` has higher precedence than `platform-config`.

This means a team can place defaults in the platform repository and let individual service teams override them with their own repositories. If platform defaults must beat all team-specific values, reverse the order and document that intent clearly in the design docs.

Example of two repositories holding the same keys:

```yaml
# orders-config/order-service-prod.yml
orders:
  timeout: 5s
  retry-limit: 2
```

```yaml
# platform-config/application.yml
orders:
  timeout: 2s
  retry-limit: 3
```

With order `[orders-config, platform-config]`, the expected aggregated result is `orders.timeout=5s` and `orders.retry-limit=2`. If the order is changed to `[platform-config, orders-config]`, both overlapping keys take values from the platform repository.

Repository order only resolves conflicts among sources inside the composite. It does not single-handedly govern all precedence across the Config Client's entire Spring Boot Environment. Environment variables, command-line arguments, system properties, packaged configuration, and other property sources can still affect the final value. Therefore, inspect both the Config Server response and the client-side Environment.

### Using Multiple Backend Profiles Instead of `composite`

If backends are of different types and the team activates individual backend profiles instead of the `composite` profile (for example, `git,vault`), you can use the `order` property on each backend to define precedence. Smaller `order` numbers have higher precedence. This is a different configuration mechanism from list ordering under `spring.cloud.config.server.composite`; when tracing provenance, record the exact deployment style Config Server is running.

## 2. Distinguishing Repository Order from File Order Within a Repository

There are two separate precedence layers:

1. **Across repositories:** the composite repository prioritizes by declaration order; the first repository wins on key collisions.
2. **Within each repository:** Config Server applies application/profile resolution rules similar to Spring Boot. Files for a specific application and profile generally have higher precedence than shared default files.

Example Config Client request:

```yaml
spring:
  application:
    name: order-service
  profiles:
    active: dev,mysql
```

Within a file-based location, property source order typically runs from highest to lowest precedence as follows:

1. `order-service-mysql.yml`
2. `application-mysql.yml`
3. `order-service-dev.yml`
4. `application-dev.yml`
5. `order-service.yml`
6. `application.yml`

Active profiles have higher precedence than default configuration; when multiple profiles are active, profiles listed later have higher precedence than earlier ones under Spring's resolution rules. Application-specific files also have higher precedence than shared `application` files at the same profile tier.

With composite, both layers coexist. Do not look at a filename in isolation and conclude it holds the final value. Observe the property source list returned by Config Server for the exact application/profile/label requested by the client.

## 3. Reading `propertySources` in the Config Server Response

Config Server's Environment endpoint has the form:

```text
GET /{application}/{profile}/{label}
```

Example:

```bash
curl -sS \
  http://localhost:8888/order-service/prod/main
```

The response contains the application name, profile list, label, and property sources. Illustrative structure:

```json
{
  "name": "order-service",
  "profiles": ["prod"],
  "label": "main",
  "propertySources": [
    {
      "name": "https://git.example.com/orders/orders-config.git/order-service-prod.yml",
      "source": {
        "orders.timeout": "5s",
        "orders.retry-limit": 2
      }
    },
    {
      "name": "https://git.example.com/platform/platform-config.git/application.yml",
      "source": {
        "orders.timeout": "2s",
        "orders.retry-limit": 3
      }
    }
  ]
}
```

This is illustrative data explaining how to read the response; actual property source names depend on backend and version. In a real response, inspect:

- `name`, `profiles`, and `label` to confirm the expected request was processed.
- The order of elements in `propertySources`; earlier elements have higher precedence.
- Each property source's name to identify the repository, file, or location if the backend supplies that detail.
- `source` to find every place a key is declared and compare overlapping values.

If `orders.timeout` appears in the first property source with value `5s`, and a later property source has `2s`, the winning value in the Environment aggregated by Config Server is `5s`. The later property source can still appear in the response; its presence does not mean it is winning.

You can quickly filter a single key using `jq`:

```bash
curl -sS http://localhost:8888/order-service/prod/main |
  jq '{name, profiles, label,
       propertySources: [.propertySources[] |
         {name, value: .source["orders.timeout"]}]}'
```

The output shows which sources contain the key and their corresponding source names. If the tool or backend does not provide clear repository/file names, cross-reference repository layout and server logs to pinpoint the exact source.

## 4. Tracing a Property from Repository to Application

A sound verification workflow tracks a specific key end-to-end:

```text
Config Client
  application name + active profiles + requested label
        |
        v
Config Server Environment endpoint
        |
        v
Composite Environment Repository
  repository order: 1 -> 2 -> 3
        |
        v
Property sources of each repository
  application/profile-specific files
        |
        v
Winning value in returned Environment
        |
        v
Config Client Environment
  remote config + local sources + overrides
        |
        v
@ConfigurationProperties / bean consuming the value
```

For each key under inspection, record at least the following information:

| Field | Question to Answer |
|---|---|
| Property key | What is the exact key, with the right prefix and spelling? |
| Application | Which application name is the client requesting? |
| Profile | Which profiles are active and in what order? |
| Label | Which branch, tag, or commit is Config Server reading? |
| Repository | Which repositories contain the key? |
| File/property source | Which file supplies the value in each repository? |
| Composite order | Which repository has the highest precedence? |
| Winning value | Which value appears first according to precedence order? |
| Client override | Does any client-side configuration source override the remote result? |
| Bound value | What value does the bean or `@ConfigurationProperties` actually receive? |

Example provenance record:

| Property | Source | Value | Conclusion |
|---|---|---:|---|
| `orders.timeout` | `orders-config/order-service-prod.yml` | `5s` | Wins because repository is listed first |
| `orders.timeout` | `platform-config/application.yml` | `2s` | Overridden by higher-priority source |
| `orders.retry-limit` | `orders-config/order-service-prod.yml` | `2` | Wins because repository is listed first |
| `orders.retry-limit` | `platform-config/application.yml` | `3` | Default value in lower-priority source |

This record can be attached to pull requests or deployment records for high-risk changes. It helps reviewers see both the winning value and the overridden values.

## 5. Checking Client-Side Provenance with Actuator

The Config Server response shows how configuration is aggregated across repositories. Yet the final value inside the application can still be affected by the client's own configuration sources. Spring Boot Actuator provides the `env` endpoint to inspect the Environment and the source of each property when the endpoint is enabled.

Example exposing only the required endpoints:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,env,configprops
```

On the Config Client, query a specific property:

```bash
curl -sS \
  http://localhost:8080/actuator/env/orders.timeout
```

The Actuator response can show:

- `property.value`: the resolved value for the queried key.
- `property.source`: the property source supplying the effective value.
- `property.origin`: detailed origin if origin metadata is present, such as file and line/column position.
- `propertySources`: list of property sources in precedence order, including those declaring that key.

For a Config Client using Spring Cloud Config, the property source name may include the remote repository/file URL, such as `configserver:<repository>/<file>`. Origin metadata, if propagated, can indicate the config file and key position. Naming and level of detail depend on the backend, version, and whether the source provides origin metadata.

`/actuator/env` is where you inspect property sources in the client's Environment. `/actuator/configprops` is useful for inspecting properties bound into `@ConfigurationProperties`; the two endpoints serve different purposes. If Environment holds the right value but a bean receives another value, check prefix, data type, validation, defaults in the configuration class, and when the bean is created.

## 6. Distinguishing Config Server Values from Effective Client Values

A common mistake is checking the Config Server response, seeing `orders.timeout=5s`, and concluding the application is definitely using `5s`. That only proves Config Server returns that value in the remote Environment.

For example, the Config Client has an environment variable:

```text
ORDERS_TIMEOUT=1s
```

Or is launched with an argument:

```bash
java -jar order-service.jar --orders.timeout=750ms
```

Client-side property sources can outrank remote configuration under Spring Boot's active rules. In that case, Config Server still returns `5s`, yet the application ends up using a different value. Check `/actuator/env/orders.timeout` on the actual client instance and identify which source is winning.

In addition to environment variables and command-line arguments, check:

- `application.yml` or `application-prod.yml` packaged inside the client.
- System properties passed via the JVM.
- Configuration from other Config Data imports.
- Placeholders or defaults in `@Value` and `@ConfigurationProperties`.
- `spring.cloud.config.server.overrides` if Config Server is configured with property overrides for all clients.
- Values reassigned in code, caches, or custom initialization logic.

Do not infer global precedence purely from repository order. Composite order only resolves precedence among Environment Repositories within the composite. Sources in other layers must be verified on the client.

## 7. Labels and Profiles Must Be Consistent Across Repositories

A composite request uses one application, profile, and label tuple to query repositories. With composite repositories, all repositories need matching labels. If a client requests label `release-2026.11` but one repository lacks the corresponding branch/tag, the composite request may fail.

For example, if a composite has three Git repositories:

```text
orders-config       -> release-2026.11
platform-config     -> release-2026.11
security-config     -> main only
```

A request for label `release-2026.11` can fail because `security-config` lacks that label, even when the other two repositories are ready. Before releasing, create or confirm the corresponding label across all repositories used by the composite.

For production, record each repository's commit SHA alongside the application version. Identical label names across repositories do not guarantee commits were created at the same time or for the same release. Deployment records should capture:

- requested application/profile;
- sent label;
- Git URI of each repository;
- actual commit SHA used;
- composite precedence order at release time.

This is especially important when rolling back or investigating incidents that occur after one repository was updated while other repositories were not.

## 8. Handling When a Repository in Composite Fails

By default, an error fetching data from one repository in a composite can fail the entire composite request. This prevents the server from silently returning a configuration set missing a source.

You can configure:

```yaml
spring:
  cloud:
    config:
      server:
        fail-on-composite-error: false
```

When `fail-on-composite-error: false` is set, composite can continue even if one repository fails. This can help when a source is truly optional, but it also introduces the risk of returning partial configuration. If a repository containing mandatory keys fails, a value from a lower-priority source may become the winning value or the application may fall back to defaults.

Do not enable this option merely to avoid startup errors. Before using it, classify mandatory and optional repositories, identify which keys are affected when a source fails, monitor each repository's status, and make it clear in responses/logs that the composite is missing a source. For security configuration, payment endpoints, access permissions, or transaction limits, a clear failure response is usually safer than partial configuration.

## 9. Verifying Precedence with a Deliberate Experiment

When designing a new composite or changing repository order, run an experiment in a development environment with the same key holding different values in each source.

Example:

```yaml
# repo-first/application.yml
provenance:
  marker: FROM_REPO_FIRST
```

```yaml
# repo-second/application.yml
provenance:
  marker: FROM_REPO_SECOND
```

Set composite order to `repo-first`, then `repo-second`, and call the endpoint:

```bash
curl -sS \
  http://localhost:8888/order-service/prod/main
```

Inspect the response to confirm:

1. Both property sources appear if both repositories provide matching files.
2. The property source from `repo-first` precedes the property source from `repo-second`.
3. The effective value of `provenance.marker` is `FROM_REPO_FIRST`.
4. When reversing repository order, the winning value changes according to the new design.
5. On the Config Client, `/actuator/env/provenance.marker` confirms the final source and value.

This experiment turns precedence rules into observable behavior. After confirming, retain the result or add an automated check in your pipeline to catch accidental order changes.

## 10. Protecting Diagnostic Endpoints and Sensitive Data

Config Server endpoints return configuration contents. The Actuator `env` endpoint can reveal property source names, origins, and property values if allowed to display them. This information helps operations but can expose internal endpoints, repository names, infrastructure layout, or secrets.

Protection principles:

- Expose `/actuator/env` and `/actuator/configprops` only on management networks or to authorized operations teams.
- Enable authentication and authorization on endpoints; never rely on obscure URLs.
- Keep sensitive-value sanitization enabled by default; do not enable full secret display solely for debugging.
- Do not send full Environment responses to public logs or unprotected tickets.
- If a sensitive key must be verified, confirm source/origin and populated status without revealing the secret content.
- Use request IDs to correlate logs across Config Client, Config Server, proxies, and the Git system.

If a custom property source does not supply origin metadata, do not assume Actuator can identify the exact file or line. Add source metadata in the implementation or create audit records in the configuration pipeline. A property source name may identify the backend without necessarily pinpointing each key's exact location.

## 11. Pre-Release Provenance Checklist

| Check | Passing Condition |
|---|---|
| Composite order | Repository list and precedence order are reviewed and have clear owners |
| Duplicate keys | Overlapping keys are listed; winning values are confirmed intentional |
| Application/profile | Client sends expected application and profiles; profiles follow agreed ordering rules |
| Label | All repositories have the requested label; commit SHAs are recorded |
| Property sources | Config Server response shows expected sources and order |
| Client Environment | Actuator env on a real instance shows expected source and effective value |
| Bound configuration | `@ConfigurationProperties` receives expected values and passes validation |
| Client overrides | Environment variables, JVM args, command line, and local files do not override unexpectedly |
| Repository availability | All mandatory sources are reachable; no unintended partial composite |
| Security | Diagnostic endpoints are protected and sensitive values are sanitized |
| Rollback | Previous label/commit combination can be reproduced and winning sources re-verified |

## 12. Key Principles to Remember

- The first repository in `composite` configuration has highest precedence; overlapping keys in later sources are overridden.
- File/profile order within each repository is a separate precedence layer.
- `propertySources` in the Environment are ordered by precedence; source names and `source` contents help identify where keys are declared.
- Config Server Environment shows the remotely aggregated values; Actuator `env` on Config Client shows the sources and values in the final Environment.
- `configprops` helps verify values bound to beans; compare against `env` if discrepancies appear.
- Composite repositories need matching labels across all backends; a missing label can fail requests.
- By default, a single repository failure can fail the entire composite; allow partial errors only when that source is truly optional and monitored.
- Record repository, file, label, commit SHA, and precedence order for production releases.
- Protect Actuator endpoints and never expose secret values while tracing provenance.

Verifying value provenance after aggregation means connecting three answers: which repository supplied the property, which precedence rule made that value win, and which value the Config Client ultimately uses. By inspecting both `propertySources` on Config Server and `env`/`configprops` on the client, teams can explain and reproduce configuration behavior instead of guessing from YAML files alone.

## References

- [Spring Cloud Config — Composite Environment Repositories](https://docs.spring.io/spring-cloud-config/reference/server/environment-repository/composite-repositories.html)
- [Spring Cloud Config — Environment Repository and Profile Rules](https://docs.spring.io/spring-cloud-config/reference/server/environment-repository.html)
- [Spring Boot Actuator — Environment (`env`) endpoint](https://docs.spring.io/spring-boot/api/rest/actuator/env.html)

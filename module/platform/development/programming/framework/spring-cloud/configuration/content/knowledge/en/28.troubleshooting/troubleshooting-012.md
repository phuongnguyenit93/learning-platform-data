# Collecting Property Origins and Isolating Each Stage

## 1. Why Trace a Property Across Multiple Stages?

In a Spring Cloud Config system, a configuration value does not travel straight from Git into a bean. It passes through multiple stages: the Git backend, Config Server `EnvironmentRepository`, the HTTP response, Config Client `Environment`, `PropertySource`s, the Binder, and finally the bean or runtime component consuming the value.

When an application uses an `8s` timeout while the operations team expects `3s`, looking only at the Git file or only at the bean is insufficient. It is possible that:

- Config Server is reading a different branch/label.
- An application/profile-specific file overrides a shared file.
- Config Client requests the wrong application name or profile.
- An environment variable, JVM system property, or command-line argument overrides the remote property.
- A `${...}` placeholder references another property.
- The Binder converts types, applies defaults, or binds to a different prefix.
- The bean was created before a refresh and still retains the old value.

The goal of this lesson is to trace the **origin of a specific key**, pinpoint which stage alters its value, and gather enough evidence to fix the exact cause.

## 2. Configuration Path Map

A configuration request through Spring Cloud Config can be illustrated as follows:

```mermaid
flowchart LR
    G[(Git repository)] -->|branch / tag / commit| R[EnvironmentRepository]
    R --> S[Config Server Environment]
    S -->|GET /application/profile/label| H[HTTP response]
    H --> C[Config Client Config Data]
    C --> E[Spring Environment]
    E --> B[Binder / @Value]
    B --> P[@ConfigurationProperties bean]
    P --> U[Code using the value]
    L[Local files / env / JVM / CLI] --> E
    X[Defaults / placeholders / custom sources] --> E
```

Each stage answers a different question:

| Stage | Question to Answer | Evidence to Collect |
|---|---|---|
| Git | Which file contains the key, and which commit is active? | Repository, path, branch/tag, commit SHA, non-sensitive key contents. |
| Config Server | Which repository and property sources did the server select? | Application/profile/label request, `version`, property source names, values per source. |
| HTTP | Which response did the server return to the client? | Status, metadata, `propertySources`, response revision. |
| Config Client | Which response did the client import and which profiles are active? | Config import, `spring.application.name`, profiles, label, Environment. |
| Environment | Which source wins when multiple sources define the same key? | `/actuator/env/{property}` and `propertySources` order. |
| Binder | Which value was bound to the object? | `/actuator/configprops`, prefix, inputs/origin, data type. |
| Runtime | Which value is the bean using right now? | Observed bean value, lifecycle, most recent refresh timestamp. |

Never jump straight from “Git has the right value” to “the application must be using that value.” A value can be altered at any downstream stage.

## 3. Distinguish Three Concepts: Property Source, Origin, and Effective Value

These three concepts are often confused:

1. **Property source** is a source providing one or more properties, such as `systemEnvironment`, `systemProperties`, `application-prod.yml`, or a remote Config Server property source.
2. **Origin** is metadata describing where a value came from if the source provides it, such as a file name and line number or an environment variable name.
3. **Effective value** is the result Spring `Environment` returns after applying precedence order, placeholders, and resolution rules.

For example, the same key may appear in three places:

| Property source | Key | Value |
|---|---|---:|
| Config Server remote `catalog-service-prod.yml` | `catalog.http.read-timeout` | `8s` |
| `systemEnvironment` | `CATALOG_HTTP_READTIMEOUT` | `3s` |
| `commandLineArgs` | `--catalog.http.read-timeout=2s` | `2s` |

In this example, the highest-precedence property source in the Environment determines what `Environment.getProperty("catalog.http.read-timeout")` returns. Knowing the Git file holds `8s` does not mean the bean receives `8s`.

Nor does origin always point to a Git commit or line. For local files, origin may be a file path and line number. For environment variables, origin may be the variable name. For custom `PropertySource`s or certain remote sources, origin may be absent or show only a generic source name.

## 4. Start With One Specific Key and Its Canonical Name

During investigation, pick one concrete property instead of dumping the entire configuration. Example:

```text
catalog.http.read-timeout
```

Record:

- Canonical name read by the code.
- Expected value and unit.
- Actual observed value.
- Bean/prefix consuming the property.
- Application, profile, label, and deployment environment.
- Instance/pod and observation timestamp.

Spring supports relaxed binding across multiple property naming notations. For instance, the following forms can map to the same property in matching contexts:

```text
catalog.http.read-timeout
catalog.http.readTimeout
CATALOG_HTTP_READTIMEOUT
```

For environment variables, Spring Boot's standard rule replaces dots with underscores, strips hyphens, and converts to uppercase. Thus `catalog.http.read-timeout` is typically supplied via `CATALOG_HTTP_READTIMEOUT`.

When tracing, always use the canonical name when querying `/actuator/env/{property.name}` and check actual environment variable names as well. Avoid guessing conversions manually when names involve map keys, list indices, or special characters.

## 5. Verify Config Server Receives the Right Application, Profile, and Label

The Config Server Environment endpoint has the form:

```text
GET /{application}/{profile}/{label}
```

The three parameters have distinct meanings:

- `application`: usually mapped from the client's `spring.application.name`.
- `profile`: active profiles requested by the client.
- `label`: branch, tag, or commit used by Config Server to read Git configuration.

Example:

```bash
curl --fail-with-body \
  --header "Accept: application/json" \
  "${CONFIG_SERVER_URL}/catalog-service/prod/release-2026-11"
```

Inspect metadata in the response:

```json
{
  "name": "catalog-service",
  "profiles": ["prod"],
  "label": "release-2026-11",
  "version": "8b4c1f2...",
  "propertySources": []
}
```

This is an abbreviated example for illustration. Exact field names and payloads must be verified against the running version.

If `name`, `profiles`, or `label` are wrong, pause client-side precedence investigation until the request itself is right. You cannot explain a wrong remote value by inspecting the Environment of a different application/profile/label.

## 6. Check Which Files Contributed Property Sources on Config Server

With a Git backend, Config Server usually loads shared `application*` files along with application-named files. Application-specific files can override shared files; profile-specific files take higher precedence than default files. When multiple profiles are active, the last profile in the list has higher precedence than earlier profiles.

Repository example:

```text
config-repo/
├── application.yml
├── application-prod.yml
├── catalog-service.yml
└── catalog-service-prod.yml
```

For request `catalog-service/prod/release-2026-11`, a property may appear in several files:

| File | Value of `catalog.http.read-timeout` |
|---|---:|
| `application.yml` | `12s` |
| `application-prod.yml` | `10s` |
| `catalog-service.yml` | `8s` |
| `catalog-service-prod.yml` | `6s` |

In this single-search-location file-based repository example, the application's profile-specific source usually outranks the shared profile-specific source, followed by the application default file and the shared default file. The server's Environment response lists property sources in order of precedence; earlier sources have higher precedence.

Do not assume ordering by guesswork when using `search-paths`, composite repositories, multiple repositories, or a custom `EnvironmentRepository`. Read the server's actual response and inspect source names and values in each source.

## 7. Inspect the Order of `propertySources` in the Config Server Response

Partial response example:

```json
{
  "propertySources": [
    {
      "name": ".../catalog-service-prod.yml",
      "source": {
        "catalog.http.read-timeout": "6s"
      }
    },
    {
      "name": ".../catalog-service.yml",
      "source": {
        "catalog.http.read-timeout": "8s"
      }
    },
    {
      "name": ".../application-prod.yml",
      "source": {
        "catalog.http.read-timeout": "10s"
      }
    },
    {
      "name": ".../application.yml",
      "source": {
        "catalog.http.read-timeout": "12s"
      }
    }
  ]
}
```

In this response, the effective remote value is `6s` because the first property source containing the key has the highest precedence. Values in lower-precedence sources remain in the response for inheritance and diagnostics.

If the Config Server response already has the wrong value, the bug lies on the server/repository-selection side or in configuration content. There is no need to inspect client environment variables at this step yet.

## 8. Understand Precedence at Two Distinct Layers

Precedence is applied twice:

### Config Server Layer

The server combines files from `EnvironmentRepository`, profiles, application, label, search paths, and possibly composite repositories. The result is an Environment response containing multiple property sources.

### Config Client Layer

The client inserts remote property sources into the Spring Boot `Environment` alongside other sources such as local config data, OS environment variables, JVM system properties, JSON properties, and command-line arguments.

The two layers are not a single flat list. A key can win at the Config Server layer yet still be overridden at the client layer.

Spring Boot has a well-defined configuration source order. Command-line arguments, JSON properties, system properties, and OS environment variables can override config data file values according to the version's precedence rules. Where remote config data lands during Config Data import also depends on import location and how the application loads configuration.

Because actual ordering is affected by Spring Boot version, Spring Cloud Config version, Config Data import, and legacy bootstrap setup, use the client's own `/actuator/env` to confirm final ordering rather than relying solely on a generic table.

## 9. Local Sources That Commonly Override Remote Configuration

When the remote response is right yet the client gets a different value, check in order:

| Source | Example | How to Check |
|---|---|---|
| Environment variable | `CATALOG_HTTP_READTIMEOUT=3s` | Check container/pod environment and `/actuator/env`. |
| JVM system property | `-Dcatalog.http.read-timeout=2s` | Check JVM args and `systemProperties` source. |
| Command-line argument | `--catalog.http.read-timeout=1s` | Check entrypoint, deployment args, and `commandLineArgs`. |
| `SPRING_APPLICATION_JSON` | JSON containing `catalog.http.read-timeout` | Check env/launcher/secret injection. |
| Local file outside JAR | `./config/application-prod.yml` | Check working directory and Config Data locations. |
| File inside JAR | `application.yml` | Check running artifact and build contents. |
| Test properties | `@SpringBootTest(properties=...)` | Check test context; do not confuse with production. |
| Custom `PropertySource` | `@PropertySource`, custom initializer, or framework integration | Check source name and Environment setup code. |

On Kubernetes, an environment variable can come from `env`, `envFrom`, ConfigMaps, Secrets, or the Downward API. Check the manifest/Pod spec and the values injected into the actual Pod; editing a ConfigMap does not automatically update environment variables of an already-running Pod.

## 10. Check `spring.config.import` and Profile Activation

With Config Data, clients typically declare:

```yaml
spring:
  config:
    import: "configserver:https://config.internal"
```

If the import lacks the `optional:` prefix, the client fails when it cannot reach Config Server. If `optional:configserver:` is used, the application can continue with other sources when remote config is unavailable.

Config Data processes profiles in multiple phases. Spring Boot may call Config Server initially with the `default` profile, and then call again once active profiles are resolved. Therefore, multiple requests during startup are not necessarily an error or duplicate bug.

During investigation:

1. Identify which file contains the import and whether it is declared multiple times.
2. Check the URL in the import and `spring.cloud.config.uri`; the URL in the import can have its own precedence.
3. Check `spring.application.name`, `spring.cloud.config.name`, `spring.cloud.config.profile`, and `spring.cloud.config.label`.
4. Check `spring.profiles.active`, `spring.profiles.default`, and profiles activated from remote config.
5. Compare request logs on Config Server with actual profiles/labels.

With legacy bootstrap, check `bootstrap.yml`, `spring.cloud.bootstrap.enabled`, and corresponding `spring.cloud.config.*` properties. Do not apply Config Data assumptions to applications still using the legacy bootstrap context.

## 11. Use `/actuator/env` to Find the Winning Source

Spring Boot Actuator's `env` endpoint displays the Spring `Environment`, active/default profile lists, and property sources in precedence order. This is usually the best starting point when a property has an unexpected value.

Example inspecting a single property:

```bash
curl --fail-with-body \
  --header "Authorization: Bearer ${ACTUATOR_TOKEN}" \
  "${APP_MANAGEMENT_URL}/actuator/env/catalog.http.read-timeout"
```

A single-property response might look like:

```json
{
  "activeProfiles": ["prod"],
  "defaultProfiles": ["default"],
  "property": {
    "source": "systemEnvironment",
    "value": "3s"
  },
  "propertySources": [
    {
      "name": "systemEnvironment",
      "property": {
        "value": "3s",
        "origin": "System Environment Property \"CATALOG_HTTP_READTIMEOUT\""
      }
    },
    {
      "name": "configserver:...",
      "property": {
        "value": "6s",
        "origin": "..."
      }
    }
  ]
}
```

This response is an abbreviated example; origin and source names depend on the `PropertySource` type, version, and whether that source supplies origin metadata.

Read the output in order:

1. `activeProfiles` confirms which profiles the application is running with.
2. `property.source` identifies the source selected for the property.
3. `property.value` shows the effective value after Environment resolution.
4. `propertySources` shows all sources inspected in precedence order.
5. `origin` can point to the file/line, environment variable, or source location if supported.

If the first source containing the property is `systemEnvironment`, check environment variables before editing Git. If the first source is remote Config Server, go back to the server API and check profile/label/file sources.

## 12. Use Full `/actuator/env` When You Need the Source Structure

You can call:

```bash
curl --fail-with-body \
  --header "Authorization: Bearer ${ACTUATOR_TOKEN}" \
  "${APP_MANAGEMENT_URL}/actuator/env"
```

This endpoint is useful for seeing which property sources exist, but the response can be huge and contain variable names, file paths, internal details, or sensitive properties. In routine investigations, start with `/actuator/env/{property.name}` to narrow the scope.

If you need to extract only source names and origins with `jq`, filter the single-property response:

```bash
curl --silent --show-error \
  --header "Authorization: Bearer ${ACTUATOR_TOKEN}" \
  "${APP_MANAGEMENT_URL}/actuator/env/catalog.http.read-timeout" \
  | jq '{activeProfiles, property, propertySources}'
```

Do not save raw responses into tickets or public artifacts. Share only non-sensitive property names, source names, origins, and approved values.

## 13. Use `/actuator/configprops` to Confirm What the Binder Received

`env` answers “what value is in the Environment and which source supplies it?”. `configprops` answers “what value was bound to the `@ConfigurationProperties` bean?”.

Example:

```bash
curl --fail-with-body \
  --header "Authorization: Bearer ${ACTUATOR_TOKEN}" \
  "${APP_MANAGEMENT_URL}/actuator/configprops/catalog"
```

Depending on the version, the endpoint may support fetching all beans at `/actuator/configprops` or filtering by prefix. The response includes contexts, beans, prefixes, bound `properties`, and `inputs` describing the input origin/value for each field when available.

Structure example:

```json
{
  "contexts": {
    "application": {
      "beans": {
        "catalog-com.example.CatalogProperties": {
          "prefix": "catalog",
          "properties": {
            "http": {
              "readTimeout": "PT3S"
            }
          },
          "inputs": {
            "http": {
              "readTimeout": {
                "origin": "System Environment Property ...",
                "value": "3s"
              }
            }
          }
        }
      }
    }
  }
}
```

The illustrative response is abbreviated. Exact JSON structure may vary across Spring Boot versions.

Compare `env` and `configprops`:

- If `env` is already wrong, investigate sources and precedence.
- If `env` is right yet `configprops` is wrong/missing, check prefix, Binder, data types, nested object structure, and validation.
- If both are right yet code still uses the old value, check bean lifecycle, caches, or refreshes.

## 14. Check Prefix and `@ConfigurationProperties` Structure

Bean example:

```java
@Validated
@ConfigurationProperties(prefix = "catalog")
public record CatalogProperties(
        @NotNull Duration requestTimeout,
        HttpProperties http) {

    public record HttpProperties(Duration readTimeout) {
    }
}
```

Matching keys might be:

```yaml
catalog:
  request-timeout: 4s
  http:
    read-timeout: 3s
```

If code binds prefix `catalog` while the file uses `catalog-service.http.read-timeout`, the Binder does not automatically infer that those two prefixes are equivalent. Verify precisely:

- `@ConfigurationProperties(prefix = ...)`.
- Whether the bean is registered via scanning or `@EnableConfigurationProperties`.
- Whether field/record component names match the property hierarchy.
- Whether nested objects, maps, lists, or collections are involved.
- Whether getters/setters/constructor binding fit the bean style.
- Whether default values exist in constructors or initialization code.

Do not change keys in Git when the real error is that the bean binds a different prefix.

## 15. Distinguish Environment Values From Converted Values

The Environment usually holds source values as strings or objects provided by the source. The Binder can convert values into Java types.

Example:

```yaml
catalog:
  http:
    read-timeout: 3s
  max-response-size: 4MB
```

The bound result may be:

```java
Duration readTimeout; // PT3S
DataSize maxResponseSize; // converted to byte count per DataSize rules
```

Therefore, the string in `/actuator/env` and the representation in `/actuator/configprops` can look different without indicating a precedence bug. Compare using the same unit and type before concluding a value is wrong.

Also check:

- Valid unit suffixes for the property type, such as `ms`, `s`, `m` for `Duration` and `B`, `KB`, `MB`, `GB`, `TB` for `DataSize`.
- Enum names and case.
- Boolean parsing.
- Number format and overflow.
- Custom converters.
- Default values in code.
- Validation annotations such as `@Min`, `@NotNull`, or custom validators matching the data type.

## 16. Placeholders Can Create Indirect Origins

A property can reference another property:

```yaml
catalog:
  endpoint: "https://${catalog.host}:${catalog.port}"
  host: catalog.internal
  port: 8443
```

The final value of `catalog.endpoint` depends on `catalog.host` and `catalog.port`. If the endpoint is wrong, trace both the original property and the referenced properties.

For example, a remote source contains:

```yaml
catalog:
  endpoint: "${CATALOG_ENDPOINT:https://catalog.default.internal}"
```

The outcome depends on whether `CATALOG_ENDPOINT` exists in the Environment. If this variable is injected from the container, the final origin may not live in Git.

Procedure:

1. Identify the final property being used.
2. Check the source/origin of that property.
3. If the value contains `${...}`, identify the referenced property name and default.
4. Trace the referenced property via `/actuator/env/{name}`.
5. Confirm the final value after placeholder resolution.

Do not assume the origin of the final property always points to the location holding the placeholder. The referenced value's source can live in a completely different property source.

## 17. Check Server-Side Overrides and Client Override Policy

Spring Cloud Config has several override-related mechanisms to distinguish:

### Config Server `overrides`

Operators can declare globally applied properties under:

```yaml
spring:
  cloud:
    config:
      server:
        overrides:
          platform.support-contact: platform-ops@example.internal
```

This is a property source added by Config Server to client responses. When a value appears from the server even though it is not in any Git file, check Config Server's own runtime configuration and that property source.

### Client `overrideNone`

Spring Cloud Config provides `spring.cloud.config.overrideNone` to adjust server overrides toward behaving more like default values, allowing application-side values such as environment/system properties to override them in supported cases.

### Legacy Bootstrap `allowOverride`

In legacy bootstrap mode, remote property sources can control client override capability via properties such as `spring.cloud.config.allowOverride`, `spring.cloud.config.overrideNone`, and `spring.cloud.config.overrideSystemProperties`. These properties must be placed in the remote environment per bootstrap rules.

Do not mix legacy properties with Config Data import without checking the corresponding version and documentation. When unsure, inspect the final `PropertySource` order in `/actuator/env` and the Config Server response.

## 18. Composite Repositories and Backend Ordering

If Config Server uses a composite repository, a property may appear in multiple backends such as Git, Vault, JDBC, or native. The composite repository order affects property source ordering and which source wins.

During investigation:

- Determine whether Config Server uses a single repository or a composite repository.
- Check the declaration order of backends.
- Check `order` or `Ordered` if custom repositories define custom ordering.
- Inspect `propertySources` in the response to identify backend/source names.
- Compare the same property across each backend.

Do not assume Git always takes highest precedence simply because Git is the organization's primary config source. In a composite repository, ordering is part of the design and must be verified from server configuration and actual responses.

## 19. Check Label and Revision Drift Across Instances

If two Pods return different values, they may be using different revisions despite sharing the same application/profile.

Check:

- `spring.cloud.config.label` or the label in Config Data import.
- Commit SHA/revision from the Config Server Environment response.
- Which Config Server instance served the request.
- Git fetch/cache/`refresh-rate` on each Config Server instance.
- Client bootstrap time and most recent refresh timestamp.
- Whether an instance is still holding an old Environment after the repository changed.

Attach application, profile, label, revision, and instance ID metadata to logs/diagnostics in non-sensitive form. When comparing two instances, compare at the same point in time or record timestamps explicitly.

## 20. Environment Is Right Yet Runtime Bean Remains Wrong

When `/actuator/env` shows the right value and `/actuator/configprops` also shows the right value, yet the business endpoint still uses the old value, move to runtime checks:

- Was the bean created before the most recent refresh?
- Is the bean a singleton holding a field copied from `Environment` at initialization?
- Does the bean have `@RefreshScope` or a suitable rebind mechanism?
- Is an internal cache or client object built from the old value?
- Are there multiple application contexts or child contexts?
- Does any code manually reassign the field after binding?
- Did the refresh event reach the right instance?
- Did bean recreation errors appear in logs?

An `Environment` change does not automatically guarantee previously created Java objects update. Inspect lifecycles and how beans receive configuration.

## 21. Enable Targeted Logging When You Need to Know Which Files Loaded

When you need to verify Config Data locations and profile-specific files, you can increase logging for the Config Data package in a controlled environment:

```yaml
logging:
  level:
    org.springframework.boot.context.config: TRACE
```

These logs help reveal which files/locations were considered and loaded during startup. They do not replace `/actuator/env` for determining which source ultimately won.

On Config Client, you can temporarily enable appropriate logging for `org.springframework.cloud.config` to inspect config fetch requests. On Config Server, inspect `EnvironmentRepository`/Git backend logs to verify application, profile, label, repository, and revision.

Never enable HTTP wire logging or full Environment dumps in production if there is any risk of logging tokens, passwords, private keys, or sensitive ciphertext/plaintext. After investigation, return log levels to normal operational settings.

## 22. Protect Actuator While Tracing

`/actuator/env` and `/actuator/configprops` are very useful, yet can reveal sensitive details. Current Spring Boot releases sanitize values on both endpoints by default. If you change `show-values`, restrict it to authenticated users with the right role.

Example exposing only needed endpoints:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,env,configprops
  endpoint:
    env:
      show-values: when-authorized
      roles: config-debug
    configprops:
      show-values: when-authorized
      roles: config-debug
```

This is a configuration for a secured management environment. Configure Spring Security so the `config-debug` role is granted only to authorized operations groups. Use a dedicated management network, mTLS, VPN, or network policies.

Never enable `show-values: always` on public endpoints. When you only need to know the origin, source names and origin metadata are often sufficient without exposing values. Once the investigation is complete, revoke any temporary access granted.

## 23. Stage-by-Stage Isolation Workflow

When receiving a report that “property X has the wrong value,” follow this order:

1. **Normalize the question**: record canonical property name, expected value, actual value, application, profile, label, instance, and timestamp.
2. **Check client metadata**: confirm `spring.application.name`, active profiles, label, and Config Data import.
3. **Call Config Server directly**: use the instance's exact application/profile/label and inspect `version` and `propertySources`.
4. **Identify the server-side winner**: find the first source containing the key in the response; check Git files, composite repositories, and server overrides.
5. **Check client Environment**: call `/actuator/env/{property.name}` to view the effective value, source, and origin.
6. **Compare with remote response**: if different, find higher-precedence local property sources or runtime sources.
7. **Check the Binder**: use `/actuator/configprops/{prefix}` or the matching bean to verify prefix, inputs, and bound values.
8. **Check conversion/defaults**: inspect units, data types, placeholders, constructor defaults, and validation.
9. **Check runtime beans**: determine whether the bean was refreshed/recreated or if a cache holds the old value.
10. **Compare across instances**: reconcile label/revision, refresh timestamps, and winning sources per Pod.
11. **Document root cause and fix the right stage**: change files, environment, imports, or beans only after gathering evidence.
12. **Verify after fixing**: re-check server API, client `env`, `configprops`, and business endpoints.

## 24. Complete Example: Git Is Right but Environment Variable Wins

### Scenario

The operations team put in Git:

```yaml
catalog:
  http:
    read-timeout: 6s
```

The Config Server endpoint `GET /catalog-service/prod/release-2026-11` returns `6s` as expected. Yet `/actuator/env/catalog.http.read-timeout` on the Pod reports source `systemEnvironment` and value `3s`.

### Investigation

1. Config Server response matches the right application, profile, label, and commit SHA.
2. The remote property source contains `6s`.
3. Client Environment has `systemEnvironment` ahead of the remote source and supplies `CATALOG_HTTP_READTIMEOUT=3s`.
4. `/actuator/configprops/catalog` shows the bean bound `PT3S`.
5. Pod spec shows the variable was injected from an old ConfigMap.

### Conclusion

Neither Config Server nor Git is at fault. The workload's environment variable is overriding the remote property. Update the injection source in the deployment/ConfigMap following rollout procedures; once the Pod receives the new variable or removes it, re-verify `env`, `configprops`, and runtime behavior.

## 25. Symptoms and Stages to Check Table

| Symptom | Suspected Stage | First Evidence |
|---|---|---|
| Config Server returns wrong value | Git/repository selection/server precedence | `/{application}/{profile}/{label}` endpoint, `version`, `propertySources`. |
| Config Server is right yet client `env` is wrong | Config Client import or local override | `/actuator/env/{property}` and top source. |
| Only one Pod has a different value | Runtime environment/label drift | Pod env, command args, revision, and timestamp. |
| `env` is right yet `configprops` is wrong | Binder/prefix/conversion | `/actuator/configprops/{prefix}`, binding class, and validation. |
| `env` and `configprops` are right yet business behavior is wrong | Bean lifecycle/cache/runtime mutation | Bean instance, refresh logs, cache, and consuming code. |
| Profile does not match expectations | Profile activation/import | `activeProfiles`, `spring.profiles.active`, Config Server requests. |
| Value differs after deploy | Artifact/local config/environment | JAR contents, external config locations, Pod spec. |
| Value changed on only some instances | Refresh/Bus/revision drift | Event delivery, refresh timestamps, and per-instance revisions. |
| Source name is right yet origin is missing | Source does not provide origin metadata | Check backend/file and config loading logs; do not treat missing origin as missing property. |
| Value is masked as `******` | Actuator sanitization | Check role/`show-values` per policy; never disable sanitization publicly. |

## 26. Evidence Collection Checklist

- [ ] Canonical property name and bean prefix are recorded.
- [ ] Expected value, actual value, unit, and observation timestamp are clear.
- [ ] Application name, active profile, label, and revision are verified.
- [ ] Config Server API was called with exact parameters.
- [ ] Server property source names and ordering were checked.
- [ ] `spring.cloud.config.server.overrides` and composite repositories were reviewed.
- [ ] `/actuator/env/{property}` identified the winning source and origin if available.
- [ ] Environment variables, JVM properties, JSON properties, and command-line args were checked.
- [ ] `spring.config.import`, local config locations, and profile activation were confirmed.
- [ ] `/actuator/configprops` was used to inspect binding where needed.
- [ ] Placeholders, type conversion, defaults, and validation were checked.
- [ ] Bean lifecycle, refresh, and caches were checked if runtime is still wrong.
- [ ] Instances were compared by revision and timestamp.
- [ ] Tokens, passwords, and sensitive properties never appear in tickets/logs/artifacts.

## 27. Hands-On Lab

### Step 1: Declare One Property in Multiple Sources

Set `catalog.http.read-timeout` in `application.yml`, `application-prod.yml`, `catalog-service.yml`, and `catalog-service-prod.yml` with distinct values.

**Expected outcome:** call the Config Server Environment endpoint and identify the highest-precedence source.

### Step 2: Pin Application/Profile/Label

Call the endpoint with application `catalog-service`, profile `prod`, and an immutable test tag as label. Record `name`, `profiles`, `label`, `version`, and `propertySources`.

**Expected outcome:** confirm the server reads the intended revision.

### Step 3: Introduce a Client-Side Override

Inject `CATALOG_HTTP_READTIMEOUT=3s` into the application while the remote property is `6s`. Call `/actuator/env/catalog.http.read-timeout`.

**Expected outcome:** recognize the environment variable as the winning source and see origin pointing to the variable name if supported.

### Step 4: Inspect the Binder

Bind the property into a `@ConfigurationProperties` class of type `Duration`. Call `/actuator/configprops/catalog` and compare the Environment string with the converted value.

**Expected outcome:** distinguish source value `3s` from `PT3S` representation inside the bean.

### Step 5: Inspect Placeholders

Change `catalog.endpoint` to `${catalog.host}:${catalog.port}` and inject `catalog.port` from the environment. Trace all three properties.

**Expected outcome:** verify that the final value's sources can span multiple property sources.

### Step 6: Simulate Uneven Refresh

Change the remote value, refresh one instance, and leave the other instance unrefreshed. Compare Environment, `configprops`, revision, and runtime beans.

**Expected outcome:** observe how Environment sources, binding, and runtime beans can fall out of sync.

### Step 7: Secure Actuator

Expose only `health`, `env`, and `configprops` on the lab management interface. Enable default sanitization or `when-authorized`, then test access with an identity lacking the required role.

**Expected outcome:** trace origins without broadening read access to sensitive configuration.

## 28. Self-Check

1. How do property source, origin, and effective value differ?
2. Why can Git hold the right value while Config Client still receives a different value?
3. Which values parameterize the Config Server Environment endpoint?
4. In a file-based Git repository, what is the precedence relationship between application and profile-specific files?
5. Why must you check `version` and label when comparing two instances?
6. How do Config Server precedence and Config Client precedence differ?
7. What does `/actuator/env/{property.name}` help identify?
8. Does origin metadata always contain a Git commit and line number?
9. What information does `/actuator/configprops` add compared to `/actuator/env`?
10. Why can the string `3s` appear as `PT3S` after binding?
11. How do `${...}` placeholders expand what you need to trace?
12. How does `spring.cloud.config.server.overrides` differ from local environment overrides?
13. When should you inspect composite repository ordering?
14. Why does a correct Environment not guarantee runtime beans use the new value?
15. How can you trace a property without exposing secrets through Actuator?

Upon completing the lab, learners can trace a property from Git through Config Server and Config Client to runtime beans, determine source/origin/precedence at every stage, distinguish config loading bugs from binding or refresh issues, and gather sufficient evidence to fix the true root cause.

## References

- [Spring Cloud Config – Environment Repository](https://docs.spring.io/spring-cloud-config/reference/server/environment-repository.html): application/profile/label, property sources, and precedence of shared/profile-specific files.
- [Spring Cloud Config – Client](https://docs.spring.io/spring-cloud-config/reference/client.html): Config Data import, application/profile/label, and profile loading phases.
- [Spring Cloud Config – Property Overrides](https://docs.spring.io/spring-cloud-config/reference/server/environment-repository/property-overrides.html): server-side overrides and `overrideNone`.
- [Spring Boot – Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): `PropertySource` precedence, Config Data, environment variables, system properties, and command-line arguments.
- [Spring Boot Actuator – Environment API](https://docs.spring.io/spring-boot/api/rest/actuator/env.html): active/default profiles, property sources, property origin, and single-property queries.
- [Spring Boot Actuator – Configuration Properties API](https://docs.spring.io/spring-boot/api/rest/actuator/configprops.html): `@ConfigurationProperties` beans, bound values, and `inputs` origin.
- [Spring Boot Actuator – Endpoints and Sanitization](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): exposure, access control, and sanitization of `env`/`configprops`.

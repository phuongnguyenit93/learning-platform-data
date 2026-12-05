# Rules for Merging Default Configuration and Profile-Specific Configuration

A Spring Boot application usually needs two groups of settings: baseline values usable across many environments and values that vary by runtime environment. Spring Cloud Config supports this organization with shared configuration documents, application-specific documents, and profile-specific files. When a client requests configuration, Config Server finds the matching sources and returns an `Environment` containing a list of `PropertySource` entries.

Understanding how sources are combined helps teams avoid duplicating entire configurations for each environment, decide where a property should live, and explain why one value is winning over another.

## 1. Default Configuration and Profile-Specific Configuration

**Default configuration** contains values the application can use when no profile adjustment applies. Examples include baseline timeouts, default retry counts, region names, or safe feature flags.

**Profile-specific configuration** adjusts a subset of those values for a specific environment or execution purpose, such as `dev`, `test`, `staging`, or `prod`.

With Spring Cloud Config, four YAML filename patterns are commonly used:

| Filename Pattern | Scope | Example |
|---|---|---|
| `application.yml` | Shared defaults across applications | `application.yml` |
| `application-{profile}.yml` | Shared per profile | `application-prod.yml` |
| `{application}.yml` | Application-specific defaults | `orders-service.yml` |
| `{application}-{profile}.yml` | Application-specific per profile | `orders-service-prod.yml` |

For the `orders-service` application running with the `prod` profile, Config Server can fetch all four matching files from the Git repository. Files that do not contain a given key do not erase that key's value from another source. When multiple sources contain the same key, the higher-precedence source determines the value used.

## 2. Application, Profile, and Label Determine the Source Set

Config Server needs three pieces of information to look up configuration:

- **Application** is the application name, defaulting to the client's `spring.application.name`. A separate request name can be specified with `spring.cloud.config.name`.
- **Profile** is the profile or list of profiles requested by the client, typically configured via `spring.profiles.active`.
- **Label** selects the version in the backend. With Git, a label is usually a branch, tag, or commit.

For example, a client can declare its name and Config Data import as follows:

```yaml
spring:
  application:
    name: orders-service
  config:
    import: "configserver:http://localhost:8888"
  cloud:
    config:
      label: main
```

At deployment time, the `prod` profile can be activated from the environment:

```bash
SPRING_PROFILES_ACTIVE=prod
```

The request then corresponds to application `orders-service`, profile `prod`, and label `main`. A label is not a profile: the profile selects the environment-based configuration set, whereas the label selects the version of the configuration repository.

If no profile is activated explicitly, Spring Boot uses the default profile `default`. When diagnosing issues, inspect the actual profile sent by the client to Config Server rather than inferring it from a hostname or deployment environment.

## 3. How Default Files and Profile Files Complement Each Other

Suppose the repository has a flat structure:

```text
config-repo/
├── application.yml
├── application-prod.yml
├── orders-service.yml
└── orders-service-prod.yml
```

`application.yml` holds shared baseline values:

```yaml
app:
  region: ap-southeast-1
  connect-timeout: 2s
  read-timeout: 5s
  retry:
    max-attempts: 3
    backoff: 200ms
  payment:
    mode: sandbox
```

`application-prod.yml` adjusts shared values when running in production:

```yaml
app:
  connect-timeout: 1s
  read-timeout: 3s

logging:
  level:
    root: INFO
```

`orders-service.yml` declares settings specific to the orders application:

```yaml
server:
  port: 8081

app:
  retry:
    max-attempts: 4
  payment:
    mode: sandbox
```

Finally, `orders-service-prod.yml` tunes settings specific to orders in production:

```yaml
app:
  retry:
    max-attempts: 2
  payment:
    mode: live
```

The expected precedence model goes from general to specific:

1. `application.yml`: shared defaults.
2. `application-prod.yml`: shared adjustments for the `prod` profile.
3. `orders-service.yml`: adjustments specific to `orders-service`.
4. `orders-service-prod.yml`: most specific adjustments for that application and profile.

In this example, the expected resulting values on the client side are:

| Property | Value | Deciding Source |
|---|---|---|
| `app.region` | `ap-southeast-1` | `application.yml` |
| `app.connect-timeout` | `1s` | `application-prod.yml` |
| `app.read-timeout` | `3s` | `application-prod.yml` |
| `app.retry.max-attempts` | `2` | `orders-service-prod.yml` |
| `app.retry.backoff` | `200ms` | `application.yml` |
| `app.payment.mode` | `live` | `orders-service-prod.yml` |
| `server.port` | `8081` | `orders-service.yml` |
| `logging.level.root` | `INFO` | `application-prod.yml` |

The key point is that configuration is merged key by key. A profile file only needs to declare values that differ from defaults; keys omitted from that file can still come from lower-precedence sources.

The order above describes the intended organization for the four file types. When a repository uses multiple profiles, multiple search paths, or composite repositories, verify the actual `PropertySource` order from the Config Server response. The list of sources in `Environment` is direct evidence of the order in which the server returns configuration; do not draw conclusions from filenames alone.

## 4. Distinguishing Property Merging from Value Overriding

Combining files does not mean Config Server concatenates YAML files verbatim into a single file. The server constructs `PropertySource` entries; Spring resolves values based on key names and source precedence.

For example, the default configuration has:

```yaml
app:
  retry:
    max-attempts: 3
    backoff: 200ms
```

The production file declares only:

```yaml
app:
  retry:
    max-attempts: 2
```

When bound into properties, `max-attempts` receives `2`, while `backoff` can still receive `200ms` from the default source because the profile does not provide that key.

With `@ConfigurationProperties`, pay attention to how the Binder handles data structures. Map properties can receive keys from multiple sources; lists are typically replaced wholesale by the higher-precedence source rather than merged element by element. For instance, if the default defines three URLs in a list and the profile declares only one URL, the application may receive a single-element list from the profile. If you want to append entries, design the configuration as a map with explicit keys or test the binding result in the Spring Boot version you use.

Do not use the same key for different meanings across files. When an override is intentional, preserve the property's semantics, data type, and units. For example, `app.read-timeout` should always represent duration, not milliseconds in one file and retry count in another.

## 5. Multiple Active Profiles

An application can activate multiple profiles, for example:

```bash
SPRING_PROFILES_ACTIVE=prod,region-apac
```

In this case, the client sends the profile list to Config Server. The repository can look up shared and application-specific files matching those requested profiles. How sources are ordered depends on profile order and how Spring Cloud Config processes the request.

Profiles can be used to separate distinct configuration dimensions:

- `prod` describes the deployment environment.
- `region-apac` describes the deployment region.
- `blue` or `green` can represent a deployment group if the release workflow needs separate settings.

However, each profile should have a clear purpose. If you create profiles for every combination of environment, region, tenant, and application version, the number of files grows rapidly and it becomes hard to tell which source overrides a key. Prefer shared configuration for identical values and create extra profiles only when they represent a configuration dimension that genuinely needs separation.

To see which profiles are actually in effect, check the `profiles` field in the Environment response. For properties overridden when multiple profiles are present, inspect the order of `propertySources` and check the final value in the client's `Environment`.

## 6. Using Profiles Safely in Spring Boot

Profiles are typically activated from the runtime environment, command-line arguments, or appropriate bootstrap configuration. For example:

```bash
java -jar orders-service.jar --spring.profiles.active=prod
```

Or by setting the environment variable `SPRING_PROFILES_ACTIVE=prod` in the deployment manifest. Profile activation must happen early enough for the client to request the right remote configuration.

Spring Boot has specific rules for properties that control profiles. Do not place `spring.profiles.active` or `spring.profiles.default` inside a configuration document that is only activated by a profile; these properties must be defined in a profile-independent source. This avoids a circular dependency where Spring must know which profiles are active before choosing profile documents.

With multi-document YAML, Spring Boot also supports the `spring.config.activate.on-profile` condition so a document applies only when a matching profile is active. This is an alternative organization style to splitting into `application-prod.yml`. Use it only when configuration blocks are small and grouping documents improves readability; for multi-application configuration repositories, separate files following naming conventions are usually easier to review and trace.

## 7. Remote Configuration and Client Local Configuration

Config Server returns remote property sources, while the client's `Environment` may also contain:

- `application.yml` and profile-specific files packaged inside the application.
- Environment variables and JVM properties.
- Command-line arguments.
- Other configuration sources supplied by the platform or application.

Consequently, there are two steps to distinguish when investigating a value:

1. **Server side:** Did Config Server locate the right application, profile, and label, and in what order did it return the property sources?
2. **Client side:** After integrating remote configuration with local sources and applying the override policy, which value is the application using?

Spring Cloud Config provides options that control whether remote configuration can be overridden by local sources, such as `spring.cloud.config.allowOverride`, `spring.cloud.config.overrideNone`, and `spring.cloud.config.overrideSystemProperties`. These options must be placed where appropriate for the Spring Cloud Config version in use; do not assume adding them to a local file always changes the policy. Define the override policy explicitly and verify actual client behavior.

If centralized configuration is mandatory, avoid using `optional:configserver:` casually. The `optional:` prefix allows the client to continue starting up when Config Server is unreachable; this can cause the application to run with stale or incomplete local configuration. For services that require remote configuration to operate safely, let connection failures surface at startup.

## 8. Inspecting Source Order and Actual Values

With Config Server running on port `8888`, you can inspect the Environment response using:

```bash
curl http://localhost:8888/orders-service/prod/main
```

Inspect these fields:

| Field | Question to Answer |
|---|---|
| `name` | Is the server returning configuration for the right application? |
| `profiles` | Do the requested profiles match the target environment? |
| `label` | Is the server reading the right branch, tag, or commit? |
| `version` | Can the configuration be traced back to the exact source version? |
| `propertySources` | Which files were found, and in what order? |

If `app.retry.max-attempts` has an unexpected value, search for this key in each entry of `propertySources`, note the filename containing it, and check which source has the highest precedence. Then inspect the client to determine whether an environment variable, JVM property, or command-line argument is overriding it.

Common situations:

| Symptom | What to Check |
|---|---|
| Production values not received | The `prod` profile is not active or the client sent a different profile. |
| Shared value wins over specific value | The specific file was not found, the application name is wrong, or source ordering differs from expectations. |
| A property remains default even though the profile is active | The profile file does not declare the right key or the YAML hierarchy is incorrect. |
| Configuration list loses elements | The Binder replaces the list with the list from a higher-precedence source. |
| Server returns the right value but client uses a different one | A local source or client-side override policy is taking effect. |
| Recently changed configuration has not taken effect | The client has not re-fetched configuration or has not received a refresh event. |

## 9. Governing Profile-Based Changes

A production configuration change can affect multiple applications at once if the property resides in `application-prod.yml`. Therefore, changes to shared files must be reviewed with a broader impact scope than changes to a single service's file.

Apply the following principles:

- Changes to shared default values must be checked across applications inheriting those values.
- Changes to shared profile files must evaluate all services running with the corresponding profile.
- Changes to application-specific files can focus on the relevant application, though dependent components still need verification.
- Record the deployed label and commit so configuration can be traced or rolled back to a known version.
- Do not store plaintext secrets in default or profile files; retrieve them from a secret manager or the platform's secret management mechanism.
- After updating Git, execute the appropriate refresh workflow. A new commit does not automatically update running beans across every client.

If using Spring Cloud Bus, a refresh event can be distributed to multiple instances. Beans that need to receive new values must support refresh through an appropriate mechanism, such as `@RefreshScope`. Management endpoints and event transport channels must be protected with authentication, authorization, and network access restrictions.

## 10. Summary

- Default configuration provides baseline values; profile configuration adjusts keys that must change per environment.
- The four primary file patterns are `application.yml`, `application-{profile}.yml`, `{application}.yml`, and `{application}-{profile}.yml`.
- Application identifies the service, profile identifies the environment or configuration group, and label identifies the version of the configuration repository.
- Sources are combined key by key; keys that are not overridden can continue taking values from default sources.
- Do not guess precedence order in complex repositories; inspect `propertySources` from Config Server and `Environment` on the client.
- Multiple profiles, list binding, and local sources can cause results to differ from expectations; verify active profiles and post-binding values.
- Review changes according to their blast radius, protect secrets, and perform refreshes so configuration is distributed consistently.

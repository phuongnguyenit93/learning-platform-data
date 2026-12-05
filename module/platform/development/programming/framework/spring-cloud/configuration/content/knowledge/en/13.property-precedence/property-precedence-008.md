# Key Collisions Across Multiple Repositories and Configuration Systems

## 1. Why Can the Same Key Have Multiple Values?

In a system using Spring Cloud Config, a single property can be declared in many places: a shared configuration file, an application-specific file, a profile-specific file, multiple Git repositories, Vault or another backend, local Spring Boot files, environment variables, and command-line arguments.

For example, the key `payment.timeout` might appear in:

- `application.yml` in a shared repository.
- `payment-service-prod.yml` in the Payments team's repository.
- Another Git repository combined via composite configuration.
- Vault storing sensitive operational configuration.
- `application-prod.yml` packaged inside the application.
- The `PAYMENT_TIMEOUT` environment variable provided by the deployment platform.

Spring does not merge duplicate-key values into multiple simultaneous values. When constructing the `Environment`, property sources are ordered by precedence. The higher-precedence source supplies the value used when the application reads that key.

The critical point is that there are multiple independent precedence layers. File ordering inside a single Git repository, repository ordering inside a composite Config Server, Config Data import ordering, and Spring Boot's property source ordering are distinct rules. Locate the exact layer where the conflict occurs before applying a fix.

## 2. Map of Precedence Layers

When a client receives configuration from multiple sources, you can analyze it across the following layers:

| Layer | Question to Answer | Rule to Check |
|---|---|---|
| Files within one repository | Does the shared file or the application/profile file take precedence? | File and profile lookup rules of `EnvironmentRepository`. |
| Multiple repositories on Config Server | Which Git/Vault/SVN source takes precedence? | Composite order or the `order` property. |
| Multiple configuration names | In what order are configuration sets requested via `spring.cloud.config.name`? | Names appearing later can override earlier names. |
| Multiple Config Data imports on client | Which import has higher precedence? | Locations are processed in declaration order; later imports have higher precedence. |
| Spring Boot Environment | How do remote, local files, environment variables, and CLI compete? | Spring Boot property source order and the Config Client integration mode. |
| Legacy bootstrap override policy | Is the client allowed to override remote properties? | `allow-override`, `override-none`, and `override-system-properties` set in the remote source. |

There is no universal rule such as "Git always wins" or "environment variables always win" that applies identically to every architecture. First determine whether the application uses modern Config Data import or the legacy bootstrap context, whether Config Server uses a composite or single backend, and whether any override policies are enabled.

## 3. Key Collisions Among Files Within the Same Repository

With Git, native, or SVN `EnvironmentRepository`, Config Server reads shared files and application-named files. Application-specific files can override shared files; profile-specific files have higher precedence than default files.

For example, the client requests:

```yaml
spring:
  application:
    name: order-service
  profiles:
    active: dev,mysql
```

Within a single search location, the file order from highest to lowest precedence under `EnvironmentRepository` rules is:

| Priority | File | Scope |
|---:|---|---|
| 1 | `order-service-mysql.yml` | Specific to order-service, `mysql` profile. |
| 2 | `application-mysql.yml` | Shared, `mysql` profile. |
| 3 | `order-service-dev.yml` | Specific to order-service, `dev` profile. |
| 4 | `application-dev.yml` | Shared, `dev` profile. |
| 5 | `order-service.yml` | Default specific to order-service. |
| 6 | `application.yml` | Shared default. |

If `payment.timeout` appears in `application.yml` with value `5s`, in `order-service.yml` with value `8s`, and in `order-service-dev.yml` with value `12s`, then `order-service` with profile `dev` receives `12s` from the higher-precedence property source.

When multiple profiles are active, a profile listed later can override a profile listed earlier. In the `dev,mysql` example, `mysql` configuration has higher precedence than `dev` for the same key. Confirm the actual profile list sent by the client; additional profiles may be activated from configuration or the deployment environment.

## 4. Key Collisions Among Multiple Repositories in a Composite

A composite environment repository lets Config Server merge multiple backends into a single `Environment`. The order of entries in `spring.cloud.config.server.composite` determines precedence: a repository declared earlier has higher precedence than one declared later.

Example:

```yaml
spring:
  profiles:
    active: composite
  cloud:
    config:
      server:
        composite:
          - type: git
            uri: ${ORDERS_CONFIG_URI}
          - type: git
            uri: ${PLATFORM_CONFIG_URI}
          - type: vault
            host: ${VAULT_HOST}
            port: 8200
            scheme: https
            backend: secret
```

With the list above, the Orders repository is prioritized ahead of Platform, followed by Vault. If the same key exists in multiple sources, the earlier source supplies the higher-precedence value.

Suppose:

| Repository | `orders.payment-timeout` |
|---|---:|
| Orders Git | `7s` |
| Platform Git | `10s` |
| Vault | `15s` |

The composite result prioritizes `7s` from Orders Git. If platform values should take higher precedence, you must deliberately change the list order.

For backends activated by separate profiles instead of the `composite` profile, you can use the `order` property. Smaller numeric values have higher precedence. For example, `vault.order: 1` and `git.order: 2` give Vault higher precedence than Git.

Composite is not a mechanism for picking one repository per application. It queries multiple sources for the same request. If each application only needs its own dedicated repository, pattern-based Git `repos` is usually more appropriate than composite.

## 5. Key Collisions Among Shared Configuration Names

A Config Client can request multiple configuration sets using `spring.cloud.config.name`, which is a comma-separated list of names. This is useful when several services share configuration for a component such as Cassandra, Redis, or JPA.

Example:

```yaml
spring:
  application:
    name: order-service
  cloud:
    config:
      name: ${spring.application.name},database,platform
```

If the client requests `order-service,database,platform`, Config Server can return files for each name and profile. A name appearing later can override same-key values from a name appearing earlier.

An example property source order could be:

1. `application.properties`
2. `application-prod.properties`
3. `order-service.properties`
4. `order-service-prod.properties`
5. `database.properties`
6. `database-prod.properties`
7. `platform.properties`
8. `platform-prod.properties`

Because `platform` appears later, it can override keys declared in `order-service` or `database`. Only add a configuration name when the application genuinely needs that value set; long lists increase conflict risk and make tracing harder.

## 6. Key Collisions Among Multiple Client Config Data Imports

In modern Spring Boot, Config Client uses `spring.config.import`. You can declare multiple locations, such as a primary Config Server and a supported supplementary configuration source.

Example illustrating two Config Server imports:

```yaml
spring:
  config:
    import:
      - "configserver:https://config-base.internal"
      - "configserver:https://config-team.internal"
```

Locations are processed in declaration order; a later import has higher precedence than an earlier import when both supply the same key. In the example above, values from `config-team.internal` can override matching keys from `config-base.internal`.

An import is processed as supplementary configuration data and can take higher precedence than the document that declared the import. Profile-specific documents and other locations also participate under Spring Boot's Config Data rules. Therefore, do not rely only on YAML line order; inspect the complete `Environment` after the application starts.

Distinguish multiple imports from multiple fallback URLs in `spring.cloud.config.uri`:

| Declaration | Purpose | Behavior |
|---|---|---|
| Multiple locations in `spring.config.import` | Load multiple configuration sources | Imports are processed in order; later imports can override earlier ones. |
| List of URLs in `spring.cloud.config.uri` | Increase Config Server availability | Client tries URLs using a failover strategy; not a mechanism for merging all servers into one config set. |

If the goal is high availability, configure multiple server addresses for failover. If the goal is merging multiple property source sets, design a server-side composite or multiple Config Data imports with an explicit order.

## 7. Property Source Order in Spring Boot

After Config Client loads remote data, the final value still depends on other Spring Boot property sources. In modern Spring Boot, higher-precedence sources can override lower-precedence configuration sources.

Common sources, from lowest to highest in the standard order:

| Source | Example | Notes |
|---|---|---|
| Default properties | `SpringApplication.setDefaultProperties` | Low-precedence fallback values. |
| `@PropertySource` | Annotation on Java configuration | Added on context refresh; some startup properties are read earlier. |
| Config Data | `application.yml`, profile-specific files, and imports | Includes configuration loaded via Config Data. |
| OS environment variables | `PAYMENT_TIMEOUT=20s` | Can override Config Data under Spring Boot's order. |
| Java system properties | `-Dpayment.timeout=25s` | Higher precedence than environment variables in standard order. |
| `SPRING_APPLICATION_JSON` | JSON passed via env/system property | Provides multiple keys in a single source. |
| Command-line arguments | `--payment.timeout=30s` | Typically very high precedence. |
| Test property sources | `@TestPropertySource`, `@DynamicPropertySource` | Can override during test execution. |

This table describes Spring Boot's standard property source order; Spring Cloud integrations, legacy bootstrap, and import configurations can alter where or how remote sources participate. Identify the exact version and configuration loading mode in use before concluding which source will win.

## 8. Remote Property Override Permissions in Legacy Bootstrap

For a Config Client using the legacy bootstrap context, remote property sources have higher precedence than local property sources by default and cannot be overridden locally. If the client should be allowed to override a portion of remote configuration, the remote property source must grant permission.

Place in the repository or remote source distributed by Config Server:

```yaml
spring:
  cloud:
    config:
      allow-override: true
      override-none: false
      override-system-properties: false
```

Meaning of the three properties:

- `spring.cloud.config.allow-override`: the remote source permits the client to apply override policies.
- `spring.cloud.config.override-none`: when `true`, the remote source is placed at lowest precedence; all local sources can override.
- `spring.cloud.config.override-system-properties`: when `false`, system properties, environment variables, and command-line arguments are allowed to override remote, while local config files are not.

Behavior table when `allow-override=true`:

| `override-none` | `override-system-properties` | Result |
|---|---|---|
| `true` | Any | All local property sources can override remote, including local files, env, system properties, and CLI. |
| `false` | `true` | Remote ranks above local config files; env, system properties, and CLI can override remote. |
| `false` | `false` | Env, system properties, and CLI can override remote; local config files cannot. |

These properties must be placed in the remote property source. Putting `spring.cloud.config.allow-override=true` in a client's local file does not grant permission to override remote. This mechanism belongs to the legacy bootstrap model; do not assume the same interpretation applies automatically to modern Config Data imports.

## 9. Config Server overrides Is a Separate Source

Config Server lets operators declare shared values via `spring.cloud.config.server.overrides`:

```yaml
spring:
  cloud:
    config:
      server:
        overrides:
          platform.support-url: https://support.example.internal
          platform.region-default: ap-southeast-1
```

These values are injected into the configuration Config Server delivers to clients. They are useful for defaults or platform metadata needed by every application.

However, this is not a security enforcement mechanism. A configuration system cannot force an application to use a value in every possible way; an application can still have its own configuration sources or code logic that alter behavior. Do not use `server.overrides` to replace authorization, security policies, or application-level validation.

If the same key appears in `server.overrides` and a repository, verify the actual property source position returned by your Config Server version. Do not assume the name `overrides` guarantees top precedence across every client type and bootstrap mode.

## 10. Example Tracing an Overridden Key

Suppose `order-service` runs with profile `prod` and key `payment.timeout` has these values:

| Source | Value | Layer |
|---|---:|---|
| `application.yml` in shared Git | `5s` | Shared file in repository. |
| `order-service-prod.yml` in orders Git | `8s` | Application/profile-specific file. |
| Second repository in composite | `10s` | Lower-precedence repository in composite. |
| Local `application-prod.yml` | `12s` | Local Config Data. |
| Environment variable `PAYMENT_TIMEOUT` | `15s` | OS environment. |
| CLI `--payment.timeout=20s` | `20s` | Command line. |

Do not average values or guess whichever looks "most reasonable." Trace systematically:

1. Which application/profile/label did Config Server receive?
2. Which files were read in each repository?
3. Which repository has higher precedence in the composite?
4. In what order were Config Data imports processed?
5. Does the application use Config Data import or legacy bootstrap?
6. Does the remote source allow local overrides if using legacy bootstrap?
7. Are environment variables, system properties, JSON properties, or CLI arguments overriding it?
8. What final value did the bound bean receive?

After inspecting, remove unnecessary duplicate declarations or establish explicit ownership rules. Do not resolve conflicts by adding a sixth declaration somewhere else.

## 11. Diagnostic Tools and Workflow

### Checking the Config Server Response

Call the endpoint by application/profile/label:

```text
GET /order-service/prod/release-2026-11
```

Inspect the property source list and their order. This endpoint shows whether the conflict already occurs at the server layer.

### Checking the Client Environment

In a secured development environment, you can use Actuator `env` or `configprops` to inspect property sources and bound values. Only expose these endpoints with authentication, authorization, and sensitive-data filtering. Never place tokens, passwords, or secret values into logs or tickets.

### Using Placeholders to Trace Source Relationships

For keys with defaults, you can use placeholders to express relationships:

```yaml
payment:
  connect-timeout: 3s
  response-timeout: ${payment.connect-timeout}
```

A placeholder simply references the final value found by the resolver in `Environment`; it does not resolve ownership conflicts. Avoid creating circular references between keys or across configuration systems.

### Investigation Workflow

1. Record the key, expected value, actual value, and running environment.
2. Identify the client's application, profile, label, and configuration revision.
3. Inspect each property source in the Config Server response.
4. Check composite ordering or backend `order`.
5. Check the `spring.cloud.config.name` list and matching files/profiles.
6. Check `spring.config.import`, locations, and import order.
7. Check env, JVM properties, `SPRING_APPLICATION_JSON`, and CLI.
8. For legacy bootstrap, verify the three override properties in the remote source.
9. Verify the final value bound into the bean and add tests for the intended rule.

## 12. Design Principles to Prevent Collisions

- Every key should have one documented primary owner, such as `payment.timeout` owned by the Payments team.
- Use shared repositories for genuinely shared values; keep business-specific settings out of global sources.
- Use composite when merging sources is needed; use application-based routing when each client should read only a dedicated repository.
- Define precedence intentionally and document it in operational runbooks.
- Avoid re-declaring the same key in multiple places without a clear override reason.
- Separate secrets from regular Git files and scope secret backend access by client identity.
- Use fixed labels or commit SHAs for reproducible releases.
- Validate configuration changes via pull requests, schema validation, and tests for critical keys.
- Log application/profile/label/revision, never secret values.
- Maintain startup or integration tests asserting final values for keys affecting security, payments, connectivity, and resource limits.

## 13. Hands-On Lab

### Step 1: Create a collision within a single repository

Set `payment.timeout` in `application.yml`, `order-service.yml`, and `order-service-prod.yml`. Call the endpoint with application `order-service` and profile `prod`.

**Expected outcome:** identify which file has the highest precedence within the same repository.

### Step 2: Create a collision between two composite repositories

Put the same key in two Git repositories, declare them in composite order, and call the endpoint. Swap the order of the two entries and compare responses.

**Expected outcome:** demonstrate that the repository declared earlier has higher precedence.

### Step 3: Create a collision across Config Data imports

Declare two imports in `spring.config.import`, each defining the same key with a different value. Reverse the import order and observe the final value.

**Expected outcome:** understand that a later import has higher precedence than an earlier import.

### Step 4: Test environment variables and command line

Keep remote configuration unchanged, set `PAYMENT_TIMEOUT`, and run the application with `--payment.timeout=20s`. Check the final value and the property source producing it.

**Expected outcome:** understand the impact of sources outside Config Data under Spring Boot's ordering.

### Step 5: Test bootstrap override policy

If the project uses legacy bootstrap, set `allow-override=true` in the remote source and test each combination of `override-none`/`override-system-properties`. Do not apply this test to Config Data import without verifying the exact version and mechanism.

**Expected outcome:** explain why override permissions must be granted by the remote source.

### Step 6: Write key ownership rules

Choose three critical keys, define the owner, primary source, allowed override sources, and verification method. Add a test asserting the final value.

**Expected outcome:** prevent recurring configuration conflicts during the release process.

## 14. Self-Check

1. Why can a single key appear across multiple repositories and property sources?
2. Within one Git repository, how are application/profile files prioritized?
3. In a composite, does the repository declared earlier or later have higher precedence?
4. When using multiple separate backend profiles, how is the `order` property interpreted?
5. How do names in `spring.cloud.config.name` affect key collisions?
6. How do multiple Config Data imports differ from multiple fallback Config Server URLs?
7. Which sources in Spring Boot can override Config Data?
8. Why must `spring.cloud.config.allow-override` be placed in the remote source under legacy bootstrap?
9. How do `override-none` and `override-system-properties` differ?
10. Why cannot `server.overrides` replace security mechanisms?
11. How do you trace which property source produced a key's final value?

Upon completing the lab, learners can trace conflicts from configuration files through repositories, Config Server, Config Data imports, and the Spring `Environment`; identify the exact winning source; and design verifiable ownership/override rules.

## References

- [Spring Cloud Config Client](https://docs.spring.io/spring-cloud-config/reference/client.html): multiple configuration names, Config Data imports, multiple URLs, and property source ordering.
- [Spring Cloud Config – Composite Environment Repositories](https://docs.spring.io/spring-cloud-config/reference/server/environment-repository/composite-repositories.html): repository order and the `order` property.
- [Spring Cloud Context – Overriding Remote Properties](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/application-context-services.html#overriding-the-values-of-remote-properties): `allow-override`, `override-none`, and `override-system-properties` in bootstrap.
- [Spring Boot – Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): property source ordering, profile-specific files, and Config Data imports.

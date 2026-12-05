# Explicit Context Selection and Property Source Ordering

Spring Cloud Zookeeper Config loads data from ZooKeeper into the Spring `Environment` as multiple `PropertySource` instances. Each context is a configuration region in ZooKeeper's hierarchical namespace. An application can use contexts automatically computed from its application name and profiles, or explicitly declare the list of contexts to read in `spring.config.import`.

Choosing the right contexts determines whether an application receives shared configuration or dedicated configuration. When multiple contexts declare the same property, the `PropertySource` order decides which value wins. Therefore, it is essential to understand how default contexts are generated, how to specify explicit contexts, and how precedence rules work before organizing data for multiple Spring Boot applications.

## 1. ZooKeeper Contexts and Spring PropertySources

ZooKeeper provides a hierarchical namespace for storing data. Spring Cloud Zookeeper Config reads configuration nodes under a default root of `/config` and creates multiple `PropertySource` entries based on the application name and active profiles.

Example of an application with:

```yaml
spring:
  application:
    name: billing-api
  profiles:
    active: prod
```

With the default root `config`, default context `application`, and default profile separator comma, contexts are created in this order:

```text
config/billing-api,prod
config/billing-api
config/application,prod
config/application
```

Meaning:

- `config/billing-api,prod`: configuration specific to `billing-api` under the `prod` profile.
- `config/billing-api`: configuration specific to `billing-api`, profile-independent.
- `config/application,prod`: shared configuration for the `prod` profile.
- `config/application`: shared configuration across applications.

Spring Cloud Zookeeper places the most specific source at the front of the list and the least specific source at the end. Therefore, a property in `config/billing-api,prod` can override the same property in the other three contexts. Keys not declared in a higher-precedence context can still be resolved from lower-precedence sources.

## 2. Properties for Automatic Context Generation

Spring Cloud Zookeeper Config uses several properties to build context paths:

| Property | Default | Role |
| --- | --- | --- |
| `spring.cloud.zookeeper.config.root` | `config` | Base namespace containing configuration |
| `spring.cloud.zookeeper.config.name` | Value of `spring.application.name` | Application name used to look up the dedicated context |
| `spring.cloud.zookeeper.config.default-context` | `application` | Shared context for applications |
| `spring.cloud.zookeeper.config.profile-separator` | `,` | Character joining context name and profile |
| `spring.cloud.zookeeper.config.enabled` | `true` | Enables or disables Zookeeper Config |

Example of changing the root and shared context:

```yaml
spring:
  application:
    name: billing-api
  profiles:
    active: prod
  cloud:
    zookeeper:
      config:
        enabled: true
        root: platform/config
        name: billing-api
        default-context: shared
        profile-separator: '::'
```

With this configuration, the four corresponding contexts are:

```text
platform/config/billing-api::prod
platform/config/billing-api
platform/config/shared::prod
platform/config/shared
```

`name` can be used to choose a context name different from `spring.application.name`. This is helpful when a service name in the deployment platform differs from the standardized configuration region name. However, if no custom mapping is needed, keeping both names consistent makes tracing easier.

## 3. Precedence Order Across Contexts

For one application and one profile, the default order runs from most specific to shared:

1. Application + profile.
2. Application without profile.
3. Default context + profile.
4. Default context without profile.

For example, `billing-api` running `prod` has the following nodes:

```text
/platform/config/billing-api::prod/acme.billing.connect-timeout = 5s
/platform/config/billing-api/acme.billing.connect-timeout = 3s
/platform/config/shared::prod/acme.billing.connect-timeout = 4s
/platform/config/shared/acme.billing.connect-timeout = 2s
```

The selected value for `acme.billing.connect-timeout` is `5s`, because the `billing-api::prod` property source sits at the front of the list. If that key is absent from the first context, Spring continues searching subsequent contexts.

Another example shows how distinct keys are merged:

```text
platform/config/shared/
  logging.level.root = INFO
  acme.http.read-timeout = 10s

platform/config/shared::prod/
  acme.http.read-timeout = 20s

platform/config/billing-api/
  acme.billing.retry.max-attempts = 3

platform/config/billing-api::prod/
  acme.http.connect-timeout = 5s
```

Expected results for `billing-api`/`prod`:

| Property | Value | Source |
| --- | --- | --- |
| `logging.level.root` | `INFO` | `shared` |
| `acme.http.read-timeout` | `20s` | `shared::prod` |
| `acme.billing.retry.max-attempts` | `3` | `billing-api` |
| `acme.http.connect-timeout` | `5s` | `billing-api::prod` |

This order mirrors how Spring Cloud Config layers configuration. A more specific source only overrides overlapping keys; it does not remove keys that exist only in shared sources.

## 4. Specifying Explicit Contexts with Config Data Import

Since Spring Boot 2.4, Spring Cloud Zookeeper supports Config Data import via `spring.config.import`. This is the modern default way to connect Zookeeper Config; `bootstrap.yml` is not needed solely to import configuration through this mechanism.

Example declaring two explicit contexts:

```properties
spring.config.import=optional:zookeeper:zk.internal:2181/contextone;/context/two
```

The location above instructs Spring Cloud Zookeeper to read only two contexts:

```text
/contextone
/context/two
```

When declaring contexts directly, the application uses those exact specified paths instead of the four automatic contexts derived from application name, default context, and profiles. This is useful when configuration is already organized by domain or when an application needs data from specifically named regions.

The equivalent can be written in YAML:

```yaml
spring:
  config:
    import: 'optional:zookeeper:zk.internal:2181/contextone;/context/two'
```

If you want to use the default connection string, you can write:

```yaml
spring:
  config:
    import: 'optional:zookeeper:'
```

The location will connect to `localhost:2181`. You can specify the address via `spring.cloud.zookeeper.connect-string`; if a connection string is written directly in the import location, the value in the location takes higher precedence than the `connect-string` property.

`optional:` allows the application to continue if it cannot connect to ZooKeeper for this import source. Omit that prefix to make the ZooKeeper connection mandatory so startup fails when configuration cannot be loaded. Choose optional only when local fallbacks are safe and essential properties have been verified.

## 5. When to Use Automatic Contexts

Use automatic contexts when organizing configuration according to a uniform convention:

```text
<root>/<application><separator><profile>
<root>/<application>
<root>/<default-context><separator><profile>
<root>/<default-context>
```

Example with `root=config`, `application=billing-api`, `default-context=application`, `profile=prod`, and separator `,`:

```text
config/billing-api,prod
config/billing-api
config/application,prod
config/application
```

Advantages:

- Applications share a consistent path convention.
- Shared configuration is easy to manage in the default context.
- Service-specific configuration is isolated by application name.
- Profile-specific contexts support per-environment differences.
- Less need to declare custom path lists in every application.

Automatic contexts work well when multiple applications share the same root, naming convention, and configuration layering model. Operations teams can predict paths from the application name and profile.

## 6. When to Use Explicit Contexts

Use explicit contexts when an application needs to read a fixed set of paths or paths that do not follow the automatic application/profile convention.

For example, an aggregator application that needs shared configuration from `platform/shared`, connection details from `teams/billing/database`, and payment integration settings from `integrations/payment`:

```yaml
spring:
  config:
    import: 'optional:zookeeper:zk.internal:2181/platform/shared;/teams/billing/database;/integrations/payment'
```

Benefits:

- Data paths are explicitly visible in deployment configuration.
- A context can be shared among applications with different naming structures.
- Configuration can be separated by owning team or integration.
- Does not rely solely on `spring.application.name`.

In return, each application must maintain its own context list. When adding paths or changing the namespace structure, you must update the import location, ACLs, and re-test all affected clients.

Do not assume explicit contexts automatically append the default application/profile contexts. The Spring Cloud Zookeeper documentation describes explicit locations as loading only the listed contexts. If shared or profile-specific data is needed, list those paths explicitly or choose automatic context generation.

## 7. Source Ordering with Multiple Explicit Contexts

Each specified context forms a configuration source in `Environment`. If two contexts contain the same property, the actual `PropertySource` order determines which value wins. Do not rely solely on string position inside `spring.config.import` to draw conclusions without verifying the behavior of your running version.

For example, two contexts both have the key `acme.billing.region`:

```text
/platform/shared/acme.billing.region = global
/teams/billing/acme.billing.region = apac
```

If an application imports both, inspect `Environment` to confirm which source receives higher precedence. If two values have different meanings and must coexist, give them distinct property names or separate them by business-domain prefix:

```text
platform.region
billing.region
```

If overriding is intentional, document the authoritative source convention, expected order, and write a test verifying the final value. This prevents import reordering or dependency upgrades from causing unexpected results.

## 8. Multiple Active Profiles

An application can enable one or more profiles:

```yaml
spring:
  profiles:
    active: prod,cloud
```

With automatic contexts, Spring Cloud Zookeeper creates profile-specific sources based on the application name, default context, and `profile-separator`. With the default profile separator, profile-specific paths are named using the context name and profile. When multiple profiles declare the same key, the order in which sources are loaded affects the final value.

Do not assume profile order in YAML replaces checking `PropertySource` order. Inspect the actual source list on the client, especially when configuration includes `prod`, `cloud`, and additional profiles.

With explicit contexts, the listed paths are the requested sources. If you want to separate contexts by profile, declare the corresponding profile-specific paths instead of expecting the library to automatically append profile suffixes to every explicit path.

## 9. Organizing Keys Within Each Context

A ZooKeeper context is a namespace region containing key/value nodes. Example:

```text
/config/application/
  logging.level.root = INFO
  acme.http.connect-timeout = 2s

/config/billing-api/
  acme.billing.retry.max-attempts = 3
  acme.billing.currency = VND

/config/billing-api,prod/
  acme.http.connect-timeout = 5s
```

Use domain-namespaced key names, such as `acme.billing.*`, `acme.http.*`, or `logging.*`. This naming reduces collisions when multiple contexts are merged into the same Spring `Environment`.

Avoid storing overly generic keys like `url`, `username`, or `timeout` across multiple contexts unless the application has a strict convention. If values represent two different systems, use distinct names such as `billing.datasource.url` and `payment.gateway.url`.

## 10. Distinguishing Context Path from Profile and Root

Three concepts are often confused:

| Component | Example | Role |
| --- | --- | --- |
| Root | `configuration` | Base namespace containing configuration data |
| Context | `billing-api` or `shared` | Group of keys read as one property source |
| Profile suffix | `,prod` or `::prod` | Distinguishes configuration by profile |

Example:

```yaml
spring:
  cloud:
    zookeeper:
      config:
        root: configuration
        default-context: shared
        profile-separator: '::'
```

For application `billing-api` and profile `prod`, automatic contexts use root `configuration`, application context `billing-api`, default context `shared`, and suffix `::prod`.

Changing `root` does not automatically move data. Changing `default-context` does not change `spring.application.name`. Changing `profile-separator` does not change profile names. When modifying any of these three values, applications will look up different paths and require corresponding data in the new namespace.

## 11. Verifying Property Sources and Final Values

After starting the client, verify two things: that the expected contexts were read and that the final value of each key matches expectations.

Procedure:

1. Verify `spring.application.name`, active profiles, and `root`/`default-context`/`profile-separator` settings.
2. Use the ZooKeeper CLI or admin tools to confirm the expected paths exist.
3. Invoke Config Data import or start the client with the proper connection string.
4. Check startup logs to identify which contexts were read and whether access errors occurred.
5. Inspect `Environment` and property source order; query sensitive values only in protected environments.
6. Compare values bound into `@ConfigurationProperties` against expected values.

Example configuration bean:

```java
@ConfigurationProperties(prefix = "acme.billing")
@Validated
public record BillingProperties(
        @NotBlank String currency,
        @Min(1) int retryMaxAttempts) {
}
```

Register with `@ConfigurationPropertiesScan` or `@EnableConfigurationProperties`. Use validation for required keys so the application fails clearly if a context does not exist or a key is missing.

If Actuator `env` or `configprops` is needed for troubleshooting, expose them only on management networks with appropriate masking enabled. Never log the full `Environment` or secret values.

## 12. ACLs and Context-Level Read Permissions

A context path is not a security mechanism. ZooKeeper ACLs determine which identities have permission to read or write nodes. When selecting explicit contexts, grant matching permissions for each path:

- Runtime clients only have read access to the contexts they need.
- Deployment pipelines have write access only to their assigned namespaces.
- Operations teams have administrative permissions by role.
- Never grant admin access across the entire ZooKeeper namespace to an application service account.

Spring Cloud Zookeeper supports supplying ACL authentication credentials through `CuratorFramework`, such as configuring `addAuthInfo` in bootstrap configuration for the legacy model. With Config Data and current versions, configure Curator/ZooKeeper authentication in the manner supported by your release train. Use TLS when connecting to ZooKeeper if infrastructure supports it, manage credentials outside Git, and audit read/write operations.

When changing a context path, update ACLs before or at the same time as switching clients. If the new path lacks read permission, the application may fail even when the data was created properly.

## 13. Common Errors

| Symptom | Causes to Check |
| --- | --- |
| Configuration not found | Wrong root, application name, default context, or explicit context path |
| Only shared config loaded, service config missing | `spring.cloud.zookeeper.config.name` mismatches context name or wrong profile |
| Shared value overrides application value | Property source order differs from expected or specific context not loaded |
| Profile-specific key does not appear | Wrong active profile or profile separator mismatches written path |
| Explicit import still reads default contexts | Import location lacks intended explicit paths or another import is present |
| Application cannot connect to ZooKeeper | Connection string, DNS, port, TLS, or network policy |
| Denied reading path | ZooKeeper ACL lacks permission for client identity |
| `Environment` value is right but bean is wrong | Binding, type conversion, validation, or another configuration source overrides it |

Check in order: ZooKeeper connectivity, root, context name, profile separator, actual path, ACLs, property source list, and finally bean binding. Do not change multiple properties simultaneously, as that makes root-cause identification difficult.

## 14. Workflow for Migrating from Automatic to Explicit Contexts

When changing naming conventions or switching to explicit paths:

1. Record the four contexts currently computed from application and profile.
2. List keys and values in each context; identify overlapping keys.
3. Design new paths by application group, environment, or ownership.
4. Create the new paths and copy reviewed data.
5. Grant ACLs for clients and pipelines on the new paths.
6. Update `spring.config.import` in a pilot client to read only explicit contexts.
7. Compare property source order and bound values against the previous results.
8. Roll out across client groups, monitoring for missing keys and access errors.
9. Remove old contexts only after confirming no clients still use them.

During the transition, avoid leaving differing values for the same key in both old and new paths without clearly defining which source is authoritative. Record context paths in deployment configuration for traceability and rollback.

## 15. Context Selection Checklist

- [ ] Verified `spring.application.name` or `spring.cloud.zookeeper.config.name`.
- [ ] Selected a root namespace aligned with organizational conventions.
- [ ] Selected a default context for shared configuration.
- [ ] Selected a profile separator and aligned it with node naming.
- [ ] Listed the four automatic contexts in exact precedence order.
- [ ] Determined whether the application fits the automatic naming convention.
- [ ] If using explicit import, listed all required paths completely.
- [ ] Verified explicit contexts replace automatic contexts as intended.
- [ ] Checked property source order when multiple contexts share a key.
- [ ] Verified active profiles and final values in `Environment`.
- [ ] Granted read-only ACLs on exact paths for runtime clients.
- [ ] Tested missing paths, connection errors, and denied ACL cases.

## 16. References

- [Spring Cloud Zookeeper — Distributed Configuration](https://docs.spring.io/spring-cloud-zookeeper/reference/config.html): ordering of the four automatic contexts, explicit contexts via `spring.config.import`, root, default context, and profile separator.
- [Spring Cloud Zookeeper — Reference](https://docs.spring.io/spring-cloud-zookeeper/reference/): dependencies, connection configuration, and ZooKeeper integration features.
- [Apache ZooKeeper — Programmer's Guide](https://zookeeper.apache.org/doc/current/zookeeperProgrammers.html): hierarchical namespaces, znodes, and the ACL model.

Automatic contexts fit well when applications follow a common root/application/profile convention; explicit contexts fit when each application needs to read a specific set of paths. In both cases, the most specific source must take higher precedence, overlapping keys must have clear ownership rules, and ACLs must restrict read access to the right namespaces. By directly verifying property sources and bound values, teams can control how shared and dedicated configurations merge in the Spring `Environment`.

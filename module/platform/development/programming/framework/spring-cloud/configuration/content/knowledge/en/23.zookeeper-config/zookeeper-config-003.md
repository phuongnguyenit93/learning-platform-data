# root, default-context, and profile-separator

Spring Cloud Zookeeper Config enables a Spring Boot application to fetch configuration directly from Apache ZooKeeper. Instead of calling Spring Cloud Config Server, the application connects to ZooKeeper and loads values from matching contexts into the Spring Environment. Three properties—`root`, `default-context`, and `profile-separator`—govern how the application locates the right configuration region based on its application name and active profiles.

Together, these three properties form the path naming convention in the ZooKeeper namespace:

- `root` defines the base directory containing configuration.
- `default-context` defines the shared context for all applications.
- `profile-separator` defines the delimiter joining a context name and a profile.

Once this convention is standardized, teams can separate shared configuration, per-service configuration, and per-environment configuration without changing application source code. This article explains how paths are constructed, the precedence order among contexts, how to write key-value pairs into ZooKeeper, and how to verify that an application reads the intended namespace.

## 1. Where Does Spring Cloud Zookeeper Config Fit in the Architecture?

Spring Cloud Zookeeper Config is an option for storing and distributing configuration directly to Spring Boot. It is an alternative to the Spring Cloud Config Server and Config Client model in systems that want to use ZooKeeper as the configuration source.

This distinction should be clear: `spring.cloud.zookeeper.config.root`, `default-context`, and `profile-separator` belong to Spring Cloud Zookeeper Config. They are not Git backend configuration properties of Spring Cloud Config Server.

Configuration loading flow:

~~~mermaid
flowchart LR
    Z[ZooKeeper ensemble] -->|Reads contexts| L[Spring Cloud Zookeeper Config]
    A[application name] --> L
    P[active profiles] --> L
    C[root / default-context / profile-separator] --> L
    L --> E[Spring Environment]
    E --> B[ConfigurationProperties / beans]
~~~

The application uses the `spring-cloud-starter-zookeeper-config` starter. Spring Cloud Zookeeper creates `PropertySource` instances based on the application name and profiles, then adds them to the Spring Environment. Application beans read values via `@ConfigurationProperties`, `@Value`, or `Environment` just like other Spring configuration sources.

## 2. The Three Properties and Default Values

These properties live under the `spring.cloud.zookeeper.config` prefix:

| Property | Default | Role |
| --- | --- | --- |
| `root` | `config` | Root namespace containing all configuration contexts |
| `default-context` | `application` | Shared context for all applications |
| `profile-separator` | `,` | Delimiter joining context name and profile name |

Related properties:

| Property | Default/Meaning |
| --- | --- |
| `enabled` | `true`; set `false` to disable Zookeeper Config |
| `name` | If unset, uses `spring.application.name`; this is the application-specific context name |
| `fail-fast` | `true`; errors during configuration lookup can fail startup |
| `spring.cloud.zookeeper.connect-string` | `localhost:2181` if no other connection location is specified |

Default configuration example:

~~~yaml
spring:
  application:
    name: orders-service
  cloud:
    zookeeper:
      connect-string: localhost:2181
      config:
        enabled: true
        root: config
        default-context: application
        profile-separator: ","
~~~

With this configuration, contexts reside under the `/config` namespace. The `orders-service` application with the `prod` profile will look up configuration in contexts constructed from the application name, profile, and shared context.

The values above are path conventions, not YAML filenames. ZooKeeper stores data in znodes; Spring Cloud Zookeeper reads znodes under each context and converts paths into property names.

## 3. root Defines the Base Namespace

`spring.cloud.zookeeper.config.root` is the base directory that Spring Cloud Zookeeper uses to construct configuration contexts. The default is `config`, corresponding to the `/config` namespace in ZooKeeper.

Example:

~~~yaml
spring:
  cloud:
    zookeeper:
      config:
        root: configuration
~~~

When `root` is changed to `configuration`, contexts are looked up under `/configuration`:

~~~text
/configuration
├── application
├── application::prod
├── orders-service
└── orders-service::prod
~~~

This structure illustrates using `profile-separator: "::"`. `root` helps partition application configuration from other ZooKeeper namespaces, such as service discovery or coordination data.

Guidelines for choosing `root`:

- Use a short, stable, and meaningful name, such as `config`, `configuration`, or `platform-config`.
- Use the same `root` for applications that need to share a common context.
- You can use different roots per environment if your organization wants to separate dev, staging, and production namespaces.
- Do not change `root` arbitrarily once data exists; applications will search the new namespace and may no longer see old configuration.
- In configuration properties, declare the root name without a leading slash, e.g., `configuration`; the actual znode path is represented as `/configuration`.

Example of separating environments by root:

~~~yaml
# Development environment
spring:
  cloud:
    zookeeper:
      config:
        root: config-dev
~~~

~~~yaml
# Production environment
spring:
  cloud:
    zookeeper:
      config:
        root: config-prod
~~~

This separation establishes clear namespace boundaries. However, separate roots do not replace ACLs; you still must restrict which workloads can read or write each namespace.

## 4. default-context Is the Shared Configuration Area

`spring.cloud.zookeeper.config.default-context` defines the context name that applies to all applications sharing the same root. The default value is `application`.

Suppose there are two applications:

- `orders-service`
- `payment-service`

Both can read properties in the `application` context. If `default-context` is changed to `apps`, the shared context shifts from `/config/application` to `/config/apps`.

Example:

~~~yaml
spring:
  cloud:
    zookeeper:
      config:
        root: configuration
        default-context: apps
        profile-separator: "::"
~~~

With the configuration above, applications read shared configuration from:

~~~text
/configuration/apps
~~~

If an application runs with the `prod` profile, it also looks up the profile-specific shared context:

~~~text
/configuration/apps::prod
~~~

Use the shared context for values that genuinely have the same meaning across multiple services, for example:

~~~yaml
platform:
  region: ap-southeast-1
  connect-timeout: 2s
observability:
  metrics-enabled: true
~~~

Do not place all business configuration into the shared context. Service-specific properties such as order retry counts or payment provider endpoints belong in each application's own context. If two applications accidentally share a key with different requirements, the shared context can produce unpredictable behavior.

## 5. Application-Specific Context Is Derived from the Application Name

The application-specific context name defaults to `spring.application.name`. Example:

~~~yaml
spring:
  application:
    name: orders-service
~~~

Then the application-specific context is `orders-service`. If you have configuration:

~~~yaml
orders:
  retry:
    max-attempts: 4
  http:
    read-timeout: 10s
~~~

the corresponding keys are placed under the application's dedicated context.

You can override the name used for ZooKeeper lookups via:

~~~yaml
spring:
  application:
    name: orders-service
  cloud:
    zookeeper:
      config:
        name: order-platform
~~~

Spring Cloud Zookeeper then uses `order-platform` as the application-specific context name. The `spring.application.name` property still retains the value `orders-service` for other parts of the application unless configured separately. Therefore, only set `name` when you intentionally want to map the application name to a different storage context.

Consistent context naming simplifies authorization and traceability. Avoid pointing multiple unrelated services to the same application-specific context, because a change by one service could affect the others.

## 6. profile-separator Joins Context and Profile

`spring.cloud.zookeeper.config.profile-separator` defines the string inserted between the context name and the profile. The default is a comma.

Default example:

- Application: `orders-service`
- Profile: `prod`
- Root: `config`
- Separator: `,`

The profile-specific context is:

~~~text
/config/orders-service,prod
~~~

If using:

~~~yaml
spring:
  cloud:
    zookeeper:
      config:
        profile-separator: "::"
~~~

then the same application/profile will use:

~~~text
/config/orders-service::prod
~~~

The separator can be any non-empty string, such as `,`, `-`, or `::`. Pick a stable convention and apply it consistently across all applications. Avoid choosing a slash because slash is ZooKeeper's path hierarchy delimiter; using it as a separator can unintentionally alter the znode structure.

Do not confuse `profile-separator` with the comma delimiter in `spring.profiles.active`. For example, `spring.profiles.active=prod,observability` uses Spring Boot's profile list syntax, whereas `profile-separator` is used when constructing ZooKeeper context names for each profile.

## 7. Four Automatic Contexts and Precedence Order

With the default root `config`, default context `application`, application `testApp`, and profile `dev`, Spring Cloud Zookeeper creates four `PropertySource` entries ordered from most specific to most general:

1. `/config/testApp,dev`
2. `/config/testApp`
3. `/config/application,dev`
4. `/config/application`

This ordering means:

- The application + profile context applies only to that application under that profile.
- The application context applies to that application across all profiles.
- The shared + profile context applies to all applications under that profile.
- The shared context applies to all applications and all profiles.

If the same key appears in multiple contexts, the more specific source comes first and takes higher precedence. Example:

| Context | Value of `orders.http.read-timeout` |
| --- | --- |
| `/config/application` | `5s` |
| `/config/application,prod` | `8s` |
| `/config/orders-service` | `7s` |
| `/config/orders-service,prod` | `10s` |

For `orders-service` running with the `prod` profile, the selected value is `10s` from the most specific context.

Precedence diagram:

~~~mermaid
flowchart TD
    A["/config/orders-service,prod<br/>Highest precedence"] --> B["/config/orders-service"]
    B --> C["/config/application,prod"]
    C --> D["/config/application<br/>Lowest precedence"]
~~~

The order above applies among the automatic ZooKeeper contexts. The Spring Environment also includes other configuration sources such as command-line arguments, environment variables, and Config Data files; the final value resolved by the application still follows Spring Boot's overall precedence rules.

## 8. Calculating Paths with Custom root, default-context, and profile-separator

Suppose the configuration is:

~~~yaml
spring:
  application:
    name: orders-service
  profiles:
    active: prod
  cloud:
    zookeeper:
      config:
        root: configuration
        default-context: apps
        profile-separator: "::"
~~~

Four contexts are generated:

| Level | ZooKeeper path | Scope |
| --- | --- | --- |
| 1 | `/configuration/orders-service::prod` | Specific to orders-service, prod profile |
| 2 | `/configuration/orders-service` | Specific to orders-service, all profiles |
| 3 | `/configuration/apps::prod` | Shared across all applications, prod profile |
| 4 | `/configuration/apps` | Shared across all applications, all profiles |

If a property is set in all four locations, level 1 takes precedence. When the key is absent at level 1, Spring continues looking in level 2, then level 3, and then level 4.

This table serves as a quick reference check when creating znodes. If a property does not appear, recalculate the paths using the exact three configuration values and the actual application/profile before inspecting node contents.

## 9. Placing Key-Value Pairs into Znodes

Spring Cloud Zookeeper reads data under a context as properties. Each znode holding data produces a value; the relative path under the context is converted into a property key by replacing slashes with dots.

Example context:

~~~text
/configuration/orders-service::prod
~~~

Key structure:

~~~text
/configuration/orders-service::prod
└── orders
    └── http
        └── read-timeout = 10s
~~~

Corresponding property:

~~~properties
orders.http.read-timeout=10s
~~~

Keys can be represented using nested znodes or key names containing dots. Example ZooKeeper CLI commands for a lab environment, assuming parent nodes exist:

~~~text
create /configuration
create /configuration/orders-service::prod
create /configuration/orders-service::prod/orders
create /configuration/orders-service::prod/orders/http
create /configuration/orders-service::prod/orders/http/read-timeout 10s
~~~

For a shared key:

~~~text
create /configuration/apps
create /configuration/apps/platform
create /configuration/apps/platform/region ap-southeast-1
~~~

`create` commands require parent nodes to exist beforehand. In automation, you can use Curator with `creatingParentsIfNeeded()` to create parent levels when needed. Do not run illustrative commands against a production ZooKeeper instance without defining ACLs, write permissions, and a review workflow.

## 10. Enabling Zookeeper Config in Spring Boot

Add the starter:

~~~xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-zookeeper-config</artifactId>
</dependency>
~~~

Use the Spring Cloud BOM compatible with your project's Spring Boot version to manage dependencies. Do not manually mix starter and Curator versions from different release trains.

In Spring Boot 2.4 and later, Config Data import is the default way to connect Zookeeper Config. Example:

~~~yaml
spring:
  application:
    name: orders-service
  profiles:
    active: prod
  config:
    import: "zookeeper:"
  cloud:
    zookeeper:
      connect-string: zk-1.internal:2181,zk-2.internal:2181,zk-3.internal:2181
      config:
        root: configuration
        default-context: apps
        profile-separator: "::"
~~~

If configuration from ZooKeeper is required for the application to run properly, use `zookeeper:` without the `optional:` prefix. If the source is not mandatory and the application has safe fallbacks, you can use:

~~~yaml
spring:
  config:
    import: "optional:zookeeper:"
~~~

The connection endpoint can also be placed directly in the import location, e.g., `zookeeper:zk-1.internal:2181`. When an address is written directly in the import location, it takes higher precedence than `spring.cloud.zookeeper.connect-string`.

When using Config Data import, `bootstrap.yml` is not required just to connect Zookeeper Config. If a project intentionally enables legacy bootstrap via `spring.cloud.bootstrap.enabled=true`, `spring.config.use-legacy-processing=true`, or the bootstrap starter, Zookeeper Config properties must be placed in `bootstrap.yml` following the legacy mechanism.

## 11. Selecting Explicit Contexts in Config Data Import

In addition to the four automatically generated contexts, Config Data import allows specifying explicit contexts in the location. Example:

~~~properties
spring.config.import=optional:zookeeper:zk-1.internal:2181/contextone;/context/two
~~~

In this example, the application only loads the specified `/contextone` and `/context/two` contexts. When using an explicit list of contexts, you directly choose the data regions to read instead of letting Spring Cloud Zookeeper compute the four contexts from application, default-context, and profiles.

This approach is useful when an application needs to combine special namespaces or when the ZooKeeper structure is already standardized under a different convention. However, it means the automatic relationship between application name and profiles is no longer the sole basis. Document the context order explicitly and test key conflicts among them.

Do not mix explicit context syntax with automatic resolution without understanding how the resolver processes locations. For most applications, starting with automatic contexts is easier to operate and predict.

## 12. Multiple Active Profiles

Spring Cloud Zookeeper builds profile-specific contexts based on the profiles accepted by Spring Boot. With a single `prod` profile, the path is predictable, such as `orders-service,prod` or `orders-service::prod`.

When an application enables multiple profiles, for example:

~~~yaml
spring:
  profiles:
    active:
      - prod
      - observability
~~~

there will be profile-specific contexts corresponding to each active profile. Spring's profile order can affect the outcome if multiple contexts declare the same key. Therefore:

- Only enable profiles with a clear purpose.
- Use profile-specific contexts for genuinely needed differences.
- Avoid having multiple profiles own the same key unless precedence rules are tested.
- Inspect the actual profile list and `PropertySource` entries in the application when multiple profiles are active.

Do not manually concatenate the entire profile list into a single context name. Spring Cloud Zookeeper processes active profiles to generate per-profile sources; verify which contexts your running version actually queries.

## 13. Configuration Precedence with @ConfigurationProperties

Values retrieved from ZooKeeper enter the Spring Environment and can be bound to beans like regular configuration.

Example:

~~~java
@ConfigurationProperties(prefix = "orders.http")
public record OrdersHttpProperties(
        Duration connectTimeout,
        Duration readTimeout) {
}
~~~

Register the binding:

~~~java
@SpringBootApplication
@ConfigurationPropertiesScan
public class OrdersApplication {

    public static void main(String[] args) {
        SpringApplication.run(OrdersApplication.class, args);
    }
}
~~~

If ZooKeeper has the key `orders.http.read-timeout` in the highest-precedence context, the bean receives the value from that context. If the key does not exist in the specific context, Spring continues resolving from other `PropertySource` entries in order.

To verify, you can read the value via `Environment` or inspect bound beans in a test environment. Do not log the entire configuration if it contains secrets or sensitive data.

## 14. Inspecting Paths and Values in ZooKeeper

When an application does not receive an expected property, check in this order:

1. Confirm ZooKeeper is running and the client can connect.
2. Note `spring.application.name`, active profiles, and `spring.cloud.zookeeper.config.name` if set.
3. Note `root`, `default-context`, and `profile-separator`.
4. Compute the four automatic contexts from those values.
5. Use the ZooKeeper CLI or Curator to verify whether the nodes exist.
6. Check that the key is under the right context and contains data.
7. Confirm the property appears in the Spring Environment and bean binding.

Example node inspection with ZooKeeper CLI:

~~~text
ls /configuration
ls /configuration/orders-service::prod
get /configuration/orders-service::prod/orders/http/read-timeout
get /configuration/apps/platform/region
~~~

CLI command names and syntax can vary by ZooKeeper CLI version. When running against a real environment, use authorized admin tooling and avoid printing secrets to shared terminals.

You can expose Actuator `env` or `configprops` in a test environment to view property sources and bound values. Only expose these endpoints on management networks with proper authentication and sanitization enabled.

## 15. Refreshing After Znode Changes

Values are loaded into the Spring Environment via Config Data or bootstrap. When ZooKeeper content changes, do not assume every bean automatically updates immediately across all versions.

In setups that support refresh, you can send an HTTP POST to the application's `/refresh` endpoint to request a configuration reload. The endpoint must be enabled and secured according to your Spring Cloud Context version. Beans that need runtime updates must support rebinding or refresh scope; plain singletons may retain values captured at initialization.

Some Spring Cloud Zookeeper versions include a watcher mechanism for the configuration namespace; this capability depends on the version and watcher configuration. If automatic updates are required, verify the feature in your exact release train rather than assuming ZooKeeper watch support means the application automatically registers listeners.

For changes across multiple related keys, update data through a controlled workflow, then trigger refresh and verify a consistent configuration set. Across multiple instances, track that each instance receives the new values before considering a rollout complete.

## 16. Securing Namespaces and ACLs

ZooKeeper can store both operational configuration and sensitive settings. Proper context naming does not replace access control. Use ACLs to restrict which workloads can read or write each namespace.

Principles:

- Grant read access only to applications that need to read a context.
- Restrict write permissions to pipelines or operations teams responsible for configuration.
- Separate namespaces by environment or ownership domain when blast radius needs to be reduced.
- Protect connections to ZooKeeper with network policies and TLS if supported by your deployment.
- Do not store plaintext passwords or tokens in znodes without an appropriate secret management policy.
- Never grant write access across the entire root to every service.
- Track znode changes and actors via platform-appropriate auditing.

Spring Cloud Zookeeper lets you customize `CuratorFramework` to configure ACL authentication. In modern versions, you can provide a `CuratorFrameworkCustomizer` to attach credentials before the client is created. Illustrative digest auth example:

~~~java
@Configuration
public class ZookeeperAuthConfiguration {

    @Bean
    CuratorFrameworkCustomizer digestAuthCustomizer() {
        return builder -> builder.authorization(
                "digest",
                "orders-reader:replace-with-secret".getBytes(StandardCharsets.UTF_8));
    }
}
~~~

This snippet only illustrates how to attach an authentication mechanism; credentials must be supplied from a secret manager and never hard-coded in source. Matching ACLs must be configured on the ZooKeeper side so the identity has read permission for the intended contexts.

## 17. Common Pitfalls When Configuring These Three Properties

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Application sees no configuration | Wrong `root` or nodes created under old namespace | Recalculate paths and check `root` |
| All applications receive the same value | Service-specific key placed in `default-context` | Move the key into the application context |
| One application misses its own configuration | `spring.application.name` or `config.name` mismatches context name | Verify the actual context name |
| `prod` profile does not override shared value | Wrong active profile or separator mismatch | Check context with the proper profile suffix |
| Changed separator and app lost config | Znodes still use context names with old separator | Migrate or recreate nodes using new convention |
| App fails startup when ZooKeeper errors | Required import or fail-fast enabled | Review required/optional policy and availability |
| Property key has wrong dots | Nested znode structure differs from expected | Check how slashes map to dots |
| Multiple values exist for same key | Key placed in multiple contexts | Inspect `PropertySource` order and keep intentional overrides |
| Refresh does not update bean | Bean lacks rebind/refresh support or endpoint disabled | Check refresh mechanism and bean lifecycle |
| Access denied | ACL does not allow workload to read context | Check identity, ACLs, and namespace permissions |

Changing `root`, `default-context`, or `profile-separator` changes the storage convention. If you only update `application.yml` without migrating data, applications will look up new paths while data remains at old paths. Treat changing these conventions as a migration: create the new namespace, copy data, verify, switch clients, and only clean up the old namespace once confirmed no applications still use it.

## 18. Multi-Application Namespace Design Workflow

A rollout workflow can follow these steps:

1. Choose a shared `root` for the environment or system domain.
2. Choose `default-context` for broadly applicable values.
3. Choose `profile-separator` and align with dev/ops teams.
4. Determine application context names from `spring.application.name` or `spring.cloud.zookeeper.config.name`.
5. Create shared contexts and profile-specific contexts.
6. Write key-value pairs into znodes in a manageable structure.
7. Configure Config Data import and ZooKeeper connectivity.
8. Verify property sources and precedence with a representative application.
9. Apply ACLs per application and environment.
10. Test changes, refresh, and rollback before going to production.

Convention example:

| Scope | Context |
| --- | --- |
| All applications, all profiles | `/configuration/apps` |
| All applications, `prod` profile | `/configuration/apps::prod` |
| `orders-service`, all profiles | `/configuration/orders-service` |
| `orders-service`, `prod` profile | `/configuration/orders-service::prod` |
| `payment-service`, all profiles | `/configuration/payment-service` |
| `payment-service`, `prod` profile | `/configuration/payment-service::prod` |

This convention scales easily when adding a new service: simply create its application-specific context while shared values remain in `apps`.

## 19. Usage Principles

- Use `root` to define the base namespace, not as a substitute for application names.
- Use `default-context` for genuinely shared properties.
- Use application names to isolate each service's own configuration.
- Use `profile-separator` consistently to form environment contexts.
- Understand precedence from specific application/profile contexts down to the shared context.
- Use Config Data import for modern applications; use bootstrap only when a project intentionally keeps legacy processing.
- Verify znode paths and `PropertySource` entries before modifying code.
- Treat changes to these three properties as a planned namespace migration.
- Protect the root with ACLs and never store plaintext secrets without an appropriate management mechanism.
- Test refresh and bean behavior for your exact Spring Cloud Zookeeper version.

The three properties `root`, `default-context`, and `profile-separator` shape how Spring Cloud Zookeeper locates configuration. Root defines the storage region, default-context provides shared values, and profile-separator creates environment variants. Combined with application names and `PropertySource` precedence, teams can manage multi-application configuration in a clear, securable, and easily verifiable namespace.

## References

- [Spring Cloud Zookeeper – Distributed Configuration](https://docs.spring.io/spring-cloud-zookeeper/reference/config.html)
- [Spring Cloud Zookeeper – Common Application Properties](https://docs.spring.io/spring-cloud-zookeeper/reference/appendix.html)

# Loading Configuration from Zookeeper with spring.config.import

Apache ZooKeeper can store configuration values in a hierarchical namespace and provide them directly to a Spring Boot application's `Environment`. Spring Cloud Zookeeper Config integrates ZooKeeper as an external configuration source, allowing the application to read properties by application name and profile right during startup.

In modern Spring Boot, the recommended way to enable it is to declare `spring.config.import` with the `zookeeper:` scheme. The application uses the `spring-cloud-starter-zookeeper-config` dependency, connects to the ZooKeeper ensemble, and loads the corresponding property sources. In this model, the application reads configuration directly from ZooKeeper; there is no need to set up a Spring Cloud Config Server just to retrieve those values.

## 1. Learning Objectives

After this lesson, you can:

- Explain the role of Spring Cloud Zookeeper Config and how it differs from Spring Cloud Config Server/Client.
- Add the `spring-cloud-starter-zookeeper-config` dependency.
- Enable the configuration source with `spring.config.import=zookeeper:`.
- Distinguish between a required import and `optional:zookeeper:`.
- Configure the ZooKeeper connect string and understand the precedence order between the import location and `spring.cloud.zookeeper.connect-string`.
- Organize znodes by root, application, and profile.
- Understand the precedence order of the four default property sources.
- Specify custom contexts and customize the root, default context, and profile separator.
- Inspect data, refresh configuration, protect with ACLs, and troubleshoot connection issues.

## 2. What Is Spring Cloud Zookeeper Config?

ZooKeeper is a distributed coordination service with a tree-like namespace. Each znode can store data and have child znodes. Spring Cloud Zookeeper Config reads contexts in this namespace, converts the data into `PropertySource` instances, and adds them to the Spring `Environment`.

Spring Cloud Zookeeper Config is an alternative to the Config Server/Config Client model when an organization already operates ZooKeeper and wants applications to read configuration directly from it.

```mermaid
flowchart LR
    App[Spring Boot application] -->|spring.config.import=zookeeper:| Client[Spring Cloud Zookeeper Config]
    Client -->|ZooKeeper protocol / Curator| Ensemble[(ZooKeeper ensemble)]
    Ensemble --> Root[/config namespace/]
    Root --> Shared[application contexts]
    Root --> Service[application-specific contexts]
    Client --> Env[Spring Environment]
    Env --> Beans[@ConfigurationProperties / @Value / beans]
```

Basic flow:

1. Spring Boot reads early configuration, including `spring.config.import` and `spring.application.name`.
2. The Spring Cloud Zookeeper Config Data loader creates a connection to ZooKeeper.
3. The client determines the shared contexts, application-specific contexts, and profile-specific contexts.
4. Data in the znodes is converted into property sources.
5. Spring Boot merges the property sources by precedence order.
6. `Environment` provides the effective values to `@ConfigurationProperties`, `@Value`, and beans.

ZooKeeper Config is not a Git repository and does not natively provide pull request workflows, reviews, or commit history like Git. If change control is needed, you must design a separate znode update pipeline, auditing, and backup process.

## 3. Adding the Dependency

The primary dependency is `spring-cloud-starter-zookeeper-config`.

### Maven

```xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-zookeeper-config</artifactId>
</dependency>
```

### Gradle

```groovy
dependencies {
    implementation 'org.springframework.cloud:spring-cloud-starter-zookeeper-config'
}
```

Manage versions using the Spring Cloud BOM compatible with your application's Spring Boot release line. Do not pick a standalone starter version manually when the project already uses a BOM. Check the ZooKeeper client/server compatibility guide for your release train, especially if the system still runs ZooKeeper 3.4.

## 4. Enabling with `spring.config.import`

Spring Boot 2.4 and later support the Config Data API via `spring.config.import`. This is currently the default way to load configuration from ZooKeeper.

Example in `application.yml`:

```yaml
spring:
  application:
    name: orders
  config:
    import: "zookeeper:"
```

If no address is specified, the Config Data import uses the default address `localhost:2181`.

You can specify the ZooKeeper connect string directly in the import:

```yaml
spring:
  application:
    name: orders
  config:
    import: "zookeeper:zk-1.internal:2181"
```

Or configure the connect string with a separate property:

```yaml
spring:
  application:
    name: orders
  config:
    import: "zookeeper:"
  cloud:
    zookeeper:
      connect-string: "zk-1.internal:2181,zk-2.internal:2181,zk-3.internal:2181"
```

An ensemble connect string can contain multiple `host:port` addresses separated by commas. If an address is placed directly in `spring.config.import`, the address in the import takes higher precedence than `spring.cloud.zookeeper.connect-string`.

## 5. Choosing Required vs. Optional Import

The two declarations below behave differently when ZooKeeper is unreachable.

**Required import:**

```yaml
spring:
  config:
    import: "zookeeper:zk-1.internal:2181"
```

If connecting to or loading a required configuration source fails, startup can fail. Use this approach when the application cannot run safely without configuration from ZooKeeper.

**Optional import:**

```yaml
spring:
  config:
    import: "optional:zookeeper:zk-1.internal:2181"
```

The `optional:` prefix allows the application to continue processing when the import source is unavailable. Use it only when the application has tested fallback values and missing remote configuration does not cause dangerous behavior.

For example, if ZooKeeper holds payment service URLs or transaction limit policies, starting up with inappropriate default values can cause business errors. In such cases, keep the import required so failures are detected early.

Do not confuse `optional:` with ZooKeeper always having data available. An optional import does not create missing znodes, nor does it guarantee that fallback values are correct.

## 6. Default Namespace Configuration

Spring Cloud Zookeeper Config stores configuration under the `/config` namespace by default. It creates property sources based on the application name and active profiles.

Key default properties:

| Property | Default value | Meaning |
| --- | --- | --- |
| `spring.cloud.zookeeper.config.enabled` | `true` | Enables/disables Zookeeper Config |
| `spring.cloud.zookeeper.config.root` | `config` | Root namespace containing configuration |
| `spring.cloud.zookeeper.config.default-context` | `application` | Shared context across applications |
| `spring.cloud.zookeeper.config.name` | Value of `spring.application.name` | Application name used to look up the application-specific context |
| `spring.cloud.zookeeper.config.profile-separator` | `,` | Character separating application/context name and profile |
| `spring.cloud.zookeeper.connect-string` | `localhost:2181` | ZooKeeper address if the import does not specify a location |

Example of changing the root and default context:

```yaml
spring:
  application:
    name: orders
  config:
    import: "zookeeper:"
  cloud:
    zookeeper:
      config:
        root: configuration
        default-context: shared
        profile-separator: "::"
```

In this case, the root is `/configuration`, the shared context is named `shared`, and the profile separator is `::`. Specific context names are constructed according to this configuration.

With the Config Data API, these properties can be placed in `application.yml`. If the project enables legacy bootstrap processing—such as using `spring.cloud.bootstrap.enabled=true`, `spring.config.use-legacy-processing=true`, or `spring-cloud-starter-bootstrap`—the Spring Cloud Zookeeper documentation requires placing the relevant custom properties in `bootstrap.yml` instead of `application.yml`.

## 7. Four Automatically Loaded Contexts

Suppose:

```yaml
spring:
  application:
    name: testApp
  profiles:
    active: dev
  config:
    import: "zookeeper:"
```

With the default root `config`, default context `application`, and profile separator `,`, Spring Cloud Zookeeper creates four property sources ordered from most specific to most general:

| Order | Context in ZooKeeper | Scope |
| --- | --- | --- |
| 1 | `/config/testApp,dev` | Specific to application `testApp`, profile `dev` |
| 2 | `/config/testApp` | Specific to application `testApp`, all profiles |
| 3 | `/config/application,dev` | All applications, profile `dev` |
| 4 | `/config/application` | All applications and profiles |

A property source higher in the list has higher precedence than one lower in the list. Therefore, if the same key appears in multiple contexts, the value in `/config/testApp,dev` overrides the values in `/config/testApp`, `/config/application,dev`, and `/config/application`.

`default-context` is the name of the shared context, defaulting to `application`; it is not the Spring profile name `default`. Similarly, `spring.application.name` identifies the application's own context, not the ZooKeeper cluster name.

## 8. Organizing Znodes for Configuration

You can organize the namespace by application and profile as follows:

```text
/
└── config
    ├── application
    │   ├── platform.http.connect-timeout
    │   └── platform.logging.level
    ├── application,dev
    │   └── platform.logging.level
    ├── orders
    │   ├── orders.api.max-retries
    │   └── orders.checkout.enabled
    └── orders,dev
        ├── orders.api.base-url
        └── orders.checkout.enabled
```

Each context is a parent znode for a property source. Child znodes store property values. For example:

- `/config/application/platform.http.connect-timeout` contains `2s`.
- `/config/application/platform.logging.level` contains `INFO`.
- `/config/orders/orders.api.max-retries` contains `3`.
- `/config/orders,dev/orders.api.base-url` contains the service URL used in the dev environment.

Place a value in the shared context if multiple applications need it. Place a value in the application-specific context if only one service uses it. Place a value in a profile context when it only applies to a specific environment.

Do not put all configuration into a single shared context if applications have different security boundaries. ACLs on znodes must accurately reflect who can read and who can update each branch.

## 9. Creating and Inspecting Znodes with ZooKeeper CLI

The following examples illustrate how to create contexts and store individual properties using `zkCli.sh`. Commands must be run in an environment with ZooKeeper CLI installed and connected to the right ensemble.

Create the root and contexts:

```text
create /config ""
create /config/application ""
create /config/orders ""
create /config/orders,dev ""
```

Create the property nodes:

```text
create /config/application/platform.http.connect-timeout "2s"
create /config/application/platform.logging.level "INFO"
create /config/orders/orders.api.max-retries "3"
create /config/orders,dev/orders.api.base-url "https://orders-dev.internal"
```

If the context or root already exists, do not recreate it; use `set` to update the data of an existing znode:

```text
set /config/orders/orders.api.max-retries "5"
```

Read and list:

```text
ls /config
ls /config/orders
get /config/orders/orders.api.max-retries
```

Notes:

- The parent znode must exist before creating a child znode with the standard `create` command.
- Configuration data should use persistent znodes; do not use ephemeral znodes for configuration that needs to survive client disconnects.
- Znode values are byte data. For text configuration, use UTF-8 encoding consistently.
- Do not store large binary files or entire artifacts in ZooKeeper; store only small configuration values.
- Do not run `deleteall` or delete the root in production without a recovery plan and confirmed impact scope.

## 10. Configuring Imports with Explicit Contexts

Normally, Config Client computes the four contexts automatically from the application name and profiles. If you want to load a specific set of contexts, you can declare paths in `spring.config.import`.

Example:

```yaml
spring:
  config:
    import: "optional:zookeeper:zk-1.internal:2181/contextone;/context/two"
```

In this example, the Config Data import loads only the `/contextone` and `/context/two` contexts, instead of using the four automatic contexts based on application name/profile.

The list of contexts is separated by semicolons (`;`). Therefore, you should wrap the entire import value in quotes in YAML to avoid parsing errors or string misinterpretation.

Specifying explicit contexts is useful when an organization already has a domain-based namespace or wants to reuse an existing znode structure. Document the context order and test overlapping keys to confirm which property source wins.

## 11. Changing Application Name and Profile

By default, `spring.cloud.zookeeper.config.name` takes its value from `spring.application.name`.

Example:

```yaml
spring:
  application:
    name: orders
  profiles:
    active: prod
  config:
    import: "zookeeper:"
```

The client will look for the dedicated context for `orders` and profile `prod`. If you want to use a lookup name different from the application name:

```yaml
spring:
  application:
    name: orders-api
  cloud:
    zookeeper:
      config:
        name: orders
```

Then the application-specific context name is taken from `orders`. Only use this property if you intentionally want to share configuration or preserve a legacy namespace name; otherwise, separating `spring.application.name` from the lookup name can make it harder for operations teams to identify the data source.

The default profile separator is a comma. If changed to `::`, profile-specific contexts will use the new separator. Znode names in ZooKeeper must be updated to stay in sync with the client configuration.

## 12. Binding Values to Spring Beans

After Config Data import loads the property sources, the application can use configuration just like other sources in Spring `Environment`.

Example data in ZooKeeper:

```text
/config/orders/orders.api.base-url = https://orders.internal
/config/orders/orders.api.max-retries = 4
/config/orders/orders.api.read-timeout = 3s
```

Configuration bean:

```java
import java.net.URI;
import java.time.Duration;

import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "orders.api")
public record OrdersApiProperties(
        URI baseUrl,
        int maxRetries,
        Duration readTimeout) {
}
```

Register it with `@ConfigurationPropertiesScan` or `@EnableConfigurationProperties(OrdersApiProperties.class)`. Spring Boot converts string values in `Environment` to the corresponding Java types when a suitable converter is available.

For critical configuration, use validation to catch missing URLs, negative retry counts, or invalid timeouts at startup. Do not let the application silently fall back to unsafe defaults when a ZooKeeper context is missing.

## 13. How ZooKeeper Config Differs from Spring Cloud Config Server

| Criterion | Spring Cloud Zookeeper Config | Spring Cloud Config Server/Client |
| --- | --- | --- |
| Storage | Znodes in ZooKeeper | Git, filesystem, Vault, JDBC, and supported backends |
| Client connection | Application connects directly to ZooKeeper | Client calls Config Server over HTTP(S) |
| Configuration distribution | Property sources loaded directly into `Environment` | Config Server aggregates `Environment` and returns it to the client |
| Version control | No built-in commits/tags like Git | Can use Git branches, tags, and commits |
| ACL | ZooKeeper ACLs on znodes and network permissions | Securing Config Server, backends, and client permissions |
| Infrastructure | Requires a ZooKeeper ensemble | Requires Config Server and the corresponding backend |
| Best fit | Systems already using ZooKeeper that need small configuration with direct access | Systems needing a version-controlled repository, centralized API, or multiple backend types |

Do not choose ZooKeeper solely because it is already present for service discovery. Discovery and Config serve different purposes even when sharing the same ensemble. If configuration data requires review history, commit-based rollback, and change governance via pull requests, a Git backend may be more appropriate.

## 14. Refreshing After Znode Changes

Updating a znode does not mean every bean in the application automatically updates immediately. Distinguish three stages:

1. The value in ZooKeeper is updated.
2. The Config Client reloads property sources into `Environment`.
3. Beans consume the new value via rebinding, refresh scope, or a custom update mechanism.

The Spring Cloud Zookeeper documentation describes loading configuration at application startup and supporting sending an HTTP `POST` to the refresh endpoint to reload configuration. With Spring Boot Actuator/Spring Cloud Context, the endpoint is typically exposed under the management path, such as `/actuator/refresh`, depending on version and management configuration.

Example:

```bash
curl -X POST http://localhost:8080/actuator/refresh
```

The refresh endpoint can alter runtime configuration. Expose it only when needed, protect it with authentication/authorization, and restrict network access.

### Watching Znode Changes

ZooKeeper supports client-level watches. However, whether Spring Cloud Zookeeper Config automatically watches the namespace and triggers a refresh depends on the version. The current Spring Cloud Zookeeper 5.0.2 documentation describes watch support; documentation for some older releases explicitly notes that this feature was not yet implemented.

Therefore, check the documentation for your exact release train and test znode changes in staging before relying on watches in production. If watcher behavior is not verified, use an explicit refresh workflow or application rollout.

Even when `Environment` has been refreshed, singleton beans holding values from their constructors may still retain stale state. Use `@RefreshScope` or an appropriate rebinding mechanism for beans that need updating; resources such as connection pools may require separate handling.

## 15. Protecting ZooKeeper with ACLs

ZooKeeper ACLs control who can read, write, create, delete, or administer znodes. Do not leave `world:anyone` with read/write permissions across all of `/config`.

Principles:

- Use an authentication scheme appropriate for your platform, such as digest or SASL/Kerberos depending on architecture.
- Grant `READ` permission to applications that only need to load configuration.
- Restrict `CREATE`, `WRITE`, and `DELETE` permissions to pipelines or operations teams responsible for configuration changes.
- Separate ACLs by application/context if services have different trust levels.
- Do not share a single administrative username/password across all services.
- Protect credentials and never commit them to Git, images, or logs.
- Combine ACLs with TLS, network policies, and restricted access to ZooKeeper's client port.

Spring Cloud Zookeeper allows attaching ACL authentication information through the Curator/ZooKeeper client. The official documentation demonstrates customizing `CuratorFramework` and adding auth info during the bootstrap phase, then registering the configuration class via the bootstrap configuration mechanism. With modern Config Data import, check how to register or customize the Curator client for your version; do not assume an old `@BootstrapConfiguration` example applies unchanged to every Config Data application.

Authentication credentials must be attached to the client before it reads protected znodes. `username` and `password` must come from a secret manager or secure source; never hard-code real values. Inspect ACLs on each znode and verify that the application can only read permitted contexts.

## 16. Durability and Operating a ZooKeeper Ensemble

ZooKeeper is typically deployed as a quorum-based ensemble. Read/write capability and availability depend on node count, leader/follower state, network, and storage capacity.

Operational principles:

- Deploy an appropriate number of servers to maintain quorum when a node fails; common topologies use 3 or 5 nodes.
- Place nodes across different failure domains if the infrastructure permits.
- Monitor quorum status, latency, request rate, session expirations, and snapshot/transaction log storage.
- Configure the connect string with all ensemble members, not just a single node in production.
- Set timeouts/retries appropriate for network and startup requirements.
- Back up ZooKeeper data using supported snapshot/backup procedures and test restores.
- Do not use ZooKeeper as storage for large files or high-frequency continuously changing data.

ZooKeeper can store configuration, but it does not replace a version control system. If you need to audit who changed what value and when, and roll back to a previous commit, build a logged update pipeline or use a version-controlled backend.

## 17. Troubleshooting Common Issues

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Application cannot connect to ZooKeeper | Wrong connect string, DNS, firewall, lost ensemble quorum, or wrong port | Check connect string, network, and ensemble health |
| Import is not activated | Missing starter or missing `spring.config.import` | Check dependencies and Config Data logs |
| Client reads empty contexts | Wrong `spring.application.name`, profile, root, or default context | Compare against actual `/config/...` paths in ZooKeeper |
| Application value does not override shared value | Specific context does not exist or context name is wrong | Check application name and profile separator |
| Profile-specific value is not loaded | Incorrect active profile or znode uses a different separator | Check `spring.profiles.active` and `profile-separator` |
| App still starts when ZooKeeper fails | Import has `optional:` prefix or fallback is configured | Verify required/optional policy and fallback values |
| `NoNode` or `NONODE` | Parent/context znode not created yet or wrong path | Create parent first and check path spelling |
| `NoAuth` or `NoAuthException` | ACL denies read permission or auth info not sent | Check auth scheme, identity, and ACL of each context |
| Znode updated but bean did not change | Client has not refreshed or bean holds stale state | Trigger refresh, inspect `Environment` and refresh scope/rebind |
| Only some instances receive new value | Some instances did not refresh, cache/session issue, or connected to different ensemble | Check logs and status of each replica |
| Import location ignores configured connect-string | Location in `spring.config.import` takes higher precedence | Check URI/location directly inside the import |

## 18. Step-by-Step Implementation Procedure

1. **Choose versions:** Identify compatible Spring Boot, Spring Cloud release train, and ZooKeeper versions.
2. **Add dependency:** Add `spring-cloud-starter-zookeeper-config` and manage versions via BOM.
3. **Set up ensemble:** Verify quorum, DNS, ports, TLS/authentication, and connect string.
4. **Create namespace:** Prepare the root context, application contexts, and profile-specific contexts.
5. **Populate data:** Create persistent znodes for required keys, verifying UTF-8 and values.
6. **Configure import:** Declare `spring.config.import=zookeeper:` or the appropriate import location.
7. **Set application/profile:** Confirm `spring.application.name` and active profiles match contexts.
8. **Verify precedence:** Create an overlapping key in shared and specific contexts, and confirm the specific value wins.
9. **Bind beans:** Use `@ConfigurationProperties` and validation.
10. **Secure with ACLs:** Grant least-privilege read access to clients and dedicated write access to pipelines.
11. **Test refresh:** Modify a znode in staging, trigger refresh, or verify watcher behavior for your version.
12. **Test multiple replicas:** Confirm all instances load configuration properly and have an appropriate fallback policy.
13. **Set up backup/monitoring:** Monitor quorum, latency, sessions, and restore capability.

## 19. Production Readiness Checklist

- [ ] Added `spring-cloud-starter-zookeeper-config` and used a compatible Spring Cloud BOM.
- [ ] `spring.config.import` declares the `zookeeper:` scheme properly.
- [ ] Selected required or optional import based on configuration criticality.
- [ ] Connect string includes all necessary ensemble nodes.
- [ ] `spring.application.name` matches the application context in ZooKeeper.
- [ ] Active profiles and profile separator match the created znodes.
- [ ] Root and default context are documented.
- [ ] Shared, application-specific, and profile-specific contexts follow the expected precedence order.
- [ ] Configuration znodes use persistent nodes and appropriately sized data.
- [ ] ACLs grant only necessary permissions; `world:anyone` does not have write access.
- [ ] Credentials are managed securely and TLS/network policies are appropriate.
- [ ] Tested `@ConfigurationProperties` and validation.
- [ ] Tested refresh and bean behavior after znode changes.
- [ ] Verified whether watches are supported in the exact running version.
- [ ] Tested across all replicas and ZooKeeper disconnect scenarios.
- [ ] Backup, restore testing, auditing, and configuration rollback procedures are in place.

## 20. References

- [Spring Cloud Zookeeper — Distributed Configuration](https://docs.spring.io/spring-cloud-zookeeper/reference/config.html)
- [Spring Cloud Zookeeper — Quick Start](https://docs.spring.io/spring-cloud-zookeeper/reference/)
- [Spring Cloud Zookeeper — Configuration Properties](https://docs.spring.io/spring-cloud-zookeeper/reference/appendix.html)
- [Apache ZooKeeper — Programmer's Guide](https://zookeeper.apache.org/doc/current/zookeeperProgrammers.html)
- [Apache ZooKeeper — Administrator's Guide](https://zookeeper.apache.org/doc/current/zookeeperAdmin.html)

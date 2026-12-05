# Role of the Bootstrap Context and Application Context

In Spring Boot applications using Spring Cloud Config under the legacy mechanism, remote configuration must be fetched before the application's business beans are created. Spring Cloud addresses this requirement with the **bootstrap context**: a parent `ApplicationContext` initialized early to prepare configuration sources and infrastructure components. Spring Boot then creates the **application context** as a child context to initialize the main application.

The two contexts have different lifecycles and responsibilities. The bootstrap context prepares foundational configuration, connects to the Config Server, and registers extension components for bootstrapping. The application context uses the prepared property sources to create beans, configure the web layer, connect to databases, and run business logic. Understanding this boundary helps maintain legacy Spring Cloud Config projects, troubleshoot startup failures, and migrate to the modern Config Data API.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain why Spring Cloud needs a bootstrap context before the application context in the legacy bootstrap mechanism.
- Describe the parent-child relationship between the bootstrap context and the application context.
- Distinguish the responsibilities, beans, and initialization timing of the two contexts.
- Explain the roles of `bootstrap.yml`, `BootstrapConfiguration`, and `PropertySourceLocator`.
- Configure a Config Client using the legacy bootstrap mechanism with `spring-cloud-starter-bootstrap`.
- Understand how remote property sources participate in the `Environment` and how to inspect precedence order.
- Recognize the limitations of legacy bootstrap and plan a migration to the Config Data API with `spring.config.import`.

## 2. Why Is the Bootstrap Context Needed?

A typical Spring Boot application creates an application context, loads configuration, and initializes beans. However, for an application that needs to fetch configuration from a Config Server, there is an ordering problem: the application must know the Config Server address, application name, profile, and label before it can fetch remote configuration values.

For example, `order-service` needs to read from Config Server:

- The database URL for the `prod` environment.
- The address of the inventory service.
- Timeouts and connection limits.
- Properties required to create beans in the application.

If the application simply waited until the application context was created before fetching remote configuration, some beans might already be initialized with default or incomplete values. The bootstrap context creates a preliminary preparation phase to solve this problem.

The bootstrap context is typically responsible for:

- Reading bootstrap configuration such as `bootstrap.yml` or `bootstrap.properties`.
- Creating infrastructure beans required for fetching configuration.
- Running `PropertySourceLocator` implementations to fetch property sources from the Config Server or other external sources.
- Adding the fetched property sources into the configuration environment used by the application context.
- Acting as the parent context for the main application context.

The application context then initializes the application's beans based on the ready configuration.

## 3. Relationship Between Bootstrap Context and Application Context

In the legacy mechanism, the bootstrap context is the parent context, while the application context is the child context. The child context can look up beans defined in the parent context. The parent context cannot look up beans created only in the child context.

```mermaid
flowchart TD
    Start[Spring Boot process starts] --> Bootstrap[Bootstrap context - parent]
    Bootstrap --> BootstrapConfig[Read bootstrap.yml and bootstrap configuration]
    BootstrapConfig --> Locate[PropertySourceLocator fetches remote configuration]
    Locate --> Sources[Prepare property sources]
    Sources --> App[Application context - child]
    App --> Local[Read application.yml and application configuration]
    Local --> Beans[Create beans, auto-configuration, and business components]
    Beans --> Run[Application ready to serve]
```

### Bootstrap context (parent)

The bootstrap context is an `ApplicationContext` created before the main context. It contains beans needed to prepare configuration, such as bootstrap components provided by Spring Cloud or registered by the application via the bootstrap configuration mechanism.

Beans in the parent can be found from the child through Spring's hierarchical bean lookup mechanism. This is useful when components in the application context need to use certain infrastructure beans created in the bootstrap context.

The bootstrap context is not the place for application business services, controllers, or repositories. Business beans belong in the application context so they have clear lifecycles, dependencies, and scopes.

### Application context (child)

The application context is the main context created by Spring Boot to run the application. It contains beans discovered via component scanning, auto-configuration, and the application's Java/XML configuration.

The application context uses the property sources prepared by bootstrap. Beans such as `DataSource`, HTTP clients, `@ConfigurationProperties`, and `@Value` are configured based on the `Environment` at the time they are created or bound.

### Bean visibility between the two contexts

| Lookup direction | Result | Explanation |
| --- | --- | --- |
| Application context looks up a bean in bootstrap context | Possible | Child can look up beans in the parent if no matching bean exists in the child itself |
| Bootstrap context looks up a bean that only exists in application context | Not possible | Parent does not look downward into the child |
| Both contexts declare the same bean name | Check configuration and override policy | Can cause conflicts or shadow beans; avoid sharing names arbitrarily |
| Business bean placed in bootstrap context | Inappropriate | Bootstrap should only contain components serving configuration preparation |

Do not treat the two contexts as two independent applications. They belong to the same process, have a hierarchical relationship, and coordinate during a single startup.

## 4. Startup Lifecycle in the Legacy Bootstrap Mechanism

The startup process can be summarized into the following stages:

1. The JVM runs `main()` and Spring Boot begins preparing the environment.
2. Spring Cloud's bootstrap mechanism is activated, typically via `spring-cloud-starter-bootstrap` or the corresponding bootstrap setup.
3. Spring Cloud creates the bootstrap context and reads bootstrap sources.
4. Bootstrap configurations and `PropertySourceLocator` instances run to locate external configuration sources.
5. The Config Client contacts the Config Server using available details such as application name, profile, label, and URI.
6. The Config Server returns an `Environment` containing property sources; these sources are added to the configuration environment that the main context will use.
7. Spring Boot creates the application context as a child of the bootstrap context.
8. The application context reads application configuration, runs auto-configuration, and creates beans.
9. The application completes startup or fails with an error if required configuration cannot be fetched or is invalid.

The key point is that remote configuration is prepared before the application context creates beans that depend on it. Internal details of listeners, events, and property source ordering may vary across Spring Cloud versions; when investigating a specific project, check the BOM version in use.

## 5. Role of `bootstrap.yml`

`bootstrap.yml` or `bootstrap.properties` is the configuration file read during the legacy bootstrap phase. It typically contains the minimal information needed to fetch remote configuration, for example:

- Application name.
- Config Server address.
- Profile and label to request.
- Required connection information or client options.

Example:

```yaml
spring:
  application:
    name: order-service
  cloud:
    config:
      uri: http://localhost:8888
      name: order-service
      profile: dev
      label: main
      fail-fast: true
```

In this example, the Config Client uses the name `order-service`, requests profile `dev` and label `main`, and connects to the Config Server on port `8888`. `fail-fast: true` instructs the client to fail startup if remote configuration cannot be retrieved, according to the mechanism supported by the version in use.

`bootstrap.yml` is not a business configuration file. Do not place all application properties here. Keep only the information needed for the bootstrap phase and connecting to external sources.

### Distinguishing `bootstrap.yml` from `application.yml`

| File | Timing and purpose | Typical contents |
| --- | --- | --- |
| `bootstrap.yml` | Read in the bootstrap context before the application context | Application name, Config Server URI, profile/label, and bootstrap settings |
| `application.yml` | Read in the application context | Application configuration, logging, server, beans, and technical/business properties |
| `application-{profile}.yml` | Profile-specific application configuration | Values specific to `dev`, `test`, `prod`, etc. |

The two files have different roles in the legacy mechanism. If a key is declared in multiple sources, the effective value depends on property source ordering and override policies. Do not assume that a file named `bootstrap.yml` always wins over `application.yml` or vice versa; inspect the actual `Environment`.

## 6. How to Enable the Bootstrap Mechanism

In older Spring Cloud projects, the bootstrap context was typically enabled by default according to that version's configuration. In newer Spring Cloud releases, the legacy bootstrap mechanism is no longer automatically enabled in all cases. To use it, a project usually needs to add the `spring-cloud-starter-bootstrap` dependency.

Maven example:

```xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-bootstrap</artifactId>
</dependency>
```

The dependency version should be managed by a Spring Cloud BOM compatible with the project's Spring Boot line; do not set a standalone starter version manually if the BOM already manages it.

Some versions also allow enabling bootstrap via the `spring.cloud.bootstrap.enabled=true` property. If using this approach, the property must be passed early enough before the application context starts, for example via a system property or environment variable. Putting it in `application.yml` is usually too late because that file is read in the application context, after the decision to create the bootstrap context has already been made.

Example passing a system property:

```bash
java -Dspring.cloud.bootstrap.enabled=true -jar order-service.jar
```

Before applying this, check the documentation for your exact Spring Cloud version. For new projects, the Config Data API is generally the recommended choice.

## 7. Bootstrap Configuration and `PropertySourceLocator`

The bootstrap context can be extended with bootstrap configuration classes. These classes register beans that serve the configuration preparation process, such as a `PropertySourceLocator`.

`PropertySourceLocator` is an extension point that allows Spring Cloud to locate and return a `PropertySource` from an external source. In the case of the Config Client, the Config Server integration component handles fetching configuration from the server and providing property sources to the application's environment.

A bootstrap configuration is typically declared separately so it is only loaded in the bootstrap context. In the legacy Spring Cloud mechanism, bootstrap configuration classes can be registered via `spring.factories` under `META-INF` according to the conventions of the corresponding version. Do not place these classes under normal component scanning if they only serve bootstrap, as that can create duplicate beans or alter the context unexpectedly.

Illustrative example of a bootstrap configuration class:

```java
@Configuration(proxyBeanMethods = false)
public class CustomBootstrapConfiguration {

    @Bean
    public SomeBootstrapSupport bootstrapSupport() {
        return new SomeBootstrapSupport();
    }
}
```

This is a structural example where `SomeBootstrapSupport` represents an infrastructure component defined by the application. The actual class needs to be registered using the bootstrap configuration mechanism supported by the Spring Cloud version in use.

Do not put business services, controllers, or repositories into bootstrap configuration. Doing so increases coupling between the two contexts and makes bean lifecycles harder to understand.

## 8. Legacy Config Client Fetching Configuration from Config Server

A minimal legacy configuration can include starter dependencies, `bootstrap.yml`, and the application configuration file.

### Dependencies

```xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-config</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-bootstrap</artifactId>
</dependency>
```

### `bootstrap.yml`

```yaml
spring:
  application:
    name: order-service
  cloud:
    config:
      uri: http://config-server:8888
      profile: ${SPRING_PROFILES_ACTIVE:dev}
      label: release-2026.11
      fail-fast: true
```

### `application.yml`

```yaml
server:
  port: 8081

platform:
  feature:
    order-export-enabled: false
```

At startup, the bootstrap context uses the connection details to fetch configuration from the Config Server. The application context then uses the prepared configuration sources along with local properties to create beans and run the application.

In real environments, the URI, profile, and label must match the deployment setup. Credentials for accessing the Config Server or Git must not be written directly into committed configuration files. Provide secrets through a secret manager or the platform's secure mechanism.

## 9. Property Sources and Precedence Order

The Config Server typically returns an `Environment` containing multiple property sources. In the legacy bootstrap mechanism, remote property sources are added to the environment used by the application context. Local sources such as `bootstrap.yml`, `application.yml`, external files, environment variables, and command-line arguments can also participate.

Do not assume a fixed precedence order based solely on filenames. Spring Cloud Config provides options that control whether local configuration can override remote configuration. Some related options are placed in the remote configuration, such as:

- `spring.cloud.config.allowOverride`: allows local configuration to override remote sources according to the supported policy.
- `spring.cloud.config.overrideNone`: allows local sources to override remote sources when enabled.
- `spring.cloud.config.overrideSystemProperties`: controls the extent to which system sources can override remote configuration.

These properties must be configured and verified according to your exact Spring Cloud version; do not set them arbitrarily on the client side expecting to change remote property source policies.

When a value is not what you expect:

1. Call the Config Server endpoint by application, profile, and label to see the returned property sources.
2. Check bootstrap logs to confirm the Config Client connected and loaded remote configuration.
3. Check whether local sources and environment variables declare the same key.
4. Use Actuator `env` if enabled to inspect the source of the property; protect this endpoint because it can expose sensitive configuration.
5. Check the override options and the Spring Cloud version in use.

## 10. Bean Scope and Avoiding Confusion Between the Two Contexts

Because the bootstrap context is the parent, beans in the bootstrap context can be looked up from the application context. This does not mean all beans in the two contexts live in the same container or share the same lifecycle.

Some design principles:

- Only place beans needed to fetch configuration or prepare bootstrap infrastructure in the parent.
- Place controllers, services, repositories, schedulers, and business beans in the application context.
- Avoid declaring the same bean in both contexts unless you clearly understand override and lookup behavior.
- Do not inject application context beans into bootstrap configuration because the parent cannot look downward into the child's beans.
- If a component requires remote configuration, prefer creating it in the application context after property sources are ready.

For example, a `DataSource` that depends on a URL and credentials from the Config Server should be created in the application context. The bootstrap context only needs components that help the Config Client connect to the Config Server; do not create a business `DataSource` prematurely in the parent.

## 11. Common Errors in Legacy Bootstrap

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `bootstrap.yml` is not read | Missing bootstrap starter or bootstrap mechanism is not enabled | Check dependencies and ensure activation properties are set early enough |
| Client does not call Config Server | Incorrect URI, application name, or bootstrap configuration not loaded | Check bootstrap logs and server endpoints |
| Bean does not receive remote value | Property source not added to Environment, wrong key, or overridden by another source | Check response, Actuator `env`, and precedence order |
| `@Value` receives an old value | Bean created before desired configuration is present or another source takes precedence | Check startup order and property sources |
| Bean not found in bootstrap context | Bean is only declared in the child application context | Move appropriate infrastructure into bootstrap config or move the consumer to the child |
| Bean created twice | Configuration is both component-scanned and registered as bootstrap | Separate packages/configurations and avoid duplicate registration |
| Application starts despite missing remote config | Fail-fast is not enabled or errors are ignored by configuration | Define required/optional policy and check client configuration |
| Project upgrades Spring Cloud and bootstrap stops working | Bootstrap is not enabled by default in newer release lines | Add the bootstrap starter if continuing with legacy or migrate to Config Data API |

## 12. Limitations of the Legacy Bootstrap Mechanism

The bootstrap context solves the early configuration fetching problem, but it also introduces an extra lifecycle layer and context hierarchy that the team must understand and maintain.

Common limitations:

- You must distinguish `bootstrap.yml` from `application.yml` and know which file is read at which stage.
- The order of context creation, bootstrap configuration registration, and property sources can become hard to follow when an application has many extensions.
- Beans in the parent and child follow different lookup rules; placing beans in the wrong scope easily leads to duplicate beans or unresolvable dependencies.
- The legacy mechanism is no longer the preferred default integration approach for modern Spring Boot/Spring Cloud projects.
- During upgrades, projects must verify bootstrap dependencies and activation settings instead of assuming `bootstrap.yml` is always read automatically.

If a project is running stably with legacy bootstrap, there is no need to change it merely because the mechanism is old. However, you should document the Spring Boot/Spring Cloud versions, bootstrap dependencies, and startup process so it remains maintainable. For new projects or during major upgrades, evaluate migrating to the Config Data API.

## 13. Migrating from Bootstrap Context to Config Data API

The Config Data API is Spring Boot's modern external configuration integration mechanism. With Spring Cloud Config Client, applications typically declare `spring.config.import` to fetch configuration from the Config Server.

Modern configuration example:

```yaml
spring:
  application:
    name: order-service
  config:
    import: "configserver:http://config-server:8888"
  profiles:
    active: dev
```

If the Config Server is a required source, keep the import without `optional:` so the application catches configuration loading errors immediately at startup. If safe and tested fallback values exist, you can use:

```yaml
spring:
  config:
    import: "optional:configserver:http://config-server:8888"
```

Migration steps:

1. Record the current Java, Spring Boot, Spring Cloud, and dependency versions.
2. Read the migration guide and compatibility matrix to choose an appropriate Spring Cloud release train.
3. Identify all configuration in `bootstrap.yml`: application name, URI, profile, label, timeout, retry, fail-fast, and other options.
4. Move the relevant Config Client properties to `application.yml`, environment variables, or early configuration sources supported by Config Data.
5. Add `spring.config.import` with the Config Server URI.
6. Define the optional/required policy and verify retry behavior for your version.
7. Remove the legacy bootstrap dependency if no remaining components require the bootstrap context.
8. Test with each profile, verifying application/profile/label and effective property sources.
9. Check beans that previously relied on the parent context; move them to the application context if there is no longer a reason to require bootstrap.
10. Deploy and test in lower environments before applying to production.

Do not keep both mechanisms active simultaneously just to avoid editing configuration. When both the Config Data API and legacy bootstrap are enabled, the application may fetch configuration multiple times or create duplicate sources, making precedence order confusing. Keep both only when there is a specific compatibility requirement that has been explicitly tested.

## 14. Illustrative Scenario

Suppose `payment-service` needs a gateway URL and database credentials before creating integration beans. In the legacy system, `bootstrap.yml` specifies the application name and Config Server:

```yaml
spring:
  application:
    name: payment-service
  cloud:
    config:
      uri: http://config-server:8888
      profile: prod
      label: release-2026.11
      fail-fast: true
```

The bootstrap context initializes first and uses this information to request remote configuration. Once the property sources are prepared, the application context creates `DataSource`, the gateway client, and business services. As a result, beans are bound to the loaded production configuration instead of temporary values during startup.

If the Config Server is unreachable and fail-fast is enabled, the application halts startup. This is the right choice when missing a gateway URL or connection details prevents the application from operating safely. If the team chooses a fallback mechanism, they must clearly define which values are allowed as fallbacks and test thoroughly to avoid accidentally running with another environment's configuration.

## 15. Checklist for Reviewing an Application Using Legacy Bootstrap

- [ ] Compatible Spring Boot and Spring Cloud versions are identified.
- [ ] `spring-cloud-starter-bootstrap` or an appropriate bootstrap activation mechanism is configured.
- [ ] `bootstrap.yml` contains only information needed for the bootstrap phase.
- [ ] `spring.application.name`, Config Server URI, profile, and label are accurate.
- [ ] The Config Client has a fail-fast/optional policy matching how critical the remote configuration is.
- [ ] The bootstrap context contains only infrastructure beans serving bootstrap.
- [ ] Business beans are created in the application context.
- [ ] No beans are unintentionally registered in both parent and child.
- [ ] Remote property sources and precedence order have been verified.
- [ ] Configuration diagnostic endpoints are secured and do not expose secrets.
- [ ] Migration documentation for moving to the Config Data API is prepared if the project will be upgraded.

The bootstrap context and application context have distinct responsibilities in the legacy Spring Cloud Config mechanism. The bootstrap context prepares configuration sources and required infrastructure first; the application context uses those sources to initialize the application. By maintaining a clean parent-child boundary, placing bootstrap configuration in the right place, and understanding property source ordering, teams can operate legacy systems reliably and migrate to the Config Data API in a controlled manner.

## 16. References

- [Spring Cloud Context — The Bootstrap Application Context](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/application-context-services.html#the-bootstrap-application-context)
- [Spring Cloud Config Client](https://docs.spring.io/spring-cloud-config/reference/client.html)
- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html)

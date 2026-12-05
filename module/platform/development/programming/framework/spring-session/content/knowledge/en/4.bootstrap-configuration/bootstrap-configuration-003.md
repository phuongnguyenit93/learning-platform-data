# Spring Boot Auto-Configuration and Activation Conditions

Spring Session allows Servlet applications to persist `HttpSession` using a shared data store such as Redis or JDBC. When used with Spring Boot, most foundational configuration can be set up automatically: Boot detects libraries on the classpath, inspects the application type and infrastructure beans, and configures the repository and Servlet integration filter. Understanding this mechanism helps you know why Spring Session is activated, when auto-configuration backs off, and how to troubleshoot when an application does not use the intended session store.

This lesson focuses on Spring MVC/Servlet applications and the two common stores, Redis and JDBC. Spring Session also supports other models depending on the version and modules used. The descriptions below apply to Spring Boot's auto-configuration mechanism; exact property names should be cross-checked against the Boot version in your project.

## 1. What Does Auto-Configuration Solve?

If configuring Spring Session manually, a developer must declare the appropriate repository, connect to the data store, register the session management filter, and wire settings such as session timeout. Spring Boot's auto-configuration reduces boilerplate declarations by building on components the application already provides.

In a Servlet application, Spring Session must insert an integration layer into the request processing chain. The `springSessionRepositoryFilter` filter wraps the request and response so that Servlet API calls like `request.getSession()` work with the session managed by Spring Session. When a request arrives, the filter reads the session identifier from a cookie or configured ID resolution strategy, and the repository looks up session data in the store. When the response completes, session changes are persisted according to the repository's save policy.

You can visualize the startup flow as follows:

    1. @SpringBootApplication enables the auto-configuration mechanism via @EnableAutoConfiguration.
    2. Spring Boot discovers auto-configuration classes registered by libraries on the classpath.
    3. Conditions on the Servlet environment, library classes, properties, and existing beans are evaluated.
    4. If a matching Spring Session configuration is selected, Boot creates or activates the required components, including the repository and integration filter.
    5. When the application receives requests, the filter connects the Servlet HttpSession to the selected repository.

Auto-configuration does not automatically create a Redis server or a database. The application must still provide the storage service, connection details, and appropriate access permissions.

## 2. General Conditions for Activating Spring Session

No single condition guarantees that Spring Session will operate. Auto-configuration is governed by a group of interrelated conditions.

### 2.1. The Application Must Run the Right Web Model

The contents of this lesson apply to Servlet applications, typically Spring MVC running on embedded Tomcat, Jetty, or Undertow. Spring Session integrates with Servlet via `HttpSession` and `SessionRepositoryFilter`.

WebFlux applications use the `WebSession` API and the corresponding reactive integration mechanism. You should not copy Servlet `HttpSession` configuration verbatim onto WebFlux. Before investigating configuration, determine which type of web application context the application is initializing.

### 2.2. The Appropriate Spring Session Module Must Be on the Classpath

Boot can only auto-configure a repository type when the corresponding implementation module is present. For example:

- Redis requires the `spring-session-data-redis` module.
- JDBC requires the `spring-session-jdbc` module.

Spring Session modules provide repository integration with the corresponding data store. The data store starter provides connection components such as `RedisConnectionFactory` or `DataSource`, but having only the Redis/JDBC starter does not mean the Spring Session module for that store is present.

Projects typically also declare Boot's data starter for connection configuration and foundational libraries. Inspect the dependency tree when suspecting a missing module or incompatible version.

### 2.3. Connection Infrastructure Must Be Ready

For Redis, the application needs a working `RedisConnectionFactory` and valid connection details. For JDBC, the application needs a `DataSource` pointing to an accessible database. Auto-configuration can create certain infrastructure beans if the corresponding starter and properties are provided; if the application already declares its own bean, Boot typically uses that bean according to applicable conditions.

Having the library on the classpath without a valid connection can still cause the application to fail at startup or fail during session operations. Distinguish bean configuration errors from external service connection errors.

### 2.4. The Chosen Session Store Type Must Be Appropriate

If only one supported Spring Session module is on the classpath, Boot can detect and select the corresponding configuration according to the rules of the version in use. When multiple options are present simultaneously, explicitly declare the store type via `spring.session.store-type` so startup behavior is predictable.

For example:

- `spring.session.store-type=redis` requests the Redis repository.
- `spring.session.store-type=jdbc` requests the JDBC repository.
- `spring.session.store-type=none` disables Boot's session store auto-configuration in versions that support this value.

Do not rely on dependency order to guess which store is selected. Check the configuration properties and the auto-configuration conditions report for your exact Boot version.

### 2.5. Auto-Configuration Is Not Replaced by Custom Configuration

Spring Boot is designed to back off when the application already supplies a corresponding bean. For example, a `SessionRepository` declared directly by the application can prevent the default repository configuration from being applied. This is intentional behavior so applications can customize.

It also means a misconfigured custom bean or an incomplete manual configuration can prevent Boot from creating the components a developer expects. When auto-configuration does not take effect, look for custom beans and Spring Session enabling annotations in your application configuration source code.

## 3. Auto-Configuration Example with Redis

For a Servlet application using Redis, a project typically needs the Spring Session Redis module and Spring Boot's Redis starter. Gradle dependency declaration example:

    dependencies {
        implementation("org.springframework.boot:spring-boot-starter-web")
        implementation("org.springframework.boot:spring-boot-starter-data-redis")
        implementation("org.springframework.session:spring-session-data-redis")
    }

Dependency versions should be managed consistently via Spring Boot dependency management or a compatible BOM. Avoid manually mixing Spring Framework, Spring Session, and Spring Boot versions from incompatible lines.

A minimal configuration in `application.yml` might look like:

    spring:
      data:
        redis:
          host: localhost
          port: 6379
      session:
        store-type: redis
        timeout: 30m
        redis:
          namespace: demo:session
          flush-mode: on-save

Meaning of the properties:

| Property | Role |
|---|---|
| `spring.data.redis.host` | Redis server host the application connects to |
| `spring.data.redis.port` | Redis port |
| `spring.session.store-type` | Specifies the session repository to use |
| `spring.session.timeout` | Maximum session inactivity interval |
| `spring.session.redis.namespace` | Namespace prefix to partition session keys in Redis |
| `spring.session.redis.flush-mode` | Defines when session changes are written to the store |

Redis connection property names can differ between older and newer Spring Boot lines. Consult the configuration metadata or documentation for your exact project version when upgrading.

After startup, if the conditions are met, Boot sets up Spring Session Redis integration. The application can continue using the Servlet API:

    @GetMapping("/cart")
    public String addItem(HttpServletRequest request) {
        HttpSession session = request.getSession();
        Integer count = (Integer) session.getAttribute("itemCount");

        session.setAttribute("itemCount", count == null ? 1 : count + 1);
        return "redirect:/cart/view";
    }

The snippet above only illustrates using `HttpSession`; in a real application, a controller should delegate to a service to manage the cart and validate input data. The key point is that business code continues operating through the Servlet API, while Spring Session handles session persistence via the Redis repository.

## 4. Auto-Configuration Example with JDBC

With JDBC, the project needs the Spring Session JDBC module, the JDBC starter, and a `DataSource` capable of connecting to the database. Example:

    dependencies {
        implementation("org.springframework.boot:spring-boot-starter-web")
        implementation("org.springframework.boot:spring-boot-starter-jdbc")
        implementation("org.springframework.session:spring-session-jdbc")
        runtimeOnly("org.postgresql:postgresql")
    }

Configuration example:

    spring:
      datasource:
        url: jdbc:postgresql://localhost:5432/session_demo
        username: session_app
        password: ${SESSION_DB_PASSWORD}
      session:
        store-type: jdbc
        timeout: 30m
        jdbc:
          initialize-schema: embedded

Spring Session JDBC uses tables to store session metadata and session attributes. With automatic schema initialization configured, make sure you understand the exact property values and their limits in the version you use. In production environments, it is generally better to manage the schema with your project's migration tool, control table creation/modification privileges, and apply the schema before the application receives traffic.

Once the JDBC repository is configured, the Servlet application continues working with `HttpSession` as usual. Session data is read and written through the `DataSource` rather than living solely in a single instance's memory.

Do not share an administrative database account with the application just so Spring Session can create tables. Grant only the minimum privileges required to read, insert, update, and delete session data.

## 5. How Boot Evaluates Auto-Configuration Conditions

Boot's auto-configuration is built from configuration classes registered by libraries. Those classes use conditions so they activate only when the environment meets requirements. Common conditions include:

| Condition Group | Question to Check | Example in Spring Session Configuration |
|---|---|---|
| Classpath conditions | Are the required classes or modules present? | Is the Spring Session Redis or JDBC module packaged? |
| Application type conditions | Is this an appropriate Servlet application? | Does the application have a Servlet web application context? |
| Bean conditions | Are infrastructure or repository beans already present? | Is there a `RedisConnectionFactory`, `DataSource`, or custom repository? |
| Property conditions | Do properties enable, disable, or select a configuration? | `spring.session.store-type` selects Redis/JDBC or none |
| Missing bean conditions | Has the application supplied an alternative bean? | Boot backs off when an application-declared bean satisfies the condition |

These conditions are typically expressed with annotations such as `@ConditionalOnClass`, `@ConditionalOnBean`, `@ConditionalOnProperty`, and `@ConditionalOnMissingBean`. These are how Boot scopes configuration activation, not annotations that your application must add itself for Spring Session to work.

You can visualize the selection process with a diagram:

    @SpringBootApplication
             |
             v
    Load auto-configurations
             |
             v
    Appropriate Servlet application?
        | No  -> Do not use this HttpSession configuration
        | Yes
        v
    Spring Session module on classpath?
        | No  -> No corresponding repository to auto-configure
        | Yes
        v
    Select store and check infrastructure
        | Redis -> RedisConnectionFactory
        | JDBC  -> DataSource
        v
    Custom bean causing auto-config to back off?
        | Yes -> Use application-provided configuration/bean
        | No
        v
    Configure Spring Session repository and filter

The diagram is a conceptual model. The exact order and conditions depend on the Boot version and Spring Session modules on the classpath.

## 6. `@SpringBootApplication` and Spring Session Enabling Annotations

In a Spring Boot application, `@SpringBootApplication` typically already includes `@EnableAutoConfiguration`, so you do not need to add that annotation again. When dependencies and conditions match, Boot can configure Spring Session automatically.

In manual Java configuration, Spring Session also provides annotations such as `@EnableRedisHttpSession`, `@EnableJdbcHttpSession`, or `@EnableSpringHttpSession` depending on the integration method. These annotations allow an application to explicitly enable and customize Spring Session, and are typically used when you want direct control over repository configuration.

Do not rely on Boot auto-configuration while simultaneously declaring a manual repository-enabling configuration without understanding which beans are created. The two mechanisms can compete or cause part of auto-configuration to back off. Choose one explicit configuration approach, then verify the actual repository and filter in the application context.

If you need to customize behavior that Boot already supports via properties, prefer configuring via `spring.session.*`. If you need a specialized repository or session ID resolution strategy, consider custom Java configuration and verify which default beans will be replaced.

## 7. Why Might Auto-Configuration Fail to Activate?

Some common causes:

| Symptom | Possible Cause | How to Investigate |
|---|---|---|
| Requests still use the container's default in-memory session | Spring Session module is missing or not selected | Check `spring-session-data-redis` or `spring-session-jdbc` dependencies and the conditions report |
| Redis selected but repository fails to initialize | Missing `RedisConnectionFactory`, wrong connection config, or Redis unreachable | Check connection beans, host, port, password, TLS, and Redis status |
| JDBC selected but tables not found | Schema not created or migrations not run | Check `DataSource`, schema, and table access privileges |
| Multiple session store modules present but Boot picks an unexpected one | Store type not explicitly declared or property not loaded | Check profiles, config files, and `spring.session.store-type` |
| Boot does not create default beans | Application declared a custom bean causing auto-config to back off | Search for `SessionRepository`, `@Enable...HttpSession` configs, and related beans |
| Servlet configuration has no effect | Application is running WebFlux or a different application context type | Check web starters and the web application context type |
| Changing properties does not change behavior | Property uses wrong prefix, wrong profile, or is overridden by another config source | Check effective configuration and startup logs |

Distinguish between two failure categories. **Configuration not activated** usually relates to classpath, conditions, or beans. **Activated but unable to reach the data store** usually relates to networking, credentials, schema, permissions, or the storage service. The investigation paths differ, so do not look at a connection error alone and conclude that auto-configuration did not run.

## 8. Verify That Conditions Are Satisfied

Spring Boot can print an auto-configuration conditions report when started with the `--debug` option. The report shows which configurations matched and which were excluded, along with the reasons. This is a useful starting point when the application does not create the expected repository.

You can check in the following order:

1. Confirm runtime dependencies include the corresponding Spring Session module at a compatible version.
2. Confirm whether the application is Servlet or WebFlux to choose the right session mechanism.
3. Inspect the effective configuration: store type, timeout, namespace, and connection details.
4. Read the conditions report at startup to see whether the Spring Session configuration matched.
5. Inspect beans in the application context, especially the repository and integration filter.
6. Execute a test request, send the session cookie on the next request, and verify that session data is restored.
7. If running multiple instances, send consecutive requests through different instances to confirm they share the same repository.

If the application includes Spring Boot Actuator, the `conditions` endpoint can help view the conditions report when enabled and securely exposed. Do not expose sensitive diagnostic information to the public Internet. In production environments, restrict access to authorized operators only.

## 9. Test Behavior Instead of Only Checking Startup

An application starting successfully does not prove sessions are stored in the right place. Test real HTTP behavior:

- The first request creates a session and writes a test attribute.
- Extract the session ID cookie from the response.
- The second request sends that cookie back and reads the saved attribute.
- Restart an instance and send the cookie again to verify data remains in the shared store.
- In a multi-instance environment, route two requests to two different instances and confirm they restore the same session.
- Let the inactivity timeout elapse and resend the cookie to confirm the session expires as configured.

When writing integration tests, you can use MockMvc to verify Servlet behavior inside the application context, or run tests against real Redis/JDBC via an appropriate test environment. For tests verifying TTL, schema, transactions, or multi-instance compatibility, a real data store provides much more reliable evidence than a mock repository.

Do not print real session IDs into test logs or reports. When comparing requests, simply confirm the cookie is returned and the same session is restored.

## 10. Multi-Instance Deployment Considerations

Auto-configuration on each individual instance does not guarantee they share the same data store. Every instance must have compatible settings for repository type, store address, namespace, serializer, and related parameters. If each instance points to a different Redis server or uses a different namespace, the same cookie may fail to find the same session when a request is routed to another instance.

You must also monitor the health and resilience of the session store. A Redis or database outage can prevent requests from reading or writing sessions. The failure-handling policy when the session store is unavailable must match the application's sensitivity level. Do not automatically fall back to local container sessions if doing so causes login or cart state to diverge across instances in an uncontrolled way.

Timeout, flush mode, namespace, and cookie settings must also stay consistent. In particular, the cookie only carries the session identifier; TTL and session data reside in the repository. Renaming a namespace or switching store types requires a transition plan because existing sessions may no longer be found.

## Conclusion

Spring Boot auto-configures Spring Session when the application, storage module, infrastructure, and properties satisfy the corresponding conditions. For Redis or JDBC, you need the dedicated Spring Session module alongside valid data connectivity; `spring.session.store-type` provides explicit selection when required. Auto-configuration can back off when the application declares custom beans or enables manual configuration. When investigating, check the classpath, application type, effective properties, conditions report, actual repository, and filter, then verify with requests carrying the same cookie. This approach accurately determines whether Spring Session is active and where sessions are being stored in the system.

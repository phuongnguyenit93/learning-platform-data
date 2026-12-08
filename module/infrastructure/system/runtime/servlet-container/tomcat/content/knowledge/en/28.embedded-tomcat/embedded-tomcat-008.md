# Passing Configuration and Managing Shared Resources

**Embedded Apache Tomcat** lets a Java application initialize and manage its servlet container inside its own process, instead of deploying a WAR onto a pre-configured standalone Tomcat. This model is widespread in Spring Boot applications launched via `java -jar`, yet can also be built directly using the `org.apache.catalina.startup.Tomcat` API. Either way, an application must solve two tightly coupled problems: **how configuration flows from the deployment environment into Tomcat components**, and **who owns, shares, and closes resources used across multiple requests or components**.

A seemingly minor configuration mistake can leave Tomcat listening on the wrong port, falling back to default `maxThreads` instead of the intended value, exposing public management endpoints, or connecting to the wrong database. A lifecycle mistake can be equally damaging: creating a JDBC pool per request, failing to shut down a scheduler on app exit, closing a shared `DataSource` prematurely, or holding static references that prevent old Contexts/classloaders from being reclaimed.

This lesson belongs to the **Embedded Tomcat** chapter of the module studying Apache Tomcat architecture and operations as a servlet container. It focuses on **controlled configuration propagation and lifecycle-scoped shared resource management**, including pure Java Tomcat examples, Spring Boot, JNDI, JDBC, Executors, security, observability, deployment, and production troubleshooting.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish configuration owned by the JVM, framework, Tomcat Connector, Context, and application components.
2. Design configuration flows from command line, environment, files/secret managers into validated configuration objects.
3. Initialize embedded Tomcat via API and apply required parameters **before `start()`**.
4. Use Spring Boot properties and `WebServerFactoryCustomizer` when customizing embedded Tomcat.
5. Distinguish singletons in `ApplicationContext`, `ServletContext` attributes, JNDI Resources, process-wide static state, and cluster-wide shared resources.
6. Assign ownership and lifecycles for `DataSource`/connection pools, thread pools, schedulers, HTTP clients, and caches.
7. Understand differences between application-managed `DataSource`s and Tomcat-managed JNDI `DataSource`s.
8. Prevent classloader/resource leaks on stop, test restarts, or redeploys.
9. Manage config/secrets, TLS, runtime overrides, dynamic reloads, and settings requiring restarts.
10. Design observability, hands-on labs, rollouts, and verifiable troubleshooting workflows.

## 2. Where Does Embedded Tomcat Differ from Standalone Tomcat?

With **standalone Tomcat**, operations typically manage `$CATALINA_BASE/conf/server.xml`, `context.xml`, container libraries, start/stop scripts, and WAR deployments. With **embedded Tomcat**, the application constructs or receives a Tomcat instance via libraries/frameworks, so configuration usually enters from code, properties, and the runtime environment.

| Aspect | Standalone (external) Tomcat | Embedded Tomcat |
|---|---|---|
| Who initializes the container? | Tomcat scripts/service manager | Main method or framework |
| Connector configuration | `server.xml` and management tooling | Java API or framework properties/customizers |
| Common deploy unit | WAR into `webapps`/Context | Executable JAR or app bundling embedded runtime |
| App owns lifecycle? | Primarily standalone Tomcat | Usually application process/framework |
| DataSource | Often container-managed JNDI | Often framework-managed pool; JNDI still configurable when appropriate |
| Dependencies/classloaders | Clear Common/Webapp separation | Depends on packaging and bootstrap classloaders |
| JVM flags | `CATALINA_OPTS`/service scripts | `java -jar`, container entrypoint, service manager/`JAVA_TOOL_OPTIONS` |
| Restart | Restarting Tomcat affects all WARs in JVM | Restarting app restarts embedded Tomcat in the same JVM |

**Embedded does not mean ignoring Tomcat internals.** Connectors, Servlet lifecycles, HTTP parsers, session managers, thread pools, classloading, and TLS remain present; the big difference lies in **where configuration originates and who owns the lifecycle**.

## 3. Configuration Map: From External Sources to Runtime

```mermaid
flowchart TD
    CMD[CLI args] --> L[Config loader / framework Environment]
    ENV[Environment variables] --> L
    FILE[Properties / YAML / config file] --> L
    SECRET[Secret provider] --> L
    L --> V[Validate + normalize + immutable settings]
    V --> T[Embedded Tomcat / Connector / Context]
    V --> D[DataSource / HTTP client / Executor]
    V --> APP[Business services / Servlet / Filters]
    T --> HTTP[HTTP requests]
    D --> HTTP
    APP --> HTTP
```

A clean configuration pipeline has four steps:

1. **Load** from permitted sources.
2. **Resolve precedence** and determine effective values.
3. **Validate** data types, valid ranges, security constraints, and cross-parameter invariants.
4. **Apply** to the right component at the right lifecycle phase.

Avoid letting individual Servlets call `System.getenv()` or read YAML files on every request; that yields inconsistent behavior, hinders testing, and risks exposing secrets.

## 4. Separating Configuration Layers

| Layer | Examples | When applied |
|---|---|---|
| JVM/process | `-Xmx`, `-Xss`, GC, truststore system properties | Before or at JVM start |
| Embedded Tomcat server | Base directory, Engine/Host, shutdown lifecycle | Before Tomcat start |
| Connector | `port`, protocol, bind address, `maxThreads`, `maxConnections`, TLS | Primarily before Connector start |
| Web application Context | Context path, `docBase`, Servlet registrations, session settings | Before Context start or per API support |
| Framework | `server.port`, Spring profiles, `DataSource` beans | During application context bootstrap |
| Shared services | JDBC pool, HTTP client, Executor, scheduler, cache | On bean/service creation; closed by lifecycle owner |
| Request-scoped | Request ID, authentication context, transaction | Per request/transaction |
| Deployment infrastructure | Image, container CPU/RAM, env/secret mounts | Deployment/Pod/service start |

Do not treat Spring Boot's `server.tomcat.threads.max` and `-Xmx` as the same kind of setting: one tunes worker concurrency via container customization, while the other must be read by the **JVM** at startup.

## 5. Prefer a Validated Configuration Object

A solid pattern is building **typed settings** once and passing them via constructor or dependency injection. This prevents one class from reading `HTTP_PORT` at T0 and another reading it at T1 after an external file/environment change and seeing a different value.

Java 17 example:

```java
public record HttpSettings(
        String bindHost,
        int port,
        int maxThreads,
        int maxConnections) {

    public HttpSettings {
        if (bindHost == null || bindHost.isBlank()) {
            throw new IllegalArgumentException("bindHost is required");
        }
        if (port < 1 || port > 65535) {
            throw new IllegalArgumentException("port must be 1..65535");
        }
        if (maxThreads < 1 || maxThreads > 2000) {
            throw new IllegalArgumentException("invalid maxThreads");
        }
        if (maxConnections < 1) {
            throw new IllegalArgumentException("maxConnections must be positive");
        }
    }
}
```

A `record` fits immutable JVM/application startup configuration well. The upper limit `2000` above is **illustrative business validation**, not a hard Tomcat limit; production systems must establish guardrails based on load and memory budgets.

On Java 11, use an immutable class instead of a record. Never attempt hot runtime property updates simply by re-reading env everywhere: **process environment variables generally do not update dynamically like a config store**.

## 6. Loading Environment Variables with Defaults and Fail-Fast Validation

Framework-independent loader example:

```java
public final class SettingsLoader {
    private SettingsLoader() { }

    public static HttpSettings fromEnv() {
        String bind = System.getenv().getOrDefault(
                "HTTP_BIND_HOST", "127.0.0.1");

        int port = positiveInt("HTTP_PORT", 8080);
        int threads = positiveInt("HTTP_MAX_THREADS", 160);
        int connections = positiveInt("HTTP_MAX_CONNECTIONS", 2000);

        return new HttpSettings(bind, port, threads, connections);
    }

    private static int positiveInt(String key, int fallback) {
        String raw = System.getenv(key);
        if (raw == null || raw.isBlank()) {
            return fallback;
        }
        try {
            int result = Integer.parseInt(raw);
            if (result <= 0) {
                throw new IllegalArgumentException(key + " must be positive");
            }
            return result;
        } catch (NumberFormatException error) {
            throw new IllegalArgumentException(
                    "Invalid integer for setting " + key, error);
        }
    }
}
```

Key points:

- Default `127.0.0.1` suits a lab or Tomcat sharing a network namespace with a proxy. In containers, bind the appropriate interface (often `0.0.0.0` behind network policies) if the service receives cross-container traffic.
- **Fail fast** on malformed or out-of-range values; never silently fall back to defaults when an operator explicitly configured an invalid value.
- Never log full `System.getenv()` or unfiltered config dumps, as they may contain passwords/tokens.
- `port=0` is occasionally handy in tests to let the OS choose an ephemeral port; this example intentionally forbids it in production runtime configs. Unit/integration tests should use separate test configuration.

## 7. Precedence Rules Must Be Explicit

A custom design might establish a clear order, such as:

```text
Explicit command-line overrides
    > environment variables
    > deployment config file
    > safe application defaults
```

However, this is a **self-defined rule**, not a universal default across all frameworks. Spring Boot has its own **`PropertySource` ordering**, spanning command line, environment, application properties/YAML, profiles, tests, `SPRING_APPLICATION_JSON`, and more; check your exact version.

Common pitfalls:

- A CLI flag overrides a reviewed config file unexpectedly.
- An orchestrator environment variable wins over `application-prod.yml` contrary to operator expectations.
- A test profile inherits sensitive production settings because a custom loader uses bad fallbacks.
- A factory bean configures something differently from `server.tomcat.*` in config files.
- Two places both mutate `Connector.maxThreads`, leaving it unclear which wins last.

Give **each property a single owner** and a single controlled override path. At startup, you can log a **non-sensitive config summary**—such as bind host, port, worker limits, and mode—with allowed provenance.

## 8. Bootstrapping Embedded Tomcat via Java API

Minimal example for **Tomcat 10.1+ with Jakarta Servlet and Java 17**, using compatible embedded Tomcat dependencies. This is a configuration example, not a full production application with complete shutdown orchestration:

```java
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.apache.catalina.Context;
import org.apache.catalina.startup.Tomcat;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

public final class EmbeddedMain {
    public static void main(String[] args) throws Exception {
        HttpSettings settings = SettingsLoader.fromEnv();

        Path base = Files.createTempDirectory("tomcat-base-");
        Path docBase = Files.createTempDirectory("tomcat-docbase-");

        Tomcat tomcat = new Tomcat();
        tomcat.setBaseDir(base.toAbsolutePath().toString());
        tomcat.setPort(settings.port());
        tomcat.getConnector().setProperty(
                "maxThreads", Integer.toString(settings.maxThreads()));
        tomcat.getConnector().setProperty(
                "maxConnections", Integer.toString(settings.maxConnections()));

        Context context = tomcat.addContext(
                "/orders", docBase.toAbsolutePath().toString());

        Tomcat.addServlet(context, "health", new HttpServlet() {
            @Override
            protected void doGet(HttpServletRequest request,
                                 HttpServletResponse response)
                    throws IOException {
                response.setContentType("text/plain;charset=UTF-8");
                response.getWriter().write("ok");
            }
        });
        context.addServletMappingDecoded("/health", "health");

        tomcat.start();
        // In real applications, managed await/shutdown handling is required.
    }
}
```

When run with `HTTP_PORT=8080`, the test path is `/orders/health`. The example intentionally uses temporary directories to isolate test instances; **production requires stable `baseDir`/`docBase` paths and cleanup policies**, rather than creating uncleaned directories on every boot.

`HttpSettings` is loaded **before** creating the Connector; code then applies those settings to Tomcat. When a framework creates Tomcat on your behalf, use the framework's customizers rather than constructing a second Tomcat inside the same app.

## 9. Creating the Server and Applying Configuration Before `start()`

Basic lifecycle:

```mermaid
flowchart LR
    A[Load settings] --> B[Validate settings]
    B --> C[Create Tomcat]
    C --> D[Configure Connector/Context/Resources]
    D --> E[Start Tomcat]
    E --> F[Serve requests]
    F --> G[Stop / destroy]
    G --> H[Close owned resources / cleanup]
```

Settings suited for the **pre-start** phase:

- Host/bind address, port, and Connector protocol.
- Executor/worker limits and Connector attributes.
- Context path, Servlet/Filter/Listener registrations.
- Session configuration, error pages, and security constraints.
- Naming support/JNDI resources if used.
- TLS keystores/certificates or `SSLHostConfig` per Tomcat version.
- Shared resources that must exist before the first request arrives.

Do not treat `setProperty("maxThreads", ...)` inside an HTTP endpoint as a safe way to tune worker limits at runtime. Some attributes support live MBean updates, while many require restart/reinit and lack uniform dynamic semantics. For connector-level settings, use **controlled restarts/rolling rollouts** unless dynamic behavior is explicitly verified.

## 10. `baseDir`, `docBase`, Temp Directories, and Lifecycle Boundaries

In embedded Tomcat:

- `baseDir`: foundation directory for Tomcat instance operations/state.
- `docBase`: web application Context resource location per `addContext`/`addWebapp`.
- Temporary/work directories may store compiled JSPs, caches, unpacked resources, or runtime files.
- Log/output paths may be managed by JULI/framework/container logging.
- Uploaded files and generated reports must never accidentally depend on temp directories wiped on restart.

In tests, a separate `baseDir` per embedded instance prevents colliding on state, ports, or files. In production, clearly establish:

1. Which directories are writable.
2. Which directories must survive restarts.
3. Who owns cleanup.
4. Disk quotas and file permissions.
5. Whether the image runs read-only.
6. Ownership of logs, JSP compilation, temporary uploads, and diagnostics.

Never assume standalone Tomcat's `CATALINA_HOME` layout automatically applies to an embedded executable JAR.

## 11. HTTP Connector Configuration: Where Do Limits Apply?

| Parameter | Meaning | What to observe |
|---|---|---|
| `port`, bind address | Listener endpoint | Port conflicts, network exposure |
| `maxThreads` | Worker concurrency with internal pool | Busy workers, queues, CPU/DB wait |
| `maxConnections` | Max socket connections held/permitted by Connector | Open connections, FD/native memory |
| `acceptCount` | Requested OS listen backlog | TCP connect latency/refusals/OS backlog |
| `connectionTimeout` | Connection/request-state timeout | Slow clients, proxy timeouts |
| `keepAliveTimeout` | Wait time for next request on keep-alive connection | Idle sockets, reuse/churn |
| `maxKeepAliveRequests` | Reuse cap per Connector/protocol | Connection churn |
| Executor settings | Worker pool/shared queue | Task saturation and rejection behavior |

**Do not equate `maxConnections` with concurrent HTTP requests**: HTTP/2 multiplexing, keep-alive, WebSockets, and Servlet async change the connection/request/thread relationship. When Tomcat uses a **shared Executor**, worker limits can be governed by the Executor rather than the Connector's standalone `maxThreads`.

Every tuned value must be measured against workload, JVM CPU quota, memory budget, and downstream capacity—not copied blindly from another system.

## 12. How Does Spring Boot Integrate Embedded Tomcat?

When using Spring Boot with the Servlet web starter and embedded Tomcat, Spring typically:

1. Reads and merges configuration properties into `Environment`.
2. Initializes `ApplicationContext` and beans.
3. Creates the appropriate `ServletWebServerFactory` (e.g., `TomcatServletWebServerFactory`).
4. Applies `WebServerFactoryCustomizer`s and server properties.
5. Creates embedded Tomcat and registers Servlets, Filters, and Listeners.
6. Starts the web server and completes startup/readiness per framework lifecycle.
7. On shutdown, stops the web server and tears down beans/resources per lifecycle dependencies.

Crucial point: **Spring Boot owns the embedded Tomcat instance by default in Servlet applications**. Never call `new Tomcat()` in a regular bean just to set a port; doing so creates a second HTTP server, opens another listener, and complicates lifecycle management.

## 13. Spring Boot Configuration via `application.yml`

Example for modern Spring Boot with the Tomcat Servlet stack:

```yaml
server:
  port: 8080
  servlet:
    context-path: /orders
  tomcat:
    threads:
      max: 160
      min-spare: 20
    max-connections: 2000
    accept-count: 100

spring:
  application:
    name: orders-service
  lifecycle:
    timeout-per-shutdown-phase: 30s

management:
  endpoints:
    web:
      exposure:
        include: health,info
```

**Version note:** property names and behavior depend on the Spring Boot/Tomcat version. This snippet illustrates common Spring Boot 3.x style and does not guarantee compatibility with Boot 2.x or every future release.

Clarifications:

- `server.servlet.context-path` is the application's context path.
- `server.tomcat.threads.max` and `server.tomcat.max-connections` tune distinct limits.
- `management.*` takes effect only with the corresponding management dependencies/configs; exposed endpoints must be secured.
- Behind a reverse proxy, configure forwarded-header handling **only from trusted sources**; never trust client-supplied `X-Forwarded-*`.
- YAML values can be overridden by environment/CLI according to Spring Boot property-source precedence.

## 14. Environment Overrides in Spring Boot

Example command launching an embedded app:

```bash
# Example once the executable JAR artifact is properly built.
SERVER_PORT=9090 \
SERVER_TOMCAT_THREADS_MAX=120 \
SERVER_TOMCAT_MAX_CONNECTIONS=1500 \
java -jar orders-service.jar
```

Spring Boot typically supports relaxed binding from uppercase/underscore environment variables to matching property names, yet **you should not guess every env name via an ad-hoc formula**. Verify effective configuration and official docs for your exact version.

Example tuning JVM heap:

```bash
# JVM flags must appear before -jar for the JVM to process them.
java -Xms256m -Xmx1024m -jar orders-service.jar
```

Setting `CATALINA_OPTS` on the host will not affect an executable Boot JAR: that variable is normally consumed by **external Tomcat scripts**. With embedded JARs, JVM flags are supplied via the command/entrypoint/service manager or variables like `JAVA_TOOL_OPTIONS` per runtime policy.

## 15. `@ConfigurationProperties` and Typed Binding

For groups of business/resource settings, prefer typed configuration over scattering `Environment.getProperty()` calls across beans.

Spring Boot 3.x / Java 17 example:

```java
import org.springframework.boot.context.properties.ConfigurationProperties;
import java.time.Duration;

@ConfigurationProperties(prefix = "app.workers")
public record WorkerSettings(
        int coreThreads,
        int maxThreads,
        int queueCapacity,
        Duration shutdownTimeout) {
}
```

Corresponding YAML:

```yaml
app:
  workers:
    core-threads: 4
    max-threads: 16
    queue-capacity: 100
    shutdown-timeout: 20s
```

To instantiate a bean from `@ConfigurationProperties`, enable scanning/registration (e.g., `@ConfigurationPropertiesScan` or `@EnableConfigurationProperties(WorkerSettings.class)`). To fail fast on invalid values, apply Jakarta Validation/Bean Validation dependencies or validate inside constructors/factories.

Avoid scattering `@Value` across code for dozens of interdependent parameters; typed configuration makes review and testing far easier.

## 16. When to Use `WebServerFactoryCustomizer`?

With embedded Spring Boot, **prefer standard properties** like `server.port` or `server.tomcat.threads.max`. Use customizers when needing capabilities not exposed as properties or when configuration logic depends on application logic.

Illustrative example for Spring Boot/Tomcat versions supporting `TomcatServletWebServerFactory`:

```java
import org.springframework.boot.web.embedded.tomcat.TomcatServletWebServerFactory;
import org.springframework.boot.web.server.WebServerFactoryCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class TomcatCustomizers {
    @Bean
    WebServerFactoryCustomizer<TomcatServletWebServerFactory>
    keepAliveCustomizer() {
        return factory -> factory.addConnectorCustomizers(connector -> {
            connector.setProperty("maxKeepAliveRequests", "200");
        });
    }
}
```

Things to check:

- Whether `connector.setProperty` supports that property on your actual protocol handler/version.
- Whether the customizer runs on the intended Connector.
- Whether another configuration overwrites the same attribute later in customizer order.
- Whether the change breaks proxy/keep-alive expectations.
- After deployment, verify effective state via JMX/metrics or tests.

**Never declare the same setting in YAML and in a customizer with conflicting values** without explicit ownership/precedence rules.

## 17. How Customizers Differ from ServletContextInitializer

| Mechanism | Target affected | Examples |
|---|---|---|
| `WebServerFactoryCustomizer` | Embedded server factory and Connectors | Keep-alive, SSL, bind/port |
| `TomcatConnectorCustomizer` | A Tomcat Connector | HTTP protocol handler settings |
| `TomcatContextCustomizer` | Tomcat Context within factory scope | Tomcat-specific Context config |
| `ServletContextInitializer` | `ServletContext` at web app init | Servlet/Filter registration, attributes |
| `FilterRegistrationBean` | Servlet Filter registration in Spring | Filters and URL patterns |
| `ServletRegistrationBean` | Servlet registration in Spring | Servlet mappings and init parameters |
| `@ConfigurationProperties` | Typed configuration object | Worker/JDBC/timeout settings |
| `@Bean` lifecycle | Spring-managed resources | `DataSource`, HTTP client, Executor |

Never use `ServletContextInitializer` to configure `-Xmx` or JVM GC flags. Conversely, `WebServerFactoryCustomizer` is not the place to manage business transactions or open a single JDBC `Connection` for all requests.

## 18. At What Scopes Can a "Shared" Resource Be Shared?

```mermaid
flowchart TB
    JVM[One JVM / embedded Tomcat process]
    JVM --> SYS[Process-wide resources]
    JVM --> AC[Spring ApplicationContext]
    JVM --> TC[Tomcat Context / ServletContext]
    AC --> SG[Singleton bean]
    AC --> REQ[Request-scoped state]
    TC --> ATTR[ServletContext attributes]
    JVM --> SERVER[Tomcat Connector / Executor]
    CL[Across nodes] --> STORE[DB / Redis / Broker / Object storage]
    AC -. Shared remotely .-> STORE
    TC -. Shared remotely .-> STORE
```

Distinct scopes:

| Scope | Lives inside | Shared with whom | Ends lifecycle when |
|---|---|---|---|
| Request | One request/transaction | Code handling that request | Request/transaction finishes |
| `ServletContext` | One web application Context | Servlets/Filters/Listeners in same Context | Context stops/redeploys |
| Spring singleton | One `ApplicationContext` | Beans in the same context | `ApplicationContext` closes |
| Tomcat Service/Server | One embedded Tomcat instance/JVM | Connected Connectors/Contexts per mechanism | Tomcat process/server stops |
| JVM `static` | Classloader that loaded the class | Depends on classloader, not automatically all WARs | Classloader is unloaded |
| Cluster shared store | Multiple instances over network | Authorized apps | Per external service lifecycle |

**Singleton does not mean "one unique object across the entire cluster".** One Spring singleton is created per `ApplicationContext`/Pod; scaling from 1 to 10 replicas produces 10 separate pools/schedulers/caches.

## 19. Using `ServletContext` Attributes for Properly Scoped Sharing

`ServletContext.setAttribute` shares an object among Servlets/Filters/Listeners inside **the same web application context**.

Example listener storing an immutable configuration object:

```java
import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import jakarta.servlet.annotation.WebListener;

@WebListener
public final class SettingsContextListener implements ServletContextListener {
    @Override
    public void contextInitialized(ServletContextEvent event) {
        AppInfo info = new AppInfo("orders", "staging");
        event.getServletContext().setAttribute("app.info", info);
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        event.getServletContext().removeAttribute("app.info");
    }

    public record AppInfo(String app, String environment) { }
}
```

Reading from a Servlet:

```java
Object value = getServletContext().getAttribute("app.info");
if (value instanceof SettingsContextListener.AppInfo info) {
    // Read immutable info; do not mutate shared state.
}
```

This is **in-memory sharing within a single JVM/Context**; it is neither replicated across Tomcat nodes nor shared between two WAR Contexts by default. In Spring apps, bean injection is usually cleaner than placing services into `ServletContext`.

## 20. When Should Mutable Objects Not Be Shared?

A resource can be shared safely when its implementation has a clear concurrency contract. For instance:

- `javax.sql.DataSource` is typically designed for concurrent calls to `getConnection()`.
- Modern pool-managed HTTP clients generally support concurrent requests per their API.
- `ExecutorService` accepts tasks from multiple threads when lifecycle is managed properly.
- Immutable settings objects can be shared safely.
- Concurrent caches can be shared when bounded by TTL/size limits.

Conversely:

- Individual JDBC `Connection` instances **must not be shared concurrently across HTTP requests**.
- `ResultSet` and `PreparedStatement` require short scopes and prompt closing.
- Traditional mutable `SimpleDateFormat` is not thread-safe; prefer `java.time`.
- Mutable `HashMap` is unsafe under unsynchronized concurrent updates.
- `HttpServletRequest` and `HttpServletResponse` are never global resources.
- `ThreadLocal` on worker pools risks leaking state across requests if `remove()` is forgotten.

**Share the factory/pool, never share an individual resource lease** is a core rule for JDBC and many network clients.

## 21. A DataSource Must Have One Clear Owner

Common pattern in embedded Tomcat with Spring Boot:

- Spring creates a single `DataSource` bean, usually backed by a connection pool.
- Repositories/transaction managers receive that same bean via dependency injection.
- Each transaction borrows a `Connection`, commits/rolls back, and returns it to the pool.
- `ApplicationContext` closes the pool when the app shuts down per bean lifecycle.
- Never create a new pool per request or per repository instantiation.

```mermaid
flowchart LR
    S[Spring ApplicationContext] --> D[One owned DataSource pool]
    A[Servlet / Service A] --> D
    B[Service B] --> D
    D --> C1[Connection lease 1]
    D --> C2[Connection lease 2]
    C1 --> DB[(Database)]
    C2 --> DB
```

In plain embedded Tomcat without Spring, `main`/bootstrap or a dedicated lifecycle manager must own the `DataSource` and close it when the container stops. Never let an individual Servlet close a `DataSource` that other Servlets still use.

## 22. Spring Boot: Example Framework-Managed Pool

Example for a Spring Boot application using HikariCP and an appropriate JDBC driver:

```yaml
spring:
  datasource:
    url: jdbc:postgresql://db.internal.example:5432/orders
    username: orders_app
    password: REPLACE_VIA_SECRET_PROVIDER
    hikari:
      maximum-pool-size: 12
      minimum-idle: 2
      connection-timeout: 3000
      max-lifetime: 1800000
```

This is an **illustrative snippet**; never store production passwords in committed source/configs. In real environments, use a secret manager or access-controlled environment and verify the framework loads the right secret.

Key distinctions:

- `maximum-pool-size` caps **the Hikari pool of a single application instance**, not the entire cluster.
- `connection-timeout` limits waiting to borrow a connection; it does **not** cap SQL execution time.
- `max-lifetime` governs physical connection lifespan and must align with DB/proxy/network idle timeouts.
- JDBC URL, TLS verification, username, and driver settings must match the database.
- Frameworks typically auto-configure `DataSource` when dependencies/configs match; do not assume Hikari is always active in every project.

If a `DataSource` bean is registered manually, auto-configuration may back off depending on conditional bean rules. Verify the **actual bean** and running pool count.

## 23. Creating a Pool Manually: Tie Cleanup Directly to the Owner

Plain Java example without a DI framework:

```java
import com.zaxxer.hikari.HikariConfig;
import com.zaxxer.hikari.HikariDataSource;

public final class DataSourceOwner implements AutoCloseable {
    private final HikariDataSource pool;

    public DataSourceOwner(String url, String user, String secret) {
        HikariConfig config = new HikariConfig();
        config.setJdbcUrl(url);
        config.setUsername(user);
        config.setPassword(secret);
        config.setMaximumPoolSize(12);
        config.setConnectionTimeout(3_000L);
        pool = new HikariDataSource(config);
    }

    public HikariDataSource dataSource() {
        return pool;
    }

    @Override
    public void close() {
        pool.close();
    }
}
```

Code using `DataSourceOwner` must ensure:

1. **Only one owner is created per desired scope**, never per request.
2. `pool` is passed to Servlets/services via constructor or a lifecycle-managed registry.
3. Each request calls `getConnection()` and `Connection.close()` (try-with-resources).
4. Once request intake stops and draining finishes, the owner calls `close()` once.
5. If pool creation fails during bootstrap, do not start Tomcat without its required dependency.

Compatible HikariCP/JDBC driver dependencies are required; this snippet does not handle secret rotation or DB failover automatically.

## 24. Two Meanings of `close()`

| Object | What `close()` usually means | Who calls it? |
|---|---|---|
| `Connection` borrowed from pool | Returns the connection lease to the pool | Transaction-handling code |
| `PreparedStatement`, `ResultSet` | Releases statement/result resources | JDBC-using code |
| `HikariDataSource` or pool owner | Closes physical connections and pool threads | Owner of the `DataSource` |
| HTTP client pool | Closes client connections/threads | Owner of the client |
| File/stream | Closes file descriptor or stream | Code owning the handle |
| `ExecutorService` | Use `shutdown()`/`awaitTermination()`, not implicitly `close()` on all APIs/JDKs | Owner of the Executor |

A Servlet must never call `dataSource.close()` on a singleton pool when a request finishes. Conversely, forgetting `connection.close()` on a lease exhausts the pool even under light SQL traffic.

With Spring transactions, let the transaction manager acquire/release connections per framework contract; do not manually commit or close framework-managed connections in ways that break transaction state.

## 25. When Does Embedded Tomcat Need JNDI?

JNDI allows code to look up resources like:

```java
import javax.naming.InitialContext;
import javax.sql.DataSource;

DataSource ds = (DataSource) new InitialContext()
        .lookup("java:comp/env/jdbc/Orders");
```

In external Tomcat, JNDI resources are normally configured by the container from `context.xml` or `server.xml`. With embedded Tomcat, **you must enable naming and register resources** if using Tomcat JNDI; never assume JNDI is active merely because Tomcat libraries are present.

Cases for considering JNDI in embedded mode:

- Migrating a legacy WAR relying on `java:comp/env`.
- Maintaining a standard resource contract across runtimes.
- Integrating components requiring component environment naming.
- Following an external container resource configuration policy.

If a Spring Boot application already injects a framework-managed `DataSource`, adding a second Tomcat JNDI pool just to look "enterprise" brings no benefit. Pick **one ownership model** and stay consistent.

## 26. Tomcat Naming and `ContextResource` in Raw Embedded Mode

Conceptual example for Tomcat 10.x API when compatible JNDI components/DBCP factory are on the runtime classpath:

```java
import org.apache.catalina.Context;
import org.apache.catalina.startup.Tomcat;
import org.apache.tomcat.util.descriptor.web.ContextResource;

public final class NamingSetup {
    public static void configure(Tomcat tomcat, Context context) {
        // Must be done before Context/Server starts.
        tomcat.enableNaming();

        ContextResource jdbc = new ContextResource();
        jdbc.setName("jdbc/Orders");
        jdbc.setType("javax.sql.DataSource");
        jdbc.setAuth("Container");
        jdbc.setProperty("factory",
                "org.apache.tomcat.dbcp.dbcp2.BasicDataSourceFactory");
        jdbc.setProperty("driverClassName", "org.postgresql.Driver");
        jdbc.setProperty("url",
                "jdbc:postgresql://db.internal.example:5432/orders");
        jdbc.setProperty("username", "orders_app");
        jdbc.setProperty("password", "REPLACE_WITH_SECURE_SECRET");
        jdbc.setProperty("maxTotal", "12");

        context.getNamingResources().addResource(jdbc);
    }
}
```

**Important notes when applying:**

- This sample assumes `ContextResource`, `Tomcat.enableNaming()`, and the factory match your Tomcat version; check API/packaging during build.
- Both the JDBC driver and factory must be loadable by the appropriate classloader for the created resource. Never verify only in an IDE: test on the **actual executable JAR/container image**.
- `javax.sql.DataSource` and `javax.naming` belong to Java SE; **do not rename to `jakarta.sql`/`jakarta.naming`** when using Tomcat 10.x/Jakarta Servlet.
- Never store production credentials in Java source or logs; the example password is a placeholder.
- With Spring Boot, enabling JNDI via Tomcat customization must happen before Context initialization and is more complex than standard Spring `DataSource` config; do not drop this raw snippet straight into a Boot bean.

After startup, verify `java:comp/env/jdbc/Orders` lookup and borrow/return a connection to confirm the resource works.

## 27. Shared JNDI Resources via `GlobalNamingResources`

Tomcat can register a resource at server scope and create a `ResourceLink` so a Context sees the global resource.

Diagram:

```mermaid
flowchart TD
    T[Embedded Tomcat Server] --> G[GlobalNamingResources: jdbc/SharedOrders]
    G --> L1[Context A: ResourceLink jdbc/Orders]
    G --> L2[Context B: ResourceLink jdbc/Orders]
    L1 --> A[WAR /orders-A]
    L2 --> B[WAR /orders-B]
```

API illustration (verify version/runtime factory capabilities):

```java
import org.apache.catalina.Context;
import org.apache.catalina.startup.Tomcat;
import org.apache.tomcat.util.descriptor.web.ContextResource;
import org.apache.tomcat.util.descriptor.web.ContextResourceLink;

public final class GlobalDataSourceSetup {
    public static void link(Tomcat tomcat, Context context,
                            ContextResource sharedResource) {
        // Naming must be enabled before Tomcat starts.
        tomcat.enableNaming();
        tomcat.getServer().getGlobalNamingResources()
                .addResource(sharedResource);

        ContextResourceLink link = new ContextResourceLink();
        link.setName("jdbc/Orders");
        link.setGlobal("jdbc/SharedOrders");
        link.setType("javax.sql.DataSource");
        context.getNamingResources().addResourceLink(link);
    }
}
```

`sharedResource` must be configured with name `jdbc/SharedOrders` and a valid factory/credentials/driver. This illustration **does not automatically guarantee a single shared physical pool** for every factory; verify `singleton`/factory semantics, `ObjectName`, pool instance count, and lifecycle for your Tomcat version.

A shared pool lowers potential connection count yet introduces **noisy-neighbor risk**: Context A exhausting the pool slows down Context B. Avoid global resources across applications needing independent quotas, credentials, or transaction policies.

## 28. JNDI Scope Differs from Spring Singletons

Commonly confused scopes:

- `Context.getNamingResources().addResource(...)`: resource in the component environment of **one Context**.
- `GlobalNamingResources`: resource registered at Tomcat Server level.
- `ResourceLink`: local name inside a Context referencing a global resource.
- `@Bean` singleton: one bean **inside a Spring `ApplicationContext`**.
- `ServletContext.setAttribute`: object shared **among components inside one `ServletContext`**.
- `static`: state tied to **the classloader that loaded the class**, not a singleton across all WARs or all JVMs.

In Spring Boot running one web application in one JVM, a Spring singleton `DataSource` normally satisfies sharing across services/repositories. JNDI `ResourceLink` is mainly useful when genuinely hosting **multiple Contexts** needing separate naming contracts.

In a multi-node cluster, **neither a Tomcat global JNDI resource nor a Spring singleton shares in-memory objects across nodes**.

## 29. Classloaders and Dependencies When Using JNDI in Embedded Mode

External Tomcat normally separates `Common ClassLoader` and `WebappClassLoader` with libraries in `$CATALINA_BASE/lib` and `WEB-INF/lib`. With embedded Tomcat, JAR packaging and the launcher determine actual classloaders:

- Raw Tomcat embedded from a normal Java classpath may expose app-level libraries depending on bootstrap design.
- Spring Boot executable JARs use custom loaders/nested JARs; never assume they behave like `CATALINA_BASE/lib`.
- The Tomcat JNDI factory must be able to load the JDBC driver and resource provider in the proper classloader.
- Two versions of a driver/pool across classloaders can cause `ClassCastException`, `ClassNotFoundException`, or messy cleanup.
- Long-lived static registries/threads inside libraries can pin classloaders across test/redeploy cycles of a Context.

To verify: confirm classes/resources load in the **real packaged artifact**, test JNDI lookup and DB connections in CI/staging, and check logs and pool counts. Never add duplicate JARs indiscriminately to mask classloading errors.

## 30. A Shared Executor: Benefits and Risks

An `ExecutorService` can be shared across multiple service tasks or async actions, provided clear bounds exist:

- Thread count and queue depth.
- Permitted task types.
- Deadline/cancellation policies.
- Task exception handling and metrics.
- Context propagation (such as trace/security) with cleanup.
- Shutdown sequencing and await/grace periods.
- Separating latency-critical workloads from heavy background tasks when needed.

```mermaid
flowchart LR
    S[Services / Scheduled Jobs] --> E[Shared bounded Executor]
    E --> T1[Worker 1]
    E --> T2[Worker 2]
    E --> Q[Bounded task queue]
```

Never share an unbounded global Executor for both request-critical work and batch reporting. A slow job can occupy every worker; that creates **intra-JVM noisy-neighbor contention**, similar to a shared JNDI pool. Consider **bulkheads** by workload criticality.

## 31. Spring-Managed Executor and Lifecycle

A common approach is configuring an Executor bean:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
public class WorkerPoolConfiguration {
    @Bean(name = "ordersWorkerExecutor")
    public ThreadPoolTaskExecutor ordersWorkerExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(16);
        executor.setQueueCapacity(100);
        executor.setThreadNamePrefix("orders-worker-");
        executor.setWaitForTasksToCompleteOnShutdown(true);
        executor.setAwaitTerminationSeconds(20);
        return executor;
    }
}
```

This is a **Spring configuration example**, not a direct replacement for the Tomcat Connector worker pool. Spring manages the bean lifecycle per convention/implementation once registered; verify shutdown behavior in your framework version.

If defining custom worker settings, bind them via `@ConfigurationProperties` and validate ranges/queues. Never call `new ThreadPoolTaskExecutor()` per request. Do not allow unbounded queues when traffic bursts can outpace processing speed.

## 32. Tomcat Connector Executor and Application Task Executor Are Different Things

Tomcat can use an `org.apache.catalina.Executor` for Connector request processing. Spring or your application code has its own `ExecutorService` for jobs/async business logic. They **are not automatically the same pool**.

| Pool | Typical owner | Workload |
|---|---|---|
| Tomcat Connector/Service Executor | Tomcat/framework server factory | HTTP request processing and Connector work |
| Spring `ThreadPoolTaskExecutor` | Spring `ApplicationContext` | `@Async`, configured service background tasks |
| `ScheduledExecutorService` | Application/framework | Scheduled jobs and timers |
| JDBC connection pool | `DataSource`/framework/Tomcat naming | Borrowing physical DB connections |
| HTTP client connection pool | HTTP client bean | Outbound network connections |

If an HTTP request waits on a future submitted to a saturated application Executor, increasing Tomcat `maxThreads` will not fix the root cause. Measure **each pool/queue** and assign deadlines per task class.

## 33. Shared Schedulers Must Not Duplicate Across Replicas

Inside one embedded Tomcat JVM, a singleton scheduler may make sense. When scaling out:

```text
1 JVM -> 1 scheduler instance
5 replicas -> potentially 5 scheduler instances
```

If every scheduler runs "generate daily billing report", business operations get duplicated.

Solutions depending on requirements:

- Move scheduled jobs into a dedicated worker service.
- Use a safely designed distributed lock with leases/timeouts.
- Use durable queues/brokers and consumer groups.
- Use leader election or transactional/idempotent database job claiming.
- Allow duplicate runs only if operations are **idempotent**.

Never treat `@Scheduled`/singleton beans as global cluster singletons. A process restart can re-trigger jobs; ownership and retry semantics must account for failure modes.

## 34. HTTP Clients and Caches Are Also Shared Resources

When multiple services inside an app call downstream endpoints:

- Create a shared HTTP client/pool with connection limits, idle timeouts, TLS, and retry policies.
- Share it via DI instead of creating a new client per request.
- Close executors/sockets/clients when the owner stops.
- Carefully manage cookies, auth tokens, and tenant isolation; never store mutable per-user request headers in a global singleton.
- Track active/idle/leased connections, retry counts, and p95/p99 latency.

Similarly, a singleton cache needs:

- Entry count or memory size caps.
- TTL/expiry/eviction policies.
- Isolation when caching user/tenant-scoped data.
- Invalidation strategies when multiple replicas update shared data.
- Avoid using local caches as the source of truth if losing a node loses business data.

"Sharing" reduces initialization overhead; it **does not remove the need for bounds or access controls**.

## 35. Never Hold Resources in Unbounded Static Global Registries

Dangerous pattern:

```java
public final class BadGlobalRegistry {
    // Easily retains pools and old ClassLoaders when lifecycle is unclear.
    public static Object dataSource;
    public static Object executor;
}
```

Problems:

- Unclear who creates/closes resources and when.
- Unit tests can leak state across runs unintentionally.
- If the registry lives in a long-lived classloader, it pins objects from unloaded apps.
- Race conditions when multiple Contexts write the same field.
- Impossible to enforce component-level access controls.
- Hard to clean up on hot reload/redeploy.

Solution: use an owner object/DI bean with **clear lifecycle and scope**, injecting dependencies via constructor. If a truly process-wide resource is needed, use reference counting/ownership policies or a manager with explicit start/stop contracts instead of static setters.

## 36. Embedded Tomcat and Resource Lifecycles

```mermaid
sequenceDiagram
    participant Main as Main / Framework
    participant T as Embedded Tomcat
    participant R as Owned Resources
    participant LB as Proxy / Orchestrator
    Main->>R: Create pool, Executor, clients
    Main->>T: Configure Connector and Context
    Main->>T: start()
    T-->>LB: Ready after actual initialization
    LB->>T: Route requests
    LB->>T: Stop routing (drain)
    Main->>T: Graceful stop
    Main->>R: Close owned resources
    Main->>T: destroy / cleanup
```

This is a **conceptual sequence**, not a fixed per-bean shutdown order across all frameworks. In practice:

- Stop accepting new requests.
- Allow in-flight requests to finish within a reasonable deadline.
- Stop new schedulers/consumers or switch them to drain mode.
- Close outbound clients/JDBC pools once no tasks still depend on them.
- Stop/destroy Tomcat and clean up files/threads per ownership.

Closing the `DataSource` **before** active requests commit/roll back causes errors. Conversely, waiting forever for all WebSocket connections to close prevents the JVM from ever exiting. Define a **termination grace period** and concrete application policy.

## 37. Raw Embedded Tomcat: Designing Controlled Shutdown

When constructing `Tomcat` manually, the app must manage `start()`/`stop()`/`destroy()` and resource ownership. A simple pattern for a long-running service:

```java
import org.apache.catalina.LifecycleException;
import org.apache.catalina.startup.Tomcat;
import java.util.concurrent.CountDownLatch;

public final class ServerRunner {
    public static void run(Tomcat tomcat) throws Exception {
        CountDownLatch forever = new CountDownLatch(1);

        Runtime.getRuntime().addShutdownHook(new Thread(() -> {
            try {
                tomcat.stop();
                tomcat.destroy();
            } catch (LifecycleException error) {
                System.err.println("Tomcat shutdown failed");
            }
        }, "tomcat-stop-hook"));

        tomcat.start();
        forever.await(); // Main thread waits; JVM hook handles shutdown.
    }
}
```

This only illustrates **one shutdown hook pattern**. It does not drain load balancers, handle Windows service signals, or close other resource owners. In Spring Boot apps, rely on the framework lifecycle rather than adding a second shutdown hook competing to stop the server.

In production, service managers/orchestrators enforce a finite **termination budget**. Ensure shutdown hooks run swiftly and enforce force-stop fallbacks past deadlines; never wait indefinitely on background jobs.

## 38. Spring Boot Graceful Shutdown

On supported Spring Boot versions, a common configuration is:

```yaml
server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 30s
```

This directs Spring Boot to coordinate stopping the web server and lifecycle beans per framework behavior. However:

- It does not guarantee every business job or WebSocket session finishes.
- It does not replace readiness/LB drain propagation.
- It cannot know whether a client retried a committed `POST` whose response was lost.
- It does not close resources created outside container/Spring lifecycle management.
- Long timeouts alone cannot fix leaking background workers.

In Kubernetes, coordinate `terminationGracePeriodSeconds`, `preStop`/draining if truly needed, ingress updates, and downstream deadlines. Test stop/restart under **active requests** rather than only hitting a health endpoint while idle.

## 39. `@PreDestroy`, `DisposableBean`, and Bean Destroy Methods

In Spring/Jakarta, common lifecycle choices:

```java
import jakarta.annotation.PreDestroy;
import org.springframework.stereotype.Component;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

@Component
public class BackgroundWorkerOwner {
    private final ExecutorService executor =
            Executors.newFixedThreadPool(4);

    @PreDestroy
    public void close() {
        executor.shutdown();
        try {
            if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        } catch (InterruptedException interrupted) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}
```

`@PreDestroy` is invoked when Spring beans/contexts clean up per framework lifecycle. On older Java EE/Tomcat/Boot versions, annotation namespaces may differ.

If `@Bean(destroyMethod="close")` is set on a custom resource, **do not** also call `close()` independently from multiple other beans. Have a single owner while dependents receive the resource via injection so shutdown ordering stays deterministic.

## 40. Config Immutability and Hot Reload: Classify First

Not every setting should be reloaded at runtime:

| Configuration type | Examples | Typical safe change method |
|---|---|---|
| JVM startup | `-Xmx`, GC, truststore options | Process restart |
| Connector/network | Port, protocol, SSL Connector config | Rolling restart unless live API reload verified |
| Resource pool size | Hikari max pool or HTTP client limits | Management API when supported, or controlled resource recreation |
| Business feature flag | Enable/disable a feature | Versioned config store/feature-flag service |
| Request threshold | Quotas/rate limits | Controlled atomic snapshot/reload |
| Secrets | DB passwords, API tokens, certs | Secret rotation protocol per resource/driver |
| Schema/config migration | Session/JSON/DB schema | Versioned changes with backward compatibility |

A config file changing on disk **does not automatically mean** embedded Tomcat re-read it. Process environment variables injected at container start likewise do not update inside a running JVM when ConfigMaps/Secrets change in the orchestrator.

To reduce risk, prefer **immutable boot-time config + rolling restarts** for Connector, ThreadPool, and `DataSource` settings unless runtime reload is genuinely required and tested.

## 41. Atomic Snapshots When Dynamic Config Is Truly Needed

When business thresholds require hot updates, publish an immutable snapshot via `AtomicReference`. This is not a way to live-mutate Connector properties:

```java
import java.util.concurrent.atomic.AtomicReference;

public final class RatePolicyHolder {
    public record RatePolicy(int requestsPerSecond, boolean enabled) {
        public RatePolicy {
            if (requestsPerSecond < 1) {
                throw new IllegalArgumentException(
                        "requestsPerSecond must be positive");
            }
        }
    }

    private final AtomicReference<RatePolicy> current =
            new AtomicReference<>(new RatePolicy(100, true));

    public RatePolicy snapshot() {
        return current.get();
    }

    public void update(RatePolicy validated) {
        current.set(validated);
    }
}
```

Benefits: each request sees a consistent snapshot, avoiding torn reads across mutable fields from multiple sources. Yet **you must manage update sources, authentication, versioning, auditing, rollbacks, and validation**. Updating a policy on one node does not update others; cluster-wide config distribution is required.

Never expose a public API accepting JSON and overwriting app config directly without authentication/authorization and change control.

## 42. Secrets and Sensitive Configuration

Sensitive items involved:

- Database usernames/passwords and JDBC driver options.
- TLS private keys, truststores, and keystore passwords.
- Session signing keys, OAuth client secrets, and API tokens.
- JMX/Actuator/exporter credentials.
- HTTP client mTLS materials.

Principles:

1. Never hardcode secrets in source, committed `application.yml`, or container images.
2. Never print full effective configs to logs, exception messages, or `/actuator/env`.
3. Use secret managers/mounted secrets/env per policy with least-privilege read access.
4. Audit file permissions and check whether co-located host/pod processes can read secrets.
5. Support rotation without triggering connection storms.
6. Identify which resources must recreate/reconnect to pick up rotated secrets.
7. Protect heap dumps, JFR, thread dumps, and diagnostic endpoints exposing sensitive metadata.
8. Never send credentials over plain internal HTTP if your threat model mandates TLS/mTLS.

**Secret rotation is not merely swapping a value in a config object**. For instance, a JDBC pool holds existing physical connections; the pool or driver may require controlled reconnect/recreation lifecycles.

## 43. TLS, Reverse Proxy, and Forwarded Headers

When embedded Tomcat runs behind a reverse proxy, clarify where TLS terminates:

**TLS termination at proxy:**

- Public requests use HTTPS; backend traffic may use internal HTTP.
- Tomcat must learn the external scheme/host/port via a trusted forwarding mechanism.
- Never trust `X-Forwarded-Proto`/`X-Forwarded-For` directly from clients outside the trust boundary.
- Cookies and redirects must reflect the public scheme/host, especially `Secure` cookies and OAuth redirects.
- Proxy/backend timeouts and keep-alives must align.

**End-to-end TLS to Tomcat:**

- Embedded Connector requires keystore/certificate/truststore and version-specific SSL config.
- Certificate rotation may require Connector reload or rolling restart.
- Secret files need proper permissions and lifecycles.
- Align cipher/protocol policies across proxy, Tomcat, and clients.

In Spring Boot, use `server.ssl.*` or customizers only when framework properties fall short. With raw embedded APIs, SSL config via `SSLHostConfig`/Connector APIs depends on Tomcat version; never merely set `scheme="https"` and assume traffic is encrypted.

## 44. Running Multiple Instances and Avoiding Conflicts

In integration tests, a single JVM may spin up multiple embedded Tomcat instances. Separate:

- HTTP ports — two Connectors cannot bind the same host:port.
- `baseDir`/work/temp directories.
- JNDI naming scopes and resource registrations.
- `ApplicationContext`/Webapp Context lifecycles.
- Executor threads and thread names.
- `DataSource` pool names, JMX MBean names, and DB connection budgets.
- Singleton/static state, if any exists.
- Logs/temp files and post-test cleanup.

Tests can use OS-assigned ephemeral ports instead of hardcoding 8080. In Spring Boot, use `@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)` to test a real web server; never assume a fixed port works in parallel CI runs.

Upon test completion, the framework or test harness must close `ApplicationContext`/Tomcat; otherwise lingering threads, ports, and files cause flaky tests.

## 45. Kubernetes ConfigMap/Secret and Configuration Updates

Container deployments commonly supply data via `ConfigMap`/`Secret` as environment variables or mounted volumes. Both have distinct semantics:

- **Environment variables** are fixed at process start; updating a `ConfigMap`/`Secret` does not update `System.getenv()` inside a running JVM.
- **Mounted volume files** propagate eventually via kubelet (barring mounts like `subPath`), yet the application will not reload them automatically without file watchers/refresh logic.
- **Spring Cloud/config providers** can add refresh support when properly integrated, though this is not a built-in default of embedded Tomcat.
- Kubernetes rolling restarts apply new secrets/configs deterministically for Connector/`DataSource` startup configs.

Good practice versions configuration, tracks digests/builds, and performs rolling rollouts so nodes A and B never diverge unintentionally. For TLS cert/DB secret rotations, test windows where old and new credentials coexist.

## 46. Logging and Observing Effective Configuration Safely

At startup, log **non-sensitive metadata**:

```text
service=orders-service
environment=production
config_revision=cfg-2026-11-28
tomcat_port=8080
connector_protocol=http-nio
max_threads=160
max_connections=2000
db_pool_type=HikariCP
db_pool_max=12
shutdown_grace_seconds=30
```

Never log:

- Raw `System.getenv()` or the full Spring `Environment`.
- JDBC URLs containing credentials, DB passwords, or OAuth tokens.
- Keystore/truststore passwords, private keys, or session signing secrets.
- Arbitrary `ServletContext` attributes or JNDI environment dumps.
- Unsanitized/unauthenticated `/actuator/env` outputs.

Verify in reality via:

1. Startup logs confirming bound port and application readiness.
2. JMX `Catalina:type=ThreadPool,*` or Executor MBeans confirming worker limits.
3. JDBC pool active/max metrics.
4. JVM flags (if needed) and container CPU/RAM budgets.
5. Health/readiness and request smoke tests on the actual node.
6. Comparing expected config revision against actual runtime metadata.

**Never treat a config file sitting on disk as proof that settings were applied.**

## 47. Shared Resources and Capacity Planning When Scaling Out

Each embedded Tomcat process typically owns its own resources. For example:

```text
3 pods × 12 JDBC connections/pod = 36 potential DB connections.
Rolling update maxSurge=1:
4 pods × 12 = 48 connections at possible peak.

8 application worker threads per pod × 4 pods
= 32 worker threads total across replicas (if identically configured).
```

These figures represent *potential* limits, not actively utilized connections. Never use max pool size as a direct predictor of throughput.

Account additionally for:

- Old and new replicas overlapping during rollouts.
- Multiple `ApplicationContext`s/Context versions inside one JVM.
- Background jobs and auxiliary JDBC pools.
- Session caches and outbound client pools.
- Database max connections reserved for migrations/monitoring/ops.
- Startup bursts when pods simultaneously initialize pools.

**Spring singletons are per `ApplicationContext`**, so scaling replicas multiplies connection/thread footprints. "Sharing" inside one JVM does not solve cluster-wide budgets.

## 48. When Do You Truly Need a Resource Shared Across Nodes?

Sharing **data or coordination** across multiple embedded Tomcat instances usually requires an out-of-JVM service:

| Need | Typical approach |
|---|---|
| Consistent session state across nodes | Stateless tokens or external session store/replication |
| Business data | Database/shared durable store |
| Shared cache | Redis/distributed cache with TTL/consistency policy |
| File uploads | Object storage/shared file service |
| Non-duplicate background jobs | Durable broker/queue, leader election, distributed lock |
| Distributed configuration | Config service/versioned deployments with rollouts |
| Feature flags | Feature-flag service with audit/authorization |
| Service coordination | Orchestrator/service discovery |

Never try sharing a Java `Connection` or `ExecutorService` object across the network via serialization. Those objects belong to a single process and hold local lifecycle/network handles.

## 49. Managing Access Control on Shared Resources

A singleton pool or client shared by multiple components needs clear access boundaries:

- Multiple tenants sharing a `DataSource`: tenant filtering/schema selection and connection state resets must be verified.
- Shared HTTP client: never put one user's auth token into mutable global headers.
- Shared cache: namespace keys so user A never reads user B's entries.
- Shared Executor: quotas/bulkheads so one job cannot starve all threads/queues.
- JNDI Global Resource: every Context given a `ResourceLink` shares one pool; enforce ACLs/quotas.
- Management/Actuator/JMX: grant read-only metrics access to monitoring systems; never expose admin operations to the Internet.

**Resource sharing is not only a performance technique**—it is also an isolation and security decision. When business domains have differing SLAs, separate pools/Executors per use case can be safer than one huge global pool.

## 50. Layer-by-Layer Configuration Troubleshooting

| Symptom | Possible cause | Where to check |
|---|---|---|
| `BindException: Address already in use` | Port occupied, multiple embedded instances on same port | OS listeners, `server.port`, embedded bootstrap |
| Tomcat listens on wrong address | Unexpected default bind or env override | Effective Connector address and network namespace |
| `server.tomcat.threads.max` has no effect | Customizer override, wrong Boot version, or shared Executor | Property sources, factory customizers, JMX |
| Boot `java -jar` ignores `CATALINA_OPTS` | Entrypoint does not read external Tomcat env vars | JVM process args/entrypoint |
| `NameNotFoundException` on `jdbc/...` | JNDI naming disabled, resource/link missing | `enableNaming()`, Context naming resources |
| `ClassNotFoundException` for JDBC driver | Factory/classloader cannot see driver | Executable packaging, dependency tree from build |
| Two pools exist for one DB | Auto-config + manual bean/JNDI | Bean graph, MBeans, DB connection counts |
| DB connections grow per request | `DataSource` created per request | Constructor/DI scope, pool lifecycle |
| Threads remain alive after shutdown | Executor/scheduler/HTTP client not closed | `@PreDestroy`, thread dump, process lifecycle |
| Repeated WAR/test reloads grow heap/Metaspace | Static/`ThreadLocal`/classloader/resource leak | Retained references, thread and class counts |
| Volume config file changed, app unchanged | App lacks reload mechanism | Config source/update policy, restart |
| DB secret rotated yet new connections fail | Pool still holds old credentials | Secret revision, pool rebuild/reconnect |
| Liveness green yet readiness fails | Startup dependency unready, app rejects traffic | Readiness state, DB/cache, deployment |
| One service starves shared Executor | Unbounded queue or missing bulkhead | Active/queue/reject metrics |
| TLS redirects to HTTP | Forwarded headers mishandled | Trusted proxies, scheme/host/cookie config |
| One pod holds more WebSockets than peers | Connection affinity and long-lived sockets | Per-node connection/session metrics |
| `OutOfMemoryError` after raising pool/threads | Native/heap footprint exceeds limit | JVM/cgroup memory, thread/direct buffer metrics |
| Startup fails on bad property | Fail-fast validation working as designed | Sanitized config key/error, deployment revisions |

When troubleshooting, trace **config source → effective value → owner/component → lifecycle → observed behavior**. Never tweak multiple settings simultaneously and guess which flag mattered.

## 51. Common Mistakes in Embedded Tomcat

1. **Creating two Tomcat instances**: Spring Boot already owns the server while code calls `new Tomcat()`.
2. **Giving every Servlet its own `DataSource` pool**: balloons DB connections and complicates closing.
3. **Using unbounded static fields for resources**: leaks classloaders and test state.
4. **Closing a shared pool from a request**: breaks borrowing for all concurrent requests.
5. **Forgetting `Connection.close()`** assuming the pool reclaims it immediately.
6. **Confusing Tomcat's Connector Executor with app `@Async` Executors**.
7. **Setting `maxThreads` too high** without budgeting JDBC/DB capacity.
8. **Assuming JNDI is enabled** in raw embedded Tomcat.
9. **Assuming updating a `ConfigMap` automatically reloads the JVM**.
10. **Using `CATALINA_OPTS` like standalone Tomcat** for every executable JAR.
11. **Passing secrets via CLI flags** and logging `VM.command_line`.
12. **Exposing `/actuator/env` or JMX RMI publicly**.
13. **Skipping drain/close on `SIGTERM`** and leaking pools across shutdown.
14. **Passing in the IDE, failing in the packaged executable JAR** due to classloader/dependency layout.
15. **Treating per-JVM singletons as cluster singletons**, running scheduled jobs repeatedly.

Most issues are avoided by three principles: **one owner**, **one config source with clear precedence**, and **one verified cleanup lifecycle**.

## 52. Lab 1: Passing Environment Variables into Raw Embedded Tomcat

**Environment:** JDK 17, Tomcat 10.1-compatible embed dependencies, permitted staging/lab host; no production secrets.

1. Create `HttpSettings` and `SettingsLoader` as in the examples above.
2. Create `Tomcat` with dedicated lab `baseDir`/`docBase`.
3. Read and validate `HTTP_PORT`, `HTTP_MAX_THREADS`, and `HTTP_MAX_CONNECTIONS`.
4. Apply parameters before `tomcat.start()` and register `/orders/health`.
5. Run on loopback and send an HTTP GET to confirm.
6. Inspect the OS port and `ThreadPool` MBean/effective settings.
7. Change `HTTP_PORT` and **restart the process**; confirm the listener changes accordingly.
8. Pass an invalid port value and confirm startup fails fast clearly.
9. Test an already-occupied port to observe `BindException` and cleanup.
10. Stop Tomcat and verify threads/ports/temp directories are closed/cleaned.

Expected outcome: understand **config flowing from source → validation → Connector → runtime**, and that startup-only settings do not change dynamically when environment variables change externally.

## 53. Lab 2: Spring Boot Properties and Customizers

1. Prepare a Spring Boot Servlet app using embedded Tomcat.
2. Configure `server.port` and `server.tomcat.threads.max` in staging YAML.
3. Run the app and capture startup logs/`ThreadPool` MBean.
4. Override `SERVER_PORT` via env or CLI per supported property source.
5. Use `WebServerFactoryCustomizer` for a property like `maxKeepAliveRequests` needed by your test.
6. Verify the callback runs and the property takes effect at runtime.
7. Intentionally supply two differing values across sources for one setting and observe precedence/overrides.
8. Consolidate back to **a single source of truth** and document the convention.
9. Enable graceful shutdown in staging and stop while handling a brief request.
10. Confirm no listening sockets or worker threads remain after application close.

Avoid writing customizers for settings where Spring Boot already provides verified standard properties.

## 54. Lab 3: One DataSource, Multiple Services, One Owner

1. Provision a test database with a least-privilege account.
2. Configure **one** Hikari `DataSource` bean or one `DataSourceOwner` in a raw app.
3. Create two services/repositories receiving that **same** `DataSource` via constructor.
4. On each request, borrow a `Connection` using try-with-resources.
5. Observe active/idle/total DB connections under moderate load.
6. Intentionally test creating a pool per request **only inside a strictly bounded lab** to observe overhead and pool counts.
7. Restore single ownership and verify connection counts no longer grow with request count.
8. Stop the app and verify pool and background threads clean up.
9. Restart and verify no duplicate old pool exists.
10. Re-measure in a simulated multi-replica setup to observe total connection budgets.

Never use a production database or trigger unbounded connection storms.

## 55. Lab 4: Distinguishing JNDI Resources and Spring Beans

1. Prepare raw embedded Tomcat with naming enabled before `start()`.
2. Register Context-level `jdbc/Orders` with an available factory and JDBC driver.
3. Look up `java:comp/env/jdbc/Orders` and run `SELECT 1` on a test DB.
4. Observe resource lifetime, factory class, and connection pool metrics.
5. In a separate Spring Boot app, configure a Spring-managed `DataSource` and inject it into two services.
6. Compare startup, secret management, dependency packaging, and shutdown semantics.
7. **Do not** run both a Hikari pool and a JNDI pool in the same app unless intentionally testing that setup.
8. Stop/restart each app and confirm the owner closes the resource.
9. Record exact property names for each pool implementation and pool counts.
10. Pick the model fitting operational goals rather than habit.

Check Tomcat/JNDI factory APIs for your version; the lab goal is understanding scope and ownership, not forcing every environment onto JNDI.

## 56. Lab 5: Config Reload and Resource Lifecycles

1. Set up a staging app with immutable boot settings for Connector and `RatePolicyHolder` for a business threshold.
2. Log current config revision/port/rate limit (without secrets).
3. Update `RatePolicy` through an authenticated, versioned internal channel; observe new requests using the new snapshot.
4. Edit the file containing `server.port` on disk **without restarting**; confirm Tomcat does not change ports merely from the disk edit.
5. Perform a rolling restart to apply the new Connector setting.
6. Verify in-flight requests, LB draining, and graceful shutdown.
7. Send requests to a non-ready backend and verify the proxy stops routing to it.
8. Confirm schedulers/Executors/`DataSource` close under their rightful owners.
9. Use metrics/ThreadCount/DB connections to spot leftover resources.
10. Roll back the revision and document the safe procedure.

Run in staging; never expose config-mutation endpoints to the Internet.

## 57. Production Rollout Procedure

1. **Inventory:** identify raw Tomcat vs. Spring Boot, Tomcat/JDK/framework versions, packaging, and owners.
2. **Config contract:** list keys, types, defaults, precedence, validation, sensitivity, and whether restart is needed.
3. **Resource inventory:** `DataSource`, JNDI, Executor, schedulers, HTTP clients, caches, listeners, and scope of each.
4. **Capacity budget:** compute worker/queue/connection/buffer maxima, native memory, and cluster-wide DB connection totals.
5. **Security:** secret sources, TLS/trust, network binding, forwarded headers, management endpoint ACLs.
6. **Staging:** boot smoke tests, fail-fast on invalid config, DB integration, JNDI naming if used, shutdown/drain.
7. **Packaging check:** run the exact executable JAR/container image being deployed, not only the IDE.
8. **Canary:** deploy one instance, verify effective port/Connector, pools, metrics, readiness, and error rates.
9. **Gradual rollout:** across nodes/pods, accounting for `maxSurge`/old+new pool overlap.
10. **Graceful shutdown:** stop routing, finish active requests, close resources per lifecycle.
11. **Observe:** compare before/after throughput, p95/p99, JMX, JDBC waits, heap/threads/FDs, restart errors.
12. **Rollback:** retain compatible configs, images, secret revisions, and schema compatibility; revert if SLOs degrade.
13. **Postmortem/learning:** update config ownership and runbooks whenever drift or leaks appear.

Changing `server.port`, JVM flags, or Connector protocols generally requires runtime recreation/rolling restarts; avoid ad-hoc hot reloads for unsupported components.

## 58. Production Checklist

- [ ] Know exactly who initializes embedded Tomcat: raw `Tomcat` or Spring Boot.
- [ ] Clear configuration contract covering sources, precedence, defaults, and validation.
- [ ] Configuration parsed once into typed/immutable settings where appropriate.
- [ ] Startup config never read from env/files per HTTP request.
- [ ] Every Connector/Context setting has a single owner, never silently overridden by a customizer.
- [ ] JVM flags set in executable JAR/container entrypoint rather than relying on `CATALINA_OPTS`.
- [ ] Startup configs applied before Tomcat `start()`; effective values verified.
- [ ] `baseDir`/`docBase`/temp/log paths have proper permissions, capacity, and cleanup.
- [ ] `maxThreads`/Executor/`maxConnections`/`acceptCount` sized to real capacity and SLOs.
- [ ] `DataSource`/HTTP client/Executor each have **one owner** scoped to `ApplicationContext`/Context/server.
- [ ] `Connection` leases returned via try-with-resources; never shared across requests.
- [ ] Application-owned pools/Executors/schedulers/clients closed on shutdown.
- [ ] Never create pools or thread schedulers per Servlet/request.
- [ ] Spring singletons not mistaken for global cluster singletons across replicas.
- [ ] `ServletContext` attributes used strictly within Context scope.
- [ ] When using JNDI, naming enabled and resource/factory/JDBC driver in the proper classloader.
- [ ] No accidental duplicate DB pools from running Spring + JNDI together.
- [ ] `GlobalNamingResources`/`ResourceLink` evaluated for shared quotas and noisy-neighbor risk.
- [ ] Shared resources built concurrency-safe without mutable per-user state.
- [ ] Scheduled jobs prevented from running concurrently across replicas when disallowed.
- [ ] Secrets kept out of Git/logs/unprotected heap dumps; rotation plan tested.
- [ ] Forwarded headers trusted only from trusted proxies; TLS/cookies match scheme.
- [ ] `ConfigMap`/Secret reload semantics understood; rollouts used instead of assuming hot reload.
- [ ] Readiness/liveness and graceful drain for in-flight requests implemented.
- [ ] JMX/Actuator/metrics endpoints non-public or protected by authentication/ACLs.
- [ ] Per-node labels for config revision/build and metrics for pools/threads/connections/errors.
- [ ] CI/staging tests run against the **actual packaged artifact** with shutdown/cleanup checks.
- [ ] Canary, rollback, and backward-compatible migration strategies ready for datasource/schema changes.

## 59. Self-Check Questions

1. What is the biggest difference in configuration and lifecycle between embedded Tomcat and external Tomcat?
2. Why does `CATALINA_OPTS` usually have no effect on a Spring Boot executable JAR?
3. At which stage must a setting like `server.port` be applied?
4. What bugs does immutable configuration prevent when multiple Servlets share settings?
5. When should you prefer `server.tomcat.*` vs. `WebServerFactoryCustomizer`?
6. Why should you never instantiate `new Tomcat()` in an app where Spring Boot already builds an embedded server?
7. How do `ServletContext` attributes differ in scope from Spring singletons and JVM static fields?
8. Why does `javax.sql.DataSource` keep `javax` even when the Servlet namespace is `jakarta.servlet`?
9. When does raw embedded Tomcat require `enableNaming()`?
10. What problems do `ContextResource` and `ContextResourceLink` solve?
11. Does a Server-level global resource automatically share the same physical pool across every factory?
12. Why should you never create a `DataSource` inside each request handler's constructor?
13. How do `Connection.close()` and `HikariDataSource.close()` differ?
14. How can a shared Executor cause noisy-neighbor issues across service tasks?
15. Why is the Tomcat Connector Executor not the Spring `@Async` Executor?
16. Does a Spring `@Scheduled` singleton guarantee a single job execution across the whole cluster?
17. Which resources must be cleaned up during shutdown to avoid classloader/thread leaks?
18. Why might updating a `ConfigMap` fail to update config in a running JVM?
19. How do you reload a business policy atomically without disrupting Connector lifecycle?
20. When rotating a DB password, what step may a pool holding old connections require?
21. Which factors decide between JNDI vs. Spring-managed `DataSource`?
22. How do you verify effective properties rather than just reading `application.yml`?
23. Scaling out to 4 pods with max pool 12 each, how many potential DB connections must you budget for that group?
24. When Tomcat stops, why must requests drain before closing the `DataSource`?
25. When encountering `BindException`, `NameNotFoundException`, and pool timeouts, which layers do you inspect?

## 60. Conclusion

With **embedded Tomcat**, the application or framework owns not only business logic, but also **passing configuration into the servlet container and managing resource lifecycles**. You need a configuration flow with clear sources, precedence, validation, and **effective values**; apply each property to the JVM, Connector, Context, or Spring beans at its appropriate lifecycle phase. In raw embedded Tomcat, bootstrap code creates and configures `Tomcat`; in Spring Boot, prefer `server.*`, `@ConfigurationProperties`, and properly scoped customizers over spawning extra servers.

For shared resources, the core principle is **sharing the thread-safe factory/pool while letting each request borrow its own lease**. `DataSource`, Executors, HTTP clients, schedulers, caches, and JNDI resources require clear owners and cleanup; Spring singletons, `ServletContext`, global JNDI, and process statics **are not cross-cluster shared resources**. Secret rotation, hot reload, graceful drain, and scale-out behavior must be verified against the real implementation/runtime rather than assuming disk edits automatically propagate to the JVM.

A well-operated embedded Tomcat **boots from valid configuration, shares resources safely, bounds concurrency, releases resources on shutdown, and explains its state through metrics and logs**, avoiding config drift, connection leaks, duplicate pools, and unexpected shutdown failures in production.

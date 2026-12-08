# Tomcat in the Spring Boot Servlet Model

**Spring Boot** helps build Java applications that can start and operate with minimal manual configuration. When an application uses **Spring MVC on top of Jakarta Servlet**, **Apache Tomcat** is typically the default Servlet container in Spring Boot's traditional web model. Tomcat accepts HTTP connections, decodes requests, manages Servlet request/response objects, executes the Filter chain and sessions, and dispatches requests to Spring MVC's `DispatcherServlet`. Spring MVC continues routing to controllers, invoking business services, handling exceptions, and writing responses through the Servlet API.

Therefore, saying "Spring Boot handles HTTP" or "Tomcat handles HTTP" is each only true for **one part of the architecture**. Spring Boot is the platform for bootstrapping, configuring, and managing the application; Spring MVC is the web framework; Tomcat is the servlet engine and HTTP server/container. A slow request might be caused by the Connector running out of worker threads, the JDBC pool running out of connections, a controller calling a downstream service for too long, or JSON serialization; you must know **which component owns which function** to configure and troubleshoot accurately.

This lesson introduces the end-to-end architecture, auto-configuration, the embedded Tomcat initialization point, ServletContext, DispatcherServlet, filters/listeners, request threads, Servlet async, security, sessions, error handling, JAR/WAR packaging, external Tomcat, TLS/proxies, logs/metrics, health checks, performance, testing, and production scenarios. The examples use **Spring Boot 3.x, Jakarta Servlet, and Tomcat 10.1**, with Java 17 or later. **Actual versions may differ** depending on the Spring Boot BOM and deployment type; do not assume every Spring Boot version embeds the same Tomcat version or supports the same configuration properties.

## 1. Learning Objectives

After this lesson, learners can:

1. Place Tomcat, Jakarta Servlet, Spring MVC, and Spring Boot in their correct positions within Java web architecture.
2. Explain why adding `spring-boot-starter-web` typically activates embedded Tomcat.
3. Describe the lifecycle from `SpringApplication.run()` until the Connector is ready to serve.
4. Trace a request through the Connector, Servlet filters, `DispatcherServlet`, controller, and response.
5. Distinguish between embedded JAR configuration and a WAR running on external Tomcat.
6. Understand `TomcatServletWebServerFactory`, `ServletContextInitializer`, and registration beans.
7. Distinguish worker threads, servlet async, Connector timeouts, and business latency.
8. Configure context path, Connector threads, sessions, TLS, forwarded headers, access logs, and health monitoring at the right layer.
9. Identify classpath/Jakarta migration errors, 404, 405, 500, 502/504, session, and performance issues.
10. Create integration tests running real Tomcat and a production deployment checklist.

## 2. Layered Model: Who Is Responsible for What?

| Component | Primary Responsibility | Does Not Handle Directly |
|---|---|---|
| **Java/JVM** | Runtime, threads, heap, GC, JIT, sockets via libraries | Mapping Spring MVC routes |
| **Tomcat Connector/Coyote** | Accepting and processing HTTP protocol, socket I/O, request parsing | Selecting business controllers |
| **Tomcat Catalina/Servlet container** | Context, Servlet, Filter, Listener, Session Manager, Valve | Understanding `@RestController` annotations on its own |
| **Jakarta Servlet API** | Contracts for `ServletRequest`, `HttpServletResponse`, `Filter`, `HttpSession` | Providing full framework dependency injection |
| **Spring MVC** | `DispatcherServlet`, handler mapping/adapter, binding, validation, view/JSON, exception resolution | Managing Tomcat threads, TLS Connector |
| **Spring Framework** | IoC/DI, beans, transaction/AOP, application context | Packaging an executable JAR itself |
| **Spring Boot** | Autoconfiguration, starters, external config, embedded server bootstrap, Actuator | Replacing the Servlet container when running Servlet MVC |
| **Application code** | Controllers, domain services, persistence, API contracts | Ignoring lifecycle ownership and resource limits |

A Spring MVC application usually uses Tomcat even if the developer does not directly declare an `HttpServlet` class. `DispatcherServlet` is itself a Servlet under the Jakarta Servlet contract; Spring MVC only performs deeper processing **after Tomcat hands the request into the Servlet pipeline**.

## 3. Architecture Diagram of an HTTP Request

```mermaid
flowchart TB
    B["Browser / API Client"]
    LB["Reverse proxy / Load balancer"]
    TCP["Tomcat Connector<br/>HTTP parser / socket / protocol"]
    VALVE["Tomcat Engine/Host/Context Valves"]
    FILTER["Jakarta Servlet FilterChain"]
    DISPATCH["Spring MVC DispatcherServlet"]
    MAP["HandlerMapping / HandlerAdapter"]
    CTRL["Controller + Service"]
    DB["JDBC / downstream APIs"]
    RES["HttpServletResponse"]
    B --> LB --> TCP --> VALVE --> FILTER --> DISPATCH --> MAP --> CTRL --> DB
    DB --> CTRL --> DISPATCH --> RES
    RES --> TCP --> LB --> B
```

This is a logical model. Tomcat also has the Mapper, Wrapper pipeline, servlet async dispatch, and error handling; in a normal request, the Servlet filter chain is determined by URL mapping/dispatcher type, and not every Valve can be treated as running like a Filter.

Systems often also have Nginx, an ingress controller, a CDN, or an API gateway in front. **A 504 response generated by a proxy** does not mean the application returned HTTP 504, and **the proxy terminating the connection does not mean the thread or transaction on the Tomcat side automatically aborts**.

## 4. How the Spring MVC Servlet Stack Differs from Spring WebFlux

| Criterion | Spring MVC / Servlet | Spring WebFlux |
|---|---|---|
| HTTP framework | Servlet MVC, `DispatcherServlet` | Reactive web stack, `DispatcherHandler` |
| Common container/server | Embedded Tomcat, Jetty, external Servlet container | Reactor Netty by default when using the reactive starter; capable of running on other supported servers |
| Application model | Usually synchronous programming on servlet threads; supports async | Reactive Publisher, event-loop/nonblocking when used properly |
| Request mapping | `@RestController`, `@GetMapping` | Also has annotation/controller or functional routes |
| Blocking JDBC | Usually used with bounded connection/thread pools | Must avoid blocking on the event loop; manage offloading if forced to use |
| Tuning | Tomcat Connector/Executor/Servlet async | Reactive client/server event loops, backpressure |

If both `spring-boot-starter-web` and `spring-boot-starter-webflux` are on the classpath, **do not infer from the presence of WebFlux JARs that the application has switched to Reactor Netty**. Spring Boot typically selects MVC when both stacks are present under certain default configurations. You must verify `WebApplicationType`, actual auto-configuration, and startup logs.

This lesson covers only the **Spring MVC Servlet stack running on Tomcat**. You can use `WebClient` as an HTTP client in an MVC application; the presence of WebClient does not automatically turn the incoming server into WebFlux.

## 5. Why Does starter-web Typically Pull In Tomcat?

For a Spring Boot 3.x application using Gradle, dependencies can be simple:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
}
```

Through the dependency graph managed by Spring Boot dependency management/BOM, `spring-boot-starter-web` typically includes:

- Spring MVC and related web components.
- The embedded Tomcat starter (`spring-boot-starter-tomcat`).
- JSON/validation libraries to the extent that the version/starter actually provides them; do not assume every validator is present in every version.
- Logging and Spring Boot infrastructure via transitive starters.

Do not manually add a `tomcat-embed-core` version different from the version managed by the BOM, unless compatibility has been evaluated. Accidentally having both `javax.servlet` and `jakarta.servlet` API versions on the classpath can cause `NoClassDefFoundError`, `ClassCastException`, or deployment failures.

**A starter is a set of dependencies and conventions; by itself it is not a Tomcat process.** Tomcat is created when the Boot application starts the Servlet web context.

## 6. Minimal Application Running Spring MVC on Tomcat

A minimal Spring Boot application:

```java
package com.example.orders;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@SpringBootApplication
public class OrdersApplication {
    public static void main(String[] args) {
        SpringApplication.run(OrdersApplication.class, args);
    }
}

@RestController
class StatusController {
    @GetMapping("/api/status")
    public String status() {
        return "OK";
    }
}
```

When dependencies, the build plugin, and runtime configuration match, the application starts embedded Tomcat, registers Spring MVC's `DispatcherServlet`, and routes GET `/api/status`.

Verify in a development environment:

```bash
curl -i http://127.0.0.1:8080/api/status
```

If you receive `HTTP 200`, Tomcat has accepted and routed the request to the endpoint. Do not treat this test as sufficient for production health: it does not verify auth, datasource, sessions, thread saturation, TLS, or downstream dependencies.

## 7. What Does SpringApplication.run() Do?

In a typical Servlet application, the process at a conceptual level is:

1. `main()` calls `SpringApplication.run()`.
2. Spring Boot infers or receives the web application type (**SERVLET**).
3. Spring creates, configures, and refreshes the appropriate application context for a servlet web app.
4. Auto-configuration applies conditions based on classpath, beans, properties, and runtime type.
5. Spring Boot creates a `ServletWebServerFactory` if an embedded server is being used.
6. The factory creates embedded Tomcat with a Context/Connector and required components.
7. Boot registers `DispatcherServlet`, filters, listeners, servlet registration beans, and initializers according to the lifecycle.
8. The web server completes startup/binding and begins accepting HTTP requests.
9. Application runners, readiness, and related events occur according to the Spring Boot lifecycle.

```mermaid
flowchart TD
    MAIN["main()"]
    BOOT["SpringApplication.run()"]
    TYPE["Servlet application context"]
    AUTO["Conditional auto-configuration"]
    FACTORY["TomcatServletWebServerFactory"]
    TOMCAT["Embedded Tomcat + Connector"]
    CTX["ServletContext registration"]
    MVC["DispatcherServlet"]
    READY["Application ready / HTTP serving"]
    MAIN --> BOOT --> TYPE --> AUTO --> FACTORY --> TOMCAT --> CTX --> MVC --> READY
```

This diagram is **not the exact callback schedule of every Boot version**, especially because Servlets/Filters can be initialized lazily depending on configuration and events occur at different milestones. What matters is that factory/registration configurations must be provided **before the embedded server completes startup**.

## 8. How Does Auto-Configuration Decide to Create Tomcat?

Spring Boot uses conditional auto-configuration classes. In the Servlet model, conditions typically involve:

- Compatible Servlet/Spring MVC/Tomcat classes present on the classpath.
- Web application type determined to be Servlet.
- No other user-declared `ServletWebServerFactory` bean present.
- Presence or absence of servlet/dispatcher/registry beans per auto-config conditions.
- Properties under `server.*` and `spring.mvc.*`.

A small adjustment to dependencies or a custom bean can change the auto-configuration outcome. For example, manually creating a `TomcatServletWebServerFactory` bean may prevent Boot from using the default factory as before; that is why **when you only want to add a Valve, you should usually use `WebServerFactoryCustomizer`** instead of replacing the entire factory.

To investigate, inspect the condition evaluation report or enable an appropriate debug level in staging. Do not take version or class location details from one specific Spring Boot version and assume another version shares the same implementation.

## 9. What Role Does TomcatServletWebServerFactory Play?

`org.springframework.boot.web.embedded.tomcat.TomcatServletWebServerFactory` is the integration point between Spring Boot and embedded Tomcat. It creates and configures Tomcat within the API supported by that Spring Boot version.

It can be customized using `WebServerFactoryCustomizer`:

```java
package com.example.orders.config;

import org.springframework.boot.web.embedded.tomcat.TomcatServletWebServerFactory;
import org.springframework.boot.web.server.WebServerFactoryCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class TomcatConfig {

    @Bean
    WebServerFactoryCustomizer<TomcatServletWebServerFactory>
            tomcatCustomizer() {

        return factory -> {
            factory.setContextPath("/shop");
            factory.addConnectorCustomizers(connector -> {
                connector.setProperty("connectionTimeout", "10000");
            });
        };
    }
}
```

This is an **illustrative** example: a real application should prefer `server.servlet.context-path` and `server.tomcat.*` properties when the feature is already supported by Boot. If both properties and a customizer configure the same setting, the order of customizers may determine the effective value; verify at runtime.

Capabilities the factory can provide, depending on version:

- Configuring Context path and Connector.
- Adding Context Valves and Context customizers.
- Customizing the protocol handler via a Connector customizer.
- Registering SSL and relevant Tomcat-specific components.
- Integrating lifecycle with Spring Boot.

**In a WAR deployed to standalone Tomcat, Spring Boot does not create the external server's Connector**, so this customizer does not automatically change the port, TLS, or thread pool in `server.xml`.

## 10. Boot Properties: Port, Address, and Context Path

Example `application.properties` for **embedded Tomcat**:

```properties
spring.application.name=orders-web
server.address=127.0.0.1
server.port=8080
server.servlet.context-path=/shop
```

Accessing the example endpoint above becomes:

```text
http://127.0.0.1:8080/shop/api/status
```

Distinguish:

- `server.address`: default Connector bind address per Boot configuration, if supported.
- `server.port`: listening port of the embedded web server.
- `server.servlet.context-path`: prefix of the web application Context; **it does not change `@GetMapping("/api/status")` into a `/shop/api/status` mapping**; that URL is the result of combining the Context path and route.
- `spring.mvc.servlet.path`: may affect the DispatcherServlet mapping path, which differs from the Context path and requires checking other endpoints.
- A reverse proxy may add a path prefix and rewrite URLs; do not infer directly from the URL the browser sees.

When running in a container, binding `127.0.0.1` only allows connections from within that network namespace; the platform needs bind/access according to topology. Do not use a loopback config if a proxy/ingress needs to connect to the Pod via Pod IP without a suitable sidecar/proxy in the same namespace.

## 11. Connector and Coyote: Where HTTP Enters the JVM

Tomcat consists of two commonly referenced logical parts:

- **Coyote:** HTTP connector/protocol processing; reading, parsing requests, writing responses, and managing connections.
- **Catalina:** servlet container engine; managing Engine/Host/Context/Wrapper, Filters, Valves, Servlet lifecycle, and sessions.

Conceptual path:

```text
TCP socket
  → HTTP Connector / Coyote processor
  → Catalina pipeline / Mapper
  → Web application Context
  → Servlet filter mappings
  → Spring DispatcherServlet
  → Controller method
```

Do not confuse "the Connector has 200 worker threads" with "the application can process 200 database queries simultaneously." The JDBC thread pool, HTTP client pool, downstream limits, and queues may be much smaller. Connection count, request concurrency, and busy worker thread count **are not the same metric**.

## 12. DispatcherServlet Is Spring MVC's Front Controller

`org.springframework.web.servlet.DispatcherServlet` is an `HttpServlet` implementing the **Front Controller** pattern: centrally receiving requests handed to the Servlet by Tomcat and dispatching them to Spring MVC components.

Typical collaborators:

| Spring MVC Component | Job |
|---|---|
| `HandlerMapping` | Finds the appropriate handler/controller for the request |
| `HandlerAdapter` | Executes the handler, handles method signatures |
| `HandlerMethodArgumentResolver` | Binds path/query/header/body/principal to arguments |
| `HttpMessageConverter` | Reads/writes bodies such as JSON/text/binary by media types |
| `HandlerExceptionResolver` | Converts exceptions into model/response/status according to rules |
| `ViewResolver` | Selects view templates when the app renders MVC-style HTML |

```mermaid
flowchart TD
    REQUEST["Tomcat → DispatcherServlet"]
    HANDLER["HandlerMapping"]
    ADAPTER["HandlerAdapter"]
    CONTROLLER["@RestController / @Controller"]
    BODY["HttpMessageConverter / ViewResolver"]
    ERROR["HandlerExceptionResolver"]
    RESPONSE["Tomcat HttpServletResponse"]
    REQUEST --> HANDLER --> ADAPTER --> CONTROLLER
    CONTROLLER --> BODY --> RESPONSE
    CONTROLLER --> ERROR --> RESPONSE
```

Spring Boot typically auto-registers `DispatcherServlet` and sets up default mappings in an MVC application. If you register a second `DispatcherServlet` or change mappings, you must know which Servlet each request enters. Servlet path configuration, static resources, and Actuator endpoints can be affected.

## 13. Example of Request Binding, Validation, and JSON Response

A controller handling GET by path:

```java
package com.example.orders.web;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class OrderController {

    @GetMapping("/api/orders/{orderId}")
    public ResponseEntity<OrderSummary> find(
            @PathVariable long orderId) {

        if (orderId <= 0) {
            return ResponseEntity.badRequest().build();
        }

        OrderSummary summary =
            new OrderSummary(orderId, "CONFIRMED");
        return ResponseEntity.ok(summary);
    }

    public record OrderSummary(long id, String status) {}
}
```

To focus on the HTTP path, the example uses mock data instead of a real `OrderService`; a production system needs authentication, per-order authorization, data validation, and persistence.

Processing flow:

1. Tomcat parses the HTTP request.
2. The Servlet FilterChain and security filters (if present) run according to mapping.
3. `DispatcherServlet` selects `@GetMapping`.
4. Spring binds `orderId` from the URL as type `long`.
5. The controller returns `ResponseEntity<OrderSummary>`.
6. The appropriate `HttpMessageConverter` converts the DTO to JSON.
7. Tomcat writes status/headers/body via the response and socket.

If you send `GET /api/orders/not-a-number`, the request may be rejected during **binding/conversion** before the controller method is invoked. Do not attribute every HTTP 400 to `if (orderId <= 0)`.

## 14. Filters: Still Jakarta Servlet Before Spring MVC

Even when using Spring Boot, Servlet `Filter`s are still managed/placed into the `FilterChain` by the container. Common functions:

- Authentication/authorization via Spring Security integration.
- CORS/security headers at the appropriate extension point.
- Correlation ID/logging with sensitive data restrictions.
- Encoding, compression, or policy-driven request wrappers.
- Rate limiting/throttling when designed according to cluster topology.

Example Filter for a request ID:

```java
package com.example.orders.web;

import jakarta.servlet.Filter;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.ServletRequest;
import jakarta.servlet.ServletResponse;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;
import java.util.UUID;

public final class RequestIdFilter implements Filter {

    @Override
    public void doFilter(ServletRequest request,
                         ServletResponse response,
                         FilterChain chain)
            throws IOException, ServletException {

        String id = UUID.randomUUID().toString();
        request.setAttribute("requestId", id);

        if (response instanceof HttpServletResponse http) {
            http.setHeader("X-Request-ID", id);
        }

        chain.doFilter(request, response);
    }
}
```

The example generates the ID server-side, avoiding trusting raw client-supplied headers. If using MDC/ThreadLocal, you must clear it in `finally` and handle async propagation. A Filter may be invoked across multiple threads; do not hold per-request state in instance fields.

## 15. Registering a Filter in Spring Boot

With the embedded Servlet stack, `FilterRegistrationBean` lets you specify mapping, order, and dispatcher types:

```java
package com.example.orders.config;

import com.example.orders.web.RequestIdFilter;
import jakarta.servlet.DispatcherType;
import org.springframework.boot.web.servlet.FilterRegistrationBean;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

import java.util.EnumSet;

@Configuration
public class FilterConfig {

    @Bean
    FilterRegistrationBean<RequestIdFilter> requestIdFilter() {
        FilterRegistrationBean<RequestIdFilter> registration =
            new FilterRegistrationBean<>(new RequestIdFilter());

        registration.addUrlPatterns("/api/*");
        registration.setDispatcherTypes(
            EnumSet.of(DispatcherType.REQUEST));
        registration.setAsyncSupported(true);
        registration.setName("requestIdFilter");
        registration.setOrder(10);

        return registration;
    }
}
```

**Do not simultaneously** use RegistrationBean and `@Component`/`@WebFilter` auto-registration for the same Filter without an explicit design: double execution can easily occur.

Spring registration order is not identical to order inside the Spring `SecurityFilterChain`. If writing an authentication-related Filter, integrate it via the proper Spring Security extension point rather than setting a registration order and assuming the filter is safe.

## 16. Listeners and ServletContext/Session Events

Jakarta Servlet Listeners help observe lifecycle without processing every request through the Filter chain. Example:

```java
package com.example.orders.web;

import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;

public final class BootContextListener
        implements ServletContextListener {

    @Override
    public void contextInitialized(ServletContextEvent event) {
        event.getServletContext()
            .log("ServletContext initialized");
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        event.getServletContext()
            .log("ServletContext destroyed");
    }
}
```

Registering through Spring Boot:

```java
import org.springframework.boot.web.servlet.ServletListenerRegistrationBean;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ListenerConfig {
    @Bean
    ServletListenerRegistrationBean<BootContextListener>
            contextListener() {
        return new ServletListenerRegistrationBean<>(
            new BootContextListener());
    }
}
```

`ServletContextListener` differs from `ApplicationReadyEvent`, `@PostConstruct`, and `SmartLifecycle`: they belong to different lifecycle systems. Do not use a per-replica Context listener to perform "cluster-wide once-only" side effects such as charging payments or DB migrations without distributed coordination.

## 17. ServletContextInitializer and Dynamic Registrations

Spring Boot allows registering Servlet components using `ServletContextInitializer`. Example registering a specific servlet:

```java
import jakarta.servlet.ServletRegistration;
import org.springframework.boot.web.servlet.ServletContextInitializer;
import org.springframework.context.annotation.Bean;

@Bean
ServletContextInitializer diagnosticServletRegistration() {
    return context -> {
        ServletRegistration.Dynamic servlet =
            context.addServlet("diagnosticServlet",
                new DiagnosticServlet());

        if (servlet == null) {
            throw new IllegalStateException(
                "Servlet is already registered");
        }
        servlet.addMapping("/internal/diagnostic");
        servlet.setLoadOnStartup(1);
    };
}
```

This is a **snippet** assuming `DiagnosticServlet` already exists and resides in an appropriate configuration class. The `/internal/diagnostic` servlet path needs network/auth protection or should only be enabled in staging; do not expose administrative endpoints publicly.

A Servlet can be Spring MVC's `DispatcherServlet` or a standalone Servlet. However, adding a new Servlet manually can cause URL mapping collisions or different precedence from default; you should understand clearly why a second Servlet is needed.

## 18. Embedded Tomcat Valve: A Container-Specific Mechanism

A Tomcat `Valve` belongs to the Catalina pipeline, distinct from a Servlet Filter. Valves can sit at the Engine, Host, Context, or Wrapper level; built-in Valves exist for access logs, proxy IPs, and error reporting.

In Spring Boot embedded Tomcat, you can add a Context Valve:

```java
package com.example.orders.config;

import org.apache.catalina.valves.AccessLogValve;
import org.springframework.boot.web.embedded.tomcat.TomcatServletWebServerFactory;
import org.springframework.boot.web.server.WebServerFactoryCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AccessLogCustomizer {

    @Bean
    WebServerFactoryCustomizer<TomcatServletWebServerFactory>
            addAccessLog() {
        return factory -> {
            AccessLogValve valve = new AccessLogValve();
            valve.setDirectory("logs");
            valve.setPrefix("access.");
            valve.setSuffix(".log");
            valve.setPattern("%h %t \"%r\" %s %b %D");
            factory.addContextValves(valve);
        };
    }
}
```

**Important note about the pattern string:** the `pattern` value in **Java code** must use Java escaping (here `\"`), not the XML entity `&quot;`. When translating configuration between Java code and XML, you must change escaping to match the language holding the string.

If you only need access logs, **prefer Spring Boot's `server.tomcat.accesslog.*`** when supported. Do not simultaneously enable Boot's default access log mechanism and add another `AccessLogValve` to the same pipeline unintentionally, as this can produce duplicate log entries.

## 19. Java and XML Represent the Access Log Pattern Differently

In Java code, double quotes inside a string literal are escaped with a backslash:

```java
AccessLogValve valve = new AccessLogValve();
valve.setDirectory("logs");
valve.setPrefix("access.");
valve.setSuffix(".log");
valve.setPattern("%h %t \"%r\" %s %b %D");
factory.addContextValves(valve);
```

In a Tomcat XML configuration snippet, if the attribute is enclosed in double quotes, you must use the XML entity `&quot;`:

```xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="access."
       suffix=".log"
       pattern="%h %t &quot;%r&quot; %s %b %D"/>
```

Both versions pass **the exact same actual pattern value** to `AccessLogValve`. Do not copy XML escaping verbatim into a Java String or vice versa.

`%r` logs the request line and may contain sensitive query strings, tokens, or personal data if the application puts data in the URL. A redaction policy and retention limits are needed; do not treat access log patterns as safe by default in every application.

## 20. Servlet Threads: How a Synchronous Request Uses Resources

With a blocking controller:

```java
@GetMapping("/api/stock/{sku}")
public StockResponse stock(@PathVariable String sku) {
    return stockService.queryDatabase(sku);
}
```

Tomcat typically assigns a worker thread to execute request processing through Spring MVC and business code. If `queryDatabase` waits too long for a JDBC connection/SQL, the worker may be held for that duration.

Examples of limits that commonly need coordination:

| Resource | Example Limit | Scope |
|---|---:|---|
| Tomcat worker threads | 200 | Number of request processing threads per Connector/Executor config |
| Tomcat max connections | 8,192 | Socket connections managed by the Connector |
| HTTP accept backlog | 100 | Pending connection requests waiting to be accepted, OS-dependent |
| JDBC pool max | 20 | Maximum concurrent DB connections from the pool |
| Downstream HTTP pool | 50 | Connections or tasks to dependent services per client |
| Servlet async executor | Application-bounded | MVC/Servlet async tasks |

These numbers are **illustrative**, not general production recommendations. If the DB pool has only 20 connections and 200 worker threads call the DB concurrently, the actual bottleneck may be the pool/DB; increasing workers to 1,000 may simply cause more requests to wait.

## 21. Spring Boot Tomcat Properties You Should Understand

Example configuration **for an embedded server**, which must be adjusted by version:

```properties
server.tomcat.threads.max=200
server.tomcat.accept-count=100
server.tomcat.max-connections=8192
server.tomcat.connection-timeout=10s
server.tomcat.mbeanregistry.enabled=true
```

Meaning:

- `threads.max`: processing thread limit on the Connector unless governed by a shared executor or other configuration.
- `accept-count`: affects backlog when connection limits are reached, depending on OS and Connector.
- `max-connections`: number of HTTP connections managed by the Connector, not request throughput.
- `connection-timeout`: wait for incoming HTTP request reading stages per Tomcat Connector semantics, **not a total deadline for the controller**.
- `mbeanregistry.enabled`: when supported, lets embedded Tomcat register MBeans needed for certain Tomcat metrics.

Some properties are renamed, removed, or have their defaults changed across Boot versions. **Verify actual configuration properties** before rollout; do not assume every value in examples is supported identically across all Boot versions.

If a shared Tomcat `Executor` is configured, thread properties on the Connector may no longer be the sole deciding source.

## 22. Tomcat Timeouts Do Not Replace JDBC/HTTP Client Timeouts

A common mistake is increasing `server.tomcat.connection-timeout` to fix requests slowed to 30 seconds by the DB. In reality:

```text
Client → Connector (read request)
      → Filter + DispatcherServlet
      → Service code
      → HikariCP getConnection() wait
      → JDBC query / DB lock wait
      → HTTP downstream call
      → JSON response
```

Different limits are needed:

- Connector timeout for the incoming request.
- Application deadline, when required by business logic.
- JDBC pool acquisition timeout.
- JDBC query/statement/transaction timeout.
- Downstream HTTP connect/read/response timeout.
- Proxy upstream read/send timeout.
- Servlet async lifecycle timeout if the request is async.

An HTTP client timeout **does not guarantee downstream side effects have rolled back**; for POST/write transactions, idempotency/reconciliation is needed on retries. Avoid letting a Spring Boot Controller keep a database transaction open while calling a slow HTTP dependency without a valid reason.

## 23. Servlet Async, Spring MVC Callable, and DeferredResult

The Spring MVC Servlet stack supports asynchronous processing with types such as `Callable<T>` and `DeferredResult<T>`. When configured properly, a request can be switched to Servlet async mode and the HTTP worker thread released while waiting for another task.

Example `Callable`:

```java
import java.util.concurrent.Callable;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class AsyncReportController {

    @GetMapping("/api/report-preview")
    public Callable<String> reportPreview() {
        return () -> {
            // Illustration: runs on an executor managed by Spring MVC.
            return "report-ready";
        };
    }
}
```

Key points:

- `Callable` runs on **a different executor**; it does not turn a blocking operation into nonblocking I/O.
- The executor must have bounded threads/queue/capacity; do not rely on unbounded threads.
- A Servlet async timeout can expire the response while the slow task keeps running if there is no cancellation.
- `DeferredResult` fits when the result arrives from a callback/event, but timeout/error and memory retention must be handled.
- Configure `spring.mvc.async.request-timeout` when supported by the version, alongside an application-managed executor.
- Async redispatch may invoke Filters with `DispatcherType.ASYNC` if registered.

Do not confuse Spring MVC async with **reactive WebFlux** or with the Tomcat HTTP Connector using NIO: those are different layers.

## 24. MVC Async Timeout and Bounded Task Executor

Illustrative configuration example for MVC async requests:

```properties
spring.mvc.async.request-timeout=2s
```

When an executor is needed for async work, for example:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.AsyncTaskExecutor;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.web.servlet.config.annotation.AsyncSupportConfigurer;
import org.springframework.web.servlet.config.annotation.WebMvcConfigurer;

@Configuration
public class MvcAsyncConfiguration implements WebMvcConfigurer {

    @Override
    public void configureAsyncSupport(AsyncSupportConfigurer configurer) {
        ThreadPoolTaskExecutor executor =
            new ThreadPoolTaskExecutor();

        executor.setCorePoolSize(8);
        executor.setMaxPoolSize(16);
        executor.setQueueCapacity(100);
        executor.setThreadNamePrefix("mvc-async-");
        executor.initialize();

        configurer.setTaskExecutor(executor);
        configurer.setDefaultTimeout(2_000L);
    }
}
```

**Lifecycle warning:** the snippet illustrates how to attach an executor, but creating the executor inside the method leaves its ownership/destroy lifecycle unmanaged by Spring as a bean. For production, declare **`ThreadPoolTaskExecutor` as a Spring bean** with a shutdown policy and inject it into `WebMvcConfigurer`; add a bounded queue and rejection strategy.

Limits 8/16/100 are only assumptions. Do not use "async" to accept unbounded work; when the queue is full, fail fast or apply backpressure instead of accumulating requests past their deadline.

## 25. Sessions and HttpSession in Spring MVC

Spring MVC uses the same **HttpSession** managed by the Tomcat Servlet container:

```java
import jakarta.servlet.http.HttpSession;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class SessionController {

    @GetMapping("/api/session")
    public String currentSession(HttpSession session) {
        session.setAttribute("theme", "dark");
        return "session-created-or-reused";
    }
}
```

When a controller requests an `HttpSession` parameter, the framework/container may create a session as needed; design stateless APIs if state is unnecessary, and call `request.getSession(false)` when you only want to check for an existing session.

A session does not live in separate "Spring Boot memory": state is typically held in the heap by the Tomcat Manager or a configured Manager/store. Large session attributes, `byte[]` uploads, or entity graphs will grow the heap and burden replication.

With multiple replicas, a sticky LB only solves routing; preserving sessions after node failure requires replication/a shared store or stateless design. Do not assume Spring Boot `@RestController` makes requests stateless if application code or Spring Security still creates sessions.

## 26. Spring Security Is Also a Filter Integration

On the Servlet stack, Spring Security typically integrates via a `DelegatingFilterProxy` in the container Filter chain, delegating to the security filter chain inside the Spring ApplicationContext.

```mermaid
flowchart LR
    TOMCAT["Tomcat Servlet FilterChain"]
    DELEGATE["DelegatingFilterProxy"]
    SECURITY["Spring Security FilterChainProxy"]
    MVC["DispatcherServlet"]
    CONTROLLER["Controller"]
    TOMCAT --> DELEGATE --> SECURITY --> MVC --> CONTROLLER
```

Key points:

- Spring Security filters must run with the proper mapping/order to handle authentication, authorization, CSRF, and session policy.
- A custom `FilterRegistrationBean` is not equivalent to a filter added to `SecurityFilterChain`.
- `@RestController` does not automatically secure an endpoint.
- When deploying behind a reverse proxy, sanitize forwarded headers and restrict trusted sources.
- Actuator security may change when the application defines a custom `SecurityFilterChain`, so always verify actual endpoint exposure.

Do not remove security just to make metrics, health, or a reverse proxy work; define rules appropriate for platform monitoring and business APIs.

## 27. Spring MVC Exception Handling vs. Tomcat Error Page

Errors can originate at multiple layers:

| Where the Error Occurs | Example | Potentially Involved Component |
|---|---|---|
| Connector | Invalid HTTP request line, header exceeds limit | Tomcat protocol/Connector |
| Servlet Filter | CSRF/auth rejection, body read error | Filter/security exception handling |
| Handler mapping | Route/method not found | Spring MVC mapping/error handling |
| Argument binding | Wrong path variable type, JSON parse error | Spring MVC argument/message conversion |
| Controller/service | Business exception/SQL error | `@ControllerAdvice`, exception resolvers |
| Response writing | Broken pipe/client disconnect | Tomcat/Servlet output stream, logs |
| Proxy | Upstream timeout/reset | Nginx/ingress/LB returns 502/504 |

Example `@RestControllerAdvice`:

```java
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class ApiErrorHandler {

    @ExceptionHandler(IllegalArgumentException.class)
    ResponseEntity<ApiError> invalidInput(
            IllegalArgumentException exception) {
        return ResponseEntity.status(HttpStatus.BAD_REQUEST)
            .body(new ApiError("INVALID_INPUT"));
    }

    record ApiError(String code) {}
}
```

Do not return raw `exception.getMessage()` or stack traces to clients, as they can leak SQL, classpath, or user information. If an exception occurs **before DispatcherServlet**, `@ControllerAdvice` may not handle it; locate the actual error layer.

## 28. Embedded JAR or External WAR: Architectural Choice

| Aspect | Executable JAR, Embedded Tomcat | WAR, External Tomcat |
|---|---|---|
| Packaging | JAR containing app and embedded server libraries | WAR containing webapp; server runtime provided externally |
| Process | Usually one Boot app/process | One Tomcat JVM can host multiple WARs |
| Port/TLS | Boot embedded properties/factory and proxy | External Tomcat Connector config |
| Tomcat Upgrade | Via updating Boot BOM/build artifact | Via container upgrade process |
| Lifecycle | Spring Boot manages embedded web server | External container manages ServletContext/Connector |
| JVM memory | Belongs to the Boot process | Shared with other WARs in the same Tomcat |
| Isolation | Usually separate process/container per app | Classloader isolation, but shared process resources |
| Scaling | Increase service replicas | Increase Tomcat/WAR deployment instances and LB |
| Operational ownership | App/platform team per microservice model | Container ops team + application team |

Neither option is universally best. Embedded JARs are often convenient for independent deployment, per-artifact versioning, and container orchestration. External Tomcat can fit organizations that centralize server administration, provided dependency isolation and shared resources are controlled.

**Both run on Tomcat**; do not describe a WAR as "without Tomcat" or an executable JAR as "not using Servlet."

## 29. Building an Executable JAR with Gradle

Illustrative Gradle Kotlin DSL configuration for a Boot 3.x application; plugin versions must align with current build policy:

```kotlin
plugins {
    java
    id("org.springframework.boot") version "<BOOT_3_X_VERSION>"
    id("io.spring.dependency-management") version "<COMPATIBLE_VERSION>"
}

group = "com.example"
version = "1.0.0"

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
}

tasks.test {
    useJUnitPlatform()
}
```

**Version placeholders must be replaced with actual compatible versions before running a build**; this is not a Gradle script that can be copied verbatim to build successfully. If an organization uses the Spring Boot plugin to manage the BOM without a separate `io.spring.dependency-management` plugin, the build may differ; what matters is consistent dependency version management.

The executable JAR artifact is typically run as:

```bash
java -jar build/libs/orders-web-1.0.0.jar
```

Do not assume the JAR filename path is exact when a project uses a custom archive name/version. Spring Boot JARs have a dedicated layout and launcher; do not unpack/copy nested libraries and run with an arbitrary classpath without understanding the packaging.

## 30. Building a WAR for External Tomcat

To run a Spring Boot Servlet application inside standalone Tomcat, you typically need:

1. Apply WAR packaging.
2. Provide a `SpringBootServletInitializer` entrypoint.
3. Place the embedded Tomcat starter in dependency scope `providedRuntime` with Gradle following the model supported by Spring Boot.
4. Ensure Tomcat server/Servlet API compatibility with the Spring Boot version and Jakarta namespace.
5. Deploy the WAR under the Context path managed by external Tomcat.
6. Manage `server.xml`, TLS, Manager, logging, and threads on the **external server**, without expecting Boot config to replace them.

Example:

```kotlin
plugins {
    java
    war
    id("org.springframework.boot") version "<BOOT_3_X_VERSION>"
    id("io.spring.dependency-management") version "<COMPATIBLE_VERSION>"
}

dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    providedRuntime("org.springframework.boot:spring-boot-starter-tomcat")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
}
```

This is an illustrative snippet, not a complete Gradle project. With properly configured Spring Boot WAR packaging, an executable WAR can support both `java -jar` and deployment to an external container via the plugin's mechanism; verify `providedRuntime` and server compatibility before promising that one artifact runs in both modes.

Do not simultaneously copy multiple versions of `tomcat-embed-core` or `jakarta.servlet-api` into Common `lib` and the WAR, as this easily causes classloader/version conflicts.

## 31. SpringBootServletInitializer for WAR

An application class can extend `SpringBootServletInitializer`:

```java
package com.example.orders;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.builder.SpringApplicationBuilder;
import org.springframework.boot.web.servlet.support.SpringBootServletInitializer;

@SpringBootApplication
public class OrdersApplication extends SpringBootServletInitializer {

    @Override
    protected SpringApplicationBuilder configure(
            SpringApplicationBuilder application) {
        return application.sources(OrdersApplication.class);
    }

    public static void main(String[] args) {
        SpringApplication.run(OrdersApplication.class, args);
    }
}
```

In external Tomcat, the Servlet container discovers the bootstrap/initializer via supported Servlet/Spring mechanisms to initialize the Spring Boot application context inside the WAR. It **does not invoke `main()` along the same path as a standalone executable JAR** and does not create an external Connector.

With `orders.war` deployed by default under Context `/orders`, the `@GetMapping("/api/status")` endpoint typically appears at `/orders/api/status`. WAR name, Context XML, and deployment descriptors can alter the Context path and must be verified at runtime.

## 32. Some Boot Configurations No Longer Apply in External Tomcat

Commonly confused settings:

| Property/Extension | Embedded JAR | External Tomcat WAR |
|---|---|---|
| `server.port` | Configures the Boot-created server port | Does not change the external Tomcat Connector port |
| `server.tomcat.threads.max` | Customizes embedded Tomcat thread config | Does not automatically alter the shared Tomcat worker pool |
| `server.ssl.*` | Can configure embedded server TLS | Does not automatically configure TLS for external Tomcat |
| `server.servlet.context-path` | Configures embedded Context path | Actual Context path is usually decided by deployment/container |
| `TomcatServletWebServerFactory` bean/customizer | Applies when Boot creates the server | Does not control external Tomcat's `server.xml` |
| `management.endpoints.web.exposure.include` | Selects Actuator endpoints in the app | Still useful for Actuator inside the WAR |
| `spring.mvc.*` | Configures Spring MVC in the app | Can still apply inside the WAR depending on the feature |
| `spring.datasource.*` | When the app owns the pool | Does not replace a container-managed JNDI DataSource |

The effective scope of properties depends on version and topology; not every value is always ignored completely. The key rule is **knowing who owns the server and resource**; parameters belonging to a Boot-created server are not a tool for administering a shared Tomcat.

## 33. Reverse Proxy, TLS, and Forwarded Headers

Production typically has the path:

```mermaid
flowchart LR
    USER["Browser HTTPS"]
    EDGE["Nginx / LB TLS endpoint"]
    TOMCAT["Embedded Tomcat HTTP :8080"]
    MVC["DispatcherServlet + API"]
    USER -->|"HTTPS"| EDGE -->|"Internal HTTP"| TOMCAT --> MVC
```

If TLS terminates at the proxy, Tomcat may see:

- Local connection as HTTP.
- Remote address as the proxy IP.
- Original scheme/host passed via forwarded headers.

Spring Boot provides forwarded-header strategies depending on container/framework, for example the property:

```properties
server.forward-headers-strategy=native
```

**Do not enable a strategy that trusts forwarded headers from untrusted Internet clients.** You must configure the proxy to strip/rewrite headers and set trusted proxy rules matching Tomcat's `RemoteIpValve` or the chosen framework mechanism. If using both mechanisms, avoid double rewriting.

Consequences of misconfiguration:

- Redirects from HTTPS back to HTTP.
- Generated absolute links having wrong host/port.
- `Secure` cookies not set properly.
- Access logs recording proxy IP instead of client IP.
- Security layer trusting spoofed IP headers.
- Incorrect callback/OAuth redirect URIs.

If TLS runs directly on embedded Tomcat, configure `server.ssl.*` and keystore/truststore per runtime version, protect private keys, and never hardcode passwords in Git. External Tomcat uses a separate TLS Connector managed by the container admin.

## 34. HTTP Sessions, Cookies, and Spring Session

An MVC application can choose:

- Stateless token/session policy to reduce server-side state.
- In-memory Tomcat Session Manager.
- Tomcat session replication or persistence per Manager/cluster.
- External session store via Spring Session/Redis or an equivalent provider.

Tomcat holds `HttpSession` instances in the Context's Manager; a `@RestController` can cause a session to be created if it invokes related APIs or if the framework/security requires it.

With sessions in Redis/Spring Session, state can be stored outside the Tomcat heap via the framework mechanism; you must still control serializer, TTL, consistency, security, and Redis downtime. Do not assume `<distributable/>` turns on Redis or automatically makes an app stateless.

Cookie security:

- Appropriate `HttpOnly` and `Secure`.
- `SameSite` matching flows and CSRF policy.
- Rotate session ID after authentication via supported mechanisms.
- Never log raw `JSESSIONID`.
- Set session timeout in the exact right unit and avoid large attributes.

Sessions holding upload bytes or JPA entity graphs can grow the heap even while Tomcat threads sit idle.

## 35. JNDI DataSource vs. Spring-Managed DataSource

In an embedded JAR, Spring Boot can typically manage the DataSource via `spring.datasource.*` and the HikariCP pool when dependencies/auto-config match.

```properties
spring.datasource.url=jdbc:postgresql://db.internal.example.test:5432/orders
spring.datasource.username=orders_app
# Password must come from a secret provider; never commit real secrets.
spring.datasource.hikari.maximum-pool-size=20
spring.datasource.hikari.connection-timeout=1s
```

In external Tomcat, an admin can define a JNDI Resource in Context/GlobalNamingResources. The Boot app accesses it with `spring.datasource.jndi-name` when supported:

```properties
spring.datasource.jndi-name=java:comp/env/jdbc/OrdersDB
```

Differences:

- A Boot/app-created HikariCP pool is usually managed by the Spring lifecycle.
- A Tomcat-created JNDI DataSource/DBCP2 pool has configuration, driver classloader, and lifecycle owned by Tomcat.
- `spring.datasource.hikari.*` does not automatically customize a Tomcat-managed JNDI DBCP2 pool.
- For embedded JNDI, you must separately enable/configure naming resources and context resources when used; JNDI is not enabled automatically just because Spring Boot runs Tomcat.
- Place the JDBC driver JAR in the right classloader for the resource owner; a driver in `WEB-INF/lib` is not necessarily visible to the container's Common classloader.

Connection pool sizing and driver socket/query timeouts must be coordinated with Tomcat worker threads and database capacity.

## 36. Logging: JULI, Application, and Access Logs Are Three Different Sources

A Spring Boot application using Logback/SLF4J in common configurations has **application logs** separate from container logs. Tomcat also uses **JULI** and `AccessLogValve`.

| Source | Content | Typical Owner |
|---|---|---|
| Application Logback | Business events, exceptions, controller/service logs | Spring Boot/app |
| Tomcat JULI | Context/Connector/lifecycle/container events | Tomcat/runtime |
| AccessLogValve | HTTP request summary, status, bytes, duration | Tomcat Valve |
| stdout/stderr | Console handler, `System.out`/`System.err` | Process manager/journald/container runtime |
| Reverse proxy logs | Edge requests/upstream errors/latency | Proxy/platform |

Example enabling access logs for **embedded Tomcat**:

```properties
server.tomcat.accesslog.enabled=true
server.tomcat.accesslog.directory=logs
server.tomcat.accesslog.prefix=access.
server.tomcat.accesslog.suffix=.log
server.tomcat.accesslog.pattern=%h %t "%r" %s %b %D
```

In containers, stdout/stderr is usually collected by the runtime; if `AccessLogValve` still writes to a separate file, a separate mount/collector is required. Do not treat `catalina.out` as a file guaranteed to exist in every Spring Boot executable JAR.

Be careful that `%r` contains the request line and may include sensitive query strings. Do not log Authorization, Cookie, personal data, or raw session tokens; configure proper rotation/retention and read permissions.

## 37. Actuator: Health, Metrics, and Readiness

Spring Boot Actuator exposes operational endpoints:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")
}
```

Example exposure configuration for an internal monitoring environment:

```properties
management.endpoints.web.exposure.include=health,info,metrics,prometheus
management.endpoint.health.probes.enabled=true
management.metrics.tags.application=orders-web
```

Some endpoints:

- `/actuator/health`: health of configured indicators.
- `/actuator/metrics`: list and measurements of registered Micrometer meters.
- `/actuator/prometheus`: Prometheus exposition format if the registry supports it.
- `/actuator/health/liveness` and `/actuator/health/readiness`: health probe groups when enabled/supported by the Boot version.

In a WAR with context `/orders`, URLs may begin with `/orders/actuator/...`. If Boot separates the management port/context in embedded mode, the path differs again.

**Do not expose metrics/actuator publicly to an unprotected Internet.** Health only reflects configured health indicators; `UP` does not guarantee business requests meet SLOs or that Tomcat is not close to exhausting threads.

## 38. HTTP, Tomcat, JVM, and JDBC Metrics

Groups to observe:

| Layer | Signals |
|---|---|
| Spring MVC/HTTP | Request rate, 4xx/5xx, p95/p99 response duration |
| Tomcat Connector | Busy/current threads, current connections, request errors |
| JVM | Heap/nonheap, GC pauses, CPU, live threads, process RSS |
| DataSource | Active/idle/pending JDBC connections, borrow timeouts |
| Downstream HTTP | Client latency, retries, connection pool queue |
| Session | Active sessions, invalidations, creation rate |
| Infrastructure | Proxy upstream latency, 502/504, Pod/container restarts |

Common Micrometer meters have logical names like `http.server.requests`, `jvm.memory.used`, or the `tomcat.*` family, but **not all are always present**. With embedded Tomcat, you may need to enable the MBean registry via:

```properties
server.tomcat.mbeanregistry.enabled=true
```

With external Tomcat, monitor MBeans/process separately because metrics exported by one WAR do not equate to complete container metrics. With multiple WARs in one JVM, JVM memory metrics from two WARs may be **two measurements of the same process**, not additive like two processes.

Prometheus requires the right scrape path/TLS/auth; monitor `up` and scrape duration/cardinality, not just dashboards.

## 39. Graceful Shutdown and Lifecycle in Spring Boot

A container orchestration platform needs to stop sending new requests before stopping the JVM. Embedded Tomcat has its lifecycle managed by Spring Boot and can support graceful shutdown depending on version:

```properties
server.shutdown=graceful
spring.lifecycle.timeout-per-shutdown-phase=30s
```

However, graceful shutdown **does not automatically guarantee**:

- All async tasks finish.
- Background threads and executors no longer hold data.
- Open JDBC transactions commit or roll back cleanly.
- Downstream side effects are not executed twice.
- The proxy stops routing immediately.
- The JVM has enough time upon receiving `SIGTERM` before `SIGKILL`.

Production requires readiness probes, a drain period, bounded executors, idempotency, and per-dependency timeouts/budgets. When a WAR runs on external Tomcat, full server shutdown lifecycle is handled by the admin/container and may affect other WARs; do not infer from `server.shutdown` inside a WAR that it controls the external Tomcat service.

## 40. Integration Tests: MockMvc and RANDOM_PORT Are Not Equivalent

`MockMvc` tests many parts of Spring MVC **without a real HTTP socket/Connector**. It is very useful for controller binding, validation, and MVC filters. However, the following require integration tests with a real embedded Tomcat:

- HTTP Connector parsing, chunked responses, and socket behavior.
- Tomcat-specific Valves.
- TLS/forwarded headers/proxy interaction.
- ServletContext startup/listeners.
- Servlet async redispatch and server timeouts.
- `AccessLogValve` and actual port binding.

Example Spring Boot integration test:

```java
package com.example.orders;

import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.web.client.RestClient;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class TomcatHttpIntegrationTest {

    @LocalServerPort
    int port;

    @Test
    void respondsOverRealHttp() {
        RestClient client =
            RestClient.create("http://127.0.0.1:" + port);

        String result = client.get()
            .uri("/api/status")
            .retrieve()
            .body(String.class);

        assertThat(result).isEqualTo("OK");
    }
}
```

This test assumes `server.servlet.context-path` is not set in the test profile and the `/api/status` route is present. If the context path is `/shop`, the URL must be updated accordingly.

Security/invalid methods/error paths/async/connection tests should be added; a single GET 200 does not prove the entire Tomcat/Spring lifecycle has been tested.

## 41. Diagnosing Startup and Deployment Errors

| Symptom | Common Cause | Investigation Direction |
|---|---|---|
| Port already in use | Two processes binding the same port, unexpected config | Process ports, `server.port`, test profiles |
| Application startup does not create Tomcat | App is non-web/reactive type or missing servlet starter | Dependencies, web application type |
| `NoClassDefFoundError javax.servlet` | Legacy library not yet migrated to Jakarta | Dependencies and Tomcat/Boot compatibility |
| `ClassNotFoundException jakarta.servlet` | Tomcat/Servlet API runtime too old | External Tomcat version, WAR dependencies |
| ServletContext startup failure | Listener/Filter init exception, bean initialization | Logs, conditional configuration |
| WAR deploys successfully but returns 404 | Wrong Context path, servlet mapping, deploy name | Tomcat Manager/Context, URL |
| One URL has two DispatcherServlets/Filters | Duplicate registrations | `web.xml`, beans, annotations, scanning |
| WAR runs as JAR but fails externally | Different packaging/providedRuntime/initializer | WAR layout, `SpringBootServletInitializer` |
| `server.port` has no effect | Running as external Tomcat WAR | External `server.xml` Connector |
| Circular bean dependency | Spring ApplicationContext startup fails | Constructor graphs/config |
| Wrong HTTPS redirect | Proxy forwarded headers/trust or TLS config | LB headers, `RemoteIpValve`, generated URLs |

Confirm the **runtime model first**: is the Java process running an executable JAR, or is a Tomcat service deploying a WAR? Many troubleshooting mistakes happen from editing a WAR's `application.properties` expecting it to alter an external Tomcat Connector.

## 42. Diagnosing Production HTTP and Performance Issues

| Symptom | Suspected Layer | Resolution Direction |
|---|---|---|
| 404 route despite app UP | Context path, DispatcherServlet mapping, proxy rewrite | Request URL and mapping logs |
| 405 Method Not Allowed | Method mapping/controller | `@PostMapping` vs HTTP GET |
| 400 before Controller | Bad request syntax, argument binding/JSON parser | Tomcat/MVC error logs |
| 401/403 | Spring Security filters, CSRF, auth | Security chain/roles/token policy |
| 500 | Controller/service/JDBC/serialization | Trace ID, exception handler, application log |
| 502/504 from proxy | Tomcat unavailable, connection reset/upstream timeout | LB/upstream logs, Tomcat threads, deadlines |
| Latency rises while CPU is low | Requests waiting on DB/HTTP pool/locks | Busy threads, thread dumps, pool pending |
| p99 spikes during GC | Heap pressure, allocation, GC | JVM metrics/JFR/GC logs |
| Memory grows across redeploys | Classloader/thread/ThreadLocal leak | Old classloaders, context shutdown |
| Tomcat metrics missing | MBeans/binder/exporter not enabled | Embedded vs external, runtime configuration |
| Session lost after scaling | Local-only state, sticky LB broken | Manager, shared store, cookie |
| 413 large upload | Proxy/Servlet multipart limit | Error-returning layer, `maxRequestSize` |
| Access log records wrong IP | Proxy forwarding unsafe/mismatched | Trusted proxies, `RemoteIpValve` |
| WebSocket fails at proxy | Upgrade headers/timeouts/routing | Proxy/Connector/WebSocket config |

Prioritize this diagnostic sequence:

1. Identify **the layer generating the response status** (edge, Tomcat, Filter, MVC).
2. Correlate `request_id`/`trace_id` across proxy, access log, and application log.
3. Check request rate/latency, threads, connections, pools/GC.
4. Review recent changes: deployment, config, JDK/Tomcat upgrade, secrets/network.
5. Choose a measurable hypothesis; canary/rollback if impact is severe.
6. Do not simultaneously raise `maxThreads`, heap, pool size, and timeouts before locating the bottleneck.

## 43. Hands-On Exercise: From Controller to Real Tomcat

**Goal:** build and observe a Spring Boot Servlet application on embedded Tomcat, then briefly compare with an external WAR.

### Part A: Create the Application and Trace the Request Path

1. Create a Spring Boot 3.x project with `spring-boot-starter-web` and a Java 17 toolchain.
2. Write `OrdersApplication`, `StatusController`, and `OrderController` as shown in the lesson.
3. Start the executable JAR; record the embedded Tomcat port/Context path logs.
4. Send `GET /api/status`, an HTTP 404 unknown route, a 405 wrong method, and a 400 input binding error.
5. Add `RequestIdFilter` via `FilterRegistrationBean`; verify headers and order.
6. Add `ServletContextListener`; verify startup/shutdown do not trigger twice.
7. Try `server.servlet.context-path=/shop`; verify the actual URL.
8. Observe `DispatcherServlet` mapping and distinguish errors before/at/after the Controller.

### Part B: Configure the Connector and Operations

9. Enable `server.tomcat.accesslog.enabled=true` and compare access logs with application logs.
10. Try configuring `server.tomcat.threads.max` in staging; inspect thread metrics/JMX.
11. Add Actuator/Prometheus registry; verify HTTP metrics and real Tomcat meters.
12. Create a simulated slow DB/HTTP dependency; distinguish Connector timeout from downstream timeout.
13. Try Spring MVC `Callable` with a bounded executor; inspect async timeout/cleanup.
14. Enable graceful shutdown, send a request during stop, and observe behavior.
15. Test forwarded headers with a test proxy having a trusted network; do not use raw client headers for security.

### Part C: Compare with WAR

16. Switch the project to WAR packaging and `SpringBootServletInitializer`.
17. Move the Tomcat runtime dependency to `providedRuntime` per build tool.
18. Deploy the WAR onto a compatible staging external Tomcat.
19. Verify the Context path follows WAR/context deployment, not embedded `server.port`.
20. Compare Actuator paths, Tomcat management/threads, and logging ownership.
21. Document differences in classloader, lifecycle, security, data source, and SSL responsibility.
22. Restore the test environment; save measurements and findings.

Only run load/chaos/deploy tests on authorized staging environments; never inject faults or alter Connectors on production serving users.

## 44. Production Checklist: Tomcat in Spring Boot Servlet

- [ ] Confirmed the application runs **Spring MVC Servlet** and is not confused with WebFlux.
- [ ] Spring Boot, Tomcat, JDK, and Jakarta Servlet namespace are compatible.
- [ ] Spring Boot dependencies are managed consistently via BOM/plugins.
- [ ] Clearly identified whether deployment is embedded executable JAR or external WAR.
- [ ] `server.port`/`server.tomcat.*` are applied only to servers Boot actually owns.
- [ ] Context path, `DispatcherServlet` mapping, and reverse proxy rewrites are aligned.
- [ ] Request flow through Connector → Filter → `DispatcherServlet` → Controller is tested.
- [ ] Custom Filters are not registered twice or bypassing Spring Security.
- [ ] Filter order/async/error dispatchers and ServletListener lifecycle are properly understood.
- [ ] Custom Tomcat Valves are used only when needed, with proper scope and versioned API.
- [ ] Thread pool, connection backlog, and JDBC/HTTP pools are sized to workload.
- [ ] Connector connection timeout is not mistaken for a full request deadline.
- [ ] Appropriate timeouts and retry/idempotency exist for database/downstream calls.
- [ ] Bounded executor/queue exist for Servlet async and background tasks.
- [ ] HTTP sessions are small, have TTLs, cookie/security policies, and a multi-replica strategy.
- [ ] DataSource ownership (Spring vs. JNDI/Tomcat), driver classloader, and pool config are clear.
- [ ] TLS terminator/keystore and proxy forwarded-header trust are properly configured.
- [ ] Actuator/metrics/management endpoints are not exposed publicly without protection.
- [ ] Access logs, application logs, JULI/container logs, and centralized collection/retention are in place.
- [ ] HTTP RED, Tomcat busy threads, JVM heap/GC, JDBC pool, and proxy errors are monitored.
- [ ] Health/readiness probes have proper semantics; health UP is not treated as meeting SLOs.
- [ ] Graceful shutdown/draining and session/async cleanup are implemented.
- [ ] WAR deployment does not double-package incompatible Tomcat/Jakarta Servlet APIs.
- [ ] External Tomcat MBeans/Connector/TLS belong to container operations and are not expected to change via WAR properties.
- [ ] Integration tests running real embedded Tomcat exist alongside MockMvc.
- [ ] Regression tests cover 404/400/401/403/500, errors/async/proxy/TLS.
- [ ] Raw Cookies, Authorization, session IDs, or personal data are not logged in logs/metrics.
- [ ] Capacity testing, staging, canary, rollback, and version upgrade procedures are in place.
- [ ] Multiple resource limits are not tuned simultaneously without locating the bottleneck first.
- [ ] Diagnostic runbook covers Connector/Servlet/Spring MVC/service/downstream layers.
- [ ] Ownership boundaries between application/platform/Tomcat admin are documented prior to deployment.

**Tomcat in Spring Boot Servlet is the servlet engine and HTTP server underpinning Spring MVC, while Spring Boot organizes how the application is configured, started, packaged, and operated.** Understanding **Connector → Catalina/Servlet → FilterChain → DispatcherServlet → Controller → response**, and distinguishing **embedded JAR** from **external WAR**, enables development teams to choose the right extension points, place configuration on the proper owner, diagnose incidents at the exact layer, and operate safely as applications move from development machines to production.

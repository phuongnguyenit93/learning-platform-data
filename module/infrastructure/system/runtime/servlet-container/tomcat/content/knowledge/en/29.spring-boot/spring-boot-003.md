# How Spring Boot Creates and Starts the Web Server

## 1. Goal: How Does Spring Boot Create Tomcat?

When running `java -jar app.jar` for a Spring Boot application using Spring MVC, learners often see the log "Tomcat initialized with port 8080" and can then call an HTTP endpoint. Behind that single log line lie many steps: reading configuration, selecting the application type, creating the Spring `ApplicationContext`, triggering auto-configuration, creating embedded Tomcat, registering Servlets and Filters, starting components, and confirming readiness.

Understanding this sequence helps resolve common failures: Controllers exist yet the port does not open, `server.port` configuration has no effect, the port binds yet the app stays NOT_READY, server startup is slow due to database migrations, or a WAR running on standalone Tomcat unexpectedly creates an extra web server.

This lesson in the **Spring Boot** chapter of the Apache Tomcat module focuses on the lifecycle of **a web server using the Servlet API**. After the lesson, learners can:

1. Trace the process from `SpringApplication.run` to the HTTP Connector serving requests.
2. Distinguish `ServletWebServerApplicationContext`, `ServletWebServerFactory`, `TomcatServletWebServerFactory`, `TomcatWebServer`, and `DispatcherServlet`.
3. Understand how Spring Boot registers Servlets/Filters and Controllers.
4. Distinguish the milestones server initialized, context refreshed, started, and ready.
5. Configure, test, troubleshoot, and safely stop the embedded server.

**Note:** Spring Boot does not equal Tomcat. Boot can use another server or run no web server; check the actual classpath, application type, and configuration.

## 2. Responsibility Boundaries Across Layers

| Component | Role |
|---|---|
| Spring Boot | Bootstrap, configuration binding, auto-configuration, lifecycle |
| Spring Framework `ApplicationContext` | Manages bean definitions, dependency injection, lifecycle |
| `ServletWebServerApplicationContext` | Spring context serving a Servlet application with an embedded server |
| `ServletWebServerFactory` | Contract for creating a Servlet web server |
| `TomcatServletWebServerFactory` | Creates/configures Tomcat according to Spring Boot options |
| `TomcatWebServer` | Spring Boot object coordinating Tomcat's lifecycle |
| Apache Tomcat | TCP/TLS Connector, Engine/Host/Context, Servlet container, worker threads |
| `DispatcherServlet` | Spring MVC front controller, locates handlers and invokes Controllers |
| `@RestController` | Executes business logic and builds HTTP responses via Spring MVC |

A Controller does not create a TCP listener by itself. Conversely, Tomcat may already have a socket open without a valid Controller mapping. When investigating HTTP 404, determine whether the issue lies in the Tomcat Context path, Servlet mapping, Spring MVC route, or Security Filter.

## 3. Overall Startup Sequence

~~~text
java -jar orders.jar
         |
         v
OrdersApplication.main()
         |
         v
SpringApplication.run(...)
         |
         +-- Prepare Environment and profiles
         +-- Determine WebApplicationType
         +-- Create an ApplicationContext
         +-- Load bean definitions / auto-configuration
         |
         v
ApplicationContext.refresh()
         |
         +-- ServletWebServerApplicationContext
         |       |
         |       +-- ServletWebServerFactory bean
         |       |         |
         |       |         v
         |       |   TomcatServletWebServerFactory
         |       |         |
         |       |   Tomcat / Connector / Host / Context
         |       |         |
         |       |   TomcatWebServer
         |       |
         |       +-- ServletContextInitializer
         |                 |
         |            DispatcherServlet + Filters
         |
         +-- Bean and lifecycle initialization
         |
         v
ApplicationStartedEvent
         |
         v
ApplicationRunner / CommandLineRunner
         |
         v
ApplicationReadyEvent
         |
         v
Client -> Tomcat Connector -> Servlet Filter Chain
       -> DispatcherServlet -> @RestController -> response
~~~

This diagram shows a **conceptual order**, not a claim that every bean finishes before the Tomcat Context is created. Spring Boot has distinct initialize/start points for Tomcat and connectors during refresh. Readiness is the milestone when the application is capable of serving, **not identical** to the moment the socket binds.

## 4. Minimal Spring Boot MVC Application

Example file `src/main/java/com/example/orders/OrdersApplication.java`:

~~~java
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
class HelloController {
    @GetMapping("/hello")
    String hello() {
        return "Hello from Spring Boot and Tomcat";
    }
}
~~~

To run in a project with Maven Wrapper:

~~~bash
./mvnw spring-boot:run
~~~

Once Spring MVC/Tomcat has started on the appropriate address/port:

~~~bash
curl -i http://127.0.0.1:8080/hello
~~~

The expected result is HTTP 200 with the body from the Controller. If the port/context path changed, the app sits behind a reverse proxy, or Spring Security requires authentication, the URL/result will differ.

The example uses Spring Boot 3.x and Java 17. With Boot 3/Tomcat 10.1, Servlet APIs use `jakarta.servlet.*`. A Spring Boot 2/Tomcat 9 app typically uses `javax.servlet.*`; do not mix the two namespaces when upgrading.

## 5. `spring-boot-starter-web` Puts Tomcat on the Classpath

An illustrative `pom.xml` dependency structure for Spring Boot 3.x:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>3.4.0</version>
        <relativePath/>
    </parent>
    <groupId>com.example</groupId>
    <artifactId>orders</artifactId>
    <version>0.0.1-SNAPSHOT</version>
    <properties>
        <java.version>17</java.version>
    </properties>
    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-web</artifactId>
        </dependency>
    </dependencies>
    <build>
        <plugins>
            <plugin>
                <groupId>org.springframework.boot</groupId>
                <artifactId>spring-boot-maven-plugin</artifactId>
            </plugin>
        </plugins>
    </build>
</project>
~~~

In common Spring Boot 3.x setups, `spring-boot-starter-web` includes Spring MVC and transitively pulls in `spring-boot-starter-tomcat`. The `tomcat-embed-*` modules will be present at runtime. Spring Boot dependency management/BOM keeps the server and Spring library versions compatible.

**Version 3.4.0 is an older example for learning structure**, not a recommendation for the latest/safest production release. Update to a supported patch according to your security policy and your project's actual version documentation. Spring Boot 4.x or newer versions may have different starter/package names and internals.

## 6. Executable JAR Packaging

After using the Spring Boot Maven/Gradle plugin, a typical executable JAR structure in Spring Boot 3.x style is:

~~~text
orders.jar
  META-INF/MANIFEST.MF
  Spring Boot launcher classes
  BOOT-INF/
    classes/
      com/example/orders/OrdersApplication.class
      application.properties
    lib/
      spring-boot-...
      spring-webmvc-...
      tomcat-embed-core-...
      ...
~~~

This is an illustrative diagram; exact layout/launcher details can change across versions/build plugins. Unlike standalone Tomcat installed at `CATALINA_HOME`, the embedded Tomcat version is packaged alongside the application artifact.

Running `mvn spring-boot:run` runs via the build tool/classpath; running `java -jar` requires a properly packaged executable JAR. A JAR with embedded Tomcat must still have its dependency vulnerabilities, JDK/container limits, writable temp, secrets, TLS, and network policy managed.

## 7. What Does `SpringApplication` Do?

The line:

~~~java
SpringApplication.run(OrdersApplication.class, args);
~~~

coordinates:

1. Preparing `Environment`, command-line options, and profile/config data.
2. Determining `WebApplicationType` from the classpath and overrides.
3. Creating the corresponding `ApplicationContext` type.
4. Preparing configuration classes, component scanning, and auto-configurations.
5. Calling `refresh()`, which creates the Servlet web server in a Servlet app.
6. Completing the context lifecycle and invoking application/command-line runners.
7. Publishing lifecycle events for started/ready or failure.

A bean creation error, Connector bind error, or `ApplicationRunner` failure can cause startup to fail. Spring Boot is not considered READY merely because `main()` started.

`SpringApplication.run` returns a `ConfigurableApplicationContext` on success. Even after `main()` returns, server threads can keep the JVM alive; there is no need to write a `while(true)` loop to keep embedded Tomcat running when the framework manages the lifecycle.

## 8. `WebApplicationType`: `SERVLET`, `REACTIVE`, and `NONE`

| Type | Typical Context | Server |
|---|---|---|
| `SERVLET` | `ServletWebServerApplicationContext` | Tomcat/Jetty/Undertow per runtime |
| `REACTIVE` | `ReactiveWebServerApplicationContext` | Reactor Netty or corresponding reactive server |
| `NONE` | Non-web context | Does not build an HTTP web server |

Example forcing the application to run without a web server:

~~~properties
spring.main.web-application-type=none
~~~

If Spring MVC and the Servlet stack are present, Boot usually infers `SERVLET`. If only WebFlux is used, Boot may use a reactive server. In common Boot configurations with both MVC and WebFlux, Servlet/MVC is usually preferred unless specified otherwise.

Do not conclude solely from `tomcat-embed-core` being inside the JAR that a Connector will definitely open. When an HTTP listener is missing, inspect application type, context class, auto-configuration conditions, and active profiles.

## 9. `ServletWebServerApplicationContext` Is the Bridge

`ServletWebServerApplicationContext` is a specialized Spring `ApplicationContext` for Servlet applications with an embedded web server. It manages Spring beans while orchestrating Servlet container creation.

Responsibilities:

- Owning the Spring context lifecycle and holding a reference to the `WebServer`.
- Using a `ServletWebServerFactory` to create the server.
- Preparing `ServletContext` when Tomcat creates the webapp Context.
- Applying `ServletContextInitializer` instances to register Servlets, Filters, and Listeners.
- Starting/stopping the web server in sync with the Spring context lifecycle.
- Allowing retrieval of the actual web server port after the server starts.

Three easily confused objects:

| Object | Ecosystem | Purpose |
|---|---|---|
| `ApplicationContext` | Spring | DI, bean configuration, lifecycle |
| `ServletContext` | Jakarta Servlet | Webapp environment API and servlet registration |
| `org.apache.catalina.Context` | Tomcat | Container object for the web application |

Do not manually call `new Tomcat()` again in `main()` if Boot is already creating an embedded server; you could accidentally open two HTTP servers with two lifecycles and resources that do not shut down together.

## 10. Auto-Configuration Locates `ServletWebServerFactory`

Spring Boot uses auto-configuration related to `ServletWebServerFactoryAutoConfiguration` for Servlet web applications. The conditional mechanism typically checks:

- Is the web application type Servlet?
- Is there a compatible runtime server implementation on the classpath?
- Is there already another user-defined `ServletWebServerFactory` bean?
- Are the dependencies and configuration conditions required by that implementation met?

~~~text
Servlet application?
          |
          v
Web server implementation on classpath?
          |
          v
Existing ServletWebServerFactory?
     /              \
   yes              no
    |                |
    v                v
use custom bean    auto-configure factory
                         |
                         v
                 TomcatServletWebServerFactory
~~~

In a project using `starter-web` and Tomcat, a `TomcatServletWebServerFactory` is normally created automatically. If Tomcat is swapped for Jetty or Undertow and old dependencies are cleanly removed, Boot will choose the corresponding factory.

Do not assume auto-configuration always creates the exact same set of beans. Use the condition evaluation report (`--debug` in a lab or a protected Actuator conditions endpoint) to see which beans match/do not match and why.

## 11. `TomcatServletWebServerFactory` Builds the Server

The factory takes bound configuration from `server.*` along with customizers and uses Tomcat's API to build the embedded container.

~~~text
ServletWebServerApplicationContext
           |
           v
ServletWebServerFactory.getWebServer(initializers)
           |
           v
TomcatServletWebServerFactory
           |
           +-- Create Tomcat instance
           +-- Configure Connector port / address / protocol
           +-- Configure Engine / Host / Context
           +-- Set base directory and server options
           +-- Apply Tomcat and Context customizers
           +-- Wire ServletContextInitializers
           |
           v
TomcatWebServer
~~~

`TomcatServletWebServerFactory` is responsible for **building the server**, not directly routing `@GetMapping` annotations to Controllers. Routing is performed subsequently by Servlet registration and Spring MVC's `DispatcherServlet`.

If you only change `server.port`, Spring Boot typically binds the value into the factory/Connector; it is not Java code in `main()` manually opening a `ServerSocket`.

## 12. `onRefresh`, Server Initialization, and `finishRefresh`

With an embedded Servlet context, the server is typically created during `ApplicationContext.refresh()`. Some key methods in the Spring Boot 3.x flow are `ServletWebServerApplicationContext.onRefresh()`, `createWebServer()`, and `ServletWebServerFactory.getWebServer(...)`.

~~~text
SpringApplication.run
  |
Prepare bean definitions and Environment
  |
ApplicationContext.refresh()
  |
  +-- ServletWebServerApplicationContext.onRefresh()
  |       |
  |       +-- createWebServer
  |       +-- Factory.getWebServer(initializers)
  |       +-- Tomcat internal initialization
  |
  +-- Complete refresh and managed lifecycles
          |
          +-- Start web server/Connectors as configured
  |
ApplicationStartedEvent
  |
ApplicationRunner / CommandLineRunner
  |
ApplicationReadyEvent
~~~

Internal details can differ by Boot version: Tomcat **initializing objects and the ServletContext** is not necessarily the moment the Connector **starts accepting traffic**. In Boot 3.x releases, there is also a lifecycle component managing web server start/stop tied to the context lifecycle.

Therefore, a "Tomcat initialized" log line only marks one milestone of the process. Do not treat it as readiness, and do not conclude all singletons and startup runners have finished at that point.

## 13. `ServletContextInitializer` Registers Web Components

Spring Boot uses `ServletContextInitializer` objects and registration beans to configure the Servlet container while the Tomcat webapp Context is initializing.

~~~text
Tomcat Context / ServletContext created
            |
            v
ServletContextInitializerBeans
            |
            +-- DispatcherServlet registration
            +-- ServletRegistrationBean(s)
            +-- FilterRegistrationBean(s)
            +-- Servlet listeners
            +-- Custom initializers
            |
            v
Tomcat Servlet wrappers / filter chains
~~~

Registration beans integrate Spring DI and ordering with `ServletContext`. A bean may be instantiated on demand while initializers run; do not assume every singleton has finished constructing before Tomcat webapp initialization starts.

Registering a Filter with the wrong URL pattern can prevent the filter from running; registering a Servlet with a colliding URL mapping can cause startup failures or unintended behavior.

## 14. `DispatcherServlet` Is the Front Controller

For Spring MVC, auto-configuration usually involves `DispatcherServletAutoConfiguration`, which creates `DispatcherServlet` and registers it with the `ServletContext` via a registration bean when needed.

~~~text
Client TCP/TLS
   |
Tomcat Connector
   |
Tomcat Host + Context
   |
Jakarta Servlet Filter Chain
   |
DispatcherServlet (typically mapped to "/")
   |
HandlerMapping -> HandlerAdapter
   |
@RestController / @Controller
   |
HttpMessageConverter / view rendering
   |
Tomcat HTTP response
~~~

Tomcat manages TCP, HTTP parsing, and worker threads; `DispatcherServlet` routes HTTP requests once they enter the Servlet API. Spring Security typically sits as a filter layer before `DispatcherServlet`, so HTTP 401/403 can occur even when Controller mappings are correct.

Do not mistakenly think of `@RestController` as a standalone Tomcat `Servlet`: it is usually a Spring bean invoked by `DispatcherServlet` via Spring MVC's `HandlerMapping`/`HandlerAdapter`.

## 15. `SpringApplication` Lifecycle Events

Important events:

| Event | Milestone |
|---|---|
| `ApplicationStartingEvent` | `SpringApplication` begins bootstrap |
| `ApplicationEnvironmentPreparedEvent` | `Environment` has been prepared |
| `ApplicationPreparedEvent` | Context is about to refresh |
| `ApplicationStartedEvent` | Context refresh completed; before startup runners |
| `ApplicationReadyEvent` | Startup runners completed; application is ready per Boot lifecycle |
| `ApplicationFailedEvent` | Startup failed |

Spring Boot has additional events/callbacks between these milestones; exact counts and timing can vary by version. Do not treat each event as an automatic health-check policy for every dependency.

For example, if an `ApplicationRunner` runs for a long time after context refresh: the server may already be created, yet Boot has not published `ApplicationReadyEvent`. If a proxy only probes the TCP port and starts sending traffic right away, requests may arrive before business bootstrap finishes.

## 16. Startup Runners Can Delay Readiness

Example `ApplicationRunner`:

~~~java
package com.example.orders;

import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class StartupTasks {
    @Bean
    ApplicationRunner checkConfiguration() {
        return args -> {
            // Validate required config or bounded warm-up.
            // Do not run indefinitely long work.
        };
    }
}
~~~

Runners are invoked by Spring Boot after `ApplicationContext` refresh and before declaring ready. If a runner throws an exception, startup can fail even though Tomcat initialized and even bound its port.

Do not place multi-hour batch jobs inside an API service's startup runner. Long-running work should be managed by a separate worker/scheduler/queue with timeouts and graceful shutdown instead of blocking readiness.

## 17. Verifying via Application Logs and Requests

In a successful startup, logs may show milestones similar to:

~~~text
Starting OrdersApplication ...
The following profiles are active: ...
Tomcat initialized with port 8080 (http)
Initializing ProtocolHandler ...
Tomcat started on port 8080 (http) with context path ''
Started OrdersApplication in ... seconds
~~~

This is an **illustrative sample**, not guaranteed identical output across every version, logging level, or configuration. The two lines "initialized" and "started" mean different things; application readiness after runners can also be a separate milestone.

Verify in practice using all of:

1. Startup process exit code / exceptions / structured logs.
2. Listening port/bind address on the exact PID.
3. HTTP request to a Controller or health endpoint.
4. Actuator readiness (if present) rather than only a TCP connect check.
5. Actual active version, profile, and externalized config.

Do not open debug logs printing the entire `Environment`/JVM system properties to unauthorized centralized log sinks; that data may contain secrets.

## 18. Configuring the HTTP Server with `application.properties`

Instead of manually writing `new Tomcat()`, Spring Boot typically lets you configure via external properties, for example:

~~~properties
server.port=8080
server.address=127.0.0.1
server.servlet.context-path=/orders
server.tomcat.threads.max=200
server.tomcat.max-connections=5000
server.tomcat.accept-count=200
~~~

These values are only **examples** to explain the mechanism; they are not default tuning suggestions for every service. Property names are illustrated for Spring Boot 3.x; when using Boot 4.x or another branch, check the configuration metadata for the actual version.

Meaning:

- `server.port`: listening port of the embedded server.
- `server.address`: network address to bind (loopback only in the example).
- `server.servlet.context-path`: Context path of the Servlet application.
- `server.tomcat.threads.max`: worker thread limit for the corresponding Tomcat pool.
- `server.tomcat.max-connections`: connection limit per Connector.
- `server.tomcat.accept-count`: TCP listen backlog request setting (not a Java Executor queue).

If `server.servlet.context-path=/orders` is set, a Controller mapped to `/hello` is accessed at `/orders/hello`. Do not add `/orders` a second time inside `@GetMapping` unless intentional.

**Note:** `server.address=127.0.0.1` suits a lab, but in Docker/Kubernetes, clients or Services in another network namespace may fail to connect. Production must bind according to topology and use firewalls/network policies/ingress for protection rather than simply opening all ports to the Internet.

## 19. Externalized Configuration and Precedence Order

Spring Boot supports many configuration sources: `application.properties`/`application.yaml` files, profile-specific config, environment variables, system properties, command-line arguments, imported configuration data, and organization-specific mechanisms.

For example, a deployment may run:

~~~bash
java -jar orders.jar --server.port=9090
~~~

Or configure via environment variables:

~~~bash
SERVER_PORT=9090 java -jar orders.jar
~~~

In the common Boot model, a command-line property has higher precedence than many config sources such as `application.properties`. However, full precedence ordering can be complex when using imported config, test properties, and special sources; do not conclude solely from a single example.

To verify the **applied** configuration, inspect:

1. Actual artifact/image and deployment revision.
2. Active profiles on the process.
3. Environment, command-line, and runtime config (without printing secrets).
4. Actual listening port and HTTP URL returning responses.
5. Effective Factory/Connector if using customizers.

Do not pass database passwords, API keys, or tokens on the command line and then log them verbatim into application logs. Configuration must be managed as access-controlled runtime data, not baked into the JAR.

## 20. Profiles and Running the Same JAR Across Multiple Environments

One artifact can use multiple profiles:

~~~properties
# application.properties (shared config)
server.port=8080
~~~

~~~properties
# application-staging.properties
server.tomcat.threads.max=100
~~~

~~~properties
# application-production.properties
server.tomcat.threads.max=200
~~~

Select the profile at deployment through an approved mechanism:

~~~bash
java -jar orders.jar --spring.profiles.active=staging
~~~

The example only illustrates how profiles affect configuration; you should not keep production passwords in a profile file packaged inside the JAR.

A subtle bug: the build artifact changed yet the Pod still runs a different profile than expected. Record active profiles and effective web server properties in secure deployment metadata rather than looking only at repository source.

Profiles do not replace secrets management. DB URLs, credentials, certificates, and trust material have a different lifecycle from application code; use mounts or a secure secret source with a rotation plan.

## 21. Using `WebServerFactoryCustomizer` Instead of Creating a Second Tomcat

When you need to fine-tune Tomcat beyond built-in `server.*` properties, Spring Boot supports `WebServerFactoryCustomizer`. Example for Spring Boot 3.x:

~~~java
package com.example.orders;

import org.springframework.boot.web.server.WebServerFactoryCustomizer;
import org.springframework.boot.web.embedded.tomcat.TomcatServletWebServerFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class TomcatConfiguration {

    @Bean
    WebServerFactoryCustomizer<TomcatServletWebServerFactory>
    tomcatCustomizer() {
        return factory -> factory.addConnectorCustomizers(connector -> {
            connector.setProperty("maxKeepAliveRequests", "100");
        });
    }
}
~~~

This is an example customizing a Tomcat Connector property, **not a performance baseline**, and there is no guarantee every Connector implementation supports the same property. Check the API and property semantics of the actual Tomcat/Boot version.

The customizer mechanism lets Boot keep managing the factory, lifecycle, and port, avoiding developers instantiating a second embedded Tomcat via `new Tomcat()` in parallel with the server Spring Boot operates.

Prefer official properties like `server.tomcat.*` when they already meet the need. Write a customizer only when API-level configuration is required and tests verify its effect. Do not use a customizer to silently override production settings without operations knowing.

## 22. Defining a Custom `ServletWebServerFactory` Bean

Spring Boot can back off auto-configuration if the user provides a `ServletWebServerFactory` bean. Example of an app wanting a customized factory:

~~~java
package com.example.orders;

import org.springframework.boot.web.embedded.tomcat.TomcatServletWebServerFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class ExplicitWebServerFactoryConfig {

    @Bean
    TomcatServletWebServerFactory servletWebServerFactory() {
        TomcatServletWebServerFactory factory =
                new TomcatServletWebServerFactory();
        factory.setPort(8080);
        return factory;
    }
}
~~~

This option has broader impact than a customizer. With a user-declared factory bean, you must understand which customizers Boot still applies and their precedence order, while avoiding conflicting factory beans or preventing auto-configuration from matching as expected.

Do not create a custom factory just to change the port. Use `server.port` unless you need a special server setup that official properties cannot express.

If the application is on Spring Boot 4 or has changed package APIs, Boot 3 import examples may differ. Check your version before copying code.

## 23. Registering a Custom Servlet via `ServletRegistrationBean`

Besides Spring MVC's `DispatcherServlet`, an application may need a direct Servlet. Spring Boot provides `ServletRegistrationBean`:

~~~java
package com.example.orders;

import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.boot.web.servlet.ServletRegistrationBean;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import java.io.IOException;

@Configuration
class ExtraServletConfig {

    @Bean
    ServletRegistrationBean<HttpServlet> diagnosticsServlet() {
        HttpServlet servlet = new HttpServlet() {
            @Override
            protected void doGet(HttpServletRequest req,
                                 HttpServletResponse resp)
                    throws IOException {
                resp.setStatus(200);
                resp.setContentType("text/plain;charset=UTF-8");
                resp.getWriter().print("OK");
            }
        };
        return new ServletRegistrationBean<>(servlet, "/internal/diag");
    }
}
~~~

Only use a diagnostics Servlet on a protected internal network; the example intentionally avoids returning environment, credentials, or thread dumps. If an MVC app just needs a simple endpoint, `@RestController` suffices in many cases.

A directly registered Servlet has its own URL mapping; it does not necessarily pass through `DispatcherServlet`. However, Servlet Filters mapped to `/*` may still run depending on registration. Check Spring Security policy for this endpoint—never assume a Servlet outside `DispatcherServlet` is automatically secured.

## 24. Registering a Filter via `FilterRegistrationBean`

Jakarta Servlet Filters form part of the Tomcat `FilterChain` before reaching the target Servlet. Example registration:

~~~java
package com.example.orders;

import jakarta.servlet.Filter;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.ServletRequest;
import jakarta.servlet.ServletResponse;
import org.springframework.boot.web.servlet.FilterRegistrationBean;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import java.io.IOException;

@Configuration
class FilterConfiguration {

    @Bean
    FilterRegistrationBean<Filter> requestMarkerFilter() {
        Filter filter = new Filter() {
            @Override
            public void doFilter(ServletRequest request,
                                 ServletResponse response,
                                 FilterChain chain)
                    throws IOException, ServletException {
                chain.doFilter(request, response);
            }
        };

        FilterRegistrationBean<Filter> bean =
                new FilterRegistrationBean<>(filter);
        bean.addUrlPatterns("/*");
        bean.setOrder(10);
        return bean;
    }
}
~~~

This is a pass-through Filter illustrating registration and ordering; it does not log or add request attributes. Real Filters may handle authentication, security headers, request correlation, and metrics.

**Avoid double registration:** if the same Filter is registered via both `FilterRegistrationBean` and another Servlet component scan mechanism, it can run twice or cause conflicts. Establish one authoritative registration source.

Do not place homemade authentication-blocking logic in a standalone Filter bypassing the framework's security chain; coordination across Spring Security, dispatcher types, async/error dispatch, and exception handling must be designed and tested against your threat model.

## 25. `@ServletComponentScan` and Servlet Annotations

Spring Boot can support Servlet component annotations such as `@WebServlet`, `@WebFilter`, and `@WebListener` in embedded applications when `@ServletComponentScan` is used properly:

~~~java
package com.example.orders;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.web.servlet.ServletComponentScan;

@SpringBootApplication
@ServletComponentScan
public class OrdersApplication {
    public static void main(String[] args) {
        SpringApplication.run(OrdersApplication.class, args);
    }
}
~~~

Do not equate `@ServletComponentScan` with Spring's `@ComponentScan`. An annotation meant for the Servlet container does not necessarily become a Spring bean under the exact same injection rules.

Between executable JAR and external WAR, discovery/Servlet annotation behavior can differ; for executable JARs, `@ServletComponentScan` is the mechanism normally used when scanning Servlet components. When porting an old WAR, test Servlet/Filter/Listener mappings, load-on-startup, lifecycle, and classloader compatibility.

## 26. Actual Path of a Request and Context Path

Suppose:

~~~properties
server.port=9090
server.servlet.context-path=/orders
~~~

Controller:

~~~java
@RestController
class CatalogController {
    @GetMapping("/catalog")
    String catalog() { return "catalog"; }
}
~~~

URL:

~~~text
http://127.0.0.1:9090/orders/catalog
                    |-----| |-----|
                     context  MVC mapping
~~~

If you add a Servlet registration `/internal/diag`, the external URL will be `/orders/internal/diag`. Tomcat selects the Context by context path first; the Filter chain and `DispatcherServlet` mapping then select the Servlet/Controller.

When encountering HTTP 404, check in order: upstream proxy path rewrite, `server.servlet.context-path`, servlet mapping, Spring MVC `@RequestMapping`/`@GetMapping`, HTTP method, and security. Do not edit the Controller when the fault is actually proxy prefix stripping or duplication.

## 27. Bind Address and `server.port=0`

Spring Boot allows selecting a dynamic port to reduce collisions in integration tests:

~~~properties
server.port=0
server.address=127.0.0.1
~~~

When choosing port 0, the OS assigns an available port, and the effective port is only known after the web server binds successfully.

A bean can observe the initialized web server using appropriate event APIs such as `WebServerInitializedEvent`, but do not read the port from a static property too early in a constructor before the server starts.

In Boot 3.x tests, `@LocalServerPort` is commonly used with `@SpringBootTest(webEnvironment=RANDOM_PORT)` to inject the actual HTTP port. Do not open port 0 in production expecting the load balancer to magically discover the port without a service discovery mechanism.

## 28. `WebServerInitializedEvent` Signals the Actual Server Exists

Spring Boot publishes events related to `WebServerInitializedEvent` once a `WebServer` has been initialized/started in the lifecycle. You can use it to record the actual allocated port in tests or when `server.port=0`.

Example in Spring Boot 3.x:

~~~java
package com.example.orders;

import org.springframework.boot.web.servlet.context.ServletWebServerInitializedEvent;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class WebServerPortLogger {

    @EventListener
    void onWebServerStarted(ServletWebServerInitializedEvent event) {
        int actualPort = event.getWebServer().getPort();
        System.out.println("Web server port: " + actualPort);
    }
}
~~~

In production, use a logging framework instead of `System.out` and do not expose sensitive data. Note that event/package names differ by Spring Boot version.

A deployment with a separate management web server can emit **multiple web server initialization events**; to record the right application port, distinguish the corresponding context. The server initialized event does not mean all `ApplicationRunner`s have completed or readiness has switched to `ACCEPTING_TRAFFIC`.

## 29. Readiness and `ApplicationAvailability`

Spring Boot has the concept of application availability. In principle:

- **Liveness:** is the application in a state capable of continuing internal work?
- **Readiness:** can the application receive traffic under the service contract yet?
- **Startup completion:** context refresh and runners have completed per Boot lifecycle.

Diagram:

~~~text
Application starting
      |
      v
Liveness not yet established / readiness refuses traffic
      |
Context refreshed; server initialized
      |
ApplicationStartedEvent
      |
Runners
      |
ApplicationReadyEvent
      |
ReadinessState.ACCEPTING_TRAFFIC
      |
      | shutdown signal / drain
      v
ReadinessState.REFUSING_TRAFFIC
      |
Web server shutdown
~~~

Availability states and transition timing can be governed by Boot lifecycle/version; do not use a conceptual diagram to deduce that every variable is already set the instant the JVM starts.

A `curl http://localhost:8080/hello` returning 200 can happen before all startup logic has finished. On Kubernetes/Ingress, configure readiness probes based on meaningful signals rather than using a TCP socket check as a business guarantee.

## 30. Actuator Health Probes in a Servlet App

When readiness/liveness endpoints are needed, add the Actuator starter:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
~~~

An illustrative configuration:

~~~properties
management.endpoint.health.probes.enabled=true
management.endpoints.web.exposure.include=health,info
~~~

In a compatible Boot 3.x setup, you can call:

~~~bash
curl -i http://127.0.0.1:8080/actuator/health/liveness
curl -i http://127.0.0.1:8080/actuator/health/readiness
~~~

Actual paths still depend on Actuator base path, context path, security config, management context, and version. Do not assume these two URLs exist if Actuator is not enabled or is on a different management port.

Important:

- Liveness should not routinely query the database: a DB outage could restart every Pod and create a failure cascade.
- Readiness can reflect critical dependencies, yet checks must be lightweight, have timeouts, and avoid overloading the DB.
- Health endpoints must not return datasource URLs, secrets, stack traces, or sensitive configuration.
- Health/readiness endpoints do not need public exposure; ingress/orchestrators can access them over the internal network.

## 31. A Separate Management Port Is a Separate Web Server

Spring Boot can isolate management endpoints onto a different port, for example:

~~~properties
server.port=8080
management.server.port=9090
management.endpoints.web.exposure.include=health,info
~~~

In supported models, this can result in a separate management web context/server with its own connector and lifecycle. It is useful for separating admin traffic from the public API, yet you must observe both paths carefully.

A risk: management port 9090 may still return health 200 when the main server on 8080 is failing to serve traffic as expected, because they may use different network/connector resources. Therefore:

- If policy requires probes on the main path, configure additional health probe paths on the main port when supported by the version.
- Verify with real requests on the application port alongside Actuator probes.
- Protect the management port via network/identity controls.
- Do not confuse management connector metrics with the business Tomcat HTTP connector.

`management.server.port` differs from `server.port` and does not change the default Servlet mapping or Controller paths of the main application.

## 32. Startup Failure: At Which Stage Can Errors Occur?

| Stage | Typical Error | Symptom |
|---|---|---|
| Reading config/profiles | Missing file, invalid property, broken secret source | Fails to build `Environment`/bean config |
| Web type/auto-config | Missing server factory, conflicting dependencies | Servlet web server factory not found |
| Bean creation | Constructor/`@PostConstruct` throws exception | `BeanCreationException`/circular dependency |
| Tomcat Connector | Port already used by another process, invalid address | `BindException` / `PortInUseException` |
| Tomcat Context | Servlet/filter registration or classloader error | Context startup failure |
| Database migration | Flyway/Liquibase or DataSource error | DB-dependent startup failure |
| `ApplicationRunner` | Runner throws exception or hangs | Context may have refreshed yet is not READY |
| Readiness/routing | App starts yet gateway sends traffic too early | 502/503/timeouts from edge |

When the Connector has not bound, do not look for `@GetMapping` bugs first. When you already receive HTTP 404, do not assume the Connector failed to start; it may be a wrong context path or MVC mapping.

Some server failures may be logged by the framework as a chain of multiple exceptions. Read the root cause and context provided by Spring Boot's failure analyzer, not only the last line of the stack trace.

## 33. `PortInUseException` and Port Bind Errors

One of the most common errors is another process listening on the configured port:

~~~text
Configured:
  server.port=8080

Actual:
  Another process already listens on port 8080

Result:
  Tomcat Connector fails to bind
  Application startup fails
~~~

On Linux, read-only reference commands:

~~~bash
ss -ltnp '( sport = :8080 )'
ps -eo pid,comm,args
~~~

On Windows, use the appropriate socket/process administration tools with proper permissions. Do not blindly kill any process holding 8080 before verifying its owner, service, or another system using the port.

How to handle:

1. Verify the effective port: is there a property/env/CLI override?
2. Identify the PID/service listening on that port.
3. If caused by a stray replica/instance, resolve lifecycle/deployment.
4. If it is only an integration test, use a random port.
5. If changing the port, synchronize with proxies/Services/health probes.
6. Perform a controlled restart and verify the server actually begins accepting HTTP.

Do not treat startup failure as a cue to automatically fall back to an arbitrary port in production, as gateways/service discovery may still point to the old port.

## 34. Slow Startup: Bean Initialization or Tomcat?

Total startup time can include many tasks outside creating the Connector:

~~~text
JVM process start
  |
Spring Environment/config import
  |
Component scanning / bean definitions
  |
Web server / Tomcat initialization
  |
JPA entity scanning / DataSource / DB migration
  |
Bean init callbacks
  |
ApplicationRunner / warm-up
  |
ApplicationReadyEvent
~~~

Delays can be caused by:

- Slow dependency resolution/config server or secret manager.
- Large classpath, heavy reflection/scanning, JAR resources.
- Beans initializing in constructors or `@PostConstruct` calling remote APIs.
- Slow DataSource connection creation or DB migrations.
- Overly long cache warm-ups.
- Tomcat JSP/TLD scanning in apps using JSP.
- Pod CPU throttling/GC/I/O contention.
- `ApplicationRunner` running synchronous workloads.

Do not conclude "Tomcat starts slowly" simply from "Started application in 40 seconds." Break down Environment, context refresh, Tomcat init, bean init, and runners to locate the costliest stage.

## 35. Spring `ApplicationStartup` and Startup Instrumentation

Spring Framework has `ApplicationStartup` to collect information on startup steps. In a compatible Boot 3.x configuration, `BufferingApplicationStartup` can be used:

~~~java
package com.example.orders;

import org.springframework.boot.SpringApplication;
import org.springframework.core.metrics.buffering.BufferingApplicationStartup;

public class OrdersApplication {
    public static void main(String[] args) {
        SpringApplication application =
                new SpringApplication(OrdersApplication.class);
        application.setApplicationStartup(
                new BufferingApplicationStartup(2048));
        application.run(args);
    }
}
~~~

**This is an entry-point variant replacing the original `main()`, not a second `OrdersApplication` file/class in a real project.** Keep `@SpringBootApplication` on the main entry-point class as in the original example.

With Actuator and proper configuration, startup data can be collected/retrieved via an appropriate administrative channel; adding that code alone does not automatically expose `/actuator/startup` publicly.

The buffer is bounded; observing startup adds overhead, and data can expose internal bean names/config. Do not enable diagnostic endpoints publicly, and do not treat startup instrumentation as an HTTP throughput benchmark.

## 36. Bean Initialization and "Server Started Yet App Not READY"

An illustrative scenario:

~~~text
12:00:00 SpringApplication.run begins
12:00:02 Tomcat initialized
12:00:05 Spring context refreshed
12:00:05 ApplicationStartedEvent
12:00:05 ApplicationRunner begins remote warm-up
12:00:35 ApplicationRunner completes
12:00:35 ApplicationReadyEvent
~~~

If a proxy only waits for port 8080 to open, it may send requests before 12:00:35 while a dependency or cache is not yet ready.

Solutions:

- Do not route network traffic to a node before readiness `ACCEPTING_TRAFFIC`.
- Keep runners bounded, with timeouts and a failure policy.
- For lengthy warm-ups, consider background execution with a dedicated readiness gate.
- Mark ready only once essential dependencies are verified.
- Correlate proxy logs and Spring startup events to explain initial deployment 503s.

Timeline numbers are a learning example and cannot be treated as default Spring Boot timings.

## 37. Graceful Shutdown: How Does Spring Boot Stop Tomcat?

When the application receives a stop signal, distinguish **closing the Spring context**, **stopping new request admission**, **waiting for in-flight requests**, and **releasing Tomcat resources**. Spring Boot supports graceful shutdown on supported embedded web servers.

Explicit example configuration:

~~~properties
server.shutdown=graceful
spring.lifecycle.timeout-per-shutdown-phase=30s
~~~

This is an illustrative configuration with Spring Boot 3.x. Verify properties/defaults/behavior of the Boot version you run; do not assume every version has the same graceful shutdown default.

Desired sequence:

~~~text
SIGTERM / application context close
          |
          v
Readiness -> refusing new traffic
          |
          v
Web server graceful shutdown phase
          |-- Stop admitting new work as supported
          |-- Allow bounded in-flight requests to complete
          |
          v
Stop managed Spring lifecycle beans
          |
          v
Tomcat stop/destroy and resource cleanup
          |
          v
JVM/process exits
~~~

New-request/keep-alive handling during graceful shutdown can differ across server implementations. The Spring lifecycle timeout limits a single shutdown phase; it does not guarantee every HTTP client receives a successful response if the Pod receives `SIGKILL` or the upstream timeout is shorter.

An active DB transaction can still be interrupted if the process dies; idempotency/retry correctness must still be designed at the business layer. Graceful shutdown reduces disruption; it **does not replace** persistent storage or distributed transactions.

## 38. Kubernetes and Orchestrators Must Coordinate Readiness/Drain

A typical rolling deployment:

~~~text
New Pod starts
   -> configuration and context refresh
   -> Tomcat initialized
   -> startup runners complete
   -> readiness = true
   -> load balancer routes traffic

Old Pod receives termination
   -> readiness = false / endpoint removal
   -> stop allocating new requests
   -> bounded in-flight drain
   -> graceful shutdown
   -> process terminated
~~~

Scenarios to consider:

- Readiness updates have propagation delays through Kubernetes Service/Ingress/LB.
- Proxies may still hold upstream keep-alive connections to the old Pod.
- A WebSocket or long-running HTTP stream may outlive the shutdown grace period.
- The container termination grace period can expire before Spring Boot graceful shutdown finishes.
- If all Pods roll out at once, the backend may temporarily run out of capacity.
- If readiness depends on a shared DB that goes down, all Pods may be marked NOT_READY simultaneously.

Do not just set `server.shutdown=graceful` and declare zero-downtime deployment. Test in-flight requests, client retries, persistent session/connection behavior, and conditions under which the load balancer stops sending traffic.

## 39. Tomcat Connector/Executor Still Dictates Serving Capacity

When Spring Boot creates embedded Tomcat, resource limits do not disappear:

| Layer | Configuration/Metrics to Check |
|---|---|
| Connector | Port, address, `maxConnections`, `acceptCount` |
| Worker pool/Executor | Busy threads, max threads, queue semantics |
| Servlet processing | Sync/async, long requests, FilterChain |
| JVM | CPU, heap, GC pauses, native buffers, and FDs |
| JDBC pool | Active/idle/waiters, max pool size, timeout |
| Reverse proxy | Pending requests, upstream connections, retries |
| HTTP/2/WebSocket | Streams, long-lived connections, memory |

`server.tomcat.threads.max` does not increase database throughput when workers are waiting on JDBC connections. `server.tomcat.accept-count` relates to the TCP accept backlog, not the number of HTTP requests queued in Java.

A request may wait at the proxy before Tomcat ever receives it. Therefore, when p99 rises, align edge latency, Tomcat busy threads, and dependency waits on the same timeline.

## 40. Spring Boot Executable JAR Differs from WAR on External Tomcat

In the executable JAR model, Spring Boot creates embedded Tomcat from `ServletWebServerFactory`. In the WAR model running on **standalone Tomcat**, the server already exists and is managed by the container.

A WAR structure in supported Boot versions can use `SpringBootServletInitializer`:

~~~java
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
~~~

This is an illustrative pattern for Spring Boot 3.x. The build must choose WAR packaging, handle the Tomcat starter scope appropriately (such as `provided` in traditional configs), and match the Servlet API/JDK of the **external Tomcat**.

When the Servlet container already exists, the Spring web application context is initialized/attached via container-coordinated mechanisms. Do not assume each WAR calls `new Tomcat()` or opens a second Connector.

When migrating from JAR to WAR, check context path, classloader, and `WEB-INF/lib`. A Tomcat implementation dependency packaged improperly inside the WAR can conflict with the server's container.

## 41. Spring WebFlux May Not Create Tomcat

If a project uses `spring-boot-starter-webflux` with Reactor Netty, the startup mechanism differs from Servlet MVC:

~~~text
SpringApplication.run
     |
 ReactiveWebServerApplicationContext
     |
 ReactiveWebServerFactory
     |
 Reactor Netty WebServer (if selected)
     |
 HttpHandler / WebFlux handler chain
~~~

In a pure reactive WebFlux model, there is no `DispatcherServlet` acting as Spring MVC's front controller, nor necessarily a Servlet Context/`TomcatServletWebServerFactory`.

Some WebFlux systems can deploy to a compatible Servlet container, so do not apply the Reactor Netty diagram to every app solely because the project has a `spring-webflux` dependency.

If both MVC and WebFlux are on the classpath, verify which web application type Spring Boot selects. Do not diagnose Reactor Netty's request thread model using `server.tomcat.*` properties when the app is not even running Tomcat.

## 42. `RANDOM_PORT` Integration Tests: Testing Real Tomcat Too

A `@WebMvcTest` usually tests a Spring MVC slice with a mock environment; it does not replace testing Connector/embedded Tomcat startup. To spin up a **real server** in a Spring Boot 3.x integration test, use:

~~~java
package com.example.orders;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class HttpStartupTest {

    @LocalServerPort
    int port;

    @Test
    void helloEndpointWorksOverHttp() throws Exception {
        HttpClient client = HttpClient.newHttpClient();
        HttpRequest request = HttpRequest.newBuilder(
                URI.create("http://127.0.0.1:" + port + "/hello"))
                .GET()
                .build();

        HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString());

        assertEquals(200, response.statusCode());
        assertEquals(
                "Hello from Spring Boot and Tomcat",
                response.body());
    }
}
~~~

You must include `spring-boot-starter-test` in test scope and retain the illustrative `HelloController` application from section 4. If the test profile has context path `/orders` or Spring Security, update the URL/auth/assertions to match the contract. Do not blame Tomcat for a test snippet mismatched with runtime configuration.

`RANDOM_PORT` starts the server on an OS-assigned port to prevent collisions in parallel tests. `@LocalServerPort` in Boot 3.x injects the effective port; the annotation package may differ across older/newer Boot versions.

## 43. `MOCK`, `DEFINED_PORT`, and `NONE` in `SpringBootTest`

`@SpringBootTest` supports multiple test environment modes, including:

| `WebEnvironment` | Meaning |
|---|---|
| `MOCK` | Mocked web `ApplicationContext` if the stack supports it; does not necessarily run an embedded HTTP listener |
| `RANDOM_PORT` | Starts a real server on a random port |
| `DEFINED_PORT` | Starts a real server on the configured `server.port` |
| `NONE` | `ApplicationContext` without a web server |

With `MOCK`, you can test MVC via MockMvc without opening a TCP socket. That is great for unit/slice testing, yet it does not prove Tomcat Connector binding, TLS, servlet container startup, or request scheduling work.

With `DEFINED_PORT`, parallel tests can collide on ports or accidentally hit another instance. With `RANDOM_PORT`, retrieve the runtime port instead of hardcoding 8080.

A solid test suite should include both fast business tests and at least one end-to-end test over a real HTTP server for critical boundaries: filter registration, context path, security, encoding, and error response handling.

## 44. Observing Startup and Requests in Production

An operations dashboard should record:

- Application start duration and restart counts.
- Spring profile/deployment revision (containing no secrets).
- `WebServerInitializedEvent` or effective port/bind when appropriate.
- Readiness/liveness/health state timeline.
- Tomcat request count, error rate, HTTP p95/p99.
- Connector connections, thread utilization, and queues when metered.
- JVM heap/native memory, CPU, GC pauses, and container limits.
- JDBC/remote dependency latency, migration/warm-up duration.
- Proxy pending/upstream errors, TLS termination, and routes.
- In-flight request count during shutdown/draining.

Do not assume there is only one Tomcat Connector when `management.server.port` differs from the application port. JMX/Actuator metric names can change by Boot/Tomcat/exporter version; verify on actual runtime and distinguish counters from gauges.

Do not expose all Actuator endpoints with `management.endpoints.web.exposure.include=*` on the Internet. Health/metrics can reveal internal details and certain endpoints carry administrative capabilities. Apply appropriate security, network policies, and permissions.

## 45. Startup Troubleshooting Matrix

| Symptom | Primary Hypothesis | Check |
|---|---|---|
| Controller bean exists yet no port opens | `WebApplicationType.NONE`/REACTIVE or missing factory | web type, classpath, conditions |
| `ServletWebServerFactory` not found | Missing dependency or misconfigured custom factory | dependency tree, auto-config report |
| Port 8080 already in use | Another process listening | OS sockets/PID, effective `server.port` |
| Tomcat initialized yet requests fail | Refresh/runners running or readiness not yet reached | startup events, probes, logs |
| App started yet `/hello` returns 404 | Wrong context path, MVC mapping, or proxy rewrite | `server.servlet.context-path`, routes |
| HTTP 401/403 | Handled by Security Filter | filter chain, auth/authorization |
| Actuator health OK, main API times out | Separate management port/connector or different dependency path | test main port, proxy, threads |
| `@WebServlet` receives no requests | Missing component scanning/registration | `@ServletComponentScan`, registration bean |
| Filter executes twice | Double registration | Filter bean/registration/annotations |
| Very slow startup | Bean initialization, DB migrations, runners | startup steps, DB logs, profiles |
| Tomcat bind fails after upgrade | Connector/config/JDK incompatibility | root cause, supported versions |
| No graceful drain | Immediate shutdown, timeouts, or LB not drained | `server.shutdown`, phase timeout, ingress |
| Two servers start up | Custom `new Tomcat()` and Boot auto factory both exist | main, beans, listening ports |
| Edited YAML yet Pod still uses old port | Config precedence/unrolled revision | env/CLI, actual process, Pod revision |

Diagnostic order: **classpath and `WebApplicationType` → `SpringApplication`/`Environment` → `ApplicationContext` → `WebServerFactory` → Tomcat Connector/Context → Servlet registrations → MVC routes → readiness/proxy → dependencies**.

Do not rush to edit `@GetMapping` before the server is listening, and do not raise `maxThreads` when the root cause is unfinished database migrations.

## 46. Hands-On Exercise: Observing Startup Milestones

**Goal:** build a small Spring Boot MVC application and distinguish when the server initializes versus when the application becomes ready.

### Preparation

1. Create a Spring Boot 3.x/JDK 17 project with `spring-boot-starter-web`.
2. Use `OrdersApplication`/`HelloController` from section 4.
3. Add Actuator for health/readiness per appropriate configuration.
4. Enable sufficient startup logging without leaking secrets.
5. Run in an authorized local/staging environment without touching production databases.

### Scenario A — Normal Startup

~~~bash
./mvnw spring-boot:run
curl -i http://127.0.0.1:8080/hello
~~~

Record timestamps for Tomcat initialized, Tomcat started, Started OrdersApplication, `ApplicationReadyEvent` (if instrumented), and the HTTP response.

### Scenario B — Changing Port/Context Path

~~~properties
server.port=9090
server.servlet.context-path=/orders
~~~

Verify `/orders/hello` on 9090 returns 200; `/hello` on 9090 is no longer the right path in this example. Do not confuse mapping errors with the app failing to start.

### Scenario C — Bounded Startup Runner

Create a runner with a short delay **only in the lab** and measure the delta between Tomcat initialization, `ApplicationStartedEvent`, and `ApplicationReadyEvent`. Do not add artificial delays in production.

### Scenario D — Port Already Occupied

Start a test process occupying port 9090 (in an authorized environment), then restart the application. Inspect the root cause and exit status; never let the app falsely report READY.

### Scenario E — `RANDOM_PORT` Test

Run `HttpStartupTest` from section 42, verifying the test actually uses a runtime port and sends an HTTP request to a real server. Compare with `@WebMvcTest` to understand both test types.

The expected deliverable is a **verified timeline** rather than just a screenshot of a 200 endpoint.

## 47. Rollout Checklist for Spring Boot on Embedded Tomcat

**Build and Configuration**

- Select compatible, supported, and patched Spring Boot/JDK/Tomcat versions.
- Do not mix `javax.servlet.*` and `jakarta.servlet.*` across mismatched generations.
- Verify `spring-boot-starter-web` and web type match the architecture.
- Maintain a single authoritative `ServletWebServerFactory` source.
- Use `server.*` properties for standard config, customizers for special needs.
- Verify actual port/context path/bind address after rollout.
- Never embed credentials, keystore secrets, or tokens in artifacts.

**Lifecycle and Availability**

- Distinguish context refreshed, Tomcat initialized, started, and ready.
- Keep runners bounded/timed out; avoid unbounded batch jobs.
- Readiness ensures traffic arrives only when the app is ready.
- Liveness does not trigger restart storms when a shared DB goes down.
- Graceful shutdown and termination grace periods accommodate in-flight work.
- Client retry/idempotency policies exist for operations with side effects.

**Observability and Security**

- Collect startup/GC/JVM/Tomcat metrics and proxy end-to-end latency.
- Monitor both the main port and any separate management port.
- Never expose JMX or all Actuator endpoints publicly.
- Configure security filters, TLS/forwarded header trust, and body/header limits.
- Verify sessions/JNDI/data sources and dependency capacity when scaling.
- Maintain canary/rollback and real HTTP tests on the packaged artifact/container runtime.

## 48. Misconceptions to Avoid

**"Spring Boot always uses Tomcat."** False. Web type and dependencies determine the server, or there is no server.

**"Having `@RestController` automatically opens an HTTP port."** False. Controllers require Servlet/`DispatcherServlet` and a running web server.

**"Tomcat initialized means application ready."** False. Refresh, startup runners, and readiness have separate milestones.

**"A Servlet bean automatically goes through `DispatcherServlet`."** Not necessarily. `ServletRegistrationBean` has its own mapping.

**"Using `@ServletComponentScan` scans every `@Component` the same way."** False. Servlet component scanning and Spring component scanning serve different roles.

**"`server.port=0` means clients connect to port 0."** False. The OS selects the actual runtime port.

**"Actuator management health returning 200 proves the public API on the main port is fine."** Not always true when using a separate management web server or different network path.

**"Changing `server.tomcat.threads.max` fixes every timeout."** False. CPU, DB pools, proxies, and queues may be the actual bottleneck.

**"Graceful shutdown guarantees zero lost requests in every scenario."** False. Deadlines, client timeouts, process kills, and business semantics require separate design.

**"Boot JARs and external Tomcat WARs build the server the same way."** False. Embedded server factories differ from container-managed WAR initialization.

## 49. Conclusion

**Spring Boot creates and starts the web server by connecting the `ApplicationContext` lifecycle to an appropriate `WebServerFactory`.** In a Spring MVC application using embedded Tomcat, the flow normally goes from `SpringApplication.run` to `ServletWebServerApplicationContext`, auto-configures `TomcatServletWebServerFactory`, constructs Tomcat/ServletContext structures, and registers `DispatcherServlet` alongside Filters to accept requests.

Yet initializing Tomcat is not the whole startup. Spring beans, Servlet lifecycle, startup runners, readiness, and graceful shutdown still have distinct milestones. In production operations, **verify server type, effective port/config, HTTP endpoints, and health state**, while measuring startup duration, worker/connection limits, and dependencies. Understanding these milestones lets you deploy Spring Boot on Tomcat safely, diagnose startup failures accurately, and reduce disruption during rolling releases.

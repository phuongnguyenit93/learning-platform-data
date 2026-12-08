# Embedded Tomcat Differs from Standalone in Assembly and Management

Apache Tomcat can operate in two common ways: **standalone/external Tomcat**, installed as a separate server that receives WAR applications, or **embedded Tomcat**, included as a dependency of a Java application and started directly inside the process managed by the application. Both rely on Tomcat's Servlet container components — Connector, Catalina, Servlet lifecycle, classloader, session, and resources — yet **differ sharply in who assembles the components, who starts the JVM, and who is responsible for configuring, upgrading, and stopping the service**.

For example, one operations team has Tomcat installed in `/opt/tomcat`, deploys `shop.war` into `webapps`, and configures `server.xml`. Another team deploys the application as `shop-service.jar`, which contains the embedded Tomcat libraries inside; they simply run `java -jar shop-service.jar`. In the second case, Tomcat **is still present and processes HTTP as a servlet container**, rather than disappearing or automatically becoming a server that needs no operations.

The goal of this lesson is to understand the two assembly models, start embedded Tomcat in Java, compare its lifecycle and configuration with standalone, highlight trade-offs in Spring Boot, WAR/JAR, security, logging, session, JNDI, TLS, and explain when to choose each model.

## 1. Two Deployment Models for the Same Servlet Container

**Standalone:** the system or platform team provisions Tomcat first, then puts applications into it.

~~~text
OS / VM / container
└── Tomcat installation (CATALINA_HOME + CATALINA_BASE)
    ├── bin/catalina.sh, startup.sh, service wrapper
    ├── conf/server.xml, context.xml, logging.properties
    ├── lib/ (shared/container libraries)
    ├── logs/, temp/, work/
    └── webapps/
        ├── shop.war
        └── admin.war
~~~

**Embedded:** the application carries Tomcat libraries and starts the container via Java code or a framework.

~~~text
OS / VM / container
└── Java application process
    ├── main(): application bootstrap
    ├── Embedded Tomcat (dependencies)
    │   ├── Connector / Engine / Host / Context
    │   └── Servlet runtime
    ├── Business application
    ├── Libraries and application config
    └── Logs, cache, temp, metrics
~~~

The core difference does not lie in whether an HTTP request "passes through Tomcat": **both have Tomcat**. The difference lies in the **deployment unit** and **lifecycle control**.

## 2. Quick Comparison Table

| Aspect | Standalone Tomcat | Embedded Tomcat |
|---|---|---|
| Startup entry point | Tomcat scripts/service | Application `main()` or framework |
| Common artifact | WAR (exploded or packaged) | Runnable JAR, custom distribution, or application containing Tomcat dependencies |
| Who initializes the container? | Catalina bootstrap/config outside the WAR | Application/framework bootstrap |
| Connector configuration | Primarily `server.xml`, Tomcat config | Java code, properties, framework customizers |
| Upgrading Tomcat | Replace server installation/image | Upgrade Tomcat dependency and build/redeploy application |
| Upgrade blast radius | May affect multiple WARs in the same instance | Usually per application/deployment |
| Contexts | Can host multiple WARs | Usually one application, though technically still supports multiple Contexts |
| Classloader | Container/common and per-deployment webapp classloader | Dependency graph/app classloader and Context classloader per bootstrap |
| JNDI/Realm/cluster | Clear container configuration locations | Must be explicitly configured/integrated; not every resource is present automatically |
| Restart | Restart Tomcat instance, potentially affecting multiple apps | Restart application process, typically along with Tomcat |
| Logging/health/metrics | Server-level + per-webapp operations | Typically integrated with application logging/health/metrics |
| Benefits | Separates platform layer from WAR; manages multiple apps | Self-contained artifact, easy to align app/runtime and automate deployment |
| Risks | Server config drift, multiple apps sharing a failure domain | Each app is responsible for Tomcat version/security/config |

**Embedded does not mean lighter at runtime by every metric**, and standalone does not mean obsolete. Performance, availability, and security depend on **the actual version, code, configuration, and operations**.

## 3. Assembly Boundary: Server Contains App or App Contains Server?

A useful way to remember:

- **Standalone: server → application.** Tomcat is installed and started, then discovers/deploys WARs to provide a ServletContext.
- **Embedded: application → server.** `main()` or a framework initializes Tomcat components, wires Servlets/Filters/Listeners, and calls `start()`.
- **Both:** requests still pass through the HTTP Connector, Catalina pipeline, Context, and Servlet API.

~~~mermaid
flowchart LR
    subgraph S[Standalone]
      T[Tomcat process / bootstrap] --> W[Deploy WAR]
      W --> SC[ServletContext]
    end
    subgraph E[Embedded]
      M[Application main()] --> ET[Create embedded Tomcat]
      ET --> REG[Register Servlet / webapp]
      REG --> EC[ServletContext]
    end
    SC --> H[HTTP requests via Tomcat]
    EC --> H
~~~

The diagram shows the ownership/management flow, **not that two systems share a single Tomcat instance**.

## 4. Tomcat Components That Do Not Disappear When Embedded

Embedded Tomcat still needs the familiar logical layers:

| Component | Role | Status in embedded |
|---|---|---|
| `Connector` | Accepts HTTP/HTTPS, parses requests, response I/O | Still must be created and configured |
| `Service`/`Engine` | Dispatches requests to Host/Context | May be created by default by bootstrap |
| `Host` | Virtual host and Context mapping | Exists according to bootstrap configuration |
| `Context` | A web application/ServletContext | Created via code or framework |
| `Servlet`, `Filter`, `Listener` | Application lifecycle and pipeline | Registered via code/annotations/framework |
| `Session Manager` | Manages HttpSession | Still present, but HA must be configured separately |
| `Realm`/Security | Authentication/container security if used | Needs integration and verification |
| `Web resources`/JSP | Static resources, JSP compilation when provided | May require additional dependencies and configuration |
| `Classloader` | Isolates classes/resources per runtime model | Layout may differ from standalone WAR |

Moving from a standalone WAR to an executable JAR does not eliminate requirements for session fixation protection, request timeouts, TLS, thread limits, or lifecycle cleanup.

## 5. Lifecycle of Standalone Tomcat

A typical flow:

~~~text
Install Tomcat runtime
    ↓
Create/configure CATALINA_BASE
    ↓
Set JAVA_HOME / JVM opts / server.xml
    ↓
Start service: catalina.sh run / systemd
    ↓
Connector, Engine, Host initialized
    ↓
Deploy WAR/exploded Context
    ↓
ServletContext / filters / listeners initialized
    ↓
Serve requests
    ↓
Undeploy/redeploy WAR or stop Tomcat service
~~~

Server operations can change `server.xml`, configure connectors, and update the Tomcat version without modifying WAR source code, **but compatibility must still be tested**. Multiple WARs sharing one instance mean that changing JVM flags or a Connector can impact all applications.

`CATALINA_HOME` typically points to the binary installation, while `CATALINA_BASE` holds the instance's own configuration/runtime data. Both variables can point to the same location in simple setups, though separating them is useful when running multiple instances.

## 6. Lifecycle of Embedded Tomcat

A typical flow:

~~~text
Resolve Tomcat dependencies alongside the application
    ↓
Build runnable JAR / image
    ↓
Start JVM: application main()
    ↓
Load app config, create Tomcat / Connector / Context
    ↓
Register Servlet / Filter / Listener
    ↓
Start Tomcat and accept HTTP
    ↓
Publish readiness after app initialization
    ↓
Receive shutdown signal
    ↓
Stop accepting new traffic, drain, close resources
    ↓
Tomcat stop/destroy and JVM exit
~~~

A framework can automate most of the bootstrap steps. However, **ownership still stays within the application release process**: changing the dependency/runtime version requires a new build; modifying connector config usually goes through app config/image and rollout as well.

With embedded, the deployment unit and server runtime usually share the same release version, reducing one form of configuration drift across machines, but it also means **each service must track and patch its own Tomcat version**.

## 7. Embedded Tomcat Does Not Equal Spring Boot

**Embedded Tomcat is a set of libraries/APIs**. Spring Boot is only one of the frameworks that use embedded Tomcat to run web applications.

There are at least three approaches:

1. **Plain embedded API:** Java `main()` creates `org.apache.catalina.startup.Tomcat`, registers Servlets/Context, starts, and awaits.
2. **Framework-managed embedded:** Spring Boot or a similar framework creates and configures Tomcat using auto-configuration/customizers.
3. **Hybrid/custom runtime:** an application or another launcher packages Tomcat with custom configuration; it can integrate multiple Contexts when needed.

You must distinguish:

- `tomcat-embed-core` is a library from the Apache Tomcat project.
- `spring-boot-starter-web` typically selects embedded Tomcat in the common Servlet-stack configuration, depending on dependencies and Boot version.
- Spring Boot also provides auto-configuration, DI, config loading, lifecycle, actuator, metrics, and many utilities that **are not inherent properties of Tomcat embedded core**.

Do not infer that "using embedded" means "using Spring", or that "switching Tomcat to Jetty/Undertow" requires no changes to other dependencies/configs.

## 8. Consistent API Namespaces and Versions

The Servlet API version determines source code imports:

| Typical runtime | Servlet API | Source import |
|---|---|---|
| Tomcat 9 | Java EE Servlet 4.0 | `javax.servlet.*` |
| Tomcat 10.1 | Jakarta Servlet 6.0 | `jakarta.servlet.*` |
| Tomcat 11 | Jakarta Servlet 6.1 | `jakarta.servlet.*` |

Minimum JDK levels depend on the Tomcat branch; for example, Tomcat 10.1 supports Java 11 and above, while Tomcat 11 requires Java 17 and above. The demo code below uses **Java 17 and Tomcat 10.1**, matching the namespace. When deploying, you must verify the exact version supported by your organization and security patch level.

**Do not mix `javax.servlet.HttpServlet` and `jakarta.servlet.HttpServlet` in the same app** expecting Tomcat to convert them automatically. Namespace migration can affect Servlets, Filters, Listeners, WebSockets, JSP/taglibs, and third-party libraries.

Special note: Java SE APIs such as `javax.sql.DataSource` and `javax.naming.InitialContext` **still belong to the `javax` namespace** on Tomcat 10.1; do not blindly change them to `jakarta.sql`.

## 9. Preparing a Pure Java Embedded Tomcat Application

Lab goal: build a Java application that starts Tomcat by itself, registers a Servlet at `/hello`, tests the port, stops in a controlled manner, and identifies the server components managed by `main()`.

Expected structure:

~~~text
embedded-tomcat-demo/
  pom.xml
  src/
    main/
      java/
        com/
          example/
            EmbeddedMain.java
~~~

This is an **illustrative project structure inside the lesson**, not an instruction to create these files in the current workspace.

Prerequisites to run the lab:

- JDK 17 and a compatible Maven version.
- An available HTTP port, defaulting to 8080.
- Write permissions for the temp/base directory.
- Maven can download dependencies from an allowed repository.
- Do not run on a production node.
- Choose a **maintained and approved Tomcat 10.1.x patch** before using it for real deployments.

## 10. Maven Dependency for tomcat-embed-core

A minimal `pom.xml` example to build an executable JAR with the Maven Shade plugin:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
           https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>embedded-tomcat-demo</artifactId>
    <version>1.0.0</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <tomcat.version>10.1.34</tomcat.version>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.apache.tomcat.embed</groupId>
            <artifactId>tomcat-embed-core</artifactId>
            <version>${tomcat.version}</version>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
                <configuration>
                    <release>17</release>
                </configuration>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-shade-plugin</artifactId>
                <version>3.6.0</version>
                <executions>
                    <execution>
                        <phase>package</phase>
                        <goals><goal>shade</goal></goals>
                        <configuration>
                            <transformers>
                                <transformer implementation="org.apache.maven.plugins.shade.resource.ManifestResourceTransformer">
                                    <mainClass>com.example.EmbeddedMain</mainClass>
                                </transformer>
                            </transformers>
                        </configuration>
                    </execution>
                </executions>
            </plugin>
        </plugins>
    </build>
</project>
~~~

**Note on version:** `10.1.34` is only an **older release used to illustrate dependency declaration**, not a current security recommendation. **Before running or packaging for deployment, replace it with a supported and organization-approved Tomcat 10.1.x patch**; set the same version for all `tomcat-embed-*` modules. The `tomcat.version` property in the example manages the dependency version; update this property value when upgrading patches.

A real-world application has many other libraries and requires dependency management/BOM, SBOM, CVE scanning, and integration tests. Do not treat the Shade plugin as the only way to build an executable artifact: Spring Boot has its own repackaging mechanism; do not arbitrarily combine two packaging mechanisms.

## 11. Java main Initializing Tomcat and a Servlet

Create `src/main/java/com/example/EmbeddedMain.java`:

~~~java
package com.example;

import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.apache.catalina.Context;
import org.apache.catalina.LifecycleException;
import org.apache.catalina.startup.Tomcat;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

public final class EmbeddedMain {
    public static void main(String[] args) throws Exception {
        int port = Integer.parseInt(
            System.getProperty("http.port", "8080"));

        // Demo: create writable directories for base and docBase.
        Path base = Files.createTempDirectory("embedded-base-");
        Path docBase = Files.createTempDirectory("embedded-web-");

        Tomcat tomcat = new Tomcat();
        tomcat.setBaseDir(base.toString());
        tomcat.setPort(port);

        // Empty context is the root of this application.
        Context context = tomcat.addContext(
            "", docBase.toAbsolutePath().toString());

        Tomcat.addServlet(
            context,
            "hello",
            new HttpServlet() {
                @Override
                protected void doGet(HttpServletRequest request,
                                     HttpServletResponse response)
                        throws IOException {
                    response.setContentType(
                        "text/plain;charset=UTF-8");
                    response.getWriter().println(
                        "Hello from embedded Tomcat");
                }
            });
        context.addServletMappingDecoded("/hello", "hello");

        // Ensure HTTP Connector is created before start.
        tomcat.getConnector();

        Runtime.getRuntime().addShutdownHook(new Thread(() -> {
            try {
                tomcat.stop();
                tomcat.destroy();
            } catch (LifecycleException e) {
                System.err.println(
                    "Error stopping embedded Tomcat: " + e);
            }
        }, "embedded-tomcat-shutdown"));

        tomcat.start();
        System.out.println(
            "HTTP server started on port " + port);

        // Keep main thread alive waiting for server shutdown.
        tomcat.getServer().await();
    }

    private EmbeddedMain() { }
}
~~~

This sample intentionally **does not use `web.xml`, WAR, or Spring Boot**: the app registers the Servlet via programmatic API. It is suited for understanding assembly relationships; it does not provide authentication, HTTPS, actuator, structured logging, or complete graceful drain.

`Tomcat.addServlet(...)` adds the Servlet to the Context, while `addServletMappingDecoded(...)` binds the URL path. `tomcat.getConnector()` forces the Connector to be created; `tomcat.start()` initializes the lifecycle; `getServer().await()` keeps the application running via Tomcat's wait mechanism; the shutdown hook calls `stop()` and `destroy()` when the JVM terminates orderly.

**Temp directories are only for the lab**: repeated runs may leave them behind. Production requires explicit base/work/log/temp configuration, least-privilege permissions, and policy-based cleanup/retention. Do not rely solely on a JVM shutdown hook for all scenarios, because `SIGKILL` or OOMKill prevents hooks from running.

## 12. Building and Running the Lab

From the demo directory once Maven/JDK are installed:

~~~bash
mvn -q -DskipTests package
java -Dhttp.port=8080 \
    -jar target/embedded-tomcat-demo-1.0.0.jar
~~~

From another terminal:

~~~bash
curl --fail-with-body --show-error \
    "http://127.0.0.1:8080/hello"
~~~

Expected output:

~~~text
Hello from embedded Tomcat
~~~

To choose a different port:

~~~bash
java -Dhttp.port=9090 \
    -jar target/embedded-tomcat-demo-1.0.0.jar
~~~

In environments needing support for older `curl` versions without `--fail-with-body`, you can use `-i` or `--fail`. The commands are local lab examples; do not open a public HTTP Connector just to prove embedded runs.

**Remember:** a JAR file only runs when it has a `Main-Class` manifest and dependencies packaged properly. `maven-shade-plugin` in the example produces a runnable artifact; without the plugin, a regular JAR does not automatically include all Tomcat libraries.

## 13. Comparing "Embedding a Servlet" and "Deploying a Webapp"

The demo code uses `tomcat.addContext("", docBase)` and registers a Servlet directly. However, embedded Tomcat can also use `addWebapp` to initialize a web application following a WAR/exploded application layout:

~~~java
Tomcat tomcat = new Tomcat();
tomcat.setBaseDir("/var/tmp/tomcat-lab");
tomcat.setPort(8080);

Context context = tomcat.addWebapp(
    "/shop", "/opt/demo/shop-webapp");

tomcat.getConnector();
tomcat.start();
tomcat.getServer().await();
~~~

**This is an illustrative snippet**; `/opt/demo/shop-webapp` must exist and have a valid webapp structure. Unlike `addContext`, `addWebapp` handles additional web application deployment/configuration logic per the corresponding Tomcat API; running JSP, annotation scanning, WebSocket, and specific libraries may require extra dependencies/config.

| Approach | Suitable when | Watch out for |
|---|---|---|
| `addContext` + `Tomcat.addServlet` | Small apps, demos, manually controlled bootstrap | Must manually register needed Servlets/Filters/resources |
| `addWebapp` | Wanting to initialize a webapp with WAR/exploded layout | `WEB-INF` structure, classloading, docBase, descriptors |
| Framework-managed embedded | Services using DI/auto-configuration (e.g., Spring Boot) | Depends on framework lifecycle and config properties |

**Do not assume "embedded" means "cannot run a WAR"**: embedded can boot a Context from a webapp; however, the goal is usually direct integration inside the application artifact rather than operating a standalone Tomcat installation.

## 14. Common Embedded Tomcat Modules

Depending on requirements, embedded Tomcat has multiple artifacts:

| Module | General role | When needed |
|---|---|---|
| `tomcat-embed-core` | Servlet container, HTTP Connector, and core components | Most embedded applications |
| `tomcat-embed-jasper` | JSP compiler/runtime integration | When the application renders JSP |
| `tomcat-embed-websocket` | WebSocket server support | When the application uses Jakarta WebSocket |
| Related Jakarta/EL libraries | Dependencies by feature/framework | Check dependency tree and compatibility |

The exact artifact list and dependencies vary by Tomcat branch/version. Do not combine a `10.1.x` module with an `11.x` module or load two incompatible Servlet APIs.

Do not add JSP/Jasper if the application only serves JSON APIs and does not use JSP, unless required by a framework/dependency. This reduces attack surface and unnecessary artifact size, though it **does not guarantee performance improvement**.

## 15. Distinguishing Executable JAR, WAR, and Server Installation

Common packaging approaches:

~~~text
Standalone model:
  tomcat binary/runtime image
  + deployable shop.war
  + server configuration/environment

Embedded model:
  shop-service executable JAR (application + embedded server libs)
  + environment configuration/secrets
  + JVM runtime/container image
~~~

With Spring Boot, an executable JAR usually has a special structure consisting of a loader layer and nested libraries, **not necessarily the same "flat shaded JAR" format** as Maven Shade. With non-Boot applications, a shaded JAR or another packaging with an appropriate launcher/classpath can be used.

A WAR can be deployed onto standalone Tomcat; some frameworks support building an executable WAR from the same codebase that runs directly **or** deploys externally if properly configured. This depends on the framework, build plugins, and dependency scopes; do not apply mechanically.

Do not treat "JAR" as definitive proof that an app uses embedded Tomcat: a JAR might just be a library or CLI app, while a WAR might still be used by an embedded launcher.

## 16. How Classloaders Change When Switching Models

Standalone Tomcat typically separates:

- **Bootstrap/System/Common classloaders:** JVM and container-shared libraries.
- **Webapp classloader:** code and dependencies belonging to each Context/WAR under Tomcat's classloading policy.
- **Additional classloaders** created by frameworks or applications.

With an embedded JAR, server code and application code may reside together in the launcher's dependency graph/classloader, while the Context still has a webapp classloader mechanism depending on how it is created. Loading resources/JSPs/classpath entries may differ from legacy WAR applications.

Migration risks:

- Code using `getRealPath()` assuming a fixed filesystem path.
- Resources in `WEB-INF/classes` no longer found under the same layout.
- JSP compiler unable to locate web resource paths or missing Jasper.
- JDBC drivers/libraries previously placed in `CATALINA_HOME/lib` no longer on the classpath.
- Thread context classloader unsuitable when running asynchronous tasks.
- ServiceLoader/annotation scanning needing verification with nested JAR packaging.
- Duplicate versions of Servlet API or logging libraries.

**Do not copy the entire standalone `lib/` into an embedded JAR**. Declare dependencies explicitly, eliminate conflicts, and run integration tests against the actual artifact.

## 17. How Configuration Management Locations Change

In standalone, server configuration typically lives in `CATALINA_BASE`. With embedded, the same decisions can be expressed via **Java API, framework properties, environment variables, and externalized configuration**.

| Decision | Standalone Tomcat | Embedded Tomcat |
|---|---|---|
| HTTP port | `server.xml` Connector | `tomcat.setPort(...)` or framework property |
| Worker threads | Connector/Executor in `server.xml` | Java API/Executor or properties |
| HTTPS/TLS | SSLHostConfig/Certificate or proxy | Programmatic TLS/framework or proxy |
| Context path | WAR name, Context descriptor | `addContext`, `addWebapp`, or framework config |
| Servlet/Filter | `web.xml`, annotations, registration | Programmatic registration or framework |
| JNDI Resource | Context/GlobalNamingResources/ResourceLink | Manually configure resource or use framework DataSource |
| Logging | JULI `logging.properties`, AccessLogValve | App/framework logging, Tomcat access log setup |
| Session Manager | Context/Cluster configuration | Embedded manager config or session store integration |
| JVM heap/GC | `setenv.sh`/service wrapper | `java -Xmx... -jar`, runtime/image flags |
| Security patches | Upgrade Tomcat installation | Upgrade dependency, rebuild, and redeploy app |

A common migration pitfall: **editing the old `server.xml` when the executable JAR does not read that file at all**. A launcher that constructs Tomcat purely in Java will not automatically use `/opt/tomcat/conf/server.xml`.

Similarly, application properties can be overridden by environment/profiles; verify the **actually applied effective configuration**, not just by reading a single file.

## 18. Spring Boot Integrating Embedded Tomcat

In a Spring Boot application running the **Servlet web stack**, the framework creates a web server factory, configures Tomcat/Connector/Context, and manages startup alongside the application context:

~~~text
java -jar shop-service.jar
    |
    v
SpringApplication.run(...)
    |
    +-- Configuration / dependency injection
    +-- TomcatServletWebServerFactory
    |       +-- Connector / Context
    |       +-- Servlet / Filter / Listener
    +-- Health / metrics / lifecycle
    |
    v
Application ready
~~~

Example `application.properties` on supported Spring Boot versions:

~~~properties
server.port=8080
server.servlet.context-path=/shop
server.tomcat.threads.max=200
server.tomcat.threads.min-spare=20
server.tomcat.max-connections=8192
server.shutdown=graceful
spring.lifecycle.timeout-per-shutdown-phase=30s
management.endpoint.health.probes.enabled=true
~~~

The numbers are illustrative only, not production sizing defaults. Property names/defaults can change across Spring Boot versions, especially if the app customizes the server factory or uses a different server. Always cross-check the documentation for the version locked in your build.

Note: `server.tomcat.threads.max` is **Spring Boot configuration**, not `server.xml` syntax. Spring Boot provides DI, auto-config, metrics/actuator, and many other capabilities **not available simply by adding `tomcat-embed-core`**.

## 19. Customizing the Connector via Framework Extensions

Frameworks provide hooks/customizers if deeper configuration than properties is needed. For example, in the Spring Boot Servlet stack:

~~~java
import org.springframework.boot.web.embedded.tomcat.TomcatServletWebServerFactory;
import org.springframework.boot.web.server.WebServerFactoryCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class TomcatServerConfiguration {
    @Bean
    WebServerFactoryCustomizer<TomcatServletWebServerFactory>
    tomcatCustomizer() {
        return factory -> factory.addConnectorCustomizers(
            connector -> connector.setProperty(
                "maxParameterCount", "1000")
        );
    }
}
~~~

This snippet illustrates an **extension point**. Do not assume every field in `server.xml` can be passed via `setProperty`. Some attributes belong to ProtocolHandler, Context, Valve, or Executor, and APIs can change between versions.

When properties, environment overrides, and customizers coexist:

1. Identify the framework's configuration precedence order.
2. Verify final Connector/Context settings using integration tests or metrics/JMX.
3. Establish clear ownership for each customizer.
4. Avoid having multiple libraries adjust the same field.
5. Test after upgrading Spring Boot/Tomcat.

Embedded **does not automatically create every Realm, JNDI, security Valve, or clustering config** that a standalone instance previously used.

## 20. JVM Options Are Still Managed Outside the Servlet API

Embedded does not mean skipping JVM tuning or OS-level service management. For example:

~~~bash
java \
  -Xms512m \
  -Xmx2g \
  -XX:+ExitOnOutOfMemoryError \
  -Dhttp.port=8080 \
  -jar shop-service.jar
~~~

These numbers are only for learning JVM flag structure. Review OOM policies, restarts, and crash evidence when enabling `ExitOnOutOfMemoryError`.

Standalone may get JVM options from `setenv.sh` or a service wrapper; embedded typically gets them from container/image entrypoint, launcher command, systemd unit, or environment. Shared considerations:

- Heap is only part of RSS/native memory.
- CPU quota determines actual available CPUs.
- GC pauses affect latency.
- Thread stacks, metaspace, code cache, and direct buffers still need memory budget.
- JFR/`jcmd` are useful when investigating both models.

Do not adjust `-Xmx` of an old Tomcat service if the app now runs via a standalone JVM command.

## 21. JNDI DataSource and Application-Managed Pool

In standalone, an application might look up `java:comp/env/jdbc/OrdersDB` because the Tomcat Context declares a Resource:

~~~xml
<Context>
    <Resource
        name="jdbc/OrdersDB"
        auth="Container"
        type="javax.sql.DataSource"
        factory="org.apache.tomcat.dbcp.dbcp2.BasicDataSourceFactory"
        driverClassName="org.postgresql.Driver"
        url="jdbc:postgresql://db.internal:5432/orders"
        username="orders_app"
        password="EXAMPLE_ONLY"
        maxTotal="30"
        maxWaitMillis="3000" />
</Context>
~~~

**Using embedded does not automatically make the JNDI Resource above appear**. If the launcher only creates `addContext()` and `addServlet()` without any resource configured, the lookup fails.

Two options:

- **Keep JNDI:** configure naming/Context Resource in the embedded runtime or corresponding framework integration and verify lookup/lifecycle.
- **Application-managed DataSource:** the framework creates a JDBC pool, such as HikariCP, from application configuration and injects it into services/DAOs.

Do not accidentally create **two pools** pointing to the same database. Verify which pool the code uses, cluster-wide connection counts, and how the pool is closed when the app stops.

`javax.sql.DataSource` and `javax.naming.InitialContext` are Java SE APIs that retain the `javax` namespace in Tomcat 10.1, even though Servlets use `jakarta`.

## 22. HTTPS/TLS and Reverse Proxy

In standalone, TLS can be configured on the `server.xml` Connector. Embedded uses Java/framework TLS settings or places a proxy/ingress in front to terminate TLS.

~~~text
Browser -- HTTPS --> Reverse proxy / ingress
                          |
                          | HTTP or HTTPS backend
                          v
                    Embedded Tomcat
                          |
                          v
                     Servlet API
~~~

Items to verify:

- Certificate/keystore rotation at the proper TLS termination layer.
- Backend is not directly accessible outside network policy.
- Original `Host`, scheme, and port are accurately received by the app to generate redirects.
- `Forwarded`/`X-Forwarded-*` are trusted only from trusted proxies.
- Appropriate `Secure`, `HttpOnly`, and `SameSite` flags on session cookies.
- HSTS, TLS versions, cipher policies, and certificate validation.
- If proxy→app crosses an untrusted network, protect that hop with TLS/mTLS per threat model.
- Do not allow clients to set trusted identity/forwarded headers themselves to bypass authentication.

Spring Boot may support `server.forward-headers-strategy` and Tomcat's `RemoteIpValve` depending on version. **Do not enable trusting arbitrary forwarded headers from the Internet** just to fix redirect issues.

## 23. Logging and Monitoring: Same Needs, Different Owner

Both models require:

- Startup/stop logs and access logs.
- Structured application logging/correlation IDs.
- GC/JVM logs/JFR for diagnostics.
- Metrics for Connector/Executor, HttpSession, and JDBC pool.
- Log rotation/retention and secret protection.

Standalone typically uses JULI config and `AccessLogValve` in server configuration. Embedded can use the app's logging framework, stdout/stderr collectors, and framework settings.

Spring Boot example:

~~~properties
server.tomcat.accesslog.enabled=true
server.tomcat.accesslog.pattern=%h %l %u %t "%r" %s %b
~~~

The pattern is illustrative. Production should avoid logging tokens, session IDs, Authorization headers, and raw queries containing sensitive data; consider adding request duration and correlation ID.

An executable JAR might not generate `catalina.out` like standalone scripts do, because logs go to stdout, systemd journal, or a container collector. Do not diagnose "Tomcat is not logging" simply because you looked in the wrong place.

## 24. Process Alive Does Not Equal Application Ready

With embedded, you must also distinguish:

- **Process:** the JVM is still running.
- **Liveness:** can the instance still make progress or does it need a restart?
- **Readiness:** is the app qualified to receive new traffic?
- **Dependency health:** are DB/queue/identity services able to serve?
- **Business SLI:** are user request success/latency meeting targets?

Example:

~~~text
Process               RUNNING
Embedded Connector    LISTEN :8080
GET /health/live      200
GET /health/ready     503
DB primary            unavailable
~~~

Liveness 200 and readiness 503 can be **simultaneously true**. Do not endlessly restart every embedded Tomcat when the shared outage is in the database.

With plain embedded, the developer must register a health Servlet/metric exporter or integrate a library themselves. Spring Boot Actuator can assist if included in dependencies/config, though endpoint exposure, security, and health indicators must be verified per version.

## 25. Graceful Shutdown and Lifecycle Ownership

In standalone, the service manager starts/stops Tomcat's bootstrap. In embedded, the application/framework manages the Tomcat lifecycle and application-owned resources.

~~~mermaid
sequenceDiagram
    participant O as Orchestrator
    participant A as Application
    participant LB as Load balancer
    participant T as Embedded Tomcat
    participant D as DataSource / jobs

    O->>A: Shutdown signal
    A->>A: Mark NOT_READY
    LB->>A: Readiness probe
    A-->>LB: 503
    LB->>LB: Stop routing new requests
    O->>A: Grace period
    A->>T: Stop serving / drain according to policy
    A->>D: Close pools and schedulers
    A->>T: stop / destroy
    A-->>O: Exit
~~~

The diagram describes the **target goal** rather than guaranteeing the exact ordering of every framework. A JVM shutdown hook does not automatically guarantee draining WebSockets, long-polling, in-flight requests, or sticky sessions.

Key requirements:

1. Set readiness to false before stopping.
2. Give the load balancer time to remove the node.
3. Have a reasonable deadline for in-flight requests.
4. Stop schedulers, executors, and consumer loops, and close the DataSource.
5. Handle `SIGTERM`, grace periods, and `SIGKILL`/OOMKill cases where hooks do not run.
6. Avoid closing connection pools before tasks currently using them finish, if avoidable.
7. Observe liveness, readiness, active requests, and error rate during rollout.

Restarting **an executable JAR** typically stops both the app and embedded Tomcat. Restarting a **standalone instance** can affect multiple WARs sharing the same JVM.

## 26. HttpSession, Sticky Routing, and Replication

Embedded still uses Tomcat's `HttpSession`. With multiple replicas, local sessions reside inside each process by default:

~~~text
             Load balancer
              /        \
             v          v
       shop-service-A  shop-service-B
       Embedded Tomcat Embedded Tomcat
       Local session   Local session
~~~

Options:

- Sticky sessions/affinity at the load balancer.
- Tomcat cluster manager/Tribes replication if actively configured properly.
- External session store via a compatible framework/library.
- Stateless authentication and durable business state.

**Embedded does not automatically enable DeltaManager/BackupManager.** Some frameworks provide session-store integrations, but you must verify TTL, logout, serialization, failover, and store load. Replication also does not migrate open WebSockets, JDBC transactions, or in-flight requests between two JVMs.

## 27. Worker Threads and Downstream Capacity

Performance principles remain unchanged:

- `maxThreads` governs worker count when not using a shared Executor.
- `maxConnections` does not equal concurrent servlet requests.
- NIO keep-alive sockets do not hold a worker continuously while idle.
- JDBC pools and outbound HTTP pools have their own limits.
- Async Servlets/virtual threads do not make database capacity infinite.
- CPU-bound work does not become faster simply by adding more workers.
- Blocking I/O requires checking wait times and downstream headroom.
- `acceptCount` is not an unbounded business queue.

An executable JAR does not auto-tune parameters. If there are 10 replicas and each uses a 30-connection JDBC pool, the database could see **300 max connections** before adding other apps and rolling surges. You must calculate cluster-wide totals.

## 28. Filesystem, Static Assets, JSP, and Uploads

Standalone WARs are typically expanded under `webapps`. An embedded executable JAR may place content inside nested libraries or classpath resources.

Things to check:

- `ServletContext.getRealPath()` may return `null` or not represent a writable path.
- Do not write uploads or business state into the JAR or application resources.
- Static assets must be served from the classpath or properly configured storage.
- JSP needs Jasper/compiler and web resource/classloader integration.
- Temporary directories and multipart uploads must have writable paths with least-privilege permissions.
- Read-only container filesystems need proper writable mounts for cache/temp/log.
- Data inside containers may be lost on restart unless durable volumes/stores are used.

**Converting a WAR to an executable JAR does not guarantee every JSP/taglib/WebSocket/static resource works identically.** Regression-test asset resolution and context paths.

## 29. Runtime Layout in Container Images

~~~text
Standalone image:
  /usr/local/tomcat/...
  /usr/local/tomcat/webapps/shop.war
  CMD catalina.sh run

Embedded image:
  /opt/app/shop-service.jar
  ENTRYPOINT java -jar /opt/app/shop-service.jar
~~~

This is a file layout diagram, not a production Dockerfile. Both need a patched JVM, non-root OS user, CPU/memory limits, health probes, secret injection, TLS/network policy, logging, SBOM, signal handling, and graceful termination.

Embedded is convenient when app/runtime share a versioned artifact/image; standalone is convenient when the platform team operates a shared Tomcat installation and a separate WAR pipeline.

## 30. One or Multiple Web Applications in the Same JVM?

Standalone can deploy multiple Contexts:

~~~text
Tomcat process
  /shop
  /admin
  /report
~~~

Apps may share JVM heap, GC, Connector, Executor, and failure domain. One app leaking or stalling can impact other Contexts.

Embedded commonly chooses **one service/one JVM**:

~~~text
shop-service.jar   -> Tomcat + /shop
admin-service.jar  -> Tomcat + /admin
report-service.jar -> Tomcat + /report
~~~

Advantages: independent scaling/releases and process-level isolation. Trade-offs: higher total JVM count, additional memory usage, and separate service discovery/observability/patching.

**Embedded is not technically limited to one Context**; the API can create multiple Contexts. Choosing the number of applications per JVM is an architectural decision, not a rigid limitation of the distribution.

## 31. Security Update Ownership

| Task | Standalone | Embedded |
|---|---|---|
| Patch Tomcat CVE | Upgrade server binary/instance image | Upgrade dependency, build/redeploy artifact |
| Servlet API compatibility | Platform coordinates with WAR teams | App team tests dependency/app |
| Patch JDK/runtime | Ops/Platform | App/Platform manages image/launcher |
| TLS certificate/keystore | Tomcat/proxy owner | App/proxy owner |
| Access logs/security headers | Server pipeline + app | Framework config + proxy |
| Network isolation | Firewall/host | Container/Service network policy |
| SBOM/CVE inventory | Runtime installation + WAR | Application dependency graph + image |
| Rollback | WAR and/or server installation | App image/artifact tag |

**Embedded Tomcat is not patched just because the host has a newer standalone Tomcat installed**. The `tomcat-embed-*` libraries inside the artifact must be upgraded through their own pipeline.

Conversely, upgrading standalone Tomcat does not automatically patch libraries bundled inside a WAR. Clear inventory and responsibilities are required wherever Tomcat is used.

## 32. Avoiding Dependency/API Version Mismatches

A build can break when mixing:

~~~text
Application code:           Jakarta Servlet API 6.x
tomcat-embed-core:          10.1.x
tomcat-embed-jasper:        11.x
legacy framework:           javax.servlet.* dependent
~~~

Symptoms: `ClassCastException`, `NoSuchMethodError`, `NoClassDefFoundError`, JSP startup failure, filters/servlets not registering properly.

Actions needed:

1. Use the dependency management/BOM recommended by the framework.
2. Keep `tomcat-embed-*` on the same branch and compatible patch.
3. Inspect the dependency tree and runtime classpath.
4. Do not treat `javax.servlet` and `jakarta.servlet` as interchangeable.
5. Test JSP, WebSocket, and session/authentication after upgrades.
6. Do not override framework-managed versions without verifying support.
7. Track security advisories/CVEs and maintain an SBOM.

Do not remove duplicate dependencies by blindly adding exclusions without determining which classloader/runtime loads which class.

## 33. Is Embedded Faster Than Standalone?

There is no default conclusion. With the same Tomcat/JDK version, Connector, Servlet code, and resource configuration, both models can achieve nearly identical performance. Actual differences typically stem from:

- Framework auto-configuration, Filter chains, and middleware.
- Number of Contexts in the same JVM and load from other applications.
- Thread pool/Executor, JDBC pool, and outbound HTTP pool.
- VM/container CPU/memory quotas.
- GC, JIT warm-up, classloading, and JVM configuration.
- Session state, JSP compilation, or resource resolution.
- Reverse proxy, TLS termination, and network topology.
- Dependency packaging, classpath scanning, and startup initialization.

Embedded can reduce manual WAR deployment steps and keep runtime/app versions consistent; that **does not mean every request is faster or uses less RAM**. A standalone instance hosting multiple WARs sometimes uses fewer total resources than three separate JVMs, though it creates a shared failure domain.

### A Valid Benchmark Must Control Variables

When comparing:

1. Same Tomcat/JDK patch, hardware/CPU quota.
2. Same version of application business code.
3. Same thread/connection limits and JVM options.
4. Same instance count, DB pool, and downstream conditions.
5. Same HTTP/TLS proxy path.
6. Warm up JVM/JIT and connection pools.
7. Measure RPS, p50/p95/p99, 5xx, CPU, heap/GC, and startup time.
8. Repeat multiple runs and record results by workload.
9. Separate Spring Boot/framework effects from Tomcat packaging effects.

Do not conclude from "embedded starts faster locally" that production overall will have higher throughput.

## 34. When to Choose Standalone vs. Embedded?

| Context | Usually leans toward | Reasons and conditions |
|---|---|---|
| Multiple legacy WARs already running stably together | Standalone | Existing Catalina administration, JNDI/Realm, WAR deployment |
| A Java Servlet microservice built into its own image | Embedded | Single clear artifact/version, per-service autoscaling and rollout |
| Team has standardized on Spring Boot deployment | Framework-managed embedded | Framework manages startup/config/metrics; must track patches |
| Need central server configuration controlled by platform team | Standalone or platform-managed image | Clear owner split; controls shared impact |
| Want to release each app without restarting others | Embedded or multi-instance standalone | Isolation is typically better with one app/JVM |
| Legacy JSP/taglib/JNDI/Realm/classloader assumptions | Test before choosing | Do not migrate solely because of trends |
| K8s/autoscaling with per-app images | Embedded is often convenient | Still requires health probes, session strategy, resource budgets |
| Need to patch Tomcat across many apps | Depends on ownership | Central patching has operational advantage; embedded needs automated pipelines |
| One process needs to create multiple Contexts dynamically at runtime | Either can work | Application lifecycle management must be explicitly designed |

**The right question is not "is embedded more modern?"**, but "which model fits our team ownership, release workflow, dependency graph, isolation, security, and system SLOs?"

## 35. Migrating from Standalone WAR to Embedded: Technical Checklist

Suppose you initially have:

~~~text
Standalone Tomcat 10.1
  /conf/server.xml
  /conf/Catalina/localhost/shop.xml
  /lib/postgresql-driver.jar
  /webapps/shop.war
  /logs/
  external LB
~~~

When moving to an app that boots embedded Tomcat, proceed step by step:

1. **Inventory current runtime:** Tomcat/JDK version, Connector/Executor, TLS, Context path, Host, redirects, Valves, Realm, session manager, and deployed WARs.
2. **Inventory WAR dependencies:** Servlet/Jakarta API, JSP/EL, WebSocket, JDBC drivers, logging, security libraries, and libraries only in `CATALINA_HOME/lib`.
3. **Choose bootstrap model:** plain embedded API or framework-managed (e.g., Spring Boot); define who calls start/stop and who creates Contexts.
4. **Lock versions:** choose a compatible Tomcat/JDK branch and approved patch; use BOM/dependency management.
5. **Migrate Connector config:** port, threads, max connections, timeouts, proxy metadata, TLS strategy, and AccessLogValve.
6. **Migrate Context config:** path, resources, encoding, session timeout, cookies, MIME/static assets, Filter/Servlet/Listener registration.
7. **Redesign DataSource/JNDI:** decide whether to keep JNDI or use an app-managed pool, avoiding accidental duplicate pools.
8. **Verify classloaders and resources:** JSP, TLD, `WEB-INF`, static files, multipart uploads, `getRealPath()`, ServiceLoader.
9. **Confirm security:** authentication, authorization, CSRF, Secure/HttpOnly cookies, trusted proxy headers, and security response headers.
10. **Design session strategy:** sticky, replication/external store, or stateless; test logout/failover.
11. **Define health and shutdown:** readiness, liveness, startup grace, SIGTERM drain, closing pools/threads.
12. **Package artifacts:** executable JAR/image with Java runtime, non-root user, SBOM, and vulnerability scanning.
13. **Create integration tests:** endpoints/status/TLS/cookies, failover, JSP/WebSocket, startup/shutdown, health.
14. **Canary rollout:** run a new node with small traffic, measuring p95/p99, errors, heap/GC, JDBC pool, logs.
15. **Ensure rollback capability:** keep old artifact/image, verify session/database schema compatibility, not just swapping the binary.
16. **Update runbooks:** config locations, how to start/restart, logs/metrics/JFR, owners, and Tomcat patching procedure.

**Do not overlook hidden configurations** such as global JDBC Resources, custom Realms, AccessLogValve, classloader libraries, or `JvmRoute`: they may be critical parts keeping the legacy WAR working that an executable JAR does not automatically carry over.

## 36. Migrating the Other Direction: Embedded App to Standalone WAR

A framework-managed embedded application can be converted to deploy under external Tomcat **if the framework supports it and the app is properly configured**:

- Choose WAR packaging instead of JAR.
- Configure the Servlet initializer/bootstrapping per the framework.
- Mark embedded Tomcat dependencies with the appropriate scope to avoid bundling duplicate server classes.
- Ensure Servlet/Jakarta API version matches the external container.
- Move embedded Connector settings to server-side config or retain settings belonging to the application Context.
- Remove assumptions that the app opens its own port or owns the entire JVM lifecycle.
- Test Context path, security filters, logging, external DataSource, and graceful deploy.
- Watch out for features exclusive to the framework executable launcher that may require different config when deploying a WAR.

For instance, a Spring Boot project may have a framework-supported WAR configuration path; **do not merely rename `.jar` to `.war`**. Verify packaging/launcher, dependencies, and bootstrap for your framework version.

## 37. Hands-On Exercise: Comparing Two Ways to Run the Same API

**Goal:** understand where Tomcat management responsibility lives, not benchmark speed.

### Part A — standalone

On a lab Tomcat instance you are permitted to operate:

1. Create a small WAR with a `GET /hello` Servlet.
2. Deploy via `webapps` or the team's permitted deployment mechanism.
3. Check the WAR's Context path (e.g., `/demo/hello`).
4. Inspect the Connector port and thread settings from Tomcat configuration.
5. Observe startup/stop logs, AccessLogValve, and where JVM flags are managed.
6. Stop the Tomcat server and verify the endpoint no longer responds.

### Part B — embedded

1. Use the Maven structure and `EmbeddedMain` from earlier.
2. Select an approved Tomcat 10.1.x patch in `pom.xml`.
3. Build the executable JAR with dependencies.
4. Run `java -Dhttp.port=8080 -jar ...`.
5. Call `GET /hello`, verifying status/body.
6. Try changing `-Dhttp.port=9090` to observe configuration picked up from the launcher.
7. Stop the process orderly and observe the shutdown hook/logs.
8. Try calling the endpoint again to confirm the Connector has stopped.

### Part C — comparison

| Observation | Standalone | Embedded |
|---|---|---|
| Who opens the JVM? | Tomcat service/bootstrap | Application launcher |
| Who opens the Connector? | `server.xml`/Catalina bootstrap | `main()`/framework |
| Where is the app loaded from? | WAR/Context deployment | Code/dependency artifact |
| Where to change the port? | Server config | Java/property/launcher |
| Where to upgrade Tomcat patches? | Server installation | Build dependencies |
| On stop? | May stop multiple Contexts | Stops application + container |
| App request path? | Has WAR Context path | Follows Context created by code/config |

The lab **must not create or modify production server configurations**. Use a lab/staging machine with dummy data, do not expose ports to the Internet, and do not share session tokens.

## 38. Integration Testing Embedded Tomcat

An application that assembles its own server should have real HTTP-level integration tests, not just unit tests calling Servlets directly.

One strategy:

1. Bootstrap embedded Tomcat on a non-conflicting test port (you can use port 0 and read the local port after start).
2. Create temporary base/docBase inside a test directory.
3. Attach Servlets/Filters/Listeners as in the real application.
4. Start the server before tests.
5. Send HTTP requests with a test client to `127.0.0.1:<actual-port>`.
6. Assert status, content type, body, cookies, redirects, and errors.
7. Test concurrent requests and session isolation if the app uses state.
8. Stop Tomcat and release threads/pools/sockets in `finally` or test lifecycle cleanup.
9. Ensure tests do not leak JVM threads or ports into subsequent test suites.
10. Verify behavior via a reverse proxy or separate integration environment for TLS/forwarded headers.

Java API example to obtain the bound port after startup:

~~~java
Tomcat tomcat = new Tomcat();
tomcat.setPort(0); // Let OS pick a free port.
tomcat.getConnector();

tomcat.start();
int actualPort = tomcat.getConnector().getLocalPort();
System.out.println("Test HTTP port: " + actualPort);

// Send HTTP requests from test client to 127.0.0.1:actualPort.
// Finally call tomcat.stop() then tomcat.destroy().
~~~

This is an excerpt; Context/Servlet setup is required before `start()` as in the demo code. Different versions/configs may need adjustments for obtaining the port, but the goal is **not hard-coding 8080 across parallel tests**.

If using a Boot framework, integration tests can use the framework's random port mechanism instead of creating a second Tomcat instance manually.

## 39. Troubleshooting Migration to Embedded

| Symptom | Possible cause | Check |
|---|---|---|
| `java -jar` reports missing Main-Class | Artifact lacks executable manifest/launcher | Maven Shade/Boot packaging |
| `NoClassDefFoundError: jakarta.servlet...` | Wrong Servlet API/version/classpath | Dependency tree, Tomcat branch |
| `javax.servlet...` errors | Legacy library not migrated | Jakarta compatibility |
| Port 8080 already in use | App did not change port or another JVM exists | Connector bind, process ownership |
| JAR returns 404 | Wrong Context path/Servlet mapping | `addContext`, mappings, Host |
| JSP does not render | Missing Jasper or resource mapping | `tomcat-embed-jasper`, webapp layout |
| Static assets 404 | Resources in wrong location inside executable JAR | Classpath/nested JAR/resource handler |
| JNDI `NameNotFoundException` | Context Resource not created | JNDI naming setup, DataSource bean |
| AccessLogValve logs missing | Logging config not loaded | Framework access log, stdout path |
| TLS redirects to HTTP | Wrong proxy metadata scheme/secure | Host/Forwarded/RemoteIpValve trust |
| Login lost after restart | Local in-process HttpSession | Session store, sticky policy |
| Shutdown keeps JVM from exiting | Schedulers/threads not cleaned up | Thread dump, executor shutdown |
| PID active but health 503 | Dependencies/bootstrap not ready | Readiness indicators, JDBC/DB |
| Changes to `server.xml` have no effect | Embedded launcher does not read that file | Java/framework effective config |
| App upgrades Tomcat but CVE scan still flags it | Another dependency pulls old version | BOM, transitive deps/SBOM |
| CPU/heap rises after migration | Different framework/packaging/config | Profiling, GC, workload parity |
| Container crashes writing temp | Read-only filesystem or permissions | CATALINA_BASE/temp/work mounts |
| Parallel tests fail on port | Shared hard-coded port | Port 0/random port, cleanup |

Do not fix startup failures by deleting all dependencies or disabling security. Start from the effective classpath, Tomcat version, bootstrap logs, and the proper owner of each component.

## 40. Model Selection and Operations Checklist

- [ ] Clearly identified whether the application uses **standalone Tomcat or embedded Tomcat** and who owns it.
- [ ] Understood that both use Catalina, Connector, Servlet API, and JVM.
- [ ] Know who creates the Context, Connector, Filter/Servlet and who calls start/stop.
- [ ] Artifacts are distinguished: deployable WAR, executable JAR, executable WAR, or image.
- [ ] Tomcat/Jakarta Servlet API/JDK and framework versions are compatible.
- [ ] Checked dependency graph, BOM, classloaders, and nested JAR behavior.
- [ ] Do not assume legacy `server.xml`/`CATALINA_BASE` is automatically read by the embedded launcher.
- [ ] Configured port, threads, timeouts, proxy/TLS, and application Context path.
- [ ] JNDI/Realms/Valves are re-integrated or replaced and tested if legacy app depended on them.
- [ ] Database pools are not duplicated or exceeding the connection budget.
- [ ] Clear session strategy: sticky, replication, external store, or stateless.
- [ ] Session cookies/auth/CSRF/security headers are protected.
- [ ] Access logs, metrics, JMX/JFR access policy, and GC logs when needed.
- [ ] Health probes separate liveness/readiness and target the proper application path.
- [ ] Graceful stop/drain, closing JDBC pools/schedulers, and SIGTERM timeouts are tested.
- [ ] Embedded app does not write durable data into the JAR or ephemeral temp volumes.
- [ ] JSP/static files/WebSocket/multipart uploads have regression tests if used.
- [ ] Reproducible builds, artifact provenance, SBOM, and vulnerability scanning have owners.
- [ ] Embedded Tomcat patch upgrade process has its own build/redeploy pipeline, not relying on external server installs.
- [ ] Container/JVM memory, CPU quota, thread limits, and downstream capacity are measured.
- [ ] Real HTTP integration tests, startup/shutdown, and random-port isolation exist.
- [ ] Canary, rollback, and session/schema compatibility policies exist for rolling deploys.
- [ ] Model is chosen based on SLOs, operational ownership, and isolation requirements, not trends.

**Conclusion:** Embedded Tomcat and standalone Tomcat **are not two completely different servlet containers**, but rather two ways of **assembling and owning the same Tomcat platform**. Standalone places bootstrap, runtime, and much of the configuration in a separate server layer for WARs to be dropped into; embedded brings Tomcat in as a dependency and lets the application/framework manage the Connector, Context, lifecycle, and release together. The right choice depends on service isolation needs, release automation capabilities, classloader/dependency compatibility, and who owns security updates, configuration, and operations. Whichever option you choose, production quality still comes from testing HTTP, TLS, sessions, logging, readiness, shutdown, metrics, and having a clear patching plan.

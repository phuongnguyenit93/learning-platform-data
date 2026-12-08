# Initializing Tomcat with the Java API

## 1. Goal: Bringing the Servlet Container Into the Java Application Itself

When deploying a Java web application in the traditional model, operations teams install a standalone Apache Tomcat, configure `server.xml`, and copy the WAR into `webapps`. With **embedded Tomcat**, a Java program **creates and starts Tomcat itself via API**, registers web applications, Servlets, and Connectors, and manages the container lifecycle directly inside the application process.

The key difference is not that Tomcat has disappeared. Familiar components such as Connector, Servlet container, Context, Session, classloader, JNDI, and logging still exist, but **the program author takes responsibility for assembling and operating them** instead of relying on the configuration/launcher of a pre-installed Tomcat distribution.

~~~text
Standalone Tomcat model:

OS / service manager
      |
      v
catalina.sh / Tomcat installation
      |
      v
Server -> Service -> Engine -> Host -> Context
                                   |
                                orders.war

Embedded model:

OS / container runtime
      |
      v
java -jar application.jar
      |
      v
Application main()
      |
      +-- new Tomcat()
      +-- configure Connector
      +-- create Context
      +-- register Servlet
      +-- start Tomcat
      +-- manage stop/destroy
~~~

This lesson in the **Embedded Tomcat** chapter of the Apache Tomcat module focuses on **initialization using the pure Java API**. After completing the lesson, you will be able to write an HTTP application running on embedded Tomcat, understand which components are created, choose between `addContext` and `addWebapp`, organize the base directory, control the lifecycle, test, and avoid common pitfalls when using this deployment approach in production.

## 2. When Should You Choose Embedded Tomcat?

Embedded Tomcat is suitable when:

- You want to package a Java service as a **self-starting** application with a `main()` method.
- You need to run an API/Servlet with a unified launcher inside containers or microservice environments.
- You want to spin up a temporary server for integration tests using a dynamic port and clean up afterward.
- You want to alter Connector, Context, or Servlet registrations according to runtime configuration via controlled code.
- You want to reduce standalone server installation steps, replacing them with an artifact having explicit dependencies and versions.

Do not assume embedded is better in every scenario. Standalone Tomcat is advantageous when multiple WARs are hosted in one instance under centralized operational policies, using existing deploy/Manager tooling, or requiring strict separation between application teams and platform teams.

| Decision | Embedded Tomcat | Standalone Tomcat |
|---|---|---|
| Who creates the container? | Application `main()`/framework | Tomcat bootstrap/service manager |
| Common artifact | Executable JAR or JAR bundle + launcher | WAR placed into an instance |
| Configuration | Java API, properties, framework/runtime | `server.xml`, Context descriptor, scripts |
| Tomcat dependency | Selected by application build | Managed by installed Tomcat distribution |
| Upgrading Tomcat | Change dependency then build/release | Replace installation/container image |
| Multiple WARs per instance | Possible, but complex and less natural for the model | Traditional use case |
| Integration testing | Can spin up a temporary server inside tests | Requires a test instance or separate management |
| Security/monitoring | Application must configure everything fully | Still requires hardening, but has a standardized layout |

**Do not treat embedded as a "stripped-down Tomcat with no Connector or security".** Even when using the Java API, the server still needs patching, TLS provisioning, port protection, monitoring, and safe shutdown.

## 3. Container Structure Remains Unchanged

Tomcat's core components:

~~~text
Server
  |
  +-- Service
        |
        +-- Connector HTTP/1.1, HTTPS, AJP ...
        |
        +-- Engine
              |
              +-- Host
                    |
                    +-- Context /app
                          |
                          +-- Wrapper (Servlet)
                          +-- Filters / Listeners
                          +-- Sessions / Resources
~~~

Roles:

- **Server:** overall Tomcat lifecycle.
- **Service:** binds Connectors to an Engine.
- **Connector:** accepts TCP/TLS connections, handles the protocol, and forwards requests to the container.
- **Engine:** processes requests through the virtual hosts mechanism.
- **Host:** virtual host containing one or more web applications.
- **Context:** a web application with context path, docBase, classloader, resources, and session manager.
- **Wrapper:** Tomcat component representing a Servlet and its mapping configuration.

The `org.apache.catalina.startup.Tomcat` class is a utility API for constructing the necessary components for a typical embedded Tomcat setup. It **does not eliminate** the underlying Catalina objects; operations like `getConnector()`, `addContext()`, `addWebapp()`, and `start()` essentially prepare or orchestrate this hierarchy.

## 4. Choosing Tomcat and Servlet API Versions Before Writing Code

Embedded Tomcat is still subject to Java/Servlet/Jakarta EE compatibility constraints:

| Branch | Main Servlet API | Application namespace | Typical minimum JDK |
|---|---|---|---|
| Tomcat 9.0.x | Servlet 4.0 | `javax.servlet.*` | Java 8 |
| Tomcat 10.0.x | Servlet 5.0 | `jakarta.servlet.*` | Java 8; older branch, do not choose for new projects |
| Tomcat 10.1.x | Servlet 6.0 | `jakarta.servlet.*` | Java 11 |
| Tomcat 11.0.x | Servlet 6.1 | `jakarta.servlet.*` | Java 17 |

This table serves as a guide for common branches; confirm compatibility and maintenance/patch status in the release notes of the version you plan to deploy.

The lab below uses **Tomcat 10.1**, **JDK 17**, and `jakarta.servlet.*`. When using Tomcat 9, you must switch all related Servlet APIs to `javax.servlet.*` and matching dependencies. Do not mix a Tomcat 9 implementation with Jakarta Servlet 6 on the same application classpath.

Embedded modules from the same branch—such as `tomcat-embed-core`, `tomcat-embed-el`, `tomcat-embed-websocket`, and `tomcat-embed-jasper`—should use **the exact same patch version** approved by your organization. Do not pair `tomcat-embed-core` 10.1.x with `tomcat-embed-jasper` 11.x.

## 5. Minimal Maven Dependencies

To build an HTTP Servlet-only server, the core dependency is:

~~~xml
<dependency>
    <groupId>org.apache.tomcat.embed</groupId>
    <artifactId>tomcat-embed-core</artifactId>
    <version>${tomcat.version}</version>
</dependency>
~~~

A `pom.xml` can declare the version property and Java release:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.example</groupId>
    <artifactId>embedded-tomcat-lab</artifactId>
    <version>1.0.0-SNAPSHOT</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <!-- Old version example for learning: update to an approved
             secure patch before using in real environments. -->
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
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.3.0</version>
                <configuration>
                    <mainClass>com.example.EmbeddedTomcatApp</mainClass>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
~~~

**Version note:** `10.1.34` is an *illustrative version number in the lesson*, not a recommendation for the latest patch at deployment time. Before using in production, replace it with a supported Tomcat patch release with no unresolved advisories per organizational policy, and test compatibility. Pin exact versions/digests instead of using `LATEST` or uncontrolled auto-upgrading ranges.

For an example that only registers an HTTP Servlet, there is no need to add Jasper/JSP, WebSocket, or JSTL. Those capabilities require separate dependencies and configurations covered later.

## 6. Lab Project Layout

~~~text
embedded-tomcat-lab/
├── pom.xml
├── src/
│   └── main/
│       └── java/
│           └── com/example/
│               └── EmbeddedTomcatApp.java
└── runtime/                     # created at runtime in the lab
    ├── tomcat-base/
    └── webroot/
~~~

Explanation:

- `pom.xml` manages libraries and how the lab runs.
- `EmbeddedTomcatApp.java` contains the entry point and Tomcat construction API.
- `runtime/tomcat-base` is the writable working directory for the Tomcat instance.
- `runtime/webroot` is the docBase used for the example's web application root.
- This sample **does not need a WAR** and does not need a standalone `server.xml` file.

In production, do not create `runtime` arbitrarily beneath the working directory if the container filesystem is read-only or multiple replicas share a volume. Runtime paths must have proper permissions, per-instance isolation, cleanup, and dedicated storage policies.

## 7. Complete Java Example: Initializing Tomcat and Registering a Servlet

File `src/main/java/com/example/EmbeddedTomcatApp.java`:

~~~java
package com.example;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.CountDownLatch;

import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import org.apache.catalina.Context;
import org.apache.catalina.Wrapper;
import org.apache.catalina.startup.Tomcat;
import org.apache.catalina.connector.Connector;

public final class EmbeddedTomcatApp {

    public static void main(String[] args) throws Exception {
        Path baseDir = Files.createDirectories(
                Path.of("runtime", "tomcat-base").toAbsolutePath());
        Path webRoot = Files.createDirectories(
                Path.of("runtime", "webroot").toAbsolutePath());

        Tomcat tomcat = new Tomcat();
        tomcat.setBaseDir(baseDir.toString());
        tomcat.setPort(8080);

        // Create Connector and bind loopback only for the lab.
        Connector connector = tomcat.getConnector();
        connector.setProperty("address", "127.0.0.1");

        // Context path "" represents the root application.
        Context context = tomcat.addContext("", webRoot.toString());

        HttpServlet helloServlet = new HttpServlet() {
            @Override
            protected void doGet(HttpServletRequest request,
                                 HttpServletResponse response)
                    throws IOException {
                response.setStatus(HttpServletResponse.SC_OK);
                response.setCharacterEncoding(StandardCharsets.UTF_8.name());
                response.setContentType("text/plain");
                response.getWriter().println("Hello from embedded Tomcat");
            }
        };

        Wrapper wrapper = Tomcat.addServlet(
                context, "helloServlet", helloServlet);
        wrapper.setLoadOnStartup(1);

        context.addServletMappingDecoded("/hello", "helloServlet");

        Runtime.getRuntime().addShutdownHook(new Thread(() -> {
            try {
                tomcat.stop();
            } catch (Exception ex) {
                System.err.println("Tomcat stop failed: " + ex.getClass());
            }
            try {
                tomcat.destroy();
            } catch (Exception ex) {
                System.err.println("Tomcat destroy failed: " + ex.getClass());
            }
        }, "embedded-tomcat-shutdown"));

        tomcat.start();
        System.out.println("Listening at http://127.0.0.1:8080/hello");

        // Keep main alive when the app does not use a Tomcat shutdown port.
        new CountDownLatch(1).await();
    }
}
~~~

**Purpose of the snippet:** creates a minimal embedded Tomcat, binds loopback, registers a Servlet at `/hello`, and cleans up resources in a shutdown hook when the JVM exits normally. It does not yet include TLS, authentication, production access logs, health endpoints, persistent session management, or orchestrator integration.

Two easily overlooked details:

1. Call `tomcat.getConnector()` **before** `tomcat.start()` to create/initialize the default Connector per the helper API. Calling only `setPort()` without ever creating a Connector in some code samples can cause the server to start without listening on the expected port.
2. `tomcat.getServer().await()` does not always block as intended in embedded deployments, especially when the shutdown port is disabled. The example uses `CountDownLatch` to keep the main thread alive. In real applications, a framework/service launcher may manage the lifecycle differently.

A shutdown hook is a cleanup mechanism when the JVM receives a normal stop signal; it **cannot run** when the process receives `SIGKILL`, suffers a severe JVM crash, or the host loses power. The application must still tolerate abrupt connection termination.

## 8. Running and Verifying the Result

Inside the project directory containing `pom.xml`, with Maven and JDK 17 available:

~~~bash
mvn -q compile exec:java
~~~

In another terminal on the same machine:

~~~bash
curl -i http://127.0.0.1:8080/hello
~~~

Expected output (approximately):

~~~http
HTTP/1.1 200
Content-Type: text/plain;charset=UTF-8

Hello from embedded Tomcat
~~~

Actual HTTP header syntax and formatting may vary; the essential check is status 200 and the Servlet body. If `curl` returns connection refused, inspect startup output, whether the port was created, bind address, and JVM status rather than guessing the Servlet mapping is wrong.

To stop the lab, terminate the Maven/Java process using a normal mechanism (such as Ctrl-C in an interactive terminal). In production, use `SIGTERM`/service stop and an appropriate drain budget; do not use `kill -9` as the standard stop method.

`mvn exec:java` is suitable for learning because it runs `main()` inside the Maven plugin process, **not** proving the artifact has been packaged into a standalone executable JAR. Packaging is covered separately below.

## 9. Step-by-Step Anatomy of main()

| API | Effect | What to verify |
|---|---|---|
| `new Tomcat()` | Creates helper to initialize embedded container | Correct Tomcat dependency version |
| `setBaseDir(path)` | Sets working/temp data directory for instance | Writable, not shared across replicas |
| `setPort(8080)` | Sets port for default Connector | No port conflict |
| `getConnector()` | Retrieves/creates default Connector | An actual Connector is started |
| `setProperty("address",...)` | Restricts Connector bind address | Loopback only in lab |
| `addContext("",docBase)` | Creates root Context with document base | Path exists with proper permissions |
| `Tomcat.addServlet(...)` | Creates Wrapper and registers Servlet instance | Class compatible with Jakarta Servlet |
| `addServletMappingDecoded(...)` | Maps URL to Servlet name | Exact Context path and mapping |
| `start()` | Starts container components | Lifecycle, Connector, context errors |
| `stop()` / `destroy()` | Stops and releases container resources | Time limits and error handling |

Configuration must be completed **before** calling `start()` for components read only at initialization. Changing the port or mappings after the Context is running does not always take effect dynamically; treat that as a lifecycle operation requiring testing.

## 10. Context Path Differs from Servlet URL Pattern

Suppose you create a Context:

~~~java
Context context = tomcat.addContext(
    "/orders", webRoot.toString());
context.addServletMappingDecoded("/health", "healthServlet");
~~~

If a Servlet named `healthServlet` is registered, the URL is typically:

~~~text
http://127.0.0.1:8080/orders/health
              connector |--context--|--mapping--|
~~~

- **Connector port:** where Tomcat accepts HTTP requests.
- **Context path:** the path segment selecting the web application (e.g., `/orders`).
- **Servlet mapping:** the path segment inside the Context (e.g., `/health`).

In the first example, Context path `""` is the root application and servlet mapping `/hello` makes the URL simply `/hello`. Using `addContext("/orders",...)` while still requesting `/hello` is a common testing mistake.

Do not manually prepend the context path to `addServletMappingDecoded` if it is already applied to `addContext`; writing `/orders/health` into a mapping for Context `/orders` can result in a duplicated URL `/orders/orders/health`.

## 11. baseDir, docBase, appBase, and tempDir Are Not the Same

Tomcat uses several directories for different purposes:

| Concept | Function |
|---|---|
| `Tomcat.setBaseDir` | Working directory of embedded Tomcat, related to runtime/config/work depending on API initialization |
| `Context docBase` | Resource source for a web application: exploded directory or WAR |
| `Host appBase` | Area where Host can look for web applications when auto-deploy is enabled |
| `ServletContext.TEMPDIR` | Temporary directory provided by the container for the web application |
| `java.io.tmpdir` | JVM/process temp area, not necessarily identical to webapp tempDir |

Do not take `setBaseDir("/data")` as proof that all static files will be served from `/data`; the application still has its own `docBase`. And do not point `docBase` to a directory containing secrets just because you need an existing path.

On containers:

- Use a writable runtime directory inside a permitted area.
- When the filesystem is read-only, mount necessary volumes/tmpfs for work/temp if needed by the framework.
- Avoid having multiple replicas write to the same work directory on a shared volume.
- Set permissions for a non-root user.
- Plan for cleanup, storage limits, and quotas.

## 12. Why Distinguish addContext from addWebapp?

This is an important API decision when writing embedded Tomcat.

**`addContext(contextPath, docBase)`** is suited for creating a highly programmatic Context. You will typically register Servlets, Filters, listeners, and required components yourself. Specifically, do not assume `addContext` performs the full configuration scanning of a complete web application.

**`addWebapp(contextPath, docBase)`** is better suited when deploying a web application with standard layout, WAR/exploded directory, `WEB-INF/web.xml`, Servlet annotations, and Tomcat's webapp scanning/lifecycle behavior.

~~~java
Tomcat tomcat = new Tomcat();
tomcat.setPort(8080);
tomcat.getConnector();

// A Context created and configured with Servlets via Java API.
Context apiContext = tomcat.addContext(
    "/api", "/srv/app/api-docroot");

// An existing web application needing web.xml/annotation scanning.
Context legacyContext = tomcat.addWebapp(
    "/legacy", "/srv/apps/legacy.war");
~~~

Paths in the code are **example addresses** and must be replaced with real paths the service is allowed to access. Calling twice with the same context path on the same Host can cause Context conflicts; Contexts must be named and managed explicitly.

The difference also extends to classloaders, resource scanning, JSP/tag libraries, and deployment descriptors. With `addContext`, a manually created Servlet working does not mean every `@WebServlet`, `@WebFilter`, and `web.xml` will be fully processed as with `addWebapp`.

## 13. Registering a Servlet by Class Instead of Instance

Two common approaches:

~~~java
// Pre-created Servlet instance:
Tomcat.addServlet(context, "hello", new HelloServlet());

// Or register Servlet class:
Tomcat.addServlet(context, "hello",
                  "com.example.web.HelloServlet");
~~~

With a class name, Tomcat must be able to load the class with an appropriate classloader and instantiate the Servlet as specified. With a pre-created instance, the application can construct the object directly, but you must understand lifecycle and dependency injection: Tomcat does not automatically inject DI framework dependencies into a user-created object.

Choose one approach deliberately. In real environments, if a Servlet depends on a DataSource or business service, use an explicit initialization/injection mechanism and do not hold mutable request state in a Servlet singleton.

A Servlet instance typically handles multiple concurrent requests. Do not create fields like `currentRequestId` or `currentUser` on the Servlet to store single-request data; use local variables, request attributes, or thread-safe context mechanisms.

## 14. Servlet and Container Lifecycle

~~~text
Create Tomcat / Context / Wrapper
              |
         tomcat.start()
              |
        Servlet.init()
              |
   HttpServlet.service(request)
              |
       doGet/doPost/...
              |
      More requests / async
              |
         tomcat.stop()
              |
       Servlet.destroy()
              |
       tomcat.destroy()
~~~

Key points:

- `init()` is called according to the Servlet lifecycle. `setLoadOnStartup(1)` requests early loading/initialization; otherwise, the Servlet may initialize on the first request depending on registration.
- `service()`/`doGet()` can be invoked concurrently by multiple worker threads.
- `destroy()` is the Servlet lifecycle cleanup hook, not a guarantee to commit data if the process is killed.
- `stop()` stops the container; `destroy()` frees resources created by the container.
- `@PreDestroy` on a DI framework object does not automatically mean Servlet `destroy()`; know which framework manages the object.

When WebSocket connections, long requests, JDBC transactions, or background schedulers exist, a `stop()` call can interrupt them. **Graceful shutdown/drain** must be defined at the application and orchestrator layers, not solely via a Java shutdown hook.

## 15. Configuring via API Before Startup

An easy rule to follow: prepare everything needed before calling `start()`.

~~~text
1. Read and validate runtime configuration
2. Create writable baseDir, determine docBase
3. Create Tomcat, Service/Host/Context
4. Configure Connector: port, address, limits, TLS if needed
5. Register Servlet/Filter/listener, mappings, resources
6. Register shutdown handling/health signals
7. tomcat.start()
8. Mark READY only after startup and dependencies are healthy
9. Wait for stop signal, drain, then stop/destroy
~~~

Do not pick a random default bind address in production. For the lab, bind only `127.0.0.1`. If placed behind a reverse proxy in another container, bind the appropriate internal interface and use firewalls/network policies to protect the backend. Binding `0.0.0.0` without authentication or network segmentation can expose all endpoints.

Port example:

~~~java
tomcat.setPort(8080);
Connector connector = tomcat.getConnector();
connector.setProperty("address", "127.0.0.1");
connector.setProperty("connectionTimeout", "20000");
~~~

Connector/ProtocolHandler properties can vary by Tomcat branch and protocol; check the API/version before applying any production value. Do not increase `maxThreads`, `maxConnections`, or `acceptCount` just to make the server "faster" without measuring the bottleneck.

## 16. Code vs. Configuration: Where to Store Environment Parameters

An executable embedded app typically reads port, bind address, profile, and runtime paths from outside the JAR. For example:

~~~java
String portText = System.getenv().getOrDefault(
    "APP_HTTP_PORT", "8080");
int port = Integer.parseInt(portText);

if (port < 1 || port > 65535) {
    throw new IllegalArgumentException("Invalid port");
}
tomcat.setPort(port);
~~~

This snippet only illustrates reading/validating a port. In practice, handle malformed formats, define a default/fail-fast policy, and ensure startup logs do not accidentally print sensitive environment variables.

Multiple sources may exist:

| Source | Typically holds | Warning |
|---|---|---|
| CLI arguments | Port, profile, mode | Process args may be observable |
| Environment variables | Port, bind address, non-secret config; secret references | Do not treat env as an absolute vault |
| Config file outside JAR | Runtime parameters | Ensure permissions/versioning |
| Secret manager or mounted secret | Credentials/trust material | Requires integration and rotation |
| JVM system properties | Certain flags and app properties | Avoid passing passwords via `-D...` |

**"One JAR across multiple environments"** does not mean embedding credentials for every environment in code. Separate config/secrets following the same principle as standalone Tomcat, differing only in where they are read and wired to the API.

## 17. Adding Static Resources: docBase Must Be a Publicly Permitted Area

When `docBase` contains static resources, determine which resources can be served via `DefaultServlet` or corresponding mappings. With programmatic `addContext`, do not assume resources will be served unless the necessary `DefaultServlet` is registered.

Example:

~~~java
Context context = tomcat.addContext(
    "", webRoot.toAbsolutePath().toString());

Tomcat.addServlet(context, "static",
                  "org.apache.catalina.servlets.DefaultServlet");
context.addServletMappingDecoded("/assets/*", "static");
~~~

This demonstrates the **mechanism** for registering `DefaultServlet`; mapping to a prefix can have different semantics from a root resource mapping, so verify actual URLs and how the Servlet resolves paths. With a full webapp via `addWebapp`, default servlet/resource processing is typically configured according to the Host's standard mechanism.

Do not set `docBase` to a home directory, repository root, private key folder, or mounted secrets. Misusing the default servlet can accidentally expose files not intended to be public.

## 18. Embedded Does Not Automatically Add Framework Conveniences

Tomcat provides a Servlet container; it **does not automatically** include:

- Spring MVC or any dependency injection framework.
- Spring Boot Actuator or health endpoints.
- JSON binding, validation, or application auth middleware.
- Database migrations or pre-configured JDBC connection pools matching your needs.
- Full access logs, metrics exporters, distributed tracing, and SLO dashboards.
- TLS certificate management, secret rotation, or graceful rollout.
- JSP/EL/WebSocket/JSTL runtimes without adding the right modules and configs.

Spring Boot can use embedded Tomcat while orchestrating many configuration steps itself. This lesson intentionally uses the **pure Tomcat API** to highlight the work frameworks often hide. Do not confuse "calling `new Tomcat()` succeeded" with "the application is production-ready".

## 19. Adding Filters and Listeners: Responsibility Belongs to the Context Builder

When using `addContext`, filter/listener configurations can be registered via Catalina APIs instead of relying on automatic `web.xml` scanning.

Filter registration skeleton example:

~~~java
import org.apache.tomcat.util.descriptor.web.FilterDef;
import org.apache.tomcat.util.descriptor.web.FilterMap;

FilterDef filterDef = new FilterDef();
filterDef.setFilterName("requestLogging");
filterDef.setFilterClass("com.example.web.RequestLoggingFilter");
context.addFilterDef(filterDef);

FilterMap filterMap = new FilterMap();
filterMap.setFilterName("requestLogging");
filterMap.addURLPattern("/*");
context.addFilterMap(filterMap);
~~~

The Filter class must exist, have an appropriate constructor/creation mechanism, and be loadable by the classloader. A production request-logging Filter must avoid printing `Authorization` headers, session cookies, PII bodies, or secrets. Do not turn this example into an instruction to log entire requests.

For listeners, you can use listener registration mechanisms supported by the Context/Tomcat version or handle initialization in a `ServletContextListener`. Check initialization order relative to Servlets, resources, and Context shutdown.

If migrating a legacy WAR to embedded by replacing `addWebapp` with `addContext`, audit all Servlet mappings, listeners, filters, initializers, annotation scanning, and JSPs; missing one component can cause silent functional or security bugs.

## 20. Configuring a Root Context and Multiple Contexts

You can create multiple Contexts on the same Host:

~~~java
Context api = tomcat.addContext("/api",
        "/srv/runtime/api-docroot");
Context admin = tomcat.addContext("/admin",
        "/srv/runtime/admin-docroot");
~~~

Contexts must have unique paths within the same Host. Each Context can have its own webapp classloader, Servlet registrations, session config, JNDI resources, and lifecycle.

However, multiple Contexts in one embedded JVM **do not provide strong security isolation** compared to separating into two processes/Pods. An application with a CPU, memory, or RCE issue can affect the shared container.

If `/admin` requires administrative privileges, do not expose it directly to the Internet just because it has a separate Context path. Isolate via network, authentication/authorization, and potentially separate processes when trust levels differ.

For microservices, a single root Context or single app Context is usually simpler and easier to manage during rolling releases. Only create multiple Contexts when justified by architectural requirements.

## 21. Registering Connectors and Multiple Ports

A Tomcat `Service` can have multiple Connectors routing requests into the Engine. An embedded app can add a Connector before calling `start()`:

~~~java
import org.apache.catalina.connector.Connector;

Connector internal = new Connector(
        "org.apache.coyote.http11.Http11NioProtocol");
internal.setPort(9090);
internal.setProperty("address", "127.0.0.1");
tomcat.getService().addConnector(internal);
~~~

This is a snippet to place in initialization code that already has a `tomcat` object. It does not replace the default Connector; if `getConnector()` was called earlier, two Connectors can operate concurrently.

Specify clearly which Connector serves public, private/metrics, TLS termination, readiness, and business traffic. An `/admin` endpoint in the same Engine may still be reachable via the public Connector unless authorization/network segregation measures are applied.

Adding a port does not create an automatic security boundary. If privilege separation is needed, use network policies and authentication or separate processes/containers. Verify port conflicts, bind addresses, and actual worker/connection limits for each Connector.

## 22. Securing HTTPS Communication

Embedded Tomcat still needs TLS if it receives HTTPS directly. You can configure the Connector and `SSLHostConfig`/Certificate via Catalina APIs, though syntax and support vary across Tomcat versions, TLS providers, and deployment models.

Two models:

~~~text
Client -- HTTPS:443 --> Reverse proxy -- HTTP --> Embedded Tomcat
                                      private network

Client ----------- HTTPS:8443 -------> Embedded Tomcat
                                      direct TLS termination
~~~

If a reverse proxy terminates TLS, you must:

- Restrict networking between proxy and Tomcat; prevent clients from bypassing the proxy.
- Validate `X-Forwarded-Proto` and headers with an appropriate trust policy.
- Determine whether TLS/mTLS is needed on the backend hop.
- Manage certificates, expiry, rotation, and authentication at the right layer.
- Avoid returning redirects to HTTP simply because Tomcat receives backend HTTP traffic.

If Tomcat serves TLS directly, configure key material, certificate SAN/chain, TLS versions/ciphers, permissions, and test the handshake. Do not expose the lab HTTP Connector publicly just because it runs in the same JAR as an app with a login endpoint.

## 23. RemoteIpValve and Forwarded Headers

Behind a reverse proxy, `request.getRemoteAddr()` may return the proxy IP instead of the client IP; `request.getScheme()` may be `http` even when the client uses `https`. One way to handle this is `RemoteIpValve` with a trusted proxy list.

~~~java
import org.apache.catalina.valves.RemoteIpValve;

RemoteIpValve remoteIpValve = new RemoteIpValve();
remoteIpValve.setRemoteIpHeader("x-forwarded-for");
remoteIpValve.setProtocolHeader("x-forwarded-proto");

// Illustrates loopback proxy only; update for actual infrastructure.
remoteIpValve.setInternalProxies("127\\.0\\.0\\.1");
tomcat.getEngine().getPipeline().addValve(remoteIpValve);
~~~

Use only when the real topology has a trusted proxy and backend access is restricted. Forwarded headers sent by Internet clients **are untrusted** if the proxy does not strip/overwrite them; allowing spoofed IPs can break audits, IP allowlists, rate limiting, and redirect schemes.

The `internalProxies` regex string must be designed per actual network policy—never set a pattern trusting every IP as a quick fix for client address logging. Verify via integration tests using both proxied requests and requests with spoofed headers from untrusted sources.

## 24. Naming/JNDI Resources Still Require Configuration

An embedded app might require `java:comp/env/jdbc/Orders` just like an app on standalone Tomcat. However, Resources do not appear automatically when calling `new Tomcat()`.

Model:

~~~text
Servlet code -> InitialContext.lookup("java:comp/env/jdbc/Orders")
                             |
                       Tomcat naming
                             |
                      Context Resource
                             |
                         DataSource pool
                             |
                          Database
~~~

The Tomcat helper provides `enableNaming()`; a Context Resource can be created via `ContextResource`:

~~~java
import org.apache.tomcat.util.descriptor.web.ContextResource;

tomcat.enableNaming();

ContextResource resource = new ContextResource();
resource.setName("jdbc/Orders");
resource.setType("javax.sql.DataSource");
resource.setAuth("Container");
resource.setProperty("factory",
        "org.apache.tomcat.dbcp.dbcp2.BasicDataSourceFactory");
resource.setProperty("driverClassName", "org.postgresql.Driver");
context.getNamingResources().addResource(resource);
~~~

This example is **incomplete for acquiring a connection**. URL, secrets, pool limits, JDBC driver/classloader, and proper naming initialization order must all be configured in a real system. Never hardcode passwords in Java source or logs.

`javax.sql.DataSource` is a Java SE interface; **do not change it to** `jakarta.sql.DataSource` on Tomcat 10.1, even though Tomcat 10.1's Servlet API uses `jakarta.servlet.*`.

## 25. HTTP Session in Embedded Tomcat

Fundamentally, `HttpSession` is still managed by the Context/Manager. Embedded Tomcat does not automatically turn HTTP sessions into state stored outside the JVM.

Questions to ask:

- Must sessions survive JVM restarts?
- Are there multiple replicas, and is sticky routing or session persistence/replication configured?
- Are session cookies set with appropriate `Secure`, `HttpOnly`, and `SameSite` flags?
- Is session ID rotation performed on login to prevent session fixation?
- How are serialization compatibility and access control over session state handled?
- When WebSockets are open, is there a reconnect/re-subscribe mechanism instead of assuming sockets migrate automatically?

If the app needs stateless scaling, avoid storing durable business state in HttpSession heap. If multi-node server-side state is needed, choose an appropriate session store/persistence and test under rolling deployments.

## 26. JSP, EL, JSTL, and WebSocket Are Not Complete by Default

The minimal Servlet example only needs `tomcat-embed-core`. If using JSP/Jakarta Pages or WebSocket, add the matching embedded dependencies **with the same patch version**:

~~~xml
<dependency>
    <groupId>org.apache.tomcat.embed</groupId>
    <artifactId>tomcat-embed-jasper</artifactId>
    <version>${tomcat.version}</version>
</dependency>

<dependency>
    <groupId>org.apache.tomcat.embed</groupId>
    <artifactId>tomcat-embed-websocket</artifactId>
    <version>${tomcat.version}</version>
</dependency>
~~~

Jasper serves JSP; tag libraries such as JSTL/Jakarta Tags have separate dependencies and are not automatically complete just by adding Jasper. WebSocket endpoints need discovery/registration according to the startup model. A Context built with `addContext` may not scan the application like `addWebapp`.

Do not mix legacy Java EE `javax.websocket.*` with Tomcat 10.1's Jakarta WebSocket API. If the application only serves REST, omitting JSP/WebSocket dependencies also reduces patch surface and startup complexity.

## 27. Classloaders, Dependencies, and Shading

With embedded, Tomcat libraries typically travel on the application classpath or via a packaging tool, rather than sitting solely in an external `CATALINA_HOME/lib`. This can cause:

- Two versions of `tomcat-embed-core` pulled via transitive dependencies.
- Mixed `javax.servlet.*` and `jakarta.servlet.*` namespaces.
- `tomcat-embed-jasper` and `tomcat-embed-core` having mismatched patch versions.
- JDBC driver not in a classloader visible to the JNDI DataSource factory.
- Fat JARs improperly merging `META-INF/services`, TLDs, annotations, or duplicated resources.
- A framework creating a different servlet container than the instance you started.

When running a traditional WAR via `addWebapp`, check that `WEB-INF/lib` does not bring Tomcat implementation jars that conflict with the container. Across repeated reloads, custom threads/ThreadLocals/JDBC drivers holding old classloaders can cause metaspace leaks just as on standalone Tomcat.

Before release, inspect the dependency tree and SBOM, pin embedded module versions, check JDK compatibility, and apply security patches.

## 28. Packaging as an Executable JAR

`mvn compile exec:java` launches the program through Maven; it does **not** turn the output into an executable JAR. To run `java -jar app.jar`, you need a `Main-Class` in the manifest and dependency packaging.

A Maven Shade Plugin example for the simple Servlet lab:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-shade-plugin</artifactId>
    <version>3.6.0</version>
    <executions>
        <execution>
            <phase>package</phase>
            <goals>
                <goal>shade</goal>
            </goals>
            <configuration>
                <transformers>
                    <transformer
                        implementation="org.apache.maven.plugins.shade.resource.ServicesResourceTransformer" />
                    <transformer
                        implementation="org.apache.maven.plugins.shade.resource.ManifestResourceTransformer">
                        <mainClass>com.example.EmbeddedTomcatApp</mainClass>
                    </transformer>
                </transformers>
            </configuration>
        </execution>
    </executions>
</plugin>
~~~

In the example, add the plugin under `<build><plugins>` in `pom.xml` and run `mvn package`. Then verify that the JAR has the manifest, required libraries, and runs on Java 17 in the target environment.

**Warning:** shading can lose or overwrite duplicate `META-INF/services`, taglib resources, or metadata used for webapp scanning. An application using JSP/WebSocket/ServiceLoader needs integration tests after packaging. You can use a thin JAR + dependency directory or framework packaging if merging JARs causes conflicts.

Do not embed an outdated Tomcat version inside a fat JAR and assume upgrading the host JDK will update Tomcat libraries automatically. Embedded server versions are managed by the artifact.

## 29. Container Image: Immutable Artifact, Separate Runtime

One way to ship embedded Tomcat is packaging the app as an executable JAR and running it in a container:

~~~dockerfile
FROM eclipse-temurin:17-jre

WORKDIR /opt/app
COPY target/embedded-tomcat-lab-1.0.0-SNAPSHOT.jar app.jar

USER 10001
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/opt/app/app.jar"]
~~~

This is a **structural template**, not a hardened production Dockerfile. Keep in mind:

- The JAR must actually contain `Main-Class` and dependencies after the package step.
- The runtime directory used by `setBaseDir` must be writable by the running UID.
- Volumes or tmpfs may need to be mounted for work/temp; avoid writing to a read-only image layer.
- Java heap and native memory must fit container memory limits.
- Base images must use supported patches, pinned digests, and vulnerability scanning.
- Do not copy secrets, keystore private keys, or production data into the image.

**Important:** the lab code binds `127.0.0.1`. When running in Kubernetes/Docker with clients in another network namespace, a Container/Pod Service may **not be able to reach** the Connector if it still listens only on loopback. Define the bind address from runtime config and restrict backend networking via policy rather than exposing all endpoints publicly.

In an immutable design, application classes and the Tomcat library version travel with the artifact. Database URLs, ports, secrets, and operational limits should be controlled runtime configuration.

## 30. Lifecycle Management: Startup, Readiness, Drain, Stop

An embedded app needs a defined lifecycle rather than just calling `tomcat.start()` and leaving the process unattended:

~~~text
CREATED
   |
CONFIGURING
   | configure Tomcat, Context, Servlet, Connector
   v
STARTING
   | start container; initialize required dependencies
   v
READY
   | serve new HTTP requests
   |
   | deployment / scale-in / admin drain
   v
DRAINING
   | stop advertising readiness
   | refuse new work when appropriate
   | wait bounded time for in-flight requests
   v
STOPPING
   | stop() -> destroy()
   v
STOPPED
~~~

To coordinate with an orchestrator, include a mechanism to receive a **drain signal before JVM shutdown** if business logic requires completing requests. A shutdown hook in `main()` alone does not guarantee clients receive responses, WebSocket close frames, or final transactions.

A typically suitable sequence:

1. Mark the node `NOT_READY`.
2. Wait for propagation so proxies/LBs stop sending new traffic.
3. Reject/throttle admission at the app if new requests arrive during propagation.
4. Close long-lived connections per policy and finish in-flight jobs within a deadline.
5. Stop Tomcat and dependent resources.
6. Process exits with an appropriate code; the platform cleans up the Pod/service.

Do not wait indefinitely for WebSocket connections that can stay open for hours. Grace periods must be finite, paired with client reconnect, retry, and state recovery strategies.

## 31. Readiness Differs from Liveness and "Port Bound"

A listening HTTP port does not prove the application can fully serve requests.

| State | Meaning |
|---|---|
| TCP port open | Connector has bound a socket |
| Tomcat started | Container has passed certain startup lifecycle steps |
| Application readiness | Servlets, config, secrets, DB, and essential dependencies are sufficiently available |
| Liveness | Process can keep running; not necessarily every dependency is healthy |
| Draining | Should not receive new requests even though process is still alive |

An embedded application should have a ready flag or lifecycle-managed health component. A readiness servlet can return `200` when ready to serve and `503` when not ready or draining. Do not create a public health endpoint that dumps the entire environment, JDBC URLs, or secrets.

In Kubernetes, if a liveness probe repeatedly queries the DB and marks Tomcat dead during a DB outage, it can trigger a restart storm across replicas. Liveness should reflect internal progress capability; readiness can factor in essential dependencies per policy.

Set readiness to `READY` **after** `tomcat.start()` and required business bootstrap steps—not simply because `main()` started executing.

## 32. Access Logging and Application Logging

Embedded Tomcat still has a `Valve` for writing access logs. Example registering `AccessLogValve` via API:

~~~java
import org.apache.catalina.valves.AccessLogValve;

AccessLogValve accessLog = new AccessLogValve();
accessLog.setDirectory("logs");
accessLog.setPrefix("access");
accessLog.setSuffix(".log");
accessLog.setPattern("%h %l %u %t \"%r\" %s %b %D");

tomcat.getHost().getPipeline().addValve(accessLog);
~~~

This is only an **illustrative fragment**. The `%r` pattern may include URL query strings, exposing session tokens or personal data if the application puts secrets in URLs. Production must review format, retention, permissions, masking, and ingestion.

You can opt for structured access logs sent to a centralized collector or stdout/stderr inside containers. If writing files, pick a writable path with quota/rotation; do not let two replicas overwrite the same log file on a shared volume.

Application logging must include correlation IDs, appropriate log levels, and avoid logging raw `Authorization`/`Cookie` headers. Do not use the lab's `System.out.println` as a production logging strategy.

## 33. JMX, Metrics, and Embedded Performance

Embedded Tomcat's Connector/Executor components have the same limits as standalone. For operations, measure:

| Category | Example metrics |
|---|---|
| Traffic | Request rate, 4xx/5xx, bytes, p95/p99 |
| Connector | Open connections, new connections, `maxConnections` |
| Workers | Busy/current/max threads, queue depth if implementation provides it |
| JVM | Heap, GC pauses, CPU/throttling, RSS, file descriptors |
| Downstream | JDBC pool wait/active, SQL latency, remote API timeouts |
| Sessions/WebSocket | Active sessions, close codes, reconnect rates |
| Lifecycle | Startup time, readiness, restarts, OOMKilled |

Tomcat exposes MBeans related to `ThreadPool`, `GlobalRequestProcessor`, and `Manager` when appropriately registered. ObjectNames and attributes vary by version/Connector/Executor; do not assume a `queueSize` always exists.

Do not expose remote JMX or Tomcat Manager publicly just to collect metrics. Prefer internal exporters/agents and controlled networks. Metric labels should not contain raw session IDs, user tokens, or URLs with PII.

Increasing `maxThreads` for higher RPS only makes sense if the bottleneck is worker concurrency **and** database, CPU, and network still have headroom. Embedded Tomcat does not eliminate downstream bottlenecks.

## 34. Failure Handling: Do Not Report Ready When Startup Fails

Common startup errors:

- Port bind failure because another process is already listening.
- Missing `jakarta.servlet.*` classes or conflict with `javax.servlet.*`.
- Tomcat/JDK incompatibility.
- `docBase` pointing to a missing directory or `baseDir` not writable.
- Servlet class fails to load or `init()` throws an exception.
- Incorrect Filter/Listener mapping or unapplied security configuration.
- Missing JDBC resource/secret/keystore.
- Another Context already occupies the context path.
- Connector created too late, never listening on the desired port.

When `tomcat.start()` or bootstrap fails, the process should log a sanitized error and exit with a non-zero exit code. **Do not catch the exception and continue signaling READY**.

When upgrading the embedded Tomcat version, verify Servlet namespace migration, TLDs, classpath, Jakarta API compatibility, and config attributes. Many errors only surface during Servlet init or the first request, not necessarily when the JVM starts.

## 35. Testing with Dynamic Ports to Avoid Conflicts

In integration tests, hardcoding port 8080 causes parallel tests to collide. You can configure port `0` so the OS picks a free port:

~~~java
Tomcat tomcat = new Tomcat();
tomcat.setBaseDir(tempBaseDir.toString());
tomcat.setPort(0);

Connector connector = tomcat.getConnector();
connector.setProperty("address", "127.0.0.1");

// Create Context and register Servlet here.
tomcat.start();

int actualPort = connector.getLocalPort();
if (actualPort <= 0) {
    throw new IllegalStateException("Port binding failed");
}
~~~

This snippet is a fragment for a test that already has `tempBaseDir` and registrations; it does not run standalone. After startup, the test client calls `http://127.0.0.1:<actualPort>/hello` using the actual port.

Requirements:

- Use a separate temp `baseDir`/`docBase` per test.
- Set connect/read timeouts on the HTTP test client.
- Test HTTP status, headers, body, and error behavior.
- Always call `stop()/destroy()` during teardown, even if assertions fail.
- Never use production DBs/secrets in tests.
- Do not leave static threads or HTTP listeners running after a test finishes.

## 36. Unit Tests, Integration Tests, and Smoke Tests

Do not treat all test types as equivalent:

| Type | Verifies | Needs real Tomcat? |
|---|---|---|
| Service unit test | Business rules and validation | Usually no |
| Servlet unit test with mocks | Isolated mapping logic or response behavior | Not necessarily |
| Embedded integration test | Real Connector, Servlet lifecycle, and HTTP round-trip | Yes |
| WAR compatibility test | `web.xml`, annotations, Filters, JSP, sessions per WAR | Yes, use `addWebapp` when appropriate |
| Container image smoke test | Entrypoint, port, file permissions, JDK, and readiness | Yes |
| Production canary | TLS/proxy/security/metrics and real dependencies | Yes, in a controlled environment |

A test running `new Tomcat(); start(); stop();` only confirms the container starts/stops to some degree. It does not replace testing requests over the network, authentication/authorization, concurrent access, and restart behavior.

For an application with a `POST` creating orders, test idempotency/retries and state after connection drops. Embedded Tomcat is only the transport/container; it does not ensure business transactions commit cleanly if the client loses the response.

## 37. Hands-On Lab: Building Tomcat with a Custom Context

**Goal:** from a Maven project with `tomcat-embed-core`, start an HTTP server, create a Context path, register two Servlets, and verify requests.

### Step 1 — Create the environment

1. Use JDK 17, compatible Maven, and a dedicated project directory.
2. Declare the `tomcat-embed-core` dependency with an approved patch version.
3. Create the `EmbeddedTomcatApp` entry point per section 7.
4. Create runtime `baseDir` and `webRoot` writable by the user running the app.
5. Bind the Connector only on `127.0.0.1` for the lab, not exposed to the Internet.
6. Confirm port 8080 is not in use by another process.

### Step 2 — Add a second Servlet

Suppose there is a Servlet named `healthServlet` doing:

~~~java
HttpServlet health = new HttpServlet() {
    @Override
    protected void doGet(HttpServletRequest req,
                         HttpServletResponse resp)
            throws IOException {
        resp.setStatus(HttpServletResponse.SC_OK);
        resp.setContentType("text/plain;charset=UTF-8");
        resp.getWriter().print("READY");
    }
};
Tomcat.addServlet(context, "healthServlet", health);
context.addServletMappingDecoded("/health", "healthServlet");
~~~

This fragment uses the `HttpServlet`, `HttpServletRequest`, `HttpServletResponse`, and `IOException` imports from the previous example. It illustrates only a simple health endpoint; in production, readiness must reflect bootstrap/drain state and essential dependencies.

### Step 3 — Verify

~~~bash
mvn -q compile exec:java

# In another terminal:
curl -i http://127.0.0.1:8080/hello
curl -i http://127.0.0.1:8080/health
curl -i http://127.0.0.1:8080/missing
~~~

Expected results:

- `/hello` returns 200 and the Servlet body.
- `/health` returns 200, body `READY`.
- `/missing` matches no mapping and returns 404.
- Changing context path from `""` to `/orders` must change URLs to `/orders/hello` and `/orders/health`.
- If you intentionally occupy port 8080 before running, startup must report an error rather than continuing as a healthy server.

### Step 4 — Restart

Stop the process normally and verify the Connector has closed. Restart and repeat requests. If using automatically created runtime files, verify the app does not require root privileges and does not accidentally leave secrets in `docBase`.

This lab verifies the **structure** of embedded Tomcat; it does not measure throughput or treat results as production readiness.

## 38. Extended Lab: Comparing addContext and addWebapp

Create a test WAR containing `WEB-INF/web.xml` with a servlet mapping and a `@WebServlet`. Use two separate configurations:

**Configuration A:**

~~~java
Context context = tomcat.addContext(
        "/demo", "/path/to/exploded-webroot");
// Register Servlets and Filters manually.
~~~

**Configuration B:**

~~~java
Context context = tomcat.addWebapp(
        "/demo", "/path/to/demo.war");
// Let Tomcat process webapp descriptors/scanning appropriately.
~~~

Test in two separate runs because the same Host should not have two Contexts at `/demo`:

1. Check which Servlet mappings exist.
2. Check whether `web.xml` was processed as expected.
3. Check annotation scanning and `@WebServlet`.
4. If JSP is present, verify Jasper/tag library modules.
5. Compare classloaders, resource access, and startup time.
6. Verify whether Context stop/redeploy shuts down all custom threads.

**Lesson:** `addContext` is convenient for Java-based registration, while `addWebapp` is better suited for running a webapp following WAR conventions. Do not assume both APIs handle all webapp metadata identically.

## 39. How Embedded Tomcat Differs from Spring Boot Using Tomcat

A Spring Boot application using the Servlet stack can embed Tomcat, but Spring Boot typically orchestrates:

- Creating `ServletWebServerApplicationContext` and the corresponding web server factory.
- Reading port, context path, SSL, and thread limit configs from properties.
- Registering `DispatcherServlet`, filters, and application listeners.
- Managing startup/shutdown via the framework lifecycle.
- Providing health/metrics via additional components when enabled.
- Packaging an executable archive via the framework's build plugin.

Therefore, if the application already uses Spring Boot, **do not create another `new Tomcat()` alongside it** in `main()` just to set a port or register a Servlet; doing so can open a second port and create two application contexts unintentionally.

The pure Java API examples in this lesson help explain what happens beneath the framework. When using a framework, use the framework's official configuration/customizer API for the embedded server matching your exact version, avoiding direct manipulation of Tomcat objects while the framework manages the lifecycle.

## 40. Troubleshooting Common Errors

| Symptom | Possible cause | Check |
|---|---|---|
| `mvn compile exec:java` fails Servlet import compilation | Wrong dependency/version or namespace | Tomcat 10.1 uses `jakarta.servlet.*` |
| Program runs but opens no port | Connector not created or wrong bind | `getConnector()` before start, address/port |
| Port 8080 already in use | Another process is listening | OS socket/process listing, pick another port |
| `/hello` returns 404 | Wrong Context path/mapping | `addContext` path, `addServletMappingDecoded` |
| `/orders/hello` returns 404 while `/hello` works | Context is root instead of `/orders` | Check actual Context path |
| Servlet does not run `init()` at startup | Missing `load-on-startup` or class init error | Wrapper, lifecycle logs |
| `@WebServlet` is not scanned | Using `addContext` while expecting full webapp scan | Check `addWebapp` and discovery policy |
| JSP returns compiler/taglib error | Missing Jasper/EL/JSTL or wrong config | Dependency versions, TLD scanning |
| WebSocket endpoint does not exist | Missing websocket module or endpoint discovery | Jakarta API and startup model |
| `ClassNotFoundException` running fat JAR | Shading/classpath dropped classes/resources | JAR entries, `META-INF/services`, manifests |
| Container health OK but service unreachable | Bound loopback inside Pod | Socket bind address, Service/network policy |
| 502 from ingress | Backend not READY, port mismatch, reset | Proxy upstream, Tomcat logs, readiness |
| Wrong redirect to http | Invalid forwarded headers/trust policy | `RemoteIpValve`, TLS termination |
| Cannot lookup JNDI | Naming not enabled/resource not registered | `enableNaming()`, `ContextResource` |
| `OutOfMemoryError` after increasing connections | Heap/native/FD/thread buffers saturated | JVM/GC/OS metrics |
| App does not exit on stop | Non-daemon threads, wrong latch/stop lifecycle | Thread dumps, shutdown hook, timeouts |
| App exits immediately after start | Main returns or shutdown await does not block | Lifecycle wait/`CountDownLatch` |
| Session lost after restart | Session only in local heap | Manager/persistence/replication policy |
| Metrics lack queue depth | Executor/exporter does not expose it | MBean inventory, instrumentation |

A helpful investigation sequence is **Java process/entrypoint → dependency/runtime → Connector/bind → Host/Context → Servlet mapping → Filters/security → downstream resources → readiness/proxy**. Do not fix Servlet mappings if the client cannot even connect to the port yet.

## 41. Hardening Specific to Embedded Applications

The embedded model shifts container management responsibility to the application and pipeline. A security checklist:

- Pin and update embedded Tomcat/JDK patches; track CVEs/advisories.
- Remove unnecessary dependencies (JSP, WebSocket, admin components if unused).
- Do not automatically enable Tomcat Manager/Host Manager or public admin pages.
- Bind Connectors per topology, blocking backend access that bypasses the reverse proxy.
- Enforce valid HTTPS/TLS policies at the edge or Tomcat; manage certificates/keys safely.
- Trust forwarded headers only from controlled proxies.
- Verify authentication/authorization on **every endpoint** with accurate roles.
- Configure session cookies, CSRF, CORS, and security headers per threat model.
- Limit request/body/header sizes, connections, threads, timeouts, and upload paths.
- Never serve a `docBase` containing repositories, configs, secrets, heap dumps, or logs.
- Run the process with a least-privilege account, read-only filesystem where suitable, and permission-restricted runtime volumes.
- Do not expose JMX, debug endpoints, thread dumps, or environment properties publicly.
- Collect logs/metrics/correlation without arbitrarily capturing credentials, cookies, and sensitive data.

An embedded app can operate as securely as standalone Tomcat when all these layers are properly designed. Conversely, calling `new Tomcat(); tomcat.start()` only proves you have an HTTP server, not a production security posture.

## 42. Release, Canary, and Rollback Planning

With embedded Tomcat, upgrading Tomcat usually means upgrading an **application dependency** and building/redeploying:

~~~text
Source + pinned Tomcat dependency
              |
              v
Build / dependency scan / SBOM
              |
              v
Integration tests using real HTTP
              |
              v
Executable artifact + digest
              |
              v
Staging / security / load tests
              |
              v
Canary replica(s)
              |
              v
Rolling rollout + metrics
              |
              v
Complete or rollback
~~~

Before changing Tomcat major/minor versions or JDK:

1. Check the Servlet/Jakarta compatibility matrix.
2. Audit Connector, Session Manager, SSL, and classloader properties.
3. Run tests with real HTTP requests, Servlet init/destroy, Filters, and JSP/WS if applicable.
4. Check security headers, TLS, forwarded headers, and static files.
5. Measure p95/p99, throughput, memory/GC, and startup time.
6. Test rolling shutdown, client retries, and session behavior.
7. Record artifact digest, config version, and image digest.
8. Keep compatible rollback artifacts/configs, not just rolling back a version string.

One benefit of embedded is that the application and container version travel together, yet it also carries a risk: **each service must proactively update** its embedded libraries. If an organization has dozens of microservices, an inventory and patch rollout process is essential—do not assume the platform team patching a shared Tomcat installation covers embedded services.

## 43. Pre-Production Checklist

**Initialization and packaging**

- Single `main()` or framework launcher; no accidental creation of two Tomcat instances.
- Embedded Tomcat modules share the exact same approved version.
- Java/Jakarta Servlet API compatible with the embedded Tomcat version.
- `baseDir`/`docBase`/temp dirs have proper permissions and contain no secrets.
- Connector created before `start()`, bind/port match topology.
- Servlet/Filter/listener/JNDI registrations are complete.
- Executable JAR/image runs standalone, not only via Maven.

**Operations and reliability**

- Appropriate liveness/readiness and draining processes.
- Startup errors cause the process to fail rather than returning a false READY.
- Shutdown cleans up Tomcat, worker threads, schedulers, and JDBC resources.
- Bounded timeouts exist for in-flight work and client reconnects.
- Session persistence/replication/affinity defined explicitly, not assumed.
- Integration tests run against the actual artifact and runtime environment.
- Access logs, metrics, GC/process diagnostics, and dashboards exist.
- Canary, rollback, dependency/security scanning, and version inventory exist.

**Security**

- Backend Connectors and admin endpoints protected by network/identity controls.
- TLS/forwarded headers/host routing match trust boundaries.
- No credentials inside JAR, command line, docBase, or logs.
- Access logs do not expose URLs containing tokens/PII.
- No public JMX, Manager, shutdown API, or debug information.
- Container runs least-privilege with quotas for files/memory/FDs.
- Session cookies, upload limits, and authorization are tested.

## 44. Conclusion

**Initializing Tomcat via the Java API** lets you build a self-running application with `Tomcat`, `Connector`, `Context`, `Wrapper/Servlet`, and the `start() → stop() → destroy()` lifecycle. This is a useful approach for building Java microservices, setting up integration tests, and understanding the components frameworks normally configure behind the scenes.

The key takeaway is not stopping once the server starts and returns HTTP 200. You must choose properly between `addContext` and `addWebapp`, control `baseDir`/`docBase`, classloaders and dependency versions, configure TLS and secret sources, monitor performance, implement readiness/draining, and test shutdown/rollback. **Embedded Tomcat is still Apache Tomcat with full production security and operational responsibilities; what changes is who constructs and manages the container lifecycle.**

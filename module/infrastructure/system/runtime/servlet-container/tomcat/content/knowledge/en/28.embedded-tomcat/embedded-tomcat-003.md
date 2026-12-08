# Creating Connectors, Contexts, and Registering Servlets in Code

A Java web application does not necessarily have to be packaged as a WAR and copied into the `webapps` directory of a pre-installed Apache Tomcat. With **Embedded Tomcat**, an application can initialize Tomcat directly inside its `main` method, build a Connector to accept HTTP traffic, create a Context representing the web application, register Servlets, and control the server lifecycle in Java. The same Servlet technology, Connector/Coyote, Catalina, and classloaders are used; the difference lies in **who owns bootstrap, configuration, and deployment**.

This lesson walks through a complete end-to-end path: **Java main → Tomcat/Service → Connector → Host/Context → Servlet Wrapper → URL mapping → HTTP response**. The primary focus is explicitly creating the three components—**Connector**, **Context**, and **Servlet**—without confusing programmatic configuration with WAR metadata or annotation scanning.

The main examples target **Apache Tomcat 11.0.x / Jakarta Servlet 6.1 / Java 17+**. As of 2026-11-28, Tomcat 11.0.29 documentation is used for API reference. When running the lab, select the latest organization-approved patch in the same branch, review release notes, and pin dependency versions; do not assume every overload, API, or default value remains identical across Tomcat 9, 10.1, and 11.

## Learning Objectives

After this lesson, you will be able to:

- Explain how Embedded Tomcat differs from standalone Tomcat in initialization, deployment, packaging, and lifecycle ownership.
- Identify the relationships among `Server`, `Service`, `Connector`, `Engine`, `Host`, `Context`, and `Wrapper`.
- Declare `tomcat-embed-core` in Maven matching the correct Java/Servlet branch.
- Build **a runnable example** featuring a loopback HTTP NIO Connector, Context `/demo`, and Servlet `/hello`.
- Understand `Tomcat.getConnector()`, `Tomcat.setPort()`, and how to add an **explicit Connector** using `getService().addConnector()`.
- Use `Tomcat.addContext()`, `Tomcat.addWebapp()`, `Tomcat.addServlet()`, `Context.addServletMapping()`, and `Wrapper` for their intended purposes.
- Create multiple Connectors or Contexts without mixing up ports, hostnames, context paths, and Servlet mappings.
- Understand why `addContext()` does not automatically detect `@WebServlet`, `WEB-INF/web.xml`, JSP, or the static default servlet.
- Manage `start`, `stop`, `destroy`, shutdown hooks, and application resources.
- Perform minimal configuration for network binding, proxy/TLS, input limits, logging, and JNDI.
- Diagnose `404`, `405`, `BindException`, classpath/Servlet API mismatches, startup failures, and lifecycle issues.
- Write smoke tests, check readiness, and decide when to use framework-managed bootstrapping instead of building Tomcat manually.

## 1. What Is Embedded Tomcat and Does It Change HTTP/Servlet?

With standalone Tomcat, operators typically install a Tomcat distribution, write `server.xml`/`context.xml`, and deploy a WAR:

~~~text
Standalone:
  systemd / catalina.sh / service manager
        -> Tomcat installation + server.xml
             -> HTTP Connector
             -> Host /catalog (WAR)
                  -> Filter -> Servlet
~~~

With Embedded Tomcat, the Java application carries the Tomcat dependency and actively configures components via API:

~~~text
Embedded:
  java ... com.example.EmbeddedServer
        -> new Tomcat() / setBaseDir()
             -> new Connector() / Service.addConnector()
             -> addContext("/demo", docBase)
                  -> addServlet("hello", HelloServlet)
                  -> addServletMapping("/hello", "hello")
             -> tomcat.start()
~~~

**Same Servlet model:** Tomcat still processes HTTP through Coyote, resolves Host/Context, executes the Catalina pipeline, invokes the Servlet, and sends the response. Embedded **does not turn Servlets into a standalone non-container HTTP server** and does not require Spring Boot. Spring Boot is simply one example of a framework that can own the Embedded Tomcat lifecycle; you can use the Tomcat API directly without Spring.

| Aspect | Standalone Tomcat | Embedded Tomcat |
|---|---|---|
| Entry point | Installation scripts/service | Java `main` or framework bootstrap |
| Container dependencies | Shipped with Tomcat distribution | Application dependencies |
| Connector creation | Primarily `server.xml` | `Connector` API or framework customizer |
| Context creation | Deploy WAR/context descriptor | `addContext()`, `addWebapp()`, or framework |
| Servlet registration | `web.xml`, annotations, SCI/framework | Can be done directly via Java API |
| Lifecycle | Operator/service manager and Tomcat | Application + supervisor/container runtime |
| Upgrading Tomcat | Upgrade server distribution | Upgrade dependency and rebuild artifact |
| Observability/logs/SSL | Tomcat config + operator setup | Application must integrate equivalent config |

Embedded is easy to package and deploy alongside the application, yet **does not automatically simplify** TLS, proxy configuration, sessions, security, logging, or resource management. Those operational responsibilities still exist; they just shift into the application runtime or infrastructure code.

## 2. Component Map Created by the Code

~~~text
Tomcat (helper for embedded bootstrap)
|
+-- Server
    |
    +-- Service "Tomcat"
        |
        +-- Connector 127.0.0.1:8080, HTTP/1.1 NIO
        |
        +-- Engine
            |
            +-- Host "localhost"
                |
                +-- Context "/demo"
                    |
                    +-- Wrapper name="hello"
                    |     +-- Servlet HelloServlet
                    |
                    +-- URL mapping: "/hello" -> "hello"
~~~

Request path:

~~~text
GET http://127.0.0.1:8080/demo/hello
     |                    |    |
     Connector port=8080  |    +-- Servlet mapping inside Context
                          +------- Context path /demo
~~~

**Do not confuse fields:** port belongs to the Connector; context path belongs to the Context; servlet mapping belongs to the Context and points to a `Wrapper` name. A Servlet is never attached directly to a Connector. One Connector can serve **multiple Contexts**, and multiple Connectors within the same Service typically forward requests to the same Engine/Host/Contexts.

### 2.1. Key Terminology

| Component/API | Purpose |
|---|---|
| `org.apache.catalina.startup.Tomcat` | Embedded bootstrap helper; creates/retrieves Server, Service, Host, Context |
| `org.apache.catalina.connector.Connector` | Protocol/port/address listening endpoint via Coyote ProtocolHandler |
| `org.apache.catalina.Service` | Attaches Connectors to an Engine |
| `org.apache.catalina.Context` | A web application with context path, web resources, classloader, and session Manager |
| `org.apache.catalina.Wrapper` | Registers a Servlet with a **servlet-name**, init params, load-on-startup |
| `Context.addServletMapping()` | Connects a **Context-relative URL pattern** to a servlet-name |
| `org.apache.catalina.Lifecycle` | Container initialize/start/stop/destroy phases |
| `jakarta.servlet.http.HttpServlet` | Servlet API implemented by handlers to process GET/POST/... |

## 3. Preparing Java, Tomcat, and Maven Versions

Branches to remember:

| Tomcat | Servlet API | Namespace | Minimum Java |
|---|---|---|---|
| Tomcat 9.0.x | Servlet 4.0 | `javax.servlet.*` | Java 8+ |
| Tomcat 10.1.x | Servlet 6.0 | `jakarta.servlet.*` | Java 11+ |
| Tomcat 11.0.x | Servlet 6.1 | `jakarta.servlet.*` | Java 17+ |

Code examples in this lesson use **Java 17** and `jakarta.servlet.*`; they will not compile as-is on Tomcat 9 due to the namespace difference. If an application runs Tomcat 10.1, keep the same design structure but check the 10.1 branch Javadoc, especially the URL mapping registration method.

### 3.1. Minimal POM for the Tomcat 11 Lab

Assume this is a **standalone Maven project for learners to create themselves**, not files pre-written into the lesson workspace:

~~~text
embedded-tomcat-lab/
  pom.xml
  src/main/java/com/example/embedded/EmbeddedServer.java
  target/                         (created by Maven after build)
~~~

Reference `pom.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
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
        <tomcat.version>11.0.29</tomcat.version>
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
                <version>3.14.1</version>
            </plugin>
            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.6.2</version>
                <configuration>
                    <mainClass>com.example.embedded.EmbeddedServer</mainClass>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
~~~

**Only `tomcat-embed-core` is required for a simple Servlet demo.** It provides the necessary Tomcat classes and corresponding Servlet API; do not add a separate Servlet API version onto the runtime classpath in parallel. JSP, WebSocket, and extended features require dedicated dependencies/configurations (discussed later). In projects using a BOM/framework dependency management, let a single source manage the Tomcat version and inspect transitive dependencies.

> **Version note:** `11.0.29` is a specific milestone checked in official documentation on 2026-11-28; in real deployments, verify CVEs and the latest patches in the supported branch—do not let a textbook example dictate long-term upgrade policy.

## 4. Complete Code: Connector + Context + Servlet

Create `src/main/java/com/example/embedded/EmbeddedServer.java` in **the learner's own lab project**:

~~~java
package com.example.embedded;

import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.apache.catalina.Context;
import org.apache.catalina.Wrapper;
import org.apache.catalina.connector.Connector;
import org.apache.catalina.startup.Tomcat;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.concurrent.CountDownLatch;

public final class EmbeddedServer {

    public static void main(String[] args) throws Exception {
        // Create only inside LAB build directory, outside public docBase.
        Path baseDir = Path.of("target", "tomcat-base")
                .toAbsolutePath().normalize();
        Path docBase = Path.of("target", "demo-docbase")
                .toAbsolutePath().normalize();
        Files.createDirectories(baseDir);
        Files.createDirectories(docBase);

        Tomcat tomcat = new Tomcat();
        tomcat.setBaseDir(baseDir.toString());
        tomcat.setHostname("localhost");

        // 1. Connector: HTTP/1.1 NIO listening on loopback only for lab.
        Connector connector = new Connector(
                "org.apache.coyote.http11.Http11NioProtocol");
        connector.setPort(8080);
        if (!connector.setProperty("address", "127.0.0.1")) {
            throw new IllegalStateException("Cannot bind HTTP connector address");
        }
        if (!connector.setProperty("connectionTimeout", "10000")) {
            throw new IllegalStateException("Unsupported connectionTimeout");
        }
        tomcat.getService().addConnector(connector);

        // 2. Context: URL prefix /demo, with an existing docBase directory.
        Context context = tomcat.addContext("/demo", docBase.toString());

        // 3. Servlet: register name "hello" then map to URL "/hello".
        Wrapper wrapper = Tomcat.addServlet(
                context, "hello", new HelloServlet());
        wrapper.setLoadOnStartup(1);
        context.addServletMapping("/hello", "hello");

        // 4. Safe startup and shutdown via OS signal/JVM exit.
        Runtime.getRuntime().addShutdownHook(new Thread(() -> {
            try {
                tomcat.stop();
            } catch (Exception ex) {
                ex.printStackTrace(System.err);
            } finally {
                try {
                    tomcat.destroy();
                } catch (Exception ex) {
                    ex.printStackTrace(System.err);
                }
            }
        }, "embedded-tomcat-shutdown"));

        tomcat.start();
        System.out.println("Listening on http://127.0.0.1:"
                + connector.getLocalPort() + "/demo/hello");

        // Embedded Tomcat does not require exposing a public shutdown socket.
        // Keep main alive until interrupted or JVM shuts down.
        new CountDownLatch(1).await();
    }

    public static final class HelloServlet extends HttpServlet {
        @Override
        protected void doGet(HttpServletRequest request,
                             HttpServletResponse response)
                throws IOException {
            response.setStatus(HttpServletResponse.SC_OK);
            response.setContentType("text/plain;charset=UTF-8");
            response.getWriter().write("Hello from Embedded Tomcat");
        }
    }
}
~~~

### 4.1. Running the Example

With JDK 17+ and Maven:

~~~bash
# Run in the lab project containing pom.xml and the Java file above.
mvn -q compile exec:java
~~~

In another terminal:

~~~bash
curl -i http://127.0.0.1:8080/demo/hello
~~~

Expected result (illustrative, actual headers may differ):

~~~http
HTTP/1.1 200
Content-Type: text/plain;charset=UTF-8

Hello from Embedded Tomcat
~~~

Try other URLs to distinguish behavior:

~~~bash
# Context exists but does NOT map /missing.
curl -i http://127.0.0.1:8080/demo/missing

# POST method not overridden by HelloServlet.
curl -i -X POST http://127.0.0.1:8080/demo/hello

# Wrong Context path, not a mapping of /demo.
curl -i http://127.0.0.1:8080/hello
~~~

In the lab configuration shown, unmapped URLs typically return **404**, while POST to a Servlet that only overrides `doGet` typically returns **405**. Responses may differ if you later add a default servlet, Filters/security rules, or error-page mappings. Stop the process with Ctrl+C in the lab terminal; the shutdown hook will call `stop()` and `destroy()`.

### 4.2. Limitations of the Runnable Example

- `CountDownLatch` keeps the process alive for lab purposes; in real applications, the supervisor/framework and Java process lifecycle must be designed, monitored, and tested with `SIGTERM`.
- A shutdown hook enables graceful stopping, yet **does not run** when the process gets `SIGKILL`/OS crash; the application still needs timeouts, idempotency, and proper storage.
- The example lacks HTTPS, authentication, request/body validation, real health/readiness, metrics, or secret management. **Do not expose this Connector directly to the Internet**.
- If `tomcat.start()` fails, the config/app must handle cleanup and failure propagation in its launcher; a simple shutdown hook is not a production supervisor.
- The `target` path is a Maven lab convention, not a mandatory default Tomcat directory.

## 5. Analyzing the Connector Component in Code

Core snippet:

~~~java
Connector connector =
        new Connector("org.apache.coyote.http11.Http11NioProtocol");
connector.setPort(8080);
connector.setProperty("address", "127.0.0.1");
tomcat.getService().addConnector(connector);
~~~

### 5.1. What Does the Connector Determine?

| Line/config | Effect | Verification |
|---|---|---|
| `new Connector("...Http11NioProtocol")` | Selects HTTP/1.1 NIO ProtocolHandler | Matches Tomcat/Core version |
| `setPort(8080)` | Selects port to bind | Not occupied by another process |
| `setProperty("address", "127.0.0.1")` | Binds loopback, does not listen on all interfaces | Testing from another host must fail to reach that port |
| `setProperty("connectionTimeout", "10000")` | Timeout per Connector semantics, in ms | Do not confuse with Servlet deadlines |
| `getService().addConnector(connector)` | Attaches Connector to Tomcat's Service | Only add before `start()` |
| `connector.getLocalPort()` | Actual bound port | Used when configured port is `0` in tests |

`Connector.setProperty` returns a `boolean`; returning `false` can mean the property is unrecognized by the ProtocolHandler. Do not ignore it if it is a **security-critical** property like bind address or TLS config. Tomcat provides strongly typed setters for some Connector properties, while protocol-specific properties should be checked against the HTTP Connector/Javadoc of the **exact version**.

### 5.2. Protocol, Port, and IP Are Different

- `port=8080` is a TCP port, not a Servlet mapping.
- `address=127.0.0.1` is the interface the socket listens on, not the virtual Host's hostname.
- `setHostname("localhost")` selects the default Host in Embedded Tomcat; it **does not guarantee** the Connector binds only to loopback.
- `getLocalPort()` returns the actual port the socket bound to; useful when testing on port `0`.
- `new Connector()` per Tomcat 11 Javadoc defaults to HTTP/1.1 NIO; writing the ProtocolHandler name explicitly clarifies the protocol in the lab.

Do not set `address="0.0.0.0"` when you only need loopback. `0.0.0.0` can open the port on all IPv4 interfaces depending on firewalls and OS policies. If deploying behind a reverse proxy, evaluate network policies, TLS/private networks, and trust boundaries.

## 6. Avoiding Confusion Between setPort, getConnector, and addConnector

The Tomcat helper supports two configuration styles:

**Style A — using the default Connector:**

~~~java
Tomcat tomcat = new Tomcat();
tomcat.setPort(8080);

// Only getConnector() creates the default Connector if none exists yet.
Connector connector = tomcat.getConnector();
connector.setProperty("address", "127.0.0.1");
~~~

**Style B — explicitly creating a Connector (main example):**

~~~java
Tomcat tomcat = new Tomcat();
Connector connector = new Connector(
        "org.apache.coyote.http11.Http11NioProtocol");
connector.setPort(8080);
connector.setProperty("address", "127.0.0.1");
tomcat.getService().addConnector(connector);
~~~

**Do not mix both styles carelessly.** Tomcat 11 Javadoc states clearly: `Tomcat.setPort()` configures the port of the **default Connector but does not create it**; `getConnector()` creates and adds a default HTTP Connector if none exists. If you already added a custom Connector and then call `getConnector()`, it usually returns the first Connector in the Service. Manage Connector order and lists intentionally, especially when adding multiple ports.

### 6.1. Why Does Code Call start() Without Opening an HTTP Port?

A common situation:

~~~java
Tomcat tomcat = new Tomcat();
tomcat.setPort(8080);
tomcat.addContext("/demo", docBase);
tomcat.start();
~~~

At the `Tomcat` helper level, calling `setPort()` alone does not create the default HTTP Connector. Therefore you need **`getConnector()` or an explicit Connector added** before `start()`. When seeing "server started but curl connection refused", do not only check the Servlet: verify an actual LISTEN socket exists and a Connector was attached to the Service.

## 7. Creating a Context and Understanding docBase

Main snippet:

~~~java
Path docBase = Path.of("target/demo-docbase")
        .toAbsolutePath().normalize();
Files.createDirectories(docBase);

Context context = tomcat.addContext("/demo", docBase.toString());
~~~

In the semantics of `Tomcat.addContext(String contextPath, String docBase)`:

- `contextPath="/demo"`: URL prefix. For the root Context use the empty string `""`, not `"/"`.
- `docBase`: base directory path of the Context, used for web resources per configuration; pass an existing absolute path.
- `Context` is an independent web application that can register multiple Servlets/Filters/listeners and has its own session Manager.
- `addContext` operates in **programmatic mode**; it is not a command to copy a WAR into `webapps`.
- Web resources in `docBase` do not become public automatically just because the directory exists: it also depends on default servlet/mappings, resources, and security config.

### 7.1. addContext Does NOT Automatically Configure a Full WAR

Per the `Tomcat.addContext()` Javadoc on Tomcat 11:

1. Does not apply the default `web.xml`.
2. Has no default JSP servlet.
3. Has no default servlet to automatically serve static resources.
4. Has no WebSocket support unless explicitly configured.
5. Does not scan annotations such as `@WebServlet` automatically.
6. Does not run `ServletContainerInitializer` scanning automatically; even if an SCI is added programmatically, `@HandlesTypes` matches are not scanned automatically.

This is an **intentional characteristic of the lightweight helper**, not that Tomcat's Servlet engine "lacks annotation support". If you want to deploy a WAR with normal lifecycle/metadata, use `addWebapp()` and corresponding dependencies (section 11). If building a Context entirely in code, **you must register the components you need**.

### 7.2. Reload Warning

The Javadoc notes that with `addContext()`, when reloading a Context, programmatic configuration you added may **be lost**. Therefore:

- Do not assume `context.reload()` will automatically re-run all the Java `addServlet`/`addServletMapping` calls in `main`.
- If reload support is needed, consider a `LifecycleListener` to restore configuration at the appropriate phase.
- For applications packaged with Embedded Tomcat, a rolling restart of **the entire process** is usually easier to verify than "hot reloading" a live Context.

## 8. Registering Servlets: Wrapper, servlet-name, and URL Mapping

Core snippet:

~~~java
Wrapper wrapper = Tomcat.addServlet(
        context, "hello", new EmbeddedServer.HelloServlet());
wrapper.setLoadOnStartup(1);
context.addServletMapping("/hello", "hello");
~~~

Three distinct concepts:

| Value | Function | If wrong |
|---|---|---|
| `new HelloServlet()` | An instance implementing `jakarta.servlet.Servlet` | Init/classpath/runtime error |
| `"hello"` in `addServlet` | **Servlet/Wrapper name** inside Context | Mapping points to wrong name |
| `"/hello"` in `addServletMapping` | URL pattern within Context | 404 or wrong route |

`Tomcat.addServlet(Context, String, Servlet)` accepts an already-constructed Servlet instance. Tomcat also provides an overload taking a **class name**:

~~~java
Tomcat.addServlet(context, "hello",
        "com.example.embedded.EmbeddedServer$HelloServlet");
~~~

When using a class name, the container/classloader must locate the class and instantiate the Servlet. The example string is the binary name of a nested class; in real applications, prefer a **top-level Servlet class** and `HelloServlet.class.getName()` over hardcoding strings. The instance overload is convenient for demos and passing constructor dependencies, though you must realize the lifecycle/injection of a code-constructed object differs from one instantiated by the container.

### 8.1. Useful Wrapper Properties

~~~java
Wrapper wrapper = Tomcat.addServlet(context, "hello", new HelloServlet());
wrapper.addInitParameter("format", "text");
wrapper.setLoadOnStartup(1);
wrapper.setAsyncSupported(false);
context.addServletMapping("/hello", "hello");
~~~

- `setLoadOnStartup(1)` requests Servlet initialization at Context startup instead of waiting for the first request, useful for failing fast if init errors occur.
- `addInitParameter` adds config for `ServletConfig.getInitParameter()`; should not hold plaintext secrets exposed in logs/configs.
- `setAsyncSupported(true/false)` permits/forbids async lifecycle per Servlet contract; do not enable it just to "boost performance".
- Defining a new Servlet while **forgetting the mapping** leaves requests to `/demo/hello` with no matching target.

### 8.2. Use Context.addServletMapping, Do Not Copy Legacy APIs

Tomcat 11 has `Context.addServletMapping("/hello", "hello")`. The older method `addServletMappingDecoded()` still appears in some Tomcat 9/10 examples but **is deprecated in Tomcat 11** and slated for removal in Tomcat 12. In new code targeting Tomcat 11, prefer `addServletMapping()` and verify exact mapping semantics. This is a **Catalina API**, not the `jakarta.servlet.ServletContext` API.

## 9. Registering Multiple Servlets and Mapping Patterns

A Context can hold multiple Wrappers:

~~~java
Tomcat.addServlet(context, "health", new HealthServlet());
context.addServletMapping("/health/ready", "health");

Tomcat.addServlet(context, "catalog", new CatalogServlet());
context.addServletMapping("/products/*", "catalog");

Tomcat.addServlet(context, "orders", new OrdersServlet());
context.addServletMapping("/orders", "orders");
~~~

**Note:** `HealthServlet`, `CatalogServlet`, and `OrdersServlet` here are classes to be implemented by the learner; the fragment will **not compile standalone** until created. The main example in section 4 includes a complete runnable `HelloServlet`.

Per Servlet mapping rules:

- `"/hello"` is an exact mapping, applying to `/demo/hello`.
- `"/products/*"` is a path-prefix mapping; can cover `/demo/products/42`.
- `"*.json"` is an extension mapping (if declared).
- `"/"` is the default servlet mapping inside a Context, **not** the way to specify a root context path in `addContext`.
- `""` has special meaning for Servlet mappings per the spec and requires reading the exact contract if used.

Resolution priority among exact/path/extension/default follows the Servlet specification; do not rely on the call order of `addServletMapping()` to determine which URL wins if patterns overlap. Registering duplicate mappings can overwrite existing ones, leading to unexpected handlers; test the URL matrix after each edit.

### 9.1. Servlet Name Is Not a URL

~~~text
Context path        : /demo
Servlet mapping     : /products/*
Servlet name        : catalog
Final public URL    : /demo/products/42
Servlet object      : CatalogServlet
~~~

If an application sits behind a reverse proxy rewriting `/shop` to `/demo`, the final public URL and backend URL also depend on proxy routing. Do not hardcode redirects without understanding client-facing scheme/host/context path.

## 10. Creating Multiple Connectors: Understanding Serving Scope and Isolation

A `Service` can have more than one Connector, such as a primary Connector and an internal lab-only HTTP port:

~~~java
Connector publicBackend = new Connector(
        "org.apache.coyote.http11.Http11NioProtocol");
publicBackend.setPort(8080);
publicBackend.setProperty("address", "127.0.0.1");
tomcat.getService().addConnector(publicBackend);

Connector secondPort = new Connector(
        "org.apache.coyote.http11.Http11NioProtocol");
secondPort.setPort(8081);
secondPort.setProperty("address", "127.0.0.1");
tomcat.getService().addConnector(secondPort);
~~~

This is a **replacement fragment** for the Connector config in the main example; do not copy both fragments onto the same `8080`. Within the same `Service`, both Connectors typically enter **the same Engine and same Contexts**. As a result:

~~~text
http://127.0.0.1:8080/demo/hello -> HelloServlet
http://127.0.0.1:8081/demo/hello -> HelloServlet
~~~

**Security warning:** the second port does **not** automatically become "management-only" just because it has a different port number. If separate health/metrics/admin access is needed, design it properly: network ACL/private binding, authentication/authorization, endpoint mapping, or even a separate process/service. Do not expect to "register a Servlet only for Connector 8081" by adding a mapping to a shared Context without a routing policy.

### 10.1. Pre-Start Checks

- No two Connectors in the same network namespace bind the same `address:port`.
- Connectors use appropriate protocols (HTTP, HTTPS, AJP); AJP is not HTTP and needs dedicated hardening.
- If HTTPS is enabled, valid SSLHostConfig/Certificates exist and certificate/ALPN/cipher policies are tested.
- Ports are opened only on permitted interfaces; firewall/container port mappings do not exceed policy.
- Max connections, thread Executors, and timeouts prevent one Connector from exhausting JVM resources.
- Use `getService().findConnectors()` or JMX/monitoring to verify which Connectors were actually registered.

## 11. Creating Multiple Contexts: URL Isolation Is Not Process Isolation

You can register two Contexts under the same Host:

~~~java
// docBaseDemo and docBaseAdmin must be existing absolute directories.
Context demo = tomcat.addContext("/demo", docBaseDemo);
Tomcat.addServlet(demo, "hello", new HelloServlet());
demo.addServletMapping("/hello", "hello");

Context internal = tomcat.addContext("/internal", docBaseAdmin);
Tomcat.addServlet(internal, "ready", new HealthServlet());
internal.addServletMapping("/health/ready", "ready");
~~~

Both Contexts have separate servlet mapping namespaces, session Managers, and web resource scopes, yet **share the same JVM/OS process and potentially the same Connector/Executor, CPU, and heap**. The `/internal` Context is not network-protected merely by its name. If it sits inside the same Engine as a public Connector, its endpoints may be reachable on the public port unless actively blocked.

| Design | What it means | Does NOT guarantee |
|---|---|---|
| Context `/demo` and `/internal` | Two logical applications / URL paths | Process, CPU, heap, or network isolation |
| Two Connectors in same Service | Two entry points into the same container tree | Dedicated port serving only one Context |
| Two Hosts in same Engine | Routing by `Host` header/virtual host | All host-header spoofing risks handled |
| Two separate Embedded Tomcat JVMs | Greater process/config/network independence | Absence of shared DB/secret failure domain |

If strong security isolation is required, a **separate process/container** with proper networking and IAM policies is usually easier to reason about than creating an "admin port" inside the same Service and relying on mappings.

### 11.1. Context Path and Hostname

- Use `addContext("", ...)` for the Host's root application.
- Use `addContext("/api", ...)` for an application at `/api`.
- Do not use `"/"` as the root `contextPath` in these examples.
- `tomcat.setHostname("localhost")` and `tomcat.getHost()` govern the virtual Host that Contexts are added to.
- If multiple virtual Hosts are desired, configure Host/Engine intentionally and validate the `Host` header; do not treat changing hostname as a firewall.

## 12. addContext vs. addWebapp: Two Different Bootstrap Styles

This is the most important decision when writing Embedded Tomcat:

| Feature | `tomcat.addContext("/demo", docBase)` | `tomcat.addWebapp("/demo", docBase)` |
|---|---|---|
| Purpose | Minimal Context configured manually in Java | Deploy web application in WAR/exploded webapp style |
| Default `web.xml` | **Not** applied automatically | Applied by default (adjustable) |
| `WEB-INF/web.xml`/web fragments | Not scanned like a full webapp deployment | Processed via deploy pipeline |
| `@WebServlet`, `@WebFilter` | Not scanned automatically | Annotation/metadata processing per config |
| `ServletContainerInitializer` | Not scanned automatically | Normal SCI discovery/processing |
| Default servlet/static resources | Not included by default | Can be configured via default `web.xml` |
| JSP | Not included by default | Needs Jasper dependency and matching JSP config |
| Code control | Explicit, minimal implicit components | Like WAR deployment, many automatic mechanisms |
| Best suited for | Small Servlets, test/integration, self-bootstrapped APIs | Legacy WARs, frameworks relying on metadata/SCI |

### 12.1. addWebapp in Practice

Suppose you have an actual **exploded web application**:

~~~text
target/catalog-web/
  WEB-INF/
    web.xml
    classes/
    lib/
  index.html
~~~

When you want Tomcat to read deployment descriptors/annotations instead of registering every Servlet manually:

~~~java
Path webRoot = Path.of("target/catalog-web")
        .toAbsolutePath().normalize();
Context deployed = tomcat.addWebapp("/catalog", webRoot.toString());
~~~

The actual path must exist and contain the proper structure if the app needs `WEB-INF/classes`, `WEB-INF/lib`, and `web.xml`. Simply creating an empty folder as in the `addContext` example and calling `addWebapp` **does not automatically create servlets or business logic**.

### 12.2. Why Doesn't @WebServlet Work?

For example, merely adding:

~~~java
@jakarta.servlet.annotation.WebServlet("/hello")
public class HelloServlet extends jakarta.servlet.http.HttpServlet {
    // ...
}
~~~

to the classpath and calling `addContext()` will **not be enough** for Tomcat to discover the Servlet automatically. You need:

1. Register via `Tomcat.addServlet(context, "hello", ...)` + `context.addServletMapping("/hello", "hello")`; **or**
2. Use `addWebapp()` with the proper web application deployment layout so annotation scanning/`ServletContainerInitializer` processing can run.

If you add Servlets via both annotations and code into an `addWebapp()` Context, avoid duplicate servlet-names/URL mappings and understand metadata precedence rules.

## 13. Lifecycle of Tomcat, Connector, and Context in Java

Usual sequence:

~~~text
Construct:
  new Tomcat()
  setBaseDir()
  add Connector / Context / Servlet / mapping
       |
       v
Initialize/start:
  tomcat.start() -> Container lifecycle init/start
       |
       v
Running:
  listen socket, accept requests, Filter/Servlet
       |
       v
Graceful shutdown:
  orchestrator drains / readiness off
  tomcat.stop()
       |
       v
Destroy resources:
  tomcat.destroy()
~~~

Catalina components trigger many internal lifecycle events; code in `main` should not arbitrarily call `context.start()` or `connector.start()` independently while Server/Service are managed by the Tomcat helper, unless designing dynamic administration and understanding the exact ordering.

### 13.1. What to Do When Startup Fails?

~~~java
Tomcat tomcat = new Tomcat();
try {
    // setBaseDir, add Connector, Context, Servlet...
    tomcat.start();
    // Mark readiness only after essential dependencies are healthy.
} catch (Exception startupFailure) {
    // Log sanitized details without sensitive info; fail fast for supervisor.
    try {
        tomcat.stop();
    } catch (Exception ignored) {
        // Do not mask startup root cause.
    }
    try {
        tomcat.destroy();
    } catch (Exception ignored) {
        // May need to log cleanup error separately.
    }
    throw startupFailure;
}
~~~

This snippet is an **error handling fragment**, not a full replacement for the runnable main in section 4. In real products, extract setup/start/cleanup into a lifecycle management class, create hooks at the right moment, and avoid calling `stop/destroy` **twice concurrently** via both catch/finally and shutdown hook. Ensure startup failures exit the process with a non-zero exit code so the supervisor does not mistakenly report healthy.

### 13.2. Shutdown Hook and Shutdown Port

The main example uses `Runtime.addShutdownHook` and `CountDownLatch` to demonstrate JVM lifecycle. This differs from `tomcat.getServer().await()` used in many standalone-style examples. `Server.await()` depends on the **shutdown port** configuration; embedded defaults may lack a shutdown listener like a standalone server, so do not assume `await()` always blocks forever.

**Do not enable a shutdown socket on a public interface** just to keep the JVM alive. In production, systemd/Kubernetes sends `SIGTERM` with a shutdown time limit; the app should mark itself not ready/drain before stopping, return connections to pools, stop tasks, and cleanly shut down resources within the termination grace period.

## 14. Registering Filters, Listeners, and SCIs in Code

Servlets are not the only web component. With `addContext()`, if Filters, Listeners, or init parameters are needed, register them using the appropriate APIs.

### 14.1. Filter via Catalina Context API

This Filter example only illustrates registration, assuming `RequestIdFilter` has been written by the learner:

~~~java
import org.apache.tomcat.util.descriptor.web.FilterDef;
import org.apache.tomcat.util.descriptor.web.FilterMap;

FilterDef def = new FilterDef();
def.setFilterName("requestIdFilter");
def.setFilterClass(RequestIdFilter.class.getName());
context.addFilterDef(def);

FilterMap map = new FilterMap();
map.setFilterName("requestIdFilter");
map.addURLPattern("/*");
context.addFilterMap(map);
~~~

This pattern illustrates API equivalents to `web.xml` metadata. The Filter class must implement `jakarta.servlet.Filter`, be locatable by the proper classloader, and have dispatcher types configured if async/forward/include apply. Do not assume Tomcat creates auth middleware or CORS filters automatically.

### 14.2. Application Listener and Init Parameters

~~~java
context.addParameter("app.profile", "lab");
context.addApplicationListener(
        "com.example.embedded.ApplicationLifecycleListener");
~~~

`ApplicationLifecycleListener` must implement the right interface such as `jakarta.servlet.ServletContextListener`. Register these before startup / at the right lifecycle phase. Do not use `context-param` or system properties as an uncontrolled password vault.

### 14.3. ServletContainerInitializer Has Specific Limitations

`context.addServletContainerInitializer(initializer, classes)` lets the program add an SCI explicitly, yet per the `addContext()` Javadoc, Tomcat **does not automatically scan the classpath** for `@HandlesTypes` matches in this mode. Many frameworks relying on SCI/annotation scanning will not work simply by switching `addWebapp()` to `addContext()` while leaving the classpath unchanged.

## 15. What Is Missing for JSP, Static Resources, and WebSocket

Choosing `addContext()` simplifies startup, but does not include a "complete webapp system":

| Need | Must add/evaluate |
|---|---|
| HTTP handling via Servlets only | `tomcat-embed-core` + explicit Servlets/mappings |
| Serving `index.html` and static assets | Default servlet/web resource mapping or custom response handler |
| JSP | Matching `tomcat-embed-jasper` version, default `web.xml`/JSP Servlet, valid dependencies |
| WebSocket | `tomcat-embed-websocket` and corresponding WebSocket initializer/config |
| Jakarta Expression Language | Matching EL dependency/config, often tied to JSP/templates |
| WAR with annotations/`web.xml` | Use `addWebapp()` and proper deployment directory/classloader |
| Spring MVC/other frameworks | Framework bootstrap/SCI/Servlet registration per version guide |

Do not let `tomcat-embed-core` stay at version 11 while `tomcat-embed-jasper`/`tomcat-embed-websocket` sit at version 10.1 due to transitive conflicts. Use **the same branch and patch** when combining Tomcat artifacts. Avoid dumping all standalone Tomcat libs into an embedded app and creating duplicate classes.

### 15.1. Can You Register DefaultServlet Manually?

Tomcat provides `DefaultServlet` and APIs for default mappings, but serving static files requires verifying **paths, protected resources, MIME types, cache headers, and directory listings**. Therefore the example does not turn on the default servlet and uses `HelloServlet` returning text instead. For standard web apps with static/JSP/metadata, `addWebapp()` is usually less error-prone than assembling every default manually.

## 16. JNDI and Resources in Embedded Tomcat

In embedded Tomcat, **JNDI naming is disabled by default** on the `Tomcat` helper. If an app needs `java:comp/env/jdbc/MyDB`, you cannot simply copy a `<Resource>` snippet from standalone Tomcat and expect `InitialContext.lookup()` to work.

Before startup:

~~~java
Tomcat tomcat = new Tomcat();
tomcat.enableNaming(); // Enable naming support.

// Then configure resource/Context naming resources accordingly.
~~~

`enableNaming()` **does not automatically create a JDBC DataSource**. You must add `Context` naming resources or `GlobalNamingResources` with `ResourceLink` per design, and provide the driver/factory + secrets in an appropriate classloader.

### 16.1. Configuring a Local JNDI Resource via API

Step-by-step **illustrative** example (excluding real JDBC driver/secret manager):

~~~java
import org.apache.tomcat.util.descriptor.web.ContextResource;

ContextResource resource = new ContextResource();
resource.setName("jdbc/Orders");
resource.setType("javax.sql.DataSource");
resource.setAuth("Container");
resource.setProperty("driverClassName", "org.postgresql.Driver");
resource.setProperty("url",
        "jdbc:postgresql://db.internal.example:5432/orders");
resource.setProperty("username", "orders_app");
resource.setProperty("password", "REPLACE_WITH_MANAGED_SECRET");
resource.setProperty("maxTotal", "15");
context.getNamingResources().addResource(resource);
~~~

Call `tomcat.enableNaming()` at the appropriate point before startup and set the right factory/driver/classpath/pool config for your version. The example intentionally **contains no real credentials** and is not yet ready to connect to a DB. On Tomcat 10.1/11, the JDBC DataSource type remains `javax.sql.DataSource` (Java SE), while the Servlet API moved to `jakarta.servlet.*`.

### 16.2. GlobalNamingResources and ResourceLink

If multiple Contexts must share one global resource, register the resource in the Server global naming context, then provide a `ResourceLink` inside each Context. A global resource does not appear automatically in `java:comp/env` of every webapp. Also evaluate whether sharing one JDBC pool/credential introduces noisy-neighbor effects or access control risks.

**Do not put a connection pool or secret into a `static` field to "share across all Servlets"** if proper lifecycle/rotation/metrics are required; use a managed DataSource/service and ensure connections are closed per request. If a framework manages the DataSource, prefer letting the framework be the single configuration owner rather than creating a second parallel pool via Tomcat JNDI.

## 17. TLS, Reverse Proxy, and Understanding Scheme/Port Correctly

The main example uses HTTP on loopback because the lesson focuses on **creating Connectors/Contexts/Servlets in code**. Production typically uses one of two models:

~~~text
Model A — TLS termination at reverse proxy:

Internet --HTTPS--> Reverse proxy --HTTP private/loopback--> Embedded Tomcat
              certificate          trusted forwarding        Servlet

Model B — Direct TLS on Tomcat:

Internet / internal client --HTTPS--> HTTPS Connector --> Embedded Tomcat
                                   SSLHostConfig/certificate
~~~

### 17.1. A Dangerous Mistake: setSecure Does Not Enable TLS Encryption

~~~java
connector.setScheme("https");
connector.setSecure(true);
~~~

These two setters alter **how Tomcat describes the request's scheme/secure status**; they do not enable TLS handshakes or install certificates. **Do not** use that snippet to claim HTTP port 8080 has become HTTPS.

For a real HTTPS Connector, configure `SSLEnabled`, `SSLHostConfig`/`SSLHostConfigCertificate`, or the supported TLS API, load keys/certificates safely, pick valid protocols/ciphers, and test with an **HTTPS client verifying the chain/hostname**. You can let a reverse proxy perform TLS termination, but protect the proxy → backend hop according to your real trust boundary.

### 17.2. Proxy Headers Are Not Trusted by Default

When a proxy serves public HTTPS yet forwards HTTP to Tomcat, the app may see `scheme=http`, `serverPort=8080`, and client IP equal to proxy IP. To make redirect URLs/cookies/access logs accurate:

- The edge proxy strips/overwrites forged `X-Forwarded-*` headers from clients.
- Tomcat trusts forwarding headers only from allowed proxy addresses, e.g., `RemoteIpValve` placed at the proper point in the pipeline.
- Verify `request.getScheme()`, `isSecure()`, `getServerName()`, `getServerPort()`, and IP in staging.
- Ensure `Secure` cookies, OAuth redirects, and canonical URLs match the public hostname/scheme.
- Do not use raw `X-Forwarded-For` for authorization/rate-limiting/auditing without trusted proxy processing.

Only configure `setProxyName`/`setProxyPort`/`setScheme` for verified topologies; they do not replace trust configuration or encryption.

## 18. Hardening the HTTP Connector and Servlet Endpoints

Embedded Tomcat does not automatically inherit every hardened `server.xml` setting from a standalone instance. Values to configure explicitly:

| Category | Example parameters/mechanisms | Purpose |
|---|---|---|
| Network exposure | `address`, `port`, firewall, reverse proxy | Listen only on permitted interfaces/ports |
| Protocol | HTTP/1.1 NIO, HTTP/2, TLS policy | Choose protocol and corresponding hardening |
| Request metadata | `maxParameterCount`, `maxPostSize`, request header limits | Reduce resource exhaustion/abuse |
| Connections/threads | `maxConnections`, `maxThreads`, `acceptCount` | Control concurrency/backpressure |
| Timeouts | `connectionTimeout`, `keepAliveTimeout`, async deadlines | Avoid holding resources too long |
| Methods | `allowTrace=false`, Servlet method handling | Prevent unintended behavior |
| Response | Security headers, error pages, MIME, CORS | Protect browsers and error output |
| Authentication | Realm/security constraints or application framework | Keep admin/health endpoints non-public |
| Secrets | Vault/secret manager, OS permissions, key rotation | Avoid committing credentials in JAR/config |

Illustrative minimal limit configuration:

~~~java
Connector connector = new Connector(
        "org.apache.coyote.http11.Http11NioProtocol");
connector.setPort(8080);
connector.setProperty("address", "127.0.0.1");
connector.setAllowTrace(false);
connector.setMaxParameterCount(1000);
connector.setMaxPostSize(2 * 1024 * 1024);

if (!connector.setProperty("maxThreads", "100")) {
    throw new IllegalStateException("maxThreads not recognized");
}
if (!connector.setProperty("connectionTimeout", "10000")) {
    throw new IllegalStateException("connectionTimeout not recognized");
}
~~~

This is a **replacement fragment** for the Connector configuration in section 4—do not create a second Connector if the goal is adjusting that port. Limits like 100 threads, 1,000 parameters, or 2 MiB post-size are illustrative only; select based on benchmarks, HTTP contracts, memory budgets, and real security requirements. Some Connector/ProtocolHandler attributes have dedicated setters; do not assume every property is supported via the same API or keeps the same name across Tomcat branches.

### 18.1. Do Not Use maxThreads to Solve Every Timeout

When Servlets wait on a JDBC pool/DB, raising `maxThreads` can grow the JDBC wait queue without improving goodput. Also examine the Executor (if used), `maxConnections`, DB pool `maxTotal`, deadlines, and proxy retries. An embedded HTTP service still has all the same performance limits as standalone Tomcat.

### 18.2. Root docBase and Sensitive Resources

Do not point `docBase` at directories holding secrets, source code, backup files, HPROFs, or runtime configs. Even though `addContext` lacks a default servlet, adding a static file servlet or `addWebapp` later could expose contents at unexpected URLs.

## 19. Access Logs, Application Logs, and Observing Embedded Tomcat

Like standalone, Embedded Tomcat has JULI/container logs, application logs, and `AccessLogValve`; they **are not the same log**. When assembling `Tomcat.addContext()` manually, do not assume `AccessLogValve`, metrics, or JMX exporters are already configured for production.

Example adding `AccessLogValve` to an existing Host **before `start()`**:

~~~java
import org.apache.catalina.valves.AccessLogValve;

AccessLogValve access = new AccessLogValve();
access.setDirectory("logs");
access.setPrefix("embedded_access");
access.setSuffix(".log");
access.setPattern("%a %t %m %U %s %b %{ms}T");
tomcat.getHost().getPipeline().addValve(access);
~~~

This is an optional fragment; the log directory must be writable, have retention/rotation, and sit outside the web root. On Tomcat 10.1/11, `%{ms}T` logs elapsed time in milliseconds; do not assume `%D` has identical units across Tomcat 9 and 11. If deployment uses a container logging platform, a log collector must read wherever `AccessLogValve` writes (it does not write to stdout just because JULI logs to console).

### 19.1. Minimal Monitoring

- **Process/OS:** PID, JVM uptime, RSS, CPU, GC, threads, file descriptors.
- **Connector:** connection counts, request/error counts, busy threads, processing time.
- **Servlet/application:** latency p50/p95/p99, in-flight, error rate, route, correlation ID.
- **Downstream:** JDBC pool active/wait, DB query latency, outbound requests/timeouts.
- **Deploy:** Tomcat/JDK version, image digest, config version, restart count.

JMX MBeans may appear under the `Catalina` domain, e.g., `Catalina:type=ThreadPool,*` and `Catalina:type=GlobalRequestProcessor,*`, depending on Connector/Executor. Do not expose JMX or the Manager webapp to the Internet; use an agent or properly secured metrics endpoint.

### 19.2. Readiness Is Not Just a Listening Port

`tomcat.start()` succeeding means certain lifecycle components started, **not necessarily that the database/schema/cache or all business routes are ready**. Readiness can remain false during warm-up and must turn off before shutdown drain. Do not take a 200 response from a static health Servlet as proof that production dependencies are healthy.

## 20. Classloader and Dependency Pitfalls

Embedded reduces the distance between the application classpath and Tomcat libraries, yet **does not eliminate the web application classloader** or make every JAR equally visible.

Common scenarios:

1. `tomcat-embed-core` uses the Jakarta Servlet API while an older library imports `javax.servlet.*`: `ClassNotFoundException`/`NoClassDefFoundError` or class cast failure.
2. Two Tomcat versions in the dependency graph: `NoSuchMethodError`/`LinkageError`.
3. Registering a Servlet by class name, but the class is not in the expected loader: startup/first request failure.
4. Using `addWebapp` for an exploded WAR while placing classes/JARs in the wrong `WEB-INF/classes`/`WEB-INF/lib`.
5. Resource factory/JDBC driver not visible to the right loader scope, causing JNDI lookup failure.
6. Code-created Servlet instances do not receive injection that a framework/container would normally provide.
7. Moving from test classpath to a shaded fat JAR changes SCI scanning, service descriptors, nested JAR handling, or resource paths.

### 20.1. Checking Dependency Consistency

In the learner's **lab project**, you can inspect the Maven dependency tree:

~~~bash
mvn dependency:tree -Dincludes=org.apache.tomcat.embed,jakarta.servlet
~~~

The goal is detecting multiple Tomcat JAR versions and duplicate Servlet APIs. Do not arbitrarily exclude JARs just because a dependency appears on multiple branches; use dependency management/BOM and test at runtime. With Spring Boot, the Tomcat version is usually managed by Spring Boot's BOM, and changing it directly can break framework compatibility.

### 20.2. Do Not Confuse Servlet Instances with a Dependency Injection Container

`new HelloServlet()` in the example is a Java object instantiated by the application beforehand and handed to Tomcat. It is not automatically injected by Spring/CDI simply by subclassing `HttpServlet`. If a handler needs a `DataSource` or service, pass it via constructor to the instance and manage its lifecycle explicitly, or use a supported framework/Servlet container integration.

## 21. Testing Embedded Tomcat with a Random Port

In parallel test runs, hardcoding port 8080 risks `BindException`. Calling `Connector.setPort(0)` asks the OS to pick **a free port at bind time**; after server startup, read `getLocalPort()`:

~~~java
Tomcat tomcat = new Tomcat();
tomcat.setBaseDir(testBaseDir);

Connector connector = new Connector(
        "org.apache.coyote.http11.Http11NioProtocol");
connector.setPort(0);
connector.setProperty("address", "127.0.0.1");
tomcat.getService().addConnector(connector);

Context context = tomcat.addContext("/demo", testDocBase);
Tomcat.addServlet(context, "hello", new HelloServlet());
context.addServletMapping("/hello", "hello");

try {
    tomcat.start();
    int port = connector.getLocalPort();
    // Create HTTP client and call http://127.0.0.1:{port}/demo/hello.
    // Assert: HTTP 200, correct body and headers.
} finally {
    try {
        tomcat.stop();
    } finally {
        tomcat.destroy();
    }
}
~~~

**This is a test fragment**, assuming `testBaseDir` and `testDocBase` are existing absolute paths and `HelloServlet` is available; it is not a standalone compilable test class. In a real test framework, always clean up `Tomcat` on startup/test failure and check for resource leaks (ports, executors, threads, temporary files).

### 21.1. Java HttpClient Requires No Extra HTTP Library

JDK 17 includes `java.net.http.HttpClient` for calling an Embedded Tomcat test:

~~~java
java.net.http.HttpClient client =
        java.net.http.HttpClient.newHttpClient();
java.net.http.HttpRequest req = java.net.http.HttpRequest.newBuilder(
        java.net.URI.create("http://127.0.0.1:" + port + "/demo/hello"))
        .GET()
        .build();
java.net.http.HttpResponse<String> resp =
        client.send(req, java.net.http.HttpResponse.BodyHandlers.ofString());

if (resp.statusCode() != 200 ||
        !resp.body().equals("Hello from Embedded Tomcat")) {
    throw new AssertionError("Embedded servlet smoke test failed");
}
~~~

With JUnit/AssertJ, add assertions in your test suite; this fragment demonstrates testing without external HTTP client dependencies. HTTP clients used in production tests must set timeouts, and tests can use ephemeral ports and isolated temp directories to avoid resource contention.

## 22. Packaging and Deployment Differ from the Lab

In the lab, `mvn compile exec:java` uses the Maven classpath directly and **does not build an executable fat JAR**. Distributing an artifact runnable via `java -jar app.jar` requires a different packaging mechanism:

- Maven Shade/Assembly or a framework-supported build tool, with checks for service resources and duplicate classes.
- Container image with an appropriate JRE, non-root user, writable work/log dirs or writable mounts.
- Supervisor/systemd/Kubernetes handling `SIGTERM`, health, restarts, and graceful termination.
- External config outside the artifact for port/address/TLS/secrets rather than lab hardcoding.
- Dependency/SBOM/security scanning and patching Tomcat/JDK per policy.
- Designed observability, access logs, JMX/metrics, readiness/liveness, and log shipping.

Do not copy the lab `pom.xml` and `main` and assume the artifact is "production ready". Moreover, a self-contained JAR may need to handle web resources differently from an exploded WAR on disk, especially with JSP/SCIs/annotations.

### 22.1. Who Owns Shutdown and Config in a Framework?

When using Spring Boot or another framework with embedded Tomcat:

1. The framework creates `Tomcat` and `Connector` in its own lifecycle.
2. Use the framework's supported customizers/hooks to adjust Connector, servlet registrations, and context path.
3. Avoid calling `new Tomcat().start()` a second time inside `@SpringBootApplication` unless intentionally running **two HTTP servers**.
4. Check the BOM/framework support matrix before upgrading Tomcat directly to a new branch.

Learning the Catalina API helps you understand what the framework does, yet **does not mean you should replace the framework bootstrap** in an application with an already stable lifecycle mechanism.

## 23. Common Troubleshooting Table

| Symptom | Possible cause | How to check |
|---|---|---|
| `Connection refused` even though `tomcat.start()` succeeded | Forgot `getConnector()` or `addConnector()` | Check `Service.findConnectors()`, LISTEN socket, port/local address |
| `BindException: Address already in use` | Port/address used by another process, duplicate Connectors | Use `ss`/`netstat` appropriately; test with port `0` |
| `curl localhost` works, unreachable from other hosts | Bound `127.0.0.1` or firewall/network namespace | Verify intended network exposure policy |
| 404 on `/demo/hello` | Missing Servlet registration/mapping, wrong context path | Compare `addContext("/demo")` and `addServletMapping("/hello","hello")` |
| 404 when only using `@WebServlet` | `addContext` does not annotation-scan | Use programmatic registration or `addWebapp` with proper layout |
| 404 accessing `index.html` | No default servlet in programmatic Context | Choose `addWebapp` or configure static Servlet properly |
| 405 on POST | Servlet only overrides `doGet` | Use right HTTP method; implement `doPost` if API requires it |
| 500 on servlet init | Constructor/init exception, missing dependency | Startup logs, `loadOnStartup`, classpath |
| `ClassNotFoundException: jakarta.servlet.*` | Missing/wrong scope/version of Servlet dependency | Maven tree, Tomcat embed-core |
| `NoClassDefFoundError: javax.servlet.*` | Legacy Tomcat 9 library incompatible with Jakarta | Upgrade/migrate dependency to Jakarta |
| `NoSuchMethodError` in Tomcat internals | Mixed Tomcat artifact versions | Pin identical versions, check dependency tree |
| `NameNotFoundException` on JNDI | Forgot `enableNaming()` or Resource not registered | `NamingResources` + driver/factory + scope |
| Tomcat starts but requests have wrong scheme | Inconsistent proxy headers/scheme/secure config | Check TLS termination, `RemoteIpValve`, request API |
| HTTPS client reports `wrong version number` | Sending TLS to HTTP Connector without TLS enabled | Configure proper HTTPS Connector/`SSLHostConfig` |
| Reload loses Servlet mapping | `addContext` programmatic config not rebuilt | `LifecycleListener` or restart application process |
| `Address already in use` in parallel tests | Hardcoded port/uncleaned lifecycle | `setPort(0)`, teardown at end of test |
| JVM fails to exit after test | Main/latch/hook/threads still alive | Start/stop/destroy test with `finally` |
| High request count but p99 climbs | Worker/DB pool/downstream saturation | JMX, access latency, thread dumps, DB metrics |

### 23.1. Ordered Investigation Runbook

1. Record Tomcat/JDK version, build artifact, PID, BaseDir, and actual Connector port.
2. Verify the socket actually bound the right IP:port; do not guess from `setPort()`.
3. Verify Host/Context path, Servlet name, and mapping with a concrete `curl` request.
4. Inspect startup logs, servlet init failures, listener/Filter chain, and classpath.
5. If using `addWebapp`, inspect WAR/`WEB-INF/classes`/`lib`/metadata layout and annotation scanning.
6. If behind a proxy, correlate access/proxy logs and verify scheme/remote IP trust.
7. If failures happen only on restart/reload, inspect lifecycle, resources, port reuse, and cleanup.
8. For performance, measure Connector busy threads, heap, downstream, and error rates; do not raise limits blindly.
9. Fix in **the single effective configuration source** (Java bootstrap or framework config), avoiding two competing sources.
10. Run smoke tests and regression tests on the exact port/Context after fixing.

## 24. Design Mistakes to Avoid

- **"setPort(8080) is enough to open an HTTP server."** No: the default Connector must be created via `getConnector()` or added explicitly.
- **"Servlets are registered directly onto the Connector."** No: Servlets belong to `Context`/`Wrapper`, while Connectors route via Service/Engine.
- **"The Servlet name is the path."** No: `addServlet` and `addServletMapping` are two distinct steps.
- **"addContext() finds @WebServlet automatically."** No: it performs no annotation scanning or default `web.xml`.
- **"Having a docBase means static files are always accessible."** No: requires a default servlet or proper static resource mechanism.
- **"Setting scheme=https enables TLS."** No: TLS handshake/certificates must be configured.
- **"A second admin port serves only admin endpoints."** Not when sharing Service/Engine/Contexts without real isolation/routing.
- **"A Context is an isolated JVM."** No: multiple Contexts can share heap, process, and Connector.
- **"Embedded Tomcat needs no operations."** No: still needs patching, TLS, access logs, GC, JMX, security, and rollback.
- **"No cleanup needed in tests."** False: sockets, threads, and `workDir` can hold resources.
- **"JNDI is ready out-of-the-box like standalone Tomcat."** No: `Tomcat.enableNaming()` usually must be called explicitly.
- **"Mixing Tomcat 9 javax.servlet and Tomcat 11 jakarta.servlet is harmless."** No: breaks API/binary compatibility.
- **"Code registrations in addContext survive reload."** No: Javadoc warns programmatic config may be lost on reload.
- **"The Maven exec:java example already built a fat JAR."** No: a separate packaging process is required.

## 25. Lab A — Building Embedded Tomcat from Scratch

**Prerequisites:** JDK 17+, Maven, localhost lab, port 8080 or another valid port. Do not deploy lab code to the Internet and do not open Manager/JMX publicly.

1. Create Maven project `embedded-tomcat-lab` and copy the POM from section 3.
2. Create the complete `EmbeddedServer.java` per section 4.
3. Run `mvn compile exec:java`; record the version log and actual port.
4. Call `GET /demo/hello`, verifying status 200 and body.
5. Call `POST /demo/hello`, observing 405 because only `doGet` is implemented.
6. Call `GET /demo/missing` and `GET /hello`, distinguishing mapping errors from context path errors.
7. Change `setPort(8080)` to `setPort(0)`, print `getLocalPort()`, and call the actual port.
8. Temporarily remove `addServletMapping()` in the lab project and verify 404, then restore it.
9. Try keeping only `tomcat.setPort(8080)` while removing `getService().addConnector()` (and without calling `getConnector()`); observe no HTTP listener appears.
10. Stop the process with Ctrl+C, checking whether the port is released and if `workDir`/logs remain.

### 25.1. Post-Lab Questions

- Why can a TCP port be open while a URL still returns 404?
- What is the difference between context path `/demo` and Servlet mapping `/hello`?
- Why does `addContext()` ignore `@WebServlet`?
- When should you use `getConnector()` vs. `Service.addConnector()`?
- Why does `setHostname("localhost")` not replace `address=127.0.0.1`?

## 26. Lab B — Adding Multiple Components and Testing Lifecycle

On your **dedicated lab project**:

1. Register `/health/ready` via a Servlet returning 200 without creating an `HttpSession`.
2. Add a Filter setting a correlation ID **containing no secrets**; measure and log only appropriate metadata.
3. Add Context `/catalog` with Servlet `/items`, verifying separate Context mapping.
4. Add a second Connector on loopback port 8081; confirm **both Contexts** are reachable through both ports in the same Service.
5. Test behavior when forgetting `ServletMapping` or mapping the wrong `Wrapper` name.
6. Try `addWebapp` on a simple exploded webapp to observe differences from `addContext`.
7. Add `AccessLogValve` to the Host and measure status/latency, cross-checking with `curl` logs.
8. Switch `addContext` to `addWebapp` with a webapp layout containing `@WebServlet`, verifying annotation registration when metadata is valid.
9. Write an integration test using port `0`, `HttpClient`, and `finally { stop; destroy; }`.
10. Trigger startup failure via port collision; confirm the process errors out and cleans up resources.
11. Remove a Tomcat dependency **in the lab project**, observe the classpath error, then restore it.
12. Simulate sending `SIGTERM` and verify the shutdown hook within the allowed window; do not send `SIGKILL` expecting cleanup.

### 26.1. Expected Results

| Test | Expected result |
|---|---|
| `/demo/hello` | 200, body containing Servlet output |
| `/demo/missing` | 404 when unmapped |
| `POST /demo/hello` | 405 if only GET is implemented |
| `/catalog/items` | Separate handler of Context `/catalog` |
| HTTP port 8081 same Service | Also reaches existing Contexts unless intentionally isolated via another topology |
| Bind `127.0.0.1` | Not directly exposed on external interfaces |
| Port `0` | Actual local port retrieved after `start()` |
| No Connector | No HTTP listening socket |
| Stop/destroy | Port/socket and resources released per lifecycle |
| JNDI lookup without `enableNaming` | No expected naming context |

## 27. Checklist Before Deploying Embedded Tomcat to Production

- [ ] Supported Tomcat/JDK/Servlet API versions chosen, without mixing `javax.servlet`/`jakarta.servlet`.
- [ ] **Single bootstrap owner** for Tomcat (application or framework), no unintended second server initialized.
- [ ] Explicitly verified which Connector listens on which address/port/protocol; no unintended connectors.
- [ ] Proper `address`/firewall/network policy; private backend is not directly exposed.
- [ ] `setPort()` paired with `getConnector()` or explicit Connector added to Service.
- [ ] Context paths/Servlet names/URL mappings covered by smoke tests for 200, 404, 405.
- [ ] If using `addContext()`, needed Servlets/Filters/listeners registered in code; not relying on implicit annotation scanning.
- [ ] If using `addWebapp()`, WAR/exploded webapp layout, metadata, SCI, static/JSP/WebSocket match requirements.
- [ ] All Tomcat embed artifacts pinned to the same version; dependency tree free of conflicts.
- [ ] Work/base/docBase/log directories use intentional paths, ACL/ownership, and expose no secrets.
- [ ] **Real** HTTPS works at Tomcat or proxy; not merely setting `scheme/secure` properties.
- [ ] Proxy forwarding headers trusted only from trusted proxy lists; redirects/cookies tested via public URL.
- [ ] Authentication, authorization, CORS, CSRF, input limits, rate limits, and response headers applied per business policy.
- [ ] JNDI has naming enabled and resources/factory/driver/secrets managed in proper scope.
- [ ] Servlets/threads/JDBC pools/resources closed on graceful shutdown; not relying on shutdown hooks for crashes/SIGKILL.
- [ ] Readiness/liveness and graceful drain tested on systemd/Kubernetes.
- [ ] Access/application logs, metrics, secured JMX, and correlation IDs present without leaking tokens.
- [ ] Timeout/concurrency budgets and canary/load tests exist; not raising limits unboundedly.
- [ ] SBOM/vulnerability scanning, Tomcat/JDK upgrade procedure, and rollback plan exist.
- [ ] `/manager`, shutdown port, and administrative endpoints not exposed to the Internet.
- [ ] Parallel startup/stop/port reuse and cleanup tested in CI.
- [ ] All lab-vs-production differences documented in version-controlled config with clear ownership.

## 28. Key Takeaways

- **Embedded Tomcat is Tomcat running inside a Java application**, not a new Servlet API.
- `Tomcat.getService().addConnector()` (or `getConnector()`) creates the HTTP entry point; `setPort()` alone does not create a default Connector.
- `Tomcat.addContext()` creates a lightweight web application, **without automatic annotation scanning, SCI, default `web.xml`, JSP, or static default Servlet**.
- `Tomcat.addServlet()` registers a `Wrapper` by name; `Context.addServletMapping()` links a URL pattern to that name. Both steps are needed for a Servlet to receive requests.
- The final URL is formed by **Connector address/port + Context path + Servlet mapping**, potentially modified by proxy rewriting.
- `Tomcat.addWebapp()` is suitable for deploying WAR/exploded webapps with standard metadata and scanning, requiring proper layout/dependencies.
- All configuration should finish **before `start()`**; `addContext` reload semantics can drop programmatic registrations.
- `stop()` and `destroy()` must be lifecycle-managed; ports, threads, JDBC/HTTP clients, logs, and app resources require cleanup.
- Embedded **does not automatically solve** TLS, auth, proxy trust, JNDI, security limits, logging, observability, or safe deployment.
- Java code can be concise, but production requires startup failure handling, shutdown, smoke tests, dependency pinning, and comprehensive operations.

## References

- [Apache Tomcat 11.0.29 — Tomcat Embedded Startup API](https://tomcat.apache.org/tomcat-11.0-doc/api/org/apache/catalina/startup/Tomcat.html)
- [Apache Tomcat 11 — Connector API](https://tomcat.apache.org/tomcat-11.0-doc/api/org/apache/catalina/connector/Connector.html)
- [Apache Tomcat 11 — Context API, Servlet mappings](https://tomcat.apache.org/tomcat-11.0-doc/api/org/apache/catalina/Context.html)
- [Apache Tomcat 11 — Wrapper API](https://tomcat.apache.org/tomcat-11.0-doc/api/org/apache/catalina/Wrapper.html)
- [Apache Tomcat 11 — HTTP Connector Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/http.html)
- [Apache Tomcat 11 — Context Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/context.html)
- [Apache Tomcat 11 — JNDI Resources How-To](https://tomcat.apache.org/tomcat-11.0-doc/jndi-resources-howto.html)
- [Apache Tomcat 11 — Valve Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/valve.html)
- [Apache Tomcat — Which Version Do I Want?](https://tomcat.apache.org/whichversion.html)
- [Apache Tomcat — Migration Guide to 11.0](https://tomcat.apache.org/migration-11.0.html)
- [Maven Central — tomcat-embed-core](https://central.sonatype.com/artifact/org.apache.tomcat.embed/tomcat-embed-core)

When creating **Connectors, Contexts, and Servlet registrations** in Java, the essential principle is keeping the **Catalina structure and container lifecycle** clear. A working server does not stop at `start()`: it needs listeners bound in the right place, unambiguous Context/URL routing, mapped Servlets, matching dependency versions, safe resource cleanup, and verified security/operational boundaries before accepting production traffic.

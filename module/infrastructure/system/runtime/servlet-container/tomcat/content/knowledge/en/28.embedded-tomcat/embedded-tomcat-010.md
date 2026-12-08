# Configuration Limitations Without a Standalone Installation

## 1. Problem: Why Does Copying `server.xml` Alongside a JAR App Usually Have No Effect?

A development team previously deployed `orders.war` onto **standalone Apache Tomcat**. They edited `$CATALINA_BASE/conf/server.xml` to change ports, configure TLS Connectors, cap worker threads, add Valves, and set up virtual hosts; edited `context.xml` to provide a JNDI `DataSource`; and used `tomcat-users.xml` for Tomcat Manager. Later, the team migrated to a Spring Boot application launched via:

~~~bash
java -jar orders.jar
~~~

The application still uses **Tomcat**, yet configuration files in the old Tomcat directory no longer automatically affect the new process. Why? **Embedded Tomcat does not boot through the full bootstrap/deployment model of a standalone Tomcat installation**. The application or framework explicitly constructs the server, Connectors, Hosts, Contexts, and registers Servlets in memory. Most settings move into **application properties**, **Java APIs/customizers**, **JVM options**, or operational infrastructure configuration.

This lesson belongs to the **Embedded Tomcat** chapter of the `RUNTIME_SERVLET_CONTAINER_TOMCAT` module, in the learning path covering Apache Tomcat architecture and operations as a servlet container for Java web apps—from Connectors, Servlet lifecycles, classloaders, and WARs to sessions, JNDI, TLS, logging, monitoring, performance, and production troubleshooting. The specific topic here is **limitations, differences, and alternatives when not using a standalone Tomcat installation**—not a guide to converting every project into Spring Boot.

**Core message:** many Tomcat capabilities **still exist** in embedded mode, yet **how they are declared, configuration sources, scope of application, management APIs, and lifecycles change**. Never jump to "embedded Tomcat doesn't support feature X" merely because familiar XML files or the Manager UI are absent.

## 2. Learning Outcomes

After this lesson, you will be able to:

1. Distinguish standalone Tomcat, Tomcat embedded directly via the Java API, and embedded Tomcat managed by Spring Boot.
2. Explain why `server.xml`, `context.xml`, `tomcat-users.xml`, `catalina.properties`, `webapps/`, `lib/`, and `bin/catalina.sh` are not automatically read by an executable JAR.
3. Map standalone Tomcat features onto framework configs, programmatic APIs, classpath, JVM flags, and operational infrastructure.
4. Distinguish what is **absent by default**, what **requires manual configuration**, and what is **unsupported in specific packaging models**.
5. Configure Connectors, Context paths, servlets/filters/listeners, and Tomcat parameters via Spring Boot or the Tomcat API.
6. Analyze limitations around JNDI, Manager/Host auto-deployment, shared libraries, classloaders, JSP, logging, TLS, sessions, and reverse proxies.
7. Design configuration precedence, dev/staging/production environments, secrets, and container images independent of external Tomcat installs.
8. Verify effective runtime configuration instead of merely reading a single config file.
9. Migrate from an external WAR to an executable JAR/WAR with a safe checklist and rollback plan.
10. Troubleshoot "edited the file yet nothing changed", 404s from Context paths, missing JNDI resources, missing JSPs/drivers, and incorrect proxy/TLS headers.

## 3. Three Ways to Run Tomcat

| Model | Who creates and starts Tomcat? | Common deployment unit | Primary configuration sources |
|---|---|---|---|
| **Standalone/external Tomcat** | Tomcat startup scripts/service or container image | `.war` in `webapps` or Host descriptor | `server.xml`, `context.xml`, `web.xml`, `catalina.properties`, `lib`, Host/Manager, and JVM flags |
| **Embedded Tomcat via API** | Java code directly creating `org.apache.catalina.startup.Tomcat` | Java application + Tomcat dependencies | Code building Connector/Context/Servlets, JVM/system props, app-read config files |
| **Embedded Tomcat via Spring Boot** | Spring Boot creating and managing the servlet web server factory/lifecycle | Executable JAR, or executable WAR per build | `application.yml`/properties, env, CLI overrides, `WebServerFactoryCustomizer`, JVM, and deployment platform |

"Embedded" describes **who owns assembly/lifecycle of the servlet container**, not a new HTTP protocol: Tomcat Connectors, Catalina/Servlet pipelines, sessions, filters, TLS, and classloaders all still exist. The major differences lie in **bootstrapping** and **where configuration enters**.

### 3.1. Do Not Equate Embedded Tomcat with Spring Boot

Spring Boot is a framework that commonly integrates embedded Tomcat, yet Tomcat **can be embedded directly** via Java APIs without Spring. Conversely, Spring Boot can use Jetty or Undertow in compatible versions and dependency sets, so `server.tomcat.*` properties have no effect if the actual server is not Tomcat.

The `server.tomcat.*` examples in this lesson apply to **Spring Boot running the Servlet web stack with embedded Tomcat**. Applications calling the Tomcat API directly do not read Spring Boot's `application.yml` automatically.

### 3.2. Configuration Ownership Diagram

~~~mermaid
flowchart TB
    subgraph EXT[Standalone deployment]
      ES[Service startup / catalina script] --> ECONF[CATALINA_BASE/conf]
      ECONF --> EC[Tomcat Server / Service / Connector / Host]
      EAPP[WAR in webapps or external Context] --> EC
    end
    subgraph EMB[Embedded deployment]
      J[Application main / SpringApplication] --> CFG[Application config + Java customizers]
      CFG --> TC[Programmatically created Tomcat]
      J --> REG[Servlet/filter/context registration]
      REG --> TC
    end
    EXT -.->|Not automatically copied| EMB
~~~

Inside an embedded process, system properties like `catalina.base`, temporary working directories, or Tomcat-specific configuration objects may still exist, yet **their presence does not prove the app reads `conf/server.xml`**. Startup/framework code determines which components are actually loaded.

## 4. "No File" Differs from "No Feature"

Standalone configuration is largely **declarative via XML**, which Tomcat's bootstrap converts into component objects. Embedded constructs similar component objects or framework wrappers, creating three kinds of differences:

1. **Not read automatically:** copying `server.xml` next to `orders.jar` does not cause embedded Tomcat to parse it.
2. **Feature exists via a different configuration path:** ports, Connectors, TLS, thread pools, Context paths, Valves, session cookies, and error handling can use properties or APIs.
3. **Depends on packaging or discovery mechanism:** e.g., JSP in Spring Boot executable JARs, automatic `webapps` deployment, Spring registration/Servlet scanning, or resource naming require checking exact version support.

| Standalone artifact | What Embedded Tomcat typically does | Alternative |
|---|---|---|
| `conf/server.xml` | Does not automatically parse the full XML file | Create Connector/Engine/Host via API or Spring Boot config/customizers |
| `conf/context.xml` | Not automatically used as the app's default Context | Customize Context, JNDI resources, session/loader |
| `conf/Catalina/localhost/*.xml` | Does not auto-deploy descriptors by filename in default executable JARs | Programmatic Context or framework configuration |
| `webapps/*.war` and `autoDeploy` | Does not auto-scan/deploy extra WARs | Build/restart separate artifacts, orchestration |
| `conf/tomcat-users.xml` | Does not grant Manager users/roles for the JAR | App security/identity provider if needed; leave Manager disabled by default |
| Tomcat Manager/Host Manager | Not bundled as admin webapps | Health/Actuator/metrics, deployment pipelines, external management |
| `conf/catalina.properties` | Not automatically the same classloader config source | Runtime classpath, classloader API, framework setup |
| `$CATALINA_BASE/lib` | Not the default shared classpath of an executable JAR | Dependency management and launcher-controlled classpath |
| `bin/catalina.sh` / `setenv.sh` | Not the default startup script for `java -jar` | JVM flags/env from service manager or container manifest |
| `logs/catalina.out` / `logging.properties` | Does not share identical routing/log files | Application logging, stdout/stderr, JULI config if genuinely used |
| `META-INF/context.xml` inside WAR | Not guaranteed to process identically to external deployment | Explicit Context setup / verified framework behavior |
| `WEB-INF/web.xml` | Behavior depends on bootstrap, descriptor scanning, and packaging | Explicit registration or matching Servlet container configuration |
| `webapps/manager` | Does not exist by default | Do not embed Manager without strict requirement and security controls |

**Important:** this table describes **common defaults**, especially Spring Boot executable JARs. A program embedding Tomcat directly can intentionally create a webapp context via `addWebapp`, register `ContextConfig`, configure naming and resources, and scan WAR descriptors. That restores some traditional behaviors **deliberately**, rather than automatically inheriting them from the Tomcat dependency alone.

## 5. Boundaries Across Configuration Layers

A clean architecture separates configuration into four layers:

| Layer | Examples | Who manages? |
|---|---|---|
| **JVM/process** | `-Xmx`, garbage collector, truststore, timezone, system properties | Runtime/deployment |
| **Embedded container** | HTTP port, connectors, TLS, worker pool, Context, sessions, valves | Spring Boot or code invoking Tomcat API |
| **Application** | Datasource, authn/authz, business feature flags, app log levels | Framework/application |
| **Platform/network** | Ingress/proxy, load balancer, DNS, TLS termination, secret manager | Infra/orchestrator |

Example:

~~~text
server.port=8080                 -> Spring Boot web server
-Xmx2g                           -> JVM launch
spring.datasource.url=...        -> Spring app / datasource auto-config
Kubernetes Service port 80       -> cluster networking
Ingress HTTPS certificate        -> ingress controller
~~~

Do not edit `server.port` expecting to change a reverse proxy's listening port; do not edit an old Tomcat's `server.xml` expecting to change a Spring Boot JAR's port; and do not put `-Xmx` in `application.yml` assuming the launcher sets heap size from it.

### 5.1. Configuration Does Not Automatically "Pierce" All Layers

A system may terminate TLS at ingress with internal HTTP to Tomcat, or run end-to-end TLS to the embedded Connector. Those two designs place **certificates, proxy headers, and trust settings** in different places. Setting `server.ssl.*` affects only the embedded server; it never manages certificates on an external ingress/controller.

## 6. Ports, Context Path, and Connectors

### 6.1. Spring Boot: Common Settings

Example for a Spring Boot application using embedded Tomcat with typical modern Boot property keys:

~~~yaml
server:
  port: 8080
  servlet:
    context-path: /orders
  tomcat:
    threads:
      max: 200
      min-spare: 20
    max-connections: 8192
    accept-count: 100
~~~

These are **illustrative values**, not optimal performance tuning recommendations. Property names and behavior vary across Spring Boot major/minor versions, and between Tomcat NIO, NIO2, HTTP/2, or custom Executors.

With `server.servlet.context-path=/orders`, an MVC Controller endpoint mapped at `/api/products` has an embedded server URL of `/orders/api/products`; if a reverse proxy rewrites paths, the public URL may differ. Never confuse **Tomcat Context path** with **MVC Controller routes** or **ingress rewrite rules**.

### 6.2. Port 8080 of the JAR Is Not Port 8080 of Standalone

If a standalone Tomcat already holds port 8080, launching `java -jar` bound to the same IP/port fails, typically with `Address already in use`. It does not "piggyback" on the old Connector. Two processes have separate runtimes, classpaths, sessions, and lifecycles.

### 6.3. Configuring the Connector Directly in Java

When Spring Boot lacks a dedicated property for a connector attribute, use `WebServerFactoryCustomizer`:

~~~java
import org.springframework.boot.web.embedded.tomcat.TomcatServletWebServerFactory;
import org.springframework.boot.web.server.WebServerFactoryCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class EmbeddedTomcatConfiguration {

    @Bean
    WebServerFactoryCustomizer<TomcatServletWebServerFactory> connectorCustomizer() {
        return factory -> factory.addConnectorCustomizers(connector ->
                connector.setProperty("maxKeepAliveRequests", "100"));
    }
}
~~~

In this example:

- The framework still creates/starts Tomcat; the callback **customizes the Connector** before startup.
- `setProperty` is a Tomcat Connector API, yet the attribute must be supported by the actual protocol handler.
- Lack of an exception when calling `setProperty` does not prove the setting took effect: verify via logs, runtime/JMX, and behavior.
- Certain settings require configuring the connector type, SSL host config, or executor customizers; do not force everything through `setProperty`.

### 6.4. Practical Limits of Spring Boot Properties

Spring Boot exposes a curated subset of settings for convenience. Tomcat has **far more internal structures**—Engine, Host, Context, Resources, Valve, Executor, Realm, Cluster, `SSLHostConfig`, ProtocolHandler. Some features lack 1:1 properties, require customizers/APIs, or simply do not fit the Boot model.

**Never** use reflection against private Tomcat fields to reconstruct `server.xml`; upgrades can break it silently. Prefer supported public APIs and track version compatibility.

## 7. Direct Embedded Tomcat Example Without Spring Boot

To illustrate the essence, here is a Java example initializing Tomcat via the embedded API (using `jakarta.servlet.*` for the Tomcat 10.1/11 generation):

~~~java
package com.example.embedded;

import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.apache.catalina.Context;
import org.apache.catalina.startup.Tomcat;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

public final class Main {
    public static void main(String[] args) throws Exception {
        Path work = Files.createTempDirectory("embedded-tomcat-");
        Path docBase = Files.createDirectories(work.resolve("webroot"));

        Tomcat tomcat = new Tomcat();
        tomcat.setBaseDir(work.resolve("tomcat").toString());
        tomcat.setPort(8080);

        Context context = tomcat.addContext("", docBase.toString());
        Tomcat.addServlet(context, "hello", new HttpServlet() {
            @Override
            protected void doGet(HttpServletRequest request,
                                 HttpServletResponse response) throws IOException {
                response.setContentType("text/plain; charset=UTF-8");
                response.getWriter().println("Hello embedded Tomcat");
            }
        });
        context.addServletMappingDecoded("/hello", "hello");

        tomcat.getConnector(); // Ensure a Connector exists.
        tomcat.start();
        tomcat.getServer().await();
    }
}
~~~

**Limitations of the example:**

- Requires matching `tomcat-embed-core` and Java/Jakarta Servlet API versions; the code omits the Maven/Gradle build.
- Minimal `addContext` does not replicate full WAR deployment with `web.xml` and automatic standard scanning.
- A temporary working directory is created; it **does not automatically load** the host's `$CATALINA_BASE/conf/server.xml`.
- `/hello` is registered directly via API; no JNDI, TLS, access logs, Manager, session persistence, or production graceful shutdown hooks exist yet.
- Controlled cleanup of resources/temp dirs is required on exit; `await()` simply keeps the main thread alive until the server stops.

For production, add **process lifecycle**, exception handling, signal handling, health/readiness, config/secrets, TLS/proxy, and observability. The takeaway is seeing *Tomcat constructed as an object graph*, not copying an Apache Tomcat installation inside the app.

## 8. `server.xml`: No 1:1 Mapping Exists

In standalone Tomcat, `server.xml` might define:

~~~xml
<Server port="-1">
    <Service name="Catalina">
        <Executor name="sharedThreads" namePrefix="worker-" />
        <Connector port="8080" protocol="HTTP/1.1" />
        <Engine name="Catalina" defaultHost="localhost">
            <Host name="localhost" appBase="webapps" />
        </Engine>
    </Service>
</Server>
~~~

This is only a **condensed structural XML diagram**, lacking settings needed for safe startup; do not overwrite a real `server.xml`. With a Spring Boot executable JAR, the framework builds a Tomcat hierarchy via `TomcatServletWebServerFactory` and customizers. **No property is enabled by default to "read the entire external `server.xml`".**

### 8.1. Migrating Component by Component

| Standalone component | Nature | Embedded approach |
|---|---|---|
| `<Server>`, shutdown port | Whole JVM/container lifecycle | Java process lifecycle, signal handlers, graceful shutdown |
| `<Service>` and Connectors | Transport/protocol configuration | Server factory/Connector customizers |
| `<Executor>` | Shared thread pool | Custom Executor/Connector setup, or supported properties |
| `<Engine>` | Container/Valve/Realm level | Programmatic API, factory engine customizers |
| `<Host>` | Virtual hosts, `appBase`, `autoDeploy` | Explicit Host setup if needed; no auto-scanning by default |
| `<Context>` | A web application | Spring Boot servlet Context/factory customizer or `Tomcat.addContext` |
| `<Valve>` | Request pipeline components | `addEngineValves`, context customizers/other APIs |
| `<Realm>` | Container-managed authentication | Consider app/framework security or programmatic Realm setup |
| `<Cluster>` | Tomcat clustering/session replication | Programmatic setup if needed and supported, or external session store |
| `<GlobalNamingResources>` | Global JNDI definitions | Enable naming and register resources explicitly if appropriate |

For rarer components (Cluster, Realm, multiple Hosts, engine-specific valves), embedded **does not forbid** them, yet Spring Boot is not obligated to expose every XML attribute. Programmatic complexity can be high, requiring integration/redeployment testing and checking version-specific behavior.

### 8.2. Do Not Create Two Competing Sources of Authority

For example, configuring the port in `application.yml` while also hardcoding `connector.setPort(9090)` in a customizer produces confusing override order. Establish clear conventions:

1. Where do defaults live?
2. How do environment overrides apply?
3. Does the customizer read a typed property object or unconditionally overwrite?
4. When multiple customizers touch the same Connector, has execution order been verified?
5. Are effective port/TLS/threads verified at runtime rather than by code review alone?

In Spring Boot, **property source precedence** varies slightly across versions and source types; consult current docs instead of assuming a customizer always "wins over everything".

## 9. Context, Servlet Registration, and web.xml

### 9.1. Context Path in Embedded Mode

Spring Boot:

~~~properties
server.servlet.context-path=/orders
~~~

Direct Tomcat API:

~~~java
Context context = tomcat.addContext("/orders", docBasePath);
Tomcat.addServlet(context, "orders", new OrdersServlet());
context.addServletMappingDecoded("/api/*", "orders");
~~~

The second Java snippet is just an excerpt: `OrdersServlet`, `tomcat`, and `docBasePath` must be defined as in the earlier example. Inside Servlet mappings, `/api/*` is the pattern within the Context; the direct URL carries the `/orders` prefix.

### 9.2. Is `web.xml` Read Automatically?

The answer depends on **how you construct the Context and package the app**:

- A WAR deployed to standalone Tomcat normally has its deployment descriptors, annotations, and web fragments processed by webapp deployment.
- `Tomcat.addWebapp(...)` and `ContextConfig` can activate many traditional deployment mechanisms.
- Minimal `Tomcat.addContext(...)` and explicit servlet mappings **must not be assumed** to scan `WEB-INF/web.xml`, fragments, SCIs, and annotations like an external WAR.
- Spring Boot normally manages Servlets, Filters, and Listeners via registration beans, annotations, and framework config; how Spring Boot handles `web.xml` in an executable JAR/WAR **differs** from external WAR deployment.

If a legacy app heavily relies on `web.xml` mappings, `ServletContainerInitializer`s, JAR web fragments, or TLD scanning, run integration tests against the actual packaging/runtime rather than seeing Tomcat start and assuming compatibility.

### 9.3. Spring Boot Registration

Example of a framework-managed Servlet via explicit bean:

~~~java
import org.springframework.boot.web.servlet.ServletRegistrationBean;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import jakarta.servlet.http.HttpServlet;

@Configuration
public class ServletRegistration {
    @Bean
    ServletRegistrationBean<HttpServlet> helloServlet() {
        HttpServlet servlet = new HttpServlet() {
            @Override
            protected void doGet(
                    jakarta.servlet.http.HttpServletRequest request,
                    jakarta.servlet.http.HttpServletResponse response)
                    throws java.io.IOException {
                response.getWriter().println("hello");
            }
        };
        return new ServletRegistrationBean<>(servlet, "/hello");
    }
}
~~~

This sample targets Spring Boot with Jakarta Servlet and matching dependencies. For MVC apps, do not turn every Controller into a `ServletRegistrationBean`; Spring MVC uses `DispatcherServlet` and `HandlerMapping`s.

### 9.4. DefaultServlet, Static Resources, and Welcome Pages

Standalone Tomcat has `DefaultServlet`, webapp `docBase`, and `WelcomeFileList` configurations. In Spring Boot, static resources are typically served by the framework from the classpath (such as `classpath:/static/` or configured locations), **not automatically read from `$CATALINA_BASE/webapps/ROOT`**.

If images, JavaScript, or static pages return 404 after migration:

- Check whether the artifact packs resources at the expected path.
- Check Spring MVC static resource handling vs. Controller route conflicts.
- Check Context path and reverse proxy path prefixes/rewrites.
- Check `DefaultServlet` if embedding Tomcat manually without Spring MVC.
- Distinguish classpath static resources from webapp `docBase`.

## 10. `context.xml` and JNDI: Naming Environment Is Not Automatic Like Standalone

In standalone Tomcat, operators might declare:

~~~xml
<Context>
    <Resource
        name="jdbc/OrdersDB"
        auth="Container"
        type="javax.sql.DataSource"
        factory="org.apache.tomcat.dbcp.dbcp2.BasicDataSourceFactory"
        driverClassName="org.postgresql.Driver"
        url="jdbc:postgresql://db.internal.test:5432/orders"
        username="orders_app"
        password="LAB_ONLY_REPLACE_WITH_SECRET" />
</Context>
~~~

If the app moves to a Spring Boot executable JAR, **leaving the XML above in `conf/context.xml` of another standalone Tomcat install will not expose the JNDI resource inside the JAR process**. Naming must be enabled in the embedded runtime and resources registered on the right Context—or the app should adopt a framework-managed `DataSource`.

### 10.1. Common Choice: Spring-Managed DataSource

~~~yaml
spring:
  datasource:
    url: jdbc:postgresql://db.internal.test:5432/orders
    username: orders_app
    password: LAB_ONLY_REPLACE_WITH_SECRET
~~~

This snippet is **for labs only**. Never commit real passwords in `application.yml`. With Spring Boot and matching JDBC pool dependencies, the framework constructs a `DataSource` from properties using HikariCP or another configured implementation per dependency/version.

In that setup:

- The pool is managed by **Spring/the application**, not as a resource declared in Tomcat `Context`.
- The JDBC driver is usually packaged inside application dependencies/classpath.
- Metrics and transaction management belong to the Spring/app stack.
- DB configuration changes happen via externalized config/secrets.

**Avoid** running both a Spring-managed pool and a Tomcat-managed pool simultaneously; two separate pools complicate connection budgets and credential management.

### 10.2. If Keeping the JNDI API Is Mandatory

Legacy code might look up:

~~~java
import javax.naming.InitialContext;
import javax.sql.DataSource;

DataSource ds = (DataSource) new InitialContext()
        .lookup("java:comp/env/jdbc/OrdersDB");
~~~

In embedded Tomcat you must:

1. **Enable the naming subsystem** if your program/framework boots Tomcat with naming disabled.
2. **Register the Resource** on Context naming resources before the relevant lifecycle phase.
3. Ensure the resource factory and JDBC driver are **visible to the classloader** in your actual embedded setup.
4. Configure credentials/secrets, TLS to the DB, pool caps, and timeouts.
5. Verify lookup **and** a bounded `getConnection()` check, rather than just startup HTTP 200.

Direct embedded Tomcat API code can call `tomcat.enableNaming()` per your Tomcat version and register `ContextResource`; in Spring Boot, initialization ordering and integration must be carefully structured. Do not assume setting `spring.datasource.jndi-name` **creates** the JNDI resource: that property only tells Spring to **look up an existing name** when auto-configuration supports it.

### 10.3. Why Not Copy `CATALINA_BASE/lib` Literally?

Standalone Tomcat normally places container-managed JNDI factories and drivers in the Common loader. Executable JARs have their own launchers/classloaders and dependency layouts. A driver JAR under `/opt/tomcat/lib` does not appear automatically inside the embedded process unless startup classpath/programmatic loaders expose it.

With a Spring-managed `DataSource`, putting the driver in build dependencies is straightforward. If retaining Tomcat JNDI resources, test classloader visibility directly rather than assuming "in app dependencies means Tomcat's naming factory can load it".

### 10.4. `javax.sql.DataSource` Remains Correct

Tomcat 10/11 uses `jakarta.servlet.*`, yet JDBC `DataSource` remains `javax.sql.DataSource` in Java SE. **Do not** change it to `jakarta.sql.DataSource` during Jakarta Servlet migration. They are two separate API families.

## 11. Classloaders, Dependencies, and Shared Libraries

Standalone Tomcat typically uses scopes like:

~~~text
Bootstrap / System
Common loader (CATALINA_BASE/lib, etc.)
Webapp loader (WEB-INF/classes, WEB-INF/lib)
~~~

A Spring Boot executable JAR typically uses:

~~~text
orders.jar
├── META-INF/
├── org/springframework/boot/loader/...
└── BOOT-INF/
    ├── classes/
    └── lib/
~~~

This is a common layout, not mandatory for **every** Spring Boot version or custom packaging. In an executable WAR, library paths may differ (`WEB-INF/classes`, `WEB-INF/lib`, and `WEB-INF/lib-provided` when supporting dual-execution mode).

### 11.1. No "Shared Tomcat Library Folder" Like Before

If operators previously dropped `postgresql.jar` or a custom `Realm` into `$CATALINA_BASE/lib`, an executable JAR will not see them automatically. Decide whether to:

- Bundle the dependency in the artifact via the build system.
- Supply an external classpath via a supported launcher/runtime mechanism.
- Move container-global logic into application-level configuration.
- Retain an external WAR if the library strictly requires the container/common classloader.

**Avoid** stuffing `$CATALINA_BASE/lib` and all legacy JARs into the executable JAR: that risks duplicate Servlet/Jakarta APIs, JDBC drivers, logging backends, or incompatible Tomcat implementations.

### 11.2. Tomcat Version Follows the Dependency Graph

In embedded Spring Boot, Tomcat is usually pulled in by the web starter/framework BOM. Compatibility among Tomcat APIs, Servlet APIs, JDK, and Spring Boot must be managed **through project dependency management**.

Upgrading standalone Tomcat on the host **does not upgrade** embedded Tomcat inside the artifact. Patching CVEs usually requires updating the dependency or framework version, rebuilding/testing, and **releasing a new artifact**.

### 11.3. Isolation Costs

In external Tomcat, multiple WARs share one JVM/common libraries while keeping separate webapp loaders. In the one-executable-JAR-per-service model, each JVM/process has independent heap, flags, memory/CPU quotas, and lifecycles; in exchange, each process must be patched, monitored, and restarted independently.

An embedded program can run multiple Contexts in one JVM, yet that design **differs** from dropping WARs into `webapps` and demands explicit deployment/resource management.

## 12. JSP, JSTL, and Web Resources: Packaging Differences

Traditional Servlet/JSP apps depend on JSP compilation, Jasper, taglibs, TLD discovery, and a **webapp document base**. Not all executable archive formats support these the same way as external WARs.

### 12.1. Spring Boot Executable JARs and JSP

Across many Spring Boot versions, **JSP is unsupported in executable JAR packaging**, whereas executable WARs or external WAR deployments offer appropriate support when dependencies align. Consult documentation for your exact **Spring Boot/Tomcat version** and test JSP rendering end-to-end; never merely add the Jasper dependency and assume JARs render JSPs.

If legacy JSP/JSTL is heavily required, evaluate:

- Executable WAR with supported structure/resources.
- External Tomcat WAR as before.
- Incrementally migrating views to supported template engines/static UIs.

### 12.2. Servlet/JSP Namespace Compatibility

Tomcat 9 belongs to `javax.servlet.*`, while Tomcat 10+ uses `jakarta.servlet.*`. Switching from standalone to embedded **does not** automatically rewrite legacy WAR bytecode; Servlet/JSP dependencies and namespaces must align with the Tomcat version.

JSTL/tag libraries also span distinct Java EE/Jakarta EE generations. Mismatches produce `ClassNotFoundException`, TLD/taglib resolution errors, or runtime JSP compilation failures—not necessarily a missing Context attribute.

### 12.3. Static Assets in Executable JARs

Do not rely on absolute filesystem paths to `webapps/ROOT`. Static resources should be packaged and served via supported framework/classpath/resource locations. For external storage, configure dedicated volume mounts, path access, and security to prevent directory traversal or exposing user uploads publicly.

## 13. Tomcat Manager, Host Manager, and autoDeploy

Standalone Tomcat can run administrative webapps like Manager/Host Manager, typically governed by users/roles and access controls. A standard embedded Tomcat app **includes no Manager** and **no Host `autoDeploy`**.

### 13.1. Do Not Drop a WAR into a Folder Expecting Deployment

With a Spring Boot JAR:

~~~text
copy newapp.war to /opt/app/webapps/
~~~

does not cause embedded Tomcat to scan, create a Context, and deploy a new WAR. The normal flow is:

~~~text
Build application artifact
 -> publish versioned image/JAR
 -> deploy new application process
 -> pass readiness checks
 -> shift traffic/drain old instance
 -> retire old process
~~~

Supporting dynamic deployment inside an embedded runtime requires building and verifying custom deployment APIs, isolation, lifecycles, classloaders, security, and management. Most microservices have no need for this.

### 13.2. `tomcat-users.xml` Is Not Carried Over

A Tomcat installation's `tomcat-users.xml` configures container users/roles in that model. It **does not configure Spring Security login users** nor magically expose a Manager endpoint inside an executable JAR.

For deployment management, use CI/CD, platform APIs, and RBAC. For application endpoint auth, use a proper security framework/identity provider rather than embedding Tomcat Manager as a shortcut.

### 13.3. Operational Management via Health/Metrics, Not Manager

Spring Boot Actuator (when added and configured) exposes health, readiness, metrics, info, or other endpoints. **Actuator is not Tomcat Manager**; it lacks WAR deploy/undeploy capabilities and has a different security surface.

Expose only necessary endpoints; public health should reveal minimal status, while detailed metrics/management endpoints require authentication, authorization, network restrictions, and auditing.

## 14. Logging: No Automatic `catalina.out` or Legacy JULI Policy

In standalone Tomcat, logs normally live under `$CATALINA_BASE/logs`, container JULI uses `conf/logging.properties`, and startup scripts may redirect stdout/stderr into `catalina.out`. With executable JARs:

- `java -jar` sends stdout/stderr to the service manager/container runtime; it **does not create `catalina.out` by default**.
- Applications typically use SLF4J/Logback/Log4j or framework logging rather than the host's JULI config.
- Embedded Tomcat still emits internal logs, though routing/bridging and logger levels depend on actual classpath/integration.
- Tomcat access logs may be **disabled by default**; a missing access log file does not prove requests failed to reach Tomcat.
- Logging policies at the proxy, application, Servlet container, and APM remain independent layers.

### 14.1. Spring Boot Example Enabling Tomcat Access Logs

~~~yaml
server:
  tomcat:
    accesslog:
      enabled: true
      directory: logs
      pattern: '%t %m %s %D'
~~~

This example records only timestamp, method, status, and duration. It **intentionally omits** `%r`/`%q`, `Authorization`, `Cookie`, and raw request bodies. Pattern syntax and `%D` units belong to Tomcat, while Spring Boot applies the property to the Valve; verify exact version behavior and output.

Relative `directory: logs` may resolve relative to the **embedded server's base directory**, working directory, or framework version behavior—not necessarily `/opt/tomcat/logs` or `CATALINA_BASE/logs`. In containers, manage volumes/rotation/retention when writing files; a common pattern is **structured logs to stdout**, adding access logs separately only if required by policy.

### 14.2. Do Not Edit Only the Old Config File

If standalone Tomcat is stopped, editing:

~~~text
/opt/apache-tomcat/conf/logging.properties
~~~

will not adjust logger levels inside the `java -jar` process. Inspect Spring Boot logging properties (e.g., `logging.level.*`), the logging backend, and any JULI bridge/handler. Avoid duplicate appenders that log a single exception multiple times.

### 14.3. Java Stack Traces and Sensitive Data

Never turn on broad debug/trace logging just to hunt down config issues; SQL parameters, cookies, OAuth headers, request paths, and DB URLs can be logged. In embedded apps, redaction must cover **the application and every logging hop**: Tomcat, reverse proxy, framework, telemetry agents, and central logging.

## 15. HTTPS/TLS and HTTP/2: Features Remain, Declarations Move

Embedded Tomcat can listen on HTTPS, configure certificates/keystores/PEM/`SSLHostConfig` via API or framework support, and speak HTTP/2 given compatible JDK/Tomcat/Connector setups. However, `<Connector SSLEnabled="true">` inside an external `server.xml` **does not load into an executable JAR**.

### 15.1. Illustrative Spring Boot TLS

~~~yaml
server:
  port: 8443
  ssl:
    enabled: true
    key-store: file:/run/secrets/tomcat-server.p12
    key-store-password: LAB_ONLY_REPLACE_WITH_SECRET
    key-store-type: PKCS12
  http2:
    enabled: true
~~~

**Illustrative configuration only; never put passwords in source repositories.** Valid certificates/keys, file mounts/permissions, exact property names for your Spring Boot version, and JDK/Connector support are required. On Spring Boot releases supporting SSL Bundles, bundles can replace raw keystore property pairs per version docs.

### 15.2. TLS Termination at Ingress

A common deployment topology:

~~~mermaid
flowchart LR
    B[Browser HTTPS] --> I[Ingress / Reverse proxy TLS]
    I -->|HTTP private network| E[Embedded Tomcat port 8080]
    E --> A[Servlet / MVC]
~~~

In this architecture, the public hostname's TLS certificate belongs to ingress, not embedded Tomcat `server.ssl.*`. If policy requires encrypting the ingress→Tomcat hop, use TLS/mTLS on that hop; never assume private networks are inherently safe.

### 15.3. Proxy Headers and Scheme

After TLS termination, the app may see requests arriving at Tomcat as `http` on port 8080 while users visit `https://service.example.test`. If the app generates redirects/cookies from the wrong scheme, issues arise:

- Infinite http-to-https redirect loops.
- Absolute URLs with wrong host/port.
- Broken OAuth callback/redirect URIs.
- Session cookies missing the `Secure` attribute.
- Mixed content or broken URL metadata.

Spring Boot offers forwarded header options such as:

~~~yaml
server:
  forward-headers-strategy: native
~~~

`native`/`framework` strategies and Tomcat `RemoteIpValve` integration must be verified against framework version and proxy topology. **Never trust arbitrary `X-Forwarded-*` headers sent directly by clients**: ingress must strip/overwrite untrusted headers and enforce strict trust boundaries.

### 15.4. Do Not Copy Legacy AJP Connectors

Standalone Tomcat deployments sometimes used AJP between Apache HTTP Server and Tomcat. Embedded setups **do not automatically enable an AJP Connector** just because the legacy install had one. If AJP is genuinely needed in the new setup, evaluate security, secrets, network exposure, and supported connector APIs; for most systems, an HTTP(S) reverse proxy is simpler.

**Never expose a public AJP listener** as a compatibility shortcut.

## 16. Sessions, Persistence, and Replication

Embedded Tomcat still has `HttpSession` and session cookies, yet `<Manager>`/`<Cluster>` elements in standalone `context.xml` or `server.xml` **have no automatic effect**.

### 16.1. Spring Boot Session Basics

For example:

~~~yaml
server:
  servlet:
    session:
      timeout: 30m
      cookie:
        http-only: true
        secure: true
~~~

Notes:

- `secure: true` fits sites served via HTTPS to clients when proxy headers/trust are properly configured; test actual cookie behavior.
- Session timeouts may undergo rounding/bounds depending on the Servlet container/framework version.
- The configuration above **does not create a distributed session store**.
- `SameSite`, cookie path/domain, and session fixation/rotation must be checked against framework and browser policies.

### 16.2. Do Not Rely on Legacy Manager Files for Session Persistence

Standalone Tomcat may have configured `PersistentManager`/`StandardManager` or cluster components. With executable JARs, restarting a process drops **in-memory sessions** unless persistence/replication is explicitly configured.

Across multiple replicas:

| Strategy | Pros | Risks |
|---|---|---|
| Local sessions + sticky routing | Simple, fewer external dependencies | Node loss can lose sessions |
| Tomcat session replication | Shares sessions via container capabilities | Complexity, serialization, cluster config/version coupling |
| External session store | Decouples state from JVM, supports failover | Network/dependency capacity and session serialization |
| Stateless token-based design | Scales easily when architecturally suitable | Revocation, token lifetimes, security trade-offs |

Spring Session is an option in some Spring apps, yet **does not appear automatically** just by using Spring Boot; it requires dependencies/configuration and testing of TTL, security, and failure modes. Never assume Tomcat cluster replication is enabled in embedded mode.

### 16.3. Rolling Deployments and Graceful Draining

In standalone mode, you might deploy/redeploy one Context inside a JVM without stopping all of Tomcat depending on config. With a single-Context executable JAR service, updates usually mean **replacing the entire process**. That affects:

- In-flight HTTP requests and long-lived WebSocket connections.
- Local session state.
- In-JVM database pools and background jobs.
- Startup warm-up (JIT, caches, classloading).
- Time to pass readiness before taking traffic.

Design rollouts cleanly: mark the old instance draining, let in-flight requests finish within a bound, boot the new instance, pass readiness, shift traffic, then stop the old process. Spring Boot graceful shutdown (when supported) is only one piece; **load balancers and orchestrators must cooperate too**.

## 17. Process Lifecycle, Shutdown, and Filesystem

### 17.1. From `catalina.sh` to App Process

Standalone:

~~~bash
$CATALINA_BASE/bin/catalina.sh start
$CATALINA_BASE/bin/catalina.sh stop
~~~

Embedded Spring Boot:

~~~bash
java -jar orders.jar
~~~

The first commands belong to Tomcat's installation/service scripts. The second starts the Java application, with the framework booting Tomcat inside that process. An installation's `catalina.sh` does not control the JAR process unless operations wraps it explicitly.

### 17.2. Graceful Shutdown via Spring Boot

Supported Spring Boot versions may configure:

~~~yaml
server:
  shutdown: graceful
spring:
  lifecycle:
    timeout-per-shutdown-phase: 30s
~~~

Verify defaults/support on your **exact Spring Boot version**. Graceful shutdown can stop new request intake and wait for in-flight requests within a bound, yet does not automatically guarantee:

- The proxy stopped routing traffic to the node.
- WebSocket clients reconnected cleanly.
- Background jobs on non-framework Executors cleaned up.
- Unfinished DB transactions rolled back properly.
- Termination signals and container grace periods are long enough.

In Docker/Kubernetes/systemd, coordinate `SIGTERM`, PID 1/signal forwarding, readiness, and termination deadlines.

### 17.3. No Automatic Standalone-Style Shutdown Port

`<Server port="8005" shutdown="SHUTDOWN">` is a standalone lifecycle configuration, not a listener automatically opened by every embedded runtime. Executable JARs normally let the **process/service manager** orchestrate start/stop instead of opening an unprotected shutdown socket.

### 17.4. Temporary Directory and `docBase`

Embedded Tomcat may need temp space for uploads, sessions, JSP, work files, or container internals:

~~~text
java.io.tmpdir
servlet multipart temporary storage
Tomcat embedded base/workdir
application writable volumes
~~~

Never assume legacy `CATALINA_BASE/work` exists or is mounted in a container. With read-only filesystems, identify exact writable paths needed and provision temporary volumes/size caps.

### 17.5. Every Replica Is an Independent Process

When scaling from 1 to 5 embedded JAR instances, each has its own JVM heap, process threads, app caches, connection pools, and usually ephemeral local filesystem. These are **not** 5 Contexts sharing one Tomcat Server. Calculate DB connection budgets and memory/CPU across total replicas.

## 18. Monitoring, JMX, and Runtime Information

In standalone Tomcat, operators may be used to Manager/JMX/MBeans for inspecting Connector threads, sessions, and deployed contexts. Embedded Tomcat can still expose JMX MBeans, JVM metrics, and server instrumentation **when enabled and registered by runtime/flags/framework**, yet **never assume identical names or admin endpoints**.

### 18.1. Useful Metrics to Watch

| Category | Examples | Notes |
|---|---|---|
| HTTP | RPS, 4xx/5xx, p95/p99 latency, in-flight | Separate ingress metrics from Tomcat metrics |
| Connector | Busy/current threads, connection counts, queued work if available | MBean names vary by protocol/version |
| JVM | Heap, GC pauses, process CPU, RSS, thread counts | Container limits form an external boundary |
| Sessions | Active session count, timeout/expiry rates if exposed | Never export raw session IDs |
| Dependencies | JDBC pool active/idle/wait, DB/query latency | No default Tomcat JNDI pool |
| Lifecycle | Startup readiness, graceful shutdown, deployed version | Version tracks artifact, not `webapps` folder |

### 18.2. Management Ports

Spring Boot Actuator can be placed on a dedicated port/path where supported; **it is not automatically secure** simply because it runs embedded. Enforce clear security policies on metrics, heapdumps, env, loggers, and diagnostic endpoints; `env` and heap dumps in particular can expose secrets/data.

Remote JMX also needs authentication/TLS, network boundaries, and auditing. Never enable public remote JMX to compensate for lacking Tomcat Manager.

### 18.3. What to Check When Metrics Are Missing

- Are Spring Boot Actuator/Micrometer/JMX exporter dependencies and configs present?
- Does `TomcatServletWebServerFactory` actually run Tomcat?
- Are MBeans registered by this embedded server version/flags?
- Do legacy Tomcat Manager metrics have framework/Prometheus equivalents or need custom instrumentation?
- Are metrics endpoints blocked by management security/network rules?

A missing metric does not prove the Connector is absent; inspect instrumentation.

## 19. Externalized Configuration: `application.yml` Does Not Replace Every XML File

Spring Boot provides externalized configuration across properties/YAML, environment, system properties, CLI arguments, and other sources. Distinguish **values the application reads** from **files the container parses automatically**.

### 19.1. Example: Same Artifact Across Environments

Inside the artifact (harmless defaults only):

~~~yaml
server:
  port: 8080
  servlet:
    context-path: /orders
  tomcat:
    threads:
      max: 200
~~~

Deployments can override via environment:

~~~text
SERVER_PORT=9090
SERVER_TOMCAT_THREADS_MAX=160
~~~

This illustrates common Spring Boot relaxed binding; verify binding and property precedence on your running version. Never invent environment variable names by guesswork without checking that the framework actually maps them.

### 19.2. Never Hardcode Credentials

Never write:

~~~yaml
spring:
  datasource:
    password: production-password-here
~~~

in a source repository. Use approved secret provisioning: container secret mounts, external configs, secret managers, and key rotation. Note that secrets in **environment variables** can still leak via diagnostic endpoints, process inspection, or dumps depending on permissions; moving from XML to env does not make secrets automatically immune.

### 19.3. Precedence and Initialization Order

When the same property appears in `application.yml`, environment, and CLI, Spring Boot resolves precedence by source/version. However, a Java customizer hardcoding a property can alter the final result depending on **customizer ordering and lifecycle**.

To keep configuration reviewable:

1. Define clear property keys and owners.
2. Use typed `@ConfigurationProperties` for custom parameters.
3. Provide harmless defaults and require/validate secrets and ports.
4. Avoid duplicate customizers mutating the same property unexpectedly.
5. Verify runtime values safely; never expose credentials via Actuator `env`.

### 19.4. Not All Configuration Is Hot-Reloadable

Editing `application.yml` on disk does not cause a Connector to rebind a different port/TLS config **without restarting the process**. Socket, thread pool, certificate, Context, and classloader settings generally require partial or full restarts; frameworks may offer refresh scopes for selected properties, not everything. Define explicit restart/rollout requirements.

## 20. Different Security Boundaries in Embedded Mode

### 20.1. Omitting Manager Reduces Certain Attack Surfaces

A single-service executable JAR usually omits Manager/Host Manager webapps and `autoDeploy` by default. That reduces attack surface, **yet does not make embedded automatically safer in every scenario**.

Applications still require:

- Patching Tomcat/JDK/Spring and dependencies.
- TLS, proxy trust, and `Host` header validation.
- Session cookie flags, CSRF, authn/authz, and input validation.
- Request body/header limits and connector timeouts.
- Secure logging without `Authorization`/cookies/PII.
- Secrets management, least privilege, and filesystem/container permissions.
- Health/metrics exposure policies and rate limiting.

### 20.2. Tomcat CVEs Follow Embedded Dependencies

If a CVE affects the embedded Tomcat version, patching `/opt/tomcat` on the host (or updating a standalone container image elsewhere) **does not patch** the running JAR. Inspect the **artifact's SBOM/dependency tree**, Spring Boot BOM, JDK runtime base image, and exact embedded Tomcat version.

Do not force `tomcat-embed-core` onto a brand-new release while ignoring compatibility with `tomcat-embed-websocket`, Jasper, and the framework; upgrade tested, aligned dependency sets.

### 20.3. File Permissions and Read-Only Filesystems

An embedded JAR can run non-root on a minimal image with a read-only filesystem, provided you verify temp directories, multipart uploads, keystores, access log destinations, JFR/heap dumps, and truststore paths. **Never mount the old Tomcat config folder into the container hoping XML files are read**—that is both ineffective and risks exposing secrets.

## 21. Executable JAR, Executable WAR, and External-Tomcat WAR

"Embedded" is often mentioned alongside "executable JAR", yet **artifact format and launch mode are two distinct dimensions**. Some Spring Boot projects build an **executable WAR** that can both run via `java -jar` and deploy onto external Tomcat when compatibility requirements are met.

### 21.1. Three Scenarios

| Artifact / launch | Where does Tomcat come from? | Who reads `server.xml`/`context.xml`? |
|---|---|---|
| Spring Boot executable JAR: `java -jar orders.jar` | Embedded dependencies inside/with artifact | Does not read external standalone XML; Boot/programmatic config |
| Spring Boot executable WAR: `java -jar orders.war` | Embedded server dependencies matching executable WAR layout | Embedded server config; no automatic external `server.xml` |
| WAR deployed to external Tomcat | External Tomcat runtime operated outside the artifact | External Tomcat bootstrap/Host/Context deployment |

With an executable WAR, libraries may split across `WEB-INF/lib` and `WEB-INF/lib-provided` per plugin/framework rules. Server libraries used for standalone execution must not clash with container classes when deployed externally. **Do not blindly copy external Tomcat dependencies into `WEB-INF/lib`** expecting both modes to work.

### 21.2. SpringBootServletInitializer

A Spring Boot application targeting WAR deployment on external Tomcat typically includes:

~~~java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.builder.SpringApplicationBuilder;
import org.springframework.boot.web.servlet.support.SpringBootServletInitializer;

@SpringBootApplication
public class OrdersApplication extends SpringBootServletInitializer {

    @Override
    protected SpringApplicationBuilder configure(
            SpringApplicationBuilder builder) {
        return builder.sources(OrdersApplication.class);
    }

    public static void main(String[] args) {
        SpringApplication.run(OrdersApplication.class, args);
    }
}
~~~

This example targets Spring Boot generations supporting Jakarta Servlet. The build must configure `war` packaging and server dependencies per the Spring Boot Maven/Gradle plugin guide—not just rename `.jar` to `.war`. For external Tomcat, verify Servlet API compatibility:

- Tomcat 9: Java EE / `javax.servlet` generation.
- Tomcat 10.1+: Jakarta Servlet generation with `jakarta.servlet`.
- Tomcat 11: newer Servlet/Jakarta generation requiring matching JDK/framework support.

Never assume a `javax.servlet` WAR runs on Tomcat 10/11 merely by changing packaging, or that a newer framework WAR runs on Tomcat 9.

### 21.3. Same WAR, Different Runtime Configurations

When the same executable WAR can both run via `java -jar` and deploy onto external Tomcat:

- In **embedded mode**, the framework builds Tomcat and honors `server.port` and customizers.
- In **external WAR mode**, standalone Tomcat already owns the Connector/Host/Server; properties targeting only the embedded server **cannot overwrite** the running JVM's external `server.xml`.
- The app can still read `spring.datasource.*`, `logging.level.*`, and business properties in both modes, though classloader/JNDI/security contexts differ.

Some properties apply at the application layer in both modes; others apply only when Boot creates the server. **Distinguish config sources by who owns the component**, rather than expecting every `application.yml` key to control external Tomcat.

### 21.4. Startup Command Does Not Prove Runtime Mode

An executable WAR launched via `java -jar` has a `.war` extension yet runs an **embedded runtime**. Conversely, copying a WAR into external Tomcat runs it inside the **external servlet container**, owned by standalone Tomcat. Verify via process command line, startup logs, listening sockets, deployment routes, and dependency packaging.

## 22. Migrating a Standalone Configuration: Replacement Map

Suppose the legacy system has:

~~~text
CATALINA_BASE/conf/server.xml
  Connector 8080, maxThreads 250, HTTPS Connector 8443
  RemoteIpValve
  AccessLogValve

CATALINA_BASE/conf/Catalina/localhost/orders.xml
  Context /orders
  Resource jdbc/OrdersDB

CATALINA_BASE/conf/logging.properties
CATALINA_BASE/lib/postgresql-driver.jar
CATALINA_BASE/webapps/orders.war
CATALINA_BASE/webapps/manager
~~~

Before moving to an executable JAR, map **whether each capability is still needed** and where it will live:

| Legacy config | True purpose | Suggested new design | Verification check |
|---|---|---|---|
| Connector `port=8080` | HTTP listener | `server.port` or Connector API | Actual bound port/listening socket |
| `maxThreads=250` | Worker cap | `server.tomcat.threads.max` or Executor config | JMX/throughput/queues under load |
| TLS keystore 8443 | HTTPS | `server.ssl.*`/SSL bundle or ingress TLS | HTTPS handshake/certificate/ALPN |
| `RemoteIpValve` | Recover client scheme/IP behind proxy | Forwarded headers strategy + trusted proxies | Redirect scheme, client IP provenance |
| `AccessLogValve` | HTTP access audit | `server.tomcat.accesslog.*` or structured logs | Real entries, no leaked tokens |
| `Context path=/orders` | URL prefix | `server.servlet.context-path`/Context customizer | HTTP routes + proxy rewrites |
| `jdbc/OrdersDB` | JDBC pool | Spring-managed `DataSource` or explicit JNDI | Working connections, transactions, metrics |
| `logging.properties` | Container log levels | Spring logging/JULI bridge if needed | Logger levels and output sinks |
| Driver in `lib` | JDBC implementation | Build dependency and matching classpath | Driver loads, connection opens |
| `webapps/orders.war` | Versioned deployment | Versioned JAR/container image | Artifact checksum/version, rollout |
| Manager | Deploy/start/stop/metrics | CI/CD, orchestration, health/Actuator | Access controls, deploy + rollback |
| Session Manager/Cluster | Session storage/failover | External session store/explicit cluster | Node restart/failover tests |
| Shutdown port | Server lifecycle | `SIGTERM`/process manager/graceful shutdown | Draining/in-flight requests |

### 22.1. Favor Simplicity Over Rebuilding All of `server.xml`

A system migrating to "one microservice = one JVM" rarely needs an Engine with multiple Hosts/Contexts, wide-open remote JMX, Tomcat Manager, or host `autoDeploy`. Do not recreate those components solely because they existed in the old install. Reducing unnecessary config shrinks failure surfaces and improves reproducible deployments.

### 22.2. What If Multiple Virtual Hosts Are Still Needed?

Tomcat provides Engine/Host/Context APIs for virtual hosting. However, default Spring Boot apps are designed around one primary servlet web application. If business needs require multiple Hosts/Contexts or dynamic WAR deployment inside one process, evaluate:

- Embedding Tomcat directly and managing multiple Contexts explicitly.
- Keeping external Tomcat where it fits better.
- Splitting into separate services and letting ingress route hostnames.

Never expect `server.servlet.context-path` to replicate independent virtual hosts like a complex `Engine` in `server.xml`.

## 23. Verifying Effective Configuration

Writing a property is **a configuration action**, not proof the runtime applied it. Systematic verification runs from artifact → startup → runtime behavior → monitoring.

### 23.1. Checking Startup

In staging:

~~~bash
java -jar orders.jar --server.port=9090
~~~

Depending on Spring Boot version/config, startup logs usually report the embedded server port and context path. Never rely solely on a log line; verify the real listening socket on the host/container.

On Linux with permissions:

~~~bash
# Find listener for chosen port
ss -ltn

# Send request inside same network namespace if listening on loopback
curl --silent --show-error --include \
  http://127.0.0.1:9090/orders/actuator/health
~~~

`/orders/actuator/health` exists only if Actuator is included, context/management paths match, and security allows it. Without Actuator, query a registered lab endpoint like `/orders/hello`; **do not assume HTTP 404 means the server failed to start** when calling the wrong route.

### 23.2. Verifying Context Path via Real Requests

Send:

~~~bash
curl -i http://127.0.0.1:9090/orders/hello
curl -i http://127.0.0.1:9090/hello
~~~

With Context `/orders` and servlet/Controller route `/hello`, the first URL is the expected route without proxy rewriting; the second normally returns 404.

### 23.3. Verifying Which Tomcat Version Is Actually Embedded

Inspect startup logs, actuator info, or safely exposed internal metadata. In internal diagnostic code, you can check:

~~~java
String serverInfo = org.apache.catalina.util.ServerInfo.getServerInfo();
~~~

Use this internally only; never expose detailed server versions in public HTTP error pages. Verify the `tomcat-embed-core` version via your project's build dependency tree/SBOM—**never** infer it from a standalone Tomcat installed on the host.

### 23.4. Verifying Thread and Connector Settings

When setting `server.tomcat.threads.max`, inspect the effective pool via JMX/metrics if exposed in your version, comparing against real thread counts under controlled load. A shared/custom Executor can behave differently than expected; never trust a property file by inspection alone.

### 23.5. Verifying Log Destinations

Trigger a lab request and trace where records land:

- Service stdout/stderr.
- Configured application log files.
- Tomcat access log files if enabled.
- Reverse proxy access logs.
- Central log store/APM.

Specifically confirm no request URLs containing tokens, `Authorization` headers, or cookies are logged verbatim; **never use real credentials during tests**.

### 23.6. Verifying JNDI by Behavior, Not Startup 200

An application may start without opening any DB connections yet (lazy initialization). If using JNDI:

1. Look up the exact `java:comp/env/jdbc/...`.
2. Confirm the returned object implements `javax.sql.DataSource`.
3. Borrow a test connection with a bounded timeout.
4. Verify DB/schema permissions, TLS, and resource closing behavior.

Keep the check bounded; never hold long connections/transactions in production.

## 24. Troubleshooting "Edited Config Yet Nothing Changed"

| Symptom | Common cause | Verification |
|---|---|---|
| Edited `conf/server.xml` yet port unchanged | Executable JAR does not read standalone `server.xml` | Process startup, `server.port`, Connector customizer |
| Edited `setenv.sh` yet JVM heap unchanged | `java -jar` does not run via `catalina.sh` | `jcmd VM.flags`, launcher/service manifest |
| Copied JAR into `webapps` without deploying | Standalone `autoDeploy` handles WARs/contexts, not arbitrary JARs | Packaging, deployment mechanism |
| Copied WAR next to JAR without deploying | Embedded server does not scan `webapps` by default | Explicit Context deployment or CI/CD rollout |
| Added `web.xml` yet mappings don't run | Boot/embedded startup skips expected WAR descriptor scan | Explicit servlet registration and packaging |
| `java:comp/env/jdbc/OrdersDB` not bound | Embedded naming/resources unconfigured | Enable naming, `ContextResource`, classloaders |
| `No suitable driver` | Driver missing from effective classpath | Dependency tree, fat JAR layout, JNDI factory classloader |
| Static assets 404 | Resources outside classpath/`docBase` served by framework | Artifact contents, MVC static paths |
| JSP fails to render | Executable JAR packaging/Jasper/TLD support mismatch | Use proper WAR packaging or external server |
| `Manager` returns 404 | No default Manager webapp | Do not expect Manager to exist |
| `catalina.out` missing | JAR process writes stdout/stderr elsewhere | Service/container logs, logging configuration |
| Old Tomcat `logging.properties` has no effect | Different framework log backend/JULI bridge | Runtime loggers, app properties |
| Wrong TLS certificate | TLS actually terminates at ingress or `server.ssl` misconfigured | Check handshake per hop |
| Redirects switch to `http://` | Wrong forwarded headers/trust/proxy scheme | Proxy normalization, Boot strategy |
| HTTP/2 not negotiated | Connector/JDK/TLS/ALPN unconfigured/unsupported | `curl -v --http2` if client supports it; inspect negotiated protocol |
| Sessions lost on restart | Unpersisted local in-memory sessions | Session design/failover test |
| `server.tomcat.*` has no effect | Different Boot version, non-Tomcat server, or customizer override | Check actual server/dependency and property names |
| Port bind fails | Two processes share IP/port | OS listener/process mapping |
| Permission denied in temp | Embedded workdir/container filesystem read-only | `java.io.tmpdir`, workdir mounts/permissions |
| JVM `OOMKilled` despite `Xmx` below limit | Non-heap/direct/thread memory lacks headroom | RSS/cgroup metrics, NMT if enabled |
| Health 200 while DB broken | Health endpoint skips DB checks, pool lazy-init | Bounded DB readiness/integration test |
| Duplicate access logs | Multiple Valves/appenders or proxy + app logging | Log config tree and correlation ID |

### 24.1. Errors from Differing Property Names Across Versions

An older blog post may use `server.tomcat.max-threads`, while a newer Spring Boot generation uses `server.tomcat.threads.max`. Unknown properties may be silently ignored or logged as warnings depending on the binder, leaving the server on defaults unnoticed.

Solution: check **configuration metadata or reference docs for your exact Spring Boot version**, and write an integration test or metric assertion for critical limits. Never assume "similar names" remain compatible.

### 24.2. Errors from "Seeing Tomcat and Assuming the Same Runtime"

A host may run simultaneously:

~~~text
Process A: /opt/tomcat/bin/catalina.sh (standalone, port 8081)
Process B: java -jar orders.jar      (embedded, port 8080)
~~~

Editing `Process A` does not affect `Process B`. Always confirm **PID, port, process command, image/version, listening socket, and deployment target** before editing files.

### 24.3. Errors from Proxy Rewrites

Public URL `https://api.example.test/orders/hello` might be rewritten by ingress to `http://orders-svc:8080/hello` while the embedded Context remains `/orders`. If both proxy and embedded app add or strip prefixes inconsistently, 404s or redirect loops result. Diagram every hop and compare **direct embedded** vs. **via ingress**.

## 25. Staging/Lab Hands-On Exercises

### Exercise 1 — Prove External `server.xml` Has No Automatic Effect

1. Start a Spring Boot executable JAR in staging with `server.port=9090`.
2. Create a test `server.xml` **outside the JAR's bootstrap path** specifying port 8181; never touch production configs.
3. Observe the JAR continues listening on 9090.
4. Change `SERVER_PORT=9091` via deployment environment if your version supports property binding; restart and confirm the listener moves.

**Expected conclusion:** the embedded process reflects config sources read by the framework, not arbitrary standalone Tomcat XML files.

### Exercise 2 — Pure Java API Without Framework

Use the `Tomcat.addContext` example from section 7 to register `/hello`. Compare against `Tomcat.addWebapp` in a lab with a simple WAR and observe differences in descriptor/annotation discovery. Record initialization order of Context, Servlet, and Connector; never infer `addWebapp` behavior from `addContext`.

### Exercise 3 — JNDI vs. Spring-Managed DataSource

Configure two separate setups in staging:

1. Spring-managed datasource via `spring.datasource.*` with repository using injected `DataSource`.
2. Legacy JNDI resource explicitly enabled and registered in embedded Tomcat.

Do not run both pools together unless deliberately testing that combination. Compare where the driver loads, who owns the pool lifecycle, secret sources, and how connection metrics are observed.

### Exercise 4 — JSP Packaging

With a legacy JSP sample containing no real data, test framework-supported packaging modes (executable JAR, executable WAR, external WAR). Record render success/errors, Jasper dependencies, JSTL/TLD loading, and `docBase`. Never infer that a JSP working on external Tomcat must work inside an executable JAR.

### Exercise 5 — TLS Termination and Forwarded Headers

In staging behind ingress:

1. Call the public HTTPS endpoint from a client.
2. Check whether the embedded Connector uses HTTP or HTTPS on the backend hop.
3. Inspect redirect URLs, secure cookies, and `X-Forwarded-Proto`/`Forwarded` from trusted ingress.
4. Send a forged forwarded header from the client and confirm ingress strips/blocks client spoofing of scheme/IP.

Never trust all proxies or accept arbitrary Internet forwarded headers just to "fix redirects".

### Exercise 6 — Session Failover

Create dummy session state on node A across two instances, then shift routing to node B. Compare sticky-local sessions against an external session store or stateless design; verify whether state survives node restarts. Never use real user session cookies.

### Exercise 7 — Logging and Effective Base Directory

Enable access logs via Spring Boot config, send a synthetic request, and locate the actual output file/stdout. Check log rotation, permissions, and ensure `Authorization`/cookies/canary query parameters are not logged. Determine how relative directories resolve in the current runtime rather than guessing from another Tomcat's `CATALINA_BASE`.

### Exercise 8 — Graceful Restart and In-Flight Requests

Create a bounded, side-effect-free lab endpoint with a brief delay. Send light traffic across two replicas, drain one replica, send `SIGTERM` via service manager, and observe which requests complete/fail. Verify readiness, termination timeouts, client retries, and session state. Never run load stress tests against production.

### Exercise 9 — Comparing Operational Capabilities

Tabulate features of a current external Tomcat vs. equivalent embedded setup: dynamic WAR deployment, Manager, JSP, multiple Hosts, JNDI, TLS, logs, JMX, sessions. Label each item: "keep", "no longer needed", "framework property", "programmatic integration", or "retain external Tomcat".

### Exercise 10 — Testing an Embedded Tomcat Patch

In staging, bump the dependency version within allowed BOM/framework support, rebuild the artifact, inspect SBOM/version, and run smoke tests: Servlet/Jakarta API, WebSocket, TLS, Context path, database, JSP if present, and graceful shutdown. Verify **the Tomcat version inside the artifact** changed—not merely a standalone Tomcat installed on the host.

## 26. When Should You Keep External Tomcat Instead of Embedding?

**No single choice fits every organization.** Embedded Tomcat works well when each app owns its process and deployment artifact, whereas external Tomcat remains sensible when architectures rely on container-level features or centralized platform operations.

| Criterion | Embedded Tomcat often favored | Standalone/external Tomcat often favored |
|---|---|---|
| Deployment unit | One app + server in one artifact/process | Multiple WARs inside a separately operated container |
| Version management | Tomcat follows app build dependencies | Tomcat runtime can be patched independently of WARs (with compatibility tests) |
| Config ownership | App team owns server config per release | Platform team controls central server config |
| Dynamic WAR deployment | Off by default, needs custom management | Host/Manager deployment model when enabled and secured |
| Multiple Contexts/Hosts | Needs programmatic setup, or split services | Traditional support for configuring multiple Contexts/Hosts |
| JNDI/cross-webapp resources | Needs explicit setup or switching to app-managed | Familiar naming resources/container-managed pools |
| Legacy JSP | Subject to executable packaging/Jasper support | Traditional WAR/JSP deployment where supported |
| JVM isolation | One service/JVM simplifies quotas and rollbacks | Multiple WARs share heap/CPU; one WAR bug can impact peers |
| Infrastructure patterns | Fits containers/Kubernetes/immutable images | Fits certain traditional app server environments |
| Operations | Process health, readiness, CI/CD, artifact rollout | Host, Manager, Tomcat service config, and WAR lifecycle |

### 26.1. Conditions Favoring External Tomcat

- Current applications depend heavily on JNDI, Realms, Catalina Valves, Host/Engine, multi-context, and dynamic deployment.
- The organization maintains strict separation between container admins and WAR lifecycles.
- Legacy JSP/TLD and classloader isolation assumptions resist executable JAR packaging.
- Existing infrastructure intentionally packs multiple WARs inside one JVM.
- Writing and testing programmatic Tomcat customizations costs more than any new deployment benefit.

### 26.2. Conditions Favoring Embedded Tomcat

- Single app/service deployed independently and scaled by replicas.
- CI/CD builds verifiable immutable artifacts and dependency graphs.
- Server configuration mainly involves ports, TLS, threads, sessions, logs, and proxy headers.
- No need for Tomcat Manager/`autoDeploy` or multiple virtual hosts in one JVM.
- Platform provides observability, secret management, and graceful rolling deployments.

### 26.3. Avoid Switching Merely Because "Embedded Is Newer"

Without clear business/operational benefits, forcing a complex JSP/Realm/JNDI system into embedded mode can yield brittle custom glue code that is hard to upgrade. Conversely, keeping a shared standalone Tomcat across many apps can block independent service releases. Base the decision on **architectural goals, migration effort, support matrices, and operational readiness**—not framework buzz.

## 27. Migration Runbook and Safe Rollout

### 27.1. Inventory Before Touching Code

Catalog everything in the current Tomcat install actually used by the app:

~~~text
Tomcat/version/JDK:
  connector protocols, ports, TLS keys/certificates
  context paths and virtual hosts
  realms, valves, filters and listeners
  external contexts and web.xml descriptors
  JNDI resources and JDBC drivers
  session persistence/cluster settings
  logging/JMX/monitoring
  JSP/JSTL/tag libraries/static resources
  file storage/temp dirs
  lifecycle/startup/rollback procedures
~~~

Never copy `server.xml` while overlooking `catalina.properties`, Host-specific Context descriptors, logging, keystores, and credentials. (Note: workers authoring documentation should not read files outside scope; this runbook guides teams executing migrations inside authorized environments.)

### 27.2. Choose Runtime and Artifact Format

Select one of three paths:

1. **Keep WAR + external Tomcat** if legacy config/compatibility demands it.
2. **Executable WAR** when needing both external WAR deployment and embedded execution per framework support.
3. **Executable JAR** when free of webapp `docBase`/WAR lifecycle and incompatible legacy features.

Select target JDK/Tomcat/Spring Boot versions as a **compatibility set**. Migrating from `javax.servlet` to `jakarta.servlet` is a separate API migration, never something to hide under "changing packaging".

### 27.3. Rewrite Configuration by Ownership

~~~mermaid
flowchart TD
    INV[Inventory standalone config] --> DEP{Is capability still needed?}
    DEP -->|No| DROP[Do not copy old setting]
    DEP -->|Yes| OWN{Who should own it?}
    OWN -->|JVM| JVM[JVM flags / runtime manifest]
    OWN -->|Connector / Tomcat| TOM[Boot property or supported Tomcat API]
    OWN -->|Application| APP[Spring/app config and components]
    OWN -->|Network/platform| INF[Ingress / secret store / orchestrator]
    JVM --> TEST[Verify effective behavior]
    TOM --> TEST
    APP --> TEST
    INF --> TEST
    TEST --> CAN[Canary rollout / rollback]
~~~

Each setting needs one **source of truth**, one owner, one acceptance test, and one rollback plan. Never invent a custom "embedded-server.xml" if the app has no code reading or applying it.

### 27.4. Testing Fragile Areas

| Area | Acceptance criteria |
|---|---|
| HTTP | Right port, Context path, URL mappings, 404/405 behavior |
| TLS/proxy | Redirect/cookie flags, Host/proto trust, HTTP/2 if needed |
| Database | `DataSource`/driver/factory, auth/TLS, pool limits |
| Application | Servlet/Filter/Listener lifecycle, transactions, and business routes |
| Static/JSP | Resources/Jasper/JSTL work in actual packaging |
| Session | TTL, fixation/rotation, node failover, and restart behavior |
| Logging | Access/app/JULI sinks, request IDs, no secret leakage |
| Monitoring | Health/readiness, metrics, trace/exporters, alerts |
| Shutdown | In-flight requests, graceful termination, background cleanup |
| Performance | CPU, heap/RSS, threads, connection pools, p95/p99 under equivalent load |
| Security | Dependency patching, no Manager exposure, secrets/permissions |

### 27.5. Canary and Rollback

1. Build an immutable artifact with version and SBOM.
2. Verify in staging with representative smoke/load tests.
3. Deploy one new embedded instance on a canary route taking a small traffic slice.
4. Measure status/latency, DB sessions, session state, logs, and TLS/proxy redirects.
5. Expand traffic gradually only when thresholds pass; avoid flipping 100% at once.
6. If issues arise, route back to the external WAR/prior version if **database schema/session protocols** remain compatible.
7. Document lessons learned and remove stale configs so two sources of truth never linger.

Rolling back an application does not automatically roll back database migrations, cache/session schemas, or secret rotations. This constraint applies to deployments generally, not only embedded Tomcat.

## 28. Common Misconceptions

**"Embedded Tomcat has no `server.xml`, so Connectors cannot be configured."** False. Connectors still expose APIs, though standalone XML files are not read automatically; Spring Boot provides properties/customizers.

**"Spring Boot is Tomcat."** False. Spring Boot is an application framework/runtime; Tomcat is one of the embedded servlet containers selected when matching dependencies exist.

**"Putting `server.xml` next to the JAR makes Tomcat load it."** Not by default; startup code/bootstrap would have to parse and apply it explicitly.

**"Having `CATALINA_BASE` means `conf/context.xml` behaves just like standalone."** Not guaranteed. Verify how the embedded runtime builds Host/Context and file loaders.

**"Changing `catalina.sh` or `setenv.sh` on the host changes `-Xmx` of `java -jar`."** False unless the process is actually launched via those scripts.

**"`server.tomcat.*` properties work on every web server."** False. They target Tomcat-managed embedded runtimes per version, not Jetty/Netty or external Tomcat.

**"`server.port` changes the port of an external WAR deployment."** No. External Tomcat's port is governed by its own container runtime/Connector.

**"Converting an executable JAR to WAR is just renaming the extension."** False. Packaging, classloader layout, and servlet initialization differ.

**"A WAR on external Tomcat and an executable WAR run via `java -jar` share the same `server.xml`."** No. The two launch modes have distinct server/bootstrap ownership.

**"Embedded Tomcat cannot do TLS or HTTP/2."** False. Both work when JDK, Tomcat, framework, and Connectors align, though declared differently.

**"Embedded Tomcat auto-creates a JNDI DataSource from `spring.datasource.jndi-name`."** False. A lookup name does not create the naming Resource.

**"Removing standalone `lib` makes JDBC drivers unusable."** False. Drivers sit inside app dependencies for app-managed pools; JNDI pools require checking classloader visibility.

**"All `javax` packages must become `jakarta`."** False. JDBC `javax.sql.DataSource` remains Java SE; the Servlet API changed namespaces.

**"A Boot executable JAR always runs JSP just like an external WAR."** No. Spring Boot executable JARs have packaging limitations for JSP; verify against your version.

**"Once you have `application.yml`, you never need Java code for any Tomcat feature."** False. Complex Valve/Realm/Context/Cluster/Executor configs may require APIs or a different architecture.

**"Raising `maxThreads` alone handles more load."** No. CPU, memory, JDBC pools, DB/network, and Executor topologies also constrain capacity.

**"No `catalina.out` means the embedded server isn't logging."** False. Logs go to stdout/stderr, framework appenders, and platform logging.

**"Without Manager, Tomcat cannot be monitored."** False. Use JMX, framework metrics, health endpoints, and proper instrumentation.

**"Actuator is Spring Boot's version of Tomcat Manager."** False. Actuator lacks WAR deploy/undeploy capabilities.

**"Sticky sessions prevent losing sessions when a node dies."** No. Local sessions are still lost without persistence/replication.

**"Editing `application.yml` hot-reloads all Socket/SSL settings."** Not guaranteed; many parameters apply only at startup/redeploy.

**"Patching standalone Tomcat on the host patches Tomcat embedded inside the JAR."** False. Rebuild and redeploy the artifact with updated dependencies and base images.

**"Embedded Tomcat is automatically more secure than external Tomcat."** No. Each model carries its own threat surface and operational duties; auth, TLS, logs, dependencies, and secrets still require hardening.

## 29. Production Checklist

- [ ] Identified exact runtime mode: external WAR, embedded Java API, Spring Boot executable JAR, or executable WAR.
- [ ] Inventoried all standalone `server.xml`/`context.xml`/Realm/Valve/JNDI/JSP/session configs currently in use.
- [ ] Migrated only needed settings and designated a single source of truth per parameter.
- [ ] Not assuming the executable JAR reads host `CATALINA_BASE/conf/server.xml`.
- [ ] Port, Context path, Connector protocol, and worker pool verified via runtime behavior.
- [ ] Customizers rely solely on public APIs compatible with Tomcat/framework versions.
- [ ] Servlet/Filter/Listener/annotation scanning and `web.xml` dependencies integrated and tested.
- [ ] If using JNDI, naming/resource factory/driver classloader enabled and verified.
- [ ] If using Spring-managed `DataSource`, confirmed no accidental duplicate container pool exists.
- [ ] JSP/JSTL, Jasper, and static assets tested under the actual packaging format.
- [ ] Removed unnecessary Manager/`autoDeploy` reliance; no unintended admin endpoint exposure.
- [ ] Logging designed for stdout/files/collectors rather than expecting `catalina.out`.
- [ ] Access logs/traces/exceptions redact tokens, cookies, and URL/query secrets.
- [ ] TLS certificate ownership clear (ingress vs. embedded Connector); hop TLS/mTLS matches policy.
- [ ] Forwarded headers trusted only from permitted proxies; redirect URLs and secure cookies verified.
- [ ] Session store/replication, TTL, and failover behavior explicitly defined.
- [ ] Graceful shutdown coordinated with ingress/load balancer and termination grace periods.
- [ ] Not relying on Tomcat shutdown ports or `catalina.sh` in `java -jar` deployments.
- [ ] Temporary workdirs, uploads, keystores, and log paths function on read-only/non-root containers.
- [ ] CPU/memory quotas, JVM `-Xmx`, GC, and DB pool budgets sized across actual replica counts.
- [ ] Spring Boot/embedded Tomcat versions tracked in SBOM per support and vulnerability policy.
- [ ] JDK/Tomcat/Servlet `javax`/`jakarta` compatibility confirmed.
- [ ] Management/Actuator/JMX endpoints restricted by auth and network controls.
- [ ] Config precedence and environment overrides verified, with zero hardcoded secrets.
- [ ] Startup/health/readiness checks and integration tests cover routes, JNDI, TLS, sessions, and logging.
- [ ] Canary rollout, p95/p99/5xx dashboards, representative load tests, and rollback plan ready.
- [ ] Not editing unrelated standalone Tomcat configs expecting to patch embedded processes.

## 30. Key Takeaways

**The primary limitation of embedded Tomcat is not a lack of features, but that it no longer automatically uses the configuration and deployment model of a standalone Tomcat installation.** `server.xml`, `context.xml`, `tomcat-users.xml`, `catalina.properties`, `webapps`, `lib`, and `catalina.sh` apply only if the bootstrap program explicitly reads or invokes them. In Spring Boot, configuration comes from application properties, environment variables, Java customizers, and the deployment platform; with direct Tomcat APIs, developers construct container objects themselves.

**Distinguish ownership of every capability.** Ports, threads, and TLS on the embedded Connector differ from ingress or external Tomcat ports/TLS. JNDI resources differ from Spring-managed `DataSource`s; local sessions differ from distributed sessions; Actuator differs from Tomcat Manager; an executable WAR run with `java -jar` differs from a WAR deployed on external Tomcat. Those distinctions dictate where settings belong, how to verify them, and how to roll back.

During migration, never drop legacy XML files next to a JAR hoping "Tomcat will pick them up". Inventory needed capabilities, map each setting to a **framework property, supported API, JVM flag, or platform component**, verify artifacts/versions/packaging, and validate via real requests, JMX/metrics, logs, and TLS/session tests. Release only after staging and canary runs confirm latency, security, and application lifecycles behave accurately.

## References

- [Apache Tomcat – Embedded Tomcat](https://tomcat.apache.org/tomcat-11.0-doc/api/org/apache/catalina/startup/Tomcat.html): Java API creating containers, Contexts, and Servlets.
- [Apache Tomcat – Configuration Reference](https://tomcat.apache.org/tomcat-11.0-doc/config/): Server, Service, Connector, Engine, Host, Context, Executor, Realm, and Valves in Tomcat's model.
- [Apache Tomcat – Context Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/context.html): Context resources, `docBase`, lifecycle, and deployment configuration.
- [Apache Tomcat – JNDI Resources HOW-TO](https://tomcat.apache.org/tomcat-11.0-doc/jndi-resources-howto.html): resource naming and `DataSource` in containers.
- [Apache Tomcat – Class Loader HOW-TO](https://tomcat.apache.org/tomcat-11.0-doc/class-loader-howto.html): Common vs. webapp classloaders, classpath boundaries.
- [Apache Tomcat – Servlet Specification Support](https://tomcat.apache.org/whichversion.html): Tomcat/Servlet/Jakarta EE/JDK compatibility matrix.
- [Spring Boot – Embedded Web Servers](https://docs.spring.io/spring-boot/reference/web/servlet.html#web.servlet.embedded-container): configuring, customizing, and running embedded servlet containers.
- [Spring Boot – Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): property sources, precedence, and environment variables.
- [Spring Boot – Traditional Deployment](https://docs.spring.io/spring-boot/reference/packaging/traditional-deployment.html): external WAR deployment and `SpringBootServletInitializer`.
- [Spring Boot – Executable Jar Format](https://docs.spring.io/spring-boot/specification/executable-jar/index.html): classloader/archive layout.
- [Spring Boot – Graceful Shutdown](https://docs.spring.io/spring-boot/reference/web/graceful-shutdown.html): shutdown lifecycle.
- [Spring Boot – Production-ready Features](https://docs.spring.io/spring-boot/reference/actuator/): health, metrics, management, and security considerations.
- [OWASP – Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): protecting credentials and secret provisioning.

**Version note:** Java examples use `jakarta.servlet.*` from the Tomcat 10.1/11 generation, whereas Tomcat 9 uses `javax.servlet.*`. Executable archive packaging, `server.tomcat.*` properties, SSL bundles, JVM/JDK requirements, JSP support, and customizer APIs depend on the **specific Spring Boot/Tomcat version**. Always check reference documentation for your real runtime, and never carry sample values or placeholder credentials into production.

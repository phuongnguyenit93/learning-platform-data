# Packaging an Executable JAR with an Embedded Container

In the traditional model, a Servlet application is packaged as a `WAR` and deployed onto a separately installed **Apache Tomcat**. With **Embedded Tomcat**, the application initializes the Servlet container itself when the Java process starts, packaging application code and Tomcat libraries together into an **executable JAR** launchable via `java -jar`. This approach is common with Spring Boot, yet can also be achieved directly using `org.apache.catalina.startup.Tomcat` APIs and a build tool like Maven.

Embedded Tomcat does not make the Servlet API vanish: Connectors, Contexts, Filters, Servlets, Sessions, and lifecycles still exist. What changes is **who creates the container, who configures it, who owns upgrades, and who stops it**. Once Tomcat is a dependency inside an application build, patching Tomcat typically means updating the dependency, testing, and shipping a **new artifact**, instead of swapping external server binaries.

This lesson covers packaging architecture, differences among thin/fat/shaded/nested JARs, bootstrapping embedded Tomcat in pure Java, packaging Spring Boot executable JARs, deploying via JVM/containers, managing configuration, logs, TLS, and graceful shutdown, plus testing and production troubleshooting. Versions shown below are **illustrative technology baselines**, not automatically the latest patch; pin versions matching your security and OS policies when deploying.

## 1. From WAR on External Tomcat to Executable JAR

### 1.1. Traditional WAR

~~~text
Tomcat process (separately installed)
├── bin/                 start/stop scripts
├── conf/                server.xml, context.xml
├── lib/                 server/shared libraries
├── webapps/
│   ├── orders.war
│   └── reporting.war
└── logs/                container and access logs
~~~

One server can host multiple WARs, sharing a JVM, Connectors, and certain resources. Operators can redeploy an individual WAR without replacing all of Tomcat, though apps sharing one JVM can affect each other across CPU, memory, and shared resources.

### 1.2. Embedded Tomcat

~~~text
java -jar orders-service.jar
└── JVM process of orders-service
    ├── main() or framework launcher
    ├── Embedded Tomcat HTTP Connector
    ├── Servlet Context and Servlets/Filters
    ├── application services
    ├── JDBC/HTTP clients
    └── logging, metrics, background workers
~~~

~~~mermaid
flowchart LR
    S[Java source + dependencies] --> B[Maven/Gradle build]
    B --> J[Executable JAR]
    J --> P[JVM process]
    P --> T[Embedded Tomcat Connector]
    T --> C[Servlet Context]
    C --> A[Servlet/REST business logic]
    A --> D[(Database / downstream)]
    LB[LB / Reverse proxy] --> T
~~~

**An executable JAR is not automatically a container image**. It is an archive runnable by Java. To run on Kubernetes/OCI, you typically build an image bundling a Java runtime and the JAR, then configure probes, resource limits, and process lifecycle.

### 1.3. Comparing the Two Models

| Aspect | Standalone Tomcat + WAR | Embedded Tomcat + JAR |
|---|---|---|
| Deployment unit | WAR inside a running server | Process/JAR or image containing app |
| Startup | Start Tomcat, deploy WAR | Run `main`/launcher and create Tomcat |
| Tomcat version | Managed centrally on server | Pinned inside app/dependency BOM |
| JVM | Possibly multiple WARs sharing one JVM | Typically one service per JVM |
| Classloader | Common classloader and isolated `WebappClassLoader` | JVM/app/Boot launcher; embedded context still retains classloader semantics |
| Configuration | `CATALINA_BASE`, `server.xml`, Context | Code/framework, env, CLI, external config |
| Upgrades | Update Tomcat outside the app | Build/test/release a new JAR or image |
| Hot redeploy | Can redeploy individual Contexts | Usually rolling replacement of the entire process |
| Observability | Container JULI/access logs and WAR logs | Logs/metrics emitted by app + embedded container |
| JSP/WAR resources | Natural in `webapps` | Requires adding engine/resources and testing |
| Shared resources | Server can supply shared Realms/Executors/JNDI | Mostly self-managed per service |

There is no rule that embedded always outperforms external: given identical Tomcat versions and workloads, results depend on Connectors, thread pools, SQL, GC, networking, TLS, and application code. The main gains are **packaging, repeatability, and ownership**.

## 2. What Kind of JAR Is Runnable?

A `.jar` file is a ZIP archive with a `META-INF/MANIFEST.MF` manifest. `java -jar app.jar` needs an entry point (usually `Main-Class`), yet having an entry point **does not prove all dependencies are included**.

### 2.1. Thin JAR

~~~text
orders.jar
├── META-INF/MANIFEST.MF
└── com/example/orders/...
~~~

A thin JAR carries only application code; dependencies may sit in a separate `lib/` folder. Running it requires an appropriate launcher/classpath or manifest `Class-Path`. Running `java -jar` with a manifest specifying only `Main-Class` while lacking Tomcat dependencies leads to `NoClassDefFoundError`.

### 2.2. Flat Shaded/Uber/Fat JAR

A plugin like Maven Shade can pack classes from `tomcat-embed-core` and dependencies into one archive:

~~~text
embedded-demo.jar
├── META-INF/MANIFEST.MF  (Main-Class: com.example.embedded.Main)
├── com/example/embedded/...
├── org/apache/catalina/...
├── jakarta/servlet/...
└── META-INF/services/...
~~~

This is an intuitive way to learn embedded Tomcat: one JAR contains most classes and runs via the standard JVM launcher. However, merging many JARs risks **resource collisions**, `META-INF/services` overwrites, broken signed metadata, logging config conflicts, and broken JSP/EL/TLD and web-fragment descriptors. Never blindly shade/relocate Tomcat or Jakarta packages without testing.

### 2.3. Spring Boot Executable JAR Using Nested Dependencies

Spring Boot typically keeps dependency JARs intact under `BOOT-INF/lib` using a custom loader:

~~~text
orders-service-1.0.0.jar
├── META-INF/MANIFEST.MF
├── org/springframework/boot/loader/...
└── BOOT-INF/
    ├── classes/com/example/orders/...
    └── lib/
        ├── spring-boot-*.jar
        ├── tomcat-embed-core-*.jar
        └── ...other-dependencies.jar
~~~

The manifest usually sets `Main-Class` to the Spring Boot launcher and `Start-Class` to the app's main class. In modern Boot, you may see:

~~~text
Main-Class: org.springframework.boot.loader.launch.JarLauncher
Start-Class: com.example.orders.OrdersApplication
~~~

Launcher class names depend on the Boot version. JARs inside `BOOT-INF/lib` **are not unpacked or read by the standard JVM classpath**; the Spring Boot launcher handles them. Never run `java -cp orders-service.jar com.example.orders.OrdersApplication` expecting nested JARs to load automatically.

### 2.4. "Executable" Does Not Mean chmod Suffices

`java -jar` executes the archive via the Java launcher and manifest. Running `chmod +x app.jar` only flips Unix permissions; a normal JAR will not execute like a native binary on its own. Spring Boot supports fully executable archives prepended with a launch script, though you do not need that option to run `java -jar` in production.

## 3. Selecting Compatible Java, Tomcat, and Servlet Versions

| Ecosystem | Servlet namespace | Mainline Java baseline | Notes |
|---|---|---|---|
| Tomcat 9 | `javax.servlet.*` | Java 8+ | Servlet 4.x |
| Tomcat 10.1 | `jakarta.servlet.*` | Java 11+ | Jakarta Servlet 6.0 |
| Tomcat 11 | `jakarta.servlet.*` | Java 17+ | Jakarta Servlet 6.1 |
| Spring Boot 2.x | Primarily `javax.servlet.*` | Per Boot 2 release | Do not mix with new Jakarta apps |
| Spring Boot 3.x | `jakarta.servlet.*` | Java 17+ | Typically manages Tomcat 10.1 via BOM |
| Newer Boot lines | Per chosen BOM/framework | Verify real compatibility | Do not bump Tomcat major arbitrarily |

This lesson uses **Java 17 + Tomcat 10.1** consistently for examples. Never treat "Tomcat 10.1" as a single fixed patch; select a secure patch per organizational policy. When migrating from Tomcat 9 to Jakarta, audit third-party filters, JAX-RS, Spring, security, WebSockets, JSP/EL, and namespaces—not just imports.

## 4. Approach A: Bootstrapping Embedded Tomcat in Pure Java

Minimal project:

~~~text
embedded-tomcat-demo/
├── pom.xml
└── src/
    ├── main/java/com/example/embedded/Main.java
    └── test/java/...
~~~

The app provides `public static void main`, builds Tomcat, a Context, and a Servlet. It intentionally **registers the Servlet in code** to avoid depending on WAR annotation/web-fragment scanning.

### 4.1. Main.java

~~~java
package com.example.embedded;

import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.apache.catalina.Context;
import org.apache.catalina.LifecycleException;
import org.apache.catalina.startup.Tomcat;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

public final class Main {
    public static void main(String[] args) throws Exception {
        int port = Integer.parseInt(
                System.getenv().getOrDefault("PORT", "8080"));

        Path baseDir = Path.of(
                System.getProperty("java.io.tmpdir"),
                "orders-embedded-" + ProcessHandle.current().pid());
        Path docBase = baseDir.resolve("webroot");
        Files.createDirectories(docBase);

        Tomcat tomcat = new Tomcat();
        tomcat.setBaseDir(baseDir.toString());
        tomcat.setPort(port);
        tomcat.getConnector(); // Initialize Connector if needed.

        Context context = tomcat.addContext("", docBase.toString());
        Tomcat.addServlet(context, "health", new HttpServlet() {
            @Override
            protected void doGet(HttpServletRequest req,
                                 HttpServletResponse resp)
                    throws IOException {
                resp.setStatus(HttpServletResponse.SC_OK);
                resp.setContentType("text/plain;charset=UTF-8");
                resp.getWriter().println("ok");
            }
        });
        context.addServletMappingDecoded("/healthz", "health");

        Runtime.getRuntime().addShutdownHook(
            new Thread(() -> {
                try {
                    tomcat.stop();
                    tomcat.destroy();
                } catch (LifecycleException e) {
                    System.err.println("Tomcat shutdown failed: " + e);
                }
            }, "embedded-tomcat-shutdown"));

        tomcat.start();
        System.out.println("Embedded Tomcat started on port " + port);
        tomcat.getServer().await();
    }

    private Main() {}
}
~~~

**Scope of the example:**

- `tomcat.addContext("", ...)` creates the root web Context; `Tomcat.addServlet`/`addServletMappingDecoded` registers `/healthz`. No WAR is needed for directly declared servlets.
- `tomcat.getConnector()` ensures an HTTP Connector exists before `start()`. A production Connector also needs proper bind addresses, proxy/TLS policies, threads/connections/timeouts.
- `baseDir` and `docBase` need valid filesystem permissions; here a PID-scoped temp folder is used solely for demo purposes. Production must manage cleanup, disk quotas, and ensure `docBase` never points to secrets.
- The shutdown hook runs cleanup on normal JVM exit; **it is not guaranteed to run on `SIGKILL` or container `OOMKill`**. Kubernetes requires explicit `SIGTERM` handling, request draining, and deadlines.
- `/healthz` only responds from the Servlet; it **checks no DB, queue, or dependency** and cannot substitute for a production readiness check.
- For Filters, JNDI, WebSockets, JSP/EL, session persistence, or HTTP/2/TLS, add corresponding dependencies/configs and tests. This is not "`server.xml` translated verbatim into Java".

### 4.2. Why Can a Port Be Open While the App Is Not Ready?

A bound HTTP listener does not prove beans finished initializing, migrations ran, or downstream systems are available. Separate **liveness** (process is alive) from **readiness** (able to serve traffic). A `200` from the demo health servlet proves only that HTTP requests reach the endpoint, not business readiness.

## 5. Maven Shade: Packaging Pure Embedded Tomcat

To illustrate Maven, `tomcat-embed-core` supplies embedded Tomcat and matching Servlet APIs. Maven Shade then packages dependencies and the manifest into one JAR.

### 5.1. Demo pom.xml

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
         https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>embedded-tomcat-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <tomcat.version>REPLACE_WITH_APPROVED_10_1_PATCH</tomcat.version>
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
                <version>3.14.0</version>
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
                            <createDependencyReducedPom>false</createDependencyReducedPom>
                            <transformers>
                                <transformer implementation="org.apache.maven.plugins.shade.resource.ManifestResourceTransformer">
                                    <mainClass>com.example.embedded.Main</mainClass>
                                </transformer>
                                <transformer implementation="org.apache.maven.plugins.shade.resource.ServicesResourceTransformer" />
                            </transformers>
                        </configuration>
                    </execution>
                </executions>
            </plugin>
        </plugins>
    </build>
</project>
~~~

**Replace the placeholder value of `tomcat.version`** with an approved Tomcat 10.1 patch before building. The dependency reads its version from this Maven property; the example intentionally avoids pinning a patch that may become outdated.

`maven-shade-plugin` produces a combined JAR and uses `ManifestResourceTransformer` to write `Main-Class`. `ServicesResourceTransformer` helps merge `META-INF/services`, though it does not solve every resource collision/signature/Servlet scanning issue. For complex apps, inspect duplicate entries and JSP/EL/web-fragment libraries. Never arbitrarily relocate `org.apache.catalina` or `jakarta.servlet` packages.

### 5.2. Build, Run, and Verify

Once the version is filled in, with JDK 17/Maven and valid dependencies:

~~~bash
mvn -B clean verify
java -jar target/embedded-tomcat-demo-1.0.0.jar
~~~

In another terminal:

~~~bash
curl -i http://127.0.0.1:8080/healthz
~~~

Expect HTTP status `200` and body `ok`. Inspect the actual JAR:

~~~bash
jar tf target/embedded-tomcat-demo-1.0.0.jar
unzip -p target/embedded-tomcat-demo-1.0.0.jar META-INF/MANIFEST.MF
~~~

Expect `Main-Class: com.example.embedded.Main` alongside Tomcat classes. `unzip` is only an illustrative tool; use whatever ZIP inspection tool is available on your OS.

For a release candidate artifact, run `java -jar` in a clean environment **without a Maven cache and without standalone Tomcat** to prove it bundles all needed runtime dependencies. Never assume `BUILD SUCCESS` proves the app starts, serves HTTP requests, shuts down cleanly, and operates reliably.

### 5.3. Limitations of Shaded JARs

Shading must be thoroughly tested when an application uses:
- `META-INF/services`, Java `ServiceLoader`, logging SPIs.
- `META-INF/web-fragment.xml`, `ServletContainerInitializer`, annotation scanning.
- JSP/EL/JSTL/TLD descriptors; embedded JSP requires specific setup.
- WebSockets, TLS providers, JDBC drivers, and security provider registrations.
- Resource lookup via classpath or `WebappClassLoader`.

For standard REST APIs with Spring Boot, **Boot repackaging is usually safer** than flattening all Tomcat dependencies into a single JAR manually.

## 6. Approach B: Spring Boot Executable JAR Carrying Tomcat

For typical REST/Servlet services, Spring Boot reduces bootstrap boilerplate: `spring-boot-starter-web` normally pulls in embedded Tomcat and Spring MVC, while the build plugin creates an executable JAR with a loader supporting nested libraries.

### 6.1. Project and Dependencies

~~~text
orders-service/
├── pom.xml
└── src/main/
    ├── java/com/example/orders/
    │   ├── OrdersApplication.java
    │   └── HealthController.java
    └── resources/
        └── application.properties
~~~

Example POM for Spring Boot 3.x compatible with Java 17/Jakarta Servlet:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
         https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>REPLACE_WITH_APPROVED_BOOT_3_PATCH</version>
        <relativePath/>
    </parent>

    <groupId>com.example</groupId>
    <artifactId>orders-service</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <java.version>17</java.version>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-web</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-actuator</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-test</artifactId>
            <scope>test</scope>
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

**Mandatory placeholder:** replace `REPLACE_WITH_APPROVED_BOOT_3_PATCH` with an organization-approved, still-supported Spring Boot 3.x version. Boot's parent/BOM aligns compatible dependency versions, including Embedded Tomcat; **never override the Tomcat version away from the BOM without verification**. If your organization uses Spring Boot 4 or another branch, adjust the POM and consult matching documentation rather than copying the example's major version blindly.

Do not add `tomcat-embed-core` a second time merely because Tomcat is discussed here. `spring-boot-starter-web` already brings the required dependency. Only switch to Undertow/Jetty or alter dependency scopes after checking the dependency tree and deployment requirements.

### 6.2. Main and HTTP Controller

~~~java
package com.example.orders;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class OrdersApplication {
    public static void main(String[] args) {
        SpringApplication.run(OrdersApplication.class, args);
    }
}
~~~

~~~java
package com.example.orders;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import java.util.Map;

@RestController
public class HealthController {
    @GetMapping("/healthz")
    public Map<String, String> health() {
        return Map.of("status", "ok");
    }
}
~~~

Spring Boot scans components under `@SpringBootApplication`'s package and starts the embedded container during startup. The `/healthz` endpoint only demonstrates mapping. It is **not** true readiness if mandatory databases, queues, or caches are unavailable.

### 6.3. application.properties

~~~properties
spring.application.name=orders-service
server.port=8080

# Shutdown settings must be tested alongside real LB/traffic.
server.shutdown=graceful
spring.lifecycle.timeout-per-shutdown-phase=30s

# Example enabling Spring Boot Actuator probe endpoints.
management.endpoint.health.probes.enabled=true
management.endpoints.web.exposure.include=health,info
~~~

With Actuator, typical default URLs include `/actuator/health` and probes `/actuator/health/liveness` and `/actuator/health/readiness` when enabled per version. Application availability states cannot completely replace dependency checks: decide **which dependencies should affect readiness** so a DB blip does not restart all pods or pull everything out of the LB catastrophically.

Spring Boot supports overriding properties via environment variables or CLI arguments—for example `SERVER_PORT=8081` (where Boot property binding applies) or `--server.port=8081`—without rebuilding the JAR just to change a port.

### 6.4. Build and Run the Spring Boot JAR

Once the parent version is filled in:

~~~bash
mvn -B clean verify
java -jar target/orders-service-1.0.0.jar
~~~

Test HTTP:

~~~bash
curl -i http://127.0.0.1:8080/healthz
curl -i http://127.0.0.1:8080/actuator/health
~~~

Run on another port:

~~~bash
java -jar target/orders-service-1.0.0.jar --server.port=8081
~~~

Inspect JAR contents:

~~~bash
jar tf target/orders-service-1.0.0.jar
unzip -p target/orders-service-1.0.0.jar META-INF/MANIFEST.MF
~~~

Expect `BOOT-INF/classes`, `BOOT-INF/lib`, and the Spring Boot loader, rather than a separate `lib` directory sitting beside the JAR. When properly configured, the Maven plugin runs **`repackage`** to build the executable archive; a plain Maven JAR built without running the Boot plugin lacks the loader/nested dependencies.

**Never claim commands were executed merely because they appear in docs.** When applying in a real repo, run the build, manifest/dependency inspection, and smoke tests in CI/staging. For learning, add integration tests and never use `-DskipTests` for release artifacts.

## 7. How Packaged JARs Differ from WARs on Resources and JSP

Traditional Servlet applications may depend on `WEB-INF`, `web.xml`, JSP/TLD, paths relative to the web root, or Tomcat configs in `conf`. In an executable JAR, re-evaluate every assumption:

| Component | External WAR | Embedded executable JAR |
|---|---|---|
| Servlet classes and filters | WAR `classes`/`WEB-INF/lib` | Classes/nested deps or programmatic registration |
| `web.xml`/web fragments | Tomcat scans WAR deployment | Depends on embedded bootstrap/scan/framework |
| JSP | Tomcat Jasper and JSP resources | Usually needs `tomcat-embed-jasper`, classpath/resource layout; limited in Boot executable JARs |
| Static assets | Context `docBase`/`DefaultServlet` | Resources inside JAR, static resource handlers, or `docBase` |
| `server.xml` | Tomcat server config | Typically replaced by code/framework properties |
| Tomcat JNDI Resource | `context.xml`/server config | Must register container resources explicitly or use framework `DataSource` |
| Logging | JULI/container + app logging | App/framework logging and container logs in same JVM |
| HTTPS certificate | Server keystore/config | App config/secret mount or reverse proxy TLS |

A legacy JSP application running smoothly as a WAR may fail to convert to an executable JAR simply by switching Maven `<packaging>jar</packaging>`. In Spring Boot, JSP has well-known limitations inside executable JARs due to servlet container/JSP resource discovery; if JSP remains mandatory, check supported setups (potentially an executable WAR) and test. For new APIs/HTML, framework-supported template engines/static assets package into JARs far more cleanly.

### 7.1. Avoid Defaulting to Filesystem Paths from WAR Days

Inside a JAR, resources reside **inside an archive** and do not necessarily have a physical `File` path. Never rely on:

~~~java
new java.io.File("src/main/resources/config.json")
~~~

for production runs. Source directories exist only in project checkouts, not inside images containing only the JAR. Read packaged resources via classpath:

~~~java
try (var in = OrdersApplication.class.getResourceAsStream("/config.json")) {
    if (in == null) {
        throw new IllegalStateException("Missing packaged resource");
    }
    // Parse content from InputStream; do not assume a File path exists.
}
~~~

Frequently written data (uploads, exports, temp files, generated documents) must live **outside the application JAR** with explicit storage locations, quotas, permissions, cleanup, and durability. Never write into `BOOT-INF/classes` or try mutating a running `.jar` file.

## 8. Configuration: Immutable Artifact and External Environment

JAR packaging lets the exact same artifact run across environments, provided configurations are not hardcoded inside the binary.

### 8.1. Separating Build-Time and Runtime Configuration

| Category | Examples | Where to manage |
|---|---|---|
| Build-time | Java major, Tomcat/Boot version, dependency graph | POM/Gradle locks/BOM and CI |
| Runtime non-secret | Port, log level, feature flags, connection limits | Controlled environment/config files/CLI |
| Runtime secret | DB password, OAuth client secret, keystore password | Secret manager/mounted secrets with least privilege |
| TLS identity | Server key/certificate, truststore | Managed files/secret mounts, never committed to JAR |
| Per-instance state | Temp directory, local cache, PID-specific logs | Ephemeral/volume storage with clear lifecycles |
| Shared state | Database, cache, message broker, distributed sessions | External HA services with backups |

Spring Boot defines configuration source precedence and binding rules; confirm organizational policies for your version. With raw Tomcat `Main.java`, `System.getenv().getOrDefault("PORT", "8080")` reads only the specific variable coded; Spring Boot properties do not exist automatically.

### 8.2. Never Put Secrets Inside Packaged `application.properties`

Even in private repositories, secrets embedded inside a JAR can be extracted from artifact/image registries. Never commit plaintext credentials, private keys, or tokens into `src/main/resources`. Use audited, rotatable secret injection. In application logs, avoid dumping the full environment or config map to prevent secret leakage.

### 8.3. Bind Address and Reverse Proxy

When running directly on a host or in a container, verify the Connector listens on the intended interface. A server bound to `127.0.0.1` inside a container is unreachable via external port publishing/Services. Conversely, binding all interfaces on a public host can expose the Tomcat backend without going through proxy TLS/auth.

Typically, a reverse proxy/load balancer serves as public ingress while Tomcat accepts traffic only from a trusted network. Configure `RemoteIpValve`, forwarded headers, client IP, scheme, host, and redirects to **trust only approved proxies**; never trust raw `X-Forwarded-For`/`X-Forwarded-Proto` from Internet clients.

## 9. TLS, HTTP/2, Sessions, and Long-Lived Connections

### 9.1. TLS Termination

Two common topologies:

~~~mermaid
flowchart TD
    C[Browser] -->|HTTPS| P[Trusted proxy / LB]
    P -->|Internal HTTP or mTLS| T[Embedded Tomcat]
    T --> A[Application endpoints]
~~~

Alternatively, embedded Tomcat can serve HTTPS directly if required. When terminating TLS directly on Tomcat, the app must manage certificates, key/trust materials, TLS versions/ciphers, renewals, and listener security. When a proxy terminates TLS, manage the trust boundary for forwarded headers and align redirect/cookie `Secure` flags with the client-facing scheme.

**Do not assume proxy→Tomcat plain HTTP suits every environment.** Over untrusted networks or where policy mandates end-to-end encryption, use TLS/mTLS on the internal hop and test certificate validation.

### 9.2. HTTP/2, WebSocket, and SSE

Embedded Tomcat supports protocols/features depending on version/Connector/dependencies. Switching to an executable JAR does not automatically make HTTP/2, WebSockets, or SSE work across proxies.

- WebSockets need matching modules/dependencies and HTTP Upgrade/extended CONNECT support across infrastructure.
- SSE requires controlling proxy response buffering, heartbeats, and timeouts.
- Long-lived connections consume sockets/state and impact graceful draining.
- HTTP/2 and native TLS impose specific Connector/JDK/security requirements.
- Access logs may finish only when the request/stream ends, not at initial handshake.

### 9.3. Sessions When Replacing the Entire JVM

With external Tomcat hot redeploys, sessions may invalidate or serialize per app/container policy. With executable JARs, rolling replacement of the **entire JVM** destroys in-memory sessions on the old instance when the process stops, unless persistence/synchronization is configured.

If using `JSESSIONID` across replicas, decide on sticky sessions, external session stores, serialization, and logout/session rotation. Never store JDBC `Connection`s, threads, or non-serializable objects inside sessions. For WebSockets, design client reconnect and resume protocols for node drains.

## 10. JVM Process, Graceful Shutdown, and Signal Handling

In the JAR model, one service usually corresponds to one Java process. Orchestrators send termination signals during deployments/scaling/restarts. Shutdown behavior determines whether in-flight requests, sessions, WebSockets, and background jobs terminate cleanly.

### 10.1. Recommended Stop Flow

~~~mermaid
sequenceDiagram
    participant O as Orchestrator / systemd
    participant L as Load Balancer
    participant P as Java process
    participant T as Embedded Tomcat
    participant D as DB / dependencies
    O->>P: SIGTERM / requested shutdown
    P->>L: Readiness flips to not-ready
    L-->>P: Stop sending new requests after propagation
    P->>T: Graceful shutdown
    T->>T: Complete in-flight work within deadline
    P->>D: Close app-owned pools/clients/tasks
    P-->>O: Process exits
~~~

This is an **operational goal**, not a sequence Tomcat or Kubernetes automatically guarantees step by step. Readiness propagation lags; proxies can still route requests during draining. Design idempotent endpoints, bounded retries, client reconnects, and controlled `preStop`/drain policies.

### 10.2. Spring Boot Graceful Shutdown

Boot 3 property example:

~~~properties
server.shutdown=graceful
spring.lifecycle.timeout-per-shutdown-phase=30s
~~~

This triggers the embedded web server's shutdown strategy per implementation, yet does not guarantee every custom Executor, message consumer, WebSocket, or long I/O finishes in time. Configure lifecycle/shutdown on app-created resources, align with the orchestrator's termination grace period, and test under active requests.

### 10.3. Raw Embedded Tomcat and Shutdown Hooks

In the `Main.java` example, the Java shutdown hook calls `tomcat.stop()`/`tomcat.destroy()`. That is only a starting point:

- Stop accepting new requests per readiness/LB policy before stopping the Connector.
- Stop custom background jobs using bounded `cancel`/`shutdown`/`awaitTermination`.
- Close HTTP/JDBC clients per ownership; Tomcat-managed Context resources have their own lifecycle.
- Log errors when shutdown fails without blocking indefinitely.
- On `SIGKILL`/OOM crash, shutdown hooks do not run; rely on durable jobs and recovery/idempotency.

If an application creates multiple Tomcat instances/Connectors in one process, establish clear ownership and shutdown order; never let one hook accidentally close another app's shared resource.

## 11. Packaging the JAR into a Container Image

An image typically contains the Java runtime, JAR, and required resources. You do not need to install standalone Tomcat once the app embeds its server.

Two-stage Dockerfile example for a Spring Boot JAR:

~~~dockerfile
FROM maven:3.9-eclipse-temurin-17 AS build
WORKDIR /workspace
COPY pom.xml ./
COPY src ./src
RUN mvn -B -DskipTests package

FROM eclipse-temurin:17-jre
WORKDIR /app
RUN groupadd -g 10001 app && \
    useradd -u 10001 -g app -m app
COPY --from=build /workspace/target/orders-service-1.0.0.jar /app/app.jar
USER app
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

**Illustrative Dockerfile only, not a built/scanned image.** In real usage:

- Pin both JDK/Maven runtime base images by **tested digest**, not mutable tags alone.
- Test the image and SBOM, scanning OS/JDK/Tomcat/Boot CVEs before publishing.
- Never bake secrets into the build context, layers, or build arguments.
- Run non-root, lock down filesystem permissions; if using a read-only root filesystem, mount writable temp/log directories as needed by Tomcat/JVM.
- Never treat Maven `-DskipTests` as the sole verification step; run unit/integration/security tests before release.
- `target/orders-service-1.0.0.jar` must match the exact artifact name produced by the build. CI should assert exactly one expected executable JAR exists.
- Use exec-form `ENTRYPOINT` so Java receives signals directly; avoid shell wrappers without `exec` that block `SIGTERM` from reaching Java.

`EXPOSE 8080` is only image metadata; it does **not** publish ports to the Internet. Traffic routing also depends on the container runtime/Kubernetes `Service`, `NetworkPolicy`, ingress, and Connector bind address.

### 11.1. JVM Memory and CPU in Containers

Modern JDKs respect cgroup resource limits to an extent depending on JDK/runtime. Still monitor:

- Java heap `-Xmx` or `-XX:MaxRAMPercentage` per policy.
- Off-heap native/direct buffers, metaspace, thread stacks, and code cache.
- Container CPU quotas/throttling, GC pauses, and process RSS.
- Connection counts, Tomcat busy threads, and JDBC pool budgets.
- Temporary storage: upload spools/JSP compilation/caches need disk; `tmpfs` counts against the memory limit.

**Never set `-Xmx` equal to the entire container memory limit**. The JVM has significant native overhead, and a large upload request can allocate off-heap buffers/temp disk. Raising Tomcat `maxThreads` inside a small CPU/memory container can also worsen latency and GC.

### 11.2. Image Layering and Build Reproducibility

Spring Boot supports building separate layers for dependencies vs. application code via tooling, improving image layer caching when only business code changes. However, build caching **does not replace pinning versions and verifying provenance**.

Artifacts should record version, commit/build ID, SBOM, checksums, and smoke test results. Re-publishing different contents under the same version makes rollbacks and debugging harder. Prefer immutable artifacts and clear revisions.

## 12. Running as a Service on a VM

Executable JARs do not have to run inside Docker/Kubernetes. On a Linux VM, `systemd` can manage the process, restart policy, signals, and logs.

Illustrative unit file:

~~~ini
[Unit]
Description=Orders Java service with embedded Tomcat
Wants=network-online.target
After=network-online.target

[Service]
Type=simple
User=orders
Group=orders
WorkingDirectory=/opt/orders
EnvironmentFile=-/etc/orders/orders.env
ExecStart=/usr/bin/java -jar /opt/orders/orders-service.jar
Restart=on-failure
RestartSec=5
TimeoutStopSec=45

[Install]
WantedBy=multi-user.target
~~~

This is an **operational template**, not an instruction to install units arbitrarily on a production host. Create dedicated users, verify file permissions and the Java binary path, and manage environment/secrets via approved mechanisms. If sensitive values enter an environment file, protect file permissions and avoid printing the environment in diagnostics. Stdout/stderr logs can be collected by systemd/journald; avoid redundant log sinks and set proper retention.

**`TimeoutStopSec`** must exceed or align with the app's graceful shutdown deadline plus LB draining time; past that limit, the service manager may force-kill the process. A killed process that failed to finish cleanup is not a clean stop.

## 13. Logging, JMX, Metrics, and Health in Embedded Tomcat

In the embedded model, Tomcat does not necessarily produce `logs/catalina.out` or a `CATALINA_BASE/conf` layout like a standalone install. Container/startup logs and business logs may flow to different backends depending on the framework.

### 13.1. Logs with Correlation IDs

A minimal logging setup should distinguish:

- Application events and exceptions, tagged with service/version/instance.
- HTTP access logs with method, normalized path, status, duration, and request ID.
- Embedded Tomcat startup, Connector errors, TLS, deployment, and lifecycle warnings.
- Structured logs for outbound HTTP/JDBC failures and request correlation.

Spring Boot provides properties supporting Tomcat access logs per version, for instance:

~~~properties
server.tomcat.accesslog.enabled=true
server.tomcat.accesslog.pattern=%h %t "%r" %s %b %D
~~~

Directory/prefix and pattern properties must be checked against your exact Boot/Tomcat version. When enabling file-based access logs in containers, provision a **writable directory**, log collector, and rotation/retention. Architectures already collecting ingress access logs and structured app stdout may not need duplicate access logs everywhere.

### 13.2. JMX and Actuator

Use Tomcat/JVM metrics to monitor:

| Layer | Metrics/perspective | Errors detectable |
|---|---|---|
| HTTP edge | RPS, response status, p95/p99 latency | User-facing errors/timeouts |
| Tomcat Connector/Executor | Busy threads, max threads, open connections | Worker saturation, socket pressure |
| JVM | Heap/GC pauses, CPU, threads, RSS/native | Memory/GC/CPU pressure |
| App | Request timers, errors by route template | Endpoint bottlenecks and regressions |
| JDBC pool | Active/idle, waiters, borrow timeouts | DB connection contention |
| Downstream | HTTP client timeouts/retries, DB query latency | Bottlenecks outside Tomcat |
| Deployment | Build/version, readiness, startup time | Broken releases or config drift |

JMX MBean names and Prometheus series **are not fixed across exporters/versions**. Never copy alert rules based on unverified metric names. A `/healthz` endpoint always returning 200 also misses DB outages; align SLO/synthetic checks and readiness with real dependencies.

**Never expose JMX or sensitive Actuator endpoints publicly.** If exposing metrics, heap dumps, env/config properties, or thread dumps, protect them with network ACLs, authentication, and RBAC to avoid leaking secrets. With Actuator, expose only endpoints needed for approved purposes.

## 14. Testing the Artifact as a Standalone Product

A passing Maven build proves only that compile/package goals ran. A production-ready executable JAR must pass verification across **build, manifest, process, HTTP, shutdown, and release**.

### 14.1. Minimal Verification Flow

~~~mermaid
flowchart TD
    S[Source + dependency lock/BOM] --> B[Compile & tests]
    B --> P[Package executable JAR]
    P --> M[Verify manifest & bundled dependencies]
    M --> R[Run in clean runtime]
    R --> H[HTTP readiness & negative smoke tests]
    H --> G[SIGTERM graceful shutdown test]
    G --> C[Image/SBOM/security scan]
    C --> A[Canary + monitored rollout]
~~~

1. Verify Java release and Tomcat/Boot dependency tree.
2. Run unit/integration tests and build the exact JAR artifact.
3. Inspect the manifest, `Main-Class`, loader, and bundled dependencies inside the JAR.
4. Launch in a clean runtime containing only Java, independent of the Maven classpath.
5. Send HTTP requests confirming port, context path, and response statuses.
6. Test auth-protected endpoints, invalid inputs, missing configs, and startup failures.
7. Send `SIGTERM` or trigger orchestrator stop; inspect shutdown logs and in-flight behavior.
8. Inspect image/security/third-party dependencies, SBOM, and version metadata.
9. Canary one instance, measuring SLIs/errors/latency/memory post-rollout.

### 14.2. Questions You Must Answer After Packaging

- Does the JAR bundle the right `tomcat-embed-core` and runtime dependencies?
- Does `java -jar` work when the JAR is copied alone to a host with only a compatible JRE/JDK?
- Does the app bind the right interface/port without exposing unintended public endpoints?
- If `PORT`/`SERVER_PORT` is invalid or occupied, does the app report the error and exit clearly?
- Do logs include request IDs, build versions, and startup/shutdown events?
- Do liveness/readiness reflect real status without triggering restart storms?
- Does the app close schedulers, JDBC/HTTP clients, and finish requests within deadline?
- What happens to sessions/WebSockets when the process is replaced by a new version?
- Do temp/keystore/resource paths work under a read-only filesystem and non-root user?

### 14.3. Post-Build Smoke Test

~~~bash
# Check artifact contents and manifest first.
jar tf target/orders-service-1.0.0.jar
unzip -p target/orders-service-1.0.0.jar META-INF/MANIFEST.MF

# Run the JAR in a dedicated staging environment (another terminal).
java -jar target/orders-service-1.0.0.jar --server.port=8081

# Test HTTP via the staging port.
curl -i http://127.0.0.1:8081/healthz
curl -i http://127.0.0.1:8081/actuator/health
~~~

This is a reference command sequence, not tests already run in this workspace. In CI, manage and clean up background processes after testing, avoid port collisions, and archive logs/artifacts on failure; never leave stray background JARs running unchecked.

### 14.4. Failure and Shutdown Tests

Do not test only status 200. Exercise scenarios like:

| Scenario | What to observe |
|---|---|
| Port already in use | Clean startup failure; service manager does not report healthy |
| Missing runtime secret | Fails fast or readiness stays false, never logs secret |
| Incompatible Java runtime | `UnsupportedClassVersionError`; CI catches version mismatch |
| Wrong Tomcat servlet namespace | `ClassNotFound`/`NoClassDefFound`, startup failure |
| Proxy not routing to container | Edge `502`/`503` while app may be internally healthy |
| Instance receives `SIGTERM` | LB drains, in-flight requests finish or hit bounded deadline |
| Rolling restart with sessions | Login/session continuity matches chosen architecture |
| Open WebSockets/SSE | Reconnect/disconnect policy and proxy idle timeouts |
| Database down | Never confuse liveness with readiness; prevent mass restarts |
| Low container memory quota | GC/native pressure, `OOMKill`, and resource alerts |
| Read-only filesystem | Predictable temp/log behavior and startup failure handling |
| New dependency CVE | Pipeline detects and rebuilds pinned artifact/version |

## 15. Common Packaging and Runtime Errors

| Symptom | Possible cause | Check and resolution |
|---|---|---|
| `no main manifest attribute` on `java -jar` | Missing `Main-Class` or repackage/shade plugin did not run | Inspect `META-INF/MANIFEST.MF`, check build goals/plugins |
| `Could not find or load main class` | Wrong entry point/package or nested JAR bypassing launcher | Check manifest and JAR layout |
| `NoClassDefFoundError: org/apache/catalina/...` | Embedded Tomcat omitted from runtime classpath | Check dependency packaging, Shade, or Boot repackage |
| `ClassNotFoundException` for Servlet/Jakarta | Mixed `javax` and `jakarta`, wrong Tomcat/Boot major | Align compatible versions/namespaces |
| `UnsupportedClassVersionError` | Built with newer Java than runtime | Check JDK build `--release` and actual runtime Java |
| Spring Boot JAR has code yet lacks `BOOT-INF/lib` | Plain JAR built instead of executable repackaged JAR | Check `spring-boot-maven-plugin`/build |
| JAR has dependencies yet `ServiceLoader` misses providers | Shade dropped/overwrote `META-INF/services` | Check Shade transformers/metadata collisions |
| JSP/TLD/`ServletInitializer` fails to run | Resource scanning or executable JAR layout differs from WAR | Check Jasper/EL/JSP packaging and supported modes |
| Port 8080 already in use | `BindException: Address already in use` | Identify listener, change port, or free the process |
| Works locally, unreachable in Docker/K8s | Bound loopback or wrong network/Service route | Check bind address, container port, ingress/firewall |
| `404` after deploy | Wrong Context path, controller mapping, or proxy route | Check `server.servlet.context-path`/Servlet mapping |
| HTTP redirect uses wrong scheme after HTTPS proxy | Misconfigured forwarded header trust | Configure forwarded-header handling for trusted proxies |
| Edge `502` while internal liveness returns 200 | Wrong proxy target/port/protocol/TLS | Check upstream logs, readiness, and listening sockets |
| Slow startup killed and restarted | Probe fires too early or slow DB migration | Use startup/readiness probes tuned to real startup times |
| Sessions lost after rollout | Sessions lived inside old JVM | Implement session store/routing/reauth/reconnect strategy |
| `SIGTERM` cuts off in-flight work | Short grace period, custom workers ignore stop | Adjust drain deadline and lifecycle hooks |
| Tomcat logs differ from standalone | Embedded container uses app logging/runtime config | Check Boot/logging backend and access log config |
| JAR works in dev, fails on clean host | Relies on working directory or source-tree files | Use classpath resources and external configs/volumes |
| JDBC driver not found | Wrong classpath, excluded dependency, or wrong scope | Inspect JAR/dependency graph and `DataSource` config |
| Tomcat CVE despite unchanged app code | Embedded server is a library inside the artifact | Rebuild with patched Tomcat and check BOM/security scans |
| Same version deploys different contents | Mutable artifacts, unpinned dependency resolution | Pin versions/digests, checksums/provenance, immutable registry |

### 15.1. Commonly Misdiagnosed: "Java Runs Yet Tomcat Opens No Port"

`java -jar` can run and keep the process alive while:

- The Connector was never created/started.
- The port was overridden via environment/CLI config.
- The bind address is loopback inside a container.
- Startup is blocked on DB migration/dependency init.
- Tomcat started, yet Context/controller mappings are wrong.
- The reverse proxy points to the wrong target or HTTP/HTTPS protocol.

Verify **listening sockets, startup logs, readiness, internal `curl`, and external `curl`** hop by hop before blaming the classpath. A networking issue cannot be fixed by swapping `tomcat-embed-core`.

### 15.2. Commonly Misdiagnosed: "Large JAR Means Slow Tomcat"

JAR file size does not directly determine throughput or p99 latency. Nested libraries/classpath scanning, startup initialization, and memory footprint can affect **startup**, whereas HTTP latency depends mostly on request handling, databases, downstream calls, and threads. Use profiling, startup metrics, and load tests rather than guessing from artifact megabytes.

## 16. Security and Dependency Updates in the Embedded Model

Bundling the Servlet container inside a JAR makes the application **responsible for updating Tomcat as a dependency**. A running image can carry a vulnerable Tomcat version even if the host has no standalone Tomcat installed.

Minimum policy:

1. Pin Java/Boot/Tomcat dependencies and track transitive dependencies/SBOMs.
2. Monitor security advisories for your exact Embedded Tomcat, Boot, Servlet/Jakarta, and JVM branches.
3. Rely on the framework's dependency BOM; if overriding Tomcat versions, test full compatibility thoroughly.
4. Never use dynamic version ranges or copy outdated snippet versions into production.
5. Scan both the built artifact and the base image, not just the source repository.
6. Keep **images/JARs immutable** with provenance and checksums for clean rollbacks to safe releases.
7. Never expose Tomcat Manager/admin apps, JMX, Actuator internals, or debug endpoints to the Internet.
8. Run non-root, restrict filesystem and network access, and keep secrets outside the JAR.
9. Enforce TLS validation for client–proxy and proxy–Tomcat per trust boundaries; never disable certificate validation "to make it work".
10. Audit security headers, request size/timeouts, rate limits, logs, and CVE patches after every release.

Do not assume `spring-boot-starter-web` provides automatic protection for authentication/authorization, CSRF, CORS, or TLS. Design those controls explicitly with your security framework and proxy.

## 17. Production Scenario: Executable JAR Works Locally Yet Fails in Container

Suppose a Spring Boot app runs fine via:

~~~bash
java -jar target/orders-service-1.0.0.jar
~~~

After packaging into a Docker image, Kubernetes readiness keeps failing and Ingress returns `503`. Inspection shows:

~~~text
Application started on port 8080
Readiness probe: connection refused
Container logs: no request received
Ingress: upstream unavailable
~~~

Possible causes:

- Code bound the Connector to `127.0.0.1` inside the container, rejecting traffic from Pod/Service IPs.
- The probe targets `8081` while the app listens on `8080` due to an env override.
- The Pod has the wrong readiness path (e.g., `/health` instead of `/actuator/health/readiness`).
- Startup probe timing is too short for migrations, restarting the JVM before readiness.
- `NetworkPolicy`/Service selector targets the wrong Pod/port, unrelated to the JAR or Servlet classpath.

**Workflow:** start from metrics/probe errors → check effective config, port, and bind interface → run `curl`/probes inside the permitted namespace → inspect Service/Ingress routing → fix the broken layer. Never inflate heap, bump Tomcat major versions, or disable readiness probes to hide errors. Afterward, verify real traffic reaches the instance and user-facing SLIs recover.

## 18. Production Scenario: Rolling Restarts Drop Sessions and WebSockets

A service previously ran a single WAR steadily on Tomcat; after converting to an executable JAR, the team scaled to three replicas with weekly rolling updates.

Symptoms:

- Logged-in users are forced to re-login when requests shift nodes.
- WebSocket connections drop during rollouts; browsers reconnect repeatedly.
- Certain payment requests retry, risking duplicate operations.
- Application logs show the new JAR starts cleanly with no classpath exceptions.

The issue is not the JAR format: **in-memory sessions and connections belong to the old JVM**, while rolling deployments replace the entire process. Remediation:

1. Define session persistence/distributed store or sticky routing and explicit behavior when nodes terminate.
2. Test cookie flags, session ID rotation, authorization, and serialization.
3. Implement readiness/draining before `SIGTERM`; allow existing connections to finish within a reasonable deadline.
4. Design WebSocket reconnect/backoff, subscription resume, and message idempotency if needed.
5. Protect critical transactions with idempotency keys/business state rather than assuming HTTP retries are safe.
6. Test rolling updates with active users and verify login continuity, WebSocket resume, and payment outcomes.

Moving to an embedded JAR changes the **deployment unit and lifecycle**; evaluate stateful behavior rather than stopping once `java -jar` returns HTTP 200.

## 19. Pre-Release Checklist for Executable JARs

### A. Dependencies and Packaging

- [ ] Verified compatible Java version, Tomcat major/patch, Servlet namespace, and framework BOM.
- [ ] Explicitly chose strategy: raw embedded Tomcat + Shade or Spring Boot executable JAR.
- [ ] Valid `Main-Class`/Boot launcher and complete runtime dependencies included.
- [ ] Tested `java -jar` on a clean runtime without relying on Maven caches or pre-installed Tomcat.
- [ ] Verified `META-INF/services`, annotation scanning, and JSP/EL/WebSocket if used.
- [ ] Ran tests, dependency/security scans, generated SBOM/provenance, and produced immutable artifacts.

### B. Configuration and Security

- [ ] Port, bind address, Context path, and TLS/forwarded headers verified through the real proxy.
- [ ] Runtime secrets and certs stored outside the JAR and absent from logs and image layers.
- [ ] Limits set on request headers/bodies, connections/threads/timeouts, and rate limiting.
- [ ] JMX, Manager, Actuator internals, and debug endpoints kept non-public.
- [ ] Static resources read from classpath; writable data/temp placed on separate quota-enforced storage.
- [ ] JVM heap/native/container memory limits and CPU quotas have headroom.

### C. Lifecycle and High Availability

- [ ] Liveness/startup/readiness probes have clear semantics and are tested.
- [ ] `SIGTERM`/draining/graceful shutdown with termination deadlines verified in staging.
- [ ] App-owned Executors, JDBC/HTTP clients, and SDK consumers closed on stop.
- [ ] Session continuity, WebSocket reconnects, and retry/idempotency evaluated for rolling deploys.
- [ ] Rolling/canary rollouts and rollbacks work with pinned image/JAR versions.
- [ ] No assumptions that legacy WAR hot redeploy happens when replacing the entire JVM.

### D. Observability and Operations

- [ ] Access logs or edge logging plus application logs include request IDs/version/instance.
- [ ] Metrics cover HTTP latency/errors, Tomcat busy threads, JVM/GC, JDBC, and downstream calls.
- [ ] Alerts target user-facing SLIs/SLOs, not only CPU/heap/worker utilization.
- [ ] Tested startup failures, port conflicts, missing configs, DB outages, and rollbacks.
- [ ] Runbooks exist for `no main manifest attribute`, `NoClassDefFoundError`, `404`, and `502`/`503`.
- [ ] Tomcat/Boot patch upgrades follow a consistent testing and deployment path.

## Conclusion

**Packaging an executable JAR with embedded Tomcat** turns the web application and servlet container into **a single build and operational unit**. With pure Java, the program creates Tomcat/Connectors/Contexts and can use Maven Shade to bundle dependencies. With Spring Boot, the repackage plugin builds an executable JAR containing `BOOT-INF/classes`, `BOOT-INF/lib`, and a Boot launcher supporting nested dependencies. Both archive formats differ in classloaders/layouts yet serve the same Servlet/HTTP APIs via `java -jar`.

Safe deployment requires more than a valid manifest: you must ensure **compatible Java–Tomcat–Servlet versions**, keep runtime configs and secrets outside the JAR, align bind/port/TLS with proxies, emit useful logs/metrics, size filesystem and JVM limits properly, and handle shutdown/draining for in-flight requests and stateful sessions. **A JAR is truly production-ready only when it builds reproducibly, runs in a clean environment, is observable, stops safely, and can be replaced or rolled back without breaking business correctness.**

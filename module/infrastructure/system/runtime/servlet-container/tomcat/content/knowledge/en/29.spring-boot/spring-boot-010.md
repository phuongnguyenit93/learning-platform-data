# Executable JAR vs. WAR Deployed on External Tomcat

In a **Spring Boot application using the Servlet stack**, Apache Tomcat can start **inside the application process** (embedded Tomcat) or be installed and operated **as an external servlet container** (external/standalone Tomcat). Both approaches can use the exact same Controller and Service code, yet differ in **built artifact, entry point, Connector management, classloader, lifecycle, security patches, and deployment workflow**.

With an **executable JAR**, the application team typically builds a JAR bundling Spring Boot code and embedded Tomcat libraries, running it with `java -jar`. With a **deployable WAR**, the team deploys a WAR into an external Tomcat; Tomcat itself creates the servlet context, while Spring Boot bootstraps through `SpringBootServletInitializer` or an equivalent framework-supported mechanism. A **Spring Boot executable WAR** can be built both to run via `java -jar` and to deploy into an external container, provided dependency packaging and bootstrapping are set up properly.

This lesson helps you create and distinguish all three artifact forms, inspect their contents, understand `provided` dependencies, and practice switching a Spring Boot app between embedded and external Tomcat with verification.

## 1. Scope and Standardized Terminology

- **Executable JAR:** a JAR file with an entry point/launcher and required dependencies, run as a Java application; Spring Boot's Maven/Gradle plugins handle this packaging specifically.
- **Deployable WAR:** a Java web archive structured so a servlet container like Tomcat can deploy it as a Context.
- **Executable WAR:** a Spring Boot WAR repackaged so it can run directly with `java -jar` **and** still deploy into an external container within supported version ranges.
- **Embedded Tomcat:** Tomcat libraries packaged inside the application and bootstrapped by the app/framework.
- **External Tomcat:** a standalone running Tomcat server accepting webapp artifacts for deployment.
- **Servlet stack:** web model using the Jakarta Servlet API and Spring MVC's `DispatcherServlet`; distinct from pure reactive WebFlux or non-Servlet servers.
- **Servlet Context:** a web application unit tied to a Context path, Servlets/Filters/Listeners, and isolated classloader/resource scope.

**Do not rely on `.jar` and `.war` file extensions alone to determine how an artifact runs.** An ordinary JAR may not be executable; a traditional WAR may only deploy externally rather than running via `java -jar`.

## 2. Diagram of the Two Deployment Lifecycles

~~~mermaid
flowchart LR
    subgraph A[Executable JAR]
        J[Spring Boot executable JAR] --> M[Application main]
        M --> E[Embedded Tomcat]
        E --> S[DispatcherServlet / Controllers]
    end
    subgraph B[WAR on external Tomcat]
        T[External Tomcat process] --> D[Deploy WAR / Create Context]
        D --> I[SpringBootServletInitializer]
        I --> S2[DispatcherServlet / Controllers]
    end
~~~

In both branches, requests arrive at Spring MVC's `DispatcherServlet` and then reach handlers/controllers per config. **The difference lies in which layer creates the container and who owns starting/stopping the HTTP Connector.**

An external Tomcat can host multiple WARs inside one JVM, whereas an executable JAR typically runs under a single-service-per-JVM model. Both models can run inside container images or VMs.

## 3. Comprehensive Comparison Table

| Criterion | Spring Boot Executable JAR | Spring Boot WAR on External Tomcat |
|---|---|---|
| Startup entry point | `main()` → `SpringApplication.run()` | Tomcat deploy → Servlet initializer → Spring context |
| Container bootstrap | Spring Boot configures embedded Tomcat | External Tomcat's Catalina/Host/Context |
| Artifact | Boot repackaged JAR | WAR containing `WEB-INF` |
| Webapp context path | Typically from `server.servlet.context-path` | Primarily determined by Tomcat deployment/Context |
| HTTP port | `server.port` or customizer | `server.xml` Connector / external server config |
| Thread pool/Connector | `server.tomcat.*` or embedded customizer | External Tomcat Connector/Executor |
| Servlet dependencies | Embedded Tomcat inside runnable artifact | Tomcat classes/API provided by external server |
| Upgrading Tomcat version | Bump dependency/BOM, rebuild app | Upgrade Tomcat installation/image and verify all WARs |
| Process restart | Typically stops app and embedded Tomcat together | Restarting Tomcat can affect multiple WARs |
| Redeploying one app | Replace executable JAR/image | WAR/Context redeploy, per container settings |
| Classloader/layout | Boot launcher, `BOOT-INF`, and nested libs | Webapp classloader, `WEB-INF/classes`/`WEB-INF/lib` |
| Sessions/HA | Must be designed across replicas | Must be designed across Contexts/instances |
| Operations | App/platform owns full runtime | Platform and app may split responsibilities |
| Monitoring | Boot Actuator + Tomcat/JVM metrics | External Tomcat/JMX + app metrics |
| Dual-mode support | Executable WAR can support both modes | Requires proper scope and initializer |

**Identical business code does not imply identical configuration sources.** Changing where Tomcat runs may require moving Connector-level settings to a different owner.

## 4. Components That Remain Unchanged

Whether running via `java -jar` or external WAR, Spring MVC on the Servlet stack still uses:

- `DispatcherServlet`, `HandlerMapping`/`HandlerAdapter`, Controllers.
- Filters and Servlet listeners.
- Spring `ApplicationContext` and dependency injection.
- Security filter chain if using Spring Security.
- HTTP sessions/cookies per Servlet API.
- JDBC `DataSource` or app-managed connection pools when configured.
- Request lifecycle, exception handling, validation, serialization.
- JVM heap, GC, threads, logging, and outbound connections.

Tomcat must still handle HTTP and manage Connectors/Contexts/Servlets. TLS, load balancing, session strategies, rate limits, and observability **do not vanish** simply because packaging changed.

## 5. Compatibility Among Spring Boot, Java, and Tomcat

This is the **decisive** check before building a WAR:

| Application Branch | Servlet Namespace | Typical Tomcat | Notes |
|---|---|---|---|
| Spring Boot 2.x | `javax.servlet.*` | Tomcat 9.x for Servlet 4.0 | Belongs to pre-Jakarta Java EE ecosystem |
| Spring Boot 3.x | `jakarta.servlet.*` | Tomcat 10.1.x per compatible Boot baseline | Requires Java 17+; check patch/framework |
| Spring Boot 4.x and later | Matching Jakarta Servlet APIs | Depends on each Boot version's official support matrix | Do not infer solely from version numbers |

For example, **a Boot 3.x WAR must not be deployed to Tomcat 9**: `javax.servlet` and `jakarta.servlet` are distinct namespaces. Never try to fix that by dropping a Servlet API JAR into `WEB-INF/lib`.

For Spring Boot 3.x and Tomcat 10.1, Java 17 is a common baseline; before deploying, confirm the **exact Java version required by Spring Boot, Tomcat, libraries, and the OS**. Later branches/frameworks may raise the baseline.

HTTP clients, JSP, WebSockets, JPA, and security dependencies must also align. Lock versions via BOM/dependency management and run integration tests against an **external Tomcat matching production** rather than testing embedded alone.

## 6. Creating an Illustrative Project Shared by Both Models

Assume a `shop` service providing a simple GET endpoint. Source layout:

~~~text
shop-service/
  pom.xml
  src/
    main/
      java/
        com/
          example/
            shop/
              ShopApplication.java
              GreetingController.java
      resources/
        application.properties
    test/
      java/
        ...
~~~

The examples below use **Spring Boot 3.x, Java 17, and compatible Tomcat 10.1**. The Maven file pins a specific historical version solely to demonstrate build structure; do not assume it is a safe release for the current year.

In real applications, pick a Spring Boot/Apache Tomcat version **that is still supported, vulnerability-checked, and approved**. This lesson does not guess the latest patch.

## 7. Application Main for Executable JAR Mode

File `ShopApplication.java`:

~~~java
package com.example.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {
    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
~~~

Small controller:

~~~java
package com.example.shop;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class GreetingController {
    @GetMapping("/hello")
    public String hello() {
        return "Hello from Spring Boot";
    }
}
~~~

With the MVC web starter, Spring Boot auto-configures `DispatcherServlet` alongside embedded Tomcat when run from `main()`. The controller handles `GET /hello` at Context root unless the path is changed.

**`main()` is not "Tomcat's main method"**: it boots the Spring application, and Spring builds the embedded server via matching auto-configuration.

## 8. Maven POM for Executable JAR

Structurally complete `pom.xml` example for the **lesson**, using a historical version for illustration; **update to a supported and approved version before building/deploying**:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
           https://maven.apache.org/xsd/maven-4.0.0.xsd">

    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>3.5.0</version>
        <relativePath/>
    </parent>

    <groupId>com.example</groupId>
    <artifactId>shop-service</artifactId>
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

In a typical Spring MVC setup, `spring-boot-starter-web` brings embedded Tomcat. `spring-boot-maven-plugin` creates the executable artifact via repackaging configured by parent/plugin management.

**`3.5.0` is an illustrative version number, not an instruction to deploy that release to production.** Consult release notes, support matrices, security advisories, and current dependency policies before building real projects.

You do not need to declare a separate compile dependency for the Servlet API when the starter/BOM already aligns compatibility. Never add both Jetty and Tomcat starters unless intentionally configuring a specific web server.

## 9. Building and Running the Executable JAR

Inside the sample project directory:

~~~bash
mvn clean verify
java -jar target/shop-service-1.0.0.jar
~~~

Some environments run `mvn package` for quick lab builds, yet never skip tests in release pipelines. Use the approved Maven/JDK versions.

If the app listens on default port 8080 with no custom Context path:

~~~bash
curl --fail-with-body --show-error \
  "http://127.0.0.1:8080/hello"
~~~

Expected output:

~~~text
Hello from Spring Boot
~~~

You can override the port via property, for example:

~~~bash
java -jar target/shop-service-1.0.0.jar \
  --server.port=9090
~~~

These commands are **for authorized lab/staging work**, not instructions to build or run commands inside this lesson workspace.

## 10. Structure of an Executable Spring Boot JAR

Once repackaged by the Spring Boot plugin, an executable JAR typically contains:

~~~text
shop-service-1.0.0.jar
  META-INF/
    MANIFEST.MF
  BOOT-INF/
    classes/
      com/example/shop/ShopApplication.class
      com/example/shop/GreetingController.class
      application.properties
    lib/
      spring-boot-*.jar
      spring-webmvc-*.jar
      tomcat-embed-core-*.jar
      ...
  org/springframework/boot/loader/...
~~~

This is a representative layout; launcher class names and file locations can vary across Spring Boot branches.

- **`BOOT-INF/classes`** holds application classes and resources.
- **`BOOT-INF/lib`** holds dependencies, usually including embedded Tomcat.
- **Boot launcher** sets up the classpath for nested JARs and invokes the startup class.
- **This executable JAR is not a WAR webapp structured with `WEB-INF`** for external Tomcat to auto-deploy as a Context.

Inspect with `jar tf`:

~~~bash
jar tf target/shop-service-1.0.0.jar
~~~

Check the manifest for the launcher and entry point metadata. Do not assume `Main-Class` points directly to `ShopApplication`: Spring Boot's launcher typically acts as the intermediary.

## 11. Why Not Copy an Executable JAR into `webapps`?

Standalone Tomcat deploys webapps using **WAR/Context** semantics, looking for classes/resources under `WEB-INF/classes`, `WEB-INF/lib`, `ServletContext`, and matching descriptors.

An executable Spring Boot JAR uses a different layout and is not recognized by Tomcat as a deployable webapp by default.

~~~text
Wrong expectation:
  copy shop-service.jar -> CATALINA_BASE/webapps
  and expect Tomcat to invoke SpringApplication.main(...)

Right JAR path:
  java -jar shop-service.jar

Right external Tomcat path:
  build shop-service.war and deploy that WAR
~~~

Do not "fix" this simply by renaming `.jar` to `.war`. **Packaging determines classpath/resource layout, bootstrap, and dependency scope**, not just the file extension.

## 12. Converting the Project to a Deployable WAR

To deploy a Spring Boot Servlet application onto external Tomcat, coordinate:

1. Change Maven `packaging` from `jar` to `war`.
2. Set the appropriate dependency scope on the Tomcat starter so **external Tomcat supplies the Servlet container**.
3. Add a bootstrap path for the external servlet container via `SpringBootServletInitializer`.
4. Build the WAR with classes/dependencies/web resources in the proper layout.
5. Verify Servlet/Jakarta namespace and JDK/Tomcat version compatibility.
6. Deploy the WAR to the Context path managed by external Tomcat.
7. Move HTTP Connector-level settings from embedded app config to external Tomcat.
8. Run integration tests on real external Tomcat or an equivalent environment.

If the application does not use the Servlet stack (e.g., WebFlux on Netty-only), **do not blindly apply the servlet WAR pattern**; evaluate framework/server deployment models first.

## 13. `SpringBootServletInitializer` Is the Bootstrap Bridge

In a WAR deployment, external Tomcat manages the Servlet lifecycle. Spring Boot needs a hook to register its Spring `ApplicationContext` and Servlets/filters into that Context.

Example startup class supporting both executable execution and external Tomcat:

~~~java
package com.example.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.builder.SpringApplicationBuilder;
import org.springframework.boot.web.servlet.support.SpringBootServletInitializer;

@SpringBootApplication
public class ShopApplication extends SpringBootServletInitializer {

    @Override
    protected SpringApplicationBuilder configure(
            SpringApplicationBuilder application) {
        return application.sources(ShopApplication.class);
    }

    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
~~~

- When running `java -jar` on a compatible executable artifact, `main()` boots Spring Boot and embedded Tomcat.
- When deployed as a WAR into external Tomcat, the container invokes the Servlet initializer and `configure(...)` registers the configuration source.
- `@SpringBootApplication` still defines the scan/configuration root.
- Never call `tomcat.start()` manually on the WAR path: external Catalina owns server lifecycle.
- Avoid maintaining two completely divergent bootstrap configs unnecessarily, which risks duplicate Spring contexts or conflicting Servlet registrations.

This class **cannot fix version mismatches**. If the WAR uses `jakarta` Servlet APIs while the container supports only `javax`, having an initializer still fails deployment.

## 14. Maven POM for a WAR Deployed to External Tomcat

Converting the same app to WAR using the Spring Boot Maven plugin:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
           https://maven.apache.org/xsd/maven-4.0.0.xsd">

    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>3.5.0</version>
        <relativePath/>
    </parent>

    <groupId>com.example</groupId>
    <artifactId>shop-service</artifactId>
    <version>1.0.0</version>
    <packaging>war</packaging>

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
            <artifactId>spring-boot-starter-tomcat</artifactId>
            <scope>provided</scope>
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

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-war-plugin</artifactId>
                <configuration>
                    <failOnMissingWebXml>false</failOnMissingWebXml>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
~~~

**Differences from the JAR POM:** `<packaging>war</packaging>` and `spring-boot-starter-tomcat` with scope `provided`. Setting `failOnMissingWebXml` explicitly states no `web.xml` is needed in modern Servlet-initializer setups.

In Maven, declaring `spring-boot-starter-tomcat` directly overrides its transitive scope from `starter-web` so the external container supplies the Tomcat runtime; direct declaration preserves BOM version management. If dependencies change, check the **effective dependency tree** and final WAR contents, not only the POM.

As with the JAR example, version `3.5.0` is purely illustrative; substitute an approved version for real projects.

## 15. Why Must the Tomcat Dependency Be `provided`?

When deploying a WAR, **external Tomcat already supplies Catalina, Connector, and Servlet container runtime classes**. If a WAR attempts to bundle and boot a second Tomcat inside its Context, classloader/API or lifecycle collisions can occur.

`provided` scope means the dependency is available for compilation/testing, yet in standard WAR deployment is excluded from `WEB-INF/lib` so the external container does not treat it as an ordinary webapp library.

When the Spring Boot Maven plugin builds an **executable WAR**, `provided` dependencies may be placed inside **`WEB-INF/lib-provided`**. The Boot launcher uses them for standalone `java -jar` runs, while external Tomcat **does not add `WEB-INF/lib-provided` to the standard webapp classpath**, relying on its own container runtime instead.

~~~text
External Tomcat:
  Tomcat runtime from CATALINA_HOME/lib
  + WEB-INF/classes and WEB-INF/lib from WAR
  - Does not load WEB-INF/lib-provided as standard webapp libraries

java -jar executable WAR:
  Boot launcher
  + WEB-INF/classes
  + WEB-INF/lib
  + WEB-INF/lib-provided
  -> embedded Tomcat is used when self-executing
~~~

**This is the most subtle yet critical detail of executable WARs.** Without understanding dependency scopes, an app may run cleanly with `java -jar` while failing on external Tomcat, or vice versa.
## 16. Structure of Deployable WAR vs. Executable WAR

A WAR repackaged by the Spring Boot Maven plugin typically has this representative layout:

~~~text
shop-service-1.0.0.war
  META-INF/
    MANIFEST.MF
  WEB-INF/
    classes/
      com/example/shop/ShopApplication.class
      com/example/shop/GreetingController.class
      application.properties
    lib/
      spring-boot-*.jar
      spring-webmvc-*.jar
      ...
    lib-provided/
      tomcat-embed-core-*.jar
      ...
  org/springframework/boot/loader/...
~~~

Distinguish the two roles:

- **External Tomcat deployment:** deploys a standard WAR webapp using `WEB-INF/classes` and `WEB-INF/lib`, with Servlet container classes supplied by Tomcat.
- **Executable WAR via `java -jar`:** Spring Boot launcher loads app libraries **plus** provided libraries packaged in the separate directory to start the embedded runtime.
- **Plain WAR without Boot launcher/repackaging:** deploys to external Tomcat, yet cannot run via `java -jar`.

Loader names and details vary by plugin version. This model holds for common Spring Boot executable WAR builds; **always inspect the actual built artifact**.

## 17. Inspecting Artifact Contents After Build

Do not trust `BUILD SUCCESS` alone. Inspect the JAR/WAR in staging:

~~~bash
mvn clean verify
jar tf target/shop-service-1.0.0.war
~~~

Confirm essential entries such as `WEB-INF/classes/`, `WEB-INF/lib/`, and in executable WARs `WEB-INF/lib-provided/` when `provided` is configured accurately.

Verification checklist:

1. Confirm `war` packaging from POM/effective build.
2. Verify artifact name and manifest entries.
3. Confirm `ShopApplication` sits in the expected classpath path.
4. Confirm Spring Framework/Spring Boot dependencies reside in `WEB-INF/lib`.
5. Confirm embedded Tomcat runtime is absent from `WEB-INF/lib` as a regular webapp library when targeting external deployment.
6. If `java -jar` execution on the WAR is intended, verify launcher manifest and provided libraries.
7. Confirm no conflicting `javax.servlet-api` and `jakarta.servlet-api` JARs coexist.
8. Record Spring Boot, Tomcat, Java versions, and artifact checksum/SBOM.

Mis-scoped libraries or an accidentally bundled Servlet API often fail at deployment time rather than compile time.

## 18. Gradle: `bootJar`, `bootWar`, and `providedRuntime`

In Gradle, the Spring Boot plugin separates executable JAR (`bootJar`) from executable WAR (`bootWar`). **Groovy DSL illustration for Java/Spring Boot 3.x**:

~~~groovy
plugins {
    id 'java'
    id 'war'
    id 'org.springframework.boot' version '3.5.0'
    id 'io.spring.dependency-management' version '1.1.7'
}

group = 'com.example'
version = '1.0.0'

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    providedRuntime 'org.springframework.boot:spring-boot-starter-tomcat'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
}

tasks.named('test') {
    useJUnitPlatform()
}
~~~

Versions are strictly for learning the mechanism and **must be updated per support/security policy** before real usage. Gradle and framework plugin versions must match cleanly.

Command in a lab project:

~~~bash
./gradlew clean test bootWar
~~~

For executable JAR projects, use the `java` plugin with the Spring Boot plugin and `bootJar`, omitting the `war` plugin if not building a WAR.

**`providedRuntime` is essential** when needing a deployable and executable WAR: the web server runtime is withheld from external container webapp libraries while still packaged for executable WAR self-runs.

This lesson does not ask you to run Gradle in the lesson workspace; commands above are for an authorized separate lab project.

## 19. Running an Executable WAR Directly

Once the WAR is repackaged by the Spring Boot plugin with provided Tomcat libraries in place:

~~~bash
java -jar target/shop-service-1.0.0.war \
  --server.port=8081
~~~

Verify with:

~~~bash
curl --fail-with-body --show-error \
  "http://127.0.0.1:8081/hello"
~~~

Here **the application owns the embedded Tomcat process** despite the `.war` extension: it uses `main()`, the Boot launcher, and packaged libraries.

Contrast with deploying the same WAR to external Tomcat:

- Port 8081 is set by the embedded server.
- JVM is launched by `java -jar`.
- Tomcat runtime is the packaged embedded dependency inside the artifact.
- Context path is controlled by application embedded config.
- The Boot framework manages the embedded web server lifecycle.

**Dual execution does not guarantee identical settings in both modes.** Test both `java -jar` and external WAR deployment if your product supports both.

## 20. Deploying a WAR to External Tomcat: Sequence

Assuming external Tomcat and the JVM match the Spring Boot app, and Connector/firewall rules are approved by the platform team:

1. Identify exact `CATALINA_HOME`, `CATALINA_BASE`, and instance owner.
2. Verify Java and Tomcat versions match the WAR's Servlet namespace.
3. Confirm Connector/Host/Context deployment policy.
4. Build the WAR from an approved build pipeline.
5. Verify checksum/dependencies and `SpringBootServletInitializer`.
6. Deploy via CD pipeline, least-privilege Tomcat Manager, or `appBase` per policy.
7. Monitor deployment logs and Spring `ApplicationContext` initialization.
8. Wait for readiness; Tomcat process active alone is insufficient.
9. Run smoke tests against the exact hostname and Context path.
10. Measure HTTP errors, latency, memory, JDBC pool, and sessions after deploy.

Example on an **authorized Tomcat lab host**:

~~~bash
cp target/shop-service-1.0.0.war \
  "$CATALINA_BASE/webapps/shop.war"
~~~

If Tomcat uses auto-deployment, `shop.war` usually maps to Context `/shop`. Still, `deployOnStartup`, `autoDeploy`, Host config, Context descriptors, and file permissions can alter this. **Never hot-copy a WAR blindly onto production** while old instances are serving live requests.

Never leave Tomcat Manager credentials in shell history or CI logs.

## 21. Application URL and Context Path When Deploying a WAR

With the same Controller:

~~~java
@GetMapping("/hello")
public String hello() {
    return "Hello from Spring Boot";
}
~~~

The two modes can yield different URLs:

~~~text
Executable JAR:
  server.servlet.context-path=/
  http://127.0.0.1:8080/hello

External Tomcat:
  WAR deployed as shop.war
  http://127.0.0.1:8080/shop/hello
~~~

With external Tomcat, **Context path is normally dictated by Tomcat's deployment** (WAR filename, Context descriptor/Host config), not by `server.servlet.context-path` inside an app attempting to control an external server's Context.

For root Context, you may deploy `ROOT.war` or configure a descriptor per policy. Never accidentally deploy the same WAR under two Context paths, spinning up duplicate application contexts, background schedulers, and DB pools.

Behind a reverse proxy, public paths also depend on rewrites/forwarded headers. HTTP 404 may be a mapping mismatch rather than an uninitialized Controller.

## 22. Who Owns the HTTP Connector?

On the executable JAR path, for instance:

~~~properties
server.port=8080
server.tomcat.threads.max=200
server.tomcat.threads.min-spare=20
server.tomcat.max-connections=8192
~~~

These properties usually affect **embedded Tomcat** created by Spring Boot, where supported by the framework/version and not overridden by customizers.

On the external Tomcat WAR path, the Connector is created **first by Tomcat**. Equivalent parameters on the external server:

~~~xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    maxThreads="200"
    minSpareThreads="20"
    maxConnections="8192"
    connectionTimeout="20000" />
~~~

Values are illustrative. With a shared Executor, Connector `maxThreads` may be ignored; inspect the Executor instead.

**Common mistake:** changing `server.port` in the WAR expecting external Tomcat's port to change. The WAR does not own listening sockets/Connectors; the server operations team must adjust external config.

## 23. Which Spring Boot Properties Still Take Effect?

Not all application properties lose effect when switching to an external Tomcat WAR:

| Group | Executable JAR | External WAR |
|---|---|---|
| Spring bean/custom configuration | Applies via Spring `Environment` | Generally still applies |
| Database/HTTP client configuration | App/framework | App/framework, unless using container resources |
| Controller routes, serialization | Spring MVC | Spring MVC |
| `server.port` | Configures embedded Connector | External server manages port |
| `server.tomcat.threads.*` | Embedded Tomcat | External Connector/Executor |
| `server.ssl.*` | Embedded TLS configuration | External Tomcat/proxy TLS |
| `server.servlet.context-path` | Embedded Context path | External deployment Context path |
| `server.shutdown=graceful` | Framework manages embedded server | Does not control external Tomcat's Connector |
| Cookie/session settings | Interacts with embedded Context | Check precedence against container config |
| Actuator health/business logic | Spring app | Spring app, per Context and exposure |

Maintain an **effective configuration ownership** table: who owns each setting, which file/property runtime reads, precedence, and verification method. Avoid conflicting dev/prod profiles lacking integration tests.

## 24. Classloaders in External WAR vs. Boot Launcher

A Spring Boot executable JAR uses a launcher to load nested dependencies under `BOOT-INF`. An external WAR's webapp classloader typically loads:

~~~text
WEB-INF/classes
WEB-INF/lib/*.jar
~~~

Tomcat container classes and the Servlet API come from the external server; `WEB-INF/lib-provided` is excluded from the standard webapp classpath.

Risks:

- Mixing `javax.servlet` and `jakarta.servlet`.
- Duplicate dependencies between `CATALINA_HOME/lib` and `WEB-INF/lib`.
- JDBC drivers/logging libraries existing only in an older server `lib`.
- Class shadowing, `ClassCastException`, `NoSuchMethodError`.
- Missing or version-mismatched JSP/TLD/EL/Jakarta WebSocket modules.
- Thread context classloaders and background executors pinning old WAR classes across redeploys.
- Resource scanning differences between nested JARs and WAR layouts.

**Never "fix" classloading errors by dumping every JAR from the embedded app into Tomcat's `lib`.** That affects every WAR; inspect the dependency tree and classloader ownership first.

## 25. JNDI DataSource on External Tomcat

External containers commonly manage Context/Server-level JNDI Resources per platform policy.

Example **Resource excerpt inside Tomcat Context configuration**:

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
        password="EXAMPLE_NOT_A_REAL_SECRET"
        maxTotal="30"
        maxWaitMillis="3000" />
</Context>
~~~

Inside the Spring Boot WAR:

~~~properties
spring.datasource.jndi-name=java:comp/env/jdbc/OrdersDB
~~~

With an executable JAR, the app normally constructs its DataSource from `spring.datasource.url` and a pool library; **the JNDI Resource above does not exist automatically** unless embedded naming is configured.

Verify:

- JDBC driver sits in the classloader visible to the Resource factory.
- Avoid accidentally creating **two pools** (container pool plus app pool).
- Total connection budget when multiple Contexts/nodes share the DB.
- Least-privilege secret injection—never commit real passwords.
- Resource cleanup at undeploy/stop.
- Pool active/idle/borrow waits and slow SQL metrics.

`javax.sql.DataSource` remains a Java SE API in the `javax` namespace even when Servlets use `jakarta`.

## 26. Servlet/Filter/Listener and Security Filters

Web application context components must initialize accurately on WAR deploy:

- Spring MVC `DispatcherServlet`/Controller routing.
- Spring Security filter chain if used.
- Request logging/tracing, encoding, CORS/CSRF policies.
- Servlet listeners and Jakarta Servlet callbacks.

Spring Boot's Servlet initializer bootstraps most components per config. Still, if an app also has `web.xml`, `ServletContainerInitializer`s, container Valves, or custom registrations, check for duplicate registrations and ordering.

Error symptoms:

- Two Filters running twice, double-processing requests.
- Security chain skipped due to changed URL mappings.
- Endpoints unintentionally exposed after Context path changes.
- CSRF/CORS behaving differently behind a proxy.
- Filter still importing `javax.servlet` in a Boot 3.x app.

Run **HTTP security integration tests against external Tomcat**, not only embedded unit tests.

## 27. Actuator, Health Checks, and Management Endpoints

Spring Boot Actuator belongs to the **Spring application** given proper dependencies/config; deploying as a WAR does not strip its handlers. URLs combine Context path and management base path.

Example for an app at `/shop`, with endpoints exposed per config:

~~~text
GET http://tomcat.internal:8080/shop/actuator/health
GET http://tomcat.internal:8080/shop/actuator/health/liveness
GET http://tomcat.internal:8080/shop/actuator/health/readiness
~~~

Liveness/readiness may require enabling probes/health groups depending on version. Do not assume they are exposed automatically.

Notes:

- Health 200 does not prove all business operations succeed.
- If the app sits at `/shop`, probing `/actuator/health` at ROOT can 404 even when the app is healthy.
- Separate liveness (restart?) from readiness (receive traffic?) to prevent DB-outage restart storms.
- Protect sensitive management endpoints like `env`, `heapdump`, `configprops`, `threaddump`, `loggers`.
- If the app configures a separate management port, **do not assume an external WAR can spawn another embedded server**. Check framework support/limits on external containers.
- When one Tomcat hosts multiple WARs, probe readiness per Context rather than ROOT alone.
- Monitor both the Tomcat process and per-application HTTP SLIs.

## 28. Sessions and Releasing Multiple WARs

A WAR on external Tomcat does not automatically replicate sessions or preserve continuity on node failure. If `HttpSession` holds login/cart data across multiple instances, you need:

- LB sticky routing or an appropriate session store.
- Tomcat session replication manager when configured.
- External session store via framework/library.
- Minimizing session state by storing durable order state in a DB.

When rolling out multiple WAR versions:

- Session objects can differ in `serialVersionUID` or class layout.
- Security principals/contexts/session attributes may change.
- Browsers hold cookies for sessions that fail to deserialize.
- `JvmRoute`/affinity may point to a drained node.
- Logout/invalidation needs clear semantics.

**External WAR deployment does not automatically protect users from re-login.** Run crash/rollback/failover tests matching your topology.

## 29. Logging and JVM Diagnostics in Both Modes

| Source | Executable JAR | External WAR |
|---|---|---|
| Spring app logs | Stdout or app logging framework | Container stdout/log config combined with app framework |
| Tomcat startup logs | Embedded startup logs | Catalina/JULI/instance logs |
| Access logs | Boot/embedded Tomcat properties | External `AccessLogValve` |
| GC/JFR | Executable JAR's JVM | External Tomcat's JVM (possibly shared by multiple WARs) |
| Thread dump | Threads of one service JVM | Threads of Tomcat and all WARs |
| Heap dump | Contains one app and its libraries | Can contain data from multiple webapps |
| Metrics | Spring Actuator/JVM/Tomcat | Tomcat JMX + per-Context app metrics |

Do not expect `catalina.out` in an executable JAR. Nor assume Spring logs inside a WAR appear in the exact same location as a JAR.

When capturing heap/thread dumps on external Tomcat, remember they **can hold sessions/tokens/data across multiple applications**. Enforce access permissions, encryption, and retention policies.

## 30. TLS and Reverse Proxies When Deploying a WAR

With embedded JARs, TLS can live in Spring Boot properties or terminate at proxy/ingress.

With external WARs, TLS Connectors/`SSLHostConfig` are usually managed by the platform team on Tomcat/proxies:

~~~text
Browser -- HTTPS --> Ingress / reverse proxy
                        |
                        v
                External Tomcat :8080/8443
                        |
                   Host /shop Context
                        |
                Spring DispatcherServlet
~~~

Verify:

1. Certificates, hostnames, SNI, and TLS versions at the exact termination point.
2. Proxy never accepts client-supplied `X-Forwarded-*` as trusted data.
3. `RemoteIpValve`/framework proxy handling has an accurate trust list.
4. Post-login redirects preserve HTTPS scheme and exact Context path.
5. Session cookie `Secure`, `HttpOnly`, and `SameSite` match policy.
6. Backend ports are unreachable outside authorized networks.
7. Health checks send accurate `Host` header/Context.
8. Proxy→Tomcat across untrusted networks uses TLS/mTLS per threat model.

HTTP redirects after switching to WAR require inspecting proxy/Connector headers and trust boundaries—**never fix them by disabling `Secure` cookies or TLS verification**.
## 31. Startup, Shutdown Lifecycle, and Process Ownership

**Executable JAR or directly run executable WAR:**

~~~text
OS / container runtime
    |
    v
java -jar app.jar (or executable app.war)
    |
    v
SpringApplication.run()
    |
    v
Embedded Tomcat startup
    |
    v
Application ready → receives traffic
    |
    v
SIGTERM / graceful shutdown → stop web server → JVM exit
~~~

**WAR on external Tomcat:**

~~~text
OS / service manager
    |
    v
Tomcat Catalina startup
    |
    v
Host deploys WAR → SpringBootServletInitializer
    |
    v
Spring ApplicationContext → DispatcherServlet ready
    |
    v
Request traffic
    |
    v
WAR undeploy / Tomcat stop → contextDestroyed / Spring cleanup
~~~

When external Tomcat hosts multiple WARs, one server restart affects every Context. Undeploying a single WAR normally keeps the JVM alive, yet risks classloader/thread leaks if the app skips cleanup.

Never assume `server.shutdown=graceful` inside a WAR controls stopping/starting external Tomcat Connectors. For clean draining, coordinate **readiness, LB membership, in-flight requests, WebSocket/long polling, Tomcat service lifecycle**, and platform-owned shutdown grace periods.

## 32. Multiple WARs Sharing a JVM: Benefits and Blast Radius

External Tomcat example:

~~~text
One Tomcat JVM
  /shop      Spring Boot WAR A
  /catalog   Spring Boot WAR B
  /admin     Legacy WAR C
~~~

Contexts isolate parts of classloaders/web resources while sharing:

- JVM heap, GC, metaspace, and thread scheduling.
- OS process/container resources.
- HTTP Connector and potentially a shared Executor.
- Common libraries/container resources placed in `CATALINA_HOME/lib`.
- Runtime security patch cadence.
- Tomcat service restart windows.

Pros: one platform team manages the server, potentially cutting JVM count and simplifying shared configs.

Cons:

- One WAR with a memory leak or traffic spike can stall the JVM/LB for all.
- A restart for WAR A disrupts WAR B/C.
- A classloader/JNDI/resource misconfiguration can impact sibling apps.
- Diagnostic heap dumps/logs mix data across multiple teams.

Separate executable JARs per service provide **stronger process-level isolation**, trading off higher total JVM count, memory overhead, observability footprint, and artifact management.

## 33. Who Owns Tomcat and JDK Patching?

| Task | Executable JAR / Direct Executable WAR | External Tomcat WAR |
|---|---|---|
| Tomcat CVE | App/platform bumps `tomcat-embed-*` dependencies and rebuilds image | Platform upgrades Tomcat installation/image |
| Spring Boot/Spring Framework CVE | App team bumps framework dependencies | App team bumps WAR dependencies |
| Java/JDK security | Owner of runtime image/launcher | Owner of Tomcat server JVM |
| HTTP Connector hardening | App config/framework customizers | External `server.xml`, platform configs |
| Session/JNDI config | App/framework or separate integration | Split between app and platform |
| TLS certificate rotation | Embedded Connector or proxy | External Connector or proxy |
| Release rollback | App artifact/image | WAR artifact; potentially external server config |
| Shared classloader audit | App dependency graph | App dependencies plus external `lib` |

Key takeaway: **upgrading the external Tomcat server does not patch Spring Boot dependencies inside the WAR**, and **bumping the Spring Boot parent inside a WAR does not upgrade an installed external Tomcat**.

With dual-mode executable WARs, **one build can run on two different Tomcat versions**:

- Under `java -jar`, it runs the packaged embedded Tomcat dependency.
- Deployed to external Tomcat, it runs the external server's Tomcat runtime.

Never record a single `Tomcat version` field across modes without specifying deployment mode. Distinguish artifact SBOM/inventory from runtime inventory.

## 34. JSP, Static Content, and Multipart Uploads

When switching JAR → WAR or back, do not test only JSON controllers:

- JSP and taglibs may need Jasper, a JSP compiler, and matching web resource layouts.
- Executable JARs with JSP have distinct limits/support compared to WARs depending on Spring Boot/Tomcat versions; verify directly.
- Static files can live in Spring Boot `classpath:/static/` or resource handlers; WARs can also use a webapp document root.
- `ServletContext.getRealPath()` may return `null` or unstable paths for packaged resources.
- Multipart uploads require size limits, temp directories, and cleanup.
- Never store user uploads inside a deployed WAR or `work`/`temp` as durable storage.
- When external Tomcat unpacks a WAR, physical paths can be wiped and recreated on deploy.
- If the app relies on `WEB-INF`, test resource resolution using the actual built artifact.

Verify templates/JSP resources copy into the exact Maven WAR layout. Never inject incompatible Tomcat/Jasper JARs just to "fix 404s."

## 35. Deployment Pipelines: Two Distinct Flows

Typical executable JAR pipeline:

~~~mermaid
flowchart TD
    S[Source + tests] --> B[Build executable JAR]
    B --> C[SBOM / image / signature]
    C --> D[Deploy app replicas]
    D --> E[Startup/readiness]
    E --> F[Canary + HTTP SLI]
~~~

Typical external WAR pipeline:

~~~mermaid
flowchart TD
    S[Source + tests] --> B[Build deployable WAR]
    B --> C[Check WAR layout and API compatibility]
    C --> D[Deploy WAR to approved Tomcat instance]
    D --> E[Context readiness / smoke tests]
    E --> F[Canary + Tomcat/application SLI]
~~~

In both:

1. Builds must be reproducible with pinned dependency versions.
2. Keep secrets out of artifacts.
3. Run SBOM/CVE checks per policy.
4. Run unit, integration, and security tests.
5. Build once and promote artifacts across environments where appropriate.
6. Separate environment configs/secrets; never rebuild just to rotate a password.
7. Run canary/rolling rollouts with health checks and fallbacks.
8. Keep clear checksums/artifact versions for rollback.
9. Verify session/DB schema compatibility across mixed-version windows.
10. Monitor HTTP success rates, p95/p99, and business metrics, not just process liveness.

An external Tomcat platform hosting multiple WARs must schedule deploys so they do not overwhelm Connectors/GC or fire duplicate background schedulers simultaneously.

## 36. Testing Strategy for Both Execution Modes

Include at least two levels of testing:

**Unit/application-level tests:** verify Controllers/Services/Security independently of packaging mode.

**Deployed HTTP integration tests:** verify the built artifact after boot/deploy, covering Context paths, cookies, authentication, datasources, forwarded headers, TLS, sessions, and shutdown.

| Test | Executable JAR | External WAR |
|---|---|---|
| `GET /hello` | `/hello` if root Context | `/shop/hello` if `shop.war` |
| Boot startup | `java -jar` and app readiness | Tomcat starts Context and Spring initializer |
| HTTP port | Application config | External Connector config |
| Servlet namespace | Dependency/runtime check | External Tomcat API compatibility |
| Cookie `Path` | Per embedded Context | Per external Context deployment |
| Security filter chain | Application registration | Exact mapping and order on WAR deploy |
| JNDI resources | Only if configured separately | External Context Resource |
| TLS/forwarding | Embedded/proxy | External Connector/proxy |
| Session failover | Replica/store/affinity strategy | Cluster/store/affinity strategy |
| Shutdown | JVM/Boot graceful lifecycle | WAR undeploy/Tomcat stop policy |
| Logs/JMX | App JVM/embedded server | Tomcat JVM and per-Context |
| Rollback | Artifact/image version | WAR plus external server compatibility |

Running `@SpringBootTest` alone does not guarantee a WAR deploys onto external Tomcat. Run an HTTP test inside a matching external container before release.

## 37. Practice A: Executable JAR from the Same Source

**Goal:** confirm Spring Boot starts embedded Tomcat itself and owns the port.

1. Create a lab project with the JAR POM from section 8 and Application/Controller classes from section 7.
2. Pick an organization-approved Spring Boot patch and check the JDK.
3. Build, run tests, and package.
4. Check `jar tf ...jar` shows `BOOT-INF/classes` and `BOOT-INF/lib`.
5. Run with `java -jar` on an authorized local/staging host.
6. Call `/hello` over HTTP and record status/body.
7. Override `--server.port=9090`; confirm the new port binds.
8. Inspect startup logs and process ID.
9. Send an orderly stop signal and verify clean exit.
10. Document artifact/config types and Connector owner.

Example commands:

~~~bash
mvn clean verify

java -jar target/shop-service-1.0.0.jar \
  --server.port=9090
~~~

In another terminal:

~~~bash
curl --fail-with-body --show-error \
  "http://127.0.0.1:9090/hello"
~~~

Never run load tests or open public ports on production machines for this exercise.

## 38. Practice B: Deploy the Same App as a WAR

**Goal:** confirm external Tomcat creates the Context and `SpringBootServletInitializer` bootstraps the app.

1. Update the Application class to extend `SpringBootServletInitializer` as in section 13.
2. Use the WAR POM from section 14 with `provided` scope on the Tomcat starter.
3. Build `mvn clean verify`.
4. Confirm the WAR contains `WEB-INF/classes`, `WEB-INF/lib`, and `WEB-INF/lib-provided` under executable repackaging.
5. Verify external Tomcat/JDK supports the Servlet API version.
6. Deploy the WAR as `shop.war` onto staging Tomcat via approved workflow.
7. Read both deployment logs and Spring Boot startup logs, not only process status.
8. Call `GET /shop/hello` over the platform-configured Connector.
9. Change `server.port` inside the WAR: **confirm it does not alter the external server's Connector**.
10. Test app readiness and security filters under the Context.
11. Undeploy the WAR safely and verify clean application teardown.
12. Record classloader/Context path/Connector owner.

Example HTTP test:

~~~bash
curl --fail-with-body --show-error \
  "http://127.0.0.1:8080/shop/hello"
~~~

Loopback HTTP is for learning only; public production traffic must use HTTPS/TLS and proxies per policy.

## 39. Practice C: Verifying a Dual-Mode Executable WAR

**Goal:** run the exact same WAR artifact via the Boot launcher or external Tomcat without conflating the two modes.

1. Keep both `SpringBootServletInitializer` and `main()` in the Application class.
2. Build an executable WAR using the Spring Boot plugin with Tomcat dependency `provided`.
3. Run `java -jar ...war --server.port=9091` in staging.
4. Call `/hello` through the embedded Context.
5. Stop the process to free resources.
6. Deploy **that exact same WAR artifact** onto an authorized staging external Tomcat.
7. Call `/shop/hello` under the external deployment's Context path.
8. Compare classpath, Tomcat version, process owner, port/config sources, and logs.
9. Test security filters, session cookies, TLS/proxies, and JNDI DataSources in both modes.
10. Document which behaviors are shared vs. mode-dependent.

Specifically: **dual-executable capability is confirmed only after both tests succeed**. A WAR that deploys externally does not prove it includes the Boot launcher, and a WAR that runs directly does not guarantee external deployment avoids Servlet API conflicts.

## 40. Troubleshooting: App Fails to Start or Returns 404

| Symptom | Common Causes | Investigation Path |
|---|---|---|
| `java -jar app.jar` lacks `Main-Class` | Missing repackage plugin/manifest config | `jar tf`, manifest, build plugin config |
| WAR refuses `java -jar` | Plain WAR missing Boot launcher/provided libs | Inspect `WEB-INF/lib-provided` and manifest |
| External Tomcat reports deployment failure | Incompatible Servlet namespace/JDK/classloader | Startup logs, Tomcat/JDK/support matrix |
| `ClassNotFoundException: javax.servlet...` | Boot/framework and Tomcat use different namespaces | Migrate or align compatible runtime |
| `ClassNotFoundException: jakarta.servlet...` | Old runtime/API or wrong dependency scope | Effective dependency tree and container version |
| `NoSuchMethodError` | Servlet/Spring/Tomcat JAR conflicts | Classloader ownership, version alignment |
| JAR works yet WAR 404s | Wrong Context path or broken Servlet bootstrap | `SpringBootServletInitializer`, WAR name |
| Controller 404s at root | WAR deployed under `/shop` | Call `/shop/hello` and check Host |
| WAR port ignores `server.port` | External Connector owns the port | `server.xml`, platform config |
| JNDI `NameNotFoundException` | Resource exists only in another environment | Context Resource, naming setup |
| JSP 500/404 | Misplaced/mismatched Jasper/TLD/resources | WAR layout, JSP compiler logs |
| Spring Security filter skipped | Filter registration/URL mapping | External HTTP security tests |
| Multiple schedulers fire simultaneously | WAR deployed to two Contexts or duplicate listeners | Context list, startup logs |
| Tomcat runs yet WAR failed | Process-level check was too shallow | Context deployment/readiness |
| Restarting WAR loses logins | Local session state/compatibility | Session strategy/affinity, rolling plan |
| Threads/metaspace grow across redeploys | Background threads/classloader leaks | Tomcat logs, thread dumps/JFR |
| Redirects emit `http` instead of `https` | Broken proxy headers/trust/scheme | `RemoteIpValve`, trusted proxy config |
| Metrics empty on WAR | Wrong Actuator path/exposure/mgmt port | Context path and endpoint security |

**Diagnostic order:** identify artifact type → Tomcat/JDK versions → startup/bootstrap → Context/Host mapping → HTTP endpoint → dependencies/security filters → metrics. Never fix issues by stuffing Servlet API JARs into every folder.

## 41. Troubleshooting: Production Resource and Security Issues

Some problems surface only in external deployments:

**Spiking connection pools:** external Tomcat hosts multiple Contexts or duplicate WAR deployments, each spinning up its own JDBC pool. Audit JNDI vs. app-managed datasources and compute the total connection budget.

**Classloader leaks on redeploy:** schedulers/executors, JDBC drivers, `ThreadLocal`s, or static callbacks from an old WAR pin old classes; heap/metaspace climbs across redeploys. Verify shutdown cleanup and Tomcat memory leak warnings.

**Security drift across environments:** embedded runs on loopback while external sits behind a reverse proxy; mishandling trusted forwarded headers can corrupt redirects, cookies, or IP audits.

**Runtime patch drift:** the WAR updates Spring Boot dependencies yet external Tomcat stays on a vulnerable build; or external Tomcat upgrades while the WAR carries old Spring libraries. Maintain two separate inventories.

**Multiple WARs in one process:** one heap dump can expose data across multiple apps; diagnostic access and permissions must match the shared-JVM threat model.

**App slows after migration:** compare thread pools, CPU limits, GC, Context initialization, Servlet filters, and JDBC pools. Never claim "WAR is slower than JAR" without a controlled like-for-like benchmark.

## 42. Choosing JAR vs. WAR by Context

| Context | Usually Better Fit | Conditions |
|---|---|---|
| Spring Boot microservice with dedicated image/version | Executable JAR | Team owns embedded Tomcat versions, config, and patches |
| Platform standardized on external Tomcat and WAR deployments | Deployable WAR | Compatible JDK/Servlet namespace and proper initializer |
| Must run both standalone and in external containers | Executable WAR | Test both modes, manage provided libs and config split |
| Legacy WAR with heavy JSP/JNDI/Realm customizations | May stay external WAR | Inventory runtime assumptions and migration cost |
| Independent app releases with minimal shared failure domain | Typically executable JAR/service-per-JVM | Trades higher JVM/operational footprint |
| Platform owner centralizes TLS/Connectors/threads | External Tomcat or managed proxy/runtime | Clear split of responsibilities |
| Per-service autoscaling | Executable JAR/embedded usually easier | Session strategy and DB connection budget must align |
| One JVM required to host multiple Contexts per policy | External Tomcat can work well | Must contain shared resource interference |

Neither model is universally superior. **Choose based on ownership, SLOs, deployment pipelines, compatibility, isolation, security, and incident response**, not merely file extensions.

## 43. Pre-Release Production Checklist

- [ ] Clearly identified target: executable JAR, external WAR, or dual-mode executable WAR.
- [ ] Spring Boot, Servlet/Jakarta API, JDK, and Tomcat versions are compatible.
- [ ] Selected supported and approved Spring Boot/Tomcat versions, removing demo versions.
- [ ] WAR includes `SpringBootServletInitializer` and clean bootstrap.
- [ ] `spring-boot-starter-tomcat` uses `provided`/`providedRuntime` if targeting external Tomcat.
- [ ] Inspected WAR `WEB-INF/classes`, `WEB-INF/lib`, and `WEB-INF/lib-provided` for dual executable support.
- [ ] Not confusing Boot executable JAR `BOOT-INF` with deployable WAR `WEB-INF`.
- [ ] Not packaging Servlet API/Tomcat runtime duplicating the external container via wrong scope.
- [ ] Explicitly documented who owns HTTP port, Connector threads, TLS, proxy headers, and Context path.
- [ ] Embedded Spring Boot properties are not misapplied to tune an external Connector.
- [ ] JNDI/DataSource, JDBC drivers, and connection pools are designed and verified cleanly.
- [ ] No unintended duplicate app instances/Contexts from the same WAR.
- [ ] Session cookies, auth, CSRF, and authorization tested through external URLs.
- [ ] Session continuity strategy exists for rolling deploys/failovers.
- [ ] Actuator liveness/readiness configured and secured per Context/Host.
- [ ] Logs, JVM GC/JFR, Tomcat JMX, and HTTP SLIs have clear collection sinks.
- [ ] JSP/WebSocket/static resources/multipart uploads tested if used.
- [ ] Graceful shutdown/drain, in-flight requests, and resource cleanup tested.
- [ ] Tomcat/JDK security patch ownership clear for both embedded and external modes.
- [ ] SBOM/dependency scans run separately on artifacts and runtime images/servers.
- [ ] Build, tests, deploy, and rollback automated—no manual hot copies.
- [ ] Canary and smoke tests verify the promoted artifact over its real URL.
- [ ] Rollback tested for DB schema and session compatibility within the rolling window.
- [ ] Runbooks exist for classloading, 404, port/TLS, and startup failures.
- [ ] Integration test evidence exists on the **exact target runtime topology**.

**Conclusion:** For Spring Boot on the Servlet stack, an **executable JAR** bundles the app and embedded Tomcat into one `java -jar` runnable unit; a **WAR deployed to external Tomcat** lets external Catalina manage Connectors, Contexts, and server lifecycle; an **executable WAR** can support both when bootstrap, repackaging, and `provided` dependencies are right. The difference goes far deeper than filenames: it decides **who owns the Tomcat runtime, classloaders, HTTP ports, TLS, sessions, and security patching**. Building the right artifact, checking API compatibility, testing real HTTP in each mode, and keeping ownership transparent form the foundation for safe, reliable Spring Boot/Tomcat production deployments.

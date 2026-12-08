# Web Starter and Container Dependency Relationships

In a Java application using **Spring Boot**, adding a `spring-boot-starter-web` dependency is often enough to start writing REST controllers, running `main()`, and serving HTTP on an **embedded servlet container**, which is typically **Apache Tomcat** by default in traditional Spring Boot Servlet MVC configurations. This very convenience also easily breeds misunderstandings: the web starter is not "a web server," `spring-webmvc` is not Tomcat, and Spring Boot does not directly replace the responsibilities of the Servlet container such as the HTTP connector, servlet lifecycle, request/response transport, sessions, or TLS termination.

To operate well, learners need to see clearly the **chain: dependency → auto-configuration → container runtime → HTTP request lifecycle**. When you understand this chain, you will be able to explain why an application opens a port on its own even without `server.xml`, why excluding `spring-boot-starter-tomcat` can leave an app without a Servlet web server, how to swap Tomcat for Jetty/Undertow, why an executable JAR and an external WAR have different dependency scopes, and why bumping `tomcat-embed-core` to the wrong version can produce `NoSuchMethodError` or Jakarta Servlet API incompatibilities.

This lesson belongs to the **Spring Boot** chapter of the Apache Tomcat module, focusing on **the web starter and container dependency relationships**. The examples use **Spring Boot 3.x + Java 17 + Jakarta Servlet** as a relatively stable illustrative baseline. APIs, dependency graphs, property names, managed versions, and the list of supported servlet containers **can change across Spring Boot branches**. Therefore, always inspect the dependency tree, BOM, and documentation for **the exact version in use** instead of copying a fixed set of JARs.

## 1. Learning Outcomes

After this lesson, you can:

1. Explain starters, direct dependencies, transitive dependencies, and dependency management/BOM.
2. Describe the chain `spring-boot-starter-web` → Spring MVC → embedded servlet container.
3. Distinguish `spring-web`, `spring-webmvc`, `spring-boot-starter-tomcat`, and `tomcat-embed-*`.
4. Understand the auto-configuration mechanism that selects `ServletWebServerFactory` and starts Tomcat.
5. Write minimal Maven/Gradle configurations and read `dependency:tree` or `dependencies`.
6. Exclude Tomcat properly when switching to another servlet container supported by the Spring Boot version.
7. Distinguish executable JAR, executable WAR, and WAR deployed on external Tomcat.
8. Identify issues with `compile`, `runtime`, `provided`, `compileOnly`, and dependency packaging.
9. Understand the boundary between Tomcat/Servlet API versus `DispatcherServlet` and Spring MVC.
10. Verify version alignment, Jakarta/Javax compatibility, runtime configuration, and deployment failures.

## 2. What Is a Starter Really?

A **Spring Boot Starter** is a dependency designed to bundle a set of libraries that commonly go together for a specific purpose. It creates the "add one dependency, get a feature group" experience, yet the starter itself typically **does not contain all the code of the framework or server**.

A starter may pull in:

- Related Spring Framework modules.
- Utility/serialization libraries.
- Spring Boot auto-configuration infrastructure.
- One or more runtime components chosen as defaults.
- Logging support and version-specific related APIs.

`spring-boot-starter-web` is the starter for **Spring MVC applications on the Servlet stack**, not a starter for creating a plain HTTP client or a Spring WebFlux reactive server. Tomcat in this model is **a dependency of the servlet container runtime**, not a mandatory side effect of every library carrying the `spring-web` prefix.

## 3. Conceptual Dependency Relationship Diagram

```mermaid
flowchart TB
    APP[Spring Boot Servlet MVC Application]
    APP --> ST[Spring Boot web starter]
    ST --> CORE[Spring Boot core/auto-configuration]
    ST --> WEB[Spring Web]
    ST --> MVC[Spring Web MVC]
    ST --> JSON[JSON/Jackson support]
    ST --> TOM[Tomcat embedded starter]
    TOM --> TC[tomcat-embed-core]
    TOM --> TE[Embedded EL support]
    TOM --> WS[Embedded WebSocket support if present]
    MVC --> DS[DispatcherServlet]
    TC --> SV[Servlet container + HTTP Connector]
    SV --> DS
```

**This is a logical diagram, not an exact copy of a specific release's POM.** Artifact names, starter grouping structure, and the presence of modules such as `tomcat-embed-websocket`, `tomcat-embed-el`, or the JSON starter may change. Use `mvn dependency:tree` or `./gradlew dependencies` to see the **actual resolved graph** in your project.

The durable principle across versions: Spring Boot provides **starters to define a dependency set**, auto-configuration relies on classpath/configuration, and Tomcat provides the **Servlet container implementation** when selected.

## 4. Distinguishing Commonly Seen Artifacts

| Artifact/Component | Role | Is It an HTTP Server? |
|---|---|---|
| `spring-boot-starter-web` | Dependency-aggregating starter for Servlet/MVC web apps | Not by itself |
| `spring-web` | Spring's Web abstractions and utilities | No |
| `spring-webmvc` | Spring MVC, `DispatcherServlet`, handler mapping, MVC adapters | No |
| `spring-boot-autoconfigure` | Auto-configuration infrastructure, bean creation conditions | No |
| `spring-boot-starter-tomcat` | Default starter pulling embedded Tomcat modules in many Boot branches | Not by itself; pulls the implementation |
| `tomcat-embed-core` | Apache Tomcat servlet container core, Connector/Context/Servlet runtime | Contains components to run an HTTP server |
| `tomcat-embed-websocket` | Tomcat's WebSocket integration, when used at runtime | Not standalone |
| `tomcat-embed-el` | EL implementation supporting runtime when needed | No |
| `jakarta.servlet-api` | Servlet API contract in the Jakarta namespace | No; API only |
| `spring-boot-starter-jetty` | Starter selecting embedded Jetty in supported versions | Pulls a different container implementation |
| `spring-boot-starter-undertow` | Starter selecting Undertow in supported versions | Pulls a different container implementation |

**The Servlet API does not execute Servlets.** A project with only `jakarta.servlet-api` can compile Servlet interfaces, yet lacks an HTTP connector, lifecycle manager, or engine to actually receive requests. Likewise, `spring-webmvc` provides `DispatcherServlet` but needs a compatible Servlet environment to serve HTTP over the network.

## 5. Direct Dependencies and Transitive Dependencies

When adding:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-web</artifactId>
</dependency>
```

you normally do **not** need to declare `spring-webmvc` and `tomcat-embed-core` separately if the default dependency graph remains intact. Maven/Gradle will resolve the **transitive dependencies** declared by the starter.

Consequences:

- Tomcat can appear in the application even if you did not directly add `tomcat-embed-core`.
- Removing a "bottom-level" dependency can break a seemingly unrelated feature.
- An exclusion on one branch does not guarantee removing a dependency if it still arrives from **another branch**.
- The runtime classpath can differ from the compile classpath depending on `scope`/configuration.
- The dependency graph changes when upgrading the Spring Boot version or adding another starter.

Always inspect the **effective runtime classpath** and packaging artifact; do not look only at a few lines in `pom.xml` or `build.gradle`.

## 6. Spring Boot BOM and Version Alignment

Spring Boot supplies a **dependency management** set with versions selected to work together in a release. Maven can receive version management via `spring-boot-starter-parent` or by importing the `spring-boot-dependencies` BOM; Gradle has corresponding platform/plugin mechanisms.

Maven example using parent:

```xml
<parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>3.3.0</version>
    <relativePath/>
</parent>
```

**`3.3.0` is only an illustrative version for reading POM structure, not a safe patch recommendation for new deployments.** Use a version approved by your organization and check appropriate patches/supported releases.

Benefits of the BOM:

1. No need to declare separate versions for each managed Spring/Jackson/Tomcat dependency.
2. Reduces the chance of mixing incompatible Spring MVC and Spring Framework major/minor versions.
3. Keeps Tomcat embed modules aligned with the release's dependency baseline.
4. Makes builds reproducible and security advisories easier to check against a baseline.

The BOM **does not guarantee compatibility** if you force a different Tomcat/Spring/Jackson version into the dependency graph. When overriding due to a CVE, verify compatibility, official Spring Boot patches, dependency convergence, and integration tests.

## 7. Maven Example: REST API with Default Embedded Tomcat

A condensed `pom.xml` for Spring Boot 3.x/JDK 17:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>3.3.0</version>
        <relativePath/>
    </parent>

    <groupId>example</groupId>
    <artifactId>orders-service</artifactId>
    <version>1.0.0</version>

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
```

Other examples may use `dependencyManagement` instead of a parent, a different JDK version, or Spring Boot plugin management in the parent. This Maven POM does not automatically include a JDBC driver, application database pool, security login, JPA, or Actuator unless those other dependencies are added.

## 8. Gradle Example: Web Starter and Runtime Classpath

A Groovy DSL example for a Boot 3.x version:

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '3.3.0'
    id 'io.spring.dependency-management' version '1.1.5'
}

group = 'example'
version = '1.0.0'

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

repositories {
    mavenCentral()
}

dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
}
```

This is an **illustrative configuration of a historical toolchain**, not a claim that those plugin versions fit the latest Gradle. Gradle and the Spring Boot plugin can manage the BOM through different mechanisms, such as `platform(...)`; do not unintentionally mix multiple dependency management policies.

What is important to understand is that the `implementation` and `runtimeClasspath` configurations affect packaging and running the embedded server; a dependency present only in test cannot supply Tomcat when running the release application.

## 9. The First Controller Does Not Initialize Tomcat

```java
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
    public String hello() {
        return "hello";
    }
}
```

`HelloController` **does not** call `new Tomcat()`, does not create a Connector, and has no knowledge of the socket port. When dependencies and auto-configuration conditions align, Spring Boot builds the web server and registers Spring MVC's `DispatcherServlet`.

If the project switches to an external WAR, the controller code can stay almost identical; the main changes lie in packaging, bootstrap/initialization, and container ownership.

## 10. How Does Boot Decide the Web Application Type?

Spring Boot distinguishes among these application types:

- **Servlet web application**: uses the Servlet API, Spring MVC, and `ServletWebServerFactory`.
- **Reactive web application**: uses Spring WebFlux and `ReactiveWebServerFactory` when chosen by runtime/classpath.
- **Non-web application**: does not create an HTTP server under corresponding configuration/conditions.

Spring Boot can infer the web application type from the classpath and provides override mechanisms such as `spring.main.web-application-type`. Inference is not based solely on the name of a controller class.

In common Boot branches, if both `spring-boot-starter-web` and `spring-boot-starter-webflux` are included, Boot typically **prefers the Servlet/MVC application type** unless configured otherwise. However, if a reactive type is selected or dependencies are adjusted, the created runtime server can differ; inspect the actual factory/HTTP server on the process.

## 11. Through Which Contract Does Spring MVC Depend on the Servlet Container?

Spring MVC implements request dispatch using `DispatcherServlet`, a Servlet residing inside the **Servlet container**.

```mermaid
sequenceDiagram
    participant C as HTTP Client
    participant T as Tomcat Connector
    participant F as Servlet Filters
    participant D as DispatcherServlet
    participant H as Controller / Service
    C->>T: HTTP request
    T->>F: Servlet request/response
    F->>D: filterChain.doFilter()
    D->>H: HandlerMapping / HandlerAdapter
    H-->>D: Return value / exception
    D-->>F: Write response with MVC processing
    F-->>T: Servlet response
    T-->>C: HTTP response
```

Typical responsibilities:

| Tomcat/Servlet container | Spring MVC |
|---|---|
| Bind port, parse HTTP, manage connections | Map URLs to controller methods |
| Worker threads and request dispatch to Servlet | `HandlerMapping`, `HandlerAdapter` |
| `ServletContext`, Servlet/Filter lifecycle | `@Controller`/`@RestController` integration |
| Servlet async capability and protocol behavior | Async controller abstractions |
| Basic HTTP session management | Framework-dependent session/auth integrations |
| TLS Connector and low-level timeouts | Message conversion/validation/error handling |
| Container access logs and MBeans | App logs/metrics/tracing |

**Spring does not replace Tomcat to parse raw HTTP bytes; nor does Tomcat understand `@GetMapping` on its own without Spring MVC.**

## 12. What Auto-Configuration Performs

In a Spring Boot Servlet application, relevant auto-configurations can include:

- Configuring the web application context for the Servlet stack.
- Creating an appropriate `ServletWebServerFactory` based on the classpath.
- Applying `server.*` configuration to the embedded server.
- Registering `DispatcherServlet` and its corresponding mapping.
- Setting up Spring MVC message converters, handler mappings, exception resolvers, and static resources conditionally.
- Registering framework-recognized Servlet/Filter/Listener beans.
- Integrating start/stop lifecycle, application events, and diagnostics.

Auto-configuration relies on conditions such as **class presence on the classpath**, **presence/absence of specific beans**, application type, configuration properties, and version. If you define a custom `ServletWebServerFactory` bean, Boot may **back off** from the default factory under conditional rules. Thus, errors like "Tomcat missing despite starter-web" may stem from a user-defined factory or another exclusion.

## 13. From `SpringApplication.run()` to an Open HTTP Port

At a conceptual level:

```mermaid
flowchart TD
    A[main: SpringApplication.run] --> B[Load Environment and properties]
    B --> C[Create Servlet ApplicationContext]
    C --> D[Load bean definitions and auto-configurations]
    D --> E[Select ServletWebServerFactory]
    E --> F[Create/configure embedded Tomcat]
    F --> G[Register DispatcherServlet, Filters, Listeners]
    G --> H[Start web server and initialize application]
    H --> I[Application ready / serve HTTP]
```

Exact event ordering, bean initialization, and when the socket begins accepting connections depend on the Spring Boot version. Do not use a logical diagram to deduce that a specific startup hook always runs before every other bean.

To test startup, use `ApplicationReadyEvent` or lifecycle hooks with appropriate semantics, alongside proper readiness/health checks. An HTTP port may bind successfully before all business dependencies have actually warmed up.

## 14. What Is `TomcatServletWebServerFactory`?

Spring Boot uses a factory to build embedded Tomcat, typically `TomcatServletWebServerFactory` when Servlet Tomcat is selected. It is responsible for constructing the required server/container components and applying configuration/customizers.

Commonly involved classes/contracts in Boot 3.x:

- `ServletWebServerFactory`: contract for creating a web server for the Servlet stack.
- `TomcatServletWebServerFactory`: Tomcat implementation.
- `TomcatWebServer`: Boot's lifecycle wrapper for embedded Tomcat.
- `WebServerFactoryCustomizer`: customizes the factory.
- `TomcatConnectorCustomizer`: customizes the Connector.
- `TomcatContextCustomizer`: customizes the Context.

**Do not confuse the factory with a Servlet or a Connector.** The factory creates/configures the container; the Connector listens on sockets; the Context manages the webapp; `DispatcherServlet` handles Spring MVC routing.

## 15. Why Is `server.xml` Not Needed When Using an Executable JAR?

When Spring Boot constructs embedded Tomcat, components like Server, Service, Connector, Engine, Host, and Context are configured **via Java/API and properties**. Certain defaults are applied by Boot/Tomcat in the factory rather than read from `$CATALINA_BASE/conf/server.xml` as in the external Tomcat model.

Consequences:

- Editing `server.xml` of an external pre-installed Tomcat usually **does not change** a Spring Boot JAR running its own embedded Tomcat.
- Changing `CATALINA_HOME` or dropping a WAR into external `webapps` does not mean changing the executable JAR's runtime.
- `server.port`, `server.tomcat.*` properties, and customizers must be applied before startup via Boot's mechanism.
- JVM flags such as `-Xmx` must be passed to the **actual Java process**, not to an external Tomcat script that is never invoked.

For an external WAR, Connector configuration authority returns to the **Tomcat-owning container**, not automatically to `server.tomcat.*` inside the WAR.

## 16. Running the Embedded JAR and Verifying the HTTP Server

An illustrative workflow:

```bash
# Command is only an example once Maven build and an appropriate project exist.
mvn package

java -jar target/orders-service-1.0.0.jar
```

Logs of a Spring Boot Servlet/MVC application using embedded Tomcat typically show information that Tomcat started on a specific port and corresponding context path. You should not treat **just** a single log line as proof of readiness for the entire business application.

Verify:

```bash
curl --fail --silent --show-error http://127.0.0.1:8080/hello
```

To avoid hardcoded ports when CI runs in parallel, a random port can be used in integration tests. If build/launch commands fail, check the Maven/Gradle version, Java runtime, artifact packaging, and dependency graph rather than copying extra Tomcat JARs into arbitrary directories.

## 17. Executable JAR Structure Is Not a Traditional WAR

A Spring Boot executable JAR usually follows Boot's launcher layout, for example:

```text
orders-service.jar
├── META-INF/MANIFEST.MF
├── BOOT-INF/classes/       # application classes/resources
├── BOOT-INF/lib/           # nested dependency JARs
└── org/springframework/boot/loader/...   # loader (layout depends on version)
```

Key takeaways:

- The Spring Boot launcher and corresponding classloader work with nested dependencies.
- Embedded Tomcat JARs are packaged alongside the app when required by the runtime classpath.
- There is not necessarily a `WEB-INF/lib` directory as in an external WAR.
- The container runs in the same process as the Spring application.
- Classloader/resource lookup can differ from how external Tomcat separates Common/Webapp classloaders.

**Do not assume a fixed boot loader structure across all releases**; loader package paths and MANIFEST entries can change between Boot branches. You can inspect the built JAR to confirm the actual artifacts present.

## 18. Reading the Actual Dependency Tree with Maven

When you need to see whether Tomcat is pulled in:

```bash
mvn dependency:tree

# Filter the Tomcat group and related artifacts
mvn dependency:tree -Dincludes=org.apache.tomcat.embed
```

If the Maven plugin/version supports the specific flags, the output shows the dependency path to `tomcat-embed-core`/other modules. With some Maven versions, you may need to adjust the include pattern or inspect the full tree to see which starter pulls it in.

Questions to answer from the tree:

1. Through which dependency does `spring-boot-starter-tomcat` appear?
2. Which versions do the `tomcat-embed-*` modules have?
3. Are any versions **omitted for conflict**?
4. Does `jakarta.servlet-api` or legacy `javax.servlet-api` appear from another library?
5. Are Jetty, Undertow, or another runtime HTTP server also on the classpath?
6. Is any dependency only in `test`/`provided` instead of runtime?

**Do not treat a resolved dependency tree as proof that the HTTP server has started**; you must verify runtime logs and port/health.

## 19. Reading the Dependency Graph with Gradle

Commonly used commands:

```bash
./gradlew dependencies --configuration runtimeClasspath

./gradlew dependencyInsight \
  --dependency tomcat-embed-core \
  --configuration runtimeClasspath
```

`dependencyInsight` helps see why a version was chosen, which branch pulled the dependency, and related constraints. If the project runs on Windows, use the `gradlew.bat` wrapper in the appropriate shell.

If running Gradle inside a CI container, distinguish `runtimeClasspath`, `compileClasspath`, and `testRuntimeClasspath`. A dependency appearing in test does not mean it will be included in the executable artifact.

## 20. Maven Scopes and Container Relationships

| Scope | General Meaning | Effect on Embedded/External |
|---|---|---|
| `compile` | Present on compile/runtime per Maven rules | Usually appropriate for embedded Tomcat when needed at runtime |
| `runtime` | Not used directly for compilation, needed when running | Useful for drivers/runtime implementations |
| `provided` | Needed for compilation, expected to be provided by runtime environment | Appropriate for container API/implementation owned by external Tomcat |
| `test` | Only for tests | Does not provide a servlet container in the standard deployment artifact |

A `spring-boot-starter-tomcat` with scope `provided` in a **WAR** project can be correct when running on external Tomcat. However, if using standard embedded JAR packaging and completely removing Tomcat from runtime, a Servlet MVC application will lack a web server unless another implementation is present.

Distinguish **build-time Maven scope** from the executable WAR layout generated by the Spring Boot plugin, because the plugin packages provided libraries in a way that enables running an executable WAR in some configurations.

## 21. Relevant Gradle Dependency Configurations

In Gradle:

- `implementation`: libraries the application needs at compile/runtime.
- `runtimeOnly`: needed only at runtime.
- `compileOnly`: used only during compilation, not automatically packaged for runtime.
- `testImplementation` and `testRuntimeOnly`: dedicated to tests.
- `providedRuntime`: configuration tied to the WAR plugin and certain external container workflows depending on Gradle/plugin version.

Do not replace `implementation 'spring-boot-starter-web'` with `compileOnly` merely to shrink JAR size if you still need Spring MVC at runtime. Nor declare Tomcat APIs at compile time and omit runtime without an external Tomcat or another container providing them.

For an executable JAR, inspect the generated `bootJar`; for a WAR, inspect `bootWar` and the handling of provided dependencies.

## 22. Switching Embedded Tomcat to Jetty: Maven

A common pattern in Spring Boot versions that support the Jetty Servlet stack:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
        <exclusions>
            <exclusion>
                <groupId>org.springframework.boot</groupId>
                <artifactId>spring-boot-starter-tomcat</artifactId>
            </exclusion>
        </exclusions>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-jetty</artifactId>
    </dependency>
</dependencies>
```

Thinking process:

1. Keep Spring MVC/web abstractions.
2. Exclude the Tomcat starter from the web starter's default dependency path.
3. Add the starter for the chosen servlet container.
4. Ensure the new container matches Spring Boot's Servlet/Jakarta version.
5. Run the dependency tree and verify no two servlet server factories remain unintentionally.
6. Test startup, sessions, TLS, HTTP/2, WebSocket, and shutdown.

**Do not assume Jetty is a supported option in every Boot release.** Check the support matrix and additional modules for the version in use.

## 23. Switching to Undertow: Illustrative Gradle

If **the Spring Boot branch in use supports Undertow**, a typical Gradle Groovy DSL pattern is:

```groovy
dependencies {
    implementation('org.springframework.boot:spring-boot-starter-web') {
        exclude group: 'org.springframework.boot',
                module: 'spring-boot-starter-tomcat'
    }
    implementation 'org.springframework.boot:spring-boot-starter-undertow'
}
```

This pattern **depends on the availability of the Undertow starter in the specific Boot version**. Do not assert that it exists or is supported across all new Spring Boot branches. If the artifact fails to resolve or the support matrix no longer includes Undertow, do not force JARs manually to bypass compatibility constraints.

Even after successfully switching containers, Spring MVC remains the framework processing Controllers if the app is on the Servlet stack. Tomcat-specific properties `server.tomcat.*` will **no longer configure the Undertow runtime**; use `server.undertow.*`/appropriate customizers when supported.

## 24. Excluding Tomcat Does Not Mean Removing All Servlet APIs

When switching to Jetty/Undertow, the application still needs:

- A Servlet API compatible with the framework.
- The selected servlet container implementation.
- `DispatcherServlet` and Spring MVC.
- Appropriate HTTP/network/SSL/WebSocket support.
- The corresponding embedded web server factory.
- Logging/metrics, filter registration, and web application context lifecycle.

A `jakarta.servlet-api` JAR may be brought in via the new container or other dependencies. **Do not strip everything with "Servlet" in its name** because an MVC application still must run on the Servlet specification.

Conversely, if you want an application that **does not use the Servlet stack**, that is a different architectural decision: use a reactive framework/runtime or a non-web application rather than merely deleting the Tomcat starter.

## 25. Why Should You Not Keep Multiple Embedded Server Implementations?

If the runtime classpath has both Tomcat and Jetty (or Undertow), auto-configuration may encounter:

- Multiple factory/configuration candidates, with conditions picking a different factory than expected.
- Partial container implementation classes being loaded even though unused.
- Servlet API/Jakarta version mismatches.
- Logs showing a different server while the team thinks Tomcat is running.
- Property namespaces like `server.tomcat.*` assumed active even though another server was selected.
- Difficulty handling CVEs due to uncertainty over which server library is actually packaged.
- Unnecessary overhead, native/JAR size, and compatibility risk.

**Do not assume the application will always fail immediately** when two servlet containers are present: behavior depends on auto-configuration precedence and version. Read the dependency tree, observe the actual `ServletWebServerFactory` bean, and verify which server started.

## 26. WAR for External Tomcat: Purpose

An operations team may require deploying a WAR to standalone Tomcat for:

- Centralized management of Connectors/TLS, logging/JMX, and server lifecycle.
- Running multiple WARs in a single Tomcat JVM.
- Operational/packaging requirements of existing infrastructure.
- Separation of duties between application teams and platform teams.
- Using container-created JNDI resources.

In that case, the application must be prepared for an **external Servlet container** to create the Context and initialize Spring. The WAR must not carry a forced embedded Tomcat runtime in `WEB-INF/lib` that conflicts with the existing container.

Changing packaging does not eliminate Spring MVC or Controllers; it changes **who creates the ServletContext and serves HTTP**.

## 27. Maven WAR Packaging and Provided Tomcat

An illustrative configuration with Spring Boot 3.x:

```xml
<packaging>war</packaging>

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
</dependencies>
```

This structure is commonly used when building for an external servlet container. The Spring Boot packaging plugin can produce an executable WAR where provided libraries are placed in a separate directory (such as `WEB-INF/lib-provided`) to allow running `java -jar app.war` without causing the external container to mistakenly load them as app runtime libraries.

**Do not infer from scope alone whether a JAR is present anywhere inside the WAR file.** Inspect the generated artifact: `WEB-INF/lib`, `WEB-INF/lib-provided`, manifest/launcher, and test both intended run modes.

With traditional WARs that do not use Boot executable packaging, library placement depends on the build plugin/profile.

## 28. `SpringBootServletInitializer` for External WAR

When deploying a Spring Boot app to external Tomcat, the application typically extends `SpringBootServletInitializer` to bridge Servlet container bootstrap and the Spring application context:

```java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.builder.SpringApplicationBuilder;
import org.springframework.boot.web.servlet.support.SpringBootServletInitializer;

@SpringBootApplication
public class OrdersApplication extends SpringBootServletInitializer {

    public static void main(String[] args) {
        SpringApplication.run(OrdersApplication.class, args);
    }

    @Override
    protected SpringApplicationBuilder configure(
            SpringApplicationBuilder builder) {
        return builder.sources(OrdersApplication.class);
    }
}
```

`main()` is for executable runs; `configure()` lets the external Servlet container bootstrap the application via the corresponding mechanism. External Tomcat is responsible for container-level settings such as Connector port, TLS, thread pool, `server.xml`, and deployment path policy.

**A deployable WAR requires a container compatible with the exact Java/Jakarta Servlet level**; merely compiling Java code successfully does not mean a Spring Boot 3/Jakarta WAR can deploy onto Tomcat 9/`javax.servlet`.

## 29. Executable WAR and External WAR Are Not Identical

A WAR file can be used in two contexts:

1. **External deployment:** external Tomcat reads `WEB-INF/classes` and `WEB-INF/lib` and creates a web application Context.
2. **Executable WAR:** the Spring Boot launcher inside the artifact creates an embedded server if the required runtime dependencies were packaged according to convention.

With Spring Boot repackaging, some provided libraries may reside in `WEB-INF/lib-provided` so the executable WAR can still run; the external container does not load them as standard web application libraries.

The key point is to **verify both the build artifact and actual deployment**. If the app is only used externally, there is no need to assume all executable WAR conveniences are active; if both modes are desired, both CI paths must be tested, not just `mvn package`.

## 30. Configuration Comparison When Switching from JAR to WAR

| Configuration/Function | Embedded JAR | External Tomcat WAR |
|---|---|---|
| HTTP port | `server.port` or customizer | External Tomcat's Connector |
| Bind address | Embedded connector configuration | `server.xml`/service management |
| TLS connector | Boot `server.ssl.*` or Tomcat customizer | External TLS Connector/proxy |
| Thread pool | `server.tomcat.threads.*` per Boot version | External Connector/Executor |
| Context path | Boot app `server.servlet.context-path`/routing | External WAR deployment/Context config decides per policy |
| JNDI DataSource | Needs embedded naming setup if JNDI is chosen | Container resource from Context/Global naming |
| Servlet mappings | Boot/framework registration | Boot/framework registration inside external ServletContext |
| Webapp classloader | Boot launcher/classloader | External Webapp ClassLoader |
| Restart lifecycle | Restart application/JVM | Tomcat/Context redeploy or server restart |
| Management/JMX | Configured for the app process | Follows server/container and app policy |

A `server.tomcat.threads.max` setting inside a WAR should not be treated as a way to modify the external Tomcat Executor. Verify ownership and effective runtime values after deployment.

## 31. Jakarta Servlet and Major Version Compatibility

An important milestone:

- Spring Boot **2.x** uses the Spring Framework 5.x/Java EE `javax.servlet` ecosystem, typically paired with Tomcat **9**.
- Spring Boot **3.x** uses Spring Framework 6.x/Jakarta EE `jakarta.servlet`, with embedded Tomcat **10.1** in many releases.
- Newer Spring Boot/Tomcat branches may bump the Jakarta Servlet spec/Java baseline; check the compatibility matrix before choosing an external Tomcat.

The two class names are **two different APIs**, even though functionality looks similar:

```java
// Jakarta Servlet API in Tomcat 10.x / Spring Boot 3.x:
import jakarta.servlet.Filter;
import jakarta.servlet.http.HttpServlet;

// Legacy Java EE Servlet API in Tomcat 9 / Boot 2.x:
 // import javax.servlet.Filter;
 // import javax.servlet.http.HttpServlet;
```

Do not try to solve `ClassNotFoundException: javax.servlet...` or `jakarta.servlet...` by adding both Servlet API JARs to the classpath and hoping for compatibility. **Upgrading requires migrating source/dependencies, framework integrations, and the external container**.

## 32. `javax.sql.DataSource` Still Belongs to Java SE

Although Spring Boot 3.x/Servlet uses `jakarta.servlet.*`, APIs belonging to Java SE such as:

```java
import javax.sql.DataSource;
import javax.naming.InitialContext;
import java.sql.Connection;
```

**retain the `javax` namespace**. They did not change to `jakarta.sql.DataSource` or `jakarta.naming.InitialContext`.

This is useful when investigating migrations: the appearance of `javax.sql` is not proof that the project still uses the legacy Servlet stack. Distinguish packages belonging to Java SE from packages belonging to Java EE/Jakarta EE.

## 33. Dependency Compatibility Matters More Than "Newest JAR"

A common case: a team finds a Tomcat-related CVE and adds:

```xml
<!-- WARNING: illustrates an anti-pattern, do not copy arbitrary versions -->
<dependency>
    <groupId>org.apache.tomcat.embed</groupId>
    <artifactId>tomcat-embed-core</artifactId>
    <version>UNVERIFIED_VERSION</version>
</dependency>
```

This can pull one Tomcat module at a different version from `tomcat-embed-websocket` or the Spring Boot baseline, causing `NoSuchMethodError`, `LinkageError`, Servlet registration failures, or unpredictable behavior.

Proper procedure:

1. Identify the running Spring Boot version and which Tomcat artifacts are resolved.
2. Check patches recommended by the vendor/framework.
3. Prefer upgrading to a compatible **Spring Boot patch release** when available.
4. If you must override a group of Tomcat modules, follow official compatibility guidance and align versions.
5. Run dependency convergence/security scans.
6. Test startup, Servlet lifecycle, HTTP/2, WebSocket, TLS, sessions, and graceful stop.
7. Canary/roll back production based on metrics.

**Do not use a compile-only dependency tree** to declare a CVE resolved: check the **actual runtime artifact**.

## 34. Why Adding the Starter Does Not Automatically Enable Every Feature

| Feature | Does `spring-boot-starter-web` Provide Everything? | What Else Is Needed? |
|---|---|---|
| REST controllers/JSON | Usually sufficient with MVC and JSON support in default config | Controllers, validation, error handling |
| JDBC/DataSource | Not a mandatory core part | `spring-boot-starter-jdbc`/DataSource + driver/config |
| JPA/Hibernate | No | `spring-boot-starter-data-jpa` and DB |
| Security/authentication | No | Spring Security/appropriate config |
| Actuator metrics/health | Not fully included automatically | `spring-boot-starter-actuator` and metrics backend |
| Thymeleaf views | No | Thymeleaf starter/template files |
| JSP rendering | Not plug-and-play by default | JSP engine, packaging/layout, and version compatibility |
| Distributed tracing | No | Tracing instrumentation/exporter |
| Session replication/Redis store | No | Session adapter/starter, external cluster state |
| Messaging | No | Kafka/Rabbit/etc. starter and config |
| WebSocket app API | May include Tomcat WebSocket runtime dependency, yet app behavior needs setup | Spring WebSocket module/starter/config per use case |

The starter helps with bootstrap; **it is not a fully self-configuring production platform**.

## 35. WebSocket Dependency and Upgrade Handling

In many servlet-based Boot distributions, `spring-boot-starter-tomcat` may pull in Tomcat WebSocket modules. This allows the server to support WebSocket **when the application enables/registers appropriate endpoints**, yet it does not automatically create business WebSocket endpoints or a messaging broker.

If the application uses Spring WebSocket/STOMP, the corresponding Spring WebSocket module/starter/config is usually required. Check:

- WebSocket endpoint registration.
- Authentication/authorization and origin policy.
- LB proxy Upgrade headers/timeouts.
- Client reconnection during Tomcat node rolling restarts.
- Backpressure, outbound queues, and connection limits.
- Java/Jakarta/WebSocket API compatibility.

Removing `tomcat-embed-websocket` to slim down the artifact without checking whether any endpoint uses it can cause runtime feature failures even though HTTP REST continues working.

## 36. JSP, Template Engines, and Embedded JAR

Spring MVC can render HTML via view resolvers, yet **how it renders** depends on the engine.

- Thymeleaf/Freemarker/Mustache have dedicated starters and template packaging conventions.
- JSP requires a JSP engine and appropriate servlet container JSP integration, usually involving `tomcat-embed-jasper` and WAR/WEB-INF packaging conventions.
- Embedded executable JARs have limitations regarding JSP resource lookup/packaging depending on the Spring Boot/Tomcat version; **do not assume JSP works the same as in an external WAR**.
- Pure JSON REST APIs do not need a JSP engine added.

If a project only uses JSON-returning controllers, do not add JSP/Jasper JARs just because Tomcat supports JSP. If JSP is genuinely needed, check **the exact support matrix for JSP in your chosen packaging** and integration-test view rendering from the packaged artifact.

## 37. Static Resources and `DispatcherServlet` Do Not Equal a Servlet Container Static Server

Spring Boot MVC typically auto-configures serving static assets from supported classpath locations. Spring MVC resource handlers can serve `/static/**` by convention, yet underneath there is still an HTTP connection and Servlet dispatch through Tomcat.

If an app is solely large static content needing CDN caching and zero Java business logic, using embedded Tomcat is not necessarily the most efficient choice. Within an MVC app, however, using an asset pipeline/CDN is a design option.

Factors to watch:

- `Cache-Control`/ETag and immutable assets.
- Proxy compression/caching and resource versioning.
- Avoiding serving all static content from a Servlet when a CDN can serve it.
- Header size, request body size, path normalization, and URL encoding policies.
- Security constraints and static asset exposure.

## 38. Spring Security and the Servlet Filter Chain

Adding the Spring Security starter to a Servlet MVC app usually creates/integrates a **Security Filter Chain** within the Servlet filter infrastructure. Tomcat is responsible for invoking Servlet Filters in registration order, while Spring Security decides authentication/authorization per application policy.

```mermaid
flowchart LR
  C[HTTP client] --> T[Tomcat]
  T --> F[Servlet Filter chain]
  F --> SEC[Spring Security filters]
  SEC --> D[DispatcherServlet]
  D --> H[Controller]
```

The web starter does not automatically ensure every endpoint is authenticated or that CSRF/CORS are configured as required. Likewise, Spring Security does not replace connector-level TLS, mTLS, or firewalls.

When migrating Servlet namespaces or deploying to external Tomcat, filters/libraries must match the `jakarta.servlet` or `javax.servlet` version.

## 39. JDBC Starter and Container-Owned DataSource Are Different

In embedded Spring Boot:

- `spring-boot-starter-web` primarily provides the web stack.
- `spring-boot-starter-jdbc` or the JPA starter can pull in related JDBC/pool libraries.
- The framework creates a `DataSource` when conditions are satisfied (driver/URL/config/bean conditions).
- Multiple services inject the same `DataSource` bean; each transaction borrows a Connection.
- The pool's lifecycle is tied to the `ApplicationContext` if owned by the framework.

In an external Tomcat WAR:

- The container can create a JNDI `Resource`/`DataSource`, and the app looks it up/injects it.
- The driver/JNDI factory has container-level classloader ownership.
- A WAR should not close a global pool managed by the server.

**The web starter and JDBC starter have different responsibilities.** Do not blame "Tomcat opening too many database connections" if the application is actually initializing one pool per replica from its DataSource configuration.

## 40. Example DataSource Config in Boot Does Not Belong to the Web Starter

```yaml
spring:
  datasource:
    url: jdbc:postgresql://db.internal.example:5432/orders
    username: orders_app
    password: REPLACE_WITH_SECRET_SOURCE
    hikari:
      maximum-pool-size: 12
      connection-timeout: 3000
```

This example only works when the corresponding dependency/driver/config are present. Hikari's `connection-timeout` is an **acquisition wait**, not HTTP `server.connection-timeout` or an SQL query timeout.

When scaling out to 4 embedded Tomcat processes, each with a pool max of 12, this group may need up to **48 database connections**. This is aggregate capacity planning, not Tomcat's `maxThreads`/`maxConnections`.

Do not commit real passwords in YAML; use an appropriate secret manager and verify secret rotation/reconnect semantics.

## 41. Actuator and JMX Are Not "Fully" Enabled by the Web Starter Alone

Tomcat can expose MBeans such as:

- `Catalina:type=ThreadPool,*`.
- `Catalina:type=GlobalRequestProcessor,*`.
- `Catalina:type=Manager,*`.
- `java.lang:type=Memory` and `GarbageCollector,name=*`.

However, to get **Spring Boot Actuator** endpoints like health, metrics, or a Prometheus scrape endpoint, the appropriate Actuator/Micrometer/exporter dependencies and configurations are needed. `spring-boot-starter-web` **does not imply** you already have `/actuator/prometheus` or distributed tracing.

When enabling management endpoints:

1. Restrict exposed endpoints per environment.
2. Protect them with authentication/ACLs/network policy.
3. Do not make config/environment/heap dump operations public.
4. Scrape per JVM/pod, not through a load balancer picking random nodes.
5. Distinguish Tomcat metrics, JVM metrics, HTTP server request metrics, and business metrics.
6. Monitor labels/cardinality to prevent per-user/session metric explosions.

## 42. Spring Boot `server.*` and Tomcat-Specific Properties

Boot 3.x example:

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
    connection-timeout: 10s
```

**Verify property names against your version**: `connection-timeout` may sit under `server.connection-timeout` or a different namespace/protocol configuration depending on Boot version; check metadata/supported configuration properties and the effective Connector. Listed properties illustrate structure, not a guarantee that all bind identically in every release.

Meaning in Tomcat terms:

- `maxThreads`: worker concurrency in the corresponding pool.
- `maxConnections`: number of connections managed by the Connector, not the number of concurrent HTTP requests.
- `acceptCount`: OS listen backlog request setting, not a task queue.
- `context-path`: web application URL prefix.
- Timeouts must be coordinated across client/proxy/JDBC/downstream; no single timeout governs end-to-end latency.

## 43. Customizer When Properties Are Not Enough

If deep container customization is truly needed, use the proper extension point instead of creating a second Tomcat instance.

```java
import org.springframework.boot.web.embedded.tomcat.TomcatServletWebServerFactory;
import org.springframework.boot.web.server.WebServerFactoryCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class TomcatConfiguration {
    @Bean
    WebServerFactoryCustomizer<TomcatServletWebServerFactory>
    tomcatCustomizer() {
        return factory -> factory.addConnectorCustomizers(
                connector -> connector.setProperty(
                        "maxKeepAliveRequests", "200"));
    }
}
```

Note:

- Factory and customizer APIs match the Spring Boot version.
- The protocol handler must accept the property being set.
- Do not override `server.*` contradictorily across multiple customizers.
- The Tomcat Connector and a Spring app-level Executor are **two different resources**.
- If switching containers to Jetty, a Tomcat-specific customizer will usually no longer apply.

After startup, verify the actual value via JMX, startup logs, or integration tests; do not treat calling `setProperty` as proof that the value took effect.

## 44. `provided` Servlet API and Common Runtime Errors

When code uses:

```java
import jakarta.servlet.Filter;
import jakarta.servlet.http.HttpServletRequest;
```

a compatible Servlet API is needed at compile time and an **implementation** at runtime. External Tomcat will supply the Servlet API implementation; an embedded Tomcat JAR must carry the corresponding dependency.

Some errors:

| Error | Possibility |
|---|---|
| `ClassNotFoundException: jakarta.servlet.Servlet` | Missing/mismatched Jakarta Servlet runtime |
| `NoClassDefFoundError: javax/servlet/...` | Legacy library requiring the Java EE Servlet API |
| `NoSuchMethodError` in Tomcat classes | Version/module conflict or API incompatibility |
| `ClassCastException` between Servlet classes | Classloader/API duplication |
| WAR deployment fails while JAR runs | Wrong external container version/scope/initializer |
| JAR runs like a CLI without opening a port | Non-web app type, missing server factory, or server auto-config excluded |
| Two embedded servlet containers present | Incomplete dependency exclusion or unexpected server factory selected |

**Do not solve everything by directly adding `jakarta.servlet-api` to the WAR.** Investigate who owns the Servlet implementation and match the exact spec/version.

## 45. Spring MVC vs. Spring WebFlux When Both Starters Exist

A common use case: a Spring MVC application uses `WebClient` to call downstream services. The development team adds `spring-boot-starter-webflux` to get `WebClient`, then is surprised when the startup/runtime web server changes or dependencies grow.

Distinguish:

- **The WebClient API** can be used in an MVC app without turning the app into a reactive server.
- Adding `starter-webflux` can bring additional runtime components and alter the classpath, though MVC/Servlet is still usually preferred when both stacks are present across many Boot releases.
- If you actually want a WebFlux/reactive server, verify `spring.main.web-application-type`, controllers/framework APIs, server factory, and thread model.
- Do not mix blocking JDBC with event-loop reactive code without isolation/bounded scheduler policies.
- Trace the actual runtime connector: Tomcat Servlet NIO is not equivalent to the Netty Reactor event loop.

To use a reactive HTTP client without pulling in a full server starter, consider the minimal dependency per version/framework guidance rather than blindly adding starters.

## 46. Tomcat vs. Spring Boot Responsibility Table by Lifecycle

| Phase | Spring Boot | Tomcat |
|---|---|---|
| Build | Manages starters/BOM/packaging plugins | Embedded libraries included in artifact |
| Launch | `SpringApplication.run`, Environment, bean definitions | Tomcat built from factory |
| Connector init | Translates `server.*` and customizers into config | Binds address/port, protocol handler, worker pools |
| Webapp init | Registers `DispatcherServlet`, filters, listeners | Creates Context, manages Servlet lifecycle |
| Request | MVC handler/controller/service, validation/serialization | Parses HTTP, socket lifecycle, invokes filter/Servlet |
| Async/WS | Application framework abstractions | Servlet async/WebSocket runtime support |
| Shutdown | `ApplicationContext` bean cleanup, graceful settings | Stops Connector/Context/server lifecycle |
| Monitoring | Micrometer/Actuator app+server metrics | Catalina MBeans, access logs, JVM runtime |

These two layers cooperate without replacing each other. A JVM `-Xmx` change must go to the process, not the controller; a Spring MVC routing change does not require modifying the Tomcat Connector.

## 47. `spring-boot-starter-web` and "Production-Readiness"

The web starter is usually enough to build a simple HTTP application, **yet does not automatically provide** these elements:

- Rate limiting and admission control per endpoint/tenant.
- Authentication, authorization, CSRF/CORS policies.
- TLS/mTLS/certificate rotation at ingress or Connector.
- Structured logging, tracing, correlation IDs.
- Actuator/Prometheus and SLO alerts.
- JDBC pool sizing/database capacity planning.
- Graceful node drain and WebSocket reconnect policy.
- Secure headers/proxy trust chain.
- Dependency vulnerability scanning/SBOM and patch management.
- Resource quotas/health checks/rolling deployments.

An executable JAR running on a laptop is not enough to prove production readiness. You must understand both **Tomcat servlet container behavior** and Spring application logic.

## 48. Thread Pools, Connections, and Memory When Using Embedded Tomcat

Spring Boot creates embedded Tomcat from configuration, yet physical limits remain identical to standalone Tomcat:

- JVM CPU/GC/heap/native memory and cgroup limits.
- Tomcat worker threads/Executor queue.
- HTTP keep-alive/WebSocket/HTTP2 connections.
- File descriptors and socket/TLS buffers.
- Servlet async lifecycle.
- JDBC pool and downstream connections if the app uses a database.
- Sessions, caches, request payload retention.

A `maxThreads=500` setting on a 2 vCPU JVM with a JDBC pool max of 10 can increase requests waiting on the DB and native thread stack usage without increasing throughput. Measure the workload, identify the knee point, and keep headroom during rolling deploys.

## 49. Testing with `@WebMvcTest` and `@SpringBootTest`

`@WebMvcTest` usually focuses on the **MVC slice**: controllers, web mappings, controller advice, and certain web-related beans per test framework configuration. It typically uses `MockMvc` and **does not start a full real HTTP server on a socket** in its default slice configuration.

`@SpringBootTest(webEnvironment = RANDOM_PORT)` can start the full application context and an embedded HTTP server on a random port, which is useful for testing requests passing through real Tomcat.

Example:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.web.client.RestClient;

import static org.junit.jupiter.api.Assertions.assertEquals;

@SpringBootTest(webEnvironment =
        SpringBootTest.WebEnvironment.RANDOM_PORT)
class HttpStartupTest {

    @LocalServerPort
    int port;

    @Test
    void helloThroughRealServer() {
        String body = RestClient.create()
                .get()
                .uri("http://127.0.0.1:" + port + "/hello")
                .retrieve()
                .body(String.class);
        assertEquals("hello", body);
    }
}
```

This example assumes a Spring Boot version with `RestClient` and compatible test dependencies; some older versions use `TestRestTemplate` or `WebTestClient`. `@LocalServerPort` has different namespaces/packages across major versions. When `server.servlet.context-path=/orders` is set, update the URL to `/orders/hello`.

## 50. Why MockMvc Tests Alone Are Not Enough to Verify the Container

`MockMvc` is useful for testing:

- Controller routing and validation.
- Spring MVC HTTP request/response mapping.
- Controller advice and serialization.
- Spring Security MVC filter integration per test config.
- Expected status/body/headers.

However, `MockMvc` typically **does not fully verify**:

- HTTP Connector binding, port conflicts, and TLS handshakes.
- Keep-alive behavior, chunked encoding, header limits.
- Tomcat request parsing/URL normalization.
- HTTP/2/WebSocket low-level transport.
- File upload/temp storage under real runtime.
- Servlet container startup/shutdown/Executor behavior.
- WAR compatibility with external Tomcat.

Use both **slice tests and actual-container integration tests**, then add staging load/failure tests when operating production.

## 51. Real-Container Integration Tests: What to Test?

A test suite verifying the dependency/container contract should cover:

1. The application starts successfully from the **packaged JAR** on the target JDK.
2. Real Tomcat opens the expected port or random test port.
3. `/hello` or an equivalent endpoint returns the expected response.
4. Servlet Filters and MVC controller advice execute in the intended order.
5. Request/response encoding, cookies, compression, and header limits behave properly.
6. Size-limited multipart uploads are handled and temp files are cleaned up.
7. HTTPS/forwarded headers work properly behind a proxy (if needed by the app).
8. WebSocket upgrade and reconnect work if used.
9. Graceful shutdown with an in-flight request causes no resource leaks.
10. Application JMX/Actuator metrics reflect runtime accurately.
11. If targeting an external WAR, actually deploy to external Tomcat at the exact version and test requests.
12. The build artifact's dependency graph/SBOM matches the approved baseline.

Do not run only unit tests to conclude that excluding/replacing Tomcat has no HTTP impact.

## 52. Common Spring Boot Startup Errors Related to Server Dependencies

| Symptom | Hypothesis | Investigation Direction |
|---|---|---|
| `Missing ServletWebServerFactory bean` | Tomcat excluded without Jetty/Undertow factory; auto-config excluded | Runtime dependency graph, application type, custom beans |
| `Port 8080 was already in use` | Another process/Connector is bound to the same port | OS listeners, `server.port`, env overrides |
| No Tomcat startup log | Non-web/reactive/other container app, or logging changed | `spring.main.web-application-type`, dependencies, server factory |
| `NoClassDefFoundError: jakarta/servlet/...` | Legacy API or missing Servlet runtime | Boot/Tomcat/library compatibility |
| Servlet initializer error on external WAR | Wrong container version, missing initializer, WAR packaging | WAR classpath, Servlet API version |
| `NoSuchMethodError` in embedded Tomcat | Unsynchronized version override | BOM, resolved embed modules, runtime JARs |
| MVC controller 404 while app starts | Wrong context path, handler scan/mapping, external WAR name | Context mapping and `DispatcherServlet` |
| `server.tomcat.*` has no effect | Actual server is Jetty/Undertow or external Tomcat | Factory/Connector metadata and JMX |
| WebSocket handshake fails after removing JAR | Missing module/endpoint/proxy upgrade config | Dependency tree, proxy, upgrade logs |
| JSP rendering fails on executable JAR | Incompatible JSP engine/packaging | JSP support matrix, WAR layout |
| `OutOfMemoryError` when raising workers | Native thread stack/heap/queue pressure | JVM, Connector, cgroup memory |
| Build passes but production lacks driver | Runtime scope/packaging differs from compile/test | Artifact contents, `runtimeClasspath` |
| Two different servers start | Code manually calls `new Tomcat()` in Spring Boot or double factory | Bean graph, startup logs/listeners |
| CVE scanner flags unnecessary server JAR | Incomplete exclusion or unused starter | Dependency insight/SBOM, packaging |

Investigate in the order **dependency graph → application type → auto-config/factory → actual runtime server → Controller/Filter behavior**, instead of randomly tweaking `server.port` or adding libraries just to "have enough JARs."

## 53. Lab 1: Drawing the Web Starter's Dependency Graph

**Environment:** a separate sample project; do not modify an active production project.

1. Create a Spring Boot Servlet MVC project with `spring-boot-starter-web`.
2. Record the Spring Boot and JDK versions used.
3. Run `mvn dependency:tree` or `./gradlew dependencies --configuration runtimeClasspath`.
4. Locate `spring-webmvc`, `spring-boot-starter-tomcat`, and `tomcat-embed-core`.
5. Record the dependency path from `starter-web` to the actual JARs.
6. Check the Tomcat version managed by the BOM/platform.
7. Package the JAR and inspect `BOOT-INF/lib` to confirm embedded Tomcat.
8. Run `java -jar`, call `/hello`, and verify startup logs.
9. Exclude Tomcat **in a lab branch** and try starting to observe the error without a replacement server.
10. Restore the dependency, rerun, and write an explanation of why Spring MVC cannot open a socket by itself.

The expected outcome is **the resolved dependency graph and runtime evidence**, not just copying diagrams from the documentation.

## 54. Lab 2: Swapping Containers While Keeping Spring MVC

1. Start from a lab app that has a `GET /hello` controller and passing tests on Tomcat.
2. Add an exclusion for `spring-boot-starter-tomcat` in Maven/Gradle.
3. Add `spring-boot-starter-jetty` if supported by the Boot version.
4. Inspect dependency tree/`runtimeClasspath` and ensure no unintended embedded Tomcat remains.
5. Run the app, verify the server is Jetty, and confirm the controller still returns `hello`.
6. Test Servlet Filters, session cookies, multipart, and startup/shutdown.
7. Compare `server.tomcat.*` properties with the replacement container's properties; understand which no longer take effect.
8. Restore Tomcat as default, noting the dependency diff and packaging impact.
9. If the lab/version supports Undertow, test similarly via the corresponding starter.
10. Do not draw conclusions about Jetty/Tomcat performance from a single `/hello` request; benchmark under realistic traffic mixes if needed.

Objective: **the MVC framework contract can stay intact even when the Servlet container implementation changes**, within the compatibility supported by Spring Boot.

## 55. Lab 3: Executable JAR vs. External WAR

1. Create a simple Spring Boot Servlet app with a test endpoint.
2. Run the executable JAR, confirming embedded Tomcat opens the port per `server.port`.
3. Switch packaging to WAR, add `SpringBootServletInitializer`, and set Tomcat dependency scope to `provided`.
4. Build the WAR and inspect `WEB-INF/lib`/`WEB-INF/lib-provided` if using executable repackaging.
5. Deploy onto a **Jakarta/Java-version-compatible** external Tomcat.
6. Verify the app serves URLs under the external deployment's Context path.
7. Change the Connector port on external Tomcat and confirm `server.port` inside the WAR does not control that Connector.
8. Verify `HttpSession`, startup/shutdown lifecycle, logs, and JNDI Resource if present.
9. Run the executable WAR with `java -jar` **only if the artifact is configured to support it**.
10. Document the two bootstrap paths and who owns HTTP server/resource lifecycles.

Do not place duplicate Tomcat embed libraries in `WEB-INF/lib` of an external WAR when the container already supplies the implementation.

## 56. Lab 4: Detecting Version Mismatches

1. On a test project, record a snapshot of the current dependency tree and SBOM.
2. Identify all `org.apache.tomcat.embed` modules and versions.
3. Explain how dependency management/BOM selected them.
4. Simulate a version override **only on a lab branch**, without publishing the artifact.
5. Run `dependencyInsight`/dependency tree to check conflicts/convergence.
6. If the app starts, still run HTTP, WebSocket, multipart, and graceful stop integration tests.
7. Restore BOM-managed versions and verify unified runtime modules.
8. Read release notes/support matrix before deciding on an actual override.
9. Document why `NoSuchMethodError` is not just a "missing dependency."
10. Never deploy deliberately mismatched artifacts to shared/production environments.

The goal is not to cause production errors; the goal is **knowing how to verify version relationships among Boot, Spring Framework, and Tomcat**.

## 57. Lab 5: Configuring and Observing Embedded Tomcat

1. Use Spring Boot + Tomcat `starter-web` in staging.
2. Set `server.port` and `server.tomcat.threads.max` for a small workload.
3. Observe startup logs, JMX ThreadPool, and `GlobalRequestProcessor` ObjectNames.
4. Send valid requests and calculate request rate from counters over time.
5. Create a `WebServerFactoryCustomizer` changing a supported Connector attribute.
6. Verify the effective value, not just the YAML file or Java setter.
7. Test graceful shutdown while a valid request is in flight.
8. Compare against JDBC pool metrics if adding the JDBC starter and a test DB.
9. Scale out to two instances on two ports and observe each JVM having its own Tomcat/pool.
10. Clean up resources, shut down the JVMs, and verify sockets/threads no longer exist after stop.

Do not run HTTP floods or trigger OOMs to "verify" limits; use bounded loads with stop thresholds and explicit authorization.

## 58. Operational Procedure When Adding or Changing Web Server Dependencies

1. **Inventory:** Boot/JDK/Spring Framework versions, JAR/WAR packaging, Servlet/Jakarta API baseline.
2. **Dependency graph:** run Maven/Gradle runtime graph, recording starter/server implementation and module versions.
3. **Owner:** who owns Connector, JNDI, JVM flags, Executor/ThreadPool, TLS, and health/readiness.
4. **Change intent:** changing the server container or only modifying a Servlet/MVC feature?
5. **BOM/compatibility:** check support matrix and advisories/version patches.
6. **Scope:** ensure compile/runtime/provided align with executable JAR/external WAR.
7. **Packaging verification:** inspect actual JAR/WAR and SBOM, not just the source dependency list.
8. **Integration tests:** HTTP routing, filters, sessions, WebSocket, multipart, TLS/proxy, graceful stop.
9. **Load test:** p95/p99, throughput, errors, CPU/GC, worker saturation, JDBC/DB capacity.
10. **Canary:** deploy one node; confirm server identity, config effect, request success, and security policy.
11. **Gradual rollout:** maintain headroom for JAR/WAR versions and shared DB connection counts.
12. **Rollback:** be ready to revert to a known-good container/dependencies if regression occurs.
13. **Document:** update architecture, health/metrics, config ownership, incident runbooks, and service inventory.

When changing a server dependency, risk lies in **HTTP semantics, packaging, and operations**, not only whether code compiles.

## 59. Production Checklist

- [ ] Confirmed `spring-boot-starter-web` is for Servlet MVC rather than confused with WebFlux/non-web.
- [ ] Obtained actual dependency tree/`runtimeClasspath` and understand the branch pulling Tomcat.
- [ ] Know which Spring Boot BOM/platform manages Tomcat and Servlet dependencies.
- [ ] Not overriding embed modules to arbitrary versions or mixing incompatible Tomcat/Servlet APIs.
- [ ] Understand `spring-webmvc`/`DispatcherServlet` differs from Tomcat `Connector`/`Context`.
- [ ] Only the intentionally chosen servlet container implementation exists on the runtime classpath.
- [ ] When switching to Jetty/Undertow, confirmed the starter is supported by the Boot version.
- [ ] Not treating `server.tomcat.*` as effective when runtime is another server/external container.
- [ ] `server.port`, context path, filters, listeners, and MVC routing are verified.
- [ ] Executable JAR packaging contains Tomcat embed JARs in the runtime artifact as expected.
- [ ] External WAR has `SpringBootServletInitializer` and appropriate Tomcat scope.
- [ ] Servlet namespace `jakarta.servlet`/`javax.servlet` matches Boot/JDK/external Tomcat version.
- [ ] Understand `javax.sql.DataSource` still belongs to Java SE.
- [ ] JSP engine/WebSocket/validation/security modules are added only as actually needed.
- [ ] JDBC/Actuator/Security/JPA are not assumed to come built-in with `starter-web`.
- [ ] TLS, forwarded headers, secure cookies, and proxy trust are configured.
- [ ] Servlet Filters/MVC Security are verified with integration tests.
- [ ] Graceful shutdown, readiness, and resource cleanup exist under load.
- [ ] CPU/heap/direct memory/ThreadPool/connection limits are configured from measured capacity.
- [ ] Not using `MockMvc` to replace all tests running over a real HTTP Connector.
- [ ] Verified runtime artifacts inside JAR/WAR via inspection/SBOM.
- [ ] CVEs and dependency updates are managed via Boot-compatible releases.
- [ ] Each deployment has JVM/Tomcat/application monitoring and clear per-node labels.
- [ ] Canary, rollback, and database/session compatibility exist for rolling updates.
- [ ] Operational docs explicitly state who owns Tomcat lifecycle: Boot process or external container.

## 60. Self-Check Questions

1. How does a Spring Boot Starter differ from a regular implementation library?
2. Through what dependency relationship does `spring-boot-starter-web` pull embedded Tomcat?
3. Why can `spring-webmvc` not receive HTTP requests over TCP by itself?
4. Does `jakarta.servlet-api` replace the Tomcat implementation?
5. How does the BOM reduce version errors, and why is overriding Tomcat outside the BOM risky?
6. How does Maven `provided` differ from `compile` in an external WAR?
7. How do Gradle `implementation` and `compileOnly` affect the runtime JAR?
8. If you exclude Tomcat without adding another servlet server, what error might an MVC app hit?
9. When switching to Jetty, do you need to change Controller/`DispatcherServlet` classes or only server dependency/config?
10. Why should you check the support matrix before using the Undertow starter?
11. If both Tomcat and Jetty appear, how do you identify which factory is actually running?
12. How does `TomcatServletWebServerFactory` differ from a Tomcat Connector and `DispatcherServlet`?
13. Why does an executable Boot JAR usually not read an external `server.xml`?
14. What is the job of `SpringBootServletInitializer` when deploying a WAR?
15. Why cannot a Boot 3/Jakarta WAR simply be deployed onto Tomcat 9/`javax.servlet`?
16. Does `javax.sql.DataSource` need to change to `jakarta.sql.DataSource` when upgrading to Boot 3?
17. When using `@WebMvcTest`, do requests pass through a real network Connector?
18. What extra things does `@SpringBootTest(RANDOM_PORT)` verify?
19. Why may JSP require different packaging and dependencies than REST JSON?
20. Does WebSocket functionality appear automatically just because the Tomcat WebSocket module is present?
21. What does `server.tomcat.threads.max` control? Does it affect external Tomcat?
22. Does `starter-web` automatically create a JDBC DataSource, Spring Security, and Actuator?
23. Why can a newer `tomcat-embed-core` library cause `NoSuchMethodError` with other modules?
24. How do you check the real Tomcat version inside a packaged JAR/WAR?
25. If requests return 404 even though Tomcat started, how would you inspect context path, `DispatcherServlet`, and controller mapping?
26. When switching containers, which HTTP/TLS/session/WS tests must be rerun?
27. Why are server dependencies a matter of packaging, security, and operations rather than just compilation?

## 61. Conclusion

`spring-boot-starter-web` is a **purpose-built dependency bundle** for building **Spring MVC applications on the Servlet stack**. In many traditional Spring Boot Servlet setups, it pulls in `spring-boot-starter-tomcat` and `tomcat-embed-*` modules, enabling Spring Boot to create the Servlet container via `ServletWebServerFactory` and receive HTTP requests without an external `server.xml`. However, **Tomcat is the runtime implementation**, whereas `spring-webmvc`/`DispatcherServlet` is the MVC processing framework; the two cooperate through the Servlet API and Container lifecycle.

To stay in control of dependency relationships, you must **read the dependency tree/runtime classpath, use the BOM to maintain version alignment, distinguish compile/runtime/provided, inspect the packaged artifact, and verify Servlet/Jakarta compatibility**. When switching servers, exclude Tomcat and add a container supported by your Boot version; when deploying a WAR to external Tomcat, hand Connector/lifecycle ownership to the external server and verify `SpringBootServletInitializer`/scope. The web starter does not automatically provide databases, security, Actuator, or production observability: those require separate dependencies, configuration, and testing.

Understanding **starter → transitive dependencies → auto-configuration → container runtime → Servlet/MVC request flow** helps prevent version skew, duplicate servers, broken WAR/JAR packaging, and failures that surface only after deployment. A trustworthy Spring Boot/Tomcat application requires a transparent dependency graph, real HTTP integration tests, security patches, runtime metrics, and appropriate canary/rollback plans.

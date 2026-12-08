# `SpringBootServletInitializer` and `provided` Dependency Configuration

## 1. Lesson Goals and Scope

A Spring Boot project using Spring MVC commonly runs via `java -jar`: Spring Boot creates an embedded servlet container, initializes the `ApplicationContext`, and serves HTTP. However, in organizations operating **standalone Apache Tomcat** with centralized Connectors, TLS, logging, monitoring, JNDI, and WAR deployment pipelines, the same application may need packaging as a WAR so the **running Tomcat instance** manages the Servlet Context lifecycle. Moving from an executable JAR to a deployable WAR hinges on two critical pieces:

1. Providing a class extending **`SpringBootServletInitializer`** so the external Servlet container has an entry point to initialize the Spring Boot application.
2. Marking the embedded servlet container dependency as **`provided`** (Maven) or **`providedRuntime`** (Gradle) so the external container does not collide with servlet engine libraries bundled inside the app.

This lesson belongs to the **Spring Boot** chapter of the Apache Tomcat architecture and operations module, so it goes beyond two lines of config: we examine classloading, WAR layouts, building/deploying/testing, configuration boundaries between Spring Boot and Tomcat, common production failures, and rollback procedures.

After this lesson, you can:

- Distinguish executable JAR, executable WAR, and ordinary/deployable WAR.
- Explain why `main()` is not the entry point Tomcat invokes when deploying a WAR.
- Write a clean `SpringBootServletInitializer` for Spring Boot 3.5 on Tomcat 10.1.
- Understand `SpringApplicationBuilder.configure` and how it differs from `SpringApplication.run`.
- Configure Maven `packaging=war` and `spring-boot-starter-tomcat` scope `provided`, or Gradle `war` plugin and `providedRuntime`.
- Inspect `WEB-INF/classes`, `WEB-INF/lib`, and `WEB-INF/lib-provided` inside a WAR and understand runtime classpath implications.
- Understand transitive dependencies, `providedCompile`/`compileOnly`, and duplicate Tomcat/Servlet API errors.
- Identify Java, Spring Boot, Servlet/Jakarta, and Tomcat version constraints.
- Deploy a WAR under the right Context path, manage profiles/config/secrets, Servlet filters, and JNDI.
- Diagnose 404s, `ClassNotFoundException`, `LinkageError`, `ServletException`, deployment failures, or double-initializing apps.
- Establish smoke tests, CI validation, canaries, thread/classloader leak checks, and a production checklist.

Primary examples use **Spring Boot 3.5.x, Java 17/21, Tomcat 10.1, and Jakarta Servlet 6.0**. This technical stack is supported in Spring Boot 3.5 documentation; exact patch releases must follow your BOM and security policy at build time. Examples do not imply a Spring Boot 4 WAR can deploy onto Tomcat 10.1.

## 2. Check Compatibility Before Writing Code

When working with Servlet containers, version mismatches fail before any controller executes. A WAR might compile and run on an embedded container yet fail when external Tomcat scans classes, loads the Servlet initializer, or creates the Spring `ApplicationContext`.

| Component | Illustrative Branch for Tomcat 10.1 | Key Reminders |
|---|---|---|
| Spring Boot | 3.5.x | Uses Spring Framework 6.2 and Jakarta APIs |
| Java | Minimum 17; e.g., 17 or 21 | Build/CI compiler and Tomcat JVM must match class file target |
| Apache Tomcat | 10.1.x | Servlet 6.0; provides Jakarta Servlet implementation |
| Servlet API | `jakarta.servlet` (Servlet 6.0) | Do not use legacy Tomcat 9 `javax.servlet` in a Boot 3.5 WAR |
| Spring MVC starter | `spring-boot-starter-web` | Pulls embedded Tomcat transitively unless scope is overridden |
| Tomcat dependency in WAR | `spring-boot-starter-tomcat` with Maven `provided` or Gradle `providedRuntime` | External Tomcat provides the servlet engine at deploy time |
| Spring Boot 4.x | Out of scope for Tomcat 10.1 examples | Requires Servlet 6.1 / Jakarta EE 11; pair with Tomcat 11 |

**Warning on Spring Boot 4:** current documentation shows Spring Boot 4.x requires Servlet 6.1+ and targets Tomcat 11.x. Tomcat 10.1 only implements Servlet 6.0, so simply bumping Boot from 3.x to 4.x in `pom.xml` while staying on Tomcat 10.1 is an incompatible upgrade. If upgrading to Boot 4, plan to upgrade the container and matching dependencies together. Conversely, while staying on Tomcat 10.1, stay on a matching supported Boot branch and patch CVEs on that branch.

### 2.1. Do Not Check Only "Java Version" on Your Laptop

At least three Java runtimes can differ:

~~~text
Developer workstation: Which JDK does Maven/Gradle use?
CI build runner:       Which compiler toolchain release?
Tomcat service:        Which JVM/version runs the service?
~~~

If a project compiles Java 21 bytecode while the Tomcat service runs Java 17, deployment can fail with `UnsupportedClassVersionError`. Do not hack around it by copying a JDK from a dev machine; align Java toolchains, the service JVM, and dependency compatibility.

### 2.2. `javax.servlet` and `jakarta.servlet`

Spring Boot 3.x + Tomcat 10.1 use:

~~~java
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
~~~

Whereas legacy apps built for Tomcat 9 used `javax.servlet.*`. The two namespaces are binary-incompatible. Marking `starter-tomcat` `provided` **does not convert namespaces** in application code, security filters, or legacy libraries.

Meanwhile, `javax.sql.DataSource` and `javax.naming.InitialContext` remain Java SE APIs; never rename them to `jakarta.sql.*` or `jakarta.naming.*`. Migrations must separate Jakarta EE APIs from JDK-bundled APIs.

## 3. Three Spring Boot Run Models and Container Boundaries

~~~mermaid
flowchart TB
    subgraph J["Executable JAR: java -jar app.jar"]
      J1["Spring Boot loader / main()"] --> J2["Embedded Tomcat"]
      J2 --> J3["Spring ApplicationContext + Servlet MVC"]
    end
    subgraph W["Deployable WAR: Tomcat standalone"]
      T1["Tomcat Service / Host / Context"] --> T2["Servlet SPI / WebApplicationInitializer"]
      T2 --> T3["SpringBootServletInitializer.configure()"]
      T3 --> T4["Spring ApplicationContext + Servlet MVC"]
    end
~~~

### 3.1. Executable JAR

~~~sh
java -jar orders-app.jar
~~~

The main class calls `SpringApplication.run`. Spring Boot auto-configuration builds an embedded servlet web server when classpath dependencies and application type match. Properties such as `server.port` and `server.tomcat.*` normally apply to the embedded web server created by the application.

### 3.2. Deployable WAR in External Tomcat

~~~text
Tomcat starts
  -> Deploys orders.war as a Servlet Context
  -> Discovers Spring Servlet initializer
  -> SpringBootServletInitializer builds SpringApplication
  -> Initializes ApplicationContext, DispatcherServlet, Filters
  -> Tomcat Connector accepts and dispatches requests
~~~

Tomcat **already exists** and owns HTTP Connectors, ports, ThreadPools, Host/Context, classloaders, TLS, and lifecycle. Spring Boot must not spawn an extra embedded Tomcat inside the WAR to "open another port" in this mode.

### 3.3. Executable WAR Has Two Launch Modes

When repackaged by the Spring Boot Maven/Gradle plugin, a WAR artifact can both deploy to external Tomcat and run directly:

~~~sh
java -jar orders.war
~~~

In `java -jar` mode, the Spring Boot launcher reads embedded container libraries from `WEB-INF/lib-provided` to start the server. In external Tomcat deployment mode, the container uses the standard webapp classpath and excludes JARs inside `WEB-INF/lib-provided` from the webapp runtime classpath. **`provided` does not mean those libraries vanish from an executable WAR**; their packaging path supports both modes cleanly.

Never run `java -jar` and deploy the same WAR to Tomcat assuming both share the same port, configuration, and lifecycle. They are separate processes and configurations.

## 4. What Does `SpringBootServletInitializer` Actually Do?

`SpringBootServletInitializer` resides in package:

~~~text
org.springframework.boot.web.servlet.support.SpringBootServletInitializer
~~~

It integrates Spring Boot into Spring Framework's Servlet SPI initialization (Servlet 3.0+) via `WebApplicationInitializer`/`ServletContainerInitializer`. When a container deploys a WAR, Spring Framework discovers and invokes the initializer instead of calling `public static void main(String[] args)`.

### 4.1. One Application Class Serving Both WAR and `java -jar`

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

In this code:

1. `@SpringBootApplication` enables configuration, auto-configuration, and component scanning from the appropriate root package.
2. `extends SpringBootServletInitializer` lets an external container bootstrap `SpringApplication`.
3. `configure(SpringApplicationBuilder)` registers the configuration source class Spring loads inside the Servlet container.
4. `main()` is the entry point for executable JAR/WAR runs; Tomcat **does not need to call it** during external WAR deployment.
5. `SpringBootServletInitializer` is not a universal drop-in for every legacy `web.xml` setup, though typical Boot MVC apps operate without `web.xml`.

### 4.2. Why Does `configure` Return the Builder?

`configure` is invoked by the framework while initializing the application in the servlet container. Normally it only registers the primary configuration source:

~~~java
@Override
protected SpringApplicationBuilder configure(
        SpringApplicationBuilder builder) {
    return builder.sources(OrdersApplication.class);
}
~~~

Never call `builder.run()` inside `configure`. `SpringBootServletInitializer` orchestrates running `SpringApplication`; calling `run()` manually inside `configure` or calling `main()` from another `ServletContextListener` can create duplicate contexts and break lifecycle control.

### 4.3. `main()` and `configure()` Follow Different Call Paths

| Scenario | Entry Point | Primary Initialization Logic |
|---|---|---|
| `java -jar orders.jar` | `main()` | `SpringApplication.run` |
| `java -jar orders.war` | `main()` via Spring Boot launcher | `SpringApplication.run` |
| Tomcat deploys `orders.war` | Servlet container initializer | `SpringBootServletInitializer.configure` |
| Pure unit test | JUnit/test runner | Test context if initialized |

That is why putting critical setup solely inside `main()` leaves external WARs missing configuration. To share customizations across both run modes, extract common builder logic into a shared helper called by both `main` and `configure`.

### 4.4. Sharing Builder Customizations Across Both Modes

~~~java
package com.example.orders;

import org.springframework.boot.Banner;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.builder.SpringApplicationBuilder;
import org.springframework.boot.web.servlet.support.SpringBootServletInitializer;

@SpringBootApplication
public class OrdersApplication extends SpringBootServletInitializer {

    @Override
    protected SpringApplicationBuilder configure(
            SpringApplicationBuilder builder) {
        return customize(builder);
    }

    public static void main(String[] args) {
        customize(new SpringApplicationBuilder()).run(args);
    }

    private static SpringApplicationBuilder customize(
            SpringApplicationBuilder builder) {
        return builder
                .sources(OrdersApplication.class)
                .bannerMode(Banner.Mode.OFF);
    }
}
~~~

Never hardcode production-only profiles, credentials, TCP ports, or file paths into this helper. Environment-dependent values belong in managed profiles, external configs, or secret injection.

### 4.5. Why Not Manually Start Embedded Tomcat Inside `configure`?

An external WAR already has a Tomcat Server and `ServletContext`. If code manually creates a new `Tomcat` or forces an embedded server inside the initializer, you risk port conflicts, thread leaks, duplicate application contexts, and broken lifecycles. `SpringBootServletInitializer` exists to **attach Boot to the host container**, not nest another server inside it.

## 5. Maven: `war` Packaging and `provided` Scope

In Maven, two independent pieces are needed:

1. Build a WAR instead of the default JAR.
2. Let external Tomcat supply container dependencies at deploy time.

### 5.1. Example `pom.xml` for Spring Boot 3.5.x

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>3.5.16</version>
        <relativePath/>
    </parent>

    <groupId>com.example</groupId>
    <artifactId>orders</artifactId>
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
        <finalName>orders</finalName>
        <plugins>
            <plugin>
                <groupId>org.springframework.boot</groupId>
                <artifactId>spring-boot-maven-plugin</artifactId>
            </plugin>
        </plugins>
    </build>
</project>
~~~

Version `3.5.16` here illustrates a patch within the 3.5 line; do not treat it as permanent. Pick an approved patch after checking dependencies, CVEs, and the corresponding BOM. With `spring-boot-starter-parent`, Maven inherits dependency management and plugin defaults for common workflows. Without the parent, import the Spring Boot BOM and configure plugin versions and the `repackage` goal explicitly.

### 5.2. Why Declare Both `starter-web` and `starter-tomcat`?

`spring-boot-starter-web` carries a **transitive** dependency on `spring-boot-starter-tomcat` in normal Spring MVC builds. To override the servlet container's scope from default compile/runtime to `provided`, we declare `spring-boot-starter-tomcat` directly with `<scope>provided</scope>`. Maven conflict mediation honors the direct declaration's scope while keeping Spring MVC and other required libraries packaged in the WAR.

Never mark **`starter-web` itself** as `provided`: external Tomcat provides neither Spring MVC, Spring Boot auto-configuration, nor app libraries. Doing so strips the framework from the WAR and throws `ClassNotFoundException` on startup.

### 5.3. Distinguishing Maven Scopes

| Scope | Compile Classpath | Test Classpath | Deployable WAR Runtime (`WEB-INF/lib`) | Use Case |
|---|---|---|---|---|
| `compile` | Yes | Yes | Usually in `WEB-INF/lib` | Spring MVC, app logic libraries |
| `runtime` | Not at compile time, yes at runtime | Yes | In `WEB-INF/lib` | JDBC client drivers or runtime-only modules |
| `provided` | Yes | Yes | Not in `WEB-INF/lib`; provided by container/runtime | Servlet container libraries |
| `test` | Test only | Yes | No | JUnit, Spring Boot Test |
| `system` | Relies on local path | Yes with caveats | Unsuitable for reproducible packaging | Avoid in standard apps |

`provided` scope is not synonymous with `optional`. `optional` stops transitive propagation to downstream consumers, whereas `provided` declares the dependency exists in the target runtime environment.

### 5.4. With `dependencyManagement` and BOM

If a project imports the Spring Boot BOM instead of inheriting `starter-parent`, versions are managed by the BOM, yet WAR building/repackaging still requires explicit plugin setup. Do not expect importing the BOM to change packaging to WAR or configure `spring-boot:repackage` automatically.

Inspect the effective POM and Maven dependency tree when suspecting scope overrides:

~~~sh
./mvnw help:effective-pom
./mvnw dependency:tree -Dincludes=org.apache.tomcat.embed
./mvnw dependency:tree -Dincludes=jakarta.servlet
~~~

These commands require a real project with Maven Wrapper. This document illustrates inspection steps rather than asking you to build the current learning repo. On Windows/Linux toolchains, run `mvnw.cmd` or `mvn` accordingly.

### 5.5. When Not to Use `provided`?

Do not mark as `provided`:

- Spring Boot autoconfigure, Spring Context, or Spring MVC, which Tomcat never provides.
- Jackson/validation/database drivers needed privately by the WAR unless explicitly container-provided by architecture.
- Service clients and DTO libraries called directly by application code.
- Spring Security filters and authentication integrations owned by the WAR.

For JDBC drivers, verify DataSource ownership: if Tomcat manages a JNDI DataSource in the server common classloader, the driver usually belongs in Tomcat `lib` under controlled scope; if the app manages `HikariDataSource` inside the WAR, the driver is normally an app `runtime` dependency. Never mark all JDBC drivers `provided` blindly simply because Tomcat is the container.

## 6. Gradle: `war` Plugin and `providedRuntime`

Gradle's War plugin defines its own provided configurations. **`providedRuntime` differs from `compileOnly`**: Gradle's War plugin puts `providedRuntime` dependencies onto runtime/test-runtime classpaths while excluding them from `WEB-INF/lib` in the deployable WAR.

### 6.1. `build.gradle` (Groovy DSL) for Boot 3.5

~~~groovy
plugins {
    id 'java'
    id 'war'
    id 'org.springframework.boot' version '3.5.16'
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

tasks.named('bootWar') {
    archiveFileName = 'orders.war'
}
~~~

The `io.spring.dependency-management` plugin version is illustrative for this branch; check compatible versions for your actual Gradle version. When using Gradle-native BOM/`platform` strategies, that plugin may be unnecessary, yet ensure Boot dependency versions remain consistently aligned.

### 6.2. `build.gradle.kts` (Kotlin DSL)

~~~kotlin
plugins {
    java
    war
    id("org.springframework.boot") version "3.5.16"
    id("io.spring.dependency-management") version "1.1.7"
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
    providedRuntime("org.springframework.boot:spring-boot-starter-tomcat")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
}

tasks.named<org.springframework.boot.gradle.tasks.bundling.BootWar>("bootWar") {
    archiveFileName.set("orders.war")
}
~~~

In Gradle 7/8, exact syntax and task APIs depend on the Spring Boot plugin version. This example illustrates applying `war`, `providedRuntime`, and `bootWar` naming; real projects must pin compatible Gradle wrapper and Boot plugin versions.

### 6.3. `providedRuntime` Is Not `compileOnly`

| Configuration | Compile Classpath | Runtime / Test Runtime | `WEB-INF/lib` | When to Use |
|---|---|---|---|---|
| `implementation` | Yes | Yes | Yes | Libraries required by the application |
| `runtimeOnly` | Not for main compile | Yes | Yes | Runtime-only dependencies |
| `compileOnly` | Yes | Absent from runtime/test runtime by default | No | Compile-only annotations/APIs |
| `providedCompile` | Yes | Yes per War plugin | No | Container-provided compile dependencies |
| `providedRuntime` | Per War plugin, ensures runtime/test availability | Yes | No | Embedded container starter |

Spring Boot recommends **`providedRuntime`** over `compileOnly` for the embedded servlet container when building a deployable WAR. Using `compileOnly` breaks tests running embedded web environments due to missing Tomcat on the test runtime classpath. Using `implementation` for `starter-tomcat` places Tomcat implementation JARs inside `WEB-INF/lib` to clash with the real container.

### 6.4. Provided Dependencies Have Transitive Reach

Gradle's War plugin explicitly specifies that provided configurations act transitively. Marking a dependency provided can pull its transitive dependencies out of `WEB-INF/lib` as well, even if partly declared via `implementation`. Always inspect resolved `runtimeClasspath` and the actual archive rather than guessing from `build.gradle` text alone.

Example:

~~~sh
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency tomcat-embed-core --configuration runtimeClasspath
./gradlew bootWar
~~~

Never fiddle with dependency scopes merely to "make tests pass" without inspecting the output archive and external Tomcat classpath.

## 7. Anatomy of a Properly Structured Executable WAR

A WAR is not just a renamed JAR. It is an archive following Servlet/Jakarta web application conventions with `WEB-INF`, classes, and libraries. When repackaged by the Spring Boot plugin, it also includes the loader for `java -jar` execution.

~~~text
orders.war
├── META-INF/
│   └── MANIFEST.MF
├── org/springframework/boot/loader/...        (Spring Boot loader, if repackaged)
├── WEB-INF/
│   ├── classes/
│   │   ├── com/example/orders/OrdersApplication.class
│   │   ├── com/example/orders/OrdersController.class
│   │   └── application.properties
│   ├── lib/
│   │   ├── spring-webmvc-<version>.jar
│   │   ├── spring-boot-<version>.jar
│   │   └── application-libraries-...
│   └── lib-provided/
│       ├── tomcat-embed-core-<version>.jar
│       ├── tomcat-embed-el-<version>.jar
│       └── other-provided-runtime-libraries-...
└── ...
~~~

JAR names are illustrative; actual entries depend on the BOM, plugins, and dependency graph.

### 7.1. `WEB-INF/classes`

Contains compiled application classes and resources on the WAR classpath, visible to Tomcat's webapp classloader. Spring Boot scans `@Configuration`/`@Component`/`@Controller` from the root package; if the main application class sits in a narrow subpackage excluding controllers, the WAR may deploy cleanly yet return 404s.

### 7.2. `WEB-INF/lib`

Contains JARs **the app needs at runtime when deployed externally**: Spring Boot, Spring MVC, Jackson, and non-provided dependencies. External Tomcat does not supply Spring Boot or Spring MVC simply because the artifact is a WAR.

### 7.3. `WEB-INF/lib-provided`

In an executable WAR created by the Spring Boot plugin, provided dependencies go into `WEB-INF/lib-provided`. The Spring Boot launcher reads them when executed via `java -jar`. External Tomcat deployment normally puts only `WEB-INF/classes` and `WEB-INF/lib` onto the webapp classpath, ignoring `WEB-INF/lib-provided` as webapp libraries.

**Critical distinction:** seeing `tomcat-embed-core` inside `WEB-INF/lib-provided` **does not mean** the WAR injects embedded Tomcat into external Tomcat's runtime. Conversely, seeing `tomcat-embed-core` inside `WEB-INF/lib` is a red flag to check scope/build config.

### 7.4. Plain WAR vs. `bootWar`

| Artifact / Task | Primary Characteristics | What to Verify |
|---|---|---|
| Maven `war` without repackage | Standard Servlet deployable WAR | Has `WEB-INF/classes`/`lib` and valid compile |
| Maven WAR with `spring-boot:repackage` | Executable WAR with Boot launcher | Has launcher/manifest and `lib-provided` |
| Gradle `war` | Standard WAR | Has `WEB-INF` and non-provided libs |
| Gradle `bootWar` | Boot-plugin executable WAR | Has Boot launcher and `lib-provided` |

In some builds, both a plain WAR and a `bootWar` are emitted with classifiers or alternate names. **Never accidentally deploy** `*.war.original` (if generated), the wrong plain archive, or a stale build artifact with a similar name. CI should publish exact filenames and verified checksums/hashes.

### 7.5. Inspecting WAR Contents Instead of Guessing

With JDK's `jar` tool:

~~~sh
jar tf target/orders.war | grep 'WEB-INF/'
~~~

On Windows PowerShell without `grep` by default:

~~~powershell
jar tf target/orders.war | Select-String "WEB-INF/"
~~~

With Gradle:

~~~sh
jar tf build/libs/orders.war
~~~

Look for:

~~~text
WEB-INF/classes/com/example/orders/OrdersApplication.class
WEB-INF/lib/spring-webmvc-...
WEB-INF/lib-provided/tomcat-embed-core-...
~~~

**Red flags:**

- Missing `OrdersApplication.class` or initializer class → broken packaging/compilation.
- Missing Spring Boot/Spring MVC JARs in `WEB-INF/lib` → accidentally marked `provided` or excluded.
- Both `javax.servlet-api` and `jakarta.servlet-api` mixed, or embedded Tomcat JARs inside `WEB-INF/lib` → classloading conflict risk.
- Missing manifest/Boot launcher while CI runs `java -jar` on the WAR → wrong artifact type.

### 7.6. Do Not Judge Correctness by File Size

A repackaged executable WAR is larger because it includes `lib-provided` for `java -jar`; that alone does not imply duplicate classloading in external Tomcat. What matters is **placement** inside the archive and how Tomcat loads it.

Conversely, an unusually tiny WAR may be missing Spring Boot libraries due to overly broad `provided` scopes. Build success only proves an archive was created—not that a Servlet container can bootstrap it.

## 8. Minimal Controller and Project Layout Example

Maven project structure:

~~~text
orders/
├── pom.xml
├── src/
│   ├── main/
│   │   ├── java/com/example/orders/
│   │   │   ├── OrdersApplication.java
│   │   │   └── OrdersController.java
│   │   └── resources/
│   │       └── application.properties
│   └── test/java/com/example/orders/
│       └── OrdersApplicationTests.java
└── target/orders.war   (after package)
~~~

Controller:

~~~java
package com.example.orders;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import java.util.Map;

@RestController
public class OrdersController {

    @GetMapping("/api/health")
    public Map<String, String> health() {
        return Map.of("status", "ok");
    }
}
~~~

With Context path `/orders`, the external URL is:

~~~text
http://localhost:8080/orders/api/health
~~~

Spring MVC's internal Servlet mapping remains `/api/health`; Tomcat strips/handles the `/orders` context path externally. Never map the controller to `"/orders/api/health"` just because the WAR is named `orders`, unless you intentionally want `/orders/orders/api/health`.

### 8.1. One `SpringBootServletInitializer` Is Enough

In a simple app, putting `SpringBootServletInitializer` directly on `OrdersApplication` is cleanest. Do not create multiple subclasses discovered by Servlet SPI inside one WAR bootstrapping contexts unintentionally. Initializers left over from a legacy Spring XML app can also create a second `DispatcherServlet` alongside Boot's auto-configuration.

### 8.2. Package Scanning

`@SpringBootApplication` in `com.example.orders` scans that package and subpackages by convention. Placing controllers in `com.example.api` outside that hierarchy prevents Spring from finding those beans. Check package hierarchy before tweaking Tomcat mappings or load balancers.

### 8.3. Apps Normally Need No `web.xml`

When Servlet initializers are supported by the container, a Boot MVC WAR registers `DispatcherServlet` and filters via Spring Boot auto-configuration. When migrating an older Servlet app with `web.xml`, you may still need to port servlet/filter/listener mappings, context parameters, or XML contexts into Java config.

Never delete an existing `web.xml` in a legacy app without an inventory first: security filters, listeners, or servlet mappings can silently disappear on deploy.

## 9. Building and Testing Both Modes

### 9.1. Maven Package

~~~sh
./mvnw clean package
~~~

With the `pom.xml` from section 5, expected artifact:

~~~text
target/orders.war
~~~

If Maven's `repackage` goal runs via parent/plugin, the WAR can be both deployable and executable. Check manifest and actual contents rather than judging from the `*.war` suffix.

### 9.2. Running an Executable WAR When Appropriate

~~~sh
java -jar target/orders.war
~~~

Here the Spring Boot launcher boots the embedded servlet container. With no `server.port` override and no port collision, it typically binds 8080. If external Tomcat also runs on 8080 on the same host, change one port to avoid `BindException`.

### 9.3. Gradle Build

~~~sh
./gradlew clean bootWar
~~~

Output normally lives at `build/libs/orders.war` when `archiveFileName` is configured. Check exact task output paths rather than wildcard-picking the first WAR in a multi-file directory.

### 9.4. Tests Must Cover Both Modes If Both Are Supported

Unit tests/Spring MVC slice tests do not prove external Tomcat deployment works. Complete verification requires:

- Testing that Spring `ApplicationContext` starts under the build classpath.
- `@SpringBootTest` with an embedded web environment if production also uses `java -jar`.
- Deploying the real WAR onto Tomcat 10.1 with the target JVM/Servlet environment.
- Testing HTTP endpoints, security filters, serialization, JNDI, health, and shutdown/redeploy.

`providedRuntime` for Tomcat ensures embedded integration tests still have the container on the test classpath. If tests break after switching to `compileOnly`, fix the dependency scope rather than deleting tests.

## 10. Deploying a WAR to Standalone Tomcat

Assume Tomcat is installed, configured, and managed separately from the application. Use `CATALINA_BASE` to target the exact running instance rather than copying artifacts into another Tomcat directory on the same machine.

### 10.1. Deploying via `webapps` When `autoDeploy` Fits

Simple layout example:

~~~text
$CATALINA_BASE/webapps/orders.war
~~~

When the Host enables `deployOnStartup`/`autoDeploy`, Tomcat deploys the WAR as Context `/orders`. In production, policy may use Tomcat Manager, Context descriptors, symlinks, or orchestrators; do not assume copying a WAR is enough.

Tomcat Host configures `appBase` and Context path. For root context `/`, the artifact is typically named `ROOT.war`; for Context path `/orders/api`, Tomcat's auto-deploy convention uses `#`, e.g., `orders#api.war`.

### 10.2. Illustrative Copy Command

~~~sh
cp target/orders.war "$CATALINA_BASE/webapps/orders.war"
~~~

Appropriate only where copying into `webapps` is permitted with proper verification/rollback workflows. Never hot-copy over an active exploded directory in production while requests are still draining.

### 10.3. Verifying Startup Logs and Endpoints

~~~sh
curl -i http://localhost:8080/orders/api/health
~~~

An HTTP 200 proves only that the route responded at that instant; verify Spring profiles, JNDI, DB, authorization, and readiness when dependencies exist.

Tomcat logs record context deployment while Spring Boot logs record `ApplicationContext` startup. On startup failure, trace the **very first root cause** across Catalina/container logs and Spring stack traces rather than looking only at `"Deployment of web application archive completed"`.

### 10.4. Using External Context Descriptors

In production, a file at:

~~~text
$CATALINA_BASE/conf/Catalina/localhost/orders.xml
~~~

can define deployment settings and JNDI resources. `Catalina/localhost` corresponds to the default Engine/Host; different Hosts use different directories.

An external Context descriptor can take precedence over `META-INF/context.xml` inside the WAR. Never rename a WAR assuming JNDI resources in `orders.xml` automatically follow the new Context name; follow Tomcat Host deployment rules.

### 10.5. Failover, Sessions, and Classloaders

When deploying one Boot WAR across two Tomcat nodes:

- Each node runs its own Spring `ApplicationContext` and webapp classloader.
- Spring singleton beans are singletons **only per `ApplicationContext`**, not cluster-wide.
- In-memory sessions and caches are not shared automatically across nodes.
- `@Scheduled` jobs on both nodes fire concurrently unless coordinated via ownership/leader election/idempotency for once-only work.
- Database pools, Tomcat Executors, JNDI resources, and TLS certs must be configured and monitored per instance.

`SpringBootServletInitializer` solves **WAR startup only**, not clustering, distributed locks, or session replication.

## 11. Who Owns Port, Context Path, and Connector?

A classic misconfiguration sets:

~~~properties
server.port=9090
server.servlet.context-path=/orders
server.tomcat.threads.max=400
server.ssl.enabled=true
~~~

expecting a WAR deployed onto standalone Tomcat to listen on 9090, mount at `/orders`, and turn on TLS via Spring settings.

### 11.1. Rules When External Tomcat Owns the Web Server

| Configuration | Embedded JAR / Executable WAR | WAR Deployed on External Tomcat |
|---|---|---|
| `server.port` | Spring Boot sets embedded listening port | Tomcat Connector port lives in `server.xml`/service config |
| `server.servlet.context-path` | Spring Boot sets embedded context path | Tomcat Host/Context or WAR filename sets context path |
| `server.tomcat.threads.max` | Configures embedded Tomcat threads | Does not change standalone Tomcat's `ThreadPool` |
| `server.ssl.*` | Configures embedded HTTPS | Managed by external runtime's TLS Connector/reverse proxy |
| `server.compression.*` | Embedded HTTP compression | External Connector/proxy governs compression |
| `logging.level.*` | Configures app logging | Can still govern Spring app logs |
| `spring.datasource.*` | App builds its own DataSource | Can still apply unless using external JNDI config |
| `spring.profiles.active` | Spring app profiles | Applies to app, yet JVM-wide scope requires caution |

Not every `server.*` property is ignored inside a WAR; settings governing Servlet registration, headers, or session/security behavior can still take effect through Spring auto-configuration. Identify whether each property targets the **embedded web server factory** or the **web application**.

### 11.2. Avoiding Context Path Duplication

If Tomcat deploys `orders.war` as `/orders`, Spring MVC code should declare:

~~~java
@GetMapping("/api/orders")
~~~

Public URL is `/orders/api/orders`. Adding `/orders` into the route while also trying to force `server.servlet.context-path` causes duplicate prefixes or 404s. Behind a path-rewriting reverse proxy, check proxy stripping/forwarding semantics as well.

### 11.3. External Tomcat Uses Its Own Connector Config

Illustrative Connector snippet:

~~~xml
<Connector port="8080"
           protocol="HTTP/1.1"
           maxThreads="200"
           connectionTimeout="20000" />
~~~

Do not blindly copy `maxThreads=200` as a universal performance default. With a Tomcat shared Executor, Connector `maxThreads` may be ignored; inspect the bound Executor. TLS/HTTP2/forwarded headers are also governed by Tomcat/reverse proxy per topology.

### 11.4. JVM System Properties Can Affect All WARs

Setting:

~~~sh
CATALINA_OPTS="$CATALINA_OPTS -Dspring.profiles.active=production"
~~~

on a Tomcat hosting multiple webapps exposes that system property to **every Spring application in the same JVM** unless individually overridden. WARs needing distinct profiles need separate JVMs, per-webapp external configs, Context parameters, or custom property sources—never treat JVM-wide system properties as Context-scoped.

Likewise, setting one global `SPRING_DATASOURCE_PASSWORD` for the entire JVM does not isolate per-WAR credentials. Enforce strict environment isolation, permissions, and secret scoping per app.

## 12. JNDI DataSource on External Tomcat

An executable JAR Spring Boot app normally constructs its own `DataSource` via `spring.datasource.url`, username, and password. On standalone Tomcat, organizations may mandate a **container-managed JNDI DataSource**. Ownership boundaries differ between the two models.

### 12.1. Tomcat Context Resource

Example inside the application's Context descriptor:

~~~xml
<Context>
    <Resource name="jdbc/OrdersDB"
              auth="Container"
              type="javax.sql.DataSource"
              driverClassName="org.postgresql.Driver"
              url="jdbc:postgresql://db.internal.example:5432/orders"
              username="svc_orders"
              password="REPLACE_WITH_DEPLOYMENT_SECRET"
              maxTotal="20"
              maxWaitMillis="5000" />
</Context>
~~~

Illustrative only; never store real passwords in source code or readable Context descriptors. The DB driver must live in the classloader used by Tomcat's DataSource factory, typically `CATALINA_BASE/lib` or `CATALINA_HOME/lib` for Tomcat-managed pools.

### 12.2. Spring Boot Looking Up a JNDI DataSource

~~~properties
spring.datasource.jndi-name=java:comp/env/jdbc/OrdersDB
~~~

When supported on that Spring Boot branch, auto-configuration obtains the DataSource via JNDI instead of creating a pool from `spring.datasource.url`. Avoid defining both strategies concurrently without clarity on precedence.

Tomcat `Resource.name` is `jdbc/OrdersDB` (relative), while code/JNDI properties use the full `java:comp/env/jdbc/OrdersDB` because of the webapp local naming namespace.

### 12.3. `GlobalNamingResources` and `ResourceLink`

If a DataSource is declared in `GlobalNamingResources` in `server.xml`, a WAR cannot see it directly at `java:comp/env`. The Context must declare a local `ResourceLink`:

~~~xml
<Context>
    <ResourceLink name="jdbc/OrdersDB"
                  global="jdbc/GlobalOrdersDB"
                  type="javax.sql.DataSource" />
</Context>
~~~

When JNDI lookup throws `NameNotFoundException`, inspect `Resource`/`ResourceLink` names and the actual Context descriptor rather than changing the JDBC password. If lookup succeeds yet `getConnection` throws `SQLException`, investigate DB/network/pool instead of the JNDI name.

### 12.4. Embedded `java -jar` and JNDI Differ

A WAR using `spring.datasource.jndi-name` on external Tomcat **does not automatically work** under `java -jar`. Embedded Tomcat lacks production `server.xml` `Resource`/`ResourceLink` bindings by default. Configure an embedded JNDI resource if truly mirroring JNDI locally, or use a dedicated datasource profile for dev/test.

Never embed fallback hardcoded DB credentials in production just to mask broken JNDI configuration.

### 12.5. `javax.sql` API Differs from `javax.servlet`

In Spring Boot 3.5/Tomcat 10.1:

~~~java
import jakarta.servlet.http.HttpServletRequest; // Jakarta EE
import javax.naming.InitialContext;              // JDK Java SE
import javax.sql.DataSource;                     // JDK Java SE
~~~

Never change `javax.naming` or `javax.sql` to `jakarta.*` when migrating from Tomcat 9 to Tomcat 10.1.

## 13. Servlet, Filter, and Listener Registration in a WAR

A WAR can host Spring MVC `DispatcherServlet`, Spring Security filters, and custom servlet/filter/listener logic. With Boot, register components via beans rather than maintaining everything in `web.xml`.

### 13.1. `ServletRegistrationBean`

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
public class LegacyServletConfiguration {
    @Bean
    ServletRegistrationBean<HttpServlet> statusServlet() {
        HttpServlet servlet = new HttpServlet() {
            @Override
            protected void doGet(HttpServletRequest request,
                                 HttpServletResponse response)
                    throws IOException {
                response.setContentType("text/plain");
                response.getWriter().println("legacy-ok");
            }
        };
        return new ServletRegistrationBean<>(servlet, "/legacy/status");
    }
}
~~~

If the WAR deploys at `/orders`, the public URL is `/orders/legacy/status`. Do not map `/orders/legacy/status` inside the WAR unless you intentionally want a doubled prefix.

### 13.2. `FilterRegistrationBean`

~~~java
package com.example.orders;

import jakarta.servlet.Filter;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletRequest;
import jakarta.servlet.ServletResponse;
import org.springframework.boot.web.servlet.FilterRegistrationBean;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import java.io.IOException;

@Configuration
public class FiltersConfiguration {
    @Bean
    FilterRegistrationBean<Filter> sampleFilter() {
        Filter filter = new Filter() {
            @Override
            public void doFilter(ServletRequest request,
                                 ServletResponse response,
                                 FilterChain chain)
                    throws IOException, jakarta.servlet.ServletException {
                chain.doFilter(request, response);
            }
        };
        FilterRegistrationBean<Filter> bean =
                new FilterRegistrationBean<>(filter);
        bean.addUrlPatterns("/api/*");
        bean.setOrder(10);
        return bean;
    }
}
~~~

This pass-through example is not a security filter. Spring Security requires its own chain/config, and production filters must handle `REQUEST`/`ASYNC`/`ERROR` dispatcher types, ordering, forwarded-header trust, and duplicate registration checks.

### 13.3. Never Register a Filter Twice

If a custom Filter carries `@WebFilter` while also exposed as a Spring bean or `FilterRegistrationBean`, or remains in a legacy `web.xml`, double execution can occur. This inflates latency, runs auth checks twice, corrupts transaction state, or duplicates headers.

When migrating an older WAR, audit:

1. `web.xml` filter/servlet/listener declarations.
2. `@WebFilter`/`@WebServlet`/`@WebListener` combined with `@ServletComponentScan` if enabled.
3. `@Bean FilterRegistrationBean`/`ServletRegistrationBean`.
4. Spring Security `FilterChainProxy` and Boot-provided registrations.
5. Container-specific Tomcat Valves/filters.

### 13.4. `DispatcherServlet` Is Not a Tomcat Connector

The Tomcat Connector handles HTTP/TLS/socket threads, and then the Servlet Container dispatches requests through the Filter chain to Spring MVC's `DispatcherServlet`. `SpringBootServletInitializer` starts the Spring `ApplicationContext` and registers web components; it does not act as a Tomcat Connector or Valve.

Failures occurring before Servlet entry (TLS handshakes, Connector backlog, host routing) must be investigated at Tomcat/proxy rather than controller logs.

## 14. Static Resources, JSP, and Classpath in a WAR

Spring Boot MVC serves static resources from familiar classpath paths:

~~~text
src/main/resources/static/
src/main/resources/public/
src/main/resources/resources/
src/main/resources/META-INF/resources/
~~~

In a WAR, these sit inside `WEB-INF/classes` or matching classpath resources. If static resources work embedded yet 404 on external Tomcat, inspect archive layout, context path, security filters, resource handlers, and reverse proxy rewrites.

### 14.1. JSP Specifics vs. Executable JAR

Spring Boot imposes limitations on JSP inside executable JARs due to nested JAR layout constraints. With an external servlet container and deployable WAR, JSP works via matching Tomcat Jasper, provided JSP files sit in the right directory with a view resolver and compatible dependencies/Servlet API versions.

Do not assume switching to WAR automatically fixes every JSP 404. If JSPs reside under `WEB-INF/views`, clients cannot fetch them directly; requests must go through a controller/view resolver.

### 14.2. `WEB-INF` Protects Internal Assets from Direct Client Access

Per the Servlet spec, Tomcat blocks direct HTTP downloads from `WEB-INF` and `META-INF` inside a webapp, while JARs in `WEB-INF/lib` and classes in `WEB-INF/classes` load onto the webapp classloader.

Never move secrets, internal configs, or server-side templates into a public static folder just to "fix 404." Keep classpath Spring resources distinct from Tomcat webapp static files.

### 14.3. Preventing Classloader Leaks on Redeploy

A Boot WAR spins up beans, pools, schedules, threads, and `ThreadLocal` state. On Tomcat undeploy/redeploy:

- `ApplicationContext` must close and invoke lifecycle/destroy callbacks.
- App-owned `@Scheduled` jobs and `ExecutorService`s must stop.
- JDBC/HTTP clients, caches, and listeners must release cleanly.
- Never keep static references from common-classloader libraries pointing to classes/objects inside an old webapp classloader.
- Always clean up custom `ThreadLocal` state on Tomcat pooled threads.

A clean initial startup does not prove safe undeploy. Test repeated deploy/redeploy cycles and watch Tomcat classloader/memory-leak warnings.

## 15. Spring Profiles and External Configuration When Sharing a JVM

### 15.1. Packaged `application.properties` Is Not the Only Source

Spring Boot applies property source precedence across external environment, system properties, config files, command-line args (where applicable), and profile-specific files. In an external WAR, do not assume command-line args passed to Tomcat behave like `main(String[] args)`.

Use restricted Spring Boot Actuator/`env` or startup diagnostics for config provenance, without exposing secrets over public HTTP or logs.

### 15.2. Environment-Specific Property Example

~~~properties
# src/main/resources/application.properties
spring.application.name=orders-service
logging.level.com.example.orders=INFO
management.endpoints.web.exposure.include=health,info
~~~

~~~properties
# src/main/resources/application-staging.properties
logging.level.com.example.orders=DEBUG
~~~

On external Tomcat, activate the staging profile through the right deployment/runtime mechanism and verify it scopes solely to the target WAR when required. Never leave debug logging running long-term in production, as it can leak headers, query strings, SQL values, or internal payloads.

### 15.3. `CATALINA_BASE` Differs from Current Working Directory

Code reading `System.getProperty("user.dir")` or `"./config"` may hit the Tomcat service's working directory rather than the WAR location. For external config, prefer explicit absolute mounts or Spring Config Data locations instead of relative working paths.

### 15.4. Multiple WARs Sharing Property Names

Two WARs in the same JVM can see identical system properties, env vars, or global Tomcat JNDI resources, yet must not blindly share DB credentials. Scope namespaces and secret access per application; for strict security isolation, run separate JVMs/instances to limit blast radius.

### 15.5. Profiles Do Not Replace Context Config

Spring profiles toggle app DataSources, client endpoints, and logging. Tomcat Host/Connector/Context settings remain owned by Tomcat. Never put TLS Connector settings, `maxThreads`, or JNDI Resource definitions inside `application-staging.properties` expecting external Tomcat to honor them like an embedded server.

## 16. Spring Security and HTTP Boundaries When Deploying a WAR

Spring Security still executes inside the webapp's servlet/filter chain when configured, yet requires careful handling of real URLs, cookie/session policies, and reverse proxies.

### 16.1. Context Path Shifts Public URLs

Suppose endpoints declare `/api/orders` and `/login`. When the WAR mounts at `/orders`, public URLs carry `/orders`. Security matchers normally match application-relative paths; do not blindly hardcode the Context path prefix into matchers without understanding `servletPath`/path semantics.

### 16.2. Forwarded Headers and Proxy Trust

When TLS terminates at a load balancer and requests reach Tomcat over HTTP, the app needs accurate scheme/host/port metadata from a trusted proxy to construct redirect URLs, `Secure` cookies, and HSTS headers.

Options include Tomcat's `RemoteIpValve` and Spring's `forward-headers-strategy`. **Never trust arbitrary `X-Forwarded-For`/`X-Forwarded-Proto` from Internet clients**; allow only trusted reverse proxies to set headers, and ensure Tomcat and Spring do not double-process them into redirect loops.

### 16.3. Session IDs and CSRF

Each Tomcat node runs its own session manager unless replication or an external session store is enabled. A WAR working on one node does not automatically provide cluster session failover. Configure `JSESSIONID` with `Secure`/`HttpOnly`/`SameSite`/`Path` and rotate session IDs post-login via the security framework.

`SpringBootServletInitializer` does not replace authentication, authorization, CSRF protection, or session replication.

### 16.4. Do Not Make Actuator Public by Default

Spring Boot Actuator exposes helpful health/metrics/info endpoints alongside sensitive runtime endpoints like `env`, `beans`, `configprops`, and `threaddump`. Expose only what is needed, secure via authentication/network policies, and scrub secrets.

Health returning `UP` does not prove all user journeys or JNDI DB dependencies are ready; design readiness checks around real resources.

## 17. Classloader Errors When `provided` Scope Is Wrong

In standalone Tomcat, each WAR typically gets a webapp classloader seeing `WEB-INF/classes`, `WEB-INF/lib`, and container-provided API/server libraries. Identically named Java classes loaded by different classloaders are incompatible; Tomcat also applies special delegation rules for Java/Jakarta APIs.

### 17.1. Packaging Embedded Tomcat Wrongly into `WEB-INF/lib`

Scenario:

~~~text
WEB-INF/lib/tomcat-embed-core-....jar
WEB-INF/lib/tomcat-embed-websocket-....jar
WEB-INF/lib/jakarta.servlet-api-....jar
~~~

inside a WAR deployed to standalone Tomcat when `starter-tomcat` was not marked `provided`. Risks:

- Duplicate Servlet/Tomcat implementation classes inside the webapp.
- `LinkageError`, `ClassCastException`, or `NoSuchMethodError` from mismatched API/impl versions.
- Scanners discovering incompatible `ServletContainerInitializer`s.
- Startup Filter/Servlet registration failures.
- `JarScanner` warnings, duplicate resources, or memory leaks on undeploy.

Not every JAR in `WEB-INF/lib` crashes immediately, yet embedded Tomcat implementation JARs sitting there are a **red flag** when an external container supplies the engine.

### 17.2. Overly Broad `provided` Strips Spring Libraries

If a developer sets:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-web</artifactId>
    <scope>provided</scope>
</dependency>
~~~

the WAR loses required Spring MVC/Boot runtime libraries because standalone Tomcat does not supply them. Errors include `NoClassDefFoundError: org/springframework/...` or the initializer failing to bootstrap the Spring context.

**Exact scope:** mark `spring-boot-starter-tomcat` as `provided`, while keeping `starter-web` and app libraries packaged normally.

### 17.3. Mixing `javax.servlet` and `jakarta.servlet`

Suppose an old library ships a Filter implementing `javax.servlet.Filter`, while Tomcat 10.1 requires `jakarta.servlet.Filter`. Even with matching method names, the JVM considers them unrelated types, triggering `ClassNotFoundException`, `LinkageError`, `ClassCastException`, or filter registration failures.

Upgrade/migrate the dependency to a Jakarta-compatible version or stay on a compatible legacy container during transition. Never put both servlet API JARs into `WEB-INF/lib` expecting an automatic bridge.

### 17.4. Bundling the Servlet API Inside an App JAR Is an Anti-Pattern

In a WAR on Tomcat 10.1, Tomcat supplies the Jakarta Servlet implementation. App code compiles against the API, yet should not ship a conflicting Servlet API JAR inside `WEB-INF/lib`. In Maven, `jakarta.servlet-api` is typically `provided`; in Gradle, `providedCompile`/`compileOnly` can handle compile APIs depending on test needs, without replacing `providedRuntime` for the embedded Tomcat starter.

### 17.5. Tomcat Common Classloader and JDBC Drivers

When a JNDI DataSource pool uses Tomcat's Resource factory, a JDBC driver sitting in `WEB-INF/lib` may be invisible to the factory in the common classloader. Conversely, a Spring-managed `HikariDataSource` created inside the WAR normally sees drivers in `WEB-INF/lib`.

Never duplicate the driver into both server `lib` and WAR `lib` without reason; duplicate versions risk memory leaks and classloader mismatches. Choose one pool owner and place the driver alongside that owner.

### 17.6. Classpath Visibility and Application Isolation

Two WARs in one Tomcat JVM get separate classloaders. A Spring singleton in WAR A is invisible to WAR B. However, libraries/JDBC drivers placed in Tomcat's common `lib` are shared across the whole process. Put only genuinely shared or container-managed components in common `lib`, keeping app libraries inside each WAR for version isolation.

### 17.7. Reading the Root Cause

Catalina logs often wrap startup exceptions:

~~~text
org.apache.catalina.LifecycleException: Failed to start component
  Caused by: java.lang.IllegalStateException: ...
    Caused by: java.lang.NoClassDefFoundError: ...
      Caused by: java.lang.ClassNotFoundException: ...
~~~

Extract the full root cause and specific class name. Reading only `"Failed to start component"` hides whether the bug is a missing initializer, wrong scope, JDK class version, or config issue.

## 18. When `SpringBootServletInitializer` Is Never Invoked

A WAR may deploy as an archive yet produce zero Spring startup logs and never register `DispatcherServlet`.

### 18.1. Possible Causes

- No class extends `SpringBootServletInitializer` in the WAR.
- Initializer class failed to compile/package into `WEB-INF/classes`.
- Missing `@SpringBootApplication`/valid source class, or `configure` registered no valid sources.
- Legacy `web.xml`/metadata-complete or Servlet SCI discovery settings blocked Spring's `WebApplicationInitializer`.
- Deployment descriptor/Context scan filtering overlooked by admins.
- `ClassNotFoundException` or early startup error occurred before Spring initialized logging.
- WAR deployed onto a container with an incompatible Jakarta/Servlet API version.

### 18.2. Verification Steps

~~~sh
jar tf target/orders.war | grep 'OrdersApplication.class'
jar tf target/orders.war | grep 'spring-web-'
~~~

Confirm the initializer class sits in the archive and Spring libraries exist in `WEB-INF/lib`. Then inspect startup logs to confirm Tomcat scanned/started the webapp and check for root-cause exceptions.

### 18.3. Never Call `main()` Inside a `web.xml` Listener as a Workaround

A dangerous workaround writes a `ServletContextListener` calling `OrdersApplication.main()` inside `contextInitialized` to "force startup." That can spawn an extra embedded Tomcat or detached context, defeating `SpringBootServletInitializer`. Fix Servlet initializer discovery/packaging/SPI and dependency conflicts cleanly instead.

### 18.4. Framework Startup Does Not Equal Website Ready

Even once `SpringApplicationContext` boots, controllers may not be scanned, the DataSource may fail to connect, migrations may still run, or the security chain may block endpoints. Check Spring startup logs and live endpoints rather than seeing `INFO Started OrdersApplication` alone.

## 19. Two Bootstrap Sources Creating Duplicate `ApplicationContext`s

When migrating an older Spring MVC app, it is easy to leave:

~~~xml
<listener>
    <listener-class>
        org.springframework.web.context.ContextLoaderListener
    </listener-class>
</listener>
~~~

alongside a legacy `AbstractAnnotationConfigDispatcherServletInitializer` or `WebApplicationInitializer`, and then add a new `SpringBootServletInitializer`. The app can spin up unintended root/child contexts, instantiate duplicate singletons, run schedulers twice, duplicate security filter mappings, or hit bean name collisions.

### 19.1. Inventory `web.xml` and Initializers Before Migrating

| Legacy Component | Question to Answer |
|---|---|
| `ContextLoaderListener` | Has the Boot initializer replaced the Spring root context? |
| Manually declared `DispatcherServlet` | Is Boot also registering a second `DispatcherServlet`? |
| `WebApplicationInitializer` subclass | Is Servlet SCI discovering it in parallel? |
| `@ServletComponentScan` | Does it duplicate `Filter`/`ServletRegistrationBean`? |
| Security filter in `web.xml` | Does it duplicate `DelegatingFilterProxyRegistrationBean`? |
| Custom Thread Scheduler | Does it start twice across two contexts? |
| Spring XML `@ImportResource` | Does it import only needed beans without duplicating an old Context? |

### 19.2. If Hierarchy Is Genuinely Required

Some legacy apps use a parent `ApplicationContext` for infrastructure and a child servlet context for web beans. Flattening straight into one Boot context can alter bean visibility/lifecycle. Spring Boot supports context hierarchies via `SpringApplicationBuilder` under specific rules; design them deliberately rather than leaving multiple initializers running "to keep old behavior."

Never place `ServletContextAware` components in a non-servlet parent context expecting them to act like a child web context.

### 19.3. Symptoms of Double Context Initialization

Look for:

- Two startup log sequences for the same app on a single deploy.
- Scheduled tasks firing twice per node.
- Duplicate registered servlet names or mappings.
- Multiple DataSources/pools doubling connection counts.
- Spring `BeanDefinitionOverrideException` or filter registration conflicts.

When these appear, audit both `web.xml` and classpath initializers rather than toggling `allow-bean-definition-overriding` to paper over the error.

## 20. JAR, WAR, WebFlux, and Non-Applicable Cases

Spring Boot documents traditional WAR deployment for Servlet applications. Pure Spring WebFlux does not require the Servlet API and normally runs on embedded Reactor Netty; Spring Boot explicitly notes traditional WAR deployment is not supported for WebFlux apps under this guide.

### 20.1. MVC WAR

~~~text
spring-boot-starter-web
    -> Spring MVC / DispatcherServlet
    -> Embedded Tomcat (provided for external WAR)
    -> External Tomcat 10.1
~~~

### 20.2. WebFlux Executable JAR

~~~text
spring-boot-starter-webflux
    -> Reactive WebFlux stack
    -> Embedded Reactor Netty (typical)
~~~

Do not add `SpringBootServletInitializer` and mark `reactor-netty` `provided` thinking that converts WebFlux into a WAR for external Tomcat. Before migrating, verify whether the app is Servlet MVC, reactive WebFlux, or carries both starters; application types and auto-configuration differ.

### 20.3. Multi-Module Projects

In multi-module Maven/Gradle builds, never give every module `war` packaging. Only the module holding `OrdersApplication`, controllers, and web resources builds a WAR; domain/service library modules build JARs depended on by the WAR.

If the web module marks `starter-tomcat` `provided` while a library module pulls `tomcat-embed-core` via `implementation`, dependency mediation/transitive resolution may still inject unwanted dependencies into the archive. Inspect the **dependency graph of the final WAR module**, not only the web module's `pom.xml`.

### 20.4. Can a Valid WAR Still Contain a Tomcat JAR?

Valid artifacts can appear in `lib-provided` (such as `tomcat-embed-websocket` inside `lib-provided`). What matters is classpath placement and versions, not merely grepping for the word `TOMCAT`. In an executable Boot WAR, embedded-run libraries live in `lib-provided` and are ignored by external Tomcat as application libraries.

## 21. Quick Symptom-Based Troubleshooting

| Symptom | Primary Suspect | Verification / Fix |
|---|---|---|
| `java -jar` WAR runs; external Tomcat fails to start | Missing `SpringBootServletInitializer` or incompatible Servlet SCI | Check initializer class, WAR layout, Catalina root cause |
| Deploy finishes yet all routes 404 | Wrong Context path, missing controller scan, uninitialized `DispatcherServlet` | Verify URL including Context path, routes, startup logs |
| Tomcat 404s at `/` yet `/orders/api/health` works | WAR deployed at `/orders`, not root | Use exact context path or `ROOT.war` |
| `BindException: address already in use` on `java -jar` | Port occupied by another process | Distinguish `java -jar` from external WAR deploy |
| `server.port=9090` yet WAR stays on 8080 | External Connector owns the port | Update Tomcat `server.xml`/Service config via proper change flow |
| `NoClassDefFoundError`: Spring class | `starter-web`/Spring libs wrongly marked `provided` | Check `WEB-INF/lib` and Maven/Gradle scopes |
| `ClassCastException` on Servlet Filter/Listener | Mixed `javax.servlet` and `jakarta.servlet`, API mismatch | Use Jakarta-compatible libraries/Tomcat |
| `NoSuchMethodError` in Spring | Unaligned dependency versions or classloader clash | Check dependency tree, BOM, webapp/common `lib` |
| `IllegalStateException` around initializer | Duplicate SCI/`web.xml`/startup config | Audit all initializers and servlet mappings |
| `ERROR: UnsupportedClassVersionError` | Tomcat JVM older than compiled bytecode | Align service JVM, toolchain target, class version |
| Embedded Tomcat JARs inside `WEB-INF/lib` | Container scope not `provided` | Set `provided`/`providedRuntime`, rebuild/inspect WAR |
| Integration test lacks embedded server | Misused `compileOnly` for Tomcat | Switch to `providedRuntime` per Gradle rules |
| `java -jar` WAR fails missing Tomcat | Plain WAR or missing `lib-provided`/loader | Build executable WAR via Boot plugin |
| WAR reads wrong Spring profile | JVM-wide system property/env, config precedence | Verify per-app active profile |
| App boots yet JNDI `NameNotFound` | Wrong local name, `ResourceLink`, or Context descriptor | Check `java:comp/env` and Tomcat config |
| DB `getConnection` fails after JNDI lookup | Pool/driver/network/credentials | Read nested `SQLException` and pool metrics |
| Security redirect loop behind reverse proxy | Wrong HTTPS scheme/forwarded headers | Check `RemoteIpValve`/proxy trust and cookie flags |
| Actuator health unreachable | Wrong Context path/management/security config | Verify `/orders/actuator/health` URI and RBAC |
| Sessions lost across nodes | Local-only sessions, no stickiness/replication | Implement sticky/external store/session replication |
| Jobs execute concurrently after scaling | `@Scheduled` runs per `ApplicationContext` | Add idempotency/leader coordination |
| Redeploys grow memory/threads | App executor/classloader leaks | Check lifecycle shutdown, Tomcat warnings, JFR |
| Boot 4 WAR fails on Tomcat 10.1 | Servlet 6.1 baseline > Tomcat 10.1's Servlet 6.0 | Stay on matching Boot 3.x or upgrade to Tomcat 11 |
| Unusually large WAR | Duplicate deps or Boot executable layout | Distinguish `WEB-INF/lib` from `lib-provided` |

Never mutate Tomcat config, dependency scopes, and application code simultaneously. Start from root cause/classpath or HTTP routing and apply small, reversible changes.

## 22. Three Case Studies on Mis-Scoped `provided` Dependencies

### 22.1. Case A: WAR Builds Cleanly Yet Lacks Spring MVC Classes

**Context:** A team converted JAR to WAR and marked `spring-boot-starter-web` as `provided`, thinking Tomcat supplies everything "web."

**Symptom:** The archive built cleanly, yet external Tomcat startup failed with `ClassNotFoundException`/`NoClassDefFoundError` for Spring Framework or `DispatcherServlet` classes; occasionally only 404 appeared if the app never bootstrapped.

**Analysis:** Tomcat provides the Servlet engine, not Spring MVC/Spring Boot runtime. `starter-web` carries mandatory app-level dependencies. Inspect `WEB-INF/lib` and effective scopes.

**Fix:** Keep `starter-web` at `compile`/`implementation`; mark only `starter-tomcat` as `provided`/`providedRuntime`. Rebuild and test the actual WAR on Tomcat 10.1.

### 22.2. Case B: WAR Contains Embedded Tomcat JARs in `WEB-INF/lib`

**Context:** Project switched packaging to `war` yet forgot to adjust `starter-tomcat` scope.

**Symptom:** Slow WAR deploy, duplicate Servlet API errors, `LinkageError`, or `NoSuchMethodError` during lifecycle startup. Some environments ran inconsistently due to differing classloader isolation.

**Analysis:** The external container already supplies Tomcat. Spring Boot's embedded Tomcat libraries exist for **self-execution mode** and must not compete on the webapp classpath.

**Fix:** Set `provided` scope; let Spring Boot repackaging place those dependencies into `WEB-INF/lib-provided` if an executable WAR is desired. Inspect the built archive rather than relying on `pom.xml` alone.

### 22.3. Case C: Gradle Build Passes Yet `SpringBootTest` Lacks a Web Server

**Context:** Used `compileOnly("org.springframework.boot:spring-boot-starter-tomcat")` instead of `providedRuntime` in a WAR.

**Symptom:** Production WAR lacked embedded Tomcat—half-right—yet tests needing an embedded server failed due to missing implementation or `ServletWebServerFactory` auto-configuration.

**Analysis:** Gradle `compileOnly` covers compilation only and is absent from test/runtime classpaths by default.

**Fix:** Use the War plugin with `providedRuntime("org.springframework.boot:spring-boot-starter-tomcat")`, verifying both tests and `bootWar`. Never "fix" it by moving `starter-tomcat` back to `implementation` and polluting `WEB-INF/lib`.

## 23. Debug Runbook for External Tomcat WAR Startup

When a Boot WAR fails to start, follow a structured order rather than guessing config tweaks:

### Step 1. Identify Target Instance and URL

Record `CATALINA_BASE`, Tomcat version, Host/`appBase`, Connector ports, WAR/context descriptor, and generated path. Confirm requests reach the intended node and Context.

### Step 2. Verify JVM/Servlet Versions

Check the actual Tomcat process's JVM version—not your terminal's Maven Java version. Match Boot branch and Servlet baseline: Boot 3.5 fits Tomcat 10.1; Boot 4 requires Servlet 6.1+.

### Step 3. Read Deployment Root Cause

Inspect Catalina logs (filenames vary by platform), the full exception cause chain, and Context start timestamps. Never treat a post-startup HTTP 404 as the full root cause.

### Step 4. Inspect the Archive

~~~sh
jar tf target/orders.war | grep -E 'WEB-INF/classes|WEB-INF/lib|lib-provided'
~~~

Verify the initializer, Spring runtime libs, embedded Tomcat placement, and manifest. On PowerShell, replace `grep` with `Select-String`.

### Step 5. Check Maven/Gradle Dependency Graph

~~~sh
./mvnw dependency:tree -Dincludes=org.apache.tomcat.embed
./mvnw dependency:tree -Dincludes=org.springframework
~~~

or:

~~~sh
./gradlew dependencyInsight --dependency tomcat-embed-core --configuration runtimeClasspath
~~~

Check for overridden BOMs, direct dependency scopes, and transitive exclusions.

### Step 6. Inspect the Application Initializer

Locate the `SpringBootServletInitializer` subclass, source classes in `configure`, `main()`, and any leftover legacy `WebApplicationInitializer`/`web.xml`. Never work around issues by calling `main()` from a `ServletContextListener`.

### Step 7. Check Component Scanning and Mappings

If the app starts up yet returns 404, verify `@SpringBootApplication` package placement, `@RestController` scanning, context path, `DispatcherServlet` mapping, security chain, and reverse proxy routing.

### Step 8. Check External Config and Backing Resources

Inspect active profiles and property sources with proper access controls, verify JNDI `Resource`/`ResourceLink`, database connectivity, credentials, Tomcat common-lib JDBC drivers, and startup migrations. Never dump full environments containing secrets.

### Step 9. Compare Embedded vs. External Runtime

If `java -jar` passes yet Tomcat WAR fails, focus on differences:

~~~text
JVM version
Servlet/Tomcat version
Classpath: WEB-INF/lib vs lib-provided
SpringBootServletInitializer vs main()
Tomcat Context descriptor / JNDI
External Spring config / profiles
Cookie/Context path/TLS/reverse proxy
~~~

If both fail, the fault likely lies in shared app/DB/config logic. If only WAR fails, inspect the initializer/runtime boundary before rewriting service code.

### Step 10. Rebuild and Verify on Production-Like Environments

Run a clean CI build, deploy the exact artifact to Tomcat 10.1 staging, verify logs + endpoints + database + security, and test redeploy/shutdown/restart cycles. Record artifact digest, versions, and scope diffs.

### Step 11. Small Rollout and Observation

Across multiple Tomcat instances, run canary/rolling updates with session/traffic draining while watching 5xx/p99/threads/pool/GC. If the WAR changed serialized session attributes, test compatibility across mixed old/new WARs.

### Step 12. Close Incident with Concrete Root Cause

Classify the incident: unsupported version, missing initializer, wrong dependency scope, classloader conflict, Context routing, duplicate registration, external config/JNDI, or downstream failure. Add a preventive test instead of closing with "restarting Tomcat fixed it."

## 24. End-to-End Testing in CI/CD

A strong pipeline proves at least four things: valid build artifact, valid classpath, external-container bootstrap succeeds, and endpoints/dependencies work.

### 24.1. Suggested Test Matrix

| Test | Verification Method | Failure Prevented |
|---|---|---|
| Java compile | Maven/Gradle clean build | Wrong source/API/JDK |
| Dependency resolution | `dependency:tree`/lockfile | Scope conflicts, vulnerable dependencies |
| Archive layout | `jar tf` and path assertions | Embedded Tomcat leaking into `WEB-INF/lib` |
| Initializer presence | Class inside `WEB-INF/classes` | Missing `SpringBootServletInitializer` |
| Embedded smoke | `java -jar` executable WAR if supported | Missing `lib-provided`/launcher |
| External Tomcat smoke | Deploy WAR onto exact Tomcat version | SPI/classloading/Servlet incompatibility |
| HTTP route | `GET /orders/api/health` | Wrong Context path or controller scan |
| Auth/filter | Login/logout, 401/403/CSRF | Duplicate filters, broken session mapping |
| JNDI/DataSource | Lookup + connection check | Wrong JNDI config/driver scope |
| TLS/proxy | HTTPS request + redirect/cookie check | Forwarded headers/proxy trust issues |
| Rolling deploy | Two WAR versions while switching nodes | Session/serialization incompatibility |
| Repeated redeploy | Unload/reload Context repeatedly | Classloader/thread/pool leaks |

### 24.2. Containerized External Tomcat Testing

In CI, you can spin up a trusted digest-pinned Tomcat 10.1 image with the right JDK to deploy the WAR and run HTTP tests. This **does not require** switching production to Docker if your org runs Tomcat on VMs; CI containers simply reproduce the target runtime cleanly.

Note that official Tomcat images may configure default webapps differently from VM installs; ensure the WAR deploys to the exact `appBase` rather than colliding with a pre-existing ROOT app.

### 24.3. Verify Versions per Artifact

A WAR may be built with a different Java toolchain than Tomcat's JDK. Store build metadata (Git commit, Spring Boot BOM version, JDK target, checksum) and expose `service.version` via secured monitoring/health info. Never load an identically named `orders.war` without provenance verification.

### 24.4. Smoke Tests Must Cover Happy and Failure Paths

A single healthy response is insufficient. Test:

1. Valid route GET → 200.
2. Unknown route GET → 404 matching contract.
3. Unauthenticated protected endpoint → 401/redirect per security policy.
4. Access via HTTPS proxy → accurate `Secure` cookie and redirect URL.
5. Database unavailable → health/readiness behaves accurately and logs leak no secrets.
6. Shutdown/redeploy → pools/threads clean up and no duplicate contexts appear.

Never run destructive load stress or DB failure tests directly on production without approved maintenance windows and rollback plans.

## 25. Choosing Between Executable JAR and Deployable WAR

Both are valid options with distinct operational characteristics:

| Criterion | Executable Spring Boot JAR | WAR on Standalone Tomcat |
|---|---|---|
| Servlet container ownership | Each app bundles embedded Tomcat | Managed by Tomcat instance/infra team |
| Unit of deployment | Standalone process/JAR | Webapp Context inside Tomcat JVM |
| Servlet API baseline | Driven by dependency BOM/embedded container | Must match external Tomcat runtime |
| HTTP Connector/TLS | Boot/embedded config or proxy | Tomcat `server.xml`/Service/Host and proxy |
| Classloader | App loader/embedded layout | Tomcat common + per-WAR webapp loader |
| Memory blast radius | Typically one app per JVM | Multiple WARs may share JVM/GC |
| Port ownership | App process | Tomcat Service/Connector |
| `starter-tomcat` dependency | Standard runtime dependency | `provided`/`providedRuntime` |
| Bootstrap | `main()` | `SpringBootServletInitializer` |
| Deploy/rollback | Swap process/image | Swap WAR Context, manage state/reload |
| Session sharing | Needs dedicated solution when scaling | Also needs sticky/replication/external store |
| Logging/monitoring | Per Boot/JVM/process | Shared JVM plus webapp/container instrumentation |
| Ops isolation | Easy per-process app isolation | May share JVM and common libs |

### 25.1. When WAR Makes Sense

- Organization operates managed standalone Tomcat with centralized security/TLS/JNDI/logging policies.
- Multiple legacy WARs share established deployment and monitoring workflows.
- Framework and Servlet versions align with the existing container.
- The team accounted for classloader isolation and multi-WAR blast radius in one JVM.

### 25.2. When JAR/Independent Process Makes Sense

- Each service wants independent runtime/versioning, scaling, and restarts.
- Avoiding shared Tomcat JVM/common-library/GC blast radius.
- App requires newer container features/Servlet specs than current external Tomcat provides.
- Service runs reactive WebFlux on Reactor Netty suited to executable deployment.

Never force WAR merely because Tomcat exists, nor assume JAR is universally superior. Decide from version compatibility, operations, isolation, security, and lifecycle.

## 26. Anti-Patterns to Avoid

### 26.1. Merely Renaming `.jar` to `.war`

Renaming the extension creates neither `WEB-INF/classes`, `WEB-INF/lib`, Servlet initializers, nor proper manifests. Use Maven `war` packaging or Gradle's `war` plugin and verify the archive.

### 26.2. Changing Packaging Without Adding `SpringBootServletInitializer`

The WAR holds Spring Boot classes yet external Tomcat never calls `main()`. Missing an initializer leaves `DispatcherServlet`/`ApplicationContext` uninitialized. Extend `SpringBootServletInitializer` or use a framework-supported equivalent.

### 26.3. Marking All Spring Dependencies as `provided`

Tomcat does not ship Spring Boot or Spring MVC. Application-required libraries stay in `WEB-INF/lib`; only container-supplied libraries belong in `provided` scope.

### 26.4. Copying Embedded Tomcat JARs into `CATALINA_BASE/lib` to Fix `ClassNotFound`

When a WAR fails due to missing `starter-web` or initializer, dropping `tomcat-embed-core` into common `lib` invites version clashes with standalone Tomcat. Fix dependency scopes and root causes instead of randomly scattering JARs.

### 26.5. Adding Both `javax.servlet-api` and `jakarta.servlet-api`

Placing both API JARs side by side provides no automatic bridge. With Spring Boot 3.x, use Jakarta-compatible dependencies and Tomcat 10.1; keep legacy `javax.servlet` stacks on matching containers or execute a controlled migration.

### 26.6. Assuming `provided` Removes the Artifact from the WAR

In a Boot-plugin executable WAR, provided dependencies reside in `WEB-INF/lib-provided`. Standalone Tomcat does not treat that as `WEB-INF/lib` on the webapp classpath. Understand archive layout and test both run modes when needed.

### 26.7. Setting `server.port` in `application.properties` to Change External Tomcat's Port

External Tomcat's Connector owns the port. Without permissions to edit Tomcat, never force the WAR to open its own side Connector; coordinate with ops and route via reverse proxy properly.

### 26.8. Calling `main()` Manually Inside a `ServletContextListener`

This can spin up an out-of-band `SpringApplication`, extra embedded server, or duplicate context. `SpringBootServletInitializer` is built to hook Servlet SCI startup; fix SPI/packaging rather than hacking workarounds.

### 26.9. Building with Java 21 Yet Deploying onto JVM 17

Pin toolchain targets and verify the runtime process JVM. Keep Java minor/update levels aligned with dependencies; do not check only your terminal `JAVA_HOME` when Tomcat runs as a systemd/Windows service.

### 26.10. Boot 4 WAR + Tomcat 10.1 Because "Both Use `jakarta`"

Sharing the Jakarta namespace does not mean identical Servlet baselines. Boot 4.x requires Servlet 6.1+ and Spring Framework 7, whereas Tomcat 10.1 provides Servlet 6.0. In Boot 4, Tomcat runtime starter names also differ from Boot 3.5; never mix Boot 4 and Boot 3.5 dependency snippets blindly.

### 26.11. Using a Different Docker Image or VM Classpath from CI

A WAR passing on a staging Tomcat image yet failing on a production VM can stem from Tomcat minor versions, JDKs, common libs, external Context descriptors, JNDI, or configuration drift. Never compare Git commits alone while ignoring server runtime.

### 26.12. Exposing `env`, Bean Mappings, and Classpath via Public Diagnostic Endpoints

Actuator/manager diagnostics are powerful yet can leak credentials, topology, and resource names. Keep internal management paths behind RBAC/TLS/ACLs with retention, and never dump fully resolved `application.properties` into public logs.

## 27. Guided Hands-On Exercises

### 27.1. Building a Deployable WAR

1. Create a Spring Boot 3.5 project with `spring-boot-starter-web`.
2. Create `OrdersApplication` extending `SpringBootServletInitializer` with `@SpringBootApplication`.
3. Override `configure(builder)` returning `builder.sources(OrdersApplication.class)`.
4. Set Maven `packaging` to `war` and `starter-tomcat` scope `provided`, or Gradle `war`/`providedRuntime`.
5. Add a `@RestController` with `GET /api/health`.
6. Build the WAR from a clean workspace.
7. Inspect `WEB-INF/classes`, `WEB-INF/lib`, and `WEB-INF/lib-provided`.
8. Deploy to local/staging Tomcat 10.1.
9. Call `/orders/api/health` under the created context path.
10. Inspect startup/undeploy logs and perform one clean redeploy.

### 27.2. Deliberately Testing Mis-Scoped `provided` in Staging

On a separate **test branch**, drop `provided` from `starter-tomcat`, rebuild, and compare archive contents and external Tomcat deploy outcomes. Capture any root-cause exception and then restore the proper scope. Never test this on production.

Expected outcome: embedded libs shift from `lib-provided` into `lib` or create unintended layout. Exact runtime exceptions depend on classloaders/versions rather than one fixed class.

### 27.3. Testing Wrong `compileOnly` in Gradle

Change `providedRuntime` to `compileOnly` in a test project containing an embedded `SpringBootTest`. Observe test runtime classpath and test outcomes, then restore `providedRuntime` and rerun tests plus `bootWar`. Takeaway: compile scope differs from test runtime scope.

### 27.4. Testing Context Path

Deploy the same WAR as `orders.war` and verify `/orders/api/health`. Then deploy a test copy as `ROOT.war` on a separate staging Tomcat instance and verify `/api/health`. Confirm controller routes need no edits when Tomcat dictates context path.

### 27.5. Testing JNDI Across Both Runtimes

Define JNDI Resource `jdbc/OrdersDB` only in standalone staging Tomcat, using `spring.datasource.jndi-name`. Verify external WAR lookup succeeds. Run `java -jar` with the exact same config lacking an embedded JNDI Resource and observe the failure. Then configure an embedded test datasource profile or proper embedded JNDI.

Never use production DB credentials or alter database permissions without authorization.

### 27.6. Testing Rolling Deployment

Run two Tomcat instances hosting contract-compatible WARs of different versions behind a test load balancer. Verify context paths, health routes, login/session flows, serialization compatibility, and node drain cleanup. Working WAR bootstrap does not provide session HA automatically; this exercise demonstrates that boundary.

## 28. Pre-Release Checklist for a Spring Boot WAR

1. Selected a Spring Boot branch supporting the external Tomcat's Servlet version.
2. For Tomcat 10.1, confirmed matching Spring Boot 3.x—never deploying Boot 4 needing Servlet 6.1+.
3. Tomcat's runtime JVM satisfies bytecode target and dependency requirements.
4. Spring Boot MVC app contains a class extending `SpringBootServletInitializer`.
5. `configure(SpringApplicationBuilder)` registers app sources without calling `run`/`main` improperly.
6. Includes `main()` if the artifact must also run via `java -jar`.
7. Custom `SpringApplicationBuilder` settings are shared across both `main` and `configure` where needed.
8. Maven `packaging=war` or Gradle `war` plugin is enabled.
9. `spring-boot-starter-web` stays in application scope, not mistakenly `provided`.
10. Maven `spring-boot-starter-tomcat` uses `provided` scope.
11. Gradle `spring-boot-starter-tomcat` uses `providedRuntime`, not blindly `compileOnly`.
12. Inspected dependency tree/effective POM or Gradle `runtimeClasspath`.
13. `spring-boot-maven-plugin`/repackage or Gradle `bootWar` uses compatible versions/config.
14. `WEB-INF/classes` holds initializers, controllers, and needed resources.
15. `WEB-INF/lib` holds Spring Boot/Spring MVC and app runtime libraries.
16. Embedded Tomcat dependencies sit in `WEB-INF/lib-provided` for executable WARs, never wrongly in `WEB-INF/lib`.
17. No legacy `javax.servlet-api` or conflicting Tomcat implementations packaged inside the WAR.
18. Built from clean workspace; CI pins artifact checksum/digest and branch/version.
19. Real WAR deployed onto standalone Tomcat matching target version/JDK.
20. Context path/Host/port/Connector governed by Tomcat deployment config.
21. Not relying on `server.port`/`server.tomcat.*` to control external Tomcat.
22. Spring profiles and external configs scoped cleanly when multiple WARs share a JVM.
23. Secrets, JNDI, and JDBC drivers configured accurately at container/app layers.
24. Zero duplicate startup sources or unintended duplicate `DispatcherServlet`/Filters/Listeners.
25. Filters/Servlet mappings and Spring Security chain verified.
26. Reverse proxy/TLS URLs, `Secure` cookie flags, and forwarded headers match trust boundaries.
27. Static resources, JSP (if present), and `WEB-INF` access protections verified.
28. Actuator and Manager endpoints restricted to required roles only.
29. Smoke tests verify HTTP 200, 404, 401/403, and DB/JNDI readiness.
30. Tested external WAR startup, shutdown, redeploy, and classloader/thread leaks.
31. Tested session failover/migration if running multiple nodes.
32. Scheduled jobs and caches do not assume Spring singletons span multiple JVMs.
33. Rollout/canary has health/drain gates and rollback tested against old artifact.
34. Tomcat logs, Spring startup logs, and metrics/trace IDs separate container errors from app errors.
35. Upgrade plan aligns Spring Boot and Tomcat together whenever Servlet baselines advance.

## 29. Self-Review Questions

**Q1.** Why does a Spring Boot app with `main()` still need `SpringBootServletInitializer` when packaged as a deployable WAR?

**Hint:** External Servlet containers do not call `main()` in a WAR. They discover `WebApplicationInitializer` via Servlet SPI to bootstrap the Spring context.

**Q2.** Does standalone Tomcat provide Spring MVC automatically?

**Hint:** No. Tomcat provides the Servlet engine/Jakarta APIs; the app must carry Spring MVC/Boot libraries on the WAR runtime classpath.

**Q3.** What is the difference between `WEB-INF/lib` and `WEB-INF/lib-provided`?

**Hint:** `WEB-INF/lib` sits on the external container's webapp runtime classpath; `WEB-INF/lib-provided` serves the executable WAR launcher for dependencies supplied by the external container on deploy.

**Q4.** Why should Gradle use `providedRuntime` instead of `compileOnly` for `starter-tomcat`?

**Hint:** `providedRuntime` keeps the dependency on runtime/test-runtime classpaths while excluding it from standard WAR `lib`, whereas `compileOnly` is absent from test runtime by default.

**Q5.** A Boot 3.5 WAR runs fine with `java -jar` yet returns 404 on standalone Tomcat. What are the first places to check?

**Hint:** WAR initializer/`WEB-INF/classes`, Tomcat Context path/Host routing, Spring `DispatcherServlet`/controller scanning, and Catalina root cause.

**Q6.** Does setting `server.port=9090` force standalone Tomcat to change its port?

**Hint:** No. External Tomcat's port is governed by Tomcat's Connector/Service and proxy infrastructure.

**Q7.** Can Spring Boot 4.x deploy onto Tomcat 10.1 simply because both use `jakarta.servlet`?

**Hint:** No; Servlet baselines differ (Boot 4 requires 6.1+, while Tomcat 10.1 provides 6.0).

**Q8.** Why can a JNDI DataSource work on external Tomcat yet fail under `java -jar`?

**Hint:** `Resource`/`ResourceLink` exist only in external Tomcat's Context; the embedded runtime lacks those JNDI bindings by default.

**Q9.** Does enabling `SpringBootServletInitializer` replicate sessions across multiple Tomcat nodes?

**Hint:** No. WAR bootstrap and session clustering are independent concerns.

**Q10.** How do you distinguish duplicate Servlet initialization from duplicate scheduled tasks?

**Hint:** Audit `web.xml`, `WebApplicationInitializer`, `DispatcherServlet`/Filter registrations, and actual `ApplicationContext` count; across multiple nodes, a single `@Scheduled` bean per node also runs once per node without duplicate contexts.

## 30. Conclusion

Moving a Spring Boot MVC application from an executable JAR to a deployable WAR on Apache Tomcat relies on **two connection points**: `SpringBootServletInitializer` links application bootstrap to the external Servlet container, while `provided`/`providedRuntime` aligns the dependency graph with what real Tomcat supplies at runtime.

Do not learn these mechanisms as isolated configuration lines. They reshape classloading, archive layouts, startup paths, Context routing, Server Connector/TLS/JNDI ownership, logging, sessions, and redeploy lifecycles. A WAR may execute with `java -jar` via `WEB-INF/lib-provided` yet still fail on external Tomcat if the initializer or Servlet baseline mismatches.

For the stack in this lesson, the illustrative combination is **Spring Boot 3.5 + Tomcat 10.1 + Java 17/21 + Servlet 6.0**. When Spring Boot raises the baseline to Servlet 6.1 in the 4.x line, upgrade Tomcat alongside it rather than merely bumping versions in `pom.xml`/`build.gradle`.

The proper workflow is: confirm support matrix → add initializer → build WAR with exact scopes → inspect archive → deploy to matching Tomcat → verify endpoints/JNDI/security → test shutdown/redeploy → canary/rollback. Only after those steps should a WAR be marked production-ready.

## 31. Official References

- Spring Boot 3.5 — Traditional Deployment: https://docs.spring.io/spring-boot/3.5/how-to/deployment/traditional-deployment.html
- Spring Boot 3.5 — System Requirements: https://docs.spring.io/spring-boot/3.5/system-requirements.html
- Spring Boot 4.0 — System Requirements: https://docs.spring.io/spring-boot/4.0/system-requirements.html
- Spring Boot — Current System Requirements: https://docs.spring.io/spring-boot/system-requirements.html
- Spring Boot 3.5 Maven Plugin — Packaging Executable Archives: https://docs.spring.io/spring-boot/3.5/maven-plugin/packaging.html
- Spring Boot — Executable WAR layout: https://docs.spring.io/spring-boot/specification/executable-jar/nested-jars.html
- Spring Boot 3.5 — Build Guide and Executable WAR: https://docs.spring.io/spring-boot/3.5/how-to/build.html
- Spring Boot — Maven Plugin Reference: https://docs.spring.io/spring-boot/3.5/maven-plugin/
- Spring Boot — Gradle Plugin Reference: https://docs.spring.io/spring-boot/3.5/gradle-plugin/
- Gradle — War Plugin, providedCompile/providedRuntime: https://docs.gradle.org/current/userguide/war_plugin.html
- Apache Maven — Introduction to Dependency Mechanism: https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html
- Apache Tomcat 10.1 — Host Configuration / Deployment: https://tomcat.apache.org/tomcat-10.1-doc/config/host.html
- Apache Tomcat 10.1 — Context Configuration: https://tomcat.apache.org/tomcat-10.1-doc/config/context.html
- Apache Tomcat 10.1 — Class Loader How-To: https://tomcat.apache.org/tomcat-10.1-doc/class-loader-howto.html
- Apache Tomcat 10.1 — JNDI Resources How-To: https://tomcat.apache.org/tomcat-10.1-doc/jndi-resources-howto.html
- Apache Tomcat 10.1 — HTTP Connector Configuration: https://tomcat.apache.org/tomcat-10.1-doc/config/http.html
- Jakarta Servlet 6.0 Specification: https://jakarta.ee/specifications/servlet/6.0/

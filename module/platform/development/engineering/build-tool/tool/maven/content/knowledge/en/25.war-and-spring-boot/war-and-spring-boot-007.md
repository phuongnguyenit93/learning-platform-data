# Configuring Plugins Without Inheriting the Spring Boot Parent in Maven

## 1. The Problem: Using Spring Boot Without `spring-boot-starter-parent`

Many Spring Boot projects are created with the parent POM:

```xml
<parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>3.5.16</version>
</parent>
```

This parent manages more than dependency versions. It also prepares **plugin management**, configures Java/encoding and compiler `-parameters`, sets up resource filtering, and configures a `spring-boot:repackage` execution. Because of that, many Spring Boot examples only declare `spring-boot-maven-plugin` inside `<plugins>` without specifying a version or execution.

In practice, however, you might:
- have to inherit an organization's **internal parent POM**;
- have a dedicated Maven parent responsible for licenses, Enforcer, repositories, and CI;
- manage plugin versions per corporate policy;
- prefer explicit Maven configuration instead of relying on Spring Boot parent conventions.

**Not using the Spring Boot parent is completely valid.** You can import the `spring-boot-dependencies` BOM to receive Spring Boot's tested dependency versions, and then **configure the Maven plugins yourself**. The crux is:

> **BOM import manages dependency versions; it does not bring plugin management, does not bind `spring-boot:repackage`, and does not configure Compiler/Surefire/WAR/Resources Plugins.**

This lesson shows how to design a POM without inheriting `spring-boot-starter-parent`, focusing on **Maven plugin configuration** for both **executable JARs** and **executable/traditional WARs**. Complete examples use Maven 3.9.x, Java 17, Spring Boot **3.5.16** (an explicitly pinned 3.5.x release), Compiler Plugin 3.13.0, Surefire Plugin 3.5.2, WAR Plugin 3.4.0, and the Spring Boot Maven Plugin matching the framework version.

### What Will You Be Able to Do?

1. Distinguish `<parent>`, `<dependencyManagement>`, and `<pluginManagement>`.
2. Import the Spring Boot BOM properly with `type=pom` and `scope=import`.
3. Assemble a complete WAR POM **without the Spring Boot parent**, with explicit plugin versions and executions.
4. Bind `spring-boot:repackage` to `package` to build an executable WAR/JAR rather than just an ordinary Maven archive.
5. Configure Java 17, `-parameters`, UTF-8, JUnit Jupiter/Surefire, and the Maven WAR Plugin without `web.xml`.
6. Distinguish Tomcat `provided` from an executable WAR with `WEB-INF/lib-provided`.
7. Run a Spring Boot REST endpoint, check the HTTP response, tests, and archive contents.
8. Switch to an executable JAR, use a corporate parent, manage filtering, and avoid plugin version conflicts.
9. Troubleshoot `no main manifest attribute`, missing `repackage`, unexecuted tests, and servlet container incompatibilities.

**Version selection:** Spring Boot 3.5.16 requires at least Java 17 and Maven 3.6.3+. The 3.5.x line is used for clear examples with Servlet WAR/Tomcat 10.1. When starting new products, check the Spring Boot line supported by your organization and review Spring Boot 4.x changes; do not treat the versions here as permanent production requirements.

## 2. What Does the Spring Boot Parent Do?

### 2.1. POM Inheritance vs. BOM Import

| Feature | Inheriting `spring-boot-starter-parent` | Importing `spring-boot-dependencies` BOM Only |
| --- | --- | --- |
| Dependency versions managed | Yes | Yes |
| Can omit `<version>` on starter dependencies | Yes | Yes |
| Maven plugin versions/configuration prepared by parent | Yes | **Not via BOM import** |
| `spring-boot:repackage` execution prepared by parent | Yes | **No** |
| Java 17/UTF-8/`-parameters` preconfigured by parent | Yes | Must declare yourself or receive from another parent |
| Resource filtering suited to `application.properties`/YAML | Prepared by parent | Configured by you |
| Can simultaneously inherit a corporate parent | Not at the same `<parent>` level | Yes; BOM import does not occupy the parent slot |
| Automatically builds executable archive when only starter dependency is declared | Only when plugin is declared under suitable setup | **No** |

A Maven POM has only **one direct `<parent>`**. If you already need `com.company:company-parent`, you cannot add a second `<parent>` for Spring Boot. You can still import the Spring Boot BOM inside `<dependencyManagement>`.

### 2.2. Dependency Management Solves Library Versions

Import example:

```xml
<properties>
    <spring-boot.version>3.5.16</spring-boot.version>
</properties>
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-dependencies</artifactId>
            <version>${spring-boot.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

Starters managed by the BOM can omit versions:

```xml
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
```

These two fragments **do not form a complete POM**. They only resolve libraries. Importing the BOM does not add `spring-boot-maven-plugin`, does not make `maven-compiler-plugin` run `--release 17`, and does not ensure Surefire uses a version supporting JUnit Platform.

### 2.3. Plugin Management Is a Separate Namespace

Dependency artifact:

```text
org.springframework.boot:spring-boot-starter-web
```

Build plugin artifact:

```text
org.springframework.boot:spring-boot-maven-plugin
```

These serve two different purposes. `<dependencyManagement>` manages dependencies; `<build><pluginManagement>` manages plugin default versions/configs/executions. Do not put the Spring Boot Maven Plugin into `<dependencies>` hoping Maven will run `repackage`. It must be declared inside `<build><plugins>`.

In particular, `pluginManagement` **sets default configuration** for a plugin, which does not mean the plugin executes in a lifecycle phase unless activated appropriately. In a project without the Spring Boot parent, the clearest approach is to specify the version and execution directly in the project's `<build><plugins>`.

## 3. Spring Boot Maven Plugin and the `repackage` Goal

### 3.1. Role of `repackage`

The `spring-boot:repackage` goal takes **the JAR or WAR already built by Maven in the `package` phase** and repackages it into an archive launchable with `java -jar`. It adds the Spring Boot loader, updates the manifest, and arranges dependencies in Boot's layout.

For an executable JAR:
- application classes: `BOOT-INF/classes/`;
- dependencies: `BOOT-INF/lib/`;
- manifest contains `Main-Class` for the Boot launcher and `Start-Class` for the application.

For an executable WAR:
- application classes: `WEB-INF/classes/`;
- regular dependencies: `WEB-INF/lib/`;
- `provided` dependencies for running the archive standalone: `WEB-INF/lib-provided/`.

**This is not the Maven Shade Plugin:** Boot does not unpack and merge `.class` files from every JAR into one root directory. It keeps nested JARs in Boot's layout and uses Spring Boot's launcher. This matters when auditing classpaths, duplicate libs, and extraction tools.

### 3.2. Binding `repackage` Without the Spring Boot Parent

Minimal configuration:

```xml
<plugin>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-maven-plugin</artifactId>
    <version>${spring-boot.version}</version>
    <executions>
        <execution>
            <id>repackage</id>
            <goals>
                <goal>repackage</goal>
            </goals>
        </execution>
    </executions>
</plugin>
```

This is a **plugin fragment** belonging in `<build><plugins>`. `repackage` defaults to the `package` phase; `<phase>package</phase>` is not required. Write it explicitly if your team prefers clarity, but never bind two executions for the same goal and run it twice.

When inheriting `spring-boot-starter-parent`, the parent **already** defines an execution with ID `repackage`. Without inheriting it, you must declare the execution yourself or receive an equivalent one from a corporate parent/`pluginManagement`. If you copy a parent-based example containing only:

```xml
<plugin>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-maven-plugin</artifactId>
</plugin>
```

then `mvn spring-boot:run` may work, yet **`mvn package` will not necessarily create an executable JAR/WAR**, because the `repackage` binding is missing.

### 3.3. Do Not Invoke `repackage` Like a Compiler

The `repackage` goal requires an archive created by the Maven JAR/WAR Plugin. If you run:

```bash
mvn spring-boot:repackage
```

on a fresh project that has not produced a JAR/WAR from `package`, it may fail with "Source file must not be null" or a missing source archive error. The standard build command is:

```bash
mvn clean package
```

with a bound `repackage` execution. If a project does not bind the execution and you want to run the goal manually, you can run `mvn package spring-boot:repackage`, though **you should not add the manual goal call if `repackage` is already bound**, as it may run repackaging twice.

### 3.4. `Main-Class` and `Start-Class`

In an executable Boot archive, `Main-Class` is usually the Spring Boot launcher; `Start-Class` is the application class with `main(String[] args)`. Do not set the application's `Main-Class` in the Maven JAR Plugin to "fix" the Boot manifest — `repackage` manages the manifest.

When not using the Spring Boot parent, if Boot cannot find a unique main class (e.g., multiple classes contain `main`), configure:

```xml
<configuration>
    <mainClass>com.example.bootnoparent.DemoApplication</mainClass>
</configuration>
```

on the Spring Boot Maven Plugin. `<start-class>` is a convenience property that the Spring Boot parent wires to the plugin; **do not assume setting that property alone works without the parent**.

## 4. Set of Maven Plugins to Declare Explicitly

A project without the Spring Boot parent takes responsibility for build decisions normally preset by the parent:

| Plugin/Configuration | Why Care? | How the Example Handles It |
| --- | --- | --- |
| `spring-boot-maven-plugin` | Builds executable JAR/WAR, runs Boot | Pin `3.5.16`, declare `repackage` |
| `maven-compiler-plugin` | Java language/API release and parameter metadata | Pin `3.13.0`, Java `17`, `parameters=true` |
| `maven-surefire-plugin` | Runs JUnit Jupiter tests in `test` | Pin `3.5.2` |
| `maven-war-plugin` | Builds WAR before repackaging | Pin `3.4.0`, no `web.xml` required |
| `maven-resources-plugin` | Copies/filters `application.properties`/YAML | Enable filtering only if needed; prevent Maven replacing runtime tokens |
| `maven-jar-plugin` | Builds plain JAR before repackaging in JAR packaging | Pin appropriate version for JAR variants |
| `maven-failsafe-plugin` | ITs if project has separate integration tests | Configure as needed; not provided automatically by BOM |

### 4.1. Java 17 and `-parameters`

At minimum:

```xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
</properties>
```

The Spring Boot parent also configures the compiler with `-parameters` to preserve parameter names in bytecode, which aids reflection, binding, and several framework features. Without the parent, configure explicitly:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-compiler-plugin</artifactId>
    <version>3.13.0</version>
    <configuration>
        <release>17</release>
        <parameters>true</parameters>
    </configuration>
</plugin>
```

The runnable POM below uses `maven.compiler.release=17` and `parameters=true`; do not specify conflicting `release` values twice. Java `--release 17` constrains the Java SE APIs accordingly, safer than setting `source`/`target` alone when building on newer JDKs.

`mvn -version` shows which JDK Maven uses. If Maven runs on JDK 11 while requesting `release=17`, the build cannot succeed unless another suitable JDK/toolchain is used. Importing the BOM does not download or install a JDK.

### 4.2. Surefire and JUnit Platform

The Spring Boot BOM manages versions of `spring-boot-starter-test` and related testing libraries, yet **does not manage the Maven Surefire Plugin version via BOM import**. If a project falls back to an older default plugin version from Maven or a corporate parent, JUnit Jupiter tests may not be discovered as expected.

Pin Surefire 3.5.2 (or an organization-verified version) and run `mvn test`/`mvn verify` to confirm JUnit 5 actually executes. `BUILD SUCCESS` does not prove tests ran if configuration skips them or the test provider fails to discover classes.

### 4.3. WAR Plugin Is Not the Boot Plugin

With `<packaging>war</packaging>`, the Maven WAR Plugin produces a standard web archive in the `package` phase. The Spring Boot Maven Plugin **repackages that archive**. The two plugins have distinct roles:

```text
maven-compiler-plugin -> compile .class
maven-surefire-plugin -> execute JUnit tests
maven-war-plugin      -> create standard WAR
spring-boot-maven-plugin:repackage -> make WAR executable
```

For Servlet 3+ style deployment, a Spring Boot app may not need `WEB-INF/web.xml`. WAR Plugin 3.4.0 supports `failOnMissingWebXml=false`; the example configures it explicitly to avoid differences from legacy parents or old templates.

## 5. Complete Example: WAR Without Spring Boot Parent

This example both **deploys to a compatible servlet container** and **runs directly via `java -jar`** after Spring Boot repackaging.

Requirements:
- Maven 3.9.x;
- JDK 17+ (Spring Boot 3.5.16 documentation requires Java 17 minimum);
- repository access to download artifacts on first build;
- for traditional WAR deployment, a servlet container compatible with **Jakarta Servlet**, such as Tomcat 10.1 matching Boot 3.5.x. **Tomcat 9 uses `javax.servlet` and is not directly compatible with Spring Boot 3.5.x**.

### 5.1. Directory Tree

```text
boot-no-parent-lab/
├── pom.xml
└── src/
    ├── main/
    │   ├── java/com/example/bootnoparent/
    │   │   ├── DemoApplication.java
    │   │   └── HelloController.java
    │   └── resources/
    │       └── application.properties
    └── test/
        └── java/com/example/bootnoparent/
            └── HelloControllerTest.java
```

There is just one Spring Boot application class, one REST controller, and one JUnit Jupiter/MockMvc test. No database, Docker, Servlet `web.xml`, or WAR overlay is required.

### 5.2. Complete `pom.xml` File

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>boot-no-parent-lab</artifactId>
    <version>1.0.0</version>
    <packaging>war</packaging>

    <!-- No Spring Boot <parent> tag -->
    <properties>
        <spring-boot.version>3.5.16</spring-boot.version>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <!-- Import BOM dependency versions only -->
    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.springframework.boot</groupId>
                <artifactId>spring-boot-dependencies</artifactId>
                <version>${spring-boot.version}</version>
                <type>pom</type>
                <scope>import</scope>
            </dependency>
        </dependencies>
    </dependencyManagement>

    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-web</artifactId>
        </dependency>

        <!-- WAR for external servlet container: Tomcat supplied by container -->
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
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
                <configuration>
                    <parameters>true</parameters>
                </configuration>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.2</version>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-war-plugin</artifactId>
                <version>3.4.0</version>
                <configuration>
                    <failOnMissingWebXml>false</failOnMissingWebXml>
                </configuration>
            </plugin>

            <plugin>
                <groupId>org.springframework.boot</groupId>
                <artifactId>spring-boot-maven-plugin</artifactId>
                <version>${spring-boot.version}</version>
                <configuration>
                    <mainClass>com.example.bootnoparent.DemoApplication</mainClass>
                </configuration>
                <executions>
                    <execution>
                        <id>repackage</id>
                        <goals>
                            <goal>repackage</goal>
                        </goals>
                    </execution>
                </executions>
            </plugin>
        </plugins>
    </build>
</project>
```

**Block-by-block POM analysis:**

1. **No `<parent>`**. This is a genuine setup without inheriting the Spring Boot starter parent.
2. `spring-boot-dependencies` is imported with `type=pom`, `scope=import` in `dependencyManagement`, letting the three Boot starter dependencies omit versions.
3. `spring-boot.version` is used **for both the BOM and the Spring Boot Maven Plugin** to prevent version skew between the build plugin and runtime framework.
4. The Spring Boot web starter provides MVC and embedded Tomcat by default. Directly declaring `spring-boot-starter-tomcat` as `provided` lets the external container supply its own Servlet runtime when deploying the WAR.
5. Compiler Plugin is pinned; `maven.compiler.release=17` controls the release; `parameters=true` retains parameter name metadata.
6. Surefire Plugin is new enough to run JUnit Jupiter inside `spring-boot-starter-test`.
7. WAR Plugin builds the standard archive without requiring `web.xml`.
8. Spring Boot Maven Plugin has an **explicit version and `repackage` execution**. This is the most critical piece when dropping the parent.
9. `mainClass` is declared explicitly so entry point discovery does not guess if multiple `main` methods are added later.
10. `packaging=war` + `repackage` yields an executable WAR; it **is not** `spring-boot-starter-parent` and needs no Shade Plugin.

**Note on `provided`:** Standard Maven `provided` keeps Tomcat out of the container's WAR runtime libs. When Boot creates an executable WAR, `provided` libraries needed for direct execution go into `WEB-INF/lib-provided`. When deploying the WAR to an external Tomcat, the container does not treat `WEB-INF/lib-provided` as `WEB-INF/lib`, avoiding conflicts with the server's Tomcat libraries. When running `java -jar`, the Boot launcher uses them.

### 5.3. `src/main/java/com/example/bootnoparent/DemoApplication.java`

```java
package com.example.bootnoparent;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.builder.SpringApplicationBuilder;
import org.springframework.boot.web.servlet.support.SpringBootServletInitializer;

@SpringBootApplication
public class DemoApplication extends SpringBootServletInitializer {

    @Override
    protected SpringApplicationBuilder configure(
            SpringApplicationBuilder application) {
        return application.sources(DemoApplication.class);
    }

    public static void main(String[] args) {
        SpringApplication.run(DemoApplication.class, args);
    }
}
```

Meaning:
- `@SpringBootApplication` activates component scanning from package `com.example.bootnoparent` and auto-configuration.
- `main()` supports running the executable WAR directly with `java -jar`.
- `SpringBootServletInitializer` + `configure(...)` provides the initialization hook when the WAR is deployed **inside an external servlet container**.
- This code belongs to **Spring MVC/Servlet**, not a pure WebFlux reactive app; Spring Boot documentation does not support traditional WAR deployment for WebFlux apps via the same mechanism.

You may keep `SpringBootServletInitializer` in JAR source if desired, though in a standard executable JAR it is unnecessary. Here it is required to demonstrate both WAR deployment paths.

### 5.4. `src/main/java/com/example/bootnoparent/HelloController.java`

```java
package com.example.bootnoparent;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class HelloController {

    @GetMapping("/hello")
    public String hello() {
        return "Hello from Boot without parent";
    }
}
```

The controller requires no external services. An HTTP GET `/hello` request returns **HTTP 200** with exact response body `Hello from Boot without parent` when the web server is running without a custom context path/prefix.

### 5.5. `src/main/resources/application.properties`

```properties
spring.application.name=boot-no-parent-lab
server.port=${PORT:8080}
```

Here `${PORT:8080}` is a **Spring configuration placeholder**, not a Maven token to substitute during `package`. Because the complete POM **does not enable resource filtering**, Maven copies the file verbatim. At runtime, Spring reads `PORT` from the environment if set, falling back to 8080.

If you run on a machine where the `PORT` environment variable differs from 8080, the endpoint listens on that port; the HTTP commands in the next section assume `PORT` is unset or equals 8080. Do not claim the app always listens on 8080 unconditionally.

### 5.6. `src/test/java/com/example/bootnoparent/HelloControllerTest.java`

```java
package com.example.bootnoparent;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class HelloControllerTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void helloEndpointRespondsWithBody() throws Exception {
        mockMvc.perform(get("/hello"))
                .andExpect(status().isOk())
                .andExpect(content().string(
                        "Hello from Boot without parent"));
    }
}
```

This test uses **Spring Boot 3.5.x** imports and JUnit Jupiter. `@SpringBootTest` loads the context and `@AutoConfigureMockMvc` configures mocked HTTP requests without needing a real server listening on port 8080. It verifies status 200 and the exact body, serving as a smoke test for the controller and dependency management.

**Do not confuse MockMvc with an external WAR deployment test.** MockMvc validates the Spring application context + MVC routing, but does not verify an external Tomcat accepts the WAR. Real deployment still requires testing on a supported container.

## 6. Hands-On Commands and Expected Results

### 6.1. Checking the Environment

In `boot-no-parent-lab`:

```bash
mvn -version
java -version
javac -version
```

Maven must be a compatible version (e.g., 3.9.x), with JDK 17 or newer. If `mvn -version` shows Maven using JDK 11 while the project requests `--release 17`, compilation will fail. `java -version` on `PATH` sometimes differs from the Java used by Maven; inspect both.

### 6.2. Running Tests and Building the Executable WAR

```bash
mvn clean verify
```

`verify` passes through `test` and `package`, so Surefire runs `HelloControllerTest`, then the WAR Plugin and Spring Boot Maven Plugin package the artifact. With the exact code above and downloadable dependencies, expected result:

```text
Tests run: 1, Failures: 0, Errors: 0, Skipped: 0
BUILD SUCCESS
```

This is the **expected summary info**, not the full console log with timestamps, plugin versions, and download progress. It may vary with skip flags, test report format, or environment.

Main archive:

```text
target/boot-no-parent-lab-1.0.0.war
```

Spring Boot `repackage` may keep the original archive under a `.original` suffix; do not deploy the original archive by mistake when the goal is an executable WAR.

### 6.3. Inspecting WAR Structure

```bash
jar tf target/boot-no-parent-lab-1.0.0.war
```

In the long listing, look for entries:

```text
WEB-INF/classes/com/example/bootnoparent/DemoApplication.class
WEB-INF/classes/com/example/bootnoparent/HelloController.class
WEB-INF/classes/application.properties
WEB-INF/lib/
WEB-INF/lib-provided/
```

The Spring Boot loader, manifest, dependency JARs, and other classes may also be present. `WEB-INF/lib-provided` is expected to hold `scope=provided` Tomcat libraries used when running the executable WAR. Exact JAR filenames have versions managed by the BOM, so do not hardcode specific Tomcat filenames.

A WAR normally **does not have** `BOOT-INF/classes`/`BOOT-INF/lib` like an executable JAR. Do not check for the wrong layout and conclude repackaging failed.

### 6.4. Running the WAR with Java

```bash
java -jar target/boot-no-parent-lab-1.0.0.war
```

The app starts a web server using the provided Tomcat libs inside the executable WAR via the Boot loader. Startup logs include timestamps and multiple lines varying by host/port, so **there is no fixed stdout to assert**. Once Tomcat is ready and `PORT` is unset or 8080, in another terminal:

```bash
curl --silent http://localhost:8080/hello
```

**Exact HTTP response body:**

```text
Hello from Boot without parent
```

On Windows PowerShell, you may need `curl.exe` instead of `curl` if `curl` is an alias. The endpoint is reachable at `http://localhost:8080/hello` with the default port. If the `PORT` environment variable uses another port, update the port number in the URL.

**Do not assume HTTP requests will succeed if the server has not started, the port is already occupied, or a firewall/network blocks the request.** Those are runtime issues and do not by themselves prove BOM or repackage errors.

### 6.5. Deploying the WAR to External Tomcat

With Tomcat 10.1 compatible with Boot 3.5:
1. Build with `mvn clean package`.
2. Use the post-repackage archive `target/boot-no-parent-lab-1.0.0.war`.
3. Deploy per Tomcat's mechanism (e.g., copying the WAR into `webapps` when authorized).
4. The servlet container initializes the app via `SpringBootServletInitializer`.
5. The URL may include a **context path** from the WAR filename, e.g. `/boot-no-parent-lab-1.0.0/hello`, or `/hello` when deployed as the ROOT context.

In a traditional WAR, external Tomcat supplies the server runtime; with `java -jar`, Boot uses the executable WAR layout and libraries from `WEB-INF/lib-provided`. The single artifact has two execution paths, and both must be tested if the product commits to supporting both.

**Do not deploy Boot 3.5 to Tomcat 9 as a regular WAR.** Tomcat 9 relies on `javax.servlet`, whereas Spring Boot 3 uses `jakarta.servlet`. This is an API incompatibility that cannot be fixed by simply changing the `maven-war-plugin` version.

## 7. When You Want an Executable JAR Instead of a WAR

If the application only needs to run with `java -jar` and needs no external servlet container, an executable JAR is usually simpler.

Adjust the **existing runnable POM**, rather than creating two conflicting POM files:

1. Change `<packaging>war</packaging>` to `<packaging>jar</packaging>`.
2. **Remove** the direct `spring-boot-starter-tomcat` dependency with `scope=provided` so the web starter supplies the embedded server as a normal runtime dependency.
3. Remove `maven-war-plugin`; optionally pin `maven-jar-plugin` version 3.4.2 in `<plugins>`.
4. Keep the BOM import, Java compiler/Surefire config, and Spring Boot Maven Plugin version + `repackage` execution.
5. `DemoApplication` can continue extending `SpringBootServletInitializer` without breaking the JAR, though it can be simplified to a `@SpringBootApplication` class with `main` if WAR deployment is unneeded.

Illustrative JAR plugin snippet:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-jar-plugin</artifactId>
    <version>3.4.2</version>
</plugin>
```

This **replaces the WAR Plugin** and is not used to build a WAR. Then:

```bash
mvn clean package
java -jar target/boot-no-parent-lab-1.0.0.jar
```

An executable JAR typically contains:
- `BOOT-INF/classes/com/example/bootnoparent/DemoApplication.class`;
- `BOOT-INF/classes/com/example/bootnoparent/HelloController.class`;
- `BOOT-INF/lib/` and nested dependency JARs;
- Boot launcher metadata.

The same `/hello` URL returns the body above once the server is running. **Do not mistake a JAR built purely by the Maven JAR Plugin for an executable Boot JAR**: ensure `repackage` actually ran.

## 8. Corporate Parent, `pluginManagement`, and Inheritance

### 8.1. Internal Parent Combined with the Spring Boot BOM

Suppose an organization mandates:

```xml
<parent>
    <groupId>com.example.build</groupId>
    <artifactId>company-maven-parent</artifactId>
    <version>2.0.0</version>
</parent>
```

This is only a **hypothetical snippet describing an internal parent**, not a published artifact coordinate. Do not copy it verbatim into the demo project when the artifact does not exist. With a real parent, Maven inherits `pluginManagement`, compiler settings, repositories, and certain policies from that parent. Alongside it, still import the `spring-boot-dependencies` BOM in `dependencyManagement`.

**You must inspect the effective POM**: an internal parent might already pin an older Compiler Plugin, bind an older Surefire, enable filtering on `application.properties`, or already declare a Boot plugin execution. Never blindly add duplicate executions for the same goal just because "we aren't using the Spring Boot parent".

### 8.2. `pluginManagement` vs. `plugins`

`pluginManagement` holds default versions/configs for plugins when those plugins are used; for instance, an organization might set:

```xml
<build>
    <pluginManagement>
        <plugins>
            <plugin>
                <groupId>org.springframework.boot</groupId>
                <artifactId>spring-boot-maven-plugin</artifactId>
                <version>${spring-boot.version}</version>
            </plugin>
        </plugins>
    </pluginManagement>
</build>
```

That block **does not guarantee the `repackage` goal runs**. You must activate the plugin inside `<build><plugins>` along with its execution, or inherit an execution from the parent that applies when the plugin is declared.

A team can place all `pluginManagement` inside the corporate parent so modules stay consistent; each module then declares only the plugins it needs and executions per convention. However, **never guess what configuration was inherited**: inspect `mvn help:effective-pom` and lifecycle logs.

### 8.3. Avoiding Double Execution When Migrating Parents

If a project previously used `spring-boot-starter-parent`, the parent managed the `repackage` execution. When removing the parent and switching to the BOM, that execution disappears unless you add it to the POM or corporate parent.

Conversely, if the corporate parent **already** provides the execution, adding another execution with a different ID can cause `repackage` to run twice. To override an inherited execution, use the matching `id` (e.g., `repackage`), check merge semantics, and confirm in the plugin log that it runs only once as intended.

Do not mix `spring-boot-maven-plugin` with the Maven Shade Plugin to "add another uber JAR layer" without understanding how both rewrite the archive; Boot uses nested JAR layout while Shade uses relocation/merging, and combining them carelessly can break the manifest or classpath.

## 9. Easy-to-Miss Detail: Resource Filtering Without the Parent

### 9.1. Spring Properties and Maven Properties Use Similar Syntax

A Spring application property:

```properties
server.port=${PORT:8080}
app.message=${GREETING:Hello}
```

`${...}` is a Spring runtime placeholder. The Maven Resources Plugin also uses `${*}` as a default delimiter when **filtering is enabled**. If you enable `<filtering>true</filtering>` without adjusting delimiters, Maven can misinterpret or alter values at build time.

The Spring Boot parent configures resource filtering to cooperate with Spring placeholders, typically using `@project.version@`-style Maven tokens. **Importing the BOM alone does not bring that configuration over.**

The runnable example in Section 5 **disables filtering**, so `application.properties` is copied as raw data. This is the simplest approach if build-time metadata substitution is unneeded.

### 9.2. When Filtering Is Genuinely Needed, Use `@...@` Only for Maven

If you need to inject the version into a text resource:

```properties
app.build.version=@project.version@
server.port=${PORT:8080}
```

enable filtering deliberately and configure the Maven Resources Plugin:

```xml
<resources>
    <resource>
        <directory>src/main/resources</directory>
        <filtering>true</filtering>
    </resource>
</resources>
```

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-resources-plugin</artifactId>
    <version>3.3.1</version>
    <configuration>
        <delimiters>
            <delimiter>@</delimiter>
        </delimiters>
        <useDefaultDelimiters>false</useDefaultDelimiters>
    </configuration>
</plugin>
```

**These are two supplementary configuration blocks**, placed respectively in `<build>` and `<build><plugins>`. Do not add them to the demo POM unless needed. With version 1.0.0, `app.build.version` becomes `1.0.0`, while `server.port=${PORT:8080}` stays intact for Spring.

**Do not forget `useDefaultDelimiters=false`.** Adding the `@` delimiter alone does not stop Maven from matching `${*}`. Also avoid filtering images, JARs, fonts, or runtime templates; when needed, split `filtering=true` and `filtering=false` directories.

## 10. How Do Plugin Versions Differ from Dependency Versions?

### 10.1. Do Not Leave Boot Plugin Version to Maven Defaults

The Spring Boot BOM manages versions of many dependencies, yet **does not make Maven pick a matching version of `spring-boot-maven-plugin`**. Therefore:

```xml
<plugin>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-maven-plugin</artifactId>
    <version>${spring-boot.version}</version>
</plugin>
```

is the explicit choice. When upgrading the framework BOM, upgrade the Boot plugin in lockstep and run regression tests. An older plugin version may not understand the layout or features of a newer framework runtime.

### 10.2. Do Not Rely Entirely on Default Lifecycle Plugins

A Maven distribution or super POM supplies default versions for Compiler/WAR/Surefire/JAR plugins. However, those do not necessarily match the versions Spring Boot parent manages. For example, an older Surefire may fail to run JUnit Jupiter as expected, and an older WAR Plugin may demand `web.xml` or struggle on newer JDKs.

Hence the example specifies versions explicitly. In a team, these versions can be managed centrally in an internal parent; the goal remains an **effective POM with controlled versions and executions**.

### 10.3. BOM Import Does Not Support Parent-Style Property Overrides

When inheriting `spring-boot-starter-parent`, the parent lets you override many library versions via project properties such as `slf4j.version`. When **importing the BOM** in `dependencyManagement`, properties defined inside the BOM **do not become overridable from the importing POM via parent inheritance**.

To override a specific dependency version, declare the corresponding `dependencyManagement` entry **before the BOM import**, or use an explicit, tested dependency management mechanism. Simply adding `<slf4j.version>...</slf4j.version>` to project properties and expecting BOM import to apply it is unreliable.

Any override risks diverging from the tested dependency set curated by Spring Boot. Only override for clear reasons like a security fix and run thorough tests.

## 11. WAR Packaging: Understanding `provided` Correctly to Avoid Deployment Errors

### 11.1. Why Does Spring Boot Web Starter Pull In Tomcat?

`spring-boot-starter-web` (Boot 3.5) uses Spring MVC/Servlet and normally brings in the embedded Tomcat starter. For an **executable JAR**, embedded Tomcat is the application runtime and remains in the runtime/compile graph.

For a **WAR deployed to external Tomcat**, the external container already brings the servlet runtime and Tomcat classes. Therefore, the direct dependency:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-tomcat</artifactId>
    <scope>provided</scope>
</dependency>
```

indicates the container supplies that dependency upon deployment. When repackaging a WAR, the Boot Maven Plugin uses `WEB-INF/lib-provided` so the artifact can still run via `java -jar`.

### 11.2. Three Easily Confused Scenarios

| Scenario | Packaging | Tomcat Scope | Runtime |
| --- | --- | --- | --- |
| Standalone Spring MVC service | `jar` | Normally comes via web starter runtime | `java -jar app.jar` |
| WAR deployed to external Tomcat | `war` | `provided` | External servlet container supplies Tomcat |
| Executable WAR | `war` + `repackage` | `provided`, placed by Boot in `lib-provided` | `java -jar app.war` |

Do not switch the entire `spring-boot-starter-web` scope to `provided` just to "shrink the WAR": controller/MVC libraries and many runtime dependencies still need to be packaged in the webapp. Follow Spring Boot's pattern: mark the **servlet container starter** as `provided`.

### 11.3. Compatibility with Jakarta Servlet

Spring Boot 3.x moved to `jakarta.servlet.*`. A WAR running properly on Tomcat 10.1 does not guarantee successful deployment on Tomcat 9; Tomcat 9 uses `javax.servlet.*`. If you encounter `NoClassDefFoundError: jakarta/servlet/...` or startup errors on an older container, verify the server version, Servlet API, and deployment config, not just the Maven plugin version.

If the project uses WebFlux instead of Spring MVC, traditional WAR deployment differs and is not supported like this Servlet-based Boot application. Do not convert every Spring Boot project to WAR merely because the company operates a Tomcat server.

## 12. Packaging and Running Issues

### 12.1. "no main manifest attribute" or Executable Archive Fails to Run

**Common cause:** the Maven WAR/JAR Plugin produced a regular archive, while Spring Boot `repackage` did not run. You may have declared only the Boot plugin name without an execution since you are not using the starter parent.

How to investigate:
1. Check whether the `mvn clean package` log shows `spring-boot-maven-plugin:...:repackage`.
2. Check `<executions><execution><goals><goal>repackage</goal>` in the effective POM.
3. Check whether the archive contains the Boot loader and `BOOT-INF` or `WEB-INF/lib-provided` as appropriate.
4. Inspect manifest `Main-Class`/`Start-Class` instead of tweaking Maven JAR Plugin manifest settings arbitrarily.
5. Ensure `mainClass` points accurately to `DemoApplication`.

### 12.2. "Unable to find a single main class"

Possible causes:
- no class contains `public static void main(String[] args)`;
- multiple main classes exist and the plugin cannot choose one;
- wrong package/class name in `mainClass`;
- Java compilation has not produced the expected class file.

Explicitly configure `<mainClass>com.example.bootnoparent.DemoApplication</mainClass>` in the Boot Maven Plugin, then run `mvn clean package`. Do not rely on `<start-class>` alone without a parent mapping that property.

### 12.3. Java Release Mismatch

Errors such as `release version 17 not supported` or `invalid target release: 17` typically come from an overly old Maven JDK/compiler. Run `mvn -version` and check the toolchain. Merely setting `<java.version>17</java.version>` in the POM without the Boot parent **does not guarantee** the Compiler Plugin is configured properly.

### 12.4. JUnit Jupiter Tests Are Not Discovered

A project with `spring-boot-starter-test` using an old Surefire version may run 0 tests. Check:
- class name `HelloControllerTest`, `@Test` imported from `org.junit.jupiter.api.Test`;
- Maven Surefire Plugin version 3.5.2;
- tests are not skipped via `-DskipTests` or `-Dmaven.test.skip=true`;
- `target/surefire-reports`;
- BOM and starter versions resolved properly.

Do not read `BUILD SUCCESS` alone; confirm `Tests run: 1` in this example.

### 12.5. WAR Without `web.xml`

Spring MVC Boot uses `SpringBootServletInitializer` and Servlet container initializers, not necessarily needing `WEB-INF/web.xml`. WAR Plugin 3.4.0 supports `failOnMissingWebXml=false`. If an internal parent enforces `web.xml` or uses an old plugin, update the WAR Plugin and verify Java Servlet configuration instead of adding an empty `web.xml` just to silence the error.

### 12.6. WAR Runs via `java -jar` Yet Fails on Another Container

Possible reasons:
- servlet container does not support the matching Jakarta Servlet API;
- `SpringBootServletInitializer` or `configure(...)` is misconfigured;
- Tomcat `provided` scope was not applied;
- the application requires resources/environment settings not provided by the external server;
- different context path on deployment (not `/hello` at root);
- different security constraints, JNDI, proxy, or startup environment.

Separate **Maven build correctness**, **Spring context correctness**, and **container deployment correctness**. MockMvc tests only validate part of the stack.

### 12.7. POM Dependency Graph Version Skew

If you import BOM version 3.5.16 yet manually declare a Spring starter 4.x, or use a Boot Maven Plugin from a different major version, the build might compile while throwing `NoSuchMethodError`/`ClassNotFoundException` at runtime. Inspect `mvn dependency:tree`, the effective POM, managed entries, and parent exclusions. Do not add custom versions to individual starters arbitrarily.

## 13. Using `help:effective-pom`, `describe`, and `dependency:tree` for QA

On the configured project:

```bash
mvn org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom
mvn org.apache.maven.plugins:maven-help-plugin:3.5.2:describe "-Dplugin=org.springframework.boot:spring-boot-maven-plugin:3.5.16" -Dgoal=repackage -Ddetail=true
mvn org.apache.maven.plugins:maven-dependency-plugin:3.10.0:tree
```

Things to cross-check:
- BOM import `spring-boot-dependencies:3.5.16` is present and starter dependencies resolve to the matching series.
- Compiler Plugin is version `3.13.0`, Java release `17`, `parameters=true`.
- Surefire Plugin is version `3.5.2`, and reports do not show 0 tests due to selectors.
- WAR Plugin is version `3.4.0` and `packaging=war`.
- Spring Boot Maven Plugin is version `3.5.16` and the `repackage` execution is bound to the lifecycle.
- Resource filtering does not overwrite Spring runtime placeholder `${PORT:8080}`.
- No unintended duplicate `repackage` executions or conflicting plugin configs causing side effects.

`help:describe` describes a goal; **it does not execute the described goal**. `dependency:tree` displays the Maven dependency graph; **it does not display the full Maven plugin graph**. `jar tf` and `java -jar` verify the actual runtime artifact.

## 14. Comparing Three Ways to Organize a POM

### Approach A — Using Spring Boot Starter Parent

```xml
<parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>3.5.16</version>
</parent>
```

**Pros:** minimal configuration, preconfigured plugin versions/defaults, `repackage`, and resource filtering. **Cons:** cannot have another direct parent simultaneously; may conflict with internal policy.

### Approach B — No Parent, Importing BOM

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-dependencies</artifactId>
            <version>3.5.16</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

**Pros:** free to pick a corporate parent while keeping managed dependency versions. **Cons:** must manage plugin versions, compiler settings, tests, `repackage`, and filtering yourself. **This is the approach used in the lab.**

### Approach C — Corporate Parent + Spring Boot BOM

Uses the corporate `<parent>`, imports the Boot BOM, and places plugin versions/executions inside the corporate parent (via `pluginManagement`/appropriate plugin declarations) or per module. Suitable for monorepos or multi-service organizations needing uniform build policies. However, clearly define:
- who manages the Spring Boot BOM version;
- who manages the Spring Boot Maven Plugin version;
- who binds the `repackage` execution;
- who defines Java release, Surefire/Failsafe/WAR settings;
- how to avoid duplicate executions, filtering overrides, and module differences.

Do not push executable plugins into every module if some modules are plain library JARs not needing Boot `repackage`. The corporate parent can manage defaults while modules activate plugins per their actual role.

## 15. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| "Importing the BOM inherits the entire Spring Boot parent." | False: the BOM only manages dependencies and imports no plugin management/executions. |
| "Simply declaring `spring-boot-maven-plugin` makes `mvn package` repackage automatically." | Only true when an execution is provided by a parent/other config; not automatic without the parent. |
| "Changing `packaging=war` makes the WAR runnable via `java -jar`." | A WAR is not an executable Boot WAR unless `repackage` runs. |
| "The Maven WAR Plugin replaces `spring-boot-maven-plugin`." | WAR Plugin creates the WAR; Boot Plugin restructures it to be executable. |
| "`provided` means Tomcat is never present inside an executable WAR." | Boot `repackage` can place `provided` dependencies in `WEB-INF/lib-provided` for standalone execution. |
| "Without the parent, `java.version=17` automatically configures the compiler." | You must configure Compiler Plugin/`release` or inherit valid config from another parent. |
| "BOM import also manages Surefire and WAR Plugin versions." | Plugin versions must be managed separately. |
| "Having `starter-test` means JUnit Jupiter is guaranteed to run." | Surefire version and test discovery must match; verify reports. |
| "A Boot 3.5 WAR runs on Tomcat 9." | `javax` vs. `jakarta` Servlet namespaces are not directly compatible. |
| "Maven filtering on `application.properties` is always safe." | Default `${...}` can collide with Spring runtime placeholders. |
| "Passing MockMvc tests means external Tomcat deployment passes." | MockMvc does not check WAR/container compatibility or context path. |
| "Inspecting `pom.xml` is enough; no need to run the jar/war." | Effective POM, actual archive, and runtime smoke tests verify correctness. |
| "Maven `pluginManagement` always activates goals." | It mainly manages default configs; execution requires proper binding/activation. |
| "`mainClass` is auto-detected, so no need to check the manifest." | With multiple main classes or altered archives, explicit config and inspection remain necessary. |

## 16. Self-Assessment Exercises

**Exercise 1 — BOM vs. plugin:** A POM imports Spring Boot BOM 3.5.16 without declaring the Boot Maven Plugin. Will `mvn package` definitely build an executable Boot JAR/WAR? **No**, the BOM does not bind `repackage`.

**Exercise 2 — execution:** Which two core pieces inside the plugin are required to create an executable archive without a parent? **Explicit plugin version** and **`<executions><execution><goals><goal>repackage</goal>`**.

**Exercise 3 — Java:** A POM only sets `<java.version>17</java.version>` without the Boot parent. Will the Java compiler definitely target 17? **Not guaranteed**; set `maven.compiler.release=17` and explicit plugin config.

**Exercise 4 — WAR:** Why is `SpringBootServletInitializer` needed for traditional WAR deployment? Because an external servlet container needs an entry point to bootstrap the Spring application context.

**Exercise 5 — Tomcat:** With Boot 3.5, which scope should `spring-boot-starter-tomcat` have when deploying a WAR to external Tomcat? **`provided`**; a Boot executable WAR can still place `provided` jars in `WEB-INF/lib-provided`.

**Exercise 6 — build:** After `mvn clean package` builds `target/boot-no-parent-lab-1.0.0.war`, `java -jar` reports a missing launcher. What should you inspect? **The `spring-boot:repackage` execution and the actual archive**.

**Exercise 7 — test:** `HelloControllerTest` uses JUnit Jupiter yet the build prints "Tests run: 0". What should you check? **Surefire version/provider, test naming, skip flags, and reports**.

**Exercise 8 — runtime:** `application.properties` contains `server.port=${PORT:8080}`. If Maven filtering is enabled incorrectly, what is the risk? Maven might alter the runtime token; disable filtering or use `@`-only delimiters.

**Exercise 9 — BOM override:** Does merely setting project property `<slf4j.version>...` guarantee overriding the version in the imported BOM? **No**; an explicit `dependencyManagement` override is required when genuinely needed.

**Exercise 10 — switching to JAR:** What changes are needed when no external container is used? Change `packaging` to `jar`, remove direct Tomcat `provided`, use JAR plugin/lifecycle, keep Boot `repackage`; `SpringBootServletInitializer` is no longer mandatory.

**Exercise 11 — verify:** Why does `mvn clean verify` provide stronger evidence than `mvn spring-boot:run` alone? Because it runs compile/tests/package/repackage; the `run` goal mainly starts the dev app and does not validate the release artifact.

**Exercise 12 — build policy:** A corporate parent already binds `repackage`, and a module adds an execution with a different ID for the same goal. What is the risk? **Double execution**, causing the archive to be repackaged twice or behave unexpectedly; inspect the effective POM/lifecycle log.

## 17. Checklist for Real-World Projects

- [ ] Decided intentionally not to use `spring-boot-starter-parent` due to clear requirements.
- [ ] Properly imported `spring-boot-dependencies` BOM with `type=pom`, `scope=import`.
- [ ] Used the same Spring Boot version for both the BOM and Boot Maven Plugin.
- [ ] Managed versions of Compiler, Surefire, WAR/JAR, and required plugins.
- [ ] Configured Java release, UTF-8, and `-parameters` per framework requirements.
- [ ] Declared the `repackage` execution for executable projects, not just the plugin name.
- [ ] Verified no duplicate `repackage` execution comes from a corporate parent.
- [ ] Specified `mainClass` if the project has multiple entry points.
- [ ] When using WAR, declared `packaging=war` and an appropriate WAR Plugin version.
- [ ] When deploying WAR to external Tomcat, implemented `SpringBootServletInitializer`.
- [ ] Set Tomcat starter scope to `provided` and selected a servlet container compatible with Jakarta API.
- [ ] Confirmed Spring runtime placeholders are not mistakenly substituted by Maven filtering.
- [ ] Ran `mvn clean verify`, inspecting test counts and reports.
- [ ] Ran `jar tf` and inspected `WEB-INF`/`BOOT-INF` as appropriate.
- [ ] Ran `java -jar` and tested a real endpoint in an appropriate environment.
- [ ] If deploying the WAR externally, tested on the production servlet container/runtime version.
- [ ] Checked Maven effective POM when inheriting a corporate parent and upgrading Spring Boot.
- [ ] CI identifies the exact executable artifact, avoiding deploying `.original`/thin archives by mistake.
- [ ] Have a plan to upgrade Spring Boot to a supported line, especially when 3.5.x reaches end of OSS support.

**Conclusion:** Not inheriting the Spring Boot parent does not take away your ability to build Spring Boot applications. You simply separate responsibilities clearly: **Spring Boot BOM** manages **dependency versions**, **Maven plugin configuration** manages **compile/test/package/repackage**, and **WAR deployment configuration** manages **servlet runtime**. For executable JAR/WARs, the easiest step to miss is **pinning the Spring Boot Maven Plugin and binding `repackage` yourself**, then checking the real artifact via `java -jar` and HTTP tests. For externally deployed WARs, pay attention to `SpringBootServletInitializer`, Tomcat `provided`, and Jakarta Servlet compatibility — things a BOM cannot do for you.

### Official Documentation and Reference Sources

- [Spring Boot 3.5 — Using the Maven Plugin, including without the Parent POM](https://docs.spring.io/spring-boot/3.5/maven-plugin/using.html)
- [Spring Boot 3.5 — Packaging Executable Archives](https://docs.spring.io/spring-boot/3.5/maven-plugin/packaging.html)
- [Spring Boot 3.5 — Traditional Deployment / Create a Deployable War File](https://docs.spring.io/spring-boot/3.5/how-to/deployment/traditional-deployment.html)
- [Spring Boot 3.5 — System Requirements](https://docs.spring.io/spring-boot/3.5/system-requirements.html)
- [Spring Boot Maven Plugin — Maven Goals](https://docs.spring.io/spring-boot/3.5/maven-plugin/goals.html)
- [Apache Maven WAR Plugin 3.4.0 — war:war goal](https://maven.apache.org/components/plugins-archives/maven-war-plugin-3.4.0/war-mojo.html)
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html)
- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Spring Boot 3.5.16 — Release announcement](https://spring.io/blog/2026/06/25/spring-boot-3-5-16-available-now/)

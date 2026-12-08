# Boundaries Between Packaging, Running the Application, and Building a Container Image

## 1. One Spring Boot Project, Three Completely Distinct Operations

A Spring Boot project can build a `.jar` or `.war` file, run an HTTP server on a developer's machine, and also be packaged into a container image. Those are **three distinct artifact/execution states**, and none automatically implies the others:

1. **Package**: creates an **artifact on disk** such as `target/app.jar` or `target/app.war`. With Boot, the `repackage` goal can make that archive runnable via `java -jar`. Even so, **a JAR/WAR file is not a running process**.
2. **Run**: starts a Java process or launches the application inside a servlet container. For example, `mvn spring-boot:run`, `java -jar target/app.jar`. If it is a web app, the process can bind an HTTP port and serve responses.
3. **Build image**: uses Cloud Native Buildpacks or a Dockerfile to produce an **OCI/Docker-compatible image**. An image holds filesystem layers, metadata, and process startup config; **having an image in the Docker daemon does not mean the application is running**.

Beyond those three sit **running a container** (`docker run`), **pushing an image to a registry** (`docker push` or plugin publish), **deploying to Kubernetes/platform**, and **verifying health/rollout**. Each step requires separate environments and permissions.

```text
Java sources + POM + resources
            |
            | mvn compile/test/package
            v
   Maven artifact .jar/.war
            |
            +---------------------------+
            |                           |
            | java -jar                 | build-image or docker build
            v                           v
    Running JVM application       OCI image created
    HTTP port (if web)                  |
                                        | docker run / container runtime
                                        v
                                  Running container
                                        |
                                  Registry publish and
                                  platform deploy are
                                  subsequent steps
```

**Do not conflate:**

- `mvn package` reporting `BUILD SUCCESS` **does not** prove a server is listening.
- `spring-boot:run` working **does not** prove the released JAR has the right manifest/nested dependencies.
- `spring-boot:build-image` succeeding **does not** prove the image was pushed or deployed.
- `docker run` starting a container **does not** mean readiness is healthy or endpoints return right responses.
- Standard `mvn deploy` **uploads Maven artifacts to a Maven repository**, which is not equivalent to `docker push` or deploying the application.

## 2. Comparison Table of Maven and Docker Operations

| Operation | Direct Output | Long-Running Application Process? | New OCI Image? |
| --- | --- | --- | --- |
| `mvn compile` | `target/classes` | No | No |
| `mvn test` | Test compilation/results/reports | Not by default; tests may start temporary servers | No |
| `mvn package` | `target/*.jar` or `*.war` | No | No, unless an image goal is bound |
| `mvn verify` | Artifact plus verification goals | Not by default | No, unless configured additionally |
| `mvn spring-boot:run` | Spring Boot process using classes/runtime deps | **Yes** | No |
| `java -jar target/app.jar` | JVM process from packaged archive | **Yes** if app runs continuously | No |
| `mvn spring-boot:build-image` | OCI image built by builder | Leaves no running app container | **Yes** |
| `docker build -t name:tag .` | Docker image from Dockerfile/context | No | **Yes** |
| `docker image inspect name:tag` | Image metadata | No | No |
| `docker run -p ... name:tag` | Container instance with process | **Yes** if app starts properly | No |
| `docker push registry/...` | Image published to registry | No | Builds no image |
| `mvn deploy` | Maven JAR/WAR/POM in repository | No | No |

If a POM **intentionally binds** `spring-boot:build-image-no-fork` to the `package` phase, then `mvn package` creates an image. That is a **project configuration decision**, not default Maven `package` behavior.

### One Command Can Execute Multiple Phases

`mvn clean package` runs the `clean` lifecycle followed by the default lifecycle up to `package`; during this, Maven compiles main and test sources, runs Surefire tests, and then builds the archive.

`mvn clean verify` goes past `package` and can execute Failsafe integration tests if bound by the project. Thus, you should not say "`package` does not run tests": what is true is that **`package` does not leave a production server running after the command exits**.

## 3. Roles of `packaging=jar` and `packaging=war`

When a POM specifies:

```xml
<packaging>jar</packaging>
```

Maven uses lifecycle bindings to build a JAR. With:

```xml
<packaging>war</packaging>
```

Maven uses WAR packaging and the Maven WAR Plugin, producing a web archive following servlet conventions.

Key differences:

- **JAR** in Spring Boot is usually an executable JAR with an **embedded servlet server** (Tomcat by default with `spring-boot-starter-web`).
- **WAR** can be used for **traditional deployment** to an **external servlet container**, or repackaged by Spring Boot into an **executable WAR** capable of `java -jar` when configured properly.
- `packaging=war` does not mean Dockerized Tomcat is being used.
- `packaging=jar` does not mean you already have a runnable JAR: the regular Maven JAR Plugin does not add the Spring Boot launcher and dependencies on its own.
- `packaging=pom` is usually for parent/aggregator POMs and does not directly package a web app into a JAR/WAR.

Packaging affects **how the artifact is built**, not automatically the runtime process or deployment environment.

## 4. `spring-boot:repackage` Builds an Executable Archive, Not a Running App

The Spring Boot Maven Plugin provides the `repackage` goal. It takes the JAR/WAR Maven built and transforms it into an archive with the launcher and nested dependencies suitable for `java -jar`.

A Spring Boot 3.5 executable JAR typically has the layout:

```text
app.jar
├── META-INF/MANIFEST.MF
├── org/springframework/boot/loader/...
└── BOOT-INF/
    ├── classes/             # application classes/resources
    ├── lib/                 # nested dependency JARs
    └── layers.idx           # layers metadata when enabled
```

Typical manifest:

```text
Main-Class: org.springframework.boot.loader.launch.JarLauncher
Start-Class: dev.lesson.boundary.BoundaryApplication
```

Here `Main-Class` points to the **Spring Boot loader**, while `Start-Class` points to the main class you wrote. The loader resolves the classpath with **nested JARs** inside `BOOT-INF/lib`. Do not mistakenly think `Main-Class` of an executable Boot archive must be the `@SpringBootApplication` Java class.

### When Is `repackage` Bound to `package`?

If the project uses `spring-boot-starter-parent` and declares `spring-boot-maven-plugin` in `build/plugins`, the parent already configures the `repackage` execution by default. Therefore:

```bash
mvn clean package
```

usually suffices to create an executable JAR/WAR.

If the project **does not** use `starter-parent` (e.g., only importing the BOM via `dependencyManagement`), you must declare its version and execution explicitly:

```xml
<plugin>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-maven-plugin</artifactId>
    <version>3.5.16</version>
    <executions>
        <execution>
            <goals>
                <goal>repackage</goal>
            </goals>
        </execution>
    </executions>
</plugin>
```

This is a **plugin fragment**, placed under `build/plugins` in a valid POM. Do not add duplicate executions when a parent already provides the binding.

From the CLI, `spring-boot:repackage` operates on the existing JAR/WAR from the `package` phase. In projects without a bound goal, you typically need:

```bash
mvn package spring-boot:repackage
```

However, **in a `starter-parent` project where the goal is already bound**, do not call it again explicitly because that risks running `repackage` twice.

## 5. `spring-boot:run` vs. `java -jar`

### Running from the Project

```bash
mvn spring-boot:run
```

The `run` goal uses output classes and project runtime dependencies to run the app, convenient for dev loops. In Spring Boot Maven Plugin 3.5.x, the application runs in a **forked process**. This command normally holds the terminal until stopped.

You do not need a repackaged JAR to call `spring-boot:run`. Because it runs from the project classpath, an app may work here yet fail when packaged into a JAR due to missing resources, manifest, or packaging configuration.

### Running from the Packaged Artifact

```bash
java -jar target/lifecycle-boundary-demo-1.0.0.jar
```

This command runs **the actual archive to be shipped**: manifest/launcher, classes, nested libs, and resources. It is a vital smoke test before putting the artifact into an image.

Both commands can start an HTTP server, yet:

| Characteristic | `spring-boot:run` | `java -jar` |
| --- | --- | --- |
| Input | Maven project classes/dependencies | Packaged executable JAR/WAR |
| Needs `package` beforehand? | Not necessarily | **Yes**, needs a valid archive |
| JVM process | Plugin launches per `run` goal | Java launcher launches executable archive |
| Used when | Fast dev/debug | Artifact/release verification, production entry point |
| Creates OCI image? | No | No |
| Binds HTTP port? | Yes if app is a web app and starts cleanly | Same |

If both use port 8080, starting them together causes **port already in use**. Stop the existing process before running the other command, or change `server.port`.

## 6. Hands-On Java 17 Project: Minimal REST Endpoint

This lesson uses **Spring Boot 3.5.16** (from the 3.5.x branch), Maven 3.6.3+, and Java 17+. If your organization pins another branch, adjust parent/plugin versions compatibly; do not mix starter versions across branches arbitrarily.

**Prerequisites:** JDK 17+, Maven, Maven Central/mirror for dependencies. Docker daemon **is not yet required** for local `package`/`run` steps.

### Directory Structure

```text
lifecycle-boundary-demo/
├── pom.xml
└── src/
    ├── main/java/dev/lesson/boundary/
    │   ├── BoundaryApplication.java
    │   └── GreetingController.java
    └── test/java/dev/lesson/boundary/
        └── GreetingControllerTest.java
```

### Complete POM — `pom.xml`

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>3.5.16</version>
        <relativePath/>
    </parent>

    <groupId>dev.lesson</groupId>
    <artifactId>lifecycle-boundary-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <java.version>17</java.version>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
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

Key points:

1. Parent `3.5.16` manages dependencies/plugins and the `repackage` execution in standard config.
2. `packaging=jar` creates a JAR per lifecycle; Boot plugin repackages it into an executable archive.
3. `java.version=17` sets release/compiler configuration via the parent.
4. `spring-boot-starter-web` provides Spring MVC and embedded Tomcat by default.
5. `spring-boot-starter-test` provides JUnit Jupiter and testing tools in `test` scope.
6. No `build-image` execution is declared: `mvn package` will **not** accidentally build an image in this example.
7. The POM contains no Docker/registry credentials; those belong to the image build/deploy environment.

### `src/main/java/dev/lesson/boundary/BoundaryApplication.java`

```java
package dev.lesson.boundary;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class BoundaryApplication {
    public static void main(String[] args) {
        SpringApplication.run(BoundaryApplication.class, args);
    }
}
```

`@SpringBootApplication` enables auto-configuration and component scanning for package `dev.lesson.boundary`. On startup, an embedded web server is started if a web stack and compatible config are present.

### `src/main/java/dev/lesson/boundary/GreetingController.java`

```java
package dev.lesson.boundary;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class GreetingController {
    @GetMapping("/hello")
    public String hello() {
        return "Hello from Maven";
    }
}
```

Spring MVC maps `GET /hello`. The response body is a fixed string independent of database, time, or locale.

### `src/test/java/dev/lesson/boundary/GreetingControllerTest.java`

```java
package dev.lesson.boundary;

import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class GreetingControllerTest {
    @Test
    void greets() {
        assertEquals("Hello from Maven", new GreetingController().hello());
    }
}
```

This is a **unit test invoking the method directly**, not an HTTP test against a live server. It shows `test` phase execution without starting a long-lived server.

### Initial Build

From the project root:

```bash
mvn -version
mvn -B -ntp clean package
```

If dependencies resolve and unit tests pass, key outputs are typically:

```text
target/lifecycle-boundary-demo-1.0.0.jar
target/lifecycle-boundary-demo-1.0.0.jar.original
target/surefire-reports/
```

`.jar.original` is the pre-repackage archive left by the Boot plugin when replacing the primary JAR. **Run the main `.jar`**, not `.jar.original`.

Right after `package`: **the artifact exists; the server has not started; no OCI image has been created**.

### Inspecting the Executable JAR

```bash
jar tf target/lifecycle-boundary-demo-1.0.0.jar
```

Look for entries/prefixes:

```text
META-INF/MANIFEST.MF
BOOT-INF/classes/dev/lesson/boundary/BoundaryApplication.class
BOOT-INF/classes/dev/lesson/boundary/GreetingController.class
BOOT-INF/lib/
org/springframework/boot/loader/
```

With Bash and `unzip` available:

```bash
unzip -p target/lifecycle-boundary-demo-1.0.0.jar META-INF/MANIFEST.MF
```

Look for:

```text
Main-Class: org.springframework.boot.loader.launch.JarLauncher
Start-Class: dev.lesson.boundary.BoundaryApplication
```

These are only attributes to verify; the real manifest contains additional metadata and may fold long lines.

### Testing HTTP via `spring-boot:run`

Terminal A:

```bash
mvn spring-boot:run
```

Once the log reports successful startup, terminal B:

```bash
curl -fsS http://localhost:8080/hello
```

**Exact HTTP body content:**

```text
Hello from Maven
```

`curl` may not print a trailing newline, so the block shows the body rather than every byte of stdout or HTTP headers. Use `curl -i` to see status and headers.

Use Ctrl+C to stop the app in terminal A before running other commands.

### Testing HTTP via the Packaged JAR

Terminal A:

```bash
java -jar target/lifecycle-boundary-demo-1.0.0.jar
```

Terminal B:

```bash
curl -fsS http://localhost:8080/hello
```

Body remains:

```text
Hello from Maven
```

This is the **package -> run artifact -> HTTP response** smoke test. It gives far higher confidence than checking `BUILD SUCCESS` alone, yet still does not prove an OCI image works.

### Changing Port When Needed

```bash
java -jar target/lifecycle-boundary-demo-1.0.0.jar --server.port=8081
```

Then call:

```bash
curl -fsS http://localhost:8081/hello
```

Stop the previous instance or use another port if a conflict occurs. Changing the runtime port **does not build a new JAR**.

## 7. Building an OCI Image with Cloud Native Buildpacks

The Spring Boot Maven Plugin provides `spring-boot:build-image`, integrating **Cloud Native Buildpacks (CNB)**. Buildpacks use a builder image and run image to create an OCI-compatible container image from an executable JAR/WAR without writing a custom Dockerfile.

### Prerequisites

- Accessible Docker daemon via compatible context/socket/endpoint with sufficient permissions.
- Network/registry access to pull builder/run images if not cached yet.
- Builder supporting the required Java release/architecture.
- Enough RAM/disk for buildpacks.
- Maven able to resolve project/plugin dependencies.
- Application configured with a valid entry point; `build-image` can prepare the executable archive when needed.

Check Docker environment (if CLI is available):

```bash
docker version
docker info
```

**The Docker CLI is not strictly an internal prerequisite of the plugin** if it connects directly to the Docker daemon via valid settings, though the CLI is very helpful for inspecting/running the built image.

### Image Build Command

From project root:

```bash
mvn -B -ntp spring-boot:build-image -Dspring-boot.build-image.imageName=demo/lifecycle-boundary-demo:1.0.0
```

In the default configuration:

1. The `build-image` goal **forks the Maven `package` lifecycle** to ensure the packaged archive is available.
2. The plugin invokes Cloud Native Buildpacks to build an image from the executable Spring Boot archive.
3. Buildpacks create layers, Java runtime, and launch metadata per the builder used.
4. The image is stored in the connected Docker daemon's image store with tag `demo/lifecycle-boundary-demo:1.0.0`.
5. `publish=false` by default: **does not automatically push to a registry**.
6. No application container stays running to serve requests after image build completes (though the builder may create temporary containers during build).

Note: even if a job previously ran `mvn clean verify`, `build-image` may still re-run package phases due to forking; do not expect it to simply copy the JAR while skipping the Maven lifecycle.

**The `demo/...` name is only for local images.** Do not push to namespaces/registries you are not authorized to use.

### Inspecting an Unstarted Image

```bash
docker image inspect demo/lifecycle-boundary-demo:1.0.0
```

`inspect` only reads image metadata. An image existing in the Docker daemon **does not mean** the image has been published or the application is listening on port 8080.

### Running an Actual Container

When host port 8080 is free:

```bash
docker run --rm -p 8080:8080 demo/lifecycle-boundary-demo:1.0.0
```

In another terminal:

```bash
curl -fsS http://localhost:8080/hello
```

Expected HTTP body:

```text
Hello from Maven
```

**`-p 8080:8080`** maps the host port on the left to the container port on the right. `--rm` removes the container on exit; it does not delete the image. If host port 8080 is busy:

```bash
docker run --rm -p 18080:8080 demo/lifecycle-boundary-demo:1.0.0
```

and call `http://localhost:18080/hello`. This changes only the host port, leaving `server.port` inside the app untouched.

### Why Are Buildpacks Useful?

- Can select a matching Java runtime based on builder capabilities and metadata.
- Can split cached layers using dependencies/app classes and the Spring Boot layers index.
- Generates an appropriate launch command/entrypoint for the app.
- Common CNB images default to a non-root user per policy.
- Produces Docker-compatible images without writing a Dockerfile.
- Offers options for builder/run image, image name, network, env, platform, tags, and publishing.

However, **do not treat a default `latest` builder as strictly reproducible**. In production CI, pin builder/run image versions or digests where possible, update base images in a controlled manner, and verify OS/CPU arch/JRE compatibility.

## 8. `build-image` and `build-image-no-fork` Are Not Interchangeable Arbitrarily

| Goal | Primary Purpose | Lifecycle |
| --- | --- | --- |
| `spring-boot:build-image` | Invoked directly from CLI to build OCI image | **Forks `package`** to guarantee archive exists |
| `spring-boot:build-image-no-fork` | Bound as execution in POM `package` phase | **Does not fork** an extra `package` lifecycle |

Example **only if you intentionally want `mvn package` to also build the image**:

```xml
<plugin>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-maven-plugin</artifactId>
    <executions>
        <execution>
            <id>image-when-packaging</id>
            <phase>package</phase>
            <goals>
                <goal>build-image-no-fork</goal>
            </goals>
        </execution>
    </executions>
</plugin>
```

This is an **illustrative fragment**; do not add it to the demo POM in Section 6. If using `starter-parent`, `repackage` retains its own execution. Binding image creation to `package` makes every `package` run on laptops/CI **require Docker daemon, builder image, and disk**, which can cause plain Java tasks to fail unexpectedly. For most projects, **keep `package` and image building as separate CI steps**.

Do not pick `build-image-no-fork` just to "be faster" when calling directly from CLI without an existing executable archive; it is designed for when the `package` lifecycle is already running.

## 9. Building an Image with a Dockerfile Instead of Buildpacks

Another workflow uses `mvn package` to create the JAR, then `docker build` to copy the JAR into a runtime image.

Create a `Dockerfile` at the project root:

```dockerfile
FROM eclipse-temurin:17-jre

WORKDIR /app
COPY target/lifecycle-boundary-demo-1.0.0.jar /app/app.jar

EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

Meaning:

- `FROM` selects a Java 17 runtime base image (illustrative tag, not digest-pinned).
- `COPY` transfers the **already-built JAR file** into an image filesystem layer.
- `EXPOSE 8080` is only advisory port metadata; **it does not publish the port on the host**.
- `ENTRYPOINT` defines the command executed when **the container starts**, not during `docker build`.

Run in the right order:

```bash
mvn -B -ntp clean package
docker build -t demo/lifecycle-boundary-demo:dockerfile .
```

`docker build` **does not run Maven** with this single-stage Dockerfile; if `target/...jar` does not exist yet or lies outside the build context, `COPY` will fail. Multi-stage Dockerfiles with a Maven/JDK build stage are a separate pattern not used in this example.

Run:

```bash
docker run --rm -p 8080:8080 demo/lifecycle-boundary-demo:dockerfile
```

Call `curl -fsS http://localhost:8080/hello` from another terminal; expected body is `Hello from Maven`.

**Comparison with buildpacks:** A simple Dockerfile copies the entire JAR into one layer, whereas Spring Boot buildpacks typically leverage layer metadata to cache dependencies more effectively. A Dockerfile also requires the team to manage JRE versions, runtime users, OS packages, image size, and security policies themselves. Both paths create an **image**; neither automatically means the image is **running/deployed**.

## 10. Traditional WAR: Packaging an Artifact for an External Servlet Container

In the WAR and Spring Boot topic group, distinguish:

- **Executable JAR** using embedded Tomcat on `java -jar`.
- **Traditional WAR** deployed and managed by an external servlet container such as Tomcat.
- **Executable WAR** repackaged by Spring Boot, supporting both `java -jar` and traditional deployment when configured properly.

Switching to `<packaging>war</packaging>` **is not** a request to build a Docker image. WAR is strictly an artifact type.

### What Does a WAR POM Need?

Starting from the example POM in Section 6, replace:

```xml
<packaging>jar</packaging>
```

with:

```xml
<packaging>war</packaging>
```

and add this dependency to `<dependencies>`:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-tomcat</artifactId>
    <scope>provided</scope>
</dependency>
```

`starter-web` pulls in Tomcat by default; declaring `starter-tomcat` directly as `provided` lets the WAR project treat the embedded container as **environment-supplied** when deploying to an external Tomcat.

### WAR Main Class Needs `SpringBootServletInitializer`

Replace `BoundaryApplication.java` contents with:

```java
package dev.lesson.boundary;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.builder.SpringApplicationBuilder;
import org.springframework.boot.web.servlet.support.SpringBootServletInitializer;

@SpringBootApplication
public class BoundaryApplication extends SpringBootServletInitializer {

    @Override
    protected SpringApplicationBuilder configure(SpringApplicationBuilder builder) {
        return builder.sources(BoundaryApplication.class);
    }

    public static void main(String[] args) {
        SpringApplication.run(BoundaryApplication.class, args);
    }
}
```

`configure(...)` allows an **external servlet container** to initialize the Boot app context. `main(...)` continues supporting running the executable WAR via the Java launcher.

Keep `GreetingController.java` and the unit test unchanged since package/component scanning remains the same.

### Packaging the WAR

```bash
mvn -B -ntp clean package
```

Expected artifact:

```text
target/lifecycle-boundary-demo-1.0.0.war
```

Inspect contents:

```bash
jar tf target/lifecycle-boundary-demo-1.0.0.war
```

Paths to look for:

```text
WEB-INF/classes/dev/lesson/boundary/BoundaryApplication.class
WEB-INF/classes/dev/lesson/boundary/GreetingController.class
WEB-INF/lib/
WEB-INF/lib-provided/
```

With a Spring Boot **executable WAR**, `provided`-scoped Tomcat libraries can reside in `WEB-INF/lib-provided` for the Boot launcher when running `java -jar`. External servlet containers do not treat that as standard webapp `WEB-INF/lib`. This prevents embedded/container dependency collisions.

### Ways to Run the WAR

**Repackaged executable WAR:**

```bash
java -jar target/lifecycle-boundary-demo-1.0.0.war
```

**Traditional WAR deployment:** use the tooling/`webapps` directory of a compatible external Tomcat and request the right context path. For instance, deployed as `app.war`, the URL is typically `http://host:8080/app/hello`; context path depends on server config.

Spring Boot 3.5.x uses the **Jakarta Servlet** ecosystem. Tomcat 10.1 is a compatible choice per documentation, but **do not assume a Boot 3.5 WAR deploys on Tomcat 9**, which uses the legacy `javax.servlet` namespace. With Spring WebFlux defaulting to Reactor Netty, **traditional WAR deployment is not supported** like the Spring MVC servlet model.

**Important:** if the file is only a traditional WAR built by the WAR Plugin **without Boot repackage/launcher**, `java -jar app.war` will not work by default. Never claim every WAR "can be run with `java -jar`".

## 11. Image from Executable WAR vs. Image Containing External Tomcat

Running `spring-boot:build-image` on an **executable Spring Boot WAR** makes buildpacks produce an OCI image running the Boot launcher/embedded runtime from the archive.

A completely different approach is an **image containing external Tomcat** with a traditional WAR copied into `webapps`. Architectural illustration (verify actual tags and server/JDK compatibility):

```dockerfile
FROM tomcat:10.1-jdk17-temurin
COPY target/lifecycle-boundary-demo-1.0.0.war /usr/local/tomcat/webapps/app.war
```

In this approach, the main container process is **external Tomcat**, the URL uses context path `/app`, and the application must have `SpringBootServletInitializer`. This **is not equivalent** to a Cloud Native Buildpacks image of an executable WAR.

Decide **who owns the servlet container** before picking a strategy. Do not mix embedded Tomcat and external Tomcat accidentally into two runtimes competing over the web app.

## 12. `spring-boot:start` and `stop` for Integration Tests

The Spring Boot Maven Plugin also offers:

- `spring-boot:run`: runs the app interactively for developers, usually blocking.
- `spring-boot:start`: starts the app so Maven can proceed to subsequent goals, typically in integration test workflows.
- `spring-boot:stop`: stops an app started by `start` via a compatible mechanism.
- `spring-boot:test-run`: uses the test runtime classpath for an app variant when needed.

Integration test **design diagram**:

```text
pre-integration-test: spring-boot:start
integration-test:     failsafe:integration-test
post-integration-test:spring-boot:stop
verify:               failsafe:verify
```

This is a **diagram**, not a standalone runnable POM config. Applying it requires binding executions to the proper phases, designing readiness checks, and ensuring teardown even when tests fail. Because Failsafe uses `verify` to evaluate results after cleanup, **`mvn integration-test` alone is not a complete quality gate**.

Starting the app for tests is still not equivalent to building an image or deploying to production.

## 13. Docker Image, Registry, and Platform Deployment Are Three Separate States

A pipeline may include:

```text
Source commit
   |
mvn clean verify        -> tests + artifact
   |
build image             -> local OCI image
   |
scan/smoke-test image   -> verify container runtime
   |
push image              -> registry stores image/tag/digest
   |
deploy release          -> platform creates/updates workload
   |
health/readiness        -> service is live
```

Running `mvn verify` already includes `package`, so the pipeline does not necessarily need to run `mvn package` a second time. Calling `spring-boot:build-image` directly may fork the `package` lifecycle again; account for that when optimizing CI.

### Pushing an Image Requires a Real Registry and Permissions

Syntax example with a **placeholder** domain:

```bash
docker tag demo/lifecycle-boundary-demo:1.0.0 registry.example.com/team/lifecycle-boundary-demo:1.0.0
docker push registry.example.com/team/lifecycle-boundary-demo:1.0.0
```

`registry.example.com` is not a live registry to run verbatim. You need a real URL, push permissions, and credentials from a secret store. Never commit tokens into the POM or log command arguments containing passwords.

The Spring Boot plugin has a `publish` option, **defaulting to false**. If enabled, proper image name/credentials and post-push registry metadata verification are required.

### Pushing Is Not Yet Deploying

An image sitting in a registry **does not yet** mean a new workload is running on Kubernetes, ECS, or another cloud runtime. Deployment needs manifests/Helm/platform configuration and permissions, usually specifying image digest, service, resource requests/limits, secrets, probes, and rollout logic.

### `mvn deploy` Is Not `docker push`

The Maven Deploy Plugin normally uploads `.jar`/`.war`/POM to a Maven repository based on `distributionManagement` and Maven settings credentials. `docker push` uploads an **OCI image** to a **container registry**. Both may be needed in a release, yet they do not replace each other.

## 14. Layers and Image Caching

A Spring Boot executable archive can contain `BOOT-INF/layers.idx`, splitting contents into logical layers such as:

- `dependencies`
- `spring-boot-loader`
- `snapshot-dependencies`
- `application`

Buildpacks can use this information to avoid rebuilding/re-copying all dependencies every time application source changes. Meanwhile, the sample Dockerfile simply `COPY`s the whole JAR into a single image layer; whenever the JAR changes, that entire layer changes.

**`layers.idx` inside the JAR is not proof that an image exists.** It is only packaging metadata supporting image workflows.

A plugin fragment controlling metadata:

```xml
<configuration>
    <layers>
        <enabled>true</enabled>
    </layers>
</configuration>
```

Place under the Spring Boot Maven Plugin if needed; it is not a standalone POM. This setting does not start a server, create an image, or push to a registry. In strict CI, pin builder/run image versions/digests and test layer caching in the real environment.

## 15. CI: Controlling Inputs Between Maven and Docker

When using a Dockerfile:

```dockerfile
COPY target/lifecycle-boundary-demo-1.0.0.jar /app/app.jar
```

Docker only sees the specified **build context** (e.g., `.`), after filtering `.dockerignore`. Thus `COPY` fails if:

- Maven has not created the JAR yet.
- CI runs `docker build` from a directory other than the project root.
- The artifact filename differs due to `artifactId`, `version`, `finalName`, or classifier.
- `.dockerignore` accidentally excludes `target`/JAR.
- Maven built on another worker and CI did not pass the artifact to the image job.
- A multi-module build placed the JAR under `module-name/target`, while the Dockerfile looks in root `target`.

Do not assume the source directory and Docker context are the same concept. With a multi-stage Dockerfile, Maven compilation can occur inside an image build stage, which is a **different workflow** from a Dockerfile copying a pre-built JAR.

Also, do not copy `.git`, the local Maven repository, test reports, or secrets into the runtime image unnecessarily.

## 16. Security, Reproducibility, and Java Runtime

### Java Bytecode Does Not Automatically Determine the Java Runtime in the Image

`<java.version>17</java.version>` in the parent POM instructs the compiler to target Java 17; it **does not guarantee** an arbitrary Dockerfile or builder contains a Java 17 runtime. In the sample Dockerfile, `eclipse-temurin:17-jre` specifies the runtime explicitly. With buildpacks, inspect the JRE selected by the builder and platform compatibility.

If code is compiled for Java 21 while the runtime image only has Java 17, `UnsupportedClassVersionError` can occur. Test the final container runtime, not just `mvn -version` on a laptop.

### Do Not Embed Secrets in Image Layers

Never leave database passwords, registry tokens, or `application-prod.properties` containing passwords in source/JARs, Dockerfile `ENV` instructions, or build arguments. Secrets baked into a layer can remain extractable even if a subsequent Dockerfile step deletes the file. Inject secrets at run/deploy time using secure mechanisms.

### Reduce Runtime Privileges

Cloud Native Buildpacks generally favor running images as a non-root user per policy. An arbitrary Dockerfile **does not guarantee non-root execution automatically**. In production, configure a non-root user, tighten file permissions, restrict filesystem write access/capabilities, and set resource limits and health probes.

### Pin and Audit Dependencies/Base Images

- Pin the Spring Boot version and verify JDK/Maven compatibility.
- Use Maven Wrapper when the team needs an identical Maven distribution.
- Pin container base image/builder digests when strong reproducibility is required.
- Scan Maven dependencies and JRE/OS packages, and generate/retain SBOMs.
- Deploy by image digest rather than mutable tags alone.
- Do not use relocation, shading, or image packaging to hide CVEs.
- Verify artifacts were built from the intended source/commit rather than stale cache producing the wrong version.

Maven cache, buildpacks cache, and Docker layer cache are **three separate mechanisms** that must be tracked individually.

## 17. Practical Workflow to Verify Each Boundary

### Step 1 — Verify POM and Plugin Bindings

```bash
mvn help:effective-pom
mvn help:active-profiles
```

Check packaging, `spring-boot-maven-plugin`, and the `repackage` execution. Do not look solely at a BOM import and assume an executable archive is configured.

### Step 2 — Build and Test

```bash
mvn -B -ntp clean verify
```

Inspect JUnit test reports and artifact `target/lifecycle-boundary-demo-1.0.0.jar`. `verify` already passes through `package`.

### Step 3 — Inspect Artifact and Run Locally

```bash
jar tf target/lifecycle-boundary-demo-1.0.0.jar
java -jar target/lifecycle-boundary-demo-1.0.0.jar
```

From a second terminal:

```bash
curl -fsS http://localhost:8080/hello
```

Expected body `Hello from Maven`. Stop the process before the container step so host ports do not collide.

### Step 4 — Build Image and Inspect

```bash
mvn -B -ntp spring-boot:build-image -Dspring-boot.build-image.imageName=demo/lifecycle-boundary-demo:1.0.0
docker image inspect demo/lifecycle-boundary-demo:1.0.0
```

If the Docker daemon errors out, fix the engine/context/permissions instead of editing the Spring controller.

### Step 5 — Run Container and Smoke Test

```bash
docker run --rm -p 8080:8080 demo/lifecycle-boundary-demo:1.0.0
```

Second terminal:

```bash
curl -fsS http://localhost:8080/hello
```

Expected body `Hello from Maven`.

### Step 6 — Publish/Deploy with Dedicated Workflows and Permissions

Verify registry, image tag/digest, vulnerability scanning, environment manifests, config/secrets, and readiness. Do not push/deploy when tasked only with local packaging/running/image building.

**Report status by layer:** artifact built, tests passed, app smoke-tested, image built, container smoke-tested, image published, deployed. Never collapse all of these into a single `BUILD SUCCESS` line.

## 18. Boundary-Aligned Troubleshooting Table

| Symptom | Likely Cause | What to Check |
| --- | --- | --- |
| `mvn package` succeeds, `curl localhost:8080` fails | App not started yet | Run `spring-boot:run` or `java -jar` |
| `java -jar` reports `no main manifest attribute` | Missing/unbound `repackage` or picked `.original` JAR | Inspect manifest, `starter-parent`, effective POM |
| `spring-boot:run` works yet JAR fails | Dev classpath differs from packaged artifact | Inspect `BOOT-INF/classes`/`BOOT-INF/lib`, manifest |
| `java -jar` reports class not found | Missing dependency, wrong start class | Inspect archive/nested JAR layout |
| Port 8080 in use | Two apps or containers sharing host port | Stop old process or change host/server port |
| WAR on Tomcat 9 fails | Jakarta Servlet vs. `javax.servlet` incompatibility | Use external container compatible with Boot 3.5 |
| WAR `java -jar` does not run | Traditional WAR without Boot repackage | Inspect `WarLauncher`, manifest, `WEB-INF/lib-provided` |
| `build-image` reports Docker daemon unavailable | Engine/socket/context/permissions issue | `docker info`, Docker context, CI endpoint |
| Builder image pull fails | Network/proxy/registry auth | Check builder/run images and permissions |
| `docker image inspect` cannot find image | Wrong tag or different Docker daemon context | Compare `imageName`/context/build log |
| Image builds yet endpoint fails | Container not started or app startup failed | `docker run`, logs, port mapping/readiness |
| `docker run -p 8080:8080` bind fails | Host port occupied | `-p 18080:8080`, call host port 18080 |
| Dockerfile `COPY` not found | JAR unbuilt or outside context | Package first; check path and `.dockerignore` |
| `mvn package` suddenly requires Docker | POM bound `build-image-no-fork` | Check executions; separate image stage |
| Cluster cannot pull image | Not pushed or wrong auth/tag/architecture | Registry digest, `imagePullSecrets`, platform |
| `mvn deploy` succeeds yet workload stays old | Maven repo is not runtime deployment | Publish image then roll out platform |
| `UnsupportedClassVersionError` in container | JRE in image does not support target bytecode | Align compiler release and runtime Java |
| Container exits non-zero | App startup exception or bad entrypoint | Read container logs/exit code |
| HTTP 404 despite running server | Wrong `@GetMapping`/context path | Check route and URL |
| Image runs on laptop yet fails in production | Config, JDK, env, secrets, architecture differ | Smoke-test against real image and runtime |

Debug commands:

```bash
mvn -B -ntp -e clean package
mvn -B -ntp -X clean package
docker version
docker image inspect demo/lifecycle-boundary-demo:1.0.0
```

`-X` can print repository URLs, system properties, local paths, and sensitive config. Redact before sharing debug logs.

## 19. Self-Check Questions

**Q1:** `mvn package` builds a JAR cleanly. Is port 8080 guaranteed to be open?  
**Answer:** No. You must start the application with `spring-boot:run` or `java -jar`.

**Q2:** `spring-boot:run` works. Is that enough proof the released JAR works?  
**Answer:** No. You must smoke-test the packaged executable JAR.

**Q3:** A project inherits `starter-parent` and declares the Spring Boot Plugin. To get an executable JAR on `package`, must you declare an extra `repackage` execution?  
**Answer:** Normally no; the parent already supplies the execution. Do not double-bind it.

**Q4:** Does `spring-boot:build-image` automatically push to Docker Hub?  
**Answer:** No, `publish=false` by default. Separate registry/auth/publish config is needed if desired.

**Q5:** An image exists in the Docker daemon; does that mean a container is running?  
**Answer:** No. An image is the blueprint to run containers; you must invoke `docker run`/runtime and check HTTP.

**Q6:** When binding image creation into Maven `package`, which goal is used?  
**Answer:** `build-image-no-fork`, because CLI `build-image` forks the `package` lifecycle.

**Q7:** What does a WAR deployed to external Tomcat need besides changing `<packaging>war</packaging>`?  
**Answer:** `SpringBootServletInitializer`, embedded Tomcat marked `provided`, compatible container/Jakarta version, and proper deployment configuration.

**Q8:** Does `mvn deploy` deploy a container to Kubernetes?  
**Answer:** Not by default. It uploads Maven artifacts, separate from image registry push and deployment.

**Q9:** What happens if a Dockerfile uses JRE 17 while code targets Java 21?  
**Answer:** `UnsupportedClassVersionError` can occur. Align Java target and runtime image.

**Q10:** Is a Dockerfile required when running `spring-boot:build-image`?  
**Answer:** No. Cloud Native Buildpacks handle image creation from the Boot archive; a Dockerfile is an alternative approach.

## 20. End-of-Lesson Checklist

- [ ] Clearly distinguish **artifact**, **process**, **image**, **container instance**, **registry entry**, and **deployed workload**.
- [ ] Know which phases/test goals `mvn package`/`verify` executed.
- [ ] Confirm `packaging=jar` or `packaging=war` matches requirements.
- [ ] Verify `spring-boot:repackage` binding and manifest/Boot launcher inside the artifact.
- [ ] Avoid running `repackage` twice when `starter-parent` already configures it.
- [ ] Test `java -jar` on the real artifact, not just `spring-boot:run`.
- [ ] Run unit/integration tests and read test reports rather than relying only on a green build.
- [ ] Verify the HTTP endpoint against a live process and the right port.
- [ ] If using traditional WAR, ensure initializer, `provided` Tomcat, and compatible container.
- [ ] If building images, confirm Docker daemon and compatible builder/JRE.
- [ ] Understand `build-image` forks `package` while `build-image-no-fork` fits lifecycle executions.
- [ ] Do not expect `mvn package` to build an image unless the POM configures it.
- [ ] Inspect the image, start the container, and smoke-test again.
- [ ] Understand `EXPOSE` is not equivalent to `-p` port publishing.
- [ ] Image push and platform deployment are distinct steps with credentials/policies.
- [ ] Do not confuse Maven `deploy` with container image deployment.
- [ ] Never bake credentials/secrets into artifact/image layers.
- [ ] Consider non-root user, pinned image digests, and SBOM/security scanning.
- [ ] CI uses the exact final artifact, without mixing stale outputs from caches/workspaces.
- [ ] Report statuses separately for build/test/run/image/publish/deploy.

**Conclusion:** `mvn package` builds a JAR/WAR. `spring-boot:repackage` turns a JAR/WAR into an executable archive when configured. `spring-boot:run` and `java -jar` **run the application**, whereas `spring-boot:build-image` or `docker build` **build an image**. Only `docker run` launches a container; registry publication and deployment are separate steps. For WARs, deploying to an external servlet container differs from running an executable Boot archive. Understanding these boundaries enables sound CI design and prevents reporting "deployed" when only "packaged" has happened.

## Official Reference Documentation

- [Spring Boot 3.5 — System Requirements](https://docs.spring.io/spring-boot/3.5/system-requirements.html)
- [Spring Boot 3.5 — Traditional Deployment](https://docs.spring.io/spring-boot/3.5/how-to/deployment/traditional-deployment.html)
- [Spring Boot Maven Plugin — Packaging Executable Archives](https://docs.spring.io/spring-boot/maven-plugin/packaging.html)
- [Spring Boot Maven Plugin — Running Your Application](https://docs.spring.io/spring-boot/maven-plugin/run.html)
- [Spring Boot Maven Plugin — Packaging OCI Images](https://docs.spring.io/spring-boot/maven-plugin/build-image.html)
- [Spring Boot Maven Plugin — Goals](https://docs.spring.io/spring-boot/maven-plugin/goals.html)
- [Spring Boot 3.5 — Cloud Native Buildpacks](https://docs.spring.io/spring-boot/3.5/reference/packaging/container-images/cloud-native-buildpacks.html)
- [Spring Boot 3.5 — Build and Executable Archives](https://docs.spring.io/spring-boot/3.5/how-to/build.html)
- [Apache Maven — Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Apache Maven — WAR Plugin](https://maven.apache.org/plugins/maven-war-plugin/)
- [OCI Image Specification](https://github.com/opencontainers/image-spec)

*Examples are designed with Spring Boot 3.5.16, Maven 3.6.3+, and Java 17. Docker commands require a compatible Docker daemon/registry; `Hello from Maven` is the HTTP body of the sample app, not Maven stdout.*

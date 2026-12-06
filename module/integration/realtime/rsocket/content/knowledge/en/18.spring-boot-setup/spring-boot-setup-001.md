# Preparing Java 21, Gradle, and spring-boot-starter-rsocket

To get started with an RSocket application using Spring Boot, you need JDK 21, Gradle Wrapper, and the `spring-boot-starter-rsocket` dependency. The JDK provides the Java compiler and runtime; Gradle manages builds, dependencies, and tests; and the Spring Boot starter brings the required Spring Messaging and RSocket components into the application.

In this module, Java 21 is the baseline version for compiling and running the examples. Gradle Wrapper ensures every team member uses the same Gradle version without relying on a globally installed Gradle distribution. Spring Boot manages compatible RSocket library versions through dependency management, so you normally do not need to manually pin individual versions of `rsocket-core`, Netty, or Reactor.

## 1. Preparing JDK 21

Install **JDK 21** from an OpenJDK distribution suited to your operating system, such as Eclipse Temurin, Oracle JDK, or Amazon Corretto. You must install a JDK rather than just a JRE because Gradle has to invoke `javac` to compile source code.

After installation, open a new terminal and verify:

```bash
java -version
javac -version
```

The output should show major version `21`, for example:

```text
openjdk version "21.0.x" ...
javac 21.0.x
```

If either command is not found or displays a different version, check your environment variables:

- `JAVA_HOME` points to the JDK 21 root directory, not the `bin` directory.
- `PATH` includes `%JAVA_HOME%\bin` on Windows or `$JAVA_HOME/bin` on Linux/macOS.
- If multiple JDKs are installed on the machine, check the order of entries in `PATH` and the IDE's Java runtime configuration.

On PowerShell, you can inspect the paths currently in use:

```powershell
$env:JAVA_HOME
Get-Command java
Get-Command javac
```

`java -version` shows the runtime found by the shell. The Gradle daemon and the IDE may use a different JDK, so verify again after creating the wrapper.

## 2. Preparing Gradle and Gradle Wrapper

Gradle is the project's build system. With Java 21, you need Gradle **8.5 or later** if running Gradle itself on JDK 21. You can use Gradle 8.14.3 as the illustrative baseline in this lesson; when a project specifies its own version, follow the version managed by the team.

Prefer **Gradle Wrapper** (`gradlew` on Linux/macOS and `gradlew.bat` on Windows). The wrapper downloads the exact Gradle version declared in the repository, ensuring CI and developer machines have a consistent build environment.

If Gradle is installed globally, generate the wrapper from the project directory:

```bash
gradle wrapper --gradle-version 8.14.3
```

The command creates the wrapper files, typically including:

```text
gradlew
gradlew.bat
gradle/wrapper/gradle-wrapper.jar
gradle/wrapper/gradle-wrapper.properties
```

If you do not have Gradle installed globally, you can generate a Gradle project from Spring Initializr with Java 21 and Gradle Kotlin DSL selected; Initializr will include the wrapper. Once the wrapper exists, use the wrapper for all build commands instead of invoking `gradle` directly.

Check the version and JVM used by the wrapper:

```bash
./gradlew --version
```

On Windows PowerShell:

```powershell
.\gradlew.bat --version
```

In the JVM section of the output, confirm that Gradle is running on JDK 21. If it is not, check `JAVA_HOME`, the Gradle JVM setting in your IDE, and any active Gradle daemons. You can stop old daemons and run the check again:

```bash
./gradlew --stop
./gradlew --version
```

## 3. Creating the Gradle Project Structure

A minimal Spring Boot project can be organized as follows:

```text
rsocket-demo/
├── gradle/
│   └── wrapper/
│       ├── gradle-wrapper.jar
│       └── gradle-wrapper.properties
├── src/
│   ├── main/
│   │   ├── java/com/example/rsocket/
│   │   │   ├── RSocketApplication.java
│   │   │   └── GreetingController.java
│   │   └── resources/
│   │       └── application.yml
│   └── test/java/com/example/rsocket/
├── build.gradle.kts
├── settings.gradle.kts
├── gradlew
└── gradlew.bat
```

Set the project name in `settings.gradle.kts`:

```kotlin
rootProject.name = "rsocket-demo"
```

The project name is used by Gradle to identify the build and typically appears in the artifact name unless configured otherwise.

## 4. Declaring Java 21 and the Spring Boot Plugin

Example `build.gradle.kts` using Kotlin DSL:

```kotlin
plugins {
    java
    id("org.springframework.boot") version "3.5.0"
    id("io.spring.dependency-management") version "1.1.7"
}

group = "com.example"
version = "0.0.1-SNAPSHOT"

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}

repositories {
    mavenCentral()
}

dependencies {
    implementation("org.springframework.boot:spring-boot-starter-rsocket")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("io.projectreactor:reactor-test")
}

tasks.withType<Test> {
    useJUnitPlatform()
}
```

The plugin versions in the snippet are an illustrative baseline compatible with Java 21. For real projects, replace them with the Spring Boot 3.x patch release supported by your organization and keep the Spring Boot plugin and dependency management versions consistent. If the project already uses a version catalog or convention plugin, declare dependencies using the existing mechanism instead of introducing another version management source.

Explanation of the main sections:

- `java`: enables Java compilation, testing, and packaging tasks.
- `org.springframework.boot`: provides tasks such as `bootRun` and `bootJar`.
- `io.spring.dependency-management`: imports the Spring Boot BOM to manage dependency versions.
- `java.toolchain`: instructs Gradle to compile with JDK 21, even if the JVM running Gradle is chosen separately.
- `mavenCentral()`: repository for resolving the plugins and dependencies declared in the build.
- `useJUnitPlatform()`: runs tests using JUnit Jupiter, which is the default test platform of Spring Boot starter test.

If using Gradle Kotlin DSL, the filename must be `build.gradle.kts`. For Groovy DSL, use `build.gradle` with the corresponding dependency syntax; do not mix both syntaxes in the same file.

## 5. Adding spring-boot-starter-rsocket

The core dependency for this lesson is:

```kotlin
implementation("org.springframework.boot:spring-boot-starter-rsocket")
```

This starter brings Spring RSocket infrastructure into the application and lets Spring Boot manage compatible dependencies according to the BOM of the selected Spring Boot version. Key APIs that applications commonly use include:

| Component | Role |
|---|---|
| `RSocketRequester` | Client-side API for making requests and receiving responses reactively |
| `@MessageMapping` | Maps an RSocket route to a server-side handler |
| `RSocketStrategies` | Configures encoders, decoders, and metadata handling |
| RSocket transport | Connects over TCP or WebSocket, depending on configuration |
| Reactor `Mono` / `Flux` | Represents a single result or an asynchronous stream of data |

There is no need to manually declare core dependencies like `rsocket-core`, `rsocket-transport-netty`, or separate Netty versions in basic examples. Manually adding versions can skew the dependency graph tested by Spring Boot. Only add low-level dependencies when there is a clear technical requirement, and verify compatibility with the active BOM.

The two test dependencies serve different roles:

- `spring-boot-starter-test` provides JUnit Jupiter, Spring Test, and application testing utilities.
- `reactor-test` provides `StepVerifier` for asserting `Mono`/`Flux` signals, timing, and reactive streams.

## 6. Configuring Gradle Wrapper

Open `gradle/wrapper/gradle-wrapper.properties` and verify the Gradle distribution URL. For the example baseline:

```properties
distributionBase=GRADLE_USER_HOME
distributionPath=wrapper/dists
distributionUrl=https\://services.gradle.org/distributions/gradle-8.14.3-bin.zip
networkTimeout=10000
validateDistributionUrl=true
zipStoreBase=GRADLE_USER_HOME
zipStorePath=wrapper/dists
```

The wrapper downloads Gradle into the user cache on the first run. Therefore, the first run requires connectivity to the Gradle distribution server or an already populated cache. In CI, cache the appropriate Gradle directories to reduce download times, while still executing via the repository's wrapper.

The wrapper files should be committed with the source code. Do not commit the `.gradle/` or `build/` directories, as those are caches and generated build outputs.

## 7. Creating a Minimal Spring Boot Application

Create `RSocketApplication.java`:

```java
package com.example.rsocket;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class RSocketApplication {

    public static void main(String[] args) {
        SpringApplication.run(RSocketApplication.class, args);
    }
}
```

Add a simple handler in `GreetingController.java`:

```java
package com.example.rsocket;

import org.springframework.messaging.handler.annotation.MessageMapping;
import org.springframework.stereotype.Controller;
import reactor.core.publisher.Mono;

@Controller
public class GreetingController {

    @MessageMapping("greeting")
    public Mono<String> greet(String name) {
        return Mono.just("Xin chào " + name);
    }
}
```

`@MessageMapping("greeting")` declares the route at the RSocket metadata layer. The handler returns a `Mono` to represent a reactive result. This route is independent of the TCP port or WebSocket mapping path.

## 8. Configuring the RSocket Server over TCP

To run a standalone RSocket server over TCP, add `src/main/resources/application.yml`:

```yaml
spring:
  rsocket:
    server:
      transport: tcp
      address: 0.0.0.0
      port: 7000
```

In this configuration:

- `transport: tcp` selects the TCP transport.
- `address: 0.0.0.0` allows the server to listen on IPv4 interfaces.
- `port: 7000` is the TCP port of the RSocket server.

Clients connecting from the same machine can use `localhost:7000`. When running inside a container or from another machine, replace `localhost` with a DNS name or IP reachable from the client environment. Do not use `0.0.0.0` as the target address on the client side.

## 9. Choosing WebSocket for Browser Integration

If the client is a web application running in a browser, WebSocket is usually the appropriate choice. In that case, the RSocket endpoint is attached to Spring Boot's embedded web server:

```yaml
server:
  address: 0.0.0.0
  port: 8080

spring:
  rsocket:
    server:
      transport: websocket
      mapping-path: /rsocket
```

Clients connect to a URL such as `ws://localhost:8080/rsocket` in development. When deploying with TLS, use `wss://` and configure certificates on the web server or reverse proxy. With WebSocket, `server.port` is the HTTP/WebSocket port; `mapping-path` is the handshake path. `spring.rsocket.server.port` is used for the TCP transport, not the HTTP port of the WebSocket endpoint.

Do not confuse these three values:

| Value | Example | Layer |
|---|---|---|
| TCP port | `7000` | TCP transport |
| Web server port | `8080` | HTTP/WebSocket |
| RSocket route | `greeting` | Per-request metadata |

Choose a transport that fits your deployment model. You do not need to enable both TCP and WebSocket on the same server just to use both RSocket interaction styles; transport is how frames are carried, whereas request-response, stream, and channel belong to the RSocket protocol.

## 10. Connecting a Client with RSocketRequester

A Spring client application can create a requester over TCP:

```java
import org.springframework.util.MimeTypeUtils;

RSocketRequester.builder()
    .dataMimeType(MimeTypeUtils.TEXT_PLAIN)
    .tcp("localhost", 7000)
    .flatMap(requester -> requester
        .route("greeting")
        .data("Lan")
        .retrieveMono(String.class));
```

`dataMimeType(MimeTypeUtils.TEXT_PLAIN)` declares that data in this example is encoded as plain text; the server handler receives a corresponding `String`. `tcp(...)` returns a `Mono<RSocketRequester>` because connection establishment is asynchronous. Once a requester is available, the client selects the route, sends the data, and specifies the expected response type. For WebSocket, use the `websocket(URI)` method with a URL matching the server's `mapping-path`.

In long-running applications, manage the requester as a shared resource and handle its lifecycle and connection closure explicitly. Do not open a new TCP connection for every request when multiple requests can multiplex over a single RSocket connection.

## 11. Verifying Dependencies and Building

After declaring the build script, run the following commands from the project root directory:

```bash
./gradlew clean test
./gradlew bootRun
./gradlew bootJar
```

On Windows PowerShell:

```powershell
.\gradlew.bat clean test
.\gradlew.bat bootRun
.\gradlew.bat bootJar
```

Meaning:

- `clean test`: removes previous outputs and runs the tests.
- `bootRun`: runs the Spring Boot application in a development environment.
- `bootJar`: packages an executable JAR containing the required dependencies.

Inspect the dependency graph if you need to confirm that the starter has been resolved:

```bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency rsocket-core --configuration runtimeClasspath
```

If the build succeeds, you can run the JAR in `build/libs/`:

```bash
java -jar build/libs/rsocket-demo-0.0.1-SNAPSHOT.jar
```

The actual filename depends on `rootProject.name`, `version`, and the project's archive configuration.

## 12. Troubleshooting Environment Setup

| Symptom | Common Cause | Resolution |
|---|---|---|
| `JAVA_HOME is not set` | Environment variable not configured | Set `JAVA_HOME` to the JDK 21 directory and open a new terminal |
| `Unsupported class file major version` | JVM/Gradle/plugin incompatible with target bytecode | Check Gradle runtime, toolchain, and plugin versions |
| Gradle runs with an older JDK | Daemon or IDE is selecting another JDK | Check `./gradlew --version`, IDE Gradle JVM, and run `./gradlew --stop` |
| Cannot download dependencies | Network, proxy, DNS, or Maven Central blocked | Check connectivity, proxy settings, and organization repository config |
| `spring-boot-starter-rsocket` not found | Incorrect group/artifact or repository | Use the exact coordinates `org.springframework.boot:spring-boot-starter-rsocket` and `mavenCentral()` |
| Missing `bootRun` task | Spring Boot Gradle plugin not applied | Check the `plugins` block and sync the Gradle project |
| Port already in use | Another process is listening on the selected port | Change the port or stop the process using that port |
| Client cannot connect | Wrong transport, host, port, or WebSocket path | Match the server configuration and client address for the chosen transport |

When changing JDK or Gradle versions, re-sync the project in your IDE. Avoid immediately deleting the Gradle cache when an error occurs; first read the error message and determine whether it is a JVM, dependency resolution, compilation, or runtime issue.

## 13. Checklist Before Starting the RSocket Lessons

- [ ] `java -version` and `javac -version` both show JDK 21.
- [ ] `JAVA_HOME` points to the JDK 21 root directory.
- [ ] Gradle Wrapper is present in the repository and uses a version compatible with Java 21.
- [ ] `./gradlew --version` displays the expected JVM 21.
- [ ] Gradle toolchain sets `JavaLanguageVersion.of(21)`.
- [ ] Spring Boot plugin and dependency management use compatible versions.
- [ ] `spring-boot-starter-rsocket` is declared in `implementation`.
- [ ] Test dependencies include `spring-boot-starter-test` and `reactor-test`.
- [ ] The server selects either TCP or WebSocket with the appropriate address/port/path.
- [ ] `./gradlew clean test` runs successfully before further development.

Once the JDK, Gradle Wrapper, and starter are aligned, the project has a solid foundation for building an RSocket client/server with Spring Boot. Keeping dependency versions under the Spring Boot BOM, verifying the exact JVM used by Gradle, and choosing the transport cleanly in configuration will ensure the upcoming examples run consistently on local machines and in CI.

## References

- [Spring Boot — RSocket](https://docs.spring.io/spring-boot/reference/messaging/rsocket.html)
- [Spring Boot Gradle Plugin](https://docs.spring.io/spring-boot/gradle-plugin/index.html)
- [Gradle — Java Toolchains](https://docs.gradle.org/current/userguide/toolchains.html)
- [Gradle — Compatibility with Java](https://docs.gradle.org/current/userguide/compatibility.html)
- [Spring Initializr](https://start.spring.io/)

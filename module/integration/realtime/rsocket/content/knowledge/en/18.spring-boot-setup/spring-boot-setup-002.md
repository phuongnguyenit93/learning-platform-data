# Managing Compatible Versions with Spring Boot Dependency Management

An RSocket application built with Spring Boot typically involves multiple cooperating libraries: Spring Boot, Spring Framework, Spring Messaging, Reactor, RSocket Java, and a transport such as Reactor Netty. These libraries depend on one another and follow different release cadences. Choosing versions manually for each dependency can accidentally combine incompatible components.

Spring Boot addresses most of this work through dependency management. Each Spring Boot release ships with a curated set of dependency versions tested together, published via the <code>spring-boot-dependencies</code> BOM (Bill of Materials). When using the Spring Boot parent or importing the BOM properly, you declare starters without specifying individual library versions.

For RSocket, this approach ensures Spring Boot, Spring Messaging, Reactor, and the BOM-managed RSocket dependencies share a consistent version set. As a result, development teams can focus on routes, payloads, streams, and transport configuration rather than resolving version conflicts on every build.

## 1. Why Is Centralized Version Management Needed?

An RSocket application can have a dependency tree like this:

~~~text
Spring Boot Application
       |
       +-- spring-boot-starter-rsocket
       |       |
       |       +-- Spring Messaging
       |       +-- RSocket integration
       |       +-- Reactor / transport dependencies
       |
       +-- spring-boot-starter-webflux
       |       |
       |       +-- Spring WebFlux
       |       +-- Reactor
       |       +-- Reactor Netty
       |
       +-- spring-boot-starter-test
               |
               +-- JUnit
               +-- AssertJ
               +-- Spring Test
~~~

Branches can depend on the same library. For example, both the RSocket and WebFlux starters require Reactor. If a direct dependency declares a Reactor version different from the one managed by Spring Boot, Maven or Gradle may resolve a version incompatible with the remaining Spring libraries.

Some risks of manual version management:

- Version skew between Spring Boot and Spring Framework.
- Reactor Core incompatible with the Reactor or Spring modules in use.
- RSocket Java differing from the version against which Spring integration was tested.
- Netty or transport libraries being pulled to an incompatible version.
- The build succeeds, but failures appear when starting the context, establishing connections, or processing payloads.

Dependency management provides a single source of truth for versions. The project only needs to select an appropriate Spring Boot version and let the BOM govern all dependencies listed in that release's catalog.

## 2. What Is the Spring Boot BOM?

A BOM is a special POM containing <code>dependencyManagement</code> declarations. It defines default versions for the libraries used by a platform. A BOM does not automatically add every dependency to the application; it only supplies a version when a dependency is declared.

Spring Boot publishes the BOM:

<code>org.springframework.boot:spring-boot-dependencies</code>

This BOM manages library versions across the Spring Boot ecosystem, including Spring components, Reactor, and third-party libraries included in that release's dependency management. The exact list may vary by Spring Boot version.

For example, when a project declares:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-rsocket</artifactId>
</dependency>
~~~

Maven resolves the starter version from the active dependency management. Transitive dependencies of the starter are likewise resolved according to the BOM's version graph, provided they are listed in the managed catalog.

Key points to remember:

- A BOM manages versions; it does not add dependencies to the classpath on its own.
- A starter is the actual dependency declared by the application.
- Versions of starters and transitive dependencies are selected from the active BOM.
- A BOM only manages dependencies explicitly listed in that BOM.
- Each Spring Boot release has a corresponding BOM; do not take the BOM from one release and mix it arbitrarily with starters or plugins from another release.

## 3. Using the Spring Boot Parent in Maven

The simplest approach in Maven is to inherit from <code>spring-boot-starter-parent</code>. This parent already imports the <code>spring-boot-dependencies</code> BOM and provides default Maven build configuration, such as plugin version management, encoding, and compiler settings.

Example POM:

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
    <artifactId>rsocket-service</artifactId>
    <version>1.0.0</version>

    <properties>
        <java.version>17</java.version>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-rsocket</artifactId>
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

The <code>3.5.0</code> version in the example merely illustrates the declaration format. When creating a project, choose a Spring Boot version standardized by your organization and compatible with the target Java runtime. Keep that same version consistent across the parent and related plugins.

In the dependencies section, there is no need to specify a version for <code>spring-boot-starter-rsocket</code> or <code>spring-boot-starter-test</code>. Maven uses the version managed by the parent. Adding versions manually to individual starters can unintentionally override the BOM's selection.

### When the Project Already Has Its Own Parent

Maven allows only one direct parent. If your organization already maintains a corporate parent POM, the project cannot simultaneously inherit from <code>spring-boot-starter-parent</code>. Instead, you can import the Spring Boot BOM inside <code>dependencyManagement</code>.

~~~xml
<properties>
    <java.version>17</java.version>
    <spring-boot.version>3.5.0</spring-boot.version>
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

<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-rsocket</artifactId>
    </dependency>
</dependencies>
~~~

In this abbreviated example, the property value and BOM version must stay synchronized whenever the project changes releases. Importing the BOM this way manages dependency versions, but default plugin configurations from <code>spring-boot-starter-parent</code> are not automatically inherited. Therefore, the project must explicitly configure the version and executions of <code>spring-boot-maven-plugin</code>, the compiler plugin, and other build plugins according to organizational standards.

There is no need to import the BOM again if you already inherit from the Spring Boot parent. Choose one clear dependency management mechanism to avoid redundant, hard-to-read configuration.

## 4. Using Spring Boot Dependency Management with Gradle

Gradle can manage versions using the <code>io.spring.dependency-management</code> plugin or the BOM via native platform support. The Spring Boot Gradle Plugin is designed to integrate with Spring Boot's dependency management.

Example using the plugin:

~~~groovy
plugins {
    id 'java'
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
    implementation 'org.springframework.boot:spring-boot-starter-rsocket'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
}
~~~

The versions in the plugins block are illustrative examples. Replace them with the plugin versions chosen by your project. The dependency management plugin integrates the Spring Boot BOM so starter dependencies do not need explicit versions.

### Using Gradle Native Platform

Gradle has a built-in platform mechanism for importing a BOM:

~~~groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '<boot-version>'
}

dependencies {
    implementation platform(
        'org.springframework.boot:spring-boot-dependencies:<boot-version>'
    )

    implementation 'org.springframework.boot:spring-boot-starter-rsocket'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
}
~~~

Replace <code>&lt;boot-version&gt;</code> with the same Spring Boot version chosen for the plugin. Native platform uses Gradle's dependency constraints mechanism. If you choose this approach, configure the build consistently and avoid importing the BOM twice through both the dependency management plugin and platform unless there is a specific reason.

With Gradle Kotlin DSL, the corresponding syntax is:

~~~kotlin
plugins {
    java
    id("org.springframework.boot") version "<boot-version>"
}

dependencies {
    implementation(
        platform("org.springframework.boot:spring-boot-dependencies:<boot-version>")
    )
    implementation("org.springframework.boot:spring-boot-starter-rsocket")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
}
~~~

## 5. Commonly Used Dependencies in RSocket Services

A Spring Boot RSocket service typically starts with the RSocket starter. You can add WebFlux, Actuator, or testing libraries based on practical requirements.

| Dependency | Purpose |
| --- | --- |
| <code>spring-boot-starter-rsocket</code> | Integrates RSocket with Spring Messaging and Spring Boot configuration. |
| <code>spring-boot-starter-webflux</code> | Provides WebFlux and Reactor for reactive HTTP or related reactive components. |
| <code>spring-boot-starter-actuator</code> | Exposes operational endpoints and metrics if needed by the application. |
| <code>spring-boot-starter-test</code> | Spring Boot testing tools, JUnit, and assertion libraries. |
| <code>reactor-test</code> | Tests Publishers using StepVerifier; its version must stay aligned with Reactor. |

Not every application needs to declare all of the libraries above directly. Add starters according to the features in use. Before adding <code>rsocket-core</code>, <code>reactor-core</code>, or Netty directly, check whether the starter already brings them in as transitive dependencies.

If you need to invoke low-level RSocket Java APIs and the starter does not put the required dependency on the compile classpath, declare the dependency directly while letting the BOM manage its version if that release's BOM manages the artifact. Do not pick an arbitrary RSocket Java version simply because it is the latest on Maven Central.

## 6. Which Compatibility Layers Does Dependency Management Cover?

In an RSocket application, multiple compatibility layers must be considered:

| Layer | Components | What to Keep Aligned |
| --- | --- | --- |
| Application platform | Spring Boot | Pick one release line and use it consistently across plugins, parent, and BOM. |
| Framework | Spring Framework, Spring Messaging | Use the versions managed by the Spring Boot release. |
| Reactive | Reactor Core, Reactor Test, Reactor Netty | Avoid mixing incompatible Reactor release trains. |
| Protocol | RSocket Java | Use the version managed by the Boot BOM or override deliberately. |
| Transport | Netty and related libraries | Avoid forcing a single Netty module off the managed version set. |
| Build | Maven/Gradle plugins | Manage plugins separately; the dependency BOM does not automatically manage all build plugins. |

The Spring Boot BOM helps select versions tested together, but it does not guarantee compatibility for third-party libraries outside the BOM. If a project adds a third-party SDK, serializer, or transport library, check the version requirements of that library itself.

## 7. Do Not Override Dependency Versions Arbitrarily

Occasionally a project must upgrade a library due to a security patch, a known bug, or an integration requirement. Overriding can be necessary, but it should be a deliberate decision.

Before overriding:

1. Identify which dependency is managed by the BOM and its actual resolved version in the dependency tree.
2. Read the relevant release notes for Spring Boot, Spring Framework, Reactor, or RSocket Java.
3. Check whether the upgraded library imposes minimum version requirements on other components.
4. Override only the necessary scope; do not bump transitive dependencies indiscriminately.
5. Run tests covering application startup, TCP/WebSocket connections, and the interaction models in use.
6. Document the reason for the override and a plan to remove it once a newer Spring Boot release incorporates the fix.

In Maven, you can declare a specific version in your project's dependency management to override the version imported by the BOM:

A Maven fragment can reference a project-approved property:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>io.projectreactor</groupId>
            <artifactId>reactor-core</artifactId>
            <version>${approved.reactor.version}</version>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

The <code>approved.reactor.version</code> property must be declared with an actual version that has been approved and verified as compatible with the running Spring Boot release. When using Gradle native platform, you can use an organization-approved constraint or dependency version, while avoiding multiple competing version sources.

Do not set a version directly on a starter just to work around a transitive dependency issue. A starter version and a child library version are at two different levels. Identify the exact conflicting artifact before making changes.

## 8. Configuring RSocket After Dependencies Are Managed

Once dependencies are resolved from the BOM, Spring Boot can configure the RSocket server using properties. Example TCP server:

~~~yaml
spring:
  rsocket:
    server:
      transport: tcp
      port: 7000
~~~

A controller can declare a route:

~~~java
import org.springframework.messaging.handler.annotation.MessageMapping;
import org.springframework.stereotype.Controller;
import reactor.core.publisher.Flux;

@Controller
public class TelemetryController {

    @MessageMapping("telemetry.watch")
    public Flux<TelemetryEvent> watch(TelemetryRequest request) {
        return telemetryService.watch(request.deviceId());
    }
}
~~~

The <code>TelemetryEvent</code>, <code>TelemetryRequest</code>, and <code>telemetryService</code> types are application domain components. Spring Messaging maps the route to the method; Reactor represents the response stream; RSocket handles message transport and demand regulation.

If using WebSocket, configure the transport and endpoint mapping according to the application's client/server requirements. Dependency management does not automatically pick TCP or WebSocket; it only ensures that the libraries implementing the transport have consistent versions.

## 9. Inspecting the Dependency Tree After Building

Do not rely solely on reading the POM or build.gradle to assume the resolved versions. Inspect the actual dependency graph resolved by Maven or Gradle.

With Maven:

~~~bash
mvn dependency:tree
~~~

To filter library groups related to RSocket:

~~~bash
mvn dependency:tree -Dverbose -Dincludes=org.springframework,org.springframework.boot,io.projectreactor,io.rsocket,io.netty
~~~

The output shows which dependency pulls in each library, which version is selected, and whether any version was omitted due to conflict resolution. In Maven, you can also run <code>help:effective-pom</code> to inspect the parent and dependency management configuration after inheritance/BOM import.

With Gradle:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
~~~

To see why a specific dependency resolved to a particular version:

~~~bash
./gradlew dependencyInsight --dependency reactor-core --configuration runtimeClasspath
./gradlew dependencyInsight --dependency rsocket-core --configuration runtimeClasspath
~~~

Confirm that:

- Only the Spring Boot release line selected by the project is present.
- Spring Framework and Spring Messaging belong to the Boot-managed version set.
- Reactor Core and Reactor Netty have not been forced onto unintended versions.
- RSocket Java and transport dependencies have no unexplained conflicts.
- The test runtime does not use a different Reactor version than the main application unless intentional.

If the dependency tree displays multiple versions, that does not always mean the build is broken; Maven and Gradle apply version selection rules. However, you should understand why a version was chosen and verify that related modules are mutually compatible.

## 10. Compatibility Testing After Upgrading Spring Boot

Upgrading Spring Boot can change the versions of Spring Framework, Reactor, RSocket Java, Netty, and other libraries. A passing build only verifies compilation and dependency resolution; it does not prove that RSocket sessions work properly at runtime.

For an RSocket service, verify at minimum:

1. The Spring Boot application starts and the server binds to the expected transport, port, or WebSocket path.
2. The client establishes a session and completes SETUP.
3. Request-response invokes routes and decodes payloads properly.
4. Fire-and-forget sends messages according to the application contract.
5. Request-stream and request-channel emit data properly, with backpressure and cancellation.
6. Metadata is encoded and decoded using the agreed MIME types.
7. Application errors and transport errors propagate to the client properly.
8. Reconnect or Resume works according to the configuration supported by the application.

You can use <code>StepVerifier</code> from <code>reactor-test</code> to test Publishers, alongside integration tests with an RSocket client/server to verify actual mappings and transport.

## 11. Common Version Management Issues

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| RSocket starter fails to resolve version | Missing Boot parent or BOM in dependency management. | Inherit from parent or import the BOM properly. |
| Maven build succeeds but packaging plugin fails to run properly | BOM imported without managing plugin versions. | Declare the plugin version and explicit build configuration. |
| Spring Framework version drifts from Boot | Explicit version specified on a Spring module. | Remove the override and use the Boot BOM version unless specifically required. |
| Unpredictable Reactor runtime errors | Reactor Core or Netty forced to a different version. | Inspect the dependency tree and align the release train. |
| RSocket API missing at compile time | Starter declared without direct dependency for needed low-level API. | Add the required artifact and let the BOM manage its version if present. |
| Gradle resolves an unexpected version | A constraint, platform, or another dependency prefers a different version. | Use dependencyInsight to trace the version source. |
| Boot upgrade passes build but integration tests fail | API or behavioral changes between releases. | Read release notes and test transport, routes, payloads, and metadata. |
| Multiple modules use different Boot BOMs | Inconsistent version catalog or parent/module configuration. | Standardize on a single Boot release line across the application. |

## 12. Standard Workflow When Creating or Upgrading an RSocket Project

A practical workflow to follow:

1. Select a Spring Boot release compatible with your Java runtime and organizational support policy.
2. Choose one dependency management approach: Spring Boot parent, BOM import, or Gradle dependency management/native platform.
3. Declare the RSocket starter and add only the starters needed.
4. Do not pin explicit versions for BOM-managed dependencies.
5. Build and inspect the actual resolved dependency tree.
6. Override only when there is a clear technical reason and compatibility has been tested.
7. Run integration tests covering transport, SETUP, routes, interaction models, metadata, and error handling.
8. Document the Spring Boot version and any overrides so future upgrades can audit them.

Centralized version management does not eliminate the need for testing. It establishes a consistent baseline that makes testing and upgrades far more predictable.

## 13. Key Takeaways

- The Spring Boot BOM <code>spring-boot-dependencies</code> manages versions for the dependencies listed in the corresponding release.
- Maven can use <code>spring-boot-starter-parent</code> or import the BOM when a project already has a custom parent.
- Gradle can use the dependency management plugin or native platform support to apply the BOM.
- The RSocket starter should use the version managed by Spring Boot; avoid manually setting versions on transitive dependencies.
- A BOM manages dependencies, not automatically all Maven/Gradle build plugins.
- Only override Spring Framework, Reactor, RSocket Java, or Netty after verifying compatibility requirements and running tests.
- Use <code>mvn dependency:tree</code>, <code>help:effective-pom</code>, Gradle <code>dependencies</code>, and <code>dependencyInsight</code> to verify actual versions.
- After upgrading Spring Boot, test RSocket runtime behavior: transport, SETUP, routes, payloads, metadata, backpressure, cancellation, and errors.

## References

- [Spring Boot — Managing Dependencies](https://docs.spring.io/spring-boot/reference/using/build-systems.html#using.build-systems.dependency-management)
- [Spring Boot Maven Plugin](https://docs.spring.io/spring-boot/maven-plugin/)
- [Spring Boot Gradle Plugin](https://docs.spring.io/spring-boot/gradle-plugin/)
- [RSocket — Spring Framework Reference](https://docs.spring.io/spring-framework/reference/rsocket.html)

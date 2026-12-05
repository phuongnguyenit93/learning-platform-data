# Adding the Appropriate RabbitMQ Starter for Your Spring Boot Version with Maven or Gradle

## 1. Objectives and Context

In the **SPRING_AMQP** module, we learn how to integrate RabbitMQ with Spring AMQP to build reliable asynchronous processing flows: sending messages with `RabbitTemplate`, receiving them with `@RabbitListener`, routing through exchanges/queues/bindings, and then adding delivery confirmations, retries, dead-lettering, transactions, and system observability.

To use those APIs in a Spring Boot application, a crucial initialization step is declaring the right **RabbitMQ starter** and letting **your project's Spring Boot version** manage the related libraries.

After this lesson, you will be able to:

1. Identify the starter to add and distinguish the starter from the RabbitMQ broker.
2. Add the dependency using **Maven**, **Gradle Groovy DSL**, or **Gradle Kotlin DSL**.
3. Explain the role of the **Spring Boot parent/BOM**, Gradle plugins, and version management mechanisms.
4. Verify that dependencies resolve properly, test connecting to RabbitMQ, and send/receive a simple message.
5. Diagnose common configuration errors when first integrating Spring AMQP.

> **Key principle:** For Spring Boot applications, prefer `org.springframework.boot:spring-boot-starter-amqp` and **do not pin a separate version** on the starter if the project already uses Spring Boot's dependency management mechanism.

## 2. Which Libraries Need to Be Added?

Spring AMQP is a set of Java libraries that helps applications work with RabbitMQ. Spring Boot provides a starter to bring the required libraries onto the classpath and auto-configure common beans.

| Component | Role | Is it a RabbitMQ server? |
|---|---|---|
| `spring-boot-starter-amqp` | Spring Boot starter for integrating RabbitMQ over AMQP 0-9-1, including Spring AMQP and required dependencies. | No |
| `spring-rabbit` | Components such as `RabbitTemplate`, listener containers, `@RabbitListener`, and RabbitMQ integration mechanisms. | No |
| `spring-amqp` | AMQP data types and concepts such as `Message`, `Queue`, `Exchange`, `Binding`. | No |
| RabbitMQ Java client | Interacts with the broker over the AMQP 0-9-1 protocol at a lower level. | No |
| **RabbitMQ broker** | The actual server that receives, routes, stores, and delivers messages to consumers. | **Yes** |

In a Spring Boot application, you typically only need to declare **one direct dependency**, `spring-boot-starter-amqp`. Maven/Gradle will pull in the appropriate libraries along the dependency tree.

```mermaid
flowchart TD
    BOOT["Project's Spring Boot version"] --> BOM["Spring Boot dependency management / BOM"]
    BOM --> STARTER["spring-boot-starter-amqp"]
    STARTER --> AMQP["Spring AMQP / Spring Rabbit"]
    AMQP --> CLIENT["RabbitMQ Java client"]
    APP["Java Application<br/>RabbitTemplate + @RabbitListener"] --> STARTER
    CLIENT -->|"TCP / AMQP 0-9-1"| BROKER[("RabbitMQ broker")]
```

The starter **does not start a broker**, cannot automatically establish a successful connection if RabbitMQ does not exist or connection details are wrong, and does not automatically solve retries, duplicate messages, or business transactions. Those mechanisms need to be configured separately in upcoming lessons.

### Why must versions match Spring Boot?

Spring Boot maintains a curated set of library versions that have been integrated, tested, and released together. That set of versions is described by the **`spring-boot-dependencies` BOM (Bill of Materials)**.

If a project uses Spring Boot 3.x but manually forces a version of `spring-rabbit`, `spring-amqp`, or the RabbitMQ client from another generation, the application may encounter incompatibility errors at compile time or runtime, such as `NoSuchMethodError` or `NoClassDefFoundError`. Especially when moving between **major versions** of Spring Boot, do not assume every API or Java requirement stays the same.

| Spring Boot Line | How to choose the dependency | Notes |
|---|---|---|
| **2.x** | Use the starter managed by the corresponding Boot 2.x BOM. | This is an older line; Java requirements and support scope depend on the specific version. Do not upgrade Spring AMQP alone to a new major version. |
| **3.x** | Use the starter managed by the corresponding Boot 3.x BOM. | Spring Boot 3.x requires Java 17 or higher; review compatibility changes when upgrading from 2.x. |
| **4.x** | Use the starter and BOM corresponding to Boot 4.x, consulting your project version's release documentation. | This is a new major release; check Java requirements, module names, and API changes in the documentation for the version in use. |

**Do not pick starter versions by guesswork.** For example, when upgrading Spring Boot, upgrade the version of the parent/plugin/BOM according to plan, and let dependency management select the appropriate Spring AMQP version. You can inspect the actually selected Spring AMQP version via the dependency tree.

The examples below use **Spring Boot 3.5.0 as an illustrative baseline** to show the syntax. In real projects, replace this baseline with the Spring Boot version agreed upon by your project that is still supported; you do not have to use the illustrative version.

## 3. Adding the Starter with Maven

### 3.1. Projects using `spring-boot-starter-parent`

This is the common approach for projects generated from Spring Initializr. In `pom.xml`, the Spring Boot version is declared in `parent`:

```xml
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
    <artifactId>rabbitmq-demo</artifactId>
    <version>0.0.1-SNAPSHOT</version>
    <properties>
        <java.version>17</java.version>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-amqp</artifactId>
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

Notice that **there is no `<version>` on the `spring-boot-starter-amqp` dependency**. The version of the starter and its dependencies is determined by the BOM provided by the Spring Boot parent.

If `pom.xml` already has a `parent` and other dependencies, just **add this dependency block** inside the existing `<dependencies>`:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

Do not create a duplicate `<dependencies>` block and do not change the current parent unless you plan to upgrade the project.

### 3.2. Projects that cannot inherit from the Spring Boot parent

Some applications must use an organization parent POM. In that case, **import the Spring Boot BOM** in `<dependencyManagement>` to manage dependency versions:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-dependencies</artifactId>
            <version>3.5.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-amqp</artifactId>
    </dependency>
</dependencies>
```

This is a **snippet to add to your POM**, not a complete `pom.xml` file. When importing the BOM, Maven manages dependency versions according to Boot, but **does not automatically apply all plugin configurations** provided by the Spring Boot parent. Configure the Maven Compiler Plugin, Spring Boot Maven Plugin, and Java version as needed by your project.

If the project already imports `spring-boot-dependencies` or an organization BOM that manages Spring Boot, avoid re-declaring another BOM without checking version precedence order.

## 4. Adding the Starter with Gradle

Gradle supports Groovy DSL (`build.gradle`) and Kotlin DSL (`build.gradle.kts`). Both use the same `spring-boot-starter-amqp` artifact.

### 4.1. Gradle Groovy DSL — `build.gradle`

Example Spring Boot project:

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '3.5.0'
    id 'io.spring.dependency-management' version '1.1.7'
}

group = 'com.example'
version = '0.0.1-SNAPSHOT'

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

repositories {
    mavenCentral()
}

dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-amqp'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
}
```

When `org.springframework.boot` and `io.spring.dependency-management` are applied together, the Spring Boot Gradle Plugin coordinates importing `spring-boot-dependencies` for the Spring Boot version in use. Therefore, the `spring-boot-starter-amqp` dependency does not need a version specified.

If the project already has `plugins`, `repositories`, and `dependencies`, you only need to add the line:

```groovy
implementation 'org.springframework.boot:spring-boot-starter-amqp'
```

Place this line inside the **existing `dependencies` block** and ensure the project has a valid Spring Boot version management mechanism.

### 4.2. Gradle Kotlin DSL — `build.gradle.kts`

With Kotlin DSL, the equivalent syntax is:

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
        languageVersion = JavaLanguageVersion.of(17)
    }
}

repositories {
    mavenCentral()
}

dependencies {
    implementation("org.springframework.boot:spring-boot-starter-amqp")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
}
```

For a project that already has plugins and dependency management set up, the only line to add is:

```kotlin
implementation("org.springframework.boot:spring-boot-starter-amqp")
```

**Distinguishing the versions:** `3.5.0` in the example is the version of the **Spring Boot Gradle Plugin**; `1.1.7` is an illustrative version of the **`io.spring.dependency-management`** plugin. The two plugins have separate release cycles. Choose compatible plugin versions from your project's configuration or documentation; **do not** copy the Spring Boot version onto the dependency-management plugin.

### 4.3. If a Gradle project uses a BOM directly

`io.spring.dependency-management` is not the only option. Gradle also supports Maven BOMs via `platform(...)`:

```groovy
dependencies {
    implementation platform('org.springframework.boot:spring-boot-dependencies:3.5.0')
    implementation 'org.springframework.boot:spring-boot-starter-amqp'
}
```

This is an **alternative approach** in projects that manage BOMs themselves. It also requires keeping the BOM version aligned with the Spring Boot plugin version. Do not accidentally mix multiple Spring Boot BOMs of different versions in the same project.

If it is a **multi-module Gradle** project, add the starter to the module that actually uses RabbitMQ while following the project's shared dependency management configuration. You do not necessarily apply the Spring Boot plugin to every Java library module.

## 5. Quick Comparison: Maven vs. Gradle

| Task | Maven | Gradle |
|---|---|---|
| Add RabbitMQ starter | `<dependency>...spring-boot-starter-amqp...</dependency>` | `implementation 'org.springframework.boot:spring-boot-starter-amqp'` |
| Manage versions | Spring Boot parent or `spring-boot-dependencies` BOM | Spring Boot plugin + dependency management or `platform(BOM)` |
| Version on starter | **Omitted** when managed by BOM | **Omitted** when managed by BOM |
| Where to declare | `pom.xml` | `build.gradle` or `build.gradle.kts` |
| Inspect resolved libraries | `dependency:tree` | `dependencies` / `dependencyInsight` |

**Common mistake example:**

```xml
<!-- Do NOT force a starter version different from your project's BOM -->
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
    <version>3.0.0</version>
</dependency>
```

If your project parent uses Spring Boot 3.5.x while the starter is forced to 3.0.0, transitive libraries can end up with mixed versions. Do not try to fix this by manually pinning a bunch of `spring-rabbit` or RabbitMQ client versions; let unified versions come from the BOM.

## 6. Verifying That Dependencies Are Actually Installed

Adding a line to the build file is only the declaration step. You need to verify that Maven/Gradle **resolves** the starter and related libraries.

### Maven

On Linux/macOS:

```bash
./mvnw dependency:tree -Dincludes=org.springframework.boot:spring-boot-starter-amqp
./mvnw dependency:tree -Dincludes=org.springframework.amqp:*
./mvnw compile
```

On Windows, use the corresponding `mvnw.cmd`:

```powershell
.\mvnw.cmd dependency:tree "-Dincludes=org.springframework.boot:spring-boot-starter-amqp"
.\mvnw.cmd compile
```

If the project does not have the Maven Wrapper, use the `mvn` command installed on your machine. The dependency tree output shows the **actually resolved version**, not just the version you intended to use.

### Gradle

On Linux/macOS:

```bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency spring-rabbit --configuration runtimeClasspath
./gradlew compileJava
```

On Windows:

```powershell
.\gradlew.bat dependencies --configuration runtimeClasspath
.\gradlew.bat dependencyInsight --dependency spring-rabbit --configuration runtimeClasspath
.\gradlew.bat compileJava
```

In the output, confirm that the `spring-boot-starter-amqp` starter, the `spring-rabbit` library, and a valid resolved version are present. If using multiple BOMs, check why Gradle chose a particular version before intentionally overriding it.

> `compileJava` or `mvnw compile` checks compilation; it **does not verify** whether the RabbitMQ broker is running or whether listeners can receive messages.

## 7. Configuring Local RabbitMQ for Quick Testing

Adding the starter successfully means the application has the necessary libraries, but the application still needs a RabbitMQ broker to communicate with.

If your development environment already has a broker, use the host, port, credentials, and virtual host provided by that environment. If not, you can try RabbitMQ via Docker (your machine must have Docker installed and able to run containers):

```bash
docker run -d --name rabbitmq-local \
  -p 5672:5672 -p 15672:15672 \
  rabbitmq:4-management
```

- **Port 5672**: AMQP connections from applications.
- **Port 15672**: RabbitMQ Management UI at `http://localhost:15672`.
- With a default broker for local development, the credentials are usually `guest` / `guest`. RabbitMQ typically restricts this account to loopback connections; when connecting from another machine, use an appropriate account.

In `src/main/resources/application.yml`:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: guest
    password: guest
    virtual-host: /
```

The snippet above is only for local testing. In other environments, retrieve passwords from environment variables or a secret manager, use TLS, and configure appropriate access credentials. Never commit real passwords to a repository.

When the Boot application starts, `spring.rabbitmq.*` properties are used by auto-configuration to create the connection factory and related beans, provided auto-configuration has not been disabled and the required dependencies are on the classpath.

## 8. Testing `RabbitTemplate` and `@RabbitListener`

The minimal example below sends a string to a queue via RabbitMQ's **default exchange**. It helps verify that the starter, connection configuration, and basic send/receive mechanism work.

Place the following class in your Spring Boot application source code (for example `src/main/java/com/example/demo/RabbitDemoApplication.java`) and use the package matching your project:

```java
package com.example.demo;

import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.rabbit.annotation.EnableRabbit;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;

@SpringBootApplication
@EnableRabbit
public class RabbitDemoApplication {

    public static void main(String[] args) {
        SpringApplication.run(RabbitDemoApplication.class, args);
    }

    @Bean
    Queue demoQueue() {
        return QueueBuilder.durable("demo.hello").build();
    }

    @Bean
    ApplicationRunner sendExample(RabbitTemplate rabbitTemplate) {
        return args -> rabbitTemplate.convertAndSend(
                "",             // default exchange
                "demo.hello",   // routing key = queue name
                "Hello Spring AMQP");
    }

    @RabbitListener(queues = "demo.hello")
    public void receive(String payload) {
        System.out.println("Received from RabbitMQ: " + payload);
    }
}
```

When the application connects to the broker, Spring AMQP can declare the `Queue` bean via the auto-configured `RabbitAdmin`. The `ApplicationRunner` sends the message after application startup; the listener reads from queue `demo.hello` and prints the payload. This example uses a single small queue for verification and does not yet cover custom exchanges/bindings or reliability under failure.

In a Maven project, run:

```bash
./mvnw spring-boot:run
```

In a Gradle project, run:

```bash
./gradlew bootRun
```

If it runs successfully, you will see output similar to:

```text
Received from RabbitMQ: Hello Spring AMQP
```

If another consumer is also reading from the `demo.hello` queue, the message may be delivered to that consumer instead of the listener in this example. Therefore, when smoke-testing, use a dedicated queue for the lab and avoid running multiple consumers on the same queue.

After testing, inspect queue `demo.hello` in the RabbitMQ Management UI. A queue may return to `Ready = 0` very quickly because the listener has already fetched and acknowledged the message; that is not a sign of a failed send.

## 9. Common Errors and How to Handle Them

| Symptom | Possible cause | How to check or fix |
|---|---|---|
| Maven reports missing version for `spring-boot-starter-amqp` | The project has not imported the BOM or does not inherit from the Boot parent. | Check `<parent>` and `<dependencyManagement>`; import the matching BOM. |
| Gradle cannot find starter version | Missing dependency-management/plugin or `platform(BOM)` is not declared. | Inspect `plugins` and `dependencies`; apply one clear version management mechanism. |
| `Could not resolve ...` or `Could not find ...` | Missing `mavenCentral()`, repository blocked, or wrong dependency coordinates. | Check artifact coordinates `org.springframework.boot:spring-boot-starter-amqp`, repositories, and network/proxy connectivity. |
| `NoSuchMethodError` or `NoClassDefFoundError` at runtime | Spring or RabbitMQ client libraries were forced to incompatible versions. | Inspect the dependency tree; remove arbitrary overrides and align the BOM with Spring Boot. |
| Unable to inject `RabbitTemplate` | Starter is not on runtime classpath, auto-configuration is excluded, or application config conflicts. | Check dependencies and Spring Boot's auto-configuration report. |
| `Connection refused` to `localhost:5672` | RabbitMQ broker is not running, wrong host/port, or app runs in a separate container. | Check `docker ps`, port 5672, and a host appropriate for the app process's network. |
| `ACCESS_REFUSED` when connecting | Wrong username/password/virtual host or account is not allowed to connect from that address. | Check user permissions, `spring.rabbitmq.*`, and RabbitMQ's guest policy. |
| `NOT_FOUND - no queue` or listener fails to start | Queue does not exist / was not declared, auto-declaration is disabled, or queue name mismatch. | Check `Queue` beans, `RabbitAdmin`, queue name, and the current broker. |
| Compilation passes but no message-received log | Sent to wrong exchange/routing key, listener is inactive, or message went to another consumer. | Inspect queues/bindings, RabbitMQ Management, and listener logs; test with a dedicated queue. |

**Two misconceptions to avoid:**

1. **Adding the starter ≠ having a broker:** a dependency in your build file does not create a RabbitMQ server.
2. **Sending succeeds ≠ processing succeeds:** completing a `RabbitTemplate.convertAndSend(...)` call does not automatically prove the message entered the right queue and was processed by a consumer. To ensure delivery reliability, you need to learn about publisher confirms, returns, acknowledgements, retries, and dead-lettering.

## 10. Setup Completion Checklist

- [ ] The project has identified the appropriate Spring Boot and JDK versions.
- [ ] `spring-boot-starter-amqp` is present in the direct dependencies of the module that needs RabbitMQ.
- [ ] The starter and transitive libraries are managed by the Spring Boot parent/BOM or Gradle dependency management; no individual versions are forced without reason.
- [ ] Maven/Gradle resolves and compiles successfully.
- [ ] RabbitMQ host, port, credentials, and virtual host match the runtime environment.
- [ ] You can test publishing via `RabbitTemplate` and receiving via `@RabbitListener`.
- [ ] You understand that reliability configuration (confirms, acks, retries, DLX) is the next step and is not guaranteed by default just by adding the starter.

## Key Takeaway

With Spring Boot, the safe and maintainable way to get started is to add **`org.springframework.boot:spring-boot-starter-amqp`**, let **the BOM of your current Spring Boot version** manage dependencies, inspect the dependency tree, and then connect to RabbitMQ to test sending/receiving. Once this initialization is stable, you have a solid foundation for configuring exchanges, queues, bindings, message routing, and asynchronous delivery mechanisms in subsequent lessons.

# Choosing Compatible Java, Spring Framework, Spring Boot, and Spring AMQP Versions

For an application integrating with RabbitMQ, choosing libraries does not stop at asking "Which version of Spring AMQP is the latest?". An application may compile successfully yet fail at startup because of an incompatible Spring Framework version, or run yet fail when publishing and receiving messages due to API, listener configuration, or message converter changes. Therefore, you should choose **Java, Spring Boot, Spring Framework, and Spring AMQP as a unified version set**.

This lesson belongs to the **Versions and Libraries** chapter of **SPRING_AMQP**. Its goal is to help you select a suitable foundation for learning and developing RabbitMQ integrations with `RabbitTemplate`, `@RabbitListener`, exchanges, queues, and bindings—and from there reliably implement routing, delivery confirmations, retries, dead-lettering, transactions, and observability.

After completing this lesson, you will be able to:

- Read the dependency diagram across the JDK, Spring Boot, Spring Framework, Spring AMQP, and the RabbitMQ Java Client.
- Choose a compatible version combination based on the **Spring Boot BOM**, rather than assembling independent library versions manually.
- Create a Maven or Gradle project with `spring-boot-starter-amqp` and inspect the actually resolved versions.
- Distinguish library incompatibility errors from connection, queue declaration, or RabbitMQ broker errors.
- Plan major version upgrades without disrupting message-processing flows.

> **Scope:** The examples are built on Spring Boot 3.5.0 and Java 21 to illustrate a specific released combination. This is **not a claim about the latest version** at the time of reading. When starting a real project, pick a supported patch release and check the compatibility documentation and BOM of the **exact Spring Boot version** you use.

## 1. Understanding the Version Layers Properly

A Spring AMQP project typically involves the following components:

| Component | Responsibility | Who Decides the Version? |
| --- | --- | --- |
| **JDK** | Compiles and runs Java bytecode; provides language/runtime features | The development team chooses the JDK, matching Spring Boot's minimum requirement and tested JDK range |
| **Spring Framework** | Dependency injection, configuration, lifecycle, messaging abstractions, and application infrastructure | Usually managed by the **Spring Boot BOM** |
| **Spring Boot** | Application bootstrap, auto-configuration, starters, dependency management, and operations | The development team chooses a specific release line and patch |
| **Spring AMQP** | `RabbitTemplate`, `@RabbitListener`, listener containers, converters, retries, and AMQP abstractions | Usually managed by the **Spring Boot BOM** via `spring-boot-starter-amqp` |
| **RabbitMQ Java Client** | Connections/channels, framing, and AMQP 0-9-1 protocol with the broker | Usually managed transitively by the BOM |
| **RabbitMQ broker** | Exchanges, queues, routing, ACK, persistence, dead-lettering, quorum queues, etc. | Operations chooses the broker version and supported features; verify compatibility independently |

```mermaid
flowchart TD
    J[JDK: compile and runtime] --> B[Spring Boot Application]
    B --> F[Spring Framework]
    B --> A[Spring AMQP: spring-rabbit and spring-amqp]
    A --> C[RabbitMQ Java Client]
    C <-->|AMQP 0-9-1 over TCP/TLS| R[(RabbitMQ broker)]
    M[Spring Boot dependency BOM] -.manages.-> F
    M -.manages.-> A
    M -.manages.-> C
```

**Two distinct types of compatibility must be verified:**

1. **Internal application compatibility:** Do JDK + Spring Boot + Spring Framework + Spring AMQP + other libraries on the classpath work together?
2. **Broker communication compatibility:** Can the RabbitMQ Java Client connect to that broker version, and does the broker support the queue types, policies, features, and confirmation mechanisms the application uses?

AMQP 0-9-1 communication typically does not require the client and broker to share **the exact same version number**. However, support for specific features, broker behavior, and vendor-supported version ranges still must be checked separately. Using Spring AMQP to talk to RabbitMQ over AMQP 0-9-1 does not cover every RabbitMQ Streams or AMQP 1.0 API.

## 2. The Most Important Rule: Pick Spring Boot First, Follow the BOM After

A **BOM** (*Bill of Materials*) is a curated list of dependency versions managed together by Spring Boot as a cohesive set. When you declare the appropriate starter, Maven or Gradle can use those versions without manually specifying `spring-rabbit`, `spring-amqp`, Spring Framework, or `amqp-client`.

A sound selection workflow:

1. Confirm which JDK the project and deployment environment can use.
2. Choose a **supported Spring Boot release line** compatible with that JDK.
3. Use the Spring Framework and Spring AMQP versions provided by the dependency management of **that exact Spring Boot version**.
4. Only override a dependency when you have a genuine reason and have verified compatibility across the entire classpath.
5. Run integration tests against the RabbitMQ broker version that will run in the real environment.

**Do not** pick the highest version number from each project and assemble them together. Spring Boot relies on dependency versions that are coordinated and tested per release line; swapping out one link can introduce binary incompatibility errors (`NoSuchMethodError`, `NoClassDefFoundError`) even without any changes to your application source code.

### 2.1. Release-Line Orientation Table

The table below shows **relationships across representative release lines**, enough to recognize valid combinations. The exact managed version ranges still depend on each **Spring Boot patch release**, so always check the actual BOM when locking dependencies.

| Representative Spring Boot Line | Minimum Java | Primary Spring Framework | Primary Spring AMQP | Selection Notes |
| --- | --- | --- | --- | --- |
| **2.7.x** | Java 8 | 5.3.x | 2.4.x | Older line, suited for **maintaining legacy systems**; review support status before any new deployment. |
| **3.2.x – 3.3.x** | Java 17 | 6.1.x | 3.1.x | Part of the Spring 6 generation; uses the `jakarta.*` namespace in relevant APIs. |
| **3.4.x – 3.5.x** | Java 17 | 6.2.x | 3.2.x | Example of a newer Spring Boot 3 version set. |
| **4.0.x** | Java 17 | 7.0.x | 4.0.x | New major generation; review migration guides, API changes, configuration, and serialization. |

How to read the table: a **Spring Boot 3.5.x** project normally uses **Spring Framework 6.2.x** and **Spring AMQP 3.2.x** managed by the BOM. Do not manually pull in Spring AMQP 4.0.x just because it is newer. Similarly, if you decide to upgrade to Spring Boot 4.x, evaluate **the entire library stack** and compatibility impact rather than just changing one number in `pom.xml`.

**Note:** the table does not imply that every patch in a line has been tested on every future JDK. Minimum Java is a necessary condition; before shipping to production, check **the maximum Java version officially confirmed in that Boot release's documentation** and run CI tests on the actual target runtime.

### 2.2. Do Not Equate Compile JDK with Runtime JDK

- **Build JDK:** The JDK running Maven or Gradle and the compiler.
- **Java source/target/release:** The language and bytecode level the source code targets.
- **Runtime JDK:** The JVM that actually executes the application on the server or container.

If you compile classes for Java 21 but deploy onto Java 17, the application will fail with `UnsupportedClassVersionError`. Using Maven's `maven.compiler.release` or Gradle's Java toolchain makes runtime requirements explicit and reduces drift between developer machines and CI.

```text
Example A: Build JDK 21 + --release 17 + Runtime JDK 17 → valid if all libraries support 17.
Example B: Build JDK 21 + --release 21 + Runtime JDK 17 → invalid.
Example C: Build JDK 17 + Spring Boot requires Java 17 + Runtime JDK 21 → may work if the Boot version supports Java 21.
```

## 3. Which Spring AMQP Libraries Should You Add?

For a Spring Boot project that needs to publish, consume, and configure queues/exchanges/bindings with RabbitMQ, the usual first choice is:

```text
org.springframework.boot:spring-boot-starter-amqp
```

This starter provides the configuration and components required to use Spring AMQP in a Boot application. Related artifacts include:

| Artifact | When Should You Care About It? |
| --- | --- |
| `spring-boot-starter-amqp` | The standard dependency declaration for Spring Boot + RabbitMQ. |
| `org.springframework.amqp:spring-rabbit` | RabbitMQ integrations such as `RabbitTemplate`, listener containers, and `@RabbitListener`. Usually pulled in via the starter. |
| `org.springframework.amqp:spring-amqp` | Abstractions such as `Message`, `Queue`, `Exchange`, `Binding`, converters, and AMQP core. Usually pulled in transitively by `spring-rabbit`. |
| `com.rabbitmq:amqp-client` | Low-level Java client, typically a transitive dependency; no need to pin its version manually in standard Boot projects. |
| `org.springframework.amqp:spring-rabbit-test` | RabbitMQ testing utilities; declare in test scope when needed. |

If you do not use Spring Boot, you may have to configure dependencies, listener containers, connections, and Spring Framework/Spring AMQP version alignment yourself. This lesson focuses on choosing the **Spring Boot + Spring AMQP** stack, which eliminates most compatibility risks.

Avoid confusing `spring-boot-starter-amqp` with a standalone library covering every RabbitMQ broker feature. For example, RabbitMQ Streams uses a separate API and client model; do not assume AMQP 0-9-1 `RabbitTemplate` methods behave directly as a stream producer/consumer.

## 4. Maven Example: Java 21 + Spring Boot 3.5.0

Suppose a learning project runs Java 21 and wants to work with `RabbitTemplate` and `@RabbitListener`. Below is a **minimal yet complete** `pom.xml`. In a real project, replace `3.5.0` with a supported patch release from the same line after checking release announcements and update policies.

```xml
<?xml version="1.0" encoding="UTF-8"?>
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
    <artifactId>spring-amqp-learning</artifactId>
    <version>0.0.1-SNAPSHOT</version>

    <properties>
        <java.version>21</java.version>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-amqp</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-test</artifactId>
            <scope>test</scope>
        </dependency>
        <dependency>
            <groupId>org.springframework.amqp</groupId>
            <artifactId>spring-rabbit-test</artifactId>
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

Here only **one Spring Boot version** is declared. The parent manages the versions of the starters and BOM-supported dependencies. The chosen patch release can change the exact resolved versions of Spring Framework, Spring AMQP, and the client, so do not guess the entire dependency tree from source code alone.

**If your project must use a custom parent POM:** you can import `org.springframework.boot:spring-boot-dependencies` under `<dependencyManagement>` with `type=pom`, `scope=import`; in that case, manage plugins separately or configure them according to your organization's build standards. Do not add multiple conflicting BOMs at the same time unless you understand precedence rules.

## 5. Gradle Groovy DSL Example: Java Toolchain 21

Like Maven, a Gradle project can use the Spring Boot plugin along with dependency management:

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
        languageVersion = JavaLanguageVersion.of(21)
    }
}

repositories {
    mavenCentral()
}

dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-amqp'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.amqp:spring-rabbit-test'
}

tasks.named('test') {
    useJUnitPlatform()
}
```

With a supported Spring Boot version for the Gradle release in use, this plugin and dependency management setup selects the Boot-managed dependency versions. In practice, also verify the **Gradle version supported by Spring Boot**, because not every Gradle release can run on every JDK or works with every Spring Boot plugin. If the project uses Gradle's native BOM (`platform(...)`) instead of `io.spring.dependency-management`, apply **one unified dependency management strategy**.

> Note when reading the example: Java toolchain 21 ensures the compiler uses JDK 21 when Gradle locates that toolchain, but the Gradle daemon and Gradle version still have their own JDK requirements. You cannot conclude a build will certainly succeed solely because a toolchain is configured.

## 6. Verifying the API with a Minimal Application

After selecting dependencies, testing a `String` send/receive flow helps catch classpath and configuration issues early. The example below demonstrates RabbitMQ's **default exchange**: the producer sends with a routing key equal to the queue name. You do not need to declare a custom direct exchange when routing solely to this queue.

### 6.1. Declaring a Durable Queue

```java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class MessagingConfig {
    @Bean
    Queue workQueue() {
        return QueueBuilder.durable("demo.jobs.q").build();
    }
}
```

### 6.2. Publisher

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
class JobPublisher {
    private final RabbitTemplate rabbitTemplate;

    JobPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    void enqueue(String jobId) {
        // Default exchange (""): routing key = queue name.
        rabbitTemplate.convertAndSend("", "demo.jobs.q", jobId);
    }
}
```

### 6.3. Consumer

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class JobConsumer {
    @RabbitListener(queues = "demo.jobs.q")
    void handle(String jobId) {
        System.out.println("Processing job " + jobId);
    }
}
```

The Spring Boot application needs a startup class annotated with `@SpringBootApplication` and a running RabbitMQ broker. Sample local connection configuration in `application.yml`:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: guest
    password: guest
```

RabbitMQ's default `guest` account is normally restricted to localhost connections; these credentials are **only suitable for local practice environments**. Production requires dedicated accounts, permissions, TLS, and separate secret management.

When the application connects to the broker and `RabbitAdmin` is properly configured, Spring AMQP can declare the queue bean; the publisher sends messages with `RabbitTemplate` and the listener consumes them. **Reading one message does not prove the system is fault-tolerant**: you still need to test ACKs, publisher confirms, returns, retries, dead-lettering, and connection-loss scenarios in later specialized lessons.

## 7. Inspecting the Versions Actually Used

Version numbers in `pom.xml` or `build.gradle` are only the starting point. The final resolved dependency graph determines which classes are loaded at runtime.

### 7.1. With Maven

On Windows PowerShell, you can use the project's Maven Wrapper:

```powershell
.\mvnw.cmd -version
.\mvnw.cmd dependency:tree
.\mvnw.cmd help:effective-pom
```

On Linux/macOS, use `./mvnw` instead of `.\mvnw.cmd`. Inspect `spring-boot`, `spring-core`, `spring-context`, `spring-rabbit`, `spring-amqp`, and `com.rabbitmq:amqp-client` in the dependency tree; look for unexpected multiple versions or a dependency forcing a version against the BOM.

### 7.2. With Gradle

```powershell
.\gradlew.bat --version
.\gradlew.bat dependencies --configuration runtimeClasspath
.\gradlew.bat dependencyInsight --dependency spring-rabbit --configuration runtimeClasspath
.\gradlew.bat dependencyInsight --dependency amqp-client --configuration runtimeClasspath
```

On Linux/macOS, use `./gradlew`. `dependencyInsight` is especially helpful when a library is upgraded or downgraded via a dependency constraint or direct override. Read the selection reason in the output rather than looking at a single `implementation` line and assuming the whole classpath is right.

### 7.3. Keeping a Verification Table Before Upgrading

| Item to Record | Example Information to Keep |
| --- | --- |
| Java build/runtime | JDK 21 for build; JDK 21 for deployment image |
| Spring Boot | Version from the parent or Boot Gradle plugin |
| Spring Framework | Actual versions of `spring-context` and `spring-core` in the dependency graph |
| Spring AMQP | Actual versions of `spring-rabbit` and `spring-amqp` |
| RabbitMQ Java Client | Version of `com.rabbitmq:amqp-client` |
| RabbitMQ broker | Versions in dev, staging, and production; queue types and features in use |
| Build tool | Maven/Gradle, wrapper version, Java version running the build |

Store this table in architecture docs or the upgrade pull request; it helps separate dependency changes from broker configuration changes.

## 8. Common Compatibility Errors

| Symptom | Suspected Cause | How to Approach |
| --- | --- | --- |
| `UnsupportedClassVersionError` | Classes were compiled with a newer Java than the runtime JDK. | Compare `java -version`, Java toolchain, compiler `release`, and base image. |
| `NoSuchMethodError`, `NoClassDefFoundError` | Mixing Spring Framework/Spring AMQP lines or inconsistent transitive dependencies. | Inspect the dependency graph, remove unnecessary overrides, and return to the Boot BOM-managed set. |
| `ClassNotFoundException` when running a listener | Missing starter/library or API package mismatch across major versions. | Check libraries on `runtimeClasspath` and review the APIs for the Spring line in use. |
| `javax.*` / `jakarta.*` errors | Legacy code or library incompatible with the Spring Boot 2 to 3 migration. | Audit source code and related libraries; use variants supporting Spring Framework 6/Jakarta. |
| `NoSuchBeanDefinitionException` for `RabbitTemplate` | Missing appropriate starter/auto-configuration or bean configuration disabled. | Check dependencies, the auto-configuration report, connection factory, and bean definitions. |
| `Connection refused` to `localhost:5672` | Broker not running, wrong host/port, container network, or TLS mismatch. | Check networking and connection settings; this is usually **not** a Spring version error. |
| `ACCESS_REFUSED` or authentication failure | Wrong username/password/vhost/permissions or `guest` account restriction. | Check broker accounts, vhosts, permissions, and environment configuration. |
| `PRECONDITION_FAILED` when declaring a queue | Queue already exists with different attributes (durable, arguments, queue type, etc.). | Compare queue definitions with the broker; plan a topology change instead of just changing dependencies. |
| Listener runs but message conversion fails | Payload/converter mismatch; serializer API changed during upgrade. | Verify content type, converter, type mapping, and message schema. |

### 8.1. Do Not Fix Errors by "Upgrading Spring AMQP to the Latest Version"

Suppose a Spring Boot 3.5.x project uses Spring AMQP 3.2.x and throws `NoSuchMethodError`. Adding:

```xml
<!-- Example of a risky override: do not apply as-is -->
<dependency>
    <groupId>org.springframework.amqp</groupId>
    <artifactId>spring-rabbit</artifactId>
    <version>4.0.0</version>
</dependency>
```

can create even deeper conflicts between the Spring AMQP major version and the Spring Framework version managed by Boot. A better investigation path is to inspect the dependency tree, identify which library introduced the wrong version, and realign with the BOM. If you need a feature from a new Spring AMQP major release, evaluate **upgrading the entire Spring Boot release line** accordingly.

## 9. Planning a Safe Upgrade

Changing the Spring AMQP version can affect components whose exact semantics are critical in production: `RabbitTemplate`, `@RabbitListener`, exchange/queue declarations, consumer ACKs, publisher confirms/returns, retries, dead-lettering, and converters.

### 9.1. Patch/Minor Upgrades Within the Same Line

1. Read the release notes and changelogs for Spring Boot, Spring AMQP, and the RabbitMQ Java Client.
2. Pick a specific Spring Boot version; update the parent/plugin in one coordinated step.
3. Resolve dependencies, compare the classpath before and after, and check overrides and stale dependencies.
4. Run end-to-end tests from publishing through listener execution, including error handling and connection recovery.
5. Deploy to staging with the **same RabbitMQ broker type, queue type, and topology** as production; monitor logs and metrics.

### 9.2. Major Upgrades: e.g., Boot 2.x → 3.x → 4.x

Do not treat a major upgrade as changing a single version line. Several areas must be audited:

- **Minimum JDK:** starting from Spring Boot 3, Java 17 or newer is required; verify server and container runtimes.
- **API namespace:** migrate `javax.*` to `jakarta.*` for relevant Java EE/Jakarta EE specs; audit third-party libraries as well.
- **Spring Framework and Spring AMQP:** deprecated/removed APIs, constructor/class/exception changes, and listener configuration changes.
- **Serialization/message converters:** check JSON changes, type headers, Jackson behavior, and payload compatibility for messages still sitting in queues.
- **Reliability features:** verify publisher confirm/return callbacks, retries, requeue, dead-lettering, and transactions; never assume default behavior stayed unchanged.
- **Observability:** check metrics/tracing, observation names or tags, and Micrometer integration if dashboards/alerts depend on them.

In systems with queued backlog messages, producers and consumers may run **different application versions** during a rolling deployment. Therefore, payload formats, schemas, and cross-version compatibility rules must be designed independently of upgrading Spring libraries.

### 9.3. Integration Testing to Confirm Actual Compatibility

A test that only boots an `ApplicationContext` can catch classpath errors, but it does not verify message delivery. Add tests against a real RabbitMQ instance in the test environment (such as a container for integration tests), focusing on:

| Scenario | Expected Outcome |
| --- | --- |
| Declare queue/exchange/binding, publish and consume a `String` | Listener receives the message on the expected queue/routing key. |
| Publish an unroutable message | Returns/alternate exchange work as configured when enabled. |
| Listener throws an exception | ACK/NACK, retry/requeue, and DLQ behavior match policy. |
| Consumer disconnects before ACK | Message can be redelivered; business logic avoids unintended duplicate side effects. |
| Broker disconnects and recovers | Connection recovery, listener restart, and readiness behave as designed. |
| Rolling rollout of two app versions | Old/new payloads are still read safely or rejected according to explicit policy. |

These tests both validate the **chosen version set** and lay the groundwork for reliable asynchronous operations. Outcomes also depend on broker configuration, queue type, and permissions; tests must reflect the real environment to be meaningful.

## 10. Three Selection Scenarios

### Scenario A: New Project with Java 21

The team wants to practice sending messages with `RabbitTemplate`, consuming with `@RabbitListener`, retries, and dead-lettering. The right approach is to select a supported Spring Boot line compatible with Java 21, use `spring-boot-starter-amqp`, and **keep Boot's dependency management intact**. The examples here use Boot 3.5.0 for illustration. When starting a real project, update to a safe patch release and verify the JDK, Gradle/Maven, and broker.

### Scenario B: Legacy Application on Java 8, Spring Boot 2.7

You cannot simply bump Spring AMQP to 3.x to get new APIs while remaining on Java 8 and Spring Framework 5.3. Plan an upgrade of the JDK and Spring Boot together with related libraries; until that upgrade happens, keep the compatible dependency set of the older branch and manage support/security risks under organizational policy.

### Scenario C: Wanting New APIs from Spring AMQP 4

Before adding a direct dependency, check whether that feature requires Spring Framework 7/Spring Boot 4 and how APIs and message converters change. If you choose a major upgrade, follow the migration guide, test producers and listeners against a real broker, and only then roll out to critical message-processing environments.

## 11. Version Selection Practice Exercises

**Exercise 1 – Read the dependency graph:** Create the sample Maven project from Section 4, run `dependency:tree`, and record the exact versions of `spring-core`, `spring-context`, `spring-rabbit`, `spring-amqp`, and `amqp-client`. Explain why you do not need to set `<version>` on each artifact.

**Exercise 2 – Distinguish two error types:** Try running the application while the RabbitMQ broker is stopped, then start the broker and send a message. Record the errors before/after and explain why `Connection refused` cannot be fixed by changing the Spring AMQP version.

**Exercise 3 – Assess major changes:** For a hypothetical Java 8/Spring Boot 2.7 project, write a checklist of prerequisites to move to Java 21/Spring Boot 3.5: Jakarta APIs, third-party libraries, listener configuration, converters, CI environment, broker, and handling older in-flight messages.

**Exercise 4 – Inspect a different BOM:** Pick another Spring Boot version suited to the project, inspect its official dependency management table, and compare the dependency tree with the previous version. Upgrade only as a compatible set, then re-run send/receive and error-handling tests.

### Self-Check Questions

1. Why is `spring-boot-starter-amqp` usually a better dependency choice than declaring `spring-rabbit` and `amqp-client` separately in a Spring Boot project?
2. If you compile with Java 21 but run on Java 17, what condition must hold for the application to start?
3. `spring-rabbit` is already managed by the Spring Boot BOM; when can overriding it trigger `NoSuchMethodError`?
4. How do Spring Boot 3.x and 4.x differ regarding the Spring Framework/Spring AMQP lines to consider?
5. A message is dead-lettered unexpectedly after a version upgrade: which classpath factors and broker/listener configurations will you inspect?

## 12. Official References When Finalizing Versions

- [Spring Boot – Build Systems and Dependency Management](https://docs.spring.io/spring-boot/reference/using/build-systems.html): how starters, plugins, and dependencies are managed per Boot release.
- [Spring Boot – Dependency Versions](https://docs.spring.io/spring-boot/appendix/dependency-versions/index.html): the managed versions table for the corresponding documentation branch; **make sure you are reading the right version**.
- [Spring AMQP – Reference Documentation](https://docs.spring.io/spring-amqp/reference/): APIs, listeners, publisher confirms, retries, and RabbitMQ interactions.
- [Spring Framework – Overview](https://docs.spring.io/spring-framework/reference/overview.html): Java requirements and orientation across Spring Framework lines.
- [RabbitMQ Documentation](https://www.rabbitmq.com/docs): broker, AMQP 0-9-1, queue types, reliability, and operations.

**Rule of thumb:** choose a **supported Spring Boot release line compatible with your JDK**, use the Spring Framework/Spring AMQP set managed by **that exact Boot version's BOM**, and then test against a real RabbitMQ broker and real business flows. Dependency compatibility is the starting point; delivery reliability still requires configuring ACKs, confirms, retries, dead-lettering, transactions, and observability.

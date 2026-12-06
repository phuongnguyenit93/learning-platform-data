# Adding spring-boot-starter-amqp and Managing Dependency Versions

## Learning Objectives

In the **Spring Boot and topology** module, learners build an asynchronous messaging system with RabbitMQ: declaring exchanges, queues, and bindings, sending and receiving messages with Spring AMQP, and then extending it with publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, security, and operations. An important preparatory step is **choosing the right starter and letting a single mechanism manage the versions of compatible libraries**.

After this lesson, you will be able to:

1. Understand the relationship between the Spring Boot starter, Spring AMQP, RabbitMQ Java Client, the BOM, and build plugins.
2. Add dependencies via Maven or Gradle matching the exact **Spring Boot version** and **AMQP protocol**.
3. Use the Spring Boot parent/BOM to manage versions consistently without pinning versions for individual transitive dependencies.
4. Inspect the dependency tree and diagnose missing beans, classpath conflicts, or starter changes during upgrades.
5. Verify that dependencies work using `RabbitTemplate` and RabbitMQ AMQP 0-9-1 topology configuration.

> **Important change on 19/11/2026:** Spring Boot **4.2.0** switched `spring-boot-starter-amqp` to **generic AMQP 1.0**. For RabbitMQ applications using **AMQP 0-9-1** with the familiar `RabbitTemplate`, `@RabbitListener`, and exchanges/queues/bindings, from Boot **4.2+ you must use `spring-boot-starter-rabbitmq`**. On Boot **3.x and 4.0–4.1**, the right starter name remains `spring-boot-starter-amqp`. See the [Spring Boot 4.2 Release Notes](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-4.2-Release-Notes) and the [current AMQP documentation](https://docs.spring.io/spring-boot/reference/messaging/amqp.html).

## 1. What Does the Starter Pull Into the Application?

```mermaid
flowchart TD
    A["Spring Boot application<br/>RabbitTemplate, @RabbitListener, topology beans"] --> B["RabbitMQ AMQP 0-9-1 starter<br/>name depends on Boot version"]
    B --> C["Spring AMQP<br/>spring-rabbit + spring-amqp"]
    C --> D["RabbitMQ Java Client<br/>com.rabbitmq:amqp-client"]
    D --> E["RabbitMQ broker"]
    F["Spring Boot BOM<br/>spring-boot-dependencies"] -.-> B
    F -.-> C
    F -.-> D
```

| Component | Responsibility | Need to declare version manually? |
| --- | --- | --- |
| Spring Boot starter | Groups dependencies needed for a feature and activates auto-configuration when conditions match | Usually no, if Spring Boot BOM is present |
| `spring-amqp` | AMQP abstraction model, `Queue`, `Exchange`, `Binding` objects | Managed by BOM |
| `spring-rabbit` | RabbitMQ 0-9-1 integration, `RabbitTemplate`, listener containers, `RabbitAdmin` | Managed by BOM |
| `com.rabbitmq:amqp-client` | Low-level Java client, connections, channels, publish/consume | Usually pulled in by starter and managed by BOM |
| `spring-boot-dependencies` (BOM) | Catalog of compatible versions curated by Spring Boot | Selected according to the Spring Boot branch in use |
| Maven/Gradle build plugin | Builds, runs, and packages the application | Kept compatible with the Spring Boot branch |

**The starter does not install a RabbitMQ broker.** The broker is an independent service that must be running and granted permissions; a successful build only proves dependencies can be resolved and compiled, not that messages can be sent or received.

## 2. Choosing by Version and Protocol

| Spring Boot | If using `RabbitTemplate` and RabbitMQ AMQP 0-9-1 | What does `spring-boot-starter-amqp` mean? |
| --- | --- | --- |
| **3.x** | `org.springframework.boot:spring-boot-starter-amqp` | Classic RabbitMQ starter |
| **4.0.x – 4.1.x** | `org.springframework.boot:spring-boot-starter-amqp` | Still the classic RabbitMQ starter |
| **4.2.0+** | **`org.springframework.boot:spring-boot-starter-rabbitmq`** | Switched to **generic AMQP 1.0** |

With Spring Boot 4.2+, three starters serve three distinct use cases:

| Need | Starter |
| --- | --- |
| Traditional RabbitMQ **AMQP 0-9-1**, with `RabbitTemplate`, `@RabbitListener` | `spring-boot-starter-rabbitmq` |
| RabbitMQ-specific **AMQP 1.0** | `spring-boot-starter-amqp-rabbitmq` |
| Generic **AMQP 1.0** across compatible brokers | `spring-boot-starter-amqp` |

The name `spring-boot-starter-amqp` in the lesson title comes from the familiar convention of Spring Boot 3.x/4.0–4.1. **Do not copy this dependency verbatim into a Boot 4.2+ project** if you want to use `RabbitTemplate`. Always consult the right documentation branch: [Spring Boot 4.0 AMQP](https://docs.spring.io/spring-boot/4.0/reference/messaging/amqp.html) or [Spring Boot AMQP (latest)](https://docs.spring.io/spring-boot/reference/messaging/amqp.html).

## 3. Maven Configuration with Spring Boot Parent

### Spring Boot 3.x: Adding `spring-boot-starter-amqp`

The minimal `pom.xml` example below uses **Spring Boot 3.5.0** to illustrate configuration for the older branch. For new projects, use a patch release chosen by your organization within a supported branch; the version number here only fixes the behavior shown in the example.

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
    <artifactId>orders-messaging</artifactId>
    <version>0.0.1-SNAPSHOT</version>

    <properties>
        <java.version>17</java.version>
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

Notice the starter **has no `<version>`**. `spring-boot-starter-parent` brings in dependency management from `spring-boot-dependencies`, so Maven picks compatible versions managed by Spring Boot. Do not pin versions of `spring-rabbit` or `amqp-client` copied from an article for another branch.

### Spring Boot 4.2+: Replacing with `spring-boot-starter-rabbitmq`

If the same application wants to continue using RabbitMQ **AMQP 0-9-1** on Boot 4.2.0, the part to change in the POM is:

```xml
<parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>4.2.0</version>
    <relativePath/>
</parent>

<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-rabbitmq</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

This is a **snippet**, not a complete `pom.xml` file: the project's `groupId`, `artifactId`, `version`, plugins, and Java version must still be declared/coordinated properly. Do not put both `<parent>` blocks into the same POM. Changing the starter is mandatory when upgrading from Boot 4.1 to 4.2 while keeping the AMQP 0-9-1 protocol.

## 4. Maven BOM When the Project Uses a Custom Parent

A project may inherit from an internal Maven parent and cannot also use `spring-boot-starter-parent` because each module has only one parent. In that case, import the BOM into `dependencyManagement`:

```xml
<properties>
    <spring-boot.version>4.2.0</spring-boot.version>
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
        <artifactId>spring-boot-starter-rabbitmq</artifactId>
    </dependency>
</dependencies>
```

**Distinguish the two parts:**

- `dependencyManagement` specifies **which version will be chosen if a dependency appears**; it **does not automatically add** JARs to the application. You still must declare the starter in `dependencies`.
- Importing the BOM does not automatically manage **all Maven plugins and build settings** like the Spring Boot parent does. With an enterprise parent, manage the Maven compiler, resources, test, and Spring Boot Maven plugins according to your chosen build policy.

If the project uses Boot 3.x/4.0–4.1, change `spring-boot.version` to the corresponding version **and** change the artifact to `spring-boot-starter-amqp`. The BOM of that branch must stay aligned with the starter of the same branch.

## 5. Gradle: Two Ways to Manage Dependencies

### Option A — Groovy DSL with the `dependency-management` Plugin

Example `build.gradle` for **Spring Boot 4.2.0 + RabbitMQ AMQP 0-9-1**:

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '4.2.0'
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
    implementation 'org.springframework.boot:spring-boot-starter-rabbitmq'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
}

tasks.named('test') {
    useJUnitPlatform()
}
```

When using the `io.spring.dependency-management` plugin together with the Spring Boot Gradle plugin, Spring Boot automatically imports the BOM matching the Boot plugin version. Therefore, dependencies managed by the BOM do not need an explicit version.

For **Spring Boot 3.x or 4.0–4.1** projects, the dependency must be:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-amqp'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
}
```

At the same time, you must use the `org.springframework.boot` Gradle plugin version from the corresponding branch, rather than just swapping the artifact while keeping plugin 4.2.

### Option B — Kotlin DSL with Gradle Native BOM

Gradle supports Maven BOMs directly via `platform(...)`, without needing `io.spring.dependency-management`:

```kotlin
plugins {
    java
    id("org.springframework.boot") version "4.2.0"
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
    // Use the exact BOM tied to the Spring Boot Gradle plugin version.
    implementation(
        platform(
            org.springframework.boot.gradle.plugin.SpringBootPlugin.BOM_COORDINATES
        )
    )
    testImplementation(
        platform(
            org.springframework.boot.gradle.plugin.SpringBootPlugin.BOM_COORDINATES
        )
    )

    implementation("org.springframework.boot:spring-boot-starter-rabbitmq")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
}

tasks.test {
    useJUnitPlatform()
}
```

Gradle's native BOM affects the dependency configurations where the platform is declared, or configurations linked through `extendsFrom`. For clarity, the example places `platform` on both `implementation` and `testImplementation`. According to the [official guide](https://docs.spring.io/spring-boot/gradle-plugin/managing-dependencies.html), the `dependency-management` plugin supports overrides via properties, while the native BOM is generally lighter and faster.

| Mechanism | Usage | Things to remember |
| --- | --- | --- |
| `io.spring.dependency-management` | Imports BOM automatically when used with the Spring Boot plugin | Requires an extra plugin; supports property overrides |
| Gradle `platform(...)` | Brings BOM into the needed Gradle configurations | Does not apply automatically to every configuration; requires understanding dependency constraints |

You do not need to apply both mechanisms in a simple example. `enforcedPlatform(...)` can force versions more aggressively, but easily causes unwanted side effects in multi-module projects; only use it after evaluating the actual root cause.

## 6. Principles for Consistent Version Management

Spring Boot provides the `spring-boot-dependencies` BOM curated and tested per release. The BOM manages the set of Spring AMQP, RabbitMQ Java Client, Spring Framework, Jackson, logging, and many other libraries.

```text
Recommended:
  Spring Boot 4.2.0
    -> spring-boot-dependencies 4.2.0
       -> spring-boot-starter-rabbitmq (no explicit version)
       -> spring-rabbit and spring-amqp (BOM-managed)
       -> com.rabbitmq:amqp-client (BOM-managed)

Avoid:
  Boot 4.2.0
    + starter-rabbitmq forced to 4.0.x
    + spring-rabbit pinned to an incompatible release
    + amqp-client version copied from an old tutorial
```

**The BOM manages versions, but it is not immutable:** Maven may prioritize direct declarations or another dependency management block; Gradle runs version resolution when conflicting constraints meet. Therefore, always inspect **resolved dependencies** rather than drawing conclusions just by reading the build file.

Recommended workflow:

1. Choose the target Spring Boot version, and identify the JDK, Maven/Gradle plugins, and organization-supported branch.
2. Select the starter by **protocol** and Spring Boot version (note the 4.2 change).
3. Avoid specifying versions for starters and libraries already covered by the Spring Boot BOM.
4. If a security advisory requires upgrading `amqp-client` before a Spring Boot patch release arrives, document the reason, verify compatibility with Spring AMQP, run integration tests, and assess the impact of the override.
5. Whenever possible, prefer upgrading the Spring Boot patch version to receive a set of dependencies tested together.
6. For production builds requiring reproducibility, consider dependency locking and a review process for transitive dependency changes.

**Do not confuse different version lines:** Spring Boot, Spring AMQP, RabbitMQ Java Client, and the RabbitMQ **broker** have independent release lifecycles. Support for quorum queues, streams, TLS, and broker features also depends on the RabbitMQ version/configuration; see [RabbitMQ Versions](https://www.rabbitmq.com/docs/versions).

## 7. Inspecting Actual Resolved Dependencies

### Maven

```bash
# Print dependency tree focusing on Spring Boot, Spring AMQP, and RabbitMQ.
./mvnw dependency:tree -Dincludes=org.springframework.boot,org.springframework.amqp,com.rabbitmq

# Inspect the POM after parent inheritance and dependency management.
./mvnw help:effective-pom

# Run the project build/tests.
./mvnw test
```

If using PowerShell on Windows, the wrapper command is `.\mvnw.cmd`. If no wrapper is present, use the installed Maven (`mvn`). In the dependency tree, verify that the AMQP 0-9-1 branch contains `spring-rabbit` and `com.rabbitmq:amqp-client`, and is not pulled to an unexpected version by another dependency.

### Gradle

```bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency spring-rabbit --configuration runtimeClasspath
./gradlew dependencyInsight --dependency amqp-client --configuration runtimeClasspath
./gradlew test
```

In PowerShell on Windows, use `.\gradlew.bat`. `dependencyInsight` shows which version was selected and why, helping locate constraints, BOMs, or dependencies forcing a version. Check `testRuntimeClasspath` if errors only occur when running tests.

**Identify the right starter:** Boot 4.2 has both `spring-boot-starter-amqp` and `spring-boot-starter-rabbitmq`, but they serve **AMQP 1.0** and **AMQP 0-9-1** respectively. Seeing only the word `amqp` in the dependency tree is not enough to conclude the application has `RabbitTemplate`.

## 8. Building a Spring Boot Example to Verify Dependencies

With the right AMQP 0-9-1 starter for your branch, Spring Boot auto-configures `ConnectionFactory` and `RabbitTemplate` unless overridden by user-defined beans. Spring AMQP lets you declare queues, exchanges, and bindings as beans; `RabbitAdmin` can declare topology beans to the broker through Spring AMQP's declaration mechanism.

### Configuring the RabbitMQ Connection

Example `application.yml` for a lab environment:

```yaml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    username: ${RABBITMQ_USERNAME:guest}
    password: ${RABBITMQ_PASSWORD:guest}
    virtual-host: /
```

The default `guest/guest` credentials are usually only allowed over loopback. For Docker, remote hosts, or production, use dedicated users/vhosts with least-privilege permissions; never hardcode real passwords in source code.

### Declaring Topology

```java
package com.example.messaging;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderTopology {
    public static final String EXCHANGE = "orders.events";
    public static final String QUEUE = "orders.created.q";
    public static final String ROUTING_KEY = "orders.created";

    @Bean
    DirectExchange ordersExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue ordersQueue() {
        return QueueBuilder.durable(QUEUE).build();
    }

    @Bean
    Binding ordersBinding(Queue ordersQueue,
                          DirectExchange ordersExchange) {
        return BindingBuilder.bind(ordersQueue)
                .to(ordersExchange).with(ROUTING_KEY);
    }
}
```

`DirectExchange` routes by exact routing key match. `durable=true` preserves the topology declaration across restarts, but does not by itself guarantee every message is stored persistently. If the broker already has an exchange/queue with the same name but different parameters, declaration can fail with `PRECONDITION_FAILED`; use dedicated names in a learning environment.

### Publishing with `RabbitTemplate`

```java
package com.example.messaging;

import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderEventPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderEventPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publishCreated(String orderId) {
        rabbitTemplate.convertAndSend(
                OrderTopology.EXCHANGE,
                OrderTopology.ROUTING_KEY,
                "OrderCreated:" + orderId);
    }
}
```

Compiling the code above shows that the **Spring AMQP API and auto-configuration** are present in the expected form. To verify it in practice, start a lab RabbitMQ broker, call `publishCreated("DH-42")` from an integration test/test endpoint, verify the message arrives in the queue, and verify a consumer can read it. A normal return from `convertAndSend` does **not** mean the consumer processed the message successfully.

Adding the starter is only the programming foundation. Publisher confirms, returns, acks, prefetch, retry/backoff, DLX, quorum queues, security, and monitoring all require separate design and configuration. Do not assume the starter automatically provides exactly-once delivery or prevents duplicate side effects.

## 9. Spring Boot 4.1 → 4.2 Upgrade Checklist

Suppose a project currently uses:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

To **continue using RabbitMQ AMQP 0-9-1** when upgrading:

1. Update the Spring Boot parent/BOM and build plugin to the chosen 4.2 version.
2. **Replace `spring-boot-starter-amqp` with `spring-boot-starter-rabbitmq`**; remove the generic AMQP 1.0 starter if the application does not need it.
3. Check Spring Boot **auto-configuration** imports: the `spring-boot-amqp` module changed to `spring-boot-rabbitmq`; package `org.springframework.boot.amqp` changed to `org.springframework.boot.rabbitmq`. Spring Rabbit APIs like `org.springframework.amqp.rabbit.core.RabbitTemplate` belong to a different library.
4. Keep **`spring.rabbitmq.*`** connection properties for the classic branch as specified in the Spring Boot 4.2 documentation.
5. Check the dependency tree / effective POM or `dependencyInsight`; remove old Spring AMQP/`amqp-client` overrides that no longer have a valid reason.
6. Run integration tests against a lab broker: declare exchange/queue/binding, publish, route, confirms, consume, and retry/dead-letter if used.
7. Watch for classpath and auto-configuration errors during staging tests; add tests for custom configurations.

Do not perform a "version upgrade" by simply changing `4.1` to `4.2` while keeping the old starter: **the dependency name did not change, but its purpose did**.

## 10. Common Errors

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| Boot 4.2 does not create `RabbitTemplate` or `@RabbitListener` does not work as expected | Still using `spring-boot-starter-amqp`, which is now generic AMQP 1.0 | Use `spring-boot-starter-rabbitmq` for classic |
| Maven reports missing starter version | Not inheriting Boot parent or importing BOM | Use the parent or import `spring-boot-dependencies` |
| Gradle fails to resolve dependency version | BOM/platform not applied to the relevant configuration or missing Maven Central | Check platform/plugin and `repositories` |
| `ClassNotFoundException` or `NoSuchMethodError` | Overrode libraries away from BOM versions or conflicting dependencies | Analyze effective POM/`dependencyInsight`, align versions |
| `RabbitTemplate` exists but cannot connect to RabbitMQ | Broker stopped, wrong host/port/user/vhost, missing permissions, or wrong TLS | Check `spring.rabbitmq.*` and broker logs |
| Topology beans exist but queue is not created | Broker not connected, missing permissions, or resource already exists with incompatible parameters | Check `RabbitAdmin`, permissions, and topology definitions |
| Compiles successfully but queue has no messages | Wrong routing key/binding, or confirms/returns not handled | Check broker, topology, and publish outcome |
| Code imports break after Boot 4.2 upgrade | Auto-config classes belonged to the old Spring Boot AMQP package | Update according to Spring Boot 4.2 release notes |
| App accidentally uses two starters for two protocols | Copied dependencies from multiple guides across different branches | Identify target protocol and inspect dependency tree |

## 11. Hands-On Exercises

**Exercise 1 — Legacy branch Maven:** Create a Spring Boot 3.x project with `spring-boot-starter-amqp`. Run `dependency:tree` and confirm `spring-rabbit` and `amqp-client` are present without declaring versions directly.

**Exercise 2 — Boot 4.2 Maven:** Create a project with `spring-boot-starter-rabbitmq`. Compile `OrderTopology` and `OrderEventPublisher` from Section 8. Explain why the same project using `spring-boot-starter-amqp` carries a different AMQP meaning.

**Exercise 3 — BOM and parent:** Compare using the Spring Boot parent vs. an internal parent + BOM import. State which part manages library versions and which part manages plugins and build configuration.

**Exercise 4 — Gradle:** Use `platform(BOM_COORDINATES)` in `build.gradle.kts`; run `dependencyInsight --dependency spring-rabbit` and `--dependency amqp-client`. Record the resolved versions and constraint sources.

**Exercise 5 — Connecting to a lab broker:** Configure `spring.rabbitmq.*`, create an exchange/queue/binding, and send an `OrderCreated:DH-42`. Inspect the queue via a consumer or RabbitMQ Management UI.

**Exercise 6 — Upgrade scenario:** Take a Boot 4.1 POM with `spring-boot-starter-amqp` and migrate it to Boot 4.2 **while still using AMQP 0-9-1**. Point out the mandatory starter change and the checks required before deployment.

### Completion Criteria

- [ ] Clearly distinguish the meaning of `spring-boot-starter-amqp` before and after Spring Boot 4.2.
- [ ] Select the correct starter for the protocol and Spring Boot version.
- [ ] Manage dependencies via parent/BOM without mixing Spring AMQP and client versions manually.
- [ ] Verify resolved versions using dependency tree / `dependencyInsight`.
- [ ] Compile topology and a publisher using `RabbitTemplate`.
- [ ] Run against a lab broker to distinguish a successful build from successful publish/consume.

## Self-Check Questions

1. Why couldn't Spring Boot 4.2 keep `spring-boot-starter-amqp` unchanged if an application needs the classic `RabbitTemplate`?
2. When should `spring-boot-starter-amqp-rabbitmq` be used instead of `spring-boot-starter-rabbitmq`?
3. Why does having the starter not mean the RabbitMQ broker is already running?
4. How does Maven `dependencyManagement` differ from `dependencies`? Does importing the BOM automatically add `spring-rabbit`?
5. How does using `spring-boot-starter-parent` differ from importing the BOM in a POM with an internal parent?
6. Does the Spring Boot BOM guarantee zero version conflicts? Why do you still need to inspect the dependency tree?
7. When should you override `amqp-client` separately, and what testing is required?
8. Why does `RabbitTemplate.convertAndSend(...)` not guarantee that the consumer has finished processing?

## References

- [Spring Boot 4.2 Release Notes — AMQP 0.9 Support Moved](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-4.2-Release-Notes)
- [Spring Boot AMQP — distinguishing AMQP 0-9-1 and 1.0](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
- [Spring Boot 4.0 AMQP — starter prior to renaming](https://docs.spring.io/spring-boot/4.0/reference/messaging/amqp.html)
- [Spring Boot — Build Systems and Dependency Management](https://docs.spring.io/spring-boot/reference/using/build-systems.html)
- [Spring Boot Gradle Plugin — Managing Dependencies](https://docs.spring.io/spring-boot/gradle-plugin/managing-dependencies.html)
- [Spring AMQP — Reference Documentation](https://docs.spring.io/spring-amqp/reference/)
- [RabbitMQ — Versions](https://www.rabbitmq.com/docs/versions)

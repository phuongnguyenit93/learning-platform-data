# Cross-Checking Spring Boot, Spring AMQP, Java Client, and RabbitMQ Broker During Upgrades

An application using `RabbitTemplate`, `@RabbitListener`, exchanges, queues, and bindings can run stably for years and then suddenly fail after an upgrade: the application fails to start with a `NoSuchMethodError`, the message converter reads JSON differently than before, the listener retries incorrectly, or the broker rejects a queue declaration. Sometimes these four failures are lumped together as **"Spring AMQP is incompatible with the new RabbitMQ"**, even though they belong to **completely different layers**.

In the **Upgrades and Compatibility** chapter of **SPRING_AMQP**, this lesson provides a method to simultaneously cross-check **Spring Boot, Spring AMQP, RabbitMQ Java client, and RabbitMQ broker**. The goal is to select a consistent dependency set, identify AMQP 0-9-1/AMQP 1.0 differences, plan a safe upgrade, and preserve guarantees for publisher confirms, consumer acknowledgements, retry, dead-lettering, and system observability.

**Lesson scope:** focuses on RabbitMQ integration using `RabbitTemplate` and `@RabbitListener` (the familiar AMQP 0-9-1 path), while explicitly pointing out the AMQP 1.0 and RabbitMQ Streams branches for comparison. Version examples serve as **reference milestones based on official documentation as of November 26, 2026**, not arbitrary version-pairing rules for the future; always re-verify the documentation pinned to the **exact release to be deployed**.

## 1. Four Layers to Check Separately

```mermaid
flowchart TD
    J["Application runtime JDK + build tool"]
    BOOT["Spring Boot and dependency management/BOM"]
    AMQP["Spring AMQP: spring-rabbit, spring-amqp"]
    CLIENT["RabbitMQ Java AMQP 0-9-1 client: com.rabbitmq:amqp-client"]
    PROTO["AMQP 0-9-1 protocol + TCP/TLS"]
    BROKER["RabbitMQ broker version"]
    ERLANG["Erlang/OTP and broker OS/container"]
    J --> BOOT --> AMQP --> CLIENT --> PROTO --> BROKER
    ERLANG --> BROKER
```

| Layer | Who Manages It? | Role | Common Compatibility Issues |
|---|---|---|---|
| **Java/JDK** | Application build and runtime | Runs Spring Boot/Spring AMQP | `UnsupportedClassVersionError`, missing module/JDK API |
| **Spring Boot** | Plugin/parent/BOM and auto-configuration | Manages library set, configuration properties, Actuator | Auto-config changes, misaligned dependencies, renamed starters |
| **Spring AMQP** | `org.springframework.amqp` | `RabbitTemplate`, `RabbitAdmin`, listener containers, converters, retry | API changed/removed, different listener behavior |
| **RabbitMQ Java client** | `com.rabbitmq:amqp-client` | Connection/channel, `basic.publish`, `basic.consume`, AMQP 0-9-1 protocol | `NoSuchMethodError`, timeout/recovery/confirm behavior |
| **RabbitMQ broker** | Infrastructure/Operator team | Exchange, queue, binding, routing, confirms, policies, DLX | Queue type/feature flag changes, topology rejected |
| **Erlang/OTP** | Broker operations team | Runtime foundation of the RabbitMQ server | Broker fails to start or invalid cluster upgrade |

**Key point:** The Java client here is a **library running inside the application JVM**, whereas Erlang/OTP is the runtime of the **RabbitMQ broker**. Changing the service's JDK does not automatically change Erlang and vice versa.

There is no single "RabbitMQ version" for the entire stack. A Spring Boot 3.x application can connect to a newer-generation broker over AMQP 0-9-1 if the features it uses are still supported by the broker. However, **a successful TCP connection does not prove that all queue types, retries, bindings, topology migrations, and error-handling policies are compatible**.

## 2. Choosing the Right Spring Boot – Spring AMQP Generation

Spring Boot manages dependency versions tested together through its BOM. First, identify the **Boot version in use**, then read the **Managed Dependency Coordinates** table for that exact version.

### Reference Milestones from Pinned Documentation

| Spring Boot Branch | Spring AMQP in Sample BOM | Corresponding Spring Framework | RabbitMQ AMQP 0-9-1 Starter | Notes |
|---|---|---|---|---|
| **3.5.x** (e.g., docs 3.5.16) | **3.2.x** (docs 3.2.12) | **6.2.x** | `spring-boot-starter-amqp` | Boot 3 generation, familiar Jackson 2 APIs |
| **4.0.x** (e.g., docs 4.0.10) | **4.0.x** (docs 4.0.7) | **7.0.x** | `spring-boot-starter-amqp` in docs 4.0 | Boot 4 moves to Spring Framework 7 |
| **4.2.x** (docs 4.2.0) | **4.2.x** (docs 4.2.0) | **7.1.x** | **`spring-boot-starter-rabbitmq`** | Separates AMQP 1.0 and RabbitMQ 0-9-1 starters |

The specific values in the table are **examples of a published release set**, and do not imply that all Boot 3.5 patches are only compatible with one exact Spring AMQP patch. When upgrading, check the **BOM of the target Boot patch**, rather than manually pairing two cells from the table.

Reference sources:

- [Spring Boot 3.5 — Managed Dependency Coordinates](https://docs.spring.io/spring-boot/3.5/appendix/dependency-versions/coordinates.html)
- [Spring Boot 4.0 — Managed Dependency Coordinates](https://docs.spring.io/spring-boot/4.0/appendix/dependency-versions/coordinates.html)
- [Spring Boot 4.2 — Managed Dependency Coordinates](https://docs.spring.io/spring-boot/appendix/dependency-versions/coordinates.html)
- [Spring AMQP 4.0 — What’s New](https://docs.spring.io/spring-amqp/reference/4.0/whats-new.html)

### Avoiding Starter Name Confusion in Boot 4.2

In **Spring Boot 4.2** documentation, three options are clearly separated:

| Starter | Protocol | API/Orientation Type |
|---|---|---|
| `spring-boot-starter-amqp` | **General AMQP 1.0** | `AmqpClient` / `@AmqpListener` with vendor-neutral support |
| `spring-boot-starter-amqp-rabbitmq` | **RabbitMQ-specific AMQP 1.0** | RabbitMQ AMQP 1.0 client |
| **`spring-boot-starter-rabbitmq`** | **AMQP 0-9-1** | `RabbitTemplate`, `@RabbitListener`, classic Spring Rabbit integration |

**Upgrade warning:** Do not copy the `spring-boot-starter-amqp` dependency verbatim from a Boot 3.5 project into Boot 4.2 and assume it still provides the AMQP 0-9-1 stack. The starter name may exist, but **its meaning has changed**. When moving to Boot 4.2, verify that the starter for `RabbitTemplate` is `spring-boot-starter-rabbitmq` per the target version's documentation.

Documentation:

- [Spring Boot 3.5 — AMQP](https://docs.spring.io/spring-boot/3.5/reference/messaging/amqp.html)
- [Spring Boot 4.0 — AMQP](https://docs.spring.io/spring-boot/4.0/reference/messaging/amqp.html)
- [Current Spring Boot — AMQP](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)

**Remember:** Starter naming is a **Spring Boot auto-configuration and packaging** issue, not evidence that the RabbitMQ broker stopped understanding the old protocol.

## 3. Distinguishing Three Easily Confused "Java Clients" When Reading Dependencies

The name "RabbitMQ Java client" can refer to very different libraries and protocols.

| Scenario | Library/API Group | Protocol | When to Use |
|---|---|---|---|
| Traditional Spring `RabbitTemplate` and `@RabbitListener` | `org.springframework.amqp:spring-rabbit` + `com.rabbitmq:amqp-client` | **AMQP 0-9-1** | Exchanges, queues, bindings, publish/consume with Spring Rabbit |
| Dedicated RabbitMQ AMQP 1.0 client | `com.rabbitmq.client:amqp-client` and the matching Spring module | **AMQP 1.0** | RabbitMQ AMQP 1.0 features |
| RabbitMQ Streams native protocol | `com.rabbitmq:stream-client` and `spring-rabbit-stream` integration when used | **Stream protocol** | Streams/super streams, offsets, and specific throughput needs |

In particular, **`com.rabbitmq:amqp-client` is not the same Maven coordinate as `com.rabbitmq.client:amqp-client`**. They belong to two different protocols even though the artifact names look similar.

AMQP 1.0 **is not a minor-version "wire upgrade" of AMQP 0-9-1**. Switching to 1.0 requires re-evaluating APIs, message encoding, settlement/ack semantics, and interoperability; not just changing a client version number.

RabbitMQ 4.x brokers still support AMQP 0-9-1 alongside AMQP 1.0. Therefore, **upgrading the broker to 4.x does not automatically force `RabbitTemplate` applications to migrate to AMQP 1.0**. Deciding to switch protocols is a separate migration project from upgrading server patches.

Sources:

- [RabbitMQ — Java Client Libraries](https://www.rabbitmq.com/client-libraries/java-versions)
- [RabbitMQ — Supported Protocols](https://www.rabbitmq.com/docs/protocols)
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)

## 4. Dependency Management: Let the Boot BOM Choose First

The lowest-risk principle for a Spring Boot application is:

1. Choose a Spring Boot release **supported by your organization**.
2. Use the corresponding plugin/parent/BOM to manage Spring Framework and Spring AMQP.
3. Add the appropriate functional starter, and **do not manually pin `spring-rabbit` or `amqp-client` versions** unless there is a specific reason.
4. Inspect the **actual resolved dependency graph** before building/deploying; do not just read `build.gradle` or `pom.xml`.
5. If you must override a library due to a CVE, verify compatibility, support terms, and integration tests before approving.

### 4.1. Gradle for Boot 3.5.x (Illustrative)

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '3.5.16'
    id 'io.spring.dependency-management' version '1.1.7'
}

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
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.amqp:spring-rabbit-test'
}
```

Do not override Boot 3.5 with `implementation 'org.springframework.amqp:spring-rabbit:4.0.x'` just to use a new API. Spring AMQP 4.x belongs to the Spring Framework 7 generation, while Boot 3.5 manages Framework 6.2; mixing them risks bytecode, API, and auto-config errors.

### 4.2. Gradle for Boot 4.2.x, Still Using `RabbitTemplate`

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '4.2.0'
    id 'io.spring.dependency-management' version '1.1.7'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}

repositories {
    mavenCentral()
}

dependencies {
    // AMQP 0-9-1, for RabbitTemplate / @RabbitListener.
    implementation 'org.springframework.boot:spring-boot-starter-rabbitmq'
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.amqp:spring-rabbit-test'
}
```

`Java 21` is an **LTS JDK choice for the example**, not the minimum requirement for every Boot 4.2 application; Boot 4.2 states a minimum Java level of **17**. You must also verify Gradle/Maven versions, CI JDK, container runtime, and third-party libraries.

**These snippets are version-management examples and have not been built in this lesson.** For a real project, use Spring Initializr or an approved build setup for the exact target Boot patch; do not blindly reuse an old dependency-management plugin version indefinitely.

### 4.3. Maven with Spring Boot Parent

Illustrative example for the Boot 3.5 branch:

```xml
<parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>3.5.16</version>
    <relativePath/>
</parent>

<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-amqp</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.amqp</groupId>
        <artifactId>spring-rabbit-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

If upgrading the parent to Boot 4.2, also change the AMQP 0-9-1 starter to `spring-boot-starter-rabbitmq`. Do not pin child versions arbitrarily, as doing so can defeat the benefits of the BOM.

## 5. Inspecting the Resolved Dependency Graph

Code may compile locally but fail in CI if multiple versions of the same library are pulled in by different dependencies. Common symptoms include:

- `NoSuchMethodError`, `NoClassDefFoundError` when Spring initializes `RabbitTemplate` or containers.
- One module using a new `spring-rabbit` while `spring-amqp`/`spring-core` remain old.
- `amqp-client` overridden to a version not tested with the active Spring AMQP release.
- Both Jackson 2 and Jackson 3 present, with the wrong converter/import/polymorphic policy branch used.
- Retry or tracing plugins no longer applying due to API changes.

### Gradle Commands (Run in a Real Project)

```bash
./gradlew dependencies --configuration runtimeClasspath

./gradlew dependencyInsight \
  --dependency spring-rabbit \
  --configuration runtimeClasspath

./gradlew dependencyInsight \
  --dependency amqp-client \
  --configuration runtimeClasspath

./gradlew dependencyInsight \
  --dependency spring-core \
  --configuration runtimeClasspath
```

### Maven Commands

```bash
mvn dependency:tree -Dincludes=org.springframework.amqp
mvn dependency:tree -Dincludes=com.rabbitmq
mvn dependency:tree -Dincludes=org.springframework
```

You do not need to inspect **every dependency** when troubleshooting a specific incident. Prioritize verifying these exact coordinates:

```text
org.springframework.boot:...
org.springframework:spring-core, spring-context, ...
org.springframework.amqp:spring-amqp
org.springframework.amqp:spring-rabbit
com.rabbitmq:amqp-client                   # AMQP 0-9-1
com.rabbitmq:stream-client                 # if using Streams
com.rabbitmq.client:amqp-client            # if using dedicated AMQP 1.0 client
```

**Inspect `runtimeClasspath`, not just `compileClasspath`.** A `dependencyInsight` output showing a different version at runtime can explain errors that only appear when the container starts.

## 6. Java Runtime, Spring Framework, and Jakarta

Upgrading Spring Boot does not just update AMQP. It brings along the Spring Framework ecosystem, Jackson, Micrometer, retry, and data-access libraries.

### Relevant Milestones

- **Spring Boot 3.x:** built on Spring Framework 6 and Jakarta EE APIs; 3.5.x uses Spring Framework 6.2.x. The Java baseline for Boot 3 is **17+**.
- **Spring Boot 4.x:** based on Spring Framework 7; Boot 4.2 documentation requires Java **17 or higher**, though you must also check JDK vendor support policies and bundled libraries.
- **Spring AMQP 4.x:** belongs to the Spring Framework 7 generation, with changes to null-safety APIs, converters, and retry mechanisms compared to 3.x.

Do not upgrade the Spring AMQP major version first and check the JDK last. When upgrading a project from Boot 2/Java 8–11, this may be a **multi-step** migration: JDK → Boot 3/Jakarta → stabilize → Boot 4/Spring Framework 7. Trying to "jump multiple steps" makes isolating regressions much harder.

### Practical JDK Checklist

```text
Developer machine Java version:        ?
Gradle/Maven runtime Java version:      ?
Java toolchain / --release:            ?
CI build image Java version:           ?
Production container Java version:     ?
GraalVM/native-image runtime (if any): ?
```

**The JDK running Gradle/Maven is not necessarily the same as the Java toolchain used for compilation.** Both must be checked. If you build with a newer JDK while production runs an older JVM than the class file target, the application can still fail at startup.

## 7. Changes in Spring AMQP 4.x to Review Carefully

When moving from the Spring AMQP 3.2 generation to 4.x, do not assume every module or extension API in your system still behaves the same way.

| Topic | What to Cross-Check | Risk If Ignored |
|---|---|---|
| Spring Framework | Spring AMQP 4.x is based on **Framework 7** | Classpath mismatch, missing APIs |
| Jackson | New converter classes for **Jackson 3**; Jackson 2 is deprecated on a removal path | JSON type headers/DTOs, date/time, converter behaves differently |
| Retry | Spring AMQP 4.0 moves to **Spring Core Retry** instead of the old Spring Retry APIs in corresponding places | Custom retry interceptor, `MessageRecoverer`, or config code fails to compile |
| Null-safety | Uses JSpecify annotations | IDE/compiler reports new nullability types |
| Listener shutdown | Changes to reply-waiting details in `SimpleMessageListenerContainer` | Shutdown timeouts, in-flight replies |
| Test utilities | Recommends JUnit Jupiter over legacy JUnit 4 utilities | Tests fail to compile or run properly |
| Dependency starter | Boot 4.2 separates starters/protocols | Missing `RabbitTemplate` auto-config if wrong starter is chosen |

The information above comes from [Spring AMQP 4.0 — What’s New](https://docs.spring.io/spring-amqp/reference/4.0/whats-new.html). When applying it, check the **migration notes for the exact 4.x branch you choose**, not only 4.0.

### 7.1. Json Converter Is Not Just Changing an Import

In a Spring AMQP 3.x project you may see:

```java
import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;
```

When moving to Spring AMQP 4.x and Jackson 3, inspect the corresponding converter, related `ObjectMapper`, and type-mapping configuration per the target branch's API. **Do not rename classes blindly without verifying the actual contract**. You must test:

- Producer V3.x publishing JSON received by consumer V4.x and vice versa.
- `contentType`, type-id headers, list/generic types, and Java records.
- `Instant`/timezone, enums, null/missing fields, and new fields.
- Untrusted type headers, deserialization security, and dead-lettering for invalid payloads.
- Queue backlog containing **old-version** messages while deploying the new consumer.

**Messages still sitting in a queue are not automatically rewritten** when you upgrade libraries. The new consumer must be able to read the format that older producers published earlier, or have a concrete schema migration/replay plan.

### 7.2. Retry Configuration Must Be Re-Evaluated

A listener may previously have used an advice chain or retry interceptor based on Spring Retry. After a major upgrade, read the official API of the new branch and update these points:

- Retry policy and actual attempt count.
- Backoff/timeout and exception classification.
- Where `MessageRecoverer` is invoked when retries are exhausted.
- `reject/requeue/DLQ` decisions.
- Potential for repeated side effects if processing happens before ack.

**Do not infer from successful dependency resolution that retry behavior is unchanged.** Failure-path testing must trigger controlled exceptions and observe actual attempt counts, DLQ routing, and acks.

## 8. RabbitMQ Broker: Protocol Compatibility ≠ Feature Compatibility

`com.rabbitmq:amqp-client` speaks to the RabbitMQ broker over AMQP 0-9-1. This generally allows **the client and broker not to share the same "version number"**, because the wire protocol has a degree of stability.

However, broker capabilities **are not limited to the wire protocol**:

| Capability | Broker Version Relation | What to Check on Upgrade |
|---|---|---|
| Classic queue | Changes to queue types/limits | Queue arguments, policies, and durability |
| **Quorum queue** | Replicated queue mechanics, delivery limit, dead-letter strategies | Raft replica health, ack/retry, DLX, property compatibility |
| **Streams** | Separate stream protocol/plugin and client | `stream-client` version, broker plugin, offset/retention |
| **Classic mirrored queues** | **Removed in RabbitMQ 4.x** | Migrate to quorum queues/streams before upgrading |
| Publisher confirms | AMQP 0-9-1 + broker/channel behavior | Confirm ack/nack, timeout, mandatory returns |
| Feature flags | Rules across broker series | Check status before rolling upgrade |
| Policies/queue arguments | Can differ across releases | Topology drift, `PRECONDITION_FAILED` |
| TLS/authentication | Broker config, protocol/cipher | Handshake, certificates, credentials/permissions |

A classic example: `@RabbitListener` can still connect and subscribe to an **existing** queue, while a new `RabbitAdmin` hits `PRECONDITION_FAILED` when declaring a queue of the same name with a different `x-queue-type` or arguments. This is not necessarily a Java client bug; it is an **incompatibility between the broker topology and the application's declarations**.

**Classic mirrored queues** were used to replicate classic queues in older versions. When upgrading to RabbitMQ 4.x, evaluate migrating to quorum queues instead of assuming old mirror policies will still be enforced.

Sources: [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues), [RabbitMQ — Upgrade](https://www.rabbitmq.com/docs/upgrade).

## 9. Upgrading the RabbitMQ Broker Is a Separate Process

When upgrading a Spring Boot application, you can keep the broker unchanged to reduce the number of moving parts. When upgrading the broker, you should likewise **keep the application client unchanged** during the initial pass unless an immediate change is required. Only afterward should you upgrade the other layer so faults can be attributed clearly.

### Basic Workflow for Upgrading the Broker

1. Record the current **broker release series**, Erlang/OTP, plugins, and topology.
2. Read the official **supported upgrade path**; do not jump blindly from 3.x to 4.x.
3. Check **stable feature flags**, queue replica health, alarms, and disk/memory headroom.
4. Check whether **classic mirrored queues** or removed features are present.
5. Back up definitions/secrets per policy and determine how to protect messages still in the backlog.
6. Choose rolling upgrade or blue–green according to supported conditions.
7. Test first on a staging cluster with queue types and traffic similar to production.
8. During the upgrade, monitor connection recovery, publish confirms, consumer acks, queue ready/unacked counts, and DLQs.
9. Clean up old topology/features only after the migration is complete and data has been reconciled.

### Do Not Guess the Upgrade Path

According to RabbitMQ 4.4 documentation, rolling upgrades have **paths through intermediate series**: for example, series older than 4.2 may need to go through 4.2 before moving to 4.3/4.4. These rules **vary by target version**, so you must open the [RabbitMQ — Upgrading](https://www.rabbitmq.com/docs/upgrade) documentation pinned to your exact version to plan.

Upgrading RabbitMQ 3.13 to 4.x also requires evaluating **stable feature flags**. Never assume that simply changing a container image tag is safe enough to preserve data and cluster health.

### Difference Between Rolling and Blue–Green

| Approach | Idea | Notes |
|---|---|---|
| **Rolling** | Replace nodes one by one in the same cluster | Only when release series allow coexistence and sufficient capacity remains |
| **Blue–green** | Create a new cluster, transfer metadata/messages/traffic, then cut over | Requires a synchronization procedure and avoiding duplicates/loss during traffic switch |
| Full stop | Stop the cluster and upgrade all at once | Incurs downtime; requires proven backup/recovery capability |

A broker-supported method does not mean the application automatically maintains end-to-end exactly-once semantics. During connection switches and redelivery, **idempotent processing** remains mandatory if the business cannot tolerate duplicate effects.

## 10. Compatibility Matrix to Record per Environment

Instead of writing "stack is compatible", fill out a concrete table **for each environment**:

| Field | Dev | Staging | Production |
|---|---|---|---|
| JDK runtime | Java 17 | Java 17 | Java 17 |
| Spring Boot | 3.5.x | 3.5.x | 3.5.x |
| Spring Framework (BOM) | 6.2.x | 6.2.x | 6.2.x |
| Spring AMQP (BOM) | 3.2.x | 3.2.x | 3.2.x |
| RabbitMQ AMQP 0-9-1 Java client | Resolved version | Resolved version | Resolved version |
| RabbitMQ broker | Actual version | Actual version | Actual version |
| Erlang/OTP | Actual version | Actual version | Actual version |
| Queue types | Classic/quorum/stream | Equivalent | Equivalent |
| Plugins/feature flags | Recorded | Recorded | Recorded |
| AMQP protocol | 0-9-1 | 0-9-1 | 0-9-1 |

**The Dev/Staging/Production values in the table above are sample entries only.** Do not assume your real environment is currently running Java 17 or Boot 3.5. The "Resolved version" row must come from the actual dependency graph, not copied from a web table if dependency overrides exist.

Add system metadata such as:

```text
Listener container: simple or direct?
Publisher confirms: correlated/none?
Publisher returns + mandatory: enabled?
Acknowledge mode: AUTO / MANUAL / NONE?
Retry advice / recoverer: which version?
Message converter: Jackson 2 / Jackson 3 / custom?
Queue type: classic / quorum / stream?
DLX/DLQ: policy or queue arguments?
Prefetch/concurrency: actual values?
TLS/certificates/auth: which configuration?
Schema version: which versions do producer/consumer support?
```

This is an **inventory**, not an operational metric. During an incident, cross-check it against logs, broker metrics, and the actual deployed artifacts.

## 11. Stable AMQP 0-9-1 Spring AMQP Example

The following example intentionally uses familiar core APIs and does not depend on new broker features. Even so, compilation and behavior must be verified on each target version; **illustrative snippets do not replace real project builds/tests**.

### 11.1. Exchange, Queue, and Binding

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class UpgradeSafeTopology {
    public static final String EXCHANGE = "orders.events";
    public static final String QUEUE = "orders.created.v1";
    public static final String ROUTING_KEY = "order.created.v1";

    @Bean
    public DirectExchange ordersExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    public Queue ordersQueue() {
        return QueueBuilder.durable(QUEUE).build();
    }

    @Bean
    public Binding ordersBinding() {
        return BindingBuilder.bind(ordersQueue())
                .to(ordersExchange()).with(ROUTING_KEY);
    }
}
```

### 11.2. Producer and Consumer

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;
import org.springframework.stereotype.Service;

@Service
public class EventProducer {
    private final RabbitTemplate rabbitTemplate;

    public EventProducer(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publish(String eventId) {
        if (eventId == null || eventId.isBlank()) {
            throw new IllegalArgumentException("eventId is empty");
        }
        rabbitTemplate.convertAndSend(
                UpgradeSafeTopology.EXCHANGE,
                UpgradeSafeTopology.ROUTING_KEY,
                eventId);
    }
}

@Component
public class EventConsumer {
    @RabbitListener(
            id = "orders-created-listener",
            queues = UpgradeSafeTopology.QUEUE)
    public void onEvent(String eventId) {
        // Production: use inbox/idempotency, do not just print to console.
        System.out.println("Received " + eventId);
    }
}
```

The two `public` classes in the example must be placed in **two separate Java files**. To keep bean/template names unambiguous, a real application must ensure the RabbitMQ starter matches the right branch and avoid creating multiple `ConnectionFactory`/`RabbitTemplate` beans without `@Qualifier`.

### 11.3. AMQP 0-9-1 Configuration

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: /
    username: guest
    password: guest
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        prefetch: 10
        acknowledge-mode: auto
```

This is a local RabbitMQ configuration **for learning**, not production credentials. For real environments, use TLS, dedicated users/vhosts, and a secret manager. When switching to an AMQP 1.0 starter in Boot 4.2, **do not assume all of these `spring.rabbitmq.*` properties still control the selected client**; follow the documentation for the corresponding protocol/starter.

## 12. Mandatory Tests Before Upgrading

### 12.1. Startup and Dependency Resolution Tests

- Application starts cleanly on the target JDK/build tool/image.
- No `ClassNotFoundException`, `NoSuchMethodError`, or converter/auto-config failures.
- `RabbitTemplate`, `RabbitAdmin`, listener containers, and connection factories are actually created.
- Properties bind properly; no configuration is silently ignored due to starter/property name changes.
- Listeners only connect to the expected broker/vhost, not using an admin account by default.

### 12.2. Protocol Tests Against a Real RabbitMQ Broker

Do not rely solely on Mockito or `TestRabbitTemplate` to conclude broker compatibility; neither verifies routing, confirms, ack/requeue, or DLX behavior from a real broker.

| Scenario | What to Verify |
|---|---|
| Declare exchange, queue, binding | Topology accepted by broker, no `PRECONDITION_FAILED` |
| Publish with valid key | Message arrives in the expected queue |
| Publish with invalid key and `mandatory=true` | Returned message or appropriate routing error signal received |
| Publisher confirm | Confirm ACK/NACK and callback/future behave according to version |
| Listener `AUTO` ack | Acked on success; configured policy applied on error |
| Listener `MANUAL` ack/nack | No lingering unacked messages from forgotten acks; valid delivery tag/channel |
| Retry and recoverer | Attempt count, backoff, and behavior on retry exhaustion are accurate |
| DLX/DLQ | Failed messages route to the DLQ according to the exact topology |
| JSON V1/V2 | Consumer reads both old backlog events and new events |
| Disconnected connection | Recovery/backoff, redelivery, and idempotency are safe |
| Quorum queue | Queue type/arguments accepted; dead-lettering and redelivery work properly |
| TLS/authentication | Service connects using real account/vhost/certificates |
| Metrics/Observation | Meter names/tags match expectations, no double-counting or lost alerts |

### 12.3. Both Deployment Directions Must Coexist

During a rolling deployment from consumer V1 to V2 and producer from V1 to V2, both may coexist temporarily:

```text
Producer V1 -> Event schema V1 -> Consumer V1 + Consumer V2
Producer V2 -> Event schema V2 -> Consumer V1 + Consumer V2
```

Safety conditions:

1. Consumer V2 can read V1 events already sitting in the queue.
2. Producer V2 **does not emit incompatible V2 payloads** before all relevant consumers can handle them, unless separate routes/versioned queues exist.
3. If there is a breaking change, add appropriate routing keys/queues and a migration rather than abruptly changing the meaning of old fields.
4. Idempotency works across versions; the same `eventId` never creates side effects twice.

**Dependency compatibility and message schema compatibility are two different problems.** Two services can both compile and connect to RabbitMQ successfully yet still fail to deserialize each other's messages.

## 13. Practical Migration Scenarios

### Scenario A — Spring Boot Patch Upgrade Only

Recommended steps:

1. Upgrade the patch within the same Boot branch.
2. Let the BOM update Spring AMQP/client as a managed set.
3. Compare the dependency graph and config properties.
4. Run unit/integration tests and smoke tests against a staging broker.
5. Deploy via canary/rolling, observing publish confirms, queue ingress/ack, and DLQ.

It is not strictly necessary to change the broker at the same time. If production uses a special client override, document why and check whether the override can be removed after the patch upgrade.

### Scenario B — Boot 3.5 to Boot 4.x

Treat this as a controlled major change:

1. Read the [Spring Boot 4.0 Migration Guide](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-4.0-Migration-Guide) and the target release notes.
2. Verify Java/Gradle/Maven and third-party libraries.
3. Switch to the branch's right starter; in Boot 4.2, `RabbitTemplate` uses `spring-boot-starter-rabbitmq`.
4. Review Spring Framework 7, Jackson 3, retry APIs, JSpecify, and custom auto-configuration.
5. Compile and test the consumer reading previously published V1 data.
6. Run integration tests against the current broker version before changing the broker.
7. Canary/rolling deployment, monitoring deserialization errors, DLQs, and publisher confirms.

Do not change **Spring Boot major + Jackson converter + RabbitMQ broker major + queue type** all at once unless you have strong tests/migrations capable of isolating root causes.

### Scenario C — Broker 3.13 to 4.x

First:

- Check the upgrade path and feature flags for the exact release.
- Determine if classic mirrored queues exist; plan a migration if they do.
- Verify the Erlang/OTP version supported by the broker.
- Rehearse rollback/blue–green and backlog protection.
- Test with the **current application**; do not assume the Java client must be upgraded immediately.

Once the broker is stable, consider upgrading application libraries via the BOM. A healthy broker status alone is not enough if certain queues stop routing/replicating as expected.

### Scenario D — Switching AMQP 0-9-1 to AMQP 1.0

This is a **protocol and API model change**, not just changing a starter:

- Verify command mapping, exchange/queue/address semantics, and message settlement.
- Rewrite producer/consumer adapters accordingly instead of forcing `RabbitTemplate` onto a 1.0 client.
- Define header/property/schema compatibility between both sides.
- Compare confirms/returns, acknowledgements, retry, and observability **under the new protocol**.
- Run in parallel or use a gateway migration if needed; do not cut over traffic until end-to-end behavior is proven.

For a `RabbitTemplate`/`@RabbitListener` course, the 1.0 branch should only be introduced as an **option with its own migration**. The primary learning path remains Spring Rabbit AMQP 0-9-1.

## 14. Investigating Post-Upgrade Errors by Layer

| Symptom | First Suspected Layer | What to Check |
|---|---|---|
| `UnsupportedClassVersionError` | JDK/build image | Java target and Java runtime |
| `NoSuchMethodError` at startup | Dependency graph | Misaligned Spring Framework/AMQP/client |
| `RabbitTemplate` bean missing | Spring Boot starter/auto-config | Wrong starter (especially Boot 4.2), profiles, conditions |
| JSON fails to deserialize | Spring AMQP converter/Jackson/schema | Converter, type mapping, legacy payloads |
| Retry interceptor fails to compile | Spring AMQP major | Spring Core Retry vs Spring Retry API |
| `ACCESS_REFUSED` | Broker auth/ACL/vhost | User, configure/write/read permissions, endpoint |
| `PRECONDITION_FAILED` | Broker topology/queue arguments | Durability, queue type, DLX arguments |
| `NOT_FOUND` exchange/queue | Broker topology | Resource name and vhost, provisioning |
| Publish ACKed but subscriber sees nothing | Routing/binding | Mandatory returns, exchange type, bindings |
| Unacked grows during deploy | Consumer ack/recovery | Prefetch, MANUAL ack, listener exceptions |
| DLQ grows after release | Schema/logic/retry | Event version, converter, downstream, recoverer |
| Consumer reconnects continuously | Broker/client/network | TLS, heartbeat, recovery BackOff, broker logs |
| Dashboard loses metrics | Micrometer/Observation | Meter names, tags, exporter, listener mode |

**Do not resolve `PRECONDITION_FAILED` by deleting a production queue.** The queue may contain unprocessed messages. Create a planned migration/replay/drain if you must change queue types or incompatible attributes.

## 15. Post-Upgrade Observability and Rollback

A successful upgrade must be measured by **business outcomes and delivery signals**, not just an `/actuator/health` endpoint reporting `UP`.

Signals to compare **before/after**:

- Publish attempt rate, confirms ACK/NACK, and mandatory returns.
- Queue ingress, `messages_ready`, `messages_unacknowledged`, consumer count.
- Listener success/failure rate, P95/P99 latency, and redelivery/retry count.
- DLQ depth, poison message count, and deserialization error breakdown.
- Connection recovery, channel exceptions, and TLS/authentication errors.
- Business side effects: emails sent successfully, payments processed, search index updated.

An application rollback is only safe if **event contracts and topology remain compatible with the old version**. If the new producer has already emitted V2 events that the old consumer cannot understand, rolling back the V1 binary may keep failing on the backlog. If the broker major version or queue type has changed, **you cannot assume rollback is just reverting the Docker tag**.

### Rollback Principles

1. Keep topology and schemas **backward compatible** during the canary phase.
2. Remove old resources/versions only after the backlog has been drained and reconciled.
3. Preserve version manifests and the dependency graph of the previous application release.
4. Define concrete **go/no-go metrics**, such as rising returned messages, growing DLQs, or dropping consumer counts.
5. If replay is needed after rollback, retain `eventId` and use idempotent consumers/outbox.
6. For broker upgrades, obey the downgrade/feature flag capabilities of that specific RabbitMQ version; when downgrade is unsupported, use the rehearsed recovery/blue–green plan.

## 16. Pre-Upgrade Approval Checklist

- [ ] Recorded exact versions of **JDK build/runtime, Boot, Spring Framework, Spring AMQP, `com.rabbitmq:amqp-client`, broker, and Erlang**.
- [ ] Verified BOM/starter per the **target Spring Boot branch**; no mismatched major pins.
- [ ] Clearly distinguished **AMQP 0-9-1, AMQP 1.0, and RabbitMQ Streams**.
- [ ] Inspected the runtime dependency tree and resolved all `spring-rabbit`/`amqp-client` conflicts.
- [ ] Checked breaking changes in Jackson converters, retry APIs, listener shutdown, and test utilities.
- [ ] Prepared a plan for topology/queue types/feature flags and a supported broker upgrade path.
- [ ] Ran tests against a **real RabbitMQ broker**: routing, confirms/returns, ack, retry/DLQ, TLS/ACL.
- [ ] Tested the new consumer with old messages and the old consumer with the new producer during coexistence.
- [ ] Verified idempotency and transactional outbox when publish/ack outcomes are uncertain.
- [ ] Established canary criteria, alert metrics, and a rollback plan based on real data.

### Self-Check Questions

1. Why does upgrading Spring Boot not mean you must upgrade the RabbitMQ broker at the same time?
2. When using `RabbitTemplate` on Boot 4.2, why must you re-check the starter name?
3. Do `com.rabbitmq:amqp-client` and `com.rabbitmq.client:amqp-client` use the same protocol?
4. Why is the Spring Boot BOM usually safer than manually choosing Spring AMQP and Java client versions?
5. What does Spring AMQP 4.x change around Jackson and retry, and how does that affect consumer testing?
6. Why can a RabbitMQ 4.x broker still serve AMQP 0-9-1 applications?
7. Why can `PRECONDITION_FAILED` after a broker upgrade be a topology error rather than a protocol error?
8. If producer V2 has already published new messages to a queue, what condition is required to roll back consumer V1?
9. When messages are redelivered after a broker upgrade, why must the application still be idempotent?
10. Why is testing with `TestRabbitTemplate` insufficient to conclude that a new RabbitMQ broker version is compatible?

## 17. Official Reference Sources

When applying this in a real project, **open the documentation for your target version**, check patch/release notes, and record the verification date:

- [Spring Boot 3.5 — AMQP](https://docs.spring.io/spring-boot/3.5/reference/messaging/amqp.html)
- [Spring Boot 4.0 — AMQP](https://docs.spring.io/spring-boot/4.0/reference/messaging/amqp.html)
- [Spring Boot 4.2 — AMQP, protocol/starter separation](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
- [Spring Boot 3.5 — Managed Dependencies](https://docs.spring.io/spring-boot/3.5/appendix/dependency-versions/coordinates.html)
- [Spring Boot 4.0 — Managed Dependencies](https://docs.spring.io/spring-boot/4.0/appendix/dependency-versions/coordinates.html)
- [Current Spring Boot — Managed Dependencies](https://docs.spring.io/spring-boot/appendix/dependency-versions/coordinates.html)
- [Spring Boot — System Requirements](https://docs.spring.io/spring-boot/system-requirements.html)
- [Spring AMQP 4.0 — What’s New](https://docs.spring.io/spring-amqp/reference/4.0/whats-new.html)
- [Spring AMQP — Reference](https://docs.spring.io/spring-amqp/reference/)
- [RabbitMQ — Java Libraries and Support](https://www.rabbitmq.com/client-libraries/java-versions)
- [RabbitMQ — Protocols](https://www.rabbitmq.com/docs/protocols)
- [RabbitMQ — Upgrade Guides](https://www.rabbitmq.com/docs/upgrade)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)

**Remember:** **Spring Boot/BOM determines the application library set; Spring AMQP provides the `RabbitTemplate`/`@RabbitListener` APIs; the RabbitMQ Java client transports AMQP 0-9-1; the RabbitMQ broker enforces topology and delivery.** They can be upgraded at different times, but must be verified as a single system. Before each upgrade, lock down the dependency graph, pick the right starter/protocol, check API breaking changes, rehearse the broker upgrade path, and test critical guarantees — **routing, confirms, ack, retry, DLQ, idempotency, readiness, and rollback capability** — against a real broker.

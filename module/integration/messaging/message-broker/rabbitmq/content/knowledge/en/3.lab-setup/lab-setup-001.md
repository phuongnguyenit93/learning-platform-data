# Choosing Compatible RabbitMQ, Erlang, and Client Versions

**Chapter:** Lab Environment  
**Scope:** Establishing a compatible version set for learning RabbitMQ with Java and Spring AMQP, serving as the foundation for lessons on exchanges, queues, bindings, routing, publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limiting, security, and cluster operations.

A common mistake when getting started with RabbitMQ is installing the latest broker version, manually installing Erlang/OTP from an old guide, and then copying Java/Spring dependencies from another project. Each component may start individually yet be incompatible at the runtime, API, or protocol level. The right approach is to choose **a verified version set** and confirm it with an actual end-to-end message send-and-receive test.

> **Lesson verification baseline:** November 28, 2026. Versions and support policies change over time. The figures below serve as a reference set at this baseline; before installing or upgrading on a real system, cross-check the official documentation linked at the end of this lesson.

## 1. Learning Objectives

After completing this lesson, learners will be able to:

- Distinguish between RabbitMQ Server, Erlang/OTP, the Java Development Kit (JDK), the RabbitMQ Java client, and Spring AMQP; and identify which components must be compatible with each other.
- Read the RabbitMQ ↔ Erlang/OTP compatibility matrix and choose a release that is still supported.
- Distinguish between the **AMQP 0.9.1** client, the **AMQP 1.0** client, and the **RabbitMQ Streams** client, avoiding picking the wrong library or starter.
- Select Java client or Spring Boot/Spring AMQP versions using a repeatable process.
- Spin up RabbitMQ using a Docker image with a pinned version, verify the actual versions, and send and receive a test message.
- Recognize errors caused by mismatched versions, wrong protocols, wrong topology, access permissions, and connection paths.

## 2. Understanding Each Version Layer Correctly

```mermaid
flowchart TB
    subgraph S["Server / Broker"]
        R["RabbitMQ Server<br/>e.g. 4.4.1"]
        E["Erlang/OTP Runtime<br/>must fall within the RabbitMQ matrix"]
        R -->|"runs on"| E
    end
    subgraph A["Java Application"]
        B["Spring Boot / Spring AMQP<br/>or direct Java client"]
        J["JDK to run the app<br/>e.g. JDK 21"]
        B -->|"runs on"| J
    end
    B <-->|"AMQP 0.9.1 or AMQP 1.0<br/>depending on library/protocol"| R
```

| Component | Purpose | Selection Rule |
|---|---|---|
| **RabbitMQ Server** | Broker managing exchanges, queues, connections, routing, and message delivery | Choose a supported release with an explicit patch version; review release notes |
| **Erlang/OTP** | Runtime running RabbitMQ Server | Must belong to the Erlang range supported by **that exact RabbitMQ version** |
| **JDK** | Runtime and compiler for Java programs | Match the requirements of the Java client, Spring Boot, and dependencies |
| **RabbitMQ Java client** | Application library connecting to the broker over a protocol | Choose the library matching AMQP 0.9.1/1.0; use a supported version |
| **Spring AMQP / Spring Rabbit** | Abstraction for sending/receiving via Spring | Pair with compatible Spring Framework and Spring Boot versions |
| **Spring Boot** | Dependency management, configuration, and application lifecycle | Use the BOM/parent of a stable release; pick the right starter for the protocol |
| **Docker image** | Packages RabbitMQ and Erlang to run in a container | Prefer a specific versioned image; check both RabbitMQ and Erlang versions inside |

**Two very common misconceptions:**

1. **Erlang/OTP runs the broker; the JDK runs the Java client.** You do not need to match the Erlang version to the JDK version; the two versioning systems are completely independent.
2. **RabbitMQ Server 4.x does not require the Java client to have major version 4.x.** Connectivity depends on the supported protocol and the APIs/features used. For example, RabbitMQ Server 4.4.1 can be accessed using the AMQP 0.9.1 Java client 5.x line.

Read them as two separate chains:

```text
Server: RabbitMQ 4.4.1 → Compatible Erlang/OTP (27.x to 29.x)

Client: Spring Boot 4.2.0 → Spring AMQP managed by BOM
        → Corresponding RabbitMQ Java client → Supported JDK
```

The two chains meet at the **connection protocol** and the features jointly supported by both broker and client.

## 3. Choosing RabbitMQ Server and Erlang/OTP

### 3.1. Example Matrix as of November 28, 2026

According to the [Erlang Version Requirements](https://www.rabbitmq.com/docs/which-erlang) and [RabbitMQ Release Information](https://www.rabbitmq.com/release-information) documentation:

| RabbitMQ Server | Minimum Erlang/OTP | Maximum Supported Erlang/OTP | Notes for the Lab |
|---|---|---|---|
| **4.4.1** | **27.0** | **29.x** | Preferred illustrative choice for this lesson |
| **4.3.8** | **27.0** | **29.x** | Valid option when staying on the 4.3 series |
| **4.3.6** | **27.0** | **28.x** | Do not pair arbitrarily with Erlang 29 |
| **4.2.9** | **27.0** | **27.x** | Older series; re-check support status before choosing for new projects |

**Important:** The supported range can differ **between two patches within the same series**. Do not assume that "every RabbitMQ 4.x runs on the latest Erlang." For example, RabbitMQ 4.3.6 did not yet support Erlang 29, whereas 4.3.7 and 4.3.8 added support according to the matrix at the time of writing.

RabbitMQ 4.4.1 was released on **November 16, 2026**. At the time of this lesson, the 4.4 line is in community support. For long-term deployment environments, beyond compatibility you also need to check the support lifecycle and your organization's security update policy.

### 3.2. Why Can't Erlang Be Chosen Arbitrarily?

Erlang/OTP governs many foundational parts of the broker: concurrent processes, distributed connections between nodes, TLS/crypto, and related storage. Runtime changes can affect RabbitMQ's behavior even when the AMQP API on the application side stays unchanged.

Installing RabbitMQ 4.4.1 with an Erlang version that is too old can prevent the node from **starting**. Using an OTP version newer than the matrix can cause unpredictable errors and falls outside the supported scope. In a cluster, mismatches across nodes also introduce risks during node joins and rolling upgrades.

**Rule of thumb:** choose RabbitMQ first → open the compatibility matrix for that version → pick the latest Erlang patch within the supported series → re-check the release notes if using TLS, clustering, quorum queues, or Khepri.

### 3.3. With Docker, Do You Need to Install Erlang Manually?

**No.** Official RabbitMQ images already bundle a compatible Erlang/OTP runtime. In a Docker-based lab, simply choose a RabbitMQ image with an explicit version and inspect the runtime inside the container. Do not install Erlang separately on the Windows/macOS/Linux host just for this container.

For **native** installations via OS packages, stricter checks are required: the RabbitMQ package, Erlang package, repository sources, and OS upgrade policies must align. Never mix an old package set with a new Erlang release merely because the package manager allows installing them.

## 4. Choosing the Right Protocol and Java Library

RabbitMQ supports multiple communication styles. Saying "RabbitMQ client" alone is not enough to identify the dependency.

| Lab Scope | Protocol / API | Primary Library | What to Watch Out For |
|---|---|---|---|
| Exchanges, routing keys, queues, bindings, `basicPublish`, `basicAck` | **AMQP 0.9.1** | `com.rabbitmq:amqp-client`, 5.x line | Suits most traditional Java client examples |
| Send/receive via `RabbitTemplate`, `@RabbitListener` with AMQP 0.9.1 topology | **AMQP 0.9.1** | Spring Rabbit (Spring AMQP) | Choose the starter matching your Spring Boot version |
| AMQP 1.0, AMQP 1.0 APIs and settlement | **AMQP 1.0** | RabbitMQ AMQP 1.0 Java client or corresponding Spring module | Different from AMQP 0.9.1; do not swap the dependency and expect old APIs to work |
| Sequential data, stream protocol, offset replay | **RabbitMQ Stream** | RabbitMQ Stream Java client / Spring Rabbit Stream | Uses the stream API; do not assume AMQP 0.9.1 queue mechanics |

**In this introductory lab we choose AMQP 0.9.1** to stay consistent with the lessons on exchanges/queues/bindings, publisher confirms, and consumer acknowledgements. When moving to AMQP 1.0 or Streams in other lessons, you must re-select the client/protocol according to that lesson's goal.

### 4.1. Direct Java Client

The **`com.rabbitmq:amqp-client:5.x`** line supports JDK 8 and later according to the official library page. At this lesson's baseline, the official download page lists **5.36.0**; JDK **21 LTS** is a convenient choice for the lab.

Example Maven dependency for a **plain Java project**:

```xml
<dependency>
    <groupId>com.rabbitmq</groupId>
    <artifactId>amqp-client</artifactId>
    <version>5.36.0</version>
</dependency>
```

This is a **pinned** illustrative version so the lab is easy to reproduce. When moving to a real application, check for patches and the [Java libraries support timeline](https://www.rabbitmq.com/client-libraries/java-versions). Do not take the server version number (4.4.1) and put it in place of the Java client version number (5.36.0).

### 4.2. Spring Boot and Spring AMQP

**The starter name depends on the Spring Boot version**, especially when the same word "AMQP" can point to a different protocol.

| Spring Boot | Starter for RabbitMQ AMQP 0.9.1 | Notes |
|---|---|---|
| **3.5.x** | `org.springframework.boot:spring-boot-starter-amqp` | The 3.5 line uses Spring AMQP 3.2.x managed by Boot |
| **4.0.x / 4.1.x** | `org.springframework.boot:spring-boot-starter-amqp` | Check the documentation for the exact **minor version** you are using |
| **4.2.0** | **`org.springframework.boot:spring-boot-starter-rabbitmq`** | Starter name for AMQP 0.9.1; `spring-boot-starter-amqp` in this line is for **generic AMQP 1.0** |

Spring Boot **4.2.0** was released on **November 19, 2026**; its dependency BOM manages **Spring AMQP 4.2.0**. Spring Boot 4.2.0 requires **Java 17 or later**, and JDK 21 is an easy-to-use LTS choice for the lab. With Spring Boot, let the parent/BOM manage the versions of `spring-rabbit`, `spring-amqp`, and transitive dependencies; only override them when there is a specific reason and compatibility has been verified.

Do not blindly copy dependencies from a Spring Boot 3.x tutorial into 4.2.0 and miss the starter rename. Also, do not add both the AMQP 0.9.1 and AMQP 1.0 starters at the same time if the lesson only uses `RabbitTemplate` and `@RabbitListener`.

> See the **AMQP** section in the [Spring Boot reference](https://docs.spring.io/spring-boot/reference/messaging/amqp.html) for the current release, or the version-specific reference page (for example, [Spring Boot 4.0](https://docs.spring.io/spring-boot/4.0/reference/messaging/amqp.html)) when using an older release.

## 5. Two Recommended Version Sets for Learning

### Option A — Plain Java, Focused on the RabbitMQ Protocol

| Component | Selected Version |
|---|---|
| RabbitMQ Server | **4.4.1** |
| Broker run mode | Image `rabbitmq:4.4.1-management` |
| Erlang/OTP | Bundled runtime in the image, checked after startup; must fall within the 27–29 range |
| JDK | **21 LTS** |
| Java client | **`com.rabbitmq:amqp-client:5.36.0`** |
| Protocol | **AMQP 0.9.1** |

Suitable when you want to clearly observe `ConnectionFactory`, `Connection`, `Channel`, exchanges, routing, confirms, and acknowledgements in the Java client.

### Option B — Spring Boot, Focused on Application Integration

| Component | Selected Version |
|---|---|
| RabbitMQ Server / Image | **4.4.1 / `rabbitmq:4.4.1-management`** |
| Erlang/OTP | Runtime bundled with the image |
| JDK | **21 LTS** |
| Spring Boot | **4.2.0** |
| Spring AMQP | **4.2.0** managed by the Spring Boot BOM |
| Starter | **`spring-boot-starter-rabbitmq`** |
| Protocol | **AMQP 0.9.1** |

Suitable when you need to learn `RabbitTemplate`, `@RabbitListener`, declaring topology via beans, and configuring connections through `application.yml`.

**If your project is using Spring Boot 3.5.x:** keep the 3.5.x parent/BOM and `spring-boot-starter-amqp`, then inspect the dependency tree. You are not required to upgrade Spring Boot solely because the RabbitMQ server is newer, provided the version/protocol/feature combination has been verified.

## 6. Version Selection Process for Any Project

Work step by step from business requirements to the actual runtime environment:

1. **Identify which protocol the lesson requires.** Lessons on exchanges, queues, routing keys, confirms, and `basicAck` in this module use AMQP 0.9.1; do not mistakenly pick an AMQP 1.0/Stream client.
2. **Determine operational expectations.** A single-node personal lab has different requirements from production with quorum queues, TLS, monitoring, rolling upgrades, and SLAs.
3. **Choose a RabbitMQ series that is still supported.** Check the release information page and pick an explicit patch release (e.g., `4.4.1`), reading the release notes for changes or removed features.
4. **Look up Erlang/OTP for that exact RabbitMQ patch.** Do not infer the matrix solely from the major version number. If using an official Docker image, record the bundled Erlang version.
5. **Choose Java/Spring versions.** Cross-check JDK, Spring Framework, Spring Boot, Spring AMQP, and the Java client. Prefer a BOM instead of manually assembling JARs.
6. **Verify the features you actually use.** A successful AMQP connection does not prove that every plugin, queue type, quorum feature, delayed delivery option, or stream policy is available. Read the feature docs for that exact broker version.
7. **Lock and document the version set.** Store it in `pom.xml`/`build.gradle`, Docker Compose, and lab notes. For CI/prod, consider pinning images by digest to prevent an image tag from being rebuilt underneath you.
8. **Run a connection and send/receive test.** Inspect startup logs, declare a queue, publish, consume, and ack; only then implement the lesson's logic.

Template for team documentation:

```text
Lab version set (verified 2026-11-28)
RabbitMQ: 4.4.1
Container image: rabbitmq:4.4.1-management
Erlang/OTP: <actual value from rabbitmq-diagnostics>
Java: 21 LTS
Protocol: AMQP 0.9.1
Direct client: com.rabbitmq:amqp-client:5.36.0
Spring option: Spring Boot 4.2.0 / Spring AMQP 4.2.0
Spring Boot starter: spring-boot-starter-rabbitmq
OS/Docker: <value recorded by the learner>
```

The actual Erlang/OTP value must be retrieved from the running container; do not fill in an arbitrary version from the supported range.

## 7. Creating a Consistent RabbitMQ Environment with Docker Compose

Across Windows, macOS, or Linux, you can use Docker Desktop/Docker Engine and the Docker Compose plugin to keep the exact same configuration. Save the following content as `compose.yml` in **your own lab directory**:

```yaml
services:
  rabbitmq:
    image: rabbitmq:4.4.1-management
    container_name: rabbitmq-lab
    hostname: rabbitmq-lab
    ports:
      - "127.0.0.1:5672:5672"   # AMQP
      - "127.0.0.1:15672:15672" # Management UI
    environment:
      RABBITMQ_DEFAULT_USER: labuser
      RABBITMQ_DEFAULT_PASS: labpass
    volumes:
      - rabbitmq-lab-data:/var/lib/rabbitmq

volumes:
  rabbitmq-lab-data:
```

**Configuration breakdown:**

- `rabbitmq:4.4.1-management` is an image with a specific version tag and the management plugin enabled. The official image bundles the matching Erlang/OTP runtime.
- Port `5672` is used for AMQP; `15672` is used for the HTTP management UI. These serve two different purposes.
- Binding to `127.0.0.1` exposes the ports only on the local machine's loopback interface, reducing the risk of others on the network accessing your lab.
- `labuser/labpass` is an account **solely for local machine testing**; production must use proper secrets, TLS, and least-privilege permissions.
- The named volume preserves broker data across container recreations (within the limits of the storage environment); keep in mind that **changing user/password environment variables after the volume already has data usually does not modify the already-initialized account**.

Start it up:

```shell
docker compose config
docker compose up -d
docker compose ps
```

Open `http://localhost:15672` and sign in with `labuser` / `labpass`. The Management UI proves HTTP management is working, **not yet that an AMQP client can connect successfully**.

Broker inspection commands (run on the host machine):

```shell
docker exec rabbitmq-lab rabbitmq-diagnostics -q ping
docker exec rabbitmq-lab rabbitmq-diagnostics -q server_version
docker exec rabbitmq-lab rabbitmq-diagnostics -q erlang_version
docker exec rabbitmq-lab rabbitmq-diagnostics listeners
```

Expect `server_version` to return `4.4.1`. `erlang_version` returns the **actual version** of Erlang/OTP inside the image; cross-check it against the supported range. `listeners` helps verify which ports are listening. You do not need to install Erlang manually on the host to run these commands.

**If the Java application runs on the host machine:** set the RabbitMQ host to `localhost` and port `5672`. **If the Java application also runs on the same Docker Compose network:** connect to the service name `rabbitmq` and internal port `5672`. Inside an application container, `localhost` does not point to the RabbitMQ container.

When finishing the lab:

```shell
docker compose down
```

This command stops/removes the container and network while **preserving the named volume**. Only use `docker compose down -v` when you intentionally want to wipe lab data; that deletes the Compose project's volume and is inappropriate if you are keeping messages you need.

## 8. Verifying Versions and Connectivity with the Java Client

Once RabbitMQ is running, the goal of this test is to verify the full chain: **JDK → Java client → AMQP port → broker → queue → consumer**.

### 8.1. Plain Java Project Dependency

Add `com.rabbitmq:amqp-client:5.36.0` to Maven/Gradle following your project conventions. With Maven, set `maven.compiler.release` to match your chosen JDK, such as `21`, and ensure the Maven Compiler Plugin is recent enough to support the release configuration.

In your IDE/terminal, verify:

```shell
java -version
mvn -version
mvn dependency:tree
```

`java -version` is the runtime used to execute the program. `mvn -version` shows the Java version Maven is using; the two can differ if `JAVA_HOME` or IDE settings do not match. `dependency:tree` helps catch an older Java client JAR pulled in transitively by another dependency.

### 8.2. Minimal Send–Receive Smoke Test

This is a standalone Java program using **AMQP 0.9.1**. You can run it in a Maven project where the dependency above is declared.

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;
import com.rabbitmq.client.MessageProperties;

import java.nio.charset.StandardCharsets;

public class RabbitVersionSmokeTest {
    private static final String QUEUE = "lab.version.smoke";

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setUsername("labuser");
        factory.setPassword("labpass");
        factory.setVirtualHost("/");

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            // Use a durable queue so re-running the lab does not require creating new topology.
            channel.queueDeclare(QUEUE, true, false, false, null);

            byte[] body = "hello RabbitMQ 4.4.1"
                    .getBytes(StandardCharsets.UTF_8);

            // Verify broker confirmation of the publish; not consumer acknowledgement.
            channel.confirmSelect();
            channel.basicPublish(
                    "",                    // default exchange
                    QUEUE,                 // routing key = queue name
                    MessageProperties.PERSISTENT_TEXT_PLAIN,
                    body
            );
            channel.waitForConfirmsOrDie(5000);

            GetResponse delivery = channel.basicGet(QUEUE, false);
            if (delivery == null) {
                throw new IllegalStateException("No message received");
            }

            String text = new String(
                    delivery.getBody(), StandardCharsets.UTF_8);
            System.out.println("Received: " + text);

            channel.basicAck(delivery.getEnvelope().getDeliveryTag(), false);
        }
    }
}
```

**Expected output:**

```text
Received: hello RabbitMQ 4.4.1
```

Three key points to observe:

1. A successful `queueDeclare` proves the client can talk to the broker and the user has permission to declare queues. Do not reuse the same queue name with different properties, because the broker can return `PRECONDITION_FAILED`.
2. `waitForConfirmsOrDie(5000)` checks publisher confirms, which **does not mean a consumer has processed the message**. The goal here is strictly to verify basic communication and the right client API.
3. `basicGet(..., false)` retrieves one message without auto-ack; after reading it, `basicAck` confirms that delivery. This is a single-process smoke test, not a production consumer design.

When re-running the lab multiple times with leftover data, the queue may contain messages from a previous run. You can use a different test queue name or deliberately clean up lab data within scope—never assume every received message comes from the current run. To guarantee matching, you can include a run ID in the payload.

## 9. Verifying Spring Boot and Spring AMQP

### 9.1. Maven for Spring Boot 4.2.0 (AMQP 0.9.1)

Example core section of `pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>4.2.0</version>
        <relativePath/>
    </parent>

    <groupId>dev.example</groupId>
    <artifactId>rabbitmq-lab</artifactId>
    <version>0.0.1-SNAPSHOT</version>

    <properties>
        <java.version>21</java.version>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-rabbitmq</artifactId>
        </dependency>
    </dependencies>
</project>
```

Do not declare explicit versions for `spring-rabbit` or `amqp-client` in the sample project: Boot's BOM selects the matching dependency set. If the application also uses Spring Web/JPA/Security, add the needed starters for those features; they are not required for the RabbitMQ test.

**With Spring Boot 3.5.x**, continue using `spring-boot-starter-amqp` alongside parent 3.5.x. When upgrading to 4.2.0, check the migration guide and the new starter name. This rename is very easy to miss when looking at older tutorials.

### 9.2. Connection Configuration

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: labuser
    password: labpass
    virtual-host: /
```

This is a sample configuration for a **local lab**. In real applications, passwords should come from secrets or environment variables; never commit real secrets to the repository. If the application runs in Docker Compose alongside the broker, change `host` to `rabbitmq`.

When using AMQP 0.9.1 on Spring Boot 4.2, the configuration prefix remains `spring.rabbitmq.*`. The new AMQP 1.0 modules in the same Boot version use a different prefix and starter; do not mix them up when copying.

### 9.3. Smoke Test with RabbitTemplate and @RabbitListener

In your Spring Boot application, define a queue and a listener:

```java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.stereotype.Component;

@Configuration
class LabQueueConfig {
    @Bean
    Queue labVersionQueue() {
        return QueueBuilder.durable("lab.version.spring").build();
    }
}

@Component
class LabReceiver {
    @RabbitListener(queues = "lab.version.spring")
    public void receive(String message) {
        System.out.println("Spring received: " + message);
    }
}
```

Send a test message via `RabbitTemplate` after the application starts:

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.boot.CommandLineRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class LabSenderConfig {
    @Bean
    CommandLineRunner sendSmokeMessage(RabbitTemplate template) {
        return args -> template.convertAndSend(
                "", "lab.version.spring", "hello from Spring AMQP");
    }
}
```

Place these classes in a package scanned by `@SpringBootApplication` and run the application with a running broker. Standard configuration automatically declares the queue from the `Queue` bean via `RabbitAdmin` when a suitable connection is available. The listener will print:

```text
Spring received: hello from Spring AMQP
```

This is only a **compatibility smoke test**. Production also requires confirmation policies, retries, consumer idempotency, failed-message handling, and concurrency limits. If the queue is not declared in time or the app lacks permission to manage topology, check `RabbitAdmin` and connection logs rather than jumping to the conclusion that the Spring version is incompatible.

## 10. Detecting and Resolving Compatibility Issues

| Symptom | What to Check First | How to Fix |
|---|---|---|
| RabbitMQ node fails to start | `docker logs rabbitmq-lab`, `erlang_version` output, official matrix | Use an official image or change Erlang to a series supported by RabbitMQ |
| `Connection refused` to `localhost:5672` | Is the container running? Port mapping? `listeners`? App running on host or in container? | Use the right hostname/port; from an app container use the `rabbitmq` service DNS name |
| Can access Management UI, but client cannot connect | Port 15672 differs from 5672; check user, vhost, firewall | Connect via AMQP to 5672; verify credentials/vhost |
| `ACCESS_REFUSED` or `NOT_ALLOWED` | Account, configure/write/read permissions, and vhost | Grant appropriate permissions to the lab user; avoid overly broad permissions in production |
| `PRECONDITION_FAILED` when declaring queue | Does an existing queue have different durable, exclusive, or arguments settings? | Align topology; in a lab you can use a new queue name instead of changing an existing queue's config |
| `ClassNotFoundException` / `NoSuchMethodError` | `mvn dependency:tree`; Spring/client JAR versions | Use the BOM and remove conflicting overrides; exclude old transitive dependencies |
| Missing `RabbitTemplate` bean | Do you have the right AMQP 0.9.1 starter for your Boot version? | Boot 4.2 uses `spring-boot-starter-rabbitmq`; check auto-configuration modules |
| Code uses `com.rabbitmq.client.Channel`, but dependency is AMQP 1.0 | Artifact group and protocol | Pick `com.rabbitmq:amqp-client`/Spring Rabbit AMQP 0.9.1 |
| Published successfully, but message not visible in queue | Exchange, routing key, binding, permissions, mandatory returns | Check routing; broker confirm on publish does not guarantee the message was routed |
| Listener processes message multiple times | Consumer ack, connection reset, requeue/redelivery | Design for idempotency; do not blame every redelivery on a version bug |
| Changed password in `compose.yml`, but login still fails | Volume already existed and user was created previously | Change the password via an admin tool or intentionally create a fresh lab environment |

You can inspect underlying details with:

```shell
docker logs rabbitmq-lab
docker exec rabbitmq-lab rabbitmq-diagnostics -q server_version
docker exec rabbitmq-lab rabbitmq-diagnostics -q erlang_version
docker exec rabbitmq-lab rabbitmq-diagnostics listeners
docker exec rabbitmq-lab rabbitmqctl list_users
```

Do not include logs containing credentials, tokens, or sensitive data in public reports.

### 10.1. Do Client and Broker Need the Same Version?

No. The AMQP protocol defines the wire format and communication behavior between client and broker; the two programs do not share a single version numbering scheme. However, **you may connect successfully yet still be unable to use a new feature** because that feature requires a specific broker version, plugin, queue type, or client API.

A sound verification workflow is:

1. Cross-check the support docs for both server and client.
2. Establish a connection successfully.
3. **Actually test** the features your project relies on, such as publisher confirms, mandatory returns, consumer acks, DLX, or quorum queues.
4. Test broker restarts, network drops, retry/redelivery, and business errors before going to production.

## 11. Choosing Versions for Quorum Queues, High Load, and Clusters

A **single-node lab** lets you practice queue APIs, configuration, and basic operations; it **does not prove multi-node fault tolerance** of quorum queues. If the goal is to test a quorum queue surviving a single-node failure, you must have an appropriate multi-node cluster, replication configuration, and real fault tests.

When going beyond the lab environment:

- **Quorum queues:** check features and limitations for your exact RabbitMQ version; disk cost, replication, leader election, and node count requirements differ from classic queues.
- **Publisher confirms and acknowledgements:** both broker and client must support the mechanism in use; publish confirmation and delivery processing acknowledgement happen at two different points in time.
- **Retry, TTL, and dead-lettering:** check queue-type semantics, routing, policies, and retry counting; avoid infinite requeue loops.
- **Flow control and capacity:** newer versions do not eliminate resource limits; you must account for queue depth, ingress/egress, prefetch, memory, disk, and latency.
- **Security:** pick a version free of known unpatched vulnerabilities, and configure TLS, user/vhost permissions, and management endpoint restrictions.
- **Clusters:** keep nodes on the same Erlang major version where possible, follow the supported RabbitMQ upgrade path, and enable required feature flags before rolling upgrades as documented. Do not perform arbitrary cross-version rolling upgrades.

For example, at this lesson's baseline, when upgrading RabbitMQ from certain older series to 4.4, RabbitMQ documentation requires **stepping through an appropriate intermediate series** rather than jumping directly; consult the [RabbitMQ Upgrade Guide](https://www.rabbitmq.com/docs/upgrade) for your exact source and target versions. The fact that a Java client can connect to 4.4 does not mean an old cluster can rolling-upgrade directly to 4.4.

## 12. Hands-On Exercise: Proving Your Version Set

**Context:** a team of learners needs an environment that works for both plain Java examples and Spring AMQP while remaining stable enough for upcoming lessons on queues, exchanges, and acks.

### Task A — Lock In the Version Set

Fill in the following table:

| Component | Actual Value | Verification Source |
|---|---|---|
| RabbitMQ Server | ... | `rabbitmq-diagnostics server_version` |
| Erlang/OTP | ... | `rabbitmq-diagnostics erlang_version` |
| Docker image tag | ... | `compose.yml` / image inspect |
| JDK on dev machine | ... | `java -version` |
| JDK used by Maven | ... | `mvn -version` |
| Direct Java client | ... | `pom.xml` / dependency tree |
| Spring Boot | ... | Parent/BOM |
| Spring AMQP | ... | Maven dependency tree |
| Protocol | ... | API/client in use |

**Pass criteria:** RabbitMQ ↔ Erlang falls within the compatibility matrix; the JDK meets application requirements; Java and Spring libraries match AMQP 0.9.1.

### Task B — Start and Inspect the Broker

1. Start Compose with RabbitMQ 4.4.1.
2. Verify the broker starts and returns the selected versions.
3. Access the Management UI and verify the AMQP listener.
4. If port 5672 is already occupied, try changing the **host port** (e.g., `127.0.0.1:5673:5672`) and update the port in the client; you do not need to change the broker port inside the container.

**Pass criteria:** CLI retrieves versions, the Management UI works, and the client can connect over AMQP.

### Task C — Java and Spring AMQP

1. Run `RabbitVersionSmokeTest` and verify one successful publish/consume/ack cycle.
2. Run a Spring Boot 4.2.0 test using the starter for RabbitMQ AMQP 0.9.1.
3. Print the dependency tree and confirm Spring AMQP dependencies are managed by the BOM.
4. Stop RabbitMQ and observe the connection error; restart it and test sending/receiving again.

**Pass criteria:** both applications connect to the same broker; learners can distinguish network/broker errors from dependency/protocol errors.

### Task D — Analyze Misconfiguration Scenarios

Explain the expected outcome and how to fix each scenario:

1. RabbitMQ 4.3.6 is used, but the system has Erlang 29.x installed.
2. Spring Boot 4.2.0 uses `spring-boot-starter-amqp`, while the lab requires `RabbitTemplate`/AMQP 0.9.1.
3. Terminal uses JDK 21, but Maven uses a different JDK.
4. A client inside a container uses `localhost:5672` to call RabbitMQ in another container.
5. RabbitMQ Server had a patch upgrade, but a Java client dependency was pinned to an old version and throws `NoSuchMethodError`.

For each scenario, clearly state the **misconfigured element**, **diagnostic check**, **fix**, and **post-fix verification evidence**.

## 13. Pre-Flight Checklist Before Continuing RabbitMQ Lessons

- [ ] Recorded exact actual server release/patch, Erlang/OTP, and JDK versions.
- [ ] Verified RabbitMQ ↔ Erlang falls within the official support matrix.
- [ ] Selected AMQP 0.9.1, AMQP 1.0, or Stream according to lesson requirements.
- [ ] Declared the right Java client or Spring Boot starter, avoiding conflicting dependencies.
- [ ] Pinned image and dependency versions sufficiently for others to reproduce the lab.
- [ ] Verified port 5672, Management UI, and username/vhost/permissions.
- [ ] Successfully published and consumed at least one message.
- [ ] Understood how publisher confirms differ from consumer acknowledgements.
- [ ] Known how to inspect logs, CLI status, and dependency tree when errors occur.
- [ ] Noted the limitations of a single-node lab before testing quorum/clusters.

## 14. Official Documentation for Re-Checking Versions

Re-open these links **at actual deployment time**, because matrices and newer releases continue to evolve:

1. [RabbitMQ — Release Information](https://www.rabbitmq.com/release-information): server versions, release dates, support lifecycle.
2. [RabbitMQ — Erlang Version Requirements](https://www.rabbitmq.com/docs/which-erlang): RabbitMQ ↔ Erlang/OTP matrix and per-release notes.
3. [RabbitMQ — Installing RabbitMQ](https://www.rabbitmq.com/docs/download): installation methods and Docker images to get started.
4. [Docker Hub — RabbitMQ Official Image](https://hub.docker.com/_/rabbitmq): `-management` image tags, supported versions, and architectures.
5. [RabbitMQ — Java Client Library](https://www.rabbitmq.com/client-libraries/java-client): Java AMQP 0.9.1 library and released versions.
6. [RabbitMQ — Java Libraries Support](https://www.rabbitmq.com/client-libraries/java-versions): support lifecycle and JDK ranges.
7. [Spring Boot — AMQP Reference](https://docs.spring.io/spring-boot/reference/messaging/amqp.html): starters and protocol-specific configuration in the current Spring Boot release.
8. [Spring Boot — System Requirements](https://docs.spring.io/spring-boot/system-requirements.html): Java, Maven, Gradle, Spring Framework.
9. [Spring AMQP — Reference](https://docs.spring.io/spring-amqp/reference/): Spring APIs, `@RabbitListener`, and `RabbitTemplate`.
10. [RabbitMQ — Upgrade Guide](https://www.rabbitmq.com/docs/upgrade): version upgrade paths and feature flags.

**Remember:** choosing RabbitMQ versions means choosing **an evidence-backed combination**: a server matched with Erlang, Java/Spring matched with the JDK, a client using the right protocol, and the actual version set verified with a send-and-receive connection test. Once those criteria are met, subsequent lessons on routing, reliability, load limiting, and cluster operations stand on a dependable foundation.

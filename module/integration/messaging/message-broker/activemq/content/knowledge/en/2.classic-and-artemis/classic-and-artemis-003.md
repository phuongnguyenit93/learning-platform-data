# Distinguishing `javax.jms` and `jakarta.jms` Namespaces When Choosing Libraries

> **Chapter:** Classic and Artemis  
> **Context:** Apache ActiveMQ Classic and Apache ActiveMQ Artemis provide message brokers for asynchronous communication via queues, topics, and network protocols. Java producers/consumers can use JMS or Jakarta Messaging to send messages, acknowledge receipt, execute transactions, handle redelivery, and use dead-letter queues (DLQ).

## 1. Real-World Scenario

An order application sends an `order.created` event to a queue; a payment service consumes the message, persists data, and acknowledges processing. In an older Java project, you see:

```java
import javax.jms.ConnectionFactory;
import javax.jms.Message;
import javax.jms.Queue;
```

In a new project using Spring Framework 6, you instead see:

```java
import jakarta.jms.ConnectionFactory;
import jakarta.jms.Message;
import jakarta.jms.Queue;
```

The interface names look identical, but `javax.jms.ConnectionFactory` and `jakarta.jms.ConnectionFactory` are **two different Java types**. The compiler and JVM identify types by their fully qualified package name; they cannot be assigned, cast, or binary-linked interchangeably. Choosing the wrong client library can cause compilation errors, `NoClassDefFoundError`, `ClassCastException`, or Spring bean initialization failures.

**Lesson objectives:** recognize the API generations, choose the right client library for Classic/Artemis, write producer/consumer examples, resolve namespace-mixing errors, and prepare a tested `javax` → `jakarta` migration.

## 2. How Did the Two Namespaces Come About?

JMS (Java Message Service) is the standard interface for Java applications to communicate with messaging systems. When the Java EE platform transitioned to Jakarta EE, the JMS specification was renamed **Jakarta Messaging**; the most significant milestone for source code was the package rename in Jakarta Messaging **3.0**.

| Platform / Specification | Package of JMS Interfaces | Notes |
| --- | --- | --- |
| Java EE, JMS 1.1 / 2.0 | `javax.jms.*` | Used by many legacy Java EE and older Spring applications |
| Jakarta EE 8, Jakarta Messaging 2.0 | **Still** `javax.jms.*` | The standard name changed, but the namespace had not yet changed |
| Jakarta EE 9, Jakarta Messaging 3.0 | `jakarta.jms.*` | Milestone replacing `javax` with `jakarta` |
| Jakarta EE 10, Jakarta Messaging 3.1 | `jakarta.jms.*` | API used by modern Jakarta stacks |

It is essential to distinguish the **Maven artifact name** from the **Java package inside the JAR**:

- `jakarta.jms:jakarta.jms-api:2.0.3` **still contains** `javax.jms.*`. Do not guess the namespace from the word "jakarta" in the `groupId`.
- `jakarta.jms:jakarta.jms-api:3.1.0` contains `jakarta.jms.*`.
- The API JAR only defines interfaces such as `ConnectionFactory`, `Queue`, and `Message`. To connect to a broker, the application also needs a compatible **provider client**.

For example, the following snippet is **not type-compatible** in Java:

```java
javax.jms.ConnectionFactory oldFactory;
jakarta.jms.ConnectionFactory newFactory;

// Invalid type assignment, even though the simple interface name is the same:
// newFactory = oldFactory;
```

Changing the namespace does not automatically alter the semantics of queues/topics, acknowledgment, transactions, redelivery, or DLQs. Those behaviors come from the specification, provider version, and broker configuration; they still must be tested separately during an upgrade.

### Java API Is Not the Same as Wire Protocol

```mermaid
flowchart LR
    A["Application A\njavax.jms"] --> C1["Client provider A"]
    B["Application B\njakarta.jms"] --> C2["Client provider B"]
    C1 -->|"Broker-supported protocol"| D["ActiveMQ Broker"]
    C2 -->|"Broker-supported protocol"| D
    D --> E["Queue / Topic"]
```

Applications A and B **can** use different namespaces when running in separate JVMs, connecting to the same broker, provided each client is compatible with the protocol, destination, and message format. For example, two services exchanging JSON in a `TextMessage` over a queue do not have to share the same Java namespace. Conversely, **within the same JVM**, `javax.jms.*` classes cannot satisfy dependencies expecting `jakarta.jms.*`.

Three factors must be verified separately:

1. **Compile/runtime API:** do the code and framework use `javax.jms` or `jakarta.jms`?
2. **Client library:** which artifact provides the `ConnectionFactory` implementation?
3. **Broker/protocol:** can the client connect to the broker using OpenWire, Artemis Core, AMQP, or the corresponding protocol?

## 3. Library Selection Table for Classic and Artemis

The table uses **illustrative released versions as of November 2026**. In real projects, keep versions aligned with your BOM, JDK, broker, and deployed release notes.

| Broker / Purpose | Maven Dependency for Client | Java Namespace | Key Points |
| --- | --- | --- | --- |
| **Classic 5.19.x**, traditional apps | `org.apache.activemq:activemq-client:5.19.12` | `javax.jms` | Classic 5.x client |
| **Classic 5.19.x**, Jakarta apps | `org.apache.activemq:activemq-client-jakarta:5.19.12` | `jakarta.jms` | Transition client for connecting to **remote brokers** |
| **Classic 6.4.x** | `org.apache.activemq:activemq-client:6.4.0` | `jakarta.jms` | Artifact name `activemq-client` retained; namespace changed |
| **Artemis 2.57.0**, traditional JMS | `org.apache.artemis:artemis-jms-client:2.57.0` | `javax.jms` | JMS 2.0 client |
| **Artemis 2.57.0**, Jakarta | `org.apache.artemis:artemis-jakarta-client:2.57.0` | `jakarta.jms` | Jakarta Messaging 3.x client |

### 3.1. ActiveMQ Classic 5.x: Dedicated Transition Client

For Classic 5.x, `activemq-client` uses the `javax.jms` namespace. Apache provides `activemq-client-jakarta` starting from **5.18.1+** for applications that have moved to `jakarta.jms` but still need to connect to a Classic 5.x broker.

**Important limitation:** `activemq-client-jakarta` is a client for **remote brokers**. According to Apache documentation, do not use it in the same JVM as `activemq-client` or an embedded Classic broker still based on `javax.jms`; consequently, it does not support embedded broker/`vm://` scenarios. Run the broker as a separate process and connect over TCP.

Maven configuration for Classic 5.19.12 when code uses `javax.jms`:

```xml
<dependency>
    <groupId>org.apache.activemq</groupId>
    <artifactId>activemq-client</artifactId>
    <version>5.19.12</version>
</dependency>
```

If code uses `jakarta.jms` and the Classic 5.x broker runs **remotely**, **replace** the dependency above with:

```xml
<dependency>
    <groupId>org.apache.activemq</groupId>
    <artifactId>activemq-client-jakarta</artifactId>
    <version>5.19.12</version>
</dependency>
```

**Do not place both 5.x variants in the same module** just to have both namespaces available: they contain identically named implementation classes and incompatible runtime paths.

### 3.2. ActiveMQ Classic 6.x: Familiar Artifact, New Namespace

In Classic 6.x, `activemq-client` uses `jakarta.jms`:

```xml
<dependency>
    <groupId>org.apache.activemq</groupId>
    <artifactId>activemq-client</artifactId>
    <version>6.4.0</version>
</dependency>
```

The transition module `activemq-client-jakarta` is no longer published in Classic 6.x. Therefore, **looking only at the name `activemq-client` is not enough**: you must check the major version as well.

Apache documents Classic's support for JMS 2.0/Jakarta Messaging 3.1 as **partial**. Some advanced APIs such as asynchronous sending with `CompletionListener`, delivery delay, or shared topic consumers progress release by release. If you need those APIs, check the *Implementation Progress* table and run integration tests on the exact version in use rather than inferring full support from the namespace name.

### 3.3. Artemis: Choose One of the Two Clients

Artemis provides two separate artifacts:

```xml
<!-- Project using javax.jms -->
<dependency>
    <groupId>org.apache.artemis</groupId>
    <artifactId>artemis-jms-client</artifactId>
    <version>2.57.0</version>
</dependency>
```

```xml
<!-- Project using jakarta.jms: replace the dependency above with this one -->
<dependency>
    <groupId>org.apache.artemis</groupId>
    <artifactId>artemis-jakarta-client</artifactId>
    <version>2.57.0</version>
</dependency>
```

**Note on Maven groupId:** Artemis has become an independent Apache top-level project. Starting from version **2.50.0**, the groupId changed from `org.apache.activemq` to **`org.apache.artemis`**. For older versions, documentation and POMs may still reference `org.apache.activemq:artemis-jms-client` or `org.apache.activemq:artemis-jakarta-client`. For 2.50.0 and later, use the new groupId; old relocation POMs exist only for transition support.

Changing the groupId **does not mean renaming the Java class** of the Artemis provider:

```java
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;
```

You still use the class above, but **which interface type the class implements** depends on whether the build selects `artemis-jms-client` or `artemis-jakarta-client`.

## 4. Java Producer/Consumer Examples by Namespace

Assume an **Artemis** broker is running and accepting connections at `tcp://localhost:61616`. Queue `demo.orders` is configured or allowed to auto-create on the broker. The two examples below use **two independent Maven projects**, each including only its corresponding Artemis dependency from Section 3.3.

To illustrate transacted acknowledgment, each example:

1. Creates a transacted `JMSContext`.
2. Sends a persistent `TextMessage` to the queue.
3. Calls `commit()` on the send transaction.
4. Receives a message with a 5-second timeout.
5. Calls `commit()` to finalize the receive transaction.

### 4.1. Project A: `javax.jms` + `artemis-jms-client`

File `JavaxArtemisDemo.java`:

```java
import javax.jms.ConnectionFactory;
import javax.jms.DeliveryMode;
import javax.jms.JMSContext;
import javax.jms.Message;
import javax.jms.Queue;

import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public class JavaxArtemisDemo {
    public static void main(String[] args) {
        ConnectionFactory factory =
                new ActiveMQConnectionFactory("tcp://localhost:61616");

        try (JMSContext context =
                     factory.createContext(JMSContext.SESSION_TRANSACTED)) {

            Queue orders = context.createQueue("demo.orders");

            context.createProducer()
                   .setDeliveryMode(DeliveryMode.PERSISTENT)
                   .send(orders, "ORDER-1001");
            context.commit(); // Commit send transaction

            Message message = context.createConsumer(orders).receive(5000);
            if (message == null) {
                System.out.println("No message on queue within 5 seconds");
                return;
            }

            System.out.println("Received: " + message.getBody(String.class));
            context.commit(); // Commit receive transaction
        }
    }
}
```

Here `JMSContext`, `Queue`, and `Message` are **`javax.jms`** types. The example uses JMS 2.0 without relying on features exclusive to Jakarta Messaging 3.x.

### 4.2. Project B: `jakarta.jms` + `artemis-jakarta-client`

File `JakartaArtemisDemo.java`:

```java
import jakarta.jms.ConnectionFactory;
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSContext;
import jakarta.jms.Message;
import jakarta.jms.Queue;

import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public class JakartaArtemisDemo {
    public static void main(String[] args) {
        ConnectionFactory factory =
                new ActiveMQConnectionFactory("tcp://localhost:61616");

        try (JMSContext context =
                     factory.createContext(JMSContext.SESSION_TRANSACTED)) {

            Queue orders = context.createQueue("demo.orders");

            context.createProducer()
                   .setDeliveryMode(DeliveryMode.PERSISTENT)
                   .send(orders, "ORDER-2002");
            context.commit();

            Message message = context.createConsumer(orders).receive(5000);
            if (message == null) {
                System.out.println("No message on queue within 5 seconds");
                return;
            }

            System.out.println("Received: " + message.getBody(String.class));
            context.commit();
        }
    }
}
```

**Observation:** Most of the send/receive logic is identical. Choosing the namespace in the **JMS imports** must be paired with the appropriate client provider artifact; the Artemis class name `ActiveMQConnectionFactory` does not change.

Because the example uses `SESSION_TRANSACTED`, receipt is confirmed with `commit()`, not `message.acknowledge()`. If processing fails before `commit()`, you can call `context.rollback()`; the broker handles redelivery and DLQ according to configured policies. Consumers must be written to be **idempotent** since a message can be reprocessed. Neither the `javax` nor the `jakarta` namespace by itself determines retry counts or DLQ names.

**When using Classic:** change the factory class to `org.apache.activemq.ActiveMQConnectionFactory` and select the Classic artifact from the table in Section 3. Pay attention to Classic's per-feature JMS 2.0 support level. In environments requiring compatibility with JMS 1.1 code, you can use the traditional `Connection` → `Session` → `MessageProducer` / `MessageConsumer` API instead of `JMSContext`.

## 5. Typical Errors and How to Fix Them

### 5.1. Wrong `ConnectionFactory` Type at Compile Time

```java
import javax.jms.ConnectionFactory;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public class WrongClient {
    ConnectionFactory factory =
            new ActiveMQConnectionFactory("tcp://localhost:61616");
}
```

This snippet is **invalid** if Maven only resolves `artemis-jakarta-client`, because that provider implements `jakarta.jms.ConnectionFactory`, not `javax.jms.ConnectionFactory`. The compiler will report `incompatible types`.

**Fix:** pick one complete stack: either (a) `javax.jms` + `artemis-jms-client`, or (b) `jakarta.jms` + `artemis-jakarta-client`. Changing imports alone without changing the dependency is insufficient.

### 5.2. Only the API JAR Is Present, Missing the Provider

```xml
<dependency>
    <groupId>jakarta.jms</groupId>
    <artifactId>jakarta.jms-api</artifactId>
    <version>3.1.0</version>
</dependency>
```

This dependency supplies **interfaces** only; it does not provide an implementation to connect to ActiveMQ. You must add the appropriate Artemis/Classic client or use a Spring Boot starter that manages the client.

### 5.3. Confusing `jakarta.jms-api:2.0.3` with `jakarta.jms`

Maven coordinates `jakarta.jms:jakarta.jms-api:2.0.3` still use the **`javax.jms`** package. When code imports `jakarta.jms`, the compiler may report `package jakarta.jms does not exist`. Read versions carefully and inspect the actual JAR in the dependency tree or with `jar tf`.

### 5.4. Runtime Errors from an Unaligned Classpath

| Symptom | Cause to Check | Resolution |
| --- | --- | --- |
| `NoClassDefFoundError: jakarta/jms/ConnectionFactory` | Runtime lacks the `jakarta.jms` API or the dependency was excluded | Inspect runtime dependency tree and packaged artifact |
| `NoClassDefFoundError: javax/jms/ConnectionFactory` | Legacy module requires `javax.jms` but classpath lacks it | Re-align provider, API, and framework |
| `ClassCastException` / `LinkageError` | Java components compiled against different namespaces or conflicting providers | Use a single namespace within an integration boundary |
| `NoSuchMethodError` | Mismatched API/provider/framework versions or stale JARs present | Identify which class/JAR the JVM actually loads |
| `ConnectionFactory` bean creation fails in Spring | Spring expects `jakarta.jms` while client supplies `javax.jms`, or vice versa | Pick the client matching the Spring generation |
| Cannot create an embedded Classic 5.x broker with Jakarta client | Transition `activemq-client-jakarta` limitation | Run the Classic 5.x broker remotely and connect over TCP |

**Do not try to fix type mismatches by adding both provider variants to the classpath.** Two different Java API package names can coexist as types, but providers with identically named classes or frameworks expecting a single `ConnectionFactory` type will still conflict.

## 6. Context in Spring and Dependency Management

| Application Stack | Typical JMS Namespace | Selection |
| --- | --- | --- |
| Spring Framework 5 / Spring Boot 2.x | `javax.jms` | Choose a Javax client, e.g., Artemis `artemis-jms-client` |
| Spring Framework 6 / Spring Boot 3.x and later | `jakarta.jms` | Choose a Jakarta client, e.g., Artemis `artemis-jakarta-client` |
| Plain Java SE without Spring | Decided by the project | Choose based on the compiled API and required provider |

Spring Boot example connecting to **Artemis**, letting the BOM/starter manage dependency versions:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-artemis</artifactId>
</dependency>
```

Example connection configuration:

```yaml
spring:
  artemis:
    mode: native
    broker-url: tcp://localhost:61616
    user: app_user
    # Configure password via environment variable or deployment secret management.
```

With Spring Framework 6, `JmsTemplate` remains in package `org.springframework.jms.core`, while the factory bean uses `jakarta.jms.ConnectionFactory`:

```java
import jakarta.jms.ConnectionFactory;

import org.springframework.jms.core.JmsTemplate;

public class OrderPublisher {
    private final JmsTemplate jms;

    public OrderPublisher(ConnectionFactory connectionFactory) {
        this.jms = new JmsTemplate(connectionFactory);
    }

    public void publish(String orderId) {
        jms.convertAndSend("demo.orders", orderId);
    }
}
```

When using a starter, avoid overriding the client to an arbitrary version different from the BOM without compatibility checks. For Classic 5.x with Jakarta Spring, keep in mind the remote-only limitation of the transition client. For embedded brokers, check the exact Classic line supported by the framework.

Inspect dependencies with Maven:

```bash
mvn dependency:tree
mvn dependency:tree -Dincludes=jakarta.jms:jakarta.jms-api
mvn dependency:tree -Dincludes=org.apache.activemq:activemq-client
mvn dependency:tree -Dincludes=org.apache.artemis:artemis-jakarta-client
```

Inspect actual packages inside a JAR (for example in a shell with `grep`):

```bash
jar tf path/to/jakarta.jms-api-2.0.3.jar | grep 'javax/jms/ConnectionFactory'
jar tf path/to/jakarta.jms-api-3.1.0.jar | grep 'jakarta/jms/ConnectionFactory'
```

On PowerShell, you can replace `grep` with `Select-String`. `path/to/...` is a placeholder; use the actual JAR path downloaded by Maven. For Dockerized apps, fat JARs, or application server deployments, inspect the actual **runtime classpath**, not just compile dependencies.

## 7. Roadmap for Migrating from `javax.jms` to `jakarta.jms`

Suppose an `order-processing` service currently uses Spring Boot 2 + the Artemis `javax.jms` client and needs to migrate to Spring Boot 3+.

1. **Inventory code and dependencies:** locate `javax.jms.*`, `ConnectionFactory`, `JmsTemplate`, `@JmsListener`, transaction managers, pooling, message converters, and test fixtures.
2. **Lock the target stack:** determine the JDK, Spring version, and corresponding client provider. For Artemis choose `artemis-jakarta-client`; for Classic 5.19.x choose the transition client if the broker is remote; for Classic 6.x use `activemq-client` 6.x.
3. **Update dependencies, then imports:** update the API package together with the client provider and resolve transitive libraries. Do not bulk-replace `javax.naming.*` with `jakarta.naming.*`: JNDI `javax.naming` belongs to Java SE, not the migrated JMS namespace.
4. **Review Maven groupId for Artemis:** if upgrading from Artemis 2.49 or earlier to 2.50+, update `org.apache.activemq` to `org.apache.artemis` for the relevant Artemis modules.
5. **Verify contracts across the broker:** producers/consumers must use compatible queues/topics, routing, serialization, and access permissions. Prefer schema-defined payloads like JSON/Avro/Protobuf when integrating multiple services; avoid `ObjectMessage` using Java serialization due to classloader, class compatibility, and deserialization security issues.
6. **Test failure paths and operations:** send persistent messages, verify acknowledgment timing, test `commit`/`rollback`, redelivery, DLQ, broker restarts, account permissions, queue backlogs, and reconnect logs. Migrate one service at a time where broker protocols allow, monitoring errors before broader rollout.

**What does not change:** switching namespaces does not require deleting queues/topics, replacing the entire broker, or changing routing keys. **What must be verified:** whether the client provider supports your exact environment and the features actually used.

## 8. Hands-On Exercises and Self-Check Questions

**Hands-on exercise:** create two Java Maven projects (e.g., JDK 17) connecting to an Artemis broker at `localhost:61616` with send/consume permissions on queue `demo.orders`.

1. Project A uses `org.apache.artemis:artemis-jms-client:2.57.0` and `JavaxArtemisDemo`; verify receipt of `ORDER-1001`.
2. Project B uses `org.apache.artemis:artemis-jakarta-client:2.57.0` and `JakartaArtemisDemo`; verify receipt of `ORDER-2002`.
3. Intentionally change the imports in Project B to `javax.jms` while keeping the Jakarta dependency; explain the type error reported by the compiler.
4. Try calling `rollback()` instead of `commit()` after receiving; observe broker redelivery per policy and retry counts. Do not test on a production queue.
5. Run `mvn dependency:tree` and identify which JAR provides the API and which JAR provides the provider implementation.

**Self-check:**

- Does `jakarta.jms-api:2.0.3` provide `jakarta.jms.ConnectionFactory`? **No**; 2.0.x still uses `javax.jms`.
- What should Classic 5.19.x use for `jakarta.jms`? **`activemq-client-jakarta`**, with the broker running **remotely**.
- What should Classic 6.4.x use for `jakarta.jms`? **`activemq-client`** from the 6.x line.
- What should Artemis 2.57.0 use for `javax.jms`? **`org.apache.artemis:artemis-jms-client`**.
- Can two services on different namespaces exchange messages? **Yes**, provided the clients are compatible with the broker/protocol and message contract.
- Does replacing `javax.jms` with `jakarta.jms` automatically change redelivery/DLQ policies? **No**.

## 9. Checklist Before Finalizing Dependencies

- [ ] Identified whether the framework requires `javax.jms` or `jakarta.jms`.
- [ ] Clearly identified Classic **5.x**, Classic **6.x**, or Artemis.
- [ ] Selected the matching client artifact and compatible **version**.
- [ ] If Artemis >= 2.50.0, verified Maven `groupId=org.apache.artemis`.
- [ ] Verified both the API JAR and provider JAR in the dependency tree.
- [ ] No conflicting client providers placed on the same classpath.
- [ ] For Classic, checked JMS 2.0/3.1 support limits and embedded/remote constraints.
- [ ] Tested queue/topic send/receive, acknowledgment, transactions, redelivery, DLQ, and broker permissions.

## References

1. [Jakarta Messaging 3.1 Specification — Appendix on Namespace Changes in 3.0](https://jakarta.ee/specifications/messaging/3.1/jakarta-messaging-spec-3.1.html).
2. [Jakarta Messaging 2.0 API — `javax.jms`](https://jakarta.ee/specifications/messaging/2.0/apidocs/javax/jms/package-summary).
3. [ActiveMQ Classic — Jakarta Messaging 3.1 & JMS 2.0 Support](https://activemq.apache.org/components/classic/documentation/jms2).
4. [ActiveMQ Classic — Release Lines and Support Status](https://activemq.apache.org/components/classic/download/).
5. [ActiveMQ Artemis — Client Classpath and Two Client Variants](https://artemis.apache.org/components/artemis/documentation/latest/client-classpath).
6. [Artemis — Maven groupId Migration from 2.50.0](https://artemis.apache.org/artemis-tlp-groupid-migration).
7. [Spring Boot — JMS, Classic, and Artemis](https://docs.spring.io/spring-boot/reference/messaging/jms.html).

# Choosing spring-boot-starter-activemq or spring-boot-starter-artemis

> **Chapter:** Spring Boot  
> **Scope:** Java JMS integration with Apache ActiveMQ Classic or Apache ActiveMQ Artemis. This article focuses on **deciding which Spring Boot starter to choose, client–protocol–broker compatibility, and Spring Boot auto-configuration**; it does not expand into the full queue/topic mechanism, acknowledgment, or DLQ.

## 1. Choose by **broker and wire protocol**, not by product name

Both starters allow the application to write code using `JmsTemplate`, `@JmsListener`, and `jakarta.jms.*` interfaces (in Spring Boot 3.x). However, **JMS is an API**, whereas the wire protocol between client and broker is a separate matter.

| Case | Recommended choice | Client/provider typically brought onto classpath | Required connection path |
| --- | --- | --- | --- |
| Broker is **Apache ActiveMQ Classic**, using **OpenWire** | `spring-boot-starter-activemq` | Jakarta-compatible ActiveMQ Classic JMS client in Boot 3.x | Classic OpenWire `transportConnector` |
| Broker is **Apache ActiveMQ Artemis**, using **Artemis CORE** | `spring-boot-starter-artemis` | Artemis Jakarta JMS client / Artemis CORE protocol | Artemis `acceptor` with `CORE` enabled |
| Artemis broker has **OpenWire** enabled, application already uses Classic client | Can keep `starter-activemq` if compatibility has been tested | Classic OpenWire client | Artemis acceptor supporting `OPENWIRE` |
| Broker only exposes **AMQP 1.0** for JMS | Do not assume either starter speaks AMQP | Typically use **Qpid JMS** and configure an appropriate `ConnectionFactory` | AMQP acceptor/listener |
| Broker/provider is unknown | **Verify first**, do not choose a starter by trial and error | Need to identify broker version, protocol, and port | Broker logs/listener configuration and client handshake |

```mermaid
flowchart TD
    A["Spring Boot application needs JMS"] --> B{"Which broker is used?"}
    B -->|"ActiveMQ Classic"| C["starter-activemq\nClassic JMS / OpenWire"]
    B -->|"Artemis"| D{"Which client protocol is needed?"}
    D -->|"CORE"| E["starter-artemis\nArtemis JMS / CORE"]
    D -->|"OpenWire compatible"| F["starter-activemq\ntest compatibility"]
    D -->|"AMQP 1.0"| G["Qpid JMS + custom config\ndo not choose by starter name alone"]
```

**Priority rule:** for new deployments with **Artemis and native CORE**, use `spring-boot-starter-artemis`. When connecting to **Classic via OpenWire**, use `spring-boot-starter-activemq`. The fact that Artemis supports OpenWire **does not** make the two starters equivalent in client behavior, HA, failover, URI options, or extended features.

### Port `61616` does not tell you the provider

Both Classic and Artemis can listen on `tcp://localhost:61616`. The same TCP port **does not** mean the client is using the right protocol. Check the broker type and listener:

- Classic: `transportConnector` configuration such as `tcp://0.0.0.0:61616`, typically OpenWire.
- Artemis: `acceptor` can allow `CORE`, `AMQP`, `OPENWIRE`, or multiple protocols on the same port.
- TLS, authentication, container/Kubernetes networking, and advertised connectors must be tested separately.

If the client connects over TCP but the broker reports a handshake/protocol error, **do not fix it by arbitrarily switching `spring.activemq.*` to `spring.artemis.*`**; verify the right client JAR, protocol, and port.

## 2. Version compatibility matrix before adding dependencies

The examples below target **Spring Boot 3.x, Java 17+**, using `jakarta.jms.*`. For Spring Boot 4.x or older stacks, check the BOM/auto-configuration of the exact version you are running before copying configurations; do not mix APIs just because interface names look the same.

| Layer | Spring Boot 3.x + Classic | Spring Boot 3.x + Artemis |
| --- | --- | --- |
| Spring abstraction | `spring-jms`, `JmsTemplate`, `@JmsListener` | Same |
| JMS API in Java code | `jakarta.jms.*` | `jakarta.jms.*` |
| Provider | ActiveMQ Classic Jakarta-compatible client selected by starter/BOM | Artemis Jakarta JMS client selected by starter/BOM |
| Provider factory (when configuring manually) | `org.apache.activemq.ActiveMQConnectionFactory` | `org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory` |
| Boot configuration namespace | `spring.activemq.*` | `spring.artemis.*` |
| Typical target | Classic OpenWire | Artemis native CORE |

**Common migration error:** for example, `javax.jms.Connection` from legacy ActiveMQ Classic 5.x **cannot replace** `jakarta.jms.Connection` expected by Spring Boot 3/Spring Framework 6. Similarly, arbitrarily placing an old `activemq-client` alongside the starter can cause `ClassNotFoundException`, bean type errors, or classpath conflicts.

**Versioning recommendation:** let the **Spring Boot BOM/parent** manage starter and JMS provider versions; do not manually pin a different `activemq-client(-jakarta)` or `artemis-jakarta-client` version without verifying compatibility. Maven/Gradle can show the dependency tree, but a JAR appearing in the tree does not prove that broker handshake and message flow work properly.

## 3. Maven and Gradle: choose **one** starter

Assume the project already uses Spring Boot parent/BOM 3.x and Java 17+.

### 3.1. If the broker is ActiveMQ Classic

Maven `pom.xml`:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-activemq</artifactId>
</dependency>
```

Gradle Kotlin DSL:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-activemq")
}
```

The starter provides the dependencies for Spring JMS and the ActiveMQ Classic client compatible with the Spring Boot line. You do **not** need to declare `spring-boot-starter-artemis` or a second provider version just to call `JmsTemplate`.

### 3.2. If the broker is Artemis

Maven `pom.xml`:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-artemis</artifactId>
</dependency>
```

Gradle Kotlin DSL:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-artemis")
}
```

This starter selects the native Artemis connection path; it **does not turn the application into a broker**. For a broker **external** to the application, configure `spring.artemis.mode=native` explicitly.

> **Do not bundle both starters into the same executable JAR just to switch brokers by profile.** When both providers/auto-configurations are present, which `ConnectionFactory` Spring creates may not be what you expect, or auto-configuration conditions may be disabled. If you need two brokers with different providers, create **two named factories, two explicitly configured `JmsTemplate`/listener factories**, or separate applications/modules. That is a multi-broker integration problem, not a standard starter selection.

## 4. `application.yml` configuration: two non-interchangeable namespaces

### 4.1. Classic: `spring.activemq.*`

Example configuration file for an application using **only `starter-activemq`**:

```yaml
spring:
  activemq:
    broker-url: tcp://localhost:61616
    user: ${BROKER_USER}
    password: ${BROKER_PASSWORD}
  jms:
    pub-sub-domain: false  # JmsTemplate uses Queue by default
```

Assume a Classic OpenWire broker is running; `BROKER_USER`/`BROKER_PASSWORD` are supplied from the environment. Production requires adding TLS and queue permissions per broker policy; do not hardcode real passwords.

In Classic, `broker-url` is the **Classic client transport URI**. For example, `failover:(tcp://a:61616,tcp://b:61616)?...` is Classic Failover Transport syntax, **not Artemis native failover syntax**.

### 4.2. Artemis: `spring.artemis.*`

Equivalent configuration example with **only `starter-artemis`**:

```yaml
spring:
  artemis:
    mode: native
    broker-url: tcp://localhost:61616
    user: ${BROKER_USER}
    password: ${BROKER_PASSWORD}
  jms:
    pub-sub-domain: false  # JmsTemplate uses Queue by default
```

`mode: native` explicitly states that the application connects to an **external broker**. Embedded Artemis is an option for some test/dev environments when embedded server dependencies and appropriate configuration are present; do **not** assume adding the starter means production will automatically start a local broker.

### 4.3. Which properties are shared, and which are provider-specific?

| Configuration | Scope | Meaning |
| --- | --- | --- |
| `spring.activemq.broker-url` | **Classic starter** | ActiveMQ Classic broker/transport URI |
| `spring.activemq.user/password` | **Classic starter** | Credentials for Classic provider |
| `spring.artemis.broker-url` | **Artemis starter** | Artemis client connector URI |
| `spring.artemis.mode=native` | **Artemis starter** | Requires connecting to an external broker |
| `spring.artemis.user/password` | **Artemis starter** | Credentials for Artemis client |
| `spring.jms.pub-sub-domain` | **Shared Spring JMS** | Default destination domain: `false` = Queue; `true` = Topic |
| `spring.jms.cache.*` | **Shared Spring JMS** | Caching options for JMS connections/sessions if Spring Boot configures a caching factory |

**Pitfall:** setting `spring.activemq.broker-url` in an application that only has `starter-artemis` usually fails to configure the Artemis ConnectionFactory. Spring Boot may fall back to defaults or fail to connect as expected. Check both **property namespaces** and **actual dependencies**, not just one YAML file.

## 5. Java code stays the same once the right starter is chosen

The value of Spring JMS is that business code depends on **`JmsTemplate` and `@JmsListener`**, not on the provider's ConnectionFactory package. The example below runs with **either** starter once a broker with the right protocol and the `orders.demo` queue are available.

File `MessagingDemoApplication.java`:

```java
package example.messaging;

import java.util.UUID;

import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;
import org.springframework.jms.annotation.EnableJms;
import org.springframework.jms.annotation.JmsListener;
import org.springframework.jms.core.JmsTemplate;
import org.springframework.stereotype.Component;

@SpringBootApplication
@EnableJms
public class MessagingDemoApplication {

    public static void main(String[] args) {
        SpringApplication.run(MessagingDemoApplication.class, args);
    }

    @Bean
    ApplicationRunner sendDemoMessage(JmsTemplate jmsTemplate) {
        return args -> {
            String eventId = UUID.randomUUID().toString();
            String payload = "{\"eventId\":\"" + eventId
                    + "\",\"orderId\":\"O-1001\"}";

            jmsTemplate.convertAndSend(
                    "orders.demo",
                    payload,
                    message -> {
                        message.setStringProperty("eventType", "OrderCreated");
                        message.setStringProperty("eventId", eventId);
                        return message;
                    });

            System.out.println("Submitted eventId=" + eventId);
        };
    }
}

@Component
class OrderCreatedListener {

    @JmsListener(destination = "orders.demo")
    public void onMessage(String jsonBody) {
        System.out.println("Received JSON: " + jsonBody);

        // Production: parse/validate schema and process idempotently.
        // Do not treat logging as business completion.
    }
}
```

**Specific assumptions:**

- The example uses `@EnableJms` to explicitly activate the infrastructure for `@JmsListener`.
- `JmsTemplate.convertAndSend(..., MessagePostProcessor)` creates a `TextMessage` for `String` using the default converter and adds JMS properties before sending.
- `@JmsListener` in the example receives the body as a `String`. If you want raw JMS message control or a custom converter, you must configure/define the appropriate parameter types.
- Both sender and listener run in the same process purely to **verify the send–receive path**, not as a mandatory architecture.
- The `orders.demo` queue must exist or the broker must allow appropriate auto-creation. In production, proactively provision destinations and control permissions rather than relying on the application creating them automatically.
- `spring.jms.pub-sub-domain=false` applies to queues in the example. When a Topic is needed, you must verify the domain of both `JmsTemplate` and the **listener container factory**; it is not just a matter of renaming the destination to `events.topic`.

There is no need to import `org.apache.activemq.ActiveMQConnectionFactory` or `org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory` in the business code. When migrating brokers through a verified plan, this code can remain unchanged; **starter, URI, listener configuration, HA features, and broker operations** still have to be adjusted.

## 6. What does Spring Boot auto-configuration do, and when does it back off?

With the corresponding starter present, Spring Boot typically:

1. Sees Spring JMS and the **provider client** libraries on the classpath.
2. Reads `spring.activemq.*` **or** `spring.artemis.*` to create a `jakarta.jms.ConnectionFactory`.
3. Integrates the `ConnectionFactory` into Spring JMS, potentially wrapping it in a `CachingConnectionFactory` if configured.
4. Creates `JmsTemplate` and the appropriate listener container factory infrastructure based on available beans/conditions.
5. Lets code use `JmsTemplate` and `@JmsListener` without manually creating raw connections/sessions per request.

This is **conditional auto-configuration**, not a guarantee that "having a starter name ensures every bean exists." Three common reasons change the outcome:

- You defined your own `ConnectionFactory` bean: auto-configuration may **back off**, leaving your bean as the source of truth.
- You have **multiple `ConnectionFactory`**/JmsTemplate beans: injection by type becomes ambiguous; `@Qualifier` and named listener container factories are needed.
- You added both Classic and Artemis providers to the classpath: provider detection conditions and auto-config ordering may differ from expectations; do not include both just to probe which endpoint works.

### Caching vs. pooling

Spring `CachingConnectionFactory` typically caches a number of session/producer/consumer resources to reduce object creation overhead. A **JMS pool** provided by a pooling library manages multiple physical connections and limits concurrency differently. Do not arbitrarily stack two layers of pooling/caching, especially when the application has many concurrent listeners or uses durable subscriptions tied to a client ID.

For starter selection, the priority is choosing **the right provider** first; only then benchmark connection pool sizing, listener concurrency, prefetch, transactions, and redelivery against your workload.

## 7. Moving Classic → Artemis: is changing the starter enough?

**No.** If the goal is replacing a Classic broker with Artemis **CORE**, change:

```text
BEFORE                                 AFTER
spring-boot-starter-activemq           spring-boot-starter-artemis
spring.activemq.*                      spring.artemis.*
Classic OpenWire URI                   Artemis CORE URI
Classic broker/transportConnector      Artemis broker/acceptor
javax.jms.* (if very old app)          jakarta.jms.* on Boot 3.x
```

You must also evaluate:

| Item | Why verification is needed |
| --- | --- |
| Queue/topic and naming | Classic and Artemis have distinct address/queue models, auto-create behavior, and mappings |
| Durable subscriptions | ClientID, subscription name, shared/unshared, and destination names must preserve semantics |
| Message properties and selectors | Standard JMS is fairly portable, but provider extensions are not guaranteed |
| Failover/reconnect URI | Classic `failover:(...)` does not translate verbatim to Artemis CORE |
| Redelivery and DLQ | Classic has Poison ACK/client policy rules that differ from Artemis broker settings |
| Transactions and persistence | Commit, retry, durability, and duplicate outcomes must be tested |
| Message body/serialization | `ObjectMessage` and trusted packages may differ; prefer text/bytes with a schema |
| Connection pools | Pooling libraries, client ID, caching, and session counts may need reconfiguration |

**Two different paths:**

- **Keep the Classic client, swap the broker to Artemis OpenWire:** may require fewer code/starter changes, but still requires enabling OpenWire on Artemis and thoroughly testing compatibility, routing, transactions, durable subscriptions, and broker HA. This is not the Artemis native CORE path.
- **Switch both broker and provider to Artemis native:** update starter/URI/properties, gain access to Artemis client features; requires behavioral acceptance testing of the app, not just compilation.

Changing the starter **does not** automatically migrate backlog/journal data or durable subscriptions from the old broker to the new broker. Data migration requires a separate plan.

## 8. Verifying starter selection: three mandatory layers

### 8.1. Dependency/classpath

Before running, inspect **your application's own dependency tree** using the build tool (these are hands-on commands, not executed during authoring):

```bash
# Maven
mvn dependency:tree

# Gradle
./gradlew dependencies --configuration runtimeClasspath
```

Expected:

- For Classic, `spring-boot-starter-activemq` and Classic's Jakarta-compatible client per the Boot BOM are present, **without pulling in the Artemis JMS client** unnecessarily.
- For Artemis, `spring-boot-starter-artemis` and the Artemis Jakarta client are present, **without pulling in the Classic OpenWire client** unnecessarily.
- Both `javax.jms.*` and `jakarta.jms.*` API families are not mixed on the Spring Boot JMS path.

To prove which dependency is **actually** used, inspect the auto-configuration condition report/startup logs and the type of `ConnectionFactory` created. Spring may wrap the provider factory in `CachingConnectionFactory`, so the wrapper bean's class name **alone** does not reveal the underlying provider.

### 8.2. Handshake and credentials

Actual checks:

1. A broker of the **right type** is running and listening on the configured URI.
2. Port and protocol match, and TLS/certificates are valid if security is enabled.
3. The account has **send** and **consume** permissions on `orders.demo`.
4. Startup completes with no `ConnectionFactory` creation, handshake, authentication, or listener errors.
5. `ApplicationRunner` sends a message; `@JmsListener` receives and logs the same `eventId`.

**TCP connect or dependency build success does not prove end-to-end JMS.** You must observe a message traversing the broker with a real client.

### 8.3. Expected outcomes by choice

| Starter | Test broker | Expected outcome |
| --- | --- | --- |
| `starter-activemq` | Classic OpenWire with valid URI | App sends/receives on `orders.demo` over JMS |
| `starter-artemis` | Artemis CORE with valid URI, `mode=native` | App sends/receives on `orders.demo` over JMS |
| `starter-artemis` | Classic supporting OpenWire only | Do **not** expect Artemis CORE handshake to succeed |
| `starter-activemq` | Artemis with CORE enabled, OpenWire disabled | Do **not** expect Classic OpenWire handshake to succeed |
| `starter-activemq` | Artemis with OpenWire enabled | May work, but semantics/compatibility must be tested |
| Either starter | Broker with AMQP 1.0 enabled only | Not compatible by default; requires an AMQP JMS provider |

## 9. Quick misconfiguration diagnostics

| Symptom | Cause to check first | Fix |
| --- | --- | --- |
| `ConnectionFactory` not created | Missing starter, custom bean present, auto-config conflict | Check BOM, dependency tree, and condition report |
| App connects to wrong host despite URL set | Using `spring.activemq.*` for Artemis or vice versa | Fix namespace to match the starter |
| `ConnectException: Connection refused` | Broker not listening, wrong hostname/port, Docker `localhost` | Check listener, DNS/network/port mapping |
| Socket opens but handshake fails | Classic OpenWire connecting to CORE-only or Artemis CORE to OpenWire-only | Pick matching provider and enable the right protocol |
| `NoSuchMethodError` / `ClassCastException` related to JMS | Manually pinned wrong provider JAR or mixed `javax.jms`/`jakarta.jms` | Let Boot BOM manage versions and exclude legacy dependencies |
| `@JmsListener` does not receive | Missing listener infrastructure, queue missing, permissions, selector, or wrong destination type | Check `@EnableJms`, listener factory, queue/topic, and broker metrics |
| Producer logs "sent" but queue shows nothing | Sent to wrong destination, auto-create, uncommitted transaction, or consumer consumed immediately | Check actual destination and message/consumer metrics |
| Switched profile but still uses old provider | Both starters remain on the runtime classpath | Separate dependencies per build/module instead of only switching YAML |
| Works locally, fails in production | Local embedded/auto-create differs from native broker, TLS/ACL differences | Always test against an external broker with production-like settings |

## 10. Hands-on lab with acceptance criteria

**Environment:** Java 17+, Spring Boot 3.x, Maven or Gradle; one test Classic broker and one test Artemis broker on explicit ports. Never share production broker data.

1. **Classic:** add only `spring-boot-starter-activemq`; set `spring.activemq.broker-url` to Classic OpenWire. Run `MessagingDemoApplication` and verify `eventId` is sent and received.
2. **Artemis:** in a separate build/module or after cleanly removing the Classic starter, add only `spring-boot-starter-artemis`; set `spring.artemis.mode=native` and the corresponding `broker-url`. Run **the same Java code** again and verify the message traverses Artemis CORE.
3. **Wrong namespace:** with the Artemis starter, deliberately set `spring.activemq.broker-url` by mistake; observe that the configured URL is not applied as intended. Restore the correct YAML.
4. **Wrong protocol:** try a Classic client against an Artemis CORE-only acceptor (and vice versa) in the lab; distinguish TCP reachability from JMS handshake.
5. **Classpath check:** verify no legacy `javax.jms` JMS client remains on the Spring Boot 3.x path; inspect the condition report when adding a custom `ConnectionFactory`.
6. **Queue vs. Topic:** keep the starter unchanged, configure domain and listener factory properly for a topic; do not conclude that changing `pub-sub-domain` on the template automatically turns every queue listener into a topic listener.
7. **No auto-create:** configure the broker to reject automatic queue creation, run the app before provisioning `orders.demo`; observe the error and create the queue per policy.
8. **Migration check:** if using Artemis OpenWire compatibility, run the same Java business code on the Classic client and evaluate actual properties/transactions/durable subscriptions; clearly document that it is **not** the Artemis native client.

**PASS criteria:** the application uses **exactly one starter** for the chosen broker/protocol, only one `ConnectionFactory` is auto-configured as intended, producer and consumer exchange a message containing `eventId`, and wrong-protocol/wrong-namespace tests are classified accurately.

### Self-check questions

1. **Both starters use `JmsTemplate`, so are they interchangeable?** — No; providers, protocols, and configurations differ.
2. **For an Artemis native CORE broker, which starter is preferred?** — `spring-boot-starter-artemis`.
3. **For a Classic OpenWire broker, which starter is preferred?** — `spring-boot-starter-activemq`.
4. **Does port `61616` prove OpenWire is being used?** — No.
5. **Does Boot 3.x use `javax.jms.*` or `jakarta.jms.*` in modern examples?** — `jakarta.jms.*`.
6. **Does only changing `spring.profiles.active` when both starters are on the classpath guarantee selecting the right provider?** — No.
7. **What is `spring.artemis.mode=native` for?** — Connecting to an external Artemis broker instead of mistakenly using embedded mode.
8. **Does switching starters automatically migrate the old broker's backlog?** — No.

## 11. Pre-production starter selection checklist

- [ ] Verified actual **broker type, version, wire protocol, and listener/port**.
- [ ] Classic OpenWire → `spring-boot-starter-activemq`; Artemis CORE → `spring-boot-starter-artemis`.
- [ ] Do not include both starters on the same classpath when only one broker/provider is needed.
- [ ] Spring Boot 3.x uses `jakarta.jms.*`; no legacy `javax.jms.*` libraries mixed in.
- [ ] Provider versions managed by the Spring Boot BOM and verified via dependency tree.
- [ ] Correct namespace used: `spring.activemq.*` or `spring.artemis.*`.
- [ ] For external Artemis brokers, `spring.artemis.mode=native` is explicitly configured.
- [ ] End-to-end `JmsTemplate`/`@JmsListener` verified against a real broker.
- [ ] Queue/topic provisioning, authentication, TLS, and access permissions evaluated.
- [ ] Provider-dependent features tested when migrating Classic ↔ Artemis.
- [ ] Do not confuse choosing a starter with running an embedded broker, enabling HA, or migrating data.

## References

- [Spring Boot — Messaging: JMS](https://docs.spring.io/spring-boot/reference/messaging/jms.html): ActiveMQ Classic/Artemis starters, configuration, and auto-configuration.
- [Spring Boot — Common Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/index.html): `spring.activemq.*`, `spring.artemis.*`, and `spring.jms.*` by Boot version.
- [Spring Framework — JMS Integration](https://docs.spring.io/spring-framework/reference/integration/jms.html): `JmsTemplate`, listener containers, and JMS configuration.
- [Apache ActiveMQ Classic — JMS Client](https://activemq.apache.org/components/classic/documentation/jms-client): Java client and OpenWire.
- [Apache ActiveMQ Artemis — Using JMS](https://artemis.apache.org/components/artemis/documentation/latest/using-jms.html): Artemis JMS provider, CORE, and Jakarta JMS.

# External Broker Connection Mode and Conditions for Using an Embedded Broker

> **Chapter:** Spring Boot  
> **Scope:** Java applications using Spring Boot 3.x, **Jakarta Messaging (`jakarta.jms`)**, and Apache ActiveMQ Artemis. Includes a brief comparison with ActiveMQ Classic to avoid configuration mix-ups.  
> **Objective:** Choose correctly between an **external broker running outside the application** (`spring.artemis.mode=native`) and **Artemis embedded in the same JVM** (`spring.artemis.mode=embedded`); identify dependencies, lifecycles, connection factories, persistence, security, and which types of tests are permitted to use embedded mode.

## 1. Two modes share the same `JmsTemplate`, yet their architectures differ sharply

A Spring Boot application can write the exact same JMS send/receive logic:

```java
@Service
public class OrderPublisher {
    private final JmsTemplate jmsTemplate;

    public OrderPublisher(JmsTemplate jmsTemplate) {
        this.jmsTemplate = jmsTemplate;
    }

    public void publish(String orderId) {
        jmsTemplate.convertAndSend("orders.tasks", orderId);
    }
}

@Component
public class OrderListener {
    @JmsListener(destination = "orders.tasks")
    public void handle(String orderId) {
        System.out.println("Handling order " + orderId);
    }
}
```

Yet the underlying broker can be deployed in two ways:

```mermaid
flowchart TB
    subgraph N["Native mode: broker outside application JVM"]
      A1["Spring Boot App A\nJmsTemplate / @JmsListener"] --> C1["Artemis JMS client"]
      A2["Spring Boot App B\nJmsTemplate / @JmsListener"] --> C2["Artemis JMS client"]
      C1 -->|TCP/TLS| BR["Dedicated Artemis broker\njournal, paging, security, HA"]
      C2 -->|TCP/TLS| BR
    end
    subgraph E["Embedded mode: broker in the same JVM"]
      APP["Spring Boot App\nJMS components"] --> VM["in-VM connection"]
      VM --> EMB["Embedded Artemis server\nsame process/lifecycle"]
    end
```

**Core differences:**

- **Native/external:** the application is strictly a JMS client connecting to an Artemis broker operated by another process/container/cluster.
- **Embedded:** the application also runs an Artemis **server inside its own JVM**; when the application stops, the embedded broker stops too.
- **Same JMS API:** `JmsTemplate`, `@JmsListener`, and `ConnectionFactory` can stay the same, yet **you cannot assume durability, networking, TLS, HA, and queue sharing are equivalent**.

In Spring Boot, the word `native` in `spring.artemis.mode` means **connecting to a native/external broker outside the application per Boot configuration**—it does not mean JVM native image, GraalVM, or "automatically starting an OS-level broker."

## 2. Decision table: when to pick which mode?

| Question | `native` — external broker | `embedded` — embedded broker |
| --- | --- | --- |
| Where does the broker run? | Another process/VM/container/service | **Same JVM** as Spring Boot |
| Multiple independent services sharing a queue? | **Suitable**: multiple clients point to one broker | **Not by default**; each app usually gets its own broker |
| Does the broker survive app restarts? | Can continue running independently | Embedded server stops with the app; durability depends on config and disk |
| Network security, TLS, firewalls? | Verifies the real connection path | In-VM path does not represent TCP/TLS; only tested if you manually configure such a transport |
| Real cluster/HA/failover? | Can be tested on real broker topology | Do not use a standalone embedded broker to claim HA behavior |
| Fast JMS logic integration tests? | Possible, though heavier when spinning up an external broker | **Suitable** for single-process, narrow-scope tests |
| Testing paging/journal/disk recovery? | **Prefer a dedicated broker** with production-like volumes and settings | Only suitable for controlled experiments; default embedded is often non-persistent |
| Multi-replica production operation? | **Prefer** a dedicated broker service | Usually **unsuitable**; tends to spawn independent brokers per replica |

**Short selection rule:** Use **native** whenever the application must talk to a shared broker or you want to test real operational characteristics. Use **embedded** for test/dev when you only need to prove JMS logic within a single process and accept the simulation's limits.

## 3. How does Spring Boot auto-configure Artemis?

With Spring Boot 3.x, the Artemis starter brings the libraries needed for Boot to auto-create a **JMS `ConnectionFactory`** and integrate Spring JMS. Key pieces:

```text
application-{profile}.yml
        |
        v
Spring Boot Artemis auto-configuration
        |
        +--> Artemis JMS ConnectionFactory (Jakarta JMS)
        |        |
        |        +--> native: broker URL / credentials
        |        |
        |        +--> embedded: in-JVM server if server libraries exist
        |
        +--> Spring JMS infrastructure
                 |
                 +--> JmsTemplate
                 +--> @JmsListener container
```

Several commonly misunderstood conditions:

1. **Client dependency is not server dependency.** Having `spring-boot-starter-artemis` does not mean you intentionally embedded a production broker.
2. `embedded` mode requires a compatible **Artemis server implementation** on the runtime/test classpath. Flipping one property does not conjure up missing server classes.
3. Spring Boot can **detect the mode from classpath/configuration** depending on version. For deployed environments, **set the mode explicitly** so a newly added dependency never accidentally alters how the broker is initialized.
4. Boot auto-configures the connection factory when auto-configuration conditions hold; if the app declares its own `ConnectionFactory` bean, the outcome depends on Boot's back-off conditions and the actual bean. Verify rather than assuming `spring.artemis.*` properties are still honored.
5. Connection pool, session cache, and listener container settings are **separate concerns** and do not decide whether the broker lives inside or outside the JVM.

### 3.1. Basic dependency for a Spring Boot client

Assume the project already has a compatible Spring Boot parent/BOM:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-artemis</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

Let the Boot BOM manage Spring JMS, Artemis client, and Jakarta API versions together. **Do not** add ActiveMQ Classic's `activemq-client` thinking it is the Artemis embedded server. The Classic and Artemis lines have different artifacts, protocols, and properties.

In this article's examples, code uses **`jakarta.jms`** because Spring Boot 3.x is based on Jakarta EE 9+; do not mix `javax.jms` from Classic 5.x clients into Spring Boot 3.x.

### 3.2. Set mode explicitly instead of relying entirely on auto-detection

Two minimal configurations:

```yaml
# External / native
spring:
  artemis:
    mode: native
    broker-url: tcp://localhost:61616
```

```yaml
# Embedded / in-JVM — only when compatible Artemis server dependency is present
spring:
  artemis:
    mode: embedded
    embedded:
      persistent: false
      queues: lab.orders
```

**Do not combine both configurations into the same profile and expect every property to take effect identically.** `broker-url` addresses an external broker; embedded has its own lifecycle and parameters.

In Spring Boot versions supporting Artemis, keys like `spring.artemis.mode`, `spring.artemis.broker-url`, and `spring.artemis.embedded.*` configure the mode. However, exact property sets and embedded libraries can vary by release: always cross-check the **configuration metadata/reference of your exact Spring Boot version** and BOM-managed Artemis version.

## 4. `native` mode: the application as a client of an external broker

### 4.1. `application-production.yml` configuration

```yaml
spring:
  artemis:
    mode: native
    broker-url: ${ARTEMIS_BROKER_URL:tcp://localhost:61616}
    user: ${ARTEMIS_USER}
    password: ${ARTEMIS_PASSWORD}
```

Practical example for a container environment:

```text
ARTEMIS_BROKER_URL=tcp://artemis-broker:61616
ARTEMIS_USER=orders-consumer
ARTEMIS_PASSWORD=<secret injected at runtime>
SPRING_PROFILES_ACTIVE=production
```

The hostname `artemis-broker` is a **network service DNS name**, not an Artemis built-in default. In Kubernetes/Docker, `localhost` inside the **app container** points to the app container itself, usually **not** the broker container; this is a frequent deployment mistake.

**Security note:** Never put static passwords into `application-production.yml` in Git. Pull them from a secret manager/environment variables or the platform's secret injection mechanism. For TLS brokers, configure the transport URL and truststore/keystore per the Artemis client, verifying hostname verification and broker permissions—switching `mode` to native **does not enable TLS automatically**.

### 4.2. Where can the broker live?

```text
Spring Boot App (container A)
      |
      | TCP/TLS 61616
      v
Artemis Broker (container B / VM / broker service)
      |
      +-- address: orders.tasks
      +-- anycast queue: orders.tasks
      +-- journal / bindings / paging / DLQ / security
```

For a work queue, you can pre-provision it in the **external broker's** `broker.xml`:

```xml
<!-- Fragment placed inside <addresses> of the Artemis broker -->
<address name="orders.tasks">
    <anycast>
        <queue name="orders.tasks" durable="true"/>
    </anycast>
</address>
```

This XML snippet is managed by the broker operator; **do not** put it inside Spring Boot's `application.yml`. `@JmsListener(destination="orders.tasks")` only declares which destination the consumer reads; the actual queue may have to exist beforehand depending on auto-create policies and permissions.

### 4.3. Decoupling application lifecycle from the broker

In native mode:

- Starting/stopping the Spring Boot app **should not** start/stop the broker service.
- The broker can serve multiple producers and competing consumers from independent services.
- Broker persistence/HA are deployed and monitored separately; the app must be ready to handle reconnects, redeliveries, and idempotency.
- When the network or broker fails, `JmsTemplate`/listeners may throw exceptions, retry connections, or fail initialization depending on timing. **Setting `mode=native` does not guarantee the app fails fast at startup**: the connection factory may only connect when a send/receive runs or listener containers start.

Consequently, readiness should rely on a **broker connection/functional check matching your SLA**, not just default `HTTP /actuator/health` or JVM state. When a readiness gate is needed, verify the JMS health indicator and active listener state for your Spring Boot version; a successful TCP ping does not prove `send`/`consume` permissions or the right destination.

### 4.4. External broker shared across multiple replicas

Suppose three replicas of the service run:

```text
orders-consumer-1 ──┐
orders-consumer-2 ──┼──> Artemis broker ──> orders.tasks
orders-consumer-3 ──┘
```

If all three replicas use the same ANYCAST queue, the broker distributes messages across consumers using the **competing consumers** pattern. You must manage concurrency, prefetch/window, transactions, and idempotency; replicas do not necessarily finish processing in global send order.

This is the main reason **never to replace an external broker with embedded brokers on each replica**: three independent embedded brokers create three **separate** `orders.tasks` queues rather than merging into a shared queue.

## 5. `embedded` mode: broker starting inside the same JVM

### 5.1. Server library is mandatory

To initialize an embedded server, the classpath requires **Artemis server artifacts** compatible with the client and Spring Boot version. For Spring Boot 3.x (Jakarta), a common test-scope dependency looks like:

```xml
<!-- Example when Spring Boot BOM manages Artemis 2.x
     under Maven groupId org.apache.activemq -->
<dependency>
    <groupId>org.apache.activemq</groupId>
    <artifactId>artemis-jakarta-server</artifactId>
    <scope>test</scope>
</dependency>
```

**Version warning:** The Artemis Maven groupId changed starting with **Artemis 2.50.0** to `org.apache.artemis`. If your project's BOM/client version uses that branch, select the **matching groupId and dependency management** for the server artifact; do not mechanically copy `org.apache.activemq`. Mixing an older-group server artifact with an incompatible newer client can cause classpath errors or server startup failure.

Example artifact under the newer group, **use only if your BOM/version actually supports it**:

```xml
<dependency>
    <groupId>org.apache.artemis</groupId>
    <artifactId>artemis-jakarta-server</artifactId>
    <scope>test</scope>
</dependency>
```

The two fragments above are **alternatives**; never declare both. In a real build, verify the exact coordinates against the **dependency tree of your chosen Spring Boot/Artemis release**. Some older combinations use different server artifacts; embedded mode will not activate by artifact name alone if server classes are missing.

### 5.2. Configuration dedicated to the test profile

```yaml
# src/test/resources/application-test.yml
spring:
  artemis:
    mode: embedded
    embedded:
      persistent: false
      queues: lab.test.orders
```

Conditions for this profile:

- The server library sits on the **test classpath**, not accidentally packaged into production runtime.
- The embedded broker starts when the Spring test application context initializes and shuts down with the context.
- `persistent: false` simplifies testing **JMS logic**, rather than testing whether data survives broker restarts.
- `queues` here creates queues **on the embedded broker**, not any external queue.
- If the app has a real listener on a business queue, use a **different test queue name** so competing consumers do not make tests non-deterministic.

**Important:** Some Boot versions also offer settings like `spring.artemis.embedded.enabled`, `server-id`, `data-directory`, and `topics`. Do not copy every property you see online; verify what actually exists on your active release and ensure server dependencies are present.

### 5.3. Embedded in-VM connection differs from TCP/TLS

In typical embedded mode, clients inside the same JVM can use the **in-VM transport**, bypassing the production network stack:

```text
Test / app JVM
    |
    +-- Spring JMS client
            |
            +-- in-VM connector / server ID
                    |
                    +-- Embedded Artemis server
```

An embedded send/receive test can PASS while production still FAILS due to:

- Wrong DNS, firewall, broker listener port, or TLS trust chain.
- Incorrect send–receive credentials or roles.
- Real broker missing the address/queue or having a routing mismatch.
- External protocol/acceptor not supporting the client type.
- Failover/HA/network timeouts and connection drops.
- Journal, paging, DLQ/expiry, and security settings differing from the lab.

You can customize an embedded server to enable network acceptors in certain cases, but then you are **configuring a full broker inside your app** rather than a minimal embedded test. It remains bound to the process lifecycle and does not represent a production cluster.

### 5.4. When can embedded be persistent?

Embedded is not strictly "in-memory and lossy" at the product level. Embedded Artemis can use persistence if server/data directory settings are properly configured and volumes are retained. However:

- With `persistent: false` as in the example, do **not** expect messages to survive a JVM stop.
- If enabling persistence, verify **consistent data directory**, compatible versions, store locking, and filesystem permissions.
- An auto-scaled application with multiple replicas each having its own local volume will not share one durable queue.
- Real persistence/upgrade/crash tests should run against a **separate broker process/container** to accurately simulate independent failure of broker and app.

**Making embedded persistent does not turn the application into an HA broker service.**

## 6. Splitting configuration by profile to avoid accidental embedded brokers in production

A controllable organization:

```text
src/
  main/
    resources/
      application.yml
      application-production.yml
  test/
    resources/
      application-test.yml
```

`application.yml` keeps only shared JMS settings rather than mixing native and embedded in one file:

```yaml
# src/main/resources/application.yml
spring:
  jms:
    listener:
      auto-startup: true
```

`application-production.yml` uses only native:

```yaml
spring:
  artemis:
    mode: native
    broker-url: ${ARTEMIS_BROKER_URL}
    user: ${ARTEMIS_USER}
    password: ${ARTEMIS_PASSWORD}
```

`application-test.yml` uses only embedded and sets no external broker URL:

```yaml
spring:
  artemis:
    mode: embedded
    embedded:
      persistent: false
      queues: lab.test.orders
```

**Setting production mode explicitly** also catches misconfigurations if an Artemis server dependency ends up on the classpath. Before deploying, log **active profiles, the `ConnectionFactory` bean type, URL/transport (redacting credentials), and broker connection test results**, instead of just logging "JMS initialized."

### 6.1. Container configuration via environment variables

When avoiding placeholders in YAML, Spring Boot relaxed binding lets you configure via environment variables:

```text
SPRING_ARTEMIS_MODE=native
SPRING_ARTEMIS_BROKER_URL=tcp://artemis-broker:61616
SPRING_ARTEMIS_USER=orders-app
SPRING_ARTEMIS_PASSWORD=<injected secret>
```

`SPRING_ARTEMIS_BROKER_URL` should be a hostname/port **reachable by the app container**. Do not use the Artemis Console HTTP URL as the JMS Core endpoint.

### 6.2. Precedence and the risk of test profiles being overridden

Spring Boot merges multiple property sources, where environment variables, command-line arguments, and profile-specific files can have varying priority. For instance, tests might set `mode=embedded` while CI defines `SPRING_ARTEMIS_MODE=native`, causing tests to hit a real broker by mistake.

Mitigations:

- Tests should **assert the expected mode** rather than trusting `@ActiveProfiles` names alone.
- CI production secrets must never be injected into embedded unit/integration test jobs.
- Native tests should use a dedicated broker and set connection properties explicitly.
- Never share production queues or accounts between tests and live deployments.

## 7. Example Spring Boot app that switches modes without code changes

### 7.1. Application and listener

```java
package example.messaging;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.jms.annotation.EnableJms;

@SpringBootApplication
@EnableJms
public class MessagingApplication {
    public static void main(String[] args) {
        SpringApplication.run(MessagingApplication.class, args);
    }
}
```

```java
package example.messaging;

import org.springframework.jms.core.JmsTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderPublisher {
    private final JmsTemplate jmsTemplate;

    public OrderPublisher(JmsTemplate jmsTemplate) {
        this.jmsTemplate = jmsTemplate;
    }

    public void publish(String orderId) {
        jmsTemplate.convertAndSend("orders.tasks", orderId);
    }
}
```

```java
package example.messaging;

import org.springframework.jms.annotation.JmsListener;
import org.springframework.stereotype.Component;

@Component
public class OrderListener {
    @JmsListener(destination = "orders.tasks")
    public void handle(String orderId) {
        // Demo: production must store an idempotency key before side effects.
        System.out.println("Order received: " + orderId);
    }
}
```

Spring JMS handles converting `String` to a JMS `TextMessage` via the default message converter, provided default configuration applies. This business code **does not hard-code the broker URL**, never calls `new ActiveMQConnectionFactory`, and does not require manual `Connection.start/stop` calls.

**Operational concern to solve separately in real deployments:** `@JmsListener` alone does not tell you which transaction or ACK mode is active. For handlers with side effects, configure listener container transactions/ACK and idempotency appropriately. This is required **in both native and embedded**; a basic send/receive test does not prove crash safety.

### 7.2. An HTTP or CLI trigger endpoint

You can add a simple test endpoint:

```java
package example.messaging;

import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class OrderTestController {
    private final OrderPublisher publisher;

    public OrderTestController(OrderPublisher publisher) {
        this.publisher = publisher;
    }

    @PostMapping("/lab/orders/{orderId}")
    public void send(@PathVariable String orderId) {
        publisher.publish(orderId);
    }
}
```

If you actually use `@RestController`, the project needs `spring-boot-starter-web`. This endpoint is strictly for **lab use**; never deploy it without authentication/authorization to production because any caller could trigger messages.

The same application artifact can run:

- `production` profile → JMS client to external broker.
- `test` profile → embedded server in JVM, **if** runtime/test dependencies include Artemis server classes.

**Note:** The example service classes use queue `orders.tasks`, whereas the section 6 embedded profile creates `lab.test.orders` to isolate tests, so business listeners do not pick up test queue messages automatically. When testing the app end-to-end, provision `orders.tasks` in the embedded test or externalize destination names via consistent properties so tests do not hang sending and listening on different queues.

## 8. Embedded integration tests: testing exactly what they can test

The test below verifies only that with a Spring Boot context and embedded Artemis, `JmsTemplate` sends a `String` and `@JmsListener` receives it. It **does not** verify DNS, TLS, external authorization, or failover.

### 8.1. Test configuration

```yaml
# src/test/resources/application-test.yml
spring:
  artemis:
    mode: embedded
    embedded:
      persistent: false
      queues: lab.test.orders
```

The test server dependency is **test scope** using the exact groupId managed by the BOM (see section 5.1). The main app has `@EnableJms` and `spring-boot-starter-artemis`.

### 8.2. Test class

```java
package example.messaging;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.jms.annotation.JmsListener;
import org.springframework.jms.core.JmsTemplate;
import org.springframework.test.context.ActiveProfiles;

import java.util.concurrent.BlockingQueue;
import java.util.concurrent.LinkedBlockingQueue;
import java.util.concurrent.TimeUnit;

import static org.junit.jupiter.api.Assertions.assertEquals;

@SpringBootTest
@ActiveProfiles("test")
@Import(EmbeddedMessagingIT.ProbeConfiguration.class)
class EmbeddedMessagingIT {

    @Autowired JmsTemplate jmsTemplate;
    @Autowired ProbeListener probeListener;

    @Test
    void stringIsDeliveredToListener() throws Exception {
        jmsTemplate.convertAndSend("lab.test.orders", "event-1001");

        String received = probeListener.events.poll(
                5, TimeUnit.SECONDS);

        assertEquals("event-1001", received);
    }

    @TestConfiguration
    static class ProbeConfiguration {
        @Bean
        ProbeListener probeListener() {
            return new ProbeListener();
        }
    }

    static class ProbeListener {
        final BlockingQueue<String> events =
                new LinkedBlockingQueue<>();

        @JmsListener(destination = "lab.test.orders")
        public void onEvent(String body) {
            events.offer(body);
        }
    }
}
```

**What to verify after running the test:**

- The embedded server started, with no connection attempt to an external broker on `localhost:61616`.
- `@JmsListener` is registered and active.
- Sending `event-1001` via `JmsTemplate` delivers the exact string within 5 seconds.
- The CI environment has the server implementation on the test classpath and no external property overrides it to native.

**What this test does not prove:** message survival across broker restarts, atomic JMS/DB transactions, TLS security, cluster HA, exactly-once semantics, or production performance/paging. Seeing `@SpringBootTest` PASS and concluding "the external broker definitely works" confuses test layers.

**How to isolate tests:** use dedicated test queues, separate contexts when needed, and avoid sharing the same queue with other `@JmsListener` components. If tests must run in parallel against a shared embedded instance, assign unique destination/run IDs or disable parallel execution to avoid contention.

## 9. External broker integration tests: when are they mandatory?

Never rely on embedded tests to sign off on the following requirements:

| Requirement to verify | Why minimal embedded is insufficient | Appropriate test |
|---|---|---|
| **Network/DNS/firewall** | In-VM does not traverse real TCP paths | Standalone broker/container connected over TCP |
| **TLS/truststore/mTLS** | Does not perform production handshakes | External broker with TLS acceptor and matching certs |
| **Broker authentication/ACL** | Embedded tests often lack production roles | Test user/roles, verifying allowed and denied send/consume |
| **Broker restart while app runs** | Embedded dies with the process | Restart independent broker process/container while client stays up |
| **Failover/HA/cluster** | Lacks real multi-broker topology | Multiple brokers with version-matched HA/failover configuration |
| **Persistent journal/paging/recovery** | Embedded tests typically use `persistent=false` without production disk layout | External broker with persistent volume and fault injection |
| **AMQP/OpenWire/STOMP/MQTT** | In-VM JMS does not test other network protocol acceptors | Real client over the corresponding acceptor |
| **Multiple services sharing a queue** | Separate embedded servers do not share state | Multiple apps connected to one shared broker |

### 9.1. Example test with a broker container

You can use Testcontainers or a CI-provisioned broker. Spring context configuration principle:

```java
// Pseudocode illustrating external test broker connection:
// 1. Start an isolated Artemis broker test container.
// 2. Obtain host and mapped TCP 61616 port.
// 3. Set spring.artemis.mode=native.
// 4. Set spring.artemis.broker-url=tcp://<host>:<mappedPort>.
// 5. Set test credentials if the broker requires them.
// 6. Run Spring Boot context/producer/consumer over the network.
// 7. Restart container and verify reconnect/ACK per scenario.
```

This is **test-plan pseudocode**, not directly compilable Java source. Testcontainers releases may offer a dedicated Artemis module; pick a container image, API, and startup wait strategy compatible with your version. Always use the **mapped port** rather than hard-coding `localhost:61616` when the broker runs in a container on another host.

A strong contract test can:

1. Provision ANYCAST queue `lab.external.orders` on the test broker.
2. Start Spring Boot with the native profile and test credentials.
3. Send a message with `eventId`, receiving it via `@JmsListener` or an independent consumer.
4. Stop the broker **between** the chosen ACK/commit steps.
5. Restart the broker and verify reconnect/redelivery policies, idempotency, and broker state.
6. Test **wrong password, missing permissions, and invalid TLS**: tests must fail as expected rather than falling back to embedded.

## 10. Comparing embedded Artemis with ActiveMQ Classic "embedded"

ActiveMQ Classic and Artemis **do not share Spring Boot properties**:

| Component | Artemis | ActiveMQ Classic |
| --- | --- | --- |
| Typical starter | `spring-boot-starter-artemis` | `spring-boot-starter-activemq` |
| Config namespace | `spring.artemis.*` | `spring.activemq.*` |
| Client ConnectionFactory | Artemis JMS client (typically Core protocol) | Classic JMS client (typically OpenWire) |
| Embedded mechanism | Artemis embedded server + in-VM transport | Classic embedded/in-VM broker per starter/version |
| Storage | Artemis journal/paging | Classic KahaDB/JDBC per config |
| Java namespace in Boot 3.x | `jakarta.jms` | Must choose Jakarta-compatible Classic client |

**Do not copy Classic's `spring.activemq.in-memory=true`/`spring.activemq.broker-url` into Artemis.** Likewise, do not give `spring.artemis.mode=embedded` to Classic expecting it to launch a Classic broker.

If migrating Classic → Artemis, separate three decisions:

1. **Which broker product:** Classic or Artemis?
2. **Where the broker runs:** external or embedded?
3. **Which client/protocol/API:** `javax.jms` or `jakarta.jms`, OpenWire/Core/AMQP?

Switching JMS libraries or changing modes does not migrate queues or data stores. In particular, Artemis cannot directly mount or read a Classic KahaDB directory as its store.

## 11. Scenarios where configuration looks right yet runs wrong

### 11.1. Adding the server dependency to production runtime

A project initially has only the client, then adds the Artemis server dependency in `compile/runtime` scope for tests. If relying solely on auto-detection, Boot may select embedded mode from the classpath/config. Mitigations:

- Test server dependency → **`test` scope**.
- Production → always set `spring.artemis.mode=native` and an explicit broker URL.
- Startup logging → inspect active mode and endpoint; never log passwords.

### 11.2. Misusing `localhost` in Docker/Kubernetes

`tcp://localhost:61616` inside an app container will not magically reach the broker container. Use the service/container DNS name over an allowed network. The external broker must also bind its acceptor to the right interface, port, and TLS/security settings.

### 11.3. Running two embedded apps expecting them to share a queue

Each embedded app usually gets its own JVM-local Artemis server:

```text
App A: embedded broker A -> queue orders.tasks (A only)
App B: embedded broker B -> queue orders.tasks (B only)
```

Using the same queue name **does not share data**. For competing consumers across two apps, use a shared broker in native mode.

### 11.4. Tests PASS yet production message sends fail

Possible causes:

- Embedded tests had authentication disabled while production enforces send/consume permissions.
- Embedded auto-created the queue while production disables auto-create.
- Tests bypassed networking/TLS.
- Production has different selectors, transactions, concurrency, or redelivery policies.
- Test listener received over in-VM while production acceptor enables only AMQP or OpenWire, rejecting the native Core client.
- Production container image/volume differs, and the broker restarts mid-send.

Resolution: add **external broker integration tests** covering the missing axes. Do not alter business code to mask configuration bugs caused by the broker environment.

### 11.5. Creating a custom `ConnectionFactory` while expecting Boot properties to always win

If a project defines:

```java
@Bean
jakarta.jms.ConnectionFactory myFactory() {
    // Custom connection configuration; may ignore spring.artemis.mode
    ...
}
```

Boot may back off from creating its own `ConnectionFactory` bean due to auto-configuration conditions. Inspect the actual bean and establish **a single owner for the connection factory**, rather than letting auto-config and a manual factory compete.

The snippet above is **deliberately incomplete**, illustrating only why misconfiguration occurs, not code to copy. In ordinary applications, prefer Boot auto-config unless specific provider/SSL/failover requirements dictate otherwise.

## 12. Code review and operations checklist

- [ ] Confirmed broker is **Artemis**, not mixed with Classic starter/properties.
- [ ] For Spring Boot 3.x, JMS libraries/DTOs use **`jakarta.jms`**, without mixing `javax.jms`.
- [ ] Production specifies `spring.artemis.mode=native` and `broker-url` from environment configuration.
- [ ] Secrets come from an appropriate secret provider, never committed to the repository.
- [ ] Verified DNS, TCP/TLS, authentication/authorization, acceptor, and destination on the external broker.
- [ ] App does not accidentally start an embedded broker simply due to a new server dependency.
- [ ] Server artifact for embedded tests is in **test scope** and matches the BOM/Artemis version.
- [ ] Embedded tests use dedicated profiles/destinations and `persistent=false` when testing JMS logic only.
- [ ] Never use embedded mode to validate HA, cross-service shared queues, network/TLS, or production persistent storage.
- [ ] External broker integration tests exist for critical operational requirements.
- [ ] Probes/metrics cover listener connections, reconnects, and error rates; readiness does not rely on HTTP endpoints alone.
- [ ] Multiple replicas point to **one shared broker service/topology** by design.
- [ ] Consumers enforce idempotency and appropriate ACK/transactions; connection mode alone does not guarantee exactly-once.
- [ ] If using persistent embedded broker, data paths are consistent, restarts are tested, and it is never mistaken for HA.
- [ ] Correct Maven groupId/server artifact chosen per Spring Boot BOM and Artemis version, especially around the Artemis 2.50.0 milestone.

## 13. Self-verification exercises

### Exercise A — Prove embedded requires no external broker

1. Run a Spring Boot test with `@ActiveProfiles("test")`, embedded mode, and the test server dependency.
2. Ensure no broker is listening on `localhost:61616`.
3. Send `event-1001` to `lab.test.orders` and verify the listener receives it.
4. Close the Spring test context: the embedded broker shuts down as well.
5. Explicitly record the conclusion: **in-process JMS path works**, not broker network verification.

### Exercise B — Prove native depends on an external broker

1. Start a separate Artemis broker and provision `lab.external.orders`.
2. Run Spring Boot with `mode=native` and the real broker URL.
3. Verify the consumer receives messages while the broker is up.
4. Stop the broker and attempt to send a message: observe errors/retries/reconnects per configuration, **without falling back to embedded**.
5. Restart the broker and verify the app reconnects per client/container behavior and message state remains accurate.

### Exercise C — Prove two embedded servers do not share data automatically

1. Start two separate Spring Boot processes, each with its own embedded server.
2. Use the same queue name `lab.same.name`.
3. Send a message from process A.
4. Observe that process B **does not receive** A's message unless a separate network bridge/cluster is configured between the servers.
5. Switch both A and B to native pointing at one shared broker; verify shared-queue behavior.

### Acceptance matrix

| ID | Mode | Test | Expected result |
| --- | --- | --- | --- |
| M1 | Embedded | Spring `JmsTemplate` → `@JmsListener` in same JVM | PASS when server classes are present |
| M2 | Native | App → external Artemis over TCP | PASS when URL/network/credentials are valid |
| M3 | Native | External broker stopped | Controlled fail/retry, **never auto-starts embedded** |
| M4 | Native | Wrong credentials/ACL | Rejected; safe error logged |
| M5 | Native | Invalid TLS chain | TLS handshake failure, no silent downgrade to plaintext |
| M6 | Embedded | Two independent Spring processes | Do not share queues by default |
| M7 | Native | Two Spring processes on same broker | Can compete as consumers on the same ANYCAST queue |
| M8 | Embedded nonpersistent | Full JVM restart | Do not rely on message retention |
| M9 | Native persistent | Standalone broker restart | Verify committed/ACKed messages properly |
| M10 | Both | Switch profile when server artifact is missing | Startup reports missing condition rather than silently changing semantics |

## 14. Self-check questions

1. Does `spring.artemis.mode=native` mean the broker runs in the same JVM over a native transport?
2. Is adding `spring-boot-starter-artemis` alone sufficient to run an embedded broker in every Spring Boot version?
3. Why is `mode=embedded` with `persistent=false` insufficient to test JMS message survival across restarts?
4. What fails when an app container targets `tcp://localhost:61616` while the broker runs in another container?
5. Do two replicas each running an embedded broker with the same queue name act as competing consumers on one shared queue?
6. Must `JmsTemplate` and `@JmsListener` be completely rewritten when switching modes?
7. Which requirements mandate an external broker: TLS, HA/failover, production paging, or testing `String` to `TextMessage` conversion?
8. Why does a passing embedded test not prove the producer has permission to send on the production broker?
9. Why set production mode explicitly even when Boot supports auto-detection?
10. What is the difference between `spring.artemis.*` and `spring.activemq.*`?

**Hints:** (1) no, native connects to an external broker; (2) no, server implementation and config are also needed; (3) test broker is nonpersistent; (4) `localhost` hits the wrong network namespace; (5) no; (6) typically no, if using Spring JMS APIs; (7) TLS/HA/paging operations require an external broker, basic conversion can use embedded; (8) ACLs differ; (9) prevents classpath/profile changes from accidentally switching modes; (10) two distinct products/auto-configuration sets.

## 15. Reference documentation

- [Spring Boot Reference — JMS Messaging](https://docs.spring.io/spring-boot/reference/messaging/jms.html): Artemis auto-configuration, `spring.artemis.mode`, embedded, and native connections.
- [Spring Boot Reference — Profiles](https://docs.spring.io/spring-boot/reference/features/profiles.html): profile-specific YAML and runtime configuration selection.
- [Spring Framework — JMS Annotated Endpoints](https://docs.spring.io/spring-framework/reference/integration/jms/annotated.html): `@EnableJms`, `@JmsListener`, and listener containers.
- [Spring Boot — JMS Artemis Properties](https://docs.spring.io/spring-boot/appendix/application-properties/index.html): look up exact `spring.artemis.*` and `spring.jms.*` properties for your version.
- [Apache ActiveMQ Artemis — Embedding](https://artemis.apache.org/components/artemis/documentation/latest/embedding-activemq.html): embedded server model and JVM lifecycle.
- [Apache ActiveMQ Artemis — Using JMS](https://artemis.apache.org/components/artemis/documentation/latest/using-jms.html): creating JMS client/connection factories and brokers.
- [Apache ActiveMQ Artemis — Configuring Transports](https://artemis.apache.org/components/artemis/documentation/latest/configuring-transports.html): TCP, in-VM, SSL/TLS, and acceptors/connectors.

> **Conclusion:** **Native** connects Spring Boot to a **standalone Artemis broker**, suitable for sharing queues across services and testing real networking, security, durability, and HA. **Embedded** launches a broker inside the **same JVM**, useful for fast JMS unit/integration tests, yet cannot stand in for a distributed system. Pick mode **explicitly per profile**, keep embedded server dependencies in test scope, write environment-agnostic `JmsTemplate`/`@JmsListener` code, and reserve network, failover, paging, security, and persistent-restart verification for an **external broker**.

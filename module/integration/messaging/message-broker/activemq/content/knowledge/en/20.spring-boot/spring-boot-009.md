# Verifying Effective Configuration and Connectivity Before Running Business Flows

> **Chapter:** Spring Boot  
> **Focus:** Verifying the **effective configuration actually used by Spring Boot**, auto-configured JMS beans, broker/queue/permission readiness, and gating business flows until startup prerequisites are confirmed. The primary example uses **Spring Boot 3.x + Jakarta Messaging + ActiveMQ Artemis**; a dedicated section highlights changes needed for **ActiveMQ Classic**.

## 1. A "STARTED" application can still send and receive in the wrong place

Suppose Order Worker runs in two environments:

- **Local:** Artemis at `tcp://127.0.0.1:61616`, queue `lab.boot.orders`.
- **Staging:** dedicated broker, with different credentials and address/queue policies from local.

A developer updates `application.yml` to target staging, yet the container still carries an old `SPRING_ARTEMIS_BROKER_URL` environment variable from a previous deployment. Spring Boot starts cleanly and HTTP endpoints even return 200, while the JMS listener connects to the **wrong broker**. Another case: right broker, wrong queue name—and Artemis has **auto-create-queues** enabled, so the consumer silently creates an empty queue; no exception warns that the business flow is reading the wrong destination.

Both failures share one root cause: checking only config files or startup logs, **without verifying the effective runtime configuration and broker topology** before allowing producers/consumers to run.

```mermaid
flowchart TD
    A["Config sources<br/>YAML, profile, env, CLI, secret"] --> B["Spring Environment<br/>effective values"]
    B --> C["JMS auto-configuration<br/>ConnectionFactory + listener factory"]
    C --> D["Broker handshake<br/>endpoint + credentials + protocol"]
    D --> E["Destination + ACL + routing<br/>verified on broker"]
    E --> F{"Preflight PASS?"}
    F -->|"Yes"| G["Allow JMS listeners / publishers to run"]
    F -->|"No"| H["Fail startup or mark readiness DOWN<br/>DO NOT process business flow"]
```

In this article, **preflight** is a structured check running **before business JMS flows begin**. It must be strong enough to catch wrong environments, wrong beans/providers, and missing queues—without **accidentally ACKing business messages**, creating unintended queues, or emitting real business events just for testing.

### 1.1. Verification levels must be kept separate

| Level | What to verify | Example evidence | What is **not** yet proven |
|---|---|---|---|
| 1. **Configuration** | Profiles, property sources, and final bound values | `Environment`, secured `/actuator/configprops` | Broker is actually reachable |
| 2. **Bean/wiring** | Spring picks the right JMS client and `ConnectionFactory`; listener factory does not start early | Bean type, condition evaluation | Network/auth/protocol works |
| 3. **Connection** | Connects to the right broker; handshake/credentials succeed | Real connection/session creation or health indicator | Queue/ACL/routing are right |
| 4. **Topology/permissions** | Address, queue, routing type, durable flag, and principal permissions | Management API/JMX, controlled consumer/browse check | End-to-end send/receive succeeded |
| 5. **Isolated round trip** | Producer sends marker to a **dedicated probe queue**, consumer receives exact marker | Correlation ID + broker metrics + ACK | Real business logic/DB succeeded |
| 6. **Business readiness** | Start business flows **only after** preflight; monitor runtime health afterward | Listener registry, readiness endpoint, logs | Broker will never fail later |

**Principle:** a health check showing the broker is up does not replace verifying the **destination**, **permissions**, and **business processing path**. Specifically, `Session.createQueue("...")` only constructs a destination object in the JMS API; it **does not prove** the physical queue exists on Artemis.

## 2. First: choose the right starter for Artemis or ActiveMQ Classic

In Spring Boot 3.x, the JMS API uses the `jakarta.jms` namespace. Artemis and Classic have separate clients and auto-configurations. Two URLs using port `61616` **do not guarantee** client protocol compatibility; inspect the broker's acceptors/connectors.

| Component | ActiveMQ **Artemis** | ActiveMQ **Classic** |
|---|---|---|
| Spring Boot 3.x starter | `spring-boot-starter-artemis` | `spring-boot-starter-activemq` |
| Property group | `spring.artemis.*` | `spring.activemq.*` |
| Example URI | `spring.artemis.broker-url=tcp://127.0.0.1:61616` | `spring.activemq.broker-url=tcp://127.0.0.1:61616` |
| Typical client | Artemis client, Core on native acceptor | Classic client, OpenWire on connector |
| JMS namespace in Spring Boot 3 | `jakarta.jms.*` | Starter/client must support `jakarta.jms.*`; do not grab legacy `javax.jms` Classic clients |
| Broker topology | Address + queue + routing type (`ANYCAST`/`MULTICAST`) | Classic destinations and policies |

**Use one starter per scenario.** Putting both starters on the classpath without explicit bean design obscures which auto-configuration creates `ConnectionFactory`. Similarly, if the project defines a custom `ConnectionFactory` bean, auto-configuration may **back off**, leaving `spring.artemis.broker-url` unable to control that bean as expected.

### 2.1. `pom.xml` for the Artemis example

The example runs on Java 17 and Spring Boot 3.3.5. In active projects, use **your project's** Spring Boot BOM/parent and organization-patched releases; version numbers here serve solely to pin an illustrative dependency set.

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
            https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>3.3.5</version>
        <relativePath/>
    </parent>
    <groupId>lab.messaging</groupId>
    <artifactId>boot-jms-preflight</artifactId>
    <version>1.0.0</version>
    <properties>
        <java.version>17</java.version>
    </properties>
    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-web</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-artemis</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-actuator</artifactId>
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

`spring-boot-starter-web` provides HTTP endpoints for checking Actuator in the lab; it is **not** required to use JMS. Do not add `artemis-jakarta-client` manually at a different version than the BOM when the starter already provides it, unless compatibility is verified.

### 2.2. `application.yml` explicitly specifying a native broker

```yaml
spring:
  application:
    name: order-worker
  artemis:
    mode: native
    broker-url: ${BROKER_URL:tcp://127.0.0.1:61616}
    user: ${BROKER_USER}
    password: ${BROKER_PASSWORD}
  jms:
    listener:
      auto-startup: false

app:
  jms:
    business-queue: lab.boot.orders
    probe-queue: lab.boot.probe

management:
  endpoint:
    health:
      probes:
        enabled: true
      group:
        readiness:
          include: readinessState,jms
  endpoints:
    web:
      exposure:
        include: health,info
```

Key lines often overlooked:

- `spring.artemis.mode=native` requires connecting to an **external** Artemis broker rather than falling back to embedded mode under certain classpaths/configurations.
- `BROKER_URL` has a default **for local labs only**. Production should require explicit environment variables/secrets and avoid silently defaulting to `localhost` when misconfigured.
- `BROKER_USER` and `BROKER_PASSWORD` have no defaults. If missing, placeholders fail to resolve properly and the app must not start JMS flows.
- `spring.jms.listener.auto-startup=false` keeps Boot-configured `@JmsListener` containers stopped **until preflight checks pass**. This is the cornerstone of the startup gate in section 5.
- `management.endpoint.health.group.readiness.include=readinessState,jms` adds JMS health to the readiness group when the `jms` indicator exists. **Liveness** should not depend directly on an external broker so broker hiccups do not trigger pod restart loops.

**Do not replace `spring.artemis.*` with `spring.activemq.*` while still using the Artemis starter.** They are independent namespaces. If using Classic, switch both starter and property set as shown in section 8.

## 3. Configuration precedence: YAML files are not the final source of truth

Spring Boot loads configuration from multiple sources: `application.yml`, `application-<profile>.yml`, environment variables, JVM/system properties, command-line arguments, external config data, or centralized config. When the same property appears in multiple places, **the final value in Spring `Environment`** wins per Boot's precedence rules.

Example:

```yaml
# application.yml (base)
spring:
  artemis:
    broker-url: tcp://127.0.0.1:61616
```

```yaml
# application-staging.yml (when staging profile is active)
spring:
  artemis:
    broker-url: tcp://artemis-staging.internal:61616
```

If the deployment simultaneously sets:

```bash
export SPRING_PROFILES_ACTIVE=staging
export SPRING_ARTEMIS_BROKER_URL=tcp://artemis-old.internal:61616
```

you cannot look at `application-staging.yml` and assume the app will connect to `artemis-staging.internal`. The `SPRING_ARTEMIS_BROKER_URL` environment variable **overrides** file values under Boot precedence rules.

### 3.1. What to record at startup

- **Active profiles:** `local`, `staging`, `prod`, or a combination—never look at only the base file.
- **Final resolved values** for `spring.artemis.mode`, `spring.artemis.broker-url`, `app.jms.business-queue`, and `spring.jms.listener.auto-startup`.
- **Which `ConnectionFactory` bean type Spring selected**, and whether it is wrapped by `CachingConnectionFactory`/pooling.
- **Property source** on conflicts: environment, CLI, profile-specific Config Data, or custom Java beans.
- **Whether secrets are present or missing**, **never logging passwords or URIs containing tokens/passwords**.

Safe diagnostic reporting via `Environment`:

```java
import jakarta.jms.ConnectionFactory;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;
import java.util.Arrays;

@Configuration
public class JmsConfigReport {
    private static final Logger log =
            LoggerFactory.getLogger(JmsConfigReport.class);

    @Bean
    ApplicationRunner reportJmsConfig(Environment env, ConnectionFactory cf) {
        return args -> {
            log.info("profiles={}", Arrays.toString(env.getActiveProfiles()));
            log.info("artemisMode={}",
                    env.getProperty("spring.artemis.mode", "<unset>"));
            log.info("businessQueue={}",
                    env.getProperty("app.jms.business-queue", "<unset>"));
            log.info("listenerAutoStartup={}",
                    env.getProperty("spring.jms.listener.auto-startup", "<unset>"));
            log.info("connectionFactoryBeanType={}", cf.getClass().getName());
            // Do not log BROKER_PASSWORD or connection URLs containing credentials.
        };
    }
}
```

This is a **configuration report**, not a connectivity test. If `CachingConnectionFactory` appears, it may be a Boot-managed wrapper; do not assume the underlying client is Artemis from the wrapper name alone. Verify bean wiring and auto-configuration conditions.

### 3.2. Limits of Spring Boot debugging tools

- Temporarily enable `--debug` locally to inspect the **condition evaluation report** and see which auto-configurations matched or missed. Avoid excessive debug output in production.
- **Actuator `/actuator/configprops` and `/actuator/env`** help cross-check property binding, yet expose sensitive operational data. Never expose them publicly; enforce security/authorization and never casually disable value masking.
- Actuator `/actuator/health` runs health indicators rather than **explaining full property precedence**.
- Log **sanitized** destination names, providers, and profiles. Never print passwords, private keys, signed URLs, or full `System.getenv()`.

## 4. Verifying Artemis topology before letting listeners consume messages

Connecting to the right broker is not enough. If the app processes work from `lab.boot.orders`, it must verify **the exact queue name, address, ANYCAST routing type, and consume permissions**. On a controlled broker, `broker.xml` might define:

```xml
<!-- Elements added to the existing <addresses> block under <core> -->
<address name="lab.boot.orders">
    <anycast>
        <queue name="lab.boot.orders"/>
    </anycast>
</address>
<address name="lab.boot.probe">
    <anycast>
        <queue name="lab.boot.probe"/>
    </anycast>
</address>
```

To prevent typos from silently creating new destinations, apply a scoped auto-create restriction **strictly within the provisioned lab namespace** (inserted inside the existing `<address-settings>` block):

```xml
<address-setting match="lab.boot.#">
    <auto-create-addresses>false</auto-create-addresses>
    <auto-create-queues>false</auto-create-queues>
</address-setting>
```

**Use this snippet only when you understand existing queue auto-creation.** If applications depend on dynamic queues, disabling auto-create can break them. Never change a broker-wide wildcard merely to test a single domain.

On the Artemis Console or management JMX/API, check:

1. Address `lab.boot.orders` has the **ANYCAST** routing type and queue binding expected by producer/consumer.
2. Queue `lab.boot.orders` is durable if messages must survive restarts, and is provisioned on the **right environment's** broker.
3. The consumer principal holds `consume`/`browse` rights for the chosen check; the producer principal holds `send` rights on the target address.
4. Queue `lab.boot.probe` is a destination **separate from the business queue**, permitted to send/receive markers if end-to-end probing is enabled.
5. Auto-create, dead-letter, expiry, and routing policies will not turn a typo into an empty queue or lost messages.

### 4.1. Why `createQueue` is insufficient and `QueueBrowser` has caveats

`session.createQueue("lab.boot.orders")` only constructs a **Java JMS destination object**. It does not verify the server has that address/queue. Calling `session.createConsumer(queue)` forces the provider to validate the queue and consume permissions, yet if the broker enables auto-create, that check can **create the queue unintentionally**.

`QueueBrowser` inspects messages without ACKing them, yet:

- Requires `browse` permission; never grant overly broad permissions just to pass preflight.
- May fetch message metadata/payloads, raising load and privacy considerations.
- Does not prove the producer has **send** permission.
- On an auto-create broker, still requires confirming beforehand whether the destination pre-existed or was created by the probe itself.

Hence the **source of truth for topology** is broker management/approved provisioning; client-side preflight should complement it with controlled handshakes and permission checks, never arbitrarily creating or consuming business messages.

## 5. Blocking JMS listener startup until preflight passes

Writing an `@ApplicationRunner` alone to test connectivity **is not enough**: many `@JmsListener` containers start during Spring context/`SmartLifecycle` initialization, **before** `ApplicationRunner.run()` executes. With auto-startup enabled, listeners could consume business messages before preflight runs.

**Proper pattern for this lab:**

1. Set `spring.jms.listener.auto-startup=false` for the Boot-configured listener container factory.
2. Initialize the application while keeping JMS listeners stopped.
3. `ApplicationRunner` checks minimal prerequisites; if any fail, **throw an exception to abort startup**.
4. Only on PASS, call `JmsListenerEndpointRegistry.start()` to start registered listener containers.
5. Continue monitoring readiness/health **throughout runtime**, since a passing startup check does not prevent the broker from failing later.

```mermaid
sequenceDiagram
    participant S as Spring Boot
    participant R as Preflight Runner
    participant B as Artemis
    participant L as JMS Listener Registry
    S->>L: Initialize @JmsListener (auto-startup=false)
    Note over L: Containers stopped / not consuming messages
    S->>R: ApplicationRunner.run()
    R->>B: Create connection/session, check consumer binding
    alt PASS
        B-->>R: Connection and destination valid
        R->>L: registry.start()
        L->>B: Start JMS consumers
    else FAIL
        B-->>R: JMSException / invalid topology
        R-->>S: Throw startup exception
        Note over L: Business flow stays closed
    end
```

### 5.1. Application bootstrap

Create `src/main/java/lab/boot/jms/MessagingApplication.java`:

```java
package lab.boot.jms;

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

`@EnableJms` activates annotation-driven listener endpoints. Spring Boot provides a default `jmsListenerContainerFactory` backed by `ConnectionFactory`. If the project **defines a custom listener factory**, you must pass `autoStartup=false` directly to that factory; Boot's property may **not control** a hand-built factory.

### 5.2. Fail-fast preflight using the Spring-injected ConnectionFactory

Create `src/main/java/lab/boot/jms/JmsStartupGate.java`:

```java
package lab.boot.jms;

import jakarta.jms.Connection;
import jakarta.jms.ConnectionFactory;
import jakarta.jms.JMSException;
import jakarta.jms.MessageConsumer;
import jakarta.jms.Queue;
import jakarta.jms.Session;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.core.Ordered;
import org.springframework.core.annotation.Order;
import org.springframework.core.env.Environment;
import org.springframework.jms.config.JmsListenerEndpointRegistry;
import org.springframework.stereotype.Component;

@Component
@Order(Ordered.HIGHEST_PRECEDENCE)
public class JmsStartupGate implements ApplicationRunner {
    private static final Logger log =
            LoggerFactory.getLogger(JmsStartupGate.class);

    private final ConnectionFactory factory;
    private final JmsListenerEndpointRegistry registry;
    private final Environment environment;
    private final JmsProbeRoundTrip roundTrip;

    @Value("${app.jms.business-queue}")
    private String businessQueue;

    public JmsStartupGate(ConnectionFactory factory,
                          JmsListenerEndpointRegistry registry,
                          Environment environment,
                          JmsProbeRoundTrip roundTrip) {
        this.factory = factory;
        this.registry = registry;
        this.environment = environment;
        this.roundTrip = roundTrip;
    }

    @Override
    public void run(ApplicationArguments args) throws Exception {
        String mode = environment.getProperty(
                "spring.artemis.mode", "");
        String url = environment.getProperty(
                "spring.artemis.broker-url", "");
        if (!"native".equalsIgnoreCase(mode) || url.isBlank()) {
            throw new IllegalStateException(
                    "Expected Artemis native mode with explicit broker URL");
        }
        if (businessQueue == null || businessQueue.isBlank()) {
            throw new IllegalStateException(
                    "Missing app.jms.business-queue");
        }

        // Probe the ACTUAL Spring-managed ConnectionFactory.
        // Connection is intentionally not started: no message is consumed.
        try (Connection connection = factory.createConnection();
             Session session = connection.createSession(
                     false, Session.AUTO_ACKNOWLEDGE)) {

            Queue destination = session.createQueue(businessQueue);
            // When auto-create is disabled on broker, consumer creation
            // checks destination existence and consumer permissions.
            try (MessageConsumer ignored =
                         session.createConsumer(destination)) {
                log.info("JMS_PRECHECK_OK destination={} factory={}",
                        businessQueue, factory.getClass().getName());
            }
        } catch (JMSException ex) {
            log.error("JMS_PRECHECK_FAILED destination={} reason={}",
                    businessQueue, ex.getClass().getSimpleName());
            throw new IllegalStateException(
                    "JMS is not ready; listeners must remain stopped", ex);
        }

        // Optional: requires a pre-provisioned, isolated probe queue.
        if (Boolean.parseBoolean(environment.getProperty(
                "app.jms.verify-roundtrip", "false"))) {
            roundTrip.verify();
        }

        registry.start(); // Only after all configured probes pass.
        log.info("JMS_LISTENERS_STARTED");
    }
}
```

**Exact scope of guarantees provided by this code:**

- Injecting `ConnectionFactory` checks **the exact bean Spring will use**, instead of silently creating another factory with hard-coded properties. A cache/pool wrapper may appear; inspect bean wiring/condition reports to verify the underlying provider.
- `connection.createSession(...)` and `session.createConsumer(...)` force provider interaction; creating the consumer also checks consume/binding permissions in appropriate setups. Because **`connection.start()` is never called**, the probe never receives or ACKs business messages.
- Using `createConsumer` to check queue existence **depends on auto-create**: if auto-create is on, the broker can create the destination. That is why this example assumes pre-provisioned queues, auto-create disabled for the lab namespace, and prior management topology checks.
- The code **does not verify `send` permission on the business queue**; if the service both produces and consumes, run management permission checks or smoke-send on a **probe queue** with the same principal.
- With failover transports or caching, the handshake may undergo client-configured reconnects/timeouts; configure a **startup deadline** and connection timeouts per provider/version. Do not assume `ApplicationRunner` enforces a timeout on every TCP operation.
- `registry.start()` initiates listener container lifecycles, which **does not mean every broker subscription is instantaneously open and steady**. Keep observing readiness/health and consumer counts on the broker.

**Lifecycle scope limit:** `auto-startup=false` applies only to listener containers using the configured factory. If the application also runs `@Scheduled` publishers, `CommandLineRunner` JMS senders, or workers creating raw consumers outside Spring's registry, give them their **own startup gates**; never assume this runner blocks every entry point in the application.

### 5.3. Minimal listener to test opening the gate

Create `src/main/java/lab/boot/jms/OrdersListener.java`:

```java
package lab.boot.jms;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.jms.annotation.JmsListener;
import org.springframework.stereotype.Component;

@Component
public class OrdersListener {
    private static final Logger log =
            LoggerFactory.getLogger(OrdersListener.class);

    @JmsListener(destination = "${app.jms.business-queue}")
    public void handle(String messageBody) {
        // LAB only: do not log sensitive data / real payloads.
        log.info("LAB_BUSINESS_EVENT_RECEIVED bytesApprox={}",
                messageBody.length());
        // Production: call business service and choose appropriate
        // transaction/ACK instead of treating logging as completion.
    }
}
```

This listener **will actively consume real messages** if pointed at a populated queue. Use it strictly on `lab.boot.orders`, never against a production queue. It merely demonstrates that the listener **stays idle before** preflight and **starts running after** `registry.start()`; ACK/transaction/database logic is outside this article's scope.

## 6. Optional: safe round-trip probe on a dedicated queue

When you must verify actual **send and consume**, use `lab.boot.probe`—**never inject markers into the business queue**. Enable with:

```yaml
app:
  jms:
    # Both business-queue / probe-queue keys are defined in base config.
    verify-roundtrip: true
```

The probe uses a unique `probeId`, a 30-second message TTL, and **two independent transacted JMS sessions**. You must `commit` the send before the consumer reads, because an **uncommitted** transactional send is not made available to another session's consumer.

Create `src/main/java/lab/boot/jms/JmsProbeRoundTrip.java`:

```java
package lab.boot.jms;

import jakarta.jms.Connection;
import jakarta.jms.ConnectionFactory;
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSException;
import jakarta.jms.Message;
import jakarta.jms.MessageConsumer;
import jakarta.jms.MessageProducer;
import jakarta.jms.Queue;
import jakarta.jms.Session;
import jakarta.jms.TextMessage;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;
import java.util.UUID;

@Component
public class JmsProbeRoundTrip {
    private final ConnectionFactory factory;

    @Value("${app.jms.probe-queue}")
    private String probeQueue;

    public JmsProbeRoundTrip(ConnectionFactory factory) {
        this.factory = factory;
    }

    public void verify() throws JMSException {
        String id = UUID.randomUUID().toString();
        try (Connection connection = factory.createConnection()) {
            // Phase 1: send marker to dedicated queue and COMMIT.
            try (Session sender = connection.createSession(
                    true, Session.SESSION_TRANSACTED)) {
                Queue q = sender.createQueue(probeQueue);
                try (MessageProducer producer = sender.createProducer(q)) {
                    producer.setDeliveryMode(DeliveryMode.PERSISTENT);
                    producer.setTimeToLive(30_000L);
                    TextMessage marker =
                            sender.createTextMessage("startup-probe");
                    marker.setStringProperty("probeId", id);
                    producer.send(marker);
                    sender.commit();
                } catch (JMSException ex) {
                    sender.rollback();
                    throw ex;
                }
            }

            // Phase 2: receive only our marker, then COMMIT its ACK.
            try (Session receiver = connection.createSession(
                    true, Session.SESSION_TRANSACTED)) {
                Queue q = receiver.createQueue(probeQueue);
                // UUID is generated locally, safe for this selector.
                String selector = "probeId = '" + id + "'";
                try (MessageConsumer consumer =
                             receiver.createConsumer(q, selector)) {
                    connection.start();
                    Message received = consumer.receive(5_000L);
                    if (received == null) {
                        receiver.rollback();
                        throw new JMSException(
                                "Probe message not received: " + id);
                    }
                    receiver.commit();
                } catch (JMSException ex) {
                    // Failure after commit is a separate operational
                    // condition; rollback here only affects active session.
                    throw ex;
                }
            }
        }
    }
}
```

**Why is this probe more reliable than `createQueue`?** It verifies **send** permission, routing into the probe queue, **consume** permission, transactions/ACK, and the network path. Still, it **proves only the probe path**, not the bindings/ACLs of a separate business queue. Pair it with the topology verification in section 4.

**Costs and side effects are bounded, though non-zero:**

- Every startup with the probe enabled produces **one real message**. If the broker accepts the send and the app crashes before receiving, the marker remains until TTL/expiry. Configure expiry/cleanup/retention on the **probe queue** and alert if probe backlog spikes abnormally.
- Multiple replicas starting concurrently create multiple markers; the `probeId` selector ensures each replica consumes only its own marker.
- If the receive commit response is lost, an **unknown outcome** can still leave a marker behind; probes need event IDs/monitoring for diagnostics, never treating markers as business transactions.
- Never wire liveness probes to **continuously send/receive messages**: that adds unnecessary load and journal I/O. Round-trip probes suit startup smoke tests or low-frequency scheduled checks with an explicit budget.
- If a service lacks both send and consume rights or cannot provision a probe queue, use **management-level checks** instead of broadening a production account's privileges.

### 6.1. Startup checks vs. continuous health

`JmsStartupGate` executes **once at application startup**. The broker can still go down ten minutes later; JMS listeners need reconnects, bounded retries, clean lifecycle shutdowns, and error monitoring. The Actuator readiness config in section 2 gives a **runtime signal**, though the health indicator still does not inspect every destination.

If the broker is a **mandatory dependency** for serving traffic, tying readiness to JMS makes sense. If the service still handles other APIs when JMS is down, consider splitting readiness by capability; folding JMS into service-wide readiness can cause orchestrators to pull every instance from the load balancer while other APIs remain healthy.

## 7. Running and verifying with deliberate failure scenarios

Before running, ensure `lab.boot.orders` and `lab.boot.probe` exist **on the lab Artemis broker**, as `ANYCAST` queues, with proper account permissions, and ensure the program does not target production. With `OrdersListener`, any received message is processed under the default ACK policy; use test data only.

### 7.1. Running with valid configuration

In Bash/WSL:

```bash
export BROKER_URL='tcp://127.0.0.1:61616'
export BROKER_USER='lab'
export BROKER_PASSWORD='replace-with-lab-secret'
export SPRING_PROFILES_ACTIVE='local'

mvn spring-boot:run
```

In PowerShell:

```powershell
$env:BROKER_URL = 'tcp://127.0.0.1:61616'
$env:BROKER_USER = 'lab'
$env:BROKER_PASSWORD = 'replace-with-lab-secret'
$env:SPRING_PROFILES_ACTIVE = 'local'

mvn spring-boot:run
```

Expected output against a **valid lab broker**:

```text
profiles=[local]
artemisMode=native
businessQueue=lab.boot.orders
listenerAutoStartup=false
connectionFactoryBeanType=...CachingConnectionFactory...
JMS_PRECHECK_OK destination=lab.boot.orders factory=...
JMS_LISTENERS_STARTED
Started MessagingApplication ...
```

The actual bean type may be `CachingConnectionFactory` or another type depending on version/configuration. Do not treat log line order as absolute proof of listener subscription timing; inspect **consumer count** on queue `lab.boot.orders` to verify the listener actually registered.

Because the lab includes `spring-boot-starter-web` and Actuator, you can query:

```bash
curl -i http://127.0.0.1:8080/actuator/health
curl -i http://127.0.0.1:8080/actuator/health/readiness
```

If the `jms` indicator is configured properly and UP, readiness can return `UP`. That shows **the indicator's health check** passed, not proof that consumers processed business events or that queue routing is right. Without the web starter or if endpoints are not exposed, those URLs may not exist; that is HTTP management config, not necessarily a broker failure.

### 7.2. Negative test 1 — Wrong endpoint or broker down

In an **isolated lab environment**, point the broker URL to an unused address:

```bash
export BROKER_URL='tcp://127.0.0.1:61699'
mvn spring-boot:run
```

What to check:

- `ConnectionFactory`/session/consumer creation or connection fails. The runner throws an exception and the app **fails to start**.
- `JMS_LISTENERS_STARTED` never appears.
- Queue `lab.boot.orders` on the real broker keeps its messages untouched, never ACKed by preflight.
- Failure duration depends on transport timeout/reconnect policies; verify **how fast it fails**, not just that an exception eventually occurs.

If the app still starts successfully, inspect `SPRING_ARTEMIS_BROKER_URL`, command-line overrides, profiles, and custom `ConnectionFactory` beans: the `BROKER_URL` you edited may **not be the highest-precedence source**.

### 7.3. Negative test 2 — Wrong queue name while broker has auto-create enabled

Suppose you configure:

```yaml
app:
  jms:
    business-queue: lab.boot.orderz  # Typo: orderz != orders
```

- With auto-create enabled, `createConsumer` may **throw no error** because the broker creates a new `lab.boot.orderz` queue. Preflight can still PASS while business traffic goes nowhere.
- With auto-create disabled and the queue unprovisioned, consumer creation fails and the startup gate keeps listeners stopped.
- **Even with auto-create disabled**, verify **approved topology** in management to confirm exact queue names, addresses, and broker identity; auto-create policies do not prove you hit the right environment.

That is why the proper verification order is **approved queue specification + runtime broker topology + client handshake**, not merely calling JMS APIs with a queue string.

### 7.4. Negative test 3 — Right broker, wrong permissions

Use a test account granted only `send` without `consume` on the business queue; the startup gate's consumer check fails. Conversely, with a `consume`-only account, the gate can PASS yet **publishers will still be rejected when sending**; catch this via role-based ACL checks or send probes on the probe queue using the same principal.

Never grant broad `manage`/`edit` or `createDurableQueue` permissions to an application just to make checks pass. Over-privileged accounts hide misconfigurations and let typos spawn new queues. Principle of least privilege remains mandatory for production.

### 7.5. Negative test 4 — Listener running before the gate

Place a test message `test-before-gate` on `lab.boot.orders` **on the test broker**. Then intentionally make preflight fail (for example, set an invalid `app.jms.business-queue` with auto-create disabled). Observe:

- If `spring.jms.listener.auto-startup=false` **truly applies to the factory**, the test message is not consumed by the app's new listener before the runner passes.
- If the queue count drops or `LAB_BUSINESS_EVENT_RECEIVED` appears before preflight, another listener, a custom factory with auto-startup enabled, or another worker/process may be consuming messages. Investigate rather than assuming `ApplicationRunner` blocks all flows on its own.
- After fixing config and restarting, let the listener consume the marker and reconcile the business queue count.

### 7.6. Negative test 5 — Unexpected configuration override

Test the following sources sequentially in the lab:

```bash
# Case A: application.yml points to localhost.
unset SPRING_ARTEMIS_BROKER_URL
export BROKER_URL='tcp://127.0.0.1:61616'

# Case B: direct Boot env var overrides file property.
export SPRING_ARTEMIS_BROKER_URL='tcp://127.0.0.1:61699'
```

Run the app in each case and compare outcomes. Never check only `System.getenv("BROKER_URL")`; the value bound by Boot into `spring.artemis.broker-url` **after precedence** governs the auto-configured `ConnectionFactory`, unless a custom bean ignores that property.

## 8. If using ActiveMQ Classic in Spring Boot

This article uses Artemis as its main example. With **ActiveMQ Classic**, the same principles apply: effective configuration values, ConnectionFactory beans, connection handshakes, destination permissions, and startup gates. However, you must switch **starter and property namespace**:

```xml
<!-- In pom.xml, replace spring-boot-starter-artemis;
     never include both starters accidentally. -->
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-activemq</artifactId>
</dependency>
```

```yaml
spring:
  activemq:
    broker-url: ${BROKER_URL:tcp://127.0.0.1:61616}
    user: ${BROKER_USER}
    password: ${BROKER_PASSWORD}
  jms:
    listener:
      auto-startup: false
app:
  jms:
    business-queue: lab.boot.orders
    probe-queue: lab.boot.probe
```

When switching from Artemis to Classic:

1. Change property checks in `JmsStartupGate` from `spring.artemis.mode`/`spring.artemis.broker-url` to `spring.activemq.broker-url`; **remove** the `mode=native` assertion since it is Artemis-specific.
2. Ensure the Classic OpenWire connector accepts the chosen starter's client; sharing port `61616` does not replace protocol and TLS verification.
3. Verify destinations and permissions **the Classic way** rather than applying Artemis `<address>`/`<anycast>` tags to Classic's `activemq.xml`.
4. Spring Boot 3.x uses `jakarta.jms`; never swap the starter for an incompatible legacy `javax.jms` Classic client without a controlled migration.
5. If `ConnectionFactory` is customized or pooled, verify the actual underlying vendor client, caching, and reconnect behavior; logging a wrapper type alone is insufficient.

You cannot declare a Classic/Artemis instance business-ready merely because `ConnectionFactory.createConnection()` succeeded. Missing queues, mismatched send/consume permissions, and auto-create policies can still mask topology defects.

## 9. Quick diagnostic table: green app yet broken JMS

| Symptom | First hypothesis | Safe verification |
|---|---|---|
| Spring Boot `Started` yet receives no messages | `listener.auto-startup=false` without gate running; wrong queue; different broker; listener container error | Check `JMS_LISTENERS_STARTED`, registry state, broker consumer count, queue name, and destination |
| `/actuator/health` UP, business gets no events | Health indicator checks connection only, not business topology/bindings/ACLs | Check management address/queue/routing and probe-queue marker |
| Local works, staging reads wrong broker | `SPRING_ARTEMIS_BROKER_URL` or profile/CLI override | Secured Environment/configprops, active profiles, sanitized logs |
| App suddenly creates empty queues | Artemis auto-create enabled + destination typo | Compare queue list against approved topology; disable auto-create in provisioned namespaces |
| Wrong password yet app runs briefly | Lazy initialization, reconnects, listener retries without real connection attempt | Startup gate performing real JMS operation; inspect auth logs |
| Send succeeds yet consumer sees nothing | Wrong routing type, wrong destination, consumer on another broker, uncommitted producer | Queue bindings, producer event ID, consumer count, broker messages added/ready |
| Consumer reads before preflight finishes | `auto-startup` not applied to custom listener factory, or another worker exists | Audit `DefaultJmsListenerContainerFactory` and all processing entry points |
| Bean type is `CachingConnectionFactory` | Normal Boot wrapper or custom cache | Inspect target bean and conditions; do not mistake wrapper for provider |
| Startup gate hangs long when broker is down | Client reconnect/transport timeout too large | Set bounded connect/startup deadlines per provider and measure failure time |
| Probe queue accumulates old messages | Probe crashed after send commit, receive timeout, or bad ACL | Filter by `probeId`, check TTL/expiry and monitoring; never purge business queues |
| Readiness stays DOWN when broker drops | `jms` included in readiness group | Evaluate whether JMS is a hard dependency of the *entire service* |

### 9.1. Read logs along a timeline, not only at ERROR level

Useful startup logs capture these milestones without printing credentials:

```text
1. CONFIG: active profiles + target provider + selected queue
2. WIRING: selected ConnectionFactory bean type + listener factory config
3. PREFLIGHT: connection attempt, destination/ACL validation
4. PROBE (optional): send/consume marker on isolated queue
5. GATE: JMS_LISTENERS_STARTED
6. RUNTIME: consumer count + readiness health + broker error/reconnect alerts
```

If a system exposes both REST endpoints and JMS listeners, never declare it "ready for business" solely because HTTP bound its port. Conversely, never wire liveness to kill pods during brief broker outages: that triggers cluster-wide restart storms and spikes load right as the broker recovers.

## 10. Production checklist: stating boundaries clearly

### 10.1. What preflight can prove

- **Right configuration keys** and override sources resolved at runtime.
- **Right provider bean**/starter and native vs. embedded mode on Artemis.
- **Actual connectivity** to the broker with app credentials and configured endpoint.
- **Destinations/permissions** to the extent testable (e.g., creating a consumer with auto-create disabled, management checks).
- **Send/receive round trip** on an isolated probe queue when smoke probing is enabled.
- **Business listeners stay idle before the gate** when all entry points adhere to startup policy.

### 10.2. What preflight cannot guarantee forever

- That the broker will stay up after `registry.start()`.
- That every `send` is durable and immune to storage/transaction loss; verify JMS delivery mode, broker persistence, journal, and confirm semantics.
- That consumers update the database exactly once. Enforce idempotency/ACK/transactions separately.
- That a rightly named queue does not hold stale messages from another environment; verify **broker identity**, namespaces, network security, and approved deployment inventory.
- That `createConsumer` verifies send permission (it does not; only receive). Producer-only services need role-appropriate checks.
- That an UP `HealthIndicator` proves end-to-end business health or future availability; health reflects only the moment probed.

### 10.3. Acceptance criteria for a deployment

| Mandatory step | Evidence to retain |
|---|---|
| Choose right starter, BOM dependencies, and namespace | Build metadata/dependency review; no accidental mixing of Artemis and Classic |
| Resolve effective configuration | Active profiles, sanitized URL host/port, queue name, provider, property sources |
| Confirm real broker | Broker instance/cluster identity from management, TLS identity, environment inventory |
| Confirm topology | Addresses, queues, routing, auto-create policy, durable flag, ACLs |
| Gate listener startup | `auto-startup=false` with `JMS_PRECHECK_OK` and `JMS_LISTENERS_STARTED` logs |
| Deliberate failure tests | Bad URL/password/queue fails startup; lab messages are not ACKed before PASS |
| Appropriate readiness | JMS indicator + grouped readiness policy; post-startup alerting |
| Operational readiness | Reconnect/timeouts, DLQs, retries, idempotency, quotas, observability |

## 11. Technical exercises

**Exercise 1 — Property precedence.** Set `spring.artemis.broker-url` in `application.yml` to broker A, in `application-staging.yml` to B, and in env `SPRING_ARTEMIS_BROKER_URL` to C. Activate the `staging` profile. Determine which URL the connection factory uses and explain how to prove it without logging passwords.

**Exercise 2 — Startup gate.** Run `OrdersListener` with `auto-startup=false`. Put a persistent message onto the **lab queue** before starting the app. Force preflight to fail and verify the message remains intact; fix configuration, restart, and measure when consumer count increases.

**Exercise 3 — Auto-create trap.** Intentionally misspell `lab.boot.orderz`. Compare preflight outcomes with `auto-create-queues=true` vs. `false` in the lab namespace. Why is broker management verification still needed even when `createConsumer` throws no error?

**Exercise 4 — Send vs. receive permissions.** Use two accounts: one `send`-only, one `consume`-only. Demonstrate the limits of `createConsumer` and round-trip probes, and outline proper permissions for producer-only and consumer-only deployments.

**Exercise 5 — Transacted round trip.** Enable `app.jms.verify-roundtrip=true`, create dedicated queue `lab.boot.probe`, and kill the broker after `sender.commit()` before `receiver.receive()`. Observe the remaining marker and why TTL/cleanup is required. Never aim this probe at a business queue.

**Exercise 6 — Health and readiness.** Stop the broker after the app passes startup. Compare `/actuator/health`, `/actuator/health/readiness`, and listener state. Explain why broker dependencies generally should not enter liveness.

**Exercise 7 — Classic migration.** Switch to `spring-boot-starter-activemq` and `spring.activemq.*`, update runner assertions, verify a Classic OpenWire broker, queue, and permissions, and compare against the same Jakarta JMS code on Artemis.

### Self-check

1. Why might values in `application.yml` **not** be the final runtime values?
2. Does an existing `ConnectionFactory` bean prove the broker is online?
3. Why can't `ApplicationRunner` alone prevent `@JmsListener` from consuming messages before preflight?
4. Why isn't `Session.createQueue()` a check for a physical queue on the broker?
5. Can `QueueBrowser` and `createConsumer` mutate topology when auto-create is enabled on the broker?
6. Does a round trip on a probe queue prove a business consumer has permission on another queue?
7. Why doesn't passing startup replace runtime readiness, reconnects, and monitoring?

**Completion criteria:** you can determine Spring Boot's **effective configuration** across profiles/environment/CLI; verify the right `ConnectionFactory` and Artemis/Classic client; validate broker identity/topology/ACLs without losing messages; hold business listeners idle until preflight PASSES; and use an isolated probe queue alongside health/readiness to catch misconfigurations or broken connectivity **before executing business flows**.

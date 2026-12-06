# Managing Listener Container Start, Stop, and Connection Recovery

## 1. Three States to Monitor Separately: Lifecycle, Connectivity, and Processing Progress

In Spring JMS, **`@JmsListener`** does not own an independent message-reading loop by itself. Spring registers an endpoint and creates a **message listener container**, typically **`DefaultMessageListenerContainer` (DMLC)**. The container manages creating the JMS Connection/Session/Consumer, scheduling receive threads, starting, stopping, and attempting recovery when the broker connection fails.

With ActiveMQ Artemis or ActiveMQ Classic, "the listener is running" can mean three very different things:

| Aspect | Right Question | Evidence to Check |
| --- | --- | --- |
| **Lifecycle** | Has the container been told to start or stop? | **`isRunning()`**, `autoStartup`, state in **`JmsListenerEndpointRegistry`** |
| **Connectivity** | Did the container establish a Connection/Session/Consumer to the broker and register to receive? | Recovery/connection logs, **consumer count** on the broker, authentication/TLS errors |
| **Progress** | Is the consumer actually processing and ACKing messages within SLA? | ACK/dequeue rate, backlog age, delivering/in-flight counts, handler and downstream errors |

**`isRunning() = true` is not a broker health check**: DMLC may have been asked to start yet be stuck in a reconnect loop. Conversely, an intentionally stopped listener has no consumer on the broker even while the HTTP app stays healthy.

~~~mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> STOPPED: autoStartup=false
    CREATED --> STARTING: autoStartup=true
    STOPPED --> STARTING: start()
    STARTING --> ACTIVE: consumer registered successfully
    STARTING --> RECOVERING: broker not ready yet
    ACTIVE --> RECOVERING: connection lost
    RECOVERING --> ACTIVE: resources recreated successfully
    RECOVERING --> STOPPED: stop()
    ACTIVE --> STOPPING: stop()
    STOPPING --> STOPPED: stopped receiving per lifecycle
    STOPPED --> DESTROYED: application context shutdown
    ACTIVE --> DESTROYED: application context shutdown
~~~

This diagram is an **operational model**, not official Spring enum values. **ACTIVE** here means the container has usable consumers; **`isRunning()`** reflects lifecycle state only and does not guarantee ACTIVE.

This lesson belongs to the **Spring JMS** chapter of module **INTEGRATION_MESSAGING_MESSAGE_BROKER_ACTIVEMQ**. The focus is on **starting, pausing, shutting down, and connection recovery of listener containers** on ActiveMQ Classic/Artemis with Java/Spring Boot, and verifying behavior when the broker goes down and recovers.

## 2. Who Owns the `@JmsListener` Container?

Flow for creating an annotation-based endpoint:

~~~mermaid
flowchart TD
    APP["Spring ApplicationContext"] --> EN["@EnableJms / JMS configuration"]
    EN --> POST["JmsListenerAnnotationBeanPostProcessor"]
    POST --> REG["JmsListenerEndpointRegistry"]
    REG --> END["Endpoint id=ordersListener"]
    END --> FACTORY["DefaultJmsListenerContainerFactory"]
    FACTORY --> DMLC["DefaultMessageListenerContainer"]
    DMLC --> CF["ConnectionFactory"]
    CF --> BROKER[("Artemis or Classic")]
    DMLC --> HANDLER["@JmsListener method"]
~~~

With **`@JmsListener`**:

- **`@EnableJms`** activates annotation detection and endpoint registration; Spring Boot auto-configures part of this infrastructure, though explicit declaration is easy to verify.
- **`DefaultJmsListenerContainerFactory`** builds and configures each container: connection factory, transactions, concurrency, recovery, auto-start.
- **`JmsListenerEndpointRegistry`** manages containers by the annotation endpoint's **`id`**; the application does not need to locate a standalone DMLC bean.
- **`DefaultMessageListenerContainer`** manages consumer tasks and JMS connection/resource recovery logic.
- **`ConnectionFactory`** creates connections; it is not a registry and does not control per-listener start/stop.

Containers created by the registry **are not necessarily standalone Spring beans named after the listener id**. For annotation endpoints, access them via:

~~~java
MessageListenerContainer container =
        registry.getListenerContainer("ordersListener");
~~~

Never assume you can **`@Autowired DefaultMessageListenerContainer ordersListener`** simply because you wrote **`@JmsListener(id = "ordersListener")`**.

### DMLC vs. SimpleMessageListenerContainer

| Criterion | DefaultMessageListenerContainer | SimpleMessageListenerContainer |
| --- | --- | --- |
| Reception model | Container-managed receive tasks/consumers | Asynchronous JMS MessageListener |
| Concurrency | Configurable min/max consumer scaling | Simpler mechanism, limited scaling |
| Recovery | Recovery strategy and resource reinitialization | Fewer recovery/tuning options |
| Intermittent brokers | Typically choose DMLC | Choose only when requirements are verified |
| Transactions | Supports transacted Session / transaction manager management | Depends on mode, configuration, and provider limits |

For applications needing **controlled start/stop and automatic recovery across broker outages**, DMLC is the practical starting point. Never infer from the class name that it guarantees exactly-once business processing.

## 3. Auto-Start, Explicit Start, and Startup Order

A listener can start consuming **while the Spring ApplicationContext is still initializing**, before business dependencies are ready. That is dangerous if callbacks depend on DB schemas, configuration caches, or downstream APIs.

Options:

- **`autoStartup=true`**: the container participates in Spring's **`SmartLifecycle`** and starts automatically on context refresh.
- **`autoStartup=false`**: the container is created/registered without starting consumption; the application or operator must call **`start()`**.
- **`SmartLifecycle` `phase`**: controls relative start/stop ordering. Lower phases typically start earlier and stop later than higher phases; verify full dependencies.
- **`ApplicationReadyEvent`**: marks Spring Boot finishing app startup; **does not prove broker, DB, or downstream services are healthy**.

An appropriate startup gate:

~~~text
Spring beans and ConnectionFactory created
    ↓
Migrations/schemas/configuration ready
    ↓
Downstream readiness/business preconditions verified
    ↓
Intentionally start ordersListener
    ↓
Broker consumer count > 0 and listener making progress
~~~

If **`autoStartup=false`** is set without code or an operator calling **`start()`**, the app may serve HTTP traffic while consuming zero messages.

### Stopping a Listener Does Not Stop the Whole Application

An app that both serves HTTP and consumes JMS can stop just its listener for downstream maintenance. **`stop()`** halts new JMS work per lifecycle without shutting down the HTTP server or ApplicationContext. However, `stop()` does not immediately roll back all in-flight transactions; manage draining and shutdown as covered in Section 8.


## 4. Spring Boot 3 + Artemis Setup: Intentionally Disabling Auto-Start

Consistent example for **Spring Boot 3.x / Spring Framework 6.x / Jakarta Messaging / JDK 17+**. If your project uses Spring Boot 2.x with **`javax.jms`** or ActiveMQ Classic 5.x, do not mix package imports with this code; check compatible starters and JMS APIs.

### 4.1. Maven

Illustrative POM with Spring Boot **3.3.5**; this version demonstrates the API and is **not an assertion that it is the release to run in production**. In deployments, pick a security-supported release compatible with your JDK and broker:

~~~xml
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
    <artifactId>spring-jms-listener-lifecycle</artifactId>
    <version>1.0.0</version>
    <properties>
        <java.version>17</java.version>
    </properties>
    <dependencies>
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
~~~

**`spring-boot-starter-artemis`** provides a **Jakarta JMS ConnectionFactory** for Artemis. Do not separately add Classic 5.x **`activemq-client`** to this demo, avoiding competing ConnectionFactories and dual JMS namespaces on the classpath.

### 4.2. application.yml

~~~yaml
spring:
  application:
    name: inventory-jms-worker
  artemis:
    mode: native
    broker-url: tcp://127.0.0.1:61617

logging:
  level:
    org.springframework.jms.listener: INFO
~~~

Never hardcode broker credentials in YAML. At runtime, supply **`SPRING_ARTEMIS_USER`** and **`SPRING_ARTEMIS_PASSWORD`** via environment variables or a secret manager. Port **61617** is just an example where Artemis exposes a separate host port alongside ActiveMQ Classic; adjust to 61616 or your Docker service DNS as needed.

### 4.3. Application and Listener Factory

File **`src/main/java/lab/messaging/InventoryJmsApplication.java`**:

~~~java
package lab.messaging;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.jms.annotation.EnableJms;

@SpringBootApplication
@EnableJms
public class InventoryJmsApplication {
    public static void main(String[] args) {
        SpringApplication.run(InventoryJmsApplication.class, args);
    }
}
~~~

File **`OrdersListenerConfiguration.java`** in the same package:

~~~java
package lab.messaging;

import jakarta.jms.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jms.config.DefaultJmsListenerContainerFactory;

@Configuration
public class OrdersListenerConfiguration {
    @Bean
    public DefaultJmsListenerContainerFactory ordersListenerFactory(
            ConnectionFactory connectionFactory) {

        DefaultJmsListenerContainerFactory factory =
                new DefaultJmsListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);

        // Do not consume merely because the context just initialized.
        factory.setAutoStartup(false);

        // DMLC scales between 2 and 4 consumers based on demand.
        factory.setConcurrency("2-4");

        // Listener exception triggers JMS transaction rollback.
        factory.setSessionTransacted(true);

        // Attempt to recover connections/resources after infrastructure failure.
        factory.setRecoveryInterval(5_000L);

        // Captures listener processing exceptions;
        // DOES NOT replace DMLC recovery.
        factory.setErrorHandler(t ->
                System.err.println("JMS listener error: " + t));

        return factory;
    }
}
~~~

Each setting has a distinct scope:

| Setting | What It Changes | What It Does Not Do |
| --- | --- | --- |
| **`setAutoStartup(false)`** | Prevents automatic start on context initialization | Will not start if nothing ever calls `start` |
| **`setConcurrency("2-4")`** | DMLC dynamically scales consumer count | Does not throttle request load against DB/APIs |
| **`setSessionTransacted(true)`** | Receive ACK participates in local JMS transaction | Does not create a shared transaction with JDBC/HTTP |
| **`setRecoveryInterval(5000L)`** | Interval for retrying JMS infrastructure recovery on error | Not broker `redelivery-delay` |
| **`setErrorHandler(...)`** | Captures exceptions from listener callbacks | Not a connection recovery hook |

In this example, **`autoStartup=false`** is set on **the factory referenced by the annotation**. If you have multiple listener factories, check each corresponding **`containerFactory`** rather than changing one Boot default property and assuming every listener is paused.

### 4.4. Connection Pooling and Caching Can Mask Recovery

DMLC manages JMS Connections/Sessions/Consumers during reception and recovery. It can work alongside managed ConnectionFactories or framework-supported pools, but verify whether caches/pools **hold onto broken connections** across failovers.

- Never stack **`CachingConnectionFactory` + vendor pool + DMLC caching** without clear ownership.
- With **JTA/XA**, caching/transaction rules differ from local transacted Sessions; never assume **`setSessionTransacted(true)`** merges JDBC + JMS into one transaction.
- Successful ConnectionFactory bean creation **does not prove the broker is online**. Only an actual connection attempt and broker consumer registration prove connectivity.

## 5. `@JmsListener` and Controlling by ID via Registry

File **`OrderPaidListener.java`** (same package):

~~~java
package lab.messaging;

import jakarta.jms.JMSException;
import jakarta.jms.TextMessage;
import org.springframework.jms.annotation.JmsListener;
import org.springframework.stereotype.Component;

@Component
public class OrderPaidListener {

    @JmsListener(
        id = "ordersListener",
        destination = "orders.in",
        containerFactory = "ordersListenerFactory"
    )
    public void onMessage(TextMessage message) throws JMSException {
        String eventId = message.getStringProperty("eventId");
        if (eventId == null || eventId.isBlank()) {
            throw new IllegalArgumentException(
                    "Missing eventId in JMS properties");
        }

        String text = message.getText();
        System.out.println("Processing " + eventId + ": " + text);

        // LAB: no DB/HTTP side effects.
        // PRODUCTION: call idempotent service keyed by eventId
        // and return normally only after side effects are durable.
    }
}
~~~

Because the factory enables **`sessionTransacted=true`**, a **normal return** lets DMLC complete/commit the JMS transaction; an **exception escaping the callback** triggers container rollback per transaction semantics. If you **catch Exception, only log, and return**, the container may treat the message as succeeded and ACK/commit it; never swallow retryable business errors.

File **`OrdersListenerLifecycle.java`** (same package):

~~~java
package lab.messaging;

import java.util.Objects;

import org.springframework.boot.context.event.ApplicationReadyEvent;
import org.springframework.context.event.EventListener;
import org.springframework.jms.config.JmsListenerEndpointRegistry;
import org.springframework.jms.listener.MessageListenerContainer;
import org.springframework.stereotype.Component;

@Component
public class OrdersListenerLifecycle {
    private final JmsListenerEndpointRegistry registry;

    public OrdersListenerLifecycle(
            JmsListenerEndpointRegistry registry) {
        this.registry = registry;
    }

    private MessageListenerContainer listener() {
        return Objects.requireNonNull(
                registry.getListenerContainer("ordersListener"),
                "ordersListener was not registered");
    }

    // Demo chooses to start once Spring Boot is ready.
    @EventListener(ApplicationReadyEvent.class)
    public void onReady() {
        startConsumption();
    }

    public void startConsumption() {
        MessageListenerContainer c = listener();
        if (!c.isRunning()) {
            c.start();
            System.out.println("Start requested for ordersListener");
        }
    }

    public void stopForMaintenance() {
        MessageListenerContainer c = listener();
        if (c.isRunning()) {
            c.stop();
            System.out.println("Stop requested for ordersListener");
        }
    }

    public boolean isStartRequested() {
        return listener().isRunning();
    }
}
~~~

**Design note:** calling **`startConsumption()`** on **`ApplicationReadyEvent`** demonstrates starting after Spring Boot finishes runners. In production, do this **only once business dependencies genuinely meet preconditions**: DB migrations done, secrets/config ready, downstream healthy. If consumer activation requires operator approval, omit **`@EventListener`** and trigger start via an **authenticated, authorized, audited** operational control; never expose a public HTTP endpoint allowing anyone to toggle start/stop.

### When to Stop One Listener vs. the Whole Registry

~~~java
// Control only the listener with a specific id:
registry.getListenerContainer("ordersListener").stop();
registry.getListenerContainer("ordersListener").start();

// Control all listener containers managed by the registry:
registry.stop();
registry.start();
~~~

These are illustrative calls inside a component holding a reference to **`registry`**. Stopping the entire registry affects other listeners too, including other critical queues. Prefer explicit IDs to keep maintenance narrowly scoped.

**`registry.getListenerContainer(id)`** can return `null` if the ID is misspelled, annotations were not registered, or factory/scanning configuration failed. That is why the example uses a null-check or helper **`listener()`**.

### Start Does Not Mean Connected Successfully

Immediately after **`c.start()`**, **`c.isRunning()`** can return true even while DMLC is still failing to create a Session/Consumer because the broker is down. Always check **consumer count** on the queue, connection logs, and processing progress rather than reporting readiness based solely on `isRunning`.


## 6. Recovery After Broker Disconnection: What Does DMLC Do?

When an Artemis/Classic broker restarts, TCP drops, failover triggers, or consumer resources become invalid, **`DefaultMessageListenerContainer`** enters its recovery loop: attempting to recreate the connection, session, and consumer, then resuming receives once the broker is available.

Model:

~~~mermaid
sequenceDiagram
    autonumber
    participant L as DMLC listener container
    participant CF as ConnectionFactory
    participant B as Artemis broker
    participant OPS as Operations

    L->>CF: Create Connection/Session/Consumer
    CF->>B: Connect + subscribe/consume
    B-->>L: Consumer registered
    B--xL: Broker restarts, connection lost
    L->>L: Record infrastructure error, discard stale resources
    loop Recovery attempt, e.g. every 5 seconds
        L->>CF: Attempt to recreate JMS resources
        CF->>B: Reconnect
        alt Broker not ready yet
            B--xCF: Connect fails
            L->>OPS: Recovery log/metric
        else Broker ready
            B-->>L: Consumer registration succeeds
        end
    end
    L->>B: Resume receiving
~~~

**`setRecoveryInterval(5_000L)`** sets DMLC's fixed recovery wait in milliseconds. It **does not** dictate how long the broker waits before redelivering a failed business message. Nor does it guarantee a successful receive every five seconds: a single attempt can take longer due to DNS, socket timeouts, authentication, or provider failover.

### Distinguish Recoverable From Non-Recoverable Failures

| Cause | What DMLC Can Do | What Operators / App Must Fix |
| --- | --- | --- |
| Controlled broker restart | Attempt to recreate JMS resources and consumers | Ensure broker returns with valid queues, permissions, storage |
| TCP reset / brief network partition | Attempt recovery or rely on provider reconnect | Check DNS, TLS, firewalls, idle timeouts |
| Artemis/Classic HA failover | Resume after provider/broker and DMLC recover | Verify failover URI/topology and transaction outcomes |
| Wrong username/password | Keeps looping on authentication errors | Fix credentials/secrets and ensure factory reloads new secrets |
| Expired TLS certificate | Recovery keeps failing | Update trust/key material and reload per client rules |
| Deleted destination or missing consume permission | May connect yet fail consumer creation | Restore queue/subscription and authorization |
| Handler throws `IllegalStateException` | Transacted session can roll back message | Fix business logic, idempotency, bounded retry/DLQ; not a reconnect loop |
| Consumer-side DB/API unavailable | Broker connection may remain completely healthy | Throttle, circuit-break, or stop intake per SLA |

**`ErrorHandler` is not a recovery manager.** Listener `ErrorHandler` mainly captures exceptions from callbacks; it does not renew certificates, create DLQs, or inspect broker-broken sessions. Conversely, connectivity failures appear in DMLC/provider logs even when **`@JmsListener`** is never invoked once.

### Recovery Interval or BackOff?

DMLC supports **`recoveryInterval`** and, in compatible Spring Framework releases, **`BackOff`** configuration to pace recovery attempts. In the lab, a fixed 5-second interval is easy to observe. With many production replicas, use backoff/jitter to avoid a thundering herd of reconnects when a broker comes back up.

Never set **`recoveryInterval`** so low that hundreds of replicas reconnect every second, causing auth/log/connection storms. Conversely, an overly long interval stretches recovery time past your SLO.

### JMS Provider Failover and Spring Recovery Are Two Layers

The Artemis client or Classic failover transport can itself attempt reconnects to an alternate broker. DMLC also has recovery logic when JMS resources fail. When combining them:

- The provider needs clear **connection timeout, topology, and failover/retry** settings.
- DMLC needs a strategy to **recreate/refresh resources** after errors the provider cannot hide.
- Do not let both layers hold broken resources indefinitely without raising operational alerts.
- Any **in-flight JMS transaction** during a disconnect may roll back or leave its commit outcome indeterminate; reconnecting never proves an ACK succeeded.
- A recovered consumer can receive **redelivered messages**. Therefore business handlers must be idempotent by **`eventId`**, regardless of how smoothly connection recovery works.

## 7. Listener Transactions, Exceptions, and Redeliveries After Recovery

With **`setSessionTransacted(true)`**, each listener message execution runs inside a DMLC-managed local JMS transaction. Spring commits the JMS transaction when the handler returns normally, whereas an exception escaping the handler triggers container error handling / rollback semantics.

~~~mermaid
flowchart TD
    M["Broker delivers event E1"] --> H["@JmsListener handler"]
    H --> DB{"Business side effect"}
    DB -->|Uncommitted error| ERR["Throw exception"]
    ERR --> RB["DMLC rolls back JMS transaction"]
    RB --> RETRY["Broker redelivery policy"]
    DB -->|Committed/idempotent| ACK["Handler returns normally"]
    ACK --> COMMIT["DMLC commits JMS session"]
    COMMIT --> X{"Connection lost right at commit?"}
    X -->|No| DONE["Broker ACK confirmed"]
    X -->|Yes| UNKNOWN["ACK outcome may be UNKNOWN"]
    UNKNOWN --> RETRY
~~~

The **UNKNOWN** branch indicates the message **may** be redelivered, not that the broker is guaranteed to redeliver. The broker may have committed the ACK while the response packet was lost. To prevent applying side effects twice:

~~~text
BEGIN DB TRANSACTION
    INSERT processed_events(consumer_name, event_id)
    IF new:
        apply side effect inside the SAME DB transaction
    ELSE:
        skip side effect
COMMIT DB TRANSACTION

Handler returns normally
DMLC commits JMS transaction
~~~

In a PostgreSQL transaction, enforce a unique constraint on **`(consumer_name, event_id)`**. If the DB commits and the JMS connection drops before ACK, redelivery detects the event was already processed and simply acknowledges JMS.

**Never use `JMSRedelivered` or `JMSMessageID` alone as a business idempotency key**: a producer retrying after an UNKNOWN commit outcome can send a brand-new JMS message with a different `JMSMessageID` yet the same `eventId`.

### Why Swallowing Exceptions Is Dangerous

~~~java
@JmsListener(
    id = "badListener",
    destination = "orders.in",
    containerFactory = "ordersListenerFactory"
)
public void wrong(TextMessage message) {
    try {
        callInventoryApi(message);
    } catch (Exception failure) {
        System.err.println(failure);
        // Wrong: returns normally even though downstream never processed.
    }
}
~~~

This is an **anti-pattern illustration**, not code to add to the lab; `callInventoryApi` is a hypothetical call. In a transacted Session, returning normally leads to a JMS commit and loses the chance to retry that message. You must **throw** retryable errors or apply an explicit completion policy.

**Conversely, never retry every error forever.** Payloads missing required fields or violating contracts belong in quarantine/DLQ after bounded attempts; a global downstream outage calls for **stopping intake / circuit breaking** rather than exhausting attempts on valid messages into the DLQ.

## 8. Controlled Stopping: Stop, Drain, and Shutdown Are Distinct

During rolling deployments, secret rotation, or DB/broker maintenance, the goals are:

1. Prevent **receiving new work**.
2. Give running tasks a **chance to complete** within the shutdown budget.
3. Never ACK a message before its side effects are committed.
4. Release JMS resources per lifecycle so the broker can redeliver unfinished messages.

### `stop()` Does Not Mean "Drain Complete"

**`MessageListenerContainer.stop()`** asks the container to stop per its implementation mechanics. Running callbacks, receive timeouts, and in-flight transactions mean stopping is not instantaneous. With Spring versions/containers providing **`SmartLifecycle.stop(Runnable)`**, shutdown callbacks help coordinate completion; never call `stop()` and assume every handler finished within one millisecond.

A shutdown sequence:

~~~text
Kubernetes/Operator requests scale-down / termination
    ↓
HTTP readiness (if present) flips NOT_READY per policy
    ↓
Stop JMS intake via container.stop()
    ↓
Wait for active handlers to finish within shutdown budget
    ↓
Verify in-flight, commit/rollback, metrics
    ↓
Spring ApplicationContext shuts down; resources destroyed
    ↓
Other consumer replicas can receive any unacked messages
~~~

When the shutdown budget expires, the process may be killed before ACK. In that event, **at-least-once/redelivery + idempotency** keeps business state accurate. Never promise graceful shutdown will finish every message if pods have short deadlines or slow downstreams.

### Distinct Operations

| Operation | Scope | Can It Restart via `start()`? |
| --- | --- | --- |
| **`listenerContainer.stop()`** | Stops the specified container | Usually yes, while context/container remain alive |
| **`listenerContainer.start()`** | Requests container to resume consumer lifecycle | Yes, though it may still be recovering |
| **`registry.stop()`** | Pauses all listener containers in the registry | Usually yes, while registry remains live |
| **`context.close()/destroy()`** | Terminates ApplicationContext and destroys resources | Do not call `start()` on destroyed beans as if the app were running |
| **`broker restart`** | JMS infrastructure, affects all clients | DMLC can recover if still requested to run |
| **`Spring app restart`** | Entire JVM/context | Rebuilds beans and containers per `autoStartup`/gates |

**Risk point:** stopping a listener and restarting an app configured with **`autoStartup=false`** before the start gate triggers leaves the consumer offline even when the broker is healthy. Runbooks must state what re-opens intake.

### Avoid Stopping a Shared ConnectionFactory Before Listeners

If a ConnectionFactory/pool serves multiple JMS listeners and `JmsTemplate`, closing the pool prematurely can sever in-flight transactions. Let Spring manage lifecycle/shutdown ordering. With custom resource managers, enforce **stop listeners → drain in-flight → close shared connection/pool**; never call `close()` directly on a Connection owned by DMLC.


## 9. Artemis vs. Classic: Spring Recovery Is One Layer, Transport Is Another

**`DefaultMessageListenerContainer`** handles consumer lifecycle and tries to recover when JMS infrastructure fails. Meanwhile, the **broker's `ConnectionFactory`/client** determines connection setup, socket timeouts, authentication, failover URI/topology, and broken-session handling.

| Aspect | Artemis with Jakarta Client / Spring Boot 3 | ActiveMQ Classic with Compatible Client |
| --- | --- | --- |
| ConnectionFactory | Can use **`spring-boot-starter-artemis`** | Choose matching Classic client/starter and JMS namespace |
| `@JmsListener` and DMLC | Managed by Spring | Managed by Spring |
| Recovery interval | Configured on Spring DMLC | Configured on Spring DMLC |
| Transport reconnect | Artemis client/topology/HA policy | Classic failover transport URI/policy |
| Broker destinations | Address + queue, ANYCAST/MULTICAST | Queues/topics and destination policies |
| Commit on link drop | Possible redelivery or uncertain commit outcome | Same duplicate protection needed; no exactly-once promise |
| Survival across restarts | Persistent + durable queue/subscription + journal | Persistent + durable destination/subscription + persistence adapter |

Classic 5.x supports URIs like **`failover:(tcp://broker-a:61616,tcp://broker-b:61616)`** with the matching Classic client. **Never copy that URI onto Artemis** expecting both clients to interpret it identically. Artemis uses its own reconnect/HA configuration, and client auto-reconnect never eliminates the possibility of an in-flight transaction having an **UNKNOWN** outcome.

~~~text
ConnectionFactory / broker transport
   → TCP/TLS/authentication, retry/failover

Spring DMLC
   → start/stop, recreate Session/Consumer, recovery

@JmsListener handler
   → parsing, business transaction, idempotency

Broker policy
   → redelivery-delay, DLQ, expiry

Operations
   → queues/storage, secret rotation, alerts, SLOs
~~~

If handlers throw because a DB is temporarily overloaded, DMLC is not a DB rate limiter. You can **intentionally stop intake**, lower concurrency, or use a circuit breaker. On recovery, provide a clear **`start()`** trigger and verify consumers actually re-registered on the broker.

## 10. Observability: `isRunning`, Consumer Count, and Business Progress

### 10.1. Minimum Signals

| Source | Signal | What to Conclude |
| --- | --- | --- |
| Spring registry | **`getListenerContainerIds()`** | Which annotation-based listeners are registered |
| Spring container | **`isRunning()`** | Whether start was requested or stopped |
| Spring JMS logs | Recovery attempts / connection exceptions | Whether it is trying to recreate JMS resources |
| Broker logs | Connections, authentication, and consumer registration | Whether usable consumers exist on the right destination |
| Broker management | Consumer count, delivering, pending | Whether backlog exists and consumers are attached |
| Application metrics | Handler success/error, latency, commit outcomes | Whether business work is progressing |
| Reliability | Oldest message age, redeliveries, DLQ | Whether messages are stuck or retrying abnormally |
| Downstream | Pool saturation, 429/503, timeouts | Whether bottlenecks lie beyond the consumer |

Snippet inspecting listeners in the registry:

~~~java
for (String id : registry.getListenerContainerIds()) {
    MessageListenerContainer container =
            registry.getListenerContainer(id);
    System.out.printf("id=%s, running=%s%n",
            id, container != null && container.isRunning());
}
~~~

**`isRunning()` is only a lifecycle signal**, insufficient on its own for readiness decisions:

~~~text
A. running=false, consumerCount=0
   → intentional stop or start never called

B. running=true, consumerCount=0
   → possible recovery loop, bad credentials, or missing queue/binding

C. running=true, consumerCount>0, ACK rate=0
   → either queue is empty OR handler is stuck

D. running=true, consumerCount>0, backlog age shrinking
   → stronger evidence of real progress
~~~

For C, check whether the queue actually has messages. An idle consumer on an empty queue is not broken.

### 10.2. Distinguishing Liveness, Readiness, and JMS Consumption

During brief broker outages, the JVM can stay healthy waiting for DMLC to recover. Making a **liveness probe** strictly depend on the broker causes Kubernetes to restart pods repeatedly, amplifying reconnect storms. Separate them:

- **Liveness**: the process is alive and not deadlocked.
- **Readiness**: whether the app should accept new traffic per policy.
- **JMS consumption**: whether the container is allowed to consume, broker consumers exist, and business progress is occurring.

**`HTTP readiness=false` does not automatically stop `@JmsListener`.** If intake must halt while the Inventory API is down, invoke **`container.stop()`** or another intake-throttling mechanism; Kubernetes stopping HTTP routing does not stop the JMS broker from dispatching.

### 10.3. Watch Out for Connection Pooling

A probe opening its own connection might succeed while the listener is still recovering an old Session, or vice versa. With pooling/caching, monitor **the listener itself** via registry ID, broker consumer count, handler progress, and logs rather than just pinging the broker.

## 11. Demo: Publishing Before the Listener Starts

`OrdersListenerConfiguration.java` sets **`autoStartup=false`** and **`OrdersListenerLifecycle.onReady()`** starts only on **`ApplicationReadyEvent`**. To observe messages waiting prior to Ready, use an **`ApplicationRunner`** active only under the `demo` profile.

File **`DemoPublisher.java`** in the same package:

~~~java
package lab.messaging;

import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;
import org.springframework.jms.core.JmsTemplate;

@Configuration
@Profile("demo")
public class DemoPublisher {
    @Bean
    ApplicationRunner sendDemoOrder(JmsTemplate jmsTemplate) {
        return args -> jmsTemplate.convertAndSend(
                "orders.in",
                "OrderPaid:ORD-1001",
                message -> {
                    message.setStringProperty(
                            "eventId", "payment-ORD-1001-demo");
                    return message;
                });
    }
}
~~~

**`ApplicationRunner`** executes during startup before **`ApplicationReadyEvent`**. With `autoStartup=false`, the listener does not immediately consume right after the runner sends. Once Ready fires and the gate calls `start`, the listener consumes the queued event.

**Condition:** The broker must be up when using the `demo` profile because `ApplicationRunner` sends immediately. If the broker is down at startup, the runner can fail startup **before `ApplicationReadyEvent`**; for broker-down-at-start tests, run **without the `demo` profile**.

### 11.1. Startup Command

~~~powershell
$env:SPRING_ARTEMIS_USER = "artemis_app"
$env:SPRING_ARTEMIS_PASSWORD = "<your-artemis-password>"

mvn spring-boot:run "-Dspring-boot.run.profiles=demo"
~~~

The Artemis broker needs an ANYCAST queue **`orders.in`** (or auto-create allowed) with send/consume permissions. Update the URL in `application.yml` if the broker does not expose port 61617 on the host. These are instructional commands, **not executed during authoring of this document**.

Expected logical sequence:

~~~text
ApplicationRunner sends OrderPaid
ApplicationReadyEvent is published
OrdersListenerLifecycle requests start
Broker registers consumer on orders.in
OrderPaidListener receives message and logs
DMLC commits JMS upon normal callback return
~~~

Actual console lines across threads may interleave; do not validate solely by log order. **The demo handler only logs with no side effects**; in production, replace it with an idempotent service keyed by `eventId`.


## 12. Broker Outage Lab: Stop, Recovery, and Restart

Test on an **isolated lab broker and queue**, never cutting production links. If Docker Compose defines the Artemis service as **`artemis`**, you can run:

~~~powershell
docker compose stop artemis
docker compose start artemis
~~~

Substitute your service name. **Never run `docker compose down -v`** during persistence/recovery tests: that deletes volumes and wipes data.

### A. Broker Goes Down After Listener Starts

1. Start Spring Boot and verify **`ordersListener`** started and the broker consumer count on **`orders.in`** is greater than 0.
2. Stop Artemis. Watch DMLC/provider logs: connection failures and recovery attempts appear.
3. **`isRunning()` can stay `true`** while the broker is offline. That shows the container was asked to run, not that a consumer is connected.
4. Start Artemis again with the same queue/storage. Wait for DMLC to recreate consumers; check consumer count and message flow.
5. Send a new message with a **unique `eventId`** and verify the handler resumes receiving and committing. Any messages unacked before the outage may redeliver.

**PASS** when the listener recovers without a JVM restart, the broker shows real consumers, messages process cleanly, and nothing ACKs wrongly. Not PASS if you only see **`isRunning=true`**.

### B. Broker Is Down Before Spring Boot Starts

1. Stop the broker.
2. Start the app **without the `demo` profile**, since a JMS-sending `ApplicationRunner` would fail startup when the broker is offline.
3. Observe whether the context initializes; behavior depends on the `ConnectionFactory`, fail-fast settings, and startup beans.
4. If the app starts, the gate calls `start`; DMLC enters its recovery loop until the broker returns.
5. Start the broker and verify consumer registration and a test event ACK.

**Never promise every Boot configuration starts up cleanly when the broker is down.** If the app fails before `ApplicationReadyEvent`, inspect early-connecting beans, auth/TLS, `ApplicationRunner`s, migrations, and connection factories/providers rather than blaming DMLC without evidence.

### C. Stop Listener Without Stopping the Broker

Inside an authenticated/authorized internal admin component:

~~~java
lifecycle.stopForMaintenance();
// Once downstream is ready:
lifecycle.startConsumption();
~~~

While stopped, producers can still send to the durable queue and backlog grows. After starting, the consumer resumes reading. Never call stop/start in a loop as a manual reconnect mechanism; DMLC already has a recovery loop for infrastructure errors.

### D. Connection Lost Right at JMS Commit

If the DB committed side effects yet the **JMS commit** response was lost, the broker may or may not have ACKed. After recovery, the consumer **may** receive the message again. An inbox/idempotency check by `eventId` protects the outcome. Cutting TCP at random does not reliably hit the lost-commit-response branch; use proper fault injection/tracing.

| Milestone | `isRunning` | Broker Consumer | Key Evidence |
| --- | --- | --- | --- |
| `autoStartup=false`, before start | `false` | 0 | No consumption |
| `start` called, broker online | `true` | Consumer present | Active processing and ACKs |
| Broker offline | Can remain `true` | No active consumers | Recovery logs, no false ACKs |
| Broker returns | `true` | Re-registered | New/eligible old messages consumed |
| Operator stop | `false` once stopped | Drops to 0 per lifecycle | No new work accepted |
| App context destroyed | Container no longer alive | No consumer from this JVM | Unacked messages may redeliver |

The milestone labels in this table are operational descriptions; Spring does not expose an enum with these exact words. With concurrency > 1, consumer counts can fluctuate during recovery, so observe over a time window.

## 13. Diagnosing Lifecycle and Recovery by Symptom

| Symptom | Common Cause | Check Step |
| --- | --- | --- |
| App healthy yet queue never drains | `autoStartup=false`, gate never called start | Registry IDs, `isRunning`, `ApplicationReadyEvent` |
| Called start yet consumer count = 0 | Recovering, wrong URL/queue, auth, TLS | DMLC logs and broker management |
| Registry cannot find listener id | Annotation not scanned or different id | `@EnableJms`, component scan, `getListenerContainerIds()` |
| Broker back up yet listener hasn't returned | Provider/connection cache bug, retry timeout | Recovery logs, pool, TCP/auth, consumer registration |
| Handler errors yet message vanishes | Caught/logged exception then returned | `sessionTransacted`, exception path |
| Message applied twice in business DB | Uncertain JMS ACK outcome | Inbox/unique key by `eventId` |
| App takes a long time to stop | Handler waiting on DB/HTTP, receive timeout | In-flight count, thread dump, shutdown budget |
| Pod restarts continuously during broker outage | Liveness tied to broker | Separate liveness from readiness |
| Pausing one queue stops multiple queues | Called global `registry.stop()` | Use `getListenerContainer(id).stop()` |
| Credentials rotated yet auth keeps failing | Factory cached old secret | Controlled factory/session reload/recreation |
| Consumer overloaded after reconnect | Backlog burst, excessive concurrency | Downstream quotas, rate limiting, consumer settings |

DMLC recovers automatically from **recoverable** connectivity glitches, yet retries cannot fix permanent misconfigurations such as unauthorized users, expired passwords, or untrusted TLS certificates. Alert when recovery exceeds your SLO, diagnose root cause, and fix configuration; endless pod restarts will not help if secrets or authorization remain broken.

With multiple listeners such as **`ordersListener`**, **`paymentsListener`**, and **`auditListener`**, assign clear IDs and container factories and control each group by its dependencies. `SmartLifecycle` phases order relative startup/shutdown, yet do not replace checking readiness of external DBs/APIs outside the JVM.

## 14. Pre-Production Acceptance Checklist

| Question | What Must Be Proven |
| --- | --- |
| Who creates the listener container? | `@JmsListener`, endpoint registry, and matching factory |
| When does the listener start? | `autoStartup`/explicit gate defined and triggered reliably |
| Is running confused with connected? | Verified broker consumer count and processing progress |
| Does it recover across broker restarts? | DMLC recreates Session/Consumer in lab tests |
| Is recovery retry pacing safe? | Interval/backoff prevents storms and triggers alerts |
| Does failover transport match the provider? | Artemis/Classic client, URI, and namespace are unmixed |
| Is `ErrorHandler` mistaken for reconnect? | No; callback errors separated from connection errors |
| What do handler exceptions do? | Roll back JMS when transacted; never swallowed |
| What if DB commits yet JMS ACK is UNKNOWN? | Idempotency by `eventId`, safe redelivery |
| Does stopping drop messages? | ACK after side effects, durable queues, proper retry |
| Can shutdown drain cleanly? | Budget/timeouts and in-flight work verified |
| Are liveness and readiness separated? | Short broker outage causes no useless restart loop |
| Are start/recovery observed? | Registry state + broker consumers + ACKs/backlog/logs |
| Who can start/stop in production? | Authenticated, authorized, audited operator/admin |

**Conclusion:** managing listener containers in Spring JMS means managing **a consumer process with its own lifecycle**, not merely instantiating a `ConnectionFactory`. **`autoStartup`, `start`, and `stop`** govern when the listener may consume; **`DefaultMessageListenerContainer` recovery** recreates connections/sessions/consumers across broker disruptions; and **transactions, idempotency, and shutdown policies** protect business integrity when failures hit mid-flight. Across ActiveMQ Artemis and Classic, sign-off must rest on **registered broker consumers, receive/ACK progress, and accurate side effects**—never just **`isRunning()` returning true**.

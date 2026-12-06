# Configuring Multiple Brokers or Multiple ConnectionFactories in One Application

> **Chapter:** Spring Boot  
> **Scope:** Spring Boot 3.x, Spring JMS/Jakarta Messaging, and ActiveMQ Classic/Artemis. The main implementation example uses **two independent Artemis brokers**; Classic integration is explained separately to avoid mixing JMS APIs or wire protocols.

A service might receive **OrderCreated** from an Orders broker and then send a **ChargePayment** command to a Billing broker. If the application relies on a single default **JmsTemplate**, or a listener does not specify a ConnectionFactory, it is easy to send to the wrong broker when both sides share queue names. Worse, if Billing receives the command while Orders has not yet committed its ACK, a crash can cause the command to be sent again.

This article addresses three practical problems: **identifying each broker with a dedicated group of beans**, **binding the right producers and listeners to each group**, and **managing errors/transactions across the two-broker boundary**. There is no need to review all of JMS; examples use only the APIs needed to configure multiple connection sources.

## 1. Framing the problem: multiple brokers, multiple factories, or multiple queues?

| Scenario | Separate ConnectionFactory needed? | Rationale |
|---|---|---|
| Orders and Billing are two independent Artemis brokers | **Yes** | URLs, credentials, connection lifecycles, and failure domains differ |
| One ActiveMQ Classic and one Artemis | **Yes** | Each broker requires its matching client and protocol |
| One broker, two JMS Queues, same account | **Usually no** | One factory and JmsTemplate can send to multiple destinations |
| One broker with two distinct accounts/permissions | **Possibly** | Separates security principals and pool/timeouts |
| One logical broker with active/backup HA | **Not necessarily** | Use the client's failover/HA mechanism rather than treating two nodes as two business brokers |
| One broker with both queues and topics | **Usually no** | Can separate JmsTemplate and listener containers by `pubSubDomain` while sharing the ConnectionFactory |
| Brokers added/removed dynamically across many tenants | **May need a dynamic registry** | Two static beans cannot satisfy dynamic lifecycles and isolation |

**ConnectionFactory determines which broker you connect to.** A JMS Destination named **orders.events.v1** carries no host information; two brokers can host identically named queues completely independently.

~~~mermaid
flowchart LR
    APP["Spring Boot service"]
    APP --> OC["ordersConnectionFactory"]
    APP --> BC["billingConnectionFactory"]
    OC --> OB["Orders Artemis<br/>orders.events.v1"]
    BC --> BB["Billing Artemis<br/>billing.commands.v1"]
~~~

Recommended naming convention:

~~~text
Orders side:
    ordersConnectionFactory
    ordersJmsTemplate
    ordersListenerContainerFactory
    orders credentials + health + DLQ

Billing side:
    billingConnectionFactory
    billingJmsTemplate
    billingListenerContainerFactory
    billing credentials + health + DLQ
~~~

If Billing only receives messages from the application without any `@JmsListener` on the application side, `billingListenerContainerFactory` may be omitted. The rule is to **declare the resources actually needed and name them explicitly**, rather than duplicating beans just for diagram symmetry.

## 2. What Spring Boot auto-configuration does not do automatically

Spring Boot provides convenient JMS auto-configuration for **one default ConnectionFactory**. When working with multiple brokers:

- Properties under **spring.artemis.*** or **spring.activemq.*** typically serve the single auto-configured factory; they **do not automatically generate both Orders and Billing factories**.
- Once an application declares multiple **jakarta.jms.ConnectionFactory** beans of the same type, injection without **@Qualifier** can throw **NoUniqueBeanDefinitionException**.
- Auto-configuration may **back off** when user-defined beans of the same type exist. Therefore, never assume Boot will still create an implicit JmsTemplate or listener factory.
- **@Primary** only designates a default bean for unqualified injections. It does not magically route every listener to the right broker by destination name.
- **@JmsListener** without an explicit **containerFactory** typically looks for a default factory named **jmsListenerContainerFactory**; if missing, startup can fail; if pointing to the wrong broker, the bug is much harder to spot.

**Explicit strategy:** declare two ConnectionFactories, two JmsTemplates, and two listener container factories; keep application configuration under **app.messaging.orders** and **app.messaging.billing**.

### 2.1. Do not mix javax.jms with jakarta.jms

| Stack | Namespace | Condition |
|---|---|---|
| Spring Boot 3.x / Spring Framework 6 | **jakarta.jms** | Client must implement Jakarta Messaging |
| Spring Boot 2.x / Spring Framework 5 | **javax.jms** | Use clients from the matching `javax` generation |
| Artemis Jakarta client in Boot 3 | **jakarta.jms** | Compatible Core protocol acceptor/client |
| Classic in Boot 3 | **jakarta.jms** | Needs a Classic client with Jakarta support compatible with the broker version |

The two namespaces are not aliases for the same Java types. Never force-cast a **javax.jms.ConnectionFactory** into Spring JMS 6. If integrating both Classic and Artemis, choose matching dependencies and inspect the classpath before startup.

## 3. Two Artemis brokers: dependencies and application.yml

Assume the lab environment has two separate Artemis instances:

~~~text
Orders  → tcp://127.0.0.1:61616 → queue lab.orders.events.v1
Billing → tcp://127.0.0.1:61626 → queue lab.billing.commands.v1
~~~

These two ports are **examples**. Each broker must have a matching Core acceptor, corresponding ANYCAST queue, user with send/consume permissions, and its own redelivery/DLQ policies.

### 3.1. Maven dependencies under Spring Boot 3 BOM/parent

~~~xml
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
~~~

The Artemis starter supplies Spring JMS and the Artemis Jakarta client matching Boot's BOM. Actuator is not required for send/receive, though it helps operations; **per-broker health checks must be configured actively**, rather than assuming a single health `UP` means both brokers are healthy.

### 3.2. Custom properties for both brokers

~~~yaml
app:
  messaging:
    orders:
      broker-url: "${ORDERS_MQ_URL:tcp://127.0.0.1:61616}"
      username: "${ORDERS_MQ_USER}"
      password: "${ORDERS_MQ_PASSWORD}"
      queue: "lab.orders.events.v1"
    billing:
      broker-url: "${BILLING_MQ_URL:tcp://127.0.0.1:61626}"
      username: "${BILLING_MQ_USER}"
      password: "${BILLING_MQ_PASSWORD}"
      queue: "lab.billing.commands.v1"
~~~

**Attention:** never commit real passwords into YAML. Neither password has a fallback; production must supply them via a secret manager/environment. The example URIs are unencrypted and fit only local labs; production requires TLS, hostname/certificate verification, and separate secrets per broker.

These custom properties are read by the Java configuration in the next section. Changing **spring.artemis.broker-url** without updating **app.messaging.orders.broker-url** will **not** alter the URL built by this example's custom configuration.

### 3.3. Binding properties to a record

File **BrokerTopology.java**:

~~~java
package com.example.multijms;

import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "app.messaging")
public record BrokerTopology(Broker orders, Broker billing) {

    public record Broker(
            String brokerUrl,
            String username,
            String password,
            String queue) {
    }
}
~~~

Spring Boot 3 supports constructor binding for records per `ConfigurationProperties` rules. In production, add Bean Validation (**@NotBlank**, `@Validated`, and the validation dependency) or custom validation to catch missing URL, username, password, or queue **at startup**, rather than failing when the first event arrives.

## 4. Declaring ConnectionFactories, templates, and listener factories

File **BrokerJmsConfiguration.java**:

~~~java
package com.example.multijms;

import jakarta.jms.ConnectionFactory;

import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jms.annotation.EnableJms;
import org.springframework.jms.config.DefaultJmsListenerContainerFactory;
import org.springframework.jms.core.JmsTemplate;

@Configuration
@EnableJms
@EnableConfigurationProperties(BrokerTopology.class)
public class BrokerJmsConfiguration {

    @Bean("ordersConnectionFactory")
    public ConnectionFactory ordersConnectionFactory(
            BrokerTopology topology) {
        var p = topology.orders();
        return new ActiveMQConnectionFactory(
            p.brokerUrl(), p.username(), p.password());
    }

    @Bean("billingConnectionFactory")
    public ConnectionFactory billingConnectionFactory(
            BrokerTopology topology) {
        var p = topology.billing();
        return new ActiveMQConnectionFactory(
            p.brokerUrl(), p.username(), p.password());
    }

    @Bean("ordersJmsTemplate")
    public JmsTemplate ordersJmsTemplate(
            @Qualifier("ordersConnectionFactory")
            ConnectionFactory connectionFactory) {
        return queueTemplate(connectionFactory);
    }

    @Bean("billingJmsTemplate")
    public JmsTemplate billingJmsTemplate(
            @Qualifier("billingConnectionFactory")
            ConnectionFactory connectionFactory) {
        return queueTemplate(connectionFactory);
    }

    @Bean("ordersListenerContainerFactory")
    public DefaultJmsListenerContainerFactory ordersListeners(
            @Qualifier("ordersConnectionFactory")
            ConnectionFactory connectionFactory) {

        var factory = queueListenerFactory(connectionFactory);
        factory.setConcurrency("1-3");
        return factory;
    }

    @Bean("billingListenerContainerFactory")
    public DefaultJmsListenerContainerFactory billingListeners(
            @Qualifier("billingConnectionFactory")
            ConnectionFactory connectionFactory) {

        var factory = queueListenerFactory(connectionFactory);
        factory.setConcurrency("1-2");
        return factory;
    }

    private static JmsTemplate queueTemplate(
            ConnectionFactory connectionFactory) {

        JmsTemplate template = new JmsTemplate(connectionFactory);
        template.setPubSubDomain(false);
        template.setSessionTransacted(true);
        return template;
    }

    private static DefaultJmsListenerContainerFactory
            queueListenerFactory(ConnectionFactory connectionFactory) {

        var factory = new DefaultJmsListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setPubSubDomain(false);
        factory.setSessionTransacted(true);
        return factory;
    }
}
~~~

### 4.1. Why omit @Primary in the example?

When two ConnectionFactories/JmsTemplates are peers, there is no safe default broker. **@Primary** can hide an injection mistake: a service intending to send to Billing forgets its qualifier and quietly sends to Orders. To force developers to specify boundaries explicitly, this article **omits @Primary**.

If a library genuinely requires a default ConnectionFactory, you may designate `@Primary` deliberately with a documented scope; all business listeners should still specify an explicit **containerFactory**.

### 4.2. Two local JMS transactions are two separate resources

**setSessionTransacted(true)** on a listener container ensures message receipt from **that factory's broker** commits or rolls back with the callback. **setSessionTransacted(true)** on `JmsTemplate` gives template sends an appropriate local JMS transaction. Two local transactions **do not merge into a distributed transaction** when their factories target two independent brokers.

Additionally, **setConcurrency("1-3")** can spin up multiple sessions/consumers. Do not promise strict global queue ordering when callbacks run concurrently. If processing requires ordering by `orderId` or `paymentAttemptId`, design partitioning/serialization and idempotency accordingly.

### 4.3. When is additional configuration needed?

The pattern above uses queues and `String`/`TextMessage`. If the application uses topics, configure **pubSubDomain=true** on the corresponding template/container. If parsing JSON straight into objects, install a controlled **MessageConverter** on **both the right template and the right listener factory**; a converter attached to Orders does not automatically apply to Billing.

## 5. Sending to the right broker via qualified JmsTemplate

File **OrderEventPublisher.java**:

~~~java
package com.example.multijms;

import java.util.UUID;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.jms.core.JmsTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderEventPublisher {
    private final JmsTemplate ordersTemplate;
    private final BrokerTopology topology;

    public OrderEventPublisher(
            @Qualifier("ordersJmsTemplate") JmsTemplate ordersTemplate,
            BrokerTopology topology) {
        this.ordersTemplate = ordersTemplate;
        this.topology = topology;
    }

    public String publishDemoOrderEvent(String jsonPayload) {
        String eventId = UUID.randomUUID().toString();

        ordersTemplate.convertAndSend(
            topology.orders().queue(),
            jsonPayload,
            message -> {
                message.setStringProperty("eventId", eventId);
                return message;
            }
        );

        return eventId;
    }
}
~~~

**`JmsTemplate` is a configured bean meant to be called across services/threads in the Spring model;** never share a raw **jakarta.jms.Session** across threads. The destination string passed to **convertAndSend** resolves to the queue **on the broker bound to `ordersTemplate` via its ConnectionFactory**.

The example generates `eventId` for a demo event. In production, when retrying after a timeout, you must **reuse the persisted `eventId`** (from an outbox or business source of truth). Calling this method again and generating a fresh UUID for the same logical event breaks idempotency.

## 6. Binding @JmsListener to the right broker via containerFactory

~~~mermaid
sequenceDiagram
    participant P as OrderEventPublisher
    participant O as Orders broker
    participant L as Orders listener
    participant T as Billing JmsTemplate
    participant B as Billing broker
    P->>O: Send OrderCreated(eventId=evt-42)
    O->>L: Deliver evt-42
    L->>T: convertAndSend bill-evt-42
    T->>B: Send command to Billing
    B-->>T: Billing local TX commit
    T-->>L: Return
    L->>O: Orders listener local TX commit
~~~

### 6.1. Orders listener forwarding to Billing

File **OrdersToBillingBridge.java**:

~~~java
package com.example.multijms;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.jms.annotation.JmsListener;
import org.springframework.jms.core.JmsTemplate;
import org.springframework.messaging.handler.annotation.Header;
import org.springframework.stereotype.Component;

@Component
public class OrdersToBillingBridge {
    private final JmsTemplate billingTemplate;
    private final BrokerTopology topology;

    public OrdersToBillingBridge(
            @Qualifier("billingJmsTemplate") JmsTemplate billingTemplate,
            BrokerTopology topology) {
        this.billingTemplate = billingTemplate;
        this.topology = topology;
    }

    @JmsListener(
        destination = "${app.messaging.orders.queue}",
        containerFactory = "ordersListenerContainerFactory"
    )
    public void onOrder(
            String orderJson,
            @Header("eventId") String eventId) {

        String commandId = "bill-" + eventId;

        // Lab forwards body as-is to illustrate wiring.
        // Production must validate schema and map event
        // to a business command, never charge directly from raw JSON.
        billingTemplate.convertAndSend(
            topology.billing().queue(),
            orderJson,
            message -> {
                message.setStringProperty("eventId", eventId);
                message.setStringProperty("commandId", commandId);
                message.setJMSCorrelationID(eventId);
                message.setStringProperty(
                    "_AMQ_DUPL_ID", "billing-bridge-" + eventId);
                return message;
            }
        );
    }
}
~~~

Two independent boundaries:

- **@JmsListener.containerFactory** determines that the consumer reads from **Orders**. Specifying only **destination=orders queue** is insufficient because a queue name carries no broker address.
- **billingJmsTemplate** is injected with a qualifier, so sends go to **Billing**. Using the wrong template sends to the other broker even when the destination string looks plausible.

**_AMQ_DUPL_ID** is Artemis's duplicate-detection property, useful only to reduce duplicate publishes while the ID remains in that address's duplicate cache. Never treat it as proof that a payment effect happened once; the Billing consumer still requires business idempotency.

### 6.2. Billing listener receiving via the other factory

File **BillingCommandsListener.java**:

~~~java
package com.example.multijms;

import org.springframework.jms.annotation.JmsListener;
import org.springframework.messaging.handler.annotation.Header;
import org.springframework.stereotype.Component;

@Component
public class BillingCommandsListener {

    @JmsListener(
        destination = "${app.messaging.billing.queue}",
        containerFactory = "billingListenerContainerFactory"
    )
    public void onCommand(
            String body,
            @Header("commandId") String commandId) {

        // Lab only. Production: idempotent inbox/commandId,
        // safely commit side effect, then return so the container
        // commits Billing's JMS receive.
        System.out.println("Billing commandId=" + commandId
            + ", payload length=" + body.length());
    }
}
~~~

Spring JMS converts `TextMessage` → `String` via the configured converter and exposes JMS properties as Spring message headers for **@Header**. For JSON POJO payloads, install the converter/schema on **each container factory** instead of assuming a template's converter is shared.

### 6.3. A very easy mistake to make

~~~java
// Unclear which broker the default listener factory points to:
@JmsListener(destination = "lab.orders.events.v1")
public void onMessage(String body) {
    // ...
}
~~~

An annotation omitting `containerFactory` expects a **default `jmsListenerContainerFactory`**. If missing, startup may fail; if wired to Billing, the listener could consume from an identically named queue on Billing. In multi-broker setups, require every listener to declare **containerFactory** explicitly.

At this point the application has **two ConnectionFactories, two templates, and two independent listener containers**; the next section examines what happens when one broker or transaction fails.


## 7. Two local JMS transactions do not form a distributed transaction

**setSessionTransacted(true)** on the Orders listener and Billing `JmsTemplate` creates **two local JMS transactions** across two independent brokers. In section 6's flow:

1. Orders dispatches the event inside the Orders listener's receive session.
2. The listener invokes `billingTemplate` to send the command. The Billing send commits its local transaction before `convertAndSend` returns normally.
3. The Orders listener returns; only then does the Orders container commit the Orders receive.

**A failure window exists after step 2 and before step 3.** If the process crashes there, Billing already has the command while Orders may redeliver the event.

~~~mermaid
sequenceDiagram
    participant O as Orders broker
    participant S as Spring bridge
    participant B as Billing broker
    O->>S: Deliver evt-42 (Orders TX)
    S->>B: Send bill-evt-42 (Billing TX)
    B-->>S: Billing commit OK
    Note over S,O: JVM crash before Orders commit
    O->>S: Redeliver evt-42
    S->>B: Send bill-evt-42 a second time
    Note over B: Duplicate command possible
~~~

### 7.1. Failure matrix

| Scenario | Orders | Billing | Mitigation |
|---|---|---|---|
| Billing unreachable, send throws | Orders listener rolls back per container transaction | No Billing commit confirmed | Bounded Orders redelivery/backoff |
| Billing commits then app crashes | Orders receive uncommitted; may redeliver | Command received | Preserve `commandId` and Billing idempotency |
| Billing send times out, uncertain outcome | Orders may roll back | **Uncertain** whether command arrived | Retry with same business ID, reconcile |
| Orders commits, Billing consumer fails | Orders ACKed | Billing retries/DLQ independently | Monitor on Billing broker |
| Prolonged Billing outage | Orders backlog/DLQ grows | Not processing | Timeouts, backpressure, recovery plan |

### 7.2. Does @Transactional solve it?

A standard **@Transactional** annotation picks a single **PlatformTransactionManager**. It does not automatically combine:

- Orders JMS session.
- Billing JMS session.
- PostgreSQL transaction.
- External payment API calls.

You can define a **JmsTransactionManager** per ConnectionFactory, yet two local managers do not equal **XA two-phase commit**. If cross-broker atomicity is truly required, evaluate **XA-capable connection factories, a JTA coordinator, transaction recovery, broker support, and operational overhead**. Never treat it as a one-annotation change.

### 7.3. At-least-once + idempotency design

In many services, the practical design is:

- Generate a stable **eventId** before publishing; preserve it across retries/redeliveries.
- Derive a deterministic **commandId** for Billing, e.g., **bill-evt-42**, rather than generating a new UUID inside each callback.
- On Artemis, set **_AMQ_DUPL_ID** on the Billing publish to curb resends while the ID sits in the address's duplicate cache. This mechanism has bounds and **does not replace business idempotency**.
- Billing consumer records `commandId` or `paymentAttemptId` in an inbox/unique constraint within the same transaction updating business state.
- For external payment APIs outside the DB, pass an idempotency key if supported, persist state, and reconcile uncertain timeouts/commits.
- When DB writes and publishing must stay consistent, use a **transactional outbox** instead of assuming two local commits are atomic.

~~~sql
CREATE TABLE processed_billing_commands (
    consumer_name TEXT NOT NULL,
    command_id TEXT NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, command_id)
);
~~~

**Note:** the processed marker and business update in the same database must commit in a single transaction. If a side effect calls an external payment provider, SQL transactions do not span that provider; enforce idempotency/reconciliation at that layer too.

## 8. Per-broker error handling and DLQ

There is no global DLQ for a Spring Boot application spanning two brokers.

~~~text
Orders:
  orders.events.v1
     → Orders listener rollback
     → Orders redelivery policy
     → Orders DLQ if threshold reached

Billing:
  billing.commands.v1
     → Billing listener rollback
     → Billing redelivery policy
     → Billing DLQ if threshold reached
~~~

If Billing already accepted the command yet the Billing consumer fails, Orders does not automatically roll back an already committed event. When the Orders listener fails before commit, the Orders broker handles event redelivery under its own policy.

### 8.1. Do not catch exceptions and return normally

~~~java
try {
    billingTemplate.convertAndSend(targetQueue, body);
} catch (Exception failure) {
    log.error("Billing unavailable", failure);
    // Without a durable outbox already written, returning here
    // lets the Orders listener commit erroneously.
}
~~~

With a transacted listener pattern, if sending to Billing fails and no durable recovery record exists, let the exception escape the callback so the container rolls back the Orders receive. If work was safely persisted to a durable outbox, you may ACK Orders after committing the outbox and let a dedicated publisher handle retries.

### 8.2. Preventing hot retries and resource exhaustion

- Configure **connection timeouts and reconnect/backoff** for Billing per client/version. When Billing is down, one send must not block a listener thread indefinitely.
- Cap **Orders listener concurrency** to match Billing's capacity; excessive concurrency during an outage only multiplies blocked threads.
- Configure **Orders redelivery policies/DLQ** so poison/blocked messages do not spin endlessly in callbacks.
- Never stack unbounded **@Retryable** inside callbacks on top of broker redelivery without accounting for total attempts.
- When Billing recovers, replay the Orders DLQ in a controlled manner and check whether each `commandId` was already processed.
- Monitor backlog, consumer lag, DLQ, and failover separately for Orders and Billing.

**setSessionTransacted(true)** on `DefaultJmsListenerContainerFactory` rolls back the local JMS receive on listener failure; redelivery intervals, max attempts, and DLQ routing also depend on broker policies. Do not assume `spring.jms.listener.acknowledge-mode` automatically applies to the custom factories in section 4.

## 9. Using ActiveMQ Classic and Artemis simultaneously

The earlier example used two Artemis brokers with the same class **org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory**. For Classic + Artemis, each side must use its matching client and protocol.

| Side | Appropriate client | Do not assume |
|---|---|---|
| Artemis + Spring Boot 3 | Artemis Jakarta client with Core acceptor (or compatible protocol) | Do not copy Classic failover URIs |
| Classic + Spring Boot 3 | Jakarta-compatible Classic client supported by your Classic version | Do not mix `javax.jms`-only artifacts with Spring JMS 6 |
| Classic + Spring Boot 2 | Classic `javax.jms` client | Do not reuse this article's `jakarta.jms` imports directly |
| AMQP/bridge | Verified client, header mapping, and routing | `JMSReplyTo`, selectors, and transactions are not preserved automatically in all cases |

**The bean graph stays the same** as long as each client implements **jakarta.jms.ConnectionFactory**:

~~~text
classicConnectionFactory
  → classicJmsTemplate
  → classicListenerContainerFactory

artemisConnectionFactory
  → artemisJmsTemplate
  → artemisListenerContainerFactory
~~~

However, Classic constructors/URIs must follow the Classic client; **do not use the Artemis Core client to connect to a Classic broker accepting only OpenWire**. For Spring Boot 3, some Classic releases offer **activemq-client-jakarta**; verify Jakarta support, OpenWire, TLS, and version-specific limitations before choosing.

Adding both starters **does not mean** Boot automatically creates two accurate named ConnectionFactories. Declare explicit beans per namespace as shown and check for dependency conflicts.

### 9.1. Identically named queues on two brokers are two distinct resources

~~~text
Orders broker:  events.incoming
Billing broker: events.incoming
~~~

The destination string **events.incoming** contains no broker address. If a service injects the wrong template or listener factory, code may succeed in sending to the wrong broker, making bugs hard to spot. Logs should include both **logicalBrokerName** and destination, alongside message/business IDs.

## 10. Connection/session caching and HA

Multiple ConnectionFactories do not mean opening a fresh TCP socket per message. Spring `JmsTemplate` and listener containers have distinct lifecycles; connection/session caching or pooling can be used, separated per broker.

### 10.1. Illustrative CachingConnectionFactory helper

~~~java
import jakarta.jms.ConnectionFactory;
import org.springframework.jms.connection.CachingConnectionFactory;

public final class JmsConnectionCache {
    public static CachingConnectionFactory wrap(
            ConnectionFactory nativeFactory) {
        CachingConnectionFactory cache =
            new CachingConnectionFactory(nativeFactory);
        cache.setSessionCacheSize(8);
        return cache;
    }

    private JmsConnectionCache() {
    }
}
~~~

This helper **is not wired automatically in BrokerJmsConfiguration**. If you adopt it, create one wrapper for Orders and one for Billing, passing each to its matching template/listener. Verify bean destruction, reconnect/failover, and session limits.

**DefaultMessageListenerContainer** already performs its own caching/recovery. Stacking pooling/caching underneath can cause stale sessions/consumers, especially across broker restarts. Benchmark and fault-test before enabling. **JmsTemplate** is designed to be shared as a configured bean, whereas raw **JMS Session/JMSContext** instances must never be shared across threads concurrently.

### 10.2. An HA node is not a second business broker

If Orders has active/backup nodes belonging to the **same logical broker**, use **Artemis client** HA/failover configuration. Classic uses different failover syntax and behavior. Never add the Billing URL to Orders' failover list "to stay connected": that broker owns entirely different queues and business semantics.


## 11. Health, security, and observability must name the broker

### 11.1. One JMS health UP is not enough

Spring Boot Actuator or a custom health indicator may watch only one default ConnectionFactory, depending on version and wiring. In a two-broker app, prove each connection is healthy independently:

| Check | Orders | Billing |
|---|---|---|
| TCP/TLS/hostname verification | Separate | Separate |
| JMS connection/session/authentication | `ordersConnectionFactory` | `billingConnectionFactory` |
| Queue existence and ACLs | `orders.events.v1` | `billing.commands.v1` |
| Send latency/error count | `ordersJmsTemplate` | `billingJmsTemplate` |
| Listener backlog, delivering, ACK | Orders consumer | Billing consumer |
| DLQ/oldest message age | Orders | Billing |
| Certificate rotation | Orders truststore/cert | Billing truststore/cert |

Never run health probes by sending messages into live payment queues. If end-to-end checks are needed, use a dedicated health-test queue with bounded frequency and retention.

### 11.2. Separating secrets and permissions

- **ORDERS_MQ_USER/PASSWORD** and **BILLING_MQ_USER/PASSWORD** belong to two independent security domains.
- Grant least-privilege send/consume permissions per destination; never share a common admin account.
- With TLS, brokers may require separate truststores/CAs, hostname verification, and client certificates.
- Never expose passwords in URLs, process arguments, traces, or exception messages shown on dashboards.
- When one consumer serves multiple tenants, enforce **business authorization** before routing, even when JMS ACLs pass.

### 11.3. Log by source, target, and business ID

~~~json
{
  "stage": "bridge-send",
  "sourceBroker": "orders",
  "sourceQueue": "lab.orders.events.v1",
  "targetBroker": "billing",
  "targetQueue": "lab.billing.commands.v1",
  "eventId": "evt-42",
  "commandId": "bill-evt-42",
  "result": "billing-local-tx-completed"
}
~~~

**JMSMessageID** on Orders and the new command's `JMSMessageID` on Billing will not necessarily match. Use stable **eventId/commandId/JMSCorrelationID** values to correlate journeys across brokers. High-cardinality IDs belong in **logs/traces**, never as Prometheus metric labels; stable metric labels should be **logicalBroker, operation, destinationGroup, outcome**.

## 12. Lab to verify the entire configuration

Prepare two independent **sandbox** Artemis brokers, each with its own port, data directory, and pre-provisioned ANYCAST queues. Never use production credentials, queues, or payment providers.

### Lab A — Verify bean wiring before sending

1. Start Spring Boot with valid **ORDERS_MQ_*** and **BILLING_MQ_*** settings.
2. Verify distinct **ordersConnectionFactory** and **billingConnectionFactory** beans exist.
3. Inspect **ordersJmsTemplate.getConnectionFactory()** and **billingJmsTemplate.getConnectionFactory()**, confirming each points to its matching bean.
4. Verify every `@JmsListener` declares the right **containerFactory**.
5. Confirm no ambiguous ConnectionFactory/JmsTemplate injection lacks `@Qualifier`.

**Pass:** broker–template–listener names form two distinct wiring chains. When testing beans without running brokers, you may need to disable listener auto-startup or limit the test context because full listener containers actively connect at startup.

### Lab B — Send events across both brokers

1. Start the Orders broker and Billing broker, verifying broker identities.
2. Call **OrderEventPublisher.publishDemoOrderEvent** with a demo JSON payload and record the returned `eventId`.
3. Observe **OrdersToBillingBridge** receiving from the Orders queue.
4. Observe **BillingCommandsListener** receiving `commandId` formatted as **bill-eventId** on Billing.
5. Check enqueue/dequeue counters on both brokers.
6. Verify no matching command appears on an identically named queue on the wrong broker.

**Pass:** messages actually traverse two separate network endpoints, not two queues on a single broker.

### Lab C — Billing outage

1. Stop **only the Billing broker** in the sandbox.
2. Send a new event to Orders.
3. Observe `billingTemplate` sends failing and the Orders listener rolling back/redelivering per policy.
4. Record backlog, DLQ, retry delay, and blocked Orders threads.
5. Restart Billing and reconcile outcomes via `eventId`/`commandId`.
6. Verify the Billing consumer produces no duplicate side effects.

**Pass:** Billing failures are not swallowed into false Orders ACKs, and retries/backoff remain bounded.

### Lab D — Crash between two commits

1. In a test, let Billing receive and commit the command.
2. Kill the JVM before the Orders listener commits its receive.
3. Restart the app so Orders redelivers the event.
4. Observe `commandId` reappearing in the callback; Billing may see a resend.
5. Enable the inbox/unique constraint on Billing and prove only **one business effect** occurs.

**Pass:** clearly explain the boundaries of local JMS transactions rather than assuming atomic delivery.

### Lab E — Wrong containerFactory with identically named queues

1. Create test queue **events.incoming** on both brokers.
2. Intentionally point a test listener at `billingListenerContainerFactory` even though it aims to read Orders.
3. Observe messages arriving from the wrong side or the listener missing Orders events.
4. Fix `containerFactory`, add assertions, and log the logical broker.

**Pass:** confirm **destination strings do not determine the connection**.

### Lab F — Restarting one broker and verifying isolation

1. Restart Orders while Billing remains healthy; measure Orders recovery time.
2. Restart Billing while Orders remains active; check send timeouts/backoff.
3. Measure per-broker connection/session counts, threads, memory, and health indicators.
4. Repeat if using caching/pooling; check for stale sessions or session leaks.
5. Reconcile business IDs after recovery.

**Pass:** an outage on one broker does not trigger uncontrolled resource exhaustion on the other.

## 13. Common configuration failures

| Symptom | Likely cause | Action |
|---|---|---|
| **NoUniqueBeanDefinitionException** | Multiple beans of the same interface, unqualified injection | Add explicit **@Qualifier** per service |
| `@JmsListener` fails to start | Missing default factory or wrong `containerFactory` name | Declare exact factory in annotation |
| Listener reads wrong queue | Duplicate queue names, wrong ConnectionFactory selected | Check broker URL/identity and bean graph |
| Changing `spring.artemis.broker-url` has no effect | Custom beans read **app.messaging.*** | Update the custom properties instead |
| Billing receives duplicate commands after crash | Billing committed before Orders committed | Idempotent Billing and stable `commandId` |
| Orders event lost when Billing fails | Callback caught exception and returned, committing Orders | Rethrow to roll back or write outbox before ACK |
| Outage exhausts listener threads | Long reconnect/send timeouts, overly fast retries | Set timeouts, concurrency, backoff, and DLQ |
| Fails to compile with Spring JMS 6 | Mixed **javax.jms** and **jakarta.jms** | Choose matching Jakarta client version |
| Orders TLS UP, Billing FAIL | Different truststores/hostnames/credentials | Check Billing configuration separately |
| Health reports UP while Billing is down | Indicator inspects only a single default factory | Add per-broker health checks |
| Raising concurrency breaks ordering | Multiple concurrent consumers/sessions | Design ordering strategy and idempotency |
| Reconnects to wrong domain broker | Two independent brokers configured as HA failover endpoints | Re-split topology/URIs per logical broker |

## 14. Pre-production checklist

- [ ] Distinguished **two independent brokers** from **two HA nodes of the same logical broker**.
- [ ] Each broker has consistently named ConnectionFactory/JmsTemplate/listener factory beans as needed.
- [ ] Every cross-broker injection uses **@Qualifier**; no ambiguous defaults.
- [ ] Every **@JmsListener** specifies its **containerFactory** and broker-matching destination.
- [ ] Spring Boot 3 uses **jakarta.jms**, with Artemis/Classic clients matching wire protocol and version.
- [ ] Custom properties, TLS, credentials, and permissions are separated per broker; no hard-coded secrets.
- [ ] Queues/topics/routing/ACLs provisioned and verified on the right broker.
- [ ] Two local JMS transactions are never misinterpreted as a distributed XA transaction.
- [ ] Stable business IDs exist for retries/replays, inbox/outbox, or idempotency across brokers.
- [ ] Redelivery, DLQ, timeouts, reconnects, and concurrency sized/configured separately.
- [ ] Caching/pooling tested across per-broker restarts; raw Sessions never shared across threads.
- [ ] Health checks, logs, and metrics carry clear **logical broker** labels.
- [ ] Tested Billing outage, crash between commits, wrong factory, duplicate queue names, and duplicates.
- [ ] If running Classic and Artemis in the same JVM, verified classpath, JMS namespace, and protocol mappings.

**Conclusion:** Multi-broker Spring Boot integration is an exercise in **identifying connection resources and isolating failure domains**, not merely adding another URL. Giving each broker explicit ConnectionFactory, JmsTemplate, and listener container beans prevents cross-sending or mis-consuming destinations. Yet bridging Orders to Billing still traverses **two independent local transactions**; reliable systems must preserve business IDs across retries, deduplicate on the consumer, enforce backoff/DLQs, and test per-broker recovery.

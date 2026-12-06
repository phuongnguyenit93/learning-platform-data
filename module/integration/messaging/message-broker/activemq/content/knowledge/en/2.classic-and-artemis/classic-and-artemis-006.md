# Distinguishing OpenWire Compatibility from Feature Equivalence Between ActiveMQ Classic and Artemis

> **Chapter:** Classic and Artemis  
> **Scope:** Apache ActiveMQ Classic, Apache ActiveMQ Artemis, asynchronous communication via queues/topics, OpenWire, JMS, and broker behavior in operations or migration.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **OpenWire protocol compatibility** from **feature and behavioral equivalence** between ActiveMQ Classic and Artemis.
2. Explain why a Java application using ActiveMQ Classic's JMS client can connect to Artemis yet still require testing of message distribution, acknowledgment, and error handling.
3. Map JMS-style queues/topics to Artemis's **address – queue – routing type** model.
4. Configure an OpenWire acceptor, run a Java producer/consumer smoke test, and identify what must be tested during a broker migration.
5. Assess the impact of virtual topics, advisories, acknowledgment, transactions, redelivery, DLQs, security, and operations.

## 2. Real-World Problem: If Both Connect, Will the System Run Identically?

Suppose an e-commerce platform has three components:

- `order-service` sends `OrderCreated` to queue `orders.in` for asynchronous payment processing.
- `notification-service` subscribes to topic `orders.events` to send emails.
- `analytics-service` uses virtual topic `VirtualTopic.Orders` so it has its own queue and does not lose events during downtime.

The system previously ran **ActiveMQ Classic**. The operations team wants to replace the broker with **ActiveMQ Artemis** while keeping the Java library `org.apache.activemq:activemq-client` and URL `tcp://broker:61616`.

If applications connect and a single test message is received successfully, we have proven only partial **OpenWire communication capability**. We have not proven that:

- messages sent to a topic reach all subscriptions;
- virtual topics translate to queues properly;
- rollbacks trigger redelivery with the same attempt counts and delays as before;
- failed messages land in the expected dead-letter queue;
- failover, permissions, selectors, and broker monitoring produce equivalent outcomes.

This is the boundary between **protocol compatibility** and **feature/behavioral equivalence**.

## 3. Three Conceptual Layers to Separate

| Layer | Question to Answer | Examples |
|---|---|---|
| **API** | Which interfaces does application code invoke? | `javax.jms.Connection`, `Session`, `MessageProducer`, `MessageConsumer` |
| **Wire protocol** | How do client and broker exchange data over the network? | OpenWire, AMQP 1.0, STOMP, MQTT, Artemis Core |
| **Broker semantics** | How does the broker store, route, redeliver, limit, and manage messages? | Anycast/multicast, durable subscriptions, DLQ, policies, HA, paging |

**JMS is an API, not a wire protocol.** Two libraries providing JMS can still speak different wire protocols:

- ActiveMQ Classic's `org.apache.activemq.ActiveMQConnectionFactory` client speaks **OpenWire** over transports like TCP.
- Artemis's `org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory` client speaks **Artemis Core**.
- Artemis can expose both OpenWire and Core on appropriate acceptors.

```mermaid
flowchart LR
    App["Java Application<br/>ActiveMQ Classic JMS client"] -->|"OpenWire/TCP"| C["ActiveMQ Classic<br/>OpenWire transport"]
    App -->|"OpenWire/TCP"| A["Artemis<br/>OpenWire acceptor"]
    A --> Core["Artemis Core<br/>address + queue"]
    Native["Java Application<br/>Artemis JMS client"] -->|"Core protocol"| Core
```

With OpenWire, client and broker exchange binary command frames, perform a handshake, and negotiate protocol options. Artemis implements an OpenWire protocol handler to translate client requests into Artemis's core model. **Having a protocol handler for the same wire protocol does not mean the same codebase, configuration, or broker operational strategy.**

According to Artemis's *Protocols and Interoperability* documentation, applications using the OpenWire JMS library shipped with ActiveMQ **5.12.x or later** can connect to Artemis. That threshold is documented for interoperability, not as a guarantee that every extension of every client version behaves identically to Classic.

### 3.1. Four Compatibility Levels to Evaluate

| Level | Pass Criteria | What Is Not Yet Guaranteed |
|---|---|---|
| **Connectivity** | Client completes handshake, authentication, and opens a session over OpenWire | Queues/topics route properly |
| **Basic message exchange** | Sending/receiving `TextMessage`, headers/properties, and ack/commit succeed | Redelivery, selectors, and subscriptions under all cases |
| **Business behavioral equivalence** | The same use case yields the same outcome, including errors and restarts | Matching performance, management, or HA metrics |
| **Operational equivalence** | Meets throughput, latency, recovery, security, alerting, and backup targets | Reusing old config files or data stores directly |

Migrating from Classic to Artemis must be verified at the **level matching each message flow's business contract**, not stopped at connectivity.

## 4. Foundational Difference: Destinations vs. the Address Model

In ActiveMQ Classic, developers typically view the broker through JMS **destinations**: `Queue` and `Topic`. In Artemis, core resources have three components:

- **Address:** where producers send messages.
- **Queue:** where messages are held and from which consumers actually fetch them.
- **Routing type:** the rule moving a message from an address to queue(s); primarily `ANYCAST` or `MULTICAST`.

| JMS Concept | Classic Perspective | Basic Artemis Representation |
|---|---|---|
| `Queue("orders.in")` | One queue with competing consumers | Address `orders.in` with one anycast queue named `orders.in` |
| `Topic("orders.events")` | Publish/subscribe; each subscription gets matching messages | Multicast address `orders.events`, each subscription has its own queue |
| Durable topic subscriber | Subscription retains messages while subscriber is offline | Multicast subscription queue persists across disconnects |
| Topic with no subscribers | No normal recipient for messages | A multicast address with no subscription queue generally does not retain messages |

```mermaid
flowchart TB
    PQ["Producer: orders.in"] --> AQ["Address orders.in<br/>ANYCAST"]
    AQ --> Q["Queue orders.in"]
    Q --> W1["Worker A"]
    Q --> W2["Worker B"]

    PT["Publisher: orders.events"] --> AT["Address orders.events<br/>MULTICAST"]
    AT --> S1["Subscription queue A"]
    AT --> S2["Subscription queue B"]
    S1 --> N["Notification service"]
    S2 --> R["Reporting service"]
```

**Note:** With anycast, a message is routed to **one** matching queue; if that queue has multiple consumers, those consumers compete for messages. With multicast, a message is routed into **each** matching subscription queue. Adding queues, filters, or routing types changes the outcome even if the JMS destination name stays the same.

### 4.1. Artemis Configuration Example

Illustrative snippet inside the corresponding section of `etc/broker.xml` on an **Artemis broker**:

```xml
<addresses>
  <address name="orders.in">
    <anycast>
      <queue name="orders.in"/>
    </anycast>
  </address>

  <address name="orders.events">
    <multicast/>
  </address>
</addresses>
```

In simple cases, Artemis can **auto-create** addresses and queues for JMS depending on `auto-create-addresses` and `auto-create-queues`. In production, consider explicitly declaring critical destinations and verifying actual routing types after deployment.

Artemis also supports **Fully Qualified Queue Name (FQQN)** syntax:

```text
<address>::<queue>
orders.events::subscription.reporting
```

FQQN lets a client specify an exact queue under an address. It is useful when inspecting virtual topics or custom-configured subscription queues; do not assume every Classic-style queue name automatically turns into an FQQN with identical meaning.

## 5. Configuring OpenWire and Choosing the Right Client Type

### 5.1. Classic: OpenWire Transport

A typical TCP connector in ActiveMQ Classic's `activemq.xml`:

```xml
<transportConnectors>
  <transportConnector
      name="openwire"
      uri="tcp://0.0.0.0:61616"/>
</transportConnectors>
```

### 5.2. Artemis: OpenWire Acceptor

An OpenWire-only acceptor inside the `<acceptors>` block of `etc/broker.xml`:

```xml
<acceptor name="openwire">
  tcp://0.0.0.0:61616?protocols=OPENWIRE
</acceptor>
```

This is an example for a test environment. If Artemis already has an acceptor bound to port `61616`, **modify the existing configuration or choose another port** instead of declaring a second listener on the same port. Multiple protocols can share an acceptor with an appropriate `protocols` parameter; for instance, Artemis also supports Core and AMQP.

| Connection Approach | Java Library | Target Broker | Wire Protocol |
|---|---|---|---|
| Keep old client | `org.apache.activemq:activemq-client` | Classic | OpenWire |
| Keep old client | `org.apache.activemq:activemq-client` | Artemis with OpenWire acceptor | OpenWire |
| Switch to Artemis client | Matching Artemis JMS library | Artemis with Core acceptor | Artemis Core |

Switching client libraries is a **separate migration decision**. Implementing `javax.jms` in common does not make two libraries share a wire protocol. For applications using `jakarta.jms`, select the appropriate client artifact and version; you cannot simply change `import javax.jms` to `jakarta.jms` and expect binary compatibility.

### 5.3. Java Smoke Test: Keeping the Same Client to Compare Both Brokers

The example below uses the **ActiveMQ Classic JMS client**, fitting the goal of testing OpenWire. Maven dependency:

```xml
<dependency>
  <groupId>org.apache.activemq</groupId>
  <artifactId>activemq-client</artifactId>
  <version>5.18.5</version>
</dependency>
```

The version above is a concrete example from the 5.x client line; in real deployments, choose an organization-supported version and check the compatibility matrix against the target broker.

Create `OpenWireSmoke.java`:

```java
import javax.jms.Connection;
import javax.jms.DeliveryMode;
import javax.jms.JMSException;
import javax.jms.Message;
import javax.jms.MessageConsumer;
import javax.jms.MessageProducer;
import javax.jms.Queue;
import javax.jms.Session;
import javax.jms.TextMessage;

import org.apache.activemq.ActiveMQConnectionFactory;

public final class OpenWireSmoke {
    public static void main(String[] args) throws JMSException {
        String url = args.length > 0
                ? args[0]
                : "tcp://localhost:61616";

        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(url);

        String user = System.getenv("BROKER_USER");
        String password = System.getenv("BROKER_PASSWORD");

        Connection connection = (user == null || user.isEmpty())
                ? factory.createConnection()
                : factory.createConnection(user, password);

        try {
            // Two independent sessions to observe both commits clearly.
            Session txProducer = connection.createSession(
                    true, Session.SESSION_TRANSACTED);
            Session txConsumer = connection.createSession(
                    true, Session.SESSION_TRANSACTED);

            try {
                Queue destination = txProducer.createQueue("orders.in");
                MessageProducer producer =
                        txProducer.createProducer(destination);
                producer.setDeliveryMode(DeliveryMode.PERSISTENT);

                TextMessage outgoing =
                        txProducer.createTextMessage("OrderCreated: O-1001");
                outgoing.setStringProperty("eventId", "evt-1001");
                producer.send(outgoing);
                txProducer.commit(); // Commit send transaction.

                MessageConsumer consumer = txConsumer.createConsumer(
                        txConsumer.createQueue("orders.in"));
                connection.start();

                Message incoming = consumer.receive(10_000L);
                if (!(incoming instanceof TextMessage)) {
                    txConsumer.rollback();
                    throw new IllegalStateException(
                            "Did not receive TextMessage within 10 seconds");
                }

                TextMessage text = (TextMessage) incoming;
                System.out.printf(
                        "body=%s, eventId=%s, redelivered=%s%n",
                        text.getText(),
                        text.getStringProperty("eventId"),
                        text.getJMSRedelivered());

                txConsumer.commit(); // Commit receive transaction.
                consumer.close();
                producer.close();
            } finally {
                try {
                    txProducer.close();
                } finally {
                    txConsumer.close();
                }
            }
        } finally {
            connection.close();
        }
    }
}
```

**How to run the exercise:**

1. Start Classic with an OpenWire connector, create or allow creation of `orders.in`; run `OpenWireSmoke tcp://localhost:61616`.
2. Start Artemis separately with an OpenWire acceptor and the same anycast queue structure; run **the exact same class and dependency** against Artemis's URL.
3. Compare the body, `eventId` property, queue message count, acknowledged message count, and any error messages.
4. Provide valid credentials via `BROKER_USER` and `BROKER_PASSWORD` environment variables if authentication is enabled, rather than hardcoding passwords in source code.

Expected outcome on both: the producer commits one persistent message; the consumer receives one `TextMessage`, reads `eventId`, and commits. This test validates **a basic JMS queue and local transaction case**. It does not fully validate HA, durable topics, redelivery, or broker policies.

**Experiment note:** Run against an isolated test queue so other consumers do not steal messages. Each run adds one message; after the receive commits, the queue holds no message from that run.

## 6. Feature Comparison Table: Same Goal, Potentially Different Mechanism

Items marked **supported** mean the broker can satisfy the use case; do not assume identical configuration or edge-case behavior.

| Feature / Scenario | Classic | Artemis with OpenWire Client | What to Verify |
|---|---|---|---|
| JMS queue producer/consumer | Native queue destination | Mapped to address + anycast queue | Routing, auto-create, queue names |
| JMS topic/pub-sub | Native topic | Multicast address + subscription queues | Online/offline subscribers, filters |
| Durable subscription | Supported | Supported via subscription queues | `clientID`, subscription name, reconnect |
| Selectors, headers, message properties | Supported | Capable of handling | Filter evaluation, data types, special characters |
| Local transactions / ack / rollback | Supported | Supported via OpenWire/JMS | Commit, rollback, reconnect on network loss |
| Redelivery / backoff | Classic client/broker policies | Artemis `address-settings`; also affected by OpenWire client | Attempt counts, delays, poison messages |
| Dead-letter handling | Typically Classic DLQ strategies | Dead-letter **address** and target queue | Retry threshold, queue name, DLQ permissions |
| Classic-style Virtual Topics | `VirtualTopic.*` and `Consumer.*.*` convention | OpenWire destination translation via `virtualTopicConsumerWildcards` | Mapping, queue existence, selectors |
| Advisories | Advisory topics / consumers | OpenWire protocol manager support and advisory options | Advisory types, permissions, extra load |
| Composite destinations, exclusive consumers, groups | Multiple Classic extensions | Equivalent capabilities in Artemis depending on configuration | Specific options and dispatch rules |
| Scheduled/delayed messages | Scheduling support | Artemis scheduled delivery | Headers/properties and actual delivery timing |
| Broker plugins, JMX, management API | Classic-specific architecture and objects | Artemis-specific architecture, management, and plugins | Dashboards, alerts, automation |
| Persistence / HA / clustering | e.g., KahaDB, network connectors | e.g., journal, replication, clustering/federation | Recovery, topology, existing backlog |

**Do not turn this table into "Artemis doesn't support feature X" merely because Classic config does not work verbatim.** For example, Artemis supports virtual-topic translation and OpenWire advisories, though implementation, configuration scope, and management behavior differ.

### 6.1. Example: Virtual Topic Compatibility Does Not Happen Automatically

In Classic, an application might:

- publish from a producer to topic `VirtualTopic.Orders`;
- consume in the billing group from queue `Consumer.Billing.VirtualTopic.Orders`;
- consume in the audit group from queue `Consumer.Audit.VirtualTopic.Orders`.

The goal is giving each group its own backlog and consumer count while receiving all published events.

Artemis provides the OpenWire parameter `virtualTopicConsumerWildcards` to **translate Classic consumer destination names** into FQQNs:

```text
Queue seen by Classic:
Consumer.Billing.VirtualTopic.Orders

Artemis maps to:
VirtualTopic.Orders::Consumer.Billing.VirtualTopic.Orders
```

Acceptor example:

```xml
<acceptor name="openwire">
  tcp://localhost:61616?protocols=OPENWIRE;virtualTopicConsumerWildcards=Consumer.*.%3E%3B2
</acceptor>
```

Here the decoded setting `Consumer.*.>;2` defines the consumer naming pattern and the number of leading segments identifying the queue. Special characters `>` and `;` are percent-encoded in the URL. This illustrates a **common default pattern**; if your organization uses another convention, adjust the mapping accordingly.

What to verify at runtime:

1. There is a proper **multicast address** `VirtualTopic.Orders` and corresponding subscription queues for each group.
2. Each group receives all events while consumers within the same group compete on one queue.
3. Queue state persists when consumers disconnect, matching durability requirements.
4. If virtual topic consumers use selectors, configure queue filters properly; Artemis supports `selectorAware` mapping options, but verify how filters are created and retained.

**Common mistake:** opening an OpenWire connection and publishing to `VirtualTopic.Orders`, yet receiving messages in only one group or none at all; the cause is often missing mapping/routing/subscription queues rather than protocol incompatibility.

### 6.2. Example: Advisories Are Supported, But Not Full Management Parity

Classic clients can subscribe to `ActiveMQ.Advisory.*` to observe connection, consumer, or destination changes. In Artemis, the OpenWire handler exposes options:

- `supportAdvisory`: whether to create and publish advisories to clients; documented default is `true`.
- `suppressInternalManagementObjects`: whether to hide internal advisory objects from the management registry; default `true`.

Example:

```xml
<acceptor name="openwire">
  tcp://localhost:61616?protocols=OPENWIRE;supportAdvisory=true;suppressInternalManagementObjects=true
</acceptor>
```

Do not rely on legacy advisories to assume **every JMX MBean, metric, and plugin callback** will share the same names or firing timing. During migration, inventory existing advisory consumers and test each required event type.

## 7. Differences That Directly Impact Reliability

### 7.1. Acknowledgment and Transactions

Several important JMS rules:

- `AUTO_ACKNOWLEDGE`: acknowledges automatically per session mechanics, suitable for many simple tasks while still requiring attention to when business processing finishes.
- `CLIENT_ACKNOWLEDGE`: calling `message.acknowledge()` acknowledges messages received in the **session** per JMS semantics; do not assume it acknowledges only that single message.
- `SESSION_TRANSACTED`: `commit()` confirms transaction operations; `rollback()` makes uncommitted messages eligible for redelivery.

In the **order processing + database update** example, committing JMS and committing the database are **two separate operations** when using only local transactions. Neither Classic nor Artemis automatically merges two independent operations into one atomic transaction. Applications should implement idempotency via `eventId` or an outbox/inbox design; if choosing XA, thoroughly test the exact client, broker, and transaction manager.

### 7.2. Redelivery and DLQ: Same Terminology, Different Configuration Points

Classic allows configuring redelivery on the client and dead-letter policies on the broker. Artemis typically configures redelivery and dead-letter behavior via `address-settings` in `broker.xml`.

Example configuration **on Artemis** for `orders.in`:

```xml
<address-settings>
  <address-setting match="orders.in">
    <redelivery-delay>1000</redelivery-delay>
    <redelivery-delay-multiplier>2.0</redelivery-delay-multiplier>
    <max-redelivery-delay>10000</max-redelivery-delay>
    <max-delivery-attempts>5</max-delivery-attempts>
    <dead-letter-address>DLQ</dead-letter-address>
    <auto-create-dead-letter-resources>true</auto-create-dead-letter-resources>
  </address-setting>
</address-settings>
```

Meaning:

- Failed deliveries can be redelivered after a delay, growing by a multiplier up to a maximum cap.
- After exceeding the failed delivery threshold, the broker routes the message to dead-letter address `DLQ`.
- With auto-creation of dead-letter resources enabled, Artemis creates corresponding DLQ queues; actual names depend on prefix/suffix and broker settings, e.g., `DLQ.orders.in`.

**Do not assume** failed messages appear in a queue named `ActiveMQ.DLQ` as in Classic's default convention. Check the exact queue name in Artemis and use an FQQN when clients need to read from a specific queue under the dead-letter address.

Tests should deliberately roll back a message with a known `eventId`, record `JMSRedelivered`, `JMSXDeliveryCount` (if provided), intervals between deliveries, and where the message finally lands. Adjust policies based on observed results to meet SLOs and prevent infinite retry loops.

### 7.3. Do Not Rely Solely on `JMSRedelivered` for Exactly-Once Processing

Real-world message broker systems must handle **at-least-once delivery**: losing connectivity after business processing finishes but before acknowledgment/commit is confirmed can cause a message to reappear. Applications should persist or check `eventId`/business keys and design **idempotent** handlers.

Also test delivery-counter durability across broker crashes. Artemis has a `persist-delivery-count-before-delivery` option balancing crash-recovery accuracy of redelivery metadata against disk write overhead. Therefore, do not treat retry counts observed in a short happy-path test as guaranteed across all crash-recovery scenarios.

### 7.4. Connection and HA Settings Are Not "Keep As-Is and Forget"

A Classic client might use:

```text
failover:(tcp://broker-a:61616,tcp://broker-b:61616)?randomize=false
```

When both endpoints are Artemis OpenWire acceptors, this URI **may connect**, but that does not establish equivalence in topology discovery, active-node detection, reconnect timing, in-flight transaction handling, or duplicate prevention. Test by killing a broker while producers send and consumers commit, while observing monitoring and post-recovery message state.

## 8. Limitations to Recognize When Moving from Classic to Artemis

Several things **are not migrated simply by changing the broker URL**:

1. **Existing data in the old broker:** Classic's KahaDB/LevelDB or custom persistence stores do not automatically become an Artemis journal. You need a separately verified drain/bridge/export-import strategy.
2. **Configuration files:** `activemq.xml` and `broker.xml` use different models. `destinationPolicy`, `networkConnector`, plugins, security rules, and wildcards cannot be copied verbatim.
3. **Distributed topologies:** Classic's network-of-brokers differs from Artemis clustering/federation/replication. Matching node counts do not guarantee identical failover behavior or message ordering.
4. **Security:** Test authentication, send/consume/create queue permissions, DLQ read access, TLS, and truststores. A client being able to connect does not mean it has proper access to every destination.
5. **Operational observability:** Metric names, MBeans, console views, paging, slow-consumer policies, and alerts must be mapped against your existing tooling.

## 9. Process for Verifying Feature Equivalence

Build **contract tests** per business flow rather than running only a generic smoke test:

| Test Group | How to Test | Suggested Pass Criteria |
|---|---|---|
| OpenWire connectivity | Use the same client JAR, swap URIs between the two brokers | Handshake, auth, and send/receive succeed |
| Competing queue | Send 100 messages, run two consumers | Each `eventId` is processed per target rules with no unexpected duplication |
| Standard topic | Two active subscribers, then publish | Each subscriber receives matching events |
| Durable topic | Subscriber offline, publish, reconnect with same `clientID` and subscription name | Receives all messages published while offline |
| Selectors | Send messages with property `region=HN/HCM` | Each subscription receives only matching messages |
| Virtual topic | One publisher, two consumer groups, disconnect one group | Remaining group continues; disconnected group receives backlog upon return if configured durably |
| Transaction / ack | Consume then roll back, then commit | Message is redelivered and finally leaves the queue after commit |
| DLQ | Always roll back the same message | After configured threshold, message appears in the expected DLQ |
| Reconnect | Stop/restart broker under active load | Client recovers as designed; no committed data is lost |
| Durability | Send persistent messages, restart before consuming | Messages survive and are delivered |
| Operations | Check queue counts, backlog, alerts, access permissions | Dashboards and alerts observe accurate state |

**Metrics to measure:** successful processing rate, duplicate rate by `eventId`, lost messages, p95/p99 latency, recovery time, DLQ volume, rejected connections, and backlog growth rate. Lock acceptance criteria to business requirements before running trials.

### Safe Migration Scenario for a Payment Queue

1. Document queue names, producers/consumers, message schemas, JMS properties, throughput, and retry policies on Classic.
2. Provision Artemis with anycast address `orders.in`, an OpenWire acceptor, accounts/permissions, and DLQ.
3. Run the Java smoke test using the same client; follow with rollback, restart, duplicate, and controlled load tests.
4. Decide how to handle Classic's backlog: drain before cutover or use a separately tested message migration tool/process.
5. Shift traffic under control, monitoring `eventId`, backlog, DLQ, and consumer lag; keep a rollback plan ready if results diverge.
6. Only after business behavior is verified should you optimize performance and evaluate moving applications to the Artemis Core client.

## 10. Common Misconceptions

**"Both support JMS so they share the same protocol."** False. JMS defines the API; Classic clients typically speak OpenWire, while Artemis JMS clients typically speak Core.

**"Classic clients connect to Artemis, so feature parity is guaranteed."** Insufficient. You must test routing, subscribers, policies, extensions, and failure scenarios.

**"Artemis doesn't support virtual topics or advisories."** Making an absolute claim like that is wrong. Artemis supports virtual topic translation and advisory options in its OpenWire layer, though configuration and testing per use case are required.

**"Using the same name `orders` means queues and topics behave identically."** Uncertain. Artemis distinguishes anycast/multicast and can host multiple queues on one address; routing and subscriptions must be verified.

**"Changing the URI migrates existing stored messages."** False. A connection protocol does not move messages sitting in the old broker's persistence store.

## 11. Self-Practice Questions

1. An app using `org.apache.activemq.ActiveMQConnectionFactory` and `javax.jms.Session` connects to Artemis successfully. Which compatibility layers have you proven, and which remain to be verified?
2. Why do two consumers on a JMS queue typically share work while two independent subscribers on a topic both receive each message? Explain using Artemis addresses and queues.
3. `Consumer.TeamA.VirtualTopic.Invoice` stops receiving events after migration. List at least three hypotheses involving `virtualTopicConsumerWildcards`, routing types, queues, and security.
4. A message with `eventId=evt-77` updates the database successfully, but the JMS transaction rolls back due to a connection drop. How should the handler behave on the next delivery?
5. Design a test proving a payment queue retains data across a broker restart and routes poison messages to the DLQ.

## 12. Official Reference Documentation

- [ActiveMQ Classic – OpenWire](https://activemq.apache.org/components/classic/documentation/openwire): nature of Classic's native protocol.
- [ActiveMQ Classic – Configuring Transports](https://activemq.apache.org/components/classic/documentation/configuring-transports): TCP/OpenWire and client URIs.
- [Artemis – Protocols and Interoperability](https://artemis.apache.org/components/artemis/documentation/latest/protocols-interoperability.html): OpenWire client integration, Core, and acceptors.
- [Artemis – OpenWire](https://artemis.apache.org/components/artemis/documentation/latest/openwire.html): advisories, virtual topic translation, and OpenWire settings.
- [Artemis – Address Model](https://artemis.apache.org/components/artemis/documentation/latest/address-model.html): anycast, multicast, queues, subscriptions, and FQQN.
- [Artemis – Message Redelivery and Undelivered Messages](https://artemis.apache.org/components/artemis/documentation/latest/undelivered-messages.html): redelivery, DLQ, and delivery counts.
- [Artemis – Using JMS or Jakarta Messaging](https://artemis.apache.org/components/artemis/documentation/latest/using-jms.html): distinguishing JMS/Jakarta clients and connection factories.
- [ActiveMQ – Artemis Roadmap to ActiveMQ Next](https://activemq.apache.org/components/classic/documentation/activemq-artemis-roadmap): directional list of corresponding capabilities; always verify against your running version.

**Key takeaway:** OpenWire enables **Classic clients to communicate with an Artemis broker**. Feature equivalence is a conclusion that **must be proven through configuration and business-level testing**, especially for routing, virtual topics, redelivery, DLQ, HA, and operations.

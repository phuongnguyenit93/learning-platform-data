# Creating static destinations and auto-creating destinations when clients connect

> **Chapter:** Classic Routing  
> **Applicable Broker:** Apache ActiveMQ **Classic**; Java examples use JMS (`javax.jms`) with the corresponding Classic client.  
> **Goal:** Learn how to declare queues/topics at broker startup, understand why queues/topics may appear when a producer or consumer connects, and design destination creation permissions, monitoring, and testing to prevent message misrouting in production.

## 1. Problem: a queue appears even though it is not in the configuration

An order processing system has a producer sending commands to `app.orders.process` and a consumer waiting on that exact queue. A deployer accidentally changes the name in the producer to `app.order.process` (missing the `s`):

```text
Producer: app.order.process   -> broker creates a new queue -> messages wait forever
Consumer: app.orders.process  -> the intended queue stays empty
```

By default, ActiveMQ Classic supports **on-demand/dynamic destination creation**. Therefore, a wrong queue name can still be accepted by the broker instead of immediately failing with “queue does not exist”. This is convenient during development but can mask configuration errors in production.

There are two common ways for a destination to exist in the broker:

- **Static destination:** an administrator declares it beforehand in the broker configuration. The broker creates/registers the queue or topic at startup, before any application uses it.
- **Dynamic destination:** a producer, consumer, or administrative operation requests an undeclared destination name, and the broker creates the corresponding destination when processing that operation, if policies/permissions allow it.

**Both approaches create the same kind of queue or topic from the JMS client's perspective.** They differ primarily in **timing, creation permissions, governance, and lifecycle management**, not as a separate message delivery type.

## 2. Understanding “the broker auto-creates destinations when a client connects” accurately

The phrase “auto-create when a client connects” is easily misunderstood. **Merely opening a TCP/JMS connection to the broker does not cause the broker to create every queue the application might use.** A destination is created when the broker processes an operation that actually references it; the exact moment can vary by client type, protocol, and version.

A common sequence of operations:

```mermaid
sequenceDiagram
    participant App as Java JMS client
    participant Broker as ActiveMQ Classic
    App->>Broker: createConnection/start transport
    Note over Broker: No reason to create any named queue yet
    Note over App: session.createQueue("app.orders.process")
    Note over App: JMS Queue object exists on the client
    App->>Broker: createProducer/createConsumer or send to queue
    Broker->>Broker: Look up destination by type + physical name
    alt Already exists
        Broker-->>App: Use existing destination
    else Does not exist and creation is allowed
        Broker->>Broker: Register dynamic destination
        Broker-->>App: Continue operation
    else Blocked by permissions/policy
        Broker-->>App: JMS operation / authorization error
    end
```

### 2.1. Three objects that must not be equated

| Concept | Example | Meaning |
|---|---|---|
| **JMS Destination object** | `Queue q = session.createQueue("app.orders.process")` | A client-side object representing the logical name; this call alone **does not guarantee the broker has registered the queue** |
| **Broker destination** | Queue `app.orders.process` visible in JMX/web console | The actual queue/topic object inside the broker, with producers/consumers, statistics, policies, and lifecycle |
| **Messages stored in a destination** | Queue with `QueueSize=25` | Pending data; destination existence **does not prove there are messages**, nor does it prove messages are persistent |

Calling `createProducer(...)`, `createConsumer(...)`, or the first `send(...)` may trigger the broker to create/register the destination. **Do not build operational logic that depends on which exact method creates it first**: inspect the actual state on the broker.

### 2.2. A queue and a topic with the same name are still two destinations of different types

```java
Queue commands = session.createQueue("app.orders");
Topic events  = session.createTopic("app.orders");
```

These are two destinations of **different types** even though they share the physical name `app.orders`. A producer sending to the queue will not automatically publish to the topic. Use clear naming conventions, such as `app.orders.command` and `app.orders.event`, and verify both **type + physical name** in monitoring tools.

## 3. Declaring static destinations in `activemq.xml`

In ActiveMQ Classic, declare destinations that should exist immediately at broker startup in the `<destinations>` element, located **inside `<broker>`** according to Classic XML configuration. The following snippet needs to be merged into the existing `broker` section:

```xml
<!-- Inside <broker xmlns="http://activemq.apache.org/schema/core" ...> -->
<destinations>
    <queue physicalName="app.orders.process"/>
    <queue physicalName="app.payments.process"/>
    <queue physicalName="app.orders.DLQ"/>
    <topic physicalName="app.orders.events"/>
</destinations>
```

**Meaning of the declaration:**

- `<queue physicalName="app.orders.process"/>` instructs the broker to have the queue for receiving order processing commands.
- `<queue physicalName="app.orders.DLQ"/>` prepares the queue for investigating failed messages, if the actual DLQ policy points to this name.
- `<topic physicalName="app.orders.events"/>` creates a topic destination. **It does not automatically create durable subscriptions for individual services**, and does not retain all events when no subscriber exists.
- `physicalName` must match **exact** spelling (including case) used by clients.

### 3.1. Configuration procedure on a running broker

1. Choose queue/topic names from the contract between producer and consumer; agree on `Queue`/`Topic` type, owner, ACLs, and policies.
2. Add the entries into `<destinations>` **of the Classic broker** following the XML structure for the exact version.
3. Validate the XML configuration and startup capability in staging before deploying.
4. Start/restart the broker following the operational procedure.
5. **Before starting producer/consumer applications**, open the web console or JMX to confirm the destinations have appeared.
6. Then connect clients and run send/receive/subscribe tests.

A typical way to organize the broker configuration:

```xml
<!-- Abbreviated broker section in Classic activemq.xml -->
<broker xmlns="http://activemq.apache.org/schema/core"
        brokerName="orders-broker"
        persistent="true">

    <destinations>
        <queue physicalName="app.orders.process"/>
        <topic physicalName="app.orders.events"/>
    </destinations>

    <!-- transportConnectors, persistenceAdapter,
         destinationPolicy, security plugins... belong in the actual configuration. -->
</broker>
```

This is an **example fragment**, not a replacement for the full standard ActiveMQ Classic distribution configuration (which typically includes Spring/namespace elements, a persistence adapter, system usage, and transport connectors). Keep the structure and schema matching your system's version.

### 3.2. What happens on restart?

Destinations that are **statically declared** remain in the configuration, so the broker can recreate them after a restart even if there are no clients and the queue is empty. This makes configuration verification easier during deployment.

However, **having a static entry does not guarantee data recovery**. Whether messages survive a crash also depends on `DeliveryMode.PERSISTENT`, broker persistence, transactions, storage, and recovery. A dynamically created queue can also hold persistent messages in the store; do not infer that “dynamic means messages will be lost” or “static means all messages are durable”.

### 3.3. When should destinations be declared statically?

Best suited for destinations that act as **long-lived contracts**:

- Business processing queues: `app.orders.process`, `app.payments.process`.
- Event topics shared by multiple service teams: `app.orders.events`.
- Application-specific dead-letter queues: `app.orders.DLQ`.
- Queues that must be monitored and have permissions granted before the system receives traffic.

There is no need to put every short-lived destination into XML if the architecture has a well-governed dynamic creation flow.

## 4. Dynamic destination creation: default behavior and trigger points

When a destination name is undeclared, a typical Classic broker can create it when a producer or consumer starts using it. In a Java application:

```java
Queue queue = session.createQueue("app.demo.dynamic");
// The line above creates a JMS Queue object.
// The actual broker-side queue creation may happen on a subsequent operation:
MessageProducer producer = session.createProducer(queue);
producer.send(session.createTextMessage("hello"));
```

On a broker with default settings that allow it, the destination `app.demo.dynamic` appears when used. This queue may have no entry at all in `activemq.xml`.

**The exact moment of the creation command may vary:** in one client version, creating the producer causes the broker to register the destination; another version may wait until `send` or a consumer operation. The signal to verify is **the broker seeing the queue/topic**, not merely having a Java object.

### 4.1. What if the destination has no consumer?

For a queue:

- The producer can send successfully and the broker retains messages according to delivery/persistence policies.
- The queue can exist with `ConsumerCount=0` and `QueueSize>0`.
- When a consumer connects to the right queue and receives messages, the backlog decreases according to ack/transaction semantics.

For a topic:

- Messages are delivered to matching subscriptions.
- A **non-durable subscriber** only receives messages while the subscription is active (per the contract and actual state).
- A **durable subscription** is registered separately; a topic existing **does not** mean all messages will be retained indefinitely for an application that has never created a durable subscription.

### 4.2. A producer can turn a configuration mistake into a data error

Suppose a producer has a typo:

```java
Queue queue = session.createQueue("app.ordres.process"); // Typo!
```

In an environment where auto-create is enabled, the broker can create a new queue `app.ordres.process` and store messages there. Operators need to watch for newly appearing queues, rising message counts, and zero consumer counts rather than looking only for errors on the producer side.

**Mitigation:** standardize the destination catalog, use constants/structured configuration, enforce access permissions, and run two-sided contract tests.

## 5. Practical Java JMS example: same client code for static or dynamic

The example below uses the `javax.jms` API and a compatible ActiveMQ Classic client. It focuses on a single queue `app.orders.process`. **There is no separate API for “send to a static queue” vs “send to a dynamic queue”**; the broker determines whether the destination already exists or is created on demand.

### 5.1. Dependency and connection

For a Java project using Maven, declare the Classic client version tested with your system, for example:

```xml
<dependency>
    <groupId>org.apache.activemq</groupId>
    <artifactId>activemq-client</artifactId>
    <version>5.18.7</version>
</dependency>
```

The example uses a version from the Classic 5.x branch and `javax.jms`. In real applications, choose a **client version approved and compatible with your JDK/broker**; do not mix `javax.jms` with `jakarta.jms` or assume every Classic version has the exact same API.

Connect to the broker's transport connector:

```java
import javax.jms.Connection;
import org.apache.activemq.ActiveMQConnectionFactory;

ActiveMQConnectionFactory factory =
        new ActiveMQConnectionFactory("tcp://127.0.0.1:61616");

// A local demo may allow anonymous authentication.
// Production should create connections with securely managed credentials.
Connection connection = factory.createConnection();
```

Use your actual environment's endpoint, TLS, and credentials; port `61616` is just a common example.

### 5.2. Producer sending persistent messages and committing

```java
import javax.jms.Connection;
import javax.jms.DeliveryMode;
import javax.jms.JMSException;
import javax.jms.MessageProducer;
import javax.jms.Queue;
import javax.jms.Session;
import javax.jms.TextMessage;
import org.apache.activemq.ActiveMQConnectionFactory;

public final class SendOrder {
    public static void main(String[] args) throws JMSException {
        String destinationName = args.length > 0
                ? args[0] : "app.orders.process";

        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory("tcp://127.0.0.1:61616");
        Connection connection = factory.createConnection();

        try {
            Session session = connection.createSession(
                    true, Session.SESSION_TRANSACTED);
            try {
                Queue queue = session.createQueue(destinationName);
                MessageProducer producer = session.createProducer(queue);
                try {
                    producer.setDeliveryMode(DeliveryMode.PERSISTENT);

                    TextMessage message =
                            session.createTextMessage("{\"orderId\":\"ORD-42\"}");
                    message.setStringProperty("eventId", "order-42-v1");

                    try {
                        producer.send(message);
                        session.commit();
                        System.out.println("Sent to: " + destinationName);
                    } catch (JMSException | RuntimeException error) {
                        session.rollback();
                        throw error;
                    }
                } finally {
                    producer.close();
                }
            } finally {
                session.close();
            }
        } finally {
            connection.close();
        }
    }
}
```

**Testing two scenarios:**

- `SendOrder app.orders.process`: if the queue is statically declared, the message is routed into the existing queue.
- `SendOrder app.demo.dynamic`: if the broker and permissions allow, a new queue is created on demand and receives the message.

With `SESSION_TRANSACTED`, `session.commit()` completes the send transaction. If `commit()` times out, the producer may not know the final outcome; `eventId`/idempotency is needed to handle retries safely.

### 5.3. Consumer reading and acknowledging with a JMS transaction

```java
import javax.jms.Connection;
import javax.jms.JMSException;
import javax.jms.Message;
import javax.jms.MessageConsumer;
import javax.jms.Queue;
import javax.jms.Session;
import javax.jms.TextMessage;
import org.apache.activemq.ActiveMQConnectionFactory;

public final class ReceiveOrder {
    public static void main(String[] args) throws JMSException {
        String destinationName = args.length > 0
                ? args[0] : "app.orders.process";

        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory("tcp://127.0.0.1:61616");
        Connection connection = factory.createConnection();

        try {
            Session session = connection.createSession(
                    true, Session.SESSION_TRANSACTED);
            try {
                Queue queue = session.createQueue(destinationName);
                MessageConsumer consumer = session.createConsumer(queue);
                try {
                    connection.start();
                    Message received = consumer.receive(5000L);
                    if (received == null) {
                        System.out.println("No message");
                        return;
                    }

                    try {
                        if (!(received instanceof TextMessage)) {
                            throw new IllegalArgumentException(
                                    "Expected TextMessage");
                        }

                        String eventId =
                                received.getStringProperty("eventId");
                        String json = ((TextMessage) received).getText();

                        // Production: enforce DB idempotency keyed by eventId.
                        System.out.println(eventId + ": " + json);
                        session.commit();
                    } catch (JMSException | RuntimeException error) {
                        session.rollback();
                        throw error;
                    }
                } finally {
                    consumer.close();
                }
            } finally {
                session.close();
            }
        } finally {
            connection.close();
        }
    }
}
```

A consumer can also cause the broker to create a queue when attaching to a non-existent name. Therefore, do not use “consumer started without errors” as proof that the queue was provisioned according to contract.

### 5.4. The Queue/Topic API does not determine static vs dynamic

```java
Queue commands = session.createQueue("app.orders.process");
Topic events = session.createTopic("app.orders.events");

// Both return a client-side JMS Destination object.
// Actual existence and policies reside on the ActiveMQ Classic broker.
```

A producer sends to a topic using `session.createProducer(events)`; a consumer receives from a topic using `session.createConsumer(events)`. For a durable subscriber, you also need to configure `clientID` and a subscription name, not merely create the topic:

```java
connection.setClientID("billing-service-instance-01");
Session session = connection.createSession(
        false, Session.CLIENT_ACKNOWLEDGE);
Topic events = session.createTopic("app.orders.events");
MessageConsumer durable =
        session.createDurableSubscriber(events, "billing-orders-events");
connection.start();
```

`clientID` must be managed to avoid conflicts across active connections; using the same subscription name with a different `clientID` can result in a different subscription. With `CLIENT_ACKNOWLEDGE`, calling `acknowledge()` in JMS 1.1 generally acknowledges all messages received in the session, so understand the acknowledgment scope before running multiple consumers on a single session.

## 6. Distinguishing three lifecycles: broker destination, message, and subscription

A destination can appear at startup (static) or from client activity (dynamic), but **message state and subscription state have their own lifecycles**.

| Component | Can be created by | When does it still exist? | What to ensure |
|---|---|---|---|
| Static queue | `<destinations>` in broker config | Recreated after startup per config | Correct name, permissions, policies |
| Dynamic queue | Producer/consumer activity or management | May remain after client disconnect; cleanup depends on config/admin | Watch for stray destinations and quotas |
| Persistent message | Producer sends persistent, broker/transaction accepts | Recovers according to specific persistence guarantees | Store, transaction, ack, disk |
| Non-persistent message | Producer sends non-persistent | No persistent recovery guarantee | Use only when loss is acceptable |
| Static/dynamic topic | Configuration or client activity | Destination type Topic exists in broker | Do not assume durable subscribers exist |
| Durable subscription | JMS subscriber registers durable | Can retain matching messages while subscriber is offline | `clientID`, subscription name, selector |
| Temporary queue/topic | `Session.createTemporaryQueue/Topic` | Tied to connection lifecycle per JMS | Do not use in place of long-lived business queues |

### 6.1. Temporary destinations are a separate mechanism

```java
javax.jms.TemporaryQueue replyQueue = session.createTemporaryQueue();
```

This is a destination intended for patterns like request/reply, managed by the provider and bound to the connection. It is **not the same** as a normal dynamic queue given a long-lived name via `session.createQueue("...")`. Do not add temporary queues to `<destinations>`, and do not design systems to store long-lived business backlogs in temporary destinations.

### 6.2. Pre-creating a topic does not pre-create subscribers

Suppose topic `app.orders.events` is in XML from broker startup. `BillingService` has never created a durable subscription. The producer publishes 1,000 events before Billing is started.

- If Billing only creates a **non-durable subscription**, it will not automatically receive the prior 1,000 events.
- If Billing needs to receive events while offline, it must **register a durable subscription before going offline**, coordinate `clientID`/subscription name accurately, and verify broker policies.
- A static topic helps govern the topic name; **it is not an event history store that can be re-read arbitrarily**.

## 7. Controlling dynamic destination creation with permissions and configuration

The production goal is typically: applications have permission to **send/consume on approved destinations**, but cannot arbitrarily create a thousand new queues.

**Distinction:** declaring `<destinations>` only ensures those destinations are pre-created. **It does not automatically disable auto-creation of other destinations.**

In ActiveMQ Classic, the authorization plugin commonly uses these permissions:

- `read`: consumer/subscriber reads from the destination.
- `write`: producer sends messages to the destination.
- `admin`: administrative destination operations, including creation/deletion along paths that require admin privileges.

### 7.1. Authorization example for known queues/topics

This is an **illustrative plugin snippet** placed inside Classic `<broker>`. Suppose authentication/identity mapping assigns accounts to the groups `orders-producers`, `orders-workers`, `orders-events-consumers`, and `broker-admins`:

```xml
<plugins>
  <authorizationPlugin>
    <map>
      <authorizationMap>
        <authorizationEntries>
          <authorizationEntry
              queue="app.orders.process"
              read="orders-workers"
              write="orders-producers"
              admin="broker-admins"/>

          <authorizationEntry
              topic="app.orders.events"
              read="orders-events-consumers"
              write="orders-producers"
              admin="broker-admins"/>
        </authorizationEntries>
      </authorizationMap>
    </map>
  </authorizationPlugin>
</plugins>
```

In production configurations, you must add full authorization rules for system destinations, DLQs, temporary destinations, and all namespaces in use, along with policies denying out-of-scope actions. **The XML above is not a complete security configuration**: it lacks an authentication provider, TLS, and possibly permissions needed for advisory topics or client frameworks.

Do not share the `broker-admins` account with regular producers/consumers. Also test empirically: some destination creation checks occur during producer/consumer initialization, others only on `send`, and exceptions can surface at different times depending on client/version.

### 7.2. Minimum permission test matrix

| Actor | Action | Expectation in a locked-down system |
|---|---|---|
| `orders-producers` | Send to existing `app.orders.process` | Succeeds if `write` is granted |
| `orders-workers` | Consume from existing `app.orders.process` | Succeeds if `read` is granted |
| `orders-producers` | Send to `app.orders.proces` (typo) | Fails; broker **does not create** a new queue |
| `orders-workers` | Create consumer on an unknown queue name | Fails if destination creation is needed and the actor is unauthorized |
| `broker-admins` | Proactively create an approved destination | Succeeds through controlled administrative mechanisms |
| Unauthenticated user | Subscribe to topic or create queue | Rejected per authentication/authorization configuration |

**Note:** if granting policies use broad wildcards, permissions combined via matching rules can allow unintended actions. Test both **positive and negative** cases with the exact Classic version, client, plugins, and real configuration; do not merely read XML and assume everything is locked down.

### 7.3. Naming policy as part of protection

Reserve separate namespaces:

```text
app.orders.commands.*   (business queues)
app.orders.events.*     (event topics)
app.orders.dlq.*        (dead-letter queues)
app.runtime.reply.*     (if an approved dynamic queue mechanism exists)
ActiveMQ.Advisory.*     (system destinations; avoid using for app names)
```

Destination names should be controlled via code/config review. Never embed `userId`, `orderId`, or correlation IDs directly into a new queue name per request: this causes **cardinality explosion**, complicates authorization and monitoring, and consumes broker resources. Use message properties such as `JMSCorrelationID`, `JMSReplyTo`, or business routing logic instead of creating a separate queue per order.

## 8. Static destinations, auto-create, persistence, and DLQ

### 8.1. A static destination does not determine message persistence

A producer can send non-persistent messages to a statically declared queue. Conversely, a producer can send persistent messages to a dynamically created queue, if broker policy permits.

```java
MessageProducer producer = session.createProducer(queue);
producer.setDeliveryMode(javax.jms.DeliveryMode.PERSISTENT);
producer.send(session.createTextMessage("ORD-42"));
```

Recovery depends on the message delivery mode, broker persistence adapter (such as KahaDB), transactions, storage, and synchronous send/write options. Do not treat “the queue is in XML” as a durability test.

### 8.2. Dead-letter queues: pre-created or dynamic?

ActiveMQ Classic typically has a default dead-letter destination such as `ActiveMQ.DLQ`; if `individualDeadLetterStrategy` is configured, different DLQ names may be used. Actual DLQs are created, used, and managed according to policy. You can statically declare **the exact DLQ name that will be used** in order to:

- Grant restricted permissions only to appropriate services/support staff.
- Configure monitoring and alerting from startup.
- Avoid confusing the DLQ with business queues.
- Easily trace unexpected destination creation.

This example is only meaningful if the destination policy actually routes failures to `app.orders.DLQ`:

```xml
<destinations>
  <queue physicalName="app.orders.process"/>
  <queue physicalName="app.orders.DLQ"/>
</destinations>
```

**Do not assume** the broker will send failed messages to `app.orders.DLQ` just because the queue is declared; you must configure the corresponding redelivery/dead-letter strategy and verify with controlled poison messages.

### 8.3. Acknowledgment does not change destination type

Both static and dynamic queues can use `AUTO_ACKNOWLEDGE`, `CLIENT_ACKNOWLEDGE`, and `SESSION_TRANSACTED`. Messages can return to the queue after a rollback, move to the DLQ after exceeding retries, or expire per policy. If DB processing commits but the client crashes before JMS ack, the broker can redeliver the message: idempotency must be used to prevent duplicate side effects.

## 9. Observing real destinations on ActiveMQ Classic

### 9.1. Web console

When configured, the Classic web console is typically at an administrative endpoint such as `http://localhost:8161/admin` (illustrative local address). Go to the **Queues** or **Topics** screen and check:

- **Destination name and type:** are `app.orders.process` (Queue) and `app.orders.events` (Topic) exact?
- **QueueSize/Pending:** are messages waiting?
- **ConsumerCount:** are consumers attached to the right queue?
- **EnqueueCount/DequeueCount:** is the broker receiving/delivering messages?
- **MemoryPercentUsage** and per-destination metrics if exposed.

The web console/JMX must restrict access, require authentication, and use HTTPS/TLS outside local/test environments. Never expose administrative interfaces publicly.

### 9.2. JMX and checking before clients connect

ActiveMQ Classic's `BrokerViewMBean` typically provides lists of queues/topics to inspect what the broker has registered. Destination MBeans are usually named like:

```text
org.apache.activemq:
  type=Broker,
  brokerName=orders-broker,
  destinationType=Queue,
  destinationName=app.orders.process
```

The exact format/sanitization and display depend on JMX/version configuration. You can use JConsole, a Jolokia/Prometheus exporter if configured, or the broker web console.

**Verification order proving static declaration:**

1. Broker starts with **producers and consumers still stopped**.
2. JMX/console already shows the declared queue/topic names.
3. Start producers/consumers and verify message flow.
4. Restart the broker and repeat step 1.

If the queue only appears after step 3, check whether the XML was actually loaded by the broker or if it was just dynamically created by the application.

### 9.3. Detecting typos and stray destinations

Build a list of **approved destinations** from administrative configuration, then compare it against the runtime list by type + physical name.

Alerts worth tracking:

- A new unknown destination just appeared.
- A new destination has `ConsumerCount=0` and continuously growing `QueueSize`.
- Abnormal increase in the number of queues/topics.
- Topics with no subscribers, queues holding messages for days.
- Increasing messages in the DLQ or no consumer handling it.
- Broker memory/store/temp usage rising alongside destination count.

**Never automatically delete an unknown queue without inspecting it:** it may hold business messages. First identify which producer is sending to it, assess impact, stop the misrouted sends, and plan message migration/reconciliation if needed.

## 10. Managing dynamic destination lifecycle and cleanup

Dynamic creation is convenient in test environments, temporary tenants, integration tests, or certain request/reply workflows. However, when clients disconnect, normal dynamic destinations **do not necessarily disappear immediately**. Distinguish between purging messages, removing consumers, and removing the destination itself from the broker.

### 10.1. Auto-cleaning inactive destinations

ActiveMQ Classic has configuration allowing the broker to periodically remove inactive destinations, for example by combining:

- `gcInactiveDestinations` on a destination policy.
- `inactiveTimeoutBeforeGC` setting the inactivity duration.
- `schedulePeriodForDestinationPurge` on the broker setting the sweep interval.

An **illustrative configuration snippet** specifically for a test namespace:

```xml
<!-- Attribute on <broker ...> -->
<!-- schedulePeriodForDestinationPurge="60000" -->

<destinationPolicy>
  <policyMap>
    <policyEntries>
      <policyEntry
          queue="app.ephemeral.>"
          gcInactiveDestinations="true"
          inactiveTimeoutBeforeGC="300000"/>
    </policyEntries>
  </policyMap>
</destinationPolicy>
```

Combined with the broker attribute:

```xml
<broker xmlns="http://activemq.apache.org/schema/core"
        brokerName="test-broker"
        schedulePeriodForDestinationPurge="60000">

    <!-- ...other broker components... -->
</broker>
```

**Enable this only on genuinely short-lived destination groups**, after testing behavior with pending messages, in-flight messages, durable subscriptions, and producer/consumer reconnects. Do not apply blanket auto-cleanup policies to order processing queues, payment queues, DLQs, or any destination whose backlog must be preserved. Avoid overly broad wildcards such as `queue=">"` unless flows have been classified.

### 10.2. Manual cleanup via administrative tools

ActiveMQ Classic supports administrative create/delete operations on destinations via tools such as the web console or JMX, depending on deployment.

Before deleting a queue:

1. Stop or block producers from sending further messages.
2. Review queue size, in-flight count, scheduled/expired messages, DLQ, and consumer count.
3. Decide whether to drain, move messages, or preserve evidence for handling.
4. Verify no applications still reference the queue name.
5. Perform the operation under administrative privileges and confirm the queue is not recreated by a client.

Deleting a destination can lose access to remaining messages; therefore it is an operational action requiring its own runbook. Keep **deleting a queue** distinct from **purging messages** inside a queue.

## 11. Special pitfalls when running multiple brokers or failover

A queue existing on broker A does not automatically mean it exists on broker B; distinguish the topology:

- **Independent brokers:** `<destinations>` configuration must be deployed consistently across all brokers applications may connect to; dynamic creation on A does not create on B.
- **Network of brokers:** network connectors forward messages/demand per policy; do not treat them as a mechanism to synchronize all static destinations and ACLs. Understand demand forwarding and network TTL in your actual configuration.
- **Failover clients:** when a client switches endpoints, the new broker may recreate destinations on demand if allowed. If the new broker has different policies/ACLs, the same program can succeed on A and fail on B.
- **Shared store/HA setup:** verify metadata, broker identity, and actual recovery mechanisms; do not infer from a destination name that state is synchronized.

Each environment should have configuration management to prevent drift between staging, production, and standby nodes, along with post-deploy destination inventory comparisons.

## 12. Comparison table for choosing the creation approach

| Criterion | Static in `activemq.xml` | Dynamic by client/broker on use |
|---|---|---|
| Time of appearance | At broker startup, if config is valid | When broker handles an operation needing the destination, depending on policy and permissions |
| Who controls names | Admins / config review | Caller can determine names if granted permission |
| Typo detection | Lower risk if creation permissions are locked down | Misspelled names can silently become another queue/topic |
| Deployment | Usually requires config change and broker restart/redeploy | Does not necessarily require editing broker config files |
| Destination count scaling | Suits a stably governed list | Suits a **bounded** dynamic count |
| ACL, auditing | Easy to whitelist and pre-grant permissions | Requires careful patterns, quotas, and monitoring |
| Data durability | Determined by message delivery mode and persistence | Also determined by message delivery mode and persistence |
| Cleanup | Managed via config lifecycle and admin tools | Requires lifecycle/GC/cleanup procedures |
| Best suited for | Business queues, event topics, DLQs | Test namespaces, temporary flows, or services with governed dynamic lifecycles |

**Pragmatic recommendation:** fixed business queues/topics should have a **source of truth** for names, permissions, and policies, such as XML/managed configuration. For dynamic flows, require dedicated namespaces, limits, auditing, and cleanup. Regardless of approach, testing the correctness of message routing remains mandatory.

## 13. Hands-on exercises with verification criteria

Prepare an ActiveMQ Classic broker running at `tcp://127.0.0.1:61616` in a test environment, enable JMX/console, and use the two programs `SendOrder` and `ReceiveOrder` above.

### Practice A — Static destination exists before clients

1. Add the two queue/topic entries to `<destinations>`.
2. Start the broker, keeping producer/consumer stopped.
3. Check JMX/console: `app.orders.process` and `app.orders.events` must be present.
4. Run `SendOrder app.orders.process` and confirm enqueue count increases.
5. Run `ReceiveOrder app.orders.process` and confirm the message is received, committed, and pending queue count decreases.

**Pass when:** both destinations appear before the app runs, the queue receives the expected message, and no near-duplicate destination is created from a typo.

### Practice B — Dynamic destination created on demand

1. Do not declare `app.demo.dynamic` in XML.
2. Start the broker and verify this queue does not exist yet (in a fresh/cleaned test environment).
3. Run `SendOrder app.demo.dynamic`.
4. Verify the queue now appears on the broker with pending messages.
5. Run `ReceiveOrder app.demo.dynamic` and confirm the message is processed.
6. Disconnect clients and observe whether the queue remains visible per policy.

**Pass when:** you observe the transition from “queue does not exist” to “queue exists” tied to usage; do not infer that `createQueue()` alone is the broker destination creation event.

### Practice C — Verify typos are blocked

1. Configure producer permissions to allow only `write` on `app.orders.process`, without `admin` permission to create unapproved destinations.
2. Using the regular producer user, try `SendOrder app.ordres.process`.
3. Confirm the operation is rejected and the misspelled queue **does not appear**.
4. Using an admin account in the test environment, retry to observe the permitted dynamic creation path.
5. Inspect client exception logs, security audits, and the broker's destination inventory.

**Pass when:** effective permissions protect the contract, not just policy on paper. If the wrong queue is still created, inspect authorization matching/wildcards and how the client sends.

### Practice D — Static topic differs from durable subscription

1. Pre-create `app.orders.events` in broker XML.
2. Send an event while no subscriber exists.
3. Start a non-durable consumer; record events received after subscribing.
4. Create a durable subscriber with a dedicated `clientID`; take the subscriber offline, send another event, then reconnect with the same identity.
5. Compare received events against the time the subscription was created.

**Pass when:** the learner accurately explains why a static topic does not automatically provide replay for clients without an existing durable subscription.

### Practice E — Observing stray destinations

1. In test, intentionally send to three names: `app.orders.process`, `app.order.process`, and `app.ordres.process` while auto-create is enabled.
2. Inspect the resulting queue list; find which queues have no consumers and have pending messages.
3. Propose how to fix client names, drain/move messages, and block creation of unlisted names.
4. Only clean up test queues after confirming remaining data does not need to be kept.

**Pass when:** routing bugs are properly distinguished from broker failures, without deleting business messages just to “clean up the dashboard”.

## 14. Symptom-based troubleshooting

| Symptom | Causes worth checking | Resolution |
|---|---|---|
| Queue missing right after broker startup | Entry not inside the `<broker><destinations>` actually loaded; wrong environment file; invalid XML | Check startup logs, mounted XML, and console/JMX before clients run |
| Send succeeds but consumer does not receive | Typo/case mismatch, Queue vs Topic mismatch, consumer connected to different broker, selector mismatch | Compare destination type/name, broker endpoint, `ConsumerCount`, queue pending |
| Producer rejected when queue does not exist yet | Authorization `admin`/`write`, destination policy, authn, or broker plugin | Read the exact exception, test with the right account and negative tests |
| Producer runs but creates lots of new queues | Dynamic names from user/request ID, config concatenation, retries creating new names | Move request ID to a message property, enforce naming policy and quotas |
| Queue disappears after an idle period | Inactive destination GC or admin tool deletion | Check `gcInactiveDestinations`, purge interval, audit logs, and owner |
| Queue still visible after all clients stop | Dynamic destinations do not auto-delete immediately; policy retains it or messages remain | Check lifecycle and GC criteria; do not delete while pending messages exist |
| Pre-created topic has no past events | Non-durable subscription or durable subscription created after events were published | Verify subscription semantics, `clientID`, and register durable before going offline |
| Expected DLQ has no messages | Dead-letter strategy does not point to the created DLQ, or redelivery threshold not yet reached | Check policy, roll back enough times, and read broker metrics |
| Different behavior during failover | Nodes have different destination/security config, different network brokers, or different durable state | Compare configs across nodes; test failover + inventory |
| Destination remains but data lost after crash | Non-persistent messages, uncommitted transaction, or store/recovery issue | Check delivery mode, persistence, journal/KahaDB, and repeat fault injection |

## 15. Production deployment checklist

- [ ] Every queue/topic is classified as **static or dynamic**, with a clear owner and purpose.
- [ ] Names are managed consistently across producers, consumers, config, and monitoring.
- [ ] Governed business queues/topics are declared in `<destinations>` or a controlled configuration source.
- [ ] Broker JMX/console is checked **before apps connect** to prove static destinations.
- [ ] JMS `createQueue/createTopic` is not mistaken for guaranteed broker destination creation.
- [ ] `read/write/admin` permissions and authentication/TLS are enforced per group, with negative tests for wrong names.
- [ ] Dashboards/alerts exist for unknown destinations, queues without consumers, and rising pending/oldest message age.
- [ ] Temporary destinations are not used as durable business queues.
- [ ] Durable topic subscriptions are verified independently of topic existence.
- [ ] Dynamic destinations have naming limits and clear cleanup; business queues are not auto-GC'd.
- [ ] DLQ names match dead-letter strategy configuration, with a redrive procedure.
- [ ] Restart/failover, persistence, retry, and message idempotency are verified when switching brokers.
- [ ] A plan exists to inventory and handle messages in mistakenly created queues before deletion.

## 16. Further reading

1. [ActiveMQ Classic — How do I create new destinations?](https://activemq.apache.org/components/classic/documentation/how-do-i-create-new-destinations): creating queues/topics and declaring destinations.
2. [ActiveMQ Classic — Security](https://activemq.apache.org/components/classic/documentation/security): authentication, authorization, and read/write/admin permissions.
3. [ActiveMQ Classic — Authorization](https://activemq.apache.org/components/classic/documentation/authorization): destination mapping rules and entry permissions.
4. [ActiveMQ Classic — Delete Inactive Destinations](https://activemq.apache.org/components/classic/documentation/delete-inactive-destinations): garbage collection and idle destination purge configuration.
5. [ActiveMQ Classic — What is the Prefetch Limit For?](https://activemq.apache.org/components/classic/documentation/what-is-the-prefetch-limit-for): consumer prefetch and delivery under backlog.
6. [ActiveMQ Classic — Message Redelivery and DLQ Handling](https://activemq.apache.org/components/classic/documentation/message-redelivery-and-dlq-handling): redelivery and dead-letter strategies.
7. [ActiveMQ Classic — JMS Destinations](https://activemq.apache.org/components/classic/documentation/jms-destinations): queue/topic model and destination policies.

> **Key takeaway:** in Classic, static declarations place destinations into the broker at startup; dynamic creation allows the broker to add destinations on demand when actually used by clients. Both rely on **type + physical name**, and **do not replace** permission controls, persistence, acks, DLQs, or subscription management. For production, naming policies and tests that block accidental queue creation are just as important as `<destinations>` configuration.

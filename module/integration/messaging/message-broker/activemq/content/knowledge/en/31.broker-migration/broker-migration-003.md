# Mapping Queues, Topics, and Virtual Topics to the Target Model

> **Chapter:** Broker Migration  
> **Module:** `INTEGRATION_MESSAGING_MESSAGE_BROKER_ACTIVEMQ` — Apache ActiveMQ Classic and Artemis in asynchronous communication using queues, topics, routing, and JMS; hands-on Java producers/consumers, acknowledgment, transactions, redelivery, DLQs, security, and reliable broker operations.  
> **Scope:** Destination mapping from ActiveMQ Classic to Apache ActiveMQ Artemis. The focus is preserving **delivery semantics** when migrating Queues, Topics, and Virtual Topics; identical destination names do not guarantee identical semantics.

## 1. Start from Semantics, Not Destination Names

A Classic system has three flow types:

- **Orders.Command:** a queue for a worker pool processing commands; each message is received by one consumer in the pool.
- **Orders.Events:** a topic so billing, analytics, and audit each receive every event.
- **VirtualTopic.OrderConfirmed:** the producer publishes once; each consumer group receives its own copy via queues named **Consumer.<group>.VirtualTopic.OrderConfirmed**.

When migrating to Artemis, the goal is to preserve these contracts. Simply creating destinations with the same names can cause subtle failures:

- A Topic created as an ANYCAST queue causes subscribers to compete instead of each receiving a copy.
- A Virtual Topic turned into a plain topic loses isolated queue backlogs and competing-consumer groups.
- A Queue created as MULTICAST delivers a copy to every consumer instead of load-balancing.
- A durable subscription with a changed client ID/name causes the broker to create a new subscription, stranding the old backlog.
- Different queue filters/selectors drop messages from expected flows.
- Changed DLQ or expiry policies route failed messages elsewhere or expire them prematurely.

**Mapping principle:** first determine who must receive messages, how many delivery copies should exist, how long messages must be retained while consumers are offline, and which consumers may compete on the same backlog. Only then choose the address, routing type, and queues in Artemis.

~~~mermaid
flowchart TD
    A["Classic destination inventory"] --> B{"Delivery contract"}
    B -->|"One worker gets each message"| Q["Artemis ANYCAST address + queue"]
    B -->|"Each subscriber gets a copy"| T["Artemis MULTICAST address + subscriptions"]
    B -->|"Each consumer group gets a copy"| V["MULTICAST address + one queue per group"]
    Q --> C["Map ACL, selectors, DLQ, expiry"]
    T --> C
    V --> C
    C --> D["Provision + client mapping + cutover tests"]
~~~

## 2. Inventory Classic Before Migrating

A destination name is only part of the data you need to collect. For each destination, document:

| Attribute | Questions to Answer |
|---|---|
| Type | Queue, Topic, or Virtual Topic? |
| Producer | Which applications publish/send? Which protocol? |
| Consumer | Single consumer, competing pool, or multiple independent subscribers? |
| Durability | Are messages persistent? Are topic subscriptions durable? |
| Offline behavior | When consumers are offline, where are messages held and for how long? |
| Selector | Are there consumer/subscription selectors? Which properties are filtered? |
| Ordering | Queue-wide FIFO, per-group, or no ordering guarantee? |
| Redelivery | Max attempts, delay, backoff, and poison-message handling? |
| DLQ/expiry | Which dead-letter destination and expiry destination? |
| Security | Which users/roles send, consume, browse, create, or delete? |
| Volume | Messages/s, p95 size, peak backlog, retention, and subscription count? |
| Ownership | Which team owns the destination and is responsible for cutover? |

### 2.1. Distinguishing Queue, Topic, and Virtual Topic in Classic

| Classic Pattern | How Producers Send | How Consumers Receive | Delivery Contract |
|---|---|---|---|
| Queue `Orders.Command` | Send to queue | Multiple consumers read the same queue | One delivery is processed by one consumer; competing consumers share load |
| Topic `Orders.Events` | Publish to topic | Each subscription receives matching messages | One publish can produce one delivery per subscriber |
| Virtual Topic `VirtualTopic.OrderConfirmed` | Publish to topic `VirtualTopic.*` | Consumers read queue `Consumer.<group>.VirtualTopic.*` | Each group has its own backlog; consumers within the same group compete |

### 2.2. What Does a Classic Virtual Topic Actually Do?

A Virtual Topic combines publish/subscribe with a dedicated queue for each consumer group. Example:

~~~text
Producer
   |
   | publish Topic: VirtualTopic.OrderConfirmed
   v
Classic broker
   |
   +--> Queue: Consumer.Billing.VirtualTopic.OrderConfirmed
   |       +--> billing-worker-1
   |       +--> billing-worker-2       (competing consumers)
   |
   +--> Queue: Consumer.Analytics.VirtualTopic.OrderConfirmed
   |       +--> analytics-worker-1
   |
   +--> Queue: Consumer.Audit.VirtualTopic.OrderConfirmed
           +--> audit-worker-1
           +--> audit-worker-2          (competing consumers)
~~~

Billing, analytics, and audit each receive their own copy. The two billing workers split the billing queue; analytics does not compete with billing. This behavior must be preserved during broker migration.

The name **Consumer.Billing.VirtualTopic.OrderConfirmed** is a real queue destination in the Classic model, not the name of a durable topic subscription. Each consumer group is represented by a queue prefix and maintains its own queue backlog.

### 2.3. Inspecting the Active Virtual Topic Interceptor

Classic typically configures Virtual Topics via a destination interceptor, for example:

~~~xml
<destinationInterceptors>
    <virtualDestinationInterceptor>
        <virtualDestinations>
            <virtualTopic name="VirtualTopic.>"
                         prefix="Consumer.*."/>
        </virtualDestinations>
    </virtualDestinationInterceptor>
</destinationInterceptors>
~~~

This is a fragment to merge with your existing `activemq.xml` and verify against the actual running release/configuration. The system may have customized the prefix, wildcard, or destination policies. Do not assume every broker uses `Consumer.*.`.

Some systems also have custom consumer prefixes/suffixes, selectors, or queue creation policies. Pull **actually existing destinations** from runtime/management, not just names from source code.

## 3. Mapping Chart to Artemis

Artemis separates **address** (routing point) and **queue** (where message references are stored for dispatch). The routing type determines whether a message goes to a single `ANYCAST` queue or multiple `MULTICAST` queues.

| Classic | Target Artemis | Behavior to Preserve |
|---|---|---|
| Queue Orders.Command | Address Orders.Command, ANYCAST queue Orders.Command | Competing consumers share one backlog |
| Topic Orders.Events | Address Orders.Events, MULTICAST; dedicated queue/subscription per subscriber | Each subscription receives one copy |
| Durable Topic subscription | MULTICAST address + JMS/provider-managed durable subscription queue | Same subscription identity recovers backlog |
| Virtual Topic VirtualTopic.OrderConfirmed | MULTICAST address of same name + one logical queue per consumer group | Each group has its own backlog; consumers in group compete |
| Consumer.Billing.VirtualTopic.OrderConfirmed | Queue on address VirtualTopic.OrderConfirmed, accessed via FQQN | Billing workers read from the same group queue |
| Classic DLQ | Artemis dead-letter address/queue per policy | Poison messages retained and investigated in the right place |
| Expiry destination | Artemis expiry address/queue per policy | Expired messages routed intentionally |

Artemis's **FQQN (Fully Qualified Queue Name)** has the form:

~~~text
<address>::<queue>
~~~

It identifies a specific queue bound to an address. For Virtual Topic mapping, producers send to topic/address `VirtualTopic.OrderConfirmed`, while consumers read their group queue via FQQN:

~~~text
VirtualTopic.OrderConfirmed::Consumer.Billing.VirtualTopic.OrderConfirmed
~~~

Do not use the bare queue name `Consumer.Billing.VirtualTopic.OrderConfirmed` when the queue is bound to address `VirtualTopic.OrderConfirmed` and clients need to read that exact queue; a bare queue name may cause the client to look up or auto-create a different address. Use FQQN to specify both parts explicitly.

## 4. Mapping Queues: Classic Queue to Artemis ANYCAST

### 4.1. Semantics to Preserve

A Classic Queue typically has one logical backlog; multiple consumers receive messages with competing-consumer semantics. A message is delivered to one consumer at a time, and after ACK/commit it is no longer available to other consumers.

Artemis models this with an `ANYCAST` address and queue. For a single queue of the same name, you can declare:

~~~xml
<addresses>
    <address name="Orders.Command">
        <anycast>
            <queue name="Orders.Command"/>
        </anycast>
    </address>
</addresses>
~~~

This is a fragment for the `<addresses>` section in `broker.xml`; merge it into your existing configuration rather than creating duplicate elements. If queues are provisioned via management/CLI or auto-create policy, verify the actual routing type is `ANYCAST`.

### 4.2. Java Producer and Consumer

Using the Artemis Jakarta JMS client:

~~~java
Queue queue = context.createQueue("Orders.Command");

context.createProducer()
       .setDeliveryMode(DeliveryMode.PERSISTENT)
       .send(queue, message);
~~~

Consumer in a worker pool:

~~~java
Queue queue = context.createQueue("Orders.Command");

try (JMSConsumer consumer = context.createConsumer(queue)) {
    Message message = consumer.receive(5000);
    if (message != null) {
        // Process business logic and ACK per session/transaction policy.
    }
}
~~~

Multiple consumers creating consumers on the same `Orders.Command` queue share the load. Do not create a multicast queue per worker if the system expects competing consumers; that turns one delivery into multiple deliveries.

### 4.3. Queues with Selectors

Classic consumers can use JMS selectors on message properties. Artemis also supports selectors, but you must preserve exact property names/types and test unmatched messages.

~~~java
JMSConsumer consumer = context.createConsumer(
        context.createQueue("Orders.Command"),
        "tenant = 'acme' AND commandType = 'capture'");
~~~

A selector does not create separate quotas or backlogs per tenant. If each tenant has distinct retention/SLA/ACL requirements, consider separate queues instead of pooling everything into one queue and relying solely on selectors.

## 5. Mapping Topics: Classic Topic to Artemis MULTICAST

### 5.1. Topic Semantics

A Classic Topic distributes events to matching subscriptions. Each subscriber has independent delivery. A slow subscriber must not allow another subscriber to ACK on its behalf.

Artemis uses a `MULTICAST` address. Each subscription corresponds to its own queue; for durable subscriptions, the subscription queue is retained across subscriber offline periods according to broker policy.

~~~xml
<addresses>
    <address name="Orders.Events">
        <multicast/>
    </address>
</addresses>
~~~

Producer sending to a JMS Topic:

~~~java
Topic topic = context.createTopic("Orders.Events");

context.createProducer()
       .setDeliveryMode(DeliveryMode.PERSISTENT)
       .send(topic, event);
~~~

Each matching subscription receives its own copy. Do not map a topic to `ANYCAST`: if multiple subscribers read the same `ANYCAST` queue, they will compete with one another and events will no longer be broadcast to every subscriber.

### 5.2. Non-Durable and Durable Subscriptions

| Type | Offline Subscriber | Data to Retain |
|---|---|---|
| Non-durable | No long-term backlog for stopped subscribers | Only messages while the subscription is active |
| Durable | Matching messages can be held in the subscription queue | Subscription identity and message persistence |
| Shared durable | Multiple consumers share a subscription per JMS/provider semantics | Requires testing concurrency, ordering, and ownership |

For durable subscriptions, `clientID` and `subscriptionName` must remain stable per contract. Do not use a new Pod name/UUID on every deployment if you want to recover the existing subscription. Closing a consumer is not the same as unsubscribing; calling `unsubscribe` can delete the subscription and its backlog.

### 5.3. Jakarta JMS Durable Consumer Example

~~~java
try (JMSContext context = factory.createContext(
        user, password, JMSContext.SESSION_TRANSACTED)) {
    context.setClientID("billing-service");
    Topic topic = context.createTopic("Orders.Events");

    try (JMSConsumer consumer = context.createDurableConsumer(
            topic,
            "billing-v1",
            "eventType = 'invoice.created'",
            false)) {
        Message message = consumer.receive(5000);
        if (message != null) {
            // Process business logic, then commit the JMS transaction.
            context.commit();
        }
    }
}
~~~

The client ID must be set before creating the consumer. Closing the consumer/context does not unsubscribe the durable subscription. Older Classic clients may use the `javax.jms` namespace; the Artemis Jakarta client uses `jakarta.jms`. Do not mix the two namespaces in the same application.

When migrating subscriptions, inventory `clientID`, subscription name, selector, `noLocal`, and durable/shared mode. If the selector changes, consider versioning a new subscription and draining the old backlog before retiring it.

## 6. Mapping Virtual Topics: MULTICAST Address + One Queue per Group

This is the part that requires the closest attention when migrating from Classic to Artemis.

### 6.1. Source and Target Example

Classic producer:

~~~java
Topic virtualTopic = session.createTopic(
        "VirtualTopic.OrderConfirmed");
producer.send(virtualTopic, message);
~~~

Classic consumer group Billing:

~~~java
Queue billingQueue = session.createQueue(
        "Consumer.Billing.VirtualTopic.OrderConfirmed");
MessageConsumer billingConsumer =
        session.createConsumer(billingQueue);
~~~

Artemis keeps the producer topic name and creates a `MULTICAST` address with one queue per group:

~~~xml
<addresses>
    <address name="VirtualTopic.OrderConfirmed">
        <multicast>
            <queue name="Consumer.Billing.VirtualTopic.OrderConfirmed"/>
            <queue name="Consumer.Analytics.VirtualTopic.OrderConfirmed"/>
            <queue name="Consumer.Audit.VirtualTopic.OrderConfirmed"/>
        </multicast>
    </address>
</addresses>
~~~

The producer publishes to `VirtualTopic.OrderConfirmed`. Artemis routes a queue reference to each configured group queue. Billing consumers read the exact queue via FQQN:

~~~java
Queue billingGroup = context.createQueue(
        "VirtualTopic.OrderConfirmed"
        + "::Consumer.Billing.VirtualTopic.OrderConfirmed");

JMSConsumer consumer = context.createConsumer(billingGroup);
~~~

Analytics and Audit use their corresponding FQQNs. Multiple Billing workers read **the same FQQN** to share load; they do not create a new queue per worker.

### 6.2. Routing Model After Migration

~~~mermaid
flowchart TD
    P["Producer: Topic VirtualTopic.OrderConfirmed"] --> A["Artemis MULTICAST address"]
    A --> B["Queue Consumer.Billing..."]
    A --> C["Queue Consumer.Analytics..."]
    A --> D["Queue Consumer.Audit..."]
    B --> B1["Billing worker 1"]
    B --> B2["Billing worker 2"]
    C --> C1["Analytics worker"]
    D --> D1["Audit worker 1"]
    D --> D2["Audit worker 2"]
~~~

Result:

- One published event is routed to every declared group queue.
- The Billing backlog is independent of the Analytics backlog.
- Billing workers compete on the Billing queue.
- Analytics never steals messages from the Billing queue.
- A new subscriber group only receives messages published after its queue is provisioned; if historical events are needed, a separate replay/backfill is required.

### 6.3. Why Not Just Create One Topic Subscriber per Service?

Virtual Topic queue groups and durable subscriptions can both retain messages when consumers are offline, but they organize consumers differently:

- **Virtual Topic queue group:** multiple consumers in the same group compete on a single queue with its own queue backlog and management controls.
- **Unshared durable subscription:** a durable subscription has its own identity, typically bound to a single logical subscriber.
- **Shared durable subscription:** multiple consumers share a subscription per JMS/provider semantics; client compatibility and ordering must be tested.

Virtual Topics are often chosen because teams want to scale consumers using queue semantics, isolate per-group backlogs, and avoid assigning unique durable client IDs per instance. When mapping, queue-per-group + FQQN is direct, observable, and easy to control.

### 6.4. Group Queues Must Be Pre-Provisioned or Controlled by Policy

Do not assume the broker automatically creates all `Consumer.*.VirtualTopic.*` queues the way Classic's interceptor does. In Artemis, address/queue configuration, management APIs, or automation must create the group queues and bind them to the multicast address. If a client connects to an FQQN for a nonexistent queue, auto-create behavior may create an unintended destination or return an error depending on policy and version.

With a large number of Virtual Topics/groups, use controlled manifest/config generation from the inventory. Do not grant application users arbitrary queue creation rights if that could spawn unmonitored backlogs or destinations.

### 6.5. Consumer Group Selectors

If Billing only receives one event type, you can attach a filter to its group queue:

~~~xml
<address name="VirtualTopic.OrderConfirmed">
    <multicast>
        <queue name="Consumer.Billing.VirtualTopic.OrderConfirmed">
            <filter string="eventType = 'order.confirmed'"/>
        </queue>
        <queue name="Consumer.Analytics.VirtualTopic.OrderConfirmed"/>
    </multicast>
</address>
~~~

Queue filters apply when routing into the group queue; consumer selectors apply when dispatching to consumers. Do not combine both without understanding the combined result. Test matching/non-matching messages and verify events are not accidentally dropped from all queues.

## 7. Mapping Selectors, Message Groups, Priority, and Ordering

### 7.1. Selectors

- Inventory actual selectors on queue consumers and topic subscriptions.
- Preserve property names, types, and null behavior.
- Run positive and negative tests for every selector.
- A selector is not equivalent to an ACL: it filters messages, not access rights.
- If Artemis queue filters route Virtual Topic groups, verify filters do not drop events meant for other groups.

### 7.2. Message Groups

Classic and Artemis support message grouping via `JMSXGroupID` according to provider semantics. If the source uses group IDs to preserve per-order/per-account ordering, preserve the key format and test:

~~~java
message.setStringProperty("JMSXGroupID", orderId);
~~~

In Virtual Topics, group queues are the distribution layer across consumer groups; `JMSXGroupID` is the distribution layer inside each group queue. These two meanings of "group" are distinct:

- Queue `Consumer.Billing...` separates the Billing application group from Analytics.
- `JMSXGroupID` equal to `order-42` keeps messages for the same order affine/ordered within the Billing queue.

Do not change the group ID or convert a queue to a topic if the business requires per-aggregate ordering. Consumers must still process sequentially and idempotently; correct broker dispatch does not guarantee DB side effects complete in order if the application processes asynchronously in parallel.

### 7.3. Priority

JMS priority ranges from 0–9, though dispatch behavior can vary by broker/version/configuration. Check Classic `prioritizedMessages` if the source relies on priority ordering; benchmark target Artemis separately. Do not assume higher priority preempts already-delivered messages or guarantees total ordering.

### 7.4. Ordering and Concurrency

| Model | What Can Be Preserved | What Should Not Be Promised |
|---|---|---|
| Single-consumer `ANYCAST` queue | Dispatch order under normal configuration | Business completion order with async handlers |
| Multi-consumer `ANYCAST` queue | Competing delivery | Total processing order |
| `MULTICAST` Topic | Each subscription has its own delivery stream | Synchronized ordering across all subscribers |
| Virtual Topic queue per group | Ordering/affinity within each queue per broker/group semantics | A single global order across groups |
| Aggregate-keyed Group ID | Affinity for the same key within a queue | Global order across queues or after replay |

## 8. Mapping DLQ and Expiry Policies

Do not transfer DLQ names mechanically. Classic often uses a shared dead-letter destination or per-destination DLQs via `deadLetterStrategy`. Artemis uses `dead-letter-address` and `expiry-address` inside `address-settings`.

Artemis example for an order flow:

~~~xml
<addresses>
    <address name="DLQ.Orders">
        <anycast>
            <queue name="DLQ.Orders"/>
        </anycast>
    </address>
    <address name="Expiry.Orders">
        <anycast>
            <queue name="Expiry.Orders"/>
        </anycast>
    </address>
</addresses>

<address-settings>
    <address-setting match="Orders.#">
        <dead-letter-address>DLQ.Orders</dead-letter-address>
        <expiry-address>Expiry.Orders</expiry-address>
        <max-delivery-attempts>5</max-delivery-attempts>
        <redelivery-delay>1000</redelivery-delay>
    </address-setting>
    <address-setting match="VirtualTopic.OrderConfirmed">
        <dead-letter-address>DLQ.Orders</dead-letter-address>
        <expiry-address>Expiry.Orders</expiry-address>
        <max-delivery-attempts>5</max-delivery-attempts>
        <redelivery-delay>1000</redelivery-delay>
    </address-setting>
</address-settings>
~~~

This is an example policy; verify wildcard syntax and match precedence for your Artemis version. If multiple queue groups require separate DLQs, create distinct dead-letter addresses/queues or targeted per-address/per-queue policies. Do not mix Billing poison messages with Audit if operations require separate ownership.

During migration, verify max delivery attempts, redelivery delay/backoff, DLQ destinations, browse/replay permissions, expiry/TTL, and original metadata/event IDs. Replay requires idempotency; never blindly republish in bulk into production.

## 9. Java/Jakarta JMS Lab: Virtual Topic Producer and Consumer Groups on Artemis

The lab uses Java 17, Jakarta JMS 3.1, and the Artemis Jakarta client. It demonstrates **a producer sending to a topic** and two Billing workers competing on the Billing group queue, while Analytics receives an independent copy.

### 9.1. Maven

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>lab</groupId>
  <artifactId>classic-to-artemis-destination-map</artifactId>
  <version>1.0.0</version>
  <properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
  </properties>
  <dependencies>
    <dependency>
      <groupId>org.apache.activemq</groupId>
      <artifactId>artemis-jakarta-client</artifactId>
      <version>2.40.0</version>
    </dependency>
    <dependency>
      <groupId>jakarta.jms</groupId>
      <artifactId>jakarta.jms-api</artifactId>
      <version>3.1.0</version>
    </dependency>
  </dependencies>
  <build>
    <plugins>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-compiler-plugin</artifactId>
        <version>3.13.0</version>
      </plugin>
      <plugin>
        <groupId>org.codehaus.mojo</groupId>
        <artifactId>exec-maven-plugin</artifactId>
        <version>3.5.0</version>
      </plugin>
    </plugins>
  </build>
</project>
~~~

### 9.2. Java Program

File `src/main/java/lab/VirtualTopicMappingLab.java`:

~~~java
package lab;

import java.util.UUID;

import jakarta.jms.ConnectionFactory;
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSConsumer;
import jakarta.jms.JMSContext;
import jakarta.jms.Message;
import jakarta.jms.Queue;
import jakarta.jms.TextMessage;
import jakarta.jms.Topic;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public final class VirtualTopicMappingLab {
    private static final String TOPIC = "VirtualTopic.OrderConfirmed";
    private static final String BILLING_FQQN =
            TOPIC + "::Consumer.Billing.VirtualTopic.OrderConfirmed";
    private static final String ANALYTICS_FQQN =
            TOPIC + "::Consumer.Analytics.VirtualTopic.OrderConfirmed";
    private static final String COMMAND_QUEUE = "Orders.Command";

    private VirtualTopicMappingLab() {}

    public static void main(String[] args) throws Exception {
        if (args.length == 0) {
            throw new IllegalArgumentException(
                    "publish | billing | analytics | queue-send | queue-consume");
        }

        String url = System.getenv().getOrDefault(
                "BROKER_URL", "tcp://127.0.0.1:61616");
        String user = required("BROKER_USER");
        String password = required("BROKER_PASSWORD");

        try (ActiveMQConnectionFactory factory =
                     new ActiveMQConnectionFactory(url)) {
            switch (args[0]) {
                case "publish" -> publish(factory, user, password);
                case "billing" -> consumeGroup(
                        factory, user, password, BILLING_FQQN, "billing");
                case "analytics" -> consumeGroup(
                        factory, user, password, ANALYTICS_FQQN, "analytics");
                case "queue-send" -> sendQueue(factory, user, password);
                case "queue-consume" -> consumeQueue(factory, user, password);
                default -> throw new IllegalArgumentException(
                        "Unknown mode: " + args[0]);
            }
        }
    }

    private static void publish(
            ConnectionFactory factory, String user, String password) {
        try (JMSContext context = factory.createContext(
                user, password, JMSContext.SESSION_TRANSACTED)) {
            Topic topic = context.createTopic(TOPIC);

            for (int i = 1; i <= 20; i++) {
                String eventId = "evt-" + UUID.randomUUID();
                String orderId = "order-" + (i % 5);

                TextMessage event = context.createTextMessage(
                        "OrderConfirmed orderId=" + orderId);
                event.setStringProperty("eventId", eventId);
                event.setStringProperty("eventType", "order.confirmed");
                event.setStringProperty("orderId", orderId);
                event.setStringProperty("JMSXGroupID", orderId);

                context.createProducer()
                        .setDeliveryMode(DeliveryMode.PERSISTENT)
                        .send(topic, event);
            }

            context.commit();
            System.out.println("PUBLISH_COMMITTED count=20");
        }
    }

    private static void consumeGroup(
            ConnectionFactory factory, String user, String password,
            String fqqn, String groupName) {
        try (JMSContext context = factory.createContext(
                user, password, JMSContext.SESSION_TRANSACTED)) {
            Queue groupQueue = context.createQueue(fqqn);
            try (JMSConsumer consumer = context.createConsumer(groupQueue)) {
                System.out.println("GROUP_READY group=" + groupName
                        + " destination=" + fqqn);

                for (int i = 0; i < 20; i++) {
                    Message message = consumer.receive(5000);
                    if (message == null) {
                        break;
                    }

                    String eventId =
                            message.getStringProperty("eventId");
                    String orderId =
                            message.getStringProperty("orderId");

                    System.out.println("DELIVERED group=" + groupName
                            + " eventId=" + eventId
                            + " orderId=" + orderId
                            + " deliveryCount="
                            + (message.propertyExists("JMSXDeliveryCount")
                               ? message.getIntProperty("JMSXDeliveryCount")
                               : 1));

                    // Production: commit DB inbox + business effect first.
                    context.commit();
                }
            }
        }
    }

    private static void sendQueue(
            ConnectionFactory factory, String user, String password) {
        try (JMSContext context = factory.createContext(
                user, password, JMSContext.SESSION_TRANSACTED)) {
            Queue queue = context.createQueue(COMMAND_QUEUE);
            TextMessage command =
                    context.createTextMessage("CapturePayment");
            command.setStringProperty("commandId", "cmd-1001");

            context.createProducer()
                    .setDeliveryMode(DeliveryMode.PERSISTENT)
                    .send(queue, command);
            context.commit();
            System.out.println("QUEUE_SEND_COMMITTED commandId=cmd-1001");
        }
    }

    private static void consumeQueue(
            ConnectionFactory factory, String user, String password) {
        try (JMSContext context = factory.createContext(
                user, password, JMSContext.SESSION_TRANSACTED);
             JMSConsumer consumer = context.createConsumer(
                     context.createQueue(COMMAND_QUEUE))) {
            Message message = consumer.receive(10_000);
            if (message != null) {
                System.out.println("QUEUE_RECEIVED commandId="
                        + message.getStringProperty("commandId"));
                context.commit();
            }
        }
    }

    private static String required(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Missing " + key);
        }
        return value;
    }
}
~~~

Note: `JMSXGroupID` in the example maintains group affinity within each group queue; it does not replace the Billing/Analytics groups. The producer generates a UUID once per new event. If resending the same business event after a timeout, the caller must retain the original event ID for idempotent consumers.

### 9.3. Running the Lab

Assuming Artemis has provisioned the addresses/queues in sections 4 and 6. PowerShell:

~~~powershell
$env:BROKER_URL = "tcp://127.0.0.1:61616"
$env:BROKER_USER = "lab"
$env:BROKER_PASSWORD = "LAB_ONLY_PASSWORD"
mvn -q -DskipTests package

# Start two Billing workers in two terminals to observe competing consumers.
mvn -q exec:java "-Dexec.mainClass=lab.VirtualTopicMappingLab" "-Dexec.args=billing"

# Start the Analytics consumer.
mvn -q exec:java "-Dexec.mainClass=lab.VirtualTopicMappingLab" "-Dexec.args=analytics"

# Publish events after consumers are ready, or use pre-provisioned durable queues.
mvn -q exec:java "-Dexec.mainClass=lab.VirtualTopicMappingLab" "-Dexec.args=publish"
~~~

Billing workers using the same FQQN split messages from the Billing queue. Analytics receives its own copy from the Analytics queue. If only one Billing process runs, it receives the entire Billing queue; adding a second worker does not create extra delivery copies.

### 9.4. Verifying Routing by Message ID

For 20 published events, record the `eventId` sets:

- The Billing queue must receive 20 events.
- The Analytics queue must receive 20 events.
- If an Audit queue is provisioned, Audit also receives 20 events.
- Both Billing workers combined receive 20 events total, not 20 events each.
- The `Orders.Command` queue has different semantics: with two workers reading together, only one worker receives each command.

Actual observed counts may be lower if selectors, expiry, TTL, DLQ, or consumers received/ACKed messages before observation. Reconcile using queue depths, message IDs, and test run logs rather than relying solely on console line counts.

## 10. Step-by-Step Migration Cutover

### 10.1. Map and Freeze Contracts

1. Export the destination inventory from Classic management/runtime.
2. Classify queues, topics, durable subscriptions, and Virtual Topics.
3. Record names, selectors, prefixes/suffixes, DLQ, expiry, TTL, priority, message groups, and ACLs.
4. Identify whether producers/consumers use `javax.jms`, OpenWire, AMQP, or another protocol.
5. Lock target addresses/queues, routing types, subscription identities, and owners.

Do not just search for the string `VirtualTopic.` in code; consumers may pull queue names from configuration or environment variables.

### 10.2. Provision Target

1. Create Artemis `ANYCAST` addresses for queues.
2. Create `MULTICAST` addresses for topics.
3. Create per-consumer-group queues for Virtual Topics.
4. Configure FQQN consumer mappings.
5. Apply security roles, selectors/filters, DLQs, and expiry.
6. Verify actual routing types via the management API.
7. Verify application users do not hold unnecessary admin rights.

### 10.3. Test Client Compatibility

- Upgrade or swap JMS clients per target namespace (`javax.jms` to `jakarta.jms` if required by the app and framework).
- Verify transactions/acknowledgment, redelivery, message properties, priority, and group IDs.
- Verify durable subscription identities and Virtual Topic queue FQQNs.
- Verify TLS/authentication/authorization across all destinations.
- Test poison messages, DLQ, expiry, and replay.

Artemis supports multiple protocols, but not all Classic client/provider behaviors should be assumed fully compatible. Applications relying on Classic-specific APIs, advisory topics, broker-specific headers, or Virtual Topic naming conventions may require changes.

### 10.4. Migrate Existing Messages

Destination mapping does not automatically move messages from KahaDB into the Artemis journal. The two brokers' stores do not share a mountable format. Choose a controllable approach:

- **Drain then cutover:** pause producers, let consumers drain the source backlog, verify queues/DLQs/durable subscriptions, then switch producers/consumers.
- **Bridge/relay:** forward messages from source to target during runtime; requires stable event IDs, retries, and duplicate handling.
- **Snapshot/replay from source of truth:** suitable when events are persisted in an independent database/outbox/log and can be replayed.

Never copy `data`/KahaDB directories directly to Artemis or vice versa. Never allow both brokers to receive uncontrolled producer traffic concurrently; dual-publishing can create duplicate business records.

### 10.5. Cutover and Reconciliation

1. Schedule a maintenance/cutover window and designate a rollback owner.
2. Switch producers to Artemis per the destination mapping.
3. Switch consumers per their corresponding queues/topics/groups.
4. Monitor source/target backlogs and auth/routing errors.
5. Reconcile event IDs, counts, business effects, DLQs, and expiry.
6. Shut down the source only after backlog is drained or a retention/replay decision is made.
7. Keep the source read-only/isolated during the rollback window per policy.

If dual-run is required, use intentional routing and deduplicate by `eventId`. Never run consumers producing the same business effect simultaneously on both Classic and Artemis without clear ownership/fencing.

## 11. Mapping Test Matrix

| ID | Source → Target | Test | PASS Criteria |
|---|---|---|---|
| MAP-Q-01 | Classic Queue → Artemis `ANYCAST` | Send 100 commands with 2 consumers | Total 100 commands processed by business ID, no fan-out |
| MAP-Q-02 | Queue selector | Matching/non-matching properties | Messages reach only matching consumers; unmatched observed |
| MAP-T-01 | Classic Topic → Artemis `MULTICAST` | 3 active subscribers | Each subscriber receives the exact event set |
| MAP-T-02 | Durable Topic | Subscriber offline after creating durable identity | Matching messages retained and delivered upon reconnect with same identity |
| MAP-T-03 | Durable selector change | Change selector with same identity | Conflict/backlog handled intentionally |
| MAP-VT-01 | Virtual Topic → multicast + group queues | Billing/Analytics/Audit | Each group receives an independent copy |
| MAP-VT-02 | Competing consumers in Billing | 2 Billing workers | Workers share one queue; total deliveries not duplicated |
| MAP-VT-03 | FQQN | Consumer uses `address::queue` | Reads the right group queue without creating an unintended address |
| MAP-VT-04 | Group ID | Same order ID | Per-queue ordering/affinity verified |
| MAP-DLQ-01 | DLQ/expiry | Poison and TTL | Messages reach the right DLQ/expiry destination |
| MAP-SEC-01 | ACL | Separate producer/consumer roles | Send/consume allowed appropriately, admin restricted |
| MAP-CUT-01 | Cutover | Drain/relay/replay | Event IDs reconciled, no duplicate business effects |
| MAP-ROLLBACK-01 | Rollback window | Simulate target failure | Revert to source with no uncontracted loss/duplication |

## 12. Common Mapping Mistakes

**1. Classic Queue → Artemis MULTICAST.**  
Wrong semantics: multiple consumers can receive every copy. Competing queues must be `ANYCAST` + queue.

**2. Classic Topic → Artemis ANYCAST.**  
Wrong semantics: subscribers compete against each other instead of all receiving events. Topics must be `MULTICAST`.

**3. Virtual Topic → plain Artemis Topic.**  
Loses independent queue backlogs and competing-consumer groups. You need one queue per group on a multicast address or a verified shared durable design.

**4. Virtual Topic → single queue shared by all consumer groups.**  
Billing and Analytics compete against each other, causing one group to steal messages from the other.

**5. Creating a separate Virtual Topic queue per worker.**  
Multiplies deliveries and breaks competing-consumer semantics. Queues are created per **logical consumer group**, not per instance/Pod.

**6. Skipping FQQN.**  
Consumers may read the wrong destination or trigger auto-creation of an unintended queue/address. Use `address::queue` when a queue is bound to a differently named address.

**7. Treating durable Topic subscriptions as Virtual Topics.**  
Durable identities and queue-per-consumer-group have different lifecycle/scaling semantics; choose according to the actual contract.

**8. Keeping destination names while dropping selectors/ACLs.**  
Messages can route to the wrong tenant or leak to unauthorized consumers. Mapping must include security and filters, not just routing.

**9. Copying KahaDB into Artemis.**  
The two stores are incompatible. Use drain, bridge/relay, or replay from a source of truth.

**10. Cutting over via dual-publish without deduplication.**  
A single event can trigger two business effects. Use stable event IDs, inbox/idempotency, and explicit cutover ownership.

## 13. Pre-Acceptance Checklist

- [ ] Every Classic destination is classified as Queue, Topic, durable subscription, or Virtual Topic.
- [ ] Every target queue is Artemis `ANYCAST` with the right queue.
- [ ] Every target topic is Artemis `MULTICAST`.
- [ ] Every Virtual Topic has one queue per logical consumer group.
- [ ] Virtual Topic producers send to the address/topic; consumer groups use FQQN `address::queue`.
- [ ] Consumer instances in the same group read from the same queue rather than creating per-Pod queues.
- [ ] Durable subscriptions retain `clientID`, subscription name, selector, and lifecycle per contract.
- [ ] Selector properties preserve exact names, data types, and null behavior.
- [ ] `JMSXGroupID`, priority, and ordering are tested separately.
- [ ] DLQ, expiry, max delivery attempts, and redelivery delay are mapped.
- [ ] Security roles are separated for producers, consumers, operators, and provisioning.
- [ ] Client namespace/protocol/API compatibility is verified.
- [ ] Broker stores are never copied directly between Classic and Artemis.
- [ ] Drain/bridge/replay uses stable event IDs and duplicate handling.
- [ ] Cutover reconciles message IDs, counts, backlogs, DLQs, and business effects.
- [ ] Rollback window and ownership are clearly defined.

## 14. Conclusion

Mapping destinations from Classic to Artemis must preserve the **delivery contract**:

- **Queue → ANYCAST address + queue:** one backlog, competing consumers.
- **Topic → MULTICAST address + subscription queues:** each subscriber receives an independent copy.
- **Virtual Topic → MULTICAST address + queue per consumer group:** each group has its own backlog; workers within a group compete on one queue.

Durable Topic subscriptions and Virtual Topic queue groups can both hold messages while consumers are offline, but they are not the same abstraction. Selectors, priority, message groups, DLQs, expiry, ACLs, and client identities must all be verified as part of the migration contract. Finally, destination mapping only establishes target routing; existing data must be drained, relayed, or replayed via a dedicated workflow with stable event IDs and reconciliation to prevent lost or duplicated side effects.

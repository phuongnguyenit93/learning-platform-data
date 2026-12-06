# Comparing Fan-Out with Classic Topic, Virtual Topic, and Artemis Multicast

> **Chapter:** Hands-on Exercises  
> **Objective:** Send the same event to multiple systems and verify three subscription models: JMS Topic on ActiveMQ Classic, Classic Virtual Topic, and JMS Topic implemented by Artemis using multicast queues. The exercise uses Java 17, Jakarta Messaging, JUnit 5, and two independently running brokers.

## 1. Problem Statement and What Must Be Proven

The Order Service emits an OrderConfirmed event. Both Billing and Analytics need to receive the event; each system in turn has multiple instances to scale processing capacity.

Requirements:

- Across systems: one copy for Billing and one copy for Analytics.
- Within the same system: multiple workers compete on the same queue to share work; not every worker receives a copy.
- Billing being offline does not lose the backlog if the durable queue/subscription already exists and messages are sent persistently.
- The producer only knows the logical destination and does not need to know how many workers each system has.

~~~text
                    Order Service
                          |
                     OrderConfirmed
                          |
              +-----------+-----------+
              |                       |
          Billing group           Analytics group
          +---------+              +---------+
          |         |              |         |
       worker A  worker B        worker A  worker B
       (share one queue)         (share one queue)
~~~

Upon completion, use eventId to prove that each group received one copy, workers within the same group did not both receive the same marker, and subscriptions/destinations follow the expected lifecycle when consumers disconnect.

## 2. Broker Preparation

### 2.1. Lab Endpoints

| Broker | Reference Version | JMS Endpoint | Role |
|---|---|---|---|
| ActiveMQ Classic | 6.4.0 | tcp://127.0.0.1:61616 | Topic and Virtual Topic |
| Apache Artemis | 2.57.0 | tcp://127.0.0.1:61617 | Topic/multicast |

The two brokers must run independently and must not share a data directory. Ensure the lab user has permissions to create destinations, send, and receive messages. Run the exercise only on lab brokers; do not use business queues.

### 2.2. Classic: Enabling the Virtual Topic Interceptor

In the conf/activemq.xml used by the broker, add the fragment inside the existing broker element. If destinationInterceptors already exists, merge the interceptor into that element instead of creating a duplicate element:

~~~xml
<destinationInterceptors>
    <virtualDestinationInterceptor>
        <virtualDestinations>
            <virtualTopic
                name="VirtualTopic.>"
                prefix="Consumer.*."
                selectorAware="false"/>
        </virtualDestinations>
    </virtualDestinationInterceptor>
</destinationInterceptors>
~~~

Corresponding conventions:

~~~text
Producer Topic:
    VirtualTopic.Orders

Billing queue:
    Consumer.Billing.VirtualTopic.Orders

Analytics queue:
    Consumer.Analytics.VirtualTopic.Orders
~~~

The queue must exist before the producer sends in order to receive the fan-out copy. A consumer connecting to the queue causes the broker to create the queue according to the Virtual Topic convention; queues can also be pre-provisioned. Persistent messages can remain in the queue while workers are offline. selectorAware=false keeps the test independent of active selectors; do not enable selectorAware=true without evaluating the selector cache and consumer reconnect behavior.

Restart Classic and confirm the interceptor is loaded before running tests.

### 2.3. Artemis: Configuring a Multicast Topic

In etc/broker.xml, add the following address inside the existing addresses element:

~~~xml
<addresses>
    <address name="lab.orders">
        <multicast/>
    </address>
</addresses>
~~~

The JMS Topic lab.orders is represented by an address of the same name. Each subscription creates a multicast queue. Non-durable subscription queues typically have UUID names and are cleaned up according to the subscription lifecycle; durable subscription queues are named based on clientID and subscription name. If messages are published before any subscription queue exists, they may be dropped under multicast semantics.

To test a fixed-queue-per-group model (similar to Virtual Topic), you can add a separate address:

~~~xml
<address name="lab.orders.groups">
    <multicast>
        <queue name="billing.lab.orders.groups">
            <durable>true</durable>
        </queue>
        <queue name="analytics.lab.orders.groups">
            <durable>true</durable>
        </queue>
    </multicast>
</address>
~~~

Consumers access the queues via FQQN:

~~~text
lab.orders.groups::billing.lab.orders.groups
lab.orders.groups::analytics.lab.orders.groups
~~~

An FQQN has the form address::queue. This extension will be used in section 8; the automatic Topic test below uses the lab.orders address so Artemis manages subscription queues automatically.

## 3. Creating the Java/JMS Project

Create a lab Maven project with pom.xml:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>lab.messaging</groupId>
    <artifactId>fanout-comparison</artifactId>
    <version>1.0.0</version>
    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>
    <dependencies>
        <dependency>
            <groupId>org.apache.activemq</groupId>
            <artifactId>activemq-client</artifactId>
            <version>6.4.0</version>
            <scope>test</scope>
        </dependency>
        <dependency>
            <groupId>org.apache.activemq</groupId>
            <artifactId>artemis-jakarta-client</artifactId>
            <version>2.57.0</version>
            <scope>test</scope>
        </dependency>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.12.2</version>
            <scope>test</scope>
        </dependency>
    </dependencies>
    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.3</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

Both client dependencies are present in the lab project to run a single test suite. In production applications, manage providers in separate BOMs/modules and avoid mixing unnecessary dependencies.

Declare endpoints using environment variables:

~~~text
CLASSIC_URL=tcp://127.0.0.1:61616
ARTEMIS_URL=tcp://127.0.0.1:61617
JMS_USER=<lab-user>
JMS_PASSWORD=<lab-password>
~~~

If the lab broker does not enable authentication, omit JMS_USER and JMS_PASSWORD; the code creates an anonymous context. Do not commit credentials to source code or pom.xml.

## 4. Shared Test Code

Create src/test/java/lab/messaging/FanoutComparisonTest.java:

~~~java
package lab.messaging;

import jakarta.jms.ConnectionFactory;
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSConsumer;
import jakarta.jms.JMSContext;
import jakarta.jms.Message;
import jakarta.jms.TextMessage;
import jakarta.jms.Topic;
import org.junit.jupiter.api.Test;

import java.util.UUID;

import static org.junit.jupiter.api.Assertions.*;

class FanoutComparisonTest {

    private static ConnectionFactory classicFactory() {
        return new org.apache.activemq.ActiveMQConnectionFactory(
            required("CLASSIC_URL"));
    }

    private static ConnectionFactory artemisFactory() {
        return new org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory(
            required("ARTEMIS_URL"));
    }

    private static String required(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing environment variable: " + key);
        }
        return value;
    }

    private static JMSContext openContext(ConnectionFactory factory) {
        String user = System.getenv("JMS_USER");
        if (user == null || user.isBlank()) {
            return factory.createContext();
        }
        return factory.createContext(user, required("JMS_PASSWORD"));
    }

    private static String newRunId() {
        return UUID.randomUUID().toString().replace("-", "");
    }

    private static void publish(JMSContext producerContext,
                                String topicName, String runId) throws Exception {
        Topic topic = producerContext.createTopic(topicName);
        TextMessage message =
            producerContext.createTextMessage("ORDER_CONFIRMED");
        message.setStringProperty("runId", runId);
        message.setStringProperty("eventId", "evt-" + runId);
        producerContext.createProducer()
            .setDeliveryMode(DeliveryMode.PERSISTENT)
            .send(topic, message);
    }

    private static void assertEvent(Message message, String runId)
            throws Exception {
        assertNotNull(message, "No message received before timeout");
        assertEquals(runId, message.getStringProperty("runId"));
        assertEquals("evt-" + runId, message.getStringProperty("eventId"));
        assertEquals("ORDER_CONFIRMED", ((TextMessage) message).getText());
    }

    // Two Topic consumers are two independent subscriptions.
    // Register both before publishing.
    private static void topicFanout(ConnectionFactory factory,
                                    String topicName) throws Exception {
        String runId = newRunId();
        try (JMSContext billingContext = openContext(factory);
             JMSContext analyticsContext = openContext(factory);
             JMSContext producerContext = openContext(factory);
             JMSConsumer billing = billingContext.createConsumer(
                 billingContext.createTopic(topicName));
             JMSConsumer analytics = analyticsContext.createConsumer(
                 analyticsContext.createTopic(topicName))) {

            billingContext.start();
            analyticsContext.start();
            publish(producerContext, topicName, runId);

            assertEvent(billing.receive(5_000L), runId);
            assertEvent(analytics.receive(5_000L), runId);
        }
    }

    // Each logical group has its own queue. Two Billing workers
    // compete on the same queue; Analytics reads a different queue.
    private static void queueGroupFanout(ConnectionFactory factory,
                                         String topicName,
                                         String billingQueueName,
                                         String analyticsQueueName)
            throws Exception {
        String runId = newRunId();
        try (JMSContext billingAContext = openContext(factory);
             JMSContext billingBContext = openContext(factory);
             JMSContext analyticsContext = openContext(factory);
             JMSContext producerContext = openContext(factory);
             JMSConsumer billingA = billingAContext.createConsumer(
                 billingAContext.createQueue(billingQueueName));
             JMSConsumer billingB = billingBContext.createConsumer(
                 billingBContext.createQueue(billingQueueName));
             JMSConsumer analytics = analyticsContext.createConsumer(
                 analyticsContext.createQueue(analyticsQueueName))) {

            billingAContext.start();
            billingBContext.start();
            analyticsContext.start();
            publish(producerContext, topicName, runId);

            Message fromBillingA = billingA.receive(5_000L);
            Message fromBillingB = billingB.receive(300L);
            assertNotEquals(fromBillingA == null, fromBillingB == null,
                "Exactly one Billing worker must receive this queue message");
            assertEvent(fromBillingA != null ? fromBillingA : fromBillingB,
                runId);
            assertEvent(analytics.receive(5_000L), runId);
        }
    }

    @Test
    void classicTopicCopiesToBothActiveSubscriptions() throws Exception {
        topicFanout(classicFactory(), "lab.orders.topic");
    }

    @Test
    void classicVirtualTopicFansOutToGroupQueues() throws Exception {
        String suffix = newRunId();
        String topic = "VirtualTopic.Orders." + suffix;
        String billingQueue =
            "Consumer.Billing-" + suffix + "." + topic;
        String analyticsQueue =
            "Consumer.Analytics-" + suffix + "." + topic;

        queueGroupFanout(classicFactory(), topic, billingQueue, analyticsQueue);
    }

    @Test
    void artemisTopicMulticastCopiesToBothSubscriptions() throws Exception {
        topicFanout(artemisFactory(), "lab.orders");
    }
}
~~~

Run the tests with Maven:

~~~text
mvn -q test
~~~

topicFanout verifies that two independent subscriptions both receive the same eventId. queueGroupFanout verifies that two group queues receive separate copies, while two Billing consumers compete on one queue so only one worker receives the marker. The producer uses persistent delivery mode; retaining messages when a subscriber is offline still depends on the queue/subscription already existing with appropriate durability.

The tests assume the lab brokers are running, the user is allowed to create destinations, and no other application is consuming the lab queues. The Virtual Topic test creates queues with a per-run suffix to avoid reading a backlog from a previous run.

## 5. Practice A — Regular JMS Topic on Classic

1. Start the Classic broker.
2. Run the classicTopicCopiesToBothActiveSubscriptions test.
3. Observe in Web Console/JMX: Topic lab.orders.topic has two active subscribers.
4. Confirm Billing and Analytics receive the same runId.
5. After the JMS contexts close, the non-durable subscriptions terminate; there is no independent group queue to retain an offline backlog.

Expected results:

| Observation | Result |
|---|---|
| Producer sends one message to Topic | Success |
| Billing subscription | Receives one copy |
| Analytics subscription | Receives one copy |
| Two independent subscriptions | Each subscription gets its own copy |
| Multiple workers in the same group | Not yet modeled by two independent subscriptions |

**Offline test:** close both subscribers and send a new message to the Topic. Recreate non-durable subscribers; they do not receive the message sent while unsubscribed. To retain messages for an offline subscriber, a durable subscription with the proper identity is required. JMS 1.1-style durable Topic subscriptions are exclusive by clientID and subscription name.

## 6. Practice B — Virtual Topic on Classic

Run the classicVirtualTopicFansOutToGroupQueues test.

The producer sends to VirtualTopic.Orders.<suffix>. Consumers read the queues:

~~~text
Consumer.Billing-<suffix>.VirtualTopic.Orders.<suffix>
Consumer.Analytics-<suffix>.VirtualTopic.Orders.<suffix>
~~~

Expected results:

| Destination | Consumer Count | Result for One Event |
|---|---:|---|
| Billing queue | 2 | Only one of the two workers receives it |
| Analytics queue | 1 | Receives an independent copy |
| Producer Topic | 1 send | Broker fans out to two group queues |

### 6.1. Verifying the Worker Pool

Extend the test to send 100 events with distinct eventIds and record the number of events received by Billing worker A/B. An exact even split is not required; dispatch/prefetch may cause one worker to receive more. Correctness criteria:

- Total unique events received by Billing equals the number of published events.
- No eventId is processed by both Billing A and Billing B.
- Analytics receives the full same set of eventIds.
- Each group has its own queue depth; they are not combined into one subscription count.

### 6.2. Verifying Backlog While a Group Is Offline

1. Create the Billing and Analytics queues by letting consumers connect.
2. Close the Billing consumers while keeping the queue.
3. Send persistent messages to the Virtual Topic.
4. Use Web Console/JMX to verify that the Billing queue has a backlog; Analytics can still receive immediately.
5. Reconnect the Billing worker and confirm it receives the queued events.

Virtual Topic allows each logical subscriber group to use a queue, so one group can have multiple competing workers. The queue must exist before publish time to receive the fan-out copy. When using dynamic destinations, verify that the queue has actually been created; do not assume a consumer that has never existed already has a queue to hold messages.

### 6.3. Selectors and Consumer Queue Conventions

By default, Classic uses the namespace VirtualTopic.> and consumer queue pattern Consumer.*.VirtualTopic.>. If an application changes the prefix, postfix, or wildcard, both the broker interceptor and the consumer queue names must be updated.

- selectorAware=false: fan-out does not depend on selectors present at send time; the queue may hold messages that current consumers do not select.
- selectorAware=true: the broker evaluates selectors of active consumers; offline consumers may miss messages if the selector cache is not configured appropriately.

In this lab, keep selectorAware=false so the fan-out test is not mixed with filter semantics.

## 7. Practice C — Topic Multicast on Artemis

Run the artemisTopicMulticastCopiesToBothSubscriptions test.

In Artemis, a JMS Topic is represented by an address of the same name; each subscription is a multicast queue bound to that address. Two independent consumers create two subscription queues. When the producer sends one message to the Topic, the broker routes one copy into each queue.

~~~text
JMS Topic lab.orders
       |
       v
Artemis address lab.orders (MULTICAST)
       |
       +---- subscription queue Billing ----> Billing consumer
       |
       +---- subscription queue Analytics --> Analytics consumer
~~~

| Observation | Result |
|---|---|
| Producer sends one message to lab.orders | Success |
| Billing subscription queue | Receives one copy |
| Analytics subscription queue | Receives one copy |
| No subscription queue at publish time | Message may be dropped |
| Two consumers on the same shared subscription | Compete on one subscription queue, no extra copy created |

### 7.1. Observing Subscription Queues

In the Artemis Console/JMX/management API, inspect address lab.orders and the queues attached to it while the test runs. Non-durable subscription queues may have UUID names; durable subscription queues are based on clientID and subscription name. After non-durable consumers close, temporary subscription queues are cleaned up according to their lifecycle.

### 7.2. Creating a Worker Pool with Shared Subscriptions

JMS 2.0 allows multiple consumers to share a single subscription. Artemis supports shared topic subscriptions. To scale out the Billing group while Analytics still receives its own copy:

~~~java
Topic billingTopic = billingAContext.createTopic("lab.orders");
Topic billingTopicB = billingBContext.createTopic("lab.orders");
Topic analyticsTopic = analyticsContext.createTopic("lab.orders");

JMSConsumer billingA =
    billingAContext.createSharedConsumer(billingTopic, "billing-workers");
JMSConsumer billingB =
    billingBContext.createSharedConsumer(billingTopicB, "billing-workers");
JMSConsumer analytics =
    analyticsContext.createConsumer(analyticsTopic);
~~~

Register/start all three consumers before publishing. The two Billing consumers share messages belonging to the billing-workers subscription; the separate Analytics subscription receives one copy. When backlog retention across offline periods is needed, use a shared durable subscription with explicitly managed identity/lifecycle; shared non-durable does not automatically retain backlog.

## 8. Comparing Queue Groups Between Virtual Topic and Artemis

Classic Virtual Topic and Artemis multicast can express the same goal using a dedicated queue for each logical group:

| Concept | Classic Virtual Topic | Artemis Multicast |
|---|---|---|
| Producer endpoint | JMS Topic VirtualTopic.Orders | JMS Topic/address lab.orders.groups |
| Billing group | Consumer.Billing.VirtualTopic.Orders | billing.lab.orders.groups |
| Analytics group | Consumer.Analytics.VirtualTopic.Orders | analytics.lab.orders.groups |
| Routing | Virtual destination interceptor fans out to matching queues | MULTICAST routes to every queue bound to the address |
| Worker pool | Multiple Queue consumers on the same group queue | Multiple consumers on the same multicast queue/FQQN |
| Offline backlog | Persistent messages in an existing group queue | Persistent messages in a durable multicast queue/subscription |
| Queue management | Consumer naming convention and interceptor | Address/queue binding, management API, or FQQN |

### 8.1. Extended Exercise: Static Multicast Queues + FQQN

With the lab.orders.groups fragment from section 2.3, the producer sends to JMS Topic lab.orders.groups. Consumers read the group queues directly:

~~~java
Queue billingQueue = billingContext.createQueue(
    "lab.orders.groups::billing.lab.orders.groups");
Queue analyticsQueue = analyticsContext.createQueue(
    "lab.orders.groups::analytics.lab.orders.groups");

JMSConsumer billingA = billingContext.createConsumer(billingQueue);
JMSConsumer billingB = billingBContext.createConsumer(
    billingBContext.createQueue(
        "lab.orders.groups::billing.lab.orders.groups"));
JMSConsumer analytics = analyticsContext.createConsumer(analyticsQueue);
~~~

Send a marker to the Topic. Expectation: either Billing A or Billing B receives one copy from the Billing queue; Analytics receives the Analytics queue's copy. This is the closest test to Virtual Topic group queues without manually managing durable Topic subscription identities.

Before sending, create separate JMSContexts for Billing A, Billing B, Analytics, and the producer; create consumers from the FQQNs and then call start on the three consumer contexts. Run this extension sequentially on the lab broker. If enabling parallel tests, provision per-run named queues instead of letting multiple tests read these two static queues concurrently.

### 8.2. Durability and Identity Differences

- Static Artemis multicast queues must have appropriate durability/retention. A durable queue does not mean every message is persistent; the producer must still send persistently if message storage is required.
- A JMS Topic durable subscription has its own identity. Artemis represents it with a subscription queue; Classic also stores durable subscriptions, though JMS 1.1 limits them to a single active consumer per identity.
- Artemis shared durable subscriptions allow multiple consumers to share the same subscription; this is the closest option to a queue worker pool.
- Classic Virtual Topic uses group queues, so it can scale multiple consumers within the same group without sharing a durable Topic subscriber identity.

Do not mechanically translate Virtual Topic queue names into FQQNs. You must determine the address, queue binding, durability, selector, client identity, and consumer group on the target broker.

## 9. Measuring and Recording Evidence

For each scenario, record:

| Evidence | How to Collect |
|---|---|
| runId and eventId | JMS message properties and producer/consumer logs |
| Copies received per group | Count unique event IDs in Billing and Analytics |
| Workers per group | Consumer count on the queue/subscription |
| Queue backlog | Classic QueueView/JMX or Artemis QueueControl |
| Subscription lifecycle | Active/inactive subscribers and queue bindings before/after disconnect |
| Persistence | Delivery mode, durable flag, store, and offline test results |
| Duplicates | Compare event IDs across workers and groups; an event may appear across multiple groups, but must not be processed twice within the same group |

Result template:

| Scenario | Billing Received | Analytics Received | Workers Shared Work? | Offline Backlog |
|---|---:|---:|---|---|
| Classic Topic, 2 active subscriptions | 1 | 1 | Group queue not tested yet | Non-durable: not retained |
| Classic Virtual Topic, 2 Billing workers | 1 total in Billing queue | 1 | Yes | Yes, if queue exists and messages are persistent |
| Artemis Topic multicast, 2 subscriptions | 1 | 1 | Each subscription separate | Only durable subscriptions retain offline backlog |
| Artemis static multicast queues/FQQN | 1 total in Billing queue | 1 | Yes | Yes, if queue is durable and messages are persistent |

Do not treat "each group receives one copy" as end-to-end exactly-once. The broker may redeliver on consumer rollback/crash; consumers must still be idempotent by eventId.

## 10. Diagnosing Incorrect Results

| Symptom | What to Check |
|---|---|
| Classic Topic only one system receives | Did both consumers actually create two independent subscriptions and start before publishing? |
| Classic Virtual Topic has no queue | Is the interceptor loaded? Does the topic match VirtualTopic.> and the queue match Consumer.*.VirtualTopic.>? |
| Virtual Topic only Billing receives | Did the Analytics queue exist before publish? Is a selector/filter excluding messages? |
| Both Billing workers receive the same event | Are there two different queues due to a mismatched group name? Are both consuming the same physical queue? |
| Artemis Topic does not fan out | Does the address have routing type MULTICAST? Were subscription queues created before publish? |
| Only one consumer in an Artemis shared subscription receives | This is the expected behavior of a shared subscription, not an inter-group multicast failure |
| Artemis static queue does not receive | Is the FQQN formatted as address::queue? Is the queue bound to the multicast address and enabled? |
| Reconnecting subscriber does not see backlog | Is the subscription durable? Are clientID/subscription name preserved? Are messages persistent? |
| Messages duplicated across brokers | Check bridges/network connectors, fan-out on both ends, and circular forwarding paths |

If a test fails after publishing, inspect the backlog in the lab queues before rerunning. Only purge/delete lab queues once ownership is confirmed and no other test is using them. Do not use purge to handle business queues.

## 11. Deliverables and Acceptance Criteria

Submit a comparison table along with logs/metrics screenshots proving:

1. Classic Topic: two non-durable subscribers both receive one event.
2. Classic Virtual Topic: Billing and Analytics receive independent copies; two Billing workers compete on the same queue.
3. Artemis multicast Topic: each subscription queue receives one copy; shared subscriptions enable a worker pool within a group.
4. Artemis static multicast + FQQN (extension): group queues corresponding to Virtual Topic work properly.
5. Offline subscriber: document which cases retain backlog and the required durability conditions.
6. Event IDs proving no duplicates within the same group; include notes on redelivery/idempotency.

Checklist:

- [ ] Configured and started both lab brokers.
- [ ] Producer uses the right Topic; consumers use the right subscription or group queue.
- [ ] Both systems receive independent copies.
- [ ] Two workers in the same group split messages rather than both receiving the same marker.
- [ ] Distinguished non-durable Topic subscriptions from durable subscriptions/queues.
- [ ] Verified Classic's Virtual Topic interceptor and consumer queue convention.
- [ ] Verified Artemis Topic mapping to a MULTICAST address and per-subscription queues.
- [ ] Tested shared subscriptions or FQQN group queues on Artemis.
- [ ] Collected runId/eventId and metrics as evidence; did not rely solely on "send OK" logs.
- [ ] Inspected and cleaned up lab queues/subscriptions within scope after completion.

**Conclusion:** Classic Topic creates one copy per active subscription; Virtual Topic adds a dedicated queue for each logical consumer group so workers in the group compete; Artemis implements Topic via a multicast address with a queue per subscription, and can use shared subscriptions or static multicast queues/FQQNs to build a worker pool. What needs to be compared is not only the fan-out copy count, but also **subscription identity, queue lifecycle, offline backlog, and how consumers scale within the same group**.

## Official Documentation

1. [ActiveMQ Classic — Virtual Destinations](https://activemq.apache.org/components/classic/documentation/virtual-destinations): Virtual Topic, consumer queue conventions, selector-aware behavior, and avoiding duplicates over a network of brokers.
2. [Apache Artemis 2.57.0 — Address Model](https://artemis.apache.org/components/artemis/documentation/latest/address-model.html): address, queue, ANYCAST/MULTICAST routing types, subscription queues, and FQQN.
3. [Apache Artemis 2.57.0 — Mapping JMS Concepts to the Core API](https://artemis.apache.org/components/artemis/documentation/latest/jms-core-mapping.html): JMS Topic mapping to an address and a multicast queue per subscription.
4. [Apache Artemis Migration Guide — Virtual Topics](https://artemis.apache.org/components/artemis/migration-documentation/VirtualTopics.html): Classic Virtual Topic, JMS shared subscriptions, and Artemis FQQNs.
5. [Apache ActiveMQ Classic — Download](https://activemq.apache.org/components/classic/download/): broker/client versions and Jakarta JMS matrix.
6. [Apache Artemis — Download](https://artemis.apache.org/components/artemis/download/): broker/client versions and Java compatibility.

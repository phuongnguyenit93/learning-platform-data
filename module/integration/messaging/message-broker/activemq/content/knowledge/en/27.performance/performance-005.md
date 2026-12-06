# Analyzing the Impact of Selectors, Priority, Message Groups, and Topic Fan-Out

> **Chapter:** Performance  
> **Course:** `INTEGRATION_MESSAGING_MESSAGE_BROKER_ACTIVEMQ` — exploring Apache ActiveMQ Classic and Artemis for asynchronous communication with queues, topics, routing, and JMS; hands-on Java producer/consumer, acknowledgments, transactions, redelivery, DLQ, security, and reliable broker operations.  
> **Scope:** Analyzing four features that directly affect routing and dispatch: **message selectors**, **priority**, **message groups**, and **topic fan-out**. Primary examples use Artemis 2.x, Java 17, and Jakarta JMS; Classic sections highlight key differences in priority and Network/JMS behavior.

## 1. Why Throughput Changes Even When Producer and Consumer Counts Stay Constant

An order-processing service has one work queue and one event topic. As load grows, the operations team tries each change in turn:

- Adding selectors so each consumer receives only its tenant or event type.
- Raising priority for urgent commands.
- Setting `JMSXGroupID` per order to preserve ordering.
- Adding more subscribers so each department gets a copy of events.

All four changes can lower throughput or raise latency even though **producer count, message size, and broker count remain unchanged**. The reason is that the broker performs extra work evaluating filters, scheduling dispatch, maintaining group ownership, or creating references for multiple subscribers.

An overall `messages/sec` figure is not enough to draw conclusions. You need to know which messages are selected, which are waiting, which consumer owns which group, which subscribers are offline, and how long elapses from publish to business commit.

~~~mermaid
flowchart TD
    P["Producer: headers + properties + priority + group ID"] --> R["Broker routing"]
    R --> S["Selector/filter evaluation"]
    S --> Q["Queue references / topic subscriptions"]
    Q --> O["Priority ordering"]
    O --> G["Group ownership / consumer dispatch"]
    G --> C["Consumer processing + ACK"]
    C --> M["Metrics: rate, age, backlog, p95/p99"]
~~~

**Guiding question throughout this lesson:** what business benefit does each feature provide, what broker cost does it incur, and what metrics prove the configuration is worth keeping?

## 2. Message Selectors: Less Unwanted Consumer Work, Higher Filter Cost

### 2.1. Where Do Selectors Operate?

A JMS selector is a SQL-92 subset expression that filters messages based on **headers and message properties**. The selector is supplied when creating a consumer/subscription; the broker/provider dispatches only matching messages to that consumer.

Example:

~~~sql
tenant = 'acme'
AND eventType IN ('invoice.created', 'invoice.paid')
AND schemaVersion >= 2
~~~

The message must carry the corresponding properties:

~~~java
TextMessage message = context.createTextMessage(payload);
message.setStringProperty("tenant", "acme");
message.setStringProperty("eventType", "invoice.created");
message.setIntProperty("schemaVersion", 2);
~~~

Selectors are **not arbitrary filters over JSON/XML bodies**. The broker does not parse message bodies to inspect `customer.address.city`; to filter on that field, the producer must promote it to a message property or route to a separate destination.

Property types must stay consistent:

| Property | Recommended Type | Selector |
|---|---|---|
| `tenant` | String | `tenant = 'acme'` |
| `eventType` | String | `eventType IN ('created','paid')` |
| `schemaVersion` | Integer | `schemaVersion >= 2` |
| `riskScore` | Number | `riskScore BETWEEN 80 AND 100` |
| `urgent` | Boolean | `urgent = TRUE` |

Do not send `schemaVersion` sometimes as string `"2"` and sometimes as integer `2` expecting numeric comparisons to behave uniformly. Property names and types must be treated as part of the **message contract**.

### 2.2. When Are Selectors Evaluated?

On a queue, a consumer registers a selector; the broker evaluates which messages match for dispatch to that consumer. Non-matching messages are **not ACKed or deleted merely because a consumer inspected the queue**. They remain for another consumer with a matching selector, or accumulate as backlog if no consumer matches.

On a topic, the selector attaches to a subscription. A message enters the subscription only if it satisfies that subscription's filter. For durable subscriptions, matching messages are retained while the subscriber is offline; non-matching messages do not become backlog for that subscription.

Do not describe every implementation as a fixed scan algorithm. Actual cost depends on provider, queue internals, indexing/caching, selector count, match ratio, message properties, and concurrency. Measure **CPU/routing cost, dispatch rate, and queue age** on your exact broker version.

### 2.3. Good Selectors vs. Costly Selectors

**Narrow, stable selector:**

~~~sql
eventType = 'invoice'
AND tenant = 'acme'
AND schemaVersion >= 3
~~~

**Complex, hard-to-manage selector:**

~~~sql
(tenant = 'acme' OR tenant = 'globex' OR tenant = 'initech')
AND (eventType LIKE 'invoice.%' OR eventType LIKE 'payment.%')
AND (riskScore >= 80 OR urgent = TRUE OR sourceRegion <> 'legacy')
AND schemaVersion >= 2
~~~

The second expression is not automatically "N times slower," but it multiplies logic branches, complicates the contract, and makes benchmarking harder. If many consumers use similar selectors on a large queue, inspect dispatch cost and non-match rates.

Key guidelines:

- Set filterable properties **at publish time**; do not parse bodies inside consumers to emulate selectors.
- Keep property names and types uniform across producers.
- Avoid selectors with many `OR` branches when explicit routing/destinations express the intent better.
- Do not create hundreds of consumers with distinct selectors just to replace partitioning/topics.
- Monitor **message age** and unmatched counts; total queue depth alone does not reveal which selector is stalled.
- Validate selectors at startup and unit-test each expression; syntax errors can prevent consumer creation.

### 2.4. Selectors Can Create "Orphaned" Backlog

Suppose a queue has 100,000 messages:

- 80,000 messages have `tenant='acme'`.
- 15,000 messages have `tenant='globex'`.
- 5,000 messages have `tenant='legacy'`.

Only a consumer with selector `tenant='acme'` is running. It drains all 80,000 matching messages while the remaining 20,000 sit indefinitely. Scaling `acme` consumer concurrency **does nothing** for those 20,000 messages.

Choose one of these approaches:

1. Add consumers with matching selectors for other tenants.
2. Run a non-selector consumer on an explicit catch-all queue.
3. Split tenants into separate destinations if that aligns with operational/security boundaries.
4. Establish handling for invalid/legacy tenants and alert on oldest-message age.

Never attach an unrestricted "catch-all" consumer to the same queue if it can steal messages meant for specialized consumers before proper processing.

### 2.5. When to Use Selectors vs. Routing to Separate Queues

| Requirement | Selector Suitable? | Considerations |
|---|---|---|
| A few consumers need stable subsets by event type | Possibly | Keep selector simple, test contract |
| Multiple tenants with separate quotas/SLAs/retention | Usually split destinations | Clear isolation of backlog, ACLs, and capacity |
| Routing across a small, fixed set of message types | Possibly | Headers/properties suffice |
| Complex multi-attribute routing changing frequently | Re-evaluate | Producer routing or broker address/queue policies |
| Filtering on nested JSON/body fields | Not directly via JMS selector | Extract before publish or use a routing service |
| A message group requires strict per-key ordering | Selector alone is insufficient | Combine queue partitions and message groups |

A selector is a **receipt filter**; it does not provide quotas, fairness, or full tenant isolation.

## 3. Message Priority: Serving Urgent Work First Can Starve Normal Work

### 3.1. What Is the JMS Priority Range?

JMS defines `JMSPriority` from **0 to 9**:

- 0: lowest.
- 4: default when the producer does not specify one.
- 9: highest.

Producers set priority via `JMSProducer`:

~~~java
JMSProducer producer = context.createProducer()
        .setDeliveryMode(DeliveryMode.PERSISTENT)
        .setPriority(9);

producer.send(queue, message);
~~~

Or vary it per message:

~~~java
producer.setPriority(2).send(queue, normalMessage);
producer.setPriority(8).send(queue, urgentMessage);
~~~

Priority is message metadata, not consumer CPU scheduling priority, nor does it preempt an in-progress message to make room for an urgent one.

### 3.2. Priority Influences Dispatch Order Without Preemption

The broker may prioritize dispatching higher-priority messages when choosing the next delivery. However, **do not treat this as absolute total ordering**:

- Low-priority messages already dispatched/in-flight are not pulled back to the queue when a high-priority message arrives.
- Prefetch/consumer windows and batch dispatch may have already delivered lower-priority messages before the broker sees the new urgent one.
- Multiple concurrent consumers can finish messages in a different order than received.
- Providers and broker configurations vary in how priority is enforced.

If a business requirement states "urgent orders must finish within 2 seconds," setting `JMSPriority=9` alone is not enough. You need dedicated SLOs, dedicated consumer capacity, dedicated queues, or fair scheduling, measuring from publish to business commit.

### 3.3. Starvation Under Sustained High-Priority Load

Let:

- \(\lambda_H\): arrival rate of high-priority messages.
- \(\lambda_L\): arrival rate of low-priority messages.
- \(\mu\): total processing capacity of the consumer pool.

If `\(\lambda_H \geq \mu\)` over a sustained period, high-priority messages can consume all capacity; low-priority messages face unbounded delay or growing backlog. Even when `\(\lambda_H < \mu\)`, prolonged bursts can spike low-priority p99 sharply.

**Priority does not provide weighted fair scheduling.** To guarantee minimum capacity per work class, separate queues:

~~~text
orders.urgent  -> consumer pool U, dedicated capacity
orders.normal  -> consumer pool N
orders.bulk    -> consumer pool B
                    |
              shared downstream
~~~

Application-level schedulers or cross-queue quotas can also be applied, provided downstream capacity is controlled. Do not dump all classes into one queue hoping priority will ensure fairness.

### 3.4. Classic Requires Checking Priority Configuration

In ActiveMQ Classic, priority-based message ordering may require enabling the `prioritizedMessages` policy depending on version/configuration. Illustrative snippet in `activemq.xml`:

~~~xml
<destinationPolicy>
    <policyMap>
        <policyEntries>
            <policyEntry queue=">" prioritizedMessages="true"/>
        </policyEntries>
    </policyMap>
</destinationPolicy>
~~~

Merge this fragment into the existing `destinationPolicy`. Do not apply this Classic config to Artemis. After enabling, re-benchmark dispatch order, throughput, and fairness; message prioritization can alter queue organization and increase processing overhead.

In Artemis, priority is JMS metadata supported by the broker; still verify effective behavior for your release, queue, consumer window, and actual concurrency. Never assume a Classic setting translates directly to Artemis.

## 4. Message Groups: Pinning Same-Key Messages to One Consumer

### 4.1. Problem Being Solved

A queue `orders.work` has 8 consumers. If messages are distributed arbitrarily to whichever consumer is ready, two updates for the same `order-42` can land on two consumers and finish out of order.

Message grouping uses the `JMSXGroupID` property to specify the group key:

~~~java
message.setStringProperty("JMSXGroupID", "order-42");
~~~

A broker supporting grouping pins each group to one owner consumer at a time, so subsequent messages in that group continue going to that owner during the group's lifecycle. Other groups can still be distributed across other consumers.

**The group key should match the aggregate requiring ordering**, such as order ID, account ID, or device ID; never use a single constant value across the entire queue if parallelism is desired.

### 4.2. Closing a Group with the Sequence Marker

ActiveMQ Artemis and Classic support the `JMSXGroupSeq` convention. Negative `-1` is commonly used as the **group-close marker**, telling the broker that group ownership can be released after that message:

~~~java
TextMessage close = context.createTextMessage("close-order-stream");
close.setStringProperty("JMSXGroupID", "order-42");
close.setIntProperty("JMSXGroupSeq", -1);
producer.send(queue, close);
~~~

Emit this marker only when the business stream truly closes the aggregate or no further messages will follow for that group. Sending it too early allows later messages to be assigned a new owner; moreover, grouping never replaces sequence/version validation in the business layer.

### 4.3. Parallelism Is Bounded by Active Group Count

A useful approximation:

\[
\text{effective consumer concurrency}
\leq \min(\text{active group count}, \text{available consumer count}).
\]

For example, with 8 consumers and only 2 active groups, at most 2 consumers can process those two groups concurrently under group ownership. The other six consumers sit idle.

If 1 group `global` carries 70% of traffic, scaling consumers from 8 to 32 will not clear that group's bottleneck. That is a **hot group**, not an overall consumer shortage.

### 4.4. Skewed Group Distribution

| Distribution | Symptom | Mitigation |
|---|---|---|
| Many small groups, balanced load | Consumer pool well utilized | Maintain consumer count and measure |
| Fewer groups than consumers | Idle consumers | Accept sequential bound or split aggregate if domain permits |
| One group dominates load | One hot consumer | Pick a finer partition key, split aggregate, or optimize handler |
| Very long-lived groups | Sticky ownership hinders rebalancing | Close groups promptly, monitor owners and lifecycles |
| Owner consumer crashes | Broker recovers/redelivers and reassigns owner | Test recovery, duplicates, and idempotency |

Do not generate a random group ID per message if order per order is required: one group per message defeats grouping. Conversely, using one group ID for all orders serializes the entire queue.

### 4.5. Groups Preserve Delivery Order, Not Side-Effect Order If the App Parallelizes Internally

Suppose a consumer receives sequentially:

~~~text
order-42 version 10 -> consumer A
order-42 version 11 -> consumer A
~~~

If consumer A dispatches both messages onto two independent threads/HTTP calls, version 11 can commit before version 10. Grouping only governs broker dispatch; **business handlers must not break ordering after receipt**.

Protections:

- Process sequentially within one consumer lane per group.
- Store `aggregateVersion`/sequence in the DB and reject or defer out-of-order versions.
- Enforce idempotency by event ID.
- Do not ACK before side effects are durable.
- Define how version gaps are handled across retries/DLQ/replay.

Varying priorities within the same group can also affect dispatch order depending on provider. Where strict per-aggregate ordering matters, keep priority uniform within a group or split queues/classes without breaking sequence.

## 5. Topic Fan-Out: One Publish Can Produce Many Independent Deliveries

### 5.1. How Fan-Out Works

Topics allow multiple subscribers to receive the same event. In Artemis, **MULTICAST** address routing typically creates a separate queue/subscription per subscriber (especially durable subscriptions). The broker routes one published message to matching subscriptions.

~~~text
                 Topic / address: orders.events
                              |
                         publish M1
                              |
                +-------------+-------------+
                |             |             |
             Billing       Analytics       Audit
             queue/sub     queue/sub       queue/sub
                |             |             |
             Consumer B    Consumer A    Consumer C
~~~

One publish can generate multiple **queue references/deliveries**. The broker does not necessarily duplicate the raw payload into a separate file per subscriber, yet routing metadata, queue references, persistence work, dispatch, network bytes, and backlog can all scale with matching subscriptions.

With \(N\) matching subscribers, logical deliveries per event are approximately \(N\); this models workload, not internal storage details of every provider.

### 5.2. Durable vs. Non-Durable Subscriptions

- **Non-durable subscription:** subscribers typically receive messages only while active. If no matching subscription exists at publish time, the broker retains no long-term backlog for vanished subscribers.
- **Durable subscription:** the broker maintains subscription identity and retains matching messages while the subscriber is offline per broker policy/persistence. When the subscriber reconnects, the backlog can be dispatched.
- **Shared durable subscription:** multiple consumers share one durable subscription per JMS/provider semantics, enabling scale-out; ordering and concurrency still require care.

In Artemis, durable subscriptions are backed by queues attached to the topic/address. Each queue holds its own backlog, so a long-offline subscriber can accumulate huge backlogs even while all other subscribers keep up.

### 5.3. Fan-Out Cost Is More Than Just Subscriber Count

Cost scales with:

- Number of receiving subscriptions.
- Selector match ratio per subscription.
- Persistent/non-persistent delivery and storage durability.
- Divergent consumer rates, especially slow/offline subscribers.
- Payload size, network egress, and receiving regions.
- Retention/backlog of durable subscriptions.
- Selector complexity and routing metadata.
- ACK/transaction overhead and redeliveries.

**A slow subscriber should not cause other teams to lose messages**, but it can increase broker storage/disk usage and operational overhead. Monitor backlog per subscription, not just aggregate topic rate.

### 5.4. Selectors on Topic Subscriptions

A subscription can filter events:

~~~java
Topic topic = context.createTopic("orders.events");

JMSConsumer billing = context.createConsumer(
        topic, "eventType IN ('invoice.created','invoice.paid')");

JMSConsumer fraud = context.createConsumer(
        topic, "riskScore >= 80");
~~~

Here, each subscriber cares about a specific subset. If an event misses billing's selector, it adds no backlog to billing's subscription, though it may still match fraud/audit.

Selectors must be stable in the contract. Changing a durable subscription's selector requires understanding how the provider recreates/reidentifies the subscription and handles old backlog; never randomize subscription names on each deploy, as that orphans old durable queues.

### 5.5. Heavy Fan-Out: When to Split Topics or Build Projections

| Need | Design to Consider |
|---|---|
| 3–5 groups receiving the same events, moderate load | One topic with clear subscriptions |
| Many subscribers, each filtering differently | Subscription selectors or categorized topics/addresses |
| Subscribers with distinct SLAs/retention | Separate queues/addresses to isolate backlog |
| Consumer needing long-term replay/audit | Durable subscription or dedicated event store matching retention needs |
| External low-bandwidth subscribers | Dedicated relay/egress with batch/rate controls |
| Untrusted subscribers or distinct permissions | Separate destinations/security boundaries |

Do not proliferate topics just to avoid a simple selector; equally, do not cram dozens of workloads with conflicting retention, SLAs, and security into one uncontrolled address.

## 6. How the Four Mechanisms Interact and Trade Off

| Mechanism | Enables | Cost/Risk | When to Use |
|---|---|---|---|
| Selector | Consumers receive only their subset | Evaluation/routing overhead, unmatched message backlog | Stable property-based subsets |
| Priority | Earlier dispatch of urgent work | Starvation, reordering, low-priority in-flight messages | Distinct urgency classes with SLAs |
| Message group | Per-aggregate ordering/affinity | Hot groups, reduced parallelism, ownership lifecycle | Strict per-key sequential handling |
| Topic fan-out | Independent subscribers receive events | Multiple references, storage/network/dispatch cost | Events consumed by multiple bounded services |

### 6.1. Selector + Group

When consumers on the same queue have differing selectors, verify every group has an eligible consumer for all its messages. A group can stall if its next message misses the selector of the consumer holding that group or if selectors are inconsistent.

For strict ordering, prefer a **uniform selector policy** across consumers on a queue/group, or route business subsets to separate queues before applying grouping.

### 6.2. Priority + Group

Priority picks which message dispatches sooner; group binds consumer ownership. They serve different goals. If a group contains both priority 2 and priority 9 messages, dispatch order can diverge from publish order as expected by the application. Never mix varying priorities with strict per-order sequences without testing.

### 6.3. Selector + Topic Fan-Out

Selectors ensure each subscriber receives only relevant events, cutting deliveries on non-matching subscriptions. Still, the broker must evaluate routing/filters and maintain subscription state. With hundreds of complex-selector subscribers, measure broker cost rather than looking only at consumer delivery rates.

### 6.4. Group + Topic Fan-Out

Topic fan-out replicates **reference streams** across subscriptions; grouping operates within each consuming queue/subscription. Identical group IDs across two subscriptions **do not create a single global owner** across independent subscribers. Each subscription processes the aggregate independently; coordinating side effects across subscribers requires version/coordination logic in the business layer.

## 7. Artemis Configuration: Queue Filters and Multicast Subscriptions

### 7.1. ANYCAST Queue for Selector Workloads

Fragment inside `<addresses>` of Artemis `broker.xml`:

~~~xml
<address name="perf.work">
    <anycast>
        <queue name="perf.work" durable="true"/>
    </anycast>
</address>
~~~

Producers/consumers target JMS queue `perf.work`. Consumer selectors filter on message properties.

### 7.2. Multicast Address with Static Queue Filters

To route stably by event category, the broker can attach queue filters:

~~~xml
<address name="perf.events">
    <multicast>
        <queue name="perf.events.billing" durable="true">
            <filter string="eventType IN ('invoice.created','invoice.paid')"/>
        </queue>
        <queue name="perf.events.risk" durable="true">
            <filter string="riskScore >= 80"/>
        </queue>
        <queue name="perf.events.audit" durable="true"/>
    </multicast>
</address>
~~~

This illustrates Artemis queue filter configuration; check exact schema syntax and queue provisioning for your broker version. Queue filters and JMS consumer selectors are both broker-evaluated filter expressions, but **attach at two different points**: queue routing vs consumer subscription. Avoid overlapping both needlessly, as messages can be dropped at routing before ever reaching the consumer.

If queues are already created via management API/auto-create, do not duplicate them in XML. Merge into existing address and security settings.

### 7.3. Classic Priority Policy

On ActiveMQ Classic, if priority ordering is required, verify policy support and configure:

~~~xml
<destinationPolicy>
    <policyMap>
        <policyEntries>
            <policyEntry queue=">" prioritizedMessages="true"/>
        </policyEntries>
    </policyMap>
</destinationPolicy>
~~~

This is Classic config in `activemq.xml`, not Artemis `broker.xml`. After enabling, re-benchmark throughput and starvation; do not enable globally by default if queues do not need priority, as it adds overhead.

## 8. Java/Jakarta JMS Lab: Measuring Selectors, Priority, Groups, and Fan-Out

The lab uses **Artemis 2.40.0**, Java 17, and Jakarta JMS 3.1. The broker must have queue `perf.work` and topic/address `perf.events` provisioned; the lab user needs send/consume permissions. Run examples against a lab broker, never production queues.

### 8.1. Maven

Layout:

~~~text
jms-dispatch-performance/
├── pom.xml
└── src/main/java/lab/DispatchFeaturesLab.java
~~~

`pom.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>lab</groupId>
  <artifactId>jms-dispatch-performance</artifactId>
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

### 8.2. Java Producer and Consumer Modes

Create `src/main/java/lab/DispatchFeaturesLab.java`:

~~~java
package lab;

import java.util.UUID;

import jakarta.jms.ConnectionFactory;
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSConsumer;
import jakarta.jms.JMSContext;
import jakarta.jms.JMSProducer;
import jakarta.jms.Message;
import jakarta.jms.Queue;
import jakarta.jms.TextMessage;
import jakarta.jms.Topic;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public final class DispatchFeaturesLab {
    private static final String QUEUE = "perf.work";
    private static final String TOPIC = "perf.events";

    private DispatchFeaturesLab() {}

    public static void main(String[] args) throws Exception {
        if (args.length == 0) {
            throw new IllegalArgumentException(
                    "send | selector | group | topic-publish | topic-subscribe");
        }

        String url = System.getenv().getOrDefault(
                "BROKER_URL", "tcp://127.0.0.1:61616");
        String user = required("BROKER_USER");
        String password = required("BROKER_PASSWORD");
        ConnectionFactory factory = new ActiveMQConnectionFactory(url);

        switch (args[0]) {
            case "send" -> sendQueue(factory, user, password);
            case "selector" -> consumeSelector(factory, user, password);
            case "group" -> consumeGroup(factory, user, password);
            case "topic-publish" -> publishTopic(factory, user, password);
            case "topic-subscribe" -> subscribeTopic(factory, user, password);
            default -> throw new IllegalArgumentException(
                    "Unknown mode: " + args[0]);
        }
    }

    private static void sendQueue(
            ConnectionFactory factory, String user, String password) {
        try (JMSContext context = factory.createContext(
                user, password, JMSContext.AUTO_ACKNOWLEDGE)) {
            Queue queue = context.createQueue(QUEUE);
            JMSProducer producer = context.createProducer()
                    .setDeliveryMode(DeliveryMode.PERSISTENT);

            for (int i = 1; i <= 100; i++) {
                String tenant = (i % 4 == 0) ? "globex" : "acme";
                String eventType = (i % 3 == 0)
                        ? "invoice" : "shipment";
                int priority = (i % 10 == 0) ? 9 : 4;
                String orderId = "order-" + (i % 12);

                TextMessage message = context.createTextMessage(
                        "payload-" + i);
                message.setStringProperty("tenant", tenant);
                message.setStringProperty("eventType", eventType);
                message.setIntProperty("schemaVersion", 2);
                message.setStringProperty("JMSXGroupID", orderId);
                message.setIntProperty("sequence", i);

                producer.setPriority(priority).send(queue, message);
            }
            System.out.println("QUEUE_SEND_COMPLETED count=100");
        }
    }

    private static void consumeSelector(
            ConnectionFactory factory, String user, String password)
            throws Exception {
        String selector =
                "tenant = 'acme' AND eventType = 'invoice' "
                + "AND schemaVersion >= 2";

        try (JMSContext context = factory.createContext(
                    user, password, JMSContext.AUTO_ACKNOWLEDGE);
             JMSConsumer consumer = context.createConsumer(
                    context.createQueue(QUEUE), selector)) {

            System.out.println("SELECTOR_ACTIVE " + selector);
            for (int i = 0; i < 20; i++) {
                Message message = consumer.receive(1000);
                if (message == null) {
                    break;
                }
                System.out.println("SELECTED sequence="
                        + message.getIntProperty("sequence")
                        + " tenant=" + message.getStringProperty("tenant")
                        + " type=" + message.getStringProperty("eventType")
                        + " priority=" + message.getJMSPriority());
            }
        }
    }

    private static void consumeGroup(
            ConnectionFactory factory, String user, String password)
            throws Exception {
        try (JMSContext context = factory.createContext(
                    user, password, JMSContext.AUTO_ACKNOWLEDGE);
             JMSConsumer consumer = context.createConsumer(
                    context.createQueue(QUEUE))) {

            System.out.println("GROUP_CONSUMER_READY");
            for (int i = 0; i < 30; i++) {
                Message message = consumer.receive(2000);
                if (message == null) {
                    break;
                }
                System.out.println("GROUP_DELIVERY group="
                        + message.getStringProperty("JMSXGroupID")
                        + " sequence="
                        + message.getIntProperty("sequence"));
            }
        }
    }

    private static void publishTopic(
            ConnectionFactory factory, String user, String password) {
        try (JMSContext context = factory.createContext(
                user, password, JMSContext.AUTO_ACKNOWLEDGE)) {
            Topic topic = context.createTopic(TOPIC);
            JMSProducer producer = context.createProducer()
                    .setDeliveryMode(DeliveryMode.PERSISTENT);

            for (int i = 1; i <= 30; i++) {
                TextMessage message = context.createTextMessage(
                        "event-" + i);
                message.setStringProperty("eventId",
                        "evt-" + UUID.randomUUID());
                message.setStringProperty("eventType",
                        (i % 2 == 0) ? "invoice" : "shipment");
                message.setIntProperty("riskScore", (i % 10) * 10);
                producer.send(topic, message);
            }
            System.out.println("TOPIC_PUBLISH_COMPLETED count=30");
        }
    }

    private static void subscribeTopic(
            ConnectionFactory factory, String user, String password)
            throws Exception {
        try (JMSContext context = factory.createContext(
                    user, password, JMSContext.AUTO_ACKNOWLEDGE);
             JMSConsumer billing = context.createConsumer(
                    context.createTopic(TOPIC),
                    "eventType = 'invoice'");
             JMSConsumer risk = context.createConsumer(
                    context.createTopic(TOPIC),
                    "riskScore >= 80")) {

            System.out.println("TOPIC_SUBSCRIPTIONS_READY");
            for (int i = 0; i < 10; i++) {
                Message invoice = billing.receive(1000);
                if (invoice != null) {
                    System.out.println("BILLING eventId="
                            + invoice.getStringProperty("eventId"));
                }

                Message highRisk = risk.receive(100);
                if (highRisk != null) {
                    System.out.println("RISK eventId="
                            + highRisk.getStringProperty("eventId"));
                }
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

**How to interpret the lab:**

- `send` emits 100 messages with tenant/eventType/schemaVersion/priority/group ID. This is test data, not a production benchmark.
- `selector` receives only matching messages. Non-matching messages remain in the queue.
- `group` consumes without a selector; to verify group ownership, run **multiple consumer processes concurrently** and log process/consumer ID alongside group ID. A single process with one consumer cannot demonstrate cross-consumer distribution.
- `topic-subscribe` creates two non-durable subscriptions with selectors; start subscribers **before** the publisher to receive all 30 events.
- The topic sample uses `AUTO_ACKNOWLEDGE` purely to demonstrate fan-out; to test durable backlog, create a durable subscription with a stable identity, publish while offline, then reconnect with the same identity.
- The producer creates a UUID per new event; if retrying the same event after a timeout, callers must keep the **original `eventId`** rather than calling the UUID generator again.

### 8.3. Running the Modes

PowerShell:

~~~powershell
$env:BROKER_URL = "tcp://127.0.0.1:61616"
$env:BROKER_USER = "lab"
$env:BROKER_PASSWORD = "LAB_ONLY_PASSWORD"
mvn -q -DskipTests package

# Terminal 1: send to queue.
mvn -q exec:java "-Dexec.mainClass=lab.DispatchFeaturesLab" "-Dexec.args=send"

# Terminal 2: receive only acme + invoice.
mvn -q exec:java "-Dexec.mainClass=lab.DispatchFeaturesLab" "-Dexec.args=selector"

# Run two or more group consumer processes to observe ownership.
mvn -q exec:java "-Dexec.mainClass=lab.DispatchFeaturesLab" "-Dexec.args=group"

# Subscriber terminal must run first.
mvn -q exec:java "-Dexec.mainClass=lab.DispatchFeaturesLab" "-Dexec.args=topic-subscribe"

# Publisher terminal.
mvn -q exec:java "-Dexec.mainClass=lab.DispatchFeaturesLab" "-Dexec.args=topic-publish"
~~~

Queue and topic must be properly provisioned on the broker, and the lab user must have required permissions. If you run `selector` after `group`, part of the queue will already be consumed. Reset the **lab queue** per administrative procedures before each comparison so datasets match.

## 9. Benchmarking: Measure Each Feature Alone Before Combining

### 9.1. Baseline Must Be Fixed

Before enabling selectors/priority/groups/fan-out, record the baseline:

- Broker and client versions, JVM, CPU/memory/disk/network.
- Queue/address, routing type, persistence mode, page policy.
- Message size distribution (p50/p95), headers/properties, and serialization.
- Producer rate, transaction/batch size, producer count.
- Consumer count, concurrency, prefetch/window/ack mode.
- Successful processing rate, redelivery, DLQ.
- Warm-up, measurement duration, dataset, run count, and load conditions.

Never compare a 1 KiB non-persistent run against a 64 KiB persistent run and blame the whole difference on selectors.

### 9.2. Recommended Benchmark Order

| Run | Single Changed Variable | Question |
|---|---|---|
| B0 | No selector, default priority, no group, 1 subscriber | Baseline throughput/latency |
| B1 | Simple selector, 90% match | Filter overhead at high match rate |
| B2 | Simple selector, 10% match | Backlog and dispatch when most messages do not match |
| B3 | Many differing selectors/consumers | Do CPU and routing overhead grow? |
| B4 | Fixed mix of priorities 0/4/9 | Dispatch order and starvation |
| B5 | Group count = consumer count | Parallelism/affinity |
| B6 | Fewer groups than consumers | Idle consumers / hot group |
| B7 | Topic subscribers scaled 1→5→20 | Routing, storage refs, and network egress |
| B8 | Durable subscriber offline for an interval | Backlog retention and disk usage |
| B9 | Combined selector + group + priority + fan-out | Interaction effects, never inferred from isolated runs |

Change only one variable in B1–B8. B9 tests the production-like combination.

### 9.3. Mandatory Metrics

| Metric | Interpretation | Break Down By |
|---|---|---|
| Publish rate | Producer sends/second | Producer, destination, priority |
| Dispatch/delivery rate | Broker deliveries/second | Queue/subscription, selector |
| Business completion rate | Consumer business commits/second | Consumer group, event type |
| End-to-end latency | Event created → business commit | p50/p95/p99, tenant, priority |
| Queue depth | Incomplete messages in queue | Queue, subscription |
| Oldest message age | Age of oldest waiting message | Selector/durable subscription |
| Delivering/in-flight | Dispatched/unACKed messages | Consumer and group |
| Consumer utilization | Busy vs idle time per consumer | Consumer ID, group ownership |
| Broker CPU/GC | Filter/routing/processing cost | Node and process |
| Storage I/O/bytes | Journal/page/large-message | Queue/subscription persistent |
| Network bytes | Ingress/egress | Subscriber, zone, protocol |
| DLQ/redelivery | Processing errors or repeated deliveries | Event type/group |

Do not use total queue depth to judge selector speed. Non-matching messages stay behind and drive up oldest age even while matching consumers report high throughput.

### 9.4. Calculating Fan-Out Throughput

Suppose a publisher emits \(R\) messages/second with an average of \(N_m\) matching subscriptions per message. Logical delivery workload is approximately:

\[
R_{\text{deliveries}} \approx R \times N_m.
\]

For example, 2,000 events/s with an average of 6 matching subscriptions:

\[
R_{\text{deliveries}} \approx 12,000 \text{ deliveries/s}.
\]

This estimates logical deliveries, **not** exact CPU or disk usage. Persistence, payload size, ACK batching, durable/offline subscribers, and protocol overhead can shift real costs substantially.

### 9.5. Calculating Match Ratio and Backlog

Let \(r\) be the selector match ratio, \(R\) the ingress rate, and \(\mu\) consumer capacity for matching messages. Consumers only see the eligible fraction:

\[
R_{\text{eligible}} = R \times r.
\]

If \(\mu < R_{\text{eligible}}\), eligible backlog grows. If \(\mu\) is ample yet selectors leave a subset uncovered, **unmatched backlog** still accumulates. Measure both match ratio and orphaned message counts.

## 10. Optimizing Each Mechanism for Its Goal

### 10.1. Optimizing Selectors

- Standardize property schemas and types on producers.
- Keep selectors small, clear, and tested; avoid dynamically generated arbitrary selectors.
- For large, stable partitions, prefer separate destinations to isolate backlog, ACLs, and capacity.
- Avoid overlapping consumer selectors without clear ownership rules.
- Track oldest age of unmatched messages; provision deliberate catch-all/quarantine consumers.
- Avoid filtering on properties not always set by producers; selectors comparing `NULL` values may not behave as expected.

### 10.2. Optimizing Priority

- Use only a few meaningful business priority tiers (e.g., urgent/normal/bulk).
- Dedicate capacity or weighted schedulers where fairness is required.
- Set SLAs for lower priorities; alert on starvation when oldest age exceeds thresholds.
- Prevent producers from arbitrarily tagging everything as priority 9; enforce governance at the application/contract layer.
- Do not substitute priority for partitions or separate queues when backlogs must be isolated.
- Measure reordering and in-flight counts after policy changes.

### 10.3. Optimizing Message Groups

- Choose a group key with wide distribution that still matches the aggregate needing ordering.
- Measure active group counts and messages-per-group distributions (p50/p95/max).
- Monitor consumer owners and aged groups; detect hot keys.
- Keep per-group processing sequential; never offload callbacks onto uncontrolled executors.
- Close groups when lifecycles genuinely end if application semantics allow.
- If a single aggregate is too hot, revisit domain modeling; split groups only when relaxing the ordering invariant is acceptable.

### 10.4. Optimizing Topic Fan-Out

- Create subscriptions only for consumers with real needs.
- Use durable subscriptions when offline retention is required; manage retention/expiry and retire abandoned subscriptions.
- Monitor backlog per durable subscription; one stale subscriber can retain storage indefinitely.
- Keep subscription selectors simple with clear schemas.
- Use separate queues/addresses when quotas, retention, SLAs, or ACLs differ.
- Measure network egress by subscriber and region; large payloads can make fan-out far costlier than routing metadata.

## 11. Misleading Interactions in Production

### 11.1. Selector + Priority

A consumer selector receives only a subset; priority orders dispatch within eligible messages. If a priority 9 message does not match an urgent consumer's selector, that consumer still will not receive it. Priority never bypasses selectors or ACLs.

### 11.2. Priority + Group

A group contains messages with differing priorities. The broker may dispatch higher-priority items first within the queue while the group keeps the same owner. If business logic needs strict sequential versions, priorities must not break sequence; never assume group ownership preserves publish order when priorities vary.

### 11.3. Group + Fan-Out

A multicast topic has multiple durable subscriptions. Each subscription has its own queue/dispatch; group ownership applies **per queue**, not across all subscribers. One order may be processed concurrently by billing and audit, so each subscription needs its own idempotency and sequence guards.

### 11.4. Durable Fan-Out + Selector

A durable subscription retains backlog while offline. If its selector matches 10% of events, it retains only that 10%; non-matching events can still go to other subscriptions. Changing selectors/identities can orphan old subscription queues. Before deleting a subscription, identify what backlog will be discarded.

### 11.5. One Queue, Multiple Consumers, Divergent Selectors

Consumer A uses `tenant=acme`; consumer B uses `tenant=globex`. This can partition work, provided every tenant has matching consumers and groups are not split improperly. If one consumer stops, its tenant builds backlog even while the other consumer sits idle. Separate destinations usually simplify capacity planning when tenants are major boundaries.

## 12. Runbook When Throughput Drops After Enabling a Feature

### Step 1 — Confirm Dataset and Changes

Record release, config revision, producer rate, message size, persistence mode, selectors, priority mix, group counts, and subscription counts. Compare against a baseline under identical conditions.

### Step 2 — Classify the Backlog

- Entire queue backlog growing: insufficient consumer capacity or broker bottleneck.
- Only unmatched messages growing: missing selector coverage.
- Low-priority growing while high-priority clears: starvation.
- One group/consumer aging: hot group or stalled owner.
- One durable subscription growing: slow/offline subscriber or obsolete selector.
- Broker network egress spiking: fan-out/subscriber count or large payloads.

### Step 3 — Inspect Delivering Counts and Consumer Utilization

High in-flight counts with low business commits point to slow handlers/DB or oversized prefetch/window. Idle consumers alongside growing backlog point to selector mismatches, too few groups, or inactive subscriptions.

### Step 4 — Check Broker Resources

Inspect CPU/GC, disk I/O, journal/paging, network bytes, address size, connection churn, and flow control. Do not blindly add consumers if the bottleneck is broker routing or network egress.

### Step 5 — Change One Variable and Re-Measure

Simplify selectors, split queues, rebalance group keys, cap priority classes, or retire expired durable subscriptions per policy. Change one factor at a time to verify causality.

### Step 6 — Verify Correctness

After tuning, verify zero message loss, no cross-tenant misrouting, intact per-group ordering, complete durable subscriber delivery, and adherence to priority SLAs/fairness. Higher throughput that breaks business ordering is not a successful optimization.

## 13. Anti-Patterns to Avoid

- **Selectors on bodies:** JMS selectors are not JSONPath; promote filter fields to headers/properties or route upstream.
- **Uncovered selectors:** messages accumulate endlessly; write coverage tests and alert on oldest age.
- **Priority 9 on all producers:** destroys priority meaning and starves normal traffic.
- **One group ID for the whole queue:** serializes all work and kills parallelism.
- **Random group ID per message:** fails to preserve per-aggregate ordering.
- **Async processing outside listeners without version guards:** broker dispatches in order while business commits race out of order.
- **Topics with unowned durable subscribers:** queues/subscriptions hoard backlog and fill storage.
- **New durable subscription name every deploy:** leaves orphaned subscriptions and unmanaged backlog behind.
- **Using selectors to simulate tenant quotas:** provides no capacity isolation; split queues for separate SLAs.
- **Benchmarking only `messages/sec`:** ignores p99, unmatched backlog, DLQs, and network/storage cost.

## 14. Performance and Correctness Test Matrix

| ID | Scenario | PASS Criteria |
|---|---|---|
| SEL-01 | 100% selector match | Baseline throughput/latency recorded |
| SEL-02 | 10% selector match | Unmatched messages retained/routed properly; oldest age metered |
| SEL-03 | No matching consumer | Alert detects unowned backlog |
| PRI-01 | Priorities 0/4/9 | Dispatch follows provider behavior; no preemption assumed |
| PRI-02 | Sustained high-priority load | Low-priority starvation/latency measured |
| PRI-03 | Split urgent/normal queues | Per-class fairness and SLAs met |
| GRP-01 | N groups evenly spread over M consumers | Groups never processed concurrently violating invariants |
| GRP-02 | Single hot group | Parallelism limit and oldest age identified |
| GRP-03 | Owner consumer restart | Redelivery/reassignment works; side effects idempotent |
| GRP-04 | Send `JMSXGroupSeq=-1` | Group ownership released per provider behavior |
| FAN-01 | 1, 5, 20 subscribers | Delivery rate, CPU, egress, and storage measured |
| FAN-02 | Durable subscriber offline | Backlog retained and delivered upon reconnect |
| FAN-03 | Different selectors per subscription | Each subscriber receives only matching messages |
| MIX-01 | Selector + priority + group | Routing and ordering contracts remain intact |
| MIX-02 | Fan-out + slow subscriber | Other subscribers proceed; slow backlog isolated/alerted |

Never mark PASS merely because no exception was thrown. Verify **message IDs, event IDs, counts, order/versions, business effects, queue/subscription depths, and latency**.

## 15. Self-Check Questions

**1. Selector `tenant='acme'` skips `tenant=globex` messages. Are those messages deleted?**  
No. On a queue, non-matching messages remain for other eligible consumers. If none match, backlog accumulates.

**2. Can a JMS selector filter nested fields inside a JSON body?**  
Not directly. Selectors inspect JMS headers/properties; producers must copy filterable fields to properties or route upstream.

**3. Can a priority 9 message preempt a consumer currently processing a priority 2 message?**  
No. Priority affects next-dispatch selection per provider, not preemption of active business handlers.

**4. Why might 16 consumers achieve only the throughput of 2 consumers?**  
There may be only 2 active groups, one hot group, a downstream bottleneck, or selectors leaving most consumers with no eligible messages. Inspect group distribution and consumer utilization.

**5. A topic has 10 durable subscribers and every event matches all of them. Roughly how many logical deliveries occur per event?**  
About 10 deliveries/subscription references per event; exact storage and CPU depend on provider, persistence, and consumer backlog.

**6. Do two subscribers sharing `JMSXGroupID` share a single owner?**  
No. Group ownership is scoped per queue/subscription; each independent subscriber can process that group separately.

**7. Why can enabling priority age normal messages even when consumers are healthy?**  
High-priority arrivals can saturate dispatch capacity; JMS priority does not guarantee weighted fairness.

**8. Can an offline durable subscriber impact broker disk?**  
Yes. Matching messages accumulate as backlog per persistence/retention policies even while other subscribers keep up.

**9. When should you split queues instead of making selectors more complex?**  
When tenants/classes need independent SLAs, quotas, security, retention, or scaling; separate queues establish cleaner capacity boundaries.

**10. Why measure p99 and oldest age alongside throughput?**  
Average throughput can climb while low-priority messages, unmatched tenants, or stale durable subscribers starve; p99 and age catch what is left behind.

## 16. Design and Operations Checklist

- [ ] Selectors use only JMS headers/properties with standardized property names/types.
- [ ] Every selector has consumer coverage; unmatched backlog is alerted.
- [ ] Selector expressions are simple and tested with positive/negative cases.
- [ ] Priorities lie within 0–9 with explicit urgency tiers and fairness rules.
- [ ] Verified provider applies priority as expected, especially Classic policy settings.
- [ ] Starvation and oldest age of low-priority messages are monitored.
- [ ] Group IDs use well-distributed aggregate keys; never one group for the entire queue.
- [ ] Active group count, hot keys, and consumer owner distribution are measured.
- [ ] Business handlers do not break post-dispatch ordering via uncontrolled concurrency.
- [ ] Group-close markers are emitted only when aggregate lifecycles truly end.
- [ ] Topic subscriber identities, selectors, and lifecycles are managed.
- [ ] Durable subscriptions have owners, retention limits, and retirement procedures.
- [ ] Fan-out is sized for matching subscriptions, payloads, persistence, and network egress.
- [ ] Features are benchmarked individually and combined on exact broker/client versions.
- [ ] Metrics include throughput, p95/p99, queue depth, oldest age, delivering, CPU/GC, I/O, disk, and network.
- [ ] Tested restart, redelivery, duplicates, offline subscribers, and slow consumers.
- [ ] Never traded correctness, ordering, or security just to boost `messages/sec`.

## 17. Conclusion

**Selectors decide which messages are eligible for a consumer; priority influences dispatch order; message groups bind consumer ownership by key; topic fan-out multiplies subscriptions receiving an event.** Each mechanism solves a distinct problem and introduces a distinct cost.

For predictable performance, keep selectors simple and covered, pair priority with fairness, pick distributed group keys that match aggregate ordering, manage durable subscribers, and size fan-out for real storage/network capacity. Benchmarks must measure **throughput alongside p95/p99, oldest-message age, per-queue/subscription backlog, and business correctness**. A faster configuration that strands unmatched messages, chokes on a hot group, or fills disk via offline subscribers fails to meet production requirements.

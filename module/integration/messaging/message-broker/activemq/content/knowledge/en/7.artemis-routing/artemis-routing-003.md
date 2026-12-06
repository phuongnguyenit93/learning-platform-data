# Multicast and replicating messages to subscribed queues

## 1. What does Multicast in Artemis actually "replicate"?

In **Apache ActiveMQ Artemis**, a producer sends a message to an **address**. An address with routing type **MULTICAST** routes that message to **all queues bound to the address with type MULTICAST that satisfy filter conditions**. Each selected queue receives **one logical delivery copy** of the message; consumers on each queue acknowledge and process their own copy independently.

Consider the Order service publishing an **OrderPaid** event to address **orders.events**:

~~~mermaid
flowchart LR
    P["Order Producer"] -->|"OrderPaid / MULTICAST"| A(("Address: orders.events"))
    A --> QI[("Queue: inventory.events")]
    A --> QB[("Queue: billing.paid")]
    A --> QA[("Queue: audit.events")]
    QI --> I["Inventory consumer"]
    QB --> B["Billing consumer"]
    QA --> U["Audit consumer"]
~~~

At the moment **one** OrderPaid message is sent, if all three queues are properly bound, each queue gets an opportunity to process that message. **Inventory committing** does not make the message disappear from **Billing** or **Audit**. Thus multicast creates **queue-based fan-out**, distinct from multiple consumers competing for work on **a single queue**.

In particular, "replicating" here means **replicating delivery responsibility**, without requiring the broker to create three independent physical payload byte copies on disk. Artemis can manage the shared message body and separate **queue references** to optimize storage; persistence details depend on version, message size, and storage mechanisms. What applications must rely on is that **each queue has its own delivery/ACK state**, not the number of physical copies.

This lesson belongs to the **Artemis Routing** chapter of module **INTEGRATION_MESSAGING_MESSAGE_BROKER_ACTIVEMQ**. The focus is how **MULTICAST routing** creates deliveries to subscribed queues, how to configure it, verify it with Java/JMS, and handle differing progress across queues.

## 2. Routing rules: address, routing type, queue binding

Artemis clearly distinguishes these entities:

| Entity | Function | In the example |
| --- | --- | --- |
| **Address** | Target where the producer sends messages | **orders.events** |
| **Routing type** | Rule selecting queues to receive messages | **MULTICAST** |
| **Queue** | Container holding message references waiting for consumers | **inventory.events**, **billing.paid**, **audit.events** |
| **Queue binding** | Associates a queue with an address and routing type | Three queues bound to **orders.events** as MULTICAST |
| **Filter** | Condition selecting messages for a queue/subscription | **billing.paid** only receives **eventType = 'OrderPaid'** |
| **Consumer** | Reads and ACKs messages from one queue | Inventory, Billing, and Audit run independently |

A queue belongs to one address, while an address can have **multiple queues**. With MULTICAST, Artemis evaluates matching queues at routing time and creates a delivery for **each queue**. If there is only **one queue** under the address, multiple consumers reading that queue still share work; there is no separate copy per consumer.

### Concrete example with two events

Suppose address **orders.events** has three queues:

- **inventory.events**: no filter, receives every event on the address.
- **billing.paid**: filter **eventType = 'OrderPaid'**.
- **audit.events**: no filter, receives every event on the address.

The producer sends two messages in sequence:

- **M1 — OrderPlaced** with property **eventType = OrderPlaced**.
- **M2 — OrderPaid** with property **eventType = OrderPaid**.

Expected distribution matrix:

| Receiving queue | M1: OrderPlaced | M2: OrderPaid | Why? |
| --- | --- | --- | --- |
| **inventory.events** | Yes | Yes | Queue has no filter, receives both |
| **billing.paid** | No | Yes | Filter only matches OrderPaid |
| **audit.events** | Yes | Yes | Queue has no filter, receives both |

Thus **2 producer sends** can produce **5 logical deliveries** across three queues. Do not interpret this as the producer calling send 5 times; the broker performs fan-out according to bindings and filters.

~~~mermaid
flowchart TD
    M1["M1: OrderPlaced"] --> R1{"MULTICAST route"}
    M2["M2: OrderPaid"] --> R2{"MULTICAST route"}
    R1 --> I1["inventory.events: M1"]
    R1 --> A1["audit.events: M1"]
    R1 -. "Filter mismatch" .-> X["billing.paid: no M1"]
    R2 --> I2["inventory.events: M2"]
    R2 --> B2["billing.paid: M2"]
    R2 --> A2["audit.events: M2"]
~~~

**Prerequisite:** the queue must exist or a matching subscription must be created **before the message is routed**. A queue created later does not automatically receive past history unless the system explicitly provides a separate replay/retroactive mechanism. An existing address without matching queues does not automatically retain all messages for future queues.

## 3. Comparing MULTICAST and ANYCAST on the same address

Artemis has two core routing types:

| Scenario | MULTICAST | ANYCAST |
| --- | --- | --- |
| Three matching queues under one address | Message is routed to **all three queues** | Message is normally routed to **one matching queue** |
| Three consumers reading **one queue** | Consumers still compete on that queue | Consumers also compete on that queue |
| Three independent services must each receive an event | Create **three MULTICAST queues** | Plain ANYCAST does not fan out to all three |
| Three workers must share one task queue | One queue with three consumers, no need for three queues | One ANYCAST queue with three consumers |
| Queue A is slow, queue B is fast | A has independent backlog/ACK; B can finish first | Depends on the chosen queue, not a copy for every queue |

Note that **an address can be configured to support both ANYCAST and MULTICAST**. In that case, the result depends on **the message's routing type**, client protocol, and how the destination is created. Never assume a producer is fanning out solely by looking at the address name.

With **JMS**, a **Topic** is typically mapped to MULTICAST; a **Queue** is typically mapped to ANYCAST. When applications use the Artemis Core API, AMQP, or other protocols, verify the message routing type and bindings explicitly; another protocol may map differently from JMS. In this hands-on lab, the producer uses a **JMS Topic** to **orders.events**, while consumers access each bound queue directly via its **fully qualified queue name**.

## 4. Declaring a MULTICAST address and subscribed queues in broker.xml

For repeatable test results, pre-create the address and queues in the broker. Place the following **inside the existing addresses element** of **broker.xml** on the Artemis broker:

~~~xml
<address name="orders.events">
    <multicast>
        <queue name="inventory.events" durable="true"/>
        <queue name="billing.paid" durable="true">
            <filter string="eventType = 'OrderPaid'"/>
        </queue>
        <queue name="audit.events" durable="true"/>
    </multicast>
</address>
~~~

This is a **configuration snippet**, not a complete **broker.xml** file. Do not add a second **addresses** element outside the existing configuration structure; integrate it per the schema and config rules of your Artemis release.

Meaning of attributes:

- **address name="orders.events"**: single publish target for the producer.
- **multicast**: routes to each MULTICAST queue meeting conditions.
- **queue name="..."**: creates each receiving group's binding; the three queues have independent ACK progress.
- **durable="true"**: the queue is configured as durable. For messages to survive restarts, delivery mode, storage, broker policies, and persistence settings must also match.
- **filter** on **billing.paid**: only messages whose **eventType** property equals the string **OrderPaid** are placed into this queue.

**An easily confused distinction:** a **queue filter** decides whether a message is routed/enqueued into that queue. A **JMS consumer selector** selects which messages a consumer receives from a queue/subscription; setting a selector on a consumer does not automatically remove non-matching messages from a shared queue. For some APIs creating topic subscriptions, the broker may implement the selector as a filter on the subscription queue. Therefore, when you need to reduce deliveries right at routing time, proactively place the filter on the **queue binding** or create an appropriate subscription selector.

### No need for three producers

The producer sends **one message** to **orders.events**. The broker selects queues at routing time. Do not implement three sequential send calls to three queues when the goal is a standard event broadcast, as that introduces partial-send risks if the producer fails mid-sequence.

Multicast also does **not** mean the broker guarantees all side effects of the three services complete simultaneously. Once routed, Inventory, Billing, and Audit work independently; the business system must tolerate differing latencies or add coordination if needed.

### If a queue is added after messages were already sent

Suppose message **M0** is sent when only **inventory.events** exists; later an administrator adds **audit.events**. The new Audit queue will receive **subsequent matching messages**, not M0 by default. For Audit to process M0, a historical source (event log/outbox, snapshot, archive, or pre-designed replay mechanism) is required. Configuring a durable queue **after** an event was published does not materialize deliveries for past events.

## 5. Auto-created subscription queues vs. statically configured queues

With JMS Topics, **each subscription** typically corresponds to a queue on the Artemis side. There are two key lifecycles:

### Non-durable subscription

When a client creates a regular consumer on a Topic, Artemis may create a **non-durable subscription queue** named/managed by the broker/client. Messages are routed to that queue while the subscription is active; closing the subscription loses eligibility to receive messages published while offline. This fits live UIs, dashboards, and state-change notifications that can be missed.

~~~java
Topic topic = context.createTopic("orders.events");
JMSConsumer liveConsumer = context.createConsumer(topic);
// Standard non-durable subscription, no offline backlog retained.
~~~

In this model, **a new consumer** on a Topic usually creates **a separate subscription**, so two consumers in two independent sessions can both receive the same event while both are subscribed.

### Durable subscription

With a properly registered durable subscription maintained by the broker, the subscription queue can retain messages published while the consumer is temporarily offline. The client receives the backlog when reopening with the exact subscription identity, subject to TTL/retention and broker policies.

~~~java
// factory, user, password already configured.
// context.setClientID must be called before using the connection.
JMSContext context = factory.createContext(
        user, password, JMSContext.AUTO_ACKNOWLEDGE);
context.setClientID("inventory-service-v1");

Topic topic = context.createTopic("orders.events");
JMSConsumer consumer =
        context.createDurableConsumer(topic, "inventory-orders");
~~~

This snippet only illustrates **durable registration**; real code must close consumers/contexts, handle errors, and properly manage clientID/subscriptionName. Non-shared durable subscriptions must obey JMS/provider identity and concurrent connection rules; when multiple consumers are needed on **the same subscription**, use shared durable subscriptions if supported by the broker/client and appropriate for the design.

**Important:** The three statically configured queues in Section 4 are **three durable queues attached to the MULTICAST address**, not three JMS durable subscriptions auto-generated by this **createDurableConsumer** snippet. If you simultaneously run code creating a new durable subscriber alongside the three static queues, **one additional subscription queue** and **one extra delivery** will be created for it when eligible. Avoid duplicate listener setups that make you think the broker is "unexpectedly duplicating messages".

### One queue with multiple consumers is not multicast to each consumer

Suppose **inventory.events** has three Inventory replicas:

~~~mermaid
flowchart LR
    A(("orders.events / MULTICAST")) --> QI[("inventory.events")]
    A --> QA[("audit.events")]
    QI --> I1["Inventory-1"]
    QI --> I2["Inventory-2"]
    QI --> I3["Inventory-3"]
    QA --> AU["Audit"]
~~~

Artemis routes one delivery to **inventory.events**. Inside that queue, replicas **Inventory-1/2/3** are **competing consumers**: normally each message is delivered to **one** instance at a time, and may be redelivered if the instance fails to ACK. **Audit** is a different queue so it receives its own delivery. For every Inventory replica to receive every event, each replica would need an independent subscription queue, which is usually undesirable for horizontally scaled services.

## 6. Accessing a specific queue via FQQN

Artemis's **Fully Qualified Queue Name (FQQN)** has the form:

~~~text
<address>::<queue>
~~~

Example:

~~~text
orders.events::inventory.events
orders.events::billing.paid
orders.events::audit.events
~~~

FQQN lets a client specify which queue among multiple queues under one address it wants. This is a convenient way to verify preconfigured fan-out using the JMS API:

~~~java
Topic destination = context.createTopic("orders.events"); // Publish to address.
Queue inventory = context.createQueue(
        "orders.events::inventory.events");                // Consume exact queue.
Queue billing = context.createQueue(
        "orders.events::billing.paid");
~~~

FQQN **is not a second topic name** and does not imply auto-creating three queues. The queues are already defined in **broker.xml**; the client uses FQQN to access them. Different protocols or client versions have different destination rules; verify FQQN support on the exact Artemis client when switching to Core/AMQP or another library.

If you switch to **createQueue("orders.events")** without FQQN, the client may interact with a queue sharing the address name or trigger auto-create/ANYCAST depending on config. This is a common mistake when an application expects multicast yet reads a queue other than the intended subscription queue.

## 7. Java JMS hands-on: two events, three queues, five deliveries

The following demo verifies the exact matrix in Section 2 on Artemis, using **Jakarta Messaging** and JMS transactions.

### Environment setup

- Start an **Apache ActiveMQ Artemis** broker and apply the MULTICAST address and three-queue configuration from Section 4.
- Connect the client to **tcp://127.0.0.1:61616** or the host port you published. If running Classic and Artemis brokers simultaneously and Artemis is mapped to **61617**, set **BROKER_URL=tcp://127.0.0.1:61617**.
- Provide **BROKER_USER**, **BROKER_PASSWORD**, plus **send** permission on the address and **consume** permission on the three queues. The broker must not route messages into ANYCAST due to misconfigured destinations.
- Use JDK 17+, Maven, and **org.apache.activemq:artemis-jakarta-client** compatible with the broker. Do not mix **jakarta.jms** and **javax.jms** namespaces in this demo code.

Standalone **pom.xml** example:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>lab.messaging</groupId>
    <artifactId>artemis-multicast-routing</artifactId>
    <version>1.0.0</version>
    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>
    <dependencies>
        <dependency>
            <groupId>org.apache.activemq</groupId>
            <artifactId>artemis-jakarta-client</artifactId>
            <version>2.42.0</version>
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
                <version>3.3.0</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

The Maven dependency version above is **a reference version** for illustration; in deployment environments pin a client artifact compatible with your broker version and verify the official support matrix. The code requires no JSON library: payloads use plain **TextMessage**, while routing relies on JMS properties.

Create **src/main/java/ArtemisMulticastProbe.java**:

~~~java
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSConsumer;
import jakarta.jms.JMSContext;
import jakarta.jms.Message;
import jakarta.jms.Queue;
import jakarta.jms.TextMessage;
import jakarta.jms.Topic;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

import java.util.Objects;
import java.util.UUID;

public final class ArtemisMulticastProbe {
    public static void main(String[] args) throws Exception {
        String url = System.getenv().getOrDefault(
                "BROKER_URL", "tcp://127.0.0.1:61616");
        String user = Objects.requireNonNull(
                System.getenv("BROKER_USER"), "Missing BROKER_USER");
        String password = Objects.requireNonNull(
                System.getenv("BROKER_PASSWORD"), "Missing BROKER_PASSWORD");

        String runId = UUID.randomUUID().toString();
        String selector = "labRun = '" + runId + "'";

        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(url);

        // Each queue is consumed with its own JMS transaction/session.
        try (JMSContext producer = factory.createContext(
                        user, password, JMSContext.SESSION_TRANSACTED);
             JMSContext inventory = factory.createContext(
                        user, password, JMSContext.SESSION_TRANSACTED);
             JMSContext billing = factory.createContext(
                        user, password, JMSContext.SESSION_TRANSACTED);
             JMSContext audit = factory.createContext(
                        user, password, JMSContext.SESSION_TRANSACTED)) {

            Topic topic = producer.createTopic("orders.events");

            // Send before creating consumers: durable queues already exist
            // in broker.xml, so they can still accumulate messages.
            send(producer, topic, runId, "evt-placed", "OrderPlaced");
            send(producer, topic, runId, "evt-paid", "OrderPaid");
            producer.commit();

            Queue inventoryQueue = inventory.createQueue(
                    "orders.events::inventory.events");
            Queue billingQueue = billing.createQueue(
                    "orders.events::billing.paid");
            Queue auditQueue = audit.createQueue(
                    "orders.events::audit.events");

            JMSConsumer invConsumer =
                    inventory.createConsumer(inventoryQueue, selector);
            JMSConsumer billConsumer =
                    billing.createConsumer(billingQueue, selector);
            JMSConsumer auditConsumer =
                    audit.createConsumer(auditQueue, selector);

            // Inventory receives both M1 and M2.
            expect(inventory, invConsumer, "OrderPlaced", "evt-placed",
                    "inventory.events");
            expect(inventory, invConsumer, "OrderPaid", "evt-paid",
                    "inventory.events");

            // Billing only receives M2 due to the queue filter.
            expect(billing, billConsumer, "OrderPaid", "evt-paid",
                    "billing.paid");
            if (billConsumer.receive(1500) != null) {
                billing.rollback();
                throw new IllegalStateException(
                        "billing.paid unexpectedly received extra message");
            }

            // Audit receives both M1 and M2, independent of Inventory's commit.
            expect(audit, auditConsumer, "OrderPlaced", "evt-placed",
                    "audit.events");
            expect(audit, auditConsumer, "OrderPaid", "evt-paid",
                    "audit.events");

            System.out.println("PASS multicast fan-out runId=" + runId);
        }
    }

    private static void send(
            JMSContext tx, Topic topic, String runId,
            String eventId, String eventType) throws Exception {
        TextMessage message = tx.createTextMessage(
                "{\"eventId\":\"" + eventId
                + "\",\"eventType\":\"" + eventType + "\"}");
        message.setStringProperty("labRun", runId);
        message.setStringProperty("eventId", eventId);
        message.setStringProperty("eventType", eventType);

        tx.createProducer()
                .setDeliveryMode(DeliveryMode.PERSISTENT)
                .send(topic, message);

        System.out.println("SENT " + eventType + " eventId=" + eventId);
    }

    private static void expect(
            JMSContext tx, JMSConsumer consumer,
            String expectedType, String expectedId,
            String queueName) throws Exception {
        try {
            Message message = consumer.receive(10000);
            if (!(message instanceof TextMessage)) {
                throw new IllegalStateException(
                        queueName + ": missing TextMessage");
            }
            String actualType = message.getStringProperty("eventType");
            String actualId = message.getStringProperty("eventId");
            if (!expectedType.equals(actualType)
                    || !expectedId.equals(actualId)) {
                throw new IllegalStateException(
                        queueName + ": unexpected event "
                        + actualType + "/" + actualId);
            }

            // Real applications must commit durable side effects before this step.
            tx.commit();
            System.out.println("ACK " + queueName + " <- "
                    + actualType + "/" + actualId);
        } catch (Exception failure) {
            tx.rollback();
            throw failure;
        }
    }
}
~~~

In this example, **producer.commit()** confirms both sends in the same JMS transaction. Each **expect()** acknowledges the message on **its queue's corresponding session**; Inventory's commit does not automatically ACK for Audit. **billing.paid** never receives OrderPlaced at routing time because of the queue filter. Selector **labRun** on the consumers serves solely to isolate separate lab runs.

Run in PowerShell inside the Maven directory containing the example:

~~~powershell
$env:BROKER_URL = "tcp://127.0.0.1:61616"
$env:BROKER_USER = "your-artemis-user"
$env:BROKER_PASSWORD = "your-artemis-password"

mvn -q compile exec:java "-Dexec.mainClass=ArtemisMulticastProbe"
~~~

If the Artemis broker is published on port **61617**, update **BROKER_URL** accordingly; applications running inside the same Compose network use the service hostname and internal broker port instead of the host's localhost. The passwords in the snippet are placeholders and must be replaced with real credentials.

### Expected output

~~~text
SENT OrderPlaced eventId=evt-placed
SENT OrderPaid eventId=evt-paid
ACK inventory.events <- OrderPlaced/evt-placed
ACK inventory.events <- OrderPaid/evt-paid
ACK billing.paid <- OrderPaid/evt-paid
ACK audit.events <- OrderPlaced/evt-placed
ACK audit.events <- OrderPaid/evt-paid
PASS multicast fan-out runId=...
~~~

In the lab there is a single sequential producer, messages share the same priority, there are no errors, and each queue has one consumer; expected ordering on each queue is stable. In real systems with multiple producers, priorities, rollbacks, redeliveries, failovers, or multiple consumers, do not assume a single **global processing order** across queues.

**Note on re-running:** **durable** queues can retain messages from prior lab runs. The sample uses consumer selector **labRun** so it reads only the current run; old messages are not automatically deleted from the queue by the selector. Use dedicated test queues/instances and manage old backlogs deliberately—avoid running purge commands on production queues.

## 8. ACK and rollback are scoped per queue

After multicast, each queue maintains its own delivery state. There is no global ACK meaning "all subscribers are done".

~~~mermaid
sequenceDiagram
    autonumber
    participant P as Producer
    participant A as Address orders.events
    participant QI as Inventory queue
    participant QA as Audit queue
    participant CI as Inventory consumer
    participant CA as Audit consumer

    P->>A: Publish OrderPaid
    A->>QI: Create delivery for Inventory
    A->>QA: Create delivery for Audit
    QI->>CI: Dispatch
    QA->>CA: Dispatch
    CI->>CI: Business commit
    CI-->>QI: JMS ACK / commit
    Note over QA: Audit has not ACKed yet
    CA->>CA: Business error
    CA-->>QA: rollback
    QA->>CA: Redelivery per policy
    CA-->>QA: ACK when retry succeeds
~~~

| Scenario | Inventory queue | Audit queue |
| --- | --- | --- |
| Inventory ACKs, Audit has not received yet | No unACKed copy left for Inventory | Message still waiting for Audit |
| Inventory ACKs, Audit rolls back | Not redelivered to Inventory just because Audit failed | Audit can be redelivered |
| Inventory consumer offline, Audit online | Durable Inventory queue can accumulate backlog | Audit can still process |
| Inventory queue is deleted | No backlog left on that queue after deletion | Audit queue is not deleted by default |
| Broker hits shared resource limits | Backlog/flow control can affect producers or the entire address | ACK independence does not mean complete resource independence |

**Transaction scope:** A JMS transaction on one session groups sends/receives belonging to that session. It does not create a distributed transaction across Inventory's database and Audit's database. If a subscriber commits its database yet loses connection before JMS commit, the message may be redelivered **within that queue**. Consumers must use an **idempotency key** such as a stable eventId to prevent duplicate side effects.

### Why observe each queue individually?

Suppose one message is routed to three queues; two queues have ACKed, and one queue has backlog. An address-level pending count cannot be interpreted as "unprocessed system-wide events" without knowing how metrics sum queue references. To identify a stuck receiving group, inspect at least:

- **Message count / pending** per queue.
- **Delivering/in-flight** and consumer count per queue.
- **Oldest message age** or backlog lag.
- Redelivery, expired, DLQ, and processing errors per group.
- Journal/paging and resource limits at the address/broker level.

One slow subscriber **does not undo another subscriber's ACK**. However, because queues share broker resources, an excessive backlog in one queue can still increase memory/disk pressure or trigger flow control on producers.

## 9. Filtered distribution: route-time vs. receive-time

Filters are commonly applied at two layers with distinct purposes:

**Queue filter at binding**:

~~~xml
<queue name="billing.paid" durable="true">
    <filter string="eventType = 'OrderPaid'"/>
</queue>
~~~

When OrderPlaced is published, **billing.paid receives no delivery** of that message. This avoids accumulating irrelevant messages in the Billing queue.

**JMS consumer selector**:

~~~java
JMSConsumer consumer =
        context.createConsumer(queue, "region = 'VN'");
~~~

This selector restricts which messages a consumer receives from the selected queue. Non-matching messages **are not automatically deleted from the queue**; another consumer may receive them depending on its selector and policies. If there is only one consumer with an overly narrow selector, the queue can accumulate unconsumed messages.

If an application wants **two independent processing groups filtering on different conditions**, create **two independent MULTICAST queues with respective filters** to separate backlog ownership and ACK behavior. Do not create one queue and attach two different selectors to two consumers expecting both to receive matching messages; within a single queue they still compete for consumption.

Branching example:

~~~text
orders.events (MULTICAST)
  ├─ billing.paid      filter: eventType = 'OrderPaid'
  ├─ shipping.created  filter: eventType = 'OrderPlaced'
  └─ audit.events      no filter
~~~

Messages with a missing or mistyped **eventType** property may fail to match the filter; schema and property types must stay consistent when the producer sends. For instance, having **OrderPaid** in the JSON payload **without a JMS eventType property** will not automatically match the queue filter: Artemis filters on message properties/headers, not by parsing JSON fields under this filter rule.

## 10. Combining MULTICAST with dynamic subscriptions and offline lifecycles

A MULTICAST address can simultaneously hold **static queues** and **subscription queues created by JMS clients**, provided broker policy allows it.

| Receiving path | When consumer goes temporarily offline | Condition to retain backlog |
| --- | --- | --- |
| Static queue **durable=true** | Queue continues to exist | Queue is not deleted; message matches, durability/storage and policy satisfied |
| JMS **durable subscription** | Broker maintains subscription | Subscription was already registered, identity stays stable, quota/TTL allow |
| JMS **non-durable subscription** | Subscription ends when consumer closes/disconnects per lifecycle | No guarantee of receiving messages published while subscription was inactive |
| Non-durable or auto-delete static queue | May be deleted per policy | Cannot rely on queue surviving restart/offline period |

What decides fan-out at publish time is: **whether the queue/subscription exists and is properly bound**. A pre-created durable queue receives deliveries even while consumers are disconnected; when the consumer later reconnects, it can drain the backlog. A closed non-durable subscription does not keep receiving new messages just because the topic/address still exists.

**Distinguishing "durable queue" from "persistent message":** A durable queue pertains to **queue lifecycle**. **DeliveryMode.PERSISTENT** is the message durability requirement under the JMS contract and broker settings. To recover backlog across restarts, queue, message, storage, and retention policies must all be designed appropriately. In any case, PERSISTENT does not automatically create a new subscription for an unregistered client.

### Testing across restarts

A good test:

1. Create the address with three **durable queues** as in Section 4.
2. Publish one persistent message with a unique **eventId**.
3. **Do not run a consumer** on **audit.events**; let Inventory and Billing process their parts.
4. Restart the broker **while preserving the journal/storage**, without deleting data volumes.
5. Start the **audit.events** consumer and receive the waiting message.

Expected result: Audit can retrieve its own queue's durable backlog. This test does not prove replay for a **non-durable subscriber created after publish** — those are two different mechanisms.

## 11. Security and governance of MULTICAST queues

When multiple applications share **orders.events**, you must control **who may publish** and **who may consume each queue**. Successfully authenticating a user does not mean they are authorized to send/receive on every destination.

Permissions may involve:

- **send** on the address for producers.
- **consume** on each service's queue/subscription.
- **browse** for monitoring without consuming.
- **createDurableQueue**, **createNonDurableQueue**, **deleteDurableQueue**, **deleteNonDurableQueue** for dynamic subscribers if allowed.
- **manage** for administrators, restricted from regular applications.

Illustrative **security-setting** example by address, placed inside the broker's security-settings section using **existing roles**:

~~~xml
<security-setting match="orders.events">
    <permission type="send" roles="orders_publisher"/>
    <permission type="consume" roles="orders_consumers"/>
    <permission type="browse" roles="orders_observer"/>
</security-setting>
~~~

This is only a minimal address-level permission model; it **does not isolate** Inventory from Billing if both hold the **orders_consumers** role. To isolate permissions at the queue level, design policies targeting **FQQN** or the corresponding authorization mechanism in your deployed Artemis release, then test with each user. Never paste over a broader security configuration or broker defaults without fully assessing the impact.

### Risk of uncontrolled queue auto-creation

If producers or clients arbitrarily create durable subscriptions/queues, a MULTICAST address can accumulate many queues with unattended backlogs. Each matching queue increases the number of logical deliveries to manage. Restrict queue creation permissions, use clear owner-based subscription names, monitor queues with prolonged zero-consumer states, and establish safe queue deletion procedures.

Never delete a queue still holding business messages without a handoff or replay policy. Likewise, do not use **auto-delete-queues** indiscriminately to "clean up" queues when a service goes temporarily offline, as doing so can destroy backlog that durable subscribers need to preserve.

## 12. Common pitfalls when verifying multicast

| Symptom | Likely cause | How to check |
| --- | --- | --- |
| Publish succeeds yet only one service receives | Only one queue/ANYCAST exists, or two consumers on the same queue compete for messages | Inspect address, routing type, and the queue name each client consumes |
| Consumer uses the right address yet sees no messages | Reading the wrong queue or missing FQQN | Check **orders.events::queueName** |
| **billing.paid** does not receive OrderPaid | Producer missing **eventType** JMS property, wrong type/case, or filter mismatch | Inspect message properties and actual queue filter |
| **billing.paid** also receives OrderPlaced | Filter not applied to the active queue, or queue persisted from old config | Inspect queue binding/filter in the broker, not just source config files |
| One queue ACKed, the other still has backlog | Normal independent MULTICAST behavior | Check message count and consumers of each queue |
| New queue does not receive old events | Queue was created after publish time | Use event replay/outbox if historical data is needed |
| Backlog remains after consumer restart | Durable queue still exists and messages were unACKed | Expected; check TTL, journal, and consumer state |
| Backlog disappears when consumer closes | May be using non-durable subscription or auto-delete queue | Identify the subscription queue's lifecycle |
| Message redelivered after rollback | At-least-once delivery; transaction was not ACKed | Check redelivery, idempotency, and retry policy |
| Publish slows down or blocks when one queue stops processing | Storage/paging/address limits or shared flow control | Monitor queue size, journal, disk, address policy, and producer latency |
| Consumer receives messages from an "old test run" | Durable queue still holds backlog from earlier runs | Use **labRun** selector or deliberately reset the **test queue** |

### Diagnosing in the exact routing order

When seeing "producer sent but Billing didn't receive", check top-down:

1. Did the producer send to the **right address**? Is the actual destination a **JMS Topic**, or was it mistakenly a JMS Queue?
2. Does the message carry **MULTICAST routing type**? Does the address have a matching MULTICAST binding?
3. Did **billing.paid** exist **before sending** and bind to the right address?
4. Does the queue filter accept **eventType** and the other properties?
5. Does the queue have pending/in-flight messages, or did some consumer already ACK them?
6. Does the consumer's user have consume permission on the exact FQQN and connect to the right broker?
7. Could the message have **expired, redelivered, or moved to DLQ** per policy?

Do not conclude "Artemis only delivers one copy" from observing a single JMS listener; inspect the **queue bindings structure** first.

## 13. Advanced experiments to understand fan-out

### Experiment A — Two consumers on one queue

Start two **Inventory** instances both reading **orders.events::inventory.events**. Publish 20 events with distinct eventIds. Check total ACKed messages across both instances and verify each event is normally processed by one instance in that queue, not both. Compare with **audit.events**: Audit has its own delivery of all 20 events.

### Experiment B — One slow queue, one fast queue

Pause the Audit consumer while keeping Inventory active. Publish 50 OrderPlaced events. Queue **audit.events** accumulates 50 deliveries if no other filter/TTL applies; Inventory can ACK its own deliveries. Start Audit later and inspect eventIds and oldest-message age. Monitor resource limits if traffic increases.

### Experiment C — Changing filters

Create queue **shipping.created** under the MULTICAST address with filter **eventType = 'OrderPlaced'**. Publish a mix of **OrderPlaced** and **OrderPaid**. Prove this queue only receives matching events; adding the queue after sending a batch does not retroactively include the previous batch.

### Experiment D — Counting deliveries when changing queue count

Starting from an address with two unfiltered queues, increase to four unfiltered queues, publishing the same **N** messages in each setup. Compare message references/enqueues across all queues (without confusing them with send call counts). Discuss storage/dispatch overhead and the risk of growing backlog when adding consumer groups.

### Experiment E — Independent ACKs and safe replay

Publish one **OrderPaid** to two queues. Consumer A commits JMS after writing its database; consumer B intentionally rolls back once. Verify B gets redelivered per policy while A is not redelivered just because B failed. If B already committed its side effect before losing JMS commit, use eventId as an idempotency key before retrying so no duplicate business change occurs.

## 14. Design self-check

A sound Artemis multicast design must clearly answer:

| Question | Required answer |
| --- | --- |
| Where does the producer send? | A specific **address**, e.g. orders.events |
| Is the path truly MULTICAST? | Matching message routing type and MULTICAST queue bindings |
| Who needs an independent delivery copy? | Each **consumer group** needs its own queue; replicas in the same group share a queue |
| Which messages enter the queue? | Definable queue filter and JMS properties |
| Is backlog retained when a service is offline? | Queue/subscription lifecycle, durability, TTL, persistence, and retention |
| What happens to other services when one ACKs? | Independent ACK/rollback per queue |
| From when does a newly added consumer group receive data? | From when its queue/subscription is created and receives routing; past replay requires separate design |
| What if one queue's backlog grows large? | Metrics, quotas, paging, alerts, and handling procedures |
| Who is allowed to send/consume/create/delete? | Security roles and permissions per address/queue |

The core of **MULTICAST in Artemis** is that **one message sent to an address can produce multiple independent logical deliveries**, each belonging to **one matching queue**. The queue is the unit of buffering, redelivery, and ACK; consumers operate only on their chosen queue. This perspective accurately explains fan-out, filtering, offline backlog, decoupled processing progress, and operational cost as the number of subscription queues grows.

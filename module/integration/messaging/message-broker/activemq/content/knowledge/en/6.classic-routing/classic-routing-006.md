# Advisory messages and tracking changes on the broker

> **Chapter:** Classic Routing  
> **Scope:** Apache ActiveMQ **Classic 5.x** in the `INTEGRATION_MESSAGING_MESSAGE_BROKER_ACTIVEMQ` module — asynchronous messaging with queues/topics, JMS, routing, acknowledgments, transactions, redelivery, DLQs, security, and broker monitoring. This lesson focuses on Classic **advisory messages**; the topic names, payload types, and XML below must not be applied verbatim to ActiveMQ Artemis.

## 1. Problem: knowing when broker topology and behavior change

A Java service sends requests to queue `orders.created`; a pool of workers receives and processes them. During a new worker rollout, the monitoring system wants to answer:

- How many consumers are actually connected to this queue? Which consumer just arrived or just left?
- Which producer just connected or disconnected? Did the broker just create a new destination?
- Are there signs of slow consumers, producers blocked by resources, or expired messages?
- How does this real-time change stream differ from counters read via JMX?

ActiveMQ Classic provides **advisory messages**: the broker **publishes administrative notifications** to special topics when relevant events occur. A monitoring application can attach a JMS consumer to receive these notifications just like subscribing to a normal JMS topic.

Example of a consumer starting to listen on queue `orders.created`:

~~~text
Order worker --createConsumer("orders.created")--> ActiveMQ Classic
                                                   |
                                                   | broker emits advisory message
                                                   v
                          ActiveMQ.Advisory.Consumer.Queue.orders.created
                                                   |
                                                   v
                                        Monitoring JMS subscriber
                                                   |
                                                   v
                               Log changes / update view / trigger alert
~~~

**Fundamental distinction:** an advisory is a **notification about broker activity and state**; it is not an order, not business data from `orders.created`, and not a durable audit log by default. A consumer of an advisory topic **does not** pull business messages out of `orders.created`.

### Expected outcomes after this lesson

You will be able to:

1. Identify the right advisory topic for a **Classic** event type, distinguishing advisories for connections, destinations, consumers, producers, and message/consumer conditions.
2. Write a Java JMS listener that reads Classic-specific payloads `ConsumerInfo`, `RemoveInfo`, `ProducerInfo`, `DestinationInfo`, and `ConnectionInfo` when present.
3. Launch a test consumer/producer and observe the corresponding advisories; understand why some events might not appear yet.
4. Enable/disable and **selectively** configure advisories in `activemq.xml` via broker/destination policies.
5. Combine advisories with **JMX/metrics/logs** to operate reliably without mistaking transient events for a long-term source of truth.

## 2. ActiveMQ Classic's advisory mechanism

In Classic, the broker can publish advisories to **topics under the `ActiveMQ.Advisory.` namespace**. Listeners use a JMS `Topic`, even when the observed target is a **queue**.

Flow when a worker connects:

1. The Java worker creates a connection/session, then calls `createConsumer(queue)`.
2. The broker registers the consumer and publishes an advisory about the consumer appearing, if the corresponding feature is enabled.
3. The advisory is sent to a dedicated topic, such as `ActiveMQ.Advisory.Consumer.Queue.orders.created`.
4. The JMS subscriber receives the message and inspects the **broker command/data structure**, rather than assuming the message is a `TextMessage` or JSON.
5. When the consumer closes or the connection drops, the broker can emit an advisory carrying **remove** information.

The message delivered to the listener is typically `org.apache.activemq.command.ActiveMQMessage`; event details live in `getDataStructure()`, for example:

- `ConsumerInfo`: a new consumer was added.
- `ProducerInfo`: a new producer was added.
- `ConnectionInfo`: a new connection was added.
- `DestinationInfo`: a destination was added/removed.
- `RemoveInfo`: the broker notifies that a corresponding object was removed/closed; check the **subscribed topic** and **object ID** to identify the object kind.

These are **ActiveMQ Classic API/command types**, not standardized JMS payloads. Another JMS provider or an Artemis branch is not required to produce these classes.

### 2.1. System topics vs business destinations

| Role | Example | Key point |
|---|---|---|
| Business queue | `orders.created` | Workers consume job messages from the queue |
| Queue consumer advisory | `ActiveMQ.Advisory.Consumer.Queue.orders.created` | Subscribers track consumers added/removed on the queue |
| Queue producer advisory | `ActiveMQ.Advisory.Producer.Queue.orders.created` | Subscribers track producers added/removed |
| Connection advisory | `ActiveMQ.Advisory.Connection` | Notifies connections created/removed, not specific to any queue |
| Queue destination advisory | `ActiveMQ.Advisory.Queue` | Notifies queue creation/removal |
| Topic destination advisory | `ActiveMQ.Advisory.Topic` | Notifies topic creation/removal |

A queue named `orders.created` and an advisory topic ending with `orders.created` are **two different destinations**. If you mistakenly subscribe to `orders.created` as a business topic, you will not receive queue consumer add/remove events.

### 2.2. Common advisory categories

| Change type | Common Classic topic / selection method | What can be inferred |
|---|---|---|
| Connection created/removed | `ActiveMQ.Advisory.Connection` | Connection state changed at the broker |
| Consumer added/removed | `ActiveMQ.Advisory.Consumer.Queue.<queue>` or `.Topic.<topic>` | Destination's consumers changed |
| Producer added/removed | `ActiveMQ.Advisory.Producer.Queue.<queue>` or `.Topic.<topic>` | Destination's producers changed |
| Queue/topic created/removed | `ActiveMQ.Advisory.Queue`, `ActiveMQ.Advisory.Topic` | Destination inventory changed |
| Temporary destinations | `ActiveMQ.Advisory.TempQueue`, `ActiveMQ.Advisory.TempTopic` | Temporary queue/topic created or removed |
| Slow consumer | `AdvisorySupport.getSlowConsumerAdvisoryTopic(destination)` | Broker detected a case meeting advisory conditions per policy/strategy |
| Fast producer | `AdvisorySupport.getFastProducerAdvisoryTopic(destination)` | Producer deemed to apply pressure by broker criteria |
| Message delivered/consumed | Topics returned by `AdvisorySupport.getMessageDeliveredAdvisoryTopic(...)`, `getMessageConsumedAdvisoryTopic(...)` | Per-message events; volume can be very high |
| Message expired / discarded / no consumer | Corresponding `AdvisorySupport` methods, depending on policy | Specific events when broker triggers policies |

`<queue>` and `<topic>` are **placeholders for the destination name**, not literal characters to type into the JMS topic. For example, if the queue name is `orders.created`, the consumer advisory is `ActiveMQ.Advisory.Consumer.Queue.orders.created`.

For special-condition advisories, **use `org.apache.activemq.advisory.AdvisorySupport` from the Classic client** to construct the exact topic. Avoid hand-concatenating strings for every type since advisory prefixes/names are not standard JMS API; verify matching broker/client major versions.

### 2.3. Classic wildcards

Classic supports wildcards in topic destination names under its own rules:

- `*` matches **one** dot-delimited name segment.
- `>` matches **one or more** remaining segments in the name, placed at the end of the path per Classic wildcard semantics.

For example, a subscriber can watch consumers across queues starting with `orders.` via:

~~~text
ActiveMQ.Advisory.Consumer.Queue.orders.>
~~~

However, when you only care about `orders.created`, **subscribing to the exact topic** saves traffic and prevents leaking information about other destinations.

**Wildcards are an ActiveMQ Classic routing feature, not a standard JMS rule.** Do not assume this syntax ports as-is to Artemis or another broker.

## 3. What advisories can tell you—and what they cannot

A `ConsumerInfo` event indicates the broker registered a consumer. It **does not prove** that consumer is executing business logic properly, has a healthy database connection, or has acknowledged messages.

Similarly:

- `ProducerInfo` indicates a producer is present, **not** how many messages were sent successfully.
- `DestinationInfo` indicates a queue/topic was created or removed, **not** how many orders are queued inside.
- `RemoveInfo` indicates the broker removed an ID, **not** necessarily whether the cause was a clean deploy, timeout, crash, or network drop.
- A slow-consumer advisory indicates the broker detected it by its own criteria, **not** a complete measurement of application latency.
- Message advisories for delivery/consumption reflect broker/JMS milestones, **not** that an external database or HTTP transaction has committed.

### 3.1. Event streams differ from state snapshots

Advisories are a stream of change notifications. Some advisories send info about already-existing objects when a new subscriber connects, yet **never treat an advisory stream as an atomic, complete, durable snapshot**.

Scenario: the monitor disconnects for 30 seconds while two workers appear and disappear during that window. Upon reconnect, the monitor might not receive both transitions needed to reconstruct history accurately. Even if current-state notifications are emitted, **missed history is not automatically replayed** like a Kafka log.

Reliable approach:

1. Use **JMX** (or equivalent admin/metrics APIs) to fetch current state: queues, consumer counts, producer counts, queue sizes.
2. Use **advisories** for near-real-time change awareness and to trigger data refreshes.
3. **Periodically reconcile** the full snapshot; never only increment/decrement counters based solely on received advisories.
4. After reconnect/failover, treat cached state as **unverified** until re-synchronized with the broker.

A sound architecture uses advisories to trigger snapshot refreshes while snapshot metrics drive alerts:

~~~mermaid
flowchart LR
    A["ActiveMQ Classic broker"] -->|"Advisory topic"| E["Event listener"]
    E -->|"Signals change"| R["Refresh coordinator"]
    A -->|"JMX/current metrics"| R
    R --> S[("Current topology snapshot")]
    S --> D["Dashboard / alert"]
    T["Periodic reconciliation"] --> R
~~~

Do not use advisories as a **mandatory multi-month audit log**. Audit requirements call for a dedicated durable store (database, retained logs, or an appropriate event store).

## 4. ActiveMQ Classic configuration: enabling advisories and choosing granularity

### 4.1. Enabling advisories on the broker

In **ActiveMQ Classic's `conf/activemq.xml`**, the `broker` element has the `advisorySupport` attribute. Many Classic distributions enable advisories by default, but you must check your actual file and running version.

Example broker element (fragment, **not a full `activemq.xml` file**):

~~~xml
<broker xmlns="http://activemq.apache.org/schema/core"
        brokerName="classic-lab"
        advisorySupport="true">

    <!-- Existing transportConnector, persistenceAdapter, plugins... -->

</broker>
~~~

If `advisorySupport="false"`, do not expect the advisories described above even though TCP/JMS messaging still works. Conversely, **enabling advisories does not automatically emit every message-level notification**: many types must be enabled selectively in destination policies.

Do not replace your entire existing `<broker>` element with this snippet; when practicing, add/adjust only the relevant attribute on your existing configuration. Changing broker config may require a restart according to your deployment procedure.

### 4.2. Enabling specific advisories via destination policy

For `orders.` queues, you can add settings inside your existing `<destinationPolicy>`:

~~~xml
<destinationPolicy>
    <policyMap>
        <policyEntries>
            <policyEntry queue="orders.>"
                         advisoryForSlowConsumers="true"
                         advisoryWhenFull="true"
                         advisoryForConsumed="false"
                         advisoryForDelivery="false"/>
        </policyEntries>
    </policyMap>
</destinationPolicy>
~~~

Meaning:

- `queue="orders.>"`: policy applies to queues matching the name pattern, such as `orders.created`.
- `advisoryForSlowConsumers="true"`: allows emitting slow-consumer notifications when the broker identifies the condition via the appropriate mechanism/strategy.
- `advisoryWhenFull="true"`: emits advisories when a destination hits resource-full conditions per broker policy.
- `advisoryForConsumed` and `advisoryForDelivery` are set to `false` to avoid emitting on every consume/deliver in a topology-monitoring setup. Enabling them on high-throughput queues can scale advisory volume per message.

**Important:** the snippet above is a selective example. If the broker already has `<destinationPolicy>`, `<policyMap>`, or a matching `<policyEntry>`, **merge attributes** into the existing entry while preserving other settings (memory, pending, dead letter, redelivery, dispatch...). Do not create two overlapping policies assuming both will apply together.

Some advisories such as **slow consumer** appear only when the broker detects the corresponding condition; setting the flag alone does not immediately generate events. Exact detection criteria and policies should be checked against your actual Classic version.

### 4.3. Performance impact

Advisories carry real overhead:

- Every producer/consumer/connection change can generate additional administrative messages.
- For message-level advisories (`MessageDelivered`, `MessageConsumed`), observed load can approach **business message volume** if broadly enabled.
- A slow monitoring subscriber or excessive logging can itself become a load source and obscure critical signals.
- The broker must handle additional topics, wildcard subscribers, and command serialization.

Therefore **prefer topology advisories**, enable message-level advisories only in targeted diagnostics, and rely on aggregated metrics to evaluate steady-state throughput/latency.

## 5. Java lab: receiving advisories and decoding events

This lab uses **ActiveMQ Classic 5.18.3** and the **`javax.jms`** namespace. That is a fixed example version, not a claim of being the latest release. The code does not use `jakarta.jms` or `artemis-jakarta-client`, because it targets **Classic 5.x**.

You need a running Classic broker with a compatible TCP transport connector at `tcp://127.0.0.1:61616`. Accounts and roles must have permission to connect, subscribe to advisory topics, and create consumers/producers on queue `orders.created`. Use a lab broker; never expose sensitive advisories publicly.

### 5.1. Standalone Maven project

~~~text
classic-advisory-lab/
├── pom.xml
└── src/main/java/lab/
    └── ClassicAdvisoryLab.java
~~~

`pom.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>lab</groupId>
    <artifactId>classic-advisory-lab</artifactId>
    <version>1.0.0</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.apache.activemq</groupId>
            <artifactId>activemq-client</artifactId>
            <version>5.18.3</version>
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

`activemq-client` supplies the ActiveMQ client and Classic command/advisory classes along with transitive dependencies. If a real project already declares a JMS API dependency, check the dependency tree to avoid incompatible mixing of `javax.jms` and `jakarta.jms`.

### 5.2. One program, three modes: monitor / consumer / producer

Purpose of the three modes:

- **`monitor`:** subscribes to advisory topics and prints event types and associated IDs.
- **`consumer`:** opens a consumer on queue `orders.created`, stays connected until Enter is pressed, then closes.
- **`producer`:** opens a producer attached to the same queue, holds until Enter, then closes. This mode only creates/closes the producer, **sending no business messages**, to isolate lifecycle advisories.

Create `src/main/java/lab/ClassicAdvisoryLab.java`:

~~~java
package lab;

import java.io.IOException;
import java.time.Instant;
import javax.jms.Connection;
import javax.jms.JMSException;
import javax.jms.Message;
import javax.jms.MessageConsumer;
import javax.jms.MessageListener;
import javax.jms.MessageProducer;
import javax.jms.Queue;
import javax.jms.Session;
import javax.jms.Topic;

import org.apache.activemq.ActiveMQConnectionFactory;
import org.apache.activemq.advisory.AdvisorySupport;
import org.apache.activemq.command.ActiveMQMessage;
import org.apache.activemq.command.ActiveMQQueue;
import org.apache.activemq.command.ConnectionInfo;
import org.apache.activemq.command.ConsumerInfo;
import org.apache.activemq.command.DataStructure;
import org.apache.activemq.command.DestinationInfo;
import org.apache.activemq.command.ProducerInfo;
import org.apache.activemq.command.RemoveInfo;

public final class ClassicAdvisoryLab {

    private static final String DESTINATION = "orders.created";

    private ClassicAdvisoryLab() {}

    public static void main(String[] args) throws Exception {
        String mode = args.length == 0 ? "monitor" : args[0];
        String url = System.getenv().getOrDefault(
                "ACTIVEMQ_URL", "tcp://127.0.0.1:61616");

        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(url);

        // Do not hardcode user/password in source.
        // If the lab broker has no authentication, leave both variables unset.
        String user = System.getenv("ACTIVEMQ_USER");
        String password = System.getenv("ACTIVEMQ_PASSWORD");
        if ((user == null) != (password == null)) {
            throw new IllegalArgumentException(
                    "Both ACTIVEMQ_USER and ACTIVEMQ_PASSWORD must be set");
        }

        Connection connection = user == null
                ? factory.createConnection()
                : factory.createConnection(user, password);

        try {
            Session session =
                    connection.createSession(false, Session.AUTO_ACKNOWLEDGE);

            switch (mode) {
                case "monitor":
                    monitor(session);
                    connection.start();
                    waitForEnter("Listening for advisories. Press Enter to stop.");
                    break;
                case "consumer":
                    runConsumer(session, connection);
                    break;
                case "producer":
                    runProducer(session, connection);
                    break;
                default:
                    throw new IllegalArgumentException(
                            "Mode must be monitor, consumer, or producer");
            }

            session.close();
        } finally {
            // Classic javax.jms.Connection must be closed cleanly.
            connection.close();
        }
    }

    private static void monitor(Session session) throws JMSException {
        ActiveMQQueue queue = new ActiveMQQueue(DESTINATION);

        // Use AdvisorySupport to build exact advisory topic names.
        Topic consumerTopic = AdvisorySupport.getConsumerAdvisoryTopic(queue);
        Topic producerTopic = AdvisorySupport.getProducerAdvisoryTopic(queue);

        // Two broker-level topics, independent of queue orders.created.
        Topic connectionTopic =
                session.createTopic("ActiveMQ.Advisory.Connection");
        Topic queueDestinationTopic =
                session.createTopic("ActiveMQ.Advisory.Queue");

        Topic[] topics = {
                consumerTopic, producerTopic,
                connectionTopic, queueDestinationTopic
        };

        MessageListener listener = ClassicAdvisoryLab::printAdvisory;
        for (Topic topic : topics) {
            MessageConsumer subscription = session.createConsumer(topic);
            subscription.setMessageListener(listener);
            System.out.println("WATCH " + topic.getTopicName());
        }
    }

    private static void printAdvisory(Message message) {
        try {
            String topic = String.valueOf(message.getJMSDestination());

            if (!(message instanceof ActiveMQMessage amqMessage)) {
                System.out.println(Instant.now()
                        + " topic=" + topic
                        + " unexpected JMS type="
                        + message.getClass().getName());
                return;
            }

            DataStructure data = amqMessage.getDataStructure();
            String description;

            if (data instanceof ConsumerInfo info) {
                description = "CONSUMER_ADDED id=" + info.getConsumerId()
                        + " dest=" + info.getDestination();
            } else if (data instanceof ProducerInfo info) {
                description = "PRODUCER_ADDED id=" + info.getProducerId()
                        + " dest=" + info.getDestination();
            } else if (data instanceof ConnectionInfo info) {
                description = "CONNECTION_ADDED id="
                        + info.getConnectionId();
            } else if (data instanceof DestinationInfo info) {
                description = "DESTINATION_CHANGE dest="
                        + info.getDestination()
                        + " op=" + info.getOperationType();
            } else if (data instanceof RemoveInfo info) {
                description = "REMOVED objectId=" + info.getObjectId();
            } else if (data == null) {
                description = "ADVISORY_WITHOUT_COMMAND";
            } else {
                description = "OTHER_COMMAND type="
                        + data.getClass().getSimpleName();
            }

            System.out.println(Instant.now()
                    + " topic=" + topic + " " + description);
        } catch (JMSException ex) {
            System.err.println("Failed to read advisory: " + ex.getMessage());
        }
    }

    private static void runConsumer(Session session, Connection connection)
            throws JMSException, IOException {
        Queue queue = session.createQueue(DESTINATION);
        MessageConsumer consumer = session.createConsumer(queue);

        connection.start();
        waitForEnter("Consumer open on " + DESTINATION
                + ". Press Enter to close.");
        consumer.close();
    }

    private static void runProducer(Session session, Connection connection)
            throws JMSException, IOException {
        Queue queue = session.createQueue(DESTINATION);
        MessageProducer producer = session.createProducer(queue);

        connection.start();
        waitForEnter("Producer open on " + DESTINATION
                + ". Press Enter to close.");
        producer.close();
    }

    private static void waitForEnter(String prompt) throws IOException {
        System.out.println(prompt);
        System.in.read();
    }
}
~~~

**Important points in the code:**

1. `AdvisorySupport.getConsumerAdvisoryTopic(queue)` and `getProducerAdvisoryTopic(queue)` prevent typos in per-queue advisory topic names.
2. Connection advisories and destination advisories are **broker-wide** topics; they can carry events beyond just `orders.created`. In production, restrict scope and avoid logging sensitive details.
3. `ActiveMQMessage.getDataStructure()` lets you classify commands. **`RemoveInfo` must be interpreted in the context of its topic**, because `objectId` can represent a consumer, producer, or connection. Do not read a `RemoveInfo` and assume “a consumer just vanished”.
4. `DestinationInfo.getOperationType()` is an internal command value; to distinguish add vs remove, decode using the API/constants of your exact Classic version. The snippet prints the integer to avoid guessing a version-specific value.
5. The listener executes on the JMS callback thread; for heavy work, push minimal metadata to a monitoring buffer or internal queue instead of blocking the callback loop with slow database or HTTP calls.
6. `AUTO_ACKNOWLEDGE` only acknowledges receiving the advisory at the JMS layer. It provides no audit durability; do not treat it as proof a state change was durably recorded by your monitoring system.
7. The program keeps the connection open until Enter is pressed so you can **observe both add and remove timing**. Running in a non-interactive terminal where stdin closes immediately can cause modes to exit early; run in a terminal with interactive stdin.

### 5.3. Connection configuration when the broker enforces authentication

Example environment variables in **PowerShell**, using the account configured on the lab broker:

~~~powershell
$env:ACTIVEMQ_URL = "tcp://127.0.0.1:61616"
$env:ACTIVEMQ_USER = "monitor-lab"
$env:ACTIVEMQ_PASSWORD = "<lab-password>"
~~~

Values in angle brackets are placeholders. If the broker requires no authentication, leave both `ACTIVEMQ_USER` and `ACTIVEMQ_PASSWORD` unset. Never commit passwords to source code or print credentials to logs. In production, use a secret manager, TLS, and role-scoped credentials; setting session variables in the terminal is just to keep the lab simple.

**Remember:** the same broker can allow `connect` while denying `read` on an advisory topic or denying `admin`/create on business destinations. Permission to read advisories is separate from permission to read messages from `orders.created`.

### 5.4. Compiling and running in sequence

From the directory containing `pom.xml`:

~~~powershell
mvn -q -DskipTests package
~~~

Open **three terminals** in the same project directory. Ensure all terminals share the same environment variables if needed.

**Terminal A:** start `monitor` first and keep it running:

~~~powershell
mvn -q exec:java "-Dexec.mainClass=lab.ClassicAdvisoryLab" "-Dexec.args=monitor"
~~~

Expected: monitor prints four `WATCH ...` lines, for example:

~~~text
WATCH ActiveMQ.Advisory.Consumer.Queue.orders.created
WATCH ActiveMQ.Advisory.Producer.Queue.orders.created
WATCH ActiveMQ.Advisory.Connection
WATCH ActiveMQ.Advisory.Queue
Listening for advisories. Press Enter to stop.
~~~

**Terminal B:** create a consumer on the queue:

~~~powershell
mvn -q exec:java "-Dexec.mainClass=lab.ClassicAdvisoryLab" "-Dexec.args=consumer"
~~~

Expected: Terminal A receives a `CONSUMER_ADDED` event with destination `orders.created`. Depending on timing, A may also receive `CONNECTION_ADDED` and `DESTINATION_CHANGE` if the queue was newly created. Press Enter in Terminal B to close the consumer: A should receive `REMOVED objectId=...` on the consumer advisory, along with connection changes.

**Terminal C:** create a producer on the same queue:

~~~powershell
mvn -q exec:java "-Dexec.mainClass=lab.ClassicAdvisoryLab" "-Dexec.args=producer"
~~~

Expected: Terminal A receives `PRODUCER_ADDED` on the producer topic for `orders.created`. Press Enter in C; observe `REMOVED` related to the producer.

Finally, press Enter in A to close the listener.

### 5.5. Why event order and counts can vary

If the queue already exists, opening a consumer/producer **does not** generate a new `DestinationInfo` add event. When the monitor first subscribes and the broker replays existing-state advisories, events for objects that already existed **before startup** may arrive. Dispatch timing, connection speed, config, and clients also affect observed ordering.

**Do not assert a fixed total event count across all four topics in tests.** Assert meaningful relationships instead: B opens a new consumer → observe `ConsumerInfo` for the right queue/ID; B closes → observe matching `RemoveInfo`, assuming the monitor stayed connected and the broker emits those events. Same for producers.

To verify current state after operations, also cross-check **consumer count/producer count** via JMX or the broker admin UI.

## 6. How to reason accurately from advisory data

### 6.1. Counting consumers without miscounting

A naive implementation often does:

~~~text
on ConsumerInfo: consumerCount += 1
on RemoveInfo:   consumerCount -= 1
~~~

This breaks easily because:
- Subscribing can emit notifications for already-existing consumers.
- Disconnecting the monitor can drop add/remove events.
- Some remove messages represent different object types if subscribing to multiple topics.
- In networks of brokers or failover setups, IDs and events must be qualified by broker identity and connection lifecycle.
- Arrival order across multiple topics is not a global transactional order.

Use an **observed ID set** instead, or better yet, treat advisories strictly as triggers to refresh broker metrics:

~~~text
consumerIdsByQueue["orders.created"] = set()

on ConsumerInfo event from consumer advisory:
    add (brokerIdentity, consumerId) to set
on RemoveInfo event from consumer advisory:
    remove matching (brokerIdentity, objectId)
on reconnect:
    mark local set as stale
    refresh JMX snapshot and reconcile
~~~

Even this set is only an **observed cache**, never an authoritative source of truth after message loss. When an exact point-in-time count is needed, query the corresponding MBean/management API and record the snapshot timestamp.

### 6.2. Handling removals by exact type

If you subscribe to both `ActiveMQ.Advisory.Connection` and `ActiveMQ.Advisory.Consumer.Queue.orders.created`, `RemoveInfo` can arrive on both. Track metadata by topic:

| Receiving topic | `RemoveInfo.objectId` typically refers to | Handling |
|---|---|---|
| Consumer advisory | Consumer ID | Remove consumer ID for that destination |
| Producer advisory | Producer ID | Remove producer ID for that destination |
| Connection advisory | Connection ID | Mark connection gone; check associated entities |
| Destination advisory | May carry `DestinationInfo` with remove op | Check destination name and refresh snapshot |

Never conclude “a worker crashed” from `RemoveInfo` alone; the worker may have been stopped intentionally during a rolling deployment. Distinguishing crashes from rolling updates requires correlating **deployment events, process health, application logs**, and metrics.

### 6.3. Handling unfamiliar messages and version compatibility

Advisories are not guaranteed to be `TextMessage`. Code should:

- Check `instanceof ActiveMQMessage` before decoding.
- Check whether `getDataStructure()` is null or an unexpected command class.
- Log **type, topic, and ID**; avoid dumping entire objects if they may contain identifiers or sensitive metadata.
- Keep parsers resilient to new/unknown event classes; never throw and kill the listener on an unrelated advisory.
- Test against **the exact broker and client versions** in use. Do not treat internal command contracts as a stable cross-version business schema.

## 7. Tracking slow consumers, full queues, and message-level advisories

Structural advisories (connections/consumers/producers/destinations) generally have much lower volume than per-message advisories. When monitoring performance, distinguish:

| Signal type | Question it helps answer | Conditions and limits |
|---|---|---|
| Slow consumer advisory | Did the broker mark a consumer slow by its criteria? | Depends on detection policy/strategy; not every DB slowdown triggers it |
| Full advisory | Did the destination hit resource/flow-control thresholds? | Requires configuration and correlation with resource usage and producer blocking |
| Message delivered | Did the broker dispatch the message to a consumer? | Does not mean the business transaction succeeded |
| Message consumed | Did the broker record the message as consumed? | Does not replace application success metrics |
| Message expired | Did the message exceed TTL according to the broker? | Check TTL, dead-letter/expiry handling, and business requirements |
| Discarded / no consumer | Did the broker discard a message or find no consumer at send time? | Depends on destination type, policy, and trigger conditions |

**Example:** a queue has `consumerCount=1`, yet pending message count climbs steadily, oldest message age rises, and queue-full advisories appear. The sound conclusion is **consumption capacity cannot keep up or is bottlenecked**, not “the consumer is dead”. Inspect queue depth, enqueue/dequeue rates, thread dumps, processing times, and application logs.

### 7.1. Should you enable advisories on every delivered/consumed message?

Enable them only when a specific diagnostic objective requires them, within a controlled scope. For instance, a queue handling 5,000 messages/s with both per-message advisories enabled adds significant extra load to the broker and subscribers. Never assume every business message maps to exactly two advisory events along every path (retries, rollbacks, expirations, and config alter this).

For routine throughput monitoring, prefer **JMX counters**, metrics exporters, sampling, and request correlation in application logs. Advisories are better suited for **detecting topology/state transitions** than serving as a high-volume message-level analytics pipeline.

### 7.2. Redelivery/DLQ issues that advisories do not solve

Redelivery and DLQs belong to message broker operations, yet consumer add/remove advisories **do not** tell you:

- How many times a message was rolled back.
- Whether business processing succeeded.
- Whether redelivery policies moved poison messages to the DLQ on schedule.

Those require monitoring `JMSXDeliveryCount` where provided, DLQ queues, redelivery policies, application retry metrics, transaction states, and correlation-ID logs. Never use advisories as a substitute for business error handling.

## 8. Securing advisories and access control

Advisories can expose **internal queue/topic names, connection IDs, consumer/producer IDs, topology structure, and error signals**. Depending on the event/client, commands can contain metadata that should not be shared widely. Therefore monitoring subscribers must follow **least privilege**.

In Classic, use `authorizationPlugin` and `authorizationEntry` rules to govern `read` permissions on advisory topics. Example entry placed **inside an already-configured `<authorizationEntries>`**:

~~~xml
<!-- Illustrative entry only, not a complete security configuration. -->
<authorizationEntry
    topic="ActiveMQ.Advisory.Consumer.Queue.orders.created"
    read="observers,admins"
    write="admins"
    admin="admins"/>
~~~

Design the complete policy for your system: clients/frameworks may need read access to certain advisories for dynamic discovery/tracking; blocking those accidentally can cause hard-to-diagnose failures. Subscriptions using wildcards also require permissions compatible with wildcards. Broker-generated advisories are not standard application publishes, so verify how the broker checks permissions under your policy setup.

Practical rules:

1. Grant monitoring accounts **read access only to necessary advisories**; never grant full admin rights merely for convenience.
2. Use **TLS** when messages/credentials traverse networks; never expose OpenWire ports to the public Internet.
3. Never log entire `ConnectionInfo` or command objects; extract only needed fields and mask sensitive values.
4. Separate application credentials from monitoring credentials, rotate secrets, and monitor authentication/authorization failures.
5. If forwarding advisories into external systems, enforce retention and access controls there as well; topology metadata requires access governance too.

## 9. Testing and diagnostics

### 9.1. Minimum test plan

| Step | Action | Expected observation |
|---|---|---|
| 1 | Start Classic broker with `advisorySupport=true` | No config/transport errors; broker accepts JMS |
| 2 | Run `monitor` mode | Subscribes to all four topics without permission errors |
| 3 | Run `consumer` mode | Monitor sees `ConsumerInfo` for `orders.created` |
| 4 | Close consumer via Enter | Monitor receives corresponding remove notice if still connected |
| 5 | Run `producer` mode | Monitor sees `ProducerInfo` for the same queue |
| 6 | Close producer | Monitor receives producer remove notice as observed |
| 7 | Stop monitor, change consumers, restart monitor | Recognize the observation gap and reconcile via JMX; do not assume complete history |
| 8 | Check JMX/console current state | Consumer count snapshot matches current active state |

### 9.2. Common errors

| Symptom | Likely cause | How to isolate |
|---|---|---|
| Java cannot connect | Broker not listening on port, wrong hostname, firewall, or TLS mismatch | Check transport connector/port/logs and client URL |
| Connects fine but cannot subscribe to advisories | ACL missing `read` on advisory topic | Check roles and authorization entries |
| Monitor runs yet sees no consumer events | Wrong topic (queue vs topic), wrong destination, broker disabled advisories, or event occurred before subscribing | Log topic names from `AdvisorySupport`, start monitor first, and retry |
| Monitor sees connection events but no consumer events | Connection opened, yet consumer failed to create on queue, lacked permissions, or monitor listens on wrong advisory topic | Check Java logs, queue name, and subscribe permissions |
| `ClassNotFoundException` / `NoClassDefFoundError` | Missing `activemq-client` or mixing `javax.jms` with `jakarta.jms` | Inspect `mvn dependency:tree` and imports |
| `RemoveInfo` does not match the type being counted | Applying identical handling to consumers, producers, and connections | Use source topic and ID class to distinguish |
| Dashboard shows negative consumer count or drifts from JMX | Missed/replayed advisories, reconnects, or non-atomic snapshots | Mark cache stale and reconcile current state |
| Enabling delivery/consumed advisories overloads the broker | Every message emits monitoring events | Disable message-level advisories, enable narrowly if needed, use JMX |
| Change history lost after restart | Advisories are not a durable event log | Use a dedicated audit pipeline when retention is needed |

### 9.3. Three fault tests worth running in the lab

**Test A — Missed event:** while the monitor is stopped, open and close a consumer, then restart the monitor. The monitoring system cannot reliably reconstruct the full sequence that happened offline. Force a current-state refresh from JMX.

**Test B — Abrupt connection termination:** instead of pressing Enter, kill the `consumer` process forcefully. The broker may emit remove only after detecting connection loss (depending on network/transport inactivity timeouts). Do not treat a few seconds' delay as proof no event will arrive.

**Test C — Insufficient permissions:** use an account with `connect` permission but without `read` on the advisory topic. Expect the listener to be rejected even while other JMS operations may continue working. Fix the ACL following least privilege rather than disabling authentication broker-wide.

## 10. Designing production monitoring: advisories complementing JMX and apps

A resilient monitoring architecture separates data sources clearly:

| Source | Best suited for | Should not be responsible for |
|---|---|---|
| **Advisory topics** | Immediate notifications of connection, producer, consumer, destination, and selected operational events | Complete history storage, always-accurate snapshots, or verifying business transactions |
| **JMX / broker metrics** | Queue depth, consumer count, enqueue/dequeue rates, memory/store usage, broker health | Replacing an event timeline when polled only periodically |
| **Application metrics/logs/traces** | Processing latency, retries, DB/HTTP errors, correlation IDs, business success | Inferring internal broker state without broker telemetry |
| **Dedicated audit/event store** | Long-term retention, accountability reconciliation, time-based replay | Replacing real-time health signals if ingestion lags |

### 10.1. Practical alerting rule

Example requirement: **alert when queue `orders.created` has zero consumers continuously for five minutes while pending messages are increasing**.

Implementation approach:

1. A listener receives queue consumer add/remove advisories and requests an early snapshot refresh.
2. Monitoring periodically polls **ConsumerCount**, **QueueSize**, and **EnqueueCount/DequeueCount** from the MBean of the exact broker/destination.
3. Evaluate `ConsumerCount == 0` together with growing backlog over the time window, accounting for missing polls and broker restarts.
4. Trigger the alert only after the condition persists across the full duration and is verified, avoiding false alarms during rolling deployments.
5. To distinguish consumer failures from planned changes, correlate deployment events and application health checks.

Using advisories as a refresh trigger enables fast reaction, while JMX metrics provide authoritative current state for alerting rules.

### 10.2. Questions to answer before enabling broker-wide

- How many **destinations, connections, producers, and consumers** does the broker have? How often do they churn per minute?
- Where does the advisory subscriber run, and how does it maintain connectivity across failover?
- Do you need **exact history** or only current active state? If history is required, persist via a dedicated pipeline.
- Which permissions allow reading advisories without leaking sensitive topology? Are those permissions compatible with existing clients/frameworks?
- What sampling, retention, and alerting thresholds fit, and who owns operations if the subscriber dies?
- When running multiple Classic brokers via network connectors, how is telemetry tagged with **broker identity** to avoid mixing IDs and double counting?

## 11. Self-check exercises

**Scenario 1:** you subscribe to `ActiveMQ.Advisory.Consumer.Queue.orders.created` and receive a `RemoveInfo`. Can you conclude a message was just removed from the queue?

No. `RemoveInfo` in this context refers to **a consumer being removed**, not business data being consumed. To inspect message acks/DLQ moves, check queue metrics and message processing telemetry.

**Scenario 2:** the monitor just started and received `ConsumerInfo`, yet no new worker was deployed. Did the broker necessarily send a duplicate?

No. The broker can emit info for existing consumers to a newly attached subscriber, or a consumer legitimately connected before you started watching. Reconcile state via JMX and check IDs/timestamps rather than judging solely by event count.

**Scenario 3:** why not turn on `advisoryForDelivery=true` across all 10,000 queues as default telemetry?

Because advisory volume scales with message deliveries, adding substantial traffic and CPU overhead, and broker-level delivery does not equate to **business success**. Prefer aggregate metrics first, enabling per-message advisories selectively for targeted investigations.

**Scenario 4:** a worker dies after committing to the DB but before JMS ack. Can advisories tell you and fix the duplicate order?

No. Connection/consumer advisories do not enforce or track DB transaction atomicity. You need **idempotency**, event-ID processing locks, redelivery policies, DLQs, and transaction control. Advisories can report that a worker disconnected, not undo business side effects.

**Scenario 5:** you port this exact listener to Artemis. Why might it fail or miss expected messages?

Because `AdvisorySupport`, `ActiveMQ.Advisory.*` topics, and `ConsumerInfo/RemoveInfo` are **ActiveMQ Classic-specific mechanisms**, not JMS standards. Artemis has its own address/queue/routing model and management/notification system; the monitoring adapter must be redesigned for that broker.

## 12. Summary within the scope of advisories

**Advisory messages** help observe changes inside an ActiveMQ Classic broker through **special JMS topics**: connections, producers, consumers, queues/topics, and selected operational conditions. Listeners must understand **advisory destinations**, **broker command** payload types, add/remove lifecycles, and event generation overhead.

For reliable operations, treat advisories as **change signals** to refresh monitoring, **JMX** as the source for current-state snapshots, and **business logs/metrics** as proof of job success or failure. Restrict advisory read permissions, avoid logging sensitive data, avoid blanket message-level advisories, and always reconcile state after reconnects or failover.

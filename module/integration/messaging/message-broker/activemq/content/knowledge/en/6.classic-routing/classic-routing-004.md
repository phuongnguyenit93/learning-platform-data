# Virtual Topics and independent consumer queues in ActiveMQ Classic

> **Chapter:** Classic Routing  
> **Scope:** An in-depth lesson on **Apache ActiveMQ Classic Virtual Topics**, part of the **INTEGRATION_MESSAGING_MESSAGE_BROKER_ACTIVEMQ** module. Within asynchronous messaging systems using queues, topics, routing, and JMS, this lesson focuses on how **a single publish** produces copies for **multiple independent processing groups**, while **multiple workers within the same group** share processing on one queue. Examples use Java, JMS `javax.jms`, and ActiveMQ Classic 5.19.x; acknowledgment, transactions, redelivery, DLQs, authorization, and operations are tied directly to the Virtual Topic mechanism.

## 1. Problem to solve

Suppose the Order Service publishes an `OrderPlaced` event. Three services all need to receive that event:

- **Billing**: records the billing request.
- **Notification**: sends a notification to the customer.
- **Analytics**: updates order statistics.

Each service needs **its own copy** of the event to retry independently, keep a backlog, and redeploy without affecting the backlogs of other services. Meanwhile, Billing needs to run **two or more workers** to share load. If all services listen on one JMS queue, they compete for the same message: a message going to Billing does not reach Notification. If all subscribe to a JMS topic non-durably, a temporarily offline service can miss events. If using traditional durable topic subscriptions, scaling competing consumers for a single subscriber runs into JMS model and deployment limitations.

**Virtual Topics solve this by combining topic-style fan-out with queue-style consumption:**

- The producer still **publishes to a JMS Topic** named `VirtualTopic.Orders`.
- The Classic broker routes/copies each message to each existing **physical group queue**, such as `Consumer.Billing.VirtualTopic.Orders` and `Consumer.Notification.VirtualTopic.Orders`.
- Each group has its own **dedicated** backlog, acknowledgments, and multiple competing consumers.
- A new group can join by creating a queue following the naming convention, without changing the recipient list in producer code.

This is ActiveMQ Classic's **Virtual Destinations** feature, not a separate standard JMS destination type. Clients use the `Topic` API to send and `Queue` to receive; the broker implements fan-out internally. Official documentation: [ActiveMQ Classic — Virtual Destinations](https://activemq.apache.org/components/classic/documentation/virtual-destinations).

## 2. Diagram: one topic, multiple group queues, multiple workers per group

```mermaid
flowchart LR
    P["Order Service<br/>JMS producer"] -->|"publish OrderPlaced"| T["Topic<br/>VirtualTopic.Orders"]
    T -->|"copy for Billing"| QB[("Consumer.Billing.<br/>VirtualTopic.Orders")]
    T -->|"copy for Notification"| QN[("Consumer.Notification.<br/>VirtualTopic.Orders")]
    T -->|"copy for Analytics"| QA[("Consumer.Analytics.<br/>VirtualTopic.Orders")]
    QB --> B1["Billing worker 1"]
    QB --> B2["Billing worker 2"]
    QN --> N["Notification worker"]
    QA --> A["Analytics worker"]
```

In a scenario with **one event E1** and **three group queues already existing at publish time**:

| Address | Copies of E1 received | How it is received |
|---|---:|---|
| `VirtualTopic.Orders` | Producer publishes one message to topic | Broker applies virtual-topic interception |
| `Consumer.Billing.VirtualTopic.Orders` | 1 copy | Billing worker 1 **or** Billing worker 2 receives it at a time |
| `Consumer.Notification.VirtualTopic.Orders` | 1 copy | Notification processes and acks independently |
| `Consumer.Analytics.VirtualTopic.Orders` | 1 copy | Analytics processes and acks independently |

When Billing finishes processing and acks E1, Billing's queue count decreases accordingly; that **does not remove** E1's copy in the Notification or Analytics queues. If Billing worker 1 crashes before ack, the copy in Billing's queue can be redelivered to Billing worker 1/2 per policy; copies in the other two groups are not redelivered merely because Billing failed.

**Distinguish two levels of replication:**

1. **Across groups:** one message fans out into **one copy per matching group queue**.
2. **Within a group:** multiple workers subscribe to **the same queue name** as *competing consumers*; they **split the work**, rather than each worker receiving every copy.

You cannot expect “every Billing worker to receive E1” by having them all read `Consumer.Billing.VirtualTopic.Orders`. If each worker truly needs to process every event independently, those workers must each have **their own group queue**, which changes the responsibility model and storage cost.

## 3. Default naming convention: exact to the dot

ActiveMQ Classic supports a common virtual-topic naming convention out of the box:

| Role | Default name / pattern | Meaning |
|---|---|---|
| Producer target topic | `VirtualTopic.Orders` | Topic in the `VirtualTopic.>` namespace |
| Billing queue | `Consumer.Billing.VirtualTopic.Orders` | Independent `Billing` group |
| Notification queue | `Consumer.Notification.VirtualTopic.Orders` | Independent `Notification` group |
| Analytics queue | `Consumer.Analytics.VirtualTopic.Orders` | Independent `Analytics` group |
| Queue pattern matched by broker | `Consumer.*.VirtualTopic.>` | `*` matches one segment, `>` matches hierarchical tail |

In ActiveMQ Classic, dots `.` separate destination name segments. With the default convention, `Consumer.Billing.VirtualTopic.Orders` has the segments:

```text
Consumer | Billing | VirtualTopic | Orders
  1          2           3          4
```

**`Billing` is the identifier of a logical group**, not a process/container/worker name. Three Billing instances all listening to `Consumer.Billing.VirtualTopic.Orders` still form **one** group. Conversely:

```text
Consumer.BillingA.VirtualTopic.Orders
Consumer.BillingB.VirtualTopic.Orders
```

are **two independent queues**, each getting its own copy of every matching event, so using these two names just to scale Billing would accidentally duplicate business processing.

Another mistake is a consumer directly creating **Topic `Consumer.Billing.VirtualTopic.Orders`**; the string name is right, but the **JMS destination type is wrong**. A Virtual Topic consumer must consume from **Queue `Consumer.Billing.VirtualTopic.Orders`**. Likewise, the producer must use **Topic `VirtualTopic.Orders`**, not send to a Queue of the same name.

### 3.1. Custom patterns require two-sided alignment

You can customize the topic namespace, queue prefix, or postfix via broker configuration. When changing from `Consumer.*.` to another name, **the producer and all consumers must realign** on the deployed destinations. Default example:

```text
Producer Topic:   VirtualTopic.Orders
Consumer Queue:   Consumer.Billing.VirtualTopic.Orders
```

Do not assume `Billing.VirtualTopic.Orders`, `VirtualTopic.Orders.Billing`, or `VirtualTopic.Orders::Billing` are recognized by the broker as equivalent queues. Only queues matching the configured rule are chosen for copying by the Virtual Topic mechanism.

## 4. Queues must exist before publish if you want to keep history for a group

This is a frequently misunderstood operational condition. The Classic broker looks up **matching queues already present** when receiving a message for fan-out. Creating a group queue **after** a message has been published **does not backfill past copies** into the new queue.

Consider this timeline, assuming broker persistence is enabled, the producer sends `PERSISTENT`, and queues have no acknowledging consumers:

| Time | Action | Billing | Notification | Audit |
|---|---|---|---|---|
| T0 | Create Billing and Notification queues | Queue exists | Queue exists | **Does not exist yet** |
| T1 | Publish E1 | Receives E1 | Receives E1 | None |
| T2 | Notification worker offline, **queue still exists** | Independent | Backlog E1 retained | None |
| T3 | Publish E2 | Receives E2 | **E2 still enters Notification queue** | None |
| T4 | Create Audit queue | Unchanged | Unchanged | New queue, empty |
| T5 | Publish E3 | Receives E3 | Receives E3 | **Receives only E3** |

Two distinct concepts:

- **Group offline while queue remains:** the broker can still write fanned-out messages into the queue and hold the backlog.
- **Group queue never created or deleted:** no destination exists to receive copies during that period; creating the queue later does not automatically replay prior messages.

This behaves like a **starting point of observation from the time the subscription/queue is established**, though the physical mechanism is Classic queues. It is **not a full-log retention and offset-replay mechanism** like some streaming platforms.

### 4.1. Ways to proactively create queues

Three common approaches:

1. **Pre-create in broker configuration**: easy to verify in formal deployments, especially when services must capture events from broker startup.
2. **Create via broker admin tools** (JMX/Web Console) prior to publishing.
3. **Connect a JMS consumer to the queue and close it**, causing the broker to auto-create the queue; then verify the queue actually exists and remains. Calling `Session.createQueue(...)` alone in an application **does not guarantee** the broker creates the physical resource immediately, as in JMS that primarily creates a client-side destination object.

A queue may be subject to inactive-destination cleanup policies if configured by administrators; never assume creating a queue once keeps it forever. For critical consumer groups, **declare queues in deployment configuration and monitor queue deletion or recreation**.

## 5. Classic broker configuration: defaults and when to declare explicitly

### 5.1. Keep the default rule when customization is unnecessary

In standard Classic configurations, Virtual Topics apply to namespace `VirtualTopic.>` and queues `Consumer.*.VirtualTopic.>`. **You do not need to edit `activemq.xml`** just to use `VirtualTopic.Orders` if the broker already runs that default.

If your organization wants to state the rule explicitly or replace the active rule, the following is a **fragment inside `<broker>` of `conf/activemq.xml`**, not a full XML file:

```xml
<destinationInterceptors>
  <virtualDestinationInterceptor>
    <virtualDestinations>
      <virtualTopic
          name="VirtualTopic.>"
          prefix="Consumer.*."
          selectorAware="false" />
    </virtualDestinations>
  </virtualDestinationInterceptor>
</destinationInterceptors>
```

- `name="VirtualTopic.>"`: which topics have virtual topic behavior applied.
- `prefix="Consumer.*."`: prefix for queues receiving copies from the topic.
- `selectorAware="false"`: the broker **does not rely on active consumer selectors** to decide whether to fan out a message into a queue; see section 8.

This configuration is a **routing policy change**; if the file already has `<destinationInterceptors>`, edit the existing block rather than adding duplicate interceptors, which can cause unexpected behavior. After changes, deploy/restart the broker per administrative procedure and test with actual send/receive traffic. Keep an appropriate persistent store configured if messages must survive restarts.

### 5.2. Pre-declaring group queues at broker startup

This snippet is also a fragment **inside `<broker>`**:

```xml
<destinations>
  <queue physicalName="Consumer.Billing.VirtualTopic.Orders" />
  <queue physicalName="Consumer.Notification.VirtualTopic.Orders" />
  <queue physicalName="Consumer.Analytics.VirtualTopic.Orders" />
</destinations>
```

Use on brokers supporting startup destination declarations; if the configuration already has `<destinations>`, merge these queues into the existing element. Declaring a queue does not send messages; it ensures queues are present before publishers start, avoiding a race condition between **event publishers** and **first-time subscribers**.

**You do not need** to pre-declare `VirtualTopic.Orders` and `Consumer.*.VirtualTopic.Orders` in every system, but **groups that must receive from the very first event** should be pre-created reliably. Verify destination presence via JMX/Web Console before allowing producers to publish critical events.

See [Configure Startup Destinations](https://activemq.apache.org/components/classic/documentation/configure-startup-destinations).

### 5.3. Per-group queue policies

If you need separate DLQs per queue instead of pooling into one default DLQ, configure a **destination policy** on group queues. Illustrative fragment:

```xml
<destinationPolicy>
  <policyMap>
    <policyEntries>
      <policyEntry queue="Consumer.>">
        <deadLetterStrategy>
          <individualDeadLetterStrategy
              queuePrefix="DLQ."
              useQueueForQueueMessages="true" />
        </deadLetterStrategy>
      </policyEntry>
    </policyEntries>
  </policyMap>
</destinationPolicy>
```

This fragment must be **merged into the existing `destinationPolicy`** if the broker already defines multiple `policyEntry` rules. `Consumer.>` applies broadly to all queues prefixed with Consumer; in complex systems, check for overlapping policies or specificity conflicts, capacity, and retention. Redelivery to DLQs also depends on **client redelivery policies/poison acknowledgment**, persistence, and broker policies; adding this XML alone does not mean every processing failure automatically lands in a DLQ after N attempts.

## 6. Java/JMS lab: one producer, independent consumer groups

This example uses **ActiveMQ Classic 5.19.12**, Java 17, Maven 3, and `javax.jms`. ActiveMQ Classic 5.19.x still uses the `javax.jms` API in `activemq-client`; **do not change imports to `jakarta.jms`** while using this dependency. Classic 6.x and Artemis have separate dependency/API tracks that must be matched accordingly.

A Classic broker is running, and the client has permission to send to `VirtualTopic.Orders`, create/consume `Consumer.*.VirtualTopic.Orders` queues, and use persistent storage. Example environment variables:

```text
BROKER_URL=tcp://127.0.0.1:61616
BROKER_USER=<username configured on broker>
BROKER_PASSWORD=<password configured on broker>
```

Do not commit credentials to Git. If the broker has authentication disabled, the program below has a branch creating a connection without username/password; production still needs authentication/authorization and TLS.

### 6.1. Maven dependency

Create a standalone Maven lab project and add `pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
              https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>demo.messaging</groupId>
  <artifactId>classic-virtual-topic-lab</artifactId>
  <version>1.0-SNAPSHOT</version>

  <properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
  </properties>

  <dependencies>
    <dependency>
      <groupId>org.apache.activemq</groupId>
      <artifactId>activemq-client</artifactId>
      <version>5.19.12</version>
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
        <groupId>org.codehaus.mojo</groupId>
        <artifactId>exec-maven-plugin</artifactId>
        <version>3.5.1</version>
      </plugin>
    </plugins>
  </build>
</project>
```

### 6.2. A reusable producer/consumer program for experiments

Create `src/main/java/demo/VirtualTopicLab.java`:

```java
package demo;

import javax.jms.Connection;
import javax.jms.DeliveryMode;
import javax.jms.JMSException;
import javax.jms.Message;
import javax.jms.MessageConsumer;
import javax.jms.MessageProducer;
import javax.jms.Queue;
import javax.jms.QueueBrowser;
import javax.jms.Session;
import javax.jms.TextMessage;
import javax.jms.Topic;

import org.apache.activemq.ActiveMQConnectionFactory;

import java.util.Enumeration;
import java.util.Set;

public final class VirtualTopicLab {
    private static final String TOPIC = "VirtualTopic.Orders";
    private static final Set<String> GROUPS =
            Set.of("Billing", "Notification", "Analytics", "Audit");

    public static void main(String[] args) throws Exception {
        if (args.length == 0) {
            usage();
            return;
        }

        String brokerUrl = System.getenv().getOrDefault(
                "BROKER_URL", "tcp://127.0.0.1:61616");
        String user = System.getenv("BROKER_USER");
        String password = System.getenv("BROKER_PASSWORD");

        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(brokerUrl);
        Connection connection =
                user != null && !user.isBlank()
                        ? factory.createConnection(user, password)
                        : factory.createConnection();

        try {
            connection.start();
            switch (args[0]) {
                case "prepare" -> {
                    if (args.length != 1) {
                        usage();
                        return;
                    }
                    prepareQueues(connection);
                }
                case "publish" -> {
                    if (args.length != 3) {
                        usage();
                        return;
                    }
                    publish(connection, args[1],
                            Integer.parseInt(args[2]));
                }
                case "browse" -> {
                    if (args.length != 2) {
                        usage();
                        return;
                    }
                    browse(connection, args[1]);
                }
                case "consume" -> {
                    if (args.length != 4) {
                        usage();
                        return;
                    }
                    consume(connection, args[1], args[2],
                            Integer.parseInt(args[3]), false);
                }
                case "rollback-one" -> {
                    if (args.length != 2) {
                        usage();
                        return;
                    }
                    consume(connection, args[1], "rollback-probe",
                            1, true);
                }
                default -> usage();
            }
        } finally {
            connection.close();
        }
    }

    // Ensure queues are created by the broker before producer publishes.
    private static void prepareQueues(Connection connection)
            throws JMSException {
        Session session =
                connection.createSession(false, Session.AUTO_ACKNOWLEDGE);
        try {
            for (String group :
                    new String[]{"Billing", "Notification", "Analytics"}) {
                MessageConsumer consumer =
                        session.createConsumer(groupQueue(session, group));
                consumer.close();
                System.out.println("PREPARED group=" + group);
            }
        } finally {
            session.close();
        }
    }

    private static void publish(Connection connection,
                                String batch, int count)
            throws JMSException {
        if (count < 1 || count > 1000) {
            throw new IllegalArgumentException("count must be 1..1000");
        }
        Session session =
                connection.createSession(true, Session.SESSION_TRANSACTED);
        try {
            Topic topic = session.createTopic(TOPIC);
            MessageProducer producer = session.createProducer(topic);
            try {
                producer.setDeliveryMode(DeliveryMode.PERSISTENT);
                producer.setTimeToLive(0L);
                for (int index = 1; index <= count; index++) {
                    String orderId = batch + "-" + index;
                    TextMessage message =
                            session.createTextMessage(
                                    "OrderPlaced:" + orderId);
                    message.setStringProperty("eventType", "OrderPlaced");
                    message.setStringProperty("orderId", orderId);
                    message.setStringProperty(
                            "region", index % 2 == 0 ? "VN" : "SG");
                    // Use a stable key if multiple events for the same aggregate
                    // must be processed by group.
                    message.setStringProperty("JMSXGroupID", orderId);
                    producer.send(message);
                    System.out.println("SEND " + orderId
                            + " JMSMessageID=" + message.getJMSMessageID());
                }
                session.commit(); // Finalize the send transaction.
                System.out.println("PUBLISH COMMITTED");
            } finally {
                producer.close();
            }
        } catch (JMSException | RuntimeException failure) {
            session.rollback();
            throw failure;
        } finally {
            session.close();
        }
    }

    private static void browse(Connection connection, String group)
            throws JMSException {
        Session session =
                connection.createSession(false, Session.AUTO_ACKNOWLEDGE);
        try {
            Queue queue = groupQueue(session, group);
            QueueBrowser browser = session.createBrowser(queue);
            try {
                Enumeration<?> cursor = browser.getEnumeration();
                int count = 0;
                while (cursor.hasMoreElements()) {
                    Message message = (Message) cursor.nextElement();
                    System.out.println("BROWSE " + group
                            + " id=" + message.getStringProperty("orderId")
                            + " JMSMessageID=" + message.getJMSMessageID());
                    count++;
                }
                System.out.println("BROWSE TOTAL " + group
                        + "=" + count);
            } finally {
                browser.close();
            }
        } finally {
            session.close();
        }
    }

    private static void consume(Connection connection, String group,
                                String worker, int max, boolean rollback)
            throws JMSException {
        if (max < 1 || max > 1000) {
            throw new IllegalArgumentException("max must be 1..1000");
        }

        Session session =
                connection.createSession(true, Session.SESSION_TRANSACTED);
        try {
            MessageConsumer consumer =
                    session.createConsumer(groupQueue(session, group));
            try {
                for (int i = 0; i < max; i++) {
                    Message incoming = consumer.receive(5000L);
                    if (incoming == null) {
                        System.out.println("NO_MORE_MESSAGE " + group);
                        break;
                    }

                    System.out.println("RECEIVE group=" + group
                            + " worker=" + worker
                            + " orderId="
                            + incoming.getStringProperty("orderId")
                            + " redelivered=" + incoming.getJMSRedelivered());

                    if (rollback) {
                        session.rollback();
                        System.out.println("ROLLBACK: not acknowledged");
                        break;
                    }

                    // Lab only logs. Production must write to DB
                    // and enforce idempotency before commit.
                    session.commit();
                    System.out.println("ACK group=" + group
                            + " worker=" + worker);
                }
            } finally {
                consumer.close();
            }
        } catch (JMSException | RuntimeException failure) {
            session.rollback();
            throw failure;
        } finally {
            session.close();
        }
    }

    private static Queue groupQueue(Session session, String group)
            throws JMSException {
        if (!GROUPS.contains(group)) {
            throw new IllegalArgumentException("Unknown group: " + group);
        }
        return session.createQueue(
                "Consumer." + group + "." + TOPIC);
    }

    private static void usage() {
        System.out.println("Commands:");
        System.out.println("  prepare");
        System.out.println("  publish <batchId> <count>");
        System.out.println("  browse Billing|Notification|Analytics|Audit");
        System.out.println(
                "  consume Billing|Notification|Analytics|Audit <worker> <max>");
        System.out.println(
                "  rollback-one Billing|Notification|Analytics|Audit");
    }
}
```

**Important points in the code:**

- `Session.createTopic("VirtualTopic.Orders")` is **for the producer**; `Session.createQueue("Consumer.Billing.VirtualTopic.Orders")` is **for the consumer**. They have different JMS types even though both refer to one logical event stream.
- `prepare` creates and closes consumers to pre-create the group queues. **Audit's queue is not created** in this step so we can test a late-joining group.
- `publish` sets `PERSISTENT` delivery mode and calls `session.commit()`: prioritizing verification of backlog retention while a group is offline. Still, the broker must have a persistent store enabled, and TTL, expiry, or quotas can affect outcomes.
- `browse` uses `QueueBrowser`, without consuming/acking messages. This is a safe way to compare state before and after each experiment.
- `consume` uses a transacted JMS session per run and commits **after each message**. Real business logic requires idempotency/outbox if writing to SQL and emitting further events, because a JMS local transaction is not automatically atomic with an external database.
- `rollback-one` lets you observe redelivery. The message may be redelivered after a delay per the redelivery policy and may move to a DLQ after repeated failures.

The sample app restricts group names to an allowlist to prevent typos in queue names from accidentally creating new logical subscriptions. The `worker` name is for logging only; **changing `worker` does not change the group queue**.

### 6.3. First run: verifying fan-out

From the Maven lab directory, set `BROKER_URL`, `BROKER_USER`, and `BROKER_PASSWORD` for your test broker. On Bash or PowerShell, Maven parameters can be wrapped in single quotes as follows:

```bash
mvn -q compile exec:java '-Dexec.mainClass=demo.VirtualTopicLab' '-Dexec.args=prepare'

mvn -q compile exec:java '-Dexec.mainClass=demo.VirtualTopicLab' '-Dexec.args=publish batchA 5'

mvn -q compile exec:java '-Dexec.mainClass=demo.VirtualTopicLab' '-Dexec.args=browse Billing'
mvn -q compile exec:java '-Dexec.mainClass=demo.VirtualTopicLab' '-Dexec.args=browse Notification'
mvn -q compile exec:java '-Dexec.mainClass=demo.VirtualTopicLab' '-Dexec.args=browse Analytics'
```

Expected with **an initially empty broker/queues, no background consumers, and no expiry**:

```text
BROWSE TOTAL Billing=5
BROWSE TOTAL Notification=5
BROWSE TOTAL Analytics=5
```

These are 5 events published by the producer, **not 15 distinct events**; the broker created one copy per group queue. Each group has the same `orderId` and event semantics, but the message copies live in different queues.

**If queues already have a backlog from earlier experiments**, totals will not be 5. Use a separate `batchId` or a fresh lab environment instead of deleting queues holding data worth keeping.

### 6.4. Groups are independent in acknowledgment

Have Billing consume all 5 events:

```bash
mvn -q compile exec:java '-Dexec.mainClass=demo.VirtualTopicLab' '-Dexec.args=consume Billing billing-1 5'

mvn -q compile exec:java '-Dexec.mainClass=demo.VirtualTopicLab' '-Dexec.args=browse Billing'
mvn -q compile exec:java '-Dexec.mainClass=demo.VirtualTopicLab' '-Dexec.args=browse Notification'
```

Expected: `Billing=0`, while `Notification=5` if not yet consumed. Billing committing **does not ack on behalf of** Notification.

Next, consume Notification and verify Analytics remains independent:

```bash
mvn -q compile exec:java '-Dexec.mainClass=demo.VirtualTopicLab' '-Dexec.args=consume Notification notif-1 5'

mvn -q compile exec:java '-Dexec.mainClass=demo.VirtualTopicLab' '-Dexec.args=browse Analytics'
```

This accurately captures the business boundary: Billing finishing processing does not mean Analytics has updated reports.

### 6.5. Two Billing workers competing on one queue

Publish a new batch, then **open two terminals** and run simultaneously:

Terminal 1:

```bash
mvn -q compile exec:java '-Dexec.mainClass=demo.VirtualTopicLab' '-Dexec.args=consume Billing billing-worker-A 20'
```

Terminal 2:

```bash
mvn -q compile exec:java '-Dexec.mainClass=demo.VirtualTopicLab' '-Dexec.args=consume Billing billing-worker-B 20'
```

In another terminal beforehand:

```bash
mvn -q compile exec:java '-Dexec.mainClass=demo.VirtualTopicLab' '-Dexec.args=publish batchB 20'
```

To give both workers a chance to compete while publishing occurs, you can start them before the publisher sends messages. **Logically guaranteed result:** the total number of messages committed across the two Billing workers is **20** if no errors/redeliveries occur and the queue started empty; **there is no guarantee** the two workers split 10/10. Dispatch, prefetch, and each worker's speed determine actual distribution.

Avoid an easy-to-make mistake:

```text
Consumer.BillingWorkerA.VirtualTopic.Orders
Consumer.BillingWorkerB.VirtualTopic.Orders
```

Using those two queues instead of the shared queue `Consumer.Billing.VirtualTopic.Orders` causes the broker to send **20 messages to each queue**: 40 total copies across two distinct groups. That is no longer competing consumers within one Billing group.

### 6.6. Late-joining group and no historical replay

Before creating the `Audit` queue, publish:

```bash
mvn -q compile exec:java '-Dexec.mainClass=demo.VirtualTopicLab' '-Dexec.args=publish beforeAudit 2'
```

At this point the Audit group **has not been prepared**. Unless created by some other action, it does not receive those two messages.

Now browse the Audit queue for the first time (browsing may cause the broker to create the resource if allowed) and then publish a new batch:

```bash
mvn -q compile exec:java '-Dexec.mainClass=demo.VirtualTopicLab' '-Dexec.args=browse Audit'

mvn -q compile exec:java '-Dexec.mainClass=demo.VirtualTopicLab' '-Dexec.args=publish afterAudit 3'

mvn -q compile exec:java '-Dexec.mainClass=demo.VirtualTopicLab' '-Dexec.args=browse Audit'
```

**Caution:** relying solely on `browse Audit` to *guarantee* queue creation is not sufficient in every configuration. To make the experiment deterministic, **verify the Audit queue exists on the broker** (console/JMX), or open and close an actual consumer on the Audit queue before `publish afterAudit`. Once the queue exists, Audit is expected to have only `afterAudit-1..3`, not `beforeAudit-1..2`.

In systems where Audit must capture from the very first event, declaring startup queues is far more reliable than waiting for the Audit process to connect for the first time.

## 7. Redelivery, ordering, and “exactly once” limits

The Virtual Topic mechanism does not change queue message processing rules:

1. A group receives one copy in its own queue.
2. A consumer starts processing; until acked, the message remains subject to redelivery.
3. The consumer commits/acks, and the broker removes the processed copy from **that group's queue**.
4. If the consumer rolls back or disconnects before commit, the message may be redelivered, even to **another worker in the same group**.
5. If it exceeds the redelivery policy, the message may move to the DLQ; independent processing on other queues continues unaffected.

### 7.1. Testing rollback of a Billing copy

```bash
mvn -q compile exec:java '-Dexec.mainClass=demo.VirtualTopicLab' '-Dexec.args=publish retryProbe 1'

mvn -q compile exec:java '-Dexec.mainClass=demo.VirtualTopicLab' '-Dexec.args=rollback-one Billing'

mvn -q compile exec:java '-Dexec.mainClass=demo.VirtualTopicLab' '-Dexec.args=consume Billing billing-recover 1'
```

If the Billing queue has an older backlog, the rollback command can act on the oldest **available** message, not necessarily `retryProbe-1`. Check `orderId` in the logs to confirm which message you are testing. Depending on broker/client policy, a rolled-back message may wait through a redelivery delay before becoming available again.

### 7.2. Deduplication must live in consumer business logic

A message in Billing's queue can be redelivered after a crash even when external actions already ran before the JMS commit. For example, when Billing calls an invoice-issuing API:

```text
Billing receives OrderPlaced(order-101)
    ├─ Create invoice in DB / call external API: succeeded
    └─ Crash before session.commit()
          ↓
Broker redelivers copy in Billing queue
          ↓
Without deduplication → risk of creating the invoice twice
```

Therefore you need a business key (such as `eventId + consumerGroup` or `orderId + operationType`), unique constraints/outbox/inbox, and a retry/idempotency strategy. Virtual Topics give **each group a logical processing stream**, but do not guarantee **end-to-end side effects execute once**.

### 7.3. Message Groups and ordering

Two Billing workers on the same queue can finish messages in a different order than publish order. If events for the same aggregate must be processed sequentially, consider `JMSXGroupID`:

```java
message.setStringProperty("JMSXGroupID", orderId);
```

In Classic, messages sharing the same group ID are assigned by the broker to one consumer under normal operating conditions, improving per-aggregate ordering within the queue while distributing different aggregates across workers. This model still requires evaluating failover, redelivery, prefetch, and consumer death; it **does not guarantee** completion ordering across independent group queues.

The example code sets `JMSXGroupID=orderId`; if a batch creates 20 different orders, the group IDs differ so messages can still spread across workers. If the system emits `OrderCreated`, `OrderPaid`, and `OrderShipped` for the same `orderId`, using that stable ID demonstrates the grouping benefit.

## 8. Selectors on queues: three very different behaviors

Suppose each event carries a JMS property `region`:

```java
message.setStringProperty("region", "VN");
```

A consumer on the Billing queue wants only VN messages:

```java
Queue billingQueue =
    session.createQueue("Consumer.Billing.VirtualTopic.Orders");

MessageConsumer vnConsumer =
    session.createConsumer(billingQueue, "region = 'VN'");
```

### 8.1. Default `selectorAware=false`

The broker still fans out matching messages **by queue name**, ignoring active consumer selectors. The Billing queue may hold both `region='VN'` and `region='SG'`; `vnConsumer` receives only VN. `SG` messages **remain waiting in the Billing queue** until an eligible consumer arrives, they expire, a policy cleans them up, or they are otherwise handled properly.

Example: 100 events, 50 VN + 50 SG, and Billing has only a `region='VN'` consumer:

| Processing stage | VN | SG |
|---|---:|---:|
| Broker fans out to Billing queue | 50 | 50 |
| Selector consumer processes | Can receive 50 | Receives none |
| Remaining on queue | Depends on ack | Up to 50 can accumulate |

This is a **backlog trap**: the application reports it processed every message it saw, yet queue depth keeps growing from non-matching messages. Fixes include adding matching consumers, routing per region by destination design, or enforcing broker-side selection with full awareness of offline consumers.

### 8.2. Enabling `selectorAware=true`

When defining the Virtual Topic:

```xml
<virtualTopic name="VirtualTopic.>"
              prefix="Consumer.*."
              selectorAware="true" />
```

the broker can fan out only messages matching selectors of **currently active consumers** on the queue. This prevents backlogs of messages nobody in the group wants **while consumers are connected**.

**Major trade-off:** if a consumer using a selector disconnects, its selector may no longer be used by the broker during fan-out decisions. Matching events published while the consumer is offline may **not be copied** to the queue; the group can miss those messages even though the queue exists. Therefore, for consumer groups that **must receive events while offline**, do not enable `selectorAware=true` without designing/configuring persistent selector caching.

### 8.3. Selector cache plugin is a conditional option

ActiveMQ Classic provides `virtualSelectorCacheBrokerPlugin` to remember selectors associated with destinations when consumers go offline and optionally persist the selector cache. Example fragment **inside `<broker>`**:

```xml
<plugins>
  <virtualSelectorCacheBrokerPlugin
      persistFile="/var/lib/activemq/selector-cache.data" />
</plugins>
```

The path is an example only: it must be writable and on storage preserved across restarts if the cache should survive. Note that ActiveMQ documentation warns the cache file uses **Java serialization** and requires appropriate `jdk.serialFilter` restrictions; do not ship to production by blindly copying the snippet above. The cache plugin preserves known selectors; it is **not** magic historical replay from before the queue existed.

**Pragmatic recommendation:** if a processing group must receive every `OrderPlaced` even while offline, keep `selectorAware=false`, use an unfiltered queue per group or design explicitly region-partitioned topics/group queues, and define clear ownership per region. Use selector-aware only when strict filtering is required and message loss due to absent active selectors is acceptable or controlled.

See [VirtualSelectorCacheBrokerPlugin](https://activemq.apache.org/components/classic/documentation/virtual-destinations) and [JMS Selectors](https://activemq.apache.org/components/classic/documentation/selectors).

## 9. Differences from durable topic subscribers and composite destinations

| Criterion | Traditional JMS durable topic subscriber | Virtual Topic + queue | Composite virtual destination |
|---|---|---|---|
| Producer sends to | Topic | Topic `VirtualTopic.*` | One configured logical destination |
| Independent consumption state | Per subscription identity | Per **physical queue** of the group | Per declared target destination |
| Scaling workers within a group | Depends on version/API and subscription limits | Multiple competing consumers on **the same queue** | Depends on target destination |
| Backlog management | Per durable subscription | Browse/inspect **physical queue** | Per target queue/topic |
| New group joining | Create durable subscription | Create queue matching naming convention | Usually requires updating broker mapping |
| Risks | Client ID/subscription identity, concurrency limits | Missing events before queue existed, “orphan” queues, storage fan-out cost | Static mapping, complex destination management |

**How Virtual Topics differ from Composite Destinations on dynamism:** in the Virtual Topic model, once a new queue matching the naming convention exists, the broker can include it in fan-out without modifying a static mapping. Composite Destinations typically list target destinations explicitly in broker configuration; they fit controlled copying to a fixed set of destinations. See [Virtual Topic vs Composite Destination](https://activemq.apache.org/components/classic/documentation/what-is-the-difference-between-a-virtual-topic-and-a-composite-destination).

**Virtual Topics are also not “Kafka topic + consumer group” in the sense of a shared append-only log storing all events where each group rewinds an offset.** Classic copies messages into queues at routing time. If a group queue did not exist yet, there is no default mechanism to rebuild that group's history from a topic log.

### 9.1. Is it safe for a client to subscribe directly to the Topic at the same time?

A client can subscribe directly to `VirtualTopic.Orders` like a normal JMS topic while the broker also fans out to `Consumer.*.VirtualTopic.Orders`. In that setup, the direct topic subscription and the group queues are **separate** delivery paths; an application listening both directly to the topic and to a group queue can receive the same logical event twice. Standardize each service onto **one** logical path unless two independent pipelines are intentionally designed.

## 10. Multiple Classic brokers: watch out for duplicate fan-out

In a network of brokers, ActiveMQ Classic can bridge topics and queues. With Virtual Topics, **never bridge both a `VirtualTopic` and its `Consumer` queues uncontrolled**, because messages forwarded across the topic to another broker can be **fanned out a second time** into queues there, while the queue copies are also bridged—creating duplicate messages.

Two common strategies:

1. **Bridge the consumer queues**, without bridging the corresponding `VirtualTopic` in a way that re-triggers fan-out.
2. **Bridge the `VirtualTopic`**, excluding `Consumer.*.VirtualTopic.>` queues from the relevant network connector.

Example network connector fragment to exclude queues when **deliberately choosing to bridge the `VirtualTopic`**:

```xml
<networkConnectors>
  <networkConnector uri="static:(tcp://other-broker:61616)">
    <excludedDestinations>
      <queue physicalName="Consumer.*.VirtualTopic.>" />
    </excludedDestinations>
  </networkConnector>
</networkConnectors>
```

This is **not a complete network configuration**, nor does it guarantee the network forwards every event without configuring demand conditions, included destinations, and appropriate virtual destination advisories. Multi-broker topologies must be empirically tested for message counts before/after bridging, duplicate handling, reconnects, and network splits; never drop this snippet blindly into an existing network.

See [Avoiding Duplicate Message in a Network of Brokers](https://activemq.apache.org/components/classic/documentation/virtual-destinations) and [Networks of Brokers](https://activemq.apache.org/components/classic/documentation/networks-of-brokers).

## 11. Observing and operating independent queues

Virtual Topics increase the **number of physical queues**, making per-group backlog management especially important. Observe these queues in Web Console/JMX:

```text
Consumer.Billing.VirtualTopic.Orders
Consumer.Notification.VirtualTopic.Orders
Consumer.Analytics.VirtualTopic.Orders
```

Monitor at least:

| Metric / signal | How to interpret |
|---|---|
| `QueueSize` / pending messages per group | Which group is accumulating a backlog |
| `ConsumerCount` | Which group is offline or has an unexpected worker count |
| `EnqueueCount` | Total message copies the broker routed into the group queue |
| `DequeueCount` | Total messages that left the queue in broker terms; cross-check business outcomes |
| `InFlightCount` / dispatched | Messages delivered to consumers but not yet acknowledged |
| DLQ / expired messages | Poison messages, TTL, or retry failures |
| Oldest message age / enqueue-to-ack latency | Which group is lagging beyond SLO |
| JVM, disk, KahaDB store usage | Copy storage cost scales with group count and backlog |

**Example:** Billing queue depth = 0, Notification = 48,000, Analytics = 300,000. You cannot declare “OrderPlaced processing is complete” just because Billing is fast. Events have fanned out, but each group consumes at its own pace; Analytics may need additional workers or independent bottleneck investigation.

### 11.1. Capacity and backpressure

Copying each event into N group queues can significantly increase total store usage as N grows. Payload sizes, indexes, KahaDB journals, and broker policies determine real cost; do not estimate precisely via naive multiplication. If one group queue lags and fills the store, **the entire broker** can experience backpressure even while other groups are healthy.

Advanced Virtual Topic attributes such as `concurrentSend`, `transactedSend`, `dropOnResourceLimit`, and `local` must be evaluated against throughput, latency, fan-out atomicity, and quota policies. In particular, enabling `dropOnResourceLimit=true` can cause the broker to **skip delivering a message copy to a destination when hitting a resource limit**; that is a decision to accept message loss for that group, not a harmless optimization.

### 11.2. Security per topic and per queue

Because the producer publishes to a topic while consumers read differently named queues, ACLs must cover both roles:

- Order Service needs **write/send** permission on `VirtualTopic.Orders`, and does not need read permission on Billing's queue.
- Billing Service needs **read/consume** permission on `Consumer.Billing.VirtualTopic.Orders`, and must not read Notification's queue.
- Notification has read access only to Notification's queue; Analytics only to Analytics's queue.
- Auto-creation permissions, broker management permissions, and DLQ access must be explicitly controlled. If the broker requires admin rights to auto-create destinations, pre-create queues rather than granting broad creation rights to every app.
- Use authenticated connections, TLS on untrusted networks, and restricted management console/JMX access. Never write secrets or sensitive payloads into uncontrolled logs/DLQs.

**Do not grant `Consumer.>` permissions to all applications** just to “get the lab running fast”: that allows one service to consume another group's queue and remove messages after acking.

### 11.3. Per-group redelivery and DLQs

Suppose Billing fails on a specific event while Notification has already acked. Billing's failure must be resolved **within Billing's queue and its corresponding DLQ**, avoiding republishing the event to the topic and forcing Notification to reprocess unnecessarily.

Investigation points:

1. Did the Billing consumer roll back or lose its connection before ack? Check `JMSRedelivered`, delivery count, and logs.
2. Is it a transient error or a non-recoverable business error? Transient errors use retry/backoff; deterministic errors must be classified and handled separately.
3. Which DLQ did the message land in? Default policy may use `ActiveMQ.DLQ`; individual policies may create dedicated names.
4. Are `eventId`/`orderId` present so replay is safe without causing duplicate side effects?
5. When replaying, put the message back into **the target group queue needing recovery** under a controlled procedure rather than republishing to the Virtual Topic unless healthy groups also need a second copy.

### 11.4. Cleaning up abandoned group queues

An obsolete group's queue can persist indefinitely and keep receiving every new event even when the service is no longer running. Sign: `ConsumerCount=0` for a long time while `EnqueueCount`/`QueueSize` grow. Before deleting, confirm:

- Has the group been officially decommissioned or is it merely under maintenance?
- Should the backlog be drained or archived for audit?
- Are producers still publishing and is the broker still fanning out into that queue?
- Do ACLs/monitoring need updating to prevent old clients from reconnecting and recreating the queue?

Deleting a queue removes unconsumed messages in that queue; it is not an action to perform casually on business data.

## 12. Quick diagnosis of common failures

| Symptom | Common cause | What to verify |
|---|---|---|
| Producer publishes successfully but Billing has no messages | Billing queue did not exist at publish time; wrong destination type; rule mismatch | Broker destinations, producer JMS `Topic` vs consumer `Queue`, interceptor config |
| Billing and Notification steal each other's messages | Both are reading **the same queue** | Actual physical queue name in each consumer |
| Two Billing workers both process the same event | Two distinct group queues; redelivery; missing idempotency | Logs of queue name, `eventId`, `JMSRedelivered`, ack/rollback |
| Notification worker goes offline and backlog is later missing | Queue deleted/never created; non-persistent, expiry, policy, or non-persistent store | Queue lifecycle, delivery mode, KahaDB, TTL, startup logs |
| Queue depth grows while consumers are running | Selector filters out messages, insufficient workers, or blocked consumers | Inspect message properties, selector, pending/inflight, DLQ |
| Enabling `selectorAware=true` drops events while offline | Offline consumer's selector absent from fan-out decision | Broker interceptor, selector cache, consumer connection timeline |
| Enabling multi-broker bridge causes duplicates | Both VirtualTopic and copied queues are bridged | Network connector include/exclude and fan-out paths |
| New group queue does not see older events | Queue created after publish timestamp | Queue creation history vs publish timestamp |
| Each group acks yet total store usage stays high | Another group still has backlog, DLQ/paging/KahaDB space not yet reclaimed | Per-group queue metrics, store usage |
| Java throws `ClassNotFoundException`/`NoClassDefFoundError` | Mixing `javax.jms`/`jakarta.jms` or wrong dependency/classpath | Classic version, `activemq-client` artifact, imports |

### Checklist to trace where an event E went

1. Identify the **published topic**: confirm `VirtualTopic.Orders` and that the producer used a `Topic`, not a queue of the same name.
2. Confirm the **group queue existed** before the broker received E; check exact queue name.
3. Compare `EnqueueCount`/`QueueSize` and selectors to determine whether E was copied into the queue or filtered out.
4. Inspect `ConsumerCount`, `InFlightCount`, ack/rollback, retries, and DLQ for **that specific group**.
5. In a network of brokers, trace broker hops to spot duplicate forwarding or missing demand.
6. Cross-check `eventId`/`orderId` against business outcomes; never infer “exactly once” from current queue depth alone.

## 13. Advanced exercises with verification criteria

### Exercise A — Fan-out and load sharing

Create the three group queues Billing, Notification, and Analytics before publishing. Send 30 `OrderPlaced` events. Run three Billing workers and one worker for each of the other groups. Record `EnqueueCount`/`DequeueCount` per queue.

**Expected:** each group queue receives 30 logical messages; across the three Billing workers, total successful commits **do not exceed 30** assuming no producer retries/duplicates and an initially empty queue; counts per individual Billing worker may differ. Notification and Analytics process 30 messages independently.

### Exercise B — Handling an offline group

Stop all Notification workers while keeping the Notification queue intact. Publish 10 events and let Billing consume them. Check `Consumer.Notification.VirtualTopic.Orders` still holds a backlog of 10, then start a Notification worker to receive them. **Explain** why Billing does not have to reprocess them.

### Exercise C — Late-joining group

Do not create the Audit queue, and publish 5 events. Then **create a real Audit queue on the broker** and publish 3 more events. Browse the Audit queue.

**Expected:** Audit sees only the 3 events published after queue creation. Propose a bootstrap mechanism so Audit captures from the very first publish in production.

### Exercise D — Selectors and hidden backlogs

Set `region='VN'` on 5 events and `region='SG'` on 5 events. Billing has one consumer with selector `region = 'VN'` and `selectorAware=false`. Explain why messages still remain in the Billing queue after the worker reads all matching ones; explain the trade-off of enabling `selectorAware=true`.

### Exercise E — Redelivery and DLQ in only one group

Force Billing to roll back an event repeatedly per retry config while Notification commits successfully. Inspect Billing's DLQ and propose a safe replay procedure **targeting only Billing's queue** with an idempotency key. Do not republish to the VirtualTopic unless all groups should receive an extra event.

## 14. Four principles to remember

1. **One producer publishes to a topic; one physical queue per logical group.** Typical names are `VirtualTopic.Orders` → `Consumer.<Group>.VirtualTopic.Orders`.
2. **Multiple workers in the same group must share the same queue.** Changing the `<Group>` token creates a separate copy, not higher concurrency on the same backlog.
3. **A group queue must exist when messages are published.** Offline workers can recover from the backlog if the queue persists and messages are stored durably; late-created queues do not automatically replay history.
4. **ACK, retries, selectors, ACLs, and monitoring are per group queue.** Fan-out solves routing; idempotency, retention, DLQs, storage, and network topology still need explicit design.

## 15. References

- [ActiveMQ Classic — Virtual Destinations (Virtual Topic, naming, selectorAware, network bridge)](https://activemq.apache.org/components/classic/documentation/virtual-destinations).
- [ActiveMQ Classic — What is the difference between a Virtual Topic and a Composite Destination?](https://activemq.apache.org/components/classic/documentation/what-is-the-difference-between-a-virtual-topic-and-a-composite-destination).
- [ActiveMQ Classic — Configure Startup Destinations](https://activemq.apache.org/components/classic/documentation/configure-startup-destinations).
- [ActiveMQ Classic — JMS Selectors](https://activemq.apache.org/components/classic/documentation/selectors).
- [ActiveMQ Classic — Networks of Brokers](https://activemq.apache.org/components/classic/documentation/networks-of-brokers).
- [ActiveMQ Classic — JMS 2 and Jakarta namespace compatibility](https://activemq.apache.org/components/classic/documentation/jms2).
- [ActiveMQ Classic — Version 5.19.12 release](https://activemq.apache.org/components/classic/download/classic-05-19-12).

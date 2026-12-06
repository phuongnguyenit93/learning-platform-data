# Selectors, Expression Syntax, and Impact on Message Distribution

## 1. At Which Step of the Consumer Does a Selector Take Effect?

A **JMS message selector** is a filter condition provided when creating a **MessageConsumer/JMSConsumer**. The provider uses the expression to select messages with matching **JMS headers** or **message properties**; standard selectors do not parse JSON, XML, or Java objects inside the body. With ActiveMQ Classic and Artemis, the difference between **filtering delivery to a consumer** and **filtering when the broker routes messages into a queue** determines whether unmatched messages remain waiting.

For example, the **orders.in** queue contains six messages:

| Message | region | amount (JMS numeric property) | eventType |
| --- | --- | ---: | --- |
| M1 | VN | 800 | OrderPaid |
| M2 | VN | 100 | OrderPaid |
| M3 | SG | 700 | OrderPaid |
| M4 | SG | 400 | OrderCancelled |
| M5 | TH | 600 | OrderPaid |
| M6 | VN | *missing property* | OrderPaid |

Selector:

~~~sql
region = 'VN' AND amount >= 500
~~~

matches only **M1**. M2 does not meet the threshold; M3/M4/M5 are from different regions; M6 lacks `amount`, so the `amount` condition evaluates to **UNKNOWN**. When a queue consumer does not receive M2–M6, those messages **are not automatically ACKed, deleted, or sent to a DLQ**. They can remain waiting for a matching consumer.

~~~mermaid
flowchart TB
    Q[("Queue orders.in<br/>M1 M2 M3 M4 M5 M6")]
    Q --> A["Consumer A selector<br/>region='VN' AND amount>=500"]
    Q --> B["Consumer B selector<br/>region='SG'"]
    A --> M1["Receives M1"]
    B --> M34["Receives M3, M4"]
    Q --> R[("M2 M5 M6 remain waiting")]
    R --> C["Another matching consumer<br/>receives the remainder"]
~~~

This article belongs to the **Consumer** chapter of module **INTEGRATION_MESSAGING_MESSAGE_BROKER_ACTIVEMQ**. Its scope covers writing valid expressions, how JMS evaluates TRUE/FALSE/UNKNOWN, and effects on queues/topics, along with concrete Java/JMS experiments.

## 2. Declaring Selectors with the Right API and Timing

With **Jakarta Messaging/JMSContext**:

~~~java
Queue queue = context.createQueue("orders.in");
JMSConsumer consumer = context.createConsumer(
        queue,
        "eventType = 'OrderPaid' AND region = 'VN' AND amount >= 500");
~~~

With the **javax.jms** API of Classic 5.x or equivalent Connection/Session APIs:

~~~java
Session session = connection.createSession(
        true, Session.SESSION_TRANSACTED);
Queue queue = session.createQueue("orders.in");
MessageConsumer consumer = session.createConsumer(
        queue,
        "eventType = 'OrderPaid' AND region = 'VN' AND amount >= 500");
~~~

**The selector is chosen when the consumer is created**; subsequent **receive()** calls use that condition. JMS provides no portable way to directly modify the selector of an open consumer. To change it, close the current consumer and create a new one, accounting for in-flight messages and incomplete transactions/ACKs.

Some providers can evaluate selectors at the broker to reduce data sent to the client. However, this optimization **does not alter JMS semantics**: messages on a **queue** that do not match the selector are not considered processed.

### You Must Set JMS Properties, Not Just JSON

Suppose the producer sends:

~~~java
TextMessage message = context.createTextMessage(
        "{\"eventType\":\"OrderPaid\",\"region\":\"VN\",\"amount\":800}");
~~~

Standard selectors **do not access fields inside a TextMessage**. The producer must attach independent properties:

~~~java
message.setStringProperty("eventType", "OrderPaid");
message.setStringProperty("region", "VN");
message.setIntProperty("amount", 800);
message.setBooleanProperty("urgent", true);
~~~

These properties must form a **contract between producer and consumer**, including names, types, units, and rules for missing values. Do not assume the broker automatically copies JSON fields into properties.

## 3. SQL-92 Subset Syntax of JMS Selectors

The selector language is inspired by **SQL-92 conditional expressions**, not full database query SQL. Do not use **SELECT**, **JOIN**, subqueries, stored procedures, JSON paths, or arbitrary SQL functions.

| Condition group | Example | Meaning |
| --- | --- | --- |
| Equality, inequality | **region = 'VN'**; **status <> 'CANCELLED'** | Value comparison |
| Numeric comparison | **amount > 500**, **amount <= 1000** | Numeric comparison |
| AND/OR/NOT | **urgent = TRUE AND region = 'VN'** | Three-valued Boolean logic |
| IN | **region IN ('VN', 'SG')** | Membership in a literal list |
| BETWEEN | **amount BETWEEN 100 AND 1000** | Inclusive range |
| LIKE | **orderCode LIKE 'ORD-%'** | String pattern |
| IS NULL | **amount IS NULL** | Missing/undefined |
| IS NOT NULL | **amount IS NOT NULL** | Has value |

Negated forms such as **NOT IN**, **NOT BETWEEN**, and **NOT LIKE** can also be used. Use parentheses when combining multiple operators to prevent misinterpretation.

**Strings must be enclosed in single quotes**, such as **'VN'**, while **TRUE/FALSE** are boolean literals and **500** is a numeric literal. If a string contains a single quote, escape it by doubling:

~~~sql
customerName = 'O''Brien'
~~~

Do not use **!=**, **ILIKE**, **REGEXP**, **JSON_VALUE**, **CAST**, or **COALESCE** as if they were portable JMS selector syntax. A provider may have proprietary extensions, so document the version scope and verify compatibility when using them.

### LIKE and Special Characters

- **%** matches zero or more characters.
- **_** matches exactly one character.
- **ESCAPE** declares an escape character to match literal wildcards.

~~~sql
orderCode LIKE 'ORD-%'
orderCode LIKE 'A_'
orderCode LIKE 'INV!_%' ESCAPE '!'
~~~

The last expression matches codes starting with **INV_** with a literal underscore, such as **INV_1001**. Without ESCAPE, **_** acts as a wildcard. String values are typically case-sensitive; normalize `eventType`, `region`, and code names at the producer.

### Property Names and Values

Use valid, stable identifiers such as **eventType**, **region**, **amount**, and **tenantId**. Avoid names with hyphens, spaces, dots, or collisions with selector keywords. Do not name application properties in system namespaces like **JMSX...**.

Comparison operators and LIKE operate on property values, **not directly on payload content**. A long selector chaining many expressions can be hard to test; when business conditions are complex, the producer should compute an explicit classification property, such as **riskBand='HIGH'**.

## 4. TRUE, FALSE, UNKNOWN: Why Do Messages Missing a Property Not Match?

JMS selectors use three-valued logic: **TRUE**, **FALSE**, and **UNKNOWN**. A message **only matches when the entire expression evaluates to TRUE**. A non-existent property generally evaluates to UNKNOWN in ordinary comparisons.

M6 has **region='VN'**, but lacks **amount**:

~~~sql
region = 'VN' AND amount >= 500
~~~

The first condition evaluates to TRUE; the second evaluates to UNKNOWN; **TRUE AND UNKNOWN = UNKNOWN**, so M6 is not selected by the consumer.

| A | B | A AND B | A OR B |
| --- | --- | --- | --- |
| TRUE | UNKNOWN | UNKNOWN | TRUE |
| FALSE | UNKNOWN | FALSE | UNKNOWN |
| UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN |
| TRUE | FALSE | FALSE | TRUE |

**NOT UNKNOWN remains UNKNOWN**. Therefore:

~~~sql
NOT (region = 'VN')
~~~

does not select messages missing **region**. To include messages without `region`, express it explicitly:

~~~sql
region <> 'VN' OR region IS NULL
~~~

**Do not compare NULL using = NULL or <> NULL**; neither comparison evaluates to TRUE for missing values. Use:

~~~sql
amount IS NULL
amount IS NOT NULL
amount IS NOT NULL AND amount >= 500
~~~

### Precedence of AND/OR and Parentheses

Logical precedence order: **NOT > AND > OR**. The following two expressions have different meanings:

~~~sql
region = 'VN' OR region = 'SG' AND amount >= 500
~~~

~~~sql
(region = 'VN' OR region = 'SG') AND amount >= 500
~~~

The first allows **all VN messages** even with small amounts. The second only allows VN/SG messages with sufficiently large amounts. For selectors combining tenant, eventType, SLA, or priority, **always use parentheses** to make intent clear.

## 5. JMS Property Types and Filterable Headers

If the producer calls:

~~~java
message.setIntProperty("amount", 800);
~~~

then **amount >= 500** has numeric comparison semantics. If instead the producer calls:

~~~java
message.setStringProperty("amount", "800");
~~~

then the property has type **String**. Do not rely on implicit conversion between String `"800"` and numeric `800` in expressions: depending on the provider, the comparison may fail to match. The property contract should lock down data types, units, and null rules.

Common property types are **boolean, byte, short, int, long, float, double, String**. Avoid float/double for monetary values requiring precision; use the smallest integer unit and type `long` where range permits.

A JMS selector can reference certain **JMS header fields**, for example:

~~~sql
JMSPriority >= 7
JMSDeliveryMode = 'PERSISTENT'
JMSRedelivered = TRUE
JMSType = 'OrderPaid'
JMSCorrelationID = 'workflow-821'
~~~

In selectors, **JMSDeliveryMode** uses the string names **'PERSISTENT'** or **'NON_PERSISTENT'**; in Java, **getJMSDeliveryMode()** returns an int matching the `DeliveryMode` constants. **JMSPriority** is numeric, and **JMSRedelivered** is boolean.

Fields such as **JMSMessageID**, **JMSTimestamp**, and **JMSExpiration** are also JMS metadata; using them must account for when the provider assigns them and their actual semantics. **JMSXDeliveryCount** is a JMSX property that providers may supply to observe redeliveries; do not use selector **JMSXDeliveryCount >= 3** to replace the broker's retry/DLQ mechanism because its value and evaluation timing can vary during delivery.

## 6. Queues: Consumer Filtering Does Not Duplicate Messages

With a queue, each message is delivered to **one eligible consumer at a time**, even when multiple consumers read the same queue. If two selectors **both match** a message, the broker picks one consumer per its dispatch policy; two independent copies are not created.

For example, queue **orders.in** has three consumers:

| Consumer | Selector | Eligible |
| --- | --- | --- |
| A | **region = 'VN' AND amount >= 500** | M1 |
| B | **region = 'SG'** | M3, M4 |
| C | No selector | M1–M6 |

If C runs concurrently with A and B, C **can take M1/M3/M4 first**. A more specific selector carries no priority over a catch-all selector. To verify remaining messages in a queue, let A/B finish and close, **then** open C.

When a queue only has consumers accepting **region='VN'** while incoming messages are all **region='TH'**, messages can accumulate in a backlog. The broker does not automatically ACK, discard, or move them to DLQ simply because they **do not match a selector**. Monitor queue depth and oldest-message age; if streams are stably separated, consider multiple queues with appropriate routing rather than placing an overly narrow selector on a shared queue.

**Selectors do not guarantee global FIFO.** Prefetch, multiple consumers, priority, rollbacks, redeliveries, and business latency cause completion order to differ from send order. If sequential processing per `orderId` is required, use grouping/ordering mechanisms or appropriate business version checks.

## 7. Topics: Selectors Belong to Subscriptions, Not Shared Messages

On JMS Topic **orders.events**, independent subscriptions can use different selectors:

- Billing VN: **eventType = 'OrderPaid' AND region = 'VN'**.
- Audit: no selector.
- Fraud: **amount >= 10000**.

An `OrderPaid` VN message with `amount=12000` can be distributed to **all three subscriptions**. An `OrderPaid` SG message with `amount=12000` can go to Audit and Fraud, not Billing VN. Each subscription maintains its own receive/ACK state.

~~~mermaid
flowchart LR
    P["Producer"] --> T(("Topic orders.events"))
    T --> B["Billing VN<br/>eventType='OrderPaid' AND region='VN'"]
    T --> A["Audit<br/>no selector"]
    T --> F["Fraud<br/>amount>=10000"]
~~~

Creating a non-durable subscription with Jakarta Messaging:

~~~java
Topic topic = context.createTopic("orders.events");
JMSConsumer billing = context.createConsumer(
        topic,
        "eventType = 'OrderPaid' AND region = 'VN'");
~~~

With a **non-durable subscription**, messages published while the subscription is inactive are not retained for catch-up after reconnect. With a **durable subscription**, the broker can retain matching messages from the time the subscription existed, subject to TTL, storage, and policies.

If you change the selector of a **durable subscription**, the subscription definition may be altered or recreated, affecting existing backlog per JMS/provider rules. Test thoroughly and prepare a migration plan before changing it in production. With a **shared subscription**, multiple consumers share messages **belonging to the same subscription**, rather than each consumer receiving an independent copy.

## 8. Artemis: Queue Filter at Routing vs. Consumer Selector at Dispatch

Artemis allows declaring a **queue filter** in `broker.xml`. It determines whether a message **is enqueued into the queue in the first place**, unlike a consumer selector which only determines eligibility at delivery time.

~~~xml
<!-- Fragment inside the addresses section of an existing broker.xml. -->
<address name="orders.events">
    <multicast>
        <queue name="billing.vn" durable="true">
            <filter string="eventType = 'OrderPaid' AND region = 'VN'"/>
        </queue>
        <queue name="audit.all" durable="true"/>
    </multicast>
</address>
~~~

If a producer publishes **OrderPaid region=SG**, queue **billing.vn** receives no delivery at all; queue **audit.all** still receives it. A consumer later using a broader selector **cannot retroactively fetch messages that never entered billing.vn**.

If a consumer reads **billing.vn** and adds selector **amount >= 500**, messages must satisfy **both the queue filter at routing and the consumer selector at delivery**.

With the Artemis JMS client, you can select a specific queue using **FQQN**:

~~~java
Queue billingQueue =
        context.createQueue("orders.events::billing.vn");
JMSConsumer consumer =
        context.createConsumer(billingQueue, "amount >= 500");
~~~

**FQQN = address::queue**. When using JMS Topics or non-JMS protocols, verify the routing type (`MULTICAST`/`ANYCAST`) and bindings; avoid inadvertently creating another queue via auto-create.

### XML Escaping for Filters

If an XML attribute contains **<** or **&**, write them as entities:

~~~xml
<filter string="amount &lt; 500 AND region = 'VN'"/>
~~~

The actual filter content after parsing is **amount < 500 AND region = 'VN'**. Queue filters and JMS selectors share similar expression syntax for common comparisons, but Artemis-specific extensions are not guaranteed compatible with ActiveMQ Classic.

## 9. Jakarta JMS Lab: Two Selectors and Remaining Waiting Messages

This experiment sends six messages to **one ANYCAST queue**. Consumer A with **region='VN' AND amount>=500** receives M1, and B with **region='SG'** receives M3/M4. After A and B close, consumer C with a selector restricted only to **runId** receives **M2/M5/M6**. This verifies that failing to match a selector does not mean messages are deleted.

### 9.1. Prerequisites

Requires JDK 17+, Maven, an ActiveMQ Artemis broker, and credentials with **send/consume** permissions. Set **BROKER_URL** to match the host port; for example, **tcp://127.0.0.1:61617** if Artemis runs alongside Classic in Docker Compose.

The demo creates a dedicated queue with a random name; if the broker disables auto-creating ANYCAST queues, pre-create a test queue and update `queueName`. Use a Maven project with the **artemis-jakarta-client** dependency matching your broker. Example POM:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>lab.messaging</groupId>
    <artifactId>artemis-selector-lab</artifactId>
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

### 9.2. Complete Code

Create **src/main/java/SelectorQueueLab.java**:

~~~java
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSConsumer;
import jakarta.jms.JMSContext;
import jakarta.jms.JMSProducer;
import jakarta.jms.Message;
import jakarta.jms.Queue;
import jakarta.jms.TextMessage;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

import java.util.HashSet;
import java.util.Objects;
import java.util.Set;
import java.util.UUID;

public final class SelectorQueueLab {
    public static void main(String[] args) throws Exception {
        String url = System.getenv().getOrDefault(
                "BROKER_URL", "tcp://127.0.0.1:61616");
        String user = Objects.requireNonNull(
                System.getenv("BROKER_USER"), "Missing BROKER_USER");
        String password = Objects.requireNonNull(
                System.getenv("BROKER_PASSWORD"), "Missing BROKER_PASSWORD");

        String runId = UUID.randomUUID().toString();
        String queueName = "lab.selectors." + runId.replace("-", "");
        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(url);

        try (JMSContext sender = factory.createContext(
                    user, password, JMSContext.SESSION_TRANSACTED);
             JMSContext vn = factory.createContext(
                    user, password, JMSContext.SESSION_TRANSACTED);
             JMSContext sg = factory.createContext(
                    user, password, JMSContext.SESSION_TRANSACTED);
             JMSContext rest = factory.createContext(
                    user, password, JMSContext.SESSION_TRANSACTED)) {

            Queue queue = sender.createQueue(queueName);
            JMSProducer producer = sender.createProducer()
                    .setDeliveryMode(DeliveryMode.PERSISTENT);

            send(sender, producer, queue, runId, "M1", "VN", 800);
            send(sender, producer, queue, runId, "M2", "VN", 100);
            send(sender, producer, queue, runId, "M3", "SG", 700);
            send(sender, producer, queue, runId, "M4", "SG", 400);
            send(sender, producer, queue, runId, "M5", "TH", 600);
            send(sender, producer, queue, runId, "M6", "VN", null);
            sender.commit();

            String scope = "runId = '" + runId + "'";
            JMSConsumer vnConsumer = vn.createConsumer(
                    queue, scope + " AND region = 'VN' AND amount >= 500");
            JMSConsumer sgConsumer = sg.createConsumer(
                    queue, scope + " AND region = 'SG'");

            expect(vn, vnConsumer, Set.of("M1"), "VN-large");
            expect(sg, sgConsumer, Set.of("M3", "M4"), "SG-all");

            vnConsumer.close();
            sgConsumer.close();

            // Catch-all created after the two specialized consumers close.
            JMSConsumer remaining = rest.createConsumer(queue, scope);
            expect(rest, remaining, Set.of("M2", "M5", "M6"), "remaining");
            remaining.close();

            System.out.println("PASS: 3 matched, 3 remained in queue");
        }
    }

    private static void send(
            JMSContext sender, JMSProducer producer,
            Queue queue, String runId, String id,
            String region, Integer amount) throws Exception {
        TextMessage msg = sender.createTextMessage("payload-" + id);
        msg.setStringProperty("runId", runId);
        msg.setStringProperty("eventId", id);
        msg.setStringProperty("region", region);
        if (amount != null) {
            msg.setIntProperty("amount", amount);
        }
        producer.send(queue, msg);
        System.out.printf("SEND %s region=%s amount=%s%n",
                id, region, amount);
    }

    private static void expect(
            JMSContext tx, JMSConsumer consumer,
            Set<String> expectedIds, String name) throws Exception {
        Set<String> actual = new HashSet<>();

        for (int i = 0; i < expectedIds.size(); i++) {
            Message msg = consumer.receive(10000L);
            if (msg == null) {
                tx.rollback();
                throw new IllegalStateException(name + " receive timed out");
            }
            String id = msg.getStringProperty("eventId");
            if (!expectedIds.contains(id) || !actual.add(id)) {
                tx.rollback();
                throw new IllegalStateException(
                        name + " unexpected or repeated message: " + id);
            }
            tx.commit();
            System.out.println(name + " RECEIVED " + id);
        }

        Message extra = consumer.receive(500L);
        if (extra != null) {
            tx.rollback();
            throw new IllegalStateException(name + " got extra message");
        }
    }
}
~~~

In the demo, **M6 lacks the `amount` property**, which evaluates to UNKNOWN in the comparison expression. Different contexts have separate JMS transactions; VN's commit does not ACK messages waiting for SG or the catch-all consumer.

### 9.3. Running and Expected Output

In PowerShell inside the Maven demo directory:

~~~powershell
$env:BROKER_URL = "tcp://127.0.0.1:61617"
$env:BROKER_USER = "artemis_app"
$env:BROKER_PASSWORD = "<your-artemis-password>"

mvn -q compile exec:java "-Dexec.mainClass=SelectorQueueLab"
~~~

Replace the password placeholder with real credentials, and adjust the URL if Artemis is published on another port. Docker Compose **.env** files do not automatically become environment variables for Maven commands on the host.

Typical output:

~~~text
SEND M1 region=VN amount=800
SEND M2 region=VN amount=100
SEND M3 region=SG amount=700
SEND M4 region=SG amount=400
SEND M5 region=TH amount=600
SEND M6 region=VN amount=null
VN-large RECEIVED M1
SG-all RECEIVED M3
SG-all RECEIVED M4
remaining RECEIVED M2
remaining RECEIVED M5
remaining RECEIVED M6
PASS: 3 matched, 3 remained in queue
~~~

The program compares **sets of eventIds** without asserting strict order; receive order for M3/M4 and the remaining messages can depend on the broker. The **catch-all consumer** is opened only after the first two consumers finish to avoid competing with them.

This is a lab on **selectors and JMS transactions**, with no database side effects. In real production applications, durable business commits and idempotency must happen before JMS commit. Because the test queue has a random name, clean up/delete unused lab queues; do not accidentally delete production destinations.

## 10. Classic javax.jms: Same Selector Rules

With **ActiveMQ Classic 5.x**, use **org.apache.activemq:activemq-client** and the **javax.jms** package. Code snippet inside a method where **user/password** are provided:

~~~java
import javax.jms.Connection;
import javax.jms.Message;
import javax.jms.MessageConsumer;
import javax.jms.Queue;
import javax.jms.Session;
import org.apache.activemq.ActiveMQConnectionFactory;

ActiveMQConnectionFactory factory =
        new ActiveMQConnectionFactory("tcp://127.0.0.1:61616");
Connection connection = factory.createConnection(user, password);
try {
    Session session = connection.createSession(
            true, Session.SESSION_TRANSACTED);
    try {
        Queue queue = session.createQueue("orders.in");
        MessageConsumer consumer = session.createConsumer(
                queue,
                "region = 'VN' AND amount >= 500");
        try {
            connection.start();
            Message message = consumer.receive(5000L);
            if (message != null) {
                System.out.println(
                        message.getStringProperty("eventId"));
                // Process data successfully before confirming JMS.
                session.commit();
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
~~~

JMS selectors retain standard language semantics across Classic and Artemis; broker-side optimization, prefetch, expiry, or redelivery policies may differ by product and version. Never mix Classic **javax.jms** imports with Artemis client **jakarta.jms** imports in the same source/demo.

## 11. ACK, Rollback, and Retries Are Not Decided by Selectors

| Event | Consequence |
| --- | --- |
| Message does not match selector | May remain waiting in queue, unacknowledged by consumer |
| Consumer receives matching message and commits JMS | Message is acknowledged on that queue/subscription |
| Consumer rolls back received message | Broker may redeliver per policy |
| Message exceeds TTL while waiting | Broker may expire it; selector does not prevent expiration |
| Broken message retried multiple times | DLQ is governed by redelivery/dead-letter policy, not selectors |
| Producer sends two JMS messages with duplicate eventId | Both may match the selector; idempotency is required |

Do not use selector **JMSRedelivered = FALSE** to prevent duplicate processing: an unfinished message redelivered by the broker might never be picked up by any consumer, creating a backlog. Let the broker manage retries/DLQ and use a stable **eventId** to deduplicate during business writes.

Consumers must not rely solely on **amount/tenantId** in message properties to authorize side effects. Headers and properties are input data; business handlers still need to validate payloads and business state.

## 12. Performance, Backlog, and Security

Consumer selectors fit when messages in a shared queue are handled by different workers based on conditions, provided consumers cover all data needing processing. When a queue accumulates many unmatched messages, **queue depth/oldest-message age can climb** even while consumers are online.

Metrics to check:

| Signal | Why it is useful |
| --- | --- |
| Pending/queue depth | Detects unmatched or unprocessed messages |
| In-flight/delivering | Distinguishes dispatched messages from waiting ones |
| Consumer count/selector | Reconciles online groups and active conditions |
| Oldest-message age | Identifies groups left unhandled for too long |
| Expiry/DLQ count | Separates errors/timeouts from non-matches |
| Property distribution | Detects wrong names, wrong types, missing region, or eventType |
| Per-consumer processing rate | Detects imbalances from selectors or business latency |

A long expression combining many conditions, especially LIKE with leading wildcards, can be costly to evaluate. When group counts are stable and backlogs need isolation, **multiple queues / routing filters** are more appropriate. If each group needs an independent delivery copy, use **topic/multicast** with separate subscription queues.

**Selectors are not an authorization mechanism.** If an account is allowed to consume the entire queue while the UI only opens a **tenantId='A'** consumer, that account can still create an unfiltered consumer unless restricted by the broker. Use **authentication, authorization, destination permissions, and separate queues/topics** for tenant isolation; use selectors only to filter within already-authorized scope.

## 13. Diagnosing Why a Selector Receives No Messages

| Symptom | Likely cause | How to verify |
| --- | --- | --- |
| Messages in queue but receive times out | Property mismatch, missing/wrong type, or bad selector | Browse headers/properties and evaluate each condition |
| **amount >= 500** ignores String **"800"** | Type mismatch | Use numeric setter in producer |
| **region <> 'VN'** ignores messages missing region | UNKNOWN, not TRUE | Use **OR region IS NULL** if intentional |
| Consumer A/B receives "wrong group" messages | Overlapping selectors or a catch-all consumer | Inspect condition sets and online consumers |
| New topic consumer misses past events | Subscription created after publish | Check durable/non-durable and lifecycle |
| Broader consumer selector still misses messages | Queue filter never enqueued the message | Distinguish routing time vs. delivery time |
| Queue grows while consumers stay active | No consumer matches the backlog group | Inspect metadata distribution and selectors |
| Redelivered messages never received | Selector excluded **JMSRedelivered = TRUE** | Inspect retries, delivery count, and selector |
| `broker.xml` fails to parse filter | Unescaped **<** or **&** | Switch to **&lt;**, **&amp;** in XML |

Investigation flow: confirm **broker/destination** → obtain exact selector → inspect **JMS properties and types** for an `eventId` → evaluate TRUE/FALSE/UNKNOWN → check competing consumers → distinguish pending/in-flight/ACK/expiry/DLQ → check topic subscriptions or Artemis queue filters.

Do not assume a consumer selector is active just because you see the condition in source code; the broker/client may be running an older configuration, the consumer may have been created with a different selector, or it may be reading a different queue.

## 14. Reinforcement Exercises and Acceptance Criteria

**Exercise A — NULL and types.** Send numeric `amount` **500**, numeric **499**, missing `amount`, and String `amount` **"800"**. Predict the outcome for **amount >= 500** and compare. Add **amount IS NULL** to select the missing case.

**Exercise B — Parentheses.** Send VN amount 100, SG amount 100, and SG amount 800. Compare results of:

~~~sql
region = 'VN' OR region = 'SG' AND amount >= 500
~~~

with:

~~~sql
(region = 'VN' OR region = 'SG') AND amount >= 500
~~~

Use two separate test queues so the two consumers do not compete for the same messages.

**Exercise C — LIKE and ESCAPE.** Send codes **INV_01**, **INV001**, **INV_A**, **INV-01**. Create selector **orderCode LIKE 'INV!_%' ESCAPE '!'**. Explain why only codes with a literal underscore immediately after `INV` match.

**Exercise D — Queue filter.** On Artemis, create two MULTICAST queues: one with filter **region='VN'**, one without a filter. Publish VN and SG messages. Prove that creating a consumer with a broader selector later cannot retrieve messages rejected by the queue filter at routing time.

**Exercise E — Overlapping selectors.** On one queue, open A with selector **amount>=500** and B with selector **region='VN'**. Publish VN amount 800. Verify the message is delivered to one consumer per dispatch, without creating two copies. Use two subscription queues if both groups must receive independently.

| Acceptance criterion | What must be demonstrated |
| --- | --- |
| Valid syntax | Operators, quoting, IN/BETWEEN/LIKE, and parentheses |
| Three-valued logic | UNKNOWN does not match; check NULL with IS NULL |
| Correct data types | String and numeric properties are not assumed equivalent |
| Queue understanding | Unmatched messages can remain waiting for other consumers |
| Topic understanding | Selectors belong to each subscription, without affecting independent subscribers |
| Artemis understanding | Queue filters apply at routing; consumer selectors at delivery |
| Operational awareness | Observe backlog, in-flight, expiry/DLQ, and consumer types |
| Proper security | Selectors do not replace authorization |

**JMS selectors allow consumers to pick messages via metadata**, using a SQL-92 subset and three-valued logic. For reliable ActiveMQ Classic/Artemis systems, you must distinguish **consumer filtering**, **queue filtering during routing**, and **post-processing ACK/retry decisions**, while ensuring unselected messages still have a valid processing path.

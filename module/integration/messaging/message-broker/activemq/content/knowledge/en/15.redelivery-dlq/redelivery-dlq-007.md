# Artemis Dead-Letter Address, Expiry Address, and Corresponding Queues

> **Chapter:** Redelivery and DLQ  
> **Scope:** Apache ActiveMQ **Artemis**; `broker.xml` configuration, the address–queue model, redelivery, TTL/expiry, and observation via Java/Jakarta Messaging. Do not use the XML tags below to configure ActiveMQ **Classic**, as Classic uses different dead-letter strategies and destination models.

In Artemis, when a message cannot be processed by consumers after multiple attempts, the broker can **route the message to a dead-letter address**. When a message exceeds its time-to-live (**TTL/expiration**) before being processed, the broker can **route it to an expiry address**. Neither of those addresses **is a queue**: to retain messages so administrators or another consumer can read them, the target address must have a **queue binding** to receive them.

A classic incident: an operator sees `<dead-letter-address>DLA</dead-letter-address>` and assumes a `DLA` queue already exists. In reality, `DLA` is an **address** name; if that address has no receiving queue or resource-creation policy, you cannot expect messages to show up in a queue for inspection. The same applies to expiry.

## 1. Objectives and Boundaries

After this lesson, you will:

1. Clearly distinguish **source address**, **source queue**, **dead-letter address**, **expiry address**, and their **corresponding queue bindings**.
2. Understand the condition moving a message to the DLQ due to **exceeding delivery attempts** versus moving to an expiry queue due to **expiration**.
3. Configure an Artemis lab using `<address-settings>` and `<addresses>` without confusing addresses and queues.
4. Know when to declare static queues versus when to consider **auto-creating dead-letter/expiry resources**.
5. Use Java/Jakarta JMS to produce poison messages and TTL messages, test rollback, and browse both target queues using **fully qualified queue names (FQQN)**.
6. Identify metadata, metrics, permissions, and safe remediation/replay workflows.

Queue/topic fundamentals, acknowledgment, and persistence are mentioned only where they determine **where a message goes**; this lesson does not repeat foundational JMS theory.

## 2. Visualizing a Message's Path

Suppose an application sends orders to address `orders.work`, which has a same-named queue:

```mermaid
flowchart TD
    P["Producer"] --> A["Address: orders.work<br/>ANYCAST routing"]
    A --> Q["Source queue: orders.work"]
    Q --> C["Consumer processes"]
    C -->|"Success: commit/ack"| DONE["Done; remove reference from source queue"]
    C -->|"Failure: rollback"| R{"Retries remaining?<br/>message unexpired?"}
    R -->|"Attempts left and unexpired"| Q
    R -->|"Exceeds max-delivery-attempts"| DA["Dead-letter address: DLA"]
    Q -->|"Message expires"| EA["Expiry address: Expiry"]
    DA --> DQ["Queue binding: DLQ"]
    EA --> EQ["Queue binding: ExpiryQueue"]
    DQ --> OPS["Triage / fix error / controlled replay"]
    EQ --> RET["Retention / TTL analysis / cleanup"]
```

**The flows in the diagram represent two distinct causes:**

- **Dead-letter (DLQ):** A message may still be valid in time, yet **failed processing after the maximum delivery attempts**. Artemis routes it to `dead-letter-address` per matching `address-setting`; the DLQ receiving queue holds it for out-of-band handling.
- **Expiry:** The message **expired** while sitting in the queue/broker. Artemis routes it to `expiry-address` per policy; the expiry receiving queue retains expired messages for inspection or special handling.

If a message both rolls back repeatedly and carries a short TTL, **which path triggers first** depends on timing, delays, and message state. Do not assume every failed message goes to the DLQ or every old message goes to the expiry queue.

### 2.1. Five Different Names That May Participate Together

| Component | Lab example | Role |
|---|---|---|
| **Original/source address** | `orders.work` | Producer sends messages here; address distributes per routing type. |
| **Original/source queue** | `orders.work` | Consumer receives from here; stores unfinished message state. |
| **Dead-letter address** | `DLA` | Target where the broker **re-routes** messages exceeding delivery limits. |
| **Dead-letter queue** | `DLQ` (bound to `DLA`) | Queue actually holding dead-lettered messages. |
| **Expiry address / expiry queue** | `Expiry` / `ExpiryQueue` | Address receiving expired messages / queue storing expired messages. |

The names `DLA`, `DLQ`, `Expiry`, and `ExpiryQueue` are **configuration choices**, not fixed JMS protocol constants. Some distributions use different defaults or support auto-creating resources. Always inspect the **instance's runtime configuration** instead of guessing from names.

### 2.2. One Address Can Have Multiple Queues

Artemis is an **address–queue** broker: addresses handle routing, while queues store references and deliver messages to consumers. A `dead-letter-address` can be bound to **one or more queues**, and messages are routed according to binding/routing types. This lab places **one single ANYCAST queue** on each target address to eliminate ambiguity.

Do not confuse this with JMS `Session.createQueue("DLQ")`: that method constructs a **client-side `Queue` object** and does not guarantee the broker has a proper binding under `DLA`.

## 3. Dead-Letter Address: Path for Messages Exceeding Delivery Attempts

### 3.1. The Trigger Is *Delivery Failure*, Not Simply Calling `send()`

A consumer in a transacted JMS session can call `rollback()` when processing fails. The broker tracks delivery attempts and enforces `max-delivery-attempts`. Once exceeded, the message can be routed to the **dead-letter address** declared for the source address.

Example:

```xml
<address-setting match="orders.work">
    <max-delivery-attempts>3</max-delivery-attempts>
    <redelivery-delay>1000</redelivery-delay>
    <dead-letter-address>DLA</dead-letter-address>
</address-setting>
```

Exact explanation:

- `max-delivery-attempts=3` limits total permitted delivery attempts under Artemis semantics; **do not equate it with "3 redeliveries after the first delivery"** from another provider.
- `redelivery-delay=1000` sets a 1,000-millisecond base delay between redeliveries when applied.
- `dead-letter-address=DLA` is **the address name the broker routes to**, **not the queue name `DLQ`**.
- An appropriate queue binding on `DLA`, or properly configured resource auto-creation, is required.

Delivery counts do not equal the number of business side effects executed. A consumer may complete partial work and crash before ACKing; the broker only sees an unacknowledged message.

### 3.2. Reasons Messages Are Missing from the DLQ

| Observation | Check first |
|---|---|
| Consumer keeps failing yet message stays in source queue | Does `max-delivery-attempts` match the exact address? Is the consumer actually rolling back/unacknowledged? Has redelivery delay elapsed? |
| Message vanishes from source queue while `DLQ` is empty | Does `DLA` have a queue binding? Did the message **expire** and go to expiry? Did another policy discard/purge it? |
| DLQ has messages yet application cannot browse them | Are you querying the **address name** instead of the **queue's FQQN**? Do you have browse/consume permissions on that exact queue? |
| Created a new source queue yet policy does not apply | Does `match` match the actual address? Do wildcards/precedence rules override it? |

Do not "fix" this by setting `max-delivery-attempts` to infinite. Permanently invalid payloads will loop endlessly, wasting resources and throttling throughput. The DLQ is where **automatic retries end and controlled handling begins**.

### 3.3. Dead-Letter Does Not Mean Processing Succeeded

A message in the DLQ reflects **processing failure on the source queue**, not business confirmation. Operations must define DLQ ownership, triage SLAs, alerting, and replay conditions.

In payment flows, a dead-lettered message might have succeeded at the payment gateway before the consumer crashed prior to ACK. Hence **never replay blindly**: reconcile state via `paymentRequestId` to prevent duplicate side effects.

## 4. Expiry Address: Path for Messages Exceeding TTL

### 4.1. Expiration Is a Time Condition, Not a Processing Error

A producer can set TTL per send:

```java
producer.send(message, DeliveryMode.PERSISTENT, 4, 2500L);
```

Here `2500L` is **timeToLive in milliseconds**; priority `4` is normal priority. If the message is not consumed before expiring, Artemis can route it to the source address's `expiry-address`:

```xml
<address-setting match="orders.work">
    <expiry-address>Expiry</expiry-address>
</address-setting>
```

**Unlike DLQ**, a message needs zero rollbacks to expire. A queue with no consumers can still hold messages until TTL passes, after which the broker detects expiration and moves them to the expiry receiving queue per configuration.

Do not expect `ExpiryQueue` to show the message in the console at millisecond 2500 sharp. The broker scans/checks expiry periodically or on events; **detection time** and **logical expiration time** do not necessarily coincide.

### 4.2. What If There Is No Expiry Address or Receiving Queue?

An expired message **can no longer be treated as valid work on the source queue**. Without a suitable expiry destination, it may be dropped from the source without landing in an observable queue. If `expiry-address` points to an address with no queue binding, declaring the address name alone **is insufficient** to retain expired messages.

Verify **both**:

1. `<expiry-address>Expiry</expiry-address>` actually applies to the source address.
2. Address `Expiry` has queue `ExpiryQueue` (or an appropriately auto-created queue) bound for routing.

### 4.3. TTL Is Not the Expiry Queue's Retention Policy

TTL controls **when a message ceases to be valid on the source queue**. Once routed to the expiry queue, retention there is a separate concern: capacity, expiry/cleanup, max data age, access control, and administration.

The expiry queue should not serve as an "infinite history archive." If payloads contain personal or sensitive data, enforce appropriate retention and access controls.

### 4.4. Distinguishing DLQ and Expiry When One Message Faces Both Risks

| Condition | Primary indicator | Expected destination when properly configured |
|---|---|---|
| Consumer rolls back repeatedly while message is still unexpired | Reaches/exceeds delivery attempt limit. | Dead-letter address → DLQ. |
| Producer sends short TTL with no consumer reading | `JMSExpiration` elapses; no handler error needed. | Expiry address → expiry queue. |
| Repeated rollbacks yet TTL expires before hitting max attempts | Expiration is detected before retries finish. | May go to expiry instead of DLQ. |
| Invalid payload yet handler **acks/commits** successfully | Broker considers message consumed. | Will **not** enter DLQ merely because business logs report an error. |

**Reasoning rule:** Find the *actual trigger* and message state when the broker moved it; never conclude solely from application exception logs without checking ack/rollback/TTL.

## 5. `broker.xml` Configuration: Address-Setting and Static Queues

The lab uses **a dedicated Artemis broker instance**. In standard Artemis distributions, runtime configuration lives at `<instance>/etc/broker.xml`. Identify the running instance, back up the file before editing, and check logs on restart. The snippets below are **child elements to insert into existing blocks**, not a full `broker.xml` file.

### 5.1. `<address-settings>`: Failure/Expiry Routing Decisions

Inside the `<address-settings>` block of `broker.xml`, declare:

```xml
<address-setting match="orders.work">
    <!-- Counted by delivery attempts per Artemis semantics -->
    <max-delivery-attempts>3</max-delivery-attempts>
    <redelivery-delay>1000</redelivery-delay>

    <!-- ADDRESS names, not receiving queue names -->
    <dead-letter-address>DLA</dead-letter-address>
    <expiry-address>Expiry</expiry-address>
</address-setting>
```

The example uses an **exact match** `orders.work`. Using wildcards like `orders.#` can affect multiple addresses; pick patterns deliberately and verify the effective configuration. Other `address-setting` entries on the broker may supply defaults for un-overridden fields; never copy a sample snippet assuming you see the entire effective policy.

### 5.2. `<addresses>`: Where Messages Are Actually Stored

Inside the existing `<addresses>` block, declare all three addresses and their queues:

```xml
<!-- Place INSIDE <addresses>; do not declare a new <addresses> block -->
<address name="orders.work">
    <anycast>
        <queue name="orders.work" durable="true"/>
    </anycast>
</address>

<address name="DLA">
    <anycast>
        <queue name="DLQ" durable="true"/>
    </anycast>
</address>

<address name="Expiry">
    <anycast>
        <queue name="ExpiryQueue" durable="true"/>
    </anycast>
</address>
```

Resulting topology visible in the Artemis console/management:

| Address | Routing | Queue binding | Purpose |
|---|---|---|---|
| `orders.work` | `ANYCAST` | `orders.work` | Original work queue. |
| `DLA` | `ANYCAST` | `DLQ` | Holds messages dead-lettered from the source queue. |
| `Expiry` | `ANYCAST` | `ExpiryQueue` | Holds messages moved on expiration. |

A queue declared `durable="true"` has a durable binding; that **does not convert `NON_PERSISTENT` messages into persistent ones**. In this lab, the producer sends `PERSISTENT` messages so tests stay focused on **queue-routing conditions**.

To avoid ambiguous results:

- Do not declare duplicate `orders.work`, `DLA`, `DLQ`, or `Expiry` addresses/queues in the same instance without checking existing topology.
- If a queue was auto-created before you edited `broker.xml`, inspect **the actual bindings after restart**; updated XML does not always rewrite every attribute of pre-existing queues.
- Keep **one ANYCAST queue** per target address in the lab. With multiple bindings or other routing types, carefully verify how the broker routes messages to each queue.
- Ensure client/roles have permission to send to and consume from source, plus browse/consume on DLQ/expiry queues if needed; error-queue admin access should generally be stricter than regular processing access.

### 5.3. Why Is Queue `DLQ` Named Differently from Address `DLA`?

JMS applications can use an Artemis **fully qualified queue name (FQQN)**:

```text
orders.work::orders.work
DLA::DLQ
Expiry::ExpiryQueue
```

An FQQN explicitly specifies **address::queue**. When address and queue share a name, code typically calls `createQueue("orders.work")`. However, with error address `DLA` and queue `DLQ`, calling `createQueue("DLQ")` may attempt to access **address `DLQ`** rather than queue `DLQ` bound to `DLA`. In this lab, always use:

```java
Queue deadLetters = session.createQueue("DLA::DLQ");
Queue expired = session.createQueue("Expiry::ExpiryQueue");
```

Do not think of FQQN as creating a durable queue binding: **server-side topology must already exist/be created properly** and the consumer must hold matching permissions.

### 5.4. Resources Can Be Auto-Created — But Do Not Assume

Artemis supports auto-creating dead-letter and expiry resources in compatible versions/configs via address-setting options such as:

```xml
<!-- ALTERNATIVE MECHANISM example for source address;
     DO NOT overwrite the static lab without choosing one approach clearly. -->
<address-setting match="orders.work">
    <dead-letter-address>DLA</dead-letter-address>
    <expiry-address>Expiry</expiry-address>
    <auto-create-dead-letter-resources>true</auto-create-dead-letter-resources>
    <auto-create-expiry-resources>true</auto-create-expiry-resources>
</address-setting>
```

With auto-create resources enabled, **generated queue names may combine prefixes/suffixes with the source address name**, rather than literally `DLQ` or `ExpiryQueue` as in the static lab. Artemis also offers options controlling auto-created queue prefixes/suffixes; verify exact features and generated names on your broker version.

**Choice for this lesson:** Use the **static queues from Section 5.2** and **leave auto-create dead-letter/expiry resources off**. That way `DLA::DLQ` and `Expiry::ExpiryQueue` match the model exactly. When switching to auto-create, update browsing, monitoring, and reprocessing to match the actual queues; do not mix both approaches while assuming only one receiving queue exists.

### 5.5. When Does Configuration Take Effect?

Verification procedure:

1. Stop the lab broker via its supported method; back up `broker.xml`.
2. Edit the existing `<address-settings>` and `<addresses>` blocks properly.
3. Restart the broker; read logs to confirm XML loaded cleanly with no schema/binding errors.
4. Open Artemis console/management and confirm **three addresses and three queues** as tabulated.
5. Check the **effective policy for address `orders.work`**, especially `max-delivery-attempts`, `dead-letter-address`, and `expiry-address`.
6. Only run Java/JMS once topology matches.

These steps are for a lab instance; never delete and recreate a production queue carrying a backlog just to "make it match the XML."

## 6. Two Separate Experiments to Avoid Confusing Triggers

| Test | Message sent | Consumer action | Observation |
|---|---|---|---|
| **Poison → DLQ** | `PERSISTENT`, **TTL=0** (no producer expiration). | Consumer rolls back repeatedly to hit `max-delivery-attempts=3`. | Source queue drops; `DLA::DLQ` receives message. |
| **TTL → expiry queue** | `PERSISTENT`, **TTL=2500ms**. | **No consumer** running on source during wait window. | Once broker detects expiration, `Expiry::ExpiryQueue` receives message. |

Run each on a **clean source queue** or finish one scenario before starting the next. If you send a TTL message and then run the poison consumer, the consumer may grab the message before expiration and obscure the result.

For a poison message, once dead-lettered, do not expect it to remain in the source queue. For expiry, a message may linger on the source queue briefly past its expiration timestamp until the broker's expiry scanner runs; do not immediately assume missing configuration.

## 7. Java/Jakarta JMS: Creating Poison, TTL, and Browsing the Right Queue

This example uses **Artemis 2.38.x/Jakarta Messaging**, illustrated with `artemis-jakarta-client:2.38.0` and **JDK 17**. That specific version illustrates the API, **not a claim of being the latest release**; in real systems choose a client matching your broker/JDK and verify acceptor config. ActiveMQ Classic 5.x using `javax.jms` has **different** factory classes and dependencies.

Create the Maven project:

```text
artemis-dead-letter-expiry-lab/
├── pom.xml
└── src/main/java/lab/DeadLetterExpiryLab.java
```

### 7.1. Maven Dependency

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>

  <groupId>lab.artemis</groupId>
  <artifactId>dead-letter-expiry-lab</artifactId>
  <version>1.0-SNAPSHOT</version>

  <properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
  </properties>

  <dependencies>
    <dependency>
      <groupId>org.apache.activemq</groupId>
      <artifactId>artemis-jakarta-client</artifactId>
      <version>2.38.0</version>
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
```

### 7.2. Complete Code

```java
package lab;

import java.util.Enumeration;
import java.util.UUID;
import jakarta.jms.Connection;
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSException;
import jakarta.jms.Message;
import jakarta.jms.MessageConsumer;
import jakarta.jms.MessageProducer;
import jakarta.jms.Queue;
import jakarta.jms.QueueBrowser;
import jakarta.jms.Session;
import jakarta.jms.TextMessage;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public final class DeadLetterExpiryLab {
    private static final String SOURCE = "orders.work";
    private static final String DEAD_LETTER = "DLA::DLQ";
    private static final String EXPIRED = "Expiry::ExpiryQueue";

    private DeadLetterExpiryLab() {
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                "Usage: send-poison | consume-poison | send-expiring "
                + "| browse-source | browse-dlq | browse-expiry");
        }

        String url = System.getenv("ARTEMIS_BROKER_URL");
        if (url == null || url.isBlank()) {
            url = "tcp://127.0.0.1:61616";
        }

        // Never hardcode broker credentials in source.
        String username = System.getenv("ARTEMIS_USER");
        String password = System.getenv("ARTEMIS_PASSWORD");
        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(url);
        Connection connection = (username == null || username.isBlank())
                ? factory.createConnection()
                : factory.createConnection(username, password);

        try {
            // Transacted session: send commits, processing errors roll back.
            Session session = connection.createSession(
                    true, Session.SESSION_TRANSACTED);
            try {
                connection.start();
                switch (args[0]) {
                    case "send-poison":
                        send(session, "POISON", 0L);
                        break;
                    case "consume-poison":
                        consumeAndRollback(session);
                        break;
                    case "send-expiring":
                        send(session, "EXPIRING", 2500L);
                        break;
                    case "browse-source":
                        browse(session, SOURCE);
                        break;
                    case "browse-dlq":
                        browse(session, DEAD_LETTER);
                        break;
                    case "browse-expiry":
                        browse(session, EXPIRED);
                        break;
                    default:
                        throw new IllegalArgumentException(
                                "Invalid mode: " + args[0]);
                }
            } finally {
                session.close();
            }
        } finally {
            connection.close();
        }
    }

    private static void send(
            Session session, String category, long ttlMillis)
            throws JMSException {
        Queue source = session.createQueue(SOURCE);
        MessageProducer producer = session.createProducer(source);
        try {
            String requestId = UUID.randomUUID().toString();
            TextMessage message = session.createTextMessage(
                    category + " example, requestId=" + requestId);
            message.setStringProperty("requestId", requestId);
            message.setStringProperty("testCategory", category);

            producer.send(
                    message,
                    DeliveryMode.PERSISTENT,
                    4,           // JMS priority
                    ttlMillis);   // 0 = no producer-imposed TTL limit
            session.commit();
            System.out.println("SENT/COMMITTED " + category
                    + " id=" + message.getJMSMessageID()
                    + " ttlMs=" + ttlMillis);
        } finally {
            producer.close();
        }
    }

    private static void consumeAndRollback(Session session)
            throws JMSException {
        Queue source = session.createQueue(SOURCE);
        MessageConsumer consumer = session.createConsumer(source);
        try {
            // max-delivery-attempts=3 in this lab's broker.xml.
            // Bound the loop so it never retries forever.
            for (int i = 1; i <= 5; i++) {
                Message message = consumer.receive(6000);
                if (message == null) {
                    System.out.println(
                        "NO_MORE_DELIVERIES (source may be empty/DLQ)");
                    break;
                }

                int count = message.propertyExists("JMSXDeliveryCount")
                        ? message.getIntProperty("JMSXDeliveryCount")
                        : -1;
                System.out.println("DELIVERY " + i
                        + " id=" + message.getJMSMessageID()
                        + " attempt=" + count
                        + " redelivered=" + message.getJMSRedelivered());

                // Simulate processing failure. Do not acknowledge().
                session.rollback();
                System.out.println("ROLLED_BACK");
            }
        } finally {
            consumer.close();
        }
    }

    private static void browse(Session session, String queueFqqn)
            throws JMSException {
        Queue queue = session.createQueue(queueFqqn);
        QueueBrowser browser = session.createBrowser(queue);
        int found = 0;
        try {
            Enumeration<?> messages = browser.getEnumeration();
            while (messages.hasMoreElements()) {
                Message message = (Message) messages.nextElement();
                found++;

                String body = message instanceof TextMessage
                        ? ((TextMessage) message).getText()
                        : "<non-TextMessage>";
                System.out.println("[" + found + "] "
                        + "queue=" + queueFqqn
                        + " | id=" + message.getJMSMessageID()
                        + " | requestId="
                        + message.getStringProperty("requestId")
                        + " | body=" + body);

                // Inspect broker metadata about origin/redirection;
                // actual property names vary by version/protocol.
                Enumeration<?> props = message.getPropertyNames();
                while (props.hasMoreElements()) {
                    String key = (String) props.nextElement();
                    if (key.startsWith("_AMQ_")
                            || key.toLowerCase().contains("orig")
                            || key.toLowerCase().contains("expiry")) {
                        System.out.println("    " + key + "="
                                + message.getObjectProperty(key));
                    }
                }
            }
        } finally {
            browser.close();
        }
        System.out.println("BROWSED " + queueFqqn
                + ": " + found + " message(s)");
        // QueueBrowser does not consume/ack messages.
    }
}
```

### 7.3. Why These APIs Were Chosen

- `ActiveMQConnectionFactory` from **`org.apache.activemq.artemis.jms.client`** paired with Jakarta API `jakarta.jms.*`; do not confuse with the ActiveMQ Classic factory.
- `Session.SESSION_TRANSACTED` simulates a **real receive rollback** instead of just throwing an exception under an unclear acknowledgment mode.
- `producer.send(message, DeliveryMode.PERSISTENT, 4, ttlMillis)` sets TTL **for the send**. `ttlMillis=0` sets no producer expiration; the broker may still enforce its own expiration/expiry policies.
- `session.commit()` on the producer confirms the **send JMS transaction**. If commit throws `JMSException` on a network drop, the outcome can be **unknown**; production apps need business idempotency.
- `MessageConsumer.receive()` in poison mode receives and calls `rollback()`; if the source queue contains leftover messages from another test, it may receive the wrong message. **Isolate test runs.**
- `QueueBrowser` inspects messages without **ACKing or modifying backlog by consuming**. Under concurrent producers/consumers, enumeration is not an atomic snapshot.
- `DLA::DLQ` and `Expiry::ExpiryQueue` are **FQQNs for the static config in Section 5** and will not automatically match auto-created queues or other deployments.

The code intentionally performs no automatic replay. Replaying an unfixed poison message creates an infinite error → DLQ → replay loop, and replaying an expired event can violate business correctness.

## 8. Scenario A — A Poison Message Moves to the DLQ

### 8.1. Preparation

Ensure the broker has:

- Source queue `orders.work`, empty of other messages and with no external consumers.
- `max-delivery-attempts=3`, `redelivery-delay=1000`, `dead-letter-address=DLA` in effect.
- `DLA` with queue binding `DLQ` to hold dead-lettered messages.
- No short TTL or expiry policy altering the test.

Run from the project directory:

```bash
mvn -q compile exec:java "-Dexec.mainClass=lab.DeadLetterExpiryLab" "-Dexec.args=send-poison"
mvn -q compile exec:java "-Dexec.mainClass=lab.DeadLetterExpiryLab" "-Dexec.args=browse-source"
```

The source queue now holds **one** persistently sent, unconsumed message.

### 8.2. Inducing Failed Deliveries

```bash
mvn -q compile exec:java "-Dexec.mainClass=lab.DeadLetterExpiryLab" "-Dexec.args=consume-poison"
```

Illustrative output:

```text
DELIVERY 1 id=ID:... attempt=1 redelivered=false
ROLLED_BACK
DELIVERY 2 id=ID:... attempt=2 redelivered=true
ROLLED_BACK
DELIVERY 3 id=ID:... attempt=3 redelivered=true
ROLLED_BACK
NO_MORE_DELIVERIES (source may be empty/DLQ)
```

Actual total deliveries are bounded by Artemis policy and depend on broker rollback timing; `JMSXDeliveryCount` is useful metadata but **does not replace checking runtime policy**. `receive(6000)` returning `null` only tells you nothing arrived within the wait window—**it does not by itself prove DLQ arrival**. Check the target queue.

### 8.3. Browsing the DLQ by FQQN

```bash
mvn -q compile exec:java "-Dexec.mainClass=lab.DeadLetterExpiryLab" "-Dexec.args=browse-dlq"
mvn -q compile exec:java "-Dexec.mainClass=lab.DeadLetterExpiryLab" "-Dexec.args=browse-source"
```

With an isolated poison message and proper configuration, expect:

```text
[1] queue=DLA::DLQ | id=ID:... | requestId=... | body=POISON example, requestId=...
BROWSED DLA::DLQ: 1 message(s)
BROWSED orders.work: 0 message(s)
```

Extra metadata lines printed by `browse()` may vary across Artemis versions and JMS protocols. Look for **original address/queue** if provided by the broker; the goal is tracing the message back to `orders.work`, not relying solely on its current queue.

**What has been proven:** The source message was moved by the broker to the queue bound to the dead-letter address after failed deliveries. **What has not been proven:** That business processing succeeded or that automatic replay would be safe.

## 9. Scenario B — An Expired Message Moves to the Expiry Queue

Do **not** run this test concurrently with the poison consumer.

### 9.1. Sending a Short-TTL Message with No Consumer

```bash
mvn -q compile exec:java "-Dexec.mainClass=lab.DeadLetterExpiryLab" "-Dexec.args=send-expiring"
```

This sets a **2,500ms** TTL and sends a persistent message. Do not run `consume-poison` or other consumers on `orders.work` during observation. Once the producer finishes:

1. The message sits on the source queue before expiration.
2. Once TTL elapses and the broker checks expiry, the message is no longer eligible for normal delivery.
3. With `expiry-address=Expiry` applied and `ExpiryQueue` bound, the message appears at `Expiry::ExpiryQueue`.

### 9.2. Observing After Expiration

Wait long enough for the broker's expiry check to run (longer than the 2.5s TTL, plus any scan period in your config), then run:

```bash
mvn -q compile exec:java "-Dexec.mainClass=lab.DeadLetterExpiryLab" "-Dexec.args=browse-expiry"
mvn -q compile exec:java "-Dexec.mainClass=lab.DeadLetterExpiryLab" "-Dexec.args=browse-source"
```

Illustrative output:

```text
[1] queue=Expiry::ExpiryQueue | id=ID:... | requestId=... | body=EXPIRING example, requestId=...
BROWSED Expiry::ExpiryQueue: 1 message(s)
BROWSED orders.work: 0 message(s)
```

If the expiry queue does not show the message right away:

- Verify **UTC/clock synchronization and TTL** math rather than relying on UI display timezones.
- Check whether the broker's expiry scanner/scheduled expiration has executed its cycle.
- Verify `expiry-address` in the effective address-setting for `orders.work`.
- Confirm `Expiry` has queue binding `ExpiryQueue` and the client uses the exact FQQN.
- Check whether another consumer read/acked it before expiration or another policy discarded it.

Do not tweak redelivery policy to solve a **pure TTL** issue. In this scenario, there are zero handler errors and zero `rollback()` calls.

### 9.3. Useful Metadata

Artemis may record internal properties about the **original address/queue** upon dead-lettering/expiry as well as actual expiry time. Property names may carry broker prefixes, such as fields related to *original address*, *original queue*, or *actual expiry*. Exact representation can vary across versions/clients, so inspect metadata via management or enumerate JMS properties as in the code rather than hardcoding an unverified metadata schema across all versions.

**Do not mistake `JMSExpiration` on a message already moved to the expiry queue for a retention contract on that target queue.** When the broker moves and updates metadata, the expiry queue has its own retention rules; to know when the message originally expired on the source queue, check broker-supplied original/actual expiry metadata.

## 10. One Source Queue, Two Distinct Operational Branches

| Aspect | Dead-letter queue | Expiry queue |
|---|---|---|
| Entry condition | Exceeded delivery attempts / routed per dead-letter policy. | Message expired before eligible consumption. |
| Common causes | Bad payload, prolonged dependency outage, slow processing, repeated rollbacks. | TTL too short, high backlog, consumer offline too long, missed processing SLA. |
| Source policy | `dead-letter-address`, `max-delivery-attempts`, `redelivery-delay`. | `expiry-address` and TTL/expiration plus expiry policies. |
| Target address | `DLA` in lab. | `Expiry` in lab. |
| Holding queue | `DLQ` under `DLA`. | `ExpiryQueue` under `Expiry`. |
| Was retry successful? | No. Message still requires triage. | No. Message no longer meets original time constraints. |
| Remediation path | Triage failure, fix dependency/payload, reconcile business key, controlled replay. | Analyze SLA/TTL/backlog; usually do not blindly replay expired messages. |
| Metrics to watch | Delivery attempts, DLQ depth, message age, reason codes, retry/delay. | Expired count, age, TTL, expiry queue depth, consumer lag. |

Specifically, **DLQ growth does not automatically mean the consumer has a bug**: a downstream dependency outage can outlast the retry budget. **Expiry queue growth does not automatically mean the broker dropped messages**: TTL and backlog may be mismatched. Both metrics require distinct business criteria during analysis.

## 11. Advanced Topology: Multiple Source Queues, Multiple DLQs/Expiry Queues

### 11.1. Sharing One Target Address

Suppose two source addresses `orders.work` and `billing.work` both configure:

```xml
<dead-letter-address>DLA</dead-letter-address>
<expiry-address>Expiry</expiry-address>
```

If both route to the **same `DLQ`** and **same `ExpiryQueue`** as in the lab, messages from multiple sources mix together. This can work at small scale, provided you ensure:

- Ability to trace back to the original source address/queue and business/correlation ID.
- Triage permissions do not expose sensitive data across teams.
- Never replay a `billing.work` message into `orders.work` by looking only at the current queue name.
- Metrics and retention policies are broken down by source, not just total backlog.

### 11.2. When Separate Queues Per Source Are Needed

In multi-tenant or multi-domain environments, consider **dedicated dead-letter/expiry queues** per source via static definitions or auto-create resources with naming conventions. When using auto-create, verify:

1. Which source addresses match the address-setting.
2. Which resources the broker will actually create (addresses, queues, exact names).
3. The FQQN of the queue to browse/consume.
4. Permissions, retention, and alerting on each created queue.

Do not define a static `DLA::DLQ` queue while assuming auto-created queues will share **that exact name** and policy. With multiple queues on one address, **routing type/bindings** govern where copies land; observe actual runtime state rather than guessing from address names.

### 11.3. Topic Subscriptions Can Also Dead-Letter or Expire

On a `MULTICAST` address, subscription queues maintain independent backlogs and ack states. A single event can be:

- Successfully processed and acked by subscriber A.
- Rolled back repeatedly by subscriber B, dead-lettering queue B's copy.
- Expired in subscriber C's backlog because its consumer stayed offline too long.

Never conclude an event was dead-lettered or expired "across the whole topic" just because one subscription queue moved it. In Artemis, look up the **specific source queue** alongside the source address, especially when multiple subscriptions share an address.

## 12. Reprocessing and Safely Cleaning Up DLQs/Expiry Queues

### 12.1. Never Automatically Move Every DLQ Message Back to Source

When a message enters the DLQ, the broker has determined **automated handling failed under policy**. Moving it straight back to source usually repeats the same error and creates a loop:

```text
source queue -> consumer error -> max attempts -> DLQ
     ^                                            |
     +----------------- auto replay --------------+
```

For controlled replay:

1. Identify **original source address/queue**, `requestId`, failure type, attempt count, and owning service.
2. Confirm the dependency recovered, payload was repaired, or the application deployed a fix supporting the schema.
3. **Reconcile side effects** by business key; an earlier attempt might have succeeded despite a lost ack/commit.
4. Choose how to replay: keep payload as-is, construct a repaired message referencing the original, or route to a manual handling channel.
5. If republishing, keep `businessRequestId` stable for idempotent consumers; explicitly set TTL, priority, delivery mode, and correlation metadata. Do not blindly copy every provider-managed header.
6. Log operator, timestamp, reason, source, and new message ID. Confirm completion before deleting/acking the DLQ message.

One **JMS local transaction** approach when source and DLQ share the same broker is to receive one message from `DLA::DLQ`, produce a **new message** to the source queue, and `commit()` within **the same transacted session**. That puts DLQ consumption and replay send inside one JMS transaction. Even so, you must still handle **ambiguous commit outcomes** and duplicate business effects. Never auto-replay in production with a blind script just because a queue exists.

### 12.2. Expiry Queues Usually Require Different Decisions Than DLQs

For instance, if `QuoteRequested` expired because the price quote went stale, replaying it 30 minutes later may be **business-wrong**. For expired messages, ask:

- Why did the message wait longer than its TTL? Consumer offline, low throughput, wrong selector, missing queue binding, or network failure?
- Does the chosen TTL match real SLAs and processing times?
- Should you emit a **new request** with a fresh timestamp/version instead of replaying the expired payload?
- Is the message only needed for analytics/auditing before retention cleanup?

Never "fix" expiry by setting infinite TTL on all messages. That builds huge backlogs and causes applications to execute stale work.

### 12.3. Retention, Access Control, and Sensitive Data

DLQs/expiry queues can contain failed business records or personal data. Enforce:

- Separate **browse/consume**, **send**, **purge**, and admin permissions by role.
- Do not print full bodies in production logs. The lab's `browse()` code is only suitable for **non-sensitive test payloads**.
- Retention policies, disk/quota limits, audited cleanup, and audit trail storage.
- Alerts on **message age, growth rate, failing source count, and recovery rate** rather than raw totals alone.

When queues accumulate large backlogs, purging is deliberate data loss; confirm exact FQQN, scope, and ownership before purging.

## 13. Quick Diagnostic Runbook

| Symptom | Causes to rule out | Verification action |
|---|---|---|
| Declared `dead-letter-address=DLA` yet no DLQ seen | Address exists without queue binding; auto-create used a different queue name. | Inspect **address + queue bindings** at runtime; compare `DLA::DLQ`. |
| Message keeps rolling back without entering DLQ | Policy mismatch, actual attempt limit differs, transaction not rolling back as expected. | Check source address, `max-delivery-attempts`, attempt counter, session mode. |
| Message leaves source yet missing from DLQ | May have expired (TTL/expiry policy), taken by another selector/consumer, purged; or error address lacks a queue. | Check **both DLQ and expiry queue**, logs, metrics, and routing. |
| Message past TTL still visible on source | Expiry scan hasn't run yet, clock/TTL skew, message currently delivering. | Check `JMSExpiration`, expiry scanner, delivering count. |
| `ExpiryQueue` empty after sending TTL message | `expiry-address` mismatch, missing queue binding, consumer already acked, or expiry not yet swept. | Check topology, actual TTL, and FQQN browse permissions. |
| `createQueue("DLQ")` returns nothing | Used **queue name**, whereas Artemis needs the differently named address. | Use `createQueue("DLA::DLQ")` with the lab's static binding. |
| After enabling auto-create, many odd DLQ names appear | Resource naming uses prefix/suffix plus source address; static and auto-created queues coexist. | List actual queue bindings, check auto-create policy and naming convention. |
| DLQ spikes during dependency outage | Retries too fast or limit too low relative to recovery time. | Inspect backoff, max attempts, error rate, circuit breaker, dependency health. |
| Expiry spikes during peak hours | TTL smaller than queue latency and consumer throughput. | Compare message age, p95/p99 wait times, SLA, and capacity. |
| Replayed message gets dead-lettered again | Root cause unfixed, duplicate business key, or wrong target destination. | Check rejection reason, source FQQN, idempotency, logs of new attempt. |

### 13.1. Checklist Before Concluding "The Broker Lost a Message"

- [ ] Message was sent to the **exact source address/queue** and the send transaction committed.
- [ ] Checked `JMSExpiration`/TTL and when the broker detects expiry.
- [ ] Inspected pending, delivering/in-flight, consumer count, and transaction state.
- [ ] Verified the `address-setting` **actually matched**, not just sitting in the wrong XML block.
- [ ] Confirmed DLQ and expiry addresses **have queue bindings**, are active, and are viewable with your permissions.
- [ ] Used FQQN when address and queue names differ.
- [ ] Checked redelivery attempts, dead-letter policy, and rollback causes.
- [ ] Checked whether admin actions, purges, auto-delete, or retention policies removed it.
- [ ] Correlated source metadata, request IDs, and producer/consumer logs.

These checks separate **broker policy routing**, **expired message discard/routing**, and **messages still present while the client queries the wrong queue**.

## 14. Scenario Exercises

**Q1.** `orders.work` has `max-delivery-attempts=3` and `dead-letter-address=DLA`. The console shows address `DLA` with no queues. Can you guarantee failed messages will be saved in `DLQ`?

**Answer:** No. You must check queue bindings attached to `DLA` or resource auto-creation policies. An address does not automatically provide a queue to hold messages.

**Q2.** `DLA` has queue `DLQ`. Java calls `session.createQueue("DLQ")` and receives nothing. What is a likely cause?

**Answer:** `DLQ` is bound under **address `DLA`**, and the bare JMS queue name does not specify the differently named address. Use FQQN `DLA::DLQ` and verify permissions and actual routing/bindings.

**Q3.** A message with a 3-second TTL was never read by a consumer and appears in `ExpiryQueue` after 30 seconds. Did `max-delivery-attempts` expire?

**Answer:** No. Expiry does not require delivery failures. The trigger is TTL/policy expiration; inspect `expiry-address`.

**Q4.** A consumer rolls back a message twice, and before the third attempt its TTL expires. Must the message land in the DLQ?

**Answer:** No. If the broker detects expiration before the delivery limit is reached, the message can be routed to the expiry address.

**Q5.** A multicast source address has subscription queues A and B. A succeeds; B rolls back past the limit. Do both copies enter the DLQ?

**Answer:** Not by default. Each subscription queue has its own backlog and outcome. Queue B's copy may be dead-lettered; A's copy was already acked and does not move just because B failed.

**Q6.** The DLQ holds a payment message. An operator wants to move it straight back to source to rerun it. What is the most important step before replaying?

**Answer:** Reconcile the business key and existing side effects, confirm the failure cause is fixed, and then perform an idempotent replay. Never treat presence in the DLQ as proof that payment never occurred.

## 15. Conclusion

In **Apache ActiveMQ Artemis**, `dead-letter-address` and `expiry-address` designate **the target addresses to which the broker routes messages**; to retain messages for management and consumption, **matching queue bindings** are required. With this lesson's static configuration:

```text
orders.work (address + source queue)
    ├── delivery limit exceeded ──> DLA (address) ──> DLQ (queue)
    └── TTL/expiration elapsed ───> Expiry (address) ──> ExpiryQueue (queue)
```

The **DLQ** path answers "after which failed processing attempts did the message stop?"; the **expiry** path answers "until when was the message still valid?". Verify both via **effective address-settings, queue bindings, FQQNs, metadata, and runtime metrics**. Never replay or purge automatically without checking business impact, data ownership, and duplicate handling.

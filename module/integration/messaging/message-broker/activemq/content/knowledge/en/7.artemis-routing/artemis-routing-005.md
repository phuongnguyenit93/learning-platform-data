# Fully Qualified Queue Name to explicitly specify address::queue

> **Chapter:** Artemis Routing  
> **Scope:** Apache ActiveMQ **Artemis**, focusing on **Fully Qualified Queue Name (FQQN)** to target a specific queue belonging to an address. Examples use `broker.xml` and Java 17 with Jakarta Messaging (`jakarta.jms`).  
> **Goal:** Know when to use `address` and when to use `address::queue`; read ANYCAST/MULTICAST routing, create consumers or producers targeting exact queues, verify access permissions, and avoid losing or duplicating messages due to wrong destination selection.

## 1. Problem: sending to an address, but which queue should be read?

In Apache ActiveMQ Artemis, an **address** is the message reception point and a **queue** is where the broker stores message state for consumers to pull. One address can be linked to multiple queues. For example, the order service publishes events to `orders.events`, yet the billing group must only read queue `billing.events`, while the analytics group must only read `analytics.events`:

```mermaid
flowchart LR
    P["Order Service"] -->|"send: orders.events"| A["Address: orders.events"]
    A -->|"MULTICAST"| QB["Queue: billing.events"]
    A -->|"MULTICAST"| QA["Queue: analytics.events"]
    QB -->|"receive via FQQN"| B["Billing: orders.events::billing.events"]
    QA -->|"receive via FQQN"| C["Analytics: orders.events::analytics.events"]
```

With **MULTICAST**, a message sent **to the address** is routed to every eligible multicast queue. Yet when creating a JMS consumer knowing only the string `orders.events`, the programmer has not identified the specific queue. **FQQN solves this exact problem:** it joins the address name and queue name with a double colon.

```text
address::queue

orders.events::billing.events
└── address ─┘ └── queue ──┘
```

This is Artemis-specific syntax, useful when applications use APIs or protocols like JMS/AMQP that normally represent a destination as a single string, while the broker models addresses and queues separately.

## 2. What exactly is an FQQN?

### 2.1. Syntax and meaning

```text
FQQN = <address-name>::<queue-name>
```

| String | Interpretation |
| --- | --- |
| `orders.events` | **Address** only; broker chooses queues per routing type on send |
| `orders.events::billing.events` | Identifies **queue billing.events** bound to **address orders.events** |
| `orders.events::analytics.events` | Identifies **queue analytics.events** bound to **address orders.events** |
| `billing.events` | A standalone name only; does not prove it is a queue under `orders.events` |
| `orders.events:billing.events` | Wrong separator; not an FQQN |
| `orders.events::billing.events::x` | Not a valid FQQN under the naming convention in this lesson |

An FQQN **does not create an extra message queue whose name contains `::`**. It is a way to *reference* an existing queue bound to a specific address. For example:

```text
Address: orders.events
  Queue: billing.events
  Queue: analytics.events
```

When an application calls `session.createQueue("orders.events::billing.events")`, the JMS API creates a **client-side Destination object**; whether the physical queue already exists or gets auto-created is governed by the broker and its auto-create policy. In this lab, we **declare queues explicitly in broker.xml** to avoid differences in auto-create settings.

### 2.2. Four rules to remember

1. **`::` is reserved as the FQQN separator.** Do not put `::` inside regular address or queue names.
2. **Queue names must be unique within an Artemis broker.** You cannot create two queues both named `billing.events` under two different addresses in the same broker; FQQN remains useful to express the address/queue relationship clearly on the client side.
3. **FQQN is an exact specification**, not a wildcard like `orders.#`, and does not create an independent subscription on its own. All consumers pointing to the same FQQN use **the same queue**.
4. **FQQN is not a transport URI.** `tcp://localhost:61616` identifies the broker; `orders.events::billing.events` identifies the destination. The two strings belong to different configuration layers.

### 2.3. ANYCAST/MULTICAST still play their role

FQQN **does not replace routing types**. Routing types decide how messages sent to an address are distributed:

- **ANYCAST:** messages go to one matching anycast queue under the address; consumers of that queue compete for messages.
- **MULTICAST:** messages sent to the address are distributed to **each** matching multicast queue, fitting pub/sub. Each queue keeps separate backlog/ACKs.
- **FQQN on consumer:** forces the consumer to pull messages from **one specified queue** belonging to the address, regardless of how many queues the address has.
- **FQQN on producer:** on modern Artemis versions that support it, a producer can target a specific queue directly instead of letting the broker route messages across queues via address-send logic. This is an intentional operation, distinct from broadcasting through a multicast address.

```mermaid
flowchart TD
    S1["Send: orders.events"] --> M["MULTICAST routing"]
    M --> Q1["billing.events"]
    M --> Q2["analytics.events"]

    S2["Send: orders.events::billing.events"] --> D["Target specific queue directly"]
    D --> Q1
```

**Caution when migrating versions:** older Artemis versions only supported FQQN for *receiving*; release history notes **producer FQQN support added in 2.7.0**. This lesson uses an Artemis version newer than that milestone. On legacy systems or special clients/protocols, always test before using FQQN for sending.

## 3. Configuring broker.xml: one address, two durable queues

To keep lab results predictable, use **MULTICAST address** `orders.events` with two pre-created queues. In `<ARTEMIS_INSTANCE>/etc/broker.xml`, place the following **inside the existing `<core>`**, inside the `<addresses>` section (if `<addresses>` already exists, only add `<address>`):

```xml
<addresses>
    <address name="orders.events">
        <multicast>
            <queue name="billing.events" max-consumers="10">
                <durable>true</durable>
            </queue>
            <queue name="analytics.events">
                <durable>true</durable>
            </queue>
        </multicast>
    </address>
</addresses>
```

Meaning of each part:

| Configuration | Effect |
| --- | --- |
| `<address name="orders.events">` | Defines the event-publishing address name |
| `<multicast>` | When a producer sends **to the address**, messages are distributed to both multicast queues |
| `<queue name="billing.events">` | Physical queue for billing |
| `<queue name="analytics.events">` | Physical queue for analytics |
| `<durable>true</durable>` | Queue is defined as durable; for contents to survive restarts with proper guarantees, messages also need persistent delivery and broker persistence enabled |
| `max-consumers="10"` | Limits concurrent consumers on the billing queue to ten; **not** ten message copies |

**Do not confuse the two uses of "durable":** `<durable>true</durable>` on a queue controls queue lifecycle/durability; `DeliveryMode.PERSISTENT` on a producer governs message storage. A durable queue does not turn `NON_PERSISTENT` messages into persistent ones.

You can add an `address-setting` **at the same level as existing address settings** to prevent Artemis from silently creating another queue on a typo:

```xml
<address-settings>
    <address-setting match="orders.events">
        <auto-create-addresses>false</auto-create-addresses>
        <auto-create-queues>false</auto-create-queues>
    </address-setting>
</address-settings>
```

This is an illustrative snippet; **do not paste a duplicate `<address-settings>`** if the file already has that section. With this policy, a consumer using an FQQN with a typoed queue name will not trigger unexpected queue creation via normal auto-create paths. Some APIs/protocols still have specific subscription-queue creation behavior; verify actual broker state during testing.

After editing, restart the broker using your operational workflow (or a version-supported reload procedure), then inspect logs and the Artemis Console to confirm **one address, two queues**, exact queue names, and routing type `MULTICAST`.

### 3.1. Why not create two queues with the same name on two addresses?

A seemingly reasonable pattern that is **invalid** within the same Artemis broker:

```xml
<!-- INVALID: two queues both named q1 under two different addresses -->
<addresses>
    <address name="orders.eu"><anycast><queue name="q1"/></anycast></address>
    <address name="orders.us"><anycast><queue name="q1"/></anycast></address>
</addresses>
```

Artemis requires queue names to be unique across the broker. Use distinct names, such as `orders.eu.processing` and `orders.us.processing`, then reference them with exact FQQNs. The existence of `address::queue` **does not** turn queue names into per-address isolated namespaces.

## 4. Java/Jakarta Messaging hands-on: publish to address, consume via FQQN

We will perform four operations:

1. `publish`: send **one** message to topic/address `orders.events`.
2. `billing`: consumer pulls message from `orders.events::billing.events`.
3. `analytics`: consumer pulls message from `orders.events::analytics.events`.
4. `direct-billing`: send a message **directly** to queue `billing.events` via FQQN; observe that queue analytics does **not** receive that new message.

### 4.1. Maven dependency

The example uses Java 17, an installed Artemis 2.38.x broker, and client `artemis-jakarta-client:2.38.0`. This is **a specific example version**, not claiming to be the latest release; in production choose an appropriate version and test client/broker compatibility.

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>example.messaging</groupId>
    <artifactId>artemis-fqqn-demo</artifactId>
    <version>1.0.0</version>
    <properties>
        <maven.compiler.release>17</maven.compiler.release>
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
                <version>3.5.0</version>
            </plugin>
        </plugins>
    </build>
</project>
```

The example app uses `jakarta.jms.*`; do not mix with `javax.jms.*` in the same code layer. Port `61616` below assumes an Artemis Core acceptor over TCP is active. If the broker uses a different port, update `BROKER_URL` accordingly.

### 4.2. Java file running both producer and consumer

Create `src/main/java/example/messaging/FqqnDemo.java`:

```java
package example.messaging;

import jakarta.jms.ConnectionFactory;
import jakarta.jms.DeliveryMode;
import jakarta.jms.Destination;
import jakarta.jms.JMSConsumer;
import jakarta.jms.JMSContext;
import jakarta.jms.JMSException;
import jakarta.jms.Message;
import jakarta.jms.Queue;
import jakarta.jms.TextMessage;

import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

import java.util.UUID;

public final class FqqnDemo {
    private static final String ADDRESS = "orders.events";
    private static final String BILLING = "billing.events";
    private static final String ANALYTICS = "analytics.events";

    private FqqnDemo() {}

    public static void main(String[] args) throws JMSException {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Usage: FqqnDemo publish|billing|analytics|direct-billing");
        }

        String url = System.getenv().getOrDefault(
                "BROKER_URL", "tcp://127.0.0.1:61616");
        String user = requireEnv("BROKER_USER");
        String password = requireEnv("BROKER_PASSWORD");

        ConnectionFactory cf = new ActiveMQConnectionFactory(url);

        switch (args[0]) {
            case "publish":
                send(cf, user, password, false);
                break;
            case "direct-billing":
                send(cf, user, password, true);
                break;
            case "billing":
                receive(cf, user, password, BILLING);
                break;
            case "analytics":
                receive(cf, user, password, ANALYTICS);
                break;
            default:
                throw new IllegalArgumentException(
                        "Unknown command: " + args[0]);
        }
    }

    private static String requireEnv(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing env: " + key);
        }
        return value;
    }

    private static void send(ConnectionFactory cf, String user,
                             String password, boolean direct)
            throws JMSException {
        try (JMSContext context = cf.createContext(
                user, password, JMSContext.SESSION_TRANSACTED)) {

            // Publish to MULTICAST address: both queues receive a copy.
            // Direct send: target only one queue via address::queue.
            Destination destination = direct
                    ? context.createQueue(ADDRESS + "::" + BILLING)
                    : context.createTopic(ADDRESS);

            String eventId = UUID.randomUUID().toString();
            TextMessage message = context.createTextMessage(
                    "{\"eventId\":\"" + eventId
                    + "\",\"orderId\":\"ORD-1001\"}");
            message.setStringProperty("eventId", eventId);
            message.setStringProperty(
                    "origin", direct ? "direct-billing" : "publish");

            context.createProducer()
                    .setDeliveryMode(DeliveryMode.PERSISTENT)
                    .send(destination, message);

            // send() in a transacted session is not the commit boundary.
            context.commit();
            System.out.printf("Committed %s -> %s%n",
                    eventId, direct ? ADDRESS + "::" + BILLING : ADDRESS);
        }
    }

    private static void receive(ConnectionFactory cf, String user,
                                String password, String queueName)
            throws JMSException {
        try (JMSContext context = cf.createContext(
                user, password, JMSContext.SESSION_TRANSACTED)) {

            // Key point: JMS Queue points to a specific QUEUE.
            String fqqn = ADDRESS + "::" + queueName;
            Queue queue = context.createQueue(fqqn);
            JMSConsumer consumer = context.createConsumer(queue);

            Message received = consumer.receive(5_000);
            if (received == null) {
                System.out.println(fqqn + " -> no message in 5 seconds");
                return;
            }

            try {
                if (!(received instanceof TextMessage)) {
                    throw new IllegalStateException(
                            "Expected TextMessage, got "
                            + received.getClass().getName());
                }

                TextMessage text = (TextMessage) received;
                System.out.printf("%s -> %s, id=%s, redelivered=%s%n",
                        fqqn,
                        text.getText(),
                        text.getStringProperty("eventId"),
                        text.getJMSRedelivered());

                // On business success, commit JMS to ACK the message.
                context.commit();
            } catch (JMSException | RuntimeException failure) {
                context.rollback();
                throw failure;
            }
        }
    }
}
```

Key things to note in the code:

- `context.createTopic(ADDRESS)` expresses publishing to a **multicast address**. The broker uses configured multicast queues to fan out.
- `context.createQueue(ADDRESS + "::" + BILLING)` is a **JMS Queue object using FQQN syntax**. It lets you read from or send directly to that queue even when the queue is a subscription queue under a multicast address.
- `JMSContext.SESSION_TRANSACTED` makes `context.commit()` the boundary confirming send or JMS ACK. This transaction does not automatically include DB writes or emails inside the consumer.
- `eventId` is a business property for observation and idempotency keys. In the demo it is generated per send; in applications with retries, the ID must be assigned/preserved stably from the business record.
- The program processes **one message per consumer invocation**; if the broker already has backlog from earlier runs, clear or record message IDs before comparing.

### 4.3. Running in sequence and checking results

Requires the broker to have loaded `broker.xml`, with the static address and queues from Section 3. Set `BROKER_USER` / `BROKER_PASSWORD` in the runtime environment, e.g., PowerShell:

```powershell
$env:BROKER_USER = "training-user"
$env:BROKER_PASSWORD = "<password-from-secret-manager>"
$env:BROKER_URL = "tcp://127.0.0.1:61616"
```

The two quoted values are **placeholders**; replace them with provisioned broker credentials. Then:

```bash
# 1. Producer sends to MULTICAST address
mvn -q compile exec:java -Dexec.mainClass=example.messaging.FqqnDemo -Dexec.args=publish

# 2. Billing receives its copy on billing's queue
mvn -q compile exec:java -Dexec.mainClass=example.messaging.FqqnDemo -Dexec.args=billing

# 3. Analytics receives its copy on analytics's queue
mvn -q compile exec:java -Dexec.mainClass=example.messaging.FqqnDemo -Dexec.args=analytics
```

Expected **after one `publish`**: each queue has a logical copy with **the same `eventId`**. Once both consumers commit successfully, pending counts on both queues drop to 0. If running the demo multiple times, check `eventId` rather than just counting messages.

Continue with:

```bash
# 4. Send only to billing.events via FQQN
mvn -q compile exec:java -Dexec.mainClass=example.messaging.FqqnDemo -Dexec.args=direct-billing

# 5. Billing receives the direct event
mvn -q compile exec:java -Dexec.mainClass=example.messaging.FqqnDemo -Dexec.args=billing

# 6. Analytics does not see the direct event just sent
mvn -q compile exec:java -Dexec.mainClass=example.messaging.FqqnDemo -Dexec.args=analytics
```

Expect **step 6 to time out** once backlogs are drained and no other producer exists: direct send enters only the billing queue and does not broadcast to analytics. If analytics still receives a message, before concluding it is wrong, check for stale backlog, concurrent producers, duplicate sends, or other routing rules (divert/bridge/mirror).

### 4.4. Why does code read FQQN as a `Queue` yet publish as a `Topic`?

This marks the boundary between the **JMS API** and the **Artemis core model**:

- JMS `Topic` provides publish/subscribe, corresponding to a **MULTICAST address** in this example's design.
- Artemis stores each subscription as a **queue**. When a statically created queue is known, a JMS consumer can use a `Queue` with an FQQN to attach directly to it.
- Multiple consumers using the same `orders.events::billing.events` share one queue; they **split** messages as competing consumers. If each group needs its own copy, create a **separate queue** on the same multicast address.

`createQueue("address::queue")` does not automatically turn an address using MULTICAST into ANYCAST. The client-side `Queue` type is how the client requests a specific queue; the broker retains the routing type configured on the queue.

## 5. Targeting a specific queue when an address has multiple queues: important scenarios

### 5.1. Two ANYCAST queues on the same address

```xml
<addresses>
    <address name="jobs">
        <anycast>
            <queue name="jobs.normal"/>
            <queue name="jobs.priority"/>
        </anycast>
    </address>
</addresses>
```

If a producer sends to `jobs` (without FQQN), the broker applies ANYCAST to pick **one** eligible queue. If a consumer needs to read specifically from the priority queue, use:

```java
Queue priority = session.createQueue("jobs::jobs.priority");
MessageConsumer consumer = session.createConsumer(priority);
```

If a producer needs to send **to the exact** priority queue on a broker/client supporting direct FQQN send:

```java
Queue priority = session.createQueue("jobs::jobs.priority");
producer.send(priority, session.createTextMessage("urgent"));
```

**Do not misinterpret:** FQQN is not a way to declare "high priority" for a message. It picks a specific **queue**. Prioritization inside a queue is a separate priority mechanism.

### 5.2. Durable subscription queue on a MULTICAST address

When integrating with a system that has a statically pre-created subscription queue, FQQN lets consumers access the **exact subscription** without going through API subscription naming conventions or creating a new subscription.

Example:

```xml
<addresses>
    <address name="payment.events">
        <multicast>
            <queue name="payment.audit" max-consumers="1">
                <durable>true</durable>
            </queue>
        </multicast>
    </address>
</addresses>
```

Application code:

```java
Queue auditQueue = session.createQueue("payment.events::payment.audit");
MessageConsumer audit = session.createConsumer(auditQueue);
```

- `max-consumers="1"` limits concurrent consumers to one, useful when avoiding competition on this queue.
- Changing to `max-consumers="10"` allows up to ten consumers to read **one** queue; it does **not** create ten copies for ten consumers.
- The queue can accumulate messages while consumers are offline if queue durability, broker persistence, and delivery mode align.
- Do not treat `createConsumer(auditQueue)` like `createDurableSubscriber(...)` creating a new subscription: you are **connecting to an existing queue**.

### 5.3. When is FQQN **not** needed?

If a system only has address `orders.queue` and a queue **also named `orders.queue`** in the typical ANYCAST setup, JMS producers and consumers can simply use `createQueue("orders.queue")`. FQQN becomes necessary when **the queue name differs from the address**, when selecting one exact queue among several, or when administration needs explicit separation of subscription queues.

Using FQQN everywhere unnecessarily creates coupling to internal queue names. If operations renames a queue/subscription, every client using the corresponding FQQN must be updated.

## 6. Filtering and security with FQQN

### 6.1. Consumer selector vs. queue filter

Suppose `billing.events` should only store messages with JMS property `region='HN'`. You can configure a queue filter:

```xml
<addresses>
    <address name="orders.filtered">
        <multicast>
            <queue name="billing.hn">
                <filter string="region = 'HN'"/>
            </queue>
            <queue name="analytics.all"/>
        </multicast>
    </address>
</addresses>
```

When a message is sent to **address** `orders.filtered`:

- `billing.hn` receives only messages with matching `region` property.
- `analytics.all` receives all messages eligible for routing.
- Consumers can directly target `orders.filtered::billing.hn`.

**Queue filter** decides whether a message is routed into the queue. **Consumer selector** filters when a consumer picks messages already inside the queue. These are two different layers; FQQN is a **queue identifier**, not a filter expression.

With direct FQQN send, **queue filters still apply per broker/version behavior**. Do not treat direct queue sending as a way to bypass queue filter/authorization rules; test rejected/unrouted messages and unrouted metrics on your deployed version.

### 6.2. Queue-specific `consume` authorization

Artemis supports FQQN in `security-setting` to restrict who may **consume** each queue under an address. Snippet **inside the `<security-settings>` section** of `broker.xml`:

```xml
<security-settings>
    <security-setting match="orders.events">
        <permission type="send" roles="eventPublisher"/>
    </security-setting>

    <security-setting match="orders.events::billing.events">
        <permission type="consume" roles="billingWorker"/>
    </security-setting>

    <security-setting match="orders.events::analytics.events">
        <permission type="consume" roles="analyticsWorker"/>
    </security-setting>
</security-settings>
```

Roles are **illustrative** and must be defined in actual authentication/authorization config. When adding to a running broker, merge with existing security-settings and check permissions like `browse`, `createDurableQueue`, `deleteDurableQueue` if needed. The example assumes queues are statically created, so consumers typically do not need queue creation permissions.

**Easily overlooked security boundary:** A user with `send` permission on **address** `orders.events` can send a message normally to the address and have the broker route it to all matching multicast queues. A `send` permission placed specifically on `orders.events::billing.events` **does not** prevent messages sent to the shared address from reaching billing. Audit **address send permission** and **per-queue consume permission** as two distinct policies.

If you want to allow a producer to **send directly via FQQN**, configure corresponding `send` permission on that FQQN. For example, role `eventPublisher` in the snippet above has send permission on the address; that **does not automatically grant** the `direct-billing` producer permission to send to the FQQN. Therefore, apply the security fragment **after testing basic send/receive**, then add targeted permission rules and test explicitly.

**Note:** Wildcard matching does not work with FQQN according to Artemis security documentation; FQQN syntax is designed to match a specific queue. Do not use `orders.events::*` as a generic ACL policy expecting the broker to interpret it as a queue wildcard.

## 7. Common issues when using `address::queue`

| Symptom | Possible cause | How to verify and fix |
| --- | --- | --- |
| Consumer using `orders.events` receives unexpected messages | Client targeting address/implicit queue rather than intended queue | Use exact FQQN `orders.events::billing.events` |
| `Queue does not exist` or consumer creation failure | Queue doesn't exist yet, typo, auto-create disabled, or missing permissions | Check Console: queue name, bound address, CONSUME/CREATE permissions |
| Broker fails to start after configuring two queues with same name | Queue names are not unique broker-wide | Rename queues to be unique |
| Published to address yet one queue has no messages | Queue filter mismatch, queue disabled, routing type mismatch, or missing subscription | Inspect routing type, filter, enabled state, queue metrics |
| Direct FQQN send delivers to only one queue | Expected behavior of targeted send | Send to address `orders.events` for MULTICAST fan-out |
| Multiple consumers on same FQQN do not each get a copy | Consumers are competing on **the same queue** | Create separate queues per independent group or use appropriate subscriptions |
| `SecurityException` when consuming FQQN | `consume` role not granted on the FQQN | Verify security-setting matches the exact FQQN |
| Producer can send to address yet FQQN send is denied | `send` permission on address differs from `send` permission on FQQN target | Grant permission at the right level or send to the address if broadcast is intended |
| Consumer sees old messages unrelated to current run | Durable queue still has backlog | Track by eventId, check queue message count, purge only after verifying data |
| Message reprocessed after consumer rollback/crash | Delivery repeated because it was unACKed/uncommitted | Idempotency by business ID, redelivery policy, and DLQ |

### 7.1. Minimal debugging workflow

1. Confirm the **correct broker endpoint and protocol**: `tcp://...` is not a queue name.
2. On the Artemis Console, check **Addresses** and **Queues**, reading exact `Name`, `Address`, and `Routing Type` columns.
3. Compare `address` and `queue` from the admin UI against the FQQN string in code, watching case sensitivity.
4. Check queue filter, `max-consumers`, `enabled`, send/consume permissions, and auto-create.
5. Send one message with a unique `eventId`, inspect enqueue counts on each queue, then consume via FQQN.
6. When a consumer rolls back, track `JMSRedelivered`, delivering count, redelivery, and DLQ rather than assuming routing failed.

**Do not put `::` in the broker URL:** `tcp://127.0.0.1:61616/orders.events::billing.events` is not a standard URI to specify a JMS queue in these examples. The broker URL goes in `ConnectionFactory`, while the FQQN string goes in `createQueue(...)` or the protocol's destination field.

## 8. FQQN does not alter acknowledgment, retries, or DLQ

FQQN only selects the **target queue**. It does not alter processing semantics:

- **ACK:** A consumer reading a message via FQQN still must ACK/commit per JMS session mode. If uncommitted and the connection drops, the broker can redeliver.
- **Transactions:** `JMSContext.SESSION_TRANSACTED` manages only the JMS transaction. If the consumer updates a DB then crashes before `context.commit()`, the message can be redelivered; use eventId/inbox/unique constraints to handle duplicates safely.
- **Redelivery/DLQ:** Failed messages follow the address/queue's policy. No "FQQN-specific DLQ" automatically appears just because clients use `address::queue`; configure dead-letter-address, max-delivery-attempts, and monitor appropriate queues.
- **Routing:** Direct FQQN send is not "replay to all subscribers". To replay to all branches, design replay to the address (and manage duplicates). To rescue a single stuck consumer, consider controlled replay to its exact queue to avoid repeating work in other groups.
- **Persistence:** A durable queue plus `PERSISTENT` producer and proper broker storage recovers backlog across restarts per configured guarantees; FQQN itself does not make messages more durable.

For example, a payment consumer updates the DB, then JMS `commit()` fails due to a dropped connection. When the broker redelivers the message on `orders.events::billing.events`, the consumer must check `eventId` to see the record was already processed before repeating side effects.

## 9. Practice exercises

### Exercise A — Distinguishing address and FQQN

The broker declares:

```xml
<addresses>
    <address name="report.events">
        <multicast>
            <queue name="report.audit"/>
            <queue name="report.search"/>
        </multicast>
    </address>
</addresses>
```

**Task:** Write the destination string for (1) a producer sending so **both** queues receive a message, (2) a consumer pulling only `report.audit`, and (3) a producer sending directly to `report.search`. Explain why (3) does not give audit an extra copy.

**Guided answer:** (1) `report.events` as a Topic/multicast sender; (2) `report.events::report.audit`; (3) `report.events::report.search` with a client/broker supporting direct FQQN send.

### Exercise B — Two consumers on one FQQN

Start two workers with `session.createQueue("orders.events::billing.events")`, then send 10 messages to `orders.events`.

**Task:** Will each worker necessarily receive all 10 messages? What must change so two independent processing groups both receive all 10 messages?

**Guided answer:** No. The two workers compete on **one** queue, so how many each gets depends on dispatch/prefetch and ACK speed. For each group to receive a copy of every event, create **two separate multicast queues** and point each group at its own FQQN.

### Exercise C — Consumer cannot read queue

The application uses `orders.events::billing.events` while the broker has queue `billing-events` under address `orders.events` with auto-create disabled.

**Task:** Identify the cause and fix **one side** in a controlled manner. Should auto-create be turned on as a quick fix in production?

**Guided answer:** Queue name mismatch; update the client to `orders.events::billing-events` or update the broker and migrate queues cleanly. Enabling auto-create can mask config mistakes and create unintended resources.

### Exercise D — Per-queue consume security

Two roles `billingWorker`, `analyticsWorker`. Under one multicast address, each role may only consume its own queue. Producer uses role `eventPublisher` and sends to the address.

**Task:** Write the FQQN `security-setting` rules for `consume`. Explain why address-level send permission can still route messages to both queues.

**Guided answer:** Use `match="orders.events::billing.events"` for billing and `match="orders.events::analytics.events"` for analytics; sending to `orders.events` is authorized at the address level and routed via multicast.

### Exercise E — Direct send then compare backlogs

Run modes `publish`, `billing`, `analytics`, then `direct-billing`, and run both queue consumers again. Record `eventId`, enqueue/dequeue counts, and timeout outcomes.

**Task:** Prove the difference between sending to an address and sending to an FQQN. If analytics still receives a message after `direct-billing`, list three possibilities to rule out first.

**Guided answer:** First publishing to the multicast address puts a copy in each queue; direct-billing only enters billing. If analytics receives one, check stale backlog, another producer, and routing rules outside the demo (bridge/divert/mirror).

## 10. References and version limits

1. Apache ActiveMQ Artemis — [Address Model, Fully Qualified Queue Names](https://artemis.apache.org/components/artemis/documentation/latest/address-model.html): `address::queue` syntax, unique queue names, multicast queue configuration, and avoiding `::` in names.
2. Apache ActiveMQ Artemis — [Using JMS or Jakarta Messaging](https://artemis.apache.org/components/artemis/documentation/latest/using-jms.html): `ConnectionFactory`, `createQueue`/`createTopic`, creating JMS resources without JNDI.
3. Apache ActiveMQ Artemis — [Authentication & Authorization](https://artemis.apache.org/components/artemis/documentation/latest/security.html): FQQN `consume` permissions, limits of `send` permissions at address/FQQN, and wildcards.
4. Apache ActiveMQ Artemis — [Version History](https://artemis.apache.org/components/artemis/documentation/latest/versions.html): Artemis 2.7.0 added producer FQQN support and version-by-version changes.
5. Apache ActiveMQ Artemis — [Address Model, Queue Filters](https://artemis.apache.org/components/artemis/documentation/latest/address-model.html#how-to-filter-messages): distinguishing queue filters from consumer filters.
6. Apache ActiveMQ Artemis — [Migration: Virtual Topics](https://artemis.apache.org/components/artemis/migration-documentation/VirtualTopics.html): using FQQN to access subscription queues directly when migrating virtual topic patterns from Classic.

> **Technical conclusion:** Use **`address`** when you want the broker to route via ANYCAST/MULTICAST; use **`address::queue`** when targeting **one exact queue bound to an address**. FQQN is especially helpful for durable subscription queues and per-group consume authorization. For a reliable system, always verify actual queue names, routing types, permissions, filters, and ACK/transaction boundaries; FQQN does not replace those mechanisms.

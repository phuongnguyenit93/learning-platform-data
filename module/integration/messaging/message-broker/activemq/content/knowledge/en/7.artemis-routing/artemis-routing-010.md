# Ring queues, last-value queues, and non-destructive queues: purpose and limits

> **Chapter:** Artemis Routing  
> **Scope:** Apache ActiveMQ **Artemis**, focusing on message retention, replacement, and consumption behavior **inside a queue**. Examples use an Artemis broker with one `ANYCAST` address per queue and a Java/Jakarta Messaging client. These attributes are not ActiveMQ Classic configuration syntax.

In Artemis, after the broker routes a message into a queue, three settings—**`ring-size`**, **`last-value-key`**, and **`non-destructive`**—determine what happens to messages sitting inside that queue:

- **Ring queue:** retains only a window of newer messages; when the count limit is exceeded, older messages can be evicted.
- **Last-value queue (LVQ):** keeps the latest version **per key**; older pending versions sharing the same key can be replaced.
- **Non-destructive queue:** a consumer receiving/acknowledging a message does not delete it from the queue; the message can be read again while retained.

These three mechanisms serve **different goals**. Ring and LVQ intentionally trade away old data to prioritize fresh data. Non-destructive changes message deletion rules on consumption. All three require careful scrutiny if business logic demands processing **every message exactly and completely**.

## 1. An example clarifying the differences

Suppose the broker receives six temperature readings from the same device `sensor-17`:

```text
Time:         t1   t2   t3   t4   t5   t6
Temperature:  21   22   23   24   25   26
```

Under illustrative conditions with **no consumers**, no TTL/expiry, an initially empty queue, and all messages already enqueued:

| Queue type | Retention rule | Expected messages remaining |
|---|---|---|
| Regular queue | Retains unconsumed messages per general policy. | `21, 22, 23, 24, 25, 26` |
| Ring, `ring-size=3` | When space is needed for new messages, evicts oldest evictable messages. | `24, 25, 26` |
| LVQ, key `sensorId=sensor-17` | New values with the same key replace older undelivered/unprocessed versions. | `26` |
| Non-destructive | Even after a consumer receives and acks, messages remain. | Before reading: all six; after one read/ack pass, messages stay retained unless removed by another mechanism. |

For ring and LVQ, the table describes steady state in a simple test, **not a guarantee that queue depth in all live in-flight/paging states always equals those exact numbers**. Messages currently delivered to consumers, messages in transactions, and broker policies can affect live observations.

```mermaid
flowchart TD
    P["Producer: new value"] --> A["Artemis address<br/>ANYCAST"]
    A --> D{"Queue configuration?"}
    D -->|"ring-size"| R["Keep window of N newest messages<br/>may evict older ones"]
    D -->|"last-value-key"| L["Keep latest version<br/>per key"]
    D -->|"non-destructive"| N["Ack does not delete message<br/>kept for further reads"]
    R --> C["Consumer / QueueBrowser"]
    L --> C
    N --> C
```

Point to remember at the routing layer: **`ANYCAST`/`MULTICAST` decides which queues receive a copy of a message; the three attributes above govern *each queue's internal behavior after receiving*.** A `MULTICAST` address can route to multiple queues, each applying its own policy. This lab uses `ANYCAST` to keep verification straightforward.

## 2. Ring queue: window of most recent messages

### 2.1. Mechanism

The `ring-size` attribute sets the number of messages retained in circular fashion. For instance, `ring-size="3"` on `lab.telemetry.recent`: whenever a new message arrives and the queue must make room, the broker can drop the oldest message in favor of newer ones. A value of `-1` normally means **no ring-size cap**; verify the default configuration of your running Artemis release.

Ring queues suit data where only a **recent window** matters, without needing full history processed:

- Recent activity feeds in an operations dashboard.
- Sampled telemetry records for quick debugging.
- A list of the last few events for a status screen.
- Short-term storage answering "what were the last N events?".

**Unsuitable** for payment command queues, invoicing, inventory fulfillment, or any workload where every message must be processed once by business logic. An old message evicted by a ring to make room does not mean a consumer successfully processed it.

### 2.2. Ring is neither backpressure nor DLQ

Three mechanisms that are easily confused:

| Mechanism | Why a message disappears/moves | Meaning |
|---|---|---|
| **Ring eviction** | New message arrives when the bounded window is full. | Deliberately drops old data to keep fresh data. |
| **Expiry/TTL** | Message lifetime expired. | Message is no longer valid by age; may route to expiry address. |
| **Redelivery/DLQ** | Processing failed enough times or hit error policy. | Isolates a failing message for review/reprocessing. |

A ring **does not guarantee** evicted messages go to DLQ, because eviction is not a normal "delivery failure". If auditing evicted messages is required, design an explicit recording mechanism rather than expecting default DLQ behavior.

`ring-size` bounds by **message count**, not byte size or time. A ring of 1,000 large messages can still consume substantial memory and disk; continue applying resource limits, paging, and expiry appropriately.

### 2.3. Observation limits with concurrent consumers

In a simple zero-consumer setup, sending 1…6 and browsing with `ring-size=3` typically shows 4…6. Yet in a system with active consumers:

- Messages **currently being delivered** or inside transactions may not be evictable like ordinary pending messages.
- Some older messages may already have reached a consumer before newer ones arrived; the ring cannot "undo" side effects a consumer already executed.
- Slow consumers can miss messages when write rates outpace reads; that is intended ring behavior, not missing acks.
- Console counts may include or separate **pending**, **delivering**, and **scheduled** depending on metric display.

Therefore, **do not treat `ring-size` as an exact contract on unprocessed count at every instant**. It is a data-window retention policy.

## 3. Last-value queue: keeping the latest state per key

### 3.1. Replacement mechanism

An LVQ relies on the configuration attribute `last-value-key`. Suppose queue `lab.prices.latest` is configured with `last-value-key="symbol"`. A producer sends messages carrying property `symbol`:

| Send order | `symbol` | `price` | LVQ state with no consumers |
|---|---|---|---|
| 1 | `AAPL` | `190.0` | AAPL=190.0 |
| 2 | `MSFT` | `420.0` | AAPL=190.0, MSFT=420.0 |
| 3 | `AAPL` | `191.5` | AAPL=191.5, MSFT=420.0 |
| 4 | `NVDA` | `115.0` | AAPL=191.5, MSFT=420.0, NVDA=115.0 |
| 5 | `MSFT` | `421.0` | AAPL=191.5, MSFT=421.0, NVDA=115.0 |

For each selected key, the broker keeps **the latest version** among eligible replaceable messages. With no consumers attached, steady state normally holds one message per key. This is **key-based compaction at the queue level**, not group-by aggregation, summing, or price history storage.

A property acts as the key only when **the message actually carries the exact property name configured on the queue**, for example:

```java
TextMessage value = session.createTextMessage("price=191.5");
value.setStringProperty("symbol", "AAPL");
producer.send(value);
```

If configuration expects `symbol` yet the producer sets `assetId`, the broker will not guess they mean the same thing. Messages **missing the key property** do not participate in key-based replacement and can queue up under normal rules.

### 3.2. LVQ does not guarantee consumers see only the final value

Suppose consumer A already received `AAPL=190.0` and is updating a cache. Meanwhile, a publisher sends `AAPL=191.5`. LVQ can discard the old **pending** copy, yet cannot undo application A having already received and started processing 190.0. With multiple concurrent consumers, old and new versions can even be processed overlapping in time.

If an application needs "state never moves backward", attach a per-entity **sequence/version**:

```json
{
  "symbol": "AAPL",
  "version": 2048,
  "price": 191.5,
  "observedAt": "2026-11-17T07:00:00Z"
}
```

Consumers update state only when the new `version` is greater than the stored version. This is critical when there are multiple producers, reconnects, redeliveries, or unsynchronized clocks. `last-value-key` **does not enforce business monotonicity**; the broker generally treats the later-arriving message as newer even if its payload carries an older timestamp or version.

### 3.3. When should and shouldn't LVQ be used?

**Good fit:** Current stock price by `symbol`, latest configuration by `deviceId`, latest temperature by `sensorId`, latest vehicle location by `vehicleId` — i.e., consumers only need *current state*.

**Poor fit:** Financial transaction streams requiring billing, audit events, state transitions that must execute completely in order, or pipelines where every update triggers side effects. If skipping an intermediate version loses business integrity, LVQ is the wrong tool.

LVQ retains only the latest copy **within that specific queue**; if a multicast address feeds multiple subscription queues, each queue enforces its own rules. It does not guarantee a single global snapshot system-wide, nor synchronize state with external databases.

## 4. Non-destructive queue: reading without deleting on ack

### 4.1. Difference at the acknowledgment step

In a regular queue, once a consumer receives and successfully acks/commits a message, the message reference can be removed from the queue. With `non-destructive="true"`, **acknowledgment does not delete the message merely because a consumer read it**. Data stays retained for subsequent reads or other consumers to access.

```mermaid
sequenceDiagram
    participant P as Producer
    participant Q as Non-destructive queue
    participant C1 as Consumer A
    participant C2 as Consumer B
    P->>Q: send M1
    Q->>C1: deliver M1
    C1-->>Q: acknowledge M1
    Note over Q: M1 remains retained
    C2->>Q: create consumer / read
    Q->>C2: can deliver M1
    Note over Q: Retention lifecycle governed by other policies
```

Retaining messages **does not mean** the same connected consumer gets stuck receiving M1 in an infinite loop. The broker manages consumer delivery/cursor state; a new consumer or a fresh read pass can view retained messages again. Do not assume "every consumer gets exactly one pass" without checking behavior for your exact client type, filters, and broker version.

**Practical uses:**

- Maintaining a set of messages as a **replayable snapshot** for newly starting consumers.
- Holding the latest configuration in a queue so newly booted services receive it immediately.
- Combining with LVQ or ring to keep **a bounded number of recent states/events** available to reread.

### 4.2. Non-destructive is not a topic or an event log

Non-destructive changes only **a single queue's message-deletion behavior**. It does not:

- Turn an `ANYCAST` address into `MULTICAST`.
- Create isolated durable subscriptions per service.
- Provide offsets, partitions, or time-range replay tools like an event streaming platform.
- Guarantee all consumers see the exact same message set across arbitrary contention, selectors, and reconnect states.

When you need reliable fan-out with independent backlogs/acks for Billing and Audit, the standard model remains a **multicast address with separate queues/subscriptions**. Non-destructive queues can serve snapshot-rereading patterns, yet do not replace independent backlog ownership between two services.

### 4.3. Storage limits

In a pure non-destructive queue, acking **never frees message references** the way a regular queue does. If producers keep sending without an eviction mechanism, backlog grows unboundedly, increasing journal/page-store footprint, memory, browse time, and recovery cost.

Design an explicit retention policy: **ring-size**, **last-value-key**, TTL/expiry, controlled cleanup jobs, or another suitable arrangement. Using non-destructive on a command queue whose items should disappear once done obscures "pending work" and risks unintended re-reads.

## 5. Direct comparison and combining attributes

| Attribute | Ring queue | Last-value queue | Non-destructive queue |
|---|---|---|---|
| Problem solved | Need to keep the **N most recent messages**? | Need to keep the **latest version per key**? | Need to **reread after ack**? |
| Core configuration | `ring-size="N"` | `last-value-key="propertyName"` | `non-destructive="true"` |
| Eviction condition | When the ring is full and a new message needs space. | When a newer version with the same key arrives, for replaceable messages. | Ack **does not** remove messages; another mechanism is needed to delete. |
| Capacity bound | By message count in the window, with in-flight exceptions. | By number of retained keys **plus keyless messages and special states**. | Does not bound count by itself. |
| Best fit | Recent activity, telemetry windows. | Current state per device/symbol. | Snapshots for new consumers, rereadable reference data. |
| Primary risk | Losing unprocessed work evicted by the ring. | Losing intermediate updates; races with active consumers. | Unbounded backlog growth, consumers re-reading stale data. |

### How can they be combined?

1. **Ring + non-destructive:** Keeps up to a window of newer messages and allows multiple read passes over that window. Suits "last 20 activities" panels. Still, test live counts under in-flight/paging states and check how many messages clients actually receive.
2. **LVQ + non-destructive:** Builds a **keyed current-state store**. New consumers can read the latest value for every retained key; one consumer acking does not wipe that value. This is a particularly useful combination.
3. **Ring + LVQ:** Enforces both a window cap and per-key replacement; helpful when keeping latest states while capping total keys/messages. Remember a ring can evict **even the last value of an infrequently updated key** if other keys keep arriving.
4. **All three:** Possible intentionally for a short-lived snapshot, yet each eviction rule constrains what stays; never assume "last value for all keys" remains forever if `ring-size` is smaller than the key count.

**Selection principle:** First decide which data **is allowed to be lost**; next decide which data **needs to be reread**; only then choose queue configuration. For command queues handling money or orders, typically avoid both ring and LVQ if every message carries a mandatory side effect.

## 6. Artemis broker configuration: four queues to isolate each behavior

Examples target **a created and running Artemis broker instance**. In standard Artemis installations, the runtime config file is `<instance>/etc/broker.xml`. Verify the exact instance and path before editing; **this is not Classic's `conf/activemq.xml`**.

In `broker.xml`, locate `<addresses>` inside the broker's core configuration and **add the addresses below inside it**. Do not create a duplicate `<addresses>` block and do not copy the whole `<configuration>` tree just to add a snippet:

```xml
<!-- Example child elements placed inside <addresses> of broker.xml -->
<address name="lab.telemetry.recent">
   <anycast>
      <queue name="lab.telemetry.recent"
             durable="true"
             ring-size="3"/>
   </anycast>
</address>

<address name="lab.prices.latest">
   <anycast>
      <queue name="lab.prices.latest"
             durable="true"
             last-value-key="symbol"/>
   </anycast>
</address>

<address name="lab.audit.replay">
   <anycast>
      <queue name="lab.audit.replay"
             durable="true"
             non-destructive="true"/>
   </anycast>
</address>

<!-- Combined example: latest state remains rereadable -->
<address name="lab.state.snapshot">
   <anycast>
      <queue name="lab.state.snapshot"
             durable="true"
             last-value-key="symbol"
             non-destructive="true"/>
   </anycast>
</address>
```

**Configuration notes:**

- `durable="true"` here is a **queue binding** attribute. It does not turn `NON_PERSISTENT` messages into persistent ones, nor keep messages forever past TTL/expiry.
- `ring-size`, `last-value-key`, and `non-destructive` apply at the **queue level**, not as optional properties a JMS producer can toggle broker-wide.
- `ANYCAST` keeps the lab simple: each address has one matching queue. Under `MULTICAST`, consider which queues are created and bound to the address; policies still belong to each queue.
- These queues are declared **statically** to prevent auto-create from spawning regular queues before special settings apply. If a queue with the same name already exists with different attributes, editing XML alone may not convert the live queue immediately; check actual bindings in console/management.
- After editing `broker.xml`, stop and restart **the lab instance** using the environment's supported workflow; do not assume all queue attributes hot-reload. If startup fails, inspect logs and your broker's XML schema version.

### 6.1. When you prefer not to declare every queue statically

Artemis also supports defaults in `<address-settings>` for subsequently created queues, such as `default-ring-size`, `default-last-value-key`, and `default-non-destructive` (depending on broker version). However, **address-setting defaults** differ from **effective runtime attributes of an existing queue**; changing defaults does not guarantee existing queues convert modes.

In a lab requiring reproducible results, declaring each queue explicitly as shown and inspecting runtime attributes is easier to control than applying a broad wildcard pattern across multiple destinations.

### 6.2. Avoid mixing experiments

Each queue in the example has a focused observation goal:

| Queue | Special configuration | What to observe |
|---|---|---|
| `lab.telemetry.recent` | `ring-size=3` | After six sends with no consumers, a window of three recent messages remains. |
| `lab.prices.latest` | `last-value-key=symbol` | Two price updates with the same `symbol` collapse to the newer one. |
| `lab.audit.replay` | `non-destructive=true` | A message just acked by a consumer can still be browsed/reread. |
| `lab.state.snapshot` | `last-value-key=symbol` and `non-destructive=true` | Latest value per symbol stays available for new consumers to read. |

Queue names here are chosen strictly for learning environments. Never apply data-eviction mechanisms directly to existing business queues; changing queue modes can affect previously stored messages.

## 7. Java/JMS: sending messages and inspecting queue state without distorting results

To illustrate modern Artemis accurately, use **Jakarta Messaging** with artifact `artemis-jakarta-client`; the example illustrates an **Artemis 2.38.0** release, JDK 17, and Maven 3.x. In real deployments, select a client line compatible with your broker and check Java requirements for that release. For older Artemis clients using `javax.jms`, align both dependency and all imports to that namespace.

Use JMS `QueueBrowser` to inspect messages **without consuming/acking**. This matters: testing `ring-size` with a normal consumer would remove messages from the queue and skew measurements.

### 7.1. Maven

Minimal `pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>lab.artemis</groupId>
  <artifactId>queue-modes-lab</artifactId>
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

Create `src/main/java/lab/ArtemisQueueModesLab.java`. The program provides explicit subcommands so data is not accidentally acked while inspecting ring or LVQ. Username/password can be supplied via environment variables when broker security is enabled; never hardcode credentials.

### 7.2. Java program

```java
package lab;

import java.util.Enumeration;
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

public final class ArtemisQueueModesLab {
    private static final String RING = "lab.telemetry.recent";
    private static final String LVQ = "lab.prices.latest";
    private static final String ND = "lab.audit.replay";
    private static final String SNAPSHOT = "lab.state.snapshot";

    private ArtemisQueueModesLab() { }

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                "Choose send-ring | send-lvq | send-nd | send-snapshot "
                + "| browse-ring | browse-lvq | browse-nd "
                + "| browse-snapshot | ack-nd");
        }

        String url = System.getenv("ARTEMIS_BROKER_URL");
        if (url == null || url.isBlank()) {
            url = "tcp://127.0.0.1:61616";
        }

        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(url);
        String user = System.getenv("ARTEMIS_USER");
        String password = System.getenv("ARTEMIS_PASSWORD");

        Connection connection = null;
        try {
            connection = (user == null || user.isBlank())
                    ? factory.createConnection()
                    : factory.createConnection(user, password);
            Session session = connection.createSession(
                    false, Session.CLIENT_ACKNOWLEDGE);
            try {
                // Start even for QueueBrowser so connection is ready
                // for observation/receiving flows.
                connection.start();
                String command = args[0];
                switch (command) {
                    case "send-ring":
                        sendRing(session);
                        break;
                    case "send-lvq":
                        sendLastValues(session, LVQ);
                        break;
                    case "send-nd":
                        sendNonDestructive(session);
                        break;
                    case "send-snapshot":
                        sendLastValues(session, SNAPSHOT);
                        break;
                    case "browse-ring":
                        browse(session, RING);
                        break;
                    case "browse-lvq":
                        browse(session, LVQ);
                        break;
                    case "browse-nd":
                        browse(session, ND);
                        break;
                    case "browse-snapshot":
                        browse(session, SNAPSHOT);
                        break;
                    case "ack-nd":
                        acknowledgeOneNonDestructive(session);
                        break;
                    default:
                        throw new IllegalArgumentException(
                            "Invalid mode: " + command);
                }
            } finally {
                session.close();
            }
        } finally {
            if (connection != null) {
                connection.close();
            }
        }
    }

    private static void sendRing(Session session) throws JMSException {
        Queue queue = session.createQueue(RING);
        MessageProducer producer = session.createProducer(queue);
        producer.setDeliveryMode(DeliveryMode.PERSISTENT);
        try {
            for (int i = 1; i <= 6; i++) {
                TextMessage message = session.createTextMessage(
                        "sensor-17 reading #" + i);
                producer.send(message);
                System.out.println("SENT ring #" + i);
            }
        } finally {
            producer.close();
        }
    }

    private static void sendLastValues(
            Session session, String queueName) throws JMSException {
        Queue queue = session.createQueue(queueName);
        MessageProducer producer = session.createProducer(queue);
        producer.setDeliveryMode(DeliveryMode.PERSISTENT);
        try {
            sendPrice(session, producer, "AAPL", 190.0);
            sendPrice(session, producer, "MSFT", 420.0);
            sendPrice(session, producer, "AAPL", 191.5);
            sendPrice(session, producer, "NVDA", 115.0);
            sendPrice(session, producer, "MSFT", 421.0);
        } finally {
            producer.close();
        }
    }

    private static void sendPrice(
            Session session, MessageProducer producer,
            String symbol, double price) throws JMSException {
        TextMessage message = session.createTextMessage(
                symbol + "=" + price);
        // Must match last-value-key="symbol" in broker.xml.
        message.setStringProperty("symbol", symbol);
        producer.send(message);
        System.out.println("SENT " + message.getText());
    }

    private static void sendNonDestructive(Session session)
            throws JMSException {
        Queue queue = session.createQueue(ND);
        MessageProducer producer = session.createProducer(queue);
        producer.setDeliveryMode(DeliveryMode.PERSISTENT);
        try {
            for (int i = 1; i <= 3; i++) {
                TextMessage message = session.createTextMessage(
                        "audit-sample-" + i);
                producer.send(message);
                System.out.println("SENT " + message.getText());
            }
        } finally {
            producer.close();
        }
    }

    private static void browse(Session session, String queueName)
            throws JMSException {
        Queue queue = session.createQueue(queueName);
        QueueBrowser browser = session.createBrowser(queue);
        int count = 0;
        try {
            Enumeration<?> messages = browser.getEnumeration();
            while (messages.hasMoreElements()) {
                Message message = (Message) messages.nextElement();
                String body = message instanceof TextMessage
                        ? ((TextMessage) message).getText()
                        : "<not TextMessage>";
                count++;
                System.out.println("[" + count + "] " + body
                        + " | symbol=" + message.getStringProperty("symbol")
                        + " | id=" + message.getJMSMessageID());
            }
        } finally {
            browser.close();
        }
        System.out.println("BROWSED " + queueName + ": " + count);
    }

    private static void acknowledgeOneNonDestructive(Session session)
            throws JMSException {
        Queue queue = session.createQueue(ND);
        MessageConsumer consumer = session.createConsumer(queue);
        String consumedId;
        try {
            Message message = consumer.receive(5000);
            if (message == null) {
                throw new IllegalStateException(
                        "Queue empty or message not received");
            }
            consumedId = message.getJMSMessageID();
            String body = message instanceof TextMessage
                    ? ((TextMessage) message).getText()
                    : "<not TextMessage>";
            System.out.println("RECEIVED: " + body
                    + " | id=" + consumedId);
            message.acknowledge();
            System.out.println("ACKED message " + consumedId);
        } finally {
            consumer.close();
        }

        // After ack, verify whether the message remains in the queue.
        QueueBrowser browser = session.createBrowser(queue);
        boolean retained = false;
        try {
            Enumeration<?> messages = browser.getEnumeration();
            while (messages.hasMoreElements()) {
                Message message = (Message) messages.nextElement();
                if (consumedId.equals(message.getJMSMessageID())) {
                    retained = true;
                    break;
                }
            }
        } finally {
            browser.close();
        }
        System.out.println("RETAINED_AFTER_ACK=" + retained);
    }
}
```

**Technical details to note in the code:**

- Factory is **`org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory`**, distinct from Classic's factory; the JMS package is **`jakarta.jms`** matching the illustrative dependency.
- `Session.createQueue(name)` creates a client-side destination object; it **does not enable ring/LVQ/non-destructive**. Those attributes are declared on the broker.
- `message.setStringProperty("symbol", symbol)` is essential for the LVQ test; without it, the broker has no replacement key.
- `DeliveryMode.PERSISTENT` is used consistently so queue-type tests are not mixed with crash-loss tests. This mode does not prevent the broker from evicting/replacing messages under ring/LVQ policies.
- `QueueBrowser` iterates over observable messages without acking. Browsing does not guarantee an immutable snapshot under concurrent sends/receives, nor does it make a regular queue non-destructive.
- `ack-nd` receives and acks **one** message with `CLIENT_ACKNOWLEDGE` and then searches for **that exact `JMSMessageID`** via the browser. That experiment is sharper than checking total "queue count", which could be skewed by earlier test runs.
- The program is not built for throughput tests, HA benchmarks, or multi-hundred-consumer race testing; lab conclusions assume no outside workload is interfering on the broker.

## 8. Running the three tests and explaining results

Run each command below from the Maven directory containing `pom.xml`, with the Artemis broker having loaded Section 6's configuration. Double quotes around `-D` arguments make it work in PowerShell as well as Bash.

**Preconditions before testing:** Use dedicated lab queues with no competing consumers, no short TTLs, and no scheduled cleanup jobs. If a queue holds leftover data from previous attempts, use the console/management to **inspect and clean only the lab queues you own**, or pick fresh lab names and update broker/client in sync. Never purge shared destinations.

### 8.1. Ring test: send 6, keep window of 3

Send:

```bash
mvn -q compile exec:java "-Dexec.mainClass=lab.ArtemisQueueModesLab" "-Dexec.args=send-ring"
```

Inspect the queue via browser:

```bash
mvn -q compile exec:java "-Dexec.mainClass=lab.ArtemisQueueModesLab" "-Dexec.args=browse-ring"
```

Expected output starting from an empty queue with no consumers:

```text
SENT ring #1
SENT ring #2
...
SENT ring #6

[1] sensor-17 reading #4 | symbol=null | id=ID:...
[2] sensor-17 reading #5 | symbol=null | id=ID:...
[3] sensor-17 reading #6 | symbol=null | id=ID:...
BROWSED lab.telemetry.recent: 3
```

**Explanation:** `#1`–`#3` were evicted from the window as newer messages arrived. `DeliveryMode.PERSISTENT` does not stop the broker from evicting messages per `ring-size`, because that is an **intentional retention policy**. If more than three messages still appear, check whether the runtime queue truly has `ring-size=3`, whether messages are in-flight/scheduled, and exact broker version behavior. If only one or two appear, check for other consumers, expiry, selectors, or sending code.

**Control check:** If you send all six messages to a **regular queue** without ring and with no consumers, all six usually remain. The difference comes from queue attributes, not from `producer.send()`.

### 8.2. LVQ test: two stock tickers updated multiple times

Send in sequence:

```bash
mvn -q compile exec:java "-Dexec.mainClass=lab.ArtemisQueueModesLab" "-Dexec.args=send-lvq"
```

Browse:

```bash
mvn -q compile exec:java "-Dexec.mainClass=lab.ArtemisQueueModesLab" "-Dexec.args=browse-lvq"
```

Starting from an empty queue with no consumers, the expected steady state is **three entries**:

```text
AAPL=191.5 | symbol=AAPL
MSFT=421.0 | symbol=MSFT
NVDA=115.0 | symbol=NVDA
```

Browser display order may differ from the table above: do not assume an LVQ always preserves the original queue position of the first message for a key in all cases. The key result is that **AAPL=190.0** and **MSFT=420.0** are no longer pending under test conditions because newer updates carrying the same `symbol` property replaced them.

If all five messages appear, check:

1. Does the runtime queue actually have `last-value-key="symbol"`, or was it auto-created as a regular queue?
2. Did the producer set the **String property** `symbol` on every message, or only embed the ticker inside the body?
3. Are you browsing a different queue than configured, or does the queue hold keyless leftovers from an earlier run?
4. Are old messages delivering/in-flight or undergoing concurrent delivery?

**Follow-up boundary test:** Send two messages with bodies `AAPL=100` and `AAPL=101` **without the `symbol` property**. They are not compacted under key `AAPL` just because the body looks like a price record. LVQ does not parse bodies.

### 8.3. Non-destructive test: ack then verify message remains

Send three messages to the non-destructive queue:

```bash
mvn -q compile exec:java "-Dexec.mainClass=lab.ArtemisQueueModesLab" "-Dexec.args=send-nd"
```

View state before ack:

```bash
mvn -q compile exec:java "-Dexec.mainClass=lab.ArtemisQueueModesLab" "-Dexec.args=browse-nd"
```

Then receive and ack **one** message:

```bash
mvn -q compile exec:java "-Dexec.mainClass=lab.ArtemisQueueModesLab" "-Dexec.args=ack-nd"
```

Illustrative output:

```text
RECEIVED: audit-sample-1 | id=ID:...
ACKED message ID:...
RETAINED_AFTER_ACK=true
```

Run `browse-nd` again. The newly acked message still appears because `non-destructive=true`. The demo compares **`JMSMessageID`** to avoid false positives from another message with identical body text.

To see the contrast clearly, repeat the same steps on an owned **regular queue** in the lab: after a valid ack, the consumed message normally disappears from browse output. If `RETAINED_AFTER_ACK=false` on the non-destructive queue, check runtime queue attributes, expiry/ring policies, admin deletion, or whether you connected to the wrong broker. This test is valid only when no concurrent deletion mechanism is running.

### 8.4. LVQ + non-destructive test: snapshot for new services

Use queue `lab.state.snapshot` carrying both attributes:

```bash
mvn -q compile exec:java "-Dexec.mainClass=lab.ArtemisQueueModesLab" "-Dexec.args=send-snapshot"
mvn -q compile exec:java "-Dexec.mainClass=lab.ArtemisQueueModesLab" "-Dexec.args=browse-snapshot"
```

Expected steady state is the latest value for each of the three `symbol` keys. When a new service connects to read the current snapshot, the broker can deliver retained messages even if previous consumers already read them. Using `QueueBrowser` in the snippet **does not by itself prove non-destructiveness**, because browsers never delete messages on any queue; non-destructiveness was proved separately by `ack-nd`.

For a stronger test, extend the code following `acknowledgeOneNonDestructive` for `lab.state.snapshot`, ack one record, and browse again for **the same message ID**. Then publish a newer update for `AAPL` to observe that LVQ can replace the old copy even after a consumer acked it. This highlights the difference between "ack doesn't delete" and "immortal message": **a newer update with the same key can still supersede the old one**.

## 9. When to use each mechanism in real designs?

### 9.1. Continuous telemetry streams

A factory has 5,000 sensors, each reporting multiple readings per minute. A dashboard only needs the **current** temperature:

- Choose **LVQ** with `last-value-key="sensorId"` when the requirement is one latest state per sensor.
- Add **non-destructive** if every newly opened dashboard needs to pull the current snapshot immediately instead of waiting for sensors to report again.
- Adding `ring-size=1000` with 5,000 sensors **cannot guarantee** keeping the latest state for every sensor; infrequently updated keys can be evicted. That is a retention trade-off the product owner must approve.
- If **24-hour historical charts** or trend analysis are required, use a proper time-series store; LVQ does not replace a history database.

### 9.2. Recent application activity

An operations UI displays the 30 most recent control commands without reprocessing them:

- **Ring queue, `ring-size=30`** provides a short bounded window.
- Combine with **non-destructive** so operators opening a new tab can view retained messages.
- To retain a **15-minute time window** instead of an exact 30-message count, use TTL/expiry or another store; `ring-size` tracks only **count**.
- If events have audit requirements, write to **a separate fully retained audit branch**; never rely on a ring to prove every action was recorded.

### 9.3. Device control queues

Suppose an app sends `setFanSpeed(10%)`, then `setFanSpeed(20%)`, then `setFanSpeed(30%)`. If the device only needs **the current target state**, LVQ keyed by `deviceId` can skip redundant intermediate state applications.

However, if the commands are `openValve()`, `flushPipeline()`, and `closeValve()` and **all three steps must execute**, LVQ is dangerous because it may drop intermediate commands. Both use the word "command", yet the deciding factor is **whether updates are semantically replaceable**.

### 9.4. Payment events and audit

A payment stream requires every command to be processed, retried, and audited:

- Command execution queue: **regular queue**, persistent delivery, ack/transactions, idempotency, and DLQ.
- Real-time monitoring branch: can use **ring** to show recent events.
- Latest-balance display branch: can use **LVQ** keyed by `accountId`.
- Audit branch: requires **complete event logs** with explicit retention—never use ring or LVQ to drop mandatory events.

This example illustrates that Artemis's three queue modes represent **different data-consumption patterns**; never try to use a single queue for command execution, state caching, and auditing all at once.

## 10. Combining with MULTICAST routing

The three queue attributes still apply when queues are attached to a **MULTICAST** address. This is valuable when one publisher emits events for multiple purposes: **each subscription queue can have its own retention policy**.

Illustrative configuration snippet **replacing a specific address section** of a system, not appended to the four lab queues in Section 6:

```xml
<address name="prices.updates">
  <multicast>
    <!-- Cache latest state; rereadable after ack -->
    <queue name="prices.snapshot"
           durable="true"
           last-value-key="symbol"
           non-destructive="true"/>

    <!-- Complete event stream for the audit service -->
    <queue name="prices.audit"
           durable="true"/>
  </multicast>
</address>
```

A message sent to `prices.updates` with MULTICAST routing can be routed as **a copy into each matching multicast queue**:

- `prices.snapshot` keeps the current value per `symbol` and allows rereading retained messages.
- `prices.audit` is a regular queue; when its consumer is offline, matching messages accumulate backlog until processed/acked, subject to persistence, TTL, policies, and capacity.

This combines **fan-out routing** with **independent retention policies**. There is no reason to turn on LVQ on the audit queue if auditing requires seeing every update.

**Do not confuse:** `non-destructive` on `prices.snapshot` does not cause Artemis to copy messages into `prices.audit`. Multiple copies here come from **MULTICAST routing and two queue bindings**; non-destructive affects only message retention/deletion inside a single queue.

## 11. Verifying from console/management and troubleshooting

For specialized queues, looking solely at **message count** is insufficient. You need to know whether a message is **pending**, **delivering**, replaced/evicted, or already acked while retained due to non-destructive mode.

### 11.1. Facts to reconcile

| Fact | Why check it | Especially useful for |
|---|---|---|
| **Address name, routing type, queue name** | Confirm messages actually reach the observed queue, not an auto-created one | All three. |
| **Runtime `ring-size` attribute** | Verify the broker enforces the intended limit | Ring. |
| **Runtime `last-value-key` attribute** | Verify the property name used for key comparison | LVQ. |
| **Runtime `non-destructive` attribute** | Verify acks are configured not to remove messages | Non-destructive. |
| **Message count / delivering count** | Separate retained messages from messages handed to consumers or in transactions | Ring and LVQ with concurrent consumers. |
| **Message properties and ID** | Verify `symbol` has the right type and distinguish two copies with equal content | LVQ and non-destructive ack tests. |
| **Expiry/TTL, DLQ, paging, address full policy** | Avoid blaming a queue mode for data loss caused by another policy | All three. |
| **Broker logs and storage errors** | Confirm queue initialized from new XML and store is healthy | All three, especially after restarts. |

**Repeatable verification steps:**

1. Record the broker instance name and Java client connection URL.
2. Check runtime queue attributes in the Artemis console/management rather than trusting `broker.xml` snippets alone.
3. Run **one** producer with other consumers offline; browse the queue after sending.
4. When testing non-destructive mode, compare `JMSMessageID` before and after ack, not just total count.
5. For ring and LVQ with active consumers, inspect delivering/in-flight counts before interpreting queue depth.

**Caution with browsers:** JMS `QueueBrowser` does not promise an immutable snapshot while others are sending/receiving. Under concurrency, enumeration may reflect state changing mid-read. The lab pauses producers/consumers before browsing specifically to minimize this skew.

### 11.2. Common error symptoms and causes

| Symptom | Check first |
|---|---|
| Sent six messages yet ring still holds all six | Runtime queue lacks `ring-size`; wrong instance; queue auto-created prior to config; browsing wrong queue; in-flight messages? |
| Ring deleted unprocessed messages | That may be intended ring eviction; verify whether business rules allow dropping old messages. |
| LVQ fails to compact messages with same symbol | Does queue `last-value-key` match the **message property** name and value? Are some messages missing the property? |
| LVQ still shows two versions of same key when consumer runs | Was the older copy delivering/in-flight when the new one arrived? Are multiple consumers/transactions active? |
| LVQ updated price from 191.5 back to 190.0 | Did a slower producer deliver an older business value later? Consumer/DB version checks are needed, not just arrival order. |
| Acked yet message stays in non-destructive queue | **Expected behavior** when `non-destructive=true` and no other policy removes it. |
| Non-destructive message count grows forever | Ack does not delete; retention via ring, LVQ, expiry, or explicit cleanup is required. |
| New consumer fails to read "retained" data | Check whether messages were replaced/evicted/expired, selectors, permissions, bindings, and client cursor/delivery behavior. |
| Edited `broker.xml` yet queue behaves unchanged | Right instance? Did queue pre-exist? Does attribute require recreate/redeploy or restart? |
| Messages lost after broker failure | Check broker persistence, `JMSDeliveryMode`, durable queue, TTL, journal, and storage errors; queue modes do not replace persistence. |

Never "fix a rising count" by purging a non-destructive queue before verifying whether new services rely on it as a snapshot; bulk deletion can wipe state that producers have not republished.

## 12. Design limitations to evaluate before production

### 12.1. Message durability does not shield messages from eviction policies

Throughout the Java examples, the producer sets `DeliveryMode.PERSISTENT`. That requests durable storage per JMS semantics when broker persistence is enabled. However, **persistent does not disable ring eviction, LVQ replacement, TTL, or purge operations**. If a ring queue is used for mandatory commands, persistent messages can still be dropped before processing.

Conversely, `non-destructive=true` does not make `NON_PERSISTENT` messages reliably recoverable across a broker crash. **Retention while the broker is live** and **durability across failures** are two separate requirements.

### 12.2. Ring bounds message count, not business semantics

With `ring-size=100`, one noisy producer could send 100 messages from a single sensor, pushing out the last values of 99 other sensors. A ring does not understand keys or business priority unless paired with additional design. For "one value per sensor", LVQ fits better; for "last 100 system-wide events", a ring fits better.

Additionally, `ring-size` imposes no byte-size limit. The broker still needs resource/paging/disk policies, monitoring of payload sizes, and real send rates.

### 12.3. LVQ is an ingress optimization, not a synchronization lock

With multiple producers, a message arriving later at the broker is not guaranteed to carry a newer business state. A slow publisher or late retry can push an older value into LVQ after a newer one. If "never go backward" is a constraint:

- Attach a monotonically increasing `sequence` or `version` per entity.
- Design ordered emitters or enforce version checks at the consumer/cache/database.
- Allow consumers to ignore non-newer versions and handle redeliveries idempotently.

LVQ helps **reduce pending duplicates per key**, yet cannot replace optimistic locking, compare-and-set, or business-data version arbitration.

### 12.4. Non-destructive queues need lifecycle termination rules

Because ack does not delete, you must answer:

1. **How long** or until what condition are messages retained?
2. Who is authorized to delete or update snapshots?
3. Do new consumers need the entire backlog or only a set of states?
4. When sensitive data is no longer needed, what expiry/purge mechanism ensures it is not kept past policy?
5. How do maintenance, backup, restore, and restarts affect browser/reread times?

Without clear answers, a non-destructive queue can become an unbounded data store that operations struggles to control. For long-term historical data requiring time-based queries, a dedicated database or event store is usually more appropriate.

### 12.5. Be careful changing settings on a queue holding live data

Shrinking `ring-size` below existing backlog, adding `last-value-key`, toggling non-destructive, or changing routing types on a live queue can alter data behavior and requires a migration plan:

1. Inspect runtime attributes alongside message count and delivering count.
2. Explicitly define which messages may be dropped and which must be drained first.
3. Test on an isolated broker instance with realistic simulated data.
4. Roll out using procedures supported by your Artemis version; never assume every XML field updates dynamically without restart/recreation.
5. Monitor queue/consumer behavior afterward and keep a recovery path.

In particular, **deleting and recreating a queue** to apply new config can wipe its backlog. That is never a harmless config tweak.

## 13. Scenario check questions

**1. Orders must execute every step completely, yet ops wants to "reduce backlog" with `ring-size=1000`. Does this make sense?**

No, if all steps are mandatory. When message 1,001 arrives on a full ring, an older unprocessed message can be evicted. Address load via scaling consumers, backpressure, quotas, paging, retry/DLQ, or architectural changes; rings fit only when dropping old records is acceptable.

**2. A stock-price queue has `last-value-key=symbol`. Producer sends body `{"symbol":"AAPL","price":191.5}` without setting JMS property `symbol`. Will it compact automatically?**

No. The broker does not extract keys from JSON bodies by default. You must set JMS property `symbol` (or the equivalent property mechanism in your API) matching queue config.

**3. Two messages AAPL v1 and v2 are sent to an LVQ. Consumer A is processing v1 when v2 arrives. Does LVQ guarantee the database only ends up with v2?**

No. v1 may already have been delivered to the consumer and be causing side effects. Enforce version checks where state is updated so stale data cannot overwrite newer data.

**4. In non-destructive mode, a consumer calls `acknowledge()` successfully yet the console still shows the message. Did the JMS ack fail?**

Not necessarily. The ack succeeded at the delivery layer, while `non-destructive=true` intentionally retains the reference. Check queue configuration and `JMSMessageID` before/after ack.

**5. With 5,000 devices, an LVQ keeps latest state by `deviceId`. Adding `ring-size=500` to save resources—does the system still guarantee a snapshot for every device?**

No. The ring can evict the last value of less-active devices. To guarantee snapshots for all 5,000 devices, provision sufficient retention and consider a dedicated state store.

**6. Producer multicasts an event to two queues: `audit.full` (regular) and `dashboard.recent` (ring). When the ring evicts an event, does it vanish from audit too?**

Not automatically. The two queues have separate message references and retention policies. An event can be evicted from the ring while staying queued for audit if unacked, unexpired, and untouched by other deletion policies.

**7. `QueueBrowser` sees a message after a normal consumer acked. Does that prove the queue is non-destructive?**

Not by itself without matching **the exact `JMSMessageID`** and ruling out producers sending similar messages, a different queue, races, or uncommitted transactions. Check runtime queue attributes and repeat the isolated test from Section 8.3.

## 14. Selection summary

For Artemis:

- **Ring queue** answers "keep **how many** recent messages?" and can evict unconsumed older messages to make room.
- **Last-value queue** answers "keep **which value** per key?" and can replace a pending older copy when a newer copy with the same key arrives.
- **Non-destructive queue** answers "after **reading/acking**, is the message kept?" and requires an explicit retention mechanism to prevent unbounded growth.

All three attributes belong on an **Artemis queue**, independent of **ANYCAST/MULTICAST** routing at the address and independent of producer delivery modes. Choose them based on the data's business semantics: **event window**, **latest state**, or **rereadable snapshot**. When every job must be processed completely or full audit history is needed, use appropriate queues and retention policies instead of applying an eviction mode merely to shrink backlog.

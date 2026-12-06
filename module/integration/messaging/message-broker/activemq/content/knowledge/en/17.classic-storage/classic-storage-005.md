# Message Cursors, Pending Messages, and Temporary Spooling Under Growing Backlogs

> **Chapter:** Classic Storage  
> **Scope:** Apache ActiveMQ **Classic** (not Artemis) in module `INTEGRATION_MESSAGING_MESSAGE_BROKER_ACTIVEMQ`. Focuses on pending cursors, paging backlogs in/out of RAM and temporary store, quota management, and producer flow control.  
> **Expected outcomes:** Distinguish `storeCursor`, `vmQueueCursor`, and `fileQueueCursor`; understand the relationship between `PERSISTENT`/`NON_PERSISTENT` and KahaDB/temp files; configure cursors properly for queues/topics; generate backlogs with Java/JMS and use JMX to observe actual behavior.

## 1. A growing backlog does not mean every message sits on the JVM heap

Suppose a producer sends 2,000 messages/second while consumers complete and ACK only 500 messages/second. The backlog grows by roughly **1,500 messages/second**. If that lasts 10 minutes, the system can accumulate **900,000 incomplete messages**. With a 4 KiB payload, raw data alone is about 3.43 GiB, excluding headers, index, and journal.

ActiveMQ Classic does not force holding all hundreds of thousands of these messages as Java objects on the heap. A **message cursor** is the mechanism governing **messages awaiting dispatch**: it allows the broker to read/page slices of the backlog from memory, the persistence store, or temporary file storage to deliver to consumers as capacity permits.

```mermaid
flowchart LR
    P["Fast producer"] --> Q["Queue: lab.cursor.pending"]
    Q --> B["Pending backlog in broker"]
    B --> C["PendingMessageCursor"]
    C -->|"Page / dispatch when space allows"| I["In-flight: client prefetch"]
    I --> W["Consumer"]
    W -->|"JMS ACK / commit"| A["Completed"]
    C -. "Persistent" .-> K[("KahaDB / store")]
    C -. "Non-persistent: when needed" .-> T[("Temporary files")]
```

Three concepts must be kept distinct:

| Concept | Location / meaning | Common misconception |
| --- | --- | --- |
| **Pending** | Messages still under the destination's responsibility, lacking dispatch capacity or waiting in the cursor/store | Does not mean every message has an object/payload in heap |
| **Dispatched / in-flight** | Broker has delivered the message to a JMS consumer; it may sit in the **prefetch buffer** before processing finishes | Does not mean it has been ACKed |
| **Dequeue / ACK** | Broker has recorded valid receipt/processing confirmation per Session mode | Cannot be inferred directly from dispatched message count |

A message can travel through the pending cursor and client buffer while **still un-ACKed**. Consequently, reading `QueueSize` alone easily leads to wrong conclusions when backlogs are large and prefetch is active.

### 1.1. Two message paths

**Fast path, consumers keeping up:**

```text
Producer -> broker -> persist if PERSISTENT -> dispatch -> consumer -> ACK
                  (minimal pending so flow can proceed nearly continuously)
```

**Backlog path, consumers slow or offline:**

```text
Producer -> broker -> persistent store / file-backed pending
                           |
                           v
                        cursor
                           |
                    page a small batch
                           |
                           v
                       dispatch -> consumer -> ACK
```

Classic documentation describes a hybrid mechanism: when consumers are fast, the broker can dispatch directly after persisting; when slow, the cursor fetches messages in batches from storage. **The cursor is a dispatch-window controller**, not a mechanism that creates new durability.

## 2. Distinguishing cursors from prefetch, KahaDB, and flow control

In operations, three buffers are frequently confused:

1. **Pending cursor in the broker**: selects messages waiting to be sent to consumers; only the paged/cached slice needs to reside in RAM.
2. **Consumer prefetch**: caps messages pre-dispatched by the broker to a client but not yet completed; configured via `consumer.prefetchSize` on Classic OpenWire clients.
3. **KahaDB / temporary store**: disk backing for content or backlogs, **not** client-side queue prefetch.

```text
                 CLASSIC BROKER                         CONSUMER JVM
   +--------------------------------------+    +------------------------+
   | Pending cursor                       |    | Prefetch buffer        |
   |   not ready to dispatch yet          |--->| dispatched, un-ACKed   |
   |   pages from KahaDB/temp as needed   |    +------------------------+
   +--------------------------------------+                 |
                ^                                           v
        backing store/temp                              receive()
                                                           |
                                                           v
                                                      ACK / commit
```

**Small prefetch does not erase a backlog.** It limits how many messages one client holds ahead. **A store cursor does not make consumers faster.** It helps the broker avoid holding all pending messages on the heap. **Flow control does not add storage.** It makes producers wait or fail when resources reach limits, preventing worse overload.

For an ActiveMQ Classic queue, prefetch can be configured like this:

```java
Queue queue = session.createQueue(
        "lab.cursor.pending?consumer.prefetchSize=1");
MessageConsumer consumer = session.createConsumer(queue);
```

The `?consumer.prefetchSize=1` suffix is a **Classic/OpenWire destination option**, not part of the physical queue name. Avoid copying this exact syntax to Artemis; Artemis Core has its own consumer window/credit mechanism.

## 3. Types of message cursors

### 3.1. `storeCursor` — paging gradually from the store

`storeCursor` is a **message-store-backed** cursor, documented in Classic 5.x as the default choice for queues. For `DeliveryMode.PERSISTENT`, messages are durably written to the persistence adapter (typically KahaDB); the cursor fetches slices from there for dispatch.

```text
PERSISTENT message
  -> KahaDB / persistence adapter (durable)
  -> Store cursor (pages as needed)
  -> Dispatch / prefetch
  -> ACK
```

**Pros:** Handles backlogs larger than heap, since persistent payloads do not need to sit wholly in memory while waiting. **Trade-offs:** Depends on read/write speed, store index and journal, messages per page, ACK rate, and disk throughput.

A crucial detail: `storeCursor` **does not handle only persistent messages**. For **`NON_PERSISTENT`**, messages have no durable copy in KahaDB. Classic embeds a **file-based cursor path inside the store cursor** for non-persistent messages when buffering/paging is needed. That is why `TempPercentUsage` can rise even when the queue policy is `storeCursor`.

### 3.2. `vmQueueCursor` — keeping pending references in RAM

The VM cursor keeps message references in memory until dispatch. Useful when backlogs stay small, consumers consistently keep up, and low latency is paramount. With very large backlogs, the broker will hit memory/destination limits, potentially triggering producer flow control or resource exceptions.

```text
Broker heap:
    ref(M1)  ref(M2)  ref(M3)  ... ref(Mn)
       \        |        /
         pending dispatch
```

Seeing just "references" does not mean each entry takes 0 bytes: the object graph, cached payload, headers, and metadata all have costs. **`vmQueueCursor` does not automatically fall back to a temporary file cursor** when memory fills up.

### 3.3. `fileQueueCursor` — spooling backlogs temporarily to disk

The file cursor uses memory while space remains, then can **spool pending messages to temporary files** when the broker hits buffer thresholds. When consumers have capacity for more, the cursor reads/pushes messages from temporary files back onto the dispatch path.

```text
Producer -> File cursor ----> RAM below threshold ----> dispatch
                   |
                   +--------> temporary disk file
                                    |
                                    +--> paged back in when space allows
```

**Pros:** Reduces heap pressure and absorbs bursts when consumers cannot keep up. **Trade-offs:** Requires temp disk space, disk I/O, and cleanup policy; when `tempUsage` fills up, producers may also be throttled or receive errors.

**Do not equate spool-to-disk with durable delivery.** Temporary file storage is an in-memory-overflow buffer while the broker is running. **`NON_PERSISTENT` messages** spooled to temporary disk still carry **no guarantee of recovery after a broker restart/crash**.

### 3.4. Queue cursor selection table

| Cursor | Primary pending backlog location | Suitable scenario | Risks |
| --- | --- | --- | --- |
| `storeCursor` | Persistence store for persistent, file-backed path as needed for non-persistent | Durable queues and large backlogs; reliable default | Store/temp I/O and quotas |
| `vmQueueCursor` | Broker memory | Short queue backlogs where ultra-low latency matters | Easily hits memory high-water mark, blocks producers |
| `fileQueueCursor` | RAM then temporary files | Heavy bursts needing non-persistent backlog spooling | Temp disk exhaustion, high I/O; no durability guarantee |
| `storeDurableSubscriberCursor` | Message store for durable topic subscribers | Durable subscriptions accumulating offline backlogs | Still needs store quota, TTL, and ACKs |

These cursors are **not switches determining "whether a message gets ACKed."** ACKs remain governed by JMS Session rules, transactions, and redelivery.

## 4. Why queues and topic subscribers do not share one policy

Classic separates configuration by where pending state lives:

- **Queue:** Pending/dispatch lives at the destination level; consumers compete over one pool of work. Configured via `pendingQueuePolicy`.
- **Non-durable topic subscriber:** Each active subscription has its own pending/dispatch state. Configured via `pendingSubscriberPolicy`.
- **Durable topic subscriber:** Has durable subscription state and can receive offline backlogs under persistent delivery conditions; configured via `pendingDurableSubscriberPolicy`.

The XML elements have distinct names:

```xml
<!-- Queue: pick one of storeCursor/vmQueueCursor/fileQueueCursor -->
<pendingQueuePolicy>
    <storeCursor/>
</pendingQueuePolicy>

<!-- Non-durable topic subscriber -->
<pendingSubscriberPolicy>
    <fileCursor/>
</pendingSubscriberPolicy>

<!-- Durable topic subscriber -->
<pendingDurableSubscriberPolicy>
    <storeDurableSubscriberCursor/>
</pendingDurableSubscriberPolicy>
```

The snippet above **only illustrates the elements**; **do not** insert all three directly into one `policyEntry` for the same destination. Each element belongs inside its matching `policyEntry queue="..."` or `policyEntry topic="..."`.

### 4.1. Slow non-durable topic subscribers have message-discard policies

For continuously updating market-price feeds, a slow subscriber may tolerate dropping stale prices. Classic provides `pendingMessageLimitStrategy` to bound the number of **matched messages awaiting dispatch** for **non-durable topic subscribers**, **beyond prefetch**.

```xml
<policyEntry topic="lab.prices.>">
  <pendingMessageLimitStrategy>
    <constantPendingMessageLimitStrategy limit="10"/>
  </pendingMessageLimitStrategy>
</policyEntry>
```

`limit="10"` allows at most 10 additional pending messages beyond each subscriber's prefetch under this strategy; once exceeded, older messages can be **evicted/discarded**. `limit="0"` on the broker strategy means zero extra pending messages beyond prefetch; `-1` disables discarding. Note that the client-side option `consumer.maximumPendingMessageLimit` follows its own rules regarding `0`.

**Do not use this discard strategy for financial/order events that must all be processed.** Moving messages to a temporary cursor is **different** from actively dropping messages when a pending limit is exceeded. For topics needing full replay, use durable subscriptions with appropriate retention policies.

## 5. KahaDB vs. temp storage: disk serves two roles

### 5.1. Persistent store — data that must survive restarts

ActiveMQ Classic typically uses **KahaDB** as its persistence adapter. When producers send `PERSISTENT` and broker persistence is enabled, messages are written to the message store according to durability settings. The cursor uses this store to page without holding the entire backlog in heap.

Example inside an existing `<broker>`:

```xml
<persistenceAdapter>
    <kahaDB directory="data/kahadb"/>
</persistenceAdapter>
```

The path `data/kahadb` is a relative illustration; in real deployments, configure an appropriate instance/broker path. Do not add a second `<persistenceAdapter>` if one already exists. Never manually delete KahaDB files currently in use by the broker.

### 5.2. Temporary file store — a buffer, not a durability contract

When a **`NON_PERSISTENT`** backlog cannot fit in memory, a file cursor may use the temp store on disk. Even though they physically exist on disk, those files are **not** for recovering non-persistent messages after a crash.

| Behavior | Persistent + KahaDB | Non-persistent + temp cursor |
| --- | --- | --- |
| Uses disk when backlog grows | Yes | Potentially yes |
| Durable mechanism designed for restarts | **Yes**, subject to config/commit/expiry | **No** |
| Governed by | `storeUsage`, disk, and store policies | `tempUsage`, disk, and cursor policies |
| Can be lost on broker crash | Still exposed to sync/persistence/config errors, though intended to be durable | **Yes**, per `NON_PERSISTENT` semantics |
| Deletes files immediately per ACK | Not promised | Also not promised |

**Do not infer** from directory names or "files still exist" that the broker promises recovery of non-persistent messages. When testing restarts, distinguish **send mode**, **broker persistence**, **transaction commits**, **TTL**, and **store health**.

## 6. ActiveMQ Classic lab configuration: cursors and quotas

The snippets below go inside the **existing `<broker>`** in `conf/activemq.xml`. They may need to be **merged** into existing `<destinationPolicy>`, `<systemUsage>`, and `<persistenceAdapter>` blocks. Do not create duplicate sections of the same type if the file already defines them.

### 6.1. Queue policy: store cursor and paging threshold

```xml
<destinationPolicy>
  <policyMap>
    <policyEntries>
      <policyEntry queue="lab.cursor.>"
                   memoryLimit="2mb"
                   cursorMemoryHighWaterMark="70"
                   maxPageSize="100"
                   producerFlowControl="true">
        <pendingQueuePolicy>
          <storeCursor/>
        </pendingQueuePolicy>
      </policyEntry>
    </policyEntries>
  </policyMap>
</destinationPolicy>
```

Exact meaning:

- `queue="lab.cursor.>"` is a wildcard destination policy for queues prefixed with `lab.cursor.`.
- `memoryLimit="2mb"` bounds the destination/cursor memory budget, **not the total backlog on disk**.
- `cursorMemoryHighWaterMark="70"` triggers blocking/paging behavior depending on the cursor when memory reaches roughly 70% of the applied limit.
- `maxPageSize="100"` limits the number of messages fetched in one page from the store, **not** a 100-message cap on the whole queue.
- `producerFlowControl="true"` enables backpressure when the broker hits memory/store/temp resource pressure.
- `storeCursor` enables paging persistent messages from the store; non-persistent messages can use an internal file-backed buffer path.

**Switch cursors to compare:** Replace **only the child element** of `pendingQueuePolicy`:

```xml
<!-- Variant A — lab small backlog only -->
<pendingQueuePolicy><vmQueueCursor/></pendingQueuePolicy>

<!-- Variant B — lab temporary disk spooling -->
<pendingQueuePolicy><fileQueueCursor/></pendingQueuePolicy>
```

**Both variants are mutually exclusive alternatives; do not enable both simultaneously.** Stop the broker properly when changing policies, and never do this on a production queue holding backlogged messages that must be preserved without a plan.

### 6.2. Broker-wide quotas and behavior when full

```xml
<systemUsage>
  <systemUsage sendFailIfNoSpaceAfterTimeout="4000">
    <memoryUsage>
      <memoryUsage limit="64 mb"/>
    </memoryUsage>
    <storeUsage>
      <storeUsage limit="256 mb"/>
    </storeUsage>
    <tempUsage>
      <tempUsage limit="64 mb"/>
    </tempUsage>
  </systemUsage>
</systemUsage>
```

| Parameter | Controls | Do not confuse with |
| --- | --- | --- |
| `memoryUsage` | Shared memory resources inside the broker | Actual JVM `-Xmx` or total stored backlog |
| `storeUsage` | Persistent message store limit | Temporary file store |
| `tempUsage` | Temporary storage limit, including file cursors | KahaDB durable journal |
| `sendFailIfNoSpaceAfterTimeout="4000"` | When resources are exhausted, waits ~4 seconds and may fail if still out of space | Message TTL or consumer ACK timeout |

Under typical defaults, **producers may block when the broker is full**, rather than always throwing an error immediately. Producers using **async send** behave differently regarding feedback/backpressure; when testing quotas, choose synchronous sends to clearly observe latency and exceptions.

**Warning:** Broker quotas do not allocate physical disk space. Leave headroom for journals/indexes/temp and logs; do not set limits equal to 100% of volume capacity.

### 6.3. Topic policies are configured separately

Example placed inside existing `<policyEntries>`, alongside queue policies:

```xml
<policyEntry topic="lab.prices.>"
             memoryLimit="2mb">
  <pendingSubscriberPolicy>
    <fileCursor/>
  </pendingSubscriberPolicy>
  <pendingMessageLimitStrategy>
    <constantPendingMessageLimitStrategy limit="10"/>
  </pendingMessageLimitStrategy>
</policyEntry>
```

This illustrates a **loss-tolerant topic**. For durable topic subscribers, use `pendingDurableSubscriberPolicy` and `storeDurableSubscriberCursor` accordingly; do not think `fileCursor` makes a subscription durable.

## 7. Java/JMS experiment: fast producer and slow consumer

### 7.1. Prerequisites

- JDK 17 and Maven.
- Dedicated **Apache ActiveMQ Classic 5.18.x** broker running at `tcp://127.0.0.1:61616` with the lab policies from section 6.
- Client `org.apache.activemq:activemq-client:5.18.3`, using the **`javax.jms`** namespace.
- Account authorized to send/receive on queue `lab.cursor.pending`. If the broker requires authentication, set `BROKER_USER` and `BROKER_PASSWORD` in the environment.

`BytesMessage` is used to control payload size explicitly, not to optimize serialization. The code is purely a backlog/cursor lesson; do not send real business data.

```xml
<!-- pom.xml -->
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>example.activemq</groupId>
  <artifactId>classic-cursor-demo</artifactId>
  <version>1.0.0</version>
  <properties>
    <maven.compiler.release>17</maven.compiler.release>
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
```

### 7.2. Program `CursorLab.java`

Create `src/main/java/example/activemq/CursorLab.java`:

```java
package example.activemq;

import java.util.Arrays;
import java.util.UUID;

import javax.jms.BytesMessage;
import javax.jms.Connection;
import javax.jms.DeliveryMode;
import javax.jms.JMSException;
import javax.jms.Message;
import javax.jms.MessageConsumer;
import javax.jms.MessageProducer;
import javax.jms.Queue;
import javax.jms.Session;

import org.apache.activemq.ActiveMQConnectionFactory;

public final class CursorLab {
    private static final String NAME = "lab.cursor.pending";

    private CursorLab() {}

    public static void main(String[] args) throws Exception {
        if (args.length < 1) {
            throw new IllegalArgumentException(
                    "Usage: send <count> <bytes> persistent|nonpersistent "
                    + "| consume <maxCount> <delayMs>");
        }

        String url = System.getenv().getOrDefault(
                "BROKER_URL", "tcp://127.0.0.1:61616");
        String user = System.getenv("BROKER_USER");
        String pass = System.getenv("BROKER_PASSWORD");
        ActiveMQConnectionFactory factory = new ActiveMQConnectionFactory(url);

        // To clearly observe broker feedback when hitting resource limits.
        factory.setAlwaysSyncSend(true);

        Connection connection = user == null || user.isBlank()
                ? factory.createConnection()
                : factory.createConnection(user, pass);
        try {
            connection.start();

            if ("send".equals(args[0])) {
                if (args.length != 4) {
                    throw new IllegalArgumentException("send <count> <bytes> "
                            + "persistent|nonpersistent");
                }
                int count = Integer.parseInt(args[1]);
                int bytes = Integer.parseInt(args[2]);
                boolean persistent = switch (args[3]) {
                    case "persistent" -> true;
                    case "nonpersistent" -> false;
                    default -> throw new IllegalArgumentException(
                            "Delivery mode must be persistent|nonpersistent");
                };
                if (count < 1 || count > 100_000 ||
                        bytes < 1 || bytes > 1_048_576) {
                    throw new IllegalArgumentException("Invalid send args");
                }
                send(connection, count, bytes, persistent);

            } else if ("consume".equals(args[0])) {
                if (args.length != 3) {
                    throw new IllegalArgumentException(
                            "consume <maxCount> <delayMs>");
                }
                int maxCount = Integer.parseInt(args[1]);
                long delayMs = Long.parseLong(args[2]);
                if (maxCount < 1 || delayMs < 0 || delayMs > 60000) {
                    throw new IllegalArgumentException("Invalid consumer args");
                }
                consume(connection, maxCount, delayMs);
            } else {
                throw new IllegalArgumentException(
                        "Unknown mode: " + args[0]);
            }
        } finally {
            connection.close();
        }
    }

    private static void send(Connection connection, int count,
                             int bytes, boolean persistent)
            throws JMSException {
        Session session = connection.createSession(
                true, Session.SESSION_TRANSACTED);
        try {
            Queue q = session.createQueue(NAME);
            MessageProducer producer = session.createProducer(q);
            try {
                producer.setDeliveryMode(
                        persistent ? DeliveryMode.PERSISTENT
                                   : DeliveryMode.NON_PERSISTENT);
                producer.setTimeToLive(0); // lab: never auto-expire
                byte[] payload = new byte[bytes];
                Arrays.fill(payload, (byte) 'X');
                String runId = UUID.randomUUID().toString();

                for (int i = 1; i <= count; i++) {
                    BytesMessage msg = session.createBytesMessage();
                    msg.writeBytes(payload);
                    msg.setStringProperty("runId", runId);
                    msg.setIntProperty("sequence", i);
                    producer.send(msg);

                    if (i % 100 == 0) {
                        session.commit();
                        System.out.printf(
                                "SEND COMMIT run=%s count=%d%n", runId, i);
                    }
                }

                if (count % 100 != 0) {
                    session.commit();
                }
                System.out.printf("SEND DONE run=%s count=%d "
                                + "payloadBytes=%d persistent=%s%n",
                        runId, count, bytes, persistent);
            } catch (JMSException failure) {
                session.rollback();
                throw failure;
            } finally {
                producer.close();
            }
        } finally {
            session.close();
        }
    }

    private static void consume(Connection connection, int maxCount,
                                long delayMs) throws Exception {
        Session session = connection.createSession(
                true, Session.SESSION_TRANSACTED);
        try {
            Queue q = session.createQueue(
                    NAME + "?consumer.prefetchSize=1");
            MessageConsumer consumer = session.createConsumer(q);
            try {
                for (int i = 0; i < maxCount; i++) {
                    Message received = consumer.receive(2000);
                    if (received == null) {
                        System.out.println("No message in 2s");
                        break;
                    }
                    try {
                        if (!(received instanceof BytesMessage)) {
                            throw new IllegalStateException(
                                    "Expected BytesMessage");
                        }
                        String runId =
                                received.getStringProperty("runId");
                        int seq = received.getIntProperty("sequence");

                        Thread.sleep(delayMs); // un-ACKed during processing
                        session.commit();      // ACK after processing
                        System.out.printf("ACK run=%s seq=%d%n", runId, seq);
                    } catch (InterruptedException interrupted) {
                        session.rollback();
                        Thread.currentThread().interrupt();
                        break;
                    } catch (Exception failure) {
                        session.rollback();
                        throw failure;
                    }
                }
            } finally {
                consumer.close();
            }
        } finally {
            session.close();
        }
    }
}
```

**Why were these settings chosen?**

- `setAlwaysSyncSend(true)` forces the Classic client to wait for broker feedback instead of relying on an async path that could mask non-persistent congestion; the demo measures send latency/backpressure more clearly.
- `PERSISTENT` and `NON_PERSISTENT` are **per-message attributes**, independent of queue name. Switching mode without switching queues lets you compare store vs. temp.
- Producer calls `commit()` **every 100 messages**. If one commit fails, previously committed batches **do not roll back with the current batch**.
- `consumer.prefetchSize=1` keeps the number of pre-held client messages small, making broker pending cursor behavior easier to observe.
- `Session.SESSION_TRANSACTED` makes the consumer ACK via `commit()` **after** simulated processing. This is not a business DB processing pattern; real systems still require idempotency.
- `runId` and `sequence` distinguish messages across runs, avoiding relying on cumulative JMX counters to draw exact per-test conclusions.

### 7.3. Hands-on in phases

**Phase A — persistent pending, no consumer yet:**

```bash
mvn -q compile exec:java -Dexec.mainClass=example.activemq.CursorLab -Dexec.args="send 5000 4096 persistent"
```

5,000 messages × 4 KiB ≈ **19.5 MiB payload**. Once the producer finishes while no consumer is running, inspect `QueueSize`, `StorePercentUsage`, `CursorSize`, and `MemoryPercentUsage`. With `storeCursor`, the persistent backlog can sit in KahaDB while queue memory usage takes only a fraction.

Then consume sequentially:

```bash
mvn -q compile exec:java -Dexec.mainClass=example.activemq.CursorLab -Dexec.args="consume 5000 10"
```

Watch `DequeueCount` rise as the worker ACKs, `QueueSize` fall, and the cursor continue paging. If a prior backlog existed, `QueueSize=0` might not be reached right after consuming 5,000; reconcile using `runId`.

**Phase B — non-persistent and temporary store:**

Once Phase A completes with no messages needing retention on the test queue:

```bash
mvn -q compile exec:java -Dexec.mainClass=example.activemq.CursorLab -Dexec.args="send 5000 4096 nonpersistent"
```

Compare **`TempPercentUsage`** against `StorePercentUsage`. Under store/file cursors when RAM reaches thresholds, non-persistent backlogs can use temporary files. If temp does not rise yet, check cursor policy, backlog size, and broker optimizations; do not assume every non-persistent byte must be spooled.

**Phase C — switching cursors and producer flow control:**

- Wait for the lab queue to drain, cleanly stop the broker, and change the policy from `storeCursor` to `vmQueueCursor`.
- Re-run the **non-persistent** workload with identical size/count. With a small memory quota, producers may slow down or error because the VM cursor does not spool like the file cursor.
- Switch to `fileQueueCursor` and re-run under equivalent conditions. Record send latency, memory usage, temp usage, and throughput.
- If observing `sendFailIfNoSpaceAfterTimeout`, use a dedicated lab broker with a small **controlled** quota; never force a production broker out of disk space.

**Phase D — restart and durability:**

Send persistent messages without ACKing, cleanly stop/start the broker, then consume the surviving messages. Repeat with non-persistent messages on a separate test queue: **do not expect** the non-persistent backlog to recover, even if `TempPercentUsage` increased before the restart. Document persistence state/TTL and baseline data in your conclusions.

## 8. JMX and accurate diagnostic signals

Classic exposes broker/queue MBeans; newer versions of `QueueViewMBean` add cursor metrics. In demo environments, use the Web Console or JConsole with authentication; **do not expose unauthenticated remote JMX**.

| Metric | Meaning | Combine with |
| --- | --- | --- |
| `EnqueueCount` | Total messages entering the queue | Compare deltas against `DequeueCount` |
| `DequeueCount` | Total messages completed out of the queue per broker | Actual ACK throughput |
| `QueueSize` | Messages remaining in the queue as counted by the broker | `InFlightCount`, cursor, and snapshot timing |
| `InFlightCount` | Messages dispatched but not yet ACKed | Client prefetch, slow processing |
| `CursorSize` | Messages page-tracked by the cursor per implementation | Queue backlog, memory usage |
| `CursorMemoryUsage` / `CursorPercentUsage` | Memory used by the cursor | `memoryLimit`, high-water mark |
| `isCursorFull` / `doesCursorHaveSpace` | Has the cursor reached memory threshold / space for paging? | Producer blocking, ACK rate |
| `MemoryPercentUsage` | Memory pressure at broker or destination | Heap, policies, `maxPageSize` |
| `StorePercentUsage` | Persistent store pressure | KahaDB capacity/IOPS |
| `TempPercentUsage` | Temporary store pressure | Non-persistent backlog, file cursor |
| `ExpiredCount` | Messages reaching TTL | Avoid confusing expiry with consumer ACK |

**Do not mechanically add `QueueSize + InFlightCount + CursorSize`** to compute total incomplete messages: counters may overlap or reflect different snapshots depending on version and implementation.

### 8.1. Four diagnostic patterns

```text
1) QueueSize rising + StorePercentUsage rising + Memory stable
   -> Persistent backlog likely being paged from KahaDB via store cursor.

2) QueueSize rising + TempPercentUsage rising + Store barely changing
   -> Check non-persistent file-backed buffering.

3) QueueSize low or flat + InFlightCount high + ACK rate low
   -> Messages likely sitting in client prefetch, unprocessed.

4) Producer send latency rising + Store/TempPercentUsage near quota
   -> Resource flow control active, not merely network latency.
```

These are **hypotheses to verify using logs and metric deltas**, not standalone proof. In production, add oldest message age, disk I/O, JVM GC, ACK times, and slow-consumer states.

### 8.2. Why aren't files deleted immediately after ACK?

KahaDB journals and temporary files follow reference/cleanup/checkpoint lifecycles and do not promise deleting individual files immediately after each ACK. When disk usage has not dropped:

1. Check whether pending/in-flight messages or other subscribers still hold references.
2. Check other queues/topics and storage sharing the broker/volume.
3. Give the broker reasonable cleanup time and monitor trends rather than one snapshot.
4. Never manually delete journal or temporary files of a running broker to "free disk," as this can corrupt storage state.
5. If quotas stay near full after the backlog has drained, investigate retention/cleanup bugs for your **exact version**.

## 9. Mistakes to avoid

| Misconception | Consequence | Correct approach |
| --- | --- | --- |
| A queue with 100,000 messages holds 100,000 objects in RAM | Oversizing heap or misreading metrics | Cursors can page from store/temp |
| `memoryLimit=2mb` caps the entire queue at 2 MiB | False confidence about backlog limits | It is the memory budget for cursor/destination |
| File cursor makes `NON_PERSISTENT` durable | Messages lost on restart despite seeing temp files | Use persistent delivery and a persistence store |
| `storeCursor` never uses temp files | Not monitoring `tempUsage`, risking temp disk full | Non-persistent messages may use a file-backed path |
| `vmQueueCursor` handles unlimited backlogs | Memory pressure or producer blocking | Rate-limit or use store/file cursors |
| Increasing prefetch makes consumers "consume faster" | Shifts backlog into in-flight on slow clients | Measure ACK throughput and business processing |
| Watching `QueueSize` alone, ignoring `InFlightCount` | Mistaking un-ACKed messages for completed | Monitor multiple counters together |
| Disabling producer flow control to avoid slow sends | Rapidly exhausts disk/heap | Keep limits and backpressure, scale consumers appropriately |
| Using pending limit discard on financial topics | Intentionally drops events on slow subscribers | Only discard for loss-tolerant data |
| Deleting KahaDB/temp files to reclaim space | Risks store corruption or data loss | Operate through official cleanup/broker mechanisms |

## 10. Verification exercises

### Exercise A — Reading the cursor while consumer is offline

A producer sends 300,000 persistent messages while the consumer is disconnected. Broker memory does not rise proportionally, yet KahaDB grows steadily.

**Task:** Explain `storeCursor`'s role; when the consumer returns, how does the broker deliver messages?

*Guidance:* KahaDB holds persistent records; the store cursor pages incrementally as dispatch capacity opens, avoiding holding the entire backlog in heap.

### Exercise B — Temporary spooling is not durable persistence

A producer sends 10,000 non-persistent messages, raising `TempPercentUsage`. The broker then restarts before consumers ACK everything.

**Task:** Can you claim 100% message recovery? Why don't temp files provide durability?

*Guidance:* No. File cursors are temporary buffers; messages still carry `NON_PERSISTENT` semantics.

### Exercise C — Comparing cursors under the same workload

Set `memoryLimit=2mb` and run `send 5000 4096 nonpersistent` with no consumer running. Swap `storeCursor`, `vmQueueCursor`, and `fileQueueCursor` in turn on a lab broker.

**Task:** Compare memory/temp usage, send latency, queue size, throughput, GC, and disk I/O.

*Guidance:* VM can trigger memory pressure and block earlier; store/file can page/spool to hold larger backlogs on temp disk. Use real measurements, not conclusions from cursor names.

### Exercise D — Prefetch and in-flight

One consumer with `prefetchSize=1000` prefetches many messages and processes very slowly. Another faster worker receives very little work.

**Task:** Why doesn't `QueueSize` reflect unprocessed jobs accurately? What should you measure and change?

*Guidance:* Dispatched messages sit in client prefetch/in-flight; check `InFlightCount`, ACK rate, and delays; test smaller prefetch to reduce hoarding.

### Exercise E — Backlog sizing

Producer sends 900 messages/second, consumers ACK 600 messages/second, average payload 8 KiB. After 15 minutes, by how many messages and at least how many GiB of payload has the backlog grown?

*Guidance:* 300 × 900 = **270,000 messages**; 270,000 × 8192 bytes ≈ **2.06 GiB** payload excluding metadata/index/journal.

### Exercise F — Should slow subscribers drop events?

A price-update topic may drop old prices for slow clients; topic `PaymentCaptured` must never drop events.

**Task:** Should both use the same `pendingMessageLimitStrategy`? Which metrics should be monitored?

*Guidance:* Limiting/discarding works for loss-tolerant prices; never for mandatory payment events. Monitor `discarded`/`matched` on topic subscriptions.

## 11. References

1. Apache ActiveMQ Classic — [Message Cursors](https://activemq.apache.org/components/classic/documentation/message-cursors): Store, VM, File cursors; queue/topic subscriber cursor policies.
2. Apache ActiveMQ Classic — [Producer Flow Control](https://activemq.apache.org/components/classic/documentation/producer-flow-control): temp/store/memory quotas, send blocking, `sendFailIfNoSpaceAfterTimeout`, and non-persistent paging.
3. Apache ActiveMQ Classic — [Per Destination Policies](https://activemq.apache.org/components/classic/documentation/per-destination-policies): `cursorMemoryHighWaterMark`, `maxPageSize`, and `memoryLimit`.
4. Apache ActiveMQ Classic — [Slow Consumer Handling](https://activemq.apache.org/components/classic/documentation/slow-consumer-handling): `PendingMessageLimitStrategy`, eviction, `discarded`, and `matched`.
5. Apache ActiveMQ Classic — [QueueViewMBean](https://activemq.apache.org/components/classic/documentation/maven/apidocs/org/apache/activemq/broker/jmx/QueueViewMBean.html): `cursorSize`, `getCursorPercentUsage`, `isCursorFull`.
6. Apache ActiveMQ Classic — [JMX](https://activemq.apache.org/components/classic/documentation/jmx): Broker/Queue MBeans and security considerations.
7. Apache ActiveMQ Classic — [KahaDB](https://activemq.apache.org/components/classic/documentation/kahadb): persistence adapter and journal.
8. Apache ActiveMQ Classic — [Persistent vs Non-Persistent Delivery](https://activemq.apache.org/components/classic/documentation/what-is-the-difference-between-persistent-and-non-persistent-delivery): durability per JMS delivery mode.

> **Conclusion:** `storeCursor`, `vmQueueCursor`, and `fileQueueCursor` determine **how the broker holds and pages pending messages** as backlogs grow. `KahaDB` and `temp files` can both use disk, yet differ in **durability guarantees**: temp spooling **does not** turn non-persistent messages into persistent ones. Proper management requires measuring pending counts, prefetch/in-flight, ACK throughput, cursor memory, store/temp quotas, and producer latency. Cursors only help the broker absorb load and protect resources; **they do not automatically eliminate the gap between send rate and processing rate**.

# Classic Producer Flow Control with memoryUsage, storeUsage, and tempUsage

> **Chapter:** Flow Control  
> **Scope:** **Apache ActiveMQ Classic** and Java/JMS; focusing on broker resource limits, the `producerFlowControl` policy, when producers block or receive errors, and how to verify via configuration and operational metrics. XML examples belong to **Classic's** `activemq.xml`, not Artemis's `broker.xml`.

Producers can send tens of thousands of messages per second while consumers handle only a few hundred. If the broker accepts messages indefinitely, it will exhaust memory or storage. **Producer flow control** is how ActiveMQ Classic applies *backpressure*: when resources or destinations hit their limits, the broker can slow down/block producers or return errors instead of continuing to accumulate data unchecked.

The tricky part is that Classic has **several distinct limits**, rather than a single "queue quota":

- `memoryUsage`: broker-tracked memory budget for messages and dispatch/cursor mechanisms; has a broker-wide limit and optional per-destination `memoryLimit`.
- `storeUsage`: limit for the **persistent message store**, such as KahaDB.
- `tempUsage`: limit for the **temporary message store** used in paging/cursor scenarios, especially when non-persistent messages must leave memory.

Raising `memoryUsage` does not increase KahaDB capacity; raising `storeUsage` does not create more RAM; a volume with plenty of free space can still trigger producer backpressure if `tempUsage` hits its quota. This lesson explains how the three limits interact and how to configure them safely, **without repeating all producer/consumer or JMS durability theory**.

## 1. Resource Model: Destination-Level and Broker-Wide

```mermaid
flowchart LR
    P["Java producer<br/>send() / commit()"] --> B["ActiveMQ Classic broker"]
    B --> Q["Destination policy<br/>memoryLimit<br/>producerFlowControl"]
    Q --> C{"Where are messages kept?"}
    C --> M["Memory/cursor<br/>memoryUsage"]
    C --> S["Persistent store<br/>storeUsage"]
    C --> T["Temporary store/cursor<br/>tempUsage"]
    M --> U["Global systemUsage<br/>memory budget"]
    S --> U
    T --> U
    U --> R{"Sufficient budget for<br/>current processing path?"}
    R -->|"Yes"| OK["Accept / route / dispatch"]
    R -->|"No"| BLOCK["Flow control:<br/>wait or return error"]
    BLOCK -.->|"Backpressure"| P
    OK --> CON["Consumer receives and ACKs"]
    CON -.->|"Frees relevant resources"| U
```

This is a **logical model**; it does not mean every message simultaneously occupies all three regions (memory/store/temp). The actual path depends on `PERSISTENT`/`NON_PERSISTENT`, queue/topic, pending cursor, prefetch, and broker version. A persistent message may be stored on disk with only part of its data/metadata in memory. A non-persistent message may be spooled to the temp store when paging is needed.

| Limit | Typical Scope | Unit / What Is Counted | When Approaching / Hitting Limit |
|---|---|---|---|
| **`memoryUsage`** in `systemUsage` | Total memory budget managed by the broker. | Memory accounted by destinations/cursors; **not the entire Java heap**. | Throttles producers per destination/dispatch path; may push pending messages to an appropriate store. |
| **`memoryLimit`** on `policyEntry` | A specific queue/topic or destination pattern match. | Destination's memory budget, nested under the broker-wide limit. | With `producerFlowControl=true`, can block producers when destination lacks space; depends on cursor/paging capability. |
| **`storeUsage`** | Broker's total persistent store. | KahaDB/JDBC persistence space reported by the adapter, usually reflecting physical/file usage rather than raw payload sum. | Broker can block or reject additional persistent messages per policy; consumer ACKs/cleanup help reclaim space gradually. |
| **`tempUsage`** | Broker's total temporary store. | Temporary data/disk used to spool pending messages/cursors when needed. | Can block/reject send paths requiring temp store, even when persistent store still has room. |

**Two rules:** (1) `memoryUsage` is an **internal broker quota**, not `-Xmx`; the broker still needs heap for threads, connections, objects, GC, and other components. (2) `storeUsage`/`tempUsage` are logical quotas; **they do not create physical disk space**, nor do they replace checking actual free disk space.

### 1.1. Two Tiers of Memory Limits

For example:

```text
Broker systemUsage.memoryUsage = 64 MiB (total budget)
├── queue orders.work      memoryLimit = 1 MiB
├── queue notifications    memoryLimit = 8 MiB
└── topic live.events      memoryLimit = 4 MiB
    ... other destinations/cursors also share the global budget
```

Do not sum the three `memoryLimit` values and conclude the broker will use exactly 13 MiB. These are **thresholds**; actual usage varies with stored messages, paging in/out, dispatch, prefetch, and broker code. If active destinations collectively exceed `systemUsage.memoryUsage`, the global quota can become the bottleneck even when no individual destination has reached its own threshold.

### 1.2. A Message Can Move Across Storage Tiers

For queues holding persistent messages, the broker can keep pending messages in KahaDB and retain only a portion in memory/cursors. For non-persistent messages, when memory runs low and policy/cursor allows, Classic can use a **temporary file cursor/store** to avoid holding all payloads in RAM.

Therefore, saying "once a queue exceeds its 1 MiB memoryLimit, the 65th message will definitely block" is **inaccurate**. The broker may page data; only when no appropriate resource remains or flow control triggers per policy will the producer wait or fail. To understand actual thresholds, observe **memory percent, store/temp percent, and cursor configuration** together.

## 2. Backpressure Mechanics: Blocking, Resuming, or Failing

### 2.1. `producerFlowControl=true` on a Destination

In Classic, `producerFlowControl` is an attribute of the **destination policy**. When enabled, the broker can stop a producer from pushing more messages if the destination lacks appropriate budget. A publisher calling **synchronous** `MessageProducer.send()` may observe the call stalling while the broker waits for resources to be freed.

As consumers continue receiving and acknowledging messages or the broker runs paging/store cleanup, resources can be freed, allowing the broker to **wake the waiting producer**. This propagates pressure back upstream instead of letting the queue grow infinitely.

```mermaid
sequenceDiagram
    participant P as Producer (sync send)
    participant B as Broker
    participant Q as Queue / cursor
    participant C as Consumer
    P->>B: send(M1 ... Mn)
    B->>Q: Enqueue / page messages
    Note over B,Q: Destination/broker reaches relevant limit
    P->>B: send(Mn+1)
    Note over P,B: Producer may wait for response<br/>if flow control is blocking
    C->>Q: Receive and ACK backlog
    Q-->>B: Resources freed
    B-->>P: Resume / complete send
```

A key distinction: **flow control is not redelivery**, nor is it a `DLQ`. It occurs on the **send path** when the broker lacks resources to accept more; DLQ occurs when a message has already been accepted/routed but processing fails per policy.

### 2.2. Fail-Fast Instead of Waiting Indefinitely

Classic's `systemUsage` configuration supports `sendFailIfNoSpace`, allowing the broker to **return a resource-exhaustion error** instead of blocking producers indefinitely:

```xml
<systemUsage sendFailIfNoSpace="true">
    ...
</systemUsage>
```

The snippet above illustrates only the **attribute**, not standalone XML to insert directly. In `activemq.xml`, it must sit inside the nested `<systemUsage>` structure shown in Section 5. On synchronous JMS send paths, resource errors may surface as `ResourceAllocationException` (a subtype of `JMSException`). **Do not assume the error will appear immediately inside `send()` when using client asynchronous sends.**

Comparing strategies:

| Effective Policy | What Producer Sees | Risks to Manage |
|---|---|---|
| **Block/wait** (sync send path) | `send()` or `commit()` latency rises; thread may block. | Exhausting upstream thread pools, request timeouts, retry storms, or cross-component deadlocks. |
| **Fail-fast** with `sendFailIfNoSpace` when conditions apply | `JMSException`/`ResourceAllocationException` instead of waiting indefinitely. | Application must decide whether to return 429/503 or re-enqueue boundedly; duplicate sends must not cause duplicate side effects. |
| Client **async send** | Call may return quickly before broker confirms; errors surface differently than sync send. | Benchmarks showing "very fast sends" do not reflect backpressure or broker acceptance rate. |

Some Classic releases add a timeout option when space runs out, but exact field names, behavior, and defaults must be verified on the exact running version. This lab uses **two easily observable options**: waiting when `sendFailIfNoSpace=false`, or failing with a resource error when `sendFailIfNoSpace=true`.

### 2.3. `producerFlowControl=false` Does Not Make Quotas Disappear

Setting `producerFlowControl="false"` on a destination disables one **destination-level throttling mechanism**, **does not disable** `systemUsage.storeUsage`/`tempUsage`, and **does not create infinite RAM or disk**.

If pending messages can page to disk/temp, the broker may let producers continue while the backlog grows in another storage tier. Once store/temp reaches its limit—or physical infrastructure runs out of space—producers can still block, receive errors, or the broker can fail depending on policy. Hence **never use `producerFlowControl=false` as a default "fix" for stalled senders**.

## 3. Memory, Persistent Store, and Temp Store: Three Distinct Bottlenecks

### 3.1. Memory-Bound Scenario

Consumers process slowly, and the destination receives messages faster than pending/in-flight messages are released. A low `memoryLimit` raises destination memory pressure. If the broker/cursor can page data to KahaDB or the temp store, messages may continue into those tiers; otherwise, or if policy requires waiting, producers experience flow control.

**What to measure:** `Destination.MemoryPercentUsage`, `Broker.MemoryPercentUsage`, pending/delivering counts, prefetch, and cursor policy. Looking at `QueueSize` alone does not tell you whether the memory threshold has been hit.

### 3.2. Persistent-Store-Bound Scenario

Producers send `DeliveryMode.PERSISTENT` messages to a queue with no consumers; KahaDB journal/store grows. When `storeUsage` reaches its limit, the broker can block or reject further writes **even when heap/memory usage is low**, because older messages have already been paged out of RAM.

**What to measure:** `Broker.StorePercentUsage`, KahaDB file sizes, the `storeUsage` limit, broker logs for store-full/producer blocking, and dequeue/ACK rate. `storeUsage` is calculated from persistence adapter reports and can be affected by journal files/preallocation/cleanup; **do not assume N payload bytes consume exactly N bytes of quota**.

### 3.3. Temporary-Store-Bound Scenario

With `NON_PERSISTENT` messages or cursors needing to spool to files, `tempUsage` can rise. If `tempUsage` is exhausted, the broker can block/reject send paths requiring the temp store even when KahaDB still has plenty of room.

**What to measure:** `Broker.TempPercentUsage`, temporary store location (data/temp directory per instance config), file cursor policy, and non-persistent backlog. Not **every non-persistent message always goes to the temp store**; with fast consumers and sufficient memory, messages can be dispatched without spooling to disk.

### 3.4. Symptom Summary Table

| Memory% | Store% | Temp% | Likely Situation | What to Check |
|---:|---:|---:|---|---|
| High | Low | Low | Destination/dispatch using significant broker-managed memory. | `memoryLimit`, cursor, and consumer speed. |
| Low/Moderate | High | Low | Persistent backlog filling KahaDB. | `storeUsage`, journal cleanup, persistent sends, and ACKs. |
| Moderate | Low | High | Temporary cursor/store accumulating non-persistent backlog. | `tempUsage`, `fileQueueCursor`, consumer lag. |
| High | High | High | Multiple resources constrained or system not draining fast enough. | Stop adding load, protect disk headroom, read logs, and isolate primary bottleneck. |
| Low | Low | Low | Producer slow for another reason. | Network, sync JMS send, disk flush, transactions, auth/locks. |

Percentages are **indicators**, not sole causes. A single destination hitting its `memoryLimit` can block publishers even when broker-wide memory percentage is low. Conversely, 100% store quota does not mean the filesystem is actually out of space; always check both.

## 4. `producerFlowControl` and `systemUsage` Do Not Replace Each Other

Classic uses destination policies (`destinationPolicy`) and broker budgets (`systemUsage`) to answer two different questions:

**Destination policy:**

```xml
<policyEntry queue="lab.flow.memory"
             producerFlowControl="true"
             memoryLimit="1mb"/>
```

Applies to **queue `lab.flow.memory`**: throttles when destination-related memory usage hits the threshold, interacting with cursor/paging capabilities and broker state. This does not cap KahaDB at 1 MiB.

**System usage:**

```xml
<systemUsage sendFailIfNoSpace="false">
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
```

This configures **broker-wide** budgets; nor does it set the JVM heap to 64 MiB. The sizes above are only for an **isolated lab broker**. In real deployments, size them according to `-Xmx`, volume size, message profiles, SLOs, and headroom.

### 4.1. Which Messages Are Affected by Each Limit?

```text
Producer
  |
  +-- PERSISTENT --> Destination queue
  |                    |--> memory/cursor
  |                    +--> KahaDB store --> storeUsage
  |
  +-- NON_PERSISTENT --> Destination queue
                       |--> memory/cursor
                       +--> (when file spool needed) temp store --> tempUsage
```

The broker does not always write non-persistent messages to temp or keep every persistent message in memory. Dispatch and cursors determine the actual path. **The same producer** might block on memory today, yet block on store after accumulating a persistent backlog for hours.

### 4.2. When Resource Quotas and Policies Collide

A destination with `producerFlowControl=false` can still exhaust **global `storeUsage`** if producers send persistent messages. A destination with a large `memoryLimit` is still subject to **global `memoryUsage`** if other queues consume the budget. And free space in the temp store while KahaDB is full will not let a persistent queue continue writing durably forever.

Hence, when a producer blocks, the first question is not "how much should I raise `memoryLimit`?" but **which quota was hit first and which storage tier are the messages using?**

## 5. Complete Section-by-Section Classic `activemq.xml` Configuration

Open the Classic broker's actual **runtime configuration file**; in some instances, `ACTIVEMQ_BASE/conf/activemq.xml` differs from the file in `ACTIVEMQ_HOME`. The snippets below are **sub-fragments** to nest inside existing blocks within `<broker>`, **not a full XML file**. Do not create duplicate configuration elements alongside existing blocks.

### 5.1. `destinationPolicy` for Three Lab Queues

```xml
<!-- Place inside <broker> of Classic activemq.xml -->
<destinationPolicy>
    <policyMap>
        <policyEntries>
            <!-- Test destination-level memory limit -->
            <policyEntry queue="lab.flow.memory"
                         producerFlowControl="true"
                         memoryLimit="1mb"/>

            <!-- Persistent backlog will occupy the KahaDB store -->
            <policyEntry queue="lab.flow.store"
                         producerFlowControl="true"
                         memoryLimit="2mb"/>

            <!-- Non-persistent backlog can spool to the temp store -->
            <policyEntry queue="lab.flow.temp"
                         producerFlowControl="false"
                         memoryLimit="1mb">
                <pendingQueuePolicy>
                    <fileQueueCursor/>
                </pendingQueuePolicy>
            </policyEntry>
        </policyEntries>
    </policyMap>
</destinationPolicy>
```

**Why does the temp queue have `producerFlowControl=false`?** This is a **targeted experiment** allowing the broker to use a pending file cursor to observe the temp store when non-persistent messages exceed memory. **Do not recommend** disabling flow control as a production default: if the cursor cannot page or the temp store fills up, the broker can still stall or run out of resources. `fileQueueCursor` is an **ActiveMQ Classic** cursor option, not Artemis syntax.

Only a few lab queues are matched so a small `memoryLimit` is not applied to every queue on the broker. If `activemq.xml` already has a `destinationPolicy`, **insert/adjust the policy entries inside the existing block** rather than declaring two side-by-side policy maps and guessing precedence.

### 5.2. `systemUsage` for Memory, KahaDB, and Temp Store

Classic typically uses a **two-layer `<systemUsage>`** structure: the outer element is the broker config property, and the inner element is the `SystemUsage` bean carrying the attributes:

```xml
<!-- Place inside <broker>, replacing the existing systemUsage block -->
<systemUsage>
    <systemUsage sendFailIfNoSpace="false">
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

**Deployment Notes:**

- `64 mb`/`256 mb` are **lab** values, not recommended production sizing. Maintain adequate headroom and ensure the KahaDB/temp directories have real physical disk space.
- To observe producer **waiting**, keep `sendFailIfNoSpace="false"`; synchronous send calls may stall when quotas reach thresholds.
- To observe **fail-fast**, in a **separate run**, change that exact attribute **to `true`** and restart the broker per your config reload procedure. When the relevant quota has no room, a synchronous producer may receive `ResourceAllocationException`. Exact behavior depends on quota conditions and Classic version.
- If the broker uses default KahaDB, the `storeUsage` limit must be large enough relative to already created/preallocated journal files. A quota of just a few MiB can appear full **immediately at startup** due to minimum journal file sizes/preallocation.
- Do not assume acknowledging a single message makes `StorePercentUsage` drop immediately: KahaDB reclaims journal files based on file granularity and reference relationships, which may wait for cleanup cycles.

### 5.3. Cross-Checking Against `-Xmx` and Disk Space

Suppose the JVM runs with `-Xmx512m`, Classic `systemUsage.memoryUsage=64mb`, and it holds many connections, pending dispatches, indexes, and threads; **64 MiB is not the broker's total RSS memory**, so you cannot subtract `512 - 64 = 448 MiB` as guaranteed free heap. Conversely, setting broker memory limits close to or above heap without care increases GC/OOM risk.

If `storeUsage=256mb` yet the volume holding KahaDB has only 30 MiB free, the broker can hit a **real disk-full failure before the logical quota reaches 100%**. Alert on both **`StorePercentUsage` and filesystem free space** in parallel. If KahaDB and temp store share the same filesystem, two independent quotas still compete for the same physical space.

### 5.4. When Does Configuration Take Effect?

Lab procedure:

1. Confirm the **right Classic instance** and the `activemq.xml` loaded by the launcher.
2. Back up the config file and edit only the corresponding blocks in the **lab broker**.
3. Stop/restart the broker normally; check logs to confirm the XML loaded, policies matched, and persistence/temp stores are valid.
4. Verify that the lab queues actually received the right policies; if wildcard policies exist, check effective precedence/matching via JMX/console and broker logs.
5. Run tests one queue at a time—not concurrently—to avoid cross-contamination of broker-wide quotas.

Do not assume editing an XML file on disk means the running broker is already using the new values. Broker-wide limits may be exposed via JMX, though exact writable attributes and hot-update behavior depend on version. This lab uses restarts to avoid ambiguity.

## 6. JMS Send Path Determines How Producers Observe Backpressure

**Flow control lives on the broker**, but what the application sees depends on whether the client sends synchronously or asynchronously:

```java
ActiveMQConnectionFactory factory =
        new ActiveMQConnectionFactory("tcp://127.0.0.1:61616");
factory.setUseAsyncSend(false);
factory.setAlwaysSyncSend(true);  // Classic-specific extension
```

The example uses the synchronous path so **`send()` calls must wait for the appropriate broker response** instead of completing immediately in a client buffer. If the producer sends inside a **transacted `Session`**, some failures/guarantees surface only at **`session.commit()`**; measure commit separately and do not infer from `send()` timing inside a transaction.

**An easily misunderstood detail:** When a producer uses async send, `producer.send()` returning quickly does not prove the broker still has resources or accepted the message. Conversely, with sync send, when the broker applies wait-style flow control, the producer thread can block **before throwing any exception**; never let an entire HTTP request pool depend on such a call without timeouts and load shedding.

### 6.1. Three Outcomes to Classify

| Producer Outcome | True Meaning | Application Response |
|---|---|---|
| `send()` returns normally | Client completed the send path per active semantics. | Claim sent only per that contract; there is no proof a consumer processed it. |
| `send()` waits a long time | Could be broker flow control, or network, store flush, or transaction contention. | Measure stages, inspect broker resource metrics, enforce controlled upstream deadlines. |
| `ResourceAllocationException` / `JMSException` | Broker/client reports inability to complete send under current conditions. | Record cause, apply bounded retry/backoff, use an idempotency key; do not assume the broker never accepted the message if the error occurred at an ambiguous boundary. |

**Do not retry immediately without limits:** if thousands of producers receive fail-fast errors and retry within milliseconds, you have just created a **retry storm** against an already full broker. Use circuit breakers/bulkheads and exponential backoff with jitter, capping pending work.

## 7. Java/JMS Lab: Observing Blocked Senders, Failing Senders, and Consumer Drain

The example uses **ActiveMQ Classic 5.x** over OpenWire `tcp://127.0.0.1:61616`, Java 11, and the `activemq-client` dependency containing `javax.jms`. The program supports two commands:

```text
send  <memory|store|temp> <messageCount> <payloadKiB>
drain <memory|store|temp> <maxMessages>
```

- `send memory` and `send store` send **PERSISTENT** messages to observe destination memory and KahaDB store.
- `send temp` sends **NON_PERSISTENT** messages to the queue configured with `fileQueueCursor`.
- `drain` receives/ACKs from the same queue, letting you watch resources drop and blocked producers resume.

The program bounds message count and payload size to avoid accidentally generating unbounded load. **Do not run this code against a shared broker**: even a bounded test script can push a queue to quota.

### 7.1. `pom.xml`

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>lab.activemq</groupId>
  <artifactId>classic-producer-flow-control</artifactId>
  <version>1.0-SNAPSHOT</version>

  <properties>
    <maven.compiler.release>11</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
  </properties>

  <dependencies>
    <dependency>
      <groupId>org.apache.activemq</groupId>
      <artifactId>activemq-client</artifactId>
      <version>5.18.4</version>
    </dependency>
  </dependencies>

  <build>
    <plugins>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-compiler-plugin</artifactId>
        <version>3.11.0</version>
      </plugin>
      <plugin>
        <groupId>org.codehaus.mojo</groupId>
        <artifactId>exec-maven-plugin</artifactId>
        <version>3.2.0</version>
      </plugin>
    </plugins>
  </build>
</project>
```

`5.18.4` is an **illustrative version for the API**, not a claim that it is the newest or production-recommended Classic release. When upgrading, check JDK, client/broker compatibility, and security patches. This example is **not** for the Artemis `jakarta.jms` client.

### 7.2. `FlowControlProbe.java`

Create `src/main/java/lab/FlowControlProbe.java`:

```java
package lab;

import java.util.Arrays;
import java.util.Locale;
import java.util.UUID;
import javax.jms.Connection;
import javax.jms.DeliveryMode;
import javax.jms.JMSException;
import javax.jms.Message;
import javax.jms.MessageConsumer;
import javax.jms.MessageProducer;
import javax.jms.Queue;
import javax.jms.ResourceAllocationException;
import javax.jms.Session;
import javax.jms.TextMessage;
import org.apache.activemq.ActiveMQConnectionFactory;

public final class FlowControlProbe {
    private static final String PREFIX = "lab.flow.";

    private FlowControlProbe() {
    }

    public static void main(String[] args) throws Exception {
        if (args.length < 3) {
            throw new IllegalArgumentException(
                "send <memory|store|temp> <count> <KiB> "
                + "| drain <memory|store|temp> <max>");
        }

        String mode = args[0];
        String alias = args[1];
        String queueName = queueFor(alias);

        String url = System.getenv("ACTIVEMQ_BROKER_URL");
        if (url == null || url.trim().isEmpty()) {
            url = "tcp://127.0.0.1:61616";
        }
        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(url);

        // ActiveMQ Classic-specific: measure broker feedback rather than async enqueue.
        factory.setUseAsyncSend(false);
        factory.setAlwaysSyncSend(true);

        String username = System.getenv("ACTIVEMQ_USER");
        String password = System.getenv("ACTIVEMQ_PASSWORD");
        Connection connection = username == null || username.isBlank()
                ? factory.createConnection()
                : factory.createConnection(username, password);
        try {
            if ("send".equals(mode)) {
                if (args.length != 4) {
                    throw new IllegalArgumentException(
                        "send requires <alias> <count> <KiB>");
                }
                int count = Integer.parseInt(args[2]);
                int kib = Integer.parseInt(args[3]);
                if (count < 1 || count > 30000 ||
                        kib < 1 || kib > 64) {
                    throw new IllegalArgumentException(
                        "Lab bounds: count=1..30000, KiB=1..64");
                }
                send(connection, queueName, alias, count, kib);
            } else if ("drain".equals(mode)) {
                if (args.length != 3) {
                    throw new IllegalArgumentException(
                        "drain requires <alias> <maxMessages>");
                }
                int max = Integer.parseInt(args[2]);
                if (max < 1 || max > 30000) {
                    throw new IllegalArgumentException(
                        "maxMessages=1..30000");
                }
                drain(connection, queueName, max);
            } else {
                throw new IllegalArgumentException("Invalid mode");
            }
        } catch (ResourceAllocationException exhausted) {
            System.err.println(
                "BROKER_RESOURCE_LIMIT: " + exhausted.getMessage());
            // Real applications need bounded retry/backoff.
            throw exhausted;
        } catch (JMSException otherJmsError) {
            System.err.println(
                "JMS_FAILURE: " + otherJmsError.getMessage()
                + " code=" + otherJmsError.getErrorCode());
            throw otherJmsError;
        } finally {
            connection.close();
        }
    }

    private static String queueFor(String alias) {
        if (!"memory".equals(alias) &&
                !"store".equals(alias) &&
                !"temp".equals(alias)) {
            throw new IllegalArgumentException(
                "Only memory, store, or temp are accepted");
        }
        return PREFIX + alias;
    }

    private static void send(
            Connection connection, String queueName,
            String alias, int count, int payloadKiB)
            throws JMSException {
        Session session = connection.createSession(
                false, Session.AUTO_ACKNOWLEDGE);
        try {
            Queue queue = session.createQueue(queueName);
            MessageProducer producer = session.createProducer(queue);
            long[] durations = new long[count];
            int completed = 0;
            String runId = UUID.randomUUID().toString();
            String body = "X".repeat(payloadKiB * 1024);
            int deliveryMode = "temp".equals(alias)
                    ? DeliveryMode.NON_PERSISTENT
                    : DeliveryMode.PERSISTENT;
            try {
                for (int seq = 1; seq <= count; seq++) {
                    TextMessage message = session.createTextMessage(body);
                    message.setStringProperty("runId", runId);
                    message.setIntProperty("seq", seq);

                    long start = System.nanoTime();
                    // TTL=0: do not set expiration via producer.
                    producer.send(message, deliveryMode, 4, 0L);
                    long elapsed = System.nanoTime() - start;
                    durations[completed++] = elapsed;

                    if (seq == 1 || seq % 100 == 0 || seq == count) {
                        System.out.printf(Locale.ROOT,
                            "SEND_OK queue=%s seq=%d/%d ms=%.3f%n",
                            queueName, seq, count,
                            elapsed / 1_000_000.0);
                    }
                }
            } finally {
                showLatency(runId, durations, completed);
                producer.close();
            }
        } finally {
            session.close();
        }
    }

    private static void showLatency(
            String runId, long[] durations, int completed) {
        System.out.println("COMPLETED runId=" + runId
                + " sends=" + completed);
        if (completed == 0) {
            return;
        }
        long[] sorted = Arrays.copyOf(durations, completed);
        Arrays.sort(sorted);
        System.out.printf(Locale.ROOT,
                "send_ms p50=%.3f p95=%.3f p99=%.3f%n",
                quantileMs(sorted, 0.50),
                quantileMs(sorted, 0.95),
                quantileMs(sorted, 0.99));
    }

    private static double quantileMs(long[] sorted, double q) {
        int index = (int) Math.ceil(q * sorted.length) - 1;
        index = Math.max(0, Math.min(index, sorted.length - 1));
        return sorted[index] / 1_000_000.0;
    }

    private static void drain(
            Connection connection, String queueName, int max)
            throws JMSException {
        Session session = connection.createSession(
                false, Session.CLIENT_ACKNOWLEDGE);
        try {
            MessageConsumer consumer =
                    session.createConsumer(session.createQueue(queueName));
            try {
                connection.start();
                int received = 0;
                while (received < max) {
                    Message message = consumer.receive(2000);
                    if (message == null) {
                        break;
                    }
                    // In lab: treat successful receipt as "processed".
                    // Production: ACK after business work actually succeeds.
                    message.acknowledge();
                    received++;
                    if (received == 1 || received % 100 == 0) {
                        System.out.println("ACKED queue=" + queueName
                                + " count=" + received);
                    }
                }
                System.out.println("DRAINED " + queueName
                        + " messages=" + received);
            } finally {
                consumer.close();
            }
        } finally {
            session.close();
        }
    }
}
```

### 7.3. Boundaries of the Program

**For stressing a lab broker only, never for sending real jobs.** The `drain` command acknowledges and discards messages as test data without performing business processing; therefore **never use it to "clean up" a production queue**. Both producer and consumer operate strictly on whitelisted `lab.flow.*` queues.

**If `send()` blocks due to flow control**, the thread may **not reach `finally` yet**, so no latency summary appears immediately. This is a valid observational signal; do not mistake a missing summary line for success. Look at the last `SEND_OK`, thread state, and broker metrics. If fail-fast is enabled, the program may print `BROKER_RESOURCE_LIMIT` and a summary for **the sends that completed**, not all requested sends.

**It uses a repeated message body** to measure steady load; bytes stored in KahaDB/temp do not necessarily equal `count × payloadKiB` due to headers, encoding, page/cursor overhead, file allocation, and journal metadata. In particular, `send temp` can be affected by file cursor policy; if the queue does not spool because a consumer is running, `TempPercentUsage` may not increase as expected.

**`SESSION_TRANSACTED` is not measured in this code.** For transacted senders, you must measure `session.commit()` and ambiguous outcomes on broker errors. The lab intentionally uses non-transacted synchronous sends so it is easy to see how long the producer experiences backpressure.

## 8. Running Three Independent Tests: Memory, KahaDB Store, and Temp

**Prerequisites:** An **isolated lab Classic broker** with active KahaDB/persistence, loaded with the configuration from Section 5, empty `lab.flow.*` queues with no prior backlog, and no external consumers. If the broker requires authentication, set `ACTIVEMQ_USER` and `ACTIVEMQ_PASSWORD`; if the endpoint differs from default, set `ACTIVEMQ_BROKER_URL`.

In the commands below, double quotes around `-D` work in both PowerShell and Bash. When a sender blocks on a quota, run `drain` in **another terminal**; do not forcefully stop the broker or delete store files to "free space."

### 8.1. Baseline: Sender and Consumer Operating Together

**Terminal A** sends a small load to verify routing, credentials, and the send path:

```bash
mvn -q compile exec:java "-Dexec.mainClass=lab.FlowControlProbe" "-Dexec.args=send memory 100 4"
```

**Terminal B** drains the test data:

```bash
mvn -q compile exec:java "-Dexec.mainClass=lab.FlowControlProbe" "-Dexec.args=drain memory 100"
```

When no quota is full, `send()` generally finishes with lower latency than in the stress tests; actual numbers depend on hardware, network, and KahaDB flushes. If the baseline fails, verify broker readiness, send/consume permissions, endpoint, and config before investigating producer flow control.

### 8.2. Destination Memory Pressure

Ensure `lab.flow.memory` is empty and has no consumer. Run:

```bash
mvn -q compile exec:java "-Dexec.mainClass=lab.FlowControlProbe" "-Dexec.args=send memory 10000 16"
```

Each message holds ~16 KiB of body text; total **requested payload** is about 160,000 KiB, **not a forecast of actual KahaDB size**. The queue has `memoryLimit="1mb"` and `producerFlowControl="true"`.

**What to observe:** destination `MemoryPercentUsage`, broker-wide `MemoryPercentUsage`, `StorePercentUsage`, and latency of consecutive `SEND_OK` entries. Depending on cursor/paging, the broker may:

- Block some `send()` calls when destination memory has no room;
- Page the persistent backlog to KahaDB, allowing the producer to continue until **store** or another limit becomes the bottleneck;
- Reach thresholds at points that do not align exactly with payload bytes due to overhead and dispatch state.

**Do not assume** sending 1 MiB of payload means the next `send()` will definitely block; a **memory** limit is not the total capacity of a persistent queue. If the sender blocks, another terminal can run:

```bash
mvn -q compile exec:java "-Dexec.mainClass=lab.FlowControlProbe" "-Dexec.args=drain memory 5000"
```

Wait for the broker to update pending/cursor usage and see whether the sender makes progress again. If not, check **which quota is still full**; resources may not have been reclaimed yet or the blocker may be store rather than memory.

### 8.3. Persistent Store Pressure: `storeUsage`

Use the separate `lab.flow.store` queue with no consumers:

```bash
mvn -q compile exec:java "-Dexec.mainClass=lab.FlowControlProbe" "-Dexec.args=send store 20000 16"
```

Expected payload volume is about 312.5 MiB, exceeding `storeUsage=256 mb` in the lab configuration. If the persistence adapter is KahaDB and no eviction/purge policy applies, **the broker can hit the store quota before finishing all sends**. Exact timing depends on journal files, overhead, free space, and existing store state.

Watch **broker `StorePercentUsage`**. Once at the limit, synchronous producers may block or receive errors depending on `sendFailIfNoSpace`. Memory% at that time **need not be high**, because the queue can keep pending persistent messages in KahaDB.

To help free space:

```bash
mvn -q compile exec:java "-Dexec.mainClass=lab.FlowControlProbe" "-Dexec.args=drain store 12000"
```

If the sender stays blocked even after consumers ACK thousands of messages, do not rush to raise the quota. **KahaDB reclaims journal files based on file granularity and cleanup cycles**, so file size/`StorePercentUsage` does not drop immediately after each ACK. Check journal cleanup, broker logs, consumer backlog, and device limits; never delete journal files manually while the broker is running.

### 8.4. Temporary Store Pressure: `tempUsage`

Ensure `lab.flow.temp` is empty with no consumers. This queue is configured with `fileQueueCursor` and `producerFlowControl=false` to observe spooling when memory is insufficient:

```bash
mvn -q compile exec:java "-Dexec.mainClass=lab.FlowControlProbe" "-Dexec.args=send temp 10000 16"
```

Messages in this mode are sent `NON_PERSISTENT`. As the broker starts using the file cursor/temporary store for the pending backlog, `TempPercentUsage` can climb to the `64 mb` limit and trigger throttling at the temp layer. The actual spooling path depends on cursor configuration and broker version; **do not assume every `NON_PERSISTENT` send writes immediately to temp**.

If `TempPercentUsage` does not increase, check these conditions before concluding `tempUsage` has no effect:

1. Was `fileQueueCursor` actually loaded for `lab.flow.temp`?
2. Are messages still held in memory or dispatched to another consumer?
3. Is `TempPercentUsage` being read from the right broker and resource?
4. Was the load large enough to exceed the memory budget/cursor threshold?

To drain:

```bash
mvn -q compile exec:java "-Dexec.mainClass=lab.FlowControlProbe" "-Dexec.args=drain temp 10000"
```

If non-persistent messages are lost on a broker restart, **do not** treat that as flow control behavior: `NON_PERSISTENT` lacks the recovery guarantees of persistent messages. To test temp pressure, keep the broker running and avoid restarts between steps.

### 8.5. Controlled Switch from Blocking to Fail-Fast

Perform **in a new test run**, after recording and clearing the old backlog:

1. In the **inner `systemUsage`** (Section 5.2), change `sendFailIfNoSpace="false"` to `sendFailIfNoSpace="true"`.
2. Restart the lab broker and verify the effective value.
3. Run a load large enough to hit a **global quota**; observe responses from `send()`.
4. When conditions apply, `ResourceAllocationException` may occur, causing the producer to print `BROKER_RESOURCE_LIMIT` and exit instead of waiting indefinitely.
5. Compare `StorePercentUsage`/`TempPercentUsage`, send failure counts, and latency against block mode.

**Note:** `sendFailIfNoSpace` does not mean every time an individual queue hits `memoryLimit`, `ResourceAllocationException` is guaranteed to be thrown. This attribute belongs to **`SystemUsage`** and applies when the broker hits relevant resource exhaustion per version-supported mechanics. Check logs, metrics, and specific causes.

### 8.6. Expected Results Table

| Test | Prominent Broker Setting | Metric That Should Rise | What Producer May See |
|---|---|---|---|
| Baseline | No quota reached | Enqueue/Dequeue | `send()` completes, consumer ACKs. |
| Memory | `memoryLimit=1mb`, `producerFlowControl=true` | Destination `MemoryPercentUsage` or store via paging. | Latency rises/waits **or** continues via paging. |
| Store | `storeUsage=256mb`, persistent backlog | Broker `StorePercentUsage` | Blocks or errors when store quota fills. |
| Temp | `tempUsage=64mb`, file cursor, `NON_PERSISTENT` | Broker `TempPercentUsage` | Blocks or errors when temp store needs more room. |
| Fail-fast | `sendFailIfNoSpace=true` | A `SystemUsage` quota reaches its limit | `ResourceAllocationException` on sync send path when conditions apply. |

No **fabricated** throughput/latency numbers appear in the table because they depend on hardware and configuration. If a test does not hit quota as expected, **do not keep increasing load indefinitely**; check policies, cursors, broker version, and disk headroom first.

## 9. JMX and Logs: Identifying What Is Blocking Producers

ActiveMQ Classic exposes MBeans for broker/system usage and destinations. Displayed attribute names can vary by Classic version or JMX tool, though the following metric groups are especially useful:

| Tier | Metric Group | How to Read |
|---|---|---|
| **Broker/system usage** | `MemoryPercentUsage`, `StorePercentUsage`, `TempPercentUsage`, and corresponding limits if exposed. | Indicates pressure on broker-wide quotas; compare memory/store/temp individually. |
| **Destination queue** | `MemoryPercentUsage`, `QueueSize`, `EnqueueCount`, `DequeueCount`. | Shows whether the queue has a backlog, whether dispatch/ACK is progressing, and whether destination memory is full. |
| **Consumer/in-flight** | `ConsumerCount`, `InFlightCount`, `DispatchCount` if available. | Messages may be dispatched yet unacknowledged even as pending queue counts change. |
| **Broker resource/flow** | Producer blocked warnings, usage limit warnings, send failures/timeouts in logs. | Confirms backpressure signals and which quota was hit. |
| **OS/JVM** | Disk free, I/O latency, heap/GC, process threads, socket backlog. | Separates logical quotas from disk-full, GC pauses, network, or downstream stalls. |

Some Classic versions emit **advisories** for blocked producers or full destinations; they can aid observability, yet **do not rely solely on advisories** for business decisions. JMX/logs and client `send()` state provide corroborating evidence.

### 9.1. Sample Timeline to Collect

```text
T0  Producer SEND_OK seq=1200, p95 still low
T1  Destination MemoryPercentUsage approaches 100%
T2  Queue backlog grows, cursor begins paging (if supported)
T3  Broker StorePercentUsage rises; send latency p99 spikes
T4  Producer emits no new SEND_OK (send() is waiting)
T5  Consumer runs drain, dequeue/ACK increases
T6  Broker frees resources or cleanup completes
T7  Producer emits new SEND_OK / send() returns
```

This is **one possible sequence**, not a mandatory trace for every queue. A broker may hit store quota before memory; on non-persistent queues, pressure can go to temp. The goal of logging is to correlate **each sender stall** with **actual resource pressure**.

### 9.2. Three Questions When `send()` Is Very Slow

1. **Is the client sending synchronously or asynchronously?** If sync, wait time can include flow control, network, persistent store sync, and transactions. If async, a fast call does not prove the broker accepted the message.
2. **Which quota is full?** Compare destination memory with broker-wide memory, store, and temp. Do not look only at queue depth.
3. **Is there a path to free resources?** Are consumer ACKs, journal cleanup, temp cursor removal, or limit adjustments making progress? If not, backpressure can last indefinitely.

A producer blocked on `send()` will not necessarily throw a Java exception right away. A thread dump can reveal threads waiting on response/producer flow control or I/O; combine with broker metrics to distinguish quota throttling from network errors.

## 10. Designing Upstream Services to Withstand Backpressure

Producer flow control prevents the broker from **accepting infinitely**, yet it **does not automatically make the upstream application safe**. If 200 HTTP request threads call synchronous `send()` and all block because `storeUsage` is full, the web server can exhaust its worker threads while consumers sharing the same system need resources to drain the backlog. Hence backpressure entry points must be engineered, not just switched on in XML.

### 10.1. Separating Request Intake from Bounded Sending

```mermaid
flowchart LR
    HTTP["HTTP / API request"] --> AD["Admission control<br/>rate limit + bounded queue"]
    AD -->|"Admitted"| POOL["Bounded producer pool"]
    AD -->|"Overloaded"| REJ["429/503 or retry response"]
    POOL --> JMS["JMS synchronous send/commit"]
    JMS -->|"Success per contract"| OK["Return accepted status"]
    JMS -->|"Quota full / error"| BACK["Retry with backoff,<br/>capped attempts"]
    BACK -->|"Retry budget exhausted"| REJ
    JMS --> BR["ActiveMQ Classic"]
    BR --> CON["Consumers process + ACK"]
```

**Three boundaries to make explicit:**

1. **Admission limit:** how many requests upstream may keep in-flight and waiting on the broker; never let a thread pool turn into an unbounded "second queue."
2. **Delivery contract:** when does the API return `202 Accepted`? When written to an internal queue, when JMS `send/commit` succeeds, or when consumer business processing completes? Do not conflate these three moments.
3. **Retry contract:** resource errors can be retried, but require backoff/jitter and a **business idempotency key**. When a connection drops at the send boundary, the outcome can be unknown; retrying can produce a new message carrying the same business request.

Do not assume every `ResourceAllocationException` can be "fixed" by an immediate retry. If the queue is full due to an extended consumer outage, a retry storm only increases CPU/network load and delays recovery.

### 10.2. Avoiding Resource Wait Deadlocks

An application-level design bug that easily causes deadlocks:

```text
Thread A: producer.send() blocks because the queue is full.
Thread A: runs consumer.receive() after send() to clear the queue.
Yet Thread A never reaches receive() while send() is still waiting.
```

Always have **independent consumers** able to progress while producers are blocked. If producer and consumer share the same process, keep them on separate threads/sessions and ensure consumers never wait on mutexes, transactions, DB pools, or resources held by blocked producers.

### 10.3. Deadlines, Cancellation, and Unknown Errors

Real applications need sensible deadlines on the send path, but an HTTP-layer deadline **does not mean the broker automatically cancels an in-flight send**. A thread whose gateway request timed out may still be waiting for the JMS provider to respond. Before relying on send timeouts/reconnects, verify the **exact timeout API of your Classic client version**, connection close mechanics, and transaction state.

Distinguish clearly:

- **Broker actively rejected due to full capacity:** grounds to classify as a resource error and retry once space opens.
- **Client timed out or transport dropped:** the broker may have accepted the message; classify as **outcome unknown** unless proven otherwise.
- **Producer is currently blocking:** no result yet; do not spawn unbounded parallel retries for the same business request.

### 10.4. Sizing by Arrival and Consumption Rates

If producers send an average of `λ_in` messages/second and consumers process `λ_out` messages/second, the approximate backlog growth is:

\[
\Delta Q \approx \max(0,\lambda_{\mathrm{in}}-\lambda_{\mathrm{out}})\times T
\]

Total payload accumulated over `T` seconds is roughly `ΔQ × S`, where `S` is average message size. **This is payload alone**: store/temp usage also incurs headers, journal granularity, indexes/cursors, and cleanup lag. For bursts, calculate using p95/p99 arrival rates rather than averages alone.

Resource limits cannot fix a sustained `λ_in > λ_out` inequality: if producers are continuously faster than consumers, the queue **will eventually fill up** even if you grow the store from a few GB to hundreds of GB. Real solutions include increasing consumer capacity, reducing input rate, tuning batching/side effects, or changing data retention goals—not just raising XML limits.

## 11. Runbook When Producers Are Blocked or Repeatedly Receiving Errors

### 11.1. Diagnostic Procedure

1. **Pinpoint the stall:** `send()`, `Session.commit()`, or elsewhere? Inspect thread dumps/client logs and sync/async send config.
2. **Check broker-wide quotas:** `MemoryPercentUsage`, `StorePercentUsage`, `TempPercentUsage`, and effective limits; simultaneously inspect free disk/I/O latency/heap.
3. **Check the destination:** what are `producerFlowControl` and `memoryLimit` on the specific queue? Are `QueueSize`, `InFlightCount`, consumer count, and enqueue/dequeue progressing?
4. **Identify message path:** `PERSISTENT` into KahaDB or `NON_PERSISTENT` using a pending file cursor? Are scheduled/delayed messages or selectors preventing consumption?
5. **Find root cause:** dead consumers, slow processing, broken DLQ/expiry pipeline, journal cleanup not reclaiming, full filesystem, or quotas set too low for valid traffic?
6. **Recover safely:** throttle/rate-limit producers, restore consumers, ensure free disk space, monitor store/temp release; raise quotas only if headroom and approval exist.
7. **Prevent recurrence:** alert on backlog slope, resource percentages, message age, send/commit p99, fail-fast rates, and downstream capacity.

### 11.2. Incident and Mitigation Matrix

| Symptom | Possible Cause | Verification / Action |
|---|---|---|
| `send()` hangs when queue has no consumer | Flow control from destination memory or global store/temp pressure. | Check quota percentages, queue backlog, and thread dumps; run an **independent lab** consumer to drain. |
| Broker-wide `MemoryPercentUsage` low yet queue blocks | Destination `memoryLimit` reached or cursor/dispatch state stalled. | Check destination `MemoryPercentUsage` and policy match. |
| `StorePercentUsage` 100% while JVM heap is low | Persistent KahaDB store quota full. | Check journal file usage, disk free, cleanup, ACKs, and persistent queue backlog. |
| `TempPercentUsage` 100% while store% is low | Temporary cursor/store is full. | Check file cursors, non-persistent backlogs, temp directory, and policies; drain/throttle the right queue. |
| After draining thousands of messages, Store% stays high | KahaDB cannot reclaim journal files immediately; references remain or cleanup hasn't run. | Inspect KahaDB cleanup/logs; never delete journals manually. |
| `ResourceAllocationException` after config change | `sendFailIfNoSpace=true` and a relevant quota ran out of space. | Identify quota type, use bounded retry/backoff; avoid tight retry loops. |
| Async producer prints "sent OK" yet broker enqueue doesn't rise | Async send unconfirmed, async transport/resource error, or wrong destination. | Test with sync send, compare JMS IDs/ACKs, broker metrics, and logs. |
| Broker quotas not full yet sends are slow | Disk sync, network latency, GC, transaction contention, thread pools. | Inspect p99 disk I/O, heap/GC, and commit latency rather than blindly raising `memoryUsage`. |
| Broker runs out of physical space while Store% < 100% | Volume shared with temp/logs/OS files, or logical quota exceeds free disk. | Check filesystem headroom, isolate volumes/logs if needed. |
| Sender stays stuck even after consumers restart | Consumers not ACKing/committing, in-flight, wrong selector, or another quota full. | Check dequeue/ACK rates, in-flight, temp/store together. |
| Setting `producerFlowControl=false` stops blocking temporarily while disk surges | Backpressure shifted to store/temp tiers. | Restore proper policy, investigate backlog cause and downstream capacity. |

### 11.3. Safety Warnings for Production Adjustments

**Never** directly delete KahaDB/temp files in use by a running broker, never purge queues you do not own, and never expand `storeUsage` beyond free disk space. When a disk truly fills up, further writes can cause additional broker failures affecting other queues. Have a plan to halt ingress, back up, and recover via standard operational procedures.

Before changing production policies, record the current configuration, broker version, SLOs, backlog size, consumer throughput, heap limits, and volume capacity. If raising a quota only temporarily relieves blocking, establish new alert thresholds and a backlog drain plan; otherwise, you merely postpone the outage.

## 12. Scenario Exercises

**1.** Producers send persistent messages; the broker shows `MemoryPercentUsage=35%`, `StorePercentUsage=100%`, and `TempPercentUsage=2%`. Should you increase destination `memoryLimit`?

**Answer:** That is not a direct fix. The bottleneck is the **persistent store**; inspect KahaDB quota, journal cleanup, queue ACKs, and free disk. Raising `memoryLimit` does not create KahaDB space.

**2.** Queue `lab.flow.temp` receives non-persistent messages using `fileQueueCursor`. `TempPercentUsage` rises while `StorePercentUsage` barely changes. Does this make sense?

**Answer:** Yes. Non-persistent messages are spooled via the temporary cursor/store on their current path, without necessarily entering the persistent KahaDB store.

**3.** Changing `producerFlowControl=false` makes `send()` return to normal speed. Can we conclude the system is free of OOM/disk-full risk?

**Answer:** No. You may only have removed a destination-level backpressure gate; global memory, store, temp, and physical space remain bounded. Observe where the backlog moved.

**4.** `sendFailIfNoSpace=true` and a synchronous producer receives `ResourceAllocationException`. Should it retry continuously in a tight loop without sleeping?

**Answer:** No. Use exponential backoff with jitter, cap in-flight work and retry count, and give downstream time to free resources. Always attach a business idempotency key because other send failures can yield unknown outcomes.

**5.** A transacted sender calls `send()` 1,000 times very quickly, then `commit()` takes 15 seconds. Can `send()` latency be used to conclude the broker is not applying flow control?

**Answer:** No. In JMS transactions, the completion boundary is `commit()`; measure and handle timeouts/errors there, and cross-check broker resource metrics.

**6.** Consumers just ACKed 10,000 persistent messages, yet KahaDB file size has not decreased. Is the flow control policy definitely broken?

**Answer:** No. Journal cleanup/compaction and file granularity mean reclamation is not always instantaneous. Check references, cleanup intervals/logs, file allocation, and `StorePercentUsage` instead of deleting journals by hand.

**7.** A broker has `storeUsage=1gb`, yet the filesystem shared by KahaDB, temp, and logs has only 50 MiB left. Should alerting wait until `StorePercentUsage=100%`?

**Answer:** No. Logical quotas are independent of physical space; the filesystem can fill up first. Alert on free disk, projected backlog growth, and store/temp usage together.

**8.** A producer sees errors only after async sending; `producer.send()` itself stays fast. Why?

**Answer:** Async sends can return before the broker confirms resource/acceptance. To test backpressure, use the synchronous send path on the right Classic client or the callback/confirmation mechanism the application actually relies on.

## 13. Decision Summary

In **ActiveMQ Classic**, `memoryUsage`, `storeUsage`, and `tempUsage` are **three distinct resource budgets** inside `systemUsage`. `memoryLimit` and `producerFlowControl` throttle at the destination; `storeUsage` protects the persistent store; `tempUsage` protects the temporary cursor/store. When any tier runs out of room, the broker can **backpressure producers** or return errors depending on `sendFailIfNoSpace` and the JMS client send path.

To resolve issues properly, determine **which resource is full, why the backlog is growing, which cursor/store messages use, and whether the producer receives outcomes synchronously or asynchronously**. Use JMX, logs, client send latency, and consumption/ACK status to decide whether to **slow down ingress, scale consumer capacity, adjust cursors/quotas with headroom, or fail fast under control**. Never disable flow control or raise limits indefinitely just to make a `send()` test stop waiting.

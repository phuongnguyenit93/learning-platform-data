# Bindings journal, message journal, paging, and large-messages directory

> **Chapter:** Artemis Storage  
> **Scope:** Apache ActiveMQ Artemis in Java/JMS systems requiring durable queues, recovery after restart, large backlog handling, and large payload transfer. Content focuses on the four physical storage regions, their relationships, configuration, and verification tests; do not apply these paths or XML verbatim to ActiveMQ Classic.

When a persistent message has been sent successfully by a producer, its data does not necessarily reside in a single file named after the queue. Artemis uses multiple coordinated storage mechanisms: the **bindings journal** holds information about durable queues/bindings; the **message journal** records message records and transaction/acknowledgment state; **paging** offloads part of the pending message data to disk when an address exceeds its configured memory limit; and the **large-messages directory** stores the body content of large messages processed by the broker via the large-message path.

If you only back up the journal directory and omit paging or large-messages, the restore may be missing data. If you observe that the message journal does not shrink after a consumer ACKs, you cannot conclude that the broker is leaking. If you see a large file under `data/large-messages`, that also does not mean the address is paging.

**End-of-lesson goal:** by looking at the configuration, broker state, and the four directories, be able to explain **where data resides, when files are created, what is recovered, and what must never be deleted manually**.

## 1. Map of the four storage regions

Artemis uses four separate paths in broker configuration:

| Component | broker.xml parameter | What type of information does it store? | What not to mistake it for |
|---|---|---|---|
| **Bindings journal** | **bindings-directory** | Durable binding records: queue–address relationships and related metadata to rebuild the proper topology on broker startup | Not the place that holds all message payloads |
| **Message journal** | **journal-directory** | Durable message records, queue references, acknowledgments, and transaction/journal state needed for recovery | Not a JSON file or a separate file per message |
| **Paging store** | **paging-directory** | Page files containing paged messages from addresses that exceeded configured resource thresholds | Not a DLQ, archive, or the default store for all messages |
| **Large-message store** | **large-messages-directory** | Body data of large messages, typically as separate files linked to metadata/references managed by the broker | Not a directory dedicated to expired-TTL messages or messages in the DLQ |

Example structure observed in a broker instance:

~~~text
data/
├── bindings/          # Binding journal
├── journal/           # Message journal
├── paging/            # Page files, grouped by address
└── large-messages/    # Bodies of large messages
~~~

Directory names under **data/** are a common deployment convention, **not mandatory paths**. Actual locations are determined by `broker.xml`, the working directory when starting the broker, instance/container configuration, and deployment options.

### 1.1. Four data paths, not four message types

~~~mermaid
flowchart TD
    A["Java/JMS Client"] --> B["Artemis address / routing"]
    B --> C{"Operation type and state"}
    C -->|Create durable queue/binding| BJ["Bindings journal"]
    C -->|Durable normal message / ACK / TX| MJ["Message journal"]
    C -->|Address exceeds threshold and PAGE policy| PG["Paging store"]
    C -->|Payload reaches large-message threshold| LG["Large-messages directory"]
    LG --- MJ
    PG --- MJ
    MJ --> Q["Queue / delivery / recovery"]
    BJ --> Q
~~~

The diagram represents **roles**, and does not assert that the broker always writes in the exact sequence of the arrows. A single message can involve **multiple** regions: a large-message body resides in its own store while its state/reference is tied to the journal; a paged message has its content in a page file while its consumption/cursor state is tracked by the broker for recovery.

**Correct classification questions:**

- "Will this queue still exist after a restart?" → check the **binding** and queue policies.
- "Will an un-ACKed durable message survive a restart?" → check the relevant **message journal/paging/large-message data** and commit.
- "Why is the broker offloading backlog to disk?" → check the **paging policy and address memory**.
- "Why is a 20 MiB payload stored in a separate file?" → check the **large-message threshold and client protocol**.

## 2. Bindings journal: recovering queue/binding structure

The bindings journal stores the durable information the broker needs to rebuild the message-management topology, especially **queue bindings** and the relationship between queues and addresses. This is metadata about **where messages are routed/held**, not a copy of each message's body data.

For example, with an ANYCAST address and a durable queue:

~~~xml
<addresses>
    <address name="orders.charge.commands.v1">
        <anycast>
            <queue name="orders.charge.commands.v1"
                   durable="true"/>
        </anycast>
    </address>
</addresses>
~~~

When the broker starts up, static configuration and durable binding state work together to determine which queues are active. A queue created via the management interface or via auto-creation may have a different lifecycle from a statically declared queue; whether it is preserved across restarts also depends on **durability, queue origin, and auto-delete policies**.

### 2.1. What can and cannot the bindings journal answer?

| Question | Is the bindings journal involved? | What else to inspect |
|---|---|---|
| Why does a durable queue reappear after a restart? | **Yes** | `broker.xml`, queue metadata, and create/delete policies |
| Which address is a queue bound to? | **Yes** | Routing type, filter, and management metadata |
| What body does a specific message have? | **Not the primary source** | Message journal, paging, or large-message store |
| How many pending/delivering messages does a queue currently have? | Cannot conclude by reading bindings files alone | Management counters and message state |
| Does deleting a queue keep the queue's data in the journal forever? | Cannot infer that | Queue deletion operation, references, and reclaim/compaction mechanisms |

**Operational note:** a misnamed queue created by auto-create does not necessarily disappear after the application disconnects. If the broker retains that binding, it continues to appear in the management console or after restart according to its corresponding state/policy. To clean it up, use **destination management procedures**, not deleting files in `bindings/`.

### 2.2. Experiment to verify bindings

1. On the **lab broker**, record the initial list of queues and addresses.
2. Provision a durable queue **lab.storage.bindings.v1** via `broker.xml` or an authorized management tool.
3. Verify that the queue exists and ANYCAST routing is correct; no message needs to be sent.
4. Perform a controlled broker restart and confirm the queue is still recognized.
5. Delete the queue via an authorized API/console after ensuring the queue contains no messages that need to be kept.
6. Restart again and confirm the result according to the current auto-create/provision policies.

**Do not edit bindings journal file contents with a text editor** and do not delete files directly in place of administrative operations. Metadata records are part of the recovery state and are linked to message references.

## 3. Message journal: durable messages, ACKs, and transactions

Artemis's message journal is a durable write mechanism based on **journal records**, rather than creating a separate file per regular message. It contains the records required for message persistence, references, acknowledgments, and related transaction state.

Visualizing the lifecycle of a persistent message with a durable queue:

~~~mermaid
sequenceDiagram
    participant P as JMS Producer
    participant B as Artemis Broker
    participant J as Message journal
    participant C as JMS Consumer
    P->>B: send PERSISTENT message
    B->>J: Write message / reference records
    P->>B: commit transaction (if transacted)
    B->>J: Commit records per journal policy
    B-->>P: Send / commit result
    B->>C: Deliver message
    C->>B: ACK or commit receive
    B->>J: Record completion / ACK
    B->>B: Reclaim/reuse journal records when eligible
~~~

**Do not equate "`send` returned" with "consumer ACK".** Send/commit reflects the producer side and send transaction outcome; the consumer must receive and acknowledge independently. After an ACK, the broker does not necessarily shrink journal files immediately: the journal can reuse files, maintain a pool, and run compaction at other times.

### 3.1. What can be recovered

Under the conditions **persistence-enabled=true**, a durable queue/destination, a **DeliveryMode.PERSISTENT** message, and a send transaction committed according to durability configuration:

- Messages that have not completed consumption can be recovered after a broker **restart** if the relevant storage files are consistent and intact.
- If a message has already been validly ACKed/committed by a consumer, that message does not come back simply because the broker restarts.
- If a producer or consumer encounters an **in-doubt commit** right at disconnect time, the application may not know whether the transaction succeeded on the broker; **idempotency** is required to handle retries.
- **NON_PERSISTENT** does not receive the same durability promise, even if its payload/metadata temporarily appears in buffering or paging mechanisms.
- Persistent data **does not automatically protect against disk loss, filesystem corruption, misconfigured sync, or intentional queue deletion**.

### 3.2. What does an ACK do to the message journal?

An ACK/commit lets the broker know that a reference has been processed; the broker can then free records that are no longer needed. There is no simple 1-to-1 relationship between **one ACK** and **one journal file deleted**.

~~~text
Before consuming:
  Journal records: [M1] [M2] [M3] [reference data...]

After consumer ACKs M1, M2:
  Journal has completion / reference lifecycle information.
  Physical files may remain for reuse or compaction.

After all messages are ACKed:
  Queue count = 0 does not mean journal directory = 0 bytes.
~~~

With transactions, the journal may write **prepare/commit/rollback** records depending on mode and API. Do not delete journal files to "speed up freeing disk space" while serving traffic: this easily corrupts recovery state and causes data loss.

### 3.3. NIO and ASYNCIO

Artemis provides different ways to write the journal. **NIO** uses Java NIO, convenient across many environments. **ASYNCIO** leverages native asynchronous I/O when the platform and native dependencies support it, typically involving Linux/`libaio`.

~~~xml
<!-- Core configuration fragment illustrating journal portability in the lab -->
<journal-type>NIO</journal-type>
<journal-file-size>10485760</journal-file-size>
<journal-min-files>2</journal-min-files>
~~~

- **journal-type** selects the I/O mechanism and does not change the meaning of ACK/JMS transactions.
- **journal-file-size** is the size of each journal file in bytes in the illustrative config, not the maximum size of any JMS message.
- **journal-min-files** manages the minimum number of journal files to reduce allocation overhead; it should not be interpreted as the number of stored messages.
- **journal-sync-transactional** and **journal-sync-non-transactional** affect the durability/latency trade-off; do not disable sync in production solely for higher throughput without evaluating power-loss/crash scenarios and durability commitments.

When benchmarking, measure **send/commit latency, throughput, ACK rate, and volume I/O latency**. A slow message journal may be caused by storage rather than a slow Java consumer.

## 4. Paging: when backlog exceeds the memory threshold per address

**Paging** is a mechanism to control keeping messages in memory. When an address reaches its configured resource limit and its policy is **PAGE**, the broker writes the relevant messages to **page files** on disk to avoid holding the entire backlog in RAM.

**Paging does not mean messages went to DLQ, expired, or have no consumers.** It is a storage strategy when backlog grows.

### 4.1. Mechanism example

~~~text
Address: lab.storage.page.v1
  max-size-bytes: 1 MiB
  page-size-bytes: 512 KiB
  address-full-policy: PAGE

When producer sends faster than consumer:
  Messages in memory grow
  → exceeds address threshold
  → broker switches to paging
  → part of the messages reside in page files on disk
  → consumer continues reading messages via paging cursor
  → page files are cleaned up when no longer needed by subscriptions/queues
~~~

Key points:

- The **trigger threshold** belongs to the **address**, not simply "one 1 MiB limit per queue". With multicast, multiple subscriptions/queues attached to an address can affect how consumption information is managed.
- **page-size-bytes** guides the size of each page file, **not** the total paging disk usage limit.
- Paging does not mean the broker has run out of physical RAM; it is a mechanism based on **address size/policy**. Counters and size calculation depend on version/configuration.
- When consumers catch up with the backlog, the broker can exit paging mode and clean up unneeded page files. Not every ACK immediately makes a page file disappear.
- If the disk continues to fill up, paging cannot replace capacity planning. On a full disk, producers or the broker may fail/stall depending on handling mechanisms.

### 4.2. Configuring address-settings

~~~xml
<!-- Artemis broker.xml configuration fragment -->
<address-settings>
    <address-setting match="lab.storage.page.v1">
        <address-full-policy>PAGE</address-full-policy>
        <max-size-bytes>1048576</max-size-bytes>
        <page-size-bytes>524288</page-size-bytes>
    </address-setting>
</address-settings>
~~~

These values are for the **lab** only: the address is allowed a 1 MiB threshold and roughly 512 KiB page files. In production, choose limits based on memory, throughput, message size, number of subscriptions, and disk I/O capacity. If the deployment includes **max-size-bytes-reject-threshold** or other limits, inspect the effective configuration so you do not infer that the PAGE policy automatically allows unbounded resource usage.

### 4.3. How does paging relate to multiple queues?

A **MULTICAST** address has multiple subscription queues. Payloads are handled in the paging store tied to the **address**, while each subscription/queue's consumption progress must be tracked by the broker. Therefore:

~~~text
Address: orders.events.v1 (MULTICAST; paging active)
  ├── inventory-subscription     nearly caught up
  └── audit-subscription         2 hours behind

Page files may still be needed because audit-subscription has not consumed them yet.
~~~

You must not delete page files just because **one consumer/queue** has ACKed all of its messages. Depending on the broker's cursor/cleanup behavior, a slow subscription can keep page files around longer than expected.

### 4.4. How paging differs from other address-full-policy options

| Policy | Idea | Behavior to verify |
|---|---|---|
| **PAGE** | Offloads messages to page files when the address reaches the threshold | Increased disk I/O and capacity usage; backlog can grow large |
| **BLOCK** | Applies backpressure, blocking producers when full | Producer latency increases or times out; does not write unboundedly |
| **FAIL** | Rejects when the limit is hit | Producer receives an error per client/protocol |
| **DROP** | Drops messages per policy when over limit | Only use when message loss is acceptable |

Do not confuse **PAGE** with "guaranteeing persistence". A **NON_PERSISTENT** message can be paged to control RAM, yet still lacks the recovery contract of a committed persistent message.

## 5. Large messages: bodies stored separately, not due to address paging

Artemis has a **large-message** processing path to avoid forcing clients/brokers to hold an entire large payload in memory. With supported clients/protocols and an appropriate threshold, the broker stores the large-message **body** in **large-messages-directory**, while related metadata/references are managed via the journal and queue state.

~~~mermaid
flowchart LR
    C["JMS client<br/>large payload"] --> N["Artemis large-message protocol / streaming"]
    N --> L["large-messages/<message-body-file>"]
    N --> J["Message journal: metadata / references"]
    J --> Q["Queue binding and delivery"]
    L --> Q
~~~

**Distinguish two independent dimensions:**

- **Large-message path**: the size/transfer mode of **a single message** exceeds the threshold handled by client/broker.
- **Paging path**: the total backlog/size of **an address** exceeds the configured threshold.

Therefore you can encounter:

| Case | Large message? | Paging? |
|---|---|---|
| 100 small messages, no backlog | Usually no | Usually no |
| Thousands of 16 KiB messages, consumer stopped | Depends on threshold, assuming no | **Possible** |
| One 2 MiB message, address not under memory pressure | **Possible** | Not necessarily |
| Many large messages, very slow consumer | **Possible** | **Also possible** |

Do not claim that any payload "larger than 100 KiB" always uses the exact same large-message path across every protocol. The **minLargeMessageSize** threshold, body encoding, and client protocol/version have real effects. Especially when switching **Core JMS → AMQP/STOMP/bridge**, verify how the broker handles payloads.

### 5.1. How long does a large-message file live?

The body file exists as long as the broker still needs that message (or its references). After eligible ACK/expiry/deletion, Artemis has a mechanism to reclaim the file. However, cleanup may not occur at the exact moment of an ACK due to in-flight state, transactions, paging, multiple queue references, or internal cleanup scheduling.

If you see a large-message file remaining after a consumer ACKs:

1. Check whether the message still has references in other queues/subscriptions.
2. Check in-flight state, transactions, scheduled delivery, paging, and expiry.
3. Verify the broker is running and cleanup is not failing.
4. Compare after a stabilization period using management metrics and directory usage.
5. Do not manually delete the file just because **one queue's** count dropped to 0.

### 5.2. With Java/JMS clients

The Artemis JMS client can use a large-message threshold; example Core Netty client URL in the lab:

~~~text
tcp://localhost:61616?minLargeMessageSize=131072
~~~

This URI only illustrates an **Artemis JMS client supporting that option**. If your client/protocol version does not recognize the parameter or configures it differently, configure it via the appropriate API/connection factory and **verify the actual files**. To trigger clearly in the test, send a **2 MiB** message body, well above the 128 KiB threshold.

For very large payloads in real applications, consider the **streaming** approach supported by the Artemis client instead of allocating huge byte arrays; the example below intentionally uses a modest array per lab standards, not an optimal pattern for gigabyte payloads.

## 6. Configuring broker.xml: separating paths and policies

These are **Artemis fragments** to merge into the corresponding elements of an existing `broker.xml`, **not a complete XML file**. Values under **/srv/mq/artemis/data** explain storage locations for a Linux lab instance; on Windows/containers, choose appropriate mounted paths.

### 6.1. Core storage directories

~~~xml
<!-- Elements belonging to Artemis core configuration -->
<persistence-enabled>true</persistence-enabled>

<bindings-directory>/srv/mq/artemis/data/bindings</bindings-directory>
<journal-directory>/srv/mq/artemis/data/journal</journal-directory>
<paging-directory>/srv/mq/artemis/data/paging</paging-directory>
<large-messages-directory>/srv/mq/artemis/data/large-messages</large-messages-directory>

<!-- NIO so the example does not depend on native ASYNCIO -->
<journal-type>NIO</journal-type>
<journal-file-size>10485760</journal-file-size>
<journal-min-files>2</journal-min-files>
~~~

These directories must have read/write permissions for the broker process and sufficient disk capacity for backlog, logs, and temporary files. Some deployments use relative paths **data/**; in that case, determine the absolute path from the actual environment rather than inferring it from the repository path.

**Do not put journal, paging, and large-messages on one small volume and assume splitting into three directories isolates resource limits.** Separating physical/virtual volumes can help isolate capacity or I/O, but it affects snapshot consistency and recoverability; they must be designed to stay synchronized.

### 6.2. Lab queues and dedicated paging policy

~~~xml
<!-- Fragment inside <addresses> -->
<addresses>
    <address name="lab.storage.page.v1">
        <anycast>
            <queue name="lab.storage.page.v1" durable="true"/>
        </anycast>
    </address>
    <address name="lab.storage.large.v1">
        <anycast>
            <queue name="lab.storage.large.v1" durable="true"/>
        </anycast>
    </address>
</addresses>
~~~

~~~xml
<!-- Fragment inside <address-settings> -->
<address-settings>
    <address-setting match="lab.storage.page.v1">
        <address-full-policy>PAGE</address-full-policy>
        <max-size-bytes>1048576</max-size-bytes>
        <page-size-bytes>524288</page-size-bytes>
    </address-setting>
</address-settings>
~~~

Only **lab.storage.page.v1** is given a small paging threshold in this example. **lab.storage.large.v1** is used to isolate the large-message test and avoid confusing page files with large-message files.

If the broker already has **addresses** or **address-settings** elements, **insert the new entries into the existing elements** rather than creating duplicate root elements in `broker.xml`. After changing configuration, use the reload/restart procedure supported by your version and **verify it took effect** rather than assuming editing the file on disk applied it.

## 7. Java/JMS lab: triggering paging and large-message independently

This lab intentionally uses **two test queues** to distinguish the mechanisms. Do not run it on a DLQ or a real business queue.

**Prerequisites:**

- An Artemis broker running with persistence and the directories from section 6; both ANYCAST queues provisioned.
- Client **org.apache.activemq:artemis-jms-client** compatible with **javax.jms** (JMS 2.x) and the broker version. If your project uses **jakarta.jms**, adjust the dependency/imports consistently.
- Environment: **MQ_URL**, **MQ_USER**, **MQ_PASSWORD**. For example, `MQ_URL` is a Core client URI with **minLargeMessageSize=131072**, ensuring 16 KiB messages stay below the threshold while 2 MiB messages exceed it.
- No other consumers on either queue while observing backlog growth.
- Run tests only on a storage volume with sufficient space; do not intentionally fill disk to the point of affecting other brokers.

### 7.1. One program with four modes

~~~java
import java.util.Arrays;
import javax.jms.BytesMessage;
import javax.jms.ConnectionFactory;
import javax.jms.DeliveryMode;
import javax.jms.JMSConsumer;
import javax.jms.JMSContext;
import javax.jms.JMSProducer;
import javax.jms.Message;
import javax.jms.Queue;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public final class ArtemisStorageProbe {
    private static final String PAGE = "lab.storage.page.v1";
    private static final String LARGE = "lab.storage.large.v1";

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                "Use: flood-page | send-large | drain-page | drain-large");
        }

        ConnectionFactory factory = new ActiveMQConnectionFactory(
            required("MQ_URL"));

        try (JMSContext ctx = factory.createContext(
                required("MQ_USER"),
                required("MQ_PASSWORD"),
                JMSContext.SESSION_TRANSACTED)) {

            switch (args[0]) {
                case "flood-page":
                    floodPage(ctx);
                    break;
                case "send-large":
                    sendLarge(ctx);
                    break;
                case "drain-page":
                    drain(ctx, PAGE);
                    break;
                case "drain-large":
                    drain(ctx, LARGE);
                    break;
                default:
                    throw new IllegalArgumentException("Unknown mode");
            }
        }
    }

    private static void floodPage(JMSContext ctx) throws Exception {
        Queue queue = ctx.createQueue(PAGE);
        JMSProducer producer = ctx.createProducer()
            .setDeliveryMode(DeliveryMode.PERSISTENT);

        // Message smaller than the 128 KiB large-message threshold.
        byte[] payload = new byte[16 * 1024];
        Arrays.fill(payload, (byte) 65);

        for (int i = 0; i < 400; i++) {
            BytesMessage message = ctx.createBytesMessage();
            message.writeBytes(payload);
            message.setIntProperty("labSequence", i);
            producer.send(queue, message);

            // Commit in batches to observe backlog growing gradually.
            if ((i + 1) % 16 == 0) {
                ctx.commit();
                System.out.println("Committed " + (i + 1));
            }
        }
    }

    private static void sendLarge(JMSContext ctx) throws Exception {
        Queue queue = ctx.createQueue(LARGE);
        byte[] payload = new byte[2 * 1024 * 1024];
        Arrays.fill(payload, (byte) 66);

        BytesMessage message = ctx.createBytesMessage();
        message.writeBytes(payload);
        message.setStringProperty("labKind", "large");

        ctx.createProducer()
            .setDeliveryMode(DeliveryMode.PERSISTENT)
            .send(queue, message);
        ctx.commit();

        System.out.println("Committed large message, JMSMessageID="
            + message.getJMSMessageID());
    }

    private static void drain(JMSContext ctx, String name)
            throws Exception {
        Queue queue = ctx.createQueue(name);
        JMSConsumer consumer = ctx.createConsumer(queue);

        int consumed = 0;
        try {
            for (;;) {
                Message message = consumer.receive(1000);
                if (message == null) {
                    break;
                }
                // Lab only acknowledges and releases the message.
                // Production systems must perform business processing before commit.
                ctx.commit();
                consumed++;
            }
        } finally {
            consumer.close();
        }

        System.out.println("Committed receives=" + consumed);
    }

    private static String required(String key) {
        String value = System.getenv(key);
        if (value == null || value.trim().isEmpty()) {
            throw new IllegalArgumentException("Missing env: " + key);
        }
        return value;
    }
}
~~~

**Do not treat a returned commit as proof of safety against every type of power loss.** The outcome also depends on journal sync configuration, storage durability, and device health. This lab primarily verifies **storage paths and file lifecycles**.

### 7.2. Test A — bindings journal

1. Provision the two queues but **do not send any messages yet**.
2. Inspect via the management console: verify address, queue name, durable flag, and binding.
3. Record baseline sizes of the four directories.
4. Restart the lab broker normally; read the queue list again.
5. Explain why durable queues can exist when they have no messages.

**Expected:** topology is rebuilt/applied properly; **no message payload is needed in the journal for a queue to exist**. Do not try to deduce individual records by opening binary journal files.

### 7.3. Test B — message journal, without paging

1. Keep **lab.storage.large.v1** empty.
2. You can send a separate small **persistent TextMessage** below the large-message threshold via JMS to test the normal message path; avoid using the 2 MiB payload from the later step.
3. Read queue pending count, journal disk usage, and relevant records/metrics.
4. Restart the lab broker; verify that the un-ACKed message can still be received.
5. Commit the receive; wait for the broker to stabilize, then record queue count and journal size.
6. Do not expect journal files to disappear immediately when queue count reaches 0.

**Expected:** un-ACKed durable messages survive normal restarts, but journal files may still remain due to file reuse and compaction policies.

### 7.4. Test C — triggering paging with many small messages

1. Do not run a consumer on **lab.storage.page.v1**.
2. Run **flood-page**, sending **400 × 16 KiB ≈ 6.25 MiB** of payload plus overhead, well above the **1 MiB** lab threshold.
3. While sending, check the address's **paging** state via console/management.
4. Observe files under **paging-directory** and the pending message count.
5. Restart the lab broker after committing the entire batch, and confirm pending messages are recovered.
6. Run **drain-page**; wait for unreferenced page files to be cleaned up.
7. Record file count, consumed message count, and final paging state.

**Expected:** the address enters paging, creates page files, and releases them after the backlog is consumed. Whether a file is visible at a given moment depends on cursor state, transactions, and cleanup; **check both management state and the directory**, not just a directory listing.

### 7.5. Test D — a single large message without a large backlog

1. Keep **lab.storage.large.v1** empty and do not set a small `max-size-bytes` like on the paging queue.
2. Configure the Artemis client threshold **minLargeMessageSize=131072** in the manner supported by your version.
3. Run **send-large** to send the **2 MiB** payload and commit.
4. Observe the new body file in **large-messages-directory**; check queue count and message size via the management view.
5. Restart the broker; run **drain-large** and confirm the message can be received and ACKed/committed.
6. Wait for the broker to clean up the large-message body once no references remain; check the directory.
7. Repeat while intentionally keeping the consumer offline to confirm the file persists longer.

**Expected:** the large-message body is stored via the large-message mechanism even though the queue does not need paging. After ACK and cleanup, unused files may disappear. Do not manually delete files while they are managed by the broker.

### 7.6. Results table to submit

| Test | Bindings | Journal | Paging | Large messages | Key evidence |
|---|---|---|---|---|---|
| Provision empty queues | Has binding/topology | No body needed | No | No | Queues exist after restart |
| Send small persistent | No major topology change | Message/ref/ACK | No if not full | No | Receive after restart, ACK |
| Flood 400 small messages | No major topology change | Related state present | **May have page files** | No if below threshold | Paging state, drain, and cleanup |
| Send one 2 MiB large payload | No major topology change | Related metadata/reference | Not required | **May have body file** | File/body lifecycle, threshold |
| ACK entire backlog | Binding still exists | Reclaim/reuse records | Cleaned when no references remain | Cleaned when no references remain | Queue count and disk do not necessarily drop to 0 |

## 8. Inspecting files on disk: observe without interfering

On a Linux Artemis instance using the illustrative paths from section 6, you can perform **read-only** inspection:

~~~bash
du -sh /srv/mq/artemis/data/bindings
du -sh /srv/mq/artemis/data/journal
du -sh /srv/mq/artemis/data/paging
du -sh /srv/mq/artemis/data/large-messages

find /srv/mq/artemis/data/paging -type f -name '*.page' -print
find /srv/mq/artemis/data/large-messages -type f -print
~~~

The output is only an **instantaneous snapshot of the filesystem**:

- The journal may hold preallocated files or files already available for reuse.
- Page files may be actively created/deleted while consumers run.
- Large-message files may be actively written while producers stream payloads.
- Queue/message counts in the management view may lag or differ slightly in timing from disk measurement commands.

**Do not modify, rename, or delete any file in the four directories while the broker is running.** Files are logically linked through journal references and recovery metadata; deleting a file that looks "old" can lose messages or prevent the broker from recovering.

### 8.1. Disk size behavior does not equate to lost messages

For example, queue pending drops from 10,000 to 0, yet **journal-directory** still uses 2 GiB. This can happen because journal files are reused or compaction has not run yet. Check:

1. Have queue pending and delivering counts reached the expected state?
2. Are there other durable messages on the broker, in a DLQ, scheduled deliveries, or slow subscriptions?
3. Are the journal file pool/`min-files`, compaction, and logs behaving normally?
4. Do paging and large-message directories still hold references?
5. Is disk usage **continuing to grow without bound**, or fluctuating around a stable level?

Do not use `rm -rf data/journal` as a way to reclaim space.

## 9. Crash recovery and backup: maintaining consistency across all four regions

For a persistent broker, **a backup containing only `journal-directory` is usually not a complete backup**. If messages are paged, their contents may be in `paging-directory`; if there are large messages, their bodies may be in `large-messages-directory`; the bindings journal is needed to restore the proper topology.

### 9.1. Risk matrix when part of storage is missing

| Component missing on restore | Risk |
|---|---|
| **bindings-directory** | Cannot properly restore binding/queue metadata; journal messages may lack proper reference targets |
| **journal-directory** | Missing durable message/ACK/transaction state; cannot rebuild backlog from queue bindings alone |
| **paging-directory** | Messages or paging states currently needed may be incomplete |
| **large-messages-directory** | Referenced large-message bodies may be missing |
| **broker.xml and security/config** | Routing, policies, and permissions may change after restore even if data files remain |

**Do not mix snapshots of the four directories from different points in time.** A page file created at 14:03 may be referenced by a journal/cursor for the same state; if the journal is from 14:05 while paging is from 14:00, the restore can be inconsistent.

### 9.2. Safe backup methods

Prefer one of the methods supported by the product/deployment:

1. **Offline backup:** cleanly stop the broker, confirm no writing processes remain, then back up **all required storage and configuration together**.
2. **Consistent storage snapshot:** use an appropriate quiesce/snapshot mechanism to capture a consistent dataset across all relevant volumes; if the four directories span multiple volumes, they must be snapshotted consistently at **the same logical point in time**.
3. **Appropriate HA/replication:** verify backup/replica roles, journal/paging/large-message state, and failover procedures; **replication does not automatically replace historical backups** against accidental deletion.

Do not rely on **copying open files one by one** with a tool uncoordinated with the broker as a recovery guarantee. You may capture partially written files and inconsistent cross-directory state.

### 9.3. What must a restore test prove?

On a test broker restored from backup:

- Durable queues have the right address, routing type, and required metadata.
- Pending message counts are accounted for relative to the **snapshot point**, not just total bytes on disk.
- Un-ACKed persistent small messages can be consumed/committed.
- Large-message bodies can be read completely, not just metadata records.
- Messages in paging can still be drained without missing page/file errors.
- ACLs and policies match the backup.
- After draining, the journal/paging/large-message lifecycle reports no errors.
- Production applications **do not** accidentally connect to the restored broker when that data is for testing only; avoid duplicate message emission/side effects.

**Distinguish restart from crash:** a clean stop/start demonstrates basic persistence, but does not simulate power loss mid-journal write/commit or failover. For critical durability goals, run additional fault-injection tests in an authorized environment and reconcile producer/consumer IDs.

## 10. Common incidents and proper triage

### 10.1. Paging disk grows rapidly while heap does not increase proportionally

**Symptoms:** page file count rises, queue pending rises, broker memory has not hit machine limits.

**Likely cause:** the address entered paging mode due to `max-size-bytes`/`address-full-policy`, producers are faster than consumers, or a subscriber is slow.

**Investigation:** measure per-address paging state, backlog, oldest message age, consumer count/rate, and disk usage. If needed, throttle producers via backpressure, scale consumers, or address the slow subscription. **Do not delete page files to free disk.**

### 10.2. Journal directory stays large even when queues are empty

**Likely cause:** the file pool is retained for reuse, compaction/reclamation has not occurred yet, or the broker still holds messages/references elsewhere.

**Investigation:** check queue/ACK metrics, journal configuration, logs, disk growth rate, and other addresses with backlogs. Do not infer from `du -sh` that all those bytes represent unprocessed messages.

### 10.3. Large-messages directory is full

**Likely cause:** many large payloads, messages held by a slow consumer, an un-ACKed subscription, broker cleanup errors, or files actively being written.

**Investigation:** message/queue references, consumer progress, size and age of large messages, streaming clients, TTL/expiry, and broker logs. If files are genuinely orphaned, follow the tools and procedures for your exact Artemis version; **do not delete files based on timestamps**.

### 10.4. Queues survive restart but messages are missing

**Hypotheses to check:**

- The queue exists via binding, but messages were sent as **NON_PERSISTENT**, uncommitted, or the producer was unsure whether `send` succeeded.
- The broker already ACKed/expired/deleted the messages before restart.
- Persistence was disabled or the journal/data path pointed to a **new/empty volume** on container restart.
- The paging/large-message directory was lost or excluded from backup.
- The application is reading from a **different broker instance or queue**.
- Disk corruption occurred or an administrative action deleted the queue/messages.

Do not conclude "the bindings journal is intact so messages must be intact." Those two functions are distinct.

### 10.5. Broker reports missing page or large-message file errors

**Do not create an empty dummy file with the same name** to let the broker get past startup. Isolate the instance, save logs/snapshots for investigation, verify backup/HA consistency, and recover using verified product procedures. A fake file can make data reconciliation harder.

### 10.6. I/O saturation increases send/commit latency

**Likely cause:** the message journal must flush frequently, paging increases disk load, large messages are written to the same volume, or the storage backend is slow.

**Investigate in order:** producer/consumer throughput → broker paging state → journal sync metrics/logs → filesystem I/O latency → disk space/inodes → network storage latency → `journal-type` and file pool configuration. Optimize I/O by measuring; do not disable durability flags before identifying the root cause.

## 11. Operational decisions: placing data and tracking metrics

### 11.1. Volume design recommendations

- **Bindings + journal:** prioritize durability and stable write latency; consistent backup/restore.
- **Paging:** provision capacity for abnormal backlog growth and alert on usage growth rate; you may separate volumes to isolate pressure, but must still take consistent snapshots.
- **Large messages:** budget for payload sizes, concurrent in-flight transfers, and ACK windows; avoid letting large files fill the volume hosting the journal.
- **Container/Kubernetes:** mount persistent volumes appropriately and verify the broker instance actually uses the mounted paths after redeployment. Do not mount only the journal while leaving paging/large-messages on an ephemeral filesystem.
- **HA:** verify whether the shared-store or replication policy covers all four parts in your specific topology.

Separating directories **does not equate** to having replication, quotas, or data-loss protection. Storage reliability comes from configuration, hardware, snapshots, broker recovery, and coordinated operational procedures.

### 11.2. Minimum monitoring

| Metric | Why it is needed |
|---|---|
| **Queue `messageCount` / `deliveringCount` / `consumerCount`** | Shows backlog and consumption progress |
| **Address paging state, page count, page disk usage** | Distinguishes RAM/address bottlenecks from queue bottlenecks |
| **Message journal disk usage, write/commit latency** | Detects I/O pressure and un-reclaimed signs |
| **Large-message file count / bytes / age** | Detects large payloads held unusually long |
| **Persistent vs. non-persistent send rates** | Explains recoverability after restart |
| **Disk free bytes, inodes, I/O latency on all volumes** | Paging and large messages can exhaust disk |
| **Message age / throughput / DLQ rate** | Shows whether backlog is being drained |
| **Broker restarts, recovery errors, missing file logs** | Detects storage inconsistencies |
| **Backup timestamps and restore drill results** | Proves recoverability, not merely that backup files exist |

Do not alert solely on **"disk 90%"**. With rapidly growing paging, calculate **time-to-full** based on write rate and current consumption capacity. When nearing full disk, safe actions are usually **throttling or blocking producers in a controlled manner**, expanding storage per runbook, and restoring consumers—not deleting page/journal records to buy time.

## 12. Review questions and final exercises

### Scenario A — Queue remains after restart but is empty

A durable ANYCAST queue still appears in the console after restart, but 1,000 previous messages are gone.

**Task:** list at least four hypotheses; distinguish the **bindings journal** from the **message journal**; check persistent delivery mode, commit/ACK, broker paths, and paging/large-message storage before concluding data loss.

**Key takeaway:** the existence of a queue **is not proof** that un-ACKed messages were preserved.

### Scenario B — 15 GiB backlog while broker memory stays stable

2 million small messages are pending on an address configured with **PAGE**; disk usage in the paging directory rises.

**Task:** explain the per-address mechanism, the role of `page-size-bytes`, why a slow subscriber can retain page files, and three operational mitigations **without manually deleting files**.

**Key takeaway:** paging manages backlog using disk, and is not a solution when disk capacity is insufficient.

### Scenario C — Large-message file remains after queue consumer ACKed

A 20 MiB message body has a file under `large-messages/`. Queue A's consumer ACKed, yet the file has not disappeared.

**Task:** check references in other queues/subscriptions, in-flight state, transactions/cleanup, and paging; explain why files must not be deleted by timestamp.

**Key takeaway:** body files are managed by the broker and may still be needed by multiple references.

### Scenario D — Backup contains only the journal directory

A production backup saved only **data/journal**, omitting **data/bindings**, **data/paging**, and **data/large-messages**. The restored broker errors when reading large messages.

**Task:** identify the missing components, rewrite the backup plan with a consistency point and required restore tests.

**Key takeaway:** the storage regions are **interconnected**; `journal-directory` cannot be treated as a copy of all content.

### Scenario E — Distinguishing large-message and paging

One 2 MiB message and 400 × 16 KiB messages are sent to two different addresses. The first address does not page; the second address pages.

**Task:** explain why the two outcomes do not contradict each other; identify the trigger conditions for each mechanism and how to test them via directories/management.

**Key takeaway:** **single message size** differs from **total address backlog pressure**.

### Acceptance checklist

- [ ] Can identify the four parameters **bindings-directory**, **journal-directory**, **paging-directory**, and **large-messages-directory** in Artemis `broker.xml`.
- [ ] Can explain the separate roles of the bindings journal and message journal.
- [ ] Can distinguish durable queue bindings from persistent messages and committed transactions.
- [ ] Understands why ACKs do not cause journal files to immediately shrink to 0.
- [ ] Can configure **address-full-policy=PAGE**, **max-size-bytes**, and **page-size-bytes** in `address-settings`.
- [ ] Has observed paging when backlog exceeds the threshold and page cleanup after drain.
- [ ] Recognizes large-message body files and client/protocol thresholds, without confusing them with paging.
- [ ] Has run Java/JMS tests with small messages and large payloads on separate test queues.
- [ ] Knows that **persistence-enabled** and **PERSISTENT delivery** are critical but do not replace backups/HA.
- [ ] Never directly edits/deletes journal, page, or large-message files while the broker is running.
- [ ] Backup and restore account for **all four regions** and consistent broker configuration.
- [ ] Has monitoring for disk/I/O/paging/large messages along with a runbook for approaching full disk.
- [ ] Has verified recovery via restart, ACK, drain, and restore drills in a sandbox.

**Conclusion:** In Artemis, the **bindings journal** recovers durable topology; the **message journal** records messages and acknowledgment/transaction state; **paging** handles backlogs exceeding per-address memory thresholds; and the **large-messages directory** stores large message bodies through a dedicated mechanism. A single message or queue can involve multiple regions simultaneously, so reliable operations must **observe via management metrics, configure paths properly, protect the entire storage set, and verify restores**, rather than guessing data state from a single directory.

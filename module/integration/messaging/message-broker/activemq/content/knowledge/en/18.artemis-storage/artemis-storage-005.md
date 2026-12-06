# Paging when messages exceed memory limits

> **Chapter:** Artemis Storage  
> **Scope:** Apache ActiveMQ **Artemis**; per-**address** paging mechanism on the broker when message volume causes memory pressure.  
> **Goal:** Understand paging trigger thresholds, how messages enter the **page store** and get consumed by queues, page file lifecycle after ACK, how to configure `address-full-policy=PAGE`, verify with Java/JMS, and recognize disk/throughput limits.

## 1. Scenario: producer sends faster than consumer

A system has a queue `lab.paging.orders`. The producer continuously pushes messages into the broker while the consumer is paused or processing slowly. If the broker tried to hold the entire backlog in RAM, memory would be exhausted and affect other queues as well.

**Artemis paging** lets the broker move new messages for an **address** into **page files on disk** when the address reaches its configured memory limit. Producers can keep sending under the `PAGE` policy, while queues read messages incrementally from pages as consumers advance.

```text
Before full:
Producer -> Artemis address -> queue (messages may reside in memory/
                                     journal per persistence)

When address reaches max-size-bytes and full-policy=PAGE:
Producer -> Artemis address -> paging store (.page files on disk)
                                        |
                                 page subscription/cursor
                                        |
                                     queue
                                        |
                                    consumer -> ACK
                                        |
                               broker can reclaim pages
                               when no references remain
```

**Do not think of paging as "unlimited virtual RAM".** It trades memory pressure for **disk I/O, disk space, and latency when reading backlogs**. If the backlog creation rate continues to exceed the processing rate, the disk can eventually fill up as well.

Three core questions for this lesson:

1. **When** does an address enter paging mode?
2. **How are messages stored and redelivered** while paging, after restart, and after ACK?
3. **When** are page files deleted, and why can the page directory stay large even when a queue has few messages?

## 2. The unit of enforcement is the **address**, not individual Java consumers

Artemis uses the **address** concept to receive messages and **queues** to hold references for consumers. One address can have one ANYCAST queue, multiple MULTICAST subscription queues, or a combination per configuration.

```mermaid
flowchart TB
    P[Producer sends to address notifications.events] --> A[Address notifications.events]
    A --> S[Paging store for address\npage 1, page 2, ...]
    S --> Q1[Subscription queue: Audit]
    S --> Q2[Subscription queue: Analytics]
    Q1 --> C1[Consumer Audit]
    Q2 --> C2[Consumer Analytics]
```

When paging triggers on `notifications.events`, the mechanism operates **per address**. Queues receiving messages from that address can advance through pages at different speeds. Therefore, **one slow subscription** can prevent old pages from being reclaimed even when another subscription has ACKed everything.

### 2.1. Key thresholds and policies

| Artemis property | Role | What not to mistake it for |
| --- | --- | --- |
| `max-size-bytes` | Memory size threshold of the **address** to evaluate full behavior | Not a disk quota for the whole queue or a single message size limit |
| `address-full-policy=PAGE` | When the address reaches threshold, the broker **pages** messages to disk | Not a promise to accept messages infinitely if the disk fills |
| `page-size-bytes` | Target size of **each page file** | Not the threshold that decides when paging starts |
| `paging-directory` | Root directory containing page stores on the broker | Not the journal directory |
| `global-max-size` | Broker-wide memory budget that can interact with address limits | Does not replace checking effective per-address policies |

**The most important distinction:**

- `max-size-bytes`: **when** the address needs to respond to memory pressure.
- `page-size-bytes`: how large **each file** in the page store targets being.
- `address-full-policy`: what the broker **does** when the limit is reached.

An address with `max-size-bytes=128KiB` and `page-size-bytes=1MiB` makes complete sense: once memory crosses the low threshold, the broker writes paged messages into page files with a larger target size. A 128KiB backlog is not split into 128KiB files merely because the memory threshold is 128KiB.

### 2.2. What size is actually being counted?

Artemis tracks **memory/address size** using internal memory accounting, not simply `sum(JSON body.length)`. Headers/properties, queue references, encoding, consumer dispatch, flow control, and global limits can make the transition point differ from a raw byte sum.

Therefore, when the lab sends 2MiB of payload into an address with a 128KiB threshold, we **expect enough pressure to trigger paging**, but the exact transition point and page file count must be confirmed via **broker management metrics** on the running version, not inferred from Java `String.length()`.

## 3. What happens internally when an address starts paging?

### 3.1. Write path before and during paging

```mermaid
sequenceDiagram
    participant P as JMS Producer
    participant B as Artemis Broker
    participant A as Address / size accounting
    participant G as Page store
    participant Q as Queue cursor
    participant C as JMS Consumer

    P->>B: Send M1
    B->>A: Check address threshold
    alt Not paging yet
        A-->>B: route normally
        B->>Q: Message/reference enters queue
    else PAGE active
        A-->>B: page address message
        B->>G: append record to .page
        G-->>Q: Queue traverses pages via cursor
    end
    B-->>P: Send/commit result per JMS
    Q->>C: Deliver M1 when ready
    C->>B: ACK or transaction commit
    B->>Q: Record cursor/ACK
    Note over G,Q: Delete page only when no required queue references remain
```

Logical steps:

1. Producer sends a message to an address, typically via a JMS queue/topic abstraction or another protocol.
2. Broker routes to matching queues and checks the address's state and memory threshold.
3. When `PAGE` is active, new messages are appended sequentially into the address's **page files**, instead of continuing to accumulate all messages in RAM.
4. Each involved queue maintains a **page subscription/page cursor** to track which records on which pages are still pending or ACKed.
5. Consumers continue receiving incrementally; the broker reads/loads messages from the page store into the dispatch pipeline as appropriate.
6. Once all required references on a page have been consumed/ACKed and other management conditions are met, the broker can **delete old page files**.

**A page file is NOT loaded wholesale into RAM for a consumer to read all at once.** Paging is designed to work with datasets larger than the memory budget; the broker manages cursors, caches, and batched reads depending on version and load.

### 3.2. Why are page cursors and ACK state needed?

Consider a MULTICAST address with two subscription queues:

```text
Page 12 contains: M100, M101, M102

Audit queue:     ACKed M100, M101, M102
Analytics queue: ACKed M100, remaining M101, M102
```

Even though Audit is done, the broker **must not delete Page 12** because Analytics still needs the remaining messages. Per-queue page cursors and ACK state let the broker determine progress and reclaimability.

An old page can retain many bytes even if only **one** message remains un-ACKed. Consequently:

> Paging directory usage does not shrink linearly with the number of ACKed messages.

When multiple queues share MULTICAST messages, monitor both **per-subscription consumer lag** and the address's page store. A stopped consumer whose durable queue still exists can hold backlogs/pages for a long time.

### 3.3. When does the broker exit paging mode?

Paging does not turn off immediately just because a single `receive()` frees a few KiB in RAM. The broker must still drain the **backlog written in page files**, advance cursors/ACKs, and satisfy address size conditions. When the page store holds no more data to retain and thresholds permit, the broker can return to normal routing.

If producers keep sending faster than the ACK rate, the system can stay in prolonged paging. That signals a **capacity imbalance**, not simply "paging makes everything slow."

## 4. Distinguishing paging, journal, large message, and DLQ

These four concepts are easily confused and used interchangeably:

| Mechanism | What problem does it solve? | Storage / characteristics |
| --- | --- | --- |
| **Paging** | Address exceeds its memory budget due to backlog | **Page files** in `paging-directory`; per-queue cursors/ACKs |
| **Message journal** | Persists message/state/transaction records per Artemis's journal model | `journal-directory` and related metadata; not page files |
| **Large-message storage** | A **single message** is too large to handle conveniently as a regular message | `large-messages-directory`; depends on client/broker thresholds & support |
| **DLQ** | Messages that failed processing per redelivery policy or were quarantined | An **address/queue** receiving dead letters; the DLQ itself can page if full |

### 4.1. Paging does not equal persistence

A `PERSISTENT` JMS message must be handled by the broker according to configured durability/transaction guarantees, whether it currently sits in the journal or is offloaded to the page store. Paging **does not automatically make** a `NON_PERSISTENT` message survive crashes under the JMS contract.

After a restart, Artemis recovers queues, cursors, and record state from **journal/bindings/paging metadata**. Never treat the mere presence of a `.page` file as proof that every message inside it was committed by its producer or will be delivered successfully.

### 4.2. Paging is not "large message"

- **Many small messages** can cause an address to page if total memory pressure is high.
- **One very large message** can use the large-message path even when the broker is not in paging mode.
- Both mechanisms **can occur together** in one workload; a large message is referenced from queues/pages per the broker's store rules.

If a backlog consists entirely of 4KiB messages, tuning `min-large-message-size` will **not solve** a large queue causing paging. Conversely, raising `max-size-bytes` is not the way to optimize transferring a 500MiB payload.

### 4.3. Paging does not automatically move messages to the DLQ

PAGE responds to **memory pressure**; DLQ results from **error/redelivery policies**. A completely valid message can sit in a page file due to a slow consumer. A poison message in the DLQ can also cause the **DLQ address** to page if its backlog grows large.

**Do not** increase retry counts to reduce paging: it can make the backlog grow even larger.

## 5. Configuring Artemis `broker.xml` to reproduce paging

Example **lab** broker with ANYCAST address `lab.paging.orders` and a durable queue of the same name. Enable paging when the address uses roughly 128KiB of memory; each page file targets 1MiB.

### 5.1. `address-settings`

Place this fragment **inside `<address-settings>`** in `broker.xml`:

```xml
<address-setting match="lab.paging.orders">
    <address-full-policy>PAGE</address-full-policy>
    <max-size-bytes>131072</max-size-bytes>
    <page-size-bytes>1048576</page-size-bytes>
</address-setting>
```

Where:

- `131072 = 128KiB`: low threshold for the lab so it triggers with a few MB of payload.
- `1048576 = 1MiB`: target page file size; files may slightly exceed the target depending on record boundaries.
- `PAGE`: when the threshold is reached, the broker writes messages to the paging store instead of rejecting or blocking producers by default.

If your active config also has `address-setting match="#"`, verify that the **effective address setting** for `lab.paging.orders` is what you intend. Never assume an XML snippet took effect if the broker is reading another config file or being overridden by a more specific rule.

### 5.2. Declaring the ANYCAST queue

Place this fragment **inside `<addresses>`**:

```xml
<address name="lab.paging.orders">
    <anycast>
        <queue name="lab.paging.orders" durable="true"/>
    </anycast>
</address>
```

`QueueSession.createQueue("lab.paging.orders")` in Java (or `Session.createQueue`) only creates a JMS destination handle; for labs where store state must be controlled, **pre-provision the queue** rather than relying on auto-create.

### 5.3. Paging directory

Artemis has a broker-level configuration element:

```xml
<!-- Broker/core-level element, NOT inside <address-setting> -->
<paging-directory>data/paging</paging-directory>
```

`data/paging` is an example relative path inside the broker instance; your environment may use an absolute path or a container volume mount. The broker manages the page store substructure; **never manually create, move, edit, or delete `.page` files** while the broker is running.

To avoid losing data when a container is replaced, Artemis data needs a **persistent volume** covering paging, journal, bindings, and large messages per config. Mounting only `paging-directory` without journal/bindings is **not sufficient** for a consistent broker restore.

### 5.4. Reload/restart configuration properly

After editing `broker.xml`, use the administrative procedure supported by your specific Artemis version to apply changes. For the lab, cleanly stopping the broker and starting it with the **same instance/data directory** is easiest to verify. After startup, confirm:

- The address and queue are declared with routing type `ANYCAST`.
- The effective `address-full-policy` is `PAGE`.
- `max-size-bytes` and `page-size-bytes` match expectations.
- `paging-directory` maps to the volume you are observing.

Do not just verify the XML file exists; a broker running with stale configuration will invalidate the entire test.

## 6. What happens if you do not choose `PAGE`?

Artemis supports multiple address-full policies to react to memory thresholds. Typical choices:

| `address-full-policy` | Main behavior | Application impact |
| --- | --- | --- |
| `PAGE` | Offloads backlog to page files | Less RAM needed for backlog, but uses disk and adds drain latency |
| `BLOCK` | Causes **producer backpressure** when address is full | Producers may block; avoid infinite waits in transactional workflows |
| `FAIL` | Rejects messages when unable to accept per policy | Producers must explicitly handle send/commit errors |
| `DROP` | Drops messages when limit is reached | Risk of data loss; never use for critical transactions |

Policies other than PAGE must be tested on your **exact protocol and broker version**; for example, an AMQP 1.0 client handles flow control/credits differently from a JMS Core client. Client-buffered bytes and when `send` fails/waits also depend on the provider.

**PAGE does not mean "never blocks producers".** If disk hits capacity, storage fails, transactions cannot commit, or global broker limits apply, message sends can still fail or slow down. In particular, never use PAGE as a substitute for disk usage monitoring.

## 7. Java/JMS hands-on: trigger address paging then drain safely

Lab objectives:

1. Build a **backlog larger than `max-size-bytes`** on queue `lab.paging.orders` with no consumer running.
2. Observe the broker address entering paging and creating page files.
3. Stop/start the broker using the **same data directory**, confirming messages remain.
4. Run the consumer to receive/verify contents and **commit ACKs** completely.
5. Observe page files being processed/reclaimed under cleanup conditions.

### 7.1. Prerequisites and Maven dependency

Use ActiveMQ Artemis with a Core acceptor at `tcp://localhost:61616`; example uses Java 17, JMS 2.0 `javax.jms` namespace, and the Artemis native JMS client:

```xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
</properties>
<dependencies>
    <dependency>
        <groupId>org.apache.artemis</groupId>
        <artifactId>artemis-jms-client</artifactId>
        <version>2.50.0</version>
    </dependency>
</dependencies>
```

This version/artifact is **illustrative for the `javax.jms` client branch**; verify the actual dependency of your deployed release. Older Artemis releases use Maven groupId `org.apache.activemq`; projects using `jakarta.jms` need the matching client/imports—never mix the two namespaces.

If the broker enables authentication, the program reads `ARTEMIS_USER`/`ARTEMIS_PASSWORD` environment variables. Grant `send`/`consume` permissions on the lab queue; do not use production credentials. The queue must **contain no leftover messages from prior runs** and have no other consumers during the lab.

### 7.2. Complete Java program

The program has two modes run as **two independent invocations**. `seed` generates 256 persistent messages of 8KiB each: **2MiB** total raw payload. `drain` runs after checking paging/restart, receiving and ACKing everything inside JMS transactions.

```java
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

import javax.jms.BytesMessage;
import javax.jms.Connection;
import javax.jms.DeliveryMode;
import javax.jms.Message;
import javax.jms.MessageConsumer;
import javax.jms.MessageProducer;
import javax.jms.Queue;
import javax.jms.Session;

import java.security.MessageDigest;
import java.util.Arrays;
import java.util.HashSet;
import java.util.HexFormat;
import java.util.Random;
import java.util.Set;

public final class ArtemisPagingProbe {
    private static final String QUEUE = "lab.paging.orders";
    private static final int COUNT = 256;
    private static final int BODY_BYTES = 8192;
    private static final int TX_BATCH = 32;

    private static void require(boolean ok, String reason) {
        if (!ok) throw new IllegalStateException(reason);
    }

    private static String sha256(byte[] data) throws Exception {
        byte[] digest = MessageDigest.getInstance("SHA-256")
                .digest(data);
        return HexFormat.of().formatHex(digest);
    }

    private static void seed(Session tx, Queue queue, String runId)
            throws Exception {
        MessageProducer producer = tx.createProducer(queue);
        producer.setDeliveryMode(DeliveryMode.PERSISTENT);

        Random random = new Random(2048L);
        for (int i = 0; i < COUNT; i++) {
            byte[] payload = new byte[BODY_BYTES];
            random.nextBytes(payload);

            BytesMessage message = tx.createBytesMessage();
            message.writeBytes(payload);
            message.setStringProperty("runId", runId);
            message.setIntProperty("sequence", i);
            message.setStringProperty("sha256", sha256(payload));

            producer.send(message);

            if ((i + 1) % TX_BATCH == 0) {
                tx.commit();
                System.out.println("SEND COMMIT: " + (i + 1));
            }
        }

        producer.close();
        System.out.println("SEED PASS: " + COUNT + " messages");
    }

    private static byte[] readBody(BytesMessage message)
            throws Exception {
        require(message.getBodyLength() == BODY_BYTES,
                "Unexpected payload size");

        byte[] result = new byte[BODY_BYTES];
        int offset = 0;
        while (offset < result.length) {
            byte[] chunk = new byte[Math.min(
                    2048, result.length - offset)];
            int n = message.readBytes(chunk);
            require(n > 0, "BytesMessage missing bytes");
            System.arraycopy(chunk, 0, result, offset, n);
            offset += n;
        }

        require(message.readBytes(new byte[1]) == -1,
                "Message has extra bytes beyond expected payload");
        return result;
    }

    private static void drain(Session tx, Connection connection,
                              Queue queue, String runId) throws Exception {
        MessageConsumer consumer = tx.createConsumer(queue);
        connection.start();

        Set<Integer> seen = new HashSet<>();
        try {
            for (int i = 0; i < COUNT; i++) {
                Message message = consumer.receive(10_000);
                require(message instanceof BytesMessage,
                        "Timeout or wrong JMS message type");

                require(runId.equals(
                        message.getStringProperty("runId")),
                        "Queue contains data from another run");

                int sequence = message.getIntProperty("sequence");
                require(sequence >= 0 && sequence < COUNT
                        && seen.add(sequence),
                        "Missing/duplicate sequence: " + sequence);

                byte[] actual = readBody((BytesMessage) message);
                require(sha256(actual).equals(
                        message.getStringProperty("sha256")),
                        "Checksum mismatch for message " + sequence);

                if ((i + 1) % TX_BATCH == 0) {
                    tx.commit();   // ACK the verified batch.
                    System.out.println("ACK COMMIT: " + (i + 1));
                }
            }
        } catch (Exception failure) {
            tx.rollback();         // Uncommitted batch remains eligible for redelivery.
            throw failure;
        } finally {
            consumer.close();
        }

        require(seen.size() == COUNT, "Did not receive all messages");
        System.out.println("DRAIN PASS: " + seen.size());
    }

    public static void main(String[] args) throws Exception {
        require(args.length >= 2 && args.length <= 3,
                "Usage: <seed|drain> <runId> [brokerURL]");

        String mode = args[0];
        String runId = args[1];
        String url = args.length == 3
                ? args[2] : "tcp://localhost:61616";

        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(url);

        String user = System.getenv("ARTEMIS_USER");
        String password = System.getenv("ARTEMIS_PASSWORD");

        try (Connection connection = user == null
                ? factory.createConnection()
                : factory.createConnection(user, password)) {

            Session tx = connection.createSession(
                    true, Session.SESSION_TRANSACTED);
            Queue queue = tx.createQueue(QUEUE);

            if ("seed".equals(mode)) {
                seed(tx, queue, runId);
            } else if ("drain".equals(mode)) {
                drain(tx, connection, queue, runId);
            } else {
                throw new IllegalArgumentException(
                        "Unknown mode: " + mode);
            }
        }
    }
}
```

**Why use `BytesMessage` and pseudo-random payloads?** Each 8KiB message is not individually huge; 256 messages create the backlog. Low-repetition payloads avoid misleading compression effects. `SHA-256` here provides **lab integrity verification**, not a substitute for journal checksums or message origin authentication.

**Why commit every 32 messages?** To ensure each batch is committed by the producer transaction before evaluating the store, and consumers ACK per validated batch. Inside a transacted session, calling `send()` before `commit()` is insufficient to claim the message was durably accepted.

**Note on mid-batch failures:** If `drain` fails after several commits, committed batches are gone from the queue while the current batch rolls back. Do not re-run `drain` expecting all 256 messages on the same run; recreate a clean lab queue or build custom resume logic. This is a targeted probe, not a reprocessing application.

### 7.3. Execution and observation procedure

| Step | Action | Expected observation |
| --- | --- | --- |
| 1 | Start lab broker with section 5 config; check queue is empty | Address `lab.paging.orders` in normal state, no backlog |
| 2 | Run `ArtemisPagingProbe seed test001` | `SEND COMMIT` lines up to `256` and `SEED PASS` |
| 3 | Do not start consumer; inspect Artemis Console/JMX/management | `isPaging` or paging state true; page count / page store increases |
| 4 | Inspect `paging-directory` **read-only** | Page files managed by the broker are present |
| 5 | **Cleanly stop and restart the broker** with the same data volume | Queue still holds persistent messages; paging/cursors recover |
| 6 | Run `ArtemisPagingProbe drain test001` | `ACK COMMIT` up to `256`, `DRAIN PASS` |
| 7 | Observe broker after consumer finishes | Queue pending drops to 0, page files gradually become eligible for cleanup, paging ends when conditions are met |

`test001` is just an example **`runId`**; you must use the **same `runId`** for `seed` and `drain`. Actual Java main execution syntax depends on your Maven/IDE setup; the arguments passed to `main` are what matter here. Do not run against a queue containing production messages.

To test a **crash** rather than a clean restart, repeat on a freshly created lab queue; after seeding/committing, perform a **non-graceful kill of the broker process** in an isolated environment and restart with the exact same data volume. Verify all business IDs and checksums rather than looking only at queue depth.

**Substantive pass criteria:** the message count remaining in the queue after restart matches the committed count, read-back data passes checksum validation, and after ACK/commit the broker can release the page store. Never manually delete `.page` files to make the test "PASS".

## 8. Observing paging accurately on the broker

### 8.1. Which metrics to inspect?

Artemis Console, JMX, and the management API expose address/queue/paging information. Exact metric/operation names depend on version; check against your running release. Metric groups to record:

| Group | Metrics | Used to verify |
| --- | --- | --- |
| Address | Whether paging is active (`isPaging` or equivalent) | `PAGE` actually triggered |
| Address/page store | Number of pages, paging size, page read/write rate | Whether backlog moved to disk |
| Address memory | Address size, `max-size-bytes` limit, global memory usage | Why threshold was reached |
| Queue | Message count, delivering count, messages added/acknowledged | Backlog and drain speed |
| Disk | Free space, filesystem usage, I/O wait, disk latency | Whether PAGE threatens to fill disk |
| Consumer | Consumer count, processing rate, commits/rollbacks | Why page files are slow to reclaim |

**Never use paging directory size alone to conclude how many messages are in a queue.** Pages have metadata/record overhead, an address can serve multiple queues, ACKed pages may still await cleanup, and backlogs can span both unpaged memory/journal and page files.

### 8.2. How to inspect files?

You may inspect **read-only** the files the broker creates in `paging-directory` while the lab is running. Page files use internal binary formats and version-dependent names. Never use `cat` or a text editor to decode bodies; never modify timestamps or rename files because the broker holds cursors pointing to them.

**Commonly observed situations:**

- Page files grow while consumer is off: producer is building backlog; normal under PAGE.
- Producer stops yet page files do not shrink: no ACKs yet, pages not yet eligible for cleanup.
- Consumer resumes yet files remain: another queue/subscription still references the pages, or cleanup has not run yet; inspect queue metrics.
- Disk grows while page store stays flat: may be journal, large-message files, logs, or DLQ; measure each directory separately.
- Page count differs after restart: broker may recover/clean metadata; what matters is **all committed messages remain**, not an identical file count.

### 8.3. Paging proof vs. persistence proof

Keep these two verifications separate:

1. **Paging proof:** before draining, the broker explicitly reports paging and page files exist.
2. **Durability proof:** after restart, consumers receive all committed persistent messages.

Seeing messages after a restart **does not prove paging**—a small queue can survive restart via the journal without ever paging. Conversely, seeing many `.page` files **does not prove transactions were committed**.

## 9. Slow consumption and disk growth math

Let:

- \(\lambda\): producer message ingress rate into the address, in messages/second.
- \(\mu\): valid consumer ACK rate, in messages/second.
- \(s\): average stored message size, including estimated overhead.
- \(t\): duration of imbalance, in seconds.

When \(\lambda > \mu\), backlog grows approximately as:

\[
\Delta N \approx (\lambda - \mu)\,t
\]

Estimated additional disk capacity needed:

\[
\Delta D \approx (\lambda - \mu)\,s\,t
\]

For example, producers send **600 messages/sec**, consumers ACK only **400 messages/sec**, and average stored size is about **4KiB/message**. Backlog grows by 200 messages/sec, or roughly **800KiB/sec**, around **2.75GiB per hour** if sustained—excluding store, journal, metadata, and filesystem overhead.

**PAGE does not increase \(\mu\).** It lets the broker tolerate backlogs larger than RAM provided disk remains available, but only **increasing processing capacity, reducing ingress, or shortening outages** actually shrinks the backlog.

### 9.1. Why can paging reduce throughput?

- **Writing pages** competes for I/O with journal/ACK/transaction writes.
- Consumers must **read pages**, incurring disk reads and cursor management.
- Page caches/prefetch are bounded; consumer read patterns differ from producer write bursts.
- Slow durable subscriptions retain old pages longer, inflating disk footprint and cleanup work.
- High disk latency raises p99 send/commit/receive latency even when CPU is idle.

When benchmarking, compare the same workload on the same disk: message size, durable flag, consumer count, journal sync, filesystem, page size, and producer rate. Do not evaluate paging performance from a single messages/sec number in an empty-RAM lab.

## 10. Tuning so paging does not become a disk outage

### 10.1. Choosing `max-size-bytes`

This is the address's **memory threshold**, not "maximum allowed backlog". Setting it:

- Too low: the address enters paging frequently, causing disk I/O even on small traffic bursts.
- Too high: backlog consumes too much RAM, stressing GC/heap/native memory and impacting other addresses.
- Multiple addresses have individual limits while still sharing the broker's **global memory budget**.

Base it on **message size distribution**, peak bursts, number of queues on the address, consumer rate, and global limits. In production, start from measurements rather than copying the lab's `128KiB`.

### 10.2. Choosing `page-size-bytes`

- Smaller pages can increase file/metadata counts and management overhead.
- Larger pages increase the amount of data per cleanup unit, letting slow-ACK messages retain more disk space and causing batched I/O.
- Page size is a **target**; large messages and record boundaries can make actual files differ from the target.

Test multiple settings under representative load, measuring p95/p99 consumer latency, file counts, disk I/O, and page reclamation times. Do not shrink page size to tiny values just to see many files in the lab.

### 10.3. Paging space is a finite budget

Production requires:

- Dedicated or sufficiently provisioned disks/volumes with IOPS and capacity for **paging + journal + bindings + large messages + logs**.
- Alerts on free space, backlog growth rate, and **time to full**.
- Address/page limit policies appropriate for your **Artemis version**, if used.
- Runbooks to throttle producers, pause failing listeners, scale consumers, or shed ingress.
- System-level backups/snapshots/HA, never relying on an isolated page directory.

**Warning:** Page-space cap features such as `page-limit-bytes`, `page-limit-messages`, or page-store-full policies vary across releases. Enable specific attributes only after checking **exact-version** schema/docs and testing behavior with your clients; never assume `max-size-bytes` is a disk quota.

### 10.4. Never use manual cleanup as a "quick free"

If disk is nearly full:

**Wrong:** stop a consumer and delete older/larger `.page` files; this corrupts cursor/reference structures and loses messages.

**Right:** identify the queue/subscription holding the backlog, check message age and ACK rate; restore consumers, handle poison/DLQ properly, expand storage, or temporarily throttle producers. If messages must be removed per business policy, use **authorized broker management operations** with approval, accepting data impact and recording an audit trail.

## 11. How does one slow MULTICAST subscription retain pages?

Suppose address `sales.events` has two durable subscriptions:

```text
sales.events (MULTICAST)
  |
  +-- queue Audit.Q        -> very fast consumer
  |
  +-- queue Reporting.Q    -> consumer offline for 6 hours
```

Once the address pages:

- Audit may ACK most events.
- Reporting still has pending records on the same address page store.
- The broker cannot reclaim pages that still hold records needed by Reporting.
- Disk usage keeps climbing while producers keep sending.

**Do not conclude "Audit isn't ACKing" just because pages are not deleted.** Inspect **every queue** attached to the address, including durable subscriptions with no active consumers.

If an old subscription is genuinely no longer needed, use a proper authorized unsubscribe/queue-delete procedure respecting retention—never delete files directly. Deleting a durable subscription can drop unprocessed backlog; that is a business decision, not merely "disk cleanup."

## 12. Paging and reliability during crash/failover

### 12.1. When the broker is killed mid-page-write

For committed durable messages on reliable disks, Artemis recovers required data from broker persistence state, including the page store and related cursor/ACK metadata. However, **enabling PAGE makes no end-to-end exactly-once promise**.

Failure windows to test separately:

1. Producer sent but did not receive commit reply: outcome **may be indeterminate**, requiring event IDs/idempotency.
2. Consumer updated DB but JMS commit was not confirmed by broker: message may redeliver.
3. Consumer rolls back while message sits in the page store: message must still retry/route per redelivery policy, never dropped merely because it was read into memory.
4. Broker restarts **missing the paging directory** or missing journal/bindings: store cannot be treated as consistent.
5. Total disk failure: single-node paging creates no replica; requires HA/backups/source replay per SLA.

### 12.2. Proper filesystem layout

```text
data/
├── journal/          # Journal and persistence state
├── bindings/         # Bindings/metadata
├── paging/           # Address paging stores, page files
└── largemessages/    # Large-message bodies (if used)
```

Directory names and locations may vary by version/container configuration. When taking snapshots or restoring, choose a **consistent** method (clean broker shutdown or coordinated filesystem snapshot) across all involved data regions. Never back up `paging/` alone and expect the broker to rebuild full queue and transaction state.

## 13. Common deployment mistakes

| Symptom | Priority diagnosis | Appropriate action |
| --- | --- | --- |
| No paging despite many messages in queue | Effective `address-setting`, `max-size-bytes`, global memory, page policy, where data actually sits | Verify broker metrics, do not look only at message counts |
| Paging active yet no page files in expected path | Actual runtime `paging-directory`/container volume, permissions, broker instance | Verify runtime paths |
| Queue count drops to 0 yet disk stays full | Pages still referenced by another queue, cleanup pending, or journal/large messages using disk | Inspect all queues/subscriptions and other directories |
| Page files grow endlessly | \(\lambda > \mu\), offline/slow consumer, poison/retries | Analyze backlog growth, restore/scale consumers, or throttle ingress |
| Producers slow down after paging starts | Disk I/O, fsync, paging writes, global limits | Measure latency/IOPS, do not just raise `max-size-bytes` |
| Producer send fails when disk fills | Disk limit/failure, page store limit, or matching policy | Alert, reduce ingress, expand storage; never delete pages manually |
| Duplicate messages received after crash | Uncertain ACK/transaction state | Idempotency, verify DB/JMS commits |
| Lost messages after mounting only `paging/` | Missing journal/bindings/large messages or wrong persistence policy | Restore from consistent backup; fix volume mappings |
| One stopped durable subscriber holds disk long-term | Subscription page cursor un-ACKed | Verify ownership, retention, drain/unsubscribe per runbook |

### 13.1. Misconceptions to correct

**"Paging starts when the disk is full."** False. PAGE is triggered by **address memory limits**. Disk full is an incident that can occur **later** if paged backlogs grow long-term.

**"`page-size-bytes` is the RAM threshold for the queue."** False. It sets the target page file size; the address threshold is typically `max-size-bytes`.

**"Artemis paging is just the KahaDB journal."** False. Artemis has its own paging store and journal; KahaDB is **ActiveMQ Classic's** persistence adapter.

**"Enabling PAGE guarantees zero message loss on power outage."** False. Durability depends on durable flags, JMS commits, broker persistence, disk sync, and failure domains.

**"Once a message is ACKed, the broker immediately deletes the page file containing it."** False. Files are reclaimed only when all required references are released.

**"Increasing `max-size-bytes` fixes an endlessly growing backlog."** False. Raising the threshold only delays when paging begins; it does not change \(\lambda - \mu\).

**"Seeing messages after a restart proves paging worked."** False. You must observe paging status/page files **before restart or during the test**.

## 14. Acceptance test matrix

| Test | Action | Expected outcome |
| --- | --- | --- |
| P1 — Trigger | Producer sends 256 × 8KiB into empty queue, no consumer | Address enters paging and page files appear |
| P2 — Persistence | Seed persistent then stop/start broker on same data volume | All committed messages remain receivable |
| P3 — Integrity | `drain` verifies `sequence`, `runId`, SHA-256 | Zero missing/duplicate/corrupt payloads |
| P4 — Cleanup | ACK all and wait for valid broker cleanup | Pending reaches 0, page store becomes eligible for reclamation |
| P5 — Slow consumer | Producer continues, consumer runs slowly | Measurable page growth and latency/IOPS rise |
| P6 — Multicast lag | Two subscriptions, one offline | Pages are retained for the pending queue |
| P7 — BLOCK instead of PAGE (separate lab) | Configure `BLOCK`, producer keeps sending | Observe backpressure / `send/commit` latency |
| P8 — Disk pressure (isolated lab) | Cap test volume capacity, never break prod volumes | Alerts and error/backpressure behavior per config |
| P9 — Crash | Kill broker process in lab after commit | Persistent messages eligible for recovery; test ACK/tx separately |
| P10 — Version/upgrade | Restart with supported client/broker versions | Paging/management metrics and routing behave per release |

**P1 PASS must not be judged by file count alone**: the broker must actively report paging; P2/P3 PASS must rely on **business IDs and payload validation**, not queue counts alone. Never run P8 on shared or production volumes.

## 15. Production configuration checklist

- [ ] Identify which addresses face backlog risk; do not confuse addresses with queues.
- [ ] Measure producer/consumer throughput and message size distributions per address.
- [ ] Set `address-full-policy` deliberately; understand `PAGE` vs. `BLOCK`/`FAIL`/`DROP`.
- [ ] Size `max-size-bytes` to fit broker memory budget, `global-max-size`, and real load.
- [ ] Choose `page-size-bytes` based on file count, I/O, and cleanup, not RAM thresholds.
- [ ] Place `paging-directory` on a volume with sufficient space/IOPS and back it up / replicate via HA alongside related stores.
- [ ] Alert on free disk, page growth, address paging, queue backlog, and consumer lag.
- [ ] Account for **slow MULTICAST durable subscriptions** retaining pages.
- [ ] Never delete/rename `.page`, journal, or bindings files to "clear backlog".
- [ ] Consumers implement transactions/ACKs/idempotency; paging does not replace redelivery/DLQ.
- [ ] Test seed → paging → restart → drain → cleanup with exact client/broker versions.
- [ ] If using newer Artemis per-page disk limits, verify schema/version docs and test full behavior.
- [ ] Maintain runbooks to throttle ingress, scale consumers, handle poison messages, and expand disk under sustained backlog growth.

## 16. Self-check questions

1. Why is paging triggered by **memory/address** pressure rather than waiting for the disk to fill?
2. How do `max-size-bytes` and `page-size-bytes` differ? What unit does each apply to?
3. When an address has two subscription queues, why might page files still not be deleted after one subscriber ACKs everything?
4. Does paging automatically turn a `NON_PERSISTENT` message into a durable message across restarts?
5. With 10,000 messages in a queue, how do you prove conclusively that the broker **is paging**?
6. Why does a single huge message not necessarily mean the address entered paging?
7. When producers send at 600/s while consumers ACK at 400/s, why does raising the memory threshold only delay disk usage?
8. If you back up only `paging/` and restore onto a new broker, why can you not guarantee consistent queue/ACK/transaction state?
9. How does `BLOCK` differ from `PAGE` in its impact on producers?
10. What does the lab prove with `seed` and `drain` across a broker restart?

**Hints:** (1) address memory budget; (2) address memory threshold vs. target per page file; (3) the other queue still holds a cursor/reference; (4) no; (5) check broker management + page store; (6) the large-message mechanism is a separate concern; (7) \(\lambda > \mu\) remains unchanged; (8) missing journal/bindings/metadata; (9) backpressure vs. writing to page store; (10) paging triggered, committed persistent messages survived restart, payloads and ACKs verified.

## 17. References

- [Apache ActiveMQ Artemis — Paging](https://artemis.apache.org/components/artemis/documentation/latest/paging.html): `max-size-bytes`, `address-full-policy`, `page-size-bytes`, page cursors, and page store lifecycle.
- [Apache ActiveMQ Artemis — Address Model](https://artemis.apache.org/components/artemis/documentation/latest/address-model.html): addresses, queues, ANYCAST/MULTICAST, and routing.
- [Apache ActiveMQ Artemis — Persistence](https://artemis.apache.org/components/artemis/documentation/latest/persistence.html): journal, bindings, large messages, and differences from paging.
- [Apache ActiveMQ Artemis — Large Messages](https://artemis.apache.org/components/artemis/documentation/latest/large-messages.html): handling a single large message, distinct from address paging.
- [Apache ActiveMQ Artemis — Management](https://artemis.apache.org/components/artemis/documentation/latest/management.html): console/JMX/management APIs for addresses, queues, and paging metrics.
- [Apache ActiveMQ Artemis — Configuration Index](https://artemis.apache.org/components/artemis/documentation/latest/configuration-index.html): verifying schema/attribute support per release.

> **Conclusion:** Artemis paging is a **per-address memory protection mechanism**: when an address exceeds its threshold and `address-full-policy=PAGE`, new messages are written to page files so queues can read them incrementally. Each queue tracks progress via page cursors/ACKs; page files are reclaimed only when no required references remain. It relieves **RAM** pressure, does not create extra **disk**, does not automatically increase throughput, and does not replace **the journal, durable commits, idempotency, or backups/HA**.

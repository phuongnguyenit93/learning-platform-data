# Sending Multiple Messages in One Transaction and Bounding Batch Size

> **Chapter:** Producer  
> **Scope:** Apache ActiveMQ Classic and Artemis, Java JMS/Jakarta Messaging. Focuses on how a producer groups multiple messages into **one JMS transaction**, chooses `commit` boundaries, and bounds batch sizes to balance throughput, latency, and broker resources.

## 1. The problem: sending 10,000 events without opening 10,000 transactions

An order sync service needs to emit 10,000 `OrderCreated` messages to queue `orders.events`. Both extremes cause problems:

- **`commit` after every message:** makes per-message outcomes easy to determine, but increases transaction confirmations, persistence overhead, and round trips (depending on provider).
- **`commit` once after 10,000 messages:** minimizes commit count, yet holds a huge transaction open, increasing observation latency, resource demand, and the replay blast radius on failure.

The practical approach is **sending in multiple bounded transactions**; for example, up to **100 messages** or **1 MiB estimated payload** per transaction—whichever limit is hit first triggers a commit and starts the next batch.

```mermaid
flowchart LR
    A["10,000 events"] --> B["Transaction 1\n≤100 messages, ≤1 MiB"]
    A --> C["Transaction 2\n≤100 messages, ≤1 MiB"]
    A --> D["..."]
    B -->|"commit"| Q[("Artemis queue")]
    C -->|"commit"| Q
    D -->|"commit"| Q
```

**Key point:** an **application batch** is truly **one JMS transaction** only if the `send` calls execute in the same transacted `Session`/`JMSContext` and end together with a single `commit()`. Calling `send` consecutively on a non-transacted session **does not** create an atomic boundary.

## 2. Boundary of a local JMS transaction

In JMS, a `Session` or `JMSContext` created in `SESSION_TRANSACTED` mode covers the send/receive operations performed on that session. For a pure producer, the basic mechanism is:

```text
Transaction #1 (JMSContext SESSION_TRANSACTED)
  send(M1)
  send(M2)
  send(M3)
  commit()              → Broker finalizes M1, M2, and M3 together

Transaction #2
  send(M4)
  send(M5)
  rollback()            → M4 and M5 are not finalized

Transaction #3
  send(M6)
  commit()              → Broker finalizes M6
```

| Operation | Effect on the open batch |
| --- | --- |
| `send(message)` | Enlists the send in the current transaction; message is not yet committed |
| `commit()` succeeds | Finalizes all sends in the transaction, making them observable to consumers |
| `rollback()` succeeds | Cancels sends of the **uncommitted transaction** |
| `commit()` fails due to disconnect | Outcome can be **indeterminate on the client**: the broker may have committed before the reply was lost |
| `close()` with an uncommitted transaction | Uncommitted transactions are not finalized data; lifecycle/rollback is handled by the provider |
| Starting a new transaction after `commit` | Subsequent sent messages belong to the next transaction |

**Atomicity scope:** JMS operations within the same local transaction on a single session, managed by that provider/broker. It **does not automatically include** database writes, HTTP requests, Kafka publishes, or JMS calls from another session/connection. Coordinating a database and a broker requires an outbox or XA design aligned with capabilities and business needs.

In Java SE using `JMSContext.SESSION_TRANSACTED`, the application explicitly calls `commit`/`rollback`. In container-managed JTA transactions, transaction demarcation may be managed by the container; never copy local `commit()` calls into such environments without checking the framework contract.

### Broker-side reality

Artemis and Classic can differ in journals, send acknowledgments, and buffering, yet the **JMS transaction** remains the logical boundary. Other consumers normally see a send transaction's messages **only after commit completes**. Until committed, never treat `JMSMessageID` or a "sent" log as proof that messages are ready for processing.

## 3. Why bound batches by both **count** and **bytes**

A single `100 messages/batch` limit is insufficient: 100 tiny 1 KiB JSON messages behave completely differently from 100 5 MiB messages.

| Parameter | What it bounds | Risk if omitted |
| --- | --- | --- |
| `maxMessagesPerTransaction` | Number of JMS sends per transaction | Transaction accumulates too many ops; expensive rollbacks |
| `maxEstimatedPayloadBytes` | Total payload bytes in one transaction | Few-message batch where every message is huge |
| `maxSingleMessageBytes` | Size of a single payload | One message exceeds the entire batch budget, causing OOM or policy violations |
| `maxBatchAge` (optional) | Wait limit before committing an underfilled batch | Low-volume events wait too long before becoming visible |
| `maxInFlightTransactions` | Concurrent producer transactions in flight | High broker/connection pressure when many producers run in parallel |

Example starting convention to **benchmark**, not a universal optimum:

```text
maxMessagesPerTransaction = 100
maxEstimatedPayloadBytes  = 1_048_576 bytes  (1 MiB)
maxSingleMessageBytes     =   262_144 bytes  (256 KiB)
```

If messages average 8 KiB, 1 MiB corresponds to roughly 128 payloads, so the batch hits **count 100** first. If messages average 20 KiB, the byte cap stops the batch at about **51 messages**. Because every message also carries headers, properties, and encoding overhead, this is an **application-side estimate**, not exact wire or journal bytes.

**Rule:** check size **before sending the next message**. If adding the message would exceed a threshold, commit the accumulated messages first; then begin a new transaction with the current message. If the single message itself exceeds `maxSingleMessageBytes`, apply a dedicated policy (reject, store as a blob and send a URI, or handle as a large message) rather than silently overshooting the batch limit.

### Batch limits are not broker message limits

Three very different quantities:

1. **Batch budget:** application-defined cap on the **sum of multiple messages** in one transaction.
2. **Single-message/wire-size limit:** packet/frame/body cap imposed by client, broker, or protocol on **one message**; there is no universal JMS maximum byte size across providers.
3. **Address memory/disk policy:** Artemis `max-size-bytes`, paging, disk usage, and flow control manage **address/broker resources**, not `maxBytesPerJmsTransaction`.

Never treat `page-size-bytes` or `max-size-bytes` in `broker.xml` as a direct "single producer batch limit."

## 4. Hands-on code: Artemis Jakarta JMS with dual-threshold batches

The example uses **Java 17+**, `jakarta.jms`, and **Apache ActiveMQ Artemis**. Assume a broker listening at `tcp://localhost:61616`, queue `orders.events` existing or auto-creatable, and an account with send permission.

Illustrative Maven dependency:

```xml
<dependency>
    <groupId>org.apache.artemis</groupId>
    <artifactId>artemis-jakarta-client</artifactId>
    <version>2.50.0</version>
</dependency>
```

From Artemis 2.50.0 onward, the Maven groupId is `org.apache.artemis`. For the Artemis `javax.jms` client, use `artemis-jms-client` from the matching release line and adjust imports; transaction semantics remain equivalent.

### 4.1. Producer splitting transactions by count and UTF-8 bytes

File `BoundedBatchProducer.java`:

```java
import java.nio.charset.StandardCharsets;

import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSContext;
import jakarta.jms.JMSProducer;
import jakarta.jms.Queue;
import jakarta.jms.TextMessage;

import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public final class BoundedBatchProducer {
    private static final int MAX_MESSAGES = 100;
    private static final long MAX_BATCH_BYTES = 1_048_576L; // 1 MiB
    private static final int MAX_MESSAGE_BYTES = 262_144;   // 256 KiB

    public static void main(String[] args) {
        String url = requiredEnv("ARTEMIS_URL");
        String user = requiredEnv("ARTEMIS_USER");
        String password = requiredEnv("ARTEMIS_PASSWORD");

        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(url);

        try (JMSContext context = factory.createContext(
                user, password, JMSContext.SESSION_TRANSACTED)) {

            Queue destination = context.createQueue("orders.events");
            JMSProducer producer = context.createProducer()
                    .setDeliveryMode(DeliveryMode.PERSISTENT);

            int pendingCount = 0;
            long pendingBytes = 0;
            int committedBatches = 0;

            try {
                // Simulate 250 events; production reads from a durable outbox/source.
                for (int i = 1; i <= 250; i++) {
                    String eventId = "evt-" + i;
                    String json = "{\"eventId\":\"" + eventId
                            + "\",\"orderId\":\"O-" + i + "\"}";

                    // Estimate payload bytes; real JMS frames have overhead.
                    int bytes = json.getBytes(StandardCharsets.UTF_8).length;
                    if (bytes > MAX_MESSAGE_BYTES) {
                        throw new IllegalArgumentException(
                                "Payload too large: " + eventId);
                    }

                    // Commit previous batch BEFORE adding a message that exceeds limits.
                    if (pendingCount > 0 &&
                            (pendingCount >= MAX_MESSAGES ||
                             pendingBytes + bytes > MAX_BATCH_BYTES)) {
                        context.commit();
                        committedBatches++;
                        System.out.println("Committed batch #"
                                + committedBatches + " count=" + pendingCount
                                + " estimatedBytes=" + pendingBytes);
                        pendingCount = 0;
                        pendingBytes = 0;
                    }

                    TextMessage message = context.createTextMessage(json);
                    message.setStringProperty("eventType", "OrderCreated");
                    message.setStringProperty("eventId", eventId);

                    producer.send(destination, message);
                    pendingCount++;
                    pendingBytes += bytes;
                }

                // Flush remaining items when the data source ends.
                if (pendingCount > 0) {
                    context.commit();
                    committedBatches++;
                    System.out.println("Committed final batch #"
                            + committedBatches + " count=" + pendingCount
                            + " estimatedBytes=" + pendingBytes);
                }
            } catch (RuntimeException failure) {
                // Only the currently open transaction can be rolled back.
                // If commit() just failed, broker outcome may be unknown.
                try {
                    context.rollback();
                } catch (RuntimeException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }
    }

    private static String requiredEnv(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing env: " + name);
        }
        return value;
    }
}
```

Environment variables (adjust for your test broker):

```text
ARTEMIS_URL=tcp://localhost:61616
ARTEMIS_USER=orders_app
ARTEMIS_PASSWORD=<secret provided from environment>
```

With 250 small messages as shown, the program is expected to perform **three commits** of **100, 100, and 50** messages. Those commit counts **do not** prove any message was processed by a consumer; they only show the producer finalized the send batches. To verify further, inspect queue metrics and run a consumer test.

**Explaining the boundaries in code:**

- A `JMSContext` in `SESSION_TRANSACTED` mode holds the active transaction. There is no `begin()` call before the next batch: after `commit()`, subsequent sends automatically enter the next transaction.
- `JMSProducer` is reused across messages to avoid creating a producer object per loop iteration.
- The `pendingBytes + bytes > MAX_BATCH_BYTES` check runs **before `send`**. Use a `long` byte counter to prevent overflow when configuring large thresholds.
- `getBytes(UTF_8).length` measures **JSON text** bytes, excluding JMS headers, properties, framing, and provider encoding. Keep **headroom** when transport or storage enforces hard limits.
- If a `send` fails before `commit`, `rollback` cancels only the uncommitted portion of the current transaction. **Previously committed batches remain intact.**
- If `commit` fails due to a disconnect right at commit time, you cannot conclude the broker definitely did not commit. Retry logic must rely on a durable event source and business IDs to prevent duplicates.

### 4.2. Do you need one `MessageProducer` per message?

**No.** A `JMSProducer`/`MessageProducer` can send many `TextMessage`, `BytesMessage`, etc. in the same transaction. Reusing the producer avoids object churn and keeps delivery mode/priority/TTL consistent. Each message still has its own body and properties; never mutate a `Message` being sent asynchronously until the provider permits reuse.

In multi-threaded systems, **do not share a single `Session`/`JMSContext` concurrently across threads**. Give each worker its own session/context or use a pool/framework that preserves JMS single-threaded access. If each thread opens its own transaction, you no longer have "one shared transaction for all 100 messages" merely because they target the same queue.

## 5. Artemis broker configuration relevant to large batches

Artemis uses address storage, paging, and flow control to prevent a large producer/transaction from exhausting resources. Example `<address-settings>` snippet in `broker.xml`:

```xml
<address-settings>
    <address-setting match="orders.events">
        <max-size-bytes>104857600</max-size-bytes>
        <page-size-bytes>10485760</page-size-bytes>
        <address-full-policy>PAGE</address-full-policy>
    </address-setting>
</address-settings>
```

| Setting | Accurate meaning | Relation to producer batching |
| --- | --- | --- |
| `max-size-bytes` | In-memory size threshold for the address under broker accounting | Not a byte ceiling on **one** JMS transaction |
| `page-size-bytes` | Target size of each paging file | Not the max size of a single message or a single batch |
| `address-full-policy=PAGE` | When the address hits threshold, broker pages per policy | Helps avoid holding all backlog in RAM, at the cost of higher I/O |
| `address-full-policy=BLOCK` | Applies backpressure: producers may block/wait when address is full | Overly large batches can significantly lengthen send/commit time |
| `address-full-policy=FAIL` | Rejects operations when limits are exceeded per policy | Code must recognize the error and decide rollback/retry |

The **100 MiB** and **10 MiB** figures above are examples to observe paging, not safe defaults for every broker. Size them according to RAM, disk I/O, throughput, backlog, retention policies, and Artemis version.

**Important observation:** The broker can receive many uncommitted messages and must manage resources for open transactions; enabling paging **is not free**, nor does it replace producer-side message/byte batch limits. When multiple producers send large batches concurrently, combined resource consumption can exceed that of a single producer.

### 5.1. Large messages are a separate concern

Artemis has **large message** handling when an individual message has a huge body, with thresholds and transfer/storage mechanics depending on client/protocol (`minLargeMessageSize` on the Artemis CORE client is one example). Support for large messages **does not mean** you should cram hundreds of large messages into one transaction. Distinguish:

```text
One 20 MiB message         → large-message handling issue
200 messages × 100 KiB     → total transaction/batch size issue
Millions of queued messages → backlog, paging, and disk quota issue
```

If payloads are too large, consider storing content in object storage and sending metadata, URI, checksum, or content ID over JMS. For payloads that must travel through the broker, verify transport/frame limits, large-message support, rollback, and failover on your exact client version.

## 6. Batch sizing strategy: throughput, latency, and failure cost

There is no single "best batch size" for every ActiveMQ deployment. Choose via real measurements using your **message size distribution**, not just average message size.

| Small batches | Large batches |
| --- | --- |
| Frequent commits; fixed overhead can be higher | Fewer commits; can increase throughput |
| Messages become visible to consumers sooner | Messages wait longer for commit |
| Rollback affects fewer messages | Rollback affects many more messages |
| Less pending transactional data held | Higher journal, memory, paging, and disk pressure |
| Easier to bound per-commit timeout | Large commits can drag out or raise timeout risk |

**Benchmarking method:** keep message type, delivery mode, persistence, producer count, consumer count, and broker configuration constant. Test `maxMessages=1`, `20`, `100`, `500` in turn while maintaining the byte budget. Record:

- Throughput: messages **successfully committed/second**, not just `send()` calls invoked.
- Latency: time from when a message is ready to send until `commit` finishes; track p50/p95/p99.
- Broker: heap, GC, journal/disk IOPS, paging, queue depth, producer blocking.
- Reliability: `commit` timeout rate, rollbacks, messages needing replay, duplicate business IDs.
- Source profile: p95/p99 payload size, arrival rate, variance between small and large messages.

When events arrive **sparsely**, holding a batch until 100 messages accumulate adds unnecessary latency. Add a **time limit** (e.g., commit what is buffered after an interval derived from your SLO). For multi-threaded async producers, execute flushes on **the thread owning the `JMSContext`** rather than letting a timer thread call `commit` concurrently on the same context.

Never enlarge batches just chasing "more speed": when the broker is already disk-bound or consumers are slow, bigger batches can worsen `commit` times and backpressure without lifting overall throughput.

## 7. When `commit` times out: avoid blindly retrying the entire batch

Suppose you send `M1..M100`, the broker records the commit, and TCP drops right as the response returns:

```mermaid
sequenceDiagram
    participant P as Producer
    participant B as Broker
    P->>B: send M1..M100 (transacted)
    P->>B: commit()
    B-->>B: Commit finalized
    B--xP: Commit reply lost on network
    Note over P: Timeout/exception; unknown whether commit succeeded
    P->>B: Retry M1..M100 ?
    Note over B: Risk of receiving duplicate business copies
```

Calling `rollback()` at this point **cannot guarantee** removing messages the broker **already committed**. Retrying the entire batch solely on the exception can create duplicates.

Safer design:

1. Every event carries an **immutable `eventId`**; never mint new IDs on retry.
2. Keep the event source in an **outbox or replay-capable store**. Mark completed only upon reliable confirmation; if commit state is uncertain, tolerate resending.
3. Consumers process **idempotently** by `eventId` (e.g., unique constraint/processed-event table) so replays never apply business effects twice.
4. Artemis offers **duplicate detection** via broker-specific headers/properties; use it only when you understand its capabilities, cache/retention scope, and ID rules. Never rely on it to replace all idempotency controls.
5. If one message fails due to an invalid payload, **isolate/quarantine** that message; do not endlessly retry an uncommittable batch.

### Multiple destinations in one transaction

A transacted JMS session can send to **multiple queues** and commit them together, provided all operations belong to the same session/provider and transactions are supported. For example:

```java
// context: JMSContext created in SESSION_TRANSACTED mode.
JMSProducer producer = context.createProducer();

producer.send(context.createQueue("orders.created"), "O-1001");
producer.send(context.createQueue("audit.orders"), "created O-1001");

context.commit();
```

This is **one local JMS transaction**, yet still **excludes the database** and offers no atomicity if the two destinations actually reside on two independent brokers via separate contexts.

## 8. Hands-on lab with verification criteria

**Environment:** test Artemis broker, queue `orders.events`, producer from Section 4, and a consumer or console to inspect message counts. Never run fault tests against production data.

1. **Baseline:** Send 250 small messages with limits `100 messages/batch` and `1 MiB/batch`. Confirm logs show three commits (100, 100, 50). Verify the queue holds 250 committed messages with no consumer active.
2. **Intentional rollback:** Before the first commit, insert `throw new IllegalStateException("test failure")` after the 37th `send`. Confirm `rollback` occurs and the queue receives none of the 37 uncommitted messages. Restore code after testing.
3. **Adjust count threshold:** Set `MAX_MESSAGES=20`. With 250 small messages, expect 13 transactions (12 batches of 20, one batch of 10), assuming no errors.
4. **Adjust byte threshold:** Create ~16 KiB payloads while keeping `MAX_BATCH_BYTES=1 MiB`; verify commits trigger due to the byte budget before hitting 100 messages. With a **256 KiB/message** cap, a ~300 KiB message must be rejected before `send`.
5. **Induce backlog:** Pause consumers and observe `address-size`/paging and `commit` duration as the queue grows. With `PAGE`, watch paging files; when testing `BLOCK`, change it only on a test broker and set an appropriate call timeout.
6. **Failure mid-commit:** Simulate a network drop right at `commit` in a controlled setup. Do not expect to determine commit success immediately; record `eventId` and check for duplicates upon replay.
7. **Two concurrent producers:** Run two processes with distinct event IDs. Compare aggregate rate and commit duration; monitor memory/paging rather than assuming doubling batch size doubles throughput.

### Self-check questions

- **Is sending 100 messages on an `AUTO_ACKNOWLEDGE` session by calling `send` 100 times one JMS transaction?** No; you need `SESSION_TRANSACTED` and a `commit()`.
- **Is Artemis `max-size-bytes` a byte limit on a single transaction?** No; it is a broker/address resource policy threshold.
- **If you only cap message count without measuring bytes, is it safe for large messages?** No.
- **Does `rollback()` cancel messages already committed in a previous batch?** No.
- **Does a `commit()` timeout prove the broker did not finalize the transaction?** No; the outcome can be indeterminate to the client.
- **Does one JMS transaction automatically commit a business database together with it?** No; you need a dedicated integration strategy.
- **Why can a 500-message batch be slower than five 100-message batches?** Because memory, I/O, paging, blocking, and commit time depend on actual workload behavior.

## 9. Producer batching implementation checklist

- [ ] Create a transacted `Session`/`JMSContext` for send paths requiring atomicity.
- [ ] Enforce thresholds for **count**, **estimated total payload bytes**, and **single-message bytes**.
- [ ] Check thresholds before `send`; commit remainder when source ends or time limit expires.
- [ ] Never share the same `JMSContext` concurrently across threads.
- [ ] Reuse the producer, creating new messages with a stable `eventId` across retries.
- [ ] Understand rollback scope: only the uncommitted batch; prior committed batches persist.
- [ ] Have a strategy for uncertain `commit` outcomes (outbox/replay/idempotency).
- [ ] Do not confuse the application's byte budget with Artemis `max-size-bytes`/`page-size-bytes`.
- [ ] Validate paging/flow-control, size distribution, latency, and disk I/O under load.
- [ ] Test against a real broker: commit, rollback, large payloads, disconnects, and slow consumers.

## References

- [Jakarta Messaging 3.1 Specification — transacted sessions and message send](https://jakarta.ee/specifications/messaging/3.1/jakarta-messaging-spec-3.1.html).
- [Apache ActiveMQ Artemis — Using JMS](https://artemis.apache.org/components/artemis/documentation/latest/using-jms.html).
- [Apache ActiveMQ Artemis — Paging](https://artemis.apache.org/components/artemis/documentation/latest/paging.html).
- [Apache ActiveMQ Artemis — Producer Flow Control](https://artemis.apache.org/components/artemis/documentation/latest/flow-control.html).
- [Apache ActiveMQ Artemis — Large Messages](https://artemis.apache.org/components/artemis/documentation/latest/large-messages.html).

# Boundaries Between Broker Memory, Client Memory, and On-Disk Data

> **Chapter:** Broker Architecture  
> **Scope:** Apache ActiveMQ Classic and Apache Artemis in Java/JMS systems; distinguishing broker memory, producer/consumer buffers, journal/message store, paging, and business data. This lesson connects storage architecture with acknowledgment, transactions, redelivery, DLQ, security, and operations.

## 1. Why Must You Understand These Three Storage Boundaries?

A common scenario: a Java application sends 100,000 messages to a queue, the broker dashboard reports low heap usage, consumers stop processing, and the broker's disk keeps growing. Operations increases the JVM heap, yet a few hours later the incident recurs. The issue is not necessarily “the broker lacks RAM”: messages may be sitting in the **client producer**, **broker memory**, **broker disk**, **client consumer**, or already processed by the consumer without being **acknowledged**.

This lesson answers six technical questions:

1. Where does a message reside during each phase of sending, delivery, and acknowledgment?
2. When is a message saved on disk, and does writing to disk equal successful delivery?
3. Why can a slow queue cause the **producer** or **consumer** heap to swell even when broker heap looks normal?
4. When a queue fills up or the broker runs out of resources, how does backpressure propagate back to the producer?
5. How do Classic and Artemis differ in controlling memory, store, paging, and prefetch?
6. How should you measure metrics, set limits, and rehearse incidents to minimize message loss or duplication?

**Core principle:** these are **distinct areas of responsibility**, not three mutually exclusive physical locations. The same message can simultaneously have copies in producer RAM, on the wire, in broker structures, and on disk. Once the broker sends to a consumer, appearing in client memory **does not** yet mean the message was successfully processed.

## 2. The Big Picture: Producer → Broker → Consumer

```mermaid
flowchart LR
    subgraph P["Producer JVM"]
      P1["Business objects / payload"]
      P2["JMS client: serialize, send buffer, pending requests"]
      P1 --> P2
    end
    subgraph B["Broker host"]
      N["Transport / acceptor / network"]
      BM["Broker memory: routing, queue refs, credits, buffers"]
      DS["Disk: journal/store, paging, large-message files"]
      N --> BM
      BM <-->|"write, read, or page"| DS
    end
    subgraph C["Consumer JVM"]
      C1["JMS client: prefetched / unacknowledged messages"]
      C2["Application: listener, decode, business logic"]
      C1 --> C2
    end
    P2 -->|"send"| N
    BM -->|"dispatch"| C1
    C2 -->|"ack / commit / rollback"| BM
    C2 -.-> DB[("Business database")]
```

Looking at the diagram, distinguish two more components:

- **Operating system memory**: socket buffers, page cache, native/direct memory, thread stacks, and JVM metadata. These do not show up fully in Java heap graphs, yet still count toward RAM/container limits.
- **Application disk**: business database, transactional outbox, or custom application cache outside the broker. Standard JMS clients **do not turn producer buffers into a durable on-disk application queue** by default.

### 2.1. Areas of Responsibility

| Area | Typical contents | Who manages it? | What happens when the process dies? |
|---|---|---|---|
| Producer Java heap | Message objects, JSON/strings/byte arrays, callbacks, pending collections | Application and JMS provider client | Data not yet accepted by broker may be lost; depending on protocol, send timeout may leave broker receipt unknown |
| Producer buffers/network | Serialized bytes, requests awaiting reply, TCP send buffer | JMS client, runtime, OS | No durability guarantee while residing only here |
| Broker heap/native | Queue references, routing metadata, message/body cache, dispatch buffers, journal buffers | Broker/JVM/OS | Purely volatile content is lost on broker death; persistent messages can recover from store |
| Broker disk | KahaDB, journal, page files, large-message files, broker-specific metadata/config | Broker and filesystem | Durably written data can recover; depends on mode, transaction, flush, storage, and corruption |
| Consumer Java heap | Prefetched messages, deserialized payloads, in-flight work, handler queues | JMS client and application | Messages **not yet acked/committed** may be redelivered by broker, depending on delivery type and state |
| Business database | Order state, invoices, idempotency keys | Application/DBMS | Independent of JMS transactions unless coordinated (e.g., XA); prone to duplicate side effects without idempotency |

**Common fallacy:** “The broker uses 500 MB heap, so it holds at most 500 MB of messages.” In reality, the heap holds many other structures, message bodies may live on disk, queue references may sit in RAM, and messages moving to clients consume additional RAM in other JVMs.

## 3. Message Lifecycle and State at Each Boundary

Suppose `OrderService` sends message `OrderPlaced{orderId=42}` to queue `orders.process` with delivery mode `PERSISTENT`.

| Milestone | Where might data be? | What is known / not yet provable |
|---|---|---|
| T0 — message created | Java object, `TextMessage`/`BytesMessage` in producer heap | Exists only in the JVM; broker knows nothing yet |
| T1 — `send()` called | Producer heap/client buffer/socket; broker may concurrently be receiving | Send can be sync, async, or transacted depending on provider/config |
| T2 — broker receives & routes | Transport buffers, queue/address metadata, broker heap/native | Successful routing alone does not prove durability on disk |
| T3 — persistence/commit | Broker journal/store and possibly still cached in RAM | Durability depends on persistence, sync policy, and transaction result |
| T4 — consumer pre-receives | Broker marks delivering/in-flight, client prefetch/window, consumer heap | Message delivered to client; **not guaranteed handler has run** |
| T5 — handler processes | Consumer JVM; may have written to database | Business side effects can happen before JMS acknowledgment |
| T6 — JMS ack/commit | Ack/transaction sent to broker; delivery state and store updated | Only when broker processes a valid ack can broker retention/retry responsibility end |
| T7 — cleanup | Broker reclaims references, journal compacts/reclaims when eligible | Store file size **does not necessarily shrink immediately** as each message is acked |

In distributed environments, crashes or network partitions can interrupt these boundaries:

```mermaid
sequenceDiagram
    participant P as Java Producer
    participant B as Broker
    participant D as Broker disk
    participant C as Java Consumer
    participant DB as App database
    P->>B: send(PERSISTENT)
    B->>D: journal/store per config
    D-->>B: write/commit
    B-->>P: send/commit succeeded
    B->>C: dispatch message
    C->>DB: update order
    DB-->>C: DB commit succeeded
    Note over C,B: Consumer may die at this boundary
    C->>B: JMS ack/commit
    B->>D: record ack/commit state
```

If the consumer dies after database commit but before JMS ack, the broker may **redeliver**. Therefore, attach an `eventId` and design **idempotent** processing. If the producer times out around commit time, you likewise cannot be certain the broker did not receive the message.

## 4. First Boundary — Broker Memory

A broker needs memory to:

- Parse protocol frames and hold connection/session/subscription and authentication state.
- Route messages to queues/topics and hold metadata and message references.
- Cache message content for fast dispatch and read from store/page into RAM.
- Track delivery state such as dispatches, pending acknowledgments, transactions, and group/selector metadata.
- Allocate buffers for network I/O, journal/file I/O, encryption, and native libraries.

This footprint does not scale linearly with message count alone. For example, 1 million 200-byte messages can produce substantial metadata overhead; conversely, a 10 MB message may be streamed/stored via a large-message mechanism without necessarily holding the entire body in broker heap.

### 4.1. Broker Heap Is Not Total Host RAM

The operating system consumes additional RAM for:

- **Direct/native buffers** used by networking or I/O.
- **JVM non-heap**: metaspace, code cache, thread stacks, GC structures.
- **Page cache** for journal, page files, and logs.
- TLS buffers, file descriptors, container runtime, monitoring agents.

If a container has a 2 GiB memory limit and `-Xmx2g` is configured, the broker risks being OOMKilled even before the JVM heap throws `OutOfMemoryError`. Leave **headroom** for off-heap regions and page cache; measure RSS/container working set alongside heap/GC.

### 4.2. Brokers Manage Message References, Not Necessarily Every Payload in RAM

A durable queue can hold millions of messages waiting for consumers. The broker still needs to manage order, filters/selectors, expiration, and transactions, without being forced to hold all payloads in heap.

Two typical implementations:

- **ActiveMQ Classic:** memory usage and message cursors decide how many messages/references are kept or temporarily buffered; persistent messages commonly use **KahaDB** (depending on persistence adapter). There are separate limits: **memoryUsage**, **storeUsage**, **tempUsage**.
- **Apache Artemis:** uses **address/queue** with anycast/multicast routing; controls message memory via **global-max-size**, per-address **max-size-bytes**, and **address-full-policy**. When policy is **PAGE**, messages spill to the page store to relieve RAM pressure.

Do not treat queue depth as a measure of broker heap: a queue can be deep while payloads sit on disk; conversely, low queue depth with thousands of connections, large in-flight transactions, or heavy plugins can still consume significant RAM.

### 4.3. Memory Limits Do Not Replace Disk Quotas

In Artemis, for example:

- `max-size-bytes` limits message memory per address to decide when the address is “full” in memory/paging management.
- `address-full-policy=PAGE` prevents the broker from having to hold the entire backlog in memory.
- `global-max-size` applies an overall threshold for message memory management in the broker.

These thresholds **do not** mean “the disk will only use at most that many bytes.” Once paging engages, data on disk can keep growing. Monitor capacity, watermarks, and ensure adequate filesystem space.

## 5. Second Boundary — JMS Client Memory

Under heavy load, RAM failures sometimes surface in the **producer or consumer JVM** even though the broker dashboard looks healthy.

### 5.1. Producer Heap and Send Buffers

Before a message leaves the application, data may exist in several forms:

1. Business object in application memory.
2. JSON string, byte array, or `BytesMessage` constructed from that object.
3. Serialized/wire buffer prepared by the JMS client for sending.
4. Entry in a library/framework pending queue.
5. Future/callback or retry record still holding a reference to the payload.

Hence a 1 MiB payload **does not necessarily take only 1 MiB on the producer heap**. Copy count and overhead depend on the library, encoding, batching, payload size, and collector.

If an application reads 100,000 DB rows and builds a `List<Message>` before sending, memory spikes immediately on the producer. When sending asynchronously, bound the number of messages **awaiting confirmation**, not just the `send()` call rate.

**Better design:** read in batches, use a bounded queue or semaphore to cap in-flight sends, and release permits only when callbacks/commits report outcomes. For expired requests or unknown outcomes, ensure idempotent retries.

```mermaid
flowchart TD
    A[Business producer] --> Q[Bounded application queue]
    Q --> S[JMS send / transaction]
    S --> B{Broker has credit / quota?}
    B -->|Yes| G[Broker accepts]
    B -->|No| W[Send blocked, slow, or fails per policy]
    W --> Q
    Q -.-> X[App queue full: back off or fail gracefully]
```

Never build an unbounded in-RAM retry queue when the broker slows down; that simply shifts the OOM from the broker to the producer.

### 5.2. Consumer Prefetch and In-Flight Messages

Brokers commonly push messages ahead to clients to reduce round trips.

- In **Classic**, `prefetch` is typically configured as a **message count** per queue/topic/consumer.
- In **Artemis Core JMS**, `consumerWindowSize` uses **bytes** for flow-control/credits; `0` is commonly used to reduce/disable prefetch per client behavior, while negative values carry distinct configuration meanings. Verify API/version and workload before choosing.
- With AMQP, flow control can be link credits; **do not blindly apply Core JMS parameters** across every protocol.

Suppose a client prefetches 500 messages, each with a 200 KiB payload. Theoretical payload size alone is:

```text
500 × 200 KiB = 100,000 KiB ≈ 97.7 MiB
```

That excludes decoded objects, extra buffers, handler queues, or multiple consumers in the same JVM. With 10 similar consumers, the client can hold a massive backlog. Meanwhile, dispatched messages may count as **delivering/in-flight** on the broker and remain unacked.

**Trade-off:**

| Prefetch/window | Pros | Risks |
|---|---|---|
| Large | Fewer round trips; often higher throughput for small messages/fast handlers | Higher client memory, large in-flight, imbalance across consumers, more redeliveries after crash |
| Small | Caps memory and in-flight; fits large messages or slow processing | More round trips, potentially lower throughput |
| Near 0 per client semantics | Delivers closely matching receive/process pace | Requires latency/throughput measurement; receive behavior may vary by provider |

Do not pick one prefetch value as “optimal for all message types.” Size it using actual payload distribution, processing speed, and consumer heap size.

### 5.3. Frameworks Can Add Buffers Outside JMS

Spring listener containers, executors, reactive pipelines, or batch processors may receive a message and **place it into an internal queue** before a worker processes it. Two queues then exist:

- The JMS client's delivery window/queue.
- The application/framework's work queue.

If the application treats “placed into executor queue” as processed and acks too early, a crash can lose work even though the broker worked correctly. Define the exact **ack boundary** after side effects commit, or use a durable storage alternative.

### 5.4. Distinguishing Client Memory from Broker Memory in Observability

| Symptom | Likely source | What to measure |
|---|---|---|
| Java producer OOM, broker looks fine | Payload duplication, unbounded buffer, pending retries | Producer heap histogram, pending queue, blocked send duration |
| Java consumer OOM, broker heap steady | Large prefetch, deserialization, executor queue, large batches | Consumer heap, in-flight, callback duration, client window |
| Broker heap/GC grows, message count rises | Too much metadata, queue refs, cache, many connections | Broker heap, GC, address/queue metrics, connection count |
| Broker disk grows, heap steady | Persistent backlog, paging, journal/compaction, DLQ | Journal/store/page bytes, oldest age, disk free |
| Broker disk low yet producer send is slow | Backpressure at memory window, slow consumer, connection or network | Credits, blocked producers, network RTT, CPU, GC |

## 6. Third Boundary — Broker Disk: Persistence, Journal, Paging

**Disk storage serves at least two distinct roles:** storing durable state and relieving memory pressure during backlogs. Do not conflate these two roles.

### 6.1. Persistent Delivery and Durability

JMS defines `DeliveryMode.PERSISTENT` and `DeliveryMode.NON_PERSISTENT`:

- **PERSISTENT:** asks the provider to fulfill the storage guarantees of the JMS contract, provided the broker is properly configured for persistence and storage resources are healthy.
- **NON_PERSISTENT:** the provider does not offer the same recovery guarantee across broker failure; optimizations may favor throughput. Do not use if message loss is unacceptable.

A producer getting a successful `send()` **does not mean business work was processed**. With a JMS transaction, the relevant boundary may be `session.commit()`. Options such as async send, journal sync, batching, or provider configuration can change when data is truly safe on storage. Only draw conclusions after checking **version + configuration + send mode + failover**.

### 6.2. ActiveMQ Classic: KahaDB, Memory Cursor, and Temporary Store

In typical setups:

- **KahaDB** stores persistent messages and delivery/transaction metadata in a journal-and-index store.
- **Memory limit** governs how much the broker holds in memory/cursors before engaging throttling mechanisms.
- **Store limit** bounds the size of the persistent message store managed by the broker.
- **Temp store** can handle temporary storage/cursors for non-persistent data or backlog cases per policy.

A message can simultaneously be **cached in RAM** and **recorded in KahaDB**; the two are not mutually exclusive. KahaDB files may not shrink immediately when a queue empties because of checkpointing/cleanup cycles and unreleased references.

**Distinguish Classic's three limits:**

| Limit | Primary purpose | When limit is reached |
|---|---|---|
| `memoryUsage` | Broker memory used for messages per Classic management | Flow control/cursors may trigger per policy |
| `storeUsage` | Capacity of persistent message store | Persistent producers may be blocked/rejected or throttled per config |
| `tempUsage` | Capacity of temp store | Temp/cursor consumers may be throttled; inspect message types and cursors |

Configured limits are not magic: if the physical disk fills up, the broker can still hit severe filesystem errors.

### 6.3. Artemis: Journal, Paging, and Large-Message Store

Artemis typically separates data areas for distinct purposes:

- **Journal**: message records and durable operations/metadata in persistence.
- **Paging store**: holds page files for addresses experiencing backlogs when paging policy activates.
- **Large-message storage**: avoids holding full large-message bodies in heap; location and threshold are broker-configured.
- **Bindings/metadata** and other directories: queue state, addresses, and system structures depending on version.

With `address-full-policy=PAGE`, the broker writes messages to page files to handle backlogs exceeding memory capacity. **Paging does not automatically guarantee durability** for non-persistent messages; recovery still depends on delivery mode, transactions, and persistence semantics.

Artemis supports policies when an address fills up, commonly:

| Policy | Operational meaning | When to consider |
|---|---|---|
| `PAGE` | Write backlog to page store when threshold is hit | Want to absorb bursts/outages, with ample disk and alerts |
| `BLOCK` | Apply backpressure to producers when room runs out | Want broker stability and accept producer waiting |
| `FAIL` | Fail sends instead of accumulating more messages | Producer has retry/backoff/durable outbox |
| `DROP` | Drop new messages when exceeding threshold per policy | Only suitable for data **permitted to be lost**; never for financial/order commands |

Policies can depend on version/protocol and configuration details. Verify with failure testing, **especially when PERSISTENT messages are involved**.

### 6.4. Disk Holds More Than Just Message Bodies

Total disk space allocated for a broker can include:

```text
disk_used =
  active persistent store / journal
+ page files
+ large-message files
+ temporary storage
+ transaction / metadata / indexes
+ logs / backups / snapshots (if sharing filesystem)
+ filesystem overhead
```

Journals typically reuse or compact files according to broker mechanisms. Therefore, do not compare `df` directly with queue depth and conclude messages were lost or never cleaned up. Track specific metrics for the journal, paging, and DLQ.

### 6.5. Disk Write Is Not fsync, and fsync Is Not App Commit

The OS has a page cache, storage devices have write caches, and brokers have sync/batching policies. A “write” API call may have completed only in a cache layer. Depending on configuration, returning a result may correspond to durable writes or an accepted performance policy.

Even when a JMS message is durably written by the broker:

- The consumer may not have received the message yet.
- The consumer may receive it, fail processing, and roll back.
- The consumer may commit the DB and die before JMS ack, leading to redelivery.
- The message may enter DLQ/expiry before reaching the desired business branch.

Therefore, **storage durability**, **delivery guarantees**, and **business correctness** must be tested separately.

## 7. Data Ownership and Acknowledgment/Transactions

Memory boundaries matter because **who owns responsibility** for the message changes across states.

### 7.1. AUTO_ACKNOWLEDGE, CLIENT_ACKNOWLEDGE, and Transacted Sessions

| Type | Who acknowledges? | Risk if misunderstood |
|---|---|---|
| `AUTO_ACKNOWLEDGE` | JMS provider acks automatically per receive/callback semantics | Depending on `receive`/listener usage, ack timing may differ from app expectations |
| `CLIENT_ACKNOWLEDGE` | Application calls `message.acknowledge()` | JMS 1.1 acknowledgment typically applies **cumulatively to the session**, not just the current message |
| `SESSION_TRANSACTED` | Application calls `session.commit()` or `rollback()` | DB commit and JMS commit are **two separate transactions** unless coordinated properly |
| XA/JTA | Transaction coordinator spans multiple resources | Complex, possible in-doubt recovery; must verify broker/client/DB support |

A typical scenario:

1. Consumer receives `OrderCreated{eventId=evt-42}`.
2. Consumer writes payment state to DB; DB commits.
3. Consumer is killed before JMS session commit.
4. Broker sees no valid ack and may redeliver `evt-42`.
5. Consumer must recognize `evt-42` was already processed via a **unique constraint/idempotency table**.

Do not purge idempotency records too early while replay/retry from the DLQ remains possible.

### 7.2. Java Example: Consumer Transaction and Idempotent Processing

The example below uses `javax.jms` to illustrate JMS 1.1. For `jakarta.jms` applications, pick the corresponding client artifact and imports; do not mix namespaces.

```java
import javax.jms.Connection;
import javax.jms.ConnectionFactory;
import javax.jms.JMSException;
import javax.jms.Message;
import javax.jms.MessageConsumer;
import javax.jms.Queue;
import javax.jms.Session;
import javax.jms.TextMessage;

public final class OrderConsumer {
    public interface OrderHandler {
        // This method must be idempotent by eventId at the database layer.
        void processOnce(String eventId, String jsonPayload);
    }

    public static void runOne(ConnectionFactory factory, OrderHandler handler)
            throws JMSException {
        Connection connection = factory.createConnection();
        try {
            Session session = connection.createSession(
                true, Session.SESSION_TRANSACTED
            );
            try {
                Queue queue = session.createQueue("orders.process");
                MessageConsumer consumer = session.createConsumer(queue);
                try {
                    connection.start();
                    Message message = consumer.receive(5_000L);
                    if (message == null) {
                        return; // Nothing to process.
                    }

                    try {
                        if (!(message instanceof TextMessage)) {
                            throw new IllegalArgumentException("Expected TextMessage");
                        }

                        String eventId = message.getStringProperty("eventId");
                        if (eventId == null || eventId.isEmpty()) {
                            throw new IllegalArgumentException("Missing eventId");
                        }

                        String payload = ((TextMessage) message).getText();
                        handler.processOnce(eventId, payload);
                        // processOnce's DB transaction already committed separately.
                        session.commit(); // JMS ack boundary.
                    } catch (JMSException | RuntimeException error) {
                        session.rollback(); // Broker may redeliver.
                        throw error;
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
    }
}
```

**Note:** `processOnce` must actually check and insert `eventId` in the **same DB transaction** as the side effects. Checking an in-JVM `Set<String>` is insufficient: the JVM can restart and multiple instances may process concurrently. This example is an implementation skeleton; production apps must manage connection pools, logging, retry policies, and lifecycle.

### 7.3. Does the Producer Need an Outbox?

If an application both updates a DB and sends JMS:

```text
BEGIN DB TRANSACTION
  UPDATE orders SET state='PAID' ...
COMMIT DB

SEND JMS Event: OrderPaid
```

A crash between `COMMIT DB` and `SEND JMS` can leave the database updated without the event reaching the broker. **Transactional outbox** solves this by writing business state and an outbox record in the **same DB transaction**, then having a relay read the outbox and publish to JMS. The relay may publish duplicates during retries, so the consumer still needs idempotency.

The outbox lives on **application DB disk**, not broker memory, and has its own lifecycle/retention.

## 8. How Do Flow Control and Backpressure Cross Boundaries?

A broker cannot reserve infinite RAM or disk for a producer outpacing its consumer. When limits are hit, the system must **throttle, page, reject, or accept loss** according to business contracts.

```mermaid
flowchart LR
  P["Producer: 2,000 msg/s"] --> B["Broker queue"]
  B --> C["Consumer: 400 msg/s"]
  B -->|"backlog +1,600 msg/s"| L["Broker memory / paging / disk"]
  L -->|"quota near full"| F{"Policy"}
  F -->|"PAGE"| D["Disk grows"]
  F -->|"BLOCK"| W["Producer send slows or waits"]
  F -->|"FAIL"| E["Producer gets error"]
  F -->|"DROP"| X["Messages dropped per policy"]
```

Notably, when **BLOCK** or flow control slows the producer, the pressure does not vanish: it propagates upstream. If upstream is a web request, request latency rises; if upstream queues into an unbounded buffer, producer heap can OOM. Align policies end to end:

- **Bounded** application queues with clear in-flight caps.
- Retries with **exponential backoff** and jitter; never tight-loop retries.
- **Idempotency keys** because retries can emit duplicate messages.
- Durable outbox/spool if upstream cannot drop work.
- Alerts on queue age, disk reserve, send latency, and retry counts.
- Load shedding / early rejection when resources run low, if permitted by the business contract.

### 8.1. Why Can Increasing Heap Make an Incident Worse?

If the root cause is a slow consumer, increasing heap may delay when backpressure kicks in. The backlog continues growing and eventually spills into disk/GC; meanwhile, raising heap too close to the memory limit squeezes page cache and native headroom, risking an OOMKill.

The **root fix** may lie in scaling consumers, reducing DB processing time, partitioning/sharding queues, rate-limiting producers, redesigning DLQ/retries, or trimming payloads.

## 9. ActiveMQ Classic Configuration Example

This is an **illustrative configuration snippet** inside `activemq.xml`, not a standalone XML file. Its purpose is to distinguish Classic's three quotas; verify syntax and supported values against your broker version before deployment.

```xml
<systemUsage>
  <systemUsage>
    <!-- Memory quota for messages/cursors on the broker -->
    <memoryUsage>
      <memoryUsage limit="256 mb"/>
    </memoryUsage>

    <!-- Quota for persistent message store, e.g., KahaDB -->
    <storeUsage>
      <storeUsage limit="20 gb"/>
    </storeUsage>

    <!-- Quota for temporary store/cursors -->
    <tempUsage>
      <tempUsage limit="5 gb"/>
    </tempUsage>
  </systemUsage>
</systemUsage>
```

If consumers fall behind:

1. Cursors and message memory can grow toward the threshold.
2. The broker applies producer flow control / cursor policies accordingly.
3. The persistent store can keep growing while the backlog holds persistent messages.
4. The temp store can grow for corresponding data/cursor types.
5. Once producers begin blocking, upstream apps must bound their own buffers/retries.

**Do not assume:** setting `memoryUsage=256 mb` means the entire broker JVM uses only 256 MB. The JVM heap must accommodate other components, and the OS uses off-heap regions as well.

### 9.1. Classic Client: Limiting Queue Prefetch by Message Count

```java
import org.apache.activemq.ActiveMQConnectionFactory;
import org.apache.activemq.ActiveMQPrefetchPolicy;

ActiveMQConnectionFactory factory =
    new ActiveMQConnectionFactory("tcp://localhost:61616");

ActiveMQPrefetchPolicy prefetch = new ActiveMQPrefetchPolicy();
prefetch.setQueuePrefetch(20); // Example limit for a queue consumer.
factory.setPrefetchPolicy(prefetch);
```

If P95 payload size is 256 KiB, a prefetch of `20` has a rough payload-only upper bound around `5 MiB` per consumer, **before counting** objects, buffers, frameworks, topic consumers, producers, or off-heap memory. Across many consumers and queues, total pressure can still be high. Measure actual memory.

## 10. Apache Artemis Configuration Example

The snippet below is an **illustrative excerpt** of entries to place in `broker.xml`, not a complete broker file. It separates the broker-wide quota from per-address-group policies.

```xml
<!-- Under core config, in bytes -->
<global-max-size>536870912</global-max-size> <!-- 512 MiB -->

<address-settings>
  <address-setting match="orders.#">
    <!-- Message memory threshold per matching address -->
    <max-size-bytes>104857600</max-size-bytes> <!-- 100 MiB -->

    <!-- Page file size; not a total disk usage cap -->
    <page-size-bytes>10485760</page-size-bytes> <!-- 10 MiB -->

    <!-- When address is full, spill backlog via paging -->
    <address-full-policy>PAGE</address-full-policy>

    <dead-letter-address>DLQ</dead-letter-address>
    <max-delivery-attempts>5</max-delivery-attempts>
    <redelivery-delay>2000</redelivery-delay>
  </address-setting>
</address-settings>

<addresses>
  <address name="orders.process">
    <anycast>
      <queue name="orders.process"/>
    </anycast>
  </address>

  <address name="DLQ">
    <anycast>
      <queue name="DLQ"/>
    </anycast>
  </address>
</addresses>
```

**Explaining the boundaries:**

- `global-max-size` is a global threshold for message memory management, **not** JVM `-Xmx`.
- `max-size-bytes` belongs to the address and determines when `address-full-policy` engages.
- `page-size-bytes` is the size of a single page unit; **it does not cap total page store disk usage**.
- `PAGE` keeps memory within reasonable bounds, yet **increases disk I/O and usage** during large backlogs.
- `DLQ` receives unprocessable messages per policy, so the DLQ itself also needs capacity, access controls, and alerts.

Values are for learning the mechanics. In practice, reconcile `global-max-size`, `max-size-bytes`, `page-size-bytes`, heap, container RAM, and disk capacity for your environment; they are not interchangeable.

### 10.1. Artemis JMS Client: Limiting Consumer Window by Bytes

```java
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

ActiveMQConnectionFactory factory =
    new ActiveMQConnectionFactory("tcp://localhost:61616");

// Receive credit window in bytes for the Artemis Core JMS client.
factory.setConsumerWindowSize(256 * 1024); // 256 KiB, illustrative value.
```

Unlike Classic queue prefetch measured in **message counts**, Artemis windows are typically based on bytes/credits. Values `20` and `256 KiB` are **not equivalent** as payloads vary. Verify your version and how the provider handles large messages, transactions, and windows before deriving hard memory upper bounds.

### 10.2. Large Messages and Streaming

If messages have very large bodies (e.g., 30 MiB files), holding the entire body in a `String` and then creating a byte array can consume multiple copies in producers and consumers. Artemis has a **large messages** mechanism to avoid keeping full bodies in broker memory.

When using it, understand:

- On the **broker**, bodies can be streamed/stored in large-message files.
- On the **client**, an OOM can still occur if app code calls APIs that materialize the entire body into a single `byte[]` or `String`.
- Transaction and cleanup behavior for large messages must be verified for consumer failure, expiry, and DLQ.
- For very large blobs, consider storing them in object storage and sending a **reference/URL + checksum + metadata** over JMS, depending on reliability and security needs.

**Do not place secrets or non-expiring access URLs inside messages**; any object-storage reference should have proper permissions, TTL, and retrieval policies.

## 11. Sizing Exercise: Calculating RAM and Disk from Rate and Backlog

An order-ingestion system has these parameters:

- Producers generate **100 messages/second**.
- Average payload is **10 KiB/message**.
- Consumers are down for **1 hour**.
- All messages are persistent, before counting transactions/indexes/replication/metadata.

Estimated accumulated business payload data:

```text
100 msg/s × 3,600 s × 10 KiB
= 3,600,000 KiB
≈ 3.43 GiB payload
```

This is only the **payload floor**; you must add metadata, journal overhead, page files, DLQ, replication if used, snapshots, disk reserve, and growth headroom.

After 1 hour, consumers restart with a capacity of `150 msg/s`. If producers continue sending at 100 msg/s, the net backlog drain rate is:

```text
150 - 100 = 50 msg/s
360,000 msg backlog / 50 msg/s = 7,200 s = 2 hours
```

Thus, **consumers must run for 2 hours** to clear the backlog, even though nominally 50% faster than producers. To drain within 30 minutes, required net consumption capacity is:

```text
360,000 / 1,800 = 200 msg/s (backlog catch-up)
+ 100 msg/s (new incoming traffic)
= 300 msg/s total
```

To size **client memory**, suppose each consumer JVM runs 8 concurrent consumers, each prefetching 50 messages, with P95 payload 128 KiB:

```text
8 × 50 × 128 KiB = 51,200 KiB ≈ 50 MiB
```

`50 MiB` is an **assumed in-flight payload figure**, not total heap: body decoding, buffers, frameworks, DB clients, and GC overhead can increase actual consumption significantly. With an Artemis byte window, sizing must be based on total credits/windows and protocol traits.

**Sound sizing workflow:**

1. Collect P50/P95/P99 payload distributions and max size.
2. Collect peak ingress, consumer service time, concurrency, and outage duration.
3. Compute minimum capacity and multiply by headroom factors for growth/failure windows.
4. Measure broker heap/RSS/GC, page/journal usage, and client heap under rising load.
5. Run fault injection to verify disk usage and RTO when consumers stay down longer than expected.

## 12. Monitoring: Which Metric Belongs to Which Boundary?

| Area | Metrics to track | Question answered |
|---|---|---|
| Producer app | Heap used, pending sends, in-flight count/bytes, blocked send duration, retry count | Is the producer buffering messages unboundedly in JVM? |
| Producer network | Connection errors, reconnects, send timeouts, RTT, throughput | Is transport a bottleneck? |
| Broker JVM | Heap, GC pause, RSS/container memory, native/direct buffers, thread count | Is the broker under heap or off-heap pressure? |
| Broker queue/address | Enqueue/dequeue, scheduled, delivering/unacknowledged, message count, oldest message age | Where are messages waiting and for how long? |
| Broker storage | Persistent store/journal, paging bytes/files, large-message storage, disk free, disk latency | Is backlog/cleanup filling storage? |
| Broker health | Producers blocked/rejected, address-full events, disk-full alerts, DLQ/expiry rates | How is the broker protecting its resources? |
| Consumer app | Prefetch/in-flight, handler duration, worker pool queue, heap/GC, DB latency | Is the consumer bottlenecked on JMS window or business logic? |
| Business end-to-end | Event created-at → processed-at, duplicate/event-id count, outcome status | Are business completion latency and accuracy meeting SLAs? |

Exact metric names differ between Classic and Artemis, as well as across JMX, Prometheus exporters, and consoles. When switching brokers, **remap metric meanings** before reusing dashboards.

### 12.1. Be Careful With Queue Depth and “Messages Already Sent to Client”

Suppose a dashboard shows queue depth dropping from 100,000 to 0 after starting 10 consumers. That **does not prove** all 100,000 jobs finished: messages may be in delivering/unacknowledged state or prefetched into clients.

To measure progress accurately, combine:

- Pending/ready count.
- Delivering/in-flight/unacknowledged count.
- Ack/commit completion rate.
- Business completion events from DB/app.
- Oldest unprocessed age and retry/DLQ counts.

Never use enqueue/dequeue rate alone as the sole measure of “successful processing.”

## 13. Suggested Experiments: Separating Broker RAM, Client RAM, and Disk

You can run these in a test environment with both brokers or each individually, a Java producer, a Java consumer, and JVM/filesystem dashboards. **Never run kill or disk-stress experiments in production.**

### Experiment 1 — Consumer Stopped, Persistent Backlog Grows

1. Create queue `orders.process`; have the producer emit persistent messages continuously.
2. Stop the consumer for 10 minutes while keeping the producer running.
3. Observe: queue pending/oldest age, broker memory, Classic store/temp usage or Artemis journal/paging, disk free, and `send()` latency.
4. Start the consumer; compare draining the backlog against an empty queue.

**Expected:** backlog grows; storage and/or paging may grow per configuration; broker memory is not the sole measure of message bytes. If quotas are reached, sends may slow, block, or fail per policy.

### Experiment 2 — Prefetch/Window Too Large

1. Have 4 consumers receive messages with payloads of a few hundred KiB, sleeping 500 ms per message in the handler.
2. Measure consumer JVM heap/RSS and broker delivering/unacknowledged counts.
3. Lower `queuePrefetch` (Classic) or `consumerWindowSize` (Artemis Core JMS).
4. Compare memory, throughput, fairness, and how many messages must redeliver after killing a consumer.

**Expected:** smaller client windows generally reduce in-flight/memory, though they can increase round trips and lower throughput. Conclude from measurements, not settings alone.

### Experiment 3 — Broker Restart Before and After JMS Commit

1. Producer sends a persistent message and commits the session.
2. Hold a consumer in a state where it has received but not yet committed/acked.
3. Restart/kill the broker per your test scenario.
4. Inspect messages after broker recovery, transaction state, and redelivery behavior.
5. Repeat with non-persistent messages to observe differing guarantees.

**Expected:** persistence, ack, and transactions govern recovery behavior. **Do not claim every non-persistent message is always lost**; the guarantees differ, and a broker may retain them under normal conditions.

### Experiment 4 — Slow Broker and Backpressure Spreading to Producer

1. Reduce consumption rate while accelerating the producer.
2. Enable an appropriate policy to cap address/memory/store; watch blocked/rejected sends.
3. Observe producer heap and pending count in internal queues.
4. Add in-flight caps and retry backoff; compare heap and latency.
5. In an isolated test environment, test a low storage quota to observe **controlled** disk-full behavior.

**Expected:** a producer with an unbounded queue can still OOM even when the broker blocks itself. End-to-end bounds keep the system stable.

### Measurement Log Template

```text
Broker/version/JDK:
Protocol/JMS client/version:
Delivery mode; ack mode; transaction:
Message rate, size distribution, consumer processing time:
Broker heap/RSS/GC; memory quotas:
Queue pending/delivering; oldest age:
Journal/store/page bytes; disk free/latency:
Producer pending sends/blocked duration/heap:
Consumer window/in-flight/heap:
Kill/restart timing:
Message count, duplicate eventId, missing eventId, DLQ:
Conclusions and limitations of measurement:
```

## 14. Design Mistakes to Avoid

### 14.1. “With paging enabled, no disk limits are needed”

False because paging merely shifts pressure from memory to storage. When disk fills up, the broker may stop writing, block producers, or fail recovery. You need retention, expiration, DLQ policies, disk alerts, and capacity for longer-than-normal consumer outages.

### 14.2. “A message exists in only one place”

False because temporary copies exist during transit and persistence. The broker can both cache and store on disk; the client may have prefetched while the broker still retains delivery state for recovery until acked.

### 14.3. “Broker returned send success means the order is processed”

False because the broker only proves send/accept conditions per the API and configuration. Business processing requires its own completion signal; if returning status to a user, use a workflow/status database or reply pattern with timeout and correlation ID.

### 14.4. “Adding consumers always speeds up the queue”

Not necessarily: the backend DB may saturate, excessive prefetch can cause imbalance and GC spikes, or more consumers may cause lock contention. Measure service time and downstream saturation.

### 14.5. “A JMS transaction automatically covers database transactions”

False when using only a local JMS session transaction. A `session.commit()` covers only JMS operations within that session; a separate DB transaction still has a failure window. Use idempotency/outbox or XA/JTA if the problem and infrastructure truly require it.

### 14.6. “Broker heap is fine, so there is no memory problem”

False if container RSS climbs from direct buffers/page cache/native memory or if producer/consumer JVMs are hitting OOM. Observe all three process groups and the host.

## 15. Pre-Production Design Checklist

- [ ] Clearly defined **where messages live** and when they are considered committed/persisted/acked.
- [ ] Broker heap, non-heap, and container/host memory have reasonable headroom.
- [ ] Producer has bounded pending/in-flight limits, backoff retries, and idempotency keys.
- [ ] Consumer prefetch/window is tuned for payload size, concurrency, and handler latency.
- [ ] Policies exist for persistent/non-persistent, transactions, redelivery, expiration, and DLQ.
- [ ] Classic `memoryUsage/storeUsage/tempUsage` or Artemis `global-max-size/max-size-bytes/address-full-policy` limits tested with real backlogs.
- [ ] Disk capacity covers bursts, consumer outages, paging, replication, journal, DLQ, and reserve headroom.
- [ ] Rehearsed broker crash, client crash between DB commit and JMS ack, network timeouts, and storage pressure.
- [ ] Separate metrics for producer, broker memory, broker disk, consumer, and end-to-end business state.
- [ ] Runbooks ready for rising queue age, abnormal DLQ, prolonged paging, memory pressure, or full broker.
- [ ] Producers/consumers do not assume end-to-end exactly-once message processing.

## 16. Official Documentation and Further Reading

- [Apache Artemis — Paging](https://artemis.apache.org/components/artemis/documentation/latest/paging.html): address memory thresholds, page store, and full policies.
- [Apache Artemis — Persistence](https://artemis.apache.org/components/artemis/documentation/latest/persistence.html): journal, data synchronization, and durable state.
- [Apache Artemis — Flow Control](https://artemis.apache.org/components/artemis/documentation/latest/flow-control.html): consumer credits/window and producer flow control.
- [Apache Artemis — Large Messages](https://artemis.apache.org/components/artemis/documentation/latest/large-messages.html): handling large bodies without forcing full buffering in broker heap.
- [ActiveMQ Classic — Producer Flow Control](https://activemq.apache.org/components/classic/documentation/producer-flow-control): how Classic throttles producers per resource policy.
- [ActiveMQ Classic — Prefetch Policy](https://activemq.apache.org/components/classic/documentation/what-is-the-prefetch-limit-for): prefetch limits and consumer impact.
- [ActiveMQ Classic — KahaDB](https://activemq.apache.org/components/classic/documentation/kahadb): Classic's persistent message store.

> **Remember:** there are three critical boundaries: **what the client holds**, **what the broker holds**, and **what the disk guarantees**. Only by cross-referencing these with **acknowledgments/transactions** and business outcomes can a system avoid the false conclusion that “message on disk” equals “work completed.” Configuration parameters and syntax must always be verified against the exact version of ActiveMQ Classic/Artemis in use.

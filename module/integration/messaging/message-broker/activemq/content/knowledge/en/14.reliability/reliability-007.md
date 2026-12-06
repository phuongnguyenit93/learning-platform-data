# Artemis duplicate detection and its limits compared to business-level deduplication

> **Chapter:** Reliability  
> **Technologies:** Apache ActiveMQ Artemis, Java/JMS; contrasted with application-level idempotency when a message is resent or reprocessed.

A producer sends a command to the broker, the network drops right as the broker is returning the result, and the producer is unsure whether the message arrived. Resending is the natural recovery step, yet it can place **two copies of the same message** into the queue. Artemis provides **duplicate detection** to recognize duplicate sends via a sender-supplied ID. This mechanism is useful, but **does not replace business-level duplicate protection**: consumers can still receive redeliveries, or two broker-distinct messages may still request the exact same payment effect.

This article focuses specifically on **how Artemis detects duplicate sends, the scope and durability of its ID memory, how to send the ID via Java/JMS, limitations across transactions/HA/bridges, and how to combine it with an idempotent consumer**. Topics like queues/topics, JMS sessions, or DLQs are referenced only where necessary to explain duplicate detection.

## 1. Two kinds of "duplication" that must be separated

Given a payment command with **paymentAttemptId = pay-741**, there are at least two distinct problems:

**Publish-time duplication (ingress duplicate):** the same logical command is sent to an Artemis address multiple times due to producer retries.

**Consume-time duplication (delivery or business duplicate):** the broker already holds one message, yet the consumer receives it again after rollback/crash; or **two distinct messages** both request charging `pay-741`.

| Case | Can Artemis duplicate detection handle it? | Required protection layer |
|---|---|---|
| Producer resends **same duplicate ID**, same address, ID still in cache | **Yes**, broker can suppress the duplicate send before enqueuing | Duplicate detection + configuration verification |
| Consumer succeeds on DB, crashes before ACK; broker redelivers message | **No**, this is redelivery of an already-accepted message | Inbox/idempotency + ACK/transaction |
| Two producers create two messages with **two different duplicate IDs** for one `paymentAttemptId` | **No** | Business key/idempotency key |
| Producer resends same ID after cache forgot it due to eviction or non-persisted restart | **Detection not guaranteed** | Properly configured cache + idempotent consumer |
| One multicast message routed to multiple subscriptions | **Not a duplicate send** | Each subscription must process its own work |
| Message resent to a **different address** with same duplicate ID | Cannot rely on the old address's cache | Routing contract and cross-address idempotency |

### 1.1. Position of duplicate detection along the path

~~~mermaid
flowchart LR
    P["Producer / Outbox Publisher"] --> S["Artemis: receives message"]
    S --> H{"Has _AMQ_DUPL_ID?"}
    H -->|No| R["Route normally"]
    H -->|Yes| C{"ID already in<br/>address cache?"}
    C -->|Not yet| N["Record ID per broker mechanism"] --> R
    C -->|Already present| X["Do not route duplicate send"]
    R --> Q["Queue / subscription"]
    Q --> D["Consumer: check<br/>business idempotency"]
    D --> DB["DB / side effect"]
~~~

The diagram is **logical**: ID state, transactions, and journal mechanics have their own implementation details; do not infer that the broker persists the ID before or after a specific disk write. What matters is that **duplicate detection checks at broker ingress, before a duplicate send is handled as a new message in the queue**.

### 1.2. Realistic guarantee level

Duplicate detection is a **best-effort mechanism with finite memory and defined scope**. While the matching ID remains in Artemis's cache, resends are recognized. It **is not** a guarantee of "one business operation executes once forever".

Instead of vaguely calling it exactly-once, write verifiable requirements:

- **At most one enqueue** for resends sharing the same duplicate ID to the same address **while the broker still remembers the ID**.
- **At-least-once handling** can still occur at the consumer depending on ACKs/transactions and failures.
- **Exactly-once business effect** requires business uniqueness rules paired with an appropriate idempotency/transaction mechanism.

## 2. Which property attaches the duplicate ID?

Artemis recognizes a message's **duplicate detection ID** through the special property **_AMQ_DUPL_ID**. This property is sent by the **producer/client** to the broker, **not the provider-assigned JMSMessageID**.

In the Artemis **Core API**, the relevant constant is typically **Message.HDR_DUPLICATE_DETECTION_ID**. With the Artemis **JMS client**, you can set a JMS String property named **_AMQ_DUPL_ID**:

~~~java
TextMessage message = context.createTextMessage(payload);
message.setStringProperty("_AMQ_DUPL_ID", "payment-command-cmd-991");
producer.send(queue, message);
~~~

**Rules for assigning IDs:**

1. The **same logical message** republished by a publisher → use the **same _AMQ_DUPL_ID**.
2. Two **different** events/commands sent to an address → use **two different duplicate IDs**.
3. The ID must be generated **before the first send**, stored alongside the source/outbox record, and reused on retries. Generating a fresh UUID inside a retry loop is wrong.
4. IDs must be sufficiently unique across **all producers sending to an address**. Local counters like "1, 2, 3" can collide after restarts or across multiple instances.
5. **Do not change the ID just because of connection changes, failovers, or resends.** A connection error does not turn an old request into a new command.
6. Avoid secrets/PII inside IDs. Use short, stable, structured strings when needed, such as **eventId** from an outbox.

**Format:** with Java/JMS, this example uses a **String property**. The Core protocol may support other ID representations depending on API; when JMS/AMQP/bridges are involved, verify mapping and choose a common ID format preserved cleanly. Never assume an arbitrary custom JMS property like **eventId** triggers the broker mechanism; Artemis needs the exact property recognized by duplicate detection.

### 2.1. Do not use JMSMessageID to detect publisher retries

~~~text
First send:
    JMSMessageID       = ID:provider-A
    _AMQ_DUPL_ID       = evt-42
    eventId            = evt-42

Retry is a new send operation:
    JMSMessageID       = ID:provider-B
    _AMQ_DUPL_ID       = evt-42
    eventId            = evt-42
~~~

The broker uses **_AMQ_DUPL_ID** to check whether the second send duplicates a cached entry. **JMSMessageID** can differ between the two sends because the provider issues it per message. **eventId** sits in the application contract so the consumer can deduplicate even when the broker cannot suppress it.

### 2.2. When should a duplicate ID NOT be reused?

For instance, a user retries payment after an earlier attempt was **confirmed declined** and the business logic legitimately creates a **new paymentAttemptId**:

~~~text
attempt #1: paymentAttemptId=pay-741
            duplicateId=cmd-991

attempt #2: paymentAttemptId=pay-742
            duplicateId=cmd-992
~~~

Reusing the same duplicate ID for two valid commands can cause the broker to **drop the second command**, even though it is a new business operation. The right rule is not "one order = one duplicate ID", but **"one logical publish needing resendability = one duplicate ID"**.

## 3. Artemis duplicate ID cache: scope, capacity, durability

Artemis stores seen IDs in a **duplicate ID cache**. A critical configuration point is that **this memory is bounded and managed per address**.

### 3.1. Per-address scope

Example:

~~~text
Address: billing.payment.commands.v1
    duplicate ID: cmd-991 → seen

Address: notifications.email.commands.v1
    duplicate ID: cmd-991 → not necessarily seen
~~~

Resending **cmd-991** to the same address **billing.payment.commands.v1** while cached can be suppressed. Sending it to another address, however, cannot rely on the payment address's cache to shield the email address.

A **MULTICAST** address can route one valid publish to multiple queues/subscriptions. The cache exists to **detect duplicate sends to the address**, not to "ensure only one subscription receives the event". Thus:

~~~text
orders.lifecycle.events.v1  [MULTICAST]
    ├── inventory.subscription  ← one copy of the valid event
    └── notification.subscription ← one copy of the valid event
~~~

Two queues receiving the same eventId **is not a duplicate-publish error**. If the event is republished with the same `_AMQ_DUPL_ID` while cached, the broker can avoid routing another copy to both queues. Each consumer group must still maintain its own idempotency.

### 3.2. Cache capacity determines the detection window

The cache is **finite**. Once enough new IDs arrive, older IDs can be evicted to make room. After a duplicate ID is evicted, an old resend **may be treated as a new message**.

Illustrative example of a cache holding only three IDs:

~~~text
Time            New ID arriving  Remembered IDs (illustrative)
t1              A                A
t2              B                A, B
t3              C                A, B, C
t4              D                B, C, D
t5              A (late retry)   A is no longer in cache before t5
                                 → cannot block based on lost history
~~~

This illustrates **retention bounds**, not a promise of the exact eviction algorithm across all Artemis releases. Verify behavior and settings on your actual broker.

**How to size capacity?** At minimum, consider the count of **distinct duplicate IDs passing through the same address within the window producers may retry**.

For example, averaging 300 messages/second where producers may retry up to 10 minutes later:

~~~text
300 IDs/second × 600 seconds = 180,000 IDs
~~~

That is a **baseline floor estimate for average traffic**, before adding bursts, multiple producers, clock skew, outbox replays, downtime, transactions, or safety margin. **Measure empirically**, since the buffer consumes RAM/disk and a finite cache cannot turn into a permanent business history.

### 3.3. Configuring ID memory in broker.xml

In **Apache ActiveMQ Artemis** configuration, these elements belong in the broker's **core** section, **not** inside **address-settings**:

~~~xml
<!-- Core configuration fragment of Artemis broker.xml -->
<id-cache-size>20000</id-cache-size>
<persist-id-cache>true</persist-id-cache>
~~~

- **id-cache-size:** number of IDs retained by the cache per broker policy. **20000** here is illustrative; choose based on throughput/retry window and resource limits rather than treating it as a universal optimum.
- **persist-id-cache:** persists duplicate ID cache state using the broker's persistence mechanism so it can be recovered on broker restart. Global persistence must be enabled, and behavior verified on your version.

**Note:** message persistence and duplicate ID cache persistence are related settings, yet **must not be conflated**. If the message store preserves messages across a restart while the duplicate ID cache is not restored, a producer can resend an old message and the broker will accept a second copy.

Do not disable persistence or shrink the cache solely because benchmarks show faster sends; measure the impact on ingress duplicates after downtime and replays.

### 3.4. Restart, failover, and cluster

| Scenario | What can happen | Mitigation |
|---|---|---|
| Same broker restarts, cache persisted and recovered | Stored IDs can continue to be recognized | Test with same ID before/after restart |
| Restart without persisted ID cache | Duplicate ID history may be lost | Consumer idempotency; consider persisting |
| Failover to backup / another node | Visibility of old IDs depends on topology, replication/shared store, and version | Test real failover; do not infer from the persist flag alone |
| Producer switches target from address A to B | Cache on address A does not apply to B | Cross-address business ID; control routing |
| Replacing broker with a fresh stateless instance | Duplicate ID history may be lost | Safe recovery/replay via inbox and outbox |

**Never specify "cache survives forever across every failover"** without verifying replication/persistence in your specific topology. HA, cluster routing, and duplicate caching are distinct responsibilities.

## 4. How does the broker handle a duplicate send?

Suppose a producer sends a message with **_AMQ_DUPL_ID = evt-42** to **billing.payment.commands.v1**.

1. **First attempt:** the broker does not have this ID in the address's cache → the message is processed/routed normally per transaction/routing policy; the ID is recorded.
2. **Retry:** the broker receives another message with the same duplicate ID while cached → treats it as a duplicate and **does not route another duplicate copy** into the queue.
3. **No _AMQ_DUPL_ID:** Artemis lacks the key to detect duplicates via this mechanism; the message follows normal routing.
4. **Old ID evicted:** the broker no longer has enough history to distinguish the retry from a new message via the cache.

An easily misunderstood operational detail: the broker **detecting and ignoring** a duplicate send **does not necessarily raise a JMS error or client exception**. Depending on protocol and send path, the producer may observe normal completion while the queue **gains no extra message**. Therefore, when testing, measure **enqueue/routed counts and queue contents**, not just `send()` returns.

### 4.1. Sending in a transaction

When a producer sends a group of messages in a **JMS transacted session**, duplicate ID state and transactions interact. In Artemis, a duplicate ID detected inside a transaction can cause **the entire transaction to be ignored** per broker duplicate detection rules; avoid packing unrelated tasks into one transaction and assuming non-duplicate messages will always be routed.

**Practical rule:** for verifiable behavior, put **one logical message and one duplicate ID per transaction**. If batch publishing multiple messages per transaction is mandatory, explicitly test how a duplicate ID affects **the entire batch**, or design the unit of work and retries so every message in the transaction belongs to one logical publish. Never arbitrarily reuse the same duplicate ID across multiple distinct messages.

### 4.2. Distinguishing duplicate detection from DLQ and expiry

A message blocked by the broker as an **ingress duplicate** normally never enters the "consumer receives → rolls back → max delivery attempts → DLQ" lifecycle of a poison message. Nor is it an expired-TTL message.

| Mechanism | Triggered when | Meaning |
|---|---|---|
| **Duplicate detection** | Broker receives a publish with an already-remembered duplicate ID | Prevents duplicate send from entering the queue |
| **Redelivery** | Message already in queue was not ACKed/committed when consumer failed | Redelivers existing message |
| **DLQ** | Retries/delivery failures reach configured threshold | Quarantines unprocessable messages |
| **Expiry** | Message passes useful lifetime per TTL/policy | Discards/moves per expiry policy |

If producer **send attempts** rise while queue counts stay flat, consider **duplicate suppression** before concluding the broker is randomly dropping messages. Still check misrouting, TTL, authorization, and transactions as well.

## 5. Java/JMS example: sending twice with the same _AMQ_DUPL_ID

The example below uses the **Artemis JMS client** with **javax.jms** (JMS 2.x API). Do not apply `_AMQ_DUPL_ID` details blindly to ActiveMQ Classic as an out-of-the-box feature: **this is an Artemis mechanism**.

### 5.1. Lab prerequisites

- Test Artemis broker, e.g., **tcp://localhost:61616** with a corresponding Core acceptor.
- Provisioned **ANYCAST address + queue billing.payment.commands.v1**; or auto-create enabled for the lab namespace with proper permissions.
- Java dependency **org.apache.activemq:artemis-jms-client** compatible with broker/JDK and **javax.jms** namespace. For **jakarta.jms**, pick the matching Jakarta client and update imports consistently.
- Environment variables **MQ_URL**, **MQ_USER**, **MQ_PASSWORD**; never hardcode credentials.
- Verify the queue is empty before each test series or use a **fresh duplicate ID** per lab run to avoid mixing with stale data.

Example queue provisioning in Artemis **broker.xml**:

~~~xml
<!-- Fragment inside Artemis <addresses> -->
<addresses>
    <address name="billing.payment.commands.v1">
        <anycast>
            <queue name="billing.payment.commands.v1" durable="true"/>
        </anycast>
    </address>
</addresses>
~~~

This is an Artemis configuration fragment, not Classic syntax.

### 5.2. Sender and receiver program

~~~java
import java.util.regex.Pattern;
import javax.jms.ConnectionFactory;
import javax.jms.DeliveryMode;
import javax.jms.JMSConsumer;
import javax.jms.JMSContext;
import javax.jms.Message;
import javax.jms.Queue;
import javax.jms.TextMessage;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public final class ArtemisDuplicateIdLab {

    private static final String QUEUE =
        "billing.payment.commands.v1";

    private static final String DUPLICATE_ID_PROPERTY =
        "_AMQ_DUPL_ID";

    private static final Pattern SAFE_ID =
        Pattern.compile("[A-Za-z0-9._:-]{1,80}");

    public static void main(String[] args) throws Exception {
        if (args.length < 1) {
            usage();
            return;
        }

        String url = requiredEnv("MQ_URL");
        String user = requiredEnv("MQ_USER");
        String pass = requiredEnv("MQ_PASSWORD");
        ConnectionFactory factory =
            new ActiveMQConnectionFactory(url);

        switch (args[0]) {
            case "send":
                if (args.length != 3) {
                    usage();
                    return;
                }
                send(factory, user, pass, args[1], args[2]);
                break;
            case "receive":
                if (args.length != 1) {
                    usage();
                    return;
                }
                receive(factory, user, pass);
                break;
            default:
                usage();
        }
    }

    private static void send(
            ConnectionFactory factory,
            String user,
            String pass,
            String duplicateId,
            String paymentAttemptId) throws Exception {

        validateId(duplicateId);
        validateId(paymentAttemptId);

        try (JMSContext ctx = factory.createContext(
                user, pass, JMSContext.SESSION_TRANSACTED)) {

            Queue queue = ctx.createQueue(QUEUE);
            String body =
                "{\"type\":\"ChargePayment\","
                + "\"paymentAttemptId\":\""
                + paymentAttemptId + "\"}";

            TextMessage message = ctx.createTextMessage(body);

            // Artemis broker duplicate detection header/property.
            message.setStringProperty(
                DUPLICATE_ID_PROPERTY, duplicateId);

            // Business ID used independently by the consumer.
            message.setStringProperty(
                "paymentAttemptId", paymentAttemptId);

            ctx.createProducer()
               .setDeliveryMode(DeliveryMode.PERSISTENT)
               .send(queue, message);

            ctx.commit();

            // This is NOT proof that a new message entered the queue;
            // the broker may have ignored a duplicate send.
            System.out.println(
                "send/commit completed, duplicateId="
                + duplicateId + ", providerMessageId="
                + message.getJMSMessageID());
        }
    }

    private static void receive(
            ConnectionFactory factory,
            String user,
            String pass) throws Exception {

        try (JMSContext ctx = factory.createContext(
                user, pass, JMSContext.SESSION_TRANSACTED)) {

            Queue queue = ctx.createQueue(QUEUE);
            JMSConsumer consumer = ctx.createConsumer(queue);
            try {
                Message message = consumer.receive(5000);

                if (message == null) {
                    System.out.println("No message available");
                    return;
                }

                System.out.println("paymentAttemptId="
                    + message.getStringProperty("paymentAttemptId"));
                System.out.println("duplicateId="
                    + message.getStringProperty(
                        DUPLICATE_ID_PROPERTY));
                System.out.println("JMSMessageID="
                    + message.getJMSMessageID());
                System.out.println("JMSRedelivered="
                    + message.getJMSRedelivered());

                // Lab: no database/payment provider changes.
                // Production: commit idempotent transaction first.
                ctx.commit();
                System.out.println("receive committed");
            } catch (Exception ex) {
                ctx.rollback();
                throw ex;
            } finally {
                consumer.close();
            }
        }
    }

    private static void validateId(String id) {
        if (!SAFE_ID.matcher(id).matches()) {
            throw new IllegalArgumentException(
                "Use 1..80 ASCII letters/digits/._:-");
        }
    }

    private static String requiredEnv(String key) {
        String value = System.getenv(key);
        if (value == null || value.trim().isEmpty()) {
            throw new IllegalArgumentException(
                "Missing env: " + key);
        }
        return value;
    }

    private static void usage() {
        System.out.println(
            "send <duplicateId> <paymentAttemptId> | receive");
    }
}
~~~

**Note:** the code above only sends/receives to observe duplicate suppression; it **does not perform real payments**. Setting **paymentAttemptId** as a property for readability does not trigger duplicate detection; only **_AMQ_DUPL_ID** handles ingress deduplication.

### 5.3. Test A: same duplicate ID twice

Suppose you run the program with these arguments:

~~~text
Attempt 1: send evt-42 pay-741
Attempt 2: send evt-42 pay-741
Then:      receive
Next:      receive
~~~

**Expected** when both sends target the **same address**, the cache is active, and the ID has not been forgotten:

- Both sends may complete on the client depending on the reply mechanism, yet **only one copy** is routed to the queue.
- The first **receive** gets **pay-741** and commits.
- The second **receive** prints **No message available** if no other messages exist and no redelivery occurs.
- Inspect management/console: **message added/enqueued** increments only for the valid copy, not once per send call.

Do not use the **JMSMessageID** string of the retry as evidence that the broker accepted that copy. The criterion is **routed/enqueued message count and what the consumer receives**.

### 5.4. Test B: same business ID with different duplicate IDs

~~~text
Attempt 1: send evt-43 pay-741
Attempt 2: send evt-44 pay-741
Then:      receive
Next:      receive
~~~

**Expected:** **two messages** can be received, because Artemis sees two distinct duplicate IDs. Both still request processing **paymentAttemptId=pay-741**, so the consumer needs idempotency on **pay-741** or an equivalent business key to avoid charging twice.

This is the most important experiment showing why **duplicate detection cannot replace business-level deduplication**.

### 5.5. Test C: without _AMQ_DUPL_ID

Modify a test copy in your lab environment to **omit setting property _AMQ_DUPL_ID**, keeping the same body/business ID, and send twice. Without another mechanism, both will be received as two new messages. **Do not conclude from this test that Artemis lacks duplicate detection**; the producer simply did not supply its key.

## 6. How must producers preserve the duplicate ID across retries and restarts?

In production, a producer typically cannot generate a UUID in RAM right before sending and hope it survives a process crash. A common pattern is **transactional outbox**.

~~~mermaid
sequenceDiagram
    participant API as Order API
    participant DB as Database + Outbox
    participant P as Outbox Publisher
    participant B as Artemis
    API->>DB: Transaction: save business state + eventId=evt-42
    DB-->>API: Commit
    P->>DB: Read outbox evt-42
    P->>B: Send _AMQ_DUPL_ID=evt-42
    B-->>P: Send/commit outcome
    Note over P,B: Network may drop before P marks sent
    P->>DB: Not yet marked published
    P->>DB: Re-read evt-42
    P->>B: Resend _AMQ_DUPL_ID=evt-42
    B->>B: Dedupe if ID still in cache
~~~

### 6.1. A minimal outbox schema

~~~sql
CREATE TABLE outbox_events (
    event_id       UUID PRIMARY KEY,
    destination    TEXT NOT NULL,
    event_type     TEXT NOT NULL,
    payload_json   JSONB NOT NULL,
    published_at   TIMESTAMPTZ,
    created_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);
~~~

When creating an event:

1. Generate **event_id** once, within the scope of the business request.
2. In the **same database transaction**, update the business entity and insert the outbox row holding **event_id**.
3. The publisher reads unpublished rows, sets **_AMQ_DUPL_ID = event_id.toString()**, and sends.
4. Mark published only after obtaining the send/commit outcome per contract; if the outcome is ambiguous, **replay with the same event_id**.
5. Consumers must stay idempotent because the cache is bounded and redeliveries can still occur.

**Do not delete the outbox row immediately after an indeterminate send.** Depending on operational needs, the outbox also serves as evidence for retries, audits, and reconciliation during broker downtime.

### 6.2. Relationship between duplicateId and businessId

| ID | When to generate? | Deduplication scope |
|---|---|---|
| **_AMQ_DUPL_ID** | When defining one logical publish/outbox row | Resends to the **same address** within the cache window |
| **eventId** | When creating a business event | Logical event across brokers, replays, and consumers |
| **commandId** | When receiving a logical command | One task requesting a state change |
| **paymentAttemptId** | When establishing a payment attempt | One payment effect per business rules |

You can use **eventId** as `duplicateId` when one outbox row corresponds to one logical publish to one address. If one event must publish to **multiple addresses**, reusing the same `eventId` per address can work because caches are per-address; if publishing multiple **distinct logical messages to the same address**, assign distinct duplicate IDs.

## 7. Consumer idempotency: the non-negotiable protection layer

Artemis duplicate detection can only block **duplicate publishes at ingress** under cache conditions. Once a message enters the queue, a consumer can still reprocess it because:

- The database committed, yet **JMS ACK/commit was lost** in a client crash.
- The consumer explicitly rolled back because a processing step failed.
- Broker failover/connection reconnect made the commit outcome uncertain.
- One business intent was emitted as **two distinct messages** with different duplicate IDs.
- Messages were replayed manually from a DLQ or historical data store.

### 7.1. Same database: inbox + unique constraint

An inbox table keyed by **consumer group and eventId**:

~~~sql
CREATE TABLE processed_events (
    consumer_name TEXT NOT NULL,
    event_id      UUID NOT NULL,
    processed_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Correct flow when the side effect is **an update in the same database**:

~~~text
BEGIN DB TRANSACTION
  INSERT processed_events(consumer_name, event_id)
  ON CONFLICT DO NOTHING

  If INSERT created a new row:
      validate command/event and update business state
  If row already existed:
      skip side effect; read previous result if needed
COMMIT DB TRANSACTION

ACK / COMMIT JMS
~~~

**Mandatory condition:** writing the inbox and changing business state must share a database transaction. If business updates roll back while the inbox marker committed, future redeliveries will be wrongly skipped. When multiple consumers observe the same `eventId`, the unique constraint and transaction isolation arbitrate contention; applications must account for in-flight transactions.

**Key scope:** each independent consumer group may need to process the same event, so **(consumer_name, event_id)** is a sensible pattern. For payment commands, a business-table key like **(tenant_id, payment_attempt_id)** can be even more critical, especially when the same `paymentAttemptId` appears across multiple events/commands.

### 7.2. Side effects outside the database

If the consumer calls a payment gateway, sends an email, or triggers an external system, a SQL transaction cannot roll back third-party effects.

For example: two commands share `paymentAttemptId` but carry different `eventId`s. An inbox keyed on `eventId` lets both pass, whereas **business uniqueness** must reject the second charge.

Measures:

1. Use **paymentAttemptId** as the payment provider's idempotency key if supported.
2. Persist state **PENDING / SUCCEEDED / FAILED / UNKNOWN** and provider results in your own system.
3. If the network drops after calling the provider, **query/reconcile** using the same key instead of creating a new attempt merely because no reply arrived.
4. ACK JMS only after required results are durably persisted; if still uncertain, keep an appropriate processing state and avoid charging again under a new key.
5. When a duplicate arrives, return or reuse the stored result rather than executing a second side effect.

Broker duplicate detection **cannot see the payment provider**; thus it can never prove "charged only once".

### 7.3. Use stable business IDs, not JMSMessageID

~~~text
Message A:
   JMSMessageID = ID:broker-A
   duplicateId  = evt-43
   paymentId    = pay-741

Message B:
   JMSMessageID = ID:broker-B
   duplicateId  = evt-44
   paymentId    = pay-741

Consumer:
   paymentId pay-741 already SUCCEEDED → do not charge again
~~~

The broker is **right to accept both messages** because their duplicate IDs differ. The business layer is where the rule **"two messages must not create two charges"** lives.

## 8. Failure windows to test, not just read in config

### 8.1. Broker received it, but producer does not know

~~~text
t1: Publisher sends evt-42 to address billing.payment.commands.v1
t2: Artemis commits/enqueues the first copy
t3: Network drops before publisher receives result
t4: Publisher retries evt-42 with unchanged _AMQ_DUPL_ID
t5: Artemis still holds ID in cache → suppresses duplicate
t6: Consumer must still enforce idempotency on the first copy
~~~

This is the primary use case for duplicate detection. **If retries use a different ID, the mechanism cannot help.**

### 8.2. Cache no longer remembers the ID on replay

~~~text
t1: Message evt-42 accepted
t2: Many new IDs pass through the address
t3: evt-42 is evicted from the duplicate cache
t4: Hours later publisher replays evt-42
t5: Artemis may accept the replay
t6: Consumer inbox/eventId rejects duplicate side effect
~~~

If the system supports **historical replays spanning days**, the cache must not be treated as permanent storage for event IDs. Size inbox retention to match the business retry/replay window, not just the broker cache size.

### 8.3. Crash after DB commit, before JMS ACK

~~~text
t1: Consumer receives evt-42
t2: DB commits result and processed_events(evt-42)
t3: Consumer crashes, JMS ACK incomplete
t4: Broker redelivers evt-42
t5: Consumer sees processed_events already exists
t6: No second business update; ACK JMS
~~~

This redelivery **does not pass through ingress duplicate detection again**. It is redelivered by the broker from an already-existing message; an inbox is mandatory.

### 8.4. Resend after failover

After failover, the new broker may or may not recognize old duplicate IDs depending on **how cache state is replicated/recovered**. Test:

- Send the first copy and confirm the queue holds the message.
- Trigger failover per the target topology.
- Resend the **same _AMQ_DUPL_ID**.
- Observe enqueue counts, duplicate logs/metrics, and received message counts.
- Repeat when messages are published in transactions and when the producer fails between send/commit.

**Never take a single successful failover as proof that every crash/restart sequence is safe.** Test multiple cut points: before commit, after commit before reply, and during reconnect.

## 9. Configuration pitfalls and diagnostics table

| Symptom | Possible cause | Verification check |
|---|---|---|
| Sending same body twice puts both in queue | **_AMQ_DUPL_ID** omitted, or IDs differ | Inspect message properties of each send |
| Same ID set, yet broker accepts both | Different address, cache eviction, stateless restart/failover, wrong protocol mapping | Verify actual address, cache settings, and timeline |
| Producer reports send success, queue stays flat | May be duplicate suppression, or different routing/transaction issue | Check server logs, enqueue counter, address bindings |
| Distinct business message got dropped | Producer reused the same duplicate ID | Inspect ID generation logic and outbox rows |
| Retry after restart creates new copy | Cache not persisted/recovered or ID forgotten | Test before/after restart; inspect broker config |
| One event reaches multiple subscriptions | Valid fan-out, not an ingress duplicate | Inspect MULTICAST routing and subscription queues |
| Consumer charges twice despite single ingress copy | Redelivery or non-idempotent side effect | Check ACK/DB commit order and business keys |
| Multiple consumer groups process same eventId | Valid if each group has distinct responsibilities | Scope inbox key by consumer group |
| Duplicate publishes do not appear in DLQ | Duplicates dropped at ingress before reaching consumer | Read duplicate detection diagnostics, not DLQ |
| Shrinking cache size causes duplicates at peak | ID retention window shorter than retry/replay horizon | Measure unique IDs/sec throughput and retry horizon |

### 9.1. Minimal observability

Include these metrics and log fields:

- Producer: **eventId/commandId**, `_AMQ_DUPL_ID`, address/destination, attempt number, send/commit outcome.
- Broker: duplicate detection logs/management where version provides; queue enqueued, delivering, acknowledged, scheduled, DLQ.
- Consumer: **JMSMessageID**, `eventId`/`commandId`, `paymentAttemptId`, redelivered/delivery count, inbox hit/miss, business outcome.
- Infrastructure: broker restarts, failovers, cache configuration changes, disk/journal health, topology and version.

**Do not assume duplicate count equals producer retry count in every case.** Some retries may never reach the broker, hit connection errors, carry different IDs, or fall outside the cache window. Other messages may be dropped due to accidental ID collisions even when representing distinct business operations.

### 9.2. Do not use queue count as the sole measurement

A flat queue count can stem from:

1. Broker blocked a duplicate.
2. Message routed to another address/queue.
3. Producer never committed the transaction.
4. TTL/expiry or another policy acted on it.
5. Consumer received and ACKed very quickly.

When verifying duplicate detection, **stop consumers**, use a clean lab queue, and measure **enqueue/routed counters** and message IDs. Correlate server logs with the **_AMQ_DUPL_ID** property and routing config to isolate causes.

## 10. Production design and configuration rules

A reliable pipeline should have **two complementary defense layers**:

~~~mermaid
flowchart TD
    A["Database transaction + Outbox<br/>fixed eventId"] --> B["Publisher: send _AMQ_DUPL_ID = eventId"]
    B --> C["Artemis duplicate ID cache<br/>per address"]
    C --> D["Queue / subscription"]
    D --> E["Consumer: inbox / business unique key"]
    E --> F["DB transaction / external idempotency"]
    F --> G["JMS ACK / commit"]
~~~

**Broker layer:** reduces enqueued copies from publisher retries, especially during ambiguous send windows.

**Consumer/business layer:** protects effects against redeliveries, cache eviction, cross-address paths, duplicated business intents, and external side effects.

### 10.1. Go-live checklist

- [ ] Every logical publish has a **stable duplicate ID**, sufficiently unique for its address and producer pool.
- [ ] Producer sets the exact **_AMQ_DUPL_ID** property; tested over actual JMS/Core/AMQP/bridge paths without guessing mapping.
- [ ] Outbox or durable state ensures retries **preserve the duplicate ID** across process crashes.
- [ ] Address scope defined, including ANYCAST/MULTICAST, clusters, and bridges.
- [ ] Measured unique IDs/second, bursts, and **retry horizon**; sized **id-cache-size** appropriately for resources.
- [ ] Decided **persist-id-cache** per restart/HA requirements, with recovery tests run.
- [ ] Never reuse one duplicate ID for two distinct business messages to the same address.
- [ ] Batch JMS transactions tested if any message could carry a duplicate ID; never assume impact is isolated per message.
- [ ] Consumer has **eventId/commandId** and proper inbox/unique constraint; DB transaction commits marker and side effect together.
- [ ] External API calls use idempotency keys, reconciliation state, and handle UNKNOWN outcomes.
- [ ] Distinguish **ingress duplicate detection**, **consumer redelivery**, **DLQ**, and **expiry** in logs/monitoring.
- [ ] Practiced retries with same ID, retries with different ID, eviction, restarts, failover, and consumer crashes before ACK.
- [ ] Alerting configured for abnormally high duplicate IDs; do not hide producer bugs behind suppression.

## 11. End-of-article exercises: proving the limits

### Exercise A — Same duplicate ID across two sends

Using the program in section 5, send **evt-201/pay-801** twice to the same queue; then receive until empty.

**Expected result:** one message is routed if the ID remains in cache. Explain why two client-side successful send/commit calls do not necessarily produce two messages.

### Exercise B — Two duplicate IDs, same paymentAttemptId

Send **evt-202/pay-801** and **evt-203/pay-801**. Read both messages.

**Expected result:** Artemis has no reason to treat two different duplicate IDs as one, while business logic must prevent charging **pay-801** twice. Write a unique constraint or idempotency rule resolving this case.

### Exercise C — Small cache and eviction

In a **dedicated lab broker**, lower **id-cache-size** to a very small value suitable for testing; send enough new IDs to push the first ID out. Resend the old ID and measure enqueued messages. Revert the configuration after the test.

**Expected result:** duplicate detection does not retain an infinite set of IDs. State the exact ID counts and send order observed, without claiming eviction algorithm details beyond what was measured.

### Exercise D — Restart and persisted cache

Run two trials in a sandbox: one with the cache persisted and one without, restarting the broker between initial send and resend. Record configuration, recovery logs, and enqueue counts.

**Expected result:** highlight the difference between **message persistence** and **duplicate ID cache persistence**, and explain limits during HA node failovers.

### Exercise E — Consumer finishes DB then loses ACK

Send a valid message; the consumer writes inbox + DB change in one transaction, then crashes before JMS commit. Let the broker redeliver.

**Expected result:** the message may be delivered more than once, yet **only one DB effect** occurs. Artemis duplicate detection does not participate in this redelivery.

### Exercise F — ID reuse bug

Deliberately attach the **same _AMQ_DUPL_ID** to two **genuinely different** commands sent to an address while the ID is still cached.

**Expected result:** the second command may be blocked by the broker as a duplicate despite differing content. Explain why **ID collision risks losing valid messages**, not just increasing duplicates.

---

**Conclusion:** **ActiveMQ Artemis** duplicate detection is an effective defense against **producer resends** when messages carry a stable **_AMQ_DUPL_ID** and that ID remains remembered by the **address** cache. The cache is bounded, depends on persistence/topology settings, and does not solve **consumer redelivery** or **two differently-IDed messages with the same business intent**. Therefore, the practical solution is **outbox with stable ID → Artemis duplicate detection → consumer inbox/business idempotency → controlled ACK/commit**. Only this design is explainable and verifiable for reliability when using Java/JMS with Artemis.

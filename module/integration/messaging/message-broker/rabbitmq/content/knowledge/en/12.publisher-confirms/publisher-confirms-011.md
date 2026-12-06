# AMQP Transactions and How They Differ from Publisher Confirms

**Chapter:** Publisher Confirms  
**Module:** INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ — Building asynchronous messaging systems with RabbitMQ: exchanges, queues, bindings, routing, Java/Spring AMQP, publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limits, security, and cluster operations.

An application needs to emit an `OrderCreated` event to RabbitMQ after saving an order in the database. Someone proposes enabling **AMQP transactions** because they are familiar with SQL's `BEGIN / COMMIT / ROLLBACK`. Someone else proposes **publisher confirms**, because the broker can confirm individual publishes and support more efficient asynchronous sending. These two mechanisms differ in **what is confirmed**, **rollback capability within a session**, **failure semantics**, and especially **throughput**.

In RabbitMQ AMQP 0-9-1:

- `tx.select` puts a **channel** into transaction mode.
- `tx.commit` requests committing publish/ack effects belonging to the current transaction; the broker returns `tx.commit-ok` upon completion per RabbitMQ semantics.
- `tx.rollback` cancels uncommitted transactional operations on the channel, yet **does not immediately return consumed deliveries back to the queue**.
- `confirm.select` puts a channel into **publisher confirms** mode; the broker sends `basic.ack` / `basic.nack` by **publish sequence number**.
- **A single channel cannot be in transaction mode and confirm mode simultaneously.**
- RabbitMQ **does not guarantee transactional ACID atomicity across all failure modes**, even when only one queue is involved. Nor is an AMQP transaction a shared transaction with PostgreSQL/MySQL.

Foundational docs to cross-check: [RabbitMQ — Broker Semantics](https://www.rabbitmq.com/docs/semantics), [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms), and [Spring AMQP — Transactions](https://docs.spring.io/spring-amqp/reference/amqp/transactions.html).

> **Guiding conclusion:** if the goal is **knowing whether the broker accepted a publish** with good throughput, publisher confirms are usually a better fit. If you need to **cancel a group of publish/ack operations before commit** on the same AMQP channel, transactions serve a distinct purpose—yet never replace DB transactions or guarantee absolute atomicity.

## 1. Learning Objectives

After this lesson, you can:

1. Describe the `tx.select → publish/ack → tx.commit/tx.rollback` cycle.
2. Distinguish `tx.commit-ok` from publisher confirm `basic.ack` and consumer acknowledgements.
3. State which operations are covered by transactions and which are **not**.
4. Explain why rollback **does not immediately requeue** received deliveries.
5. Explain partial-commit risks when the broker fails, across one queue or multiple queues.
6. Know why `tx.select` and `confirm.select` are **mutually exclusive on the same channel**.
7. Compare throughput and latency across per-message tx commit, batch tx, per-message confirm, and async confirm.
8. Write Java AMQP 0-9-1 code demonstrating commit/rollback on a transacted channel and publish confirms on another channel.
9. Use Spring `RabbitTemplate.setChannelTransacted(true)` and `RabbitTransactionManager`, understanding "Best Efforts 1 Phase Commit" limits.
10. Design safe recovery when database and RabbitMQ outcomes diverge: outbox, confirms, retries, and consumer idempotency.

## 2. Two Mechanisms Solving Related Yet Different Problems

### 2.1. AMQP Transactions: Batch Effects Then Decide Commit or Rollback

```mermaid
sequenceDiagram
    participant P as Publisher
    participant B as RabbitMQ
    participant Q as Queue
    P->>B: tx.select
    B-->>P: tx.select-ok
    P->>B: basic.publish(A)
    P->>B: basic.publish(B)
    Note over B: Operations belong to current transaction
    P->>B: tx.commit
    B->>Q: Apply A, B per broker semantics
    B-->>P: tx.commit-ok
    Note over P: New transaction starts on channel
```

The developer gets a **commit/rollback decision point**. Before commit, publishes inside the transaction are not yet visible as defined by RabbitMQ. `tx.commit-ok` is the synchronous response to the commit command.

**Limitation:** grouping operations in a transaction **does not turn RabbitMQ into a SQL database**; a broker failure mid-commit can still leave a subset of publishes visible after restart.

### 2.2. Publisher Confirms: Send Publishes and Receive Per-Send Confirmations

```mermaid
sequenceDiagram
    participant P as Publisher
    participant B as RabbitMQ
    participant Q as Queue
    P->>B: confirm.select
    B-->>P: confirm.select-ok
    P->>B: basic.publish(A, seq=1)
    P->>B: basic.publish(B, seq=2)
    B->>Q: Route/accept A, B
    B-->>P: basic.ack(tag=2, multiple=true)
    Note over P: A and B confirmed by broker
```

Publisher confirms **have no rollback operation** for a sent publish. The publisher tracks ACK/NACK and decides whether to resend if needed. Because multiple messages can be pipelined before awaiting ACK, confirms typically deliver higher throughput than transaction commits.

### 2.3. Quick Comparison

| Criterion | AMQP Transaction | Publisher Confirms |
|---|---|---|
| Enable mode | `tx.select` / Java `txSelect()` | `confirm.select` / Java `confirmSelect()` |
| Scope | Per **channel** | Per **channel** |
| Broker responses | `tx.commit-ok`, `tx.rollback-ok` | `basic.ack` / `basic.nack` by publish sequence |
| Supports rolling back uncommitted publishes | **Yes** | **No** |
| Transactional consumer ACK | **Yes**; RabbitMQ also supports transactional reject | No; confirms are publisher-side only |
| Atomicity under broker crash | **No ACID guarantee** in RabbitMQ | Does not provide group publish rollback |
| Allows sending multiple messages before waiting? | Yes; batch commit | Yes; batch or streaming confirms |
| Send/commit per message | Costs round-trip and tx overhead | Per-message confirm wait still costs latency |
| Streaming efficiency | Lacks confirm-callback model | **Better** with bounded outstanding |
| Forms atomic 2PC with DB transaction? | **No** | **No** |
| Mutually exclusive on the same channel? | **True** | **True** |

## 3. AMQP Transaction Commands and Java API

AMQP 0-9-1 defines these methods:

| AMQP Method | Java Client | Broker Response | Meaning |
|---|---|---|---|
| `tx.select` | `channel.txSelect()` | `tx.select-ok` | Put channel into transaction mode |
| `tx.commit` | `channel.txCommit()` | `tx.commit-ok` | Commit current operations |
| `tx.rollback` | `channel.txRollback()` | `tx.rollback-ok` | Discard uncommitted transactional operations |
| `confirm.select` | `channel.confirmSelect()` | `confirm.select-ok` | Enable publisher confirms |

The Java client expresses a concise cycle:

```java
try (Channel channel = connection.createChannel()) {
    channel.txSelect(); // Call only on a transaction channel

    channel.basicPublish("", "orders.work", props, bytesA);
    channel.basicPublish("", "orders.work", props, bytesB);

    channel.txCommit();
    // Upon normal return, tx.commit-ok was received.

    // Channel stays in transaction mode; a new tx starts automatically.
    channel.basicPublish("", "orders.work", props, bytesC);
    channel.txRollback(); // C is not part of the previously committed batch.
}
```

In this example:

- A and B belong to **transaction #1**; once `txCommit` succeeds, RabbitMQ reports effects are visible and the broker takes responsibility.
- C belongs to **transaction #2**, as a fresh transaction begins after commit; `txRollback` discards uncommitted publish C.
- You do not call `txSelect` again after each commit/rollback; the channel remains transactional.
- Never call `confirmSelect` on this channel.

### 3.1. Transaction Mode Is a Channel Property, Not a Connection Property

One connection can open multiple channels:

```text
TCP Connection X
 ├─ Channel 1: tx.select          → AMQP transaction
 ├─ Channel 2: confirm.select     → Publisher confirms
 └─ Channel 3: basic.consume      → Non-transactional consumer
```

Channels maintain **independent state**. Committing Channel 1 does not "commit all messages on Channel 2." Nor does a confirm ACK on Channel 2 report the status of a transaction on Channel 1.

In the Java client, never allow multiple publisher threads to write concurrently without coordination onto the same `Channel`. Assign one channel per worker or use a proper pooling/coordination mechanism.

### 3.2. Why Can You Not Enable Both `txSelect` and `confirmSelect`?

Per RabbitMQ documentation, **a transactional channel cannot enter confirm mode; a confirm channel cannot enter transaction mode**. They are incompatible modes.

```java
Channel txChannel = connection.createChannel();
txChannel.txSelect();
// txChannel.confirmSelect(); // DO NOT do this.

Channel confirmChannel = connection.createChannel();
confirmChannel.confirmSelect();
// confirmChannel.txSelect(); // DO NOT do this.
```

Attempting to enable both on one channel triggers a protocol error and closes the channel. **Never intentionally trigger this error in production**; if testing it, use only an isolated lab channel and queue.

## 4. Which Operations Are Covered by Transactions?

RabbitMQ defines transaction semantics for:

- **`basic.publish`:** publishing messages.
- **`basic.ack`:** acknowledging delivered messages as a consumer.
- **`basic.reject`:** RabbitMQ supports transactional reject in modern versions.

Transactions do **not** cover:

- Declaring/deleting exchanges, queues, bindings, or permissions.
- **Receiving** messages via `basic.consume` or `basic.get`.
- SQL transactions in another database.
- State changes in external HTTP services.
- Cluster admin commands, policies, or workflow outcomes.

| Operation | Part of RabbitMQ Transaction? | Consequence |
|---|---|---|
| Publish A, B on transactional channel | Yes | Operations can be committed/rolled back as a group before commit |
| ACK delivery on transactional channel | Yes | ACK enters transaction, not finalized until commit |
| Reject delivery on transactional channel | Supported by RabbitMQ | Subject to protocol/broker limits; does not replace retry policy |
| `QueueDeclare`/`ExchangeDeclare`/`QueueBind` | **No** | Rollback does not delete created topology |
| Consumer receiving delivery (`basicGet`) | **No** | Rollback does not immediately return delivery to Ready |
| Insert `orders` row into PostgreSQL | **No** | DB requires its own transaction |
| Call payment API or send email | **No** | Side effects must be controlled at workflow level |

### 4.1. Topology Changes Mid-Transaction

RabbitMQ notes that resource creation/deletion operations are **non-transactional**, and semantics when exchanges/queues/bindings change while an active transaction uses them are **undefined**.

Therefore, never place `queueDeclare`, `queueDelete`, or `exchangeBind` inside a transaction expecting `txRollback` to "undo the entire topology."

**Proper structure:** provision/verify topology beforehand, use transactions only for supported operations, and decouple topology management from active business send flows.

## 5. ROLLBACK: Cancels Publish/ACK, Yet Does Not "Put Consumed Messages Back in Queue"

This is the easiest difference to misunderstand for engineers accustomed to database transactions.

Suppose a queue holds message M. A consumer fetches M via `basicGet(..., autoAck=false)`; the broker delivers M to the channel and marks it **Unacked**.

```mermaid
sequenceDiagram
    participant C as Consumer transactional channel
    participant B as RabbitMQ
    participant Q as Queue

    C->>B: tx.select
    B-->>C: tx.select-ok
    C->>Q: basic.get(autoAck=false)
    Q-->>C: M, tag=1
    Note over Q: M delivered, status Unacked
    C->>B: basic.ack(tag=1)
    Note over B: ACK sits inside transaction
    C->>B: tx.rollback
    B-->>C: tx.rollback-ok
    Note over C: ACK canceled; M remains an unACKed delivery
    C->>B: basic.ack(tag=1) + tx.commit
    B-->>C: tx.commit-ok
```

**Exact RabbitMQ Broker Semantics:**

- Transactional protocol governs **acknowledgements**, not **consuming/getting**.
- `txRollback` **does not auto-requeue** already-fetched deliveries.
- After rollback, the consumer on the same channel can still ACK or reject that delivery in a subsequent transaction.
- If the channel/connection closes while the delivery remains Unacked, the broker can requeue it for redelivery.
- A Spring listener container may **perform an extra reject/requeue** when rolling back a listener; that is **framework behavior**, not an automatic effect of the `tx.rollback` protocol command.

### 5.1. Rolling Back After ACK Does Not Roll Back Business Logic

Message-handling code example:

```java
channel.txSelect();

GetResponse delivery = channel.basicGet("orders.work", false);
if (delivery != null) {
    long tag = delivery.getEnvelope().getDeliveryTag();

    // Assumed DB update runs separately outside RabbitMQ.
    channel.basicAck(tag, false);

    channel.txRollback(); // Cancels the uncommitted ACK.
    // Delivery remains Unacked on this channel.

    channel.basicAck(tag, false);
    channel.txCommit(); // Finalizes ACK in the new transaction.
}
```

**If the business database already committed**, calling `txRollback` on RabbitMQ cannot undo the database. When the message is processed again, the application still needs idempotency.

### 5.2. Committed ACK State Can Revert After a Broker Failure

A subtle detail in [Broker Semantics](https://www.rabbitmq.com/docs/semantics): for transactional ACKs, `tx.commit-ok` proves the broker **received the acknowledgement**; it does not necessarily prove all ACK effects were persisted in a way that eliminates every possibility of redelivery. If the broker fails afterward, a transactionally ACKed message may still be redelivered.

**Never rely on transactions to eliminate consumer idempotency.**

## 6. Does `tx.commit-ok` Guarantee Atomicity?

An accurate answer requires two parts:

1. **In normal operation:** per RabbitMQ, `tx.commit-ok` indicates transaction effects are visible and the broker **takes responsibility** for publishes.
2. **In failure modes:** RabbitMQ **does not provide full ACID atomicity**, even when a transaction touches only a single queue. A broker crash mid-`tx.commit` can leave some publishes of the batch present after restart and others missing.

This is not speculation: [RabbitMQ Broker Semantics](https://www.rabbitmq.com/docs/semantics) explicitly documents this limitation.

### 6.1. One Queue, Two Publishes

```text
BEGIN TX on Channel A
  publish M1 → queue Q
  publish M2 → queue Q
COMMIT

Normal case: commit-ok, Q receives M1 and M2.
If broker fails right during commit:
  No atomicity guarantee that M1 and M2
  always both appear or both disappear after restart.
```

This differs from SQL transactions' "**all-or-nothing**" ACID expectation.

### 6.2. One Publish Fanned Out to Multiple Queues

```mermaid
flowchart LR
    P["Transactional publisher<br/>publish Event E"] --> X{"Fanout exchange"}
    X --> Q1[("audit.events")]
    X --> Q2[("inventory.events")]
    X --> Q3[("email.events")]
    X -.-> F["If broker fails during tx.commit:<br/>no atomicity across queues"]
```

AMQP specifications make no atomicity promise across multiple queues. Since RabbitMQ does not promise atomicity even on a single queue, you **cannot** build a system assuming "transactions ensure every subscriber receives all or nothing" and skip idempotency and monitoring.

### 6.3. Visibility Is Not Atomicity

| Concept | Question | RabbitMQ Transaction |
|---|---|---|
| **Visibility** | After `commit-ok`, are effects visible? | Per RabbitMQ, yes |
| **Responsibility transfer** | Did broker accept publish responsibility? | Per RabbitMQ, yes upon `commit-ok` |
| **Atomicity** | On broker crash mid-commit, all or nothing? | **Not guaranteed** |
| **Durability** | Are messages retained per queue durability/delivery mode? | Depends on queue type, persistent properties, broker state |
| **Isolation** | SQL READ COMMITTED/SERIALIZABLE levels? | Not a SQL transaction model |
| **Distributed atomicity** | Joint DB + broker commit via 2PC/XA? | **No** |

Thus, RabbitMQ AMQP transactions are **closer to a batching + commit-barrier mechanism** than a full ACID transaction.

### 6.4. What If the Commit Response Is Lost?

```mermaid
sequenceDiagram
    participant P as Publisher
    participant B as RabbitMQ
    participant Q as Queue
    P->>B: basic.publish(E1)
    P->>B: tx.commit
    B->>Q: Execute commit; E1 may become visible
    B--xP: tx.commit-ok lost over network
    Note over P: UNKNOWN OUTCOME
    P->>B: Reconnect and possibly republish E1
    B->>Q: Potential duplicate logical event E1
```

**Missing `tx.commit-ok` does not prove the broker rolled back.** The situation mirrors a lost publisher confirm: the application must preserve the event in durable storage and retry idempotently.

## 7. Transactions vs. Publisher Confirms on Performance

RabbitMQ explains that publisher confirms were introduced because traditional transactions proved too heavy. The [confirms documentation](https://www.rabbitmq.com/docs/confirms) itself illustrates a dramatic throughput drop when using transactions versus efficient confirmation mechanisms.

**Do not treat that as a fixed constant ("always exactly 250x slower").** The actual ratio depends on payload, durability, queue type, network, disk/replication, batch size, and wait pattern.

### 7.1. Per-Message Commit

```text
tx.select
publish E1 → tx.commit → wait tx.commit-ok
publish E2 → tx.commit → wait tx.commit-ok
publish E3 → tx.commit → wait tx.commit-ok
...
```

Every message waits for a `tx.commit`/`tx.commit-ok` round-trip plus broker transaction overhead. Over high-RTT links, throughput of a **single sequential thread** is tightly constrained.

### 7.2. Batch Transaction Commit

```text
tx.select
publish E1,E2,...,E100 → tx.commit → wait commit-ok
publish E101,...,E200 → tx.commit → wait commit-ok
...
```

Batching reduces commit round-trips. However:

- A failed commit leaves the entire publish group needing outcome handling.
- There is no crash ACID atomicity ensuring all messages in the batch commit "all or nothing."
- A single publish targeting a missing exchange/unauthorized resource can asynchronously fail the channel.
- Event IDs/outbox must still be preserved for verification and retry.

### 7.3. Per-Message Publisher Confirm

```text
confirm.select
publish E1 → waitForConfirmsOrDie
publish E2 → waitForConfirmsOrDie
...
```

Still waits after each message, yet uses confirm mode rather than transactions. It offers no rollback, but is lighter when the goal is simply confirming broker receipt of publishes.

### 7.4. Batch or Async Publisher Confirms

```text
confirm.select
publish E1,E2,...,E100 → waitForConfirmsOrDie once

or:

publish E1,E2,... within a bounded window
broker basic.ack(tag,multiple) asynchronously
publisher maps seq → eventId
```

This is usually the effective approach for high load, requiring management of outstanding entries, timeouts, retries, and backpressure.

### 7.5. Qualitative Comparison Table

| Strategy | Wait Frequency | App Complexity | Pipelining | Typical Use Case |
|---|---|---|---|---|
| Tx commit per message | After each publish | Medium | Low | Need rollback/transactional semantics, very low rate |
| Tx commit per batch | After each batch | Medium | Within batch | Need grouped tx operations and accept atomicity limits |
| Confirm wait per message | After each publish | Low | Low | Labs, small scripts, low traffic |
| Confirm wait per batch | After each batch | Medium | Within batch | Medium batch jobs |
| Async confirms | Non-blocking per publish | Higher | **Good** | High-throughput publishers |
| Neither tx nor confirms | No guarantee wait | Low yet risky | High | Only when message loss is acceptable |

## 8. Java Lab Part A: `tx.commit` and `tx.rollback` on One Queue

This lab uses the AMQP 0-9-1 Java client, a **dedicated practice RabbitMQ instance**, and fresh randomly named queues. Goal: observe that:

1. Publishing A/B in a transaction without committing keeps them invisible in the queue.
2. `txCommit()` makes A/B visible.
3. Publishing C/D then calling `txRollback()` ensures C/D are not enqueued.
4. Publishing E then committing leaves the queue with A, B, E.
5. On a **separate channel**, enabling confirms, publishing F to a second queue, and awaiting confirm works independently.

Created messages are verified using `queueDeclarePassive(...).getMessageCount()` with **no consumers**.

### 8.1. Preparing Broker and Dependency

An isolated Docker lab broker:

```bash
docker run -d --name rabbitmq-tx-confirm-lab \
  -p 127.0.0.1:5672:5672 \
  -p 127.0.0.1:15672:15672 \
  -e RABBITMQ_DEFAULT_USER=labuser \
  -e RABBITMQ_DEFAULT_PASS=labpass \
  rabbitmq:4.4.1-management
```

If ports 5672/15672 are in use, change host ports and update the client rather than replacing an existing broker or deleting volumes from other systems. Sample credentials are strictly for isolated labs; production requires secrets, TLS, and proper permissions.

Illustrative Maven dependency:

```xml
<dependency>
    <groupId>com.rabbitmq</groupId>
    <artifactId>amqp-client</artifactId>
    <version>5.36.0</version>
</dependency>
```

### 8.2. Complete Program

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.UUID;

public final class AmqpTransactionVsConfirmLab {

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setUsername("labuser");
        factory.setPassword("labpass");

        String runId = UUID.randomUUID()
                .toString().substring(0, 8);
        String txQueue = "lab.tx." + runId;
        String confirmQueue = "lab.confirm." + runId;

        try (Connection connection =
                     factory.newConnection("tx-vs-confirms-lab");
             Channel admin = connection.createChannel();
             Channel tx = connection.createChannel();
             Channel confirms = connection.createChannel()) {

            // Topology declared OUTSIDE transaction.
            admin.queueDeclare(txQueue, true, false, false, null);
            admin.queueDeclare(confirmQueue, true, false, false, null);

            // Only tx channel enters transaction mode.
            tx.txSelect();

            publish(tx, txQueue, "A");
            publish(tx, txQueue, "B");

            // Before tx.commit: A and B are not visible in queue yet.
            requireReady(admin, txQueue, 0);

            tx.txCommit();
            requireReady(admin, txQueue, 2);

            publish(tx, txQueue, "C");
            publish(tx, txQueue, "D");

            tx.txRollback();
            // C and D belonged to the rolled-back transaction.
            requireReady(admin, txQueue, 2);

            publish(tx, txQueue, "E");
            tx.txCommit();
            requireReady(admin, txQueue, 3);

            // Confirm mode on a DIFFERENT channel.
            confirms.confirmSelect();
            publish(confirms, confirmQueue, "F");
            confirms.waitForConfirmsOrDie(5_000);
            requireReady(admin, confirmQueue, 1);

            // Fetch messages to verify body/messageId.
            List<String> txIds = List.of(
                    getAndAck(admin, txQueue),
                    getAndAck(admin, txQueue),
                    getAndAck(admin, txQueue));

            if (!txIds.equals(List.of("A", "B", "E"))) {
                throw new IllegalStateException(
                        "Unexpected transaction messages: " + txIds);
            }
            if (!"F".equals(getAndAck(admin, confirmQueue))) {
                throw new IllegalStateException(
                        "Confirm queue must contain F");
            }

            requireReady(admin, txQueue, 0);
            requireReady(admin, confirmQueue, 0);

            System.out.println(
                    "PASS: transaction queue contained A,B,E");
            System.out.println(
                    "PASS: confirms queue contained F");
            System.out.println(
                    "Lab queues: " + txQueue + ", " + confirmQueue);

            // Lab created durable queues; delete only these two
            // queues once verification is complete.
        }
    }

    private static void publish(
            Channel channel, String queue, String id)
            throws Exception {

        AMQP.BasicProperties props =
                new AMQP.BasicProperties.Builder()
                        .contentType("text/plain")
                        .contentEncoding("UTF-8")
                        .deliveryMode(2) // Persistent message
                        .messageId(id)
                        .build();

        channel.basicPublish(
                "",              // Default exchange
                queue,           // Route by queue name
                props,
                id.getBytes(StandardCharsets.UTF_8));
    }

    private static String getAndAck(
            Channel channel, String queue) throws Exception {
        GetResponse response = channel.basicGet(queue, false);
        if (response == null) {
            throw new IllegalStateException(
                    "No message found in " + queue);
        }

        String id = response.getProps().getMessageId();
        channel.basicAck(
                response.getEnvelope().getDeliveryTag(), false);
        return id;
    }

    private static void requireReady(
            Channel channel, String queue, int expected)
            throws Exception {
        int actual =
                channel.queueDeclarePassive(queue).getMessageCount();
        if (actual != expected) {
            throw new IllegalStateException(
                    queue + " Ready=" + actual
                    + ", expected=" + expected);
        }
    }
}
```

### 8.3. Why Use Three Channels?

| Channel | Mode | Responsibility |
|---|---|---|
| `admin` | Neither tx nor confirms | Declare queues, inspect Ready, fetch and ACK lab messages |
| `tx` | `txSelect()` | Publish A–E, commit/rollback |
| `confirms` | `confirmSelect()` | Publish F and wait for publisher confirm |

This keeps incompatible modes cleanly separated. **`txCommit` applies strictly to the `tx` channel**, without affecting F sent over the `confirms` channel.

### 8.4. Expected Results

```text
Before committing A,B:       txQueue Ready = 0
After txCommit A,B:           txQueue Ready = 2
After txRollback C,D:         txQueue Ready = 2
After txCommit E:             txQueue Ready = 3
After confirm ACK of F:       confirmQueue Ready = 1
After fetch and ACK check:    both Ready = 0
PASS: transaction queue contained A,B,E
PASS: confirms queue contained F
```

**Conditions for these results:** fresh queues, no other consumers, no unexpected TTL/overflow/alternate routing, and healthy channels. If another consumer runs concurrently, `Ready` changes and no longer reflects publish counts accurately. Do not cite healthy-lab results as proof of "all-or-nothing" under broker crashes mid-`tx.commit`.

### 8.5. When Can It Fail?

- Queue altered or deleted mid-test.
- Wrong exchange/routing key preventing messages from reaching queues.
- User lacks configure/write/read permissions.
- Connection lost before `commit-ok`/confirm.
- Broker disk/memory alarm or queue type with unexpected storage rules.
- Queue name colliding with stale data; random suffixes mitigate this.
- Another consumer already consuming messages.

When a test errors, **inspect topology and broker state before purging/deleting data**. Never apply "delete queue and retry" in shared environments.

## 9. Java Lab Part B: `tx.rollback` Does Not Requeue Consumed Messages

This lab specifically demonstrates consumer-side semantics. Use a fresh queue and a single consumer on **one transactional channel**:

```java
try (Channel admin = connection.createChannel();
     Channel txConsumer = connection.createChannel()) {

    String queue = "lab.tx.consumer."
            + UUID.randomUUID().toString().substring(0, 8);

    admin.queueDeclare(queue, true, false, false, null);

    // Publish outside transaction so one Ready message exists.
    admin.basicPublish(
            "", queue,
            new AMQP.BasicProperties.Builder()
                    .deliveryMode(2).build(),
            "M1".getBytes(StandardCharsets.UTF_8));

    txConsumer.txSelect();

    // Receiving messages is NON-transactional.
    GetResponse m = txConsumer.basicGet(queue, false);
    if (m == null) {
        throw new IllegalStateException("Expected M1");
    }

    long tag = m.getEnvelope().getDeliveryTag();

    // ACK sits inside the current transaction.
    txConsumer.basicAck(tag, false);

    // Cancels the ACK, does NOT cancel having called basicGet.
    txConsumer.txRollback();

    // Do not expect to re-fetch M1 via basicGet on another channel
    // to "verify rollback": M1 stays Unacked on txConsumer.

    // Can still ACK the delivery in the next transaction:
    txConsumer.basicAck(tag, false);
    txConsumer.txCommit();

    // Clean up only the lab queue when finished.
}
```

**Note:** this is a snippet inside a method that already holds a `connection` variable (such as from Section 8's factory/connection). It is an **independent experiment**—do not mix it into Section 8's class lifecycle.

If you want M1 redelivered to another worker rather than re-ACKing it, use explicit requeue/reject or close the channel holding the Unacked message. **Never expect `tx.rollback` to requeue automatically.**

### 9.1. Comparing Spring Listener Rollback

Spring AMQP may roll back a channel transaction **and then proactively reject/requeue** the delivery when a listener fails, depending on `defaultRequeueRejected` and container configuration. Seeing a message return to the queue after a Spring listener rollback **does not contradict** RabbitMQ semantics: Spring itself performed that extra message-rejection step.

Never cite Spring listener rollback behavior as proof that raw Java client `txRollback` auto-requeues.

## 10. Java Lab Part C: Illustrating Commit and Confirm Cost

This section does not require an absolute benchmark. Use two fresh lab queues, both classic/durable, persistent messages, identical broker and payload, and no consumers:

### 10.1. Per-Message Tx Commit

```java
txChannel.txSelect();

long start = System.nanoTime();

for (int i = 0; i < 100; i++) {
    publish(txChannel, txQueue, "tx-" + i);
    txChannel.txCommit();
}

long elapsed = System.nanoTime() - start;
```

### 10.2. Per-Message Confirm Wait

```java
confirmChannel.confirmSelect();

long start = System.nanoTime();

for (int i = 0; i < 100; i++) {
    publish(confirmChannel, confirmQueue, "confirm-" + i);
    confirmChannel.waitForConfirmsOrDie(10_000);
}

long elapsed = System.nanoTime() - start;
```

### 10.3. Batch Confirms

```java
int batchSize = 20;
int inBatch = 0;

long start = System.nanoTime();

for (int i = 0; i < 100; i++) {
    publish(confirmChannel, confirmQueue, "batch-" + i);
    inBatch++;

    if (inBatch == batchSize) {
        confirmChannel.waitForConfirmsOrDie(10_000);
        inBatch = 0;
    }
}
if (inBatch > 0) {
    confirmChannel.waitForConfirmsOrDie(10_000);
}

long elapsed = System.nanoTime() - start;
```

**For clean measurements**, use **separate queues per mode** or clear only the lab queues between trials so Ready counts never interfere, and never share one channel across multiple publisher threads.

Formula:

\[
\text{Confirmed throughput} =
\frac{\text{successfully confirmed publishes}}
{\text{measured duration (seconds)}}
\]

Never count NACKs, timeouts, or no-route returns as successful publishes. Repeat multiple runs, exclude connection/topology setup and per-message console logging, and alternate strategy order to minimize warm-up/cache bias.

### 10.4. Self-Measured Results Table

| Mode | Message Count | Duration (s) | Confirmed msg/s | Notes |
|---|---:|---:|---:|---|
| Per-message tx commit | 100 | ... | ... | `txCommit()` per message |
| Batch-20 tx commit | 100 | ... | ... | `txCommit()` every 20 messages |
| Per-message confirm | 100 | ... | ... | `waitForConfirmsOrDie` per message |
| Batch-20 confirm | 100 | ... | ... | One wait every 20 messages |
| Async confirm window 100 | 100 | ... | ... | Callbacks, pending map, and bounded window |

Fill in figures from real runs. Never extrapolate an invariant speedup ratio across all RabbitMQ versions or queue types.

## 11. AMQP Transaction Errors and the Meaning of `tx.commit-ok`

### 11.1. `basic.publish` Remains an Asynchronous Frame

Even in transaction mode, `basic.publish` and `basic.ack` remain asynchronous protocol methods. Publishing to a non-existent exchange can make the broker close the channel before or while the app awaits commit; `basicPublish(...)` not throwing synchronously does not guarantee the message is valid.

RabbitMQ checks permissions/resources early and reports errors asynchronously. Handle:

- `ShutdownSignalException` / channel close.
- Exceptions from `txCommit()` or corresponding client APIs.
- Transactions with indeterminate outcomes due to network failures.
- Logging exchange/routingKey/eventId without leaking sensitive payloads.

### 11.2. Transactions and Mandatory Returns

When publishing with `mandatory=true` and no destination queue matches, RabbitMQ can send `basic.return`; per current semantics, transaction-related returned messages are sent **before `tx.commit-ok`**.

However, do not rely on transactions to guarantee a message reached **the exact business queue**:

- `tx.commit-ok` does not mean a specific queue received it.
- `basic.return` signals **no destination queue** per routing, not a consumer ACK.
- If an alternate exchange routes to a parking queue, **no return** may occur.
- AMQP 0-9-1 carries specific limitations/recommendations regarding mandatory publishes in transactions; check RabbitMQ-specific behavior and your version before designing routing guarantees.

### 11.3. A Errored Channel in a Transaction Must Be Recreated

A channel closed due to a protocol error cannot be recovered by calling `txRollback` on that same dead channel. You must:

1. Close/discard the broken channel.
2. Keep events with indeterminate outcomes in an outbox/durable source.
3. Open a fresh channel and enable the required mode.
4. Retry under a policy with backoff and idempotency.
5. Alert on permanent topology or permission errors instead of retrying infinitely.

### 11.4. `tx.commit-ok` Differs from Publisher Confirms in Granularity

`tx.commit-ok` confirms **one transaction commit**, providing no publish sequence numbers to correlate individual messages in a batch. If commit fails or times out, it is very hard to tell which messages in the group survived after the failure.

Publisher confirms emit ACK/NACK by publish sequence number: the application can track **each individual publish**; especially with confirm callbacks, `multiple` lets you confirm a range while retaining correlation.

**Do not confuse:** a publisher confirm ACK for a publish fanned out to multiple queues still does not guarantee all consumers processed it; it only reflects the broker taking publish responsibility under routing/queue semantics.

## 12. Spring AMQP: `channelTransacted` and `RabbitTransactionManager`

Spring AMQP provides abstractions for AMQP transactions, yet **does not turn RabbitMQ transactions into XA transactions**.

### 12.1. Enabling Transactional Channels in `RabbitTemplate`

```java
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class RabbitTransactionConfig {

    @Bean
    RabbitTemplate transactedRabbitTemplate(
            ConnectionFactory connectionFactory) {
        RabbitTemplate template = new RabbitTemplate(connectionFactory);
        template.setChannelTransacted(true);
        return template;
    }
}
```

With `setChannelTransacted(true)`, Spring uses a transactional channel and manages commit/rollback per operation scope. When no external transaction exists, template operations commit per framework rules at operation end.

**Important:** this transactional template bean is designed for AMQP transactions. Never mix publisher-confirm mode on the same channel with transaction mode or assume `publisher-confirm-type=correlated` and `channelTransacted=true` combine into one unified mode.

### 12.2. `RabbitTransactionManager` Groups Multiple Sends in One Rabbit Transaction

`RabbitTransactionManager` manages **RabbitMQ transactions**, not simultaneous RabbitMQ and database transactions.

```java
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.amqp.rabbit.transaction.RabbitTransactionManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class RabbitTxBeans {

    @Bean
    RabbitTemplate txRabbitTemplate(ConnectionFactory cf) {
        RabbitTemplate template = new RabbitTemplate(cf);
        template.setChannelTransacted(true);
        return template;
    }

    @Bean
    RabbitTransactionManager rabbitTransactionManager(
            ConnectionFactory cf) {
        return new RabbitTransactionManager(cf);
    }
}
```

A service using `TransactionTemplate` with an **explicitly selected `RabbitTransactionManager`**:

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.amqp.rabbit.transaction.RabbitTransactionManager;
import org.springframework.stereotype.Service;
import org.springframework.transaction.support.TransactionTemplate;

@Service
public class RabbitTxBatchPublisher {
    private final RabbitTemplate rabbit;

    private final TransactionTemplate transactionTemplate;

    public RabbitTxBatchPublisher(
            RabbitTemplate txRabbitTemplate,
            RabbitTransactionManager rabbitTransactionManager) {
        this.rabbit = txRabbitTemplate;
        this.transactionTemplate =
                new TransactionTemplate(rabbitTransactionManager);
    }

    public void publishTwoMessages(String first, String second) {
        transactionTemplate.executeWithoutResult(status -> {
            rabbit.convertAndSend("", "orders.work", first);
            rabbit.convertAndSend("", "orders.work", second);

            // Do not call txCommit directly here.
            // TransactionTemplate/manager commits for the scope.
        });
    }
}
```

This snippet requires queue `orders.work` to exist and bean/injection names not to conflict with other templates/transaction managers in the application. In projects with multiple `RabbitTemplate` or `PlatformTransactionManager` beans, use `@Qualifier` accordingly.

**Limitation:** a Spring transaction scope groups Rabbit operations, **without promising full atomicity if the broker crashes mid-commit**. When a DB transaction also participates, clearly designate the transaction manager and coordinate commit order.

### 12.3. Transacted Spring Listener and Rollback

```java
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class TransactionalListenerConfig {

    @Bean
    SimpleRabbitListenerContainerFactory transactedListenerFactory(
            ConnectionFactory cf) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(cf);
        factory.setChannelTransacted(true);
        factory.setPrefetchCount(10);
        return factory;
    }
}
```

A listener can then reference `containerFactory="transactedListenerFactory"`. When the listener fails, Spring rolls back the transaction and handles the unACKed delivery per error policy/container config, potentially rejecting/requeuing it.

**Do not confuse:** in raw RabbitMQ, `txRollback` does not requeue received deliveries; the Spring container may perform an extra reject/requeue step to achieve expected listener-transaction semantics.

### 12.4. Does Spring `@Transactional` Combined with a DB Guarantee All-or-Nothing?

**No.** Spring AMQP transaction synchronization with a database uses what is called **Best Efforts 1 Phase Commit**. It is **not distributed two-phase commit / XA**.

Suppose an application:

1. Opens a database transaction.
2. Inserts an order.
3. Publishes to RabbitMQ in a synchronized AMQP transaction.
4. Commits the database successfully.
5. RabbitMQ commit fails.

The result can be **an order existing in the DB with no event confirmed by RabbitMQ**, or an ambiguous state on connection loss.

Spring AMQP also cautions that certain errors during the **after-completion** phase of transaction synchronization may only be logged unless appropriate capture/check mechanisms are enabled; verify your version and test failure modes.

### 12.5. Why Does `RabbitTransactionManager` Not Support XA?

Spring documentation states explicitly that `RabbitTransactionManager` does not participate in XA transactions with databases. Placing `@Transactional` on a method does not automatically turn a message publish and a SQL `INSERT` into one atomic transaction.

When you must ensure a saved order guarantees the event is eventually sent, the standard design is a **transactional outbox**, not increasing RabbitMQ transaction complexity to mimic 2PC.

## 13. Reliable Solution for DB + RabbitMQ: Transactional Outbox

The classic problem is **dual write**:

```text
BEGIN SQL transaction
  INSERT orders ...
COMMIT SQL

PUBLISH OrderCreated to RabbitMQ
```

If the process dies **after SQL COMMIT but before publish**, the system has an order with no event.

Try reversing the order:

```text
PUBLISH OrderCreated
BEGIN SQL
  INSERT orders ...
ROLLBACK SQL
```

You can end up with an event for a non-existent order. **AMQP transactions cannot eliminate either gap**, because they do not commit atomically with a SQL DB.

### 13.1. Outbox in the Same SQL Transaction

```mermaid
flowchart LR
    API["Order API"] --> TX["DB transaction:<br/>orders + outbox"]
    TX --> DB[("Database")]
    DB --> RELAY["Outbox relay"]
    RELAY -->|"Publish with confirm"| B{"RabbitMQ"}
    B --> Q[("orders.events")]
    B -->|"ACK/NACK"| RELAY
    RELAY -->|"Mark sent on ACK"| DB
    Q --> C["Idempotent consumer"]
```

Persist the order and outbox event in **the same SQL transaction**:

```sql
BEGIN;

INSERT INTO orders (order_id, state)
VALUES ('O-1001', 'CREATED');

INSERT INTO outbox_events (
    event_id, aggregate_id, event_type, payload, status
) VALUES (
    'E-1001', 'O-1001', 'OrderCreated',
    '{"orderId":"O-1001"}', 'NEW'
);

COMMIT;
```

Tables/columns here are illustrative; production schemas need keys, timestamps, leases, retry schedules, and retention.

The relay reads the outbox and publishes with a **stable `eventId`**, waits for publisher confirm, and marks sent only when the broker confirms and routing policy is satisfied.

### 13.2. Outbox with Confirms Does Not Require `tx.select`

A relay can use:

```java
publisherChannel.confirmSelect();

publisherChannel.basicPublish(
        "orders.events",
        "order.created",
        propertiesWithEventId,
        eventBody);

publisherChannel.waitForConfirmsOrDie(10_000);

outboxRepository.markPublished(eventId);
```

This is a simple sequential pattern. For high throughput, the relay should use batch/async publisher confirms with a bounded outstanding window, while keeping the outbox as the durable data source.

### 13.3. Missing Confirm ≠ Definitive Publish Failure

```mermaid
sequenceDiagram
    participant R as Outbox relay
    participant B as RabbitMQ
    participant Q as Queue
    R->>B: publish E-1001
    B->>Q: Accept E-1001
    B--xR: Publisher confirm ACK lost
    Note over R: Outbox E-1001 remains NEW/UNKNOWN
    R->>B: Retry E-1001 (same eventId)
    B->>Q: May hold a second copy of E-1001
```

Because messages may be replayed, consumers must be idempotent. One approach is a unique constraint on `(consumer_name, event_id)` alongside the business transaction.

### 13.4. Consumer Idempotency

```sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id VARCHAR(100) NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
```

When receiving an event:

1. Start the consumer's DB transaction.
2. Attempt to insert the processing key for `(consumer_name, eventId)`.
3. If the key already exists: side effects were already handled per policy → skip repeating and ACK delivery.
4. If the insert succeeds: execute the business update **in the same transaction**.
5. Commit, then consumer ACK.
6. If the ACK is lost, redelivery finds the key already present and skips repeating side effects.

**Never assume publisher confirms, AMQP tx, or consumer ACKs create automatic exactly-once across multiple systems.**

## 14. Configuring Transactions and Confirms in Spring: Avoiding Overlap

An application may have multiple publisher workflows. Keep them cleanly separated:

| Flow | How to Configure |
|---|---|
| Legacy flow needing Rabbit transactions | Dedicated `RabbitTemplate` with `channelTransacted=true` |
| Standard publisher needing ACK/NACK | `publisherConfirmType=CORRELATED` + `CorrelationData` |
| Simple confirm-waiting script | `publisherConfirmType=SIMPLE` and scoped `RabbitTemplate.invoke(...)` |
| Transacted consumer listener | Listener container `channelTransacted=true` per appropriate config |
| DB + message consistency | SQL outbox transaction + relay publisher confirms |

### 14.1. Correlated Confirms Example in Spring AMQP

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: labuser
    # Password via SPRING_RABBITMQ_PASSWORD
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

```java
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

public final class ConfirmedEventPublisher {
    private final RabbitTemplate template;

    public ConfirmedEventPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public CorrelationData send(String eventId, String payload) {
        CorrelationData correlation = new CorrelationData(eventId);

        template.convertAndSend(
                "orders.events",
                "order.created",
                payload,
                message -> {
                    message.getMessageProperties()
                           .setMessageId(eventId);
                    return message;
                },
                correlation);

        // Return correlation for caller to track future/confirm.
        // Do NOT mark outbox SENT right here.
        return correlation;
    }
}
```

The caller must inspect confirm ACK/NACK and returns, and handle timeouts/UNKNOWN; the code merely illustrates correlating each logical event. Once using Spring correlated confirms, never call `setChannelTransacted(true)` on that same template.

### 14.2. Channel Cache and Incompatible Modes

When Spring manages channels, it does not open/close a TCP connection per message. `CachingConnectionFactory` reuses connections/channels; however, a channel that entered transaction mode cannot switch to confirm mode.

If an application uses both workflows, configure **separate factories/templates that genuinely isolate channel modes** rather than assuming flipping a boolean between sends converts an already-used channel into the other mode.

In complex projects, configure separate connection factories to isolate transactional publishing from confirm publishing when needed; verify lifecycle/pooling and test real paths before deploying to production.

## 15. When Should You Actually Choose AMQP Transactions?

With modern RabbitMQ, AMQP transactions have a fairly narrow sweet spot.

### 15.1. Potentially Suitable

- Legacy systems already built on transactional channels with comprehensive regression tests.
- Cases needing publish + consumer ACK grouped on one AMQP channel while accepting RabbitMQ's semantics.
- Very low-traffic scripts or workflows wanting to test rolling back publishes **before commit**.
- Educational lessons exploring AMQP 0-9-1 and the boundary between transactional ACKs and requeues.
- Framework integrations that already rely on transaction handling where the team explicitly understands it is **not XA/ACID**.

### 15.2. Usually Not the Best Choice

- Simply needing to know whether publishing succeeded → **publisher confirms**.
- Needing thousands or tens of thousands of messages/s → **batch or async confirms**.
- Guaranteeing DB and RabbitMQ commit atomically → **transactional outbox**.
- Guaranteeing multi-queue fanout is always "all-or-nothing" under broker crashes → **AMQP transactions do not guarantee it**.
- Rolling back SQL via `txRollback` → **impossible**.
- Expecting `txRollback` to automatically requeue consumed messages → **not raw RabbitMQ protocol behavior**.

### 15.3. Quick Decision Table

| Requirement | Preferred Choice | Extra Checks |
|---|---|---|
| Low-rate events, explicit send confirm | Per-message confirm | Mandatory returns, timeouts, outbox if critical |
| Medium-throughput outbox relay | Batch confirms | Batch-wide NACK/timeout handling, consumer idempotency |
| High-load relay needing per-event correlation | Async confirms | Sequence map, bounded window, backpressure |
| Discard uncommitted publishes on a channel | AMQP transaction | Do not demand ACID atomicity under crashes |
| Roll back consumed deliveries | Explicit reject/requeue or container policy | `tx.rollback` does not auto-requeue |
| Guarantee DB order → eventual event publish | Outbox + publisher confirms | Relay retries, idempotency, observability |
| Need one consumer processing tasks in order | SAC / key-based sharding | Prefetch, failover, business versioning |
| Queue full / NACKs | Backpressure + retries | `drop-head` vs `reject-publish`, DLQ/parking |

## 16. Monitoring Performance and Safety

Monitor AMQP transactions and publisher confirms **with separate metrics**, never sharing a generic "ACK" counter.

| Metric/Signal | Question |
|---|---|
| `rabbitmq_tx_commit_total` | How many transaction commits were requested? |
| `rabbitmq_tx_commit_latency_seconds` | What is commit latency p50/p95/p99? |
| `rabbitmq_tx_rollback_total` | How many intentional rollbacks occurred? |
| `publisher_confirms_ack_total` | How many publishes did the broker ACK? |
| `publisher_confirms_nack_total` | Why were publishes NACKed? |
| `publisher_confirm_latency_seconds` | How long did broker confirmation take? |
| `publisher_returns_total` | Are there unroutable messages? |
| `publisher_outstanding_count` | How many publishes are awaiting confirms? |
| `outbox_unsent_total` | Is durable unsent work backing up? |
| `messages_ready` / `messages_unacknowledged` | Are queues piling up or consumers holding deliveries? |
| `disk_free`, memory alarms, flow control | Is a broker bottleneck slowing commits/confirms? |
| `queue_type`, quorum availability | Are persistence/replication affecting latency? |

**Metric names are suggestions for self-instrumented telemetry**, not guarantees that RabbitMQ's Prometheus exporter exposes those exact names by default.

### 16.1. Calculating Actual Throughput

\[
\text{Throughput (message/s)} =
\frac{\text{Successfully confirmed messages}}
{\text{Measured time interval}}
\]

For a tx commit of a 100-message batch, **one `commit-ok` ≠ one message**. Count the messages committed in that batch; if commit failed or is `UNKNOWN`, never count the batch as 100 successful messages.

For publisher confirms, count ACKs by sequence and handle `multiple=true` accurately.

### 16.2. Variables to Hold Constant When Benchmarking

- RabbitMQ server/client versions.
- Queue type (classic/quorum), durability, replication.
- Delivery mode (persistent/transient).
- Payload size and message properties.
- Network/TLS topology and publisher–broker distance.
- Channel/thread counts, batch size, outstanding window.
- Target queue count and binding topology.
- Disk/memory pressure and background broker load.
- Measurement window, warm-up, and trial repetitions.
- Return rate, NACKs, timeouts, and channel errors.

Never compare "transacted durable queue" against "confirmed transient queue" and claim the entire difference comes from transactions.

### 16.3. Security in Labs and Production

- Use isolated vhosts/resources for commit/rollback tests.
- Never run tests that intentionally crash brokers or fill disks in production.
- Lab credentials stay local; production uses secrets and TLS.
- Producers need exchange publish permissions, consumers need queue read permissions, and admin/declare accounts hold minimal scoped rights.
- Never log sensitive bodies or use `eventId` as high-cardinality metric labels.
- Never delete a production durable queue just to clear messages from an experiment.

## 17. Common Misconceptions and Fixes

| Misconception | Reality |
|---|---|
| "RabbitMQ tx is like ACID SQL transactions" | RabbitMQ does not guarantee ACID atomicity on crash, even for one queue |
| "Tx rollback auto-requeues fetched messages" | Only rolls back ACKs; message fetching is non-transactional |
| "Tx commit can roll back the DB" | AMQP tx does not control DB transactions |
| "`RabbitTransactionManager` performs XA with PostgreSQL" | No; Spring calls that coordination best-efforts one-phase commit |
| "Tx and confirms can share one channel" | The two modes are mutually exclusive |
| "`tx.commit-ok` carries per-message publish sequences" | No; `commit-ok` confirms the commit, not per-message callbacks |
| "Publisher confirm ACK means consumer ACKed" | Two independent mechanisms |
| "Batch tx commit is atomic across all queues" | No atomicity guarantee under broker crashes |
| "No immediate error on `basicPublish` means publish succeeded" | Publish is an async frame; errors may arrive later |
| "Lost `commit-ok` means the transaction failed" | Outcome may be `UNKNOWN` |
| "Every commit is always exactly 250x slower than confirm" | Ratio varies by workload/version/batch; benchmark to know |
| "Batch tx provides exactly-once" | Retries/duplicates can happen; consumers must remain idempotent |
| "Spring listener rollback proves `tx.rollback` auto-requeues" | Spring proactively performs extra reject/requeue after rollback |

## 18. End-of-Lesson Practice Exercises

### Exercise 1 — Predict Commit/Rollback

Queue `Q` is empty with no consumers. A channel called `txSelect`.

```text
publish A
publish B
txCommit
publish C
publish D
txRollback
publish E
txCommit
```

Questions:

1. After the first commit, how many messages are in `Q`?
2. After the second rollback, which messages are in `Q`?
3. After committing E, which messages are in `Q`?
4. Must you call `txSelect` again after the first commit?
5. Does `txRollback` undo `queueDeclare`?

**Answer:** after commit 1, A and B; rollback discards C and D; after committing E, A, B, and E. No need to re-call `txSelect`; `queueDeclare` is non-transactional.

### Exercise 2 — Transactional Consumer ACK

A consumer calls `basicGet(autoAck=false)` to fetch M1, then `basicAck(tag,false)` and `txRollback`. What happens?

- Does the message automatically return to `Ready`?
- Can the channel still ACK/reject that tag?
- If the channel closes before a new ACK, can the message be redelivered?
- Why might a Spring listener rollback behave differently?

**Answer:** rollback cancels the ACK; getting the message is not rolled back. The delivery remains Unacked and can still be ACKed/rejected while the channel stays open; upon channel close, RabbitMQ may requeue it. Spring performs an extra reject/requeue step.

### Exercise 3 — Broker Failure Mid-Commit

A publisher transaction contains three publishes to one queue. The broker crashes during `tx.commit`. After restart, the app finds only one message.

Explain:

1. Does this contradict RabbitMQ's stated atomicity guarantees?
2. Should you delete the entire outbox because "`txCommit` was called"?
3. When retrying all three messages, what mechanism does the consumer need?
4. When fanning out to two queues, must you design for partial success?

**Hint:** RabbitMQ does not guarantee atomicity in failure modes; without confirmation, keep durable records and retry idempotently.

### Exercise 4 — Comparing Throughput

Given hypothetical measurements:

| Method | 1,000 Messages | Duration |
|---|---:|---:|
| Per-message tx commit | 1,000 | 12 s |
| Batch-50 tx commit | 1,000 | 2 s |
| Per-message confirm | 1,000 | 4 s |
| Batch-50 confirm | 1,000 | 0.5 s |

Calculate msg/s for each method. Can you conclude "RabbitMQ is always 24x faster with confirm batch"? Why must you repeat measurements while holding queue type, payload, network, and broker load constant?

**Answer:** ~83.3; 500; 250; 2,000 msg/s from the table. You cannot derive an invariant ratio from hypothetical data.

### Exercise 5 — Choosing DB + RabbitMQ Design

A system saves orders to PostgreSQL and then emits events.

1. If `@Transactional` wraps both SQL insert and `RabbitTemplate.convertAndSend`, does it guarantee XA?
2. If DB commits cleanly while Rabbit commit fails, what happens?
3. What outbox design prevents dropping events?
4. When the relay gets ACK yet crashes before updating the outbox, how does the consumer handle duplicates?
5. With an alternate exchange, why is confirm ACK still insufficient to claim the event entered the business queue?

### Exercise 6 — Choosing the Exact API

Match each requirement with an API:

| Requirement | Hint |
|---|---|
| Discard uncommitted C,D after committing A,B | `txRollback` on transactional channel |
| Wait for broker confirmation per publish | `confirmSelect` + `waitForConfirmsOrDie` |
| Track per-publish ACK/NACK at high load | Confirm callbacks + `getNextPublishSeqNo` |
| Rabbit transactions in Spring | `setChannelTransacted(true)` and `RabbitTransactionManager` when scoped |
| Avoid losing events between DB commit and publish | Transactional outbox |
| Complete a consumer delivery | `basicAck` on receiving channel |

### Exercise 7 — Non-Destructive Fault Testing

Design tests in an isolated vhost to simulate:

1. Basic publish to a non-existent exchange.
2. `txCommit` after sending messages, dropping client connection to lose the response (cannot assert exact outcome).
3. Publisher confirms timing out on a slow broker.
4. Fanout message to two queues where one consumer fails.
5. Outbox retries and consumer idempotency.

**Test only in isolated environments.** Never stop production nodes, alter policies, or wipe volumes on live clusters to create failure modes.

## 19. Production Implementation Checklist

- [ ] Understand AMQP 0-9-1 transactions and publisher confirms are **two incompatible channel modes**.
- [ ] Never call `confirmSelect` on a channel already using `txSelect`, or vice versa.
- [ ] When using tx, use `txCommit`/`txRollback` within proper channel scope.
- [ ] Never include queue/exchange/binding declarations in rollback expectations.
- [ ] Remember `txRollback` does not requeue deliveries fetched via `basicGet`/`basicConsume`.
- [ ] Never assume ACID atomicity when the broker crashes mid-commit.
- [ ] Never use Rabbit transactions to claim DB+broker atomicity.
- [ ] Use publisher confirms when the goal is receiving publish ACK/NACKs.
- [ ] When using async confirms, track sequences/channel generations and `multiple`.
- [ ] Handle `basic.return`/mandatory; never treat ACK as proof of reaching the right business queue.
- [ ] Maintain `eventId` and a durable outbox/source for critical messages.
- [ ] Treat timeouts or lost responses as `UNKNOWN`, never assuming definitive rollback.
- [ ] Keep consumers idempotent across retries, reconnects, and redeliveries.
- [ ] Implement retry/backoff and alerting without causing retry storms.
- [ ] Use Spring `channelTransacted` and `RabbitTransactionManager` intentionally.
- [ ] Never mistake Spring best-efforts transaction synchronization for XA/2PC.
- [ ] Benchmark separately across queue types, payloads, transaction/confirm modes, and batch sizes.
- [ ] Monitor commit/confirm latency, errors, backlogs, and disk/memory alarms.
- [ ] Never put `messageId` into high-cardinality metric labels; keep secrets/PII out of logs.
- [ ] Maintain graceful shutdown and safe replay workflows with the outbox.
- [ ] Rehearse failure modes in a lab without impacting shared brokers.
- [ ] Document for operations which workflows are transactional vs. confirm-based.

## 20. Summary and References

**Six key conclusions:**

1. **AMQP transactions** use `tx.select`, `tx.commit`, and `tx.rollback` to manage publishes/acks on a channel; **publisher confirms** use `confirm.select` and ACK/NACK by publish sequence. **Both cannot be enabled on the same channel.**
2. **Rolling back uncommitted publishes** is a transaction feature; publisher confirms have no rollback. However, **rolling back ACKs does not auto-requeue consumed messages**.
3. **RabbitMQ does not guarantee ACID atomicity in broker-failure scenarios**, even for a single queue; fanout/multiple queues also carry partial-effect risks. Transactions act more like a batching mechanism than SQL transactions.
4. **`tx.commit-ok` does not prove consumers finished or databases committed.** When responses are lost, outcomes become indeterminate and retries can create duplicates.
5. **Publisher confirms are usually more efficient** for send confirmations; batch/streaming offers higher throughput than per-message waiting or committing. Choose based on measured workloads.
6. **DB + RabbitMQ consistency should rely on an outbox and consumer idempotency**, never on a Spring `@Transactional` flag or AMQP transaction to simulate XA.

Official documentation to consult for your specific broker/framework versions:

1. [RabbitMQ — Broker Semantics](https://www.rabbitmq.com/docs/semantics): table of transactional effects, rolling back consumed deliveries, lack of atomicity even on single queues, `tx.commit-ok`.
2. [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): confirm scope, ACK/NACK, incompatibility between transactional and confirm modes, performance.
3. [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): network failures, message safety, retries, and duplicates.
4. [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): publisher confirms, returns, unroutable messages, and flow control.
5. [RabbitMQ — AMQP 0.9.1 Compatibility](https://www.rabbitmq.com/docs/specification): transaction and multi-queue protocol limitations.
6. [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): channels, publisher callbacks, recovery, and thread safety.
7. [RabbitMQ Tutorial #7 — Publisher Confirms (Java)](https://www.rabbitmq.com/tutorials/tutorial-seven-java): per-message, batch, and asynchronous confirms.
8. [Spring AMQP — Transactions](https://docs.spring.io/spring-amqp/reference/amqp/transactions.html): `channelTransacted`, `RabbitTransactionManager`, Best Efforts 1 Phase Commit, rollback/requeue.
9. [Spring AMQP — AmqpTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): confirms/returns, `RabbitTemplate`, and transactional configuration.
10. [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): durability, replication, and operational limits.

Clearly understanding how **AMQP transactions differ from publisher confirms in rollback capability, confirmation scope, and performance** lets you use RabbitMQ purposefully: leverage publisher confirms for reliable event emission, reserve transactions only for rare cases that truly need them, and never equate channel transactions with database transactions or business-level exactly-once.

# Points Where Data Can Be Lost Along the Send, Store, Receive, and Process Journey

A message travels from the event-producing application to the final processing application across **multiple system boundaries**. RabbitMQ may operate normally, the publisher may encounter no exceptions, and the queue may have no messages left, yet the business task still has not been completed. Conversely, a message may already have been safely stored by the broker, while the publisher fails to receive confirmation, causing the application to resend and create a **duplicate**.

To build a reliable asynchronous messaging system, three outcomes must be distinguished:

- **Data loss / lost work:** an event that should have been processed no longer has a reliable source to continue or reconstruct it.
- **Unknown outcome:** one side does not know whether the previous operation completed—for example, the broker stored the message, but the publisher lost its connection before receiving the confirm.
- **Duplicate processing (*duplicate delivery/effect*):** a message is republished or redelivered, sometimes after the business transaction has already committed, requiring protection against duplicate side effects.

This lesson belongs to the **Delivery Guarantees** chapter of the `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ` module. We will trace every risk point along the path from **producer database → publish → exchange/binding → queue/storage → delivery → consumer ACK → consumer database**, and then design safeguards using RabbitMQ Java Client or Spring AMQP. The concepts of publisher confirms, consumer acknowledgements, retry, dead-lettering, quorum queues, load limits, security, and clustering are all placed in their proper positions.

## 1. Learning Objectives

After this lesson, you can:

1. Read a RabbitMQ diagram and pinpoint **who holds responsibility** for a message at each point in time.
2. Distinguish **at-most-once**, **at-least-once**, and **business-level exactly-once effect** without making false promises about RabbitMQ.
3. Identify data-loss points when **DB commits without publishing**, publishing without confirms, routing key mismatches, non-durable queues, TTL/limit-based message deletion, premature auto-ack, or consumer ACK before commit.
4. Explain why **durable queue + persistent message** is not enough, why **publisher confirm is not consumer ACK**, and why **a quorum queue cannot rescue a message that has already been ACKed or deleted by policy**.
5. Design a **transactional outbox**, publisher confirms/mandatory returns, **manual/container-managed consumer acknowledgements**, retry/DLQ, and an **idempotent consumer**.
6. Build a failure-windows matrix, observe metrics, and run crash/reconnect tests in a safe environment.

## 2. Map of the Entire Journey

```mermaid
flowchart LR
    API["1. HTTP / order creation logic"] --> DB1[("2. Producer DB")]
    DB1 --> OUTBOX[("3. Outbox")]
    OUTBOX --> PUB["4. Publisher"]
    PUB -->|"basic.publish"| EX["5. Exchange"]
    EX -->|"Binding + routing key"| Q[("6. Queue / storage")]
    Q -->|"basic.deliver"| CON["7. Consumer"]
    CON --> DB2[("8. Consumer DB / API")]
    CON -.->|"basic.ack / nack"| Q
    EX -.->|"basic.return when mandatory"| PUB
    Q -.->|"Publisher confirm from broker"| PUB
```

In the diagram, the numbers represent **control points**, not necessarily components that must be deployed independently. A publisher may publish directly inside a service without using an outbox; omitting the outbox is precisely what creates a critical gap when the DB commit and the publish are not inside the same transaction.

| Stage | Who holds responsibility? | Signals to observe | A prominent risk |
| --- | --- | --- | --- |
| Before emitting event | Producer / business DB | Transaction commit, outbox record | DB committed, but event was never emitted |
| Sending over connection | Publisher / client and network | Confirm pending, connection/channel state | Client writes to socket, but broker may not have received it |
| Routing through exchange | RabbitMQ topology | Binding, return/unroutable metrics | Exchange exists, but no queue receives it |
| Storing in queue | Broker / queue type / storage | Confirm, durable, quorum, alarms | Node fails before durable storage; queue deleted / TTL expired |
| Delivering to consumer | Broker and consumer connection | Ready/unacked, delivery rate | Auto-ack makes broker drop responsibility before app processes |
| Business execution | Consumer + external DB/API | Business commit, processed-event ID | ACK before commit, or commit finishes but ACK is lost |
| Retry / dead-letter | Queue, policies, application | Retry count, DLQ, return, backlog | DLX has no destination / unsafe transfer, poison message dropped |

**There is no single ACK that proves the entire journey succeeded.** At a minimum, both **publish confirmation** and **business processing confirmation** must be observed at the two ends.

## 3. Three Delivery Models: More Practical Than Slogans

| Model | Practical meaning | What is traded off? | Example |
| --- | --- | --- | --- |
| **At-most-once** | Each delivery is not actively recovered if unfinished; messages may be lost | Lower complexity, accepts missed items | Consumer `autoAck=true` then process crashes |
| **At-least-once** | Retains intent to send and is ready to resend/redeliver without clear confirmation | Duplicates may occur | Outbox + publisher confirms + manual ACK + retry |
| **Exactly-once *business effect*** | For the same event, business side effects are not repeated within a defined contract scope | Requires unique keys, transactions, idempotency/fencing/reconciliation | Writing an invoice together with `processed_events(eventId)` in the same DB transaction |

RabbitMQ AMQP 0-9-1 provides publisher confirms and consumer acknowledgements for data safety, but **does not provide an automatic distributed exactly-once transaction** spanning the producer database, broker, consumer, and all external APIs. A system typically implements **at-least-once delivery + idempotent processing** to achieve an *exactly-once effect* for the controllable business scope.

### Do Not Equate Guarantees Across Stages

- **Publisher confirm ACK:** the broker confirms handling of the publish attempt according to routing/queue characteristics; it does not prove the consumer has committed.
- **Consumer ACK:** the broker is permitted to end its delivery responsibility for that delivery in that queue; it does not prove the consumer committed **if the code ACKs at the wrong time**.
- **Persistent message:** a storage attribute tied to the queue type; it does not prevent expiration, overflow, purging, or premature ACK.
- **Quorum queue:** improves fault tolerance against data loss via replication/consensus; it does not mean messages are copied to every node or can never be dead-lettered/dropped.
- **Idempotent consumer:** prevents duplicate side effects by business key; it cannot recreate an event the producer never emitted.

## 4. Data Loss Point #1: DB Committed, No Event Emitted

Suppose an order creation API executes:

```java
orderRepository.save(order); // DB committed in a separate transaction.
rabbitTemplate.convertAndSend(
        "orders.events", "orders.created", event);
```

If the process dies **after the DB transaction commits but before publishing**, the order exists in the DB, while Billing, Audit, and other subscribers may **never receive the event**. Publisher confirms cannot rescue it because **no publish attempt ever occurred** to confirm.

Another bug occurs when code publishes first and the DB transaction then rolls back. Consumers may already have seen `orders.created` even though the order ultimately does not exist. Thus, **the call order of two methods does not create atomicity**.

### Transactional Outbox: Persisting Publish Intent Alongside Business Data

Instead of trying to combine a DB transaction with a RabbitMQ connection into a distributed transaction, the application writes **the order and the outbox event in the same DB transaction**:

```mermaid
sequenceDiagram
    participant API as Order API
    participant DB as Producer Database
    participant W as Outbox Worker
    participant R as RabbitMQ
    API->>DB: BEGIN
    API->>DB: INSERT order + INSERT outbox(eventId)
    API->>DB: COMMIT
    Note over DB: READY event persists durably alongside order
    W->>DB: Claim outbox event
    W->>R: basic.publish(eventId)
    R-->>W: confirm ACK or NACK/return
    W->>DB: Record attempt status
```

If the API crashes before commit, both the order and the outbox record roll back together. If the API crashes after commit, the outbox record remains so another worker can continue sending it. This solves **losing the publish intent** when a process dies at the DB → RabbitMQ boundary.

**However, an outbox still has a duplicate window:** the broker may have received the publish and sent a confirm ACK, and then the worker dies before marking the outbox record `CONFIRMED`. On the next run, the worker will republish it. Therefore, an outbox **needs** an idempotent consumer, rather than replacing it.

Example schema:

```sql
CREATE TABLE outbox_events (
    event_id           VARCHAR(100) PRIMARY KEY,
    event_type         VARCHAR(120) NOT NULL,
    exchange_name      VARCHAR(200) NOT NULL,
    routing_key        VARCHAR(200) NOT NULL,
    payload_json       TEXT NOT NULL,
    status             VARCHAR(30) NOT NULL,
    attempt_count      INTEGER NOT NULL DEFAULT 0,
    next_attempt_at    TIMESTAMP,
    created_at         TIMESTAMP NOT NULL,
    updated_at         TIMESTAMP NOT NULL
);
```

Production tables require transactions, locking/leases, indexes on `status/next_attempt_at`, retention, and access control. Do not use the outbox to store tokens or unnecessary sensitive data.

## 5. Point #2: Publisher Assumes "Sent" Because the API Returned

`basic.publish` sends data onto the AMQP channel. A `channel.basicPublish(...)` call returning normally may only indicate that the client accepted/wrote the data into the send path; it **does not prove the broker processed and stored the message**. The connection may drop mid-way; a node may fail; confirms may not have arrived yet.

### Two Scenarios That Look Identical from the Publisher's Perspective

```text
Scenario A
  Publisher -> network drops -> broker never received message
  Publisher sees no confirm

Scenario B
  Publisher -> broker receives and stores message -> broker sends confirm
  Network drops before confirm reaches publisher
  Publisher still sees no confirm
```

In both cases, the producer observes **UNKNOWN** and cannot conclusively determine whether it was "sent" or "not sent."

### Publisher Confirms + Recording Per-Attempt Status

Enable confirm mode via `channel.confirmSelect()` in RabbitMQ Java Client, or correlated publisher confirms in Spring AMQP. Each event should have:

- **A stable `eventId`** across send attempts.
- **A distinct `attemptId`** for each publish attempt.
- **An attempt status** such as `IN_FLIGHT`, `CONFIRMED`, `NACKED`, `RETURNED`, `UNKNOWN`.
- **Retry with backoff/jitter and rate limiting**, rather than unbounded simultaneous retries.
- **An idempotent consumer**, because retrying after UNKNOWN may emit the same event twice.

| Signal | Valid conclusion | Invalid conclusion |
| --- | --- | --- |
| Publisher confirm ACK | Broker confirmed the publish per RabbitMQ semantics | All target queues have already committed business work |
| Publisher confirm NACK | Broker reported a negative outcome for the publish attempt | Consumer rejected the message |
| `basic.return` when `mandatory=true` | Publish did not reach a target queue under mandatory rules | Broker never received the publish |
| Confirm timeout or connection lost | Outcome is unknown; message may already be stored | Message definitely did not enter any queue |
| `basicPublish` returns without error | Local call completed | Message is definitely stored durably |

Notably, an **unroutable** message can receive **`basic.return` and still receive a publisher confirm ACK**. Therefore, to satisfy the requirement "reached at least one queue," both **mandatory returns and confirms** must be tracked.

## 6. Point #3: Exchange Exists, Message Never Reaches a Queue

Publishers send to an **exchange**, not directly to a queue by default. RabbitMQ uses the exchange type and bindings to decide which queues receive the message.

Example topic exchange `orders.events`:

```text
Binding 1:
  orders.events --[orders.created]--> billing.orders

Binding 2:
  orders.events --[orders.*]--> audit.orders

Publisher sends:
  exchange   = orders.events
  routingKey = payments.completed

Result if only the two bindings above exist:
  No queue matches the routing key.
```

With `mandatory=false`, the broker may drop an unroutable message (if there is no useful alternate exchange) without the publisher receiving a return. **Publisher confirm may still ACK** because the broker handled the publish according to routing rules.

With `mandatory=true`, if no queue ultimately receives the message, the broker sends `basic.return`, typically with code `312 NO_ROUTE`. The publisher must register a return listener/returns callback; merely setting the mandatory flag while ignoring the response **is not enough**.

| Cause | Symptom | Prevention |
| --- | --- | --- |
| Wrong routing key for direct/topic | Expected queue does not grow; return may occur | Routing contract, binding checks, mandatory returns |
| Publisher uses wrong vhost | Same-named exchange/queue exists in a different namespace | Consistent vhost configuration, permission checks |
| Binding deleted or not yet deployed | Publish unrouted or partially routed | Provision topology before opening traffic; monitor drift |
| Exchange does not exist | Usually channel-level `404 NOT_FOUND` | Verify exchange before publish; do not retry on a closed channel |
| Alternate exchange routes elsewhere | No return, but target business consumer does not receive it | Clearly define AE and final topology |
| Fanout/topic gains a new queue | Data arrives at more queues than expected | Check bind permissions, contracts, PII, and storage costs |

**Mandatory only detects that no destination queue matched routing**, not that the message entered the **intended business queue**. If an exchange has a misconfigured binding to another queue, the publish may still be routable. End-to-end topology testing is required.

## 7. Point #4: Queue or Message Is Not Durable

A message already routed to a queue can still be lost on node restart, storage failure, or queue deletion, depending on the queue type and storage configuration.

### Three Concepts That Must Work Together

| Component | Configuration / concept | What is protected | What is not automatically protected |
| --- | --- | --- | --- |
| **Durable queue** | `queueDeclare(name, true, ...)` | Queue definition survives restart per queue semantics | That every message inside it is durable |
| **Persistent message** | `deliveryMode=2` | Requests storing the message according to the queue's mechanism | Does not eliminate the window before confirm or premature ACK |
| **Publisher confirms** | `confirmSelect`, callbacks/future | Broker signals when it accepts the publish per queue type and storage path | Consumer business transaction |
| **Quorum queue** | `x-queue-type=quorum` | Replication/consensus, tolerating certain node failures | Majority unavailable, or message discarded/ACKed/expired |

For a **classic queue**, to protect critical messages across broker restarts, durable queues, persistent messages, and publisher confirms must be considered together. RabbitMQ may accept a persistent message that has **not yet been durably confirmed** when a node fails; unconfirmed publishes must be tracked and safely resent by the producer.

A **quorum queue** is based on Raft, writes/replicates data according to its queue-type rules, and requires a majority of members to make progress on quorum-dependent operations. Having a three-node cluster does not mean every classic queue is replicated in three places, nor does every queue automatically become a quorum queue.

### What Does a Missing Queue Mean?

- A **non-durable** queue can disappear on broker restart according to its queue lifecycle.
- An **exclusive/auto-delete** queue can be deleted when the corresponding connection/consumer disappears according to that queue type's conditions.
- A **manually deleted** queue, `purge`, TTL/expiry, or overflow policy can remove data from a queue even without any broker failure.
- A quorum queue without a majority of members can become **unavailable**; distinguish **temporarily inaccessible** from **actual data loss**.

Do not conclude "RabbitMQ lost messages" solely because `messages_ready=0`. Messages may be `unacknowledged`, already ACKed, expired, dead-lettered, processed very quickly by consumers, or routed to another queue.

## 8. Point #5: TTL, Overflow, Queue Deletion, and Intentional Discard Behaviors

Even when the network and disks are healthy, RabbitMQ can still delete or move messages **exactly according to configured policies**.

| Policy / event | Consequence | What to check |
| --- | --- | --- |
| **Message TTL** or per-message `expiration` | Message may expire while still in the queue | TTL value, wait duration, whether DLX exists |
| **Queue length/byte limit** | May drop-head or reject-publish depending on overflow strategy | `max-length`, `max-length-bytes`, `overflow` |
| **Quorum delivery limit** | Repeatedly failed deliveries may be dead-lettered/dropped | `delivery-limit`, redelivery info, and DLX policy |
| **Queue TTL / queue expiry** | Unused queue may be deleted per expiry conditions | `expires`, lifecycle, consumers |
| **Auto-delete/exclusive queue** | Queue deleted based on connection/consumer lifecycle | Do not use temporary queues for work that must survive offline services |
| **Queue purge/delete** | Messages deleted by administrative action | Audit permissions, change management, backup/replay |
| **Consumer reject without requeue** | Message is dead-lettered if DLX is configured properly, or discarded | `basic.nack(..., requeue=false)`, DLX, and bindings |

**Important:** with `reject-publish` or a full queue, the publisher side may see a confirm NACK or other feedback mechanism depending on queue type/scenario; check version-specific semantics and **never replace concrete error signals with an assumption that "the broker will hold messages on the app's behalf."**

### TTL Is Not a Safe Delay Queue by Default

Some systems combine TTL and DLX to create retry delays. This approach must account for expiry ordering, DLQ routability, queue length limits, and unavailable broker/target-queue scenarios. If a message expires without a valid dead-letter path, it can be lost. TTL **does not guarantee** "after exactly N seconds the message will be processed successfully."

### Quorum Delivery Limit Can Cause Message Removal

In RabbitMQ 4.x releases, quorum queues may enforce default or configurable delivery attempt limits. If a consumer repeatedly NACKs/requeues or crashes, a message can hit the threshold and move to a DLX or be dropped. **At-least-once delivery does not mean infinite retries at all costs.** Clear policies are needed for poison messages, DLQs, alerting, and replay.

## 9. Point #6: Forwarding Messages to a Dead-Letter Exchange Is Not Always Safe

Dead-lettering typically occurs when a consumer rejects without requeue, a message hits TTL, reaches a delivery limit, or overflows according to queue semantics. RabbitMQ may **republish** the message from the source queue to a **dead-letter exchange (DLX)**. This is **a new publish step** and can encounter routing failures, storage errors, or an unavailable target queue.

```mermaid
flowchart LR
    MAIN[("orders.jobs / source queue")] -->|"reject/expire/limit"| DLX["orders.dlx"]
    DLX -->|"binding"| DLQ[("orders.dead / target queue")]
    DLX -.->|"No exchange/binding/target, lost quorum"| ERR["Risk of failed transfer"]
    DLQ --> OPS["Investigation / controlled replay"]
```

**Dead-lettered does not mean stored in the DLQ.** You must verify that the DLX exists, the binding is correct, the target queue can accept messages, and permissions/configurations are appropriate.

### Default: DLX Transfer Can Be At-Most-Once

Per RabbitMQ documentation, traditional dead-lettering **republishes without internal publisher confirms**, so the source queue may remove the message before guaranteeing the target queue stored it durably. When the target queue lacks quorum, fails, or is unroutable, messages can be lost in transit.

**Quorum queues** can be configured with an **at-least-once** dead-letter strategy when supported by the version and conditions, retaining the message in the source quorum queue until the internal dead-letter consumer receives confirms from the target. This reduces certain transit loss risks, but **can create duplicates in the DLQ on retry** and increases CPU/memory/storage usage.

| DLX strategy | Primary behavior | Trade-offs |
| --- | --- | --- |
| **At-most-once dead-lettering** | Forwards without waiting for durable confirmation from all targets via internal confirms | Simpler, has a message-loss window during transfer |
| **At-least-once dead-lettering on quorum queues** | Retains source message until safely transferred per target confirms | May duplicate at target, higher resource usage, requires specific config |

With quorum at-least-once DLX, verify **`dead-letter-strategy=at-least-once`**, **`overflow=reject-publish`**, a valid DLX, and the corresponding RabbitMQ version constraints. Switching to `drop-head` or reverting the strategy to at-most-once may cause pending dead-lettered data to be dropped under conditions documented by RabbitMQ. Do not alter production policies without assessing the backlog first.

This is why a DLQ **must not be treated as permanent storage by default**. It needs protection policies, retention, monitoring, access control, and a replay procedure that avoids repeating side effects.

## 10. Point #7: AMQP Auto-Ack Drops Broker Responsibility Too Early

With RabbitMQ Java Client:

```java
channel.basicConsume("billing.orders", true, callback, cancelCallback);
```

`autoAck=true` is **AMQP-level automatic acknowledgements / no-ack mode**. The broker considers delivery complete upon sending, **without waiting for the callback or DB commit**. If the callback is creating an invoice when the process is killed, the broker already considers the message delivered and **has no unacked delivery left** to redeliver automatically.

```mermaid
sequenceDiagram
    participant Q as RabbitMQ queue
    participant C as Billing consumer
    participant DB as Billing database
    Q->>C: basic.deliver(M1, autoAck=true)
    Note over Q: No longer waiting for explicit ACK
    C->>C: Start processing M1
    Note over C: Process crash
    C--xDB: Not yet COMMITTED
    Note over Q,DB: M1 is not automatically redelivered
```

**Quorum queue + persistent message + publisher confirm cannot save M1 in this case**: the broker fulfilled its delivery obligation under auto-ack mode.

### Spring AMQP: `AUTO` Is Not AMQP Auto-Ack

| Mode | When the broker is ACKed | Risk |
| --- | --- | --- |
| Java Client `autoAck=true` | No separate ACK needed; broker treats delivery as complete when sent | Lost work if app crashes before commit |
| Spring `acknowledge-mode: none` / `ackMode="NONE"` | Corresponds to AMQP no-ack | Same risk as `autoAck=true` |
| Spring `acknowledge-mode: auto` / `ackMode="AUTO"` | Container normally sends ACK after listener succeeds | Better if listener only returns **after business commit** |
| Spring `acknowledge-mode: manual` / `ackMode="MANUAL"` | Code explicitly calls `basicAck/basicNack` | Must manage timing and channel/tag properly |
| Java Client `autoAck=false` | App explicitly sends ACK/NACK | May redeliver when unacked; still needs idempotency |

**Warning:** if a Spring `AUTO` listener only calls `executor.submit(...)` and returns, the container may ACK even though the task running in the thread pool **has not committed**. That reintroduces the exact same lost-work hole as premature ACK. For async processing, use framework-supported and properly managed futures/completion, or persist the job durably before ACKing.

## 11. Point #8: ACKing Before Business Commit

Even with manual acknowledgement, code can still be wrong:

```java
// UNSAFE:
channel.basicAck(tag, false);
billingService.createInvoice(message); // Can fail after ACK.
```

If the database fails after `basicAck`, RabbitMQ has already received confirmation and the message may vanish from the queue. Thus **manual mode does not automatically guarantee data safety**; what matters most is **when the ACK is sent**.

A safer structure:

```text
receive message (autoAck=false)
  -> validate schema, eventId, authorization
  -> inside transaction:
       if event already processed: do not repeat side effect
       otherwise: commit side effect + processed event marker
  -> after transaction COMMIT: basic.ack on the exact same channel
  -> on transient error: controlled retry
  -> on permanent error: reject without requeue + configured DLQ
```

**Never send ACK before the transaction commits**, yet do not blindly catch all exceptions, log them, and ACK either. If the app swallows an exception and returns normally under Spring `AUTO`, the container will consider the message successfully processed.

### When DB Commits but ACK Is Lost: Risk Shifts from "Loss" to "Duplicate"

```mermaid
sequenceDiagram
    participant Q as RabbitMQ
    participant A as Consumer A
    participant DB as Billing DB
    participant B as Consumer B
    Q->>A: deliver M(eventId=evt-1)
    A->>DB: Commit invoice + processed(evt-1)
    DB-->>A: COMMIT OK
    Note over A,Q: Channel lost before ACK is recorded by broker
    Q--xA: Connection/channel close
    Q->>B: Redeliver M
    B->>DB: Check processed(evt-1)
    DB-->>B: Already processed, skip side effect
    B-->>Q: basic.ack
```

This is a **legitimate duplicate delivery**. A message may arrive multiple times under at-least-once, but business state changes **only once** thanks to unique keys and transactions.

## 12. Point #9: Faulty Retry Turns Data into Loops or Duplicates

To handle transient errors, a consumer may use `basicNack(tag, false, true)` to request requeue. If downstream remains down, the message can return immediately and fail again, creating a **hot retry loop**, spiking CPU/network usage, and blocking valid messages.

In another pattern, the consumer receives M1, publishes M1 to a retry exchange, and then ACKs M1 on the source queue. If the source queue is ACKed **before the republish is confirmed by the broker**, a failed retry publish loses M1. If the republish succeeds but the source ACK fails, M1 can appear **in both places**.

### Two Windows When Republishing Before ACK

| Order | Failure scenario | Consequence |
| --- | --- | --- |
| **ACK source → publish retry** | Process crashes after ACK but before publish | **Lost work** without an outbox |
| **Publish retry → ACK source** | Retry publish succeeds, source ACK is lost | **Duplicate**, requires idempotency |
| **Publish retry + publisher confirm → ACK source** | Better protection against loss in transit, but source ACK can still be lost | Possible duplicate, requires idempotency |
| **Transactional outbox for retry request** | Durably saves republish intent before ACK | Stronger recovery, still must prevent duplicates |

Choose a retry strategy matched to message criticality, queue type, dead-letter safety, attempt limits, and SLAs. Do not assume "enabling DLX" guarantees exactly-once retries.

### Poison Messages and Redelivery Limits

For messages with invalid schemas, endless retries do not help. Use a DLQ/quarantine with appropriate permissions, record non-sensitive reason metadata, alert, and provide a replay tool verified for idempotency. On quorum queues, `delivery-limit` prevents infinite redelivery loops but is also **a point where messages can be discarded** if no working target DLX exists.

## 13. Point #10: Consumer Finishes Processing, Yet Business Result Is Not Truly Durable

A consumer might:

- Write data to an in-memory cache and ACK, only for the cache to vanish on node crash.
- Send an HTTP request to a payment service, get a timeout, and ACK by mistaking timeout for "processed."
- Write a temporary file to container filesystem and ACK, only for the file to disappear when the pod is replaced.
- Launch an asynchronous task and ACK before the future completes.
- Commit to a database without ensuring the transaction contains both the changes and the processed marker.

These cases are not necessarily RabbitMQ losing messages unexpectedly; the broker received an ACK **according to the contract the application actively sent**. The flaw lies in a weak **definition of "done."**

Before ACKing, identify the **durable completion point**:

| Task type | Valid point to ACK may be | What else is needed |
| --- | --- | --- |
| Create DB record | DB transaction committed successfully | Unique event ID / idempotency |
| Call API with idempotency key | API confirms request status per contract | Outcome reconciliation on timeout |
| Store object/file | Object stored durably, checksum/metadata verified | Permissions, retention, and readability |
| Multi-hour job | Job/payload written to a **durable job store** | Lease, checkpoint, fencing, and worker recovery |
| Update external system without shared transaction | Durable state/reconciliation exists for safe retry | Saga, compensation, or reconciliation |

Do not use "logged SUCCESS" as proof. Observe final state in the **system of record**.

## 14. Java Client Example: Publish with Confirm and Mandatory Return

The example below is only one part of a safe system: the publisher must save the event in an outbox before calling the method, the broker/vhost must already have the correct topology, and code must reconcile confirm/return before updating attempt state. Each attempt carries a stable event ID.

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicBoolean;

public class SafePublishAttempt {
    public enum Result { CONFIRMED, ROUTING_FAILED, UNKNOWN }

    public static Result publishOne(
            Channel channel, String eventId, String json) throws Exception {

        AtomicBoolean returned = new AtomicBoolean(false);

        // Use a dedicated channel for a single publish/confirm wait
        // for illustration only; do not register new listeners on a shared channel.
        channel.addReturnListener((code, reason, exchange, key, props, body) -> {
            returned.set(true);
        });
        channel.confirmSelect();

        AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
                .messageId(eventId)
                .contentType("application/json")
                .contentEncoding("UTF-8")
                .deliveryMode(2)
                .build();

        byte[] bytes = json.getBytes(StandardCharsets.UTF_8);
        try {
            channel.basicPublish(
                    "orders.events", "orders.created", true, props, bytes);
            channel.waitForConfirmsOrDie(5_000L);

            return returned.get()
                    ? Result.ROUTING_FAILED
                    : Result.CONFIRMED;
        } catch (TimeoutException | java.io.IOException failure) {
            // Timeout/I/O does not prove whether the broker received it or not.
            return Result.UNKNOWN;
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            return Result.UNKNOWN;
        }
    }
}
```

The example uses a dedicated channel per attempt so a global return listener does not mix results across events. Production must track NACKs separately (or classify exceptions accurately), handle connection shutdown, avoid creating a channel per event under high throughput, and use **asynchronous confirms** when needed. If `waitForConfirmsOrDie` receives a NACK, it may report an error different from a timeout; depending on the Java Client version, inspect the exact cause before classifying the attempt as `NACKED` vs `UNKNOWN`. The snippet above is not a complete outbox implementation.

### Unroutable Cases Must Also Be Handled

A publisher confirm ACK **can be sent for an unroutable message**. `mandatory=true` together with a return listener is what detects `NO_ROUTE`. If the exchange has an alternate exchange, the message may go to another queue without returning; therefore, the application must also verify the **topology contract** to know whether the intended subscriber receives it.

## 15. Java Client Example: Consumer Manual ACK After Commit

A consumer processes one message in `autoAck=false` mode, sending ACK only after `BillingService` confirms the transaction succeeded:

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.DeliverCallback;

public final class BillingConsumerLogic {
    public static DeliverCallback handler(
            Channel channel, BillingService billing) {

        return (consumerTag, delivery) -> {
            long tag = delivery.getEnvelope().getDeliveryTag();

            try {
                // Synchronous method must enforce eventId, schema validation,
                // DB transaction + processed_events, and commit before returning.
                billing.processIdempotently(delivery.getBody());
                channel.basicAck(tag, false);
            } catch (InvalidEventException invalid) {
                // Requires configured DLX/quarantine to avoid dropping.
                channel.basicNack(tag, false, false);
            } catch (TransientProcessingException retryable) {
                // Delayed retry/DLX on transient error; avoid hot loops.
                channel.basicNack(tag, false, false);
            }
        };
    }
}
```

`BillingService`, `InvalidEventException`, and `TransientProcessingException` are application-defined components. The callback can be registered as follows:

```java
channel.basicQos(10); // Limit unACKed deliveries per consumer.
channel.basicConsume(
        "billing.orders",
        false, // manual acknowledgements
        BillingConsumerLogic.handler(channel, billingService),
        consumerTag -> {});
```

**Items to complete before production use:**

1. Handle unexpected exceptions without accidentally ACKing/NACKing twice.
2. Distinguish a DB timeout that may have committed from a definite DB rollback; use the event ID to reconcile.
3. Never ACK from a different channel or re-ACK an old tag after reconnect.
4. When `basicAck` throws an I/O error, the ACK outcome may be unknown; the message may redeliver.
5. Never NACK with `requeue=false` unless a safe DLX/retention exists for retryable messages.
6. Bound prefetch and concurrency to downstream capacity.

## 16. Spring AMQP: Producer Confirm/Return and Listener ACK

### 16.1. Publisher Configuration

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 10
```

This is an example of common Spring Boot properties; verify against your Spring AMQP version, container factory, and environment TLS/vhost/permissions settings. **Spring's** `acknowledge-mode: auto` normally causes the container to ACK **after the listener completes successfully**; it does **not** mean AMQP-level `autoAck=true`. By contrast, Spring `NONE` corresponds to no-ack mode.

### 16.2. Producer Using `CorrelationData`

```java
import java.nio.charset.StandardCharsets;
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageBuilder;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

public final class SpringOrderPublisher {
    private final RabbitTemplate template;

    public SpringOrderPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public boolean attempt(String eventId, long attemptNo, String validJson)
            throws Exception {
        Message msg = MessageBuilder
                .withBody(validJson.getBytes(StandardCharsets.UTF_8))
                .setContentType("application/json")
                .setContentEncoding("UTF-8")
                .setDeliveryMode(MessageDeliveryMode.PERSISTENT)
                .setMessageId(eventId)
                .build();

        CorrelationData correlation =
                new CorrelationData(eventId + ":" + attemptNo);
        template.send("orders.events", "orders.created", msg, correlation);

        CorrelationData.Confirm confirm =
                correlation.getFuture().get(5, TimeUnit.SECONDS);
        return confirm.isAck() && correlation.getReturned() == null;
    }
}
```

`attempt(...)` only illustrates returning `true` when a confirm ACK is observed with no return, assuming **correlated returns + mandatory are properly configured**. Returning `false` is not enough to distinguish `NACKED` from `RETURNED`; exceptions/timeouts must also not be assumed to mean "unsent." Production needs an explicit result model, attempt/outbox persistence, and callbacks to handle disconnects, late confirms, and routing failures. `messageId` must remain stable across retries; correlation attempt IDs can differ.

### 16.3. Spring Listener Confirming After Commit

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public final class BillingListener {
    private final BillingService billing;

    public BillingListener(BillingService billing) {
        this.billing = billing;
    }

    @RabbitListener(queues = "billing.orders", ackMode = "AUTO")
    public void onMessage(byte[] bytes) {
        // Validate schema, eventId; synchronous transaction.
        billing.processIdempotently(bytes);
        // Only when the method returns normally does the container ACK per configuration.
    }
}
```

If the listener throws an exception, the container decides reject/requeue based on the error handler, retry configuration, and version. Do not swallow exceptions and return normally; and do not use `@Async` fire-and-forget causing the listener to return before the transaction finishes. With Spring `MANUAL`, code must ACK/NACK on the proper channel and delivery tag.

## 17. Idempotent Consumer: Accepting Redelivery Without Repeating Execution

Publishers can retry due to UNKNOWN; consumers can receive redeliveries due to lost ACKs. A **stable event ID** is required so the same event is recognized.

```sql
CREATE TABLE processed_events (
    subscriber_name VARCHAR(100) NOT NULL,
    event_id        VARCHAR(100) NOT NULL,
    processed_at    TIMESTAMP NOT NULL,
    PRIMARY KEY (subscriber_name, event_id)
);
```

A business transaction:

```text
BEGIN
    INSERT processed_events(subscriber="billing", eventId="evt-123")
    if key already exists:
        conclude this subscriber already processed the event, do not repeat side effect
    if insert succeeds:
        create or update invoice per contract
COMMIT
basic.ack on consumer channel
```

The transaction must protect **both the processed marker and the business change**. If the processed marker is inserted and the business update fails while the marker still commits, the event will be skipped next time and work is **lost from a business perspective**. If the side effect involves calling an external API outside the DB, an appropriate **idempotency key, saga, or reconciliation** is required.

When multiple subscriber queues exist, the key should include both `subscriber_name` and `event_id`. Billing finishing processing does not mean Audit has processed it; sharing an improperly scoped global processed flag could cause Audit to skip an event it never handled.

## 18. An End-to-End Failure Windows Matrix

Suppose the producer creates an order and Billing creates an invoice. The table below is the fastest way to reason about **loss, duplication, or unknown state**:

| Failure point | Without protective design | Better design | State that must be accepted |
| --- | --- | --- | --- |
| API crashes after DB commit, before publish | Event is never emitted | Producer transactional outbox | Outbox `READY` for worker to continue |
| Client crashes while writing to socket | Unknown whether broker received it | Publisher confirms + outbox | `UNKNOWN`, safe retry |
| Broker receives publish, confirm fails to reach client | Publisher may retry redundantly | Stable event ID + idempotent consumer | Duplicate delivery may occur |
| Routing key mismatch | Message discarded if no destination exists | Mandatory return + topology contract | `ROUTING_FAILED` |
| Node dies before durable write | Unconfirmed messages may be lost | Durable/persistent/quorum + confirms as needed | Producer resends unconfirmed publishes |
| Queue deleted / expired / overflowed | Messages disappear per policy | Retention, DLX, reject strategy, monitoring | May be intentional discard |
| Consumer auto-acks then crashes before DB | Work is lost | Manual/container-managed ACK after commit | Redelivery if unacked |
| Consumer commits DB, ACK is lost | Redelivery may create duplicate invoice | Unique processed event + transaction | At-least-once, duplicate-safe |
| Consumer fails, NACK requeues continuously | Retry storm, blocks backlog | Backoff, DLX, delivery limit, alerts | Bounded retry |
| Dead-letter target unavailable | Message may be lost during transfer | Quorum at-least-once DLX when appropriate | Retained at source, target may duplicate |
| Multi-hour consumer job times out | Channel/consumer revoked, redelivered | Checkpoints / job store / lease / fencing | Workflow-level recovery |
| Pod loses connection, quorum queue loses majority | Queue temporarily unavailable | HA and quorum health monitoring | Distinguish unavailable from lost |

Key takeaway: **no single-line configuration protects every row in the table**. Design along the full chain of responsibility from producer to consumer, backed by failure testing.

## 19. Observing Data Loss Requires Evidence, Not Just Queue Depth

Recommended metrics:

| Signal | Question answered |
| --- | --- |
| Count of outbox events in `READY`/`UNKNOWN`/`RETRY_WAIT` and oldest event age | Is there committed business data awaiting confirmation? |
| Publish attempt count, publisher confirm ACK/NACK, timeouts | Is the broker confirming the send path? |
| Mandatory returns / unroutable count | Is routing delivering messages to at least one queue? |
| Exchange/queue binding drift | Does current topology still match the contract? |
| Queue `messages_ready` | Is there an undelivered backlog? |
| Queue `messages_unacknowledged` | Are there delivered but unACKed messages? |
| Deliver/ack/redelivery/reject rates | Is the consumer processing steadily or retrying/timing out? |
| Dead-letter count and DLQ backlog | Are failed messages retained for investigation? |
| Queue/consumer count, consumer connection state | Are consumers alive and sufficiently scaled? |
| Disk/memory alarms, blocked connections | Is the broker rejecting/blocking publishers due to overload? |
| Quorum leader/majority availability | Is the queue lacking quorum or recently failed over? |
| DB processed-events count, business error rate | Is business work actually succeeding? |

**Queue `ready=0`, `unacked=0` does not prove all transactions succeeded.** Messages might have been auto-acked, expired, dropped by policy, routed to a different queue, deleted/purged, or genuinely processed by the consumer. Broker metrics must be reconciled against the **business system of record**.

### Basic RabbitMQ Commands

```bash
# Exchanges and bindings in the target vhost.
rabbitmqctl list_exchanges -p / name type durable
rabbitmqctl list_bindings -p / source_name destination_name destination_kind routing_key

# Check queues, durability, arguments, backlog, and consumers.
rabbitmqctl list_queues -p / name type durable arguments messages_ready messages_unacknowledged consumers

# Connection and node/cluster status.
rabbitmqctl list_connections name state channels
rabbitmq-diagnostics status
rabbitmqctl cluster_status
```

Depending on the RabbitMQ release, available column names and queue/metric types may vary. RabbitMQ Management/Prometheus, if enabled, helps observe publish, return, confirm, queue depth, and resource alarms. Never inspect production payloads or dump headers containing sensitive data solely to check reliability.

## 20. Runbook: "Lost Message" Must Be Investigated End to End

When Billing reports no invoice was created for order `O-1001`, proceed in order:

1. **Verify producer DB:** did the order commit? Is there a corresponding outbox event `eventId`? If not, the fault may lie at the business → event-emission boundary.
2. **Verify publisher:** which attempts were sent? Was there confirm ACK, NACK, return, or UNKNOWN? Were callbacks registered before publishing? Was the event ID stable across retries?
3. **Verify topology:** did the publisher use the right vhost, exchange, routing key, bindings, alternate exchange, and permissions? Does the target queue match the contract?
4. **Verify queue:** does the queue still exist, with proper durability/type, or any TTL/max-length/delivery-limit/purge/auto-delete? Was there a loss of majority/quorum or a disk alarm?
5. **Verify delivery:** are consumers registered, and what is the actual `autoAck`/ack mode? Are there `unacknowledged` messages, redeliveries, or consumer timeouts?
6. **Verify business commit:** was the invoice created, and was the processed-event marker in the same transaction? Was there an API/DB error or an unfinished async task where the listener still ACKed?
7. **Verify retry/DLX:** did the message enter a retry queue/DLQ, get dead-lettered with bad routing, or expire past retention?
8. **Reconcile state:** classify based on evidence as `NOT_CREATED`, `UNKNOWN`, `UNROUTABLE`, `IN_QUEUE`, `IN_FLIGHT`, `PROCESSED`, or `DEAD_LETTERED`.
9. **Controlled recovery:** replay only using the original `eventId` after ensuring idempotency is active; avoid creating a second invoice.
10. **Prevent recurrence:** fix the faulty boundary, add metrics/crash tests, update runbooks, and tighten change controls on topology/policies.

### Avoid "Quick Fixes" That Cause More Harm

- Do not `purge` or delete a queue holding production messages just to reset a backlog.
- Do not switch queues to auto-ack just to drive `unacked` down to 0.
- Do not raise TTL/retention or disable delivery limits indefinitely without evaluating storage/cost.
- Do not retry every `UNKNOWN` event with a brand-new event ID.
- Do not use a DLQ lacking retention, permissions, and a replay procedure and call it durable storage.
- Do not treat a publisher confirm ACK as proof that Billing finished processing.

## 21. Controlled Hands-On Labs

### Lab A — DB Committed, Not Yet Published

Create a demo service writing an order and an outbox record in the same DB transaction. Stop the process immediately after commit. Start the outbox worker and verify the event is still published. Compare against a flow that only does `save(order)` followed by `convertAndSend(...)` without an outbox.

### Lab B — Unroutable Publish

Create a topic exchange with a binding matching only `orders.created`. Send `orders.cancelled` with `mandatory=true` and a return callback. Observe `basic.return`; with confirms enabled, distinguish the return from the confirm ACK. Fix the binding and resend.

### Lab C — Auto-Ack Consumer Killed

On a lab vhost, send a synthetic event and run an `autoAck=true` consumer simulating slow processing. Stop the process before writing results. Verify the queue has no unacked messages to redeliver and confirm the business DB has no record.

### Lab D — Lost Manual ACK

Run an `autoAck=false` consumer, commit the processed-event marker + business row, then cut the connection before ACKing in a test environment. Let another worker receive the redelivery. Prove the database has only **one** business effect thanks to the unique key.

### Lab E — TTL and Dead-Letter

Create a test queue with a very short TTL, a DLX, and an explicitly provisioned DLQ. Send an event and prevent any consumer from reading before expiry. Verify where the message goes; then intentionally remove the DLX binding **only in the lab** to see why "having a DLX" is still insufficient when unroutable.

### Lab F — Overloaded Queue

Test `max-length` with `drop-head` or `reject-publish` on an isolated vhost with proper permissions. Measure confirmed publishes, dropped counts, and queue depth. Do not trigger memory/disk alarms on a production broker.

### Lab G — Retry Republish and Duplicate

Have a consumer receive M1 and publish M1 to a retry queue; intentionally lose connection before ACKing the source. With an idempotent consumer, prove the side effect is not duplicated even though deliveries exist from both source and retry.

### Lab H — Quorum Queue and Node Failure

On a lab cluster with enough quorum members, enable publisher confirms, track confirmed and unconfirmed messages, and simulate a single node failure per test procedure. Distinguish temporarily unavailable queues, `UNKNOWN` confirms, and data preserved by quorum. Never modify a production cluster to test this.

## 22. Self-Check Questions

1. Why does returning from `basicPublish` not prove the broker stored the message?
2. A producer commits an order but crashes before publishing. Can publisher confirms rescue the unsent event? What mechanism addresses this gap?
3. Why must a publisher missing a confirm classify the state as UNKNOWN rather than assuming "unsent"?
4. What condition does `mandatory=true` detect? Does it guarantee the message entered the right business queue?
5. What distinct protection layers do durable queues, persistent messages, publisher confirms, and quorum queues solve?
6. Can a quorum queue automatically recover a message already ACKed by an auto-ack consumer?
7. How are TTL, queue max-length, auto-delete, purge, and delivery limits points where data can disappear?
8. Why does dead-lettering not guarantee a message was safely stored in the DLQ?
9. What is the difference between at-most-once dead-lettering and quorum at-least-once dead-lettering?
10. How does Spring `AcknowledgeMode.AUTO` differ from Java Client `autoAck=true`?
11. If a consumer ACKs before DB commit and the DB fails, will the broker redeliver?
12. If the DB commits before the ACK reaches the broker and the connection drops, is the risk data loss or duplication?
13. Why does a transactional outbox still require an idempotent consumer?
14. Does a queue with `ready=0` and `unacked=0` prove all events finished processing?
15. When republishing a message to a retry queue, how does the order of source ACK vs target confirm affect loss/duplication?
16. When multiple queues bound to the same exchange receive an event, does Billing ACKing confirm Audit has processed it?
17. Why does generating a new `eventId` on every retry undermine deduplication?
18. Which metrics beyond RabbitMQ metrics are required to prove business completion?

## 23. References

- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): network failures, confirms, producer/broker/consumer responsibilities, and at-least-once delivery.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): manual/automatic ACK, requeue, confirms, and signal meanings.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): publish safety, returns/confirms, recovery, and routing.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): replication, delivery limits, dead-letter strategies, and limits of at-least-once dead-lettering.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): risks in dead-letter transfer and internal publisher confirms.
- [RabbitMQ — Limits and Timeouts](https://www.rabbitmq.com/docs/limits): limits related to queues, deliveries, and retention.

## 24. Key Takeaways

**Data loss can occur at every boundary: before publishing, over the network, during routing, inside queue storage/policies, during delivery to the consumer, and even after the consumer starts working.** A message whose publish was confirmed by the broker may not have reached the right queue; a message that reached a queue may not survive a restart if misconfigured; a message delivered to a consumer may not have been committed by the business logic.

To protect critical data, combine **a transactional outbox on the producer**, **publisher confirms with mandatory returns**, **appropriate queue type and durability**, **manual or container-managed ACK after commit**, **bounded retry/DLQ**, **consumer idempotency**, and **business state monitoring**. Accept that retries can create duplicates and some send attempts yield UNKNOWN; the job of good design is **never to lose committed processing intent and never to produce duplicate side effects**, rather than assuming the broker provides end-to-end exactly-once out of the box.

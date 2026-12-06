# Out-of-Order Messages Under Increased Concurrency, Redelivery, or Failover

> **Chapter:** Troubleshooting  
> **Scope:** Investigating and resolving out-of-order message processing in Apache ActiveMQ Classic and Artemis when scaling consumers, handling rollbacks/redeliveries, DLQ moves/replays, or broker/client failovers. The focus is pinpointing whether **ordering changed at the producer, broker dispatch, consumer processing, or business commit**, then choosing the right guarantee level: queue-wide, business group, or per-aggregate.

A queue can receive messages in order `A-1, A-2, A-3`, yet application logs record `A-2 completed` before `A-1`. That alone does not prove the broker reordered messages. The broker may have dispatched in order while two consumers executed in parallel; `A-1` may have rolled back and redelivered after `A-2`; or a lost connection after sending caused the producer to retry and create a duplicate. When concurrency increases, these scenarios appear more often if the system relies on an implicit assumption that "queue FIFO equals business completion order."

**Broker FIFO, dispatch order, handler start order, and database commit order are four different things.** Your runbook must measure each milestone separately and state the exact ordering contract the business actually needs.

## 1. Identify Which Layer Broke Ordering

Before tuning prefetch or cutting concurrency, agree on which ordering invariant was violated:

| Layer | Observed example | Meaning |
|---|---|---|
| **Publish order** | Producer emits sequences 101, 102, 103, yet broker receives 102, 101, 103. | Multi-threaded/multi-session producer, retries, or upstream sent out of order. |
| **Broker enqueue order** | Broker receives 101 before 102, yet queue browse/dispatch shows 102 before 101. | Check priorities, scheduled delivery, expiration, redelivery, routing, and provider semantics. |
| **Dispatch order** | Broker dispatches 101 to consumer A, 102 to consumer B. | Dispatch may be in order; does not dictate which consumer finishes first. |
| **Handler start order** | B begins processing 102 before A begins 101. | Prefetch/buffering, callback scheduling, or multiple consumers alter start order. |
| **Business commit order** | Database commits 102 before 101. | Parallel execution, transaction duration, or downstream concurrency reordered business state. |
| **Observed/log order** | Log collector displays 102 before 101. | Clock skew, log buffering, or ingest order can differ from actual execution order. |

An incident qualifies as a **broker ordering defect** only after proving messages were enqueued in order, no priorities/schedules/expiry/selectors/retries altered the set, and the broker genuinely dispatched out of order relative to its configured contract.

### 1.1. Use per-business-key sequences

Each event needs at minimum:

- `aggregateId` or business key: e.g., `order-4821`.
- `aggregateSequence`: monotonically increasing number scoped to that aggregate.
- `eventId`: immutable identifier for deduplication.
- `producerId`/source and event creation timestamp.
- `JMSMessageID`, `JMSCorrelationID`, `JMSRedelivered`, and consumer instance on the receiving side.

Sequences must be assigned at the source of truth (e.g., database transaction/outbox), never relying on multi-host timestamps for strict ordering. Two events with close timestamps can suffer clock skew; per-aggregate sequences capture true business precedence.

### 1.2. Log sufficient milestones to reconstruct the timeline

| Field | Where to log | Purpose |
|---|---|---|
| `eventId`, `aggregateId`, `aggregateSequence` | Producer, consumer, and database | Link one business event end-to-end. |
| `JMSMessageID`, `JMSCorrelationID` | After send and upon receive | Track a single broker send/delivery. |
| `producerSessionId`, `producerInstance` | Producer | Detect multiple sessions/instances publishing the same key. |
| `consumerInstance`, `consumerThread` | Consumer | Identify concurrency and execution host/thread. |
| `deliveryAttempt`, `JMSRedelivered` | Consumer | Distinguish initial delivery from redelivery. |
| `publishedAt`, `handlerStartedAt`, `handlerCompletedAt`, `dbCommittedAt` | Application | Compare processing milestones. |
| `brokerName`, `connectionId`, `failoverEpoch` | Client/broker logs where available | Detect reconnects or broker failovers. |

Never log sensitive payloads. Event IDs, protected aggregate keys, sequences, and hashes suffice for investigations.

## 2. Why Increasing Concurrency Exposes Ordering Bugs

With a single sequential consumer, the handler normally completes one message before starting the next. With multiple consumers, the broker can dispatch the next message while an earlier consumer is still working. Therefore:

```mermaid
sequenceDiagram
    participant B as Broker Queue
    participant C1 as Consumer A
    participant C2 as Consumer B
    participant DB as Database
    B->>C1: seq=41
    B->>C2: seq=42
    C2->>DB: commit seq=42
    DB-->>C2: committed
    C1->>DB: commit seq=41
    DB-->>C1: committed
    Note over DB: Commit order 42 then 41
```

The broker may have dispatched `41` then `42` in order, yet business state updated out of order. For example, `seq=41` sets order status to `PAID` and `seq=42` sets it to `SHIPPED`; if 42 commits first and 41 commits second, final state can regress to `PAID`.

### 2.1. Common sources of reordering

1. **Multiple producer sessions:** threads/instances emit the same aggregate across separate sessions without a shared sequencer.
2. **Competing consumers:** the next message goes to another consumer while the earlier message is still running.
3. **Prefetch/client buffers:** the broker pre-dispatches many messages; the client schedules callbacks or downstream work in a different order.
4. **Async handlers:** listeners offload work to an executor and return; JMS callback order no longer matches business completion order.
5. **Transaction duration variance:** an earlier message hits slow downstream calls while a later message commits faster.
6. **Rollback/redelivery:** an unACKed message redelivers after later messages already processed.
7. **Retry queues or scheduled redelivery:** a failed message returns later than subsequent messages.
8. **Priority/expiration/selectors:** the broker may prioritize high-priority messages or drop expired ones; that is policy, not necessarily a FIFO bug.
9. **Failover/reconnect:** in-flight deliveries may redeliver; producers may not know whether prior sends/commits succeeded.
10. **DLQ replay:** older messages are resent after newer messages already completed.

### 2.2. Global ordering vs. per-aggregate ordering

Many systems do not require every message in a queue to be globally ordered. Order `A` needs sequential processing, and order `B` needs sequential processing, yet A and B can run concurrently:

```text
order-A: 1 -> 2 -> 3 -> 4
order-B: 1 -> 2 -> 3

Can process concurrently:
  Consumer-1: order-A
  Consumer-2: order-B
```

Forcing one consumer for the entire queue caps throughput across all aggregates to one thread. Using **message grouping by business key** assigns each group to one consumer at a time while different groups run concurrently. This is usually the right balance between throughput and order.

## 3. Check the Producer Before Tuning the Broker

JMS ordering guarantees bind to session/producer semantics; they do not automatically sort events published concurrently from multiple sessions by business sequence. If two threads use independent sessions, messages for aggregate `order-4821` can arrive at the broker in a different order than created in the database.

### 3.1. Common producer mistakes

- Sharing a single JMS session/context across threads even though sessions are not thread-safe.
- Creating a producer/session per thread and publishing events for the same aggregate without serializing by sequence.
- Publishing after DB commit via a multi-worker outbox poller not partitioned by aggregate.
- Retrying sends after timeout without preserving `eventId`, creating duplicates with new message IDs.
- Publishing from two application instances without key partitioning or an authoritative sequence.

### 3.2. Producer-side solutions

1. Assign `aggregateSequence` in the same transaction that updates the aggregate/outbox.
2. Keep `eventId` stable across all retries.
3. Partition outbox publishers by aggregate key, or serialize sends per key.
4. Never share `Session`/`JMSContext` across threads; give each worker its own session/context.
5. When publishing concurrently, require per-key order only if all events for a key route through the same logical lane.

Minimal outbox schema example:

```sql
CREATE TABLE outbox_event (
    event_id            VARCHAR(100) PRIMARY KEY,
    aggregate_id        VARCHAR(100) NOT NULL,
    aggregate_sequence  BIGINT NOT NULL,
    event_type          VARCHAR(100) NOT NULL,
    payload             TEXT NOT NULL,
    published_at        TIMESTAMP NULL,
    UNIQUE (aggregate_id, aggregate_sequence)
);
```

The unique constraint prevents two events of the same aggregate from sharing a sequence. Publishers must fetch events ordered by `aggregate_id, aggregate_sequence` and avoid publishing later sequences while an earlier sequence remains unsent per policy. Across multiple publisher instances, use locks/partition leases so two workers do not publish the same aggregate concurrently.

### 3.3. Java: sending messages with group ID and sequence

With Jakarta JMS, attach `JMSXGroupID` alongside business sequence:

```java
import jakarta.jms.JMSContext;
import jakarta.jms.Queue;
import jakarta.jms.TextMessage;

public final class GroupedOrderPublisher {
    private GroupedOrderPublisher() {}

    public static void publish(
            JMSContext context,
            String orderId,
            long sequence,
            String eventId,
            String payload) throws Exception {

        Queue queue = context.createQueue("orders.ordered");
        TextMessage message = context.createTextMessage(payload);
        message.setStringProperty("JMSXGroupID", orderId);
        message.setLongProperty("aggregateSequence", sequence);
        message.setStringProperty("eventId", eventId);

        context.createProducer().send(queue, message);
    }
}
```

`JMSXGroupID` requires broker support for message grouping. `aggregateSequence` and `eventId` are application properties; the broker does not automatically validate sequences or reject duplicate event IDs. Producers must assign sequences correctly and consumers must still validate order at the business layer.

## 4. Choose the Right Ordering Mechanism

| Mechanism | Guarantee level | Throughput | Use when |
|---|---|---|---|
| Single consumer on queue | Sequential on that consumer if handler is synchronous and does not offload | Lower when handlers are slow | Small queues needing global order or simple operations |
| Exclusive/single-active consumer | One active consumer receives queue; others stay standby/non-competing per broker | Single processing lane | Cannot change producers/message grouping and need queue-wide order |
| Message groups (`JMSXGroupID`) | Sequential per group/key; groups run concurrently | Higher than single consumer when many keys exist | Ordering per orderId/customerId/accountId |
| Partitioned queues | Dedicated sequential consumer per partition; key always maps to same partition | Scales with partition count | High traffic where key-based routing is feasible |
| Application sequence guard | Rejects/stages out-of-sequence events; enforces state in DB | Depends on transactions/DB | Business state protection required even across redelivery/failover |

No single broker setting guarantees **end-to-end business commit order** if handlers trigger async side effects or independent DB transactions. For critical workflows, combine grouping/partitioning with sequence validation and idempotency.

## 5. ActiveMQ Classic: Exclusive Consumers and Message Groups

Classic supports two common dispatch-ordering controls:

- **Exclusive consumer:** the broker selects one active consumer for the queue; other consumers do not receive regular messages while it remains active. When the active consumer disconnects, the broker may select another.
- **Message groups:** messages sharing a `JMSXGroupID` are pinned to one consumer for sequential handling within that group; other groups can route to other consumers.

### 5.1. Exclusive consumer when a queue-wide single lane is needed

Configure a queue policy in `activemq.xml`:

```xml
<destinationPolicy>
    <policyMap>
        <policyEntries>
            <policyEntry queue="orders.ordered"
                         exclusiveConsumer="true"/>
        </policyEntries>
    </policyMap>
</destinationPolicy>
```

Or use destination option `consumer.exclusive=true` when creating the destination per Classic syntax. Choose one consistent configuration style and inspect broker logs to verify a consumer was selected as exclusive. This policy reduces concurrency for the **entire queue**; if scaling per order ID is needed, message groups fit better.

Exclusive consumer does not prevent producers from sending the same event twice, does not prevent handlers from offloading work to an executor, and does not create atomic DB transactions. It only serializes queue consumer dispatch to one lane.

### 5.2. Sending message groups in Classic

Classic JMS clients use `javax.jms` in many 5.x releases. Message producers attach group ID and sequence:

```java
import javax.jms.JMSException;
import javax.jms.Message;
import javax.jms.Session;
import javax.jms.TextMessage;

public final class ClassicGroupedMessage {
    private ClassicGroupedMessage() {}

    public static Message create(
            Session session,
            String orderId,
            long sequence,
            String eventId,
            String body) throws JMSException {
        TextMessage message = session.createTextMessage(body);
        message.setStringProperty("JMSXGroupID", orderId);
        message.setLongProperty("aggregateSequence", sequence);
        message.setStringProperty("eventId", eventId);
        return message;
    }
}
```

Send messages sharing `orderId` through the same queue supporting message grouping. Never generate a random group ID per message; changing group IDs removes any reason for the broker to keep those messages on the same consumer.

### 5.3. When to use `JMSXGroupSeq`?

Some providers support `JMSXGroupSeq` to indicate sequence within a group and a group-close signal (e.g., special negative values depending on provider). This behavior must be verified against the **exact broker/version**. Do not use `JMSXGroupSeq` as a substitute for an authoritative business sequence; applications should still carry `aggregateSequence` for business validation and replays.

## 6. Artemis: Exclusive Queues and Message Grouping

Artemis supports exclusive queues and message grouping. An exclusive queue permits only one active consumer at a time per configuration; message grouping distributes groups across consumers for inter-group parallelism.

### 6.1. Exclusive queue

Example durable queue configuration on address `orders.ordered`:

```xml
<addresses>
    <address name="orders.ordered">
        <anycast>
            <queue name="orders.ordered" durable="true">
                <exclusive>true</exclusive>
            </queue>
        </anycast>
    </address>
</addresses>
```

This is a fragment inside `broker.xml`, not a standalone config file. The queue must be properly provisioned on the broker; verify schema syntax for your running release if queue/address syntax differs. Exclusive queues favor simple dispatch order at the cost of allowing only one active consumer at a time.

### 6.2. Group ID on Artemis

JMS clients set `JMSXGroupID` as shown in the Jakarta example in Section 3.3. Artemis uses the group ID to pin messages of that group to one consumer while group ownership remains active. Multiple groups distribute across consumers; one group should not run concurrently across multiple consumers while the broker maintains ownership.

This does not guarantee completion order if listeners push messages into an executor or make async downstream calls and return immediately. Keep per-group processing sequential on the same consumer lane, or use an application sequencer/sequence guard.

### 6.3. Configuration comparison

| Goal | ActiveMQ Classic | Artemis |
|---|---|---|
| One active consumer for queue | `exclusiveConsumer="true"` in destination policy or matching destination option | `<exclusive>true</exclusive>` on queue |
| Sequential per key | `JMSXGroupID` message groups | `JMSXGroupID` message grouping |
| Parallel across keys | Multiple groups distributed to consumers | Multiple groups distributed to consumers |
| Bound prefetch/buffer | `ActiveMQPrefetchPolicy`, `queuePrefetch` | Client `consumerWindowSize` |
| Protect business order | Application sequence/version checks | Application sequence/version checks |

## 7. Prefetch and Client Buffers: Reducing In-Flight Messages

Prefetch helps brokers maximize network and consumer throughput, yet high values let one consumer hold many incomplete messages. When multiple consumers run, messages dispatched to consumer A may process slowly while consumer B completes later messages. On rollback, A's messages may redeliver afterward.

### 7.1. Classic: tuning queue prefetch

Example setting low prefetch for queue consumers:

```java
import org.apache.activemq.ActiveMQConnectionFactory;
import org.apache.activemq.ActiveMQPrefetchPolicy;

ActiveMQConnectionFactory factory =
        new ActiveMQConnectionFactory("tcp://broker-a:61616");

ActiveMQPrefetchPolicy prefetch = new ActiveMQPrefetchPolicy();
prefetch.setQueuePrefetch(1);
factory.setPrefetchPolicy(prefetch);
```

`queuePrefetch=1` limits each consumer to holding one unACKed prefetched message per Classic mechanics; it reduces in-flight counts yet may hurt throughput under high network/handler latency. Do not treat prefetch 1 as a queue-wide ordering guarantee if multiple consumers still run.

### 7.2. Artemis: tuning consumer window

Artemis clients use `consumerWindowSize` to bound client-side buffered messages. It can be lowered or set to 0 for workloads needing minimal client buffering:

```java
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

ActiveMQConnectionFactory factory =
        new ActiveMQConnectionFactory("tcp://broker-a:61616");
factory.setConsumerWindowSize(0);
```

A value of 0 disables client-side buffering per Artemis mechanics; each receive may require more broker round-trips and throughput can drop. Check API/client versions and measure ACK rate and latency before/after rather than applying broadly to every queue.

### 7.3. When to reduce prefetch/window size?

- In-flight count abnormally high relative to consumer count.
- One consumer holds messages long while others sit idle.
- Redelivery after a consumer crash forces a huge batch of messages to be re-dispatched.
- Need to minimize dispatched-but-unprocessed messages during failover.

Lowering prefetch does not replace message grouping or sequence guards. It limits buffered message counts; it does not create end-to-end transactions or turn multiple consumers into one sequential consumer.

## 8. Redelivery and Retries Can Alter Observed Order

When a consumer receives a message and rolls back or loses connection before ACK, the broker can redeliver it. While that message awaits redelivery, later messages may already be processed. Thus:

```text
Initial queue:       E-41 -> E-42 -> E-43
Consumer receives:   E-41 (rollback)
Other consumer runs: E-42, E-43
Redelivery:          E-41

Completion:          E-42 -> E-43 -> E-41
```

This is a common reason business completion logs lose FIFO order even when the broker received messages in order. Redelivery policies may delay/requeue messages depending on provider; never assume redelivery queue position behaves identically across Classic, Artemis, and all versions.

### 8.1. Identifying redelivery

On the consumer, log:

- `JMSRedelivered`.
- `JMSMessageID` and business `eventId`.
- `aggregateId`/`aggregateSequence`.
- Delivery count if exposed by the provider.
- Exception/rollback reason and receive timestamp.

`JMSRedelivered=true` proves prior delivery per provider flag, not the full business processing history. A message may already have produced side effects before a transaction rolled back or an ACK response was lost.

### 8.2. Retry queues break order if not partitioned by key

Suppose `order-42` event 10 fails and moves to a retry queue with a 30-second delay. Meanwhile, events 11 and 12 on the source queue keep processing. When event 10 returns, business sequence is inverted.

Options:

1. **Block group on error:** halt subsequent sequences of the same key until the failed sequence resolves.
2. **Partitioned retry:** route the entire key/partition into a retry lane, preserving order within that lane.
3. **Stage gaps:** persist out-of-order arrivals in an inbox/buffer, wait for the missing sequence, then apply in order.
4. **Controlled out-of-order tolerance:** only if the domain uses version/conditional updates and safely ignores stale events.

Never send a single failed message to a shared retry queue while later events for the same aggregate continue processing normally, unless the business contract permits it.

### 8.3. Distinguish application retries from broker redelivery

| Mechanism | Message ID | Queue/route | Ordering impact |
|---|---|---|---|
| JMS rollback/redelivery | Typically same logical broker message; provider preserves identity on redelivery | Message becomes available per redelivery semantics | May complete after later messages |
| Application publishes new retry message | Typically new `JMSMessageID`; carries original `eventId`/correlation in properties | Retry queue or source queue | May arrive late behind newer events |
| DLQ replay | May create new message on republish; preserve source metadata | DLQ → source/recovery queue | Old messages may appear after newer events |

Preserve business `eventId` across every retry/replay type. `JMSMessageID` is a broker message identity, not a substitute for a business idempotency key.

## 9. Failover: Distinguish Redelivery, Duplicates, and Reordering

Failover restores broker connectivity or service ownership; it does not turn a JMS + database workflow into exactly-once. When a connection drops during send/commit/ACK, the client may not know whether the broker recorded the operation.

### 9.1. Unknown-outcome windows

| Failure point | What client observes | Consequence |
|---|---|---|
| Producer send before broker confirms | Timeout/connection exception | Message may not be received, or received with lost response; retry can create duplicates |
| Producer transaction commit | Commit exception or connection lost | Transaction may have committed or rolled back; keep event ID and reconcile |
| Consumer committed DB before JMS ACK/commit | Connection lost | Message may redeliver even though business side effect already committed |
| Consumer holding prefetched messages | Consumer connection closes | In-flight messages return to delivery pool and may go to another consumer |
| Primary broker dies, backup takes over | Client reconnects; session/consumer recovery per provider and transaction | UnACKed messages may redeliver; completion order may shift |

### 9.2. Classic failover transport

Classic clients can use failover transport to retry broker URIs:

```java
import org.apache.activemq.ActiveMQConnectionFactory;

String brokerUrl =
    "failover:(tcp://broker-a:61616,tcp://broker-b:61616)"
    + "?initialReconnectDelay=100&maxReconnectAttempts=-1";

ActiveMQConnectionFactory factory =
        new ActiveMQConnectionFactory(brokerUrl);
```

This URI lets the client reconnect per configuration; it does not prove both brokers share a queue store or that broker B holds A's message state. If A and B are independent brokers or a network-of-brokers with separate stores, failover URI only switches the client endpoint. HA shared-store/replication must be configured at the broker layer.

During failover, never generate a new event ID for resends. Keep the same `eventId`/aggregate sequence and let consumers deduplicate. For in-flight transactions, verify commit outcomes rather than assuming exceptions guarantee rollback.

### 9.3. Artemis reconnect and HA pairs

Artemis clients support reconnect/topology discovery and HA-aware connection factories depending on configuration. A client reconnecting to another node does not automatically prove queue state was replicated. Verify:

- Whether the broker uses primary/backup replication or shared store.
- Whether the backup was synchronized and eligible for activation.
- Whether the client reconnected to the backup of the same logical broker or a different active broker in a cluster.
- Whether messages were ACKed/committed before failure or remained in-flight.
- Whether consumer group ownership recovered/rebalanced and whether a redelivery window occurred.

Cluster routing/load balancing and broker HA are separate features. Failing over to an independent active node with the same queue name does not mean queue state was copied.

### 9.4. Duplicates after failover are not always reordering

Example:

```text
Producer sends eventId=evt-501, sequence=51
Broker accepts message, yet send ACK is lost when connection drops
Producer retries same eventId=evt-501
Broker may accept a second copy without duplicate detection

Consumer processes one copy, commits DB
Consumer loses connection before JMS ACK
Message redelivers and consumer runs again
```

If two copies share sequence 51, the consumer must recognize the duplicate and skip a second business side effect. If sequence 52 was already applied before a redelivered sequence 51 arrives, the sequence guard must classify 51 as duplicate/stale instead of overwriting newer state.

## 10. Protect Ordering at the Consumer with Idempotency and Sequence Guards

Message grouping keeps keys on one consumer lane, yet redelivery/failover/replay can still cause an event to reappear or arrive late. Consumers must check sequence where business state updates.

### 10.1. Three cases when receiving an event

Suppose the database currently has `last_sequence=41`, and the consumer receives an event:

| Received sequence | Interpretation | Action |
|---:|---|---|
| 41 | Matches already-applied sequence | Duplicate; verify `eventId`, then ACK without repeating side effects |
| 42 | Exact next sequence | Apply transaction, update state and `last_sequence=42` |
| 44 | Missing sequence 42 or 43 | Do not apply immediately; stage/retry/quarantine per gap policy |
| 40 | Old event arriving late | Stale/duplicate; do not overwrite newer state |

Sequences do not replace event IDs: two distinct events must never share a sequence. A unique constraint on `(aggregate_id, aggregate_sequence)` catches producer bugs.

### 10.2. Transaction pseudocode with inbox

A common approach records the event ID in an inbox and updates the aggregate in **the same database transaction**:

```sql
BEGIN;

SELECT last_sequence
FROM orders
WHERE order_id = :aggregate_id
FOR UPDATE;

-- Application checks inbox by event_id within the same transaction.
-- If event_id exists: COMMIT read-only and return DUPLICATE.
-- If sequence != last_sequence + 1: ROLLBACK and return GAP.
-- Insert into inbox only after confirming sequence is next.
INSERT INTO inbox_event(event_id, aggregate_id, aggregate_sequence)
VALUES (:event_id, :aggregate_id, :sequence);

UPDATE orders
SET status = :new_status,
    last_sequence = :sequence
WHERE order_id = :aggregate_id
  AND last_sequence = :sequence - 1;

COMMIT;
```

This is PostgreSQL-style SQL/pseudocode. The application must check duplicates and sequence before inserting into the inbox; if a gap is detected, **roll back the transaction so no inbox record marks the event processed**. `SELECT ... FOR UPDATE` locks the aggregate row so two consumers cannot apply the next sequence concurrently; optimistic compare-and-set can substitute if conflicts/retries are handled properly. Unique constraints on event ID and aggregate sequence remain the final safeguard.

If the update affects 0 rows:

- Read current `last_sequence` inside the transaction.
- If `last_sequence >= incoming sequence`, verify whether the event was already applied or is stale; do not re-run side effects.
- If `last_sequence < incoming sequence - 1`, a sequence is missing; do not mark the event successfully processed if ordering must be preserved.
- Roll back or persist the event into an **inbox staging table** and ACK only once staging is durable, depending on design.

When DB commit succeeds yet JMS ACK fails, the message redelivers; the inbox unique key lets the consumer detect and ACK the duplicate without repeating side effects. This is business-boundary idempotency, not broker-provided exactly-once.

### 10.3. Gap handling: roll back or stage?

**Rolling back immediately on a missing sequence** can cause a group to redeliver continuously and block other events. For strict-order workloads, you can:

1. Persist later arrivals in inbox staging with status `WAITING_FOR_PREDECESSOR`.
2. ACK JMS after the event is durably saved in the staging database.
3. A per-aggregate worker reads staged events by sequence and applies only the next expected sequence.
4. Once the missing sequence arrives or is resolved manually, drain staging in order.

This requires a gap recovery workflow and alerts for events waiting too long. If staging is not durable or workers can run concurrently on the same aggregate, business-layer reordering can still occur.

### 10.4. Never ACK a gap event and forget it

If a consumer ACKs sequence 44 while 42/43 have not arrived and does not save event 44 durably, the broker will never redeliver it. Once 42/43 later arrive, state may never apply 44. Therefore, ACK an out-of-order event only after:

- The event is successfully applied; or
- The event is durably saved in inbox/staging with a recovery worker; or
- The business owner explicitly decides to skip it under defined versioning rules.

## 11. Runbook for Investigating Out-of-Order Messages

### 11.1. Collect evidence

1. Pick one specific aggregate/business key; do not start by comparing all messages across the entire queue.
2. Fetch 10–50 consecutive event IDs/sequences before and after the error timestamp.
3. Correlate producer logs, broker enqueue/dispatch logs, consumer logs, and DB commit records.
4. Flag messages that experienced redelivery, retry queues, DLQ, or replay.
5. Record consumer count, prefetch/window size, message group IDs, transaction mode, and failover timeline.
6. Pinpoint whether the inversion occurred at publish order, dispatch order, handler start, or business commit.

### 11.2. Symptom and cause matrix

| Symptom | Possible cause | Next check |
|---|---|---|
| Sequences inverted before broker received them | Multiple producer sessions/instances, unpartitioned outbox publisher | Compare sequence vs. send timestamp/session/producer instance |
| Broker received in order, consumer completions inverted | Competing consumers, prefetch, or parallel handlers | Consumer IDs, dispatch/start/complete timestamps, prefetch |
| Reordered only after rollback | Redelivery occurred after newer messages were ACKed | `JMSRedelivered`, delivery count, rollback reason, retry delay |
| Reordered only after enabling retry queue | Failed message returned late while newer messages kept processing | Original destination, retry timestamp, aggregate sequence |
| Reordered only after failover | In-flight redelivery, unknown send/commit outcome, or group rebalance | HA logs, connection recovery, transaction outcomes, duplicate event IDs |
| Only specific keys reordered | Unstable group ID, wrong key partition, or two producers emitting same aggregate | `JMSXGroupID`, aggregate ID, producer ownership/leases |
| Logs show inversion yet DB is correct | Log collector ingest order or clock skew | DB sequences, monotonic per-process clocks, event timestamps |
| DB state rolled back to older version | Consumer applied stale event after newer event | Optimistic locking/sequence guard, transaction commit timeline |
| DLQ replay inserts old event after newer event | Unpartitioned replay or missing sequence check | Replay batch, event source metadata, last applied sequence |

### 11.3. Recovery steps

1. If business state is being overwritten incorrectly, pause the **affected partition/key** if possible; avoid halting the entire system for one broken key.
2. Stop producers from emitting inconsistent sequences; fix outbox partitioning/serialization or producer ownership.
3. Temporarily reduce concurrency/prefetch on the affected queue to stabilize in-flight messages.
4. Enable grouping/exclusive lanes matching ordering requirements.
5. Fix retry/DLQ flows so failed events are not overtaken by later events of the same key, or stage gaps.
6. Deploy idempotency and sequence guards before replaying.
7. Replay batch-by-batch in aggregate sequence order, verifying business state after each batch.
8. Scale concurrency up gradually while watching sequence violations, duplicates, redeliveries, and throughput.

Never delete queues or reset journals to "restore order." The broker cannot infer business order if producers do not provide an authoritative sequence.

## 12. Consumer Example Checking Sequence Before Updating State

A consumer enforcing per-aggregate order combines:

1. Unique `eventId` to detect duplicates.
2. `aggregateSequence` to detect gaps/stale events.
3. Inbox and aggregate updates inside one database transaction.
4. JMS ACK after DB transaction commit, or durable staging commit before ACK.

### 12.1. Processing outcome model

```java
public enum ApplyResult {
    APPLIED,
    DUPLICATE,
    STALE,
    GAP
}
```

`APPLIED` means the expected next event was applied. `DUPLICATE` means the event ID was already processed earlier. `STALE` means the sequence is no newer than current state and business rules allow skipping it. `GAP` means a preceding sequence is missing; do not apply this event as successful.

### 12.2. Service pseudocode inside a database transaction

```java
public ApplyResult apply(OrderEvent event) {
    return transactionTemplate.execute(status -> {
        long last = orderRepository.lastSequenceForUpdate(event.orderId());

        if (inboxRepository.exists(event.eventId())) {
            return ApplyResult.DUPLICATE;
        }

        if (event.sequence() <= last) {
            // Old event with no inbox record, yet state has already moved past it.
            inboxRepository.insert(event.eventId(),
                    event.orderId(), event.sequence(), "STALE");
            return ApplyResult.STALE;
        }

        if (event.sequence() != last + 1) {
            // Do not mark processed unless saved into staging.
            return ApplyResult.GAP;
        }

        inboxRepository.insert(event.eventId(),
                event.orderId(), event.sequence(), "APPLIED");
        orderRepository.apply(event.orderId(),
                event.newStatus(), event.sequence());
        return ApplyResult.APPLIED;
    });
}
```

This is pseudocode based on application `transactionTemplate` and repositories; `lastSequenceForUpdate` must lock the aggregate row (e.g., `SELECT ... FOR UPDATE`) within the same transaction before checking the inbox and updating state. `exists`, `insert`, sequence read, and aggregate update must all share **the same transaction/connection**. Unique constraints on `inbox_event.event_id` and `(aggregate_id, aggregate_sequence)` remain necessary to block duplicates/producer conflicts across consumers.

### 12.3. ACK after business transaction commit

Synchronous receive example with `CLIENT_ACKNOWLEDGE`:

```java
import jakarta.jms.JMSContext;
import jakarta.jms.JMSConsumer;
import jakarta.jms.Message;
import jakarta.jms.Queue;

try (JMSContext context =
             connectionFactory.createContext(
                     JMSContext.CLIENT_ACKNOWLEDGE)) {
    Queue queue = context.createQueue("orders.ordered");
    try (JMSConsumer consumer = context.createConsumer(queue)) {
        Message message = consumer.receive(2_000);
        if (message != null) {
            OrderEvent event = decoder.decode(message);
            ApplyResult result = orderService.apply(event);

            switch (result) {
                case APPLIED:
                case DUPLICATE:
                case STALE:
                    // Database transaction already completed before ACK.
                    message.acknowledge();
                    break;
                case GAP:
                    // Do not ACK. Route to gap workflow or let provider
                    // redeliver per configured retry policy.
                    context.recover();
                    break;
            }
        }
    }
}
```

This illustrates a single receive; `connectionFactory`, `decoder`, and `orderService` are supplied by the application. `CLIENT_ACKNOWLEDGE` acknowledges at the session scope, so if a session has multiple consumers or multiple outstanding messages, design batch/ACK boundaries carefully. For strict-order workloads, use a dedicated consumer/session per ordered lane or an appropriate transaction mode.

If `GAP` repeats, `recover()` can cause a redelivery loop. In that case, save the event into inbox staging inside the DB transaction, ACK after staging commits, and let a worker resolve the gap; do not let one blocked message stall the lane indefinitely if other events must keep moving.

### 12.4. Handling duplicates after DB commit when ACK fails

Suppose DB committed event 42, yet the consumer lost connection before `message.acknowledge()`. The broker may redeliver event 42:

1. Consumer checks inbox by `eventId`.
2. Record already exists, returning `DUPLICATE`.
3. Side effect is skipped.
4. Redelivered message is ACKed.

This is why `eventId` must remain stable across retries/failovers and the inbox must be durable. Checking `JMSRedelivered` alone is insufficient to prevent duplicate business effects.

## 13. Testing to Reproduce and Verify Ordering

Do not write tests that merely send 3 messages and assert they arrive in order once. Tests must reproduce concurrency, rollbacks, failovers, and replays with observable sequences.

### 13.1. Baseline test: single consumer, synchronous handler

- Send sequences 1..N through the same producer/session.
- Single consumer receives and processes synchronously.
- Log `aggregateSequence` on receive and commit.
- Assert commit sequences match 1..N.

This establishes a baseline; it does not prove correctness under concurrency.

### 13.2. Competing consumers test

- Start 2–4 consumers on the same queue.
- Send multiple aggregate IDs, each with sequences 1..N and group ID set to the aggregate ID.
- Intentionally slow down selected events to increase completion-order divergence risk.
- Assert each aggregate commits sequences monotonically; do not assert global order across aggregates.
- Log consumer instances to verify different groups distribute across consumers.

Without message grouping, this test can reproduce events of the same aggregate running across multiple consumers—proving concurrency exceeds the current ordering contract.

### 13.3. Rollback and redelivery test

1. Consumer receives sequence 10 and intentionally rolls back.
2. Consumer continues receiving sequence 11 if policy permits dispatch.
3. Observe sequence 10 redelivering.
4. Confirm sequence guard prevents event 10 from overwriting state applied by 11.
5. If strict order is required, verify whether grouping/partitioning blocks sequence 11 until 10 resolves.

Do not assert identical queue redelivery positions across brokers/versions. Tests must validate **final business state** and message delivery attempts, not undocumented internal retry positions.

### 13.4. Failover test with in-flight messages

- Use a properly configured HA broker pair and a persistent test queue.
- Send sequences 20, 21, 22; let consumer receive 20 without ACKing.
- Trigger controlled failover in the lab.
- Reconnect consumer and log which messages redeliver.
- Verify inbox/event ID prevents duplicate side effects.
- Verify sequence guard stops stale events from regressing the aggregate.
- Repeat with producer send/commit coinciding with failover to test duplicate/unknown outcomes.

Run this against a real HA topology; merely pointing a client URI to a second broker with an independent store does not simulate state takeover.

### 13.5. DLQ replay test

- Force event sequence 30 to fail and route to DLQ.
- Allow sequence 31 to process per current policy.
- Fix the underlying cause and replay event 30.
- Verify the consumer classifies 30 as stale or gap per business state without overwriting 31.
- If strict order is required, run replay in a keyed recovery lane before allowing subsequent sequences.

### 13.6. Test matrix

| Scenario | Concurrency | Grouping | Failure | Key assertion |
|---|---:|---|---|---|
| Baseline | 1 | Not needed | None | Commit order 1..N |
| Competing consumers | 4 | None | None | Exposes completion inversion when same key spreads out |
| Message groups | 4 | By aggregate | None | Each aggregate keeps sequence; different aggregates run concurrently |
| Redelivery | 2 | With or without | Rollback | Duplicate/stale never regresses state |
| Failover | 2 | By aggregate | Primary takeover | In-flight may redeliver; inbox blocks duplicate side effects |
| DLQ replay | 2 | By aggregate | Replay old event | Replay never overwrites newer version |

## 14. Metrics and Alerts for Ordering Violations

Broker metrics report queue depth/dispatch/redelivery; application metrics prove sequence violations and business completion order. Monitor:

| Metric | Type | Meaning |
|---|---|---|
| `consumer_redelivered_total` | Counter | Count of redelivered receives |
| `consumer_sequence_gap_total` | Counter | Events arriving while predecessor is missing |
| `consumer_stale_event_total` | Counter | Older/already-applied events skipped |
| `consumer_duplicate_event_total` | Counter | Event IDs already present in inbox |
| `consumer_order_violation_total` | Counter | Sequences violating expected aggregate order |
| `consumer_inflight_messages` | Gauge | Messages currently processing/awaiting ACK |
| `consumer_handler_duration_seconds` | Histogram | Handler latency, revealing slow consumers inverting completions |
| `consumer_group_reassignment_total` | Counter if exposed | Group ownership reassignments |
| `dlq_replay_total` | App counter | Replayed events and outcomes |

Never put `aggregateId`, `eventId`, or `JMSMessageID` into metric labels due to unbounded cardinality. Keep those IDs in structured logs/traces; label metrics only with bounded values like queue, service, broker, event type, or partition.

### 14.1. Suggested alerts

- `consumer_sequence_gap_total` rising continuously on a queue/business flow.
- `consumer_order_violation_total` greater than 0 for aggregates requiring strict ordering.
- Redelivery rate rising simultaneously as ACK rate falls.
- DLQ replay triggers sudden spike in stale/duplicate rates.
- Group reassignments rising after failover alongside growing in-flight backlog.
- Handler p99 and in-flight age crossing thresholds, especially after scaling concurrency up.

A single sequence violation in financial workflows can be critical even with count 1; do not alert purely on percentages. Conversely, intentionally skipped stale events may not be an incident if policy defines them cleanly.

## 15. Common Mistakes When Handling Ordering

| Wrong approach | Why it fails to fix root cause | Proper approach |
|---|---|---|
| Simply drop concurrency to 1 and close the incident | Masks multi-session producer bugs, retry duplicates, or out-of-order replays | Keep sequence validation and re-test when scaling concurrency |
| Simply set prefetch = 1 | Multiple consumers can still complete out of order; prefetch is not per-key serialization | Use grouping/exclusive lanes as needed plus sequence guards |
| Sort events by timestamp | Clock skew, ties, and multi-host producers make timestamps unreliable | Assign aggregate sequences at source of truth |
| Use `JMSMessageID` as idempotency key | Publish retries can assign a new `JMSMessageID` for the same business event | Keep `eventId` immutable across retry/failover/replay |
| ACK gap event and skip it | Broker will not redeliver; event can vanish from workflow | Roll back or write durable inbox staging before ACK |
| Bulk replay entire DLQ to source queue | Old events can overtake newer events, causing stale updates or duplicate side effects | Replay per aggregate/partition with sequence and idempotency checks |
| Trust failover URI to guarantee order | URI only handles reconnect; does not create shared/replicated queue state | Verify HA state, in-flight redelivery, and application sequences |
| Force exclusive consumers on every queue | Hurts throughput and creates system-wide bottlenecks | Serialize only keys/partitions needing order |
| Treat completion logs as broker dispatch order | Handlers and log pipelines can execute asynchronously | Log timestamps/sequences at enqueue, receive, start, and DB commit |
| Retry deterministic errors infinitely | Retry storms keep returning old events and breach SLAs | Cap attempts, apply backoff, use DLQ and gap recovery |

## 16. Operations Checklist When Out-of-Order Messages Occur

### Diagnosis

- [ ] Identify the exact business key/aggregate and out-of-order sequences.
- [ ] Distinguish publish, enqueue, dispatch, handler start, and DB commit order.
- [ ] Correlate event ID, `JMSMessageID`, group ID, consumer ID, and failover timeline.
- [ ] Check whether multiple producer sessions/instances emit the same key.
- [ ] Check consumer count, prefetch/window size, priorities, selectors, scheduled delivery, and retries.
- [ ] Check rollbacks, redeliveries, DLQ replays, and duplicate sends.

### Recovery

- [ ] Scope pauses to affected queues/partitions/keys.
- [ ] Temporarily reduce concurrency/prefetch if in-flight messages worsen reordering.
- [ ] Enable exclusive consumers or message grouping as appropriate.
- [ ] Ensure producers maintain stable sequences and event IDs.
- [ ] Deploy inbox/idempotency and sequence guards in business transactions.
- [ ] Replay older events in aggregate sequence order; never replay blindly.

### Verification

- [ ] Run single-consumer baseline and competing-consumer tests.
- [ ] Test group ordering across multiple aggregates.
- [ ] Test rollback/redelivery and failover with in-flight messages.
- [ ] Test DLQ replay after a newer sequence was already applied.
- [ ] Verify business state never regresses in sequence and duplicates produce no repeated side effects.
- [ ] Scale concurrency incrementally; monitor throughput, sequence gaps, stale events, duplicates, and redeliveries.

## 17. Self-Check Questions

**1.** Broker enqueues 101 before 102, dispatches 101 to consumer A and 102 to consumer B. B commits before A. Did the broker reorder messages?

**Answer:** No. The broker may have dispatched in order; business completion inverted due to parallel execution.

**2.** A queue has only one consumer, yet event 10 rolls back, event 11 completes, and then event 10 redelivers. Can this happen?

**Answer:** Yes, depending on redelivery/requeue semantics. Check broker/version behavior and protect state with a sequence guard.

**3.** You want to process multiple orders in parallel while preserving event order per order. Which mechanism fits?

**Answer:** Message grouping by `JMSXGroupID=orderId` or key partitioning, combined with sequence validation.

**4.** Does setting prefetch to 1 guarantee every queue message commits in FIFO order across four consumers?

**Answer:** No. Each consumer holds fewer in-flight messages, yet the four handlers can still finish in a different order.

**5.** Consumer committed to the database but lost connection before JMS ACK. On redelivery, how do you prevent re-applying it?

**Answer:** Check the inbox by immutable `eventId`; if already processed, ACK the duplicate without repeating side effects.

**6.** DLQ holds sequence 20 while the source queue already processed sequence 21. Should you replay sequence 20 directly?

**Answer:** Not before reconciling. A sequence guard must classify 20 as stale or invoke recovery per business rules; blind replay can overwrite state backward.

**7.** Client successfully reconnects to broker B. Does that prove B holds A's exact backlog?

**Answer:** No. Verify shared-store/replication HA and activation state; failover transport only handles client connectivity.

**8.** Why not use timestamps as sequence numbers?

**Answer:** Clock skew, identical timestamps, and multiple producers prevent timestamps from expressing authoritative order. Assign per-aggregate sequences at the source of truth.

## 18. Takeaways

When concurrency increases, brokers can dispatch multiple messages concurrently and consumers can complete them out of order. Rollbacks/redeliveries, retry queues, DLQ replays, and failovers further introduce older messages late. Always measure **publish/enqueue/dispatch/commit order** rather than blaming the broker from a single log line.

On **ActiveMQ Classic**, use exclusive consumers, `JMSXGroupID` message groups, and tune `ActiveMQPrefetchPolicy`. On **Artemis**, use exclusive queues, message grouping, and appropriate `consumerWindowSize`. When ordering is scoped per order/account/customer key, prefer grouping or partitioning to retain cross-key parallelism; when queue-wide order is required, consider a single-active consumer and accept lower throughput.

At the application layer, keep `aggregateSequence` and `eventId` stable, use inbox/idempotency, validate sequence inside the database transaction, and ACK only after business state is protected. After failovers or DLQ replays, check for duplicate/stale/gap cases before applying events. That keeps business state accurate even when brokers redeliver or clients reconnect.

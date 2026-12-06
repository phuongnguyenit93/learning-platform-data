# Publish, Enqueue, Delivery, and Business Completion Order

## Learning Objectives

After this lesson, you can:

- Distinguish **publish order**, **enqueue order**, **delivery order**, and **business completion order** in RabbitMQ.
- Specify the **true FIFO conditions**: sequential publishing on the same AMQP channel, enqueue order per queue, delivery to consumers, and the limitations caused by concurrency, requeue/redelivery, priority, or multiple channels.
- Explain why **publisher confirms** and **consumer acknowledgements** do not by themselves prove that work completed in order.
- Design causally ordered event processing per `orderId`/`aggregateId` using **sequence numbers, versions, idempotency**, single active consumer, queue partitioning, and mechanisms for handling early/late events.
- Distinguish **message priority** from **consumer priority**, as well as the impact of prefetch, classic/quorum queues, and RabbitMQ 4.3 on delivery order.
- Write and test Java Client or Spring AMQP code to observe that **delivery can remain FIFO while completion can occur out of order**.

## 1. A Story: "Published in Order" Yet the Result Is Still Wrong

The Order Service performs three state transitions for order `ord-9001`:

| Expected Publish Time | Event | Order Sequence | Desired Business Result |
|---|---|---:|---|
| T1 | `order.created.v1` | 1 | Create order |
| T2 | `order.paid.v1` | 2 | Record payment |
| T3 | `order.shipped.v1` | 3 | Record shipment |

Suppose the publisher calls `basicPublish` for event 1, then 2, then 3. The Billing/Order Projection queue may receive deliveries in order 1 → 2 → 3, but if three workers run concurrently:

```text
Consumer A receives event seq=1 → slow DB call takes 800 ms
Consumer B receives event seq=2 → commits after 100 ms
Consumer C receives event seq=3 → commits after 200 ms

Delivery order:  1 → 2 → 3
COMMIT order:    2 → 3 → 1
```

If the application has no version/state transition checks, the final state may be overwritten back to **CREATED** after already being **SHIPPED**. RabbitMQ cannot prevent a DB transaction in another worker from committing late.

**Core lesson:** RabbitMQ provides ordering rules at **specific boundaries**. To guarantee **business ordering**, additional design is required at the processing and database layers.

## 2. Four Different Orders

```mermaid
flowchart LR
    P["Publisher<br/>publish order"] --> E{"Exchange"}
    E --> Q[("Queue<br/>enqueue order")]
    Q -->|"basic.deliver"| C["Consumer(s)<br/>delivery order"]
    C --> T["Transaction / API<br/>completion order"]
    T --> DB[("Business DB")]
    E -.->|"publisher confirm"| P
    C -.->|"consumer ACK"| Q
```

| Milestone | Definition | Who Decides | What Can Make the Order Differ |
|---|---|---|---|
| **Publish order** | Order of publish operations seen from the producer/channel | Publisher application, channel, network | Multiple publishers, threads/channels, outbox workers |
| **Enqueue order** | Order in which messages are accepted/placed into a specific queue | Exchange routing + queue | Interleaving across channels, unrouted messages, queue priority |
| **Delivery order** | Order in which the broker delivers messages to consumer(s) | Queue, consumer scheduling, prefetch | Multiple consumers, priority, requeue, redelivery |
| **Business completion order** | Order in which DB commits/API calls/ACKs finish per application contract | Worker, transaction, downstream | Short/long jobs, concurrency, retries, locks, crashes |

### 2.1. Publish Order Is Not a "Global Clock"

If **one publisher** uses **one AMQP channel** and sends A, B, C sequentially, RabbitMQ guarantees those messages are **enqueued in the same order on each destination queue** they are routed to. This is the key condition described in [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues).

However, if there are two producers or two channels:

```text
Channel P1: A1 → A2 → A3
Channel P2: B1 → B2 → B3

A queue may enqueue:
  A1, B1, B2, A2, A3, B3

Or another valid interleaving.
```

**There is no promise that the entire broker will place A1–A3 before B1–B3** just because Producer P1's clock recorded an earlier timestamp. A global order across independent publishers requires a **sequencer/order authority** or a dedicated application mechanism.

### 2.2. Enqueue Order Is Scoped per Queue

An event may be routed by an exchange to **multiple independent queues**:

```mermaid
flowchart LR
    P["Order Publisher"] --> E{"Topic exchange"}
    E --> Q1[("Billing queue")]
    E --> Q2[("Notification queue")]
    E --> Q3[("Analytics queue")]
    Q1 --> C1["Billing consumer"]
    Q2 --> C2["Notification consumer"]
    Q3 --> C3["Analytics consumer"]
```

When the same channel publishes A then B and both route into all three queues, each queue has an enqueue order of A before B under normal conditions. However, the three queues have **independent consumption/ACK speeds**:

- Billing may finish processing B very late.
- Notification may ACK both before Billing even receives A.
- Analytics may stop running and accumulate a backlog.

There is no **cross-queue completion order** automatically synchronized by RabbitMQ.

### 2.3. Delivery Order Differs from Completion Order

For a queue without priority and without requeues, the broker typically dequeues/delivers in **FIFO enqueue order**. However, if a queue has multiple consumers, the **overall delivery order** is not the order **each consumer receives**, let alone the **commit** order.

For example:

```text
Queue:       A → B → C → D
Consumer 1:  A        C
Consumer 2:      B        D

Overall delivery from queue: A, B, C, D (FIFO)
Consumer 1 receives:         A, C
Consumer 2 receives:         B, D
Possible completion order:   B, D, A, C
```

Each consumer only sees the **subset** of deliveries dispatched to it. Observing consumer 2 finish B before consumer 1 finishes A does not mean the broker enqueued them incorrectly.

### 2.4. "ACK Later" Differs from "Commit Later"

A callback may:

1. Receive event B.
2. Write to the DB and commit.
3. Send `basicAck`.

Meanwhile, callback A received its message earlier but is blocked. **ACK order can reflect application completion**, but even ACK is not proof that every side effect outside the DB has completed. If code ACKs before committing, ACK order may even be **unrelated to the correct outcome**.

## 3. How Should FIFO Conditions Be Stated?

RabbitMQ describes a queue as an ordered collection and **attempts to preserve FIFO** under suitable conditions. A safe way to state this for AMQP 0-9-1 practice:

> If A then B are published sequentially on the same channel, and both are routed to the same normal queue, then that queue enqueues A before B. With a single sequential consumer, no priority, and no intervening requeue/redelivery, initial deliveries can be observed in FIFO order A then B. That **does not prove** business work completes in the same order if the application processes asynchronously.

### 3.1. Assumptions That Must Be Explicit

- The exchange exists, bindings match, and **both messages actually reach the same queue**.
- The producer sends **sequentially on one channel**, without unsynchronized publishing from multiple threads or multiple channels.
- The queue does not enable **message priority** that alters delivery order.
- No other consumer **requeues** messages or other channels cause intervening redeliveries.
- Measurements clearly separate **initial delivery** from **redelivery**.
- To preserve **completion order**, the consumer must not allow jobs sharing a business key to commit out of order.

### 3.2. Conditions That Change the Observed Result

| Scenario | Publish | Enqueue | Delivery | Completion |
|---|---|---|---|---|
| One channel, one queue, one synchronous consumer, prefetch=1 | A→B→C | A→B→C | A→B→C | Usually A→B→C if ACK follows commit |
| One channel, multiple consumers | A→B→C | A→B→C | Distributed among consumers | Could be C→B→A |
| Two publisher channels | Two separate sequences | Interleaved between the two sequences | Follows the formed queue order | Can invert further |
| One message NACKed/requeued | Initial publish unchanged | Queue order affected by re-queuing | May redeliver out of initial order | Retry may finish after newer messages |
| Priority queue | A→B→C | Queue accepts publishes | Higher priority can bypass FIFO | Still depends on workers |
| One consumer but async processing via thread pool | A→B→C | A→B→C | Callback may receive FIFO | Workers commit out of order |
| Single Active Consumer + sequential callback | A→B→C | A→B→C | One active consumer receives | Easier to preserve order, still must handle retry/failure |

**Warning:** "One consumer" does not automatically mean "one business task running at a time." If the callback merely submits to an executor and returns, multiple jobs can still run/commit concurrently. To process sequentially, you must maintain **a sequential execution pipeline and ACK after completion**.

## 4. Publisher: Single Channel, Multiple Channels, and Confirms Results

### 4.1. Sending Sequentially on the Same Channel

```java
channel.confirmSelect();

for (int sequence = 1; sequence <= 5; sequence++) {
    String eventId = "evt-" + sequence;
    byte[] body = buildJson(eventId, sequence);
    channel.basicPublish(
            "lab.ordering.events",
            "order.changed",
            true, // mandatory
            propertiesFor(eventId),
            body);
}

channel.waitForConfirmsOrDie(10_000);
```

Here `buildJson` and `propertiesFor` are illustrative helpers, fully implemented in the Java lab later on. The main condition is **one channel, one ordered publishing thread**. `waitForConfirmsOrDie` does not alter enqueue order; it only provides evidence that the broker accepted responsibility according to confirms.

### 4.2. Publisher Confirms Are Not an "Order Sorter"

In confirm mode, the broker sends `basic.ack` or `basic.nack` to the publisher with a **publish sequence number** and `multiple`. Confirm callbacks may not arrive in the exact order of each publish, especially when queue/persistence conditions differ.

```text
Publish seqNo 10: event A
Publish seqNo 11: event B
Publish seqNo 12: event C

Confirm ACK(12, multiple=false) may be observed
before an individual ACK for seqNo 10.
```

**Do not use the order of confirm callbacks to decide business order.** Correlate confirmations by `publishSeqNo` scoped to the **publisher channel**, store the event ID, and handle ACK/NACK/timeout independently.

### 4.3. Multiple Producers or Outbox Workers

If the Order Service has two instances publishing the same `orderId` from two channels, there is no natural total order:

```text
Instance A publishes order.updated seq=2
Instance B publishes order.updated seq=3

It is possible for the broker to receive seq=3 before seq=2,
even if seq=2 has an earlier createdAt.
```

To preserve ordering per `orderId`:

- Apply **transactional outbox with per-aggregate sequence/version**.
- Have **one mechanism per partition/key that determines publish order** (a sequencer/serializing worker).
- Consumers compare **version/expected sequence** before updating state.
- If a publish outcome is unknown and retried, accept **duplicates**, using idempotency and gap resolution procedures.

If you rely solely on `createdAt` from each instance's clock, clock skew and transaction races can cause timestamps not to reflect causal order. A **monotonic sequence issued by the authoritative state source** is generally more reliable.

### 4.4. Mandatory Return and Missing Bindings

Publishing A and B on one channel does not mean **both queues receive all messages**. If B's routing key does not match Billing's binding, B may not be enqueued into Billing even though the broker processed the publish.

With `mandatory=true`, `basic.return` helps detect publishes **routed to no queue at all** under the applied mechanism, but it does not detect **a missing expected queue** when another queue still receives the message.

To verify A→B order at Billing, you must **verify both the topology/bindings and Billing's event stream**, not just count publisher confirm ACKs.

## 5. Enqueue: Exchanges, Bindings, and Per-Queue Ordering

An exchange **routes** messages; it is not a transactional database across all consumer groups. With a topic exchange, a single publish can go to multiple queues; with a direct exchange and routing key, the message reaches queues with matching bindings.

### 5.1. One Event into Two Different Queues

```text
Single-channel publisher:
  A(seq=1) → B(seq=2) → C(seq=3)

Exchange lab.ordering.events:
  Billing queue binding      : order.changed
  Audit queue binding        : order.changed

Billing queue: A → B → C
Audit queue  : A → B → C
```

When both queues receive A, B, and C without affecting priority or requeue features, **enqueue order on each queue** reflects the publisher channel order. However, the **drain/consume/commit** order of the two queues is completely independent.

### 5.2. Not Every Event Goes to Every Queue

```text
Publisher:
  A(order.created), B(order.paid), C(order.shipped)

Billing binding:      order.created, order.paid
Shipping binding:     order.paid, order.shipped

Billing queue:        A, B
Shipping queue:          B, C
```

A complete `A,B,C` sequence does not exist on each queue if bindings only route partially. If a problem requires **every service to receive all state changes**, explicit bindings and appropriate topology testing are required.

### 5.3. Delay, TTL, DLX, and Retries Create Different Order Streams

A rejected message routed through a retry queue with TTL can return to the original queue **after** newly published messages.

```text
Main queue receives: A → B → C
Consumer processes A successfully.
B hits transient error → sent to 30-second retry.
Consumer processes C first.
After 30 seconds B returns.

Completion: A → C → B
```

This can be valid behavior when designing retries, but it **cannot guarantee strict business order** if B is a prerequisite for C. To preserve causality, the consumer must **hold/buffer C** or use a sequentially partitioned pipeline per key.

### 5.4. A Queue Is Not an Infinite Historical Log

Queues have retention/TTL, max-length, DLX, delete/purge, and backlog handling mechanisms. A newly created consumer group **does not automatically re-receive messages already ACKed by old queues**. If a problem requires replay and long-term historical order inspection, consider **RabbitMQ Streams** or an external event store with designed retention and offset policies.

## 6. Delivery: Competing Consumers and Prefetch

A queue can have multiple active consumers (competing consumers). RabbitMQ distributes deliveries within QoS/prefetch limits, but **consumers do not all receive the same message** merely by subscribing to the same queue.

### 6.1. Two Consumers, Different Work Durations

```mermaid
sequenceDiagram
    participant Q as Queue
    participant A as Consumer A (slow)
    participant B as Consumer B (fast)
    participant DB as Business DB
    Q-->>A: delivery seq=1
    Q-->>B: delivery seq=2
    B->>DB: COMMIT seq=2
    B->>Q: basic.ack(tag on channel B)
    Q-->>B: delivery seq=3
    B->>DB: COMMIT seq=3
    B->>Q: basic.ack(next tag on channel B)
    A->>DB: COMMIT seq=1
    A->>Q: basic.ack(tag on channel A)
```

**Delivery tag numbers in the diagram are illustrative only** (each channel has its own tag sequence); do not assume a message's `seq` equals its delivery tag. The diagram illustrates **completion 2 → 3 → 1** even though the queue delivered 1 → 2 → 3.

### 6.2. Prefetch Affects How Many Messages Reside at Workers

With two consumers each having `prefetch=10`, there can be around 20 unacked deliveries. A slow consumer can hold many unfinished messages. A high prefetch **does not guarantee FIFO completion**; it typically increases the amount of work in progress or waiting on the client side.

```java
channel.basicQos(1); // One outstanding delivery on this consumer.
channel.basicConsume(
        "lab.ordering.fifo", false,
        onDelivery, onCancel);
```

`prefetch=1` helps keep one in-flight job per consumer, but **if the queue has two consumers**, two jobs still run concurrently. To serialize across the entire queue, you need **one active consumer** (or Single Active Consumer) **and sequential processing inside the consumer**.

### 6.3. Consumer Priority Is Not Message Priority

RabbitMQ supports **consumer priority**: a higher-priority consumer can be selected to receive deliveries before a lower-priority one when ready; low-priority consumers are used only when the high-priority group is blocked, e.g., when prefetch is full. This is **recipient selection priority**, not message ordering priority.

Example of registering consumer priority via arguments:

```java
Map<String, Object> args = new HashMap<>();
args.put("x-priority", 10); // Consumer priority.

channel.basicConsume(
        "lab.ordering.queue",
        false,
        "worker-primary",
        false, false,
        args,
        deliverCallback,
        cancelCallback);
```

This is an **illustrative Java Client overload**; `Map`/`HashMap` imports and real lifecycle handling are needed. Do not confuse `x-priority` on consumer registration with `basic.properties.priority` attached by the publisher to each message.

### 6.4. Even One Consumer Can Commit Out of Order

Suppose a callback receives seq 1, 2, 3 in order, then submits them to an executor:

```java
executor.submit(() -> process(event1)); // 800 ms
executor.submit(() -> process(event2)); // 100 ms
executor.submit(() -> process(event3)); // 200 ms
```

If the executor has three workers, **the commit result can be 2 → 3 → 1**. A single consumer in RabbitMQ does not automatically guarantee completion order inside the application.

### 6.5. ACK Is Not Business Order

A consumer ACK means the broker can finalize **the delivery on that queue**. In a proper application, ACK should occur **after processing succeeds or the event is confirmed to have been processed idempotently**.

However:

- ACK can occur after DB commit with network delay.
- Another consumer can ACK a later delivery first.
- If the application ACKs before commit, ACK order does not reflect correct data.
- After commit but before ACK, the connection can drop and the message is **redelivered**.

Therefore, do not use ACK order to synchronize databases or act as a "total order ledger."

## 7. Requeue and Redelivery: Where FIFO Conditions Break

RabbitMQ can return unacked messages to the ready state when:

- The consumer calls `basicNack(deliveryTag,false,true)`.
- The consumer calls `basicReject(deliveryTag,true)`.
- A channel/connection closes while unacked deliveries remain.
- Consumer/recovery configuration causes messages to be redelivered according to policy.

### 7.1. A Redelivery Lifecycle

```text
Queue has A, B, C.
Consumer A receives A but transaction hits transient error.
Consumer B receives B, C and commits quickly.
Consumer A NACKs A with requeue=true.
A is returned to the queue by the broker and can be redelivered.

Completion order: B, C, A (or another variation).
```

RabbitMQ attempts to return the message to its original position in the queue **when possible**; when multiple consumers ACK/requeue concurrently, it may be placed near the head of the queue. Even so, the **order observed by each consumer** and completion order are not guaranteed to match the initial delivery.

**Do not interpret "requeue always appends to the tail of the queue" as a universal rule** in modern RabbitMQ. The actual position depends on queue mechanisms and state.

### 7.2. The `redeliver` Flag

Java Client provides:

```java
boolean redelivered = delivery.getEnvelope().isRedeliver();
```

`redelivered=true` indicates the broker is redelivering according to AMQP mechanics, but it is **not a business processing count**. If the publisher resends the same `eventId` due to a confirm timeout, the new publish can be delivered for the first time with `redelivered=false` even though the business event was already processed.

Hence deduplication must use **`eventId`/`aggregateId`/version** and durable data, not the redelivery flag alone.

### 7.3. Immediate Requeue Can Create a Hot Loop

```java
channel.basicNack(tag, false, true); // Can redeliver almost immediately.
```

For permanent errors (malformed JSON, unsupported schema), repeatedly NACKing/requeuing can stall other messages and degrade progress. For transient errors, use **bounded retries, backoff, DLX/parking, and replay procedures**.

However, if event C **depends on** event B, moving B to a 30-second retry and immediately processing C can cause business corruption. You must choose a **gap/order resolution strategy**, not just configure a retry queue.

### 7.4. With Quorum Queues, Delivery Limit Also Applies

RabbitMQ quorum queues can configure a **delivery limit** to prevent messages from retrying forever. Current RabbitMQ documentation also recommends setting an appropriate delivery limit when managing requeue/ordering. A message exceeding the limit may be dead-lettered or dropped per configuration.

**You cannot infer from "quorum queue" that all retries always preserve strict completion order.** If consumers process in parallel, if a message goes to DLQ, or if a consumer intentionally skips a gap, business work can still finish out of order.

## 8. Message Priority: Intentionally Changing Delivery Order

In a normal queue, FIFO is the baseline expectation. A **priority queue** alters this rule to prioritize certain messages.

### 8.1. Classic Queue with `x-max-priority`

For a **classic queue** declared with priority support:

```java
Map<String, Object> args = new HashMap<>();
args.put("x-max-priority", 3);
channel.queueDeclare(
        "lab.ordering.priority.classic",
        true, false, false, args);
```

Publisher sets:

```java
AMQP.BasicProperties properties =
        new AMQP.BasicProperties.Builder()
                .messageId("evt-priority-high")
                .priority(3)
                .deliveryMode(2)
                .build();
```

While a high-priority message is still **ready**, it can be delivered ahead of a low-priority message that entered the queue earlier. However, if the low-priority message was already delivered and sits unacked at a consumer, priority **does not preempt the delivery** currently in flight.

**Performance note:** classic priority queues consume resources per priority level; RabbitMQ documentation recommends **few priority levels**, typically 2–4, rather than creating hundreds of levels.

### 8.2. Quorum Queues and Changes in RabbitMQ 4.3

According to [RabbitMQ — Priority Support](https://www.rabbitmq.com/docs/priority):

- RabbitMQ **4.3 and later** supports **32 strict priority levels 0–31** on quorum queues.
- For quorum queues, priority is supported **by default** without declaring `x-max-priority`; that argument is for classic queues.
- Priorities outside 0–31 are clamped to the bounds per broker mechanics.
- Quorum messages without a priority set are treated as **priority 4**; classic queues typically default to priority 0.
- **Quorum versions 4.0–4.2** used two priority buckets (normal/high) with proportional dispatch, **not** strict 32 levels.

This is a version-dependent detail to check when upgrading: **the same publish sequence** may be delivered differently after changing queue type or upgrading RabbitMQ.

### 8.3. Priority Can "Jump the Line"

```text
Enqueue:
  A(priority=1)
  B(priority=1)
  C(priority=3)

When all three are READY and a consumer starts receiving:
  C may be delivered before A and B.

But if A was already delivered before C appeared:
  C does not reclaim A from the consumer.
```

Quorum queues from 4.3 use strict priority, so a **continuous stream of high-priority messages** can starve low-priority ones for a very long time; when minimum capacity is needed per group, consider **separate queues per priority class** and a scheduler/quota rather than a single strict priority queue.

### 8.4. Priority Is Not Causal Order

If `order.shipped(seq=3)` has higher priority than `order.paid(seq=2)`, the queue may deliver `seq=3` before `seq=2`. That **contradicts** business logic if SHIPPING must follow PAYMENT.

**Design rule:** never use message priority as a substitute for sequence/version on events with causal dependencies. Use priority only when jumping the line is **valid for business logic**, such as urgent thumbnails versus unrelated batch thumbnails.

## 9. Single Active Consumer: Reducing Complexity for Sequential Processing

RabbitMQ supports **Single Active Consumer (SAC)** for classic and quorum queues. A queue can have multiple registered consumers for standby, but at any given time only **one active consumer** is selected by the broker to receive deliveries. If the active consumer disappears, a waiting consumer can be promoted as replacement.

### 9.1. Topology with SAC

```mermaid
flowchart LR
    P["Publisher"] --> E{"Exchange"}
    E --> Q[("Queue<br/>x-single-active-consumer=true")]
    Q -->|"only one active"| A["Consumer A<br/>ACTIVE"]
    Q -.->|"waiting for failover"| B["Consumer B<br/>STANDBY"]
    Q -.->|"waiting for failover"| C["Consumer C<br/>STANDBY"]
```

Declared via a **queue argument at queue creation time**:

```java
Map<String, Object> arguments = new HashMap<>();
arguments.put("x-single-active-consumer", true);

channel.queueDeclare(
        "lab.ordering.fifo",
        true, false, false,
        arguments);
```

**Do not change** an existing queue from SAC=false to SAC=true by redeclaring with different arguments: RabbitMQ may return `PRECONDITION_FAILED`. RabbitMQ documentation explicitly states SAC is enabled when **declaring the queue**, not as a policy that can be arbitrarily toggled at runtime.

### 9.2. SAC Does Not Automatically Guarantee Completion Order

To preserve business order with SAC, the application also needs:

1. The active consumer processes **sequentially**, not dispatching multiple jobs for the same `orderId` to a parallel worker pool.
2. Use `basicQos(1)` or an appropriate in-flight limit if a strict sequential workflow is required.
3. Commit the transaction before calling `basicAck`; do not ACK immediately after submitting a job to an executor.
4. For failover and requeue/redelivery, still **check sequence/version and duplicates**.
5. Do not use message priority to let causally dependent events bypass each other.

If the active consumer receives seq 1, 2, 3 with prefetch=10 and processes all three concurrently via an executor, SAC **only limits the number of receiving consumers**, not preventing the application from committing 3 before 1.

### 9.3. SAC Differs from Exclusive Consumer

An `exclusive` consumer restricts subscriptions differently from SAC. SAC is designed to have **standby consumers** and broker-managed failover; for quorum queues, RabbitMQ ignores the exclusive flag of `basic.consume`, so use SAC when a single active consumer mode is desired.

### 9.4. SAC When a Consumer Dies

If the active consumer dies while holding unacked messages, the broker may requeue/redeliver those deliveries when another consumer is promoted. Business state already committed before the ACK may be processed again.

**SAC is part of an ordering/availability solution, not an exactly-once business effect.** Idempotency and gap handling in the DB are still required as shown in later sections.

### 9.5. One Active Consumer Can Become a Bottleneck

If a queue has only one active consumer and each transaction takes 500 ms, actual throughput is roughly 2 jobs/second when processed sequentially, even with 10 standby consumers. To scale while preserving ordering **per aggregate**, **partition** independent aggregates across multiple queues, each with a single active consumer.

## 10. Preserving Order per `orderId`, Not Necessarily System-Wide

In many domains, a **global total order** across all orders is unnecessary. We only need:

```text
Order A: A1 → A2 → A3
Order B: B1 → B2 → B3

Valid:
  A1, B1, B2, A2, A3, B3

Invalid:
  A2 before A1 (for Order A)
  B3 before B2 (for Order B)
```

This is **per-key/aggregate ordering**. It increases concurrency across independent keys while protecting causal order within each key.

### 10.1. Fixed Partitioning by Business Key

For example, splitting into four queues:

```text
Partition count = 4

partition = stableHash(orderId) mod 4

orderId=ord-9001 → partition 2
orderId=ord-9002 → partition 0
orderId=ord-9003 → partition 2
```

The partition numbers above are **illustrative only**; actual results depend on the hash function.

```mermaid
flowchart LR
    P["Publisher + stable key routing"] --> E{"Routing / partition logic"}
    E --> Q0[("order.partition.0")]
    E --> Q1[("order.partition.1")]
    E --> Q2[("order.partition.2")]
    E --> Q3[("order.partition.3")]
    Q0 --> C0["SAC / sequential worker 0"]
    Q1 --> C1["SAC / sequential worker 1"]
    Q2 --> C2["SAC / sequential worker 2"]
    Q3 --> C3["SAC / sequential worker 3"]
```

**Condition:** all events for the **same `orderId`** must reach the **same partition** throughout the relevant period, and the publisher must emit them in proper sequence or the consumer must enforce gap checks.

### 10.2. Using a Deterministic Routing Key

With a direct exchange having four bindings:

```text
Routing key partition.0 → Queue order.partition.0
Routing key partition.1 → Queue order.partition.1
Routing key partition.2 → Queue order.partition.2
Routing key partition.3 → Queue order.partition.3
```

The publisher computes the partition from `orderId`, not `eventId` (since each event of the same order has a different ID):

```java
int partition = Math.floorMod(orderId.hashCode(), 4);
String routingKey = "partition." + partition;

channel.basicPublish(
        "lab.ordering.partitions",
        routingKey,
        true,
        properties,
        body);
```

`String.hashCode()` is stable per string content in Java, but **should not be treated as cross-language standard** for all systems. If multiple languages publish, use **an explicitly specified hash algorithm** (with test vectors) or provide the partition ID through the contract.

### 10.3. Hash Exchange Plugins and Operational Constraints

RabbitMQ has exchange mechanisms/plugins for **hash routing** when enabled in appropriate environments (such as the consistent/modulus hash exchange family). They can reduce publisher-side partitioning logic, but **do not replace** managing partition counts, migrating mappings when scaling, and checking business sequences.

If using a plugin, verify that the broker has the right plugin installed/enabled across the cluster before designing or deploying; never assume every broker has it enabled by default.

### 10.4. Changing Partition Count Requires Migration

If changing from 4 to 8 partitions via `hash(key) mod N`, **many orderIds will move to different queues**. Old events for an order might remain unprocessed in the old partition while new events arrive at the new partition.

Appropriate strategies:

- Pause/throttle publishing, drain old partitions for affected keys, then enable the new mapping.
- Use routing/epoch versions and control the cutover process.
- Include sequence validation/buffering in the DB to detect out-of-order arrivals after migration.
- Document the partition count and hash algorithm as part of the **operational contract**, not an arbitrary parameter to tweak casually.

### 10.5. "One Queue per Order" Is Usually Inefficient

Creating millions of queues for millions of `orderId`s incurs massive metadata, connection, management, and scheduling overhead. Partitioning into a **bounded** number of queues is generally more practical. Choose the partition count based on throughput, key distribution skew (hot keys), memory, and operability.

## 11. Designing an Event Contract with Sequence/Version

To process reliably amid duplicates, gaps, and out-of-order deliveries, an event should carry a **stable identifier and sequence issued by the source of truth**:

```json
{
  "eventId": "evt-order-9001-003",
  "eventType": "order.shipped.v1",
  "aggregateType": "Order",
  "aggregateId": "ord-9001",
  "sequence": 3,
  "schemaVersion": 1,
  "occurredAt": "2026-11-28T08:10:00Z",
  "payload": {
    "status": "SHIPPED"
  }
}
```

| Field | Purpose | Notes |
|---|---|---|
| `eventId` | Identifies the **same event** across retries/republishes | Do not change ID when retrying |
| `aggregateId` | Groups events that have relative ordering | Should use a durable business key |
| `sequence` | Causal order **within one aggregate** | Monotonically incremented by authoritative data source |
| `schemaVersion` | Identifies decode/validation contract | Not equivalent to business sequence |
| `occurredAt` | Tracing, audit, timeline | Clocks across instances may skew |
| `payload.status` | Application data | State transitions must be validated |

**Do not use** `deliveryTag`, publish confirm sequence numbers, or client timestamps in place of `aggregate.sequence`.

### 11.1. How Is the Sequence Assigned at the Source?

One approach uses optimistic locking in the Order Service database:

```sql
UPDATE orders
SET version = version + 1,
    status = :next_status
WHERE order_id = :order_id
  AND version = :expected_version;
```

If 1 row is updated, the corresponding event has `sequence=expected_version+1`. If 0 rows are updated, the transaction must handle the conflict/re-read state; **do not increment sequence numbers in memory and publish concurrently**.

In the same transaction, store the event in a **transactional outbox**; workers publish in aggregate sequence order, and consumers still verify the sequence.

### 11.2. Sequence Does Not Need to Be Globally Contiguous

`orderId=ord-9001` can receive sequences 1, 2, 3. `ord-9002` has sequences 1, 2. A shared `seq=1..N` across all orders is unnecessary. Issuing a global sequence typically introduces coordination/bottlenecks not required by business logic.

## 12. Three Strategies When Events Arrive Out of Order

### 12.1. Strategy A — Process Sequentially per Key, Do Not Skip Ahead

For events with strict causal dependencies:

```text
expectedSeq(orderId) = 2
Receive seq=2 → apply, commit, expectedSeq=3
Receive seq=3 → apply, commit, expectedSeq=4
```

If seq=3 arrives before seq=2, the consumer **does not apply seq=3 yet**. It must hold it in a durable waiting state or follow an appropriate retry policy. This is a good choice for non-commutative state transitions (charging money, canceling orders, issuing invoices).

### 12.2. Strategy B — Versioned Snapshot, Take the Latest Version

If each event is a **full snapshot of the current state**, for example:

```json
{
  "aggregateId": "product-01",
  "version": 15,
  "name": "Product X",
  "priceVnd": 125000
}
```

The consumer can apply **higher versions** and discard stale snapshots:

```sql
INSERT INTO product_projections (product_id, version, name, price_vnd)
VALUES (:product_id, :version, :name, :price_vnd)
ON CONFLICT (product_id) DO UPDATE
SET version = EXCLUDED.version,
    name = EXCLUDED.name,
    price_vnd = EXCLUDED.price_vnd
WHERE product_projections.version < EXCLUDED.version;
```

If version 15 arrives before version 14, version 14 can be **safely skipped only if version 15 contains the complete required state**. Do not apply this logic to deltas such as "decrement stock by 1" or "charge an additional 50,000 VND," because skipping seq=14 would lose a required change.

### 12.3. Strategy C — Durable Buffer / Gap Detection

If every delta must be processed in sequence order, yet deliveries may arrive out of order:

```text
DB lastAppliedSeq(orderId)=1
Receive seq=3 → store PENDING(seq=3), ACK after durable save
Receive seq=2 → apply seq=2
Read PENDING(seq=3) → apply seq=3
DB lastAppliedSeq=3
```

**ACKing seq=3 after durable buffering does not mean seq=3's business effect has been applied.** Responsibility for storage/recovery has shifted to the application's **pending event store**. Gap monitoring, drain workers, retries, and SLAs are required.

If seq=3 is only kept in **RAM** before ACKing, a process crash will lose the event. Buffering for early ACK is safe only when backed by **durable storage, transactions, and a replay/reapply mechanism**.

### 12.4. Decision Table

| Scenario | Recommended Choice |
|---|---|
| Order state transitions, every seq required | Per-key sequential + gap buffer or properly blocking retry |
| Full-state snapshot updating search index | Versioned upsert, ignore older snapshots |
| Send email once per event | Dedupe by event ID; total order may not be needed |
| Audit events needing full history | Event log/stream + sequence/offset and retention |
| Many independent orders needing scale | Hash partition by aggregate + SAC/sequential per partition |
| Prioritizing independent jobs with no causal dependencies | Priority queue or SLA-tiered queues |

**Do not apply a single policy to all events.** Distinguish **deltas requiring every step**, **overwritable snapshots**, **idempotent side effects**, and **independent events** before designing queues.

## 13. Java Client Lab — Same Publish Order, Two Queues Complete Differently

This lab publishes **12 ordered events** on **one channel** to a direct exchange. Both queues receive the same sequence:

- `lab.ordering.fifo`: configured with **Single Active Consumer**, running with `prefetch=1` and one sequential processing callback.
- `lab.ordering.concurrent`: standard queue with **two competing consumers** on two independent channels/connections, processing at different speeds.

```mermaid
flowchart LR
    P["Publisher<br/>seq 1..12 single channel"] --> E{"Direct exchange<br/>order.changed"}
    E --> F[("lab.ordering.fifo<br/>SAC")]
    E --> C[("lab.ordering.concurrent")]
    F --> FW["FIFO worker<br/>prefetch=1"]
    C --> A["Consumer A"]
    C --> B["Consumer B"]
    A --> L["Completion logs"]
    B --> L
    FW --> L
```

**Expected takeaway:** both queues can enqueue in order 1..12, yet workers on the `concurrent` queue can complete out of order due to multiple consumers. This is a **behavior-observation** lab, not a guarantee that one specific scheduling interleaving will appear on every run.

### 13.1. Lab Environment

- Java 17+, dependencies `com.rabbitmq:amqp-client` and `com.fasterxml.jackson.core:jackson-databind`.
- RabbitMQ at `localhost:5672`, vhost `rabbitmq_lab`.
- Account `lab_student` granted appropriate permissions on `lab.ordering.*` resources.
- Password read from the `RABBITMQ_PASSWORD` environment variable; do not commit passwords to the repository.
- Use only an **isolated lab vhost**; do not purge/delete production queues.

The lab creates queues with `queueDeclare`. If a queue with the same name already exists with non-equivalent arguments, RabbitMQ may report `PRECONDITION_FAILED`; use **new lab names** or a migration plan rather than arbitrarily deleting data.

### 13.2. Publisher: Create Topology and Send seq 1..12

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.atomic.AtomicInteger;

public class OrderingLabPublisher {
    private static final String EXCHANGE = "lab.ordering.events";
    private static final String KEY = "order.changed";

    public static void main(String[] args) throws Exception {
        String password = System.getenv("RABBITMQ_PASSWORD");
        if (password == null || password.isBlank()) {
            throw new IllegalStateException("Missing RABBITMQ_PASSWORD");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setVirtualHost("rabbitmq_lab");
        factory.setUsername("lab_student");
        factory.setPassword(password);
        factory.setRequestedHeartbeat(20);

        try (Connection conn = factory.newConnection();
             Channel channel = conn.createChannel()) {
            channel.exchangeDeclare(
                    EXCHANGE, BuiltinExchangeType.DIRECT, true);
            channel.exchangeDeclare(
                    "lab.ordering.dlx", BuiltinExchangeType.DIRECT, true);

            Map<String, Object> fifoArgs = new HashMap<>();
            fifoArgs.put("x-single-active-consumer", true);
            fifoArgs.put("x-dead-letter-exchange", "lab.ordering.dlx");
            fifoArgs.put("x-dead-letter-routing-key", "invalid");

            Map<String, Object> concurrentArgs = new HashMap<>();
            concurrentArgs.put(
                    "x-dead-letter-exchange", "lab.ordering.dlx");
            concurrentArgs.put(
                    "x-dead-letter-routing-key", "invalid");

            channel.queueDeclare(
                    "lab.ordering.fifo", true, false, false, fifoArgs);
            channel.queueDeclare(
                    "lab.ordering.concurrent",
                    true, false, false, concurrentArgs);
            channel.queueDeclare(
                    "lab.ordering.parking", true, false, false, null);

            channel.queueBind(
                    "lab.ordering.fifo", EXCHANGE, KEY);
            channel.queueBind(
                    "lab.ordering.concurrent", EXCHANGE, KEY);
            channel.queueBind(
                    "lab.ordering.parking", "lab.ordering.dlx", "invalid");

            AtomicInteger returned = new AtomicInteger();
            channel.addReturnListener(
                    (code, reason, exchange, routingKey,
                     props, body) -> {
                        returned.incrementAndGet();
                        System.err.printf(
                                "UNROUTABLE code=%d key=%s reason=%s%n",
                                code, routingKey, reason);
                    });

            channel.confirmSelect();

            String runId = java.util.UUID.randomUUID().toString();
            for (int seq = 1; seq <= 12; seq++) {
                String eventId = runId + "-seq-" + seq;
                String json = """
                        {"eventId":"%s","aggregateId":"ord-lab-9001",
                         "sequence":%d,"schemaVersion":1}
                        """.formatted(eventId, seq);

                AMQP.BasicProperties props =
                        new AMQP.BasicProperties.Builder()
                                .messageId(eventId)
                                .contentType("application/json")
                                .contentEncoding("utf-8")
                                .deliveryMode(2)
                                .build();

                channel.basicPublish(
                        EXCHANGE, KEY, true,
                        props, json.getBytes(StandardCharsets.UTF_8));
            }

            channel.waitForConfirmsOrDie(10_000);
            if (returned.get() > 0) {
                throw new IllegalStateException(
                        "Some messages were unroutable");
            }
            System.out.println(
                    "12 publishes broker-confirmed; runId=" + runId);
        }
    }
}
```

**Key points:**

1. All 12 messages use **the same publish channel** and are sent sequentially.
2. Both queues receive the same routing key; each queue has its own **enqueue order** 1..12.
3. `x-single-active-consumer=true` is declared only for the FIFO queue; it does not duplicate messages.
4. The parking queue receives rejected messages via DLX **if routing works**; rejecting with `requeue=false` does not make failed work recoverable outside that policy.
5. The publisher enables **confirm mode** and `mandatory=true`; that is a broker-boundary signal, **not business completion order**.
6. `runId` separates lab runs for observation; in production, **retrying the same event does not generate a new eventId**.

### 13.3. Consumer: Choose `fifo` or `concurrent` Mode

The following program has two modes:

- `fifo`: one consumer on a SAC-enabled queue, `prefetch=1`.
- `concurrent`: two independent consumers reading the same normal queue, each with `prefetch=1`.

It logs **start and completion timestamps** to reveal the different orders.

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.Delivery;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public class OrderingLabConsumer {
    private static final ObjectMapper MAPPER = new ObjectMapper();

    public static void main(String[] args) throws Exception {
        String mode = args.length == 0 ? "fifo" : args[0];
        if (!mode.equals("fifo") && !mode.equals("concurrent")) {
            throw new IllegalArgumentException(
                    "Usage: OrderingLabConsumer fifo|concurrent");
        }

        String password = System.getenv("RABBITMQ_PASSWORD");
        if (password == null || password.isBlank()) {
            throw new IllegalStateException("Missing RABBITMQ_PASSWORD");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setVirtualHost("rabbitmq_lab");
        factory.setUsername("lab_student");
        factory.setPassword(password);

        CountDownLatch done = new CountDownLatch(12);
        if (mode.equals("fifo")) {
            runFifo(factory, done);
        } else {
            runConcurrent(factory, done);
        }
    }

    private static void runFifo(
            ConnectionFactory factory, CountDownLatch done)
            throws Exception {
        try (Connection conn = factory.newConnection();
             Channel channel = conn.createChannel()) {

            channel.basicQos(1);
            String consumerTag = channel.basicConsume(
                    "lab.ordering.fifo", false,
                    (tag, delivery) -> handle(
                            "FIFO", channel, delivery, done),
                    tag -> System.err.println("Cancelled " + tag));

            boolean completed = done.await(90, TimeUnit.SECONDS);
            System.out.println("FIFO lab completed=" + completed);
            if (channel.isOpen()) {
                channel.basicCancel(consumerTag);
            }
        }
    }

    private static void runConcurrent(
            ConnectionFactory factory, CountDownLatch done)
            throws Exception {

        // Two separate connections so callbacks can process concurrently.
        try (Connection connA = factory.newConnection();
             Connection connB = factory.newConnection();
             Channel channelA = connA.createChannel();
             Channel channelB = connB.createChannel()) {

            channelA.basicQos(1);
            channelB.basicQos(1);

            String consumerA = channelA.basicConsume(
                    "lab.ordering.concurrent", false,
                    (tag, delivery) -> handle(
                            "WORKER-A", channelA, delivery, done),
                    tag -> System.err.println("A cancelled " + tag));

            String consumerB = channelB.basicConsume(
                    "lab.ordering.concurrent", false,
                    (tag, delivery) -> handle(
                            "WORKER-B", channelB, delivery, done),
                    tag -> System.err.println("B cancelled " + tag));

            boolean completed = done.await(90, TimeUnit.SECONDS);
            System.out.println("Concurrent lab completed=" + completed);
            if (channelA.isOpen()) channelA.basicCancel(consumerA);
            if (channelB.isOpen()) channelB.basicCancel(consumerB);
        }
    }

    private static void handle(
            String worker, Channel channel, Delivery delivery,
            CountDownLatch done) throws java.io.IOException {

        long tag = delivery.getEnvelope().getDeliveryTag();
        JsonNode json = MAPPER.readTree(delivery.getBody());
        if (json == null
                || !json.path("sequence").isIntegralNumber()
                || !json.path("sequence").canConvertToInt()
                || !json.path("eventId").isTextual()) {
            // Lab only: send malformed message to parking via DLX.
            channel.basicReject(tag, false);
            done.countDown();
            return;
        }

        int seq = json.path("sequence").intValue();
        System.out.printf(
                "START  %-8s seq=%02d tag=%d redeliver=%s%n",
                worker, seq, tag, delivery.getEnvelope().isRedeliver());

        try {
            // Make seq=1 slow so seq=2 can be observed completing earlier.
            Thread.sleep(seq == 1 ? 2_500 : 120);
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            // Do not ACK unfinished work.
            return;
        }

        // Lab simulates completion by sleeping/logging.
        // Production: transaction/idempotency must commit before ACK.
        System.out.printf(
                "COMMIT %-8s seq=%02d%n", worker, seq);
        channel.basicAck(tag, false);
        done.countDown();
    }
}
```

**Example scope:** here the word `COMMIT` in logs **only simulates completion**; the program does not write to a database. Do not apply directly to production payments/invoices. If adding real transactions, you must include retries, idempotency, shutdown handling, and sequence control.

### 13.4. Execution and Observation Procedure

1. Run `OrderingLabPublisher` **while no other lab consumers are running**, so both queues receive the same 12 events.
2. Run `OrderingLabConsumer fifo`, observing `START` and `COMMIT` logs for seq 1..12.
3. Run `OrderingLabConsumer concurrent`, observing how the two workers split deliveries and their `COMMIT` timestamps.
4. Compare **enqueue order from the single publish channel** with the **completion timeline** on the two queues.
5. To retry, you can publish a new `runId`; note that unprocessed messages from previous runs may still exist.

In the `fifo` lab with one worker and prefetch=1, sequential completion 1..12 is expected when there are no errors. In the `concurrent` lab, because seq 1 is intentionally slow and there are two consumers, seq 2 or later sequences **may finish before seq 1**. Exact outcomes depend on the scheduler and when the two subscriptions start.

### 13.5. One Queue, Multiple Consumers Does Not Create Copies

`lab.ordering.concurrent` has two consumers. Each message in this queue is delivered to **one** consumer during normal delivery; workers A and B do not each receive 12 events.

If a delivery is NACKed or a channel dies, it may be redelivered to another consumer. **Duplicate receipt due to redelivery** differs from **multi-queue pub/sub**; these two scenarios must not be conflated when evaluating ordering.

### 13.6. Observing via CLI

Assuming the lab RabbitMQ runs in container `rabbitmq-lab`:

```powershell
docker exec rabbitmq-lab rabbitmqctl list_exchanges -p rabbitmq_lab name type
docker exec rabbitmq-lab rabbitmqctl list_bindings -p rabbitmq_lab source_name destination_name routing_key
docker exec rabbitmq-lab rabbitmqctl list_queues -p rabbitmq_lab name type consumers messages_ready messages_unacknowledged
docker exec rabbitmq-lab rabbitmqctl list_consumers -p rabbitmq_lab
```

The CLI shows queues, bindings, consumer counts, and ready/unacked counts. It **does not automatically record business transaction completion order**; you must combine it with logs containing `eventId`, `aggregateId`, `sequence`, and transaction/DB traces.

### 13.7. Do Not Use `basic.get` to "Prove Strict FIFO"

RabbitMQ recommends avoiding `basic.get` polling when preserving ordering with queue/SAC models. Polling and retry/cancellation behavior can alter how deliveries are observed; use `basic.consume` and a sequential processing pipeline to test ordering in the lab.

## 14. Spring AMQP — Sequential Listeners and Parallel Listeners

With Spring Boot and `spring-boot-starter-amqp`, `@RabbitListener` is managed by a listener container. **Container concurrency** determines the number of consumer subscriptions, while **prefetch** determines the number of outstanding deliveries per consumer. Both attributes affect whether multiple transactions can run concurrently.

### 14.1. Sequential Factory for Queues Requiring Ordering

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class OrderingListenerFactoryConfig {
    @Bean
    SimpleRabbitListenerContainerFactory orderedFactory(
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.MANUAL);
        factory.setPrefetchCount(1);
        factory.setConcurrentConsumers(1);
        factory.setMaxConcurrentConsumers(1);
        return factory;
    }

    @Bean
    SimpleRabbitListenerContainerFactory parallelFactory(
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.MANUAL);
        factory.setPrefetchCount(8);
        factory.setConcurrentConsumers(2);
        factory.setMaxConcurrentConsumers(4);
        return factory;
    }
}
```

| Factory | Consumer Count | Prefetch per Consumer | Suitable For |
|---|---:|---:|---|
| `orderedFactory` | 1 | 1 | A queue/partition requiring sequential processing |
| `parallelFactory` | 2–4 | 8 | Independent work not requiring FIFO commit |

**Do not misunderstand:** `orderedFactory` limits consumers to one **within a single Spring instance**. If multiple instances run against the same queue without SAC enabled, there are still **multiple competing consumers**. To guarantee a single active consumer **across multiple instances on a queue**, use a queue with `x-single-active-consumer=true` or an equivalent coordination mechanism.

### 14.2. Spring Topology: Dedicated SAC Queue

```java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class OrderingSpringTopology {
    @Bean
    Declarables orderingLabTopology() {
        DirectExchange commands =
                new DirectExchange("lab.ordering.spring.commands", true, false);
        Queue ordered = QueueBuilder
                .durable("lab.ordering.spring.ordered")
                .withArgument("x-single-active-consumer", true)
                .build();
        Queue parallel = QueueBuilder
                .durable("lab.ordering.spring.parallel").build();

        return new Declarables(
                commands, ordered, parallel,
                BindingBuilder.bind(ordered)
                        .to(commands).with("order.changed"),
                BindingBuilder.bind(parallel)
                        .to(commands).with("order.changed")
        );
    }
}
```

This example uses Spring queue names **different from the Java lab** to avoid redeclaring with conflicting optional arguments. **Remember:** these queues do not yet configure DLX/parking; if code rejects with `requeue=false`, messages may be discarded. In production, configure DLX, retries, and retention/policies before deployment.

### 14.3. Using a MANUAL Listener

```java
import com.rabbitmq.client.Channel;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class OrderedSpringListener {
    private final OrderProjectionService service;
    private final OrderEventParser parser;

    OrderedSpringListener(
            OrderProjectionService service, OrderEventParser parser) {
        this.service = service;
        this.parser = parser;
    }

    @RabbitListener(
            queues = "lab.ordering.spring.ordered",
            containerFactory = "orderedFactory")
    public void ordered(Message message, Channel channel) throws Exception {
        long tag = message.getMessageProperties().getDeliveryTag();
        OrderChanged event = parser.parse(message);

        // Same transaction: apply, dedupe, or buffer on gap.
        // Service must return after COMMIT.
        OrderProjectionService.Outcome outcome =
                service.accept(event);

        // ACK success if APPLIED/DUPLICATE
        // or safely PERSISTED event into pending buffer.
        channel.basicAck(tag, false);
        System.out.printf(
                "ACK event=%s seq=%d outcome=%s%n",
                event.eventId(), event.sequence(), outcome);
    }
}
```

**This listener uses `OrderChanged`, `OrderEventParser`, and `OrderProjectionService` defined immediately below.** On parse/transaction errors, the method throws an exception and **does not ACK beforehand**; the container must have an appropriate error handler/retry/parking setup rather than leaving messages unacked or endlessly hot-requeuing.

### 14.4. DDL: Projection and Pending Buffer

Using PostgreSQL as an example. The `order_projection` table tracks the applied sequence; `pending_order_events` durably stores events arriving earlier than their predecessor:

```sql
CREATE TABLE order_projection (
    order_id VARCHAR(120) PRIMARY KEY,
    last_sequence BIGINT NOT NULL DEFAULT 0,
    current_status VARCHAR(40) NOT NULL DEFAULT 'UNKNOWN'
);

CREATE TABLE pending_order_events (
    order_id VARCHAR(120) NOT NULL,
    sequence BIGINT NOT NULL,
    event_id VARCHAR(160) NOT NULL,
    new_status VARCHAR(40) NOT NULL,
    PRIMARY KEY (order_id, sequence),
    UNIQUE (event_id)
);
```

**Lab contract assumptions:**

- `sequence` is a positive integer starting from 1 with **no skipped steps** for each `orderId`.
- The payload represents a simple status change, not a payment command.
- The data source guarantees one `(orderId,sequence)` has **only one canonical content**; if two different payloads share a sequence, report a conflict rather than overwriting arbitrarily.
- Valid states and real state-transition rules must be additionally validated in production.

### 14.5. DTO and Parser

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.amqp.core.Message;
import org.springframework.stereotype.Component;

record OrderChanged(
        String eventId, String orderId, long sequence, String status) {}

@Component
class OrderEventParser {
    private final ObjectMapper mapper;

    OrderEventParser(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    OrderChanged parse(Message message) {
        if (!"application/json".equals(
                message.getMessageProperties().getContentType())) {
            throw new IllegalArgumentException("Expected JSON");
        }
        byte[] body = message.getBody();
        if (body.length == 0 || body.length > 64 * 1024) {
            throw new IllegalArgumentException("Invalid body length");
        }

        JsonNode json;
        try {
            json = mapper.readTree(body);
        } catch (JsonProcessingException ex) {
            throw new IllegalArgumentException("Malformed JSON", ex);
        }

        if (json == null || !json.isObject()
                || !json.path("eventId").isTextual()
                || json.path("eventId").asText().isBlank()
                || !json.path("aggregateId").isTextual()
                || json.path("aggregateId").asText().isBlank()
                || !json.path("sequence").isIntegralNumber()
                || !json.path("sequence").canConvertToLong()
                || json.path("sequence").longValue() <= 0
                || !json.path("schemaVersion").isIntegralNumber()
                || !json.path("schemaVersion").canConvertToInt()
                || json.path("schemaVersion").intValue() != 1
                || !json.path("payload").isObject()
                || !json.path("payload").path("status").isTextual()
                || json.path("payload").path("status").asText().isBlank()) {
            throw new IllegalArgumentException("Invalid contract");
        }

        return new OrderChanged(
                json.path("eventId").asText(),
                json.path("aggregateId").asText(),
                json.path("sequence").longValue(),
                json.path("payload").path("status").asText());
    }
}
```

**Do not parse `sequence` by loosely casting arbitrary strings to numbers.** For data controlling causal relationships, validate types, value ranges, schema version, and allowed status values.

### 14.6. Transaction: Apply in Order, Buffer Gaps, and Drain Contiguous Events

```java
import java.util.List;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class OrderProjectionService {
    enum Outcome { APPLIED, DUPLICATE_OR_OLD, BUFFERED }

    private final JdbcTemplate jdbc;

    OrderProjectionService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public Outcome accept(OrderChanged event) {
        // Create placeholder row if this is the first time seeing orderId.
        jdbc.update(
                """
                INSERT INTO order_projection
                    (order_id, last_sequence, current_status)
                VALUES (?, 0, 'UNKNOWN')
                ON CONFLICT (order_id) DO NOTHING
                """, event.orderId());

        // Serialize all events for the same orderId via row-level lock.
        long last = jdbc.queryForObject(
                """
                SELECT last_sequence FROM order_projection
                WHERE order_id = ? FOR UPDATE
                """, Long.class, event.orderId());

        if (event.sequence() <= last) {
            // Already applied an equal or newer version.
            // Production should audit if same seq has conflicting payload.
            return Outcome.DUPLICATE_OR_OLD;
        }

        if (event.sequence() > last + 1) {
            // Gap: cannot apply yet. Save DURABLY before ACKing.
            int inserted = jdbc.update(
                    """
                    INSERT INTO pending_order_events
                        (order_id, sequence, event_id, new_status)
                    VALUES (?, ?, ?, ?)
                    ON CONFLICT (order_id, sequence) DO NOTHING
                    """,
                    event.orderId(), event.sequence(),
                    event.eventId(), event.status());

            if (inserted == 0) {
                // If same seq is already pending, verify
                // it is the same event, not hiding a conflict.
                String existing = jdbc.queryForObject(
                        """
                        SELECT event_id FROM pending_order_events
                        WHERE order_id = ? AND sequence = ?
                        """, String.class,
                        event.orderId(), event.sequence());
                if (!event.eventId().equals(existing)) {
                    throw new IllegalStateException(
                            "Conflicting event for same sequence");
                }
            }
            return Outcome.BUFFERED;
        }

        // Exact next expected sequence.
        applyOne(event.orderId(), event.sequence(), event.status());
        long applied = event.sequence();

        // Continue processing consecutive pending events after the gap.
        while (true) {
            long expected = applied + 1;
            List<Pending> found = jdbc.query(
                    """
                    SELECT sequence, new_status
                    FROM pending_order_events
                    WHERE order_id = ? AND sequence = ?
                    FOR UPDATE
                    """,
                    (rs, rowNum) -> new Pending(
                            rs.getLong("sequence"),
                            rs.getString("new_status")),
                    event.orderId(), expected);

            if (found.isEmpty()) break;

            Pending next = found.get(0);
            applyOne(
                    event.orderId(), next.sequence(), next.status());
            jdbc.update(
                    """
                    DELETE FROM pending_order_events
                    WHERE order_id = ? AND sequence = ?
                    """, event.orderId(), expected);
            applied = expected;
        }

        return Outcome.APPLIED;
    }

    private void applyOne(String orderId, long seq, String status) {
        jdbc.update(
                """
                UPDATE order_projection
                SET last_sequence = ?, current_status = ?
                WHERE order_id = ?
                """, seq, status, orderId);
    }

    record Pending(long sequence, String status) {}
}
```

This is an **educational pattern** highlighting three boundaries:

1. **Row lock** prevents two instances processing the same `orderId` from updating the projection concurrently out of order.
2. `sequence > last+1` is **written to the pending table within the same DB transaction**, after which the listener ACKs the RabbitMQ message; business state is not yet applied.
3. When the missing sequence arrives, the transaction applies it and **drains consecutive pending events**, committing before ACKing the new delivery.

**Observed example:**

```text
Receive seq=1 → apply 1, commit, ACK
Receive seq=3 → pending(3), commit buffer, ACK
Receive seq=2 → apply 2, drain pending(3), commit, ACK

Final projection: last_sequence=3, status from event seq=3
Pending: empty
```

**Not included:** full payload verification for duplicate event IDs, state transition validation (`PAID` before `SHIPPED`), pending/gap timeout limits, an outbox emitting post-projection events, error handler retries, and pending sweep recovery after restarts. In production, if sequence 2 **never arrives**, seq 3 remains stuck in pending: **alerts, reconciliation/backfill, and a gap-handling policy** are needed, not just ACK and forget.

### 14.7. Why Must the Transaction Live in Another Bean?

With Spring `@Transactional`, calls through a Spring proxy normally require invoking the method **from another bean**. Calling `this.accept(...)` via self-invocation inside the same service may prevent the transaction from being applied as expected.

In this example, `OrderedSpringListener` is a separate bean calling `OrderProjectionService.accept`, so the commit point occurs before the listener method reaches `basicAck`.

### 14.8. Case Where ACK Is Lost After Commit

```text
Event seq=2 applied, DB COMMIT
   ↓
Consumer sends basic.ack(tag=42) but connection drops
   ↓
Broker redelivers same event seq=2 with new delivery tag
   ↓
Service sees seq ≤ last_sequence, does not apply a second time
   ↓
ACK new delivery after transaction
```

**Do not use delivery tag as the deduplication key.** Delivery tags are channel-scoped; an event may be redelivered by the broker with a different tag, or republished by the publisher with the same event ID on confirm timeout.

### 14.9. Spring Boot and Publisher Configuration

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: rabbitmq_lab
    username: lab_student
    password: ${RABBITMQ_PASSWORD}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

**When using `orderedFactory`, prefetch/ACK settings on the factory take effect for that listener.** If using an auto-configured listener container instead of an explicit bean, `spring.rabbitmq.listener.simple.*` properties apply. Do not leave conflicting configuration in two places without knowing which factory is active.

A publisher using `RabbitTemplate` can send events to `lab.ordering.spring.commands` with routing key `order.changed` and `CorrelationData(eventId)`. **Publisher confirm** here proves the broker handled the publish per its semantics, **not DB commit order**; business ordering is still enforced by aggregate sequence/transaction.

## 15. Operations: Monitoring the Four Ordering Milestones

In production, observing queue depth and consumer count alone is **insufficient** to verify business ordering. Monitor all four milestones using **event ID, aggregate ID, and sequence**, while avoiding logging sensitive data.

### 15.1. Structured Logging

Example of a message receipt log:

```json
{
  "service": "order-projection",
  "stage": "DELIVERED",
  "queue": "lab.ordering.spring.ordered",
  "eventId": "evt-order-9001-003",
  "aggregateId": "ord-9001",
  "sequence": 3,
  "deliveryTag": 42,
  "redelivered": false,
  "receivedAt": "2026-11-28T08:10:02Z"
}
```

Post-transaction log:

```json
{
  "service": "order-projection",
  "stage": "BUSINESS_COMMITTED",
  "eventId": "evt-order-9001-003",
  "aggregateId": "ord-9001",
  "sequence": 3,
  "outcome": "BUFFERED",
  "lastAppliedSequence": 1,
  "pendingGap": [2]
}
```

Here outcome `BUFFERED` **does not mean** seq 3 has been applied. It only means the pending record was committed in a transaction, ready for the replay/drain mechanism after seq 2 arrives.

### 15.2. Metrics That Actually Help

| Metric | How to Interpret | Risk It Indicates |
|---|---|---|
| `messages_ready` | Messages waiting in the queue | Producer faster than consumer, or consumer down |
| `messages_unacknowledged` | Messages delivered but not yet ACKed | Slow transactions, high prefetch, stuck callbacks |
| Deliver/ack rates | Delivery and acknowledgement rates | Backlog and consumption capacity |
| Redelivery rate | Messages redelivered | Failover, lost ACK, retry loops |
| Consumer count/active flag | Registered consumers; who is active under SAC | SAC failover, unexpected multiple active consumers |
| Last sequence applied per `aggregateId` | Business projection progress | Whether gaps or stale updates exist |
| Pending events/gap age | Early-arriving events still waiting | Missing predecessor or failed outbox publish |
| Out-of-order arrival rate | Rate of receiving seq > expected | Multi-publisher/retry/partition mapping |
| Duplicate suppression rate | Previously processed old events received again | Lost ACK or producer republish |
| Business commit latency | DB commit duration | Lock contention, downstream bottleneck |
| Publisher confirm/return rates | Broker acceptance/routing status | Missing bindings, slow broker, failed publishes |
| Priority distribution | Message counts at each priority | Low-priority starvation, SLA changes |

**Distinguish carefully:** a queue with `ready=0` does not prove nothing was published; consumers may have received/ACKed. Conversely, an ACKed event does not prove business state was applied if the application **handed responsibility off to a pending store** as in the Section 14 pattern.

### 15.3. RabbitMQ CLI Commands in the Lab

Assuming the RabbitMQ container is named `rabbitmq-lab`, vhost `rabbitmq_lab`:

```powershell
docker exec rabbitmq-lab rabbitmqctl list_exchanges -p rabbitmq_lab name type durable
docker exec rabbitmq-lab rabbitmqctl list_bindings -p rabbitmq_lab source_name destination_name routing_key
docker exec rabbitmq-lab rabbitmqctl list_queues -p rabbitmq_lab name type consumers messages_ready messages_unacknowledged
docker exec rabbitmq-lab rabbitmqctl list_consumers -p rabbitmq_lab
```

To see the active consumer under SAC, use the **RabbitMQ Management UI/API** or the consumer `active` field in CLI on supported versions. These admin commands require appropriate permissions; **do not grant consumer users cluster-wide admin rights** just to inspect status.

### 15.4. Cross-Service Tracing

An end-to-end trace should link:

```text
Order DB commit + outbox insert
    ↓ eventId/aggregateId/sequence
Publisher basic.publish
    ↓ publisher sequence number (per channel only)
Broker publisher confirm / basic.return
    ↓ queue enqueue / deliver
Consumer deliveryTag (per channel only)
    ↓ parse / duplicate check / gap detection
DB business commit / BUFFERED
    ↓
Consumer basic.ack / retry / dead-letter
```

**Do not use** publish sequence numbers or delivery tags in place of `eventId`, as they are bound to a channel and change upon reconnect.

### 15.5. Observing Failover

With a SAC queue, when the active consumer dies, a standby may be promoted. During failover:

- Unacked messages may be redelivered.
- The delivery sequence observed by the new worker may include events partially processed earlier.
- Do not use callback timestamps as the source of truth for sequence.
- Check DB `last_sequence` and the pending buffer before applying, rather than "resuming at the next message" using an in-memory variable.

## 16. Ordering Test Matrix

| ID | Scenario | Expected Result and Verification Needed |
|---|---|---|
| T1 | One publisher channel sends A→B→C to a normal queue | Enqueue order is A→B→C per RabbitMQ FIFO |
| T2 | One publisher channel routes A→B to two queues | Each queue enqueues A before B, but consume/commit are independent |
| T3 | Two publisher channels send two different sequences | Sequences may interleave in the queue; no global total order |
| T4 | Message B does not match Billing's binding | Billing receives only matched messages; do not assume B was enqueued |
| T5 | One consumer, prefetch=1, synchronous processing | Initial delivery and completion are typically sequential without errors/priority |
| T6 | Two consumers, each prefetch=1 | Broker may deliver A/B to different workers; completion may invert |
| T7 | One consumer dispatching to a multi-thread executor | Completion may invert even though callbacks receive FIFO |
| T8 | Consumer A holds A long, B processes B quickly | B may commit before A |
| T9 | A is NACKed with requeue=true | A may redeliver; completion is no longer guaranteed FIFO |
| T10 | A commits, ACK is lost | A may redeliver; idempotency prevents duplicate side effects |
| T11 | `redelivered=false` but eventId already processed | Producer may have republished; do not rely on redeliver flag |
| T12 | Classic priority queue with ready low A then high B | B may be delivered before A |
| T13 | Low A already delivered, then high B enqueued | Priority does not revoke A from the consumer |
| T14 | Quorum queue RabbitMQ 4.3 with high/low priority | Strict priority 0–31, possible low-priority starvation |
| T15 | Quorum queue RabbitMQ 4.0–4.2 | Priority lacks 4.3's strict 32 levels |
| T16 | SAC queue with two registered consumers | One active, one standby; failover can occur |
| T17 | SAC where callback spawns multiple async jobs | Cannot infer DB commit FIFO from SAC |
| T18 | Queue with one active consumer prefetch=1 | Limits delivery concurrency; still test retries/failures |
| T19 | Two different orderIds hashed to partitions | Independent keys can be processed concurrently |
| T20 | Changing partition count 4→8 with existing backlog | Risk of same orderId traversing two queues; migration required |
| T21 | Projection receives seq=3 while last=1 | Durably buffer seq=3, ACK after buffer commit if policy allows |
| T22 | Projection subsequently receives seq=2 | Apply seq=2 then drain seq=3, last=3 |
| T23 | Projection re-receives seq=2 after last=3 | Skip old side effect per version/contract, ACK new delivery |
| T24 | Two events with different IDs, same aggregate and sequence, conflicting payloads | Must detect conflict/audit; do not silently overwrite |
| T25 | Full-state snapshot version 15 arrives before 14 | Can upsert 15 and skip 14 if contract is a complete snapshot |
| T26 | Delta "decrement stock 1" version 15 arrives before 14 | Do not skip 14 just because it is older; ensure all deltas apply |
| T27 | Outbox publishes seq=3 before seq=2 | Consumer detects gap, does not apply invalid state |
| T28 | Two Spring instances each concurrency=1 on same queue, no SAC | Two total consumers; single active not guaranteed |
| T29 | SAC + quorum + redelivery | Must manage delivery limit/requeue and verify business sequence |
| T30 | Pending buffer waits too long without predecessor seq | Alert, reconcile/backfill, and bound pending; do not treat ACK as business complete |

**Practice crash/requeue/priority cases in a dedicated lab environment.** Never accidentally ACK financial messages, delete queues containing real data, or intentionally cause a production cluster to lose quorum.

## 17. Practice Exercises with Answers

### Exercise 1 — Four Different Orders

A publisher sends A→B→C on one channel. The queue enqueues A→B→C. Two consumers receive:

```text
Consumer 1: A (800 ms), C (100 ms)
Consumer 2: B (100 ms)
```

**Question:** Can B finish before A? Does that prove RabbitMQ violated FIFO?

**Answer:** Yes, B can commit before A because it is processed on a different worker. It does not prove queue enqueue or dequeue ordering was wrong.

### Exercise 2 — Multiple Publisher Channels

Publisher P1 emits A1, A2 on Channel A; publisher P2 emits B1, B2 on Channel B. The two publishers are independent.

**Question:** Can the queue see `A1,B1,B2,A2`?

**Answer:** Yes. Relative order within each same-channel sequence is preserved at the queue, while sequences across different channels can interleave.

### Exercise 3 — Two Independent Queues

Billing and Notification have separate queues sharing a binding for `order.created`. Billing is slow, Notification is fast.

**Question:** Does Notification ACKing A and B cause Billing to automatically ACK A/B?

**Answer:** No. Delivery/acknowledgement and consumption speed are **independent per queue/consumer group**.

### Exercise 4 — Does Priority Break Business Order?

`order.shipped(seq=3)` has priority 9, `order.paid(seq=2)` has priority 1, and both are ready.

**Question:** Should both levels share the same priority queue when Shipping depends on Payment?

**Answer:** No. Priority can deliver seq=3 before seq=2, violating causal dependency. Partition by `orderId` + sequence or design a gap-detecting state machine instead.

### Exercise 5 — SAC Is Not a Silver Bullet

A queue enables `x-single-active-consumer=true`, but the active consumer submits 20 jobs simultaneously to a 20-thread executor and ACKs immediately.

**Question:** Is this considered in-order processing?

**Answer:** No. SAC only ensures one active consumer receives deliveries; the executor can still commit out of order, and ACKing before completion risks losing work on crash. Sequential execution and ACK after commit are required.

### Exercise 6 — Per-Key Ordering

There are four queues partitioned by `stableHash(orderId) mod 4`. A given `orderId` always routes to the same queue.

**Question:** Must `orderId=ord-9001` complete before `ord-9002`?

**Answer:** Not if the two orders are independent. What must be preserved is strictly increasing sequence **within each `orderId`**; different orderIds can be processed concurrently.

### Exercise 7 — Receiving an Event with a Gap

The DB stores `lastAppliedSeq=1`. The consumer receives seq=3 then seq=2.

**Question:** How do you avoid losing seq=3 while also not applying 3 before 2?

**Answer:** Store seq=3 in a durable pending table within a transaction, ACK delivery only after buffer commit (if architecture permits), then receive seq=2, apply 2, and drain seq=3. Monitor long-lived gaps with alerts/backfill.

### Exercise 8 — Snapshot vs. Delta

Two messages update inventory quantity:

```text
Snapshot V14: stock=12
Snapshot V15: stock=11

Or two deltas:
Delta V14: stock -= 1
Delta V15: stock -= 1
```

**Question:** If V15 arrives before V14, can V14 be skipped in both cases?

**Answer:** For a full snapshot, versioned upsert can be used and V14 skipped once V15 is applied. For deltas, skipping V14 produces the wrong quantity; both must be applied in proper order/equivalent logic.

### Exercise 9 — Lost ACK After Commit

Order Projection applies seq=2, then the connection drops before consumer ACK. RabbitMQ redelivers the same event with a new delivery tag.

**Question:** Should the old delivery tag or the event ID/sequence be used to recognize the duplicate?

**Answer:** Use event ID/aggregate sequence, not the delivery tag. ACK the new delivery **on the new channel after verifying DB state**.

### Exercise 10 — Changing Partition Count

There are four partitions, and you want to scale to eight. Old messages have not drained yet.

**Question:** Is simply changing modulo 4→8 in the publisher safe for per-`orderId` ordering?

**Answer:** No. An `orderId` may switch queues while old events are still in the previous queue, causing concurrent/out-of-order processing. A migration/routing epoch, drain, or gap guard is required.

### Exercise 11 — Confirm Callback Order

A publisher sends A, B, C; the confirm ACK callback for C is observed before an individual ACK for A.

**Question:** Should you conclude C was committed by the consumer before A?

**Answer:** No. Confirms belong only to the publisher–broker boundary and do not reflect DB transactions or consumer acknowledgements.

### Exercise 12 — Observing via Logs

Given three logs:

```text
PUBLISHED event=E1 seq=1
DELIVERED event=E2 seq=2
BUSINESS_COMMITTED event=E2 seq=2
```

**Question:** From these logs, can we conclude E1 was already applied?

**Answer:** Not yet. You need E1's trace and DB state to check for pending gaps/rollbacks/ACKs/retries; a publish log does not confirm completion.

## 18. Quick Review Questions

**Q1.** Does publishing A then B on the same AMQP channel guarantee A is enqueued before B in a queue to which both are routed?

**A:** Yes, provided A/B are both routed to the same queue and the publisher sends sequentially on that channel. This is **not** a global ordering guarantee across multiple channels.

**Q2.** Can two publisher channels interleave messages in a single queue?

**A:** Yes. Each channel has its own publish sequence, while interleaving across channels depends on when the broker receives and routes them.

**Q3.** Does a queue with two consumers mean both consumers receive each message once?

**A:** No. They are competing consumers and share deliveries; if two services need all events, each needs its own queue.

**Q4.** Does RabbitMQ FIFO enqueue imply FIFO DB commit when there are two workers?

**A:** No. Workers with different processing durations can commit out of order.

**Q5.** Does `prefetch=1` with two consumers guarantee only one message is processing across the whole queue?

**A:** No. Each consumer can receive one delivery; two consumers can process concurrently.

**Q6.** Does Single Active Consumer preserve completion order if the callback submits to 20 threads?

**A:** No. SAC limits how many active consumers receive messages, not business threads inside the process.

**Q7.** Does requeue always push a message to the tail of the queue?

**A:** No. RabbitMQ attempts to restore the original position when possible or place it near the head; observed order can change due to requeues, ACKs, and concurrent consumers.

**Q8.** Does the `redelivered=false` flag prove an event has never been processed?

**A:** No. The publisher may republish the same `eventId`, creating a first-time delivery for that message.

**Q9.** Do message priority and consumer priority mean the same thing?

**A:** No. Message priority changes selection order among **ready messages**; consumer priority affects selecting the **receiving consumer**.

**Q10.** Do RabbitMQ 4.3 quorum queues have strict message priority?

**A:** Yes, with 32 levels 0–31 and distinct priority semantics; they do not use `x-max-priority` like classic queues.

**Q11.** Does hashing each `orderId` to one partition automatically prevent seq=3 from arriving before seq=2?

**A:** Not if the producer sends out of order or during retries/migrations. Partitioning serializes the processing lane, but **sequence validation is still required**.

**Q12.** Is `occurredAt` from different producers more reliable than aggregate sequence?

**A:** No. Clock skew and races can invert timestamps; a sequence issued by the source of truth better fits causal order.

**Q13.** If snapshot version 15 arrives before 14, can version 14 be skipped?

**A:** Yes, **if version 15 is a complete snapshot** and the business contract allows taking the latest state. This does not apply to non-commutative deltas.

**Q14.** If event seq=3 is ACKed after saving to a pending DB table, does that mean seq=3 was applied to business state?

**A:** No. At that point ACKing is valid only because processing responsibility was transferred to a **durable pending store** with explicit drain/reconciliation procedures.

**Q15.** Why does an outbox still need per-aggregate order control?

**A:** Multiple outbox workers can publish rows for the same `orderId` on different channels and interleave; a per-key sequencer/claim or downstream version validation is needed.

**Q16.** Does a publisher confirm ACK guarantee that consumers have already processed earlier events?

**A:** No. Confirms apply only at the broker boundary; business completion depends on consumer and database state.

**Q17.** Why is switching modulo partitioning from 4 to 8 while a backlog exists risky?

**A:** An aggregate can temporarily appear in two queues, leading to concurrent/out-of-order processing. A migration plan and gap detection are needed.

**Q18.** If an event is rejected/dead-lettered, is strict workflow ordering still guaranteed?

**A:** No. Dependent later events may jump ahead; you must block via sequence/gap state or appropriate scheduling mechanisms.

## 19. References

Ordering and priority behaviors depend on **RabbitMQ version, queue type, AMQP client, and concurrency model**. Cross-check with official documentation:

- [RabbitMQ — Queues, Message Ordering](https://www.rabbitmq.com/docs/queues): FIFO enqueue when publishing on one channel, multi-channel interleaving, redelivery, SAC, and streams.
- [RabbitMQ — Broker Semantics](https://www.rabbitmq.com/docs/semantics): ordering conditions under AMQP 0-9-1 and RabbitMQ ordering behavior.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): competing consumers, Single Active Consumer, consumer priorities, and lifecycle.
- [RabbitMQ — Priority Support](https://www.rabbitmq.com/docs/priority): classic `x-max-priority`, quorum strict priority since 4.3, prefetch interaction, and starvation.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): delivery tags, requeue, ACK/NACK, and publisher confirms.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): per-consumer unacked delivery windows.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): replication, delivery limits, Single Active Consumer, and version-specific priorities.
- [RabbitMQ — Streams](https://www.rabbitmq.com/docs/streams): append-only log, offsets, retention, and replay.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): `basicPublish`, `basicConsume`, ACK, recovery, and channel handling.
- [Spring AMQP — Listener Concurrency](https://docs.spring.io/spring-amqp/reference/amqp/listener-concurrency.html): consumer counts in Simple/Direct listener containers.
- [Spring AMQP — Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): prefetch, acknowledgement modes, and container attributes.

## 20. Summary

**Publish, enqueue, delivery, and business completion order are four distinct orders.** RabbitMQ enforces FIFO enqueue rules for messages published sequentially on **one channel** and routed to **the same queue**, but multiple channels can interleave; multiple consumers, priority, and redeliveries can alter observed delivery order. Most importantly, even when deliveries are FIFO, **DB commits can invert order** due to parallel processing, retries, or downstream latency.

To preserve ordering per business requirements, first define the **ordering scope**: system-wide or per `aggregateId`. For dependent work, consider **Single Active Consumer + appropriate prefetch + sequential processing**, or **partition by business key** to scale, paired with `eventId`, `sequence/version`, idempotency, and gap detection. Full snapshots can use versioned upserts; delta events must be applied completely and in controlled order. **Publisher confirms, consumer ACKs, quorum queues, and message priority do not by themselves guarantee business completion order**.

With RabbitMQ Java Client or Spring AMQP, test **normal paths, concurrent workers, redelivery, failover, outbox retries, priority, and partition migrations**. Combine monitoring of pending gaps, DB commit latency, ready/unacked counts, consumer activity, DLQ, and reconciliation so your asynchronous integration system handles load while maintaining **consistent business state when messages arrive early, arrive late, or are redelivered**.

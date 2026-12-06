# Single Active Consumer and Its Limits Under Parallel Processing

A RabbitMQ queue can have multiple consumers registered simultaneously. In normal mode, the broker distributes deliveries across consumers able to accept more work, boosting throughput while causing tasks **to finish out of order** relative to queue entry order. For systems where updates to the **same account, order, or transaction session** must maintain a strict before-and-after relationship, adding workers can cause business errors even when zero messages are lost.

RabbitMQ supports **Single Active Consumer (SAC)**: multiple consumers can register on **the same queue**, yet at any moment the broker picks **one active consumer to receive deliveries**, while the others stay on standby to take over if needed. SAC is useful when you want **a single active consumption point at a time** while still retaining failover readiness.

However, **Single Active Consumer does not mean only one task is executing, does not guarantee exactly-once, and does not by itself guarantee business commit order**. One active consumer can still receive multiple unacked deliveries (`prefetch > 1`), hand them off to multiple threads, and finish them out of order. Redeliveries, retries, dead-lettering, and failovers complicate ordering boundaries even further.

This lesson belongs to the **Ordering and Priorities** chapter of module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`, covering RabbitMQ exchange–queue–binding–routing via the Java client or Spring AMQP, alongside publisher confirms, consumer acknowledgements, retry/dead-lettering, quorum queues, load limits, security, and cluster operations.

> **Key takeaway:** SAC is primarily a mechanism for **selecting one active consumer registration per queue**. Preserving business order also requires controlling **prefetch, concurrent execution tasks, transactions/ACKs, redeliveries, and key-based partitioning**. Never rely on a single `x-single-active-consumer=true` flag to replace end-to-end ordering design.

## 1. "Order" at Which Step?

In a messaging system, there are at least six milestones:

1. **Business occurrence order**: e.g., an order transitions `CREATED → PAID → SHIPPED`.
2. **Publisher send order**: requests from multiple threads/connections may reach the broker in different orders.
3. **Enqueue order**: order in which messages are recorded in **a specific queue** after routing.
4. **Delivery order**: broker dispatches deliveries from the queue to consumers depending on queue conditions, priority, requeues, and other factors.
5. **Handler start/completion order**: tasks can run concurrently with uneven fast/slow execution times.
6. **Business commit and consumer ACK order**: completion order need not match enqueue or delivery order.

```mermaid
flowchart LR
    P["Publishers<br/>P1, P2"] --> X["Exchange<br/>orders.events"]
    X --> Q["Queue<br/>orders.operations"]
    Q --> D["Delivery order"]
    D --> H["Consumer handler<br/>threads/futures"]
    H --> DB["DB commit order"]
    H --> A["Consumer ACK order"]
```

A system can preserve **delivery order** cleanly while still losing **completion order** under parallel processing:

```text
Queue entry order:      A1 → A2 → A3
Broker delivery order:  A1 → A2 → A3
Processing durations:   A1=500ms, A2=20ms, A3=10ms
Completion order:       A3 → A2 → A1
```

SAC controls **which registration receives deliveries**; it does not force three tasks inside that single process to run sequentially. If a handler commits `SHIPPED` before `PAID`, business data corrupts even though the broker has no other active consumer.

### Queue Order Differs from Per-Key Order

A shared queue holds messages for multiple `orderId`s:

```text
order-A: A1, A2, A3
order-B: B1, B2, B3
```

Business logic usually only requires **`A1 → A2 → A3`** and **`B1 → B2 → B3`** per order, not that A1 always completes before B1. Forcing the entire queue through one sequential handler can create **head-of-line blocking**: a slow A1 stalls unrelated work for B.

Defining the **unit of ordering** first (whole queue, per `orderId`, per `accountId`, per aggregate/version) is the most important step before choosing SAC.

## 2. How Does Single Active Consumer Work?

On a SAC-enabled queue, **multiple consumer registrations can coexist**, yet only one consumer is chosen by the broker as **active** to receive messages. The rest stay **standby** and can be promoted if the prior active consumer cancels, loses connection, or becomes unavailable per queue/version behavior.

```mermaid
flowchart TB
    X["Exchange"] --> Q["Queue orders.operations<br/>x-single-active-consumer=true"]
    Q -->|"basic.deliver"| A["Worker A<br/>ACTIVE"]
    Q -.- B["Worker B<br/>STANDBY"]
    Q -.- C["Worker C<br/>STANDBY"]
    A -. "Cancel / connection lost" .-> F["Broker selects another consumer"]
    F -. "Resume basic.deliver" .-> B
```

Key points:

- **Multiple consumers can appear in `list_consumers`**; a consumer count > 1 **does not mean** SAC failed.
- Standby consumers **remain registered** yet receive no regular deliveries while another consumer is active.
- When the active consumer disconnects, the broker can promote a standby, avoiding the delay of the app creating a new registration.
- If the active consumer **is still connected yet slow or out of prefetch credit**, the broker **does not automatically spill subsequent deliveries to standbys for extra throughput** as competing consumers do.
- SAC belongs to the **queue**, not the exchange or routing key. If the same event routes to two independent queues, **each queue has its own active consumer**; the two queues do not synchronize processing order with each other.

### Registration and Failover Flow

```mermaid
sequenceDiagram
    participant A as Consumer A
    participant B as Consumer B
    participant Q as SAC-enabled RabbitMQ queue
    A->>Q: basic.consume(A)
    Q-->>A: basic.consume-ok
    B->>Q: basic.consume(B)
    Q-->>B: basic.consume-ok
    Note over Q: One consumer selected ACTIVE
    Q-->>A: basic.deliver(order-1)
    A->>Q: basic.ack(order-1)
    Q-->>A: basic.deliver(order-2)
    Note over A: Connection A lost
    Note over Q: Unacked may requeue/redeliver
    Q-->>B: basic.deliver(order-2, redelivered)
    B->>Q: basic.ack on channel B
```

The diagram assumes A was selected active and held a delivery awaiting ACK when its connection dropped. After failover, **consumer B receives a new delivery tag on channel B**, and must never use A's old tag. This illustrates recovery mechanics, **not a guarantee against duplication or out-of-order commits**.

## 3. Configuring SAC on a RabbitMQ Queue

SAC for an **AMQP 0-9-1 queue** is declared using a **queue argument**:

```text
x-single-active-consumer = true
```

It is set when **declaring the queue**, not when the publisher calls `basicPublish`, and not as a per-message header.

### Java Client: `queueDeclare`

```java
import com.rabbitmq.client.Channel;
import java.util.Map;

channel.queueDeclare(
        "orders.operations",
        true,   // durable queue
        false,  // exclusive
        false,  // autoDelete
        Map.of("x-single-active-consumer", true));
```

This example uses a service-owned **durable queue**. Surviving broker restarts also requires persistent messages, publisher confirms, and choosing the right queue type. SAC **does not replace** those mechanisms.

### Topology Notes

| Question | Answer |
| --- | --- |
| Is SAC enabled on the exchange or queue? | **Queue** |
| Is SAC enabled via `basicConsume(exclusive=true)`? | No; that is **exclusive consumer**, a different mechanism |
| Can you simply attach `x-single-active-consumer` to message headers? | No; it is not a message property |
| Can RabbitMQ policies toggle SAC on/off dynamically? | **Do not rely on policies**; SAC is a queue declaration argument, not a policy-toggleable setting |
| Can you redeclare an existing queue with the same name to switch SAC from `false` to `true`? | **Do not expect an in-place change**; incompatible declaration may return `406 PRECONDITION_FAILED` |
| Does SAC auto-create exchanges/bindings? | No; exchanges and routing bindings must still be declared |
| Can there be multiple active consumers across different queues? | Yes; **each queue** picks its own active consumer |

When enabling SAC on a queue with existing backlog, design a **cutover/migration plan**: provision a new queue with the right argument, steer publisher routing, drain/reconcile the backlog, and move consumers. Never purge/delete an existing queue just for a "quick fix" to a `406` mismatch.

### Do Not Choose SAC Solely for Reliability

SAC determines **who receives the next delivery**, not:

- Persisting messages to disk.
- Quorum replication guarantees.
- Publisher confirms.
- Consumer ACKs.
- Deduplication/exactly-once processing.
- Service-wide leader election or database distributed locks.

If the problem is **preventing message loss on node crash**, solve durability/quorums/outbox; if the problem is **commit ordering**, solve concurrency/transactions/versions; SAC is only one piece.

## 4. SAC Differs from Competing Consumers and Exclusive Consumers

| Model | Registrable Consumers | Consumers Receiving Deliveries Simultaneously | When Active Disappears | Goal |
| --- | --- | --- | --- | --- |
| **Standard competing consumers** | Many | Many per prefetch/availability | Remaining consumers keep receiving | Throughput, scale-out |
| **Single Active Consumer** | Many | **One active consumer per queue** | Broker promotes a standby consumer | Reduce delivery parallelism, failover |
| **Exclusive consumer** (`basic.consume exclusive=true`) | One holds exclusive access; other registrations rejected per semantics | One | App must handle re-registering when owner stops | Exclusive consumption per registration |
| **Exclusive queue** (`queueDeclare exclusive=true`) | Queue bound to declaring connection | Depends on queue consumer setup | Queue is typically deleted when owning connection closes | Connection-scoped temporary queue |
| **SAC + multi-threaded process** | Many standby registrations still possible | One active registration, **many internal tasks if app spawns them** | Another consumer selected when registration drops | HA registration, **does not** serialize business work |

**Exclusive consumer differs from exclusive queue.** A queue can be durable and non-exclusive, yet a consumer registration can request exclusive consumption. Conversely, SAC serves active/standby failover far better than exclusive consumers; applications do not need to race on exclusive registration to simulate active/standby.

### SAC Active/Standby Is Not Load Balancing

Suppose three Pods each register a consumer on the same SAC queue. Since only one Pod is active, **the other two Pods sit mostly idle** even with a large backlog. That is an **intentional trade-off** to curb delivery contention and keep standbys ready—not a system bug. If the goal is 100,000 jobs/second without ordering constraints, competing consumers are far better suited.

## 5. Classic Queues, Quorum Queues, and Consumer Priorities

RabbitMQ supports SAC on **classic queues and quorum queues** in supporting releases, yet consumer selection and priority interaction differ significantly. Never write business logic assuming the first Pod to register **always** stays active forever.

### 5.1. Classic Queue with SAC

On a classic queue, the broker chooses one active consumer while others stay standby. If the active consumer cancels or its connection/channel closes, the broker picks another. **Consumer priorities are not guaranteed to preempt an active consumer on a classic SAC queue.** When actively controlling which Pod processes work is required, use explicit operational/lifecycle controls rather than assuming priority will force an active consumer to yield.

### 5.2. Quorum Queue with SAC

Quorum queues have a replication-based leader/member model; **SAC is not the same concept as quorum queue leader**:

- **Queue leader**: the RabbitMQ node coordinating replicated queue state.
- **Active consumer**: a consumer registration selected to receive deliveries.
- **Standby consumer**: a registration ready to take over when the broker switches active.

Quorum queues consider **consumer priorities** when picking the active consumer per RabbitMQ version semantics. When a higher-priority consumer joins, the broker may switch active per its rules; **do not build correctness algorithms that depend on exact preemption timing**. During transitions, you still must handle outstanding deliveries, ACKs, and potential redeliveries.

### 5.3. Consumer Priority Differs from Message Priority

| Priority Type | Where Set? | What Does It Control? | Replaces Ordering Guarantees? |
| --- | --- | --- | --- |
| **Consumer priority** (`x-priority` on subscribe, if supported) | Consumer registration | Preferred consumer selection in supporting modes/queues | Does not guarantee in-order commits |
| **Message priority** (`priority` in properties) | Message + priority-capable queue | Reorders queued messages awaiting dispatch | **Can make FIFO no longer hold** |
| **SAC** (`x-single-active-consumer`) | Queue arguments | Only one active consumer registration per queue | Limits parallel delivery, does not serialize internal code |
| **Prefetch** (`basic.qos`) | Consumer/channel per semantics | Caps unacked deliveries | Large prefetch allows many in-flight tasks |

**Quorum queues do not support classic `x-max-priority` priority queues in the exact same way.** If your workload needs HA, priority tiers, and ordering, design **separate queues/workloads per priority tier** or explicit coordination rather than assuming classic priority arguments work identically on quorum queues.

### 5.4. Example with Two Priority Groups

```text
Queue: operations.q (SAC=true)
Consumer A: priority=0, registered first, currently ACTIVE
Consumer B: priority=10, registered later
```

**Outcome depends on queue type and version:**

- On a classic SAC queue, do not expect B to preempt A solely because `x-priority=10`.
- On a priority-supporting quorum SAC queue, active selection can reflect consumer priority; still monitor active status and redeliveries rather than assuming an instant switch.
- In both cases, A and B **never share consumer delivery tags** after an active switch, and the app needs idempotency for any previously unacked deliveries.

**Operations note:** when predicting exact behavior for a specific RabbitMQ version, test against the **exact same queue type, version, and config** as production. Never use consumer priorities as a substitute for transaction serialization.

## 6. The Biggest Limitation: Prefetch Gives One Active Consumer Many In-Flight Deliveries

A consumer registered with manual ACK (`autoAck=false`) can receive **multiple deliveries before ACKing**. That limit is typically set via `basicQos(prefetchCount)` or listener container configuration.

```mermaid
sequenceDiagram
    participant Q as RabbitMQ SAC queue
    participant C as Consumer A ACTIVE
    participant W1 as Task 1
    participant W2 as Task 2
    Q-->>C: basic.deliver(A1, tag=11)
    Q-->>C: basic.deliver(A2, tag=12)
    C->>W1: Process A1
    C->>W2: Process A2
    W2-->>C: A2 committed
    C->>Q: basic.ack(12, false)
    W1-->>C: A1 committed later
    C->>Q: basic.ack(11, false)
```

**Observation:** the SAC queue dispatched only to **Consumer A**, yet task A2 committed before A1 due to parallelism inside A. SAC has no way to know which transaction must complete first.

### Prefetch and Concurrency Behavior Table

| Prefetch | Handler Inside Active Consumer | Deliveries In-Flight? | Business Completion Order |
| --- | --- | --- | --- |
| `1` | Synchronous single handler, ACK after commit | Usually at most 1 unacked on consumer | Close to sequential, still check retries/failover |
| `10` | Synchronous sequential on one dispatch loop | Up to 10 unacked; processing can stay sequential | Depends on execution and errors; does not prove end-to-end |
| `10` | Dispatched to a 10-worker thread pool | Up to 10 outstanding | **Can invert** based on processing durations |
| `100` | Async futures, ACK on completion | Many outstanding, higher memory/latency | High risk of reordering and massive requeues on channel drop |
| `1` | ACK right before async task completes | Broker can send next delivery while earlier task still runs | **No guarantee** of business order |

**A conservative setup for sequential processing:** one active consumer on the queue, prefetch `1`, **synchronous** handler execution, and ACK **after the business transaction commits**. This limits concurrency yet **still does not solve** publisher reordering, message retries/losses, queue priorities, and sequence gaps.

### When the Active Consumer Is Slow or Prefetch Is Full

Under SAC, the broker normally **does not spill waiting messages to standbys just because the active consumer exhausted prefetch credit**. If the active consumer is alive yet stalled on the DB:

```text
Queue ready:          4,000
Consumer A (ACTIVE):  20 unacked (prefetch=20)
Consumer B (STANDBY): 0 deliveries
Consumer C (STANDBY): 0 deliveries
```

This is **expected SAC behavior**, not a broker bug refusing to use B/C's capacity. Solutions lie in **handler latency, downstream capacity, key partitioning, or relaxing order constraints**—not enabling hot retries or adding dozens of standbys hoping the backlog will clear.

### Prefetch Does Not Throttle Publishing

Prefetch regulates unacked deliveries **from broker to consumer**. It does not immediately slow down publishers while the broker still confirms publishes and the queue still accepts data. Use **admission/backpressure**, bounded outboxes/in-flight confirms, TTL/queue limits, and consumer capacity sizing to avoid unbounded backlogs.

## 7. `multiple=true`, Async Processing, and ACK Order Mix-Ups

When an active consumer processes multiple deliveries concurrently on the **same channel**, bulk acknowledgements easily cause bugs.

```text
Channel C receives:
  tag=21 -> event A1 (processing)
  tag=22 -> event A2 (done)
  tag=23 -> event A3 (done)

Thread handling A3 calls: basicAck(23, multiple=true)
```

`multiple=true` ACKs all outstanding deliveries with tag **less than or equal to 23** on **channel C**, including unfinished A1. If A1's thread later ACKs 21, it risks `406 PRECONDITION_FAILED - unknown delivery tag`. Even though SAC has only one active registration, **delivery tags are still channel-scoped**, and bulk ACKs can confirm unfinished work.

When handling deliveries independently, default to:

```java
channel.basicAck(deliveryTag, false);
```

Never use `multiple=true` just to save frames without proving **every delivery in the prefix committed successfully**.

### Async Code Must Never ACK "Upon Scheduling"

Incorrect:

```java
DeliverCallback callback = (consumerTag, delivery) -> {
    long tag = delivery.getEnvelope().getDeliveryTag();
    executor.submit(() -> updateOrder(delivery.getBody()));
    channel.basicAck(tag, false); // Wrong if task has not committed yet.
};
```

If the consumer ACKs right after `submit`, the broker can deliver the **next message** while the previous task is still sitting in the executor. Even `prefetch=1` **no longer preserves sequential business work**. Worse, if the process crashes before the task finishes, the broker already considers the delivery settled.

**Options:** process synchronously before ACK, or use a **per-key serial executor** coordinating ACKs after commit; ensure tasks stay bounded, channels match deliveries, and old tags are never ACKed on a new channel after recovery.

### Two Orders That Are Rarely Synchronized

- **Message delivery order**: decided by the broker based on queue state and readiness.
- **Transaction commit order**: decided by the database/handlers, which can invert due to locks, I/O, or concurrent workers.

A system preserving `order.version` must control **commit order or transition validity**, not merely watch delivery sequences.

## 8. Redelivery, Retry, DLX, and Why FIFO Is Not Absolute

Even with one consumer, failures and message policies can make observed order diverge from expectations.

### 8.1. Consumer Crashes Before ACK

```mermaid
sequenceDiagram
    participant Q as RabbitMQ SAC queue
    participant A as Consumer A ACTIVE
    participant B as Consumer B STANDBY
    participant DB as Database
    Q-->>A: Deliver A1
    A->>DB: Commit A1
    Note over A: Crashes before consumer ACK
    Note over Q: A1 may requeue/redeliver
    Q-->>B: Deliver A1 (redelivered)
    B->>DB: Idempotency check A1
    B->>Q: ACK A1 on new channel
```

If business work committed yet the ACK was lost, the message may run again. **SAC does not provide exactly-once.** Consumer B must rely on **business event IDs/aggregate versions**, never old delivery tags, to determine whether A1 finished.

### 8.2. `basicNack(requeue=true)` and Ordering

A delivery NACKed with `requeue=true` can be returned to the queue by the broker at a position depending on queue capability and concurrency. Observed order can differ from original enqueue order, especially when multiple deliveries were outstanding or consumer failover happened.

```text
Delivered: A1, A2, A3 (same active consumer)
A2 hits transient error → nack(requeue=true)
A1 and A3 are still processing / already ACKed
```

Never conclude "nacking A2 guarantees A2 returns to the head and will always execute before A3." If A2 must precede A3 in business logic, you need **sequence/version gating**, per-key retries, or a design that withholds A3 until A2 finishes.

### 8.3. TTL/DLX Retries Can Break Order

A common retry pattern sends A2 to a **TTL retry queue** while the main queue keeps delivering A3:

```text
Main queue:  A1 → A2 → A3
                 |
             A2 fails
                 |
                 v
           Retry queue (TTL 30s)

Main queue continues processing A3 before A2 returns.
```

If both messages belong to the **same `orderId`**, A3 can perform an invalid state update ahead of A2. SAC on the **main queue** cannot stop this because A2 **left the main queue** along the retry path.

Strategies when ordering is mandatory:

- **Pause/mark the key blocked** until the failed version succeeds or an operator decides to skip it.
- **Retry inline in the sequential flow** with deadlines/backoff; accept head-of-line blocking without holding a delivery unacked past consumer timeout/quorum limits.
- **Partition queues by key** so one failing key does not stall every key while preserving order within each partition.
- **Persist desired state/versions** in the database and apply transitions under checks rather than relying solely on delivery order.

### 8.4. Dead-Lettering Is Error Handling, Not a FIFO Safeguard

When a handler calls `basicReject(..., requeue=false)` or `basicNack(..., requeue=false)` on a DLX-configured queue, the message moves to the dead-letter queue. If an operator re-drives A2 back to the original exchange **after A3 has finished**, order differs from original, and it may also duplicate effects on unrelated queues sharing that exchange.

Quorum queues can enforce **delivery-limit** and distinct dead-letter rules. SAC does not disable those policies. Control **DLQ retention, idempotency, re-drive scope, and per-key transition validity**.

### 8.5. Message Priorities Can Change Dequeue Order

A classic priority queue using `x-max-priority` can dispatch queued messages with higher `priority` properties first. When business logic requires strict FIFO, **message priority** can make processing order differ from publish order. SAC does not disable queue priorities.

**Do not conflate:** consumer priority determines **which consumer is preferred**, while message priority affects **which message is picked from the queue**. Both differ from restricting active consumer registrations.

## 9. Java Client: Declaring a SAC Queue and Two Active/Standby Consumers

The example below creates **one direct exchange + one SAC queue** in a test vhost, opens **two consumers on separate connections**, and publishes a batch of events. Only **one registration** receives deliveries while the broker keeps it active; the other is not used to share load on that queue.

### 9.1. Runnable Lab Java Example

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;
import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public final class SingleActiveConsumerLab {
    private static final String EXCHANGE = "lab.orders.commands";
    private static final String QUEUE = "lab.orders.operations";
    private static final String KEY = "order.operation";

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setVirtualHost("/sac-lab");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection publisherConn =
                     factory.newConnection("sac-lab-publisher");
             Connection workerAConn =
                     factory.newConnection("sac-lab-worker-A");
             Connection workerBConn =
                     factory.newConnection("sac-lab-worker-B");
             Channel publisher = publisherConn.createChannel();
             Channel workerA = workerAConn.createChannel();
             Channel workerB = workerBConn.createChannel()) {

            // Provision only in a test vhost owned by the application.
            publisher.exchangeDeclare(
                    EXCHANGE, BuiltinExchangeType.DIRECT, true);
            publisher.queueDeclare(
                    QUEUE, true, false, false,
                    Map.of("x-single-active-consumer", true));
            publisher.queueBind(QUEUE, EXCHANGE, KEY);

            // Each consumer holds at most one unacked delivery.
            workerA.basicQos(1);
            workerB.basicQos(1);
            CountDownLatch received = new CountDownLatch(5);

            String tagA = workerA.basicConsume(
                    QUEUE, false,
                    handler("A", workerA, received),
                    tag -> System.err.println("Worker A cancelled: " + tag));
            String tagB = workerB.basicConsume(
                    QUEUE, false,
                    handler("B", workerB, received),
                    tag -> System.err.println("Worker B cancelled: " + tag));

            System.out.println("Registrations: A=" + tagA + ", B=" + tagB);
            publisher.confirmSelect();
            for (int i = 1; i <= 5; i++) {
                String eventId = "lab-order-42-" + i;
                byte[] body = eventId.getBytes(StandardCharsets.UTF_8);
                AMQP.BasicProperties props =
                        new AMQP.BasicProperties.Builder()
                                .deliveryMode(2)
                                .messageId(eventId)
                                .contentType("text/plain")
                                .build();
                publisher.basicPublish(
                        EXCHANGE, KEY, true, props, body);
            }
            publisher.waitForConfirmsOrDie(10_000);

            boolean allReceived = received.await(15, TimeUnit.SECONDS);
            System.out.println("Five deliveries handled: " + allReceived);
        }
    }

    private static DeliverCallback handler(
            String worker, Channel source, CountDownLatch received) {
        return (consumerTag, delivery) -> {
            long tag = delivery.getEnvelope().getDeliveryTag();
            String eventId = delivery.getProperties().getMessageId();

            // LAB: synchronous processing; production needs transactions/idempotency.
            System.out.println(worker + " processes " + eventId);
            source.basicAck(tag, false);
            received.countDown();
        };
    }
}
```

**Run prerequisites:**

1. Use an isolated development/test RabbitMQ and create vhost `/sac-lab` with `configure/read/write` permissions.
2. Ensure `lab.orders.operations` does not already exist from an earlier run with **different arguments**. When retrying, clean up queues only inside your **owned lab vhost**, never deleting others' queues.
3. Run with a RabbitMQ Java client compatible with the broker version and set `RABBITMQ_USER`/`RABBITMQ_PASSWORD`.
4. Inspect Management UI/CLI: **two registrations** appear, yet only **one is active** and receiving deliveries under normal conditions.
5. The example does not pin A as active; the broker may choose differently, so verify **actual broker state** rather than assuming `basicConsume` call order dictates active ownership.

**Limitations:** this code is an **experiment** with one processing thread per consumer; it lacks error handlers, DLX/retries, outbox, and graceful shutdown. `basicAck` runs after `System.out.println`, not after a real business transaction. Production needs publisher returns/confirm correlation, ACK failure handling, and full lifecycle management. Durable queues and `deliveryMode=2` also do not replace backups/quorums when high availability is required.

### 9.2. Why Must You Never Call ACK on Another Channel?

`deliveryTag`s are assigned **per channel**, so two channels can both see tag `1`. Inside callback A:

```java
long tag = delivery.getEnvelope().getDeliveryTag();
workerA.basicAck(tag, false);  // Correct if delivery arrived on workerA.
// workerB.basicAck(tag, false);  // WRONG: tag belongs to another channel.
```

ACKing on the wrong channel can trigger `406 PRECONDITION_FAILED - unknown delivery tag`, or worse, **accidentally ACK a valid delivery carrying the same tag number on channel B**. When SAC fails over from A to B, never pass A's tag to B.

### 9.3. Testing Failover Safely

After running and understanding the normal flow, you can extend the lab:

1. Publish events with distinct `eventId`s sharing the same `orderId`.
2. Have the active consumer pause before ACKing a delivery, simulating a business transaction prior to ACK.
3. Close **the lab's active connection** (never shut down a production broker/node).
4. Watch the standby become active and observe potential redelivery of the unacked delivery.
5. Have the new consumer validate `eventId`/version to avoid double side effects.
6. Compare **enqueued, delivered, committed, and acknowledged** timestamps instead of watching console lines alone.

Run failover tests only in a **purpose-built lab session**, since `SingleActiveConsumerLab` above ACKs so rapidly that catching an unacked delivery requires adding a controlled synchronization point.

## 10. Spring AMQP: One Listener Registration per Replica, SAC on Queue

In Spring Boot/Spring AMQP, you can declare a queue with the SAC argument and attach `@RabbitListener`. When multiple replicas run the listener, RabbitMQ picks **one active registration** for the queue. The Spring listener container manages lifecycle/reconnects; **do not write a custom `basicConsume` retry loop** simply because a standby listener is not receiving messages.

### 10.1. Application-Owned Topology

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderedTopology {
    @Bean
    DirectExchange operationsExchange() {
        return new DirectExchange("orders.commands", true, false);
    }

    @Bean
    Queue operationsQueue() {
        return QueueBuilder.durable("orders.operations")
                .withArgument("x-single-active-consumer", true)
                .build();
    }

    @Bean
    Binding operationsBinding(
            Queue operationsQueue, DirectExchange operationsExchange) {
        return BindingBuilder.bind(operationsQueue)
                .to(operationsExchange)
                .with("order.operation");
    }
}
```

Queue declarations must be **compatible** with existing queues. If `orders.operations` was already provisioned with a different `x-single-active-consumer` setting, the app may receive `406 PRECONDITION_FAILED`; **never delete a queue containing backlog to bypass the error**. For queues owned by platform/IaC teams, avoid conflicting declarations in app code—agree on ownership and lifecycle.

### 10.2. Container and Prefetch

```java
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderedListenerConfig {
    @Bean
    SimpleRabbitListenerContainerFactory orderedListenerFactory(
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setConcurrentConsumers(1);
        factory.setMaxConcurrentConsumers(1);
        factory.setPrefetchCount(1);
        return factory;
    }
}
```

Here each replica maintains **one Spring consumer registration**, so deploying 3 Pods yields 3 registrations on the queue: **one active, two standby**. Choose `prefetch=1` when avoiding multiple concurrent unacked deliveries; lower throughput is an intentional trade-off.

### 10.3. Listener Running Business Transaction Before ACK

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderOperationListener {
    private final OrderOperationService service;

    public OrderOperationListener(OrderOperationService service) {
        this.service = service;
    }

    @RabbitListener(
            id = "orderedOperations",
            queues = "orders.operations",
            containerFactory = "orderedListenerFactory")
    public void handle(OrderOperationEvent event) {
        // Service must validate eventId + aggregate version and commit DB.
        service.applyInOrderOnce(
                event.eventId(), event.orderId(), event.version(), event);
        // With Spring container AcknowledgeMode.AUTO:
        // container ACKs after listener returns cleanly.
    }
}
```

`OrderOperationEvent` and `OrderOperationService` are **domain types/contracts to be implemented**. The example assumes an appropriate message converter, a transactional/idempotent service, and Spring listener container `AcknowledgeMode.AUTO`. **Spring AUTO** normally ACKs after the listener completes normally; it **differs** from AMQP `autoAck=true`. Never call `channel.basicAck` manually inside this handler, as that causes double ACKs under AUTO mode.

### 10.4. Spring Settings That Undermine SAC's Purpose

| Setting / Situation | Consequence | Adjustment |
| --- | --- | --- |
| `concurrency=5` within one Pod | 5 registrations, yet SAC still keeps only one active **total for the queue** | For standby HA, usually start with 1 registration/replica |
| Default `prefetch=250` in some configs | Active consumer can hold many outstanding deliveries | Set prefetch per ordering/SLO; try `1` for strict sequential |
| Handler is `@Async void` and returns early | Container may ACK before real work completes | Never use fire-and-forget async; tie processing/ACK to completion |
| AUTO container + manual `basicAck` | Double ACK, risking `406 unknown delivery tag` | Pick one ACK owner: proper AUTO **or** MANUAL |
| Retry interceptor lets A3 proceed after A2 fails | Commit order inverts when bypassing errors | Add per-key sequencing/hold strategy |
| Pod repeatedly calls `registry.start()` while standby | Creates lifecycle noise/unexpected registrations | Let container manage lifecycle; inspect actual active status on broker |

**Never confuse `container.isRunning()` with a Pod's consumer being ACTIVE.** A Spring container can be running healthily with a valid consumer registration yet remain in **standby** due to SAC. Health checks must distinguish **liveness**, **existing registration**, and **active delivery**.

## 11. SAC Does Not Guarantee Multi-Threaded Producer Order

SAC only acts **after messages reach the queue**. If two publishers or multiple publishing channels emit changes for the same aggregate concurrently, the broker can receive messages out of original domain order:

```text
DB transaction: order-42 version=10  (PAID)
DB transaction: order-42 version=11  (PACKED)

Publisher thread B sends version=11 first
Publisher thread A sends version=10 second

RabbitMQ enqueues: 11 → 10
SAC consumer receives sequentially: 11 → 10
```

SAC **maintained a single delivery stream**, yet preserved the **domain-inverted enqueue order**. Business correctness requires solving **outbox or producer-side serialization**:

- Transactional outbox with per-aggregate **version/sequence**.
- Relays process events of the **same aggregate** in commit order, never letting multiple replicas claim two versions of the same key and send out of order.
- Consumers verify versions and defer/reconcile on gaps.
- Design conditional transitions: if current state does not satisfy prerequisites, never commit a "future" event just because it arrived first.

Never rely on `timestamp`s from multiple hosts as a dependable global sequence. Clock skew, transaction commit timing, and retries cause timestamps to diverge from causality. **Source-of-truth sequences** are far clearer.

### Even on One Channel, Understand the Boundaries

For sequential publishes on the same channel under normal conditions, the broker preserves arrival and enqueue order per queue mechanics. Yet that **does not** rule out:

- Asynchronous producer dispatch inside the app before reaching the channel.
- Multiple connections/channels publishing into the same queue.
- Publisher retries creating duplicates or inverting order.
- Message priorities, requeues, dead-letter retries, and multi-queue topologies.

When an **ordering contract** is needed, define its exact conditions and scope (e.g., per `orderId`, never apply version N+1 before N), and test the entire pipeline.

## 12. Need High Throughput While Keeping Per-`orderId` Order: Partition by Key

A single SAC queue forces independent orders to share one active consumer. To increase throughput **without letting the same order process concurrently**, split events across multiple queues/partitions using a **stable key**:

```mermaid
flowchart LR
    P["Publisher / outbox relay"] --> R["Partitioner<br/>hash(orderId) % N"]
    R -->|partition-0| Q0["orders.p0<br/>SAC"]
    R -->|partition-1| Q1["orders.p1<br/>SAC"]
    R -->|partition-2| Q2["orders.p2<br/>SAC"]
    Q0 --> A["ACTIVE consumer p0"]
    Q1 --> B["ACTIVE consumer p1"]
    Q2 --> C["ACTIVE consumer p2"]
```

Each `orderId` must always map to the **same partition** within a configuration epoch. Different orders execute on separate queues. The system thus achieves up to **N active consumers** overall while maintaining **one active consumer per queue**.

### Simple Partitioning Example

With four queues:

```text
orders.p0  -> order IDs with bucket=0
orders.p1  -> order IDs with bucket=1
orders.p2  -> order IDs with bucket=2
orders.p3  -> order IDs with bucket=3
```

The publisher computes routing key `orders.p{bucket}` and publishes via a matching direct exchange. All producers must share **the exact same hash algorithm and encoding**, avoiding drift during deployments. In Java, never use `hashCode() % N` without handling negative numbers:

```java
int bucket = Math.floorMod(orderId.hashCode(), partitionCount);
String routingKey = "orders.p" + bucket;
channel.basicPublish(
        "orders.partitioned",
        routingKey,
        true,
        persistentProperties,
        payload);
```

This snippet illustrates **bucket calculation** only; `orderId`, `partitionCount`, `channel`, `persistentProperties`, and `payload` are supplied by the application. `String.hashCode()` is fixed in the Java spec for identical inputs, yet polyglot services must agree on a cross-language algorithm (e.g., truncated SHA-256 or pinned Murmur3). Hashing does not guarantee uniform load if traffic concentrates on a few keys.

### Limits of Partitioning

1. **Fixed partition count cannot be changed lightly while preserving order:** changing `N=4` to `N=8` can route an order to a new queue while the old queue still holds backlog. Two versions of the same order could run concurrently across two partitions. An explicit migration/drain/epoch/routing plan is needed.
2. **Hot keys:** an `orderId` or `accountId` generating disproportionate events overloads one partition; adding standby replicas to that SAC queue **will not relieve** the hot key.
3. **Multiple publish sources:** stable hashing keeps keys in the same queue, **yet does not enforce correct publish order**. Outbox/sequencing is still needed.
4. **Failover:** when a partition's active consumer dies, outstanding deliveries can redeliver; the new consumer must be idempotent and version-aware.
5. **Cross-key ordering:** partitioning targets ordering **within one key**, providing no total order between order-A and order-B.

If you truly need **one absolute global order** across every transaction, scaling via multiple partitions does not fit unless backed by a global sequencer/coordination layer.

## 13. Business Ordering via Version/Sequence and Idempotency

SAC reduces competing workers, yet **ultimate correctness should be enforced where state is persisted**, such as a database transaction checking aggregate version/sequence.

### 13.1. Events with Monotonic Versions

```json
{
  "eventId": "evt-42",
  "aggregateType": "ORDER",
  "orderId": "order-123",
  "version": 8,
  "type": "ORDER_PAID",
  "schemaVersion": 2
}
```

Each event carries a retry-stable `eventId`; `orderId` is the ordering key; `version` is meaningful per **one source of truth** issuing sequential numbers for that order. `schemaVersion` describes payload format, **never business order**.

### 13.2. Applying Versions in Order

Suppose `order_projection` currently holds `version=7`:

| Incoming Event | DB State | Reaction |
| --- | --- | --- |
| `version=8` | `currentVersion=7` | Apply valid transition, commit, and ACK |
| `version=8` (re-sent) | `currentVersion=8` | Check event ID/result, do not re-apply, ACK new delivery |
| `version=9` | `currentVersion=7` | **Gap**: do not apply 9 before 8; hold/reconcile |
| `version=6` | `currentVersion=8` | Older: verify replay/duplicate, reconcile rather than regressing state |
| Two distinct events both claiming `version=8` | `currentVersion=7` | Conflict/schema/producer sequencing bug; classify and quarantine |

A standard rule is **update only when current version equals `incomingVersion - 1`**:

```sql
-- PostgreSQL example assuming order_projection row already exists.
-- All dedup + business state logic must share the same transaction.
BEGIN;

UPDATE order_projection
SET status = :new_status,
    version = :incoming_version
WHERE order_id = :order_id
  AND version = :incoming_version - 1;

-- Check updated row count:
--   1: exact expected version and valid business preconditions.
--   0: inspect DB for duplicate, gap, missing row, or conflict.
-- Never ACK "SUCCESS" for a gap lacking a recovery path.

COMMIT;
-- ACK only after transaction and business decision are durable.
```

This SQL is a **version condition snippet**, not a complete implementation. Also validate legal transitions (e.g., reject `SHIPPED → CREATED`), write `processed_events(eventId)` in the same transaction, handle version 1 initialization, and guard against concurrent transactions.

### 13.3. How Should Gaps Be Handled?

Suppose version 9 arrives before 8. If a `prefetch=1` consumer holds version 9 **unacked** waiting for version 8 while version 8 sits **behind it in the same queue**, the system can **deadlock indefinitely**.

Safer options:

1. **Ensure producer/outbox preserves per-key publish order** upfront to minimize gaps.
2. **Durable inbox/hold store per `orderId`**: commit version 9 into a bounded waiting store, ACK delivery 9 **only after durable persistence**, keep consuming version 8, and then apply 8 → 9 in DB version order.
3. **Reconcile from source of truth**: if version 8 stays missing past a threshold, query upstream or trigger replay rather than immediately NACK-requeuing in a loop.
4. **Controlled fail/alert** on conflicting events or unresolvable gaps; never silently drop mandatory events.

**Crucial trade-off:** if the application ACKs an event *before applying business logic*, do so only after **durably handing off responsibility** to an inbox/store with retry tracking. Never ACK and keep version 9 in an in-memory map.

### 13.4. Deduplication Is Not Ordering

A `processed_events` table only answers **"has this event already been processed?"** It does not verify **"was version 8 applied before version 9?"** Combine:

- `eventId` to block **duplicates** from publisher retries/redeliveries.
- `orderId`/`accountId` to define the **ordering scope**.
- `version`/`sequence` to enforce **causal order**.
- Conditional updates/transactions to validate **state-transition preconditions**.
- Durable gap buffers/reconciliation to recover out-of-order arrivals.

SAC does not replace any of these business correctness safeguards.

## 14. Throughput, Latency, and Head-of-Line Blocking

With **one SAC queue + `prefetch=1` + synchronous handler**, queue throughput is bounded by single-message processing time:

\[
\text{Max throughput approx.} \;\le\; \frac{1}{\text{average processing time per message}}
\]

For example, if the handler averages **100 ms/message** with no overlap, ideal throughput is around **10 messages/second** for that active consumer. Adding 5 standby consumers **does not** turn it into 60 messages/second. In reality, delivery latency, ACKs, DB calls, retries, GC, and load variance reduce throughput further.

### 14.1. Why Not Simply Increase Prefetch?

`prefetch=50` gives the active consumer 50 outstanding deliveries, yet **if the handler still runs synchronously one by one**, prefetch does not make DB transactions faster. If the handler processes 50 tasks concurrently, throughput rises while **completion order is no longer preserved**. When strict per-key order is needed, consider partitioning or a per-key serial executor with a version gate.

### 14.2. Head-of-Line Blocking

Suppose the queue contains:

```text
A1 (external API timeout 30s)
B1 (takes 10ms)
C1 (takes 20ms)
```

With one active synchronous handler, **B1 and C1 wait behind A1** despite being unrelated. Mitigate via:

- **Key-based partitioning** so A and B/C use different queues/active consumers.
- Workload separation (fast path / slow path) via explicit routing contracts.
- External API deadlines, circuit breakers, and structured retry/quarantine policies.
- Choosing the right **consistency model**: avoid global FIFO when only per-order/per-account ordering is needed.

Splitting workloads reduces blocking **across keys**, while a single key's dependent chain still requires sequential handling for correctness.

### 14.3. Queue Backlog Still Grows Even When SAC Works Properly

If producers emit 300 events/s while the active consumer processes 50 events/s, backlog grows by roughly **250 events/s** under steady conditions—about **15,000 events** after 60 seconds. SAC **does not throttle publishers**: use publisher confirms, outbox quotas, queue limits, backpressure, and age/latency monitoring.

### 14.4. Scaling Out by Partition Count

With N evenly loaded partitions each running an active consumer at 50 messages/s, ideal throughput scales roughly with N **for independent keys**. Actual bottlenecks can still come from:

- DB write contention or locks.
- Broker disk/CPU/replication.
- Hot partitions/hash skew.
- External API rate limits.
- Publisher routing/confirm latency.

Never promise linear scaling or absolute ordering solely from queue counts. Load test with **realistic key distributions**, large payloads, failovers, and retries.

## 15. When Should You Use SAC, and When Should You Not?

| Problem | Does SAC Fit? | Conditions / Recommendations |
| --- | --- | --- |
| Shared command queue needing one active worker plus standbys | **Possibly** | Low prefetch, sequential handler, ACK after commit, idempotency |
| Hot account with version-dependent events | **Helpful, yet insufficient** | Sequence gating, source ordering, durable inbox for gaps |
| Many independent orders needing high throughput | **Single SAC queue is a bottleneck** | Partition by `orderId` or competing consumers with ordering guards |
| Consumer HA without building app-level leader election | **Good fit** | Multiple consumer registrations, broker picks active/standby |
| Exactly-once business processing | **Insufficient** | Transactions + idempotency/inbox/outbox |
| Strict FIFO even across retries/DLQ/failover | **Insufficient** | Redefine ordering scope and sequence-preserving protocol |
| Priority/deadline-sensitive workloads | **Depends** | Separate queues/priority tiers or intentional scheduling |
| Telemetry queue where order does not matter | **Usually unnecessary** | Competing consumers, tuned prefetch and backpressure |
| Concurrent processing inside one Pod while keeping per-key order | **Partially** | Per-key executor or partition queues, version checks |
| Ensuring queue survives node failover | **Not SAC's purpose** | Durable/quorum queues, replicas, confirms, monitoring |

**Design decisions should start from the business contract:**

1. **Required ordering scope**: whole queue or per business key?
2. **Acceptable failure modes**: duplicates, delays, missing events, reordering?
3. **Throughput/latency SLOs** and tolerable backlog depth.
4. **Retry/poison-message policy** and maximum key-blocking duration.
5. **Replicas/queue partitions**, broker capacity, queue type, and failover model.
6. **How correctness is measured**: business version/commit order, not just consumer counts.

## 16. Observing SAC in RabbitMQ Management, CLI, and API

Never look solely at a Pod's `Running` status and conclude the active consumer is receiving and processing messages. Under SAC, **a standby Pod can be completely healthy yet receive zero deliveries**, which is expected. Conversely, an active consumer can be stuck processing, causing thousands of messages to accumulate in the queue.

### 16.1. Management UI

In RabbitMQ Management, select the right **vhost**, open `orders.operations`, and check:

1. **Queue type and arguments**: verify `x-single-active-consumer=true`.
2. **Consumer registrations** and active status supported by your UI/version.
3. **Consumer tags, channels, connection names, prefetch, ACK mode**.
4. **Ready/unacknowledged messages**, deliver/ack/redelivery rates, and consumer capacity/utilisation depending on version.
5. **Queue leader/members** if it is a quorum queue.
6. **Oldest message age** (if available), business processing time, and error rate.

Two open connections **do not mean two active consumers**. Conversely, seeing two registered consumers does not mean SAC stopped working; the goal is **exactly one active registration for an available queue**.

### 16.2. Read-Only CLI

Example on vhost `/orders` with an operator account holding read permissions:

```bash
# View queue type, consumer count, backlog, and unacked deliveries.
rabbitmqctl list_queues -p /orders \
  name type consumers messages_ready messages_unacknowledged arguments

# View actual consumer registrations.
rabbitmqctl list_consumers -p /orders

# Find connections/channels by client-provided name.
rabbitmqctl list_connections name user vhost state
rabbitmqctl list_channels connection number consumer_count

# View broker status/alarms; for quorum queues, also check quorum health.
rabbitmq-diagnostics status
rabbitmq-diagnostics alarms
```

Trailing `\` is **POSIX shell** line continuation; in PowerShell place each command on one line. Exact columns and commands vary by RabbitMQ version; check `rabbitmqctl help` in your environment. Never use the CLI to delete/purge queues merely while diagnosing why a queue is slow.

### 16.3. Management HTTP API

Example read endpoints:

```http
GET /api/queues/%2Forders/orders.operations
GET /api/consumers/%2Forders
GET /api/connections
```

`%2Forders` is URL-encoded vhost `/orders`. Responses include `arguments`, `consumers`, consumer/channel metadata, and state; **the exact field indicating active status differs across RabbitMQ versions and queue types**. Never write automation relying on an unverified field against your target broker. Access APIs over TLS with least-privilege permissions, and never expose admin passwords in logs or public docs.

### 16.4. Why "Not Receiving Messages" Alone Does Not Indicate an Error

A standby consumer **normally receives zero deliveries**. Furthermore, an active consumer may receive no messages because the queue is empty, bindings are missing, prefetch is full, the handler is blocked, the consumer is not ready, or publishers stopped sending.

Combine signals when monitoring:

| Signal | Meaning | Key Caveat |
| --- | --- | --- |
| Queue SAC argument | Queue declared with SAC | Does not prove handler is sequential |
| Registered consumer count | How many registrations exist | >1 is normal under SAC |
| Actual active consumer | Consumer currently chosen for deliveries | Check UI/API/CLI fields for your version |
| `messages_ready` | Deliverable backlog | Can spike if active consumer stalls |
| `messages_unacknowledged` | Issued deliveries awaiting ACK | High prefetch holds many outstanding |
| Deliver/ACK rates | Broker-side throughput | Does not prove DB commits are ordered |
| Redelivery/retry/DLQ | Errors and rerouting | Can break business ordering |
| Business version violations | Version/sequence application errors | **Most important correctness metric** |
| Oldest message / inbox gap age | Processing lag and missing-version errors | Often more informative than raw queue count |

### 16.5. Application-Side Metrics

A useful metric set:

```text
sac_consumer_registered{queue,instance}
sac_consumer_active{queue,instance}
ordering_handler_inflight{queue}
ordering_event_processed_total{outcome}
ordering_version_gap_total{queue}
ordering_version_conflict_total{queue}
ordering_duplicate_event_total{queue}
ordering_inbox_pending_count{queue}
ordering_inbox_oldest_gap_age_seconds{queue}
ordering_business_commit_latency_seconds{queue}
```

These are **illustrative application-defined metric names**, not promises that RabbitMQ/Spring exports all of them. Never put `eventId` or `orderId` into unbounded Prometheus labels due to high cardinality. Keep IDs in structured logs/traces for per-event investigation; aggregate metrics by queue/instance/outcome.

## 17. Runbook: When a SAC Queue Is Slow, Fails to Switch Active, or Processes Out of Order

In operations, distinguish **consumer registration failover**, **capacity bottleneck**, and **business ordering violation**. They share symptoms like growing backlogs, yet require completely different fixes.

### Step 1 — Verify the Right Queue and Arguments

- Confirm queue name/vhost, queue type, and `x-single-active-consumer`.
- Verify exchanges/bindings/routing keys actually deliver messages to the expected queue.
- If the broker raises `406 PRECONDITION_FAILED` on declare, compare arguments on the existing queue; **never delete a queue** holding data just to boot the app.
- If settings mismatch expectations, identify the topology owner/IaC and plan a migration.

### Step 2 — Check Registrations and Active Status

- Are any consumers registered? If `consumers=0`, check the Spring listener container/Java subscription, read permissions, and channel/connection errors.
- Multiple registrations with one active? That may be **SAC working as designed**.
- Which Pod/node holds the active consumer, and is its connection/channel healthy?
- In a lab test, did a standby take over after cancelling/closing the active consumer?
- On quorum queues, check leader/members/quorum availability before blaming SAC.

### Step 3 — Check Prefetch, Parallel Execution, and ACK Behavior

If `messages_unacknowledged` climbs, the active consumer may be holding many deliveries or blocked on DB/API:

1. Check effective `basicQos`/`prefetchCount` and in-flight handler count.
2. Check for `@Async`, executors, Reactor/Rx futures, or thread pools behind the listener.
3. Confirm whether **ACK happens after commit or right upon enqueuing a task**.
4. Check for `basicAck(..., multiple=true)` under parallel execution.
5. Check for channel shutdowns (`406 unknown delivery tag`) or consumer acknowledgement timeouts.

An active consumer with `prefetch=100` and 100 async workers **cannot be considered sequential** merely because the queue enables SAC.

### Step 4 — Trace Real Source-Side Ordering Bugs

If the DB wrote `version=11` before `version=10`, check:

- Did the producer assign versions strictly per transaction commit/order?
- Are multiple outbox relay workers claiming events for the **same `orderId`**?
- Are publishers sending across multiple connections/channels?
- Did a publish-confirm timeout retry cause an older event to arrive late?
- Did a publisher bypass key-based partitioning or change partition count during deploy?

Out-of-order **before enqueue** cannot be repaired by SAC on the consumer side. Fix **source sequencing**, enforce key/version checks, and track gaps.

### Step 5 — Classify Redeliveries and Retries

- Is a message hitting `basicNack(requeue=true)` repeatedly in a hot loop?
- Did a TTL retry queue return an older-version event after a newer version?
- Did an operator re-drive DLQ messages to the wrong exchange/routing key?
- Does the consumer have idempotency to handle messages committed before a lost ACK?
- Are queue priorities or consumer priorities changing message/consumer selection unexpectedly?

**Never force consumers to ACK unvalidated events just to "lower Ready."** When holding future versions, persist to a durable inbox and ACK **after durable handoff**, never in RAM.

### Step 6 — Recovery and Verification

| Root Cause | Fix | Recovery Evidence |
| --- | --- | --- |
| SAC missing on queue | Update topology via backlog-preserving migration | Argument set, one active/queue |
| No active registration | Restore listener/channel/permissions | Consumer registered/active and delivering |
| Active handler hung | Enforce timeouts, fix DB/API dependency, clean shutdown | Unacked/oldest age drops, valid commits resume |
| Prefetch/async inverted completion | Cap concurrency, serial executor, or per-key partitions | Versions commit sequentially |
| Outbox published versions out of order | Lock/route per key, keep commit sequence | Enqueue/delivery order and DB versions match |
| Retry/DLQ returned old event late | Per-key gating, scoped inbox/replay, idempotency | No invalid state transitions |
| Failover caused duplicates | Deduplicate by `eventId`, commit before ACK | Zero duplicate side effects |
| Hot partition | Re-evaluate partitioning/capacity without splitting keys mid-backlog | Per-key SLAs and age recover |
| Quorum/leader unavailable | Recover cluster, never delete replicated queue | Quorum healthy, confirms/deliveries resume |

An incident closes only when **business version state is consistent** and backlog/latency meet SLOs—not merely when Pods look `Running` or `consumers=3`.

## 18. Failure Matrix: What SAC Solves and What It Does Not

| Scenario | How SAC Helps | What SAC Does Not Solve | Complementary Mechanism |
| --- | --- | --- | --- |
| Two Pods register on the same queue | Only one active receives deliveries | Does not prove sequential transaction commits | Prefetch/handler strategy |
| Active consumer loses connection | Standby can take over | Unacked deliveries can redeliver, duplicate effects | Idempotency/`eventId` |
| Active consumer is slow yet alive | Keeps one active, prevents unintended spillover to standby | **Does not raise throughput** when adding standbys | Capacity, partitioning |
| Active consumer `prefetch=50`, 50 async tasks | Single delivery stream | Completion can invert | Serial processing/per-key gate |
| Two publishers send version 11 before 10 | Nothing | Out-of-order enqueue already occurred | Ordered outbox, version checks |
| Version 9 arrives before 8 | Nothing | Gap can stall the queue | Durable inbox + reconcile |
| TTL retry brings A2 back after A3 | Nothing | Retry breaks sequence | Per-key hold/replay logic |
| High-priority message overtakes regular ones | Nothing | Dequeue order can change | Separate priority lanes/sequences |
| Consumer ACKs before commit | Nothing | Crash can lose work | Commit before ACK/durable handoff |
| Publisher confirm timeout | Nothing | May republish duplicates | Outbox + idempotency |
| Quorum queue loses majority | Nothing | Broker cannot serve queue | Cluster/quorum recovery |
| Queue accidentally deleted | Nothing | Old backlog does not auto-resurrect | RBAC, backup/source of truth |
| Many independent orders need throughput | One active/queue | Global serialization limits throughput | N partitions by `orderId` |
| Independent Billing and Audit groups | Per-queue SAC | No global ordering across groups | Workflow/version coordination |

### Relationship with Publisher Confirms

Publisher confirms verify **broker publish handling per queue/routing semantics**; they do not prove the SAC consumer received, ACKed, or finished business work. When a producer needs confirmation that `order.version=8` applied, track **business completion** (DB state, completion events, APIs) rather than waiting on publisher confirms indefinitely.

## 19. Practice Labs Verifying SAC and Ordering Limits

**Scope:** run only on **development/test** RabbitMQ instances, isolated vhosts, and synthetic data. Never delete production queues, drop quorum/leaders on live clusters, or inject test messages into live business queues. Use unique `eventId` and `orderId` values per run and log **enqueue/delivery/start/commit/ACK** to compare order.

### Lab 1 — One Active, Multiple Standbys

1. Create queue `lab.orders.operations` with `x-single-active-consumer=true`.
2. Open three consumer registrations on **three independent test connections**, manual ACK.
3. Set `prefetch=1` with a synchronous handler; publish 10 messages in order.
4. Check Management UI/CLI: **three registrations**, yet **one active consumer** per queue/version semantics.
5. Compare delivery logs across all three instances.
6. Stop/cancel all consumers temporarily to verify backlog stays queued under durable topology.

**PASS:** registration count > 1, yet the broker does not split messages across all three while SAC works properly.

### Lab 2 — Active Consumer Disconnects, Standby Takes Over

1. Create a SAC test queue, open consumers A/B, and identify the **actual active** consumer via broker UI/API.
2. Publish a message with `eventId=lab-2`; have the handler **simulate committing to a test DB without ACKing yet**.
3. Close **only the lab active consumer's connection** after confirming an unacked delivery exists.
4. Watch the broker promote a standby when queue conditions allow.
5. On redelivery, log `redelivered` flag, **new delivery tag**, and event ID.
6. Deduplicate by event ID so the side effect never runs twice; ACK on the new channel.

**PASS:** failover resumes consumption without app-driven registration loops; duplicate effects are prevented. Delivery tags need not match across failover.

### Lab 3 — `prefetch=10` and Parallel Processing Break Commit Order

1. SAC test queue with **one active consumer**, `prefetch=10`.
2. Publish A1, A2, A3 with `orderId=A`, versions `1, 2, 3`.
3. In the handler, use 3 futures/threads; make A1 slower than A2/A3 using simulated delays.
4. Record `delivered`, `started`, and `committed` timestamps.
5. Observe **all deliveries reached one registration**, yet completion can become A3 → A2 → A1.
6. Switch to synchronous handler + `prefetch=1`, repeat, and compare.

**PASS:** explain why **SAC does not serialize tasks**, and why DB version protection is mandatory.

### Lab 4 — Early ACK Despite `prefetch=1`

1. SAC consumer with manual ACK and `basicQos(1)`.
2. Handler receives A1, submits business work to an executor, and **intentionally ACKs immediately** in the test vhost.
3. Observe A2 can be delivered while task A1 has not committed yet.
4. Simulate a process crash right after ACK to illustrate the risk of losing in-memory work.
5. Fix the handler to commit/durably hand off before ACK and re-test.

**PASS:** understand that prefetch bounds **unacked deliveries**, not background tasks the app already ACKed early.

### Lab 5 — Bulk ACK `multiple=true` Confirms Unfinished Work

1. In the lab, let the active consumer receive 3 consecutive delivery tags `t1, t2, t3` with sufficient prefetch.
2. Let task `t3` complete before task `t2`.
3. Intentionally call `basicAck(t3, true)` while `t2` is uncommitted.
4. Observe `t2` is considered ACKed by the broker; subsequently ACKing `t2` can close the channel with `406`.
5. Fix to single-delivery ACK (`multiple=false`) on the owning channel.

**PASS:** never use bulk ACK without proof that the entire outstanding prefix completed.

### Lab 6 — Version 9 Arrives Before Version 8

1. Test database starts at `orderId=X, version=7`.
2. Publish event version 9 before version 8 (intentionally simulating producer reordering).
3. A SAC `prefetch=1` consumer hits version 9; test why **waiting indefinitely inside the handler** stalls version 8 behind it.
4. Add a **durable inbox** table storing event version 9; commit the record before ACKing delivery 9.
5. Consumer receives version 8 and applies it; the inbox processor applies version 9 afterward.
6. Verify the DB transitions 7 → 8 → 9, never committing 9 from state 7.

**PASS:** avoids deadlock without sacrificing correctness via premature ACKs lacking durable storage.

### Lab 7 — TTL/DLQ Retry Makes an Event Arrive Late

1. Publish A1, A2, A3 for the same order, versions 1–3.
2. Force A2 to fail transiently and route to a delayed retry queue in the lab.
3. Observe A3 can deliver/commit before A2 returns if no version gate exists.
4. Add hold/gap logic refusing to commit version 3 while 2 is missing.
5. When retried A2 returns, apply 2 then 3 in transaction/sequence order.
6. Audit DLQ and re-drive routes so unrelated consumer groups are not duplicated.

**PASS:** explain why SAC does not protect ordering once an event leaves the main queue for retry.

### Lab 8 — Multiple Partitions and Hot Key Limits

1. Create 4 queues `lab.orders.p0`…`p3`, each with SAC enabled and two registrations.
2. Route 100 order IDs via the same stable hash function into a fixed partition per key.
3. Process each partition sequentially by version; observe parallel execution across partitions.
4. Direct 80% of traffic to one `orderId` and measure lag on the hot-key partition.
5. Add standbys to the hot partition and check whether throughput actually increases.
6. Design a migration scaling N from 4 to 8 **without processing the same key concurrently on two queues**.

**PASS:** explain hot-key limits and why changing partition counts requires a drain/epoch plan.

### Lab 9 — Spring AMQP: Multiple Pods, Only One Active

1. Build a Spring Boot test app with `QueueBuilder.durable(...).withArgument("x-single-active-consumer", true)`.
2. Configure the listener container with `concurrentConsumers=1`, `prefetch=1`, and `AcknowledgeMode.AUTO`.
3. Start two replicas in the lab; inspect consumer registrations and active status.
4. Keep one replica standby, confirming it stays healthy despite receiving zero deliveries.
5. Gracefully stop the active Pod; observe failover and DB results.
6. Intentionally test an `@Async void` handler returning early to see how AUTO can ACK prematurely; fix it to complete synchronously or via proper async ACK.

**PASS:** framework container manages registrations cleanly with no custom competing `basicConsume` loops and without flagging standbys unhealthy.

### Lab 10 — Classic SAC vs. Quorum SAC with Consumer Priority

1. Prepare two test queues appropriate for your RabbitMQ version: one classic SAC, one quorum SAC.
2. On each queue, register consumers with varying `x-priority` per client API support.
3. Record the initial active consumer, then register a higher-priority consumer.
4. Observe differences in active selection/preemption between classic and quorum per your **running version's docs**.
5. Stop the active consumer and observe standby takeover; verify outstanding deliveries/ACKs/idempotency.

**PASS:** never assume consumer priority yields identical preemption across all queue types or versions; back claims with logs/metrics.

### General Acceptance Criteria

| Test Area | Criterion |
| --- | --- |
| SAC registration | One active consumer per SAC queue, multiple standbys allowed |
| ACK | ACK on the owning channel/tag after commit or durable handoff |
| Failover | No lost source of truth, tolerates redeliveries/duplicates |
| Concurrency | Test proves completion order can invert under async execution |
| Sequence | Never applies version N+1 before N when business rules forbid it |
| Retry/DLQ | Gaps/retries neither cause hot requeues nor invalid state updates |
| Partitioning | Same key hits the same partition within a routing epoch |
| Capacity | Measures backlog, oldest age, hot partitions, and throughput |
| Spring lifecycle | Standbys not flagged unhealthy, container manages recovery |
| Safety | Production queues/clusters untouched |

## 20. Case Study: SAC Still Allowed an Order to Transition Out of Order

A Logistics service receives events on a quorum queue `shipments.operations` with `x-single-active-consumer=true`. Three replicas register listeners, each configured with a 16-worker thread pool and `prefetch=32`. The team expects SAC to enforce `PACKAGE_CREATED → PICKED_UP → DELIVERED`.

### Simulated Timeline

```text
09:00:00  Producer publishes order-123 version=10 PACKAGE_CREATED.
09:00:01  Producer publishes order-123 version=11 PICKED_UP.
09:00:02  Producer publishes order-123 version=12 DELIVERED.

09:00:03  Broker delivers 10, 11, 12 to THE ONE active consumer.
09:00:03  Active consumer submits 3 tasks to thread pool.
09:00:04  Task v12 commits DELIVERED first due to fast DB/API response.
09:00:05  Task v11 commits PICKED_UP, regressing state.
09:00:06  Task v10 commits PACKAGE_CREATED, regressing further.
09:00:07  All three deliveries ACK; queue ready=0.
```

**RabbitMQ handled SAC properly:** only one consumer registration received deliveries. **The application failed** because it processed/committed multiple versions for the same `orderId` in parallel without enforcing business ordering.

### Diagnosis

Evidence to collect:

1. Queue arguments proving SAC is enabled.
2. Consumer active status confirming only one registration received deliveries.
3. Application logs with `orderId`, `eventId`, `version`, `handler-start`, `commit`, and `ACK`.
4. `prefetch=32`, allowing up to 16 in-flight threads.
5. Database lacked conditional update `version=current+1`.
6. Publisher/outbox likely sent in order; **the bug occurred post-delivery**.

### Remediation

- **Immediate:** reduce processing concurrency or make the handler synchronous with low prefetch; stop backward version writes.
- **Business fix:** enforce event `version`, conditional DB transactions, idempotency, and durable gap handling.
- **Throughput optimization:** partition by `orderId` across independent orders; each partition uses SAC/serial processing while partitions run concurrently.
- **Audit retries:** if one version fails, ensure later versions do not bypass it via retry queues.
- **Regression test:** emit 10→11→12 while intentionally making task 12 fastest; final DB state must be version 12 with a valid transition history.

**Lesson:** never judge ordering health by `queue depth=0` or consumer ACK rate. A system can ACK every message **and still commit data out of order**.

## 21. Common Design Pitfalls

| Mistake | Consequence | Alternative |
| --- | --- | --- |
| Assuming SAC = one task running at a time | Async threads still finish out of order | Control executors/prefetch and versions |
| `prefetch=1` yet ACKing right after `executor.submit` | Broker sends next message before task finishes | ACK after commit/durable handoff |
| Adding 20 standbys when active is DB-bound | Backlog does not shrink | Fix downstream/capacity, partition by key |
| Treating idle standby as broken | Restart storms/registration churn | Health checks distinguishing registered vs. active |
| Using `exclusive consumer` to mimic SAC | Other consumers rejected instead of standing by | Use SAC queues for active/standby |
| Setting SAC via a message header | Broker ignores it for consumer scheduling | Declare `x-single-active-consumer` on the queue |
| Toggling SAC via runtime policy | Not a reliable mechanism for SAC | Queue argument plus migration |
| Redeclaring existing queue with SAC and ignoring 406 | Channel crashes / topology mismatch | Backlog-safe migration |
| Using `multiple=true` across async workers | Premature ACKs, unknown tags, lost redeliveries | `multiple=false` or prefix coordinator |
| Reusing old `deliveryTag` after failover | Unknown tag or ACKing wrong message | Per-new-channel tags, durable `eventId` |
| TTL retry letting later versions advance | Business state inverts | Per-key sequence gating/hold |
| Blocking indefinitely on a gap with `prefetch=1` | Missing earlier version behind it never delivers | Durable inbox/reconciliation |
| Deduplicating solely by `eventId` | Fails to check version/causal order | Dedup + ordered version/transition checks |
| Changing hash partition count mid-deployment | Same key hits two queues simultaneously | Routing epochs/migration/drain |
| Using consumer priority to enforce ordering | Priority selects consumer, not DB commit order | Source sequence + transactions |
| Holding messages unacked indefinitely to "preserve order" | Consumer timeouts, head-of-line blocking | Bounded retries/durable inbox |
| Purging DLQ to hide ordering errors | Destroys evidence and messages needed for reconciliation | Quarantine + targeted re-drive |
| Treating publisher confirm as business completed | Reports success prematurely | Completion events/business state |

## 22. Safe Deployment: Restarts, Quorums, Load Limits, and Permissions

SAC is often chosen for **standby takeover when an active consumer drops**. Yet standby readiness does not protect queue data or business state against all failures. Safe operations also require **lifecycle management, durable storage, quorum health, and topology permissions**.

### 22.1. Rolling Deployment

Suppose three Pods subscribe to the same SAC queue:

```text
Pod A: ACTIVE, processing order-42 version=8
Pod B: STANDBY
Pod C: STANDBY

Kubernetes sends SIGTERM to Pod A:
  -> A stops taking new deliveries per lifecycle
  -> in-flight handler attempts to finish / commit
  -> A ACKs if delivery and channel remain valid
  -> A cancels consumer / closes connection
  -> RabbitMQ promotes a standby consumer
  -> If A did not ACK, delivery may redeliver
```

**Set a bounded deadline** for graceful shutdown; if killed by `SIGKILL`, final callbacks/ACKs will not run. Ensure promoted consumers enforce **idempotency** and `version` guards. Do not assume every unacked delivery always finishes before a Pod terminates; applications must tolerate controlled redeliveries.

When a Spring listener container manages consumers, use container/`RabbitListenerEndpointRegistry` lifecycle rather than manually tearing down connections underneath handlers or running parallel `basicConsume` loops. Ensure health checks do not mark healthy standby Pods down and restart them continuously.

### 22.2. Quorum Failover Differs from Consumer Failover

With quorum queues, two distinct transitions can occur:

- **Consumer failover**: the broker selects another consumer registration as active.
- **Queue leader failover**: RabbitMQ members elect a new leader for the replicated queue when a node/leader drops.

These can happen independently or together. When a cluster loses quorum, a healthy active consumer **cannot restore queue availability**. Never delete/redeclare a quorum queue simply because a standby did not promote on cue; inspect queue health, leader/members, network, and resource alarms.

### 22.3. Backpressure and Head-of-Line

A SAC queue whose throughput trails publish rate accumulates backlog. Publishers may still receive publisher confirms while the queue has capacity, because **broker acceptance** is not consumer completion.

Enforce:

- Admission limits at HTTP/API boundaries or upstream batches.
- Publisher confirms and bounded in-flight publish counts.
- Transactional outbox quotas and backlog-age alerts.
- Queue size/TTL/overflow and DLX aligned with data policy—**never** configure silent drops on critical messages.
- Tuned consumer prefetch, handler timeouts, and outstanding caps.
- Business completion SLOs **per key/partition**, not just overall ACK rate.

If a partition runs hot, adding standbys on that partition does not add active consumers. Improve per-key processing throughput or redesign the domain contract while preserving order.

### 22.4. Least Privilege and Sensitive Data

- Publishers need **write** on the target exchange; consumers need **read** on the queue; only topology owners need **configure** permissions.
- Never grant queue deletion permissions to every consumer just so they "self-heal" mismatched declarations.
- Isolate test vhosts/queues from production; never induce quorum loss, delete queues, or re-drive real data for testing.
- Avoid logging sensitive payloads, access tokens, card numbers, or personal data; log minimal IDs/correlations and versions needed for reconciliation.
- `orderId`/`eventId` belong in access-controlled structured logs; never turn per-event values into unbounded-cardinality Prometheus labels.

### 22.5. Bounded Error-Handling Mechanisms

If one event for key A is poisoned, stalling the whole shared queue blocks unrelated keys B/C. Yet letting A2 bypass A1 breaks key A's correctness. Therefore:

1. Define a **per-key error-handling deadline** and authority for skipping/compensating events.
2. Provide a **durable inbox/quarantine** and source reconciliation workflow.
3. Let other keys progress only where partitioning/processing supports it without breaking causal order on the failing key.
4. Track **oldest gap age, pending keys, DLQ counts, and source sequences**.
5. Re-drive only through the **intended key/consumer group path** to avoid duplicating groups that already finished.

A reliable ordering system explicitly defines **when it waits**, **when it may skip**, and **what evidence authorizes advancing to the next version**.

## 23. Review Questions and Design Exercises

1. **What is Single Active Consumer?** If a SAC queue has three registered consumers, are all three receiving deliveries simultaneously?
2. Why does SAC differ from **exclusive consumer** (`basicConsume(exclusive=true)`) and **exclusive queue**?
3. Which argument enables SAC at queue declaration? Can it be enabled via a message header or broker policy?
4. If an existing queue lacks SAC, is redeclaring with the same name and `x-single-active-consumer=true` a safe migration?
5. Must **enqueue order**, **delivery order**, and **business commit order** always match? Give a counterexample.
6. A SAC queue has an active consumer with `prefetch=20` and 20 async workers. Does SAC guarantee transactions commit in order?
7. With `prefetch=1`, if the handler ACKs right after `executor.submit`, is business completion order preserved?
8. The active consumer hits its prefetch limit yet stays alive; do standby consumers pull backlog to raise throughput?
9. Consumer A commits to the DB and loses connection before ACK. When B becomes active, what must B do with the redelivered `eventId`?
10. Why must channel A's delivery tag never be ACKed on channel B after failover?
11. Compare `basicAck(tag, false)` and `basicAck(tag, true)` during concurrent processing.
12. Version 9 arrives before version 8 on a `prefetch=1` queue containing both. Why can holding 9 unacked while waiting for 8 deadlock?
13. If A2 retries through a TTL queue while A3 proceeds, does SAC preserve A2 → A3 order? What else is required?
14. Does `eventId` deduplication by itself ensure version 8 applies before version 9?
15. When two publishers send versions 11 and 10 out of order, can SAC fix the enqueue order?
16. A business needs per-`orderId` ordering only, not global order. Design a scalable throughput solution preserving same-key order.
17. What risk arises for a given `orderId` if `partitionCount=4` changes to `8` while backlog remains?
18. If one key generates 90% of traffic, does adding standby consumers to that SAC queue boost throughput?
19. How does **consumer priority** differ from **message priority** and SAC? Do classic and quorum SAC share identical priority behavior?
20. Why can a Spring `@RabbitListener` container report `isRunning()` while receiving zero messages normally under SAC?
21. With Spring `AUTO` ACK and an `@Async void` handler offloading work, when may the broker treat the delivery as settled?
22. RabbitMQ Management reports queue `ready=0` and high consumer ACK rate, yet the DB recorded `SHIPPED → PAID`. Did ordering succeed?
23. How does a quorum queue leader differ from an active consumer?
24. When a SAC queue builds a long backlog, which metrics distinguish **hot key**, **slow handler**, **consumer offline**, and **source sequence gap**?
25. If business rules require an exact-once state transition, why is SAC insufficient without transactions/idempotency?

**Key hints:** (1) one active registration per queue; (2) standby registrations vs. exclusivity; (3) queue argument; (4) no, needs migration; (5) async handlers invert completion; (6) no; (7) no; (8) usually no; (9) dedup/commit then ACK with new tag; (10) channel-scoped tags; (11) bulk ACK can settle prematurely; (12) version 8 cannot be delivered; (13) no, needs sequence/hold; (14) no; (15) no; (16) key partitioning + serial commit; (17) key can switch queues mid-backlog; (18) no; (19) consumer selection vs. message dequeue, queue types differ; (20) standby is normal; (21) when method returns, before background task finishes; (22) no; (23) Raft leader vs. consumer registration; (24) consumer active, ready/unacked, version gaps, oldest age, handler latency; (25) needs durability and duplicate/order handling.

## 24. Production Readiness Checklist

| Question | Acceptance Criterion |
| --- | --- |
| Is required order defined queue-wide or per business key? | Explicit contract, e.g., `orderId` + `version` |
| Are publish/enqueue/delivery/commit/ACK orders distinguished? | Yes, with tracing correlating all stages |
| Is `x-single-active-consumer` actually set on the queue? | Argument verified on right vhost/type |
| Is queue topology ownership clear? | No conflicting redeclarations or backlog deletions |
| Is classic/quorum queue type chosen appropriately? | Failover/consumer priority tested for target version |
| Are registration counts and one-active-per-queue verified? | Checked via actual RabbitMQ status |
| Do standby Pods pass health checks properly? | Not restarted merely for receiving zero deliveries |
| Are active consumer prefetch/concurrency tuned for ordering? | `prefetch=1` and synchronous when sequential needed |
| Do handlers ACK only after commit or durable handoff? | No fire-and-forget followed by early ACK |
| Is bulk ACK `multiple=true` avoided during parallel tasks? | Yes, or prefix completion coordinator proven |
| Are old delivery tags avoided after reconnect/failover? | Channel generations managed cleanly |
| Do publishers preserve per-key source event order? | Outbox/relay sequencing or equivalent |
| Is idempotency enforced for duplicate publishes/redeliveries? | Durable `eventId` within transactions |
| Are version/conditional updates blocking out-of-order commits? | Yes, never regressing business state |
| Is there a gap-handling policy? | Durable inbox/reconciliation or safe hold |
| Do retry/DLX/DLQ preserve per-key causal rules? | Tested failing A2 before A3 |
| When partitioned, are hash function and count stable? | Epoch/migration plan exists |
| Are hot keys and head-of-line blocking measured? | Per-partition latency/backlog metrics |
| Are throughput/backpressure and outbox quotas configured? | Prevents unbounded backlogs |
| Are registered/active consumers and queue health monitored? | Not just process liveness |
| Are runbooks ready for `406`, quorum loss, retries/gaps? | Never purge/delete live data |
| Was active failover lab-tested? | Verified redelivery/idempotency |
| Were async reordering and version 9 before 8 tested? | Regression tests in place |
| Are payloads/logs/admin permissions secured? | RBAC/TLS enforced, no sensitive data leaks |
| Is business ordering correctness measured? | Version violation rate tracked, not just ACK rate |

## 25. Summary

**Single Active Consumer** lets RabbitMQ keep **one consumer registration active to receive deliveries from a queue**, while allowing standby consumers to remain registered for failover. It is ideal when a queue needs **controlled dispatch** and **consumer failover** without building custom application-level leader election.

However, **one active consumer does not mean one business transaction at a time**. `prefetch > 1`, thread pools, futures, premature ACKs, publisher reordering, redeliveries, retry/DLX flows, message priorities, and failovers can all make **commit order** diverge from queue order. For order-sensitive work, a conservative baseline is **synchronous handlers, low prefetch, and ACK after commit**; for high throughput, **partition by a stable key** and enforce correctness with **event IDs, versions/sequences, conditional transactions, durable inboxes, and reconciliation**.

Before enabling SAC, ask **whether you need one active consumer, one delivery order, or one business order.** These are three distinct requirements. Test both happy paths and failure cases: **active consumer crashes, lost ACKs, out-of-order sources, TTL retries, hot partitions, and Kubernetes rolling deployments**. A sound system both recovers work reliably and never corrupts business state order.

### References

- [RabbitMQ – Consumers](https://www.rabbitmq.com/docs/consumers): consumer lifecycle, Single Active Consumer, exclusive consumers, and consumer priorities.
- [RabbitMQ – Queues](https://www.rabbitmq.com/docs/queues): queue properties, arguments, and message distribution.
- [RabbitMQ – Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): limiting unacknowledged deliveries and QoS.
- [RabbitMQ – Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): delivery tags, ACK/NACK, `multiple`, publisher confirms.
- [RabbitMQ – Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): quorum replication, consumer semantics, and failover.
- [RabbitMQ – Priority Queues](https://www.rabbitmq.com/docs/priority): classic message priorities and ordering limits.
- [RabbitMQ – Negative Acknowledgements](https://www.rabbitmq.com/docs/nack): requeue and negative acknowledgements.
- [RabbitMQ – Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): retry/dead-letter routing.
- [RabbitMQ Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): Java `basicConsume`, channel lifecycle, recovery, and consumer ACK.
- [Spring AMQP – Asynchronous Consumer](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): listener containers and concurrency.
- [Spring AMQP – Listener Container Attributes](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): prefetch, acknowledgement, and container configuration.
- [Spring AMQP – Configuring the Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): queue/exchange/binding declarations and `RabbitAdmin`.

# Single Active Consumer and Failover When an Active Consumer Stops

When multiple instances of an application consume from a RabbitMQ queue, the broker normally distributes deliveries across multiple consumers to **share load**. However, not every workload suits parallel processing: some tasks need lower state contention, more predictable processing order, or strictly one consumer receiving messages while others remain ready to take over. RabbitMQ supports **Single Active Consumer (SAC)** for this scenario.

With SAC, **a queue can have multiple registered consumers, yet at any point in time the broker selects only one active consumer to receive new deliveries from that queue**. The remaining consumers sit in a waiting state (*standby*). When the active consumer becomes unavailable under conditions detected by the broker, RabbitMQ can promote another registered consumer to active without requiring the application to build its own leader election for message delivery.

This lesson belongs to the **Message Consuming** chapter of module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`, supporting asynchronous messaging with exchanges, queues, bindings, and Java/Spring AMQP. We cover declaring SAC, observing failover, handling ACK/NACK, prefetch, redelivery, retry/dead-lettering, quorum queues, security, and clustering. Crucially, you must understand **what SAC guarantees and what it does not**.

## 1. What Problem Does SAC Solve?

Suppose Order Service publishes `orders.created` events to exchange `orders.events`, bound to queue `billing.ordered`. Billing Service runs three instances and wants to keep multiple instances online, yet have **only one instance receive messages at a time**.

**Without SAC — standard competing consumers:**

```mermaid
flowchart LR
    P["Order Service"] --> E["orders.events / exchange"]
    E --> Q["billing.ordered / queue"]
    Q --> C1["Billing-1 gets M1, M4"]
    Q --> C2["Billing-2 gets M2, M5"]
    Q --> C3["Billing-3 gets M3, M6"]
```

The diagram shows one possible dispatch schedule, not a guaranteed round-robin split. Multiple consumers can receive and process messages simultaneously; M2 can finish before M1 if the second worker is faster.

**With SAC — one active consumer, others on standby:**

```mermaid
flowchart LR
    P["Order Service"] --> E["orders.events / exchange"]
    E --> Q["billing.ordered / queue (SAC)"]
    Q -->|"New deliveries"| A["Billing-1 / ACTIVE"]
    Q -.->|"Standby: receives no deliveries"| B["Billing-2 / WAITING"]
    Q -.->|"Standby: receives no deliveries"| C["Billing-3 / WAITING"]
```

If `Billing-1` leaves or its connection/channel closes, RabbitMQ can promote `Billing-2` or `Billing-3` to active. The queue and unfinished messages do not become a different queue merely because the active consumer changed.

### Four Concepts Often Confused

| Concept | Meaning | Does SAC provide this? |
| --- | --- | --- |
| **Single active delivery target** | Broker sends new deliveries from one SAC queue to only one active consumer at a time | **Yes** |
| **Consumer high availability** | A standby consumer can take over when active becomes unavailable | **Yes**, if a healthy standby and available queue exist |
| **Mutual exclusion for all side effects** | Impossible for two processes to mutate the same business data concurrently | **No**; the old process may still be executing outside the broker after handover |
| **Exactly-once and strict commit order** | Every event processed once, all DB commits strictly FIFO | **No**; still requires timely ACK, idempotency, and concurrency control |

**SAC is scoped per queue.** Two distinct SAC queues still each have their own active consumer, and one exchange can route the same event into both queues. If a task must be processed by strictly one worker group, design **one queue** matching that responsibility.

## 2. How Is SAC Enabled?

In RabbitMQ AMQP 0-9-1, SAC is configured via an **optional queue argument**:

```text
x-single-active-consumer = true
```

This argument is supplied **when declaring the queue**. In RabbitMQ versions supporting SAC on classic/quorum queues, the broker picks one active consumer and holds other consumers in waiting state.

Example declaring a durable classic queue with the Java Client:

```java
Map<String, Object> arguments = Map.of(
        "x-single-active-consumer", true
);

channel.queueDeclare(
        "billing.ordered", // queue name
        true,              // durable
        false,             // exclusive
        false,             // autoDelete
        arguments
);
```

### Important Conditions

1. **Declare upfront.** SAC is a queue topology attribute, not a parameter passed to `basic.consume`. Do not expect the broker to toggle SAC just because a consumer registers with a special name.
2. **Cannot be arbitrarily altered on an existing queue.** If `billing.ordered` was created without SAC, re-declaring the same name with `x-single-active-consumer=true` is not a valid in-place migration; the broker can return `406 PRECONDITION_FAILED` for mismatched arguments.
3. **Do not use a policy to enable SAC.** RabbitMQ requires this argument at queue declaration; do not plan a rollout expecting a policy to convert existing queues to SAC.
4. **Provision enough standby consumers.** If only one consumer registers, SAC provides no consumer failover. Multiple pods where only one consumer successfully connects also yield no redundancy.
5. **The queue itself must remain available.** SAC governs consumer selection; it **does not replace replication, quorum, network recovery, or broker permissions**.

For queues already holding production data, changing SAC mode typically requires **a new queue and a reconciled migration plan**. Never delete an old queue with unacked messages just to fix a declaration mismatch.

## 3. Active, Standby, and Handover Lifecycle

A simplified state model:

```mermaid
stateDiagram-v2
    [*] --> Registered: basic.consume
    Registered --> Waiting: Not selected
    Registered --> Active: Selected
    Waiting --> Active: Broker promotes
    Active --> Unavailable: Cancel / channel-close / connection loss
    Unavailable --> [*]: No consumers remain
    Active --> Waiting: Demoted per supported mechanism
    Waiting --> [*]: Consumer unsubscribes or disconnects
```

This diagram illustrates **broker-side subscription/delivery state**, not a state machine with mandatory client APIs you must implement. On each SAC queue, the broker manages which consumer is active; applications should never assume the first consumer to connect is guaranteed to be chosen.

### Events That Can Trigger Handover

| Event | Expected behavior | Things to watch |
| --- | --- | --- |
| Active consumer unsubscribes via `basic.cancel` | Broker can select another registered standby | Selection follows queue type/version; handle unacked deliveries properly |
| Channel holding active consumer closes | Consumer is no longer active; standby can take over | Unacked deliveries on the closed channel may be requeued/redelivered |
| Active consumer's TCP/AMQP connection drops | Broker detects consumer loss and promotes standby if available | Detection time depends on network/heartbeats; final outcome may be uncertain |
| Active consumer process stops or container is killed | Once broker detects connection loss, another consumer becomes active | Old process may have committed DB before ACKing |
| Broker node / quorum queue leader fails | Queue must recover availability before continuing deliveries | Instant handover is not guaranteed while queue is unavailable |
| Active consumer **processes very slowly yet stays connected** | Usually **does not** fail over solely for being slow | Broker cannot reliably tell business logic is "hung" if the connection is valid |
| Active consumer hits prefetch credit due to unacked messages | Consumer gets no more messages until credit frees up | Standby does not automatically steal work from active just because prefetch is full |

**SAC is not a business-progress watchdog.** If the active consumer keeps its connection/channel open while failing to ACK or hanging on the database, delivery pauses even with multiple standbys waiting. Monitor processing latency, unacked counts, and consumer health, and actively cancel/close stuck consumers rather than expecting SAC to detect hangs automatically.

### When Does RabbitMQ Know the Active Consumer Died?

During a clean process shutdown, the client cancels the consumer or closes the channel/connection, so the broker knows immediately upon processing that frame. On **unclean network drops**, the broker relies on TCP closure, socket errors, AMQP heartbeats, and internal checks to detect dead connections. Thus **failover has no fixed latency** and is never guaranteed to be "instantaneous".

In Kubernetes deployments, a forcibly killed pod vs. one that drains and cancels cleanly before exiting will behave differently during failover. Test controlled shutdowns, network partitions, and node failovers—not just `kubectl delete pod`.

## 4. SAC vs. Exclusive Consumers, Consumer Priority, and Other Queues

### 4.1. SAC Compared to Exclusive Consumer

AMQP 0-9-1 allows a consumer to subscribe with `exclusive=true`. An exclusive consumer **prevents other consumers from subscribing to that queue** while exclusivity holds. This differs from SAC, where multiple consumers register and wait for failover.

| Feature | SAC (`x-single-active-consumer=true`) | Exclusive consumer (`basic.consume exclusive=true`) |
| --- | --- | --- |
| Configuration level | Queue attribute at declaration time | Consumer parameter at registration time |
| Allows multiple registered consumers? | **Yes**, one active, others standby | Typically **no**; additional subscriptions are rejected |
| Broker promotes standby when active drops? | **Yes**, if registered consumers and healthy queue exist | No standby registered via the same mechanism |
| Focus | One consumer receives new deliveries, with standbys ready | Exclusive consumption by one consumer |
| Quorum queues | Supports SAC | Does not rely on classic exclusive consumer for quorum failover |

SAC also differs from an **exclusive queue**: an exclusive queue belongs to one AMQP connection for its lifecycle; using an exclusive queue for data that must outlive a connection is usually inappropriate. Despite sharing the word "exclusive", **exclusive queue** and **exclusive consumer** are separate concepts.

### 4.2. Does Consumer Priority Still Matter?

RabbitMQ supports consumer priorities in certain contexts. With SAC, active consumer selection can depend on **queue type and broker version**:

- On **classic queues**, do not rely on priority as a guarantee that the highest-priority consumer will always be active; selection may not honor priority as expected.
- On **quorum queues** in releases supporting SAC consumer priorities, the broker can prefer higher-priority consumers, even preempting the current active consumer per version rules. When switching active by priority, account for unacked deliveries and redelivery.
- If the goal is simply **failover** without a fixed primary, do not assume "pod A is always active because it started first". Observe actual active status and design every consumer to take over safely.

Because priority behavior depends on queue type and release, test on the **exact RabbitMQ release and queue type used in production** before relying on strict primary/backup ordering.

### 4.3. SAC Is Not a Distributed Lock

Suppose Billing-1 receives event M1, starts calling a payment API, and **loses its RabbitMQ connection**. The broker switches active to Billing-2 and redelivers M1 because it was unacked. Meanwhile, Billing-1 may **still be executing the payment API call** despite having lost its RabbitMQ connection.

Two processes can **concurrently execute side effects**, even though the broker maintains only one active consumer for **new deliveries**. When tasks strictly require a single writer system-wide, add a proper mechanism like **business resource fencing tokens/leases**, DB transactions with optimistic locking, downstream API idempotency keys, or business-layer ownership. SAC does not provide fencing tokens for databases or HTTP calls.

## 5. Prefetch, ACK, and Processing Order Under SAC

### Prefetch Still Applies

SAC does not disable `basic.qos`. If the active consumer has `prefetch=10`, the broker can deliver up to that unacked limit per RabbitMQ semantics while standby consumers receive no new deliveries. If the active app **processes multiple deliveries concurrently**, M2 can commit to the DB before M1 even with only one active consumer.

| Configuration | Practical meaning | Trade-off |
| --- | --- | --- |
| SAC + prefetch 1 + sequential processing | Limits in-flight messages, easier completion ordering | Lower throughput on slow tasks, round-trip cost |
| SAC + prefetch 10 + sequential processing | Multiple deliveries buffered client-side while business logic runs sequentially | On active loss, more unacked messages must redeliver |
| SAC + prefetch 10 + multi-threaded processing | One active consumer yet concurrent business operations | No commit-order guarantee |
| No SAC + multiple consumers | Utilizes multiple parallel workers | Distribution and processing order more complex |

**Single active** means **one consumer receiving messages**, not **a single thread executing forever**. Callbacks can offload work to thread pools; Spring listeners can trigger async workflows. If strict commit order is required, control prefetch, internal concurrency, transactions, and retries together.

### Consumer Acknowledgement

In **manual acknowledgement** mode, the consumer calls:

```java
channel.basicAck(deliveryTag, false);   // Acknowledge one delivery
channel.basicNack(deliveryTag, false, true);  // Reject and request requeue
channel.basicNack(deliveryTag, false, false); // Reject without requeue
```

These three are **mutually exclusive choices**—**never run them sequentially on the same delivery tag**. Delivery tags are **channel-scoped**; do not ack from another channel or double-ack. Calling `basic.nack(requeue=false)` can route the message to a dead-letter exchange if configured; without a dead-letter target, the message may be dropped.

Under SAC, when the active consumer's channel/connection closes with unacked deliveries, RabbitMQ can **requeue/redeliver** them to the new active consumer. The envelope's `redelivered` flag helps detect potential redelivery, yet **is not proof of full business processing history**.

### Does SAC Guarantee Strict FIFO?

SAC limits parallel dispatch from one queue to multiple consumers, yet **is not an exactly-once or strict commit-order promise**. Scenarios that disrupt observed ordering include:

- The active consumer receives multiple deliveries under high prefetch and processes them on multiple threads.
- Active commits M1 without ACKing, fails over, and M1 redelivers for potential reprocessing.
- Requeues, retry queues, dead-lettering, and replays put messages into a new processing cycle.
- Priority queues or multiple concurrent publishers create non-trivial publish/routing order.
- Active-consumer switching or quorum leader changes force clients to reconnect and recover subscriptions.

For requirements like "every update to the same account must apply in sequence", use **sequence/version checks in the DB**, idempotency, and optionally partition messages by `accountId` into dedicated queues. SAC operates **per single queue**, not coordinating order across multiple queues.

## 6. Java Client: Declaring a SAC Queue and Running Standby Workers

The following example can be run across **multiple processes of the same program**, each acting as a consumer with its own connection and channel. All processes subscribe to `billing.ordered.demo`. RabbitMQ picks one active; the others wait. The code uses manual ACK and `prefetch=1` for clear observation.

### 6.1. Preparing Topology

```java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.util.Map;

public class SacTopology {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost"); // Configure vhost/user/TLS per environment.

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            channel.exchangeDeclare(
                    "orders.events.demo", BuiltinExchangeType.TOPIC, true);

            channel.queueDeclare(
                    "billing.ordered.demo",
                    true, false, false,
                    Map.of("x-single-active-consumer", true));

            channel.queueBind(
                    "billing.ordered.demo", "orders.events.demo", "orders.created");
        }
    }
}
```

Queues should be created **once by the topology owner**. Multiple clients re-declaring with identical attributes succeed, yet if one client uses differing attributes, the broker can close the channel with `406 PRECONDITION_FAILED`. In production, verify queue types and arguments before rollout rather than altering names/attributes casually.

### 6.2. Java Worker Consuming the SAC Queue

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;
import com.rabbitmq.client.CancelCallback;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.CountDownLatch;

public class SacWorker {
    public static void main(String[] args) throws Exception {
        String workerId = args.length == 0 ? "worker-1" : args[0];
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        try (Connection connection = factory.newConnection(workerId);
             Channel channel = connection.createChannel()) {

            // One unacked delivery per consumer for clear demo observation.
            channel.basicQos(1);

            DeliverCallback onDelivery = (consumerTag, delivery) -> {
                long tag = delivery.getEnvelope().getDeliveryTag();
                String payload = new String(
                        delivery.getBody(), StandardCharsets.UTF_8);

                try {
                    // Demo: print synthetic payload and simulate processing delay.
                    // Production: validate schema, idempotency, commit before ACK.
                    System.out.printf("[%s] received tag=%d body=%s%n",
                            workerId, tag, payload);
                    Thread.sleep(1000L);
                    channel.basicAck(tag, false);
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                    // Never ACK if business work did not finish.
                    // Closing channel/connection lets broker redeliver.
                    try { channel.close(); } catch (Exception ignored) { }
                }
            };

            CancelCallback onCancel = consumerTag ->
                    System.out.println(workerId + " cancelled: " + consumerTag);

            String consumerTag = channel.basicConsume(
                    "billing.ordered.demo",
                    false,    // autoAck=false
                    onDelivery,
                    onCancel);

            System.out.println(workerId + " registered: " + consumerTag);
            System.out.println("A registered consumer may be ACTIVE or WAITING.");
            new CountDownLatch(1).await();
        }
    }
}
```

Each run of the program is **a separate worker**. For example:

```text
Process 1: java SacWorker billing-1
Process 2: java SacWorker billing-2
Process 3: java SacWorker billing-3
```

Notes when moving from demo to production:

- **Never log real bodies** if they contain personal data or secrets; this example uses only synthetic messages.
- `Thread.sleep` is not a business transaction; replace it with event-ID verification and committing results before ACK.
- Java Client callbacks execute on client dispatch executors. Never share one `Channel` carelessly across threads for publishing/ACKing; ACK must use **the channel owning that delivery tag**.
- For transient business errors, use a retry workflow with backoff/DLX rather than endless immediate requeues; for permanent errors, reject to DLQ/quarantine per policy.
- `new CountDownLatch(1).await()` only keeps the demo alive for observation; production requires shutdown hooks, graceful draining, and client/framework recovery.

### 6.3. Publisher Sending Test Messages

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;

public class SacDemoPublisher {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            channel.confirmSelect();

            for (int n = 1; n <= 10; n++) {
                String json = "{\"eventId\":\"sac-demo-" + n
                        + "\",\"orderId\":\"O-" + n + "\"}";
                AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
                        .contentType("application/json")
                        .contentEncoding("UTF-8")
                        .deliveryMode(2)
                        .messageId("sac-demo-" + n)
                        .build();
                channel.basicPublish(
                        "orders.events.demo", "orders.created",
                        true, props, json.getBytes(StandardCharsets.UTF_8));
            }
            channel.waitForConfirmsOrDie(5000L);
        }
    }
}
```

This is a **minimal lab sample**: the publisher sets `mandatory=true` without **registering a return listener**, so **a successful publisher confirm does not by itself prove every message routed to a queue**. Real apps must handle `basic.return`/mandatory returns, publisher confirms, missing confirms, and outbox/retries. Set up the exchange and binding per Section 6.1 before running, and use demo names only in a test vhost.

### 6.4. Testing Failover

1. Run `SacTopology` to create the SAC queue and binding.
2. Start two or three `SacWorker` instances, each in its own terminal/process.
3. Run `SacDemoPublisher` and observe that **only one worker** receives new deliveries at a time.
4. Stop the **active process**, preferring graceful shutdown/cancel first; afterward test killing the connection in a test environment.
5. Publish more events with new IDs and observe a surviving worker take over.
6. To test redelivery, let the active worker hold an unacked delivery and close its **channel/connection**. Observe the message redeliver once the queue is ready.
7. Verify business logic deduplicates using event IDs rather than merely eyeing console output.

Test only on a test broker/vhost. Never deliberately kill production consumers without operational approval, and never use payloads with sensitive data to illustrate logs.

## 7. Spring AMQP: `QueueBuilder` and `@RabbitListener`

In Spring Boot/Spring AMQP, you can declare a queue with `x-single-active-consumer=true` and run multiple listener instances on the same queue. RabbitMQ decides which one is active; Spring does not need to elect a leader itself for this delivery style.

### 7.1. Topology Declaration

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class SacQueueConfiguration {
    @Bean
    TopicExchange ordersExchange() {
        return new TopicExchange("orders.events", true, false);
    }

    @Bean
    Queue orderedBillingQueue() {
        return QueueBuilder.durable("billing.ordered")
                .withArgument("x-single-active-consumer", true)
                .build();
    }

    @Bean
    Binding orderedBillingBinding(Queue orderedBillingQueue,
                                  TopicExchange ordersExchange) {
        return BindingBuilder.bind(orderedBillingQueue)
                .to(ordersExchange)
                .with("orders.created");
    }
}
```

With `RabbitAdmin` and auto-declaration configured properly, these beans provision the topology. If the broker already has a queue of the same name **without SAC**, re-declaring with different arguments causes `406 PRECONDITION_FAILED` and closes the channel. That is a **configuration conflict**, not an issue fixed by restarting pods.

### 7.2. Listener Receiving and ACKing on the Right Channel

Manual acknowledgement example:

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderedBillingListener {
    private final BillingService billingService;

    public OrderedBillingListener(BillingService billingService) {
        this.billingService = billingService;
    }

    @RabbitListener(queues = "billing.ordered", ackMode = "MANUAL")
    public void handle(Message message, Channel channel) throws IOException {
        long tag = message.getMessageProperties().getDeliveryTag();

        // Parse/validate payload + event ID; process and commit idempotently.
        billingService.processIdempotently(message.getBody());

        // ACK after business work commits successfully.
        channel.basicAck(tag, false);
    }
}
```

`BillingService` is an application-defined business component. This example assumes **processing errors are classified by appropriate error handling**; in MANUAL mode, an application cannot just throw arbitrary exceptions expecting the container to NACK/requeue as desired. Production must handle permanent vs. transient failures, call `basicNack`/`basicReject` appropriately, avoid leaving deliveries unacked forever, and **never attempt to ACK/NACK on a channel that already closed**.

If the application uses Spring's `AcknowledgeMode.AUTO`, the container usually ACKs after the listener completes normally. This mode **does not mean AMQP `autoAck=true`**. Both approaches must obey the rule: **never acknowledge completion before the required business transaction commits**.

### 7.3. Multiple Pods and `concurrency`

Suppose three pods run the `billing.ordered` listener. Each pod registers a consumer; RabbitMQ selects **one active consumer on the SAC queue**, while the others wait.

If you configure `concurrency="3"` on **each** pod across three pods, **nine consumers register**, yet SAC still selects **only one active consumer for the queue** to receive new deliveries. Raising `concurrency` does not make SAC deliver simultaneously to nine consumers like regular competing consumers.

**Do not enable SAC only to throttle throughput and then raise concurrency blindly.** SAC's purpose is limiting how many consumers receive deliveries at once. If a workload needs parallel scaling across jobs, use regular competing consumers or **partition load across multiple queues**, giving each partition queue its own SAC if independent active/standby pairs are needed.

### 7.4. Spring Connection Recovery and Failover

Spring AMQP listener containers manage recreating consumers when connections/channels drop, depending on container factory and version. When a pod restarts, distinguish:

- **Broker-side SAC failover:** RabbitMQ promotes a registered standby when the old active becomes unavailable.
- **Client-side reconnection:** a disconnected pod reconnects and re-registers consumers per Spring and infrastructure permissions.
- **Queue failover:** if the node hosting a queue or quorum leader fails, the queue must regain availability before resuming deliveries.

These are three separate layers. Do not configure conflicting automatic recovery layers (RabbitMQ Java Client + Spring) trying to make SAC failover "faster". Mind timeouts/heartbeats, recovery delays, liveness/readiness probes, and graceful shutdown.

## 8. Classic Queues, Quorum Queues, and Active State During Node Failures

SAC is supported on both **classic** and **quorum** queues in appropriate RabbitMQ releases, yet you should not assume every selection/failover detail is identical.

| Criterion | SAC on classic queue | SAC on quorum queue |
| --- | --- | --- |
| One active consumer at a time | Yes | Yes |
| Standby consumers waiting | Yes | Yes |
| Storage mechanism | Classic queue per deployment and configuration | Raft-based replication/consensus |
| Resilience when queue node fails | Depends on queue placement and recovery; no automatic replica on every node | Requires majority of quorum members available to make progress |
| Selecting active consumer | Does not automatically pick first registered or highest priority | Can apply SAC consumer priority per release/queue-type semantics |
| Unacked messages when active drops | Can redeliver | Can redeliver, subject to delivery-limit policies if configured/supported |
| Automatic business exactly-once | No | No |

Example declaring a **new SAC quorum queue** with the Java Client:

```java
Map<String, Object> arguments = Map.of(
        "x-queue-type", "quorum",
        "x-single-active-consumer", true
);
channel.queueDeclare(
        "billing.ordered.quorum", true, false, false, arguments);
```

For quorum queues, a fresh queue name and sufficient cluster members/storage are deployment requirements. Never convert an existing classic queue holding data into a quorum queue by re-declaring the same name with a different `x-queue-type`. Consult documentation for your **exact running RabbitMQ release** regarding delivery limits, poison-message handling, and default queue types.

### SAC Is Not Cluster-Wide High Availability

If a three-node RabbitMQ cluster hosts a classic queue on a single node that fails, standby consumers connected to other nodes **do not magically replicate queue contents**. SAC active status still stalls until the queue becomes available again. On a quorum queue, leadership can move while a majority survives, though election/recovery windows can still bring brief delivery pauses, reconnects, or confirm delays.

**SAC selects the consumer**, whereas **quorum queues protect queue storage/availability via consensus**. Use both when business logic needs a single active consumer plus data fault tolerance.

## 9. Ordering, Retries, Dead-Lettering, and Idempotency

Suppose Billing-1 is active and receives `orders.created (eventId=evt-1001)`. It writes to the DB, then loses its connection before RabbitMQ records `basic.ack`. RabbitMQ switches active to Billing-2 and can redeliver the same event.

```mermaid
sequenceDiagram
    participant Q as RabbitMQ SAC queue
    participant A as Billing-1 active
    participant DB as Billing database
    participant B as Billing-2 standby
    Q->>A: basic.deliver(evt-1001)
    A->>DB: Commit invoice + processed marker
    DB-->>A: COMMIT OK
    Note over A,Q: Connection drops before broker records ACK
    Q--xA: Connection/channel lost
    Q->>B: Promote B to active
    Q->>B: Redeliver evt-1001 (possible)
    B->>DB: Check if eventId already processed
    DB-->>B: Already processed: do not create invoice twice
    B-->>Q: basic.ack
```

This scenario demonstrates:

- **A single broker-side active consumer does not eliminate redelivery.**
- **DB commit timing and broker ACK receipt do not form a single distributed transaction.**
- **Consumer-side deduplication is what prevents business effects from repeating.**

One design stores `processed_events(consumer_name, event_id)` with a unique key inside the **same transaction** as creating the invoice. When the event is already recorded, the new consumer skips side effects and ACKs the delivery. For external APIs, use downstream-supported idempotency keys or equivalent coordination.

### Retry/DLQ Under SAC

SAC does not automatically turn a queue into a retry queue or detect poison messages.

| Failure type | Usually appropriate action | Risk if done wrong |
| --- | --- | --- |
| Permanently invalid JSON/schema | Reject without requeue; configured DLQ/quarantine | Hot requeue blocks all processing |
| Temporarily unavailable DB/API | Retry with backoff, max attempts, idempotency | Active consumer stalls; standbys receive nothing |
| Active channel/connection closes abruptly | Let broker redeliver unacked work; new consumer idempotent | Duplicate processing or ACKing on wrong channel |
| Quorum queue has excessive poison deliveries | Apply delivery limit / version-supported policy | Messages dead-lettered/dropped unexpectedly if misconfigured |
| Message expires (TTL) | Handle expiration/dead-lettering per queue policy | Confusing TTL with delivery-time guarantees or side-effect cancellation |

With immediate `basic.nack(requeue=true)`, a failing message returns to the queue and keeps hitting the **current active consumer**, blocking throughput. To delay retries, design retry queues/DLXs or schedulers, bound attempt counts, and add observability.

## 10. Operations: How Do You See Active vs. Standby?

In practice, monitor both **consumer registrations** and **message-processing progress**. A queue showing `consumers=3` does not prove all three receive work simultaneously; with SAC, one active and two standbys is normal.

### Basic Inspection Commands

```bash
# Queue and arguments: confirm x-single-active-consumer=true.
rabbitmqctl list_queues -p / name type durable arguments consumers messages_ready messages_unacknowledged

# Consumer list per permissions and support in your RabbitMQ release.
rabbitmqctl list_consumers -p /

# Connections/channels to spot disconnected consumers.
rabbitmqctl list_connections name state channels

# Node/cluster health during abnormal failover.
rabbitmq-diagnostics status
rabbitmqctl cluster_status
```

Columns like `type`, active consumer status, or CLI flags can differ across releases. If a command lacks a column or flag, check help for your **exact running version**. The RabbitMQ Management UI/API (if enabled) and metrics expose consumer details, active state, delivery/ack rates, and queue depth. Never assume `consumers > 1` means multiple active consumers.

### Signals Worth Monitoring

| Signal | Meaning under SAC |
| --- | --- |
| Consumer count and active consumer state | Are enough standbys registered; which consumer is currently active? |
| `messages_ready` | Is the queue accumulating undelivered backlog? |
| `messages_unacknowledged` | Is the active consumer holding many deliveries without ACKing? |
| Deliver/ack rate | Is real progress occurring, or is the active consumer hung? |
| Redelivered rate | Are failovers, reconnects, or failed ACKs causing redeliveries? |
| Listener errors and p95/p99 latency | Risk of active consumer stalling on slow business work? |
| Channel/connection shutdowns and heartbeats | Is the broker detecting lost active connections? |
| Memory/disk alarms, queue leader/quorum health | Are queue and broker healthy enough to store/deliver messages? |

### Runbook: Standby Fails to Take Over as Active

1. **Confirm the queue actually has SAC enabled:** check `arguments` or definitions. If the queue lacks `x-single-active-consumer=true`, idle consumers do not prove SAC is active.
2. **Confirm standbys are registered:** inspect consumer count and consumer details; a different vhost or queue name will not share the same SAC group.
3. **Inspect the current active consumer:** is its connection/channel still open? Is it stalled with unacked messages?
4. **Check handover triggers:** did the active consumer call `basic.cancel` or actually close its channel/connection? A worker merely "hung on the DB" with an open connection may still count as active.
5. **Inspect broker/queue health:** is the queue available? Does the quorum queue still have a majority? Are there alarms, flow control, or network partitions?
6. **Inspect post-failover consumption:** is the subscription alive, are permissions valid, are converter/schema errors happening, and are ACKs hitting the right channel?
7. **Check redelivery and idempotency:** was the message redelivered and skipped by the consumer because it was already processed? Do not mistake `ready=0` for zero deliveries.
8. **Verify recovery:** test end-to-end with a synthetic message and new event ID; never reset/delete queues holding production data.

### Runbook: Active Still Online Yet Zero Throughput

Inspect `unacknowledged`, prefetch, processing durations, and downstream dependencies. SAC **does not automatically switch active** merely because a callback is slow. If health checks determine the active consumer is stuck, implement a controlled mechanism to cancel the consumer / close its connection after safely resolving in-flight work so a standby can take over.

Notably in Kubernetes, **`readiness=false` does not automatically make RabbitMQ cancel registered consumers**. Readiness removes the pod from HTTP load balancing, yet AMQP connections stay open; add explicit logic to stop listeners or close connections when unhealthy.

## 11. Choosing SAC vs. Regular Competing Consumers

| Requirement | Usually suitable choice | Reason |
| --- | --- | --- |
| Multiple workers processing independent jobs as fast as possible | **Competing consumers** without SAC | Parallel dispatch across workers |
| One consumer at a time receiving events to limit parallelism | **SAC** | Standbys ready for failover without concurrent deliveries |
| Guarantee system-wide commit order per account | **SAC alone is insufficient**; partitioning, version/fencing, transactions | Completion order can still shift under internal concurrency or failover |
| Only one process allowed to write to an external resource | **Lease/fencing or proper business-layer locks** | SAC only chooses which consumer receives messages; it cannot stop an old process's ongoing side effects |
| Scale from 1 to 10 workers to raise throughput on one queue | Consider **removing SAC** or partitioning into multiple queues | SAC keeps one active, so standby consumers add zero delivery parallelism |
| Need a queue resilient to node failure | **Quorum queue** fits requirement | SAC does not replicate queue data |
| Need multiple distinct services to receive the same event | **Multiple queues** bound to the same exchange | SAC on one queue does not fan out events across services |
| Consumer fails on permanently bad data | DLQ/quarantine and schema validation | SAC does not fix poison messages |

### Hybrid Pattern: Multiple Partitioned SAC Queues

If each `accountId` needs only one active consumer while the system overall needs higher throughput, use **multiple partitioned queues**:

```mermaid
flowchart LR
    P["Publisher: routes by accountId"] --> R["Exchange / router"]
    R --> Q0["billing.partition.0 / SAC"]
    R --> Q1["billing.partition.1 / SAC"]
    R --> Q2["billing.partition.2 / SAC"]
    Q0 --> C0["Active 0 + standby"]
    Q1 --> C1["Active 1 + standby"]
    Q2 --> C2["Active 2 + standby"]
```

The application must guarantee that the same business key routes to the **same partition** via a stable routing algorithm. Changing partition counts requires a migration plan, because an account's partition mapping can shift while older messages remain queued. Three SAC queues allow **three active consumers** (one per queue)—so it is not "one active across the entire cluster".

## 12. Common Misconceptions

| Misconception | Correct understanding |
| --- | --- |
| "With 3 pods and SAC, RabbitMQ splits messages three ways." | SAC sends new deliveries only to **one active consumer on the queue**; other pods wait. |
| "If active is slow, standby takes over automatically after 5 seconds." | No such default failover threshold exists for business processing duration. |
| "SAC guarantees every event executes exactly once." | Failovers and lost ACKs still cause redelivery; idempotency is required. |
| "SAC is a distributed lock, so the old process stops calling external APIs." | The broker cannot control side effects inside a disconnected application. |
| "SAC always keeps FIFO even with `prefetch=100` and 10 threads." | Commit order can still invert due to internal concurrency. |
| "Adding `x-single-active-consumer` to a bean enables it on an existing queue." | Queue attributes must match from declaration; changing requires migration. |
| "SAC is identical to an exclusive consumer." | Exclusive consumers normally forbid standbys from registering; SAC allows them. |
| "SAC replaces quorum queues." | Choosing an active consumer is separate from queue replication and data fault tolerance. |
| "Publisher confirm success means the active consumer ACKed." | Publisher confirm is not consumer ACK. |
| "Readiness probe failure means the consumer was cancelled." | AMQP connections remain alive unless the app explicitly stops its listener. |

## 13. Practice Scenarios

**Scenario A — Active killed before ACK:** Billing-1 receives `evt-101`, writes to the DB, then crashes before the broker receives ACK. Billing-2 becomes active and receives `evt-101` again. What design prevents Billing-2 from writing twice?

**Scenario B — Standbys ready yet queue stalled:** Billing-1 holds `prefetch=1`, receives one message, and hangs in an HTTP call. Connection stays open, no ACK. Billing-2/3 keep waiting. Why does SAC not switch active? How would you monitor and safely terminate the stuck consumer?

**Scenario C — Three pods, three consumers per pod:** Each pod has listener `concurrency=3`. Deploying three pods on one SAC queue gives how many registered consumers and how many **active** consumers receiving messages from the queue simultaneously?

**Scenario D — Migrating an active queue to SAC:** Queue `billing.jobs` currently has SAC disabled and 80,000 messages. Is deploying a Spring bean re-declaring that queue with `x-single-active-consumer=true` appropriate? Outline a plan to create a new queue, drain the backlog, and switch routing without data loss.

**Scenario E — Classic queue on a failed node:** A standby consumer is connected to a healthy node, yet the classic queue has no ready replica. Why does having a standby not allow messages to keep serving immediately? Which risks do quorum queues change?

**Scenario F — Per-account ordering:** The system wants M1 and M2 for the same account committed in order. SAC is enabled, yet the active consumer uses prefetch 20 and an 8-thread pool. What can cause M2 to commit before M1? How would you adjust concurrency/partitioning/DB version checks?

**Scenario G — High-priority consumer joins:** The team wants a `primary` consumer to become active whenever it starts, even if a standby was already active. What differences between classic/quorum queues and RabbitMQ releases must you check before relying on consumer priority?

**Scenario H — Same event routed to two queues:** An exchange routes `orders.created` into `billing.ordered` (SAC) and `audit.events` (SAC). How many active consumers exist system-wide? Does Billing ACKing also ACK Audit?

## 14. Self-Check Questions

1. Is `x-single-active-consumer=true` configured on the queue or on each `basic.consume`?
2. Does SAC allow multiple consumers to register on the same queue? What do standby consumers do?
3. If an active consumer is alive, hits prefetch, and stops ACKing, is a standby guaranteed to take over automatically?
4. How does SAC differ from an `exclusive=true` consumer and an exclusive queue?
5. When an active channel/connection closes, what steps can unacked messages go through?
6. Why does SAC not replace consumer idempotency and DB transactions?
7. With one active consumer whose callback spawns multiple worker threads, is commit order guaranteed FIFO?
8. Does SAC give classic queues node-failure resilience like quorum queues?
9. In Spring AMQP, how does `ackMode=MANUAL` differ from `AcknowledgeMode.AUTO`?
10. When a Spring pod fails readiness while keeping its AMQP connection open, does SAC automatically switch active?
11. If scaling throughput with multiple partitioned SAC queues while preserving per-key ordering, what constraint must hold?
12. Why avoid using policies or casual re-declarations to enable SAC on an existing queue holding data?
13. How do publisher confirms, consumer ACKs, DLXs, and quorum queues address different stages?
14. When failover happens on a quorum queue, how do you distinguish consumer selection from queue leader election?

## 15. Takeaways

**Single Active Consumer is a RabbitMQ queue property that allows multiple consumers to register while only one active consumer receives new deliveries at a time.** Remaining consumers stay on standby to take over when the active consumer becomes unavailable; the broker manages active selection without requiring applications to implement leader election for deliveries. SAC fits workloads needing limited consumer parallelism on one queue with standby failover, yet **does not recover hung workers automatically, does not guarantee exactly-once, does not make commit order immutable, and is not a distributed lock**.

Declare `x-single-active-consumer=true` at queue creation time, manage prefetch and ACK carefully, distinguish consumer failover from queue/cluster failover, and test both graceful shutdown and abrupt connection drops. For critical data, combine publisher confirms, consumer idempotency, bounded retries/dead-lettering, proper permissions, monitoring, and the right queue type (such as quorum queues when replication is required) to achieve end-to-end reliability.

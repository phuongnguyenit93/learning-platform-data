# Priority Consumers and Fairness Guarantee Limitations in RabbitMQ

## 1. Problem: Primary and Standby Consumers Reading from the Same Queue

In a RabbitMQ system, an exchange routes messages into queues based on bindings and routing keys. Next, **consumers** subscribe to receive messages, execute business logic, and send acknowledgements. When multiple consumers subscribe to **one queue**, RabbitMQ must decide which consumer receives the next delivery.

Suppose an order-processing service has two groups of workers:

- **Primary workers:** located close to the database, fast, with expected lower operating costs. Prefer this group whenever it has capacity to receive.
- **Standby workers:** running in another environment, kept alive, but intended to take work only when primary workers are congested, disconnected, or unable to accept more deliveries.

Registering both with the same priority normally makes the broker distribute messages across ready consumers in an approximately **round-robin** manner. If you want the broker to **prefer primary workers**, RabbitMQ supports **consumer priority**, passed via the `x-priority` argument when calling `basic.consume`.

Crucially: **consumer priority is a policy for choosing among ready consumers, not a fair load balancer**. A low-priority consumer is not guaranteed to receive 10%, 20%, or any specific percentage of messages. A high-priority consumer may receive nearly every message, or hit its prefetch limit and yield to the lower-priority group.

### Learning Objectives

After this lesson, you will be able to:

1. Explain consumer priority `x-priority` and how it differs from message priority, queue priority, or thread priority.
2. Describe how RabbitMQ chooses a consumer when priorities differ, when priorities match, and when consumers are blocked.
3. Analyze the effects of `basic.qos`/prefetch, manual acknowledgement, and concurrency on message distribution.
4. Configure high-priority/low-priority consumers with the RabbitMQ Java Client and Spring AMQP.
5. Clearly state why consumer priority **does not guarantee fairness, quotas, SLAs, or strict processing order**.
6. Design monitoring, experiments, and alternative strategies when fairness by tenant, job type, or cost is required.

## 2. The Consumer `x-priority` Mechanism

### 2.1. Priority Belongs to the Consumer, Not the Queue

When an AMQP 0-9-1 client registers a consumer, it can pass:

```java
Map<String, Object> arguments = Map.of("x-priority", 10);
channel.basicConsume(
    "orders.work.q",
    false, // manual acknowledgement
    arguments,
    deliverCallback,
    cancelCallback
);
```

Here:

- `x-priority` is a **consumer argument** on the `basic.consume` command.
- Its value is an **integer**; higher values mean higher priority. RabbitMQ supports both negative and positive integers.
- If `x-priority` is omitted, the consumer has a **default priority of 0**.
- Priority is set **when registering the consumer**, not as a field inside each message.
- Consumer priority applies when **consumers are competing to consume from the same queue**.

| Consumer | `x-priority` | Meaning |
|---|---:|---|
| `worker-primary-A` | 10 | Group selected first whenever it has capacity to receive |
| `worker-primary-B` | 10 | Same high-priority tier; shares deliveries with primary A when both are ready |
| `worker-standby` | 0 (or argument omitted) | Receives only when higher-priority consumers cannot receive |
| `worker-last-resort` | -5 | Lower-tier fallback |

There is no need to set huge numbers like `999999` to "force" the broker to deliver more messages: what matters is the **relative ordering** between tiers, receive capacity, and processing policy.

### 2.2. Distribution Rules to Remember

RabbitMQ applies these rules:

1. Among **consumers currently able to accept a delivery immediately**, prefer those with the highest `x-priority`.
2. If **multiple consumers share the highest priority and can receive**, the broker distributes among them using standard round-robin.
3. If all higher-priority consumers are **temporarily unable to receive** (e.g., prefetch exhausted or network congested), the broker can deliver messages to lower-priority consumers that still have capacity.
4. The broker **does not wait** for a high-priority consumer to become unblocked if a lower-priority consumer is ready.
5. Once a high-priority consumer becomes able to receive again, subsequent deliveries prefer that tier again.

```mermaid
flowchart TD
    Q[("orders.work.q<br/>has Ready messages")] --> H{"Can a highest-priority consumer<br/>accept more now?"}
    H -->|Yes| C["Deliver to highest-priority tier<br/>round-robin if multiple tie"]
    H -->|No| L{"Can a lower-priority consumer<br/>accept more?"}
    L -->|Yes| D["Deliver to ready lower-priority consumer"]
    L -->|No| W["Keep message Ready until<br/>a consumer has credit / connects"]
```

This flowchart describes the **decision to dispatch a single delivery**. You cannot infer business completion order, ack timing, or guaranteed distribution ratios from it.

### 2.3. What `x-priority` Does NOT Do

Consumer priority does **not**:

- Reorder messages sitting inside the queue by `eventType` or urgency.
- Create an extra copy of each message for each consumer tier.
- Automatically rate-limit how many messages a tenant may publish.
- Guarantee a low-priority consumer receives any minimum percentage.
- Reassign a message already delivered to a low-priority consumer over to a high-priority consumer when the high-priority consumer recovers.
- Replace acks, retries, dead-lettering, prefetch, rate limiting, or security.
- Act as Java CPU thread priority or an OS scheduler policy.

If business logic needs **urgent messages processed before normal messages**, that is a different requirement: look at **message priority** or **separate queues**. Consumer priority only affects **which consumer is selected** for the next message.

## 3. "Ready" and "Blocked" Depend on Prefetch and Network

### 3.1. Prefetch Is the Allowed Number of Unacked Deliveries

For a consumer using manual ack:

```java
channel.basicQos(1);
```

In typical RabbitMQ usage, `basicQos(1)` caps **unacked deliveries at one** for each consumer governed by this rule. Once the broker delivers a message and has not yet received an ack, that consumer cannot receive additional deliveries beyond the cap. That is one reason it becomes temporarily **blocked** from receiving messages.

RabbitMQ applies per-consumer prefetch differently from traditional AMQP 0-9-1 details: in standard `basicQos(count)` calls (non-`global`), the limit applies individually to each new consumer on the channel. If you configure global scope or special multi-consumer/channel setups, verify actual semantics and limits.

| Prefetch | When holding unacked messages | Possible consequence |
|---:|---|---|
| 1 | Consumer receives at most one unacked delivery | Easy to observe high consumer becoming blocked; bounds memory but may reduce throughput |
| 10 | Can hold up to 10 unacked deliveries | High consumer keeps credit longer, taking more messages before low |
| 100 | Can hold many unacked deliveries | Increases pipelining but also memory, pre-delivered count, and failure-detection lag |
| 0 | No prefetch count limit | Risk of one consumer grabbing huge numbers of messages; unsuitable for demonstrating fairness |

**Manual ack** differs from `autoAck=true`: with auto-ack enabled, the broker does not wait for application confirmation after processing, so prefetch does not provide the same protection for in-flight work. For reliable processing, ack after business logic succeeds and configure an appropriate prefetch.

### 3.2. Example: High Blocked, Low Assigned Work

Suppose:

```text
Queue: orders.work.q
Consumer HIGH: x-priority=10, prefetch=1, processes 2 seconds/message
Consumer LOW:  x-priority=0,  prefetch=1, processes 0.2 seconds/message
```

A **possible** delivery sequence:

| Time | Consumer HIGH | Consumer LOW | Broker decision |
|---|---|---|---|
| t0 | Has credit, idle | Has credit | Message #1 may go to HIGH |
| t1 | Holding #1, unacked, out of credit | Has credit | Message #2 goes to LOW |
| t2 | Still processing #1 | Acked #2, has credit again | LOW can receive more messages |
| t3 | Acked #1, has credit again | May be holding another message | Subsequent deliveries prefer HIGH while HIGH can receive |

**Do not conclude** HIGH will always receive more messages than LOW. When HIGH is very slow with low prefetch, LOW can end up completing most of the workload while HIGH stays blocked most of the time. That is the valid result of preferring **ready consumers**, not the broker inverting priorities.

### 3.3. "Blocked" Here Is Not Quite `connection.blocked`

Distinguish between:

- **Consumer blocked in the delivery scheduler:** unable to take more deliveries due to hitting prefetch or transport conditions; this is what consumer priority considers.
- **Connection blocked by broker due to memory/disk resource alarms:** a flow-control/backpressure mechanism primarily affecting publishing.
- **Slow consumer business logic:** keeps unacked deliveries open longer and indirectly causes the consumer to hit prefetch.

Never rely on a single `active` flag in the Management UI to conclude whether a consumer currently has credit or is priority-blocked. The displayed `active` state also depends on queue type and Single Active Consumer; it is **not** a direct instantaneous measure of prefetch availability.

## 4. Consumer Priority Does Not Guarantee Fairness

### 4.1. Starvation in the Low-Priority Group

If HIGH always has credit, the broker can keep selecting HIGH continuously. LOW can wait indefinitely without receiving a single message, even though its connection is healthy, it is subscribed to the right queue, and it has spare processing capacity.

This is valid **starvation** in a priority model, not a RabbitMQ bug. Consumer priority has no "give LOW 1 message out of every 10" guarantee, no built-in aging for lower-priority consumers, and no SLA-based CPU allocation.

```mermaid
sequenceDiagram
    autonumber
    participant Q as Queue
    participant H as Consumer HIGH (10)
    participant L as Consumer LOW (0)
    Q->>H: Deliver A
    H-->>Q: Ack A
    Q->>H: Deliver B
    H-->>Q: Ack B
    Q->>H: Deliver C
    Note over L: LOW stays subscribed yet may receive nothing
    H-->>Q: Ack C
    Q->>H: Deliver D
```

This diagram **can occur** whenever HIGH stays able to receive. If HIGH hits prefetch or stalls, LOW can begin receiving work immediately.

### 4.2. Round-Robin at Equal Priority Is Also Not a Fairness SLA

When HIGH-A and HIGH-B both have `x-priority=10`, RabbitMQ distributes deliveries round-robin among ready high-tier consumers. Yet **total successfully processed messages** can still diverge because:

- Processing-speed differences cause each consumer to hit and release prefetch at different moments.
- Consumers can disconnect, get cancelled, stall on I/O, or start at different times.
- Messages can be nacked/requeued, retried, or redelivered after a crash.
- Business completion time is not the same as broker dispatch time.
- Scaling consumers or listener concurrency changes the set of ready consumers.

Therefore, **round-robin when eligible** does not mean "each consumer gets exactly 50% of messages in every time window" or "every tenant experiences identical latency".

### 4.3. Per-Tenant Fairness Requires a Different Mechanism

Suppose `orders.shared.q` holds messages for `tenant=acme` and `tenant=nova`. If one consumer group sets `x-priority=10` and another sets 0, RabbitMQ **does not inspect tenant IDs to allocate processing shares per tenant**.

| Requirement | Does consumer priority directly solve it? | Design to consider |
|---|---|---|
| Prefer primary workers; others take work only when primary is blocked | **Yes**, appropriate | `x-priority` + manual ack/prefetch + monitoring |
| Every tenant gets at least 10% processing capacity | **No** | Fair scheduler and application quotas/rate limits, or separate queues/shards |
| Expensive workers take work only when normal workers are overloaded | **Can help**, though does not measure cost directly | Lower priority, paired with capacity limits and autoscaling |
| Urgent messages must jump ahead of normal messages in backlog | **No** | Message priority where queue type supports it, or separate queues |
| Guarantee processing order per `orderId` | **No** | Key-based partitioning/serialization, controlled consumer concurrency |
| Exclusive single active consumer with standby failover | **Not equivalent** | Single Active Consumer; verify differences by queue type/version |

### 4.4. Do Not Treat Consumer Priority as Traffic Rate Limiting

RabbitMQ does not provide a **minimum guaranteed share** or **weighted fair queueing** via `x-priority` alone. If the business promises 95% of VIP tenant events finish under 500 ms, measure VIP tenant queue wait and processing latency and dedicate sufficient capacity—do not simply set `x-priority=100` on a consumer.

When responsible load sharing is needed, use:

1. **Separate queues per tier/SLA** to isolate backlogs, retries, and consumer pools.
2. **Fixed shard queues** to bound queue count while reducing noisy-neighbor blast radius.
3. **Rate limiting / bounded fair schedulers** at producers and consumers.
4. **Per-tenant in-flight quotas** and per-tenant latency tracking.
5. **Autoscaling** driven by backlog, consumer capacity, CPU, and downstream latency.

## 5. Distinguishing Consumer Priority from Other Mechanisms

| Mechanism | Where is it configured? | Main effect | Limitations |
|---|---|---|---|
| **Consumer priority** | `basic.consume` argument `x-priority` | Picks higher-priority consumer when it has credit | Does not guarantee fairness or reorder urgent messages |
| **Message priority** | `BasicProperties.priority` and queue priority support | Orders/picks higher-priority messages first on delivery | Depends on queue type/version; delivered messages aren't recalled |
| **Prefetch** | `basic.qos` / listener container | Caps unacked deliveries, creating backpressure | Does not fairly divide workload across tenants |
| **Manual acknowledgement** | Consumer channel | Confirms delivery completion | Does not prevent duplicate business work if ack is lost |
| **Single Active Consumer (SAC)** | Queue argument `x-single-active-consumer` | Only one active consumer at a time | Not used to spread messages across multiple consumers simultaneously |
| **Exclusive consumer** | Flag at `basic.consume`, classic queues | Demands a single exclusive consumer | Unsuitable for common multi-consumer patterns |
| **Publisher confirms** | Publisher channel | Broker confirms responsibility for publish | Does not prove a consumer completed processing |

**Message priority and consumer priority are two independent layers.** For example, a classic priority queue can declare `x-max-priority`, and publishers send `BasicProperties.priority` per message. Yet telling the broker which **specific consumer** to deliver to when multiple consumers exist requires `x-priority` on `basic.consume`.

For quorum queues, message priority support and levels have evolved across RabbitMQ releases; do not blindly apply every classic `x-max-priority` example to quorum queues. For **consumer priority**, always check the consumption style and SAC mode in your target release.

**SAC is a special case:** when `x-single-active-consumer=true` is enabled, active consumer selection differs from ordinary priority dispatch. On quorum queues in releases supporting priority preemption (RabbitMQ 4.0+), a higher-priority consumer can take over once older deliveries are acked. On classic queues, do not assume consumer priority behaves identically to quorum SAC active switching. Never use the two concepts interchangeably.

## 6. Java Client: Two Consumers with Different Priorities on One Queue

This example uses the **RabbitMQ Java Client** (`com.rabbitmq:amqp-client` 5.x) and Java 17+. Its goal is **observation**, not proving exact delivery ratios. Run against a lab broker/vhost with `configure`, `write`, and `read` permissions, supplying `RABBITMQ_URI` via an environment variable.

### 6.1. Lab Topology

```text
Exchange: lab.consumer-priority.x       (direct, durable)
Queue:    lab.consumer-priority.q       (classic, durable)
Binding:  "work.created" -> lab.consumer-priority.q

Consumer HIGH: x-priority=10, prefetch=1, simulated processing 1400 ms
Consumer LOW:  x-priority=0,  prefetch=1, simulated processing 100 ms
Publisher:     24 small messages, deliveryMode=2, publisher confirms
```

Both consumers open **separate connections and channels** so flows stay clear and a single Java channel is never shared across threads. Both use `autoAck=false` and call `basicAck` only after simulated work finishes.

```mermaid
flowchart LR
    PUB["Publisher"] -->|"work.created"| X{"Direct exchange<br/>lab.consumer-priority.x"}
    X --> Q[("lab.consumer-priority.q")]
    Q -->|"If HIGH has credit"| H["HIGH consumer<br/>x-priority=10<br/>prefetch=1"]
    Q -->|"When HIGH is blocked"| L["LOW consumer<br/>x-priority=0<br/>prefetch=1"]
    H -.->|"basic.ack"| Q
    L -.->|"basic.ack"| Q
```

### 6.2. Runnable Lab Java Code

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
import java.util.concurrent.atomic.AtomicInteger;

public class ConsumerPriorityLab {
    private static final String EXCHANGE = "lab.consumer-priority.x";
    private static final String QUEUE = "lab.consumer-priority.q";
    private static final String ROUTING_KEY = "work.created";
    private static final int TOTAL = 24;

    // A callback only acks on the channel that received the delivery.
    private static DeliverCallback handler(
        String label,
        Channel channel,
        long delayMillis,
        AtomicInteger processed,
        CountDownLatch finished
    ) {
        return (consumerTag, delivery) -> {
            long tag = delivery.getEnvelope().getDeliveryTag();
            try {
                // Simulates processing time; NEVER sleep in production.
                Thread.sleep(delayMillis);
                String payload = new String(
                    delivery.getBody(), StandardCharsets.UTF_8
                );
                System.out.println(label + " processed " + payload);

                // Demo: replace with validation, idempotency, and commit.
                channel.basicAck(tag, false);
                processed.incrementAndGet();
                finished.countDown();
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
                // If interrupted mid-processing: return message to queue.
                // Production must handle bounded retries/redelivery.
                channel.basicNack(tag, false, true);
            }
        };
    }

    public static void main(String[] args) throws Exception {
        String uri = System.getenv("RABBITMQ_URI");
        if (uri == null || uri.isBlank()) {
            throw new IllegalStateException("Missing RABBITMQ_URI");
        }
        ConnectionFactory factory = new ConnectionFactory();
        factory.setUri(uri);
        factory.setRequestedHeartbeat(30);

        CountDownLatch finished = new CountDownLatch(TOTAL);
        AtomicInteger highCount = new AtomicInteger();
        AtomicInteger lowCount = new AtomicInteger();
        AtomicInteger returned = new AtomicInteger();

        try (Connection publisherConnection =
                 factory.newConnection("lab-priority-publisher");
             Connection highConnection =
                 factory.newConnection("lab-priority-high");
             Connection lowConnection =
                 factory.newConnection("lab-priority-low");
             Channel publisher = publisherConnection.createChannel();
             Channel high = highConnection.createChannel();
             Channel low = lowConnection.createChannel()) {

            publisher.exchangeDeclare(
                EXCHANGE, BuiltinExchangeType.DIRECT, true
            );
            publisher.queueDeclare(
                QUEUE, true, false, false,
                Map.of("x-queue-type", "classic")
            );
            publisher.queueBind(QUEUE, EXCHANGE, ROUTING_KEY);

            // Prefetch on each respective channel before basic.consume.
            high.basicQos(1);
            low.basicQos(1);

            high.basicConsume(
                QUEUE,
                false,
                Map.of("x-priority", 10),
                handler("HIGH", high, 1400, highCount, finished),
                consumerTag -> { }
            );
            low.basicConsume(
                QUEUE,
                false,
                Map.of("x-priority", 0),
                handler("LOW", low, 100, lowCount, finished),
                consumerTag -> { }
            );

            publisher.confirmSelect();
            publisher.addReturnListener(message ->
                returned.incrementAndGet()
            );

            for (int i = 1; i <= TOTAL; i++) {
                String eventId = "evt-lab-" + i;
                String body = "{\"eventId\":\"" + eventId + "\"}";
                AMQP.BasicProperties props =
                    new AMQP.BasicProperties.Builder()
                        .messageId(eventId)
                        .contentType("application/json")
                        .deliveryMode(2)
                        .build();

                publisher.basicPublish(
                    EXCHANGE, ROUTING_KEY, true, props,
                    body.getBytes(StandardCharsets.UTF_8)
                );
            }
            publisher.waitForConfirmsOrDie(10_000);
            if (returned.get() != 0) {
                throw new IllegalStateException(
                    "Unroutable message detected"
                );
            }

            if (!finished.await(60, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "Consumers did not finish within lab timeout"
                );
            }
            System.out.println(
                "HIGH=" + highCount.get() +
                ", LOW=" + lowCount.get()
            );
        }
    }
}
```

**Reading the code:**

1. Each consumer has its own `Channel`; `basicQos(1)` gives one credit per consumer. Ack uses the **delivery tag on the exact channel that received the message**.
2. `Map.of("x-priority", 10)` and `Map.of("x-priority", 0)` are passed in **`basic.consume`**, not in `queueDeclare` or `BasicProperties`.
3. While HIGH holds one message and sleeps for 1400 ms, it is out of credit; LOW can receive messages and finish multiple turns faster.
4. Once HIGH acks and regains credit, RabbitMQ can prefer HIGH again for the next delivery. There is no rule guaranteeing HIGH handles over half the messages.
5. The publisher uses confirms, `mandatory=true`, and a return listener so "publish call didn't throw" is not confused with "reached a queue". This is **independent** of consumer priority.
6. The program waits up to 60 seconds and exits; network errors, redeliveries, or overly slow workloads can time out. This is a demo without full production retry/DLQ/idempotency logic.

### 6.3. Tweaking Parameters One by One to Understand Impact

| Lab change | What to observe |
|---|---|
| Set both HIGH and LOW to `x-priority=0` | Broker no longer prefers HIGH by tier; observe distribution between two ready consumers |
| Keep HIGH = 10, LOW = 0, both process in 100 ms | HIGH can receive most messages while keeping credit; LOW may get very few |
| HIGH processes in 1400 ms, LOW in 100 ms, prefetch = 1 | LOW can process many turns while HIGH is blocked |
| HIGH prefetch = 20, LOW prefetch = 1 | HIGH can receive more unacked messages upfront; not necessarily faster overall |
| Stop LOW, keep only HIGH | HIGH processes at its own pace; queue builds up if publisher is faster |
| Stop HIGH, keep only LOW | LOW processes every message it can accept |
| Reconnect HIGH | New consumer registers with priority argument; messages already delivered to LOW are not recalled |

Results vary across runs due to registration timing, scheduling, confirms, and queue state. **Never write a test asserting HIGH receives exactly 12/24 messages.** Instead verify the property: when HIGH has credit, the broker prefers HIGH; when HIGH is blocked, LOW can receive and keep processing.

### 6.4. Caution with Error Handling in Callbacks

`Thread.sleep` here is **solely to make behavior observable**. In production, business handlers must execute real transactions, ack after commit, and have clear error paths:

- Transient errors: bounded retry/backoff; avoid repeated `basicNack(..., requeue=true)` hot loops.
- Permanent errors: reject/nack without requeue to dead-letter if DLX/DLQ is fully configured; without a DLX, messages can be dropped.
- Consumer crash before ack: broker can redeliver; use `eventId` and idempotency.
- Never use a delivery tag as a business ID; tags are valid only on the current channel.
- To change priority of a running consumer, cancel/re-register the consumer or reconfigure the listener container; you cannot change consumer priority via message headers.

## 7. Spring AMQP: Setting Consumer Arguments on Listener Containers

In Spring AMQP, the explicit way to set `x-priority` is configuring **`SimpleMessageListenerContainer`** with `setConsumerArguments`. This is directly supported by Spring AMQP; do not confuse it with message priority or `@RabbitListener` `concurrency`.

### 7.1. Declaring Two Containers with Different Priorities

Example using Spring Boot/Spring AMQP (`ConnectionFactory` bean already configured for broker/vhost). In the lab, both containers read a queue pre-declared via `RabbitAdmin` or provisioning.

```java
import java.nio.charset.StandardCharsets;
import java.util.Map;
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageListener;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.listener.SimpleMessageListenerContainer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ConsumerPriorityContainers {
    private static final String QUEUE = "lab.consumer-priority.q";

    private SimpleMessageListenerContainer create(
        ConnectionFactory connectionFactory,
        String label,
        int priority
    ) {
        SimpleMessageListenerContainer container =
            new SimpleMessageListenerContainer(connectionFactory);
        container.setQueueNames(QUEUE);
        container.setConcurrentConsumers(1);
        container.setMaxConcurrentConsumers(1);
        container.setPrefetchCount(1);
        container.setAcknowledgeMode(AcknowledgeMode.AUTO);
        container.setConsumerArguments(
            Map.of("x-priority", priority)
        );
        container.setMessageListener((MessageListener) message -> {
            handleSafely(label, message);
        });
        return container;
    }

    private void handleSafely(String label, Message message) {
        String json = new String(
            message.getBody(), StandardCharsets.UTF_8
        );
        // DEMO: replace with validation, idempotent processing,
        // business transaction, and commit before returning.
        System.out.println(label + " processed " + json);
    }

    @Bean("highPriorityContainer")
    public SimpleMessageListenerContainer highContainer(
        ConnectionFactory connectionFactory
    ) {
        return create(connectionFactory, "HIGH", 10);
    }

    @Bean("lowPriorityContainer")
    public SimpleMessageListenerContainer lowContainer(
        ConnectionFactory connectionFactory
    ) {
        return create(connectionFactory, "LOW", 0);
    }
}
```

In this code:

- Each container has **one consumer** and **prefetch=1** to make blocked/unblocked states easy to see. You can run both containers in the same lab app or separate them into two services/pods configured to instantiate only the container matching each process's role.
- `setConsumerArguments(Map.of("x-priority", priority))` applies the argument when the **consumer registers with the broker**.
- Spring's `AcknowledgeMode.AUTO` means the container typically acks **after the listener succeeds**; it is **not equivalent** to AMQP `autoAck=true`.
- `handleSafely` only prints the payload for demonstration; real apps need schema validation, transactions, idempotency, and timeouts. When the method throws an exception, reject/requeue/retry depends on container/error-handler configuration.
- Spring Boot requires proper connection factory, queue, and binding configuration; this snippet does not declare the exchange/queue itself. If another `@RabbitListener` also listens on the same queue, it adds an **extra competing consumer** with its own priority, altering expected results.

### 7.2. Should You Use Multiple `@RabbitListener`s to Create Priority?

You can organize listeners by application profile or separate listener container factories, provided you ensure the **`x-priority` consumer argument is actually sent during `basic.consume`**. Naming a bean "highPriority" or putting `@Order` on a method does not control broker delivery order.

If a listener container scales concurrency automatically, it creates **multiple consumers with the same priority**. Thus when scaling:

```text
HIGH container: concurrency = 4, x-priority = 10
LOW container:  concurrency = 2, x-priority = 0
```

this means **four high-priority consumers and two low-priority consumers**, not a "4:2 weighted priority queue". While all four HIGH consumers have credit, LOW may get zero messages. When all four HIGH consumers are blocked, LOW can accept more.

### 7.3. Never Guess Framework Default Prefetch

Spring AMQP has changed default prefetch across releases; modern versions often use a default large enough to keep consumers busy. In priority labs, **explicitly call `setPrefetchCount(1)`** instead of relying on defaults.

In production, pick prefetch based on message size, processing time, memory, concurrency, and network latency. Low prefetch helps the broker detect saturated consumers sooner at the cost of potential throughput loss; high prefetch boosts pipelining and memory usage while letting high-priority consumers pull more deliveries upfront.

## 8. Designing Priority Without Breaking Fairness and SLAs

### 8.1. Define Your Goal Before Choosing Priority

Several requirements look similar yet differ fundamentally:

| Business requirement | Is consumer priority a good fit? | Reason |
|---|---|---|
| Prefer primary-region workers; use standby region only if primary cannot take more | **Conditionally suitable** | Set high priority on primary, low on standby; understand fallback happens via prefetch |
| Use cheap machines first, expensive ones when cheap machines saturate | **Can work** | Standby receives when high is blocked; actual cost is not measured by the broker |
| Guarantee each worker group gets at least 30% of messages | **No** | No minimum-share guarantee exists in `x-priority` |
| Dedicate processing capacity for VIP tenants | **Insufficient** | Needs per-tenant queues/consumer pools, quotas, and routing |
| Urgent SLA messages must jump ahead of normal messages | **Not directly** | Needs message classification, queue priority, or separate queues/workers |
| One consumer processes while another waits strictly for failover without running concurrently | **Not equivalent to SAC** | Consumer priority still lets LOW receive whenever HIGH is prefetch-blocked |
| Split work roughly evenly across peer workers | **Do not set different priorities** | Keep equal `x-priority=0`, tune prefetch and concurrency |

### 8.2. "Soft" Priority vs. "Hard" Priority

**Soft priority** means "pick HIGH when possible"; LOW can still take work when HIGH is blocked. Consumer priority fits this soft-priority pattern well.

**Hard priority** such as "LOW must never take work while HIGH is alive" or "type A messages always overtake type B" requires different mechanisms. If HIGH has `prefetch=1` and takes a long time on one message, RabbitMQ can deliver to LOW even while HIGH's connection is alive. That is **correct** consumer-priority behavior.

If you need **strictly one active consumer**, evaluate Single Active Consumer and failover behavior on a suitable queue type. If you need **one message class strictly prioritized over another**, split high/low work queues or use supported message priority features. Do not substitute consumer priority for these stronger contracts.

### 8.3. Message Ordering and Concurrent Processing

Suppose the broker delivers event `A` to HIGH and `B` to LOW shortly after:

```text
HIGH receives A   → takes 5 seconds → commits A
LOW receives B    → takes 100 ms    → commits B
```

**Delivery** order might be A then B, yet **business commit** order is B then A. Consumer priority does not recall B when HIGH regains credit, does not guarantee FIFO execution, and does not protect order-dependent operations like `OrderCreated` followed by `OrderCancelled`.

If ordering per `orderId` is mandatory, choose a compatible design such as key-based partitioning/queues, sequential processing per partition, or controlled concurrency. With competing consumers on one queue, account for redeliveries, nacks, and business races.

### 8.4. Tenant Fairness Within a Shared Queue

A shared queue may hold:

```text
tenant=acme:  8,000 waiting messages
tenant=nova:    200 waiting messages
```

Consumer priority only decides **which worker** receives the next delivery, not **which tenant** deserves service. If the broker is delivering consecutive `acme` messages from the head of the queue, giving a "nova" worker high priority **will not** make the broker inspect `tenantId` and feed only nova messages to that worker.

Solutions depending on requirements:

- Separate queues per tenant/SLA when strict backlog isolation is needed; avoid creating excessive queues if tenant counts are huge.
- Use a fixed set of shard queues with controlled key mapping/worker pools and per-tenant rate limits.
- If sharing a queue, implement fair scheduling upstream before publishing instead of expecting the broker to inspect tenant IDs.
- Track queue wait, processing latency, and in-flight work **per tenant**, not just queue totals.

Separate vhosts isolate namespaces/permissions, yet do not turn tenants into physically isolated RabbitMQ clusters. Fairness mechanisms also do not replace **authorization**: consumers must validate tenant context before accessing tenant data.

## 9. Priority Under Failures, Retries, Quorum Queues, and Single Active Consumer

### 9.1. When a High-Priority Consumer Fails

| Event | Typical impact | Required handling |
|---|---|---|
| HIGH holds unacked deliveries equal to prefetch | LOW can begin receiving new messages | Monitor processing duration, prefetch, and unacked |
| HIGH stops acking due to slow DB | HIGH blocks when credit runs out; LOW keeps taking work if it has credit | Fix downstream; do not treat DB issues as priority issues |
| HIGH loses connection | Broker can redeliver unacked deliveries; LOW can receive them | Idempotency, reconnects, timeouts, and duplicate checks |
| HIGH unsubscribes via `basic.cancel` | HIGH stops competing on queue | Manage listener lifecycle and re-subscribe when healthy |
| HIGH recovers and re-registers high priority | New deliveries prefer HIGH again | Deliveries already taken by LOW are not recalled |
| LOW repeatedly fails and requeues | Can create redelivery loops, adding load | Retry with backoff/limits, DLX/DLQ |

**Do not treat LOW as an effortless business failover.** Both groups must support the same schema, reach the right database, and process idempotently. If HIGH and LOW run in regions with different permissions, design replication, secrets, TLS, and downstream connectivity before relying on standby fallback.

### 9.2. Quorum Queues and Consumer Priority

Quorum queues are Raft-replicated queues meant for critical workloads needing node-failure resilience while a majority remains. Consumer priority remains a **consumer-selection** concept, not replica/leader priority, and does not govern quorum writes.

- A quorum queue with normal multiple consumers can distribute by consumer priority; **never infer priority increases replication capacity**.
- Quorum queues can emit redeliveries or enforce delivery limits per policy. For poison messages, configure DLX and monitor delivery-limit.
- If a queue enables **Single Active Consumer**, RabbitMQ applies distinct semantics: in supporting quorum queue versions, consumer priority can influence active consumer choice when a higher-priority consumer joins, transitioning once prior deliveries are acked per SAC rules.
- The lab queue in this lesson **does not enable SAC**; thus HIGH/LOW are normal competing consumers and LOW can receive while HIGH is blocked.

Never turn on `x-single-active-consumer=true` just to "test stronger priority" without understanding how it alters concurrency and failover. It is a **queue declaration attribute** requiring upfront design, not just a `basic.consume` flag.

### 9.3. Separate Retries/Dead-Lettering from Priority

`x-priority` does not determine where a nacked message goes. When a consumer fails:

```mermaid
flowchart TD
    C["HIGH or LOW consumer"] --> OK{"Business processing succeeded?"}
    OK -->|Yes| ACK["basic.ack after commit"]
    OK -->|No| E{"Transient error?<br/>Attempts left?"}
    E -->|Yes| RETRY["Bounded retry + backoff<br/>with persisted state"]
    E -->|No| DLX["Reject/nack without requeue<br/>→ DLX/DLQ if configured"]
    RETRY --> Q[("Queue processed when due")]
```

Calling `basicNack(tag, false, true)` repeatedly bounces failing messages around, consuming credit and adding load. Retry limits, error classification, and DLQ triage are independent requirements regardless of which consumer holds priority.

### 9.4. Publisher Confirms Are Unrelated to Consumer Choice

A publisher may receive a confirm `ack` from the broker while the message sits `Ready` or is being handled by HIGH/LOW. Publisher confirms report that the broker accepted the message per queue semantics; they **do not report which consumer will receive it** or whether the consumer committed.

If a publish confirm is lost, publisher retries can create duplicates; if a consumer commits and loses its ack, the broker can redeliver. Therefore both HIGH and LOW must enforce idempotency via `eventId` and ack after safe completion.

## 10. Monitoring Distribution and Fairness Limits

### 10.1. Recommended Metrics

| Metric | Layer | Purpose |
|---|---|---|
| `messages_ready` | Queue | Are messages piling up due to lack of consumer capacity? |
| `messages_unacknowledged` | Queue | How many deliveries are currently unacked? |
| Deliver rate / ack rate | Queue/consumer app | How fast is the broker dispatching vs. workers completing? |
| `consumer.received.count{role=HIGH/LOW}` | Application | How many deliveries did each tier receive? |
| `consumer.ack.count{role=HIGH/LOW}` | Application | How many did each tier finish successfully? |
| `consumer.processing.latency` p50/p95/p99 | Application | Is a tier slow and exhausting prefetch? |
| `consumer.inflight` / credit estimate | Application | Which workers hold many unacked messages? |
| Consumer count / reconnects / cancellations | Broker & app | Are high-priority consumers actually subscribed and healthy? |
| Redelivery / nack / DLQ rate | Broker & app | Are there retry loops or poison messages? |
| CPU, RAM, DB pool, network | App & infra | Is the bottleneck outside RabbitMQ? |

Names like `consumer.received.count` are **suggested application telemetry names**, not assertions that RabbitMQ exports those exact metric names natively. Use sensible tags like `role`, `queue`, and `service` while bounding cardinality; never create a time series per `eventId`.

### 10.2. Do Not Conclude from One Chart That the Broker Dispatched "Wrongly"

Suppose HIGH gets 5 messages and LOW gets 95 in one minute. Before concluding RabbitMQ ignored priority, ask:

1. Did HIGH actually register with `x-priority=10`, or was it only in a config object the container never applied?
2. Does HIGH have `basicQos(1)`, process slowly, or hold unacked deliveries?
3. Did HIGH subscribe before messages arrived, or after LOW already drained the backlog?
4. How many HIGH/LOW consumers are actually active on the queue?
5. Are unexpected consumers (e.g., a `@RabbitListener` defaulting to priority 0) also subscribed?
6. Are there network stalls, downstream timeouts, nacks/requeues, or consumer reconnects?
7. Are you measuring **deliveries**, **successful acks**, or **business executions**, since they can differ?

A consumer can flip between ready and blocked many times per second; the Management UI does not expose a stable per-decision trace of every priority choice. Always correlate **registered priority**, prefetch, unacked count, and processing speed over the same window.

### 10.3. Track Fairness in Ways Aligned with SLAs

If every group/tenant requires a minimum share of capacity, track a relevant ratio, such as:

```text
accepted_share(group, 1 minute)
    = group_successfully_processed_messages
      / total_successfully_processed_messages
```

and monitor `queue_wait_age` plus processing latency per group. Still, **a 50/50 split is not a RabbitMQ consumer priority contract**. When SLAs demand minimum shares, enforce quotas/fair scheduling directly and verify with metrics.

## 11. Hands-On Verification in the RabbitMQ Management UI

### 11.1. Environment Setup

Use only a **dedicated lab** RabbitMQ instance—never touch queues holding real data. Enable the Management UI, ensure an account with matching vhost permissions, and add `com.rabbitmq:amqp-client` to your Java project. Typically the UI runs at `http://localhost:15672` and Java AMQP connects on `5672` (or your configured TLS port).

Throughout the lab, use the **same vhost** and topology:

```text
Exchange: lab.consumer-priority.x   type=direct, durable=true
Queue:    lab.consumer-priority.q   type=classic, durable=true
Binding:  routing key "work.created"
Consumer HIGH: x-priority=10
Consumer LOW:  x-priority=0
```

Create the exchange, queue, and binding in the UI or by running `ConsumerPriorityLab` from Section 6. Do not accidentally set `x-max-priority` thinking you configured consumer priority: `x-max-priority` enables **message priority** on classic queues, whereas consumer priority is passed in `basic.consume`.

Pass `RABBITMQ_URI` via an environment variable with protected credentials. Format example:

```text
amqp://<user>:<encoded-password>@localhost:5672/%2F
```

`%2F` is the default vhost `/`. In production, use TLS and a secret manager, and never log URIs containing passwords. Lab settings are not production recommendations verbatim.

### 11.2. Experiment A — Equal Priority

1. Set both HIGH and LOW to priority `0`, prefetch `1`, and equal simulated processing times.
2. Ensure the queue starts empty with no third consumer.
3. Publish a few dozen messages with distinct `eventId`s.
4. Record delivery/ack counts per consumer. Distribution can look roughly even when both keep credit, though exact 50/50 is not required.
5. In the UI, watch `Ready`, `Unacked`, and consumer count; use app logs to tell HIGH and LOW apart.

**Takeaway:** round-robin within an equal-priority tier is a basic dispatch mechanism, not a guarantee of equal completion times or SLAs.

### 11.3. Experiment B — HIGH Has Higher Priority and Stays Ready

1. Set HIGH `x-priority=10`, LOW `x-priority=0`.
2. Give HIGH a short processing time and sufficient prefetch so it usually keeps credit.
3. Publish a batch of messages after **both consumers are registered**.
4. Observe HIGH can take almost every message, while LOW gets few or none.

**Takeaway:** lower-priority consumers can starve when higher-priority consumers stay eligible to receive. That does **not** violate priority semantics.

### 11.4. Experiment C — HIGH Is Slow and Hits Prefetch

1. Keep HIGH priority `10`, LOW `0`, both prefetch `1`.
2. Use simulated delays: HIGH `1400 ms`, LOW `100 ms`.
3. Publish 24 messages as in the Java code.
4. Record HIGH/LOW processed counts and `Unacked`. HIGH holds one unacked delivery and blocks on credit; LOW keeps taking work when able.
5. Change HIGH's prefetch to `10` while keeping everything else fixed, and run a fresh test on a clean queue. Compare distribution and memory.

**Takeaway:** changing prefetch shifts observed priority behavior in practice, yet does not turn `x-priority` into a ratio-splitting contract.

### 11.5. Experiment D — HIGH Disconnects

In an **isolated lab**, let HIGH hold an unacked delivery and stop HIGH's connection/process in a controlled way. Observe:

- The unacked message can be redelivered to an active remaining consumer.
- LOW can keep taking work while it has credit.
- When HIGH reconnects and registers `x-priority=10`, new deliveries consider the restored priority; messages already being processed by LOW are not pulled back to HIGH.
- If a side effect committed before the ack was lost, redelivery can cause duplicate execution without idempotency.

**Never** perform this test on a production RabbitMQ cluster, and never force memory/disk alarms on a shared broker to "test fairness".

### 11.6. Results Recording Table

| Test | HIGH priority | LOW priority | HIGH prefetch | Conclusion to verify |
|---|---:|---:|---:|---|
| A: equal tier | 0 | 0 | 1 | Shared across ready consumers, exact ratio not required |
| B: HIGH healthy | 10 | 0 | 1 or higher | HIGH preferred whenever it has credit |
| C: HIGH slow | 10 | 0 | 1 | LOW can take work while HIGH is blocked |
| C2: HIGH slow, larger prefetch | 10 | 0 | 10 | HIGH can pull more unacked deliveries upfront |
| D: HIGH disconnected | Offline | 0 | N/A | LOW continues receiving; redelivery can occur |

When reusing a queue across tests, **clean up lab data safely** or create a new queue per run so leftover messages and redeliveries do not muddy results. Purge only your own lab queue when sure nothing needs to be kept.

## 12. Common Troubleshooting Scenarios

| Symptom | Common wrong hypothesis | What to check and how to resolve |
|---|---|---|
| LOW receives more than HIGH | "RabbitMQ is ignoring priority." | HIGH may be blocked on prefetch, slow downstream, or subscribed late; measure unacked/latency and actual arguments |
| LOW receives zero messages | "LOW is broken." | HIGH may always have credit; starvation is normal; check consumer count, logs, and connection |
| Equal priority yet uneven counts | "Round-robin is broken." | Active timing, prefetch, ack speed, reconnects, nacks, and concurrency |
| Changed `x-priority` in code yet distribution didn't change | "Must restart broker." | Registered consumers must cancel/re-register, and listener container must apply new consumer arguments |
| Changed `BasicProperties.priority` yet HIGH/LOW didn't shift | "Didn't set priority high enough." | `BasicProperties.priority` is **message priority**, distinct from `x-priority` on `basic.consume` |
| Raising prefetch gave LOW less work | "Broker over-prioritizes HIGH." | HIGH holds more unacked deliveries before hitting prefetch, blocking less often |
| Both workers processed the same `eventId` | "Consumer priority duplicates messages." | Investigate redelivery, publish retries, lost confirms/acks; implement idempotency |
| Queue `Ready` grows while HIGH is active | "HIGH has priority so queue can't back up." | Consumer/downstream capacity may be lower than publish rate |
| UI shows consumer `active=true` yet LOW still gets messages | "UI contradicts priority." | `active` does not directly represent the priority scheduler's instantaneous credit/blocked state |
| HIGH keeps failing, messages hot-requeue | "Just raise LOW's priority." | Fix poison-message handling, bounded retries, DLX/DLQ, and downstream errors |
| Enabled Single Active Consumer and LOW gets nothing even when HIGH hits prefetch | "Priority broke." | SAC changes consumption semantics; inspect queue type, version, and active-consumer switching |

### 12.1. Configuration Verification Checklist Before Hunting for Bugs

- Are HIGH and LOW subscribed to the **same queue in the same vhost**?
- Is `x-priority` placed in **consumer arguments** of `basic.consume`?
- Do both consumers have `autoAck=false` / expected ack mode and configured prefetch?
- Does the queue unexpectedly have `x-single-active-consumer` or an exclusive consumer enabled?
- How many other consumers from Spring instances or other deployments are also reading the queue?
- Is the producer publishing to the right exchange/routing key/binding with `Ready` messages present?
- Are consumers acking after commit, experiencing downstream timeouts, GC pauses, or network congestion?
- Are retry/requeue loops or dead-letter policies altering observed counts?
- Do metrics track **delivered** vs. **successfully processed** counts?

## 13. Applied Exercises and Self-Assessment

### Scenario 1 — Primary and Backup

A queue has two consumers:

```text
PRIMARY: x-priority = 20, prefetch = 5
BACKUP:  x-priority = 0,  prefetch = 5
```

PRIMARY still has credit and processes very quickly. Is BACKUP guaranteed to receive at least 1 out of every 10 messages?

**Answer:** No. PRIMARY can be selected for nearly every delivery while ready. Consumer priority gives no minimum quota to BACKUP.

### Scenario 2 — Processing Speed Reverses Expectations

HIGH `x-priority=10`, prefetch=1, processes in 3 seconds/message; LOW `x-priority=0`, prefetch=1, processes in 100 ms/message. A burst of 50 messages is published. Can LOW process more than HIGH?

**Answer:** Yes. HIGH becomes blocked while holding an unacked delivery; LOW keeps receiving during that time. Priority governs **the next delivery when consumers have credit**, not how total messages are divided.

### Scenario 3 — Message Priority

A publisher sets `BasicProperties.priority=9`, while all consumers use `x-priority=0`. Which consumer gets priority?

**Answer:** A message's `priority` does not change **consumer** priority. Whether a message is ordered ahead depends on queue type and message-priority configuration. Once selected for delivery, consumers tied at `x-priority=0` compete based on readiness.

### Scenario 4 — Same Priority Tier

Three consumers share priority 10, each with prefetch 1, yet one is much slower. Does the broker force each consumer to finish exactly one-third of messages?

**Answer:** No. Round-robin dispatch only considers consumers able to accept deliveries; ack speed, network, and blocked status fluctuate continuously. **Completed** message counts are never guaranteed equal.

### Scenario 5 — Per-Tenant Priority

One queue holds messages from three tenants. Two consumers have priorities 10 and 0. The business wants VIP tenants to get at least 40% of processing capacity. Is raising `x-priority` sufficient?

**Answer:** No. The broker does not allocate percentages by tenant ID via consumer priority. You need tenant-based classification/routing or a fair scheduler, rate limits, quotas, and actual SLA monitoring.

### Scenario 6 — Consumer Crash and Duplicate Processing

HIGH committed business changes, then disconnected before `basic.ack`. LOW receives the redelivery of the same message. Does consumer priority prevent duplicate processing?

**Answer:** No. LOW can receive the delivery because the broker never got the ack. You need `eventId` and idempotent transactions/inbox or unique constraints so side effects do not execute twice.

### Scenario 7 — Single Active Consumer

A quorum queue enables `x-single-active-consumer=true`. Does consumer priority mean the exact same thing as on two normal consumers without SAC?

**Answer:** No. SAC maintains **one active consumer** at a time with its own active-switching rules. On supporting quorum queue versions, a higher-priority consumer can replace the active one once prior deliveries are acked. Do not extrapolate non-SAC lab behavior onto SAC.

### Operations Checklist

- [ ] Confirmed the goal is **preferring ready consumers**, not enforcing fairness or per-message priority.
- [ ] `x-priority` is passed accurately via `basic.consume` or Spring listener containers; default consumer priority is 0.
- [ ] Prefetch/concurrency are set explicitly, accounting for memory and unacked deliveries.
- [ ] Ack occurs after successful processing; idempotency covers redeliveries and retries.
- [ ] Bounded retries, backoff, DLX/DLQ, and poison-message handling exist.
- [ ] Consumer priority is not confused with Single Active Consumer or message priority.
- [ ] Tested healthy primary, blocked primary, disconnection, and recovery on a lab broker.
- [ ] Measuring deliveries/acks, processing latency, Ready/Unacked, reconnects, and downstream health.
- [ ] If tenant/workload fairness SLAs exist, implemented quotas, schedulers, or separate queues/shards instead of relying on `x-priority`.
- [ ] Broker, vhost, TLS, credentials, and `read`/write permissions are configured cleanly for consumers/producers.

## 14. References and Conclusion

Consult official docs to verify version-specific semantics:

- [RabbitMQ — Consumer Priorities](https://www.rabbitmq.com/docs/consumer-priority): active/blocked concepts, `x-priority`, consumer preference, and equal-tier round-robin.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): `basic.qos` meaning and RabbitMQ's per-consumer prefetch scope.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): acknowledgements, Single Active Consumer, consumer activity, and concurrency.
- [Spring AMQP — Asynchronous Consumer](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): configuring `SimpleMessageListenerContainer.setConsumerArguments` and consumer priority.

**Takeaway:** `x-priority` prefers **consumers currently able to receive messages**—it does not enforce distribution ratios or fairness. While HIGH has credit, LOW may receive no work; when HIGH is constrained by prefetch or network, LOW can take and complete far more work. To build a system that is both reliable and fair, pair it with prefetch, manual acknowledgements, idempotency, retry/dead-lettering, fair scheduling/rate limiting, and SLA monitoring—never just a large priority integer.

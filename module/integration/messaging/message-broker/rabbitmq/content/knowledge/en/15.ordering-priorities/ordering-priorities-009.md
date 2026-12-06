# Distinguishing Message Priority from Consumer Priority

An application handles three types of tasks: **urgent payment status updates**, **regular notifications**, and **background report generation**. When RabbitMQ receives many messages, the application wants payments processed before reports. At the same time, operations wants to prefer a **dedicated consumer** during business hours while still allowing a **backup consumer** to pick up work when the primary consumer is too busy or disconnected.

Both needs are often loosely called "RabbitMQ priority" even though they belong to **two completely different mechanisms**:

- **Message priority** prioritizes **which message in the queue** is selected for the next delivery.
- **Consumer priority** prioritizes **which consumer subscribed to the queue** is selected to receive the next delivery.

The two mechanisms can be used separately or combined; they **do not replace each other** and do not by themselves guarantee latency or business completion order.

This lesson belongs to the **Ordering and Priorities** chapter in module **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ**. It focuses on **distinguishing message priority from consumer priority** in RabbitMQ AMQP 0-9-1, configuration via RabbitMQ Java Client/Spring AMQP, queue type and version effects, prefetch, ACK/NACK, retries, dead-lettering, ordering, publisher confirms, load limits, and cluster operations. Examples use isolated vhosts and queues for safe practice.

## 1. Learning Objectives

After this lesson, you can:

1. Accurately distinguish **`basic.properties.priority`** (message-level) and **`basic.consume` argument `x-priority`** (consumer-level).
2. Understand the role of `x-max-priority` on **classic queues**, and priority limits on **quorum queues by version**.
3. Predict delivery selection for messages with varying priorities **while they remain ready**.
4. Explain when a **low-priority consumer** is permitted to receive messages even while a high-priority consumer stays connected.
5. Identify the impact of **prefetch, competing consumers, requeue/redelivery, and parallel processing** on ordering.
6. Write a Java Client producer with message priority, a Java consumer registering `x-priority`, and corresponding Spring AMQP examples.
7. Design labs comparing **message priority only**, **consumer priority only**, and **combining both mechanisms**.
8. Choose bounded priority architectures while controlling starvation, SLOs, durability, and idempotency.

## 2. Two Different Questions: Which Message, Which Consumer?

~~~mermaid
flowchart LR
    P["Publisher"] -->|"properties.priority=0/2/4"| E{"Exchange"}
    E --> Q[("Priority-capable Queue<br/>Ready messages")]
    Q -->|"Step 1: select message<br/>by queue priority"| S["Delivery candidate"]
    S -->|"Step 2: select consumer<br/>by x-priority/credit"| H["Consumer H<br/>x-priority=10"]
    S -->|"When H is blocked"| L["Consumer L<br/>x-priority=0"]
    H -.->|"ACK/NACK"| B["RabbitMQ broker"]
    L -.->|"ACK/NACK"| B
~~~

The diagram depicts **two logical broker decisions**, not two separate RPCs between components. Actual queue dispatch depends on queue type, prefetch, and consumer availability.

| Criterion | **Message Priority** | **Consumer Priority** |
| --- | --- | --- |
| Question | "**Which message** should be delivered next?" | "**Which consumer** should receive the next delivery?" |
| Attached to | **Message properties** on publish | **Consumer registration** via `basic.consume` |
| Java Client | `new AMQP.BasicProperties.Builder().priority(4)` | `channel.basicConsume(queue, false, Map.of("x-priority",10), …)` |
| Queue config | Classic: `x-max-priority`; quorum: version-dependent, does not use this argument | **Does not need** `x-max-priority` |
| Default value | Classic: unset message treated as 0; quorum 4.3+: defaults to 4 | Consumer without argument defaults to 0 |
| Scope | Messages still eligible for the queue to **dispatch** | Consumers subscribed to the **same queue** |
| Can it stop a currently running task? | **No** | **No** |
| Does it guarantee in-order business completion? | **No** | **No** |
| Risks | Low-priority latency, prefetch hoarding, queue overhead | Backup consumers starved of traffic, reliance on primary consumer |

**Quick reminder:** message priority lives on the **publisher and queue** side; consumer priority lives on the **consumer subscription and broker dispatcher** side.

## 3. Lifecycle and Where Priority Applies

A message passes through these steps:

1. Publisher sends to an **exchange** with a `routingKey` and optionally sets `BasicProperties.priority`.
2. Exchange uses **bindings** to route the message to one or more queues; **priority does not alter the routing key**.
3. Each queue applies its **message** priority policy according to **queue type and version**.
4. When a message is ready to send, the broker inspects current consumers and prefers an **active** **consumer** with high `x-priority`.
5. The message is sent with a **delivery tag** on the consuming channel; that delivery leaves the ready portion of the queue.
6. The consumer processes and **ACKs/NACKs/rejects**; on requeue/redelivery, order can change.

~~~mermaid
sequenceDiagram
    participant P as Publisher
    participant E as Exchange
    participant Q as Queue
    participant H as High-priority Consumer
    participant L as Low-priority Consumer
    P->>E: Publish A (message priority=1)
    E->>Q: Route A
    P->>E: Publish B (message priority=4)
    E->>Q: Route B
    Note over Q: If both remain ready:<br/>queue can choose B before A
    Q->>H: Deliver B (H active, x-priority=10)
    Note over H: H holds delivery, hits prefetch
    Q->>L: Deliver A (L active, x-priority=0)
    H->>Q: Consumer ACK B
    L->>Q: Consumer ACK A
~~~

Do not misread the diagram as saying "the broker always waits for B before delivering A." **If A was already delivered before B arrived, B cannot reclaim A's slot.**

## 4. Classic Queue Message Priority: Three Mandatory Steps

For a **classic queue** to prioritize message selection:

1. **Declare the queue with `x-max-priority`** upon creation. For instance, 4 means the queue tracks levels 0–4.
2. Publisher sets `priority` in **AMQP BasicProperties** on each message.
3. Let messages actually **sit in the queue** or accumulate multiple ready messages together before observing dispatch order.

~~~java
import java.util.Map;

channel.queueDeclare(
    "lab.priority.classic.q",
    true,  // durable
    false, // exclusive
    false, // autoDelete
    Map.of("x-max-priority", 4)
);

var lowProps = new com.rabbitmq.client.AMQP.BasicProperties.Builder()
    .priority(0).deliveryMode(2).build();

var highProps = new com.rabbitmq.client.AMQP.BasicProperties.Builder()
    .priority(4).deliveryMode(2).build();
~~~

**This is a queue argument, not a consumer argument.** The `x-max-priority` setting is **not** `x-priority`.

### Key Cases to Remember

| Queue | Message `priority` | Handling in a **Classic Queue** |
| --- | --- | --- |
| No `x-max-priority` declared | 4 | Queue **does not prioritize** messages by this property by default |
| `x-max-priority=4` | 4 | Priority level 4 |
| `x-max-priority=4` | 1 | Priority level 1 |
| `x-max-priority=4` | Unset | Treated as level 0 |
| `x-max-priority=4` | 9 | Clamped to queue max 4 |

AMQP `priority` is an unsigned byte in basic properties (range **0–255**). Higher numbers mean higher priority; **never create 255 priority tiers just to run urgent jobs**.

### Do Not Configure `x-max-priority` via Policy

RabbitMQ **does not support** defining a classic queue's `x-max-priority` via a runtime policy: the priority structure cannot be safely changed dynamically after a queue is created.

If an existing queue was created **without** `x-max-priority`, calling `queueDeclare` again with the same name and adding the argument can trigger **`PRECONDITION_FAILED`** due to mismatched queue properties. Never delete a production queue to "fix the error"; plan a new queue/migration, inspect backlog, and migrate traffic cleanly.

## 5. Cost of Many Priority Levels in Classic Queues

In classic priority queues, RabbitMQ manages separate internal **sub-queues / state per priority level**. More levels raise CPU, memory, and scheduling overhead without adding value if the business only has a few tiers.

| Tier Count | Example | Assessment |
| ---: | --- | --- |
| 1 (no priority) | All jobs equal | Simplest |
| 2–4 | Low / Normal / High / Critical | Usually sufficient to express business SLOs |
| 10 | Many gradations | Needs benchmarking; avoid needless complexity |
| 100+ | Almost one level per customer | Hard to operate, high overhead |

RabbitMQ recommends **a small number of levels, ideally 2–4**, for classic priority queues. Never turn `priority` into a "customer score 0–100" merely because the API permits it. Group into a few SLO tiers and apply separate rate limits/fairness where needed.

## 6. Message Priority on Quorum Queues: Version-Dependent

**Never claim "quorum queues do not support priority" across all versions**; equally, never apply classic `x-max-priority` to quorum queues expecting identical behavior.

| RabbitMQ | **Quorum Queue** Message Priority Behavior |
| --- | --- |
| **3.13** | Does not support classic-style message priorities |
| **4.0–4.2** | **Two-bucket** model, normal/high, relative dispatch ratio **2:1** high vs. normal; **not** strict 32-level ordering |
| **4.3 and later** | Supports **32 priority levels 0–31**, strict priority in ready state, with exceptions for prefetch and returned messages |

Per RabbitMQ 4.3+ docs, quorum queues **always enable** the 0–31 priority range. `x-max-priority` **applies only to classic queues** and **is ignored on quorum queues**; it is not needed to enable quorum priority. Priorities above 31 clamp to 31; **unset priority messages** in quorum 4.3+ default to level **4**, differing from classic's default of 0.

~~~java
// Quorum queue: message priority follows version semantics.
channel.queueDeclare(
    "lab.priority.quorum.q",
    true, false, false,
    Map.of("x-queue-type", "quorum")
);
// DO NOT pass x-max-priority=4 to configure quorum.
~~~

**Migration impact:** converting from a classic priority queue (`x-max-priority=4`, default 0) to quorum on RabbitMQ 4.3+ (default 4, max 31) can change the relative dispatch priority of **unset-priority** messages. Verify broker versions, update publish contracts, and re-test before switching topology.

### Requeue and TTL on Quorum 4.3+

Quorum queues in 4.3+ handle **returned messages** (from nack/reject/requeue per mechanism) in a **returns queue in return order**, not always preserving original priority. They also support priority-aware TTL scanning. **Never design an algorithm treating `priority` as an immutable ordering invariant across requeues.**

Official references: [RabbitMQ — Priority Support in Queues](https://www.rabbitmq.com/docs/priority) and [Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues). These details are **version-sensitive**; verify against your actual broker before deploying.

## 7. Priority Affects Only Messages Waiting to Be Dispatched

Suppose a **classic** queue enables `x-max-priority=4` with no active consumer yet.

| Time | Published Message | Priority | State Before Consuming |
| --- | --- | ---: | --- |
| T1 | L-1 | 0 | Ready |
| T2 | L-2 | 0 | Ready |
| T3 | H-1 | 4 | Ready |
| T4 | M-1 | 2 | Ready |

When a consumer **starts after T4** and handles one delivery at a time, expected dispatch order is:

~~~text
H-1 (4) -> M-1 (2) -> L-1 (0) -> L-2 (0)
~~~

Conversely, if the consumer was already active **before T1**, L-1/L-2 may be delivered immediately and become unacked; H-1 arriving later **cannot pull those deliveries back**.

~~~mermaid
flowchart TD
    A["L-1 already delivered<br/>currently UNACKED"] --> C["Consumer processing L-1"]
    H["H-1 just arrived<br/>priority=4"] --> Q[("Ready queue")]
    Q --> F{"Does consumer have credit?"}
    F -->|"Yes"| N["H-1 can be delivered"]
    F -->|"No"| W["H-1 must wait"]
    C -.->|"ACK L-1"| F
~~~

**Message priority does not preempt** already-delivered messages, cancel running transactions, or guarantee the most urgent message always achieves the lowest latency.

## 8. Prefetch Can Hide the Effect of Message Priority

A consumer with `prefetch=50` can be pre-delivered 50 low-priority messages. Afterwards, a publisher sends a high-priority message; the new message sits in the queue while the consumer has already hit its unacked quota.

| Scenario | What Can Happen |
| --- | --- |
| `prefetch=1`, sequential processing | Limits low messages held at consumer; high has a better chance at next dispatch |
| `prefetch=10` | Several low messages delivered before high, though broker still prioritizes high among remaining ready |
| `prefetch=50`, slow callback | Many low unacked; late-arriving high waits for credit to free |
| Consumer runs parallel workers | **Business completion** order can differ from **delivery** order |

**Prefetch does not add worker threads.** Raising prefetch can boost throughput for fast messages while lengthening the consumer's internal backlog and causing **head-of-line blocking** for late high-priority messages.

If urgent SLOs are strict, consider **separate queues** and dedicated worker capacity rather than relying solely on message priority inside a shared queue carrying background traffic.

## 9. Consumer Priority: `x-priority` in `basic.consume` Registration

Consumer priority is **not a message property**. When registering a consumer, the application passes an integer `x-priority` so the broker prefers higher-priority consumers on **the same queue**.

~~~java
// RabbitMQ Java Client: this map is passed to BASIC.CONSUME.
var consumerArguments = Map.<String, Object>of("x-priority", 10);

String consumerTag = channel.basicConsume(
    "lab.consumer.priority.q",
    false,             // manual ACK
    consumerArguments,
    deliverCallback,
    cancelCallback
);
~~~

Rules:

- **Higher number = consumer is preferred for deliveries** while active.
- Omitting `x-priority` defaults to **0**.
- Both **negative and positive integers** are allowed, e.g., `-5`, `0`, `10`; it never means "prioritize message ID."
- If **multiple consumers share the highest level and are active**, the broker distributes roughly **round-robin** among them.
- Priority applies **only among consumers registered on the same queue**. A consumer reading queue A does not compete on `x-priority` with a consumer on queue B.

In Java Client, `basicConsume(..., args, ...)` is where this is declared; there is no `x-priority` in the publisher's `BasicProperties`.

## 10. "Active" and "Blocked" Determine Which Consumer Receives Deliveries

A consumer with `x-priority=10` is preferred **only while it is active**, meaning the broker can send it another delivery without waiting. It becomes **blocked** when:

- It reached its **unacknowledged limit set by `basicQos(prefetch)`**.
- Network or connection state prevents it from **receiving** further.
- Other scheduler/queue-type constraints block dispatch.

When high-priority consumers are **blocked**, RabbitMQ can deliver to **active** low-priority consumers. It **does not wait** for high-priority consumers to free quota before dispatching.

~~~mermaid
sequenceDiagram
    participant Q as RabbitMQ Queue
    participant H as H (x-priority=10, prefetch=1)
    participant L as L (x-priority=0, prefetch=1)
    Q->>H: Deliver M1
    Note over H: Processing M1,<br/>unacked=1 (blocked)
    Q->>L: Deliver M2
    L->>Q: basic.ack M2
    H->>Q: basic.ack M1
    Q->>H: Deliver M3 (H active again)
~~~

### Example: Primary and Backup Teams

| Consumer | `x-priority` | Prefetch | Assumed Capacity | Role |
| --- | ---: | ---: | --- | --- |
| Main | 10 | 1 | 1 job/sec | Preferred while holding credit |
| Backup | 0 | 1 | 4 jobs/sec | Takes work when Main is blocked |

Main is not an exclusive "owner" of the queue. While Main holds an unacked message at quota, Backup works concurrently. If you need **exactly one active consumer at all times**, use **Single Active Consumer**, not consumer priority as an absolute exclusion lock.

## 11. Consumer Priority Does Not Keep Backups Completely Idle

Two very different models:

| Desired Behavior | Can `x-priority` Do This? | Notes |
| --- | --- | --- |
| Prefer primary workers; backups help when primary is busy | **Yes** | Main blocks on prefetch, Backup takes overflow |
| Only one worker receives everything until it dies | **Not with `x-priority` alone** | Consider Single Active Consumer |
| Worker A only handles `priority=4` messages, B only `priority=0` | **No** | `x-priority` never routes based on message priority |
| Route urgent traffic to a dedicated pool | **Use separate queues/routing** | Exchange routes via bindings to dedicated queues |
| Change consumer priority while queue has backlog | Re-register with new argument | Cancel/reconsume/restart safely |

**Common pitfall:** registering a consumer with `x-priority=100` expecting `priority=100` messages to go exclusively to it. RabbitMQ **never pairs those two numbers as a filter**.

## 12. Combining Both: Four Scenarios to Distinguish

Consider a classic priority queue with `x-max-priority=4`, consumer H (`x-priority=10`), and consumer L (`x-priority=0`).

| Ready Messages | H Has Credit? | L Has Credit? | Typical Outcome |
| --- | --- | --- | --- |
| High and Low | Yes | Yes | Queue prioritizes **High**; broker delivers to **H** |
| High and Low | **No** | Yes | Queue prioritizes **High**; broker can deliver to **L** |
| Low only | Yes | Yes | H receives **Low** even while L waits; no message-tier filtering |
| High and Low | No | No | Nothing more delivered until quota/capacity frees |

~~~mermaid
flowchart TD
    Q[("Queue: High=4, Low=0")] --> M{"Which message<br/>to dispatch?"}
    M -->|"High ready"| HI["Pick High message"]
    M -->|"No High"| LO["Pick Low message"]
    HI --> C{"Can H receive?"}
    LO --> C
    C -->|"Yes"| H["Consumer H, x-priority=10"]
    C -->|"No; L active"| L["Consumer L, x-priority=0"]
~~~

This is a **mental model**, not an atomic dispatch schedule predicting every real-world delivery order. Prefetch, consumer contention, requeues, queue type, and arrival timing can all alter observations.

## 13. Do Not Equate Priority with Ordering Guarantees

With message priority, a message created **later** with high priority can **dispatch ahead of** an earlier low-priority message while both are ready. With consumer priority, a preferred consumer receiving first does not mean it **finishes processing before** another consumer.

~~~text
Publish:  order-A (priority=0) -> order-B (priority=4)
Dispatch: order-B -> order-A          (priority queue, both ready)
Complete: order-A -> order-B          (if workers take different durations)
~~~

### When Per-Order or Per-Account Order Is Required

Suppose an order transitions `CREATED → PAID → SHIPPED`. Message priorities could push `SHIPPED` ahead of `CREATED` when priorities differ, corrupting business projections without version checks.

Better approaches:

1. **Per-entity sequence/version** checked by consumers before applying state.
2. **Partition routing** by `orderId` to queues/consumers with appropriate sequential processing.
3. **Single Active Consumer** or a single sequential queue consumer when strict order is needed, accepting throughput limits.
4. **Idempotency** across redeliveries and publisher retries; priority never eliminates duplicates.
5. **Compensation/reconciliation** for late or out-of-order events.

A priority queue is not a global FIFO queue, and **Single Active Consumer cannot repair business event order altered by message priorities or out-of-order publishers**.

## 14. Single Active Consumer and Consumer Priority Are Not Identical

**Single Active Consumer (SAC)** is enabled via queue argument `x-single-active-consumer=true`. Once enabled, a queue has **only one active consumer receiving messages at a time**; others wait for takeover if the active consumer becomes unavailable.

| Feature | Standard Consumer Priority | Single Active Consumer |
| --- | --- | --- |
| Can multiple consumers receive simultaneously? | **Yes**, when high is blocked, low receives | Normally **no**, one active consumer |
| Primary purpose | Preferential capacity distribution | Prevent parallel dispatch and support failover |
| Relation to `x-priority` | Main rule selecting active eligible consumers | Interaction depends on queue type/version |
| Where enabled? | `basic.consume` argument `x-priority` | Queue argument `x-single-active-consumer=true` |
| Guarantees in-order completion? | No | No if listener runs async/out-of-order or lacks sequencing |

### Important Details by Queue Type

- On **quorum queues since RabbitMQ 4.0**, with SAC enabled, a newly registered consumer with higher `x-priority` than the active consumer can be **switched to active** once earlier deliveries are ACKed per applicable conditions.
- On **classic SAC queues**, never assume a new higher-priority consumer immediately preempts the active consumer as quorum does. Verify actual consumer selection and failover behavior; initial registration and active lifecycle matter.
- On **quorum queues**, `exclusive consumer` is not a substitute for SAC when a single active consumer is desired.

This is where **SAC differs from standard competing consumer prioritization**. If the goal is simply "backup workers pitch in when the primary hits prefetch," do not enable SAC. If the goal is "only one worker consumes the queue," evaluate SAC and ensure sequential processing.

## 15. Starvation, Fairness, and Choosing Separate Queues

Both priority mechanisms can leave one group waiting:

1. **Message starvation**: low-priority messages wait long periods when high-priority messages arrive continuously.
2. **Consumer starvation**: low `x-priority` consumers receive almost nothing while high-priority consumers stay active with credit.

### Starvation Depends on Queue Type

- **Quorum queues RabbitMQ 4.3+** enforce strict message priority; continuous high-priority streams **can delay low-priority messages indefinitely**.
- **Classic priority queues** cycle across sub-queues to prevent certain forms of absolute starvation, yet **make no latency commitment for low priority**. In practice, low priority can still wait a long time.
- **Quorum 4.0–4.2** uses two buckets with proportional dispatch, fundamentally different from 4.3+ strict scheduling. Always re-measure per-tier latency on upgrade.
- **Consumer priority** picks consumers without guaranteeing "every consumer gets a fixed share." Backups can sit nearly idle while primary workers stay healthy.

### Solution When Tiers Have Independent SLOs

~~~mermaid
flowchart LR
    P["Publisher"] --> E{"Direct / Topic Exchange"}
    E -->|"order.urgent"| UH[("urgent.q")]
    E -->|"order.normal"| NO[("normal.q")]
    E -->|"report.background"| LO[("background.q")]
    UH --> C1["Reserved urgent workers"]
    NO --> C2["Normal workers"]
    LO --> C3["Limited background workers"]
~~~

**Splitting into multiple queues** is generally better than one priority queue when:

- Urgent work requires **dedicated minimum processing capacity**.
- Tiers need different retry/DLX/TTL settings.
- You want direct p95/p99 latency metrics and alerts per tier.
- You need to pause background work without impacting urgent traffic.
- Strict per-customer fairness/quotas are required.

The advantage of a single priority queue is **simpler topology** and shared consumer pools; the downside is difficulty guaranteeing **capacity shares** or deadlines per class. Base the choice on SLOs and benchmarks.

## 16. Java Client: Declaring Isolated Topology for Two Labs

We use RabbitMQ Java Client 5.x (`com.rabbitmq:amqp-client`), Java 11+, broker at `localhost:5672`, and a pre-created `priority-lab` vhost. The lab user has configure/publish/consume permissions. **Never use production queues.**

Two queues share one durable direct exchange, yet serve **distinct roles**:

| Resource | Type | Role |
| --- | --- | --- |
| `lab.priority.events` | Durable direct exchange | Routes test messages |
| `lab.priority.classic.q` | Classic queue, durable, `x-max-priority=4` | Tests **message priority** |
| `lab.consumer.priority.q` | Standard classic queue, durable | Tests **consumer priority**, no message-priority queue |
| Binding `message-demo` | Exchange → priority queue | Message priority path |
| Binding `consumer-demo` | Exchange → normal queue | Consumer priority path |

~~~java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import java.io.IOException;
import java.util.Map;

final class PriorityTopology {
    static final String EXCHANGE = "lab.priority.events";
    static final String MESSAGE_QUEUE = "lab.priority.classic.q";
    static final String CONSUMER_QUEUE = "lab.consumer.priority.q";

    private PriorityTopology() {}

    static void declare(Channel channel) throws IOException {
        channel.exchangeDeclare(
            EXCHANGE, BuiltinExchangeType.DIRECT, true);
        channel.queueDeclare(
            MESSAGE_QUEUE, true, false, false,
            Map.of("x-max-priority", 4));
        channel.queueDeclare(
            CONSUMER_QUEUE, true, false, false, null);
        channel.queueBind(
            MESSAGE_QUEUE, EXCHANGE, "message-demo");
        channel.queueBind(
            CONSUMER_QUEUE, EXCHANGE, "consumer-demo");
    }
}
~~~

**Save `PriorityTopology` in its own file** in a multi-class Java project. The RabbitMQ library does not create vhosts or users automatically; provision them in the lab broker beforehand.

### Do Not Recklessly Alter Existing Queue Properties

If `lab.priority.classic.q` already exists without `x-max-priority`, an incompatible declare call will be rejected and close the channel. Use a fresh test queue name or clean migration; **never purge/delete queues holding real data** to bypass declare errors.

## 17. Java Client: Publisher with Message Priority

The runnable program below uses **publisher confirms** to verify broker acceptance; `priority` is a message property, **not consumer config**. Two modes exist:

- `message`: sends varying priorities to the **priority queue**; run **before starting consumers**.
- `consumer`: sends normal messages to the **non-priority queue** to verify consumer priority.

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicInteger;

public final class PriorityPublisherDemo {
    public static void main(String[] args) throws Exception {
        String mode = args.length == 0 ? "message" : args[0];
        if (!mode.equals("message") && !mode.equals("consumer")) {
            throw new IllegalArgumentException(
                "Usage: PriorityPublisherDemo message|consumer");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setVirtualHost("priority-lab");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            PriorityTopology.declare(channel);
            AtomicInteger returns = new AtomicInteger();
            channel.addReturnListener(returned -> {
                returns.incrementAndGet();
                System.err.println(
                    "RETURN " + returned.getRoutingKey()
                    + " / " + returned.getReplyText());
            });
            channel.confirmSelect();
            String runId = UUID.randomUUID().toString();

            if (mode.equals("message")) {
                publish(channel, runId + "-L1", "message-demo", 0);
                publish(channel, runId + "-L2", "message-demo", 0);
                publish(channel, runId + "-H1", "message-demo", 4);
                publish(channel, runId + "-M1", "message-demo", 2);
            } else {
                for (int i = 1; i <= 12; i++) {
                    publish(channel, runId + "-N" + i, "consumer-demo", 0);
                }
            }

            channel.waitForConfirmsOrDie(10_000L);
            if (returns.get() != 0) {
                throw new IllegalStateException(
                    "Unroutable messages: " + returns.get());
            }
            System.out.println("Publish attempts confirmed");
        }
    }

    private static void publish(
            Channel channel, String eventId,
            String routingKey, int priority) throws Exception {
        AMQP.BasicProperties props =
            new AMQP.BasicProperties.Builder()
                .messageId(eventId)
                .priority(priority) // MESSAGE priority
                .deliveryMode(2)
                .contentType("text/plain")
                .build();
        channel.basicPublish(
            PriorityTopology.EXCHANGE,
            routingKey,
            true, // mandatory: receive return if unroutable
            props,
            eventId.getBytes(StandardCharsets.UTF_8));
        System.out.printf(
            "PUBLISH %s priority=%d key=%s%n",
            eventId, priority, routingKey);
    }
}
~~~

**Note:** `waitForConfirmsOrDie` does not mean a consumer finished processing, and a publish can still be broker-confirmed **even if unroutable to a queue** unless returns are handled. Here a return listener is attached and bindings are declared upfront.

## 18. Java Client: Consumer Passing `x-priority` in `basic.consume`

The next program takes four arguments: queue name, consumer priority, prefetch, and simulated delay. Run one consuming channel per JVM/process to avoid mixing delivery tags, calling `basicAck(tag,false)` **after processing**.

~~~java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;
import java.nio.charset.StandardCharsets;
import java.util.Map;

public final class PriorityConsumerDemo {
    public static void main(String[] args) throws Exception {
        if (args.length != 4) {
            throw new IllegalArgumentException(
                "Usage: PriorityConsumerDemo <queue> <xPriority>"
                + " <prefetch> <delayMs>");
        }
        String queue = args[0];
        int consumerPriority = Integer.parseInt(args[1]);
        int prefetch = Integer.parseInt(args[2]);
        long delayMs = Long.parseLong(args[3]);
        if (prefetch < 1 || delayMs < 0) {
            throw new IllegalArgumentException(
                "prefetch must be >= 1; delayMs >= 0");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setVirtualHost("priority-lab");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            channel.basicQos(prefetch);
            DeliverCallback onDelivery = (consumerTag, delivery) -> {
                long tag = delivery.getEnvelope().getDeliveryTag();
                String body = new String(
                    delivery.getBody(), StandardCharsets.UTF_8);
                Integer messagePriority =
                    delivery.getProperties().getPriority();

                System.out.printf(
                    "RECEIVED consumerPriority=%d messagePriority=%s"
                    + " tag=%d id=%s redelivered=%s%n",
                    consumerPriority, messagePriority, tag, body,
                    delivery.getEnvelope().isRedeliver());

                try {
                    // Simulate synchronous work: not a DB transaction.
                    Thread.sleep(delayMs);
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                    // Never ACK unfinished work; channel closes on
                    // process exit and message can redeliver.
                    return;
                }

                channel.basicAck(tag, false);
                System.out.printf(
                    "ACK consumerPriority=%d id=%s%n",
                    consumerPriority, body);
            };

            // This Map argument belongs to CONSUMER, not the message.
            String consumerTag = channel.basicConsume(
                queue, false, Map.of("x-priority", consumerPriority),
                onDelivery,
                cancelled -> System.err.println(
                    "Consumer cancelled: " + cancelled));

            System.out.printf(
                "Registered %s x-priority=%d prefetch=%d; Enter to stop%n",
                consumerTag, consumerPriority, prefetch);
            System.in.read();
            channel.basicCancel(consumerTag);
            // Lab: quick stop may leave unacked items; they resolve
            // when channel/connection closes.
        }
    }
}
~~~

### Why Does This Code Clearly Separate the Two Priorities?

- `messagePriority` is set by the **publisher** (and can be null if unset).
- `consumerPriority` is a **consumer registration** argument, unchanged across deliveries.
- `basicQos(prefetch)` caps outstanding messages per consumer, letting lower-priority consumers receive when higher-priority ones are **blocked**.
- `basicAck(tag,false)` ACKs only the processed delivery on **the exact channel that received it**.
- Never use `basicAck(tag,true)` merely because a higher tag finished in a worker pool; that would falsely ACK unfinished lower tags.

This program is a **lab, not a production consumer**: it lacks transactions/idempotency, classified retries, DLX, health checks, shutdown drain, and payload validation. On callback interrupt, unacked deliveries stay open until channel close; production requires clean cancel/close and error handling.

## 19. Lab A: Proving Message Priority Without Consumer Priority

**Condition:** queue `lab.priority.classic.q` is **empty with no consumers** before publishing. For a clean run, create a new lab vhost/queue; never purge queues holding others' data.

### Steps

1. Run `PriorityPublisherDemo message`. The producer provisions topology and sends L1/L2 (priority 0), H1 (priority 4), M1 (priority 2) sequentially.
2. **After the publisher receives all confirms**, start one `PriorityConsumerDemo` reading `lab.priority.classic.q` with `x-priority=0, prefetch=1`.
3. Record `RECEIVED` order. Ensure no competing consumer or requeue occurs.
4. Repeat on a classic queue **without** `x-max-priority` to compare near-FIFO order.

~~~text
# Terminal 1: publisher runs to completion and exits.
java PriorityPublisherDemo message

# Terminal 2: consumer starts AFTER publishing finishes.
java PriorityConsumerDemo lab.priority.classic.q 0 1 100
~~~

### Expected Result

| Publish Order | Priority | Expected Dispatch Order When All 4 Ready |
| --- | ---: | --- |
| L1 | 0 | After H1, M1 |
| L2 | 0 | After H1, M1 |
| H1 | **4** | Before lower-priority items |
| M1 | 2 | After H1, before L1/L2 |

An expected order is **H1 → M1 → L1 → L2**. Do not assert this order always holds if consumers run **before publishing completes**, on a different queue type, with multiple consumers, requeues, or concurrent traffic.

**Distinction:** changing the sole consumer's `x-priority` from 0 to 10 with no competing consumer **does not explain** this message ordering. This order comes from classic queue **message priority**.

## 20. Lab B: Proving Consumer Priority Without a Priority Queue

Queue `lab.consumer.priority.q` is a **normal classic queue** without `x-max-priority`. Two processes read it together:

~~~text
# Terminal 1: high-priority yet slow consumer
java PriorityConsumerDemo lab.consumer.priority.q 10 1 1500

# Terminal 2: low-priority yet fast consumer
java PriorityConsumerDemo lab.consumer.priority.q 0 1 100

# Terminal 3: after both have registered
java PriorityPublisherDemo consumer
~~~

### Expected Observations

1. While H (`x-priority=10`) has credit, the broker prefers delivering to H.
2. While H holds one unacked delivery and its **`prefetch=1` quota is full**, L (`x-priority=0`) can receive the next message.
3. Once H ACKs and regains credit, H becomes preferred again.
4. **Messages with the same `priority=0`** go to either H or L; RabbitMQ never "inspects `priority=0` and routes to consumer `priority=0`."

Exact order and H/L split ratios **depend on timing, processing delay, prefetch, network, and registration timing**. Measure **actual message counts per consumer** instead of asserting a fixed ratio per 12 messages.

### Variant Demonstrating Starvation

Try `prefetch=10` on H while keeping L at `prefetch=1`, and send fewer or equal messages to H's quota. H may receive most or all messages before L gets a single one. This does **not** mean L is broken; it is the expected effect of consumer priority while H remains active.

### When H Dies

Close **only the lab's H process** while H holds an unacked delivery. Once the broker detects connection closure, unacked deliveries can requeue and L takes over. Observe `redelivered` and **idempotency** if simulated work is replaced with a real DB.

## 21. Lab C: Combining Both Mechanisms Without Conflating Them

This experiment uses `lab.priority.classic.q` (`x-max-priority=4`) with **two consumers subscribed to the same queue**:

~~~text
# Ensure queue has no stale messages; start both consumers.
java PriorityConsumerDemo lab.priority.classic.q 10 1 1500
java PriorityConsumerDemo lab.priority.classic.q 0 1 100

# After both subscribe, send test messages.
java PriorityPublisherDemo message
~~~

**Note:** because both consumers are active before publishing, some L1/L2 messages may deliver immediately before H1 arrives; already-dispatched messages **are not reordered**. To isolate message priority clearly, **finish publishing before starting consumers** as in Lab A.

### Observation Reference Table

| Observation | Explaining Mechanism |
| --- | --- |
| H1 dispatches before L1/L2 while all are ready | **Message priority** |
| Consumer H receives deliveries while H has credit | **Consumer priority** |
| Consumer L receives high message | H was likely blocked, or timing differed; **no message-priority filtering** |
| Consumer H receives low message | H is preferred consumer; low message is still eligible |
| L1 already unacked before H1 arrives | Already-issued deliveries are not preempted |
| `ACK` order differs from `RECEIVED` order | Parallel execution / varying task durations |

Log **publish timestamp, receive timestamp, processing start, and commit timestamp** rather than just a list of message names. Under contention and retries, "order" means several distinct things.

## 22. Spring AMQP: Setting Message Priority in `RabbitTemplate`

In Spring Boot with `spring-boot-starter-amqp`, declare classic priority queues via Spring AMQP:

~~~java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class PriorityQueueConfig {
    @Bean
    Queue messagePriorityQueue() {
        return QueueBuilder.durable("lab.priority.classic.q")
            .withArgument("x-max-priority", 4)
            .build();
    }

    @Bean
    DirectExchange priorityEvents() {
        return new DirectExchange("lab.priority.events", true, false);
    }

    @Bean
    Binding priorityMessageBinding(
            Queue messagePriorityQueue, DirectExchange priorityEvents) {
        return BindingBuilder.bind(messagePriorityQueue)
            .to(priorityEvents)
            .with("message-demo");
    }
}
~~~

In Spring, set message priority via `MessageProperties`:

~~~java
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class SpringPriorityPublisher {
    private final RabbitTemplate template;

    public SpringPriorityPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public void send(String eventId, String payload, int priority) {
        if (priority < 0 || priority > 4) {
            throw new IllegalArgumentException("Lab supports 0..4");
        }
        template.convertAndSend(
            "lab.priority.events", "message-demo", payload,
            message -> {
                var props = message.getMessageProperties();
                props.setMessageId(eventId);
                props.setPriority(priority); // MESSAGE priority
                props.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                return message;
            });
        // Method returning is NOT a publisher confirm.
    }
}
~~~

The example assumes matching resource declarations; if sharing a vhost where an existing queue has different arguments, Spring/`RabbitAdmin` can fail on redeclare. Production requires **publisher confirms, returns, outbox, and idempotency**; the short `send` method above demonstrates priority property assignment only.

### Quorum Queues in Spring

Quorum queues **do not declare `x-max-priority`**. With RabbitMQ 4.3+, message priority can still be sent via `props.setPriority(...)`, yet the queue supports **0–31**, clamping higher values and defaulting missing properties to 4. Never confuse Spring allowing `priority=100` with a quorum queue supporting 101 levels.

## 23. Spring AMQP: Setting Consumer Priority via `@RabbitListener`

In Spring AMQP, the `priority` attribute of `@RabbitListener` sets **consumer priority for the listener endpoint**. This is **completely different** from `MessageProperties.priority`.

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: priority-lab
    username: ${RABBITMQ_USER}
    password: ${RABBITMQ_PASSWORD}
    listener:
      simple:
        acknowledge-mode: auto
        concurrency: 1
        max-concurrency: 1
        prefetch: 1

app:
  consumer:
    priority: 10
    name: main
~~~

~~~java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class PreferredTaskListener {
    private final TaskProcessor processor;

    public PreferredTaskListener(TaskProcessor processor) {
        this.processor = processor;
    }

    @RabbitListener(
        queues = "lab.consumer.priority.q",
        priority = "${app.consumer.priority:0}")
    public void receive(Message message) {
        String eventId =
            message.getMessageProperties().getMessageId();
        Integer messagePriority =
            message.getMessageProperties().getPriority();
        String payload = new String(
            message.getBody(), StandardCharsets.UTF_8);

        System.out.printf(
            "consumer got event=%s messagePriority=%s%n",
            eventId, messagePriority);
        processor.processIdempotently(eventId, payload);
        // Spring AUTO: container ACKs after listener succeeds.
    }
}
~~~

`TaskProcessor` is an illustrative business service you must implement separately. Run **two instances/processes** with `app.consumer.priority=10` and `0` to verify competing consumers. Each process needs only one listener subscribed to the queue; **avoid running two listener classes accidentally in the same process when measuring independently**.

**Spring details to watch:**

- `@RabbitListener.priority` **does not change default priority for all listener containers**; it applies to that endpoint per framework version.
- Spring can configure `x-priority` directly via `SimpleMessageListenerContainer.setConsumerArguments(Map.of("x-priority",10))`. When applying a uniform container policy, use that approach and verify actual consumer arguments.
- In Spring, `acknowledge-mode: auto` means **the container ACKs after the listener succeeds** per Spring semantics; it **differs** from AMQP `autoAck=true`.
- With async listeners, never assume returning early means business work committed unless using framework-supported async ACK APIs/modes.
- When comparing priorities, set `prefetch=1`; Spring's default prefetch can be much larger and heavily skew distribution.

### Never Use `priority` to Control JVM Thread Scheduling

`@RabbitListener(priority="10")` is not Java `Thread.setPriority` and does not make code run faster. It merely passes **consumer registration priority to RabbitMQ**.

## 24. Publisher Confirms and Consumer ACKs Remain Mandatory

Both types of priority are **delivery scheduling hints**, not durability mechanisms:

~~~mermaid
sequenceDiagram
    participant P as Publisher
    participant B as Broker
    participant C as Preferred Consumer
    participant DB as Database
    P->>B: Publish eventId=E1, priority=4
    B-->>P: Publisher confirm ACK
    B->>C: Deliver E1 (x-priority=10)
    C->>DB: Idempotent transaction E1
    DB-->>C: COMMIT OK
    C->>B: Consumer basicAck(deliveryTag,false)
~~~

| Mechanism | Solves | Does **NOT** Solve |
| --- | --- | --- |
| Message priority | Selection order among ready messages | Message loss on unconfirmed publishes |
| Consumer priority | Which consumer gets delivery preference | Consumer crash after DB commit |
| Publisher confirms | Broker confirms publish attempt | Consumer business commit |
| `mandatory`/returns | Detects publishes routed to no destination queue | Whether task ran accurately |
| Manual ACK | Tells broker delivery finished per client contract | Exactly-once side effects |
| Durable/quorum queue | Persistence and node fault tolerance per config | Deduplicating publisher retries |
| EventId/idempotency | Prevents duplicate business effects within key/tx scope | Automatic delivery ordering |

If a publisher times out after the broker already accepted the message, retries can create **two messages sharing `eventId`** with arbitrary priority; RabbitMQ **never deduplicates by `messageId`**. If a consumer crashes after commit before ACK, the broker **redelivers**. Thus consumers need **idempotency and ACK after commit** regardless of priority.

## 25. Retry, Dead-Letter, TTL, and Priorities

Priority affects **when the broker delivers** a message; retries and DLXs alter **message location/lifecycle**.

| Mechanism | Interaction with Priority |
| --- | --- |
| `basicNack(tag,false,true)` | Requeue; order may change, especially quorum 4.3+ returns queue |
| `basicNack(tag,false,false)` | Dead-letters if queue has DLX; does not auto-create DLQ |
| TTL / per-message expiration | Waiting messages can expire; expiry scanning depends on queue type/version |
| Retry via another exchange/queue | **New publish**; priority must be chosen on that send |
| Quorum delivery limit | Can dead-letter/evict poison messages past threshold per version/policy |
| Publisher retry after confirm UNKNOWN | Can create duplicates; **priority does not deduplicate** |

### Preserving SLOs Across Retries

Never blindly keep `priority=4` forever if an event **passed its deadline** and late processing is pointless. Conversely, never downgrade an important payment command without a business contract. Establish clear rules:

1. Keep `eventId` stable across retries so consumers remain idempotent.
2. Carry trustworthy `attemptCount`, `firstSeenAt`, and `deadlineAt` metadata.
3. Retry with **backoff/jitter**, avoiding infinite hot `nack(requeue=true)`.
4. When attempts exhaust or deadline passes, make a **business decision**: process late, reject/audit, DLQ, or compensate.
5. Monitor latency by **priority class** and by **consumer**, not solely aggregate throughput.

### Classic Priority Queues, TTL, and Max-Length

Classic queues have caveats around when message TTL is evaluated across priority sub-queues; expired low-priority messages can show in stats for a while before reaching head and being swept. Additionally, **`max-length` with `drop-head` does not automatically "drop low-priority messages first."** To ensure urgent commands are not evicted, pick appropriate topology/policies and test directly against your running broker version.

## 26. Tuning Prefetch, Quotas, and Avoiding Starving Low Consumers

### Common Issues

- **Prefetch too high on H:** H holds many unacked deliveries; L gets little work while messages queue inside H.
- **Prefetch too low on H:** fast H waits on ACK/network round trips, letting L receive more messages than intended.
- **Downstream DB/API saturated:** adding consumers or priority does not make databases faster.
- **Continuous high-priority messages:** low-priority latency and age climb, especially with quorum 4.3+ strict priorities.
- **Many classic priority levels:** memory/CPU overhead rises even when business only needs a few tiers.

### Pragmatic Design Approaches

| Workload | Design to Test | Primary Metric |
| --- | --- | --- |
| One queue, a few urgent/normal levels | Classic priority queue 2–4 levels | p95 wait per priority, ACK rate |
| Fault-tolerant quorum needing strict priorities | RabbitMQ 4.3+, explicit 0–31 contract | Quorum health, per-priority backlog |
| Main/backup same capability, backup helps when main busy | Consumer `x-priority` main > backup, bounded prefetch | H/L deliveries, indirect blocked signals |
| Always exactly one active consumer | SAC, sequential processing; verify queue type | Takeover behavior, unacked, reordering |
| Urgent SLO mandatory, background may wait | **Separate queues + reserved capacity** | Urgent p99 and per-queue backlog |
| Entity sequence order required | Version/ordering check, partitioning | Out-of-order violations, duplicate suppression |

**Consumer priority is not a proportional load-balancing algorithm**; to achieve "70% of jobs to team A, 30% to team B," use routing/quotas/schedulers or workload/queue splitting—never merely `x-priority=70/30`.

### Preventing Priority Abuse

In multi-tenant systems, never blindly forward an external caller's `priority=255` straight to RabbitMQ. **Publisher applications must authorize callers, map SLAs/job types to an allowed tier, enforce rate limits, and audit.** RabbitMQ does not infer sender business permissions from `BasicProperties.priority`. Likewise, a worker setting `x-priority=100` does not replace ACLs, consumer auth, TLS, or organizational policies; runtime accounts should carry minimal **read/write/configure** permissions scoped to their vhost and role.

## 27. Monitoring and Troubleshooting

A dashboard showing only total `messages_ready` is inadequate. With priorities enabled, understand **who is waiting and who is receiving**:

| Symptom | Cause to Check | Resolution |
| --- | --- | --- |
| High-priority message not processed immediately | Earlier messages already delivered, prefetch full, slow consumer | Reduce hoarding, measure internal wait, consider separate queues |
| L receives zero messages | H remains active and preferred | Likely expected behavior; verify L's intended role |
| L receives messages while H is alive | H blocked by QoS/network | Inspect unacked, prefetch, ACK latency |
| `priority=4` set yet classic reads near-FIFO | Forgot `x-max-priority` on queue creation | Inspect queue arguments; migrate safely |
| Setting `x-max-priority` on quorum has no effect | Classic-only argument | Check RabbitMQ version and quorum semantics |
| After quorum upgrade, low-priority wait climbs | 4.3+ strict priority differs from 4.0–4.2 | Measure per-priority age; split queues if needed |
| High ACK rate yet DB repeats transactions | Publisher duplicates/consumer redeliveries | Deduplicate by `eventId` |
| Channel closed with `PRECONDITION_FAILED` | Mismatched queue arguments, double ACK, or bad topology | Read broker error; never delete production queues |
| DLQ growing rapidly | Poison messages, TTL, NACK without requeue | Classify retries and inspect DLX |
| Queue Ready drops while Unacked climbs | Consumer prefetch/processing stalled | Lower prefetch; inspect worker/DB |

### Sample Application Log

~~~json
{
  "eventId": "evt-urgent-1001",
  "queue": "lab.priority.classic.q",
  "messagePriority": 4,
  "consumerPriority": 10,
  "consumerTag": "amq.ctag-example",
  "deliveryTag": 8,
  "redelivered": false,
  "processingMs": 120,
  "outcome": "COMMITTED",
  "ackAction": "ACK_REQUESTED"
}
~~~

This is an **illustrative application-generated log**; RabbitMQ does not inject `consumerPriority` into message bodies. `ACK_REQUESTED` also does not prove the broker received the ACK if the connection dropped mid-flight. **Never use `eventId`/`messageId`/`deliveryTag` as Prometheus metric labels** due to high cardinality; aggregate by queue, priority class, consumer group, outcome, and environment.

### Lab CLI Checks

~~~bash
rabbitmqctl list_queues -p priority-lab name messages_ready messages_unacknowledged consumers arguments
rabbitmqctl list_consumers -p priority-lab
~~~

Quorum queues in 4.3+ may expose per-priority counts in Management UI depending on release/features; verify against your real broker. **Never infer consumer priority "active/blocked" solely from the CLI `active` column**: that flag carries SAC/quorum semantics and does not fully represent instantaneous priority scheduling state.

## 28. Safe Priority Rollout and Testing Runbook

### Before Deploying

1. Clarify whether **message or consumer priority** is being discussed; write down a case the other mechanism cannot solve.
2. Verify queue type and RabbitMQ version: classic `x-max-priority` vs. quorum 4.3+.
3. Fix **2–4 business priority tiers** on classic queues; never allow arbitrary caller values.
4. Define p95/p99 SLOs for both high and low; establish policies preventing background starvation past limits.
5. Size prefetch/concurrency to DB capacity; measure Ready/Unacked and end-to-end latency.
6. Enable publisher confirms, mandatory/returns where needed; ACK after commit and enforce idempotency.
7. Plan migrations if existing queues lack `x-max-priority`. Never force argument changes by deleting queues.

### In Lab / Staging

1. **Lab A**: publish all messages before starting consumers to isolate message priority.
2. **Lab B**: use a normal queue with two consumers of differing `x-priority` and `prefetch=1` to observe H blocked → L receiving.
3. **Lab C**: combine both mechanisms while logging both message priority and consumer priority.
4. Simulate slow consumers, requeues, channel closures, and continuous high traffic; test starvation and duplicates.
5. If choosing quorum, test on the exact target broker version and re-test before upgrades.

### During Unexpected Production Latency

1. Inspect Ready/Unacked counts and ACK rates per consumer.
2. Separate **delivery order** from **business completion order** in logs.
3. Check which priority class has backlog, which consumers have credit, and whether DB/APIs are saturated.
4. Throttle high-priority producers if they consume 100% of capacity while low-priority quotas need protection.
5. If one queue cannot satisfy conflicting SLOs, split queues and isolate capacity via exchanges/bindings.

## 29. Pre-Production Review Checklist

- [ ] Clearly distinguished **message priority** (`BasicProperties.priority`) from **consumer priority** (`basic.consume x-priority`).
- [ ] Classic priority queue declares `x-max-priority` at **queue creation**, not via policy.
- [ ] Classic priority tier count is small and CPU/RAM benchmarked.
- [ ] If using quorum, verified broker version: **4.0–4.2 two buckets**, **4.3+ strict 0–31**.
- [ ] Aware that classic and quorum 4.3+ have different default priority values for unset messages.
- [ ] Not assuming publisher-set priority changes routing keys or exchange/binding matching.
- [ ] Not assuming consumer priority filters messages by message priority.
- [ ] Tested scenarios where low messages were delivered before high messages arrived.
- [ ] Tested same queue with H active, H blocked, and H disconnected.
- [ ] Prefetch tuned properly, avoiding hoarding many unacked low messages at slow consumers.
- [ ] Where one active consumer is required, evaluated Single Active Consumer instead of consumer priority.
- [ ] Where per-entity order is needed, enforced versions/sequences/idempotency rather than relying on priority.
- [ ] Tested retry/requeue/DLX/TTL on the exact target queue type/version.
- [ ] Implemented publisher confirms/returns, manual consumer ACK or proper Spring AUTO, and crash-safe idempotency.
- [ ] Alerts configured for low-priority age/starvation and per-class p95/p99.
- [ ] Separate queues/capacity chosen if urgent and background SLOs conflict.
- [ ] Per-vhost ACLs, TLS, secret protection, and no sensitive payloads in logs.
- [ ] Never run priority experiments on production queues holding real orders/payments.

## 30. Self-Assessment Questions

1. In RabbitMQ, where is `message priority` set? Where is `consumer priority` set?
2. When a classic queue **omits** `x-max-priority`, does sending `priority=4` prioritize dispatch?
3. With `x-max-priority=4`, at what level is a message with priority 10 processed?
4. Why does RabbitMQ discourage classic priority queues with hundreds of levels?
5. What differs between RabbitMQ 4.2 and 4.3 quorum queues regarding message priority?
6. In quorum 4.3+, do **unset-priority** messages share the same default as classic queues?
7. When L1 is already delivered to a consumer and high-priority H1 arrives later, can H1 recall L1?
8. When H (`x-priority=10`) and L (`x-priority=0`) read the same queue, when does L still receive deliveries?
9. Why does `prefetch=1` make consumer priority easier to observe in labs than `prefetch=50`?
10. Consumer H receives a `priority=0` message. Does that contradict `x-priority=10`?
11. Can two consumers H/L use `x-priority` to filter "H handles urgent only"?
12. What does Single Active Consumer solve differently from standard consumer priority?
13. On a SAC-enabled quorum queue, what can happen when a higher-priority consumer registers later?
14. Why can continuous high-priority traffic cause starvation, especially on quorum 4.3+ strict priority?
15. When should you **split urgent/background into two queues** rather than using one priority queue?
16. Does a publisher confirm ACK prove the high-priority consumer committed to the database?
17. After requeue or consumer crash, should you assume a message keeps its exact prior priority position?
18. Design two independent labs proving `BasicProperties.priority` and `x-priority` are distinct mechanisms.

## 31. References

- [RabbitMQ — Priority Support in Queues](https://www.rabbitmq.com/docs/priority): message priority, classic `x-max-priority`, quorum 4.3+, and exceptions.
- [RabbitMQ — Consumer Priorities](https://www.rabbitmq.com/docs/consumer-priority): `x-priority`, active/blocked states, and consumer scheduling.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): competing consumers, Single Active Consumer, and failover behavior.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): message/consumer priorities, quorum deliveries, and limits.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): delivery order, requeues, and queue lifecycle fundamentals.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): per-consumer unacked quota and `basicQos`.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): confirms, ACK/NACK, and delivery tags.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): reject, TTL, overflow, DLX/DLQ.
- [RabbitMQ Java Client — Channel API](https://rabbitmq.github.io/rabbitmq-java-client/api/current/com/rabbitmq/client/Channel.html): `basicConsume` arguments, `basicQos`, `basicAck`.
- [Spring AMQP — Asynchronous Consumer](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): consumer priorities and listener containers.
- [Spring AMQP — Reference](https://docs.spring.io/spring-amqp/reference/): `RabbitTemplate`, `MessageProperties.priority`, and `@RabbitListener`.

### Key Takeaways

**Message priority determines which ready message in a queue is preferred for dispatch; consumer priority determines which active consumer is preferred to receive deliveries.** Classic queues apply message priority only when `x-max-priority` is declared, and should use few tiers. For quorum queues, verify the broker version: RabbitMQ **4.0–4.2 has two buckets**, while **4.3+ provides strict priority 0–31** without `x-max-priority`. Consumer priority passes `x-priority` in `basic.consume`; lower-priority consumers **still receive work** when higher-priority ones are blocked by prefetch/network. Neither mechanism **filters messages per consumer**, recalls issued deliveries, or guarantees business completion order. Combine sensible prefetch, ACK after commit, publisher confirms, idempotency, retry/DLQ, and starvation monitoring; when work classes have independent SLOs, **separate queues with dedicated capacity** are far easier to govern than one shared priority queue.

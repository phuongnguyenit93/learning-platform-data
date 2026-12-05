# Consumer priority and how it differs from message priority

In RabbitMQ, the word **priority** is used for two very different mechanisms:

- **Consumer priority**: RabbitMQ prioritizes **which consumer** receives the next message from the same queue.
- **Message priority**: RabbitMQ prioritizes **which message** waiting in the queue is dispatched first.

Confusing these two mechanisms easily leads to a design that looks like "VIPs get processed first," when in reality it only causes one worker group to take more load while VIP messages still wait in line. In the **Queue Types** chapter of the **SPRING_AMQP** module, we analyze how RabbitMQ selects consumers, how queues order messages by priority, the effects of `prefetch`, ACKs, and feature differences across classic/quorum queues. The examples use Spring AMQP with `RabbitTemplate` and `@RabbitListener`.

After this lesson, you will be able to recognize both priority types, configure each mechanism, anticipate their limits, and select the right approach for a reliable asynchronous workflow.

## 1. Problem statement: two worker groups, two job types

An ordering platform handles routine confirmation-email jobs and urgent notification jobs. At the same time, the system has two worker groups:

- **Primary workers**: preferred servers during business hours with fast access to the email system.
- **Fallback workers**: standby machines or high-cost instances that should receive work only when primary workers are busy or unavailable.

These are **two independent requirements**:

1. "Primary receives more work than fallback whenever primary can accept messages" is a **consumer priority** problem.
2. "Urgent notifications are dispatched ahead of regular emails still waiting in the queue" is a **message priority** problem.

You may need both, only one, or neither mechanism.

```mermaid
flowchart TB
    P[Producer: RabbitTemplate]
    X{{Exchange and routing key}}
    Q[(Queue: jobs.work)]
    H[Primary consumer<br/>x-priority = 10]
    L[Fallback consumer<br/>x-priority = -5]
    P -->|Normal/urgent messages| X
    X --> Q
    Q -->|Prioritized while able to receive| H
    Q -.->|When high-priority consumer is blocked| L
```

The diagram above illustrates only **consumer priority**. If you also want urgent jobs prioritized inside the queue itself, you need **message priority** supported by the queue type.

## 2. Quick comparison table

| Aspect | Consumer priority | Message priority |
| --- | --- | --- |
| Question solved | **Which consumer** gets the next message from the broker? | **Which message** gets dispatched first from those waiting? |
| Where attached? | **Subscription/consumer** registering `basic.consume` | **Message properties** when producer calls `basic.publish` |
| AMQP 0.9.1 protocol field | Consumer argument `x-priority` | Basic property `priority` |
| Who typically configures it? | Consumer team, listener container | Producer sets importance; operations decides how the queue supports it |
| Default value | Consumer without `x-priority`: **0** | Message without `priority`: depends on queue type/version |
| Higher value | Consumer is prioritized while still active | Message is prioritized for dispatch per queue type's mechanism |
| Spring AMQP | `@RabbitListener(priority = "10")` or consumer arguments | `MessageProperties.setPriority(5)` when sending with `RabbitTemplate` |
| Extra queue declaration? | **No**, on queues supporting consumer priority | **Classic:** requires `x-max-priority`. **Quorum:** support depends on RabbitMQ version |
| Affects exchange/binding? | No | No |
| Guarantees jobs finish in priority order? | No | No, especially when messages are already in-flight or processed concurrently |

Key phrase to remember: **consumer priority picks the recipient; message priority picks the job sent to the recipient**.

## 3. RabbitMQ's consumer priority mechanism

### 3.1. How does RabbitMQ select a consumer?

In AMQP 0.9.1, when registering a consumer with `basic.consume`, the client can pass an argument:

```text
x-priority = 10
```

RabbitMQ rules:

- The **larger** the integer, the higher the consumer's priority; positive, zero, and negative integers are allowed.
- Without `x-priority`, a consumer defaults to priority **0**.
- When multiple consumers are **active** on the same queue, the broker prioritizes delivering messages to the highest-priority group.
- If multiple consumers share the **same highest priority** and are active, the broker distributes round-robin among them.
- When high-priority consumers are **blocked**, the broker can deliver messages to lower-priority active consumers; RabbitMQ does not wait indefinitely for a higher-priority consumer to become free.

Here, "active" means **the consumer is immediately able to accept deliveries** within its delivery limits, not merely that the process is alive. A consumer can switch rapidly between active and blocked.

### 3.2. Why does a consumer become blocked?

Two typical reasons:

1. **Prefetch full**: the consumer already holds unacknowledged messages equal to the limit set by `basic.qos`. For instance, with `prefetch = 1`, a worker busy with one message cannot receive another delivery beyond that limit.
2. **Network/connection backpressure**: the broker cannot push another delivery to the consumer at that moment.

Setting priority = 100 does not give a worker extra CPU, does not make it run faster, and does not preempt any message already in flight.

Consider a queue holding waiting messages A–E, with primary priority 10, fallback priority -5, and each consumer having `prefetch = 1`:

| Illustrative step | Primary (10) | Fallback (-5) | What can the broker do? |
| --- | --- | --- | --- |
| t0 | Active, no message held | Active | Prioritizes delivering A to primary |
| t1 | Processing A, unacked → blocked | Active | Delivers B to fallback |
| t2 | Still blocked | Just ACKed B and active | Can deliver C to fallback |
| t3 | ACKed A, active again | Active | Prioritizes delivering next message to primary |
| t4 | Primary loses connection | Active | Fallback can continue consuming waiting messages |

Labels t0–t4 describe only **one possible sequence**. Actual delivery order depends on ACK timing, networking, and scheduling. When primary is fast enough to remain continuously active, fallback may **receive zero messages** despite being normally connected.

### 3.3. Do not treat consumer priority as "exclusive single-consumer handover"

Regular consumer priority **does not enforce a single active leader with pure idle standbys**. Whenever primary fills its prefetch, fallback is permitted to process work concurrently.

If your business requires **only one active consumer at a time**, look at RabbitMQ's **Single Active Consumer (SAC)** feature. SAC and consumer priority interact differently depending on queue type:

- **Classic queue with SAC:** the initial active consumer is picked by SAC mechanics, not by consumer priority.
- **Quorum queue with SAC since RabbitMQ 4.0:** if a higher-priority consumer registers, the broker can switch the active consumer to it once in-flight deliveries are ACKed per protocol flow.
- Do not enable SAC just to "make consumer priority work"; the two features solve different operational requirements.

**Bottom line:** consumer priority works well when you want a preferred worker tier and a spill-over tier under load; SAC works well when you need a single active consumer.

## 4. Configuring consumer priority in Spring AMQP

Spring AMQP supports RabbitMQ consumer priority via `@RabbitListener(priority = "...")`. This attribute becomes the **consumer endpoint** priority, not a message field, and does not automatically apply across unrelated listener containers.

### 4.1. Queue and two listeners with different priorities

In a lab setup, use a durable queue that already exists or is declared by `RabbitAdmin`:

```java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class WorkQueueConfig {

    static final String WORK_QUEUE = "jobs.work";

    @Bean
    Queue workQueue() {
        return QueueBuilder.durable(WORK_QUEUE).build();
    }
}
```

High-priority worker:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class PrimaryJobWorker {

    @RabbitListener(
            id = "primaryJobs",
            queues = WorkQueueConfig.WORK_QUEUE,
            priority = "10")
    public void process(String jobId) throws InterruptedException {
        // Only simulates a slow job in the lab.
        Thread.sleep(1500);
        System.out.println("PRIMARY processed " + jobId);
    }
}
```

Low-priority fallback worker:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class FallbackJobWorker {

    @RabbitListener(
            id = "fallbackJobs",
            queues = WorkQueueConfig.WORK_QUEUE,
            priority = "-5")
    public void process(String jobId) {
        System.out.println("FALLBACK processed " + jobId);
    }
}
```

The two listeners register **two competing consumers on the same queue**. While primary can accept work, the broker prefers it; fallback receives work when primary is busy or disconnected.

In a Spring Boot app using `SimpleRabbitListenerContainerFactory`, configure a low prefetch to observe blocking more easily:

```yaml
spring:
  rabbitmq:
    listener:
      type: simple
      simple:
        prefetch: 1
        acknowledge-mode: auto
```

With `acknowledge-mode: auto`, the Spring listener container typically ACKs after the handler finishes normally. If the method throws an exception, reject/requeue behavior depends on retry/error-handler and container settings. Never use `Thread.sleep` for throttling in real apps; it is only used here to simulate busy work in the lab.

**Significance of prefetch = 1:** each consumer is delivered at most one unacknowledged message under this example's prefetch cap. If prefetch is very large, primary can pull a large batch upfront, leaving fallback little opportunity to receive work even when primary processes slowly. Thus prefetch is a key factor when evaluating consumer priority.

### 4.2. Configuring via listener container instead of annotation

When constructing a container manually, Spring AMQP lets you set consumer arguments:

```java
SimpleMessageListenerContainer container =
        new SimpleMessageListenerContainer(connectionFactory);

container.setQueueNames("jobs.work");
container.setPrefetchCount(1);
container.setConcurrentConsumers(1);
container.setConsumerArguments(
        java.util.Map.of("x-priority", 10));

// You must also configure an appropriate MessageListener and manage
// the container lifecycle; this snippet only illustrates consumer arguments.
```

Distinguish clearly:

- `x-priority` is a **`basic.consume` argument**, sent whenever a consumer subscribes.
- `x-max-priority` is a **classic queue declaration argument**; it does not decide which consumer is prioritized.
- `priority` on `@RabbitListener` is an endpoint attribute; when multiple endpoints need different levels, set priority per listener or configure separate containers.
- Increasing `concurrency` spawns multiple consumers on the same queue; each consumer from that endpoint carries the same priority level. Size concurrency carefully per group since that defines how many consumers can pull work simultaneously.

### 4.3. Using exchange, routing key, and `RabbitTemplate`

Producers do not need to know which worker is prioritized. In this example, you can publish via the **default exchange**:

```java
@Service
class JobPublisher {

    private final RabbitTemplate rabbitTemplate;

    JobPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    void submit(String jobId) {
        rabbitTemplate.convertAndSend("", "jobs.work", jobId);
    }
}
```

RabbitMQ's default exchange routes by queue name; if your system has multiple event types, you can still use direct/topic exchanges and bindings as usual. Consumer priority only takes effect **after a message enters the queue**; it does not alter exchange routing.

Sample output might look like:

```text
PRIMARY processed job-001
FALLBACK processed job-002
FALLBACK processed job-003
PRIMARY processed job-004
...
```

This is an **illustrative** output, not a fixed ordering guaranteed by RabbitMQ.

## 5. Message priority: which job does the broker prioritize?

Unlike consumer priority, **message priority is attached to each message**. In AMQP 0.9.1, the producer sets the `priority` field on `BasicProperties`; Spring AMQP exposes `MessageProperties.setPriority(...)`.

For classic queues, you must **declare a priority queue** using `x-max-priority` so the broker honors that field during dispatch. If a classic queue is not declared as a priority queue, setting priority on messages does not automatically turn it into one.

### 5.1. Classic queue example with 5 priority levels

```java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class MessagePriorityQueueConfig {

    static final String QUEUE = "jobs.with-priority";

    @Bean
    Queue messagePriorityQueue() {
        return QueueBuilder.durable(QUEUE)
                .withArgument("x-queue-type", "classic")
                .maxPriority(5)
                .build();
    }
}
```

`maxPriority(5)` sets `x-max-priority = 5` on the classic queue. Keep the number of priority levels **small**, such as 3 or 5; higher counts consume more resources in classic queues.

Note that if `jobs.with-priority` already exists without `x-max-priority` or with another queue type, redeclaring with new arguments can trigger `PRECONDITION_FAILED`. Never rely on editing arguments and restarting the app as a production migration strategy; provision a new queue and shift routing/backlog cleanly.

### 5.2. Publishing with per-message priority

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
class PriorityJobPublisher {

    private final RabbitTemplate template;

    PriorityJobPublisher(RabbitTemplate template) {
        this.template = template;
    }

    void publish(String jobId, int priority) {
        if (priority < 0 || priority > 5) {
            throw new IllegalArgumentException("priority must be 0..5");
        }

        template.convertAndSend(
                "",
                MessagePriorityQueueConfig.QUEUE,
                jobId,
                message -> {
                    message.getMessageProperties().setPriority(priority);
                    return message;
                });
    }
}
```

Example:

```java
publisher.publish("daily-report", 1);
publisher.publish("weekly-summary", 2);
publisher.publish("fraud-alert", 5);
```

If all three messages are **waiting inside the priority queue** before a consumer pulls them, the broker can dispatch `fraud-alert` first, then `weekly-summary`, then `daily-report`. In practice, never assume a strict global completion order once consumers pre-hold deliveries, retries happen, or multiple workers run concurrently.

### 5.3. Why can a high-priority message still arrive later?

Suppose `prefetch = 10`:

1. The consumer pulls 10 normal messages while the queue is lightly loaded.
2. All 10 have been sent by the broker and are **unacked** (in-flight).
3. The producer then publishes a high-priority message.
4. The broker cannot "recall" the 10 already-dispatched deliveries just because a more important message arrived.
5. The high-priority message must wait until the consumer ACKs and frees prefetch capacity; only when the broker can dispatch a fresh message from the queue does priority apply.

Therefore, to **observe the effect of message priority**, design your test to:

- Pause the consumer, publish multiple messages with varied priorities to build a backlog.
- Start the consumer once messages are queued.
- Use manual ACK or post-processing container ACK and keep prefetch relatively low.
- Compare **broker dispatch order** against **actual task completion order**; those two orders can differ.

**Message priority does not guarantee business completion order.** For example, a high-priority message calling an external 5-second service can finish after a regular message processed in 100 ms.

## 6. Classic queue vs. quorum queue differences across RabbitMQ versions

Support for **consumer priority** is relatively stable across modern RabbitMQ versions, whereas **quorum queue message priority has evolved substantially**. Do not apply conclusions from RabbitMQ 3.x docs to RabbitMQ 4.3+.

| Queue type / version | Consumer priority | Message priority |
| --- | --- | --- |
| Classic queue | Supports `x-priority` on consumers | Requires `x-max-priority`, supports declared priority levels |
| Quorum queue before RabbitMQ 4.0 | Supports consumer priority | Does not support priority-queue style message priorities |
| Quorum queue RabbitMQ 4.0–4.2 | Supports consumer priority | Two internal classes **normal/high**, proportional dispatch (commonly described as 2 high : 1 normal) |
| Quorum queue from RabbitMQ 4.3 | Supports consumer priority | **32 strict priority levels**, from `0` to `31` |
| Stream | Different consumer and storage model | Classic priority queue / Spring `@RabbitListener` priority configs do not apply directly |

### 6.1. Classic queue

- On classic queues, `x-max-priority` determines how many priority levels the broker tracks.
- Messages without a `priority` property default to **0**.
- Keep priority levels low because RabbitMQ manages internal sub-queues and spends extra CPU/memory as levels increase.
- Modern classic queue priority scheduling accounts for fairness/rotation across levels to avoid starving lower levels indefinitely under RabbitMQ's mechanics; never assume absolute strict ordering regardless of load and prefetch.

### 6.2. Quorum queue from RabbitMQ 4.3

- Provides **32 levels `0..31`** and **does not require `x-max-priority`**.
- `x-max-priority` **only applies to classic queues**; quorum queues ignore that argument.
- A message without a `priority` field defaults to priority **4** in quorum queues (unlike classic queue's default of 0).
- Priorities outside `0..31` are **clamped** to the valid range.
- Under **strict priority**, low-priority levels can wait a very long time if high-priority messages arrive continuously; watch for starvation.
- Deliveries returned to the queue via reject/nack/return follow quorum-specific rules; do not assume every requeued message keeps its original priority ordering.

### 6.3. Quorum queue before 4.3

RabbitMQ 4.0 through 4.2 did not enforce 32 strict levels like 4.3. They grouped messages into normal/high buckets for weighted turn-sharing, mitigating starvation differently. Earlier RabbitMQ releases prior to 4.0 offered no message priority support on quorum queues.

**Version lesson:** before designing priority behavior, verify **which RabbitMQ version is running** and **whether the actual queue type is classic or quorum**. Spring AMQP declaring a queue and the broker applying priority rules are two separate layers.

## 7. Combining consumer priority and message priority

Both mechanisms can be enabled simultaneously, yet they do not multiply into a single "combined score."

Suppose queue `jobs.with-priority` contains:

| Message | Message priority | Business meaning |
| --- | ---: | --- |
| M1 | 1 | Periodic report |
| M2 | 5 | Fraud alert |
| M3 | 2 | Regular email |

And there are two consumers:

| Consumer | Consumer priority | Status |
| --- | ---: | --- |
| Primary | 10 | Active |
| Fallback | -5 | Active |

**Two independent broker decisions:**

1. The queue uses **message priority** to pick the next message among ready entries—e.g., M2 ahead of M3 and M1 under the active priority model.
2. **Consumer priority** picks which consumer gets the next delivery—e.g., primary if active; fallback when primary is blocked.

```mermaid
flowchart LR
    A[Message producer<br/>priority 1, 2, 5]
    Q[(Priority queue)]
    S{Select ready message<br/>by message priority}
    C{Select active consumer<br/>by consumer priority}
    H[Primary 10]
    L[Fallback -5]
    A --> Q --> S --> C
    C -->|Primary available| H
    C -->|Primary blocked| L
```

In practice, the broker optimizes dispatch rather than literally executing two rigid sequential steps; the diagram is a **mental model**. Keep these points distinct:

- Consumer priority **does not inspect whether a message is VIP or normal**.
- Message priority **does not pick a worker based on compute power or cost**.
- An important message can still be delivered to fallback if primary is busy.
- Two consumers running concurrently can complete jobs in a different order than the broker dispatched them.
- Multiple workers sharing the same high priority compete; raising concurrency may increase throughput while making processing order harder to predict.

If the requirement is **"only primary is permitted to process VIP jobs,"** combining these two priorities is **not enough**. Route VIP traffic to a dedicated queue or enforce authorization/routing separation.

## 8. When to use and when not to use

| Requirement | Appropriate choice | Reason |
| --- | --- | --- |
| Prefer cheaper worker pool, spill over to backup pool under load | **Consumer priority** | Steers most deliveries to primary while active |
| Urgent events in the same queue should dispatch ahead of waiting normal jobs | **Message priority** | Prioritizes backlogged messages; requires supporting queue type/version |
| Only one worker active, others waiting for failover | **Single Active Consumer** | Enforces single active consumer mode; not what regular consumer priority does |
| VIP must finish ahead of all regular jobs in every situation | Dedicated SLA design, queue split, resource isolation | Priority cannot preempt in-flight work or turn long jobs into short ones |
| VIP and regular traffic have distinct SLAs, retries, DLQs, and quotas | **Separate queues per service tier** | Cleaner resource isolation and monitoring than one multi-priority queue |
| Strict business ordering per aggregate, e.g., events for the same order | Key/version handling and concurrency control | Priority can break FIFO ordering |
| Hundreds of business priority levels | Avoid large priority counts; bucket into a few tiers | Increases complexity, resource cost, and unpredictability |
| Small app with no backlog or unmeasured SLAs | Skip priority for now | Priority yields minimal benefit when queues empty immediately |

### 8.1. Alternative approaches

**Splitting high/low queues** is often easier to operate when the real goal is guaranteeing capacity for critical traffic:

```mermaid
flowchart LR
    P[Producer]
    X{{Exchange}}
    H[(jobs.high)]
    L[(jobs.normal)]
    W1[VIP worker pool]
    W2[Standard worker pool]
    P --> X
    X -->|routing key: job.high| H --> W1
    X -->|routing key: job.normal| L --> W2
```

This lets you tune concurrency, prefetch, DLQs, backlog caps, and alerts independently. If backup workers should handle both queues, explicitly design consumption rules and SLA protection rather than assuming consumer priority alone isolates capacity.

**Important latency note:** message priority works best when a backlog exists for the broker to reorder. If messages hit an empty queue and are dispatched immediately, message priority produces almost no visible effect.

## 9. Key interactions with ACK, retry, DLQ, and transactions

Priority affects only the **dispatch decision**; it brings no delivery guarantee on its own. A Spring AMQP system still needs proper error-handling design.

### 9.1. ACK and prefetch

- With `AcknowledgeMode.AUTO`, the Spring listener container ACKs when the listener returns successfully.
- When listeners process slowly, many messages can sit in `unacked` state.
- Large prefetch can cause **high-priority messages to wait behind already-dispatched low-priority ones**, and keep low-priority consumers idle while high-priority ones still have prefetch room.
- Overly low prefetch hurts throughput on fast jobs over high-latency links. Benchmark before tuning.

### 9.2. Redelivery can alter ordering

If a consumer receives a message and fails, RabbitMQ may requeue/redeliver per configuration. Redelivered messages may not reappear in the exact position as originally published; behavior varies by queue type and version.

Consequences:

- Do not treat delivery order as business commit order when strict ordering is required.
- Use an `eventId` or `idempotencyKey` to prevent duplicate side effects.
- Avoid infinite `requeue=true` loops, since high priority can make a poison message cause severe starvation/congestion.
- Test real redelivery behavior on your exact queue type and broker version.

### 9.3. Retry and dead-lettering

A high-priority message **does not mean** infinite retries. Categorize errors:

- **Transient errors**: timeouts / HTTP 503 / rate limits; bounded retries with backoff.
- **Non-retryable errors**: bad schema, business rule violations; reject/dead-letter per policy.
- **Poison messages**: tasks that repeatedly crash; quarantine after an approved limit.

DLX/DLQ is a separate topology. Landing in a DLQ does not preserve the old queue's SLA or order. Before replaying into a priority queue, verify message properties and idempotency.

### 9.4. Publisher confirms and transactions

`RabbitTemplate.convertAndSend(...)` returning does not mean a consumer processed the message. For reliability, configure publisher confirms/returns and, when publishing depends on DB commits, consider a transactional outbox. These mechanisms are orthogonal to priority.

Never substitute priority levels for business deadlines. An urgent job can still expire even when prioritized: persist `deadline`/`expiresAt` and check it before executing side effects, combining with TTL where appropriate.

## 10. Hands-on exercises to see the difference

Run these against a RabbitMQ broker whose exact version and queue types you know. Use **dedicated lab queues**; never alter `x-max-priority` on a production queue holding live data.

### Exercise A — Consumer priority does not change message order

1. Create a standard queue `jobs.work`.
2. Start primary `@RabbitListener(priority="10")` and fallback `@RabbitListener(priority="-5")` listening to the same queue.
3. Set `prefetch = 1`, simulate slow processing on primary, fast processing on fallback.
4. Publish a batch of jobs with **equal message priority or no priority**.
5. Observe that primary usually receives work first while active; fallback begins receiving work when primary becomes blocked.
6. Pause primary, verify fallback continues; restart primary and observe delivery distribution.

**Expected:** both consumers can run in parallel. Do not infer from this that urgent jobs jump ahead in the queue.

### Exercise B — Message priority does not change consumer priority

1. Create a **new classic queue** with `x-max-priority = 5` as in section 5.
2. Keep the consumer stopped; publish normal messages with priority 1, priority 2, and urgent priority 5.
3. Start **one consumer** with `prefetch = 1` to observe delivery order.
4. Change the publish order while keeping priorities and watch how priority groups shape message selection.
5. Repeat with a classic queue **without `x-max-priority`** to see the contrast.
6. Try starting the consumer before publishing and observe early-dispatched messages causing completion order to differ from expectations.

**Expected:** when a backlog exists, a priority-enabled queue dispatches higher-priority messages ahead of lower-priority waiting ones without needing two consumers with different `x-priority` values.

### Exercise C — Comparing quorum queues across versions

If you have RabbitMQ 4.2 and 4.3 test environments available:

1. Create a quorum queue on each environment.
2. Publish messages with priorities 0, 4, 10, and 31 while ensuring a backlog builds up.
3. Observe 4.2 grouping into internal priority classes, while 4.3 enforces 32 strict levels.
4. Use Management UI/metrics to inspect backlog depth, wait time, and priority distribution where supported.
5. Verify that `x-max-priority` is not an on/off switch for quorum queues.
6. Repeat after introducing redelivery/requeue to observe ordering limits.

**Expected:** queue type and broker version determine priority semantics, even when the producer calls the exact same `MessageProperties.setPriority(...)`.

### Exercise D — Combining priorities and controlling starvation

1. Use a priority queue with primary priority 10 and fallback -5.
2. Continuously publish many high-priority jobs alongside a few low-priority ones.
3. Measure separate `p95/p99` latency per job tier, per-tier backlog, and primary/fallback delivery share.
4. Vary prefetch up and down; compare throughput and latency.
5. Send a consistently failing job into the retry flow; confirm bounded retries and DLQ routing.
6. Recommend when one priority queue should be replaced by two SLA-dedicated queues.

**Do not judge from a single run:** scheduling, connection state, and ACK timing make real distributions fluctuate.

## 11. Common misconceptions

| Misconception | How to correct it |
| --- | --- |
| "Setting `@RabbitListener(priority="10")` makes its messages VIP." | `priority` on the listener is **consumer priority**, not a priority tag on messages. |
| "A high-priority consumer always gets 100% of jobs." | Lower-priority consumers still receive jobs when high-priority ones are blocked or unavailable. |
| "Consumer priority is strict active/standby failover." | It is dispatch preference while active; use SAC if you want a single active consumer. |
| "Setting `MessageProperties.priority=5` works on every queue." | Classic queues need `x-max-priority`; quorum queues depend on broker version. |
| "Quorum queues do not support message priority." | Outdated: RabbitMQ 4.0–4.2 has 2 classes, and 4.3+ has 32 strict levels. |
| "Quorum queues need `x-max-priority=31`." | Quorum 4.3+ enables 32 levels automatically; `x-max-priority` is for classic queues only. |
| "High-priority jobs always finish before normal jobs." | In-flight messages and processing/ACK times cause completion order to differ. |
| "Priority removes the need for retry/DLQ." | Retries, ACKs, dead-lettering, and idempotency still require dedicated design. |
| "More priority levels are always better." | Too many levels add overhead, complexity, and starvation risk. |
| "Checking the consumer active flag tells you it is blocked by prefetch." | RabbitMQ does not directly surface every prefetch active/blocked transition in management status; inspect unacked counts, ACK rate, prefetch, and logs. |

## 12. Self-check questions

1. Two consumers with `x-priority=10` and `x-priority=0` listen to the same queue. When can the priority-0 consumer receive messages?
2. Why does a slow high-priority worker cause a lower-priority worker to get more work even though the high-priority worker has not crashed?
3. Does `x-priority` belong to `basic.consume` or `basic.publish`?
4. Does declaring a classic queue with `QueueBuilder.maxPriority(5)` change consumer selection order or message selection order?
5. Why might a priority-5 message sent later finish after a priority-1 message?
6. Compare the effect of `prefetch=1` vs. `prefetch=100` on message/consumer prioritization.
7. How do RabbitMQ 4.2 and 4.3 quorum queues differ regarding message priority?
8. Why does raising primary's consumer priority not guarantee only primary handles sensitive jobs?
9. When is SAC needed, and how does SAC differ between classic and quorum queues when consumer priority is present?
10. If an urgent job has a 30-second deadline, why must you still check the deadline even with both priorities enabled?

## 13. Key takeaways

**Consumer priority (`x-priority`)** prioritizes which **consumer** is picked from a queue: higher-priority consumers receive first while active, and lower-priority groups receive when higher groups are blocked. **Message priority (`priority`)** prioritizes which **message** is picked from the queue: it requires queue-type support and is constrained by prefetch and in-flight deliveries. Classic queues use `x-max-priority`; quorum queues depend on RabbitMQ version, especially changes across 4.0 to 4.3.

Whichever mechanism you use, Spring AMQP still requires managing `RabbitTemplate`/`@RabbitListener`, exchanges/queues/bindings, ACKs, retries, DLQs, publisher confirms, idempotency, and observability. Choose priority designs based on **per-tier SLAs, worker capacity, load profile, and actual queue characteristics**, rather than the word "priority" alone.

### Official references

- [RabbitMQ — Consumer Priorities](https://www.rabbitmq.com/docs/consumer-priority): registering `x-priority`, active/blocked definitions, and round-robin.
- [RabbitMQ — Priority Support in Queues](https://www.rabbitmq.com/docs/priority): message priorities, prefetch, resource cost, and alternatives.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): consumer priority, 4.3 message priority, and queue type differences.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): single active consumer, consumer behavior, and classic/quorum differences.
- [RabbitMQ 4.3 Highlights (April 23, 2026)](https://www.rabbitmq.com/blog/2026/04/23/rabbitmq-4.3-release): confirming 32 strict priority levels for quorum queues.
- [Spring AMQP — Asynchronous Consumer](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): `SimpleMessageListenerContainer`, `x-priority`, and prefetch.
- [Spring AMQP — `@RabbitListener` API](https://docs.spring.io/spring-amqp/docs/3.1.1/api/org/springframework/amqp/rabbit/annotation/RabbitListener.html): listener endpoint `priority` attribute.

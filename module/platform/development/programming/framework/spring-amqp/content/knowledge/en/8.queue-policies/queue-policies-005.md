# Priority Queues and Priority Limits by Queue Type and RabbitMQ Version

In the **Queue Policies** chapter of **SPRING_AMQP**, *message priority* helps RabbitMQ deliver higher-priority work first when **multiple messages are waiting in a queue**. For example, an image-processing platform receives urgent preview requests alongside batch processing jobs; when a backlog builds up, urgent requests should be delivered first.

This lesson focuses on selecting the right queue by **queue type and RabbitMQ version**, declaring it with **Spring AMQP**, publishing with **RabbitTemplate**, consuming with **@RabbitListener**, tuning **prefetch/ACK**, and distinguishing priority from retries, dead-lettering, and operational policies.

> **Version note:** Quorum queues prior to RabbitMQ 4.0 **do not support message priority**. Quorum queues in 4.0–4.2 use **two groups (normal/high)**; starting in RabbitMQ **4.3**, they support **32 strict levels (0–31)**. Classic queues support priority when declared with **x-max-priority**; RabbitMQ streams do not support ordering messages by priority.

## 1. What Does Message Priority Actually Do?

Normal queues deliver messages in first-in, first-out (*FIFO*) order when ignoring competing consumers, prefetch, requeues, and redeliveries. Priority changes how the broker **selects among messages currently in the Ready state**.

~~~mermaid
flowchart LR
    P["Producer<br/>RabbitTemplate"] -->|"Job A: priority 1"| E["Exchange"]
    P -->|"Job B: priority 4"| E
    P -->|"Job C: priority 2"| E
    E --> Q[("Queue with backlog<br/>priority supported")]
    Q -->|"If all Ready:<br/>B may be delivered first"| C["Consumer<br/>@RabbitListener"]
~~~

**Priority belongs to each message**, sent via the AMQP 0-9-1 **BasicProperties.priority** property. The **queue type** and **broker version** determine whether priority is enforced, how many levels exist, and which algorithm is used.

Do not confuse these mechanisms:

| Mechanism | Applies to | Effect |
|---|---|---|
| **Message priority** | Individual messages | Changes selection order among waiting messages to deliver |
| **Consumer priority** | Consumers registered on a queue | Prioritizes *which consumer* receives deliveries; does not replace message priority |
| **Prefetch** | Consumer/channel per configuration | Caps unacked deliveries, affecting how many messages stay Ready |
| **TTL and queue length** | Message/queue | Governs retention lifetime or backlog limits |

**Priority does not interrupt work already received and being processed by a consumer.** It only takes effect when the broker has multiple undelivered messages to choose from.

## 2. Support Matrix: Classic, Quorum, and Stream

The milestones below are based on RabbitMQ documentation up through version 4.3.

| Queue type / version | Message priority? | How it works | Requires x-max-priority? |
|---|---|---|---|
| **Classic queue** | Yes if enabled at queue creation | Message levels **0–255**; max configured limit **1–255**; messages above cap use the cap | **Yes**, declared once |
| **Quorum before 4.0** | **No** | Does not prioritize by message property | Not applicable |
| **Quorum 4.0–4.2** | **Yes, two groups** | **Normal: 0–4** or unset; **high: 5 and above**; weighted delivery favoring high roughly **2:1** | **No** |
| **Quorum from 4.3** | **Yes, 32 levels** | Priority **0–31**, higher values clamped to **31**; unset equals **4** | **No**, always enabled |
| **Stream/superstream** | **No** | Log/offset consumption, does not schedule delivery by message priority | Not applicable |

Often-overlooked consequences:

- **Classic:** Without **x-max-priority**, the queue does not order by priority even if the producer sets the property. Messages without a priority are treated as level **0**.
- **Quorum 4.0–4.2:** Priority 6 and 100 are in the **same high group**. Priority 1 and 4 are in the **same normal group**. The 2:1 mechanism is not a 256-level numeric ranking algorithm.
- **Quorum from 4.3:** Priority 10 differs from priority 20, but priority 40 and 255 are both treated as **31**; unset priority is **4**.
- **Stream:** Do not add **x-max-priority** expecting a stream to behave as a priority queue.

Check your **RabbitMQ server version** rather than guessing from the Spring AMQP library version. Read more: [RabbitMQ Priority Support](https://www.rabbitmq.com/docs/priority), [Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues), and [Streams](https://www.rabbitmq.com/docs/streams).

## 3. Classic Queues: Enabling Priority with x-max-priority

### 3.1. Configuration Is a Fixed Declaration-Time Attribute

For **classic queues**, set the optional queue argument **x-max-priority** when creating the queue.

~~~text
Queue: jobs.priority.classic.q
x-queue-type: classic
x-max-priority: 4

Message priority 0  -> level 0
Message priority 1  -> level 1
Message priority 3  -> level 3
Message priority 4  -> level 4
Message priority 9  -> treated as level 4
Message missing priority -> treated as level 0
~~~

The allowed range for **x-max-priority** is **1–255**, though RabbitMQ documentation recommends choosing **few priority levels**, typically only **2–4**. Each additional level incurs CPU, RAM, and internal processing overhead. Higher numbers do not automatically make jobs run faster.

**x-max-priority cannot be configured or changed via a RabbitMQ policy.** Policies can be updated dynamically for many other settings like TTL or queue length, whereas the number of priority levels for a classic queue must be decided when the queue is created. Redeclaring the same queue with a different argument causes the broker to return **406 PRECONDITION_FAILED** due to inequivalent attributes.

### 3.2. Spring Boot and Spring AMQP Example

Add the dependency in a Maven project:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
~~~

Declare the exchange, classic queue, and binding:

~~~java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.rabbit.annotation.EnableRabbit;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableRabbit
public class PriorityDemoTopology {
    public static final String EXCHANGE = "jobs.priority.exchange";
    public static final String ROUTING_KEY = "jobs.priority";
    public static final String QUEUE = "jobs.priority.classic.q";

    @Bean
    public Declarables priorityResources() {
        DirectExchange exchange =
                new DirectExchange(EXCHANGE, true, false);

        Queue queue = QueueBuilder.durable(QUEUE)
                .withArgument("x-queue-type", "classic")
                .maxPriority(4)
                .build();

        return new Declarables(
                exchange,
                queue,
                BindingBuilder.bind(queue)
                        .to(exchange)
                        .with(ROUTING_KEY)
        );
    }
}
~~~

Explanation:

- **QueueBuilder.maxPriority(4)** adds the **x-max-priority=4** argument to the queue definition.
- **x-queue-type=classic** explicitly specifies the queue type rather than relying on the vhost's default queue type.
- **durable** preserves the exchange and queue definitions across broker restarts; message durability also depends on persistence, publisher confirms, and broker configuration.
- Spring AMQP's `RabbitAdmin` can actively declare these beans when a connection is established, if auto-declaration is enabled.

Test with a **new queue** or an existing queue with an equivalent definition. Never delete a queue holding important messages just to fix a declaration error.

### 3.3. Publishing Priority with RabbitTemplate

~~~java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class PriorityJobPublisher {
    private final RabbitTemplate rabbitTemplate;

    public PriorityJobPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void submit(String jobId, int priority) {
        if (priority < 0 || priority > 4) {
            throw new IllegalArgumentException("Priority must be 0..4");
        }

        rabbitTemplate.convertAndSend(
                PriorityDemoTopology.EXCHANGE,
                PriorityDemoTopology.ROUTING_KEY,
                jobId,
                message -> {
                    message.getMessageProperties().setPriority(priority);
                    return message;
                }
        );
    }
}
~~~

Here a **MessagePostProcessor** sets the priority property before publishing. The **0–4** validation is an application business contract; if you send 9 to a classic queue capped at 4, RabbitMQ treats it as 4.

**The routing key is not the priority.** The producer publishes to an exchange using a routing key, the binding selects the queue, and only then does the queue apply delivery prioritization.

## 4. Practice: You Need a Backlog to Observe Ordering

A common trap when testing priority is starting the consumer first and sending messages one by one. If the queue is empty and the consumer is idle, a low-priority message is **delivered immediately** before the high-priority message arrives; the broker cannot take back an in-flight delivery.

To test properly, publish **while no consumer is running**, and only then start the consumer.

### 4.1. Seeding Data in the producer Profile

~~~java
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;

@Configuration
@Profile("producer")
public class SeedPriorityMessages {
    @Bean
    ApplicationRunner publishSamples(PriorityJobPublisher publisher) {
        return args -> {
            publisher.submit("low-1", 1);
            publisher.submit("high-1", 4);
            publisher.submit("low-2", 1);
            publisher.submit("medium-1", 3);
            publisher.submit("high-2", 4);
        };
    }
}
~~~

### 4.2. Setting One Consumer with prefetch = 1

~~~java
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class PriorityConsumerConfig {
    @Bean
    public SimpleRabbitListenerContainerFactory priorityListenerFactory(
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
~~~

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Component;

@Component
@Profile("consumer")
public class PriorityJobConsumer {
    @RabbitListener(
            queues = PriorityDemoTopology.QUEUE,
            containerFactory = "priorityListenerFactory"
    )
    public void receive(String jobId) {
        System.out.println("Received: " + jobId);
        // Success: container ACKs per default AUTO mode.
    }
}
~~~

The classes in sections 3–4 can live in the same Spring Boot application. Run against RabbitMQ configured with the right **host**, **port**, **virtual-host**, **username**, and **password**.

Procedure:

1. Ensure **jobs.priority.classic.q** is empty and has no other consumers.
2. Run the application with the **producer** profile, let all 5 messages enter the queue, then stop it.
3. Confirm the RabbitMQ Management UI shows **5 Ready**.
4. Run the application with the **consumer** profile and inspect the logs.

Example commands for a packaged JAR:

~~~bash
java -jar app.jar --spring.profiles.active=producer
java -jar app.jar --spring.profiles.active=consumer
~~~

If all 5 messages are Ready before the listener starts, the typical output is:

~~~text
Received: high-1
Received: high-2
Received: medium-1
Received: low-1
Received: low-2
~~~

For equal priorities, messages generally follow enqueue order unless redelivery, requeue, or concurrency reorders them. **Delivery** order does not automatically guarantee **completion** order once consumer concurrency increases.

## 5. Quorum Queues: Algorithms Change Across RabbitMQ Releases

Quorum queues are durable, Raft-replicated queues typically chosen when workloads require data safety and high availability. However, **quorum queue priority does not behave identically to classic queues**.

### 5.1. Before Version 4.0: Not Supported

Quorum queues in versions prior to **4.0** do not schedule message deliveries by priority. A publisher setting the priority property may still include it on the message, but the queue ignores it when selecting deliveries.

If you need job prioritization on RabbitMQ 3.x, consider **splitting queues by importance tier** with separate consumer pools and SLAs.

### 5.2. Versions 4.0–4.2: Normal and High Groups

| Priority value | Group in quorum 4.0–4.2 |
|---|---|
| No priority property | **normal** |
| **0, 1, 2, 3, 4** | **normal** |
| **5–255** | **high** |

When both groups have waiting messages, the **relative** priority mechanism attempts to deliver roughly **2 high messages for every 1 normal message**. This lets the normal group continue making progress rather than draining all high messages exclusively first.

For example, when **A(1), B(2), C(8)** are waiting, C belongs to high and can be delivered before A and B. However, **priority 8 and priority 200 do not form two distinct levels** in these versions.

No **x-max-priority** is needed: quorum queues provide their version-specific behavior without an opt-in argument.

### 5.3. From Version 4.3: 32 Strict Priority Levels

RabbitMQ **4.3** introduces **0–31** priority levels with strict ordering across ready messages:

~~~text
A: priority 1
B: priority 5
C: priority 12
D: priority 40  -> effectively clamped to 31

If all four are Ready, priority order is:
D -> C -> B -> A
~~~

Specific behaviors:

- Missing **priority** is treated as **4** (unlike classic queues: **0**).
- Values above **31** are clamped to **31**. There is no level 32 or 255.
- **x-max-priority is unnecessary and not used to configure quorum queues**; the levels are built in.
- If a message is **rejected/nacked/modified** and returned to the queue, quorum 4.3 uses its returned-message stream and ordering; that is an **exception** to strict priority for newly Ready messages.
- Under a continuous stream of high-priority messages, low-priority messages **can be starved indefinitely**. If low-priority jobs need guaranteed capacity, separate queues/consumer pools are easier to control.

### 5.4. Declaring a Quorum Queue with Spring AMQP

~~~java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class QuorumPriorityConfig {
    @Bean
    public Queue quorumPriorityQueue() {
        return QueueBuilder.durable("jobs.priority.quorum.q")
                .quorum()
                .build();
    }
}
~~~

This uses a **different queue name** from the classic queue in section 3. To publish to it, declare the matching exchange and binding. Publishing can still use **RabbitTemplate.convertAndSend(...)** with **setPriority(...)**; the broker executes the priority algorithm for its version.

You cannot convert an existing classic queue into a quorum queue by editing code and redeclaring the same name. RabbitMQ will return **406 PRECONDITION_FAILED** because **x-queue-type** is inequivalent.

## 6. Streams and Superstreams Are Not Priority Queues

RabbitMQ streams store messages as an append-only log, where consumers read by **offset** and can replay data within retention. This is a different model from queues that consume and remove messages after ACK.

| Criterion | Classic/quorum priority queue | Stream/superstream |
|---|---|---|
| How consumers receive data | Broker selects delivery to push | Consumers read by offset/partition |
| Message priority | Yes, depending on type and version | **No** |
| Priority configuration | **x-max-priority** for classic; built-in for supported quorum | Does not support priority-based message scheduling |
| Replaying data | Queue model; ACKed messages may be removed | Replayable by retention/offset |

If a system needs long-term event retention while certain tasks require urgent handling, you can use a **stream for event storage** and a **separate work queue** fed from those events. That design must address deduplication, checkpointing, and ensuring no messages are missed.

## 7. How Prefetch, ACK, and Concurrency Affect Priority Effectiveness

~~~mermaid
flowchart LR
    Q[("Queue<br/>Ready messages")] -->|"Delivery"| U["Consumer<br/>Unacked message"]
    U -->|"ACK"| D["Completed"]
    H["New high-priority message arrives"] --> Q
    U -.->|"Broker cannot<br/>interrupt running work"| U
~~~

Suppose a consumer runs with **prefetch=20**:

1. The broker has already delivered 20 low-priority jobs, all sitting in **Unacked**.
2. A producer publishes a very high-priority job.
3. The new job must wait until the consumer frees delivery capacity, even though the queue supports priority.
4. Only when ACKs reduce Unacked can the broker pick the next highest-priority Ready message.

Cases to distinguish:

| State | What happens |
|---|---|
| Empty queue, idle consumer | Messages are delivered immediately; no backlog exists to prioritize |
| Queued backlog, low prefetch | More messages remain Ready, giving priority room to take effect |
| Large prefetch | Low-priority messages sit buffered at the consumer while urgent jobs wait |
| Multiple consumers | Completion order differs from delivery order |
| NACK/requeue or connection loss | Redeliveries can alter observed ordering |

Start testing with **prefetch=1** and a single consumer to understand the scheduling behavior. Then measure throughput, latency, and Unacked counts before raising prefetch or concurrency.

In Spring AMQP, **AcknowledgeMode.AUTO** means the listener container automatically acknowledges after the listener method returns normally, unlike the broker's immediate auto-ack on delivery. If you use **MANUAL**, you must ACK/NACK the right delivery tag on the right channel. Acking at the wrong time can cause lost or duplicated work.

## 8. Interaction with TTL, max-length, Retries, and Dead-Lettering

### 8.1. TTL Can Have Surprising Effects

In **classic priority queues**, messages whose TTL has expired may not disappear from queue metrics immediately until they reach a position where expiration is processed. A low-priority message might exceed its TTL while still showing in stats, though once expired it should not be delivered to consumers.

In **quorum 4.3**, expiration sweeps can inspect per priority level, addressing some classic queue limitations. Even so, priority does not replace **business deadlines**: expired jobs must still be detected and handled properly by the application.

### 8.2. Queue Length and Overflow Do Not Protect High-Priority Messages

**max-length** or **max-length-bytes** limits can cause the broker to evict messages or reject publishes when a queue fills up. **Do not assume RabbitMQ will choose to drop the lowest-priority messages.** Head-eviction mechanisms can unexpectedly discard important messages.

If priority is tied to a strict SLA, test overflow, persistence, publisher confirms, and length policies—not just dequeue order.

### 8.3. Retries and DLQs

- **Repeated NACK with requeue=true** can create tight failure loops and break ordering expectations.
- **Delayed, bounded retries** handle transient errors; explicitly preserve or adjust priority when republishing.
- **Dead-letter queues** capture rejected or failed messages per configuration; DLQs can also have their own priority policy if needed.
- Specifically on **quorum 4.3**, returned messages do not necessarily re-enter the strict priority order of fresh messages.

### 8.4. Priority Does Not Provide Exactly-Once Delivery

If a consumer writes to a database and loses its connection before sending ACK, the message can be redelivered. You still need **jobId/eventId**, transactions, and **idempotency** to prevent duplicate side effects. Message priority does not replace those guarantees.

## 9. Why Shouldn't x-max-priority Be Set in a RabbitMQ Policy?

This comes down to the difference between **dynamically tunable operational policies** and **queue-creation structural attributes**:

1. A classic queue must know its priority ceiling at initialization time.
2. RabbitMQ does not allow changing the number of priority levels dynamically on an existing queue.
3. RabbitMQ policies are generally intended to be updatable at runtime, so **declaring a priority queue via policy is not supported**.
4. Configuration must be placed in the topology definition or queue declaration arguments at creation time.

Example keeping declaration and publishing separate:

~~~java
QueueBuilder.durable("jobs.priority.classic.q")
        .maxPriority(4)
        .build();
~~~

~~~java
rabbitTemplate.convertAndSend(
        "jobs.priority.exchange",
        "jobs.priority",
        "urgent-job",
        message -> {
            message.getMessageProperties().setPriority(4);
            return message;
        }
);
~~~

Changing **4** in `QueueBuilder` to **8** and restarting **will not modify** the existing queue. Because attributes differ, active declaration may be rejected by RabbitMQ. Never delete a queue holding live data just to clear the error.

## 10. Troubleshooting: Why Aren't High-Priority Messages Processed First?

| Symptom | Common cause | How to check |
|---|---|---|
| Classic queue receives priority property but delivers nearly FIFO | Missing `x-max-priority` | Inspect queue **Arguments** |
| Quorum 4.2 does not distinguish 6 and 30 | Both fall in the high group | Check server version |
| Quorum 4.3 has no level 100 | Priority clamped to 31 | Check 0–31 rule |
| Urgent job waits even though just published | Prefetch full or low jobs already Unacked | Monitor Ready/Unacked |
| **406 PRECONDITION_FAILED** at startup | Existing queue has different argument/type | Compare `x-max-priority`, `x-queue-type` |
| Stream does not prioritize messages | Streams do not support it | Split queues or design separate streams |
| Low messages wait too long on quorum 4.3 | Continuous stream of high-priority jobs | Split queues by SLA |
| Messages disappear | TTL, overflow, NACK, DLX, or publish failure | Check policies, DLQ, publisher confirms/returns |

You can inspect server version and topology using RabbitMQ CLI where permitted:

~~~bash
rabbitmq-diagnostics server_version
rabbitmqctl list_queues -p app_dev name arguments messages_ready messages_unacknowledged consumers
~~~

In the **RabbitMQ Management UI**, select the right virtual host and inspect **Queue Type**, **Arguments**, **Ready**, **Unacked**, and consumer count; on quorum 4.3 you can also view per-priority metrics.

**The Spring Boot/Spring AMQP version does not decide which queue algorithm runs.** The RabbitMQ broker executes the priority mechanism. With managed RabbitMQ, confirm the exact server version and any provider-imposed constraints.

## 11. When Should You Split Queues by Priority Tier?

A single priority queue makes sense when there are few tiers, the same worker pool can handle all work, and backlogs do not create conflicting SLA requirements.

Consider **multiple queues** if:

- Urgent workloads need dedicated workers that are always available.
- Regular work must have **guaranteed minimum capacity** to prevent starvation.
- Job classes need different **TTL, DLQ, retry, quota, or permissions**.
- You want to tune concurrency and prefetch independently.
- You use streams or a quorum version that does not provide the priority semantics you expect.

~~~mermaid
flowchart LR
    E["jobs.exchange"] -->|"jobs.urgent"| U[("jobs.urgent.q")]
    E -->|"jobs.normal"| N[("jobs.normal.q")]
    U --> WU["Urgent worker pool<br/>dedicated SLA"]
    N --> WN["Normal worker pool<br/>dedicated SLA"]
~~~

Two separate queues make consumer pool sizing, backlog monitoring, and resource tuning much clearer. In return, the system requires accurate routing and managing more topology.

Specifically, because quorum 4.3 uses strict priority, **a continuous stream of high-priority messages can delay low-priority messages indefinitely**. Splitting queues with dedicated worker capacity usually satisfies fairness requirements more reliably than a single strict-priority queue.

## 12. Hands-On Exercises

### Exercise A — Classic Queue

1. Create queue **jobs.priority.classic.q** with `x-max-priority=4`.
2. Send a backlog with priorities 1, 4, 1, 3, 4 while **no consumer** is running.
3. Start a listener with **prefetch=1** and verify level-4 jobs are delivered first.
4. Compare against a classic queue **without `x-max-priority`**.
5. Send priority 9 from a publisher without the 0–4 check; explain why no 9th level is created.

### Exercise B — Quorum 4.0–4.2

Run only against a broker in this version range:

1. Create a new quorum queue without `x-max-priority`.
2. Send priorities 1, 4, 5, 10 with no consumer running.
3. Observe the normal and high groups.
4. Create a large enough backlog in both groups to observe the 2:1 high-to-normal bias rather than 256-value strict priority.

### Exercise C — Quorum 4.3+

1. Create a new queue using `QueueBuilder.quorum()`.
2. Send messages with priorities 0, 4, 7, 20, 40 while no consumer is running.
3. Start the listener; verify that 40 is treated as 31.
4. Send a message **without a priority** and determine its effective level.
5. Test NACK/requeue in a lab environment to observe the exception behavior for returned messages.

### Exercise D — Prefetch and Concurrency

1. Repeat Exercise A with `prefetch=1` and one consumer.
2. Raise `prefetch` to 10, publish low-priority jobs first, then high-priority jobs while the consumer is busy.
3. Measure the time from publish until the high-priority job **starts processing**.
4. Increase consumers to 3 and compare **delivery order** vs. **completion order**.
5. Explain why priority cannot take back a message that has already been delivered.

### Self-Check Questions

1. A classic queue was created with `x-max-priority=4`; new code changes it to 8. Why can a 406 error occur?
2. On quorum 4.2, is priority 7 in a different group from priority 31?
3. On quorum 4.3, what level is assigned to a message without a priority set? What about on a classic queue?
4. Why is there no dynamic policy mechanism for `x-max-priority` on classic queues?
5. If a consumer immediately receives messages from an empty queue, can priority guarantee a later high-priority job is processed first?
6. When is splitting queues and worker pools by SLA better than using a single priority queue?

## 13. Key Takeaways

- **Classic:** Enable priority with **x-max-priority** at queue declaration; use few levels, and do not expect dynamic policy changes.
- **Quorum before 4.0:** no message priority; **4.0–4.2:** two groups (normal/high); **from 4.3:** 32 strict priority levels (0–31), enabled automatically without `x-max-priority`.
- **Stream:** Does not schedule messages by the priority property.
- **Message priority**, **consumer priority**, and **prefetch** are distinct mechanisms.
- Priority applies when choosing the next delivery; it does not interrupt in-progress work, does not guarantee completion order, and does not replace ACK, retries, DLQs, or idempotency.
- Reliability in asynchronous processing with **RabbitTemplate** and **@RabbitListener** requires proper topology, acknowledgment handling, error recovery, and backlog observability.

### Official References

- [RabbitMQ — Priority Support in Queues](https://www.rabbitmq.com/docs/priority): classic/quorum, `x-max-priority`, prefetch, and limits.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): quorum algorithm and redelivery exceptions.
- [RabbitMQ — Priority (4.2)](https://www.rabbitmq.com/docs/4.2/priority): two-group behavior in quorum 4.0–4.2.
- [RabbitMQ — Streams](https://www.rabbitmq.com/docs/streams): unsupported stream features.
- [Spring AMQP — Configuring the Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): `QueueBuilder` and resource declaration.

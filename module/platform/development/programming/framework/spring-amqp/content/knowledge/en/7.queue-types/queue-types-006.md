# Single Active Consumer and usage conditions

In RabbitMQ, multiple consumers can subscribe to receive messages from the same queue. By default, the broker can distribute work across multiple consumers to share load. However, some business workflows require **only one consumer at a time to receive deliveries from the queue**, while other consumers stay connected and ready to take over if the current consumer becomes unavailable. RabbitMQ supports **Single Active Consumer (SAC)** for this scenario.

In **Spring AMQP**, SAC is enabled via the queue argument **x-single-active-consumer=true**. The application still uses **RabbitTemplate** to publish, **@RabbitListener** to consume, and exchanges/queues/bindings as usual. SAC is a **broker-level queue property**, not a Spring Boot-specific flag.

This lesson belongs to the **Queue Types** chapter. After this lesson, you will be able to explain active/standby behavior, know when to choose SAC, configure it in Java, practice failover, distinguish classic vs. quorum queues, and understand limits around acks, ordering, retries, dead-lettering, and business consistency.

## 1. How does SAC work?

A queue with SAC enabled has these characteristics:

1. Multiple consumers are allowed to **subscribe** to the same queue.
2. The broker selects **one active consumer** and delivers messages from that queue only to it.
3. Other consumers remain in **standby/waiting** state and do not share the load.
4. When the active consumer cancels its subscription, loses its channel/connection, or becomes unreachable to the broker, a standby consumer can be promoted to active.
5. There is only **one active consumer per queue**; a different queue can have its own active consumer.

~~~mermaid
flowchart LR
    P["Producer / RabbitTemplate"] --> E{"Exchange"}
    E --> Q[("Queue: orders.sac<br/>SAC=true")]
    Q -->|"Deliver messages"| A["Consumer A<br/>ACTIVE"]
    Q -.->|"Waiting"| B["Consumer B<br/>STANDBY"]
    Q -.->|"Waiting"| C["Consumer C<br/>STANDBY"]
~~~

**SAC restricts which consumer receives deliveries from the broker.** It does not lock external resources automatically, does not guarantee each message produces business side effects only once, and does not replace transactions or idempotency.

### How does SAC differ from ordinary competing consumers?

| Criterion | Regular queue with multiple consumers | Queue with SAC enabled |
| --- | --- | --- |
| Number of consumers allowed to subscribe | Many | Many |
| Consumers receiving messages concurrently | Can be many | One active |
| Goal | Share load, increase throughput | Limit receiving stream, keep standbys for failover |
| Adding consumers | Can increase parallelism | Primarily increases standby redundancy |
| Active loses connection | Broker continues delivering to remaining consumers | Broker promotes a standby to active |
| Exactly-once | Not by default | Still not by default |
| Business completion order | Not guaranteed by default | Not absolute when retries, redeliveries, or async work exist |

## 2. SAC belongs to the queue, not the exchange

Publishers send messages to an **exchange**. The exchange routes via **bindings** to one or more queues. SAC only governs **consumers of the queue with SAC enabled**.

~~~mermaid
flowchart TD
    P["Publisher: order.created"] --> F{"Fanout exchange"}
    F --> Q1[("billing.queue<br/>SAC=true")]
    F --> Q2[("analytics.queue<br/>SAC=false")]
    Q1 --> B1["Billing A<br/>ACTIVE"]
    Q1 -.-> B2["Billing B<br/>STANDBY"]
    Q2 --> A1["Analytics A"]
    Q2 --> A2["Analytics B"]
~~~

In the example above, Billing receives events via its own queue with one active consumer; Analytics uses its own queue and shares work across two consumers. The same event can appear in **both queues** because the exchange routes to two targets. Enabling SAC on Billing **does not** constrain Analytics, nor does it cause both Billing A and Billing B to receive the same message.

## 3. Usage conditions: when should you enable it?

SAC fits when work from **the same queue** must avoid concurrent consumption while still keeping multiple instances ready for failover:

| Scenario | Is SAC suitable? | Reason |
| --- | --- | --- |
| Sequential processing of a ledger update stream | Potentially suitable | Prevents two consumers from receiving competing updates simultaneously |
| Sending commands to a device that only tolerates one control stream | Suitable if queue matches serialization scope | One active coordinates; standby takes over |
| Want one instance working while others sit ready as standby | Suitable | Broker can switch active when the current subscription drops |
| Resizing thousands of independent images | Usually not | Competing consumers can exploit parallel processing |
| Scaling a single queue's throughput with 20 workers | No | SAC allows only one active at a time |
| Need per-accountId ordering while different accounts run in parallel | A single SAC queue can be too restrictive | Consider sharding across multiple queues by key |
| Want one event delivered to both Billing and Notification | Not SAC's job | Needs an exchange routing to two separate queues |
| Need exactly-once between RabbitMQ and DB | Insufficient | Requires idempotency and data consistency design |

**Example:** if every update to a ledger must be validated and applied sequentially, SAC prevents the broker from dispatching that queue's messages concurrently to multiple consumers. However, during failover, the old process might still be executing a DB operation while the new process receives a message. Therefore never skip business locks, version checks, or idempotency.

### Throughput trade-off

Suppose the active consumer processes at most 50 messages/second while the publisher emits 200 messages/second; the backlog can grow by roughly 150 messages/second in a simple setup. Adding standbys does not raise the single-queue processing capacity to 100 or 200 messages/second. If throughput is a priority, optimize the active consumer or partition the workload into independent queues when business rules allow.

## 4. How to declare SAC in Spring AMQP

RabbitMQ enables this mechanism via a **queue argument**:

~~~text
x-single-active-consumer = true
~~~

Declaring via **QueueBuilder**:

~~~java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class SacQueueConfig {
    public static final String QUEUE_NAME = "demo.orders.sac";

    @Bean
    Queue ordersSacQueue() {
        return QueueBuilder.durable(QUEUE_NAME)
                .withArgument("x-single-active-consumer", true)
                .build();
    }
}
~~~

**QueueBuilder.durable(...)** creates a durable queue definition, and **withArgument(...)** specifies SAC. Spring creating the bean does not guarantee the queue exists on RabbitMQ yet: **RabbitAdmin** or another provisioning mechanism must perform the declaration. In Spring Boot projects using **spring-boot-starter-amqp**, auto-configuration generally provides **AmqpAdmin/RabbitAdmin** when matching conditions are satisfied.

### SAC is decided only at queue creation time

RabbitMQ does not allow toggling SAC on an existing queue via **dynamic policies**. If a queue with the same name already exists without the SAC argument, redeclaring it with updated code can be rejected:

~~~text
PRECONDITION_FAILED - inequivalent arg 'x-single-active-consumer'
~~~

How to handle this:

1. Inspect the existing queue and its unprocessed message count.
2. Identify who owns the topology.
3. Plan creating a new queue with SAC, migrating bindings/consumers, and draining the backlog; or recreate the queue in a lab environment when you are certain no data needs to be kept.
4. Verify the new queue's **Arguments** in RabbitMQ Management.

Never delete a queue containing production data merely to make the declare call succeed.

## 5. Classic queues and quorum queues with SAC

RabbitMQ supports SAC on both **classic queues** and **quorum queues**. The single-active-consumer behavior shares the same goal, while the queue type choice determines storage and some consumer-selection details.

| Criterion | Classic queue + SAC | Quorum queue + SAC |
| --- | --- | --- |
| Enabling SAC | **x-single-active-consumer=true** | Same argument |
| Consumers receiving deliveries | One active | One active |
| Consumer priority when selecting active | Does not use consumer priority like quorum queues | Supports considering consumer priority |
| Data durability/availability | Per classic queue characteristics and broker deployment | Includes quorum queue replication/consensus |
| Adding standbys increases throughput | No | No |

To declare a **quorum queue with SAC** in Spring AMQP:

~~~java
@Bean
Queue ordersQuorumSacQueue() {
    return QueueBuilder.durable("demo.orders.quorum.sac")
            .withArgument("x-queue-type", "quorum")
            .withArgument("x-single-active-consumer", true)
            .build();
}
~~~

This snippet reuses the **Queue**, **QueueBuilder**, and **Bean** imports above and declares **a differently named queue**. You cannot convert an existing classic queue into a quorum queue simply by redeclaring the same name.

**Two distinct redundancy layers:** quorum queues focus on availability/data safety of the **queue on the broker**; SAC focuses on **standby consumer** takeover. A queue can have quorum with only one consumer, or have multiple standby consumers without broker-level data HA.

With quorum queues, consumer priority can participate in choosing which consumer becomes active according to RabbitMQ's selection rules and transition timing. Priority does not split messages proportionally across consumers. The basic lab does not require configuring priority.

## 6. Hands-on with Spring Boot and two instances

Goal: one SAC queue, two Spring Boot instances with `@RabbitListener` both listening to that queue, and only one instance receiving messages under normal conditions. After stopping the active instance, the standby takes over.

### 6.1. Dependency and connection

With Gradle:

~~~groovy
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-amqp")
}
~~~

With Maven:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
~~~

Example **application.yml** for a local RabbitMQ broker with an appropriate lab account:

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: app
    password: local_dev_password
    virtual-host: /

    listener:
      simple:
        concurrency: 1
        max-concurrency: 1
        prefetch: 1
        acknowledge-mode: auto

app:
  instance-id: worker-local
~~~

You must create the matching user on the broker or adjust credentials for your environment. In production, never commit plaintext passwords into configuration files.

- **concurrency: 1, max-concurrency: 1**: with the simple listener container, each instance creates one consumer; two processes yield two consumers on the same queue.
- **prefetch: 1**: prevents each consumer/channel from holding many unacked messages, helping illustrate near-sequential processing.
- **acknowledge-mode: auto**: the container sends an ack once the listener method finishes normally; **different** from AMQP auto-ack/no-ack (which does not wait for consumer acks).
- **app.instance-id**: an application-defined name to identify which instance is processing.

If using a different listener container type, adjust prefetch/ack/concurrency on the actual container factory used by `@RabbitListener`.

### 6.2. Declaring the queue

~~~java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.rabbit.annotation.EnableRabbit;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
@EnableRabbit
public class SacTopology {
    public static final String QUEUE = "demo.orders.sac";

    @Bean
    Queue ordersQueue() {
        return QueueBuilder.durable(QUEUE)
                .withArgument("x-single-active-consumer", true)
                .build();
    }
}
~~~

In this example, the publisher uses the **default exchange** (empty exchange name), which the broker implicitly binds to every queue using the **queue name** as the routing key. You can replace it with a direct/topic/fanout exchange and explicit binding without changing the queue's SAC behavior.

### 6.3. Writing a listener that prints the instance

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.core.env.Environment;
import org.springframework.stereotype.Component;

@Component
public class OrderSacListener {
    private final String instanceId;

    public OrderSacListener(Environment environment) {
        this.instanceId = environment.getProperty(
                "app.instance-id", "unknown");
    }

    @RabbitListener(queues = SacTopology.QUEUE)
    public void process(String message) throws InterruptedException {
        System.out.printf("[%s] START %s%n", instanceId, message);

        // Simulates processing time only; never use sleep for retries.
        Thread.sleep(400);

        System.out.printf("[%s] DONE  %s%n", instanceId, message);
    }
}
~~~

The listener uses **String** as the payload for simplicity. If the method completes normally, the container acks the message under **AUTO** mode. If the method throws an exception, redelivery/requeue/retry/dead-letter behavior depends on configuration; SAC does not handle business errors on its own.

### 6.4. Publisher sending with RabbitTemplate

~~~java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderSacPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderSacPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void send(String orderId) {
        rabbitTemplate.convertAndSend(
                "",                 // Default exchange
                SacTopology.QUEUE,  // Routing key is the queue name
                "order.created:" + orderId
        );
    }
}
~~~

In a business flow, invoke **send("O-1001")**, **send("O-1002")** to publish. You can also go to **RabbitMQ Management → Exchanges → AMQP default → Publish message**, enter routing key **demo.orders.sac**, payload **order.created:O-1001**, and content type **text/plain** if the UI supports it.

To test sending a batch of messages at startup without creating an HTTP endpoint, you can add an **ApplicationRunner** bean (disabled by default via publish-count = 0):

~~~java
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;

@Configuration(proxyBeanMethods = false)
class DemoPublisherConfiguration {
    @Bean
    ApplicationRunner demoPublisher(
            OrderSacPublisher publisher, Environment environment) {
        return args -> {
            int count = environment.getProperty(
                    "demo.publish-count", Integer.class, 0);
            for (int i = 1; i <= count; i++) {
                publisher.send("O-" + i);
            }
        };
    }
}
~~~

When both instances act purely as consumers, keep **demo.publish-count=0** and publish manually via the UI. If you want to use `ApplicationRunner` to publish, enable it only on one deliberately chosen instance to avoid duplicate publishes.

### 6.5. Running two processes

Suppose you built the JAR as **sac-demo.jar**. Open two terminals:

**Terminal A:**

~~~bash
java -jar sac-demo.jar --app.instance-id=worker-a --demo.publish-count=0
~~~

**Terminal B:**

~~~bash
java -jar sac-demo.jar --app.instance-id=worker-b --demo.publish-count=0
~~~

The JAR name above is illustrative; use your actual artifact path. If the application runs an HTTP server, each instance needs a distinct web port, such as **--server.port=8081** and **--server.port=8082**.

In RabbitMQ Management, open queue **demo.orders.sac** and verify the argument **x-single-active-consumer=true** and **2** registered consumers if both connected successfully. Depending on the UI version, consumer status will display active/waiting state.

Publish O-1001, O-1002, O-1003. Expect logs in only one terminal:

~~~text
[worker-a] START order.created:O-1001
[worker-a] DONE  order.created:O-1001
[worker-a] START order.created:O-1002
[worker-a] DONE  order.created:O-1002
[worker-a] START order.created:O-1003
[worker-a] DONE  order.created:O-1003
~~~

The active consumer may be **worker-a** or **worker-b**. Do not hardcode expectations about which instance gets picked based on name or startup order.

### 6.6. Verifying failover

1. Keep both instances subscribed to the queue and identify the active instance via logs.
2. Publish a few more messages to confirm the active instance is processing.
3. Stop the active instance in your lab environment while keeping the standby running.
4. Once RabbitMQ detects the active subscription is gone, the broker promotes a standby to active.
5. Publish a new message and observe logs on the newly promoted instance.

If the active consumer loses connection **before acking**, already-delivered messages can be **redelivered** to the new active consumer. The same message can appear in logs on both instances. If the old process still executes an external side effect after its connection drops, the new consumer does not automatically block the old process from writing. You need **idempotency**, business locks/versions, or matching safeguards.

Failover duration also depends on channel/connection closure, heartbeat detection of network loss, and recovery speed; SAC does not promise a fixed failover time.

## 7. Ack, prefetch, and ordering limits

SAC restricts **which consumer receives deliveries from the broker**; it does not mean only one business task is executing at every instant.

| Goal | Is SAC alone enough? | What else is needed |
| --- | --- | --- |
| Only one active consumer on the queue | Yes when queue and consumers are valid | Broker monitoring |
| One message processed at a time | Not necessarily | Prefetch 1, synchronous handling, timely ack |
| DB side effects complete in strict order | Not necessarily | No overlapping async tasks, versioning |
| Exactly-once after failover | No | Idempotency and business transactions |
| Poison messages do not wedge the queue | No | Bounded retries, dead-lettering |
| Queue stays available when a RabbitMQ node fails | No | Choose appropriate queue type and HA deployment |

For example, if the active consumer has prefetch 3 and offloads work to an executor:

~~~text
SAC Queue: M1, M2, M3
       |
       v
Active consumer (prefetch=3)
       |-- Task M1: slow
       |-- Task M2: fast
       '-- Task M3: fast

Possible completion order: M2, M3, M1
~~~

To achieve near-sequential processing, combine **SAC**, **prefetch 1**, synchronous listener execution, acking after required side effects complete, idempotency, and retry/DLQ. Even then, redeliveries, retries, routing changes, or crashes still require business-level ordering design and sequence-number checks when strict ordering is mandatory.

### Distinguishing consumer ack, publisher confirm, and retry

| Mechanism | What does it confirm? | Relationship to SAC |
| --- | --- | --- |
| Publisher confirm | Broker processed the publish per confirm rules | Does not prove a consumer processed it |
| Consumer ack | Delivery has been acknowledged | Acked message leaves the queue |
| Nack/reject/requeue | Consumer rejects or requests redelivery | May be redelivered to current active or new active after failover |
| Dead-letter | Routes dead-lettered messages per config | Not automatically enabled just by turning on SAC |
| Idempotency | Prevents duplicate side effects on reprocessing | Still mandatory when business logic requires it |

**Example:** a consumer writes to the DB successfully but loses connection before the broker receives its ack. The standby takes over and can receive the message again. SAC does not prevent duplicate writes. Use **eventId/orderId as an idempotency key** with an appropriate transaction where state is stored.

A listener throwing an exception does not mean the active consumer died. If errors trigger continuous requeues, the same active consumer can receive the same message repeatedly while standbys remain idle. Configure retries, dead-lettering, and error classification rather than treating failover as an error-handling strategy.

## 8. How SAC, exclusive consumer, and concurrency=1 differ

| Mechanism | Scope | Are standby consumers waiting? | When current consumer stops |
| --- | --- | --- | --- |
| SAC on queue | Broker, for a specific queue | Yes | Broker promotes a standby to active |
| Exclusive consumer | Exclusive subscription if queue type supports it | Not like SAC; other consumers may be rejected | Another consumer must subscribe validly |
| @RabbitListener concurrency=1 | One listener container on one instance | Other instances can still consume normally | Other instances keep sharing load if queue lacks SAC |
| Single application instance | Application deployment | No | Must start a new instance |

**Misconception:** two pods each configured with **concurrency=1** do not mean only one consumer is active system-wide. If both listen to a regular queue, RabbitMQ has two competing consumers. Enabling SAC on the queue is what enforces single-active semantics across the entire queue.

Avoid combining SAC with exclusive consumers: an exclusive subscription can prevent standbys from registering or may not be supported as expected by the queue type.

## 9. Scaling throughput while staying ordered per key: partitioning

If you only need ordering per **accountId** while different accounts can run in parallel, design multiple SAC queues:

~~~mermaid
flowchart LR
    P["Publisher<br/>accountId"] --> R{"Consistent key-based routing"}
    R --> Q0[("partition-0<br/>SAC")]
    R --> Q1[("partition-1<br/>SAC")]
    R --> Q2[("partition-2<br/>SAC")]
    Q0 --> C0["1 active"]
    Q1 --> C1["1 active"]
    Q2 --> C2["1 active"]
~~~

All messages for the same `accountId` must be routed consistently to **the same queue**. Each partition processes serially within its slice while partitions run in parallel. If changing the partition count, plan routing transitions and old backlogs so one key does not appear in both old and new queues simultaneously and break ordering.

## 10. Observing SAC on the broker

In RabbitMQ Management, open **Queues → demo.orders.sac** and check:

- **Arguments:** contains **x-single-active-consumer=true**.
- **Consumers:** number of subscriptions; the two-instance lab normally shows two consumers.
- **Active/waiting:** if your UI version shows consumer status, identify which is active and which is standby.
- **Ready:** messages waiting for delivery.
- **Unacked:** messages delivered but not yet acked.
- **Message rates:** publish, deliver, and acknowledge rates.

If the broker runs via Docker Compose with service name **rabbitmq**, you can inspect:

~~~bash
docker compose exec rabbitmq rabbitmqctl list_queues -p / name arguments consumers messages_ready messages_unacknowledged
~~~

This command checks arguments, consumer count, and ready/unacked counts in vhost **/**. This is a broker-level check; verifying business processing order also requires logs/traces and DB write outcomes.

If both instances emit processing logs simultaneously, check whether the queue actually has SAC enabled, whether both connect to the **same broker/vhost/queue**, and whether the log is leftover in-flight work from an old consumer after losing connection. SAC on two separate queues/brokers with the same name **does not create one shared active consumer**.

## 11. Common errors

| Symptom | Possible cause | How to resolve |
| --- | --- | --- |
| PRECONDITION_FAILED when adding SAC | Existing queue lacks the argument | Inspect queue, plan migration |
| Two consumers both receive deliveries | Queue lacks SAC or connects to different queue/vhost/broker | Check Arguments and actual connections |
| Standby receives nothing even though active is slow | SAC always keeps only one active | Optimize active, consider partitioning |
| Active disconnects, message processed twice | Unacked message was redelivered | Idempotency, track write state |
| Concurrency=1 yet two pods run in parallel | Only limits consumers per pod | Enable SAC on the queue |
| Failing message redelivered endlessly | Unbounded requeue/retry | Bounded retries, dead-letter queue |
| Active hangs without failing over | Broker still sees subscription/connection alive | Heartbeats, liveness checks, timeouts, backlog alerts |
| Standbys exist yet broker crash stops service | SAC does not replicate queue data | Pick suitable queue type/HA architecture |
| Code enables SAC yet broker does not | RabbitAdmin did not declare or old queue used | Check auto-declare, logs, and queue definition |

## 12. Self-check exercises

**Question 1.** There are three Spring Boot replicas, each creating two consumers listening to one SAC queue. Normally, how many consumers receive deliveries concurrently from the broker?

**Question 2.** The active consumer writes to the DB successfully but loses connection before acking. A standby takes over. Can the message be redelivered? Does SAC automatically prevent duplicate writes?

**Question 3.** Why does scaling replicas from 2 to 20 not necessarily increase throughput on a single SAC queue?

**Question 4.** Can you enable SAC on an existing non-SAC queue using a dynamic RabbitMQ policy?

**Question 5.** A workflow requires ordering per `accountId`, while accounts A and B can run concurrently. Which topology should you consider?

**Answers:**

1. **One active consumer on the queue**; the others remain on standby.
2. **Redelivery can happen**, and SAC does not guarantee exactly-once; use idempotency/state checks.
3. Because the broker still delivers messages to only **one active consumer** on that queue.
4. **No**; you must create a queue with SAC enabled and execute an appropriate migration plan.
5. **Partition by accountId** across multiple queues using consistent routing, optionally with SAC enabled on each partition.

## 13. Deployment decision checklist

Before using SAC in a reliable asynchronous system, determine: the serialization scope (whole queue vs. per key), acceptable throughput, standby consumer count, classic/quorum choice and broker HA, prefetch/ack settings, retry/dead-letter strategy, idempotency/transactions, handling unacked messages during failover, and observability for backlog/consumer state.

SAC ensures **only one active consumer receives messages from each queue while others wait to take over**. In Spring AMQP, enable it via the queue argument **x-single-active-consumer=true**, then verify in the Management UI and test failover. To achieve business reliability, still design complete **RabbitTemplate, @RabbitListener, exchange/binding, ack, retry, dead-letter, transaction, and observability** workflows.

### Further reading

- [RabbitMQ – Consumers: Single Active Consumer](https://www.rabbitmq.com/docs/consumers#single-active-consumer)
- [RabbitMQ – Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [Spring AMQP – Configuring the Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html)
- [Spring AMQP – Listener Container Attributes](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html)

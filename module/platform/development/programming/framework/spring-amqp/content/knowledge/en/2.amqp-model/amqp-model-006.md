# Competing Consumers and Work Distribution

In the **AMQP model**, *competing consumers* is a way to distribute independent work items from **a single shared queue** across multiple processes or processing threads. This is an important pattern when learning **SPRING_AMQP**: Spring AMQP uses **@RabbitListener** to receive messages and **RabbitTemplate** to send messages, while RabbitMQ manages message delivery, delivery acknowledgement, and load distribution.

For example, a system receives 10,000 thumbnail-generation requests. A producer puts each request into a queue; three workers can process three different requests concurrently. As traffic increases, you can add workers without changing the producer.

## 1. How Does One Queue with Multiple Consumers Work?

~~~mermaid
flowchart LR
    P["Producer<br/>RabbitTemplate"] --> E["Direct exchange<br/>tasks.exchange"]
    E -->|"routing key: tasks.work"| Q[("Single shared queue<br/>tasks.work.q")]
    Q -->|"job-101"| C1["Consumer A<br/>@RabbitListener"]
    Q -->|"job-102"| C2["Consumer B<br/>@RabbitListener"]
    Q -->|"job-103"| C3["Consumer C<br/>@RabbitListener"]
~~~

**Core characteristic:** a single publish to a shared queue does not create one copy per consumer. RabbitMQ picks **one eligible consumer** to deliver each message to at a time. The arrows out of the queue in the diagram illustrate **different messages** being delivered to different consumers.

- **Producer** only needs to know the exchange and routing key; it does not need to know how many workers exist.
- **Exchange and binding** determine which queue a message enters; they do not choose a specific consumer inside a queue.
- **Queue** holds messages waiting to be delivered; messages delivered but not yet ACKed are counted as *unacknowledged*.
- **Consumers** pull work from the same queue. Increasing the number of consumers allows more independent messages to be processed concurrently.
- **ACK/NACK** reports the processing outcome to the broker. A message may be redelivered when processing or the connection fails.

### Distinguishing Competing Consumers from Publish/Subscribe

| Criterion | Competing consumers | Publish/subscribe |
|---|---|---|
| Typical topology | One queue, multiple consumers | Multiple queues receiving messages from one exchange |
| One message entering topology | Usually delivered to one consumer of the queue | Can be copied to multiple queues, each with its own consumers |
| Purpose | Share the processing load of one type of work | Broadcast the same event to multiple handler groups |
| Example | Three workers all generating thumbnails | Email service and analytics service both receiving a signup event |

For example, if **both** email and analytics need to receive an "order succeeded" event, bind **two queues** to the exchange. If **one of three** workers needs to generate an invoice, have all three workers listen to **the same queue**.

## 2. How Does RabbitMQ Choose a Consumer?

RabbitMQ dispatches messages to eligible consumers based on connection state, unacknowledged message count, prefetch limit, and settings such as consumer priority. Under equivalent conditions, delivery often looks round-robin, yet **there is no guarantee that every consumer receives the exact same count**.

Suppose jobs have different processing durations:

| Consumer | Time per job | With prefetch = 1 |
|---|---:|---|
| A | 0.2 seconds | ACKs early, can receive the next job sooner |
| B | 3 seconds | Holds one unACKed job while processing |
| C | 1 second | Continues receiving jobs after each ACK |

With **prefetch = 1** and manual ACK, each consumer holds at most one unACKed delivery at a time. Faster workers generally get opportunities to take more jobs over a given period; that is useful behavior when jobs vary in duration.

With **prefetch = 10**, a consumer can hold up to ten unACKed deliveries. This setting can improve throughput for short jobs, but can also leave a slow worker holding many items while other workers sit idle. Prefetch controls **the number of deliveries awaiting ACK on a consumer**, not the number of threads executing code inside a callback.

**Do not treat round-robin as a guarantee of fairness or ordering.** When multiple consumers process concurrently, an earlier job may finish after a later job. If operations on the same entity require strict ordering, consider sharded queues by entity key, one consumer per partition, or an appropriate serialization mechanism.

## 3. Message Lifecycle and the Meaning of ACK

~~~mermaid
stateDiagram-v2
    [*] --> Ready: Message enters queue
    Ready --> Unacked: Broker delivers to consumer
    Unacked --> Done: basicAck
    Unacked --> Ready: basicNack(requeue=true) or connection loss
    Unacked --> DeadLetter: basicNack(requeue=false), with DLX
    DeadLetter --> [*]: Queue holding failed messages
    Done --> [*]
~~~

- **Ready**: the message is waiting to be delivered.
- **Unacked**: the broker has delivered it but not yet received confirmation; the message may be redelivered after the channel/connection closes.
- **ACK**: confirms success; the broker does not need to redeliver that delivery.
- **NACK with requeue = true**: asks to put the message back into the queue. If the error is permanent, immediate requeuing can create a continuous error loop.
- **NACK with requeue = false**: if the queue has a dead-letter exchange (DLX), the message is dead-lettered for investigation or reprocessing; if no suitable DLX exists, the message may be discarded.

**ACK only after the work is genuinely complete by the application's criteria.** For instance, if saving results to a database, ACK after the database transaction commits successfully. Do not ACK first and do the work afterward, because an error after ACKing can cause work to be lost from the queue.

However, a case where the database commits and the application crashes before sending the ACK can still cause the same message to be redelivered. Therefore, this pattern requires **idempotent processing** (repeated execution causes no unintended extra side effects); do not assume an *exactly-once* guarantee from RabbitMQ.

> In Spring AMQP, the listener **AUTO** mode normally means *the container automatically ACKs after the listener succeeds*, which differs from the broker's *auto-ack/no-ack* mode. The example below uses **MANUAL** so you can clearly observe when ACK/NACK happens.

## 4. Hands-On with Spring Boot and Spring AMQP

Goal: a producer sends job IDs through a direct exchange; RabbitMQ routes the IDs into **a single queue**; three consumers in the same application share the workload. Failed jobs are routed to a dead-letter queue (DLQ) for inspection.

### 4.1. Declaring Dependencies and Connection

Add the AMQP starter to your Spring Boot project:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
~~~

Example configuration when RabbitMQ is running on a development machine:

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: guest
    password: guest
~~~

The default **guest** account is only suitable for learning on localhost. Real deployment environments require dedicated accounts and permissions.

### 4.2. Declaring Exchange, Queue, Binding, DLQ, and Listener Factory

~~~java
import org.springframework.amqp.core.*;
import org.springframework.amqp.rabbit.annotation.EnableRabbit;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableRabbit
public class WorkQueueConfig {
    public static final String EXCHANGE = "tasks.exchange";
    public static final String QUEUE = "tasks.work.q";
    public static final String ROUTING_KEY = "tasks.work";
    public static final String DLX = "tasks.dlx";
    public static final String DLQ = "tasks.failed.q";
    public static final String DEAD_KEY = "tasks.failed";

    @Bean
    public Declarables workTopology() {
        DirectExchange exchange = new DirectExchange(EXCHANGE, true, false);
        DirectExchange deadExchange = new DirectExchange(DLX, true, false);

        Queue workQueue = QueueBuilder.durable(QUEUE)
                .deadLetterExchange(DLX)
                .deadLetterRoutingKey(DEAD_KEY)
                .build();
        Queue failedQueue = QueueBuilder.durable(DLQ).build();

        return new Declarables(
                exchange,
                deadExchange,
                workQueue,
                failedQueue,
                BindingBuilder.bind(workQueue).to(exchange).with(ROUTING_KEY),
                BindingBuilder.bind(failedQueue).to(deadExchange).with(DEAD_KEY)
        );
    }

    @Bean
    public SimpleRabbitListenerContainerFactory workListenerFactory(
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.MANUAL);
        factory.setConcurrentConsumers(3);
        factory.setMaxConcurrentConsumers(3);
        factory.setPrefetchCount(1);
        return factory;
    }
}
~~~

In this example:

- The **Direct exchange** routes messages with routing key **tasks.work** into the **tasks.work.q** queue.
- Both the work queue and the DLQ are declared *durable* so their queue definitions survive broker restarts; **durable does not mean every message is durable**. You also need persistent messages and appropriate reliability configuration.
- When a consumer NACKs with **requeue = false**, the work queue dead-letters the message via **tasks.dlx** to **tasks.failed.q**.
- **setConcurrentConsumers(3)** creates three independent consumers within one process using **SimpleRabbitListenerContainer**.
- **setPrefetchCount(1)** limits each consumer to holding at most one unACKed delivery. This is an easy-to-observe starting point, not an optimal value for every workload.

In a system where a queue with the same name already exists, changing queue arguments such as DLX can cause the broker to reject redeclaration because the definitions are inequivalent. Manage topology changes intentionally; RabbitMQ policies are often more flexible for operating DLX.

### 4.3. Producer Sending Jobs with RabbitTemplate

~~~java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class JobPublisher {
    private final RabbitTemplate rabbitTemplate;

    public JobPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void submit(String jobId) {
        rabbitTemplate.convertAndSend(
                WorkQueueConfig.EXCHANGE,
                WorkQueueConfig.ROUTING_KEY,
                jobId
        );
    }
}
~~~

Call **submit("job-101")**, **submit("job-102")**, etc. from an API or a driver task to create work. **RabbitTemplate** publishes to the exchange; it does not call a consumer directly and does not specify which worker will receive it.

The example uses a **String** payload to focus on work distribution. Real applications may send a DTO/JSON containing **jobId**, entity ID, and schema version; both sides must agree on serialization/deserialization.

If the business flow needs to know whether the broker received the message, configure **publisher confirms** and handle publish failures. If you need to detect messages that cannot be routed to a queue, consider **mandatory return**. Those two mechanisms handle the **publish** side, whereas listener ACKs handle the **consume** side.

### 4.4. Consumer Receiving and Acknowledging Messages

~~~java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.support.AmqpHeaders;
import org.springframework.messaging.handler.annotation.Header;
import org.springframework.stereotype.Component;

@Component
public class JobWorker {
    private static final Logger log =
            LoggerFactory.getLogger(JobWorker.class);

    private final JobService jobService;

    public JobWorker(JobService jobService) {
        this.jobService = jobService;
    }

    @RabbitListener(
            queues = WorkQueueConfig.QUEUE,
            containerFactory = "workListenerFactory"
    )
    public void handle(
            String jobId,
            Channel channel,
            @Header(AmqpHeaders.DELIVERY_TAG) long deliveryTag
    ) throws IOException {
        try {
            jobService.processIdempotently(jobId);
        } catch (Exception ex) {
            log.error("Job {} failed; move to DLQ", jobId, ex);
            channel.basicNack(deliveryTag, false, false);
            return;
        }

        channel.basicAck(deliveryTag, false);
        log.info("Completed job {}", jobId);
    }
}
~~~

**JobService** is a business service you must implement and register as a Spring bean. The contract used in the example:

~~~java
public interface JobService {
    // Implementations must safely handle repeated calls for the same jobId.
    void processIdempotently(String jobId);
}
~~~

A bean implementing this interface is needed for the application to run. The business logic might write results to a database, call a file processing service, or update job status.

Explanation of key parameters:

- **deliveryTag** is the delivery identifier on the current **channel**, not the global business ID of the job.
- **basicAck(deliveryTag, false)** acknowledges exactly one delivery. Setting **multiple = false** avoids batch-ACKing other deliveries.
- **basicNack(deliveryTag, false, false)** rejects one delivery and **does not requeue**; with the topology above, the message moves to the DLQ.
- ACK/NACK calls must use the exact **channel** that received the delivery. Do not store channels/tags to ACK arbitrarily from another worker.

The example intentionally sends all business errors to the DLQ. This is a simple way to verify behavior; in real environments, distinguish permanent errors (malformed data) from transient errors (downstream service outage) and design a bounded retry policy.

### 4.5. Testing Work Distribution

1. Start RabbitMQ and the application with a **JobService** bean.
2. Publish roughly 12 distinct IDs sequentially, e.g., **job-001** through **job-012**.
3. Watch the logs, processing flow, and RabbitMQ Management UI: one queue has **3 consumers**. While jobs are running, **Unacked** can reach 3 because prefetch = 1.
4. Make one job take longer than the others. The remaining consumers can continue processing new work right after they ACK.
5. Throw a business exception for a test ID. Observe the message moving to **tasks.failed.q** instead of being requeued endlessly.
6. Start a second application instance with the same configuration: the theoretical consumer count grows from 3 to 6 if both instances connect normally. Both instances **listen on the same tasks.work.q queue**, without declaring a new queue.

You can test the effect of prefetch by changing it from **1** to **10** and testing jobs with varying durations. Compare **Ready**, **Unacked**, processing latency, and load balance; do not expect the received job count to split exactly 50/50 or 1/3.

## 5. Designing Reliability with Multiple Concurrent Workers

### 5.1. Duplicate Handling (Idempotency)

Example of a valid sequence of events:

1. Worker A processes **job-101** and commits the result to the database.
2. The connection to RabbitMQ drops right before the ACK reaches the broker.
3. The broker redelivers **job-101** to worker B.
4. If worker B repeats the side effect, the result may be written or billed twice.

Solution: use **jobId** as an idempotency key with a uniqueness constraint in storage shared across instances. Tie marking the job as processed into the state-saving transaction where appropriate; if the side effect happens in an external service, pass an idempotency key and design recovery for interrupted transactions. Simply recording "processed" before doing the work **does not automatically guarantee safety**, because the worker can crash between the two steps.

### 5.2. Retry and Dead-Letter Queue

| Error Type | Typically Suitable Handling |
|---|---|
| Invalid payload, missing resource | NACK without requeue, route to DLQ for inspection |
| Transient database or downstream HTTP error | Bounded retry with delay/backoff; move to DLQ after threshold |
| Worker loses connection before ACK | Broker may automatically redeliver unACKed deliveries |
| Job finished but ACK was lost | Delivery may repeat; protect with idempotency |

Do not call **basicNack(..., true)** immediately forever for messages that will always fail: the same message can be redelivered in a tight high-speed loop. You can implement bounded retries via a retry queue with TTL + DLX, delay mechanisms, or appropriate Spring AMQP retry/recovery configuration. After the maximum attempts, move the message to the DLQ and establish a controlled inspection/replay process.

### 5.3. Choosing Concurrency and Prefetch

The maximum number of concurrently processing listeners generally follows:

**Running consumers ≈ number of instances × concurrent consumers per instance**

For example, two instances each configured with 3 consumers can have 6 consumers connected to the same queue. However, actual throughput is still bounded by the database, dependent APIs, CPU, network, per-job execution time, and number of messages in the queue.

- For **CPU-bound** work, adding workers beyond available compute resources can degrade efficiency.
- For **I/O-bound** work, increasing concurrency appropriately can improve throughput, provided you protect connection pools and downstream services.
- **Low prefetch** caps held jobs and makes load balancing easier to observe; **high prefetch** can improve throughput when processing fast messages.
- Adding consumers does not solve strict ordering requirements or shared-resource bottlenecks.

Do not equate a **consumer** with a **message**: a single consumer can receive many messages sequentially, and the number of messages waiting in a queue can far exceed the number of consumers.

### 5.4. When Should You Not Use Competing Consumers?

| Requirement | Design Direction |
|---|---|
| Every service group must receive the same event | Each group gets its own queue bound to the exchange |
| All messages in a stream must be processed in order | Consider Single Active Consumer or one consumer/partition |
| Jobs with the same key must not run concurrently | Partition by key, use business locks, or serialize per entity |
| Task must finish inside the request/response cycle | Consider synchronous processing; queues fit when async is acceptable |
| Must guarantee side effects never repeat | Combine idempotency and transactions; adding consumers does not solve this |

RabbitMQ offers **Single Active Consumer** for cases where a queue should have only one active consumer at a time. That serves a different purpose from competing consumers, where multiple consumers work simultaneously to share load.

## 6. Monitoring and Troubleshooting

In the RabbitMQ Management UI or metrics systems, monitor:

| Metric / Symptom | Interpretation and What to Check |
|---|---|
| **Ready** rises continuously | Producer enqueues faster than consumers process; check throughput and backlog |
| **Unacked** stays high for long periods | Consumers are holding many messages; check prefetch, job duration, missing ACKs |
| **Consumers = 0** | No active listeners; check connection, queue name, beans, and container |
| **DLQ** grows | Errors that could not complete on the current attempt; classify, alert, and investigate |
| Duplicate jobs | Check reconnect/redelivery, ACKing after commit, and idempotency |
| Uneven load distribution | Check job durations, prefetch, consumer priority, and resource usage |

If a queue's backlog keeps growing even after adding many consumers, measure **per-job processing time** and downstream resource latency before increasing concurrency further. When the database is saturated, adding listeners only creates more contention against the database.

## 7. Key Takeaways and Self-Check Exercises

One queue with multiple consumers is a **work-sharing** pattern, not an event broadcast to all subscribers. Its reliability comes from **timely ACKs, safe duplicate handling, bounded retries, and queue observability**, not merely from increasing thread counts.

Try answering and experimenting with these questions:

1. Why do three **@RabbitListener** methods reading the same queue not mean all three receive the same message?
2. When worker A processes jobs slower than B, how can **prefetch = 1** affect work distribution?
3. If a worker saves to the database successfully and crashes before ACKing, can the job reappear? What prevents side effects from being duplicated?
4. When changing from **NACK requeue = false** to **true** for a permanently invalid payload, how might Ready/Unacked and logs change?
5. Launch two instances, each with three consumers. Check in RabbitMQ how many consumers are registered and whether distribution is steady and strictly equal.

**Key conclusion:** the producer sends to an exchange, bindings route messages to a **shared queue**, consumers receive different jobs, and ACK/NACK decides the fate of each delivery. Spring AMQP helps configure concurrency and listener lifecycle, while the application remains responsible for idempotency protection and failure recovery.

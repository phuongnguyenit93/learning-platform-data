# TaskExecutor, Thread Pools, and Concurrency Limits in Spring AMQP

When a RabbitMQ queue starts piling up thousands of messages, the first instinct is often to raise the consumer count. However, setting `concurrency=20` does not guarantee 20 business tasks running efficiently: the listener may lack threads in `TaskExecutor`, the RabbitMQ Java client may lack dispatch threads, the database connection pool may serve only 8 queries concurrently, or each consumer may hold too many unacked messages because `prefetch` is too high.

This lesson belongs to the **Listener container** chapter of the **SPRING_AMQP** module. In a system integrating `RabbitTemplate`, `@RabbitListener`, exchanges, queues, and bindings, the listener container handles receiving messages, dispatching work, acknowledgements, retries, and recovery. This article focuses on **`TaskExecutor`, thread pools, and concurrency limits** for running reliable asynchronous flows, rather than merely working under light load.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **consumer**, **channel**, **listener invocation**, and **thread**; understand how they relate without being strictly identical.
2. Explain how `SimpleMessageListenerContainer`'s (SMLC) `TaskExecutor` differs from the **RabbitMQ Java client** executor in `DirectMessageListenerContainer` (DMLC).
3. Configure `concurrentConsumers`, `maxConcurrentConsumers`, `consumersPerQueue`, `prefetchCount`, and thread pools for each listener model.
4. Estimate concurrent unacknowledged messages, payload memory held, and pressure on downstream databases/APIs.
5. Understand why `ThreadPoolTaskExecutor`'s `corePoolSize`, `maxPoolSize`, and `queueCapacity` must be designed together.
6. Test scalability and monitor queue ready/unacked counts, consumer counts, thread pools, latency, and impacts on retries/DLQ.

## 2. Big Picture: From Message to Business Thread

~~~mermaid
flowchart LR
    P["RabbitTemplate<br/>Publisher"] --> EX["Exchange"]
    EX --> Q["Queue"]
    Q --> C["RabbitMQ delivery<br/>consumer/channel"]
    C --> LC["Spring AMQP<br/>listener container"]
    LC --> INV["@RabbitListener<br/>business invocation"]
    INV --> DB["Database / API / Storage"]
    INV -.-> ACK["Ack / nack / reject"]
    ACK -.-> Q
~~~

Concepts frequently confused:

| Unit | Definition | Performance impact |
|---|---|---|
| **Connection** | AMQP/TCP session linking the app to the broker | Can multiplex multiple channels; shares network resources |
| **Channel** | Logical session inside a connection | Consumers and delivery tags are bound to a channel |
| **Consumer** | Broker subscription used to deliver messages from a queue | Adding consumers can raise parallel consumption capacity |
| **Listener invocation** | One Spring call to a `@RabbitListener` method | Typically one business execution on one thread |
| **TaskExecutor** | Executor used by the container for tasks under its responsibility | Plays different roles in SMLC vs. DMLC |
| **Client dispatch executor** | Executor of the RabbitMQ Java client | Invokes consumer callbacks, especially critical in DMLC |
| **Prefetch** | Number of deliveries that can await confirmation per QoS limits | Affects unacked count and work distribution |

**More consumers do not mean more CPU cores.** If every consumer hits the same database with an 8-connection pool, raising listener threads to 40 may only increase waiting threads, timeouts, and memory pressure.

## 3. Two Listener Container Types to Distinguish

Spring AMQP has two common listener container models:

- **SimpleMessageListenerContainer (SMLC):** uses an internal queue structure to hand deliveries from client callbacks to listener invokers. Those invokers run on the container's `TaskExecutor`.
- **DirectMessageListenerContainer (DMLC):** invokes listeners directly on the RabbitMQ Java client's dispatch thread. DMLC's `TaskExecutor` primarily runs supporting tasks such as monitoring consumers; to ensure capacity for callbacks, focus on the **RabbitMQ client-side executor**.

| Criterion | SMLC | DMLC |
|---|---|---|
| Thread running listener logic | Container's `TaskExecutor` thread | RabbitMQ Java client's dispatch thread |
| Primary consumer config | `concurrentConsumers`, `maxConcurrentConsumers` | `consumersPerQueue` |
| Concurrency scaling | Activity-based scale-up/down when min/max configured | Primarily sets consumers per queue; different mechanism from SMLC |
| Effect of undersized container `TaskExecutor` | Listener invokers may lack threads to run | Increasing container pool cannot be assumed to boost callback throughput directly |
| Effect of undersized client dispatch executor | Delivery into the container can slow down | Business handlers suffer directly |
| When suitable? | Common default, easy to reason about listener workers and concurrency | Want a simpler callback path, with careful management of client threads |

The containers also differ in runtime queue updates, consumer recovery behavior, and supporting properties. This article focuses specifically on **executors/concurrency**; when switching container types, check the documentation for your version and all related listener properties.

## 4. SMLC: TaskExecutor Actually Runs the Listener

With SMLC, the RabbitMQ Java client's callback pushes deliveries through an internal queue. SMLC's listener invoker runs on `TaskExecutor`, pulls deliveries, and invokes the business method.

~~~mermaid
flowchart LR
    NET["RabbitMQ client<br/>delivery callback"] --> DISPATCH["Client dispatch<br/>executor"]
    DISPATCH --> BUFFER["SMLC internal queue"]
    BUFFER --> WORKERS["SMLC TaskExecutor<br/>listener invokers"]
    WORKERS --> L["@RabbitListener"]
    L --> DOWN["DB / downstream"]
~~~

If `concurrentConsumers = 4`, the container needs capacity to run **four listener invokers**. When `maxConcurrentConsumers = 8`, it can scale up to **eight consumer workers** given activity conditions and other bounds. A fixed thread pool allowing only two invokers cannot satisfy expectations of four or eight consumers.

### 4.1. Meaning of SMLC Attributes

| Attribute | Role | Risk if misunderstood |
|---|---|---|
| `concurrentConsumers` | Baseline consumer count for SMLC | Setting higher than thread pool/downstream capacity |
| `maxConcurrentConsumers` | Upper bound for consumers under dynamic scaling | Assuming the container always runs at max |
| `prefetchCount` | Limit of unacked deliveries per consumer QoS | Too high holds many unacked messages |
| `taskExecutor` | Runs listener invokers | Small pool prevents workers from starting/running in time |
| `receiveTimeout` | Participates in container message wait cycles | Not a timeout for the entire business handler |
| `batchSize` and batch settings | Affects receive/ack/batch cycles depending on container | Not the number of parallel processing threads |

`maxConcurrentConsumers` is **not a target** the container jumps to immediately. SMLC evaluates active/idle intervals before adding or removing consumers; scaling speed also depends on triggers and minimum intervals between changes.

For example, a min 4/max 8 setup where traffic only sends occasional bursts may hover around 4 consumers. If fast response to backlog growth is required, measure whether dynamic scaling keeps up with your load cadence rather than just reading `maxConcurrentConsumers`.

### 4.2. Why Default Containers Run Without Configuring a Pool

Spring AMQP provides default executors suitable for listeners in certain configurations. However, defaults make no promises about **thread budgets**, queueing behavior, or production shutdown. As containers/replicas grow, using a managed and instrumented `ThreadPoolTaskExecutor` makes real processing thread counts transparent.

Do not blindly funnel every listener into one shared pool if they have different priorities; slow blocking email tasks can starve payment tasks when sharing a pool.

## 5. DMLC: Listeners Run on RabbitMQ Client Threads

With DMLC, listeners are invoked **directly** on the RabbitMQ Java client's dispatch thread. Thus:

~~~mermaid
flowchart LR
    BROKER["RabbitMQ broker"] --> CLIENT["RabbitMQ Java client<br/>dispatch executor"]
    CLIENT --> DMLC["DirectMessageListenerContainer"]
    DMLC --> METHOD["@RabbitListener<br/>runs on client thread"]
    SUPPORT["DMLC TaskExecutor"] -.->|"Support / monitor tasks"| DMLC
~~~

If you raise DMLC's `taskExecutor` from 4 to 32 while the **client executor** still lacks dispatch capacity, the listener remains bottlenecked. Adjust the executor used by the RabbitMQ client / connection factory and allocate enough threads for **all consumers across connections sharing that executor**.

### 5.1. consumersPerQueue Is Not concurrentConsumers

Example of a DMLC subscribing to two queues:

~~~text
queues = ["orders.created.q", "orders.cancelled.q"]
consumersPerQueue = 3

Projected consumer subscriptions:
  3 consumers on orders.created.q
  3 consumers on orders.cancelled.q
  = 6 consumers for one container instance
~~~

In SMLC, `concurrentConsumers` sets the container's consumer worker count; one worker can subscribe to all configured queues. Therefore, **do not apply DMLC's formula directly to SMLC**.

### 5.2. Blocking Handlers on Client Threads

If a DMLC handler calls an external API and waits 10 seconds, the dispatch thread invoking the handler is tied up for that duration. That is not a reason to carelessly fire `CompletableFuture.runAsync(...)` and return right away: in AUTO ack mode, the container may treat the listener as finished before the async work completes.

For asynchronous processing, use async listener capabilities supported by the framework with **version-compatible acknowledgement/error handling**, or design a controlled worker/container flow. Never offload work ad-hoc while assuming the same reliability guarantees as a synchronous listener.

## 6. ThreadPoolTaskExecutor: How Core, Max, and queueCapacity Interact

In Spring, `ThreadPoolTaskExecutor` is the standard choice for managing SMLC pools.

Suppose you configure:

~~~java
ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
executor.setCorePoolSize(4);
executor.setMaxPoolSize(8);
executor.setQueueCapacity(100);
executor.setThreadNamePrefix("amqp-worker-");
~~~

Many developers assume this allows 8 tasks to run immediately when 8 listeners start. Yet the underlying `ThreadPoolExecutor` typically expands as follows:

1. Create threads up to `corePoolSize = 4` as tasks are submitted.
2. Once core threads are busy, **enqueue tasks** while queue space remains.
3. Only when the queue cannot accept more does the pool grow toward `maxPoolSize = 8`.
4. Once max is reached and the queue is full, tasks are handled by the rejection policy.

With `queueCapacity = 100`, a new listener invoker can sit **queued** instead of getting a thread to run, preventing dynamic consumers from working as expected. Design queue capacity for **long-running listener invokers**, unlike executors meant for short tasks.

| Setting | Meaning | Usage tip |
|---|---|---|
| `corePoolSize` | Baseline thread count | At least enough for listener invokers expected to run steadily |
| `maxPoolSize` | Max threads when expanding | Balanced with max consumers and any other tasks sharing the pool |
| `queueCapacity = 0` | Direct handoff without buffering in executor queue | Appropriate when the pool should scale up to max to run invokers |
| `queueCapacity > 0` | Queues waiting tasks before scaling past core | Good for short tasks; use caution with long-lived listener invokers |
| `threadNamePrefix` | Names threads | Helpful for inspecting thread dumps and logs |
| Rejection policy | When threads and queue capacity are exhausted | Do not ignore consumer start/restart failures caused by rejections |

`queueCapacity=0` does not mean unlimited concurrency: once the pool hits `maxPoolSize`, new tasks can still be rejected. Never turn a thread shortage into a silent stall by setting an unbounded queue.

**Remember:** since SMLC listener invokers hold threads for the consumer's lifetime, a shared pool must have enough threads for the **combined invoker demand of all containers sharing it**, not just a single listener.

## 7. Spring Boot Example: Dedicated TaskExecutor for SMLC

Suppose a Spring Boot app uses `spring-boot-starter-amqp`. We create a dedicated listener factory for order processing, retaining Boot defaults via the configurer before overriding specific fields. The example below illustrates implementation on Spring Boot 3.x versions supporting this API; verify imports and setters against your project version.

~~~java
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.boot.autoconfigure.amqp.SimpleRabbitListenerContainerFactoryConfigurer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
public class OrderWorkerConfiguration {

    @Bean
    ThreadPoolTaskExecutor orderListenerExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(0);
        executor.setThreadNamePrefix("orders-listener-");
        // Spring initializes/destroys the bean automatically; no need to call initialize() twice.
        return executor;
    }

    @Bean
    SimpleRabbitListenerContainerFactory ordersListenerFactory(
            SimpleRabbitListenerContainerFactoryConfigurer configurer,
            ConnectionFactory connectionFactory,
            @Qualifier("orderListenerExecutor")
            ThreadPoolTaskExecutor executor) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();

        configurer.configure(factory, connectionFactory);
        factory.setTaskExecutor(executor);
        factory.setConcurrentConsumers(4);
        factory.setMaxConcurrentConsumers(8);
        factory.setPrefetchCount(20);
        return factory;
    }
}
~~~

Create the listener:

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderCreatedWorker {

    @RabbitListener(
        id = "orders-created-worker",
        queues = "orders.created.q",
        containerFactory = "ordersListenerFactory")
    public void consume(String body) {
        // Synchronous processing example: this thread is held until method returns.
        // Verify idempotency, DB/API timeouts, and exception handling.
        System.out.printf("thread=%s, payload=%s%n",
                Thread.currentThread().getName(), body);
    }
}
~~~

Limitations of this example:

- Queue `orders.created.q` and its binding must exist; listener code **does not declare** them when using plain `queues`.
- `String` is used to keep focus on concurrency. For JSON DTO messages, configure a `MessageConverter` matching the producer.
- `SimpleRabbitListenerContainerFactoryConfigurer` preserves supported Boot settings, while setters called **after** `configure` override those values. Check retries, converters, observation, ACK mode, and transactions.
- `core=4`, `max=8`, `queueCapacity=0` match the example's min/max consumers; **they are not universal optimums**.
- Logging the body is illustrative only; avoid logging sensitive payloads in production.

### When Configuring via application.yml

If using Spring Boot's default listener factory instead of a custom one:

~~~yaml
spring:
  rabbitmq:
    listener:
      type: simple
      simple:
        concurrency: 4
        max-concurrency: 8
        prefetch: 20
~~~

These properties configure the **default** Boot-created listener in supported versions. They do not automatically attach a custom `ThreadPoolTaskExecutor` to custom factories you declare. Also, if you override concurrency in code, that code setting can win over Boot properties.

Choose **one clear source of configuration** per listener: Boot defaults, named factory, or annotation override. Avoid bumping values in YAML when the app actually binds to a separate custom factory.

## 8. DMLC Example and Provisioning the Client Executor

With DMLC, you can create a dedicated listener factory:

~~~java
import org.springframework.amqp.rabbit.config.DirectRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.boot.autoconfigure.amqp.DirectRabbitListenerContainerFactoryConfigurer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AuditListenerConfiguration {

    @Bean
    DirectRabbitListenerContainerFactory auditDirectFactory(
            DirectRabbitListenerContainerFactoryConfigurer configurer,
            ConnectionFactory connectionFactory) {

        DirectRabbitListenerContainerFactory factory =
                new DirectRabbitListenerContainerFactory();
        configurer.configure(factory, connectionFactory);
        factory.setConsumersPerQueue(2);
        factory.setPrefetchCount(10);
        return factory;
    }
}
~~~

Listener:

~~~java
@RabbitListener(
    id = "audit-direct-worker",
    queues = "orders.audit.q",
    containerFactory = "auditDirectFactory")
public void audit(String payload) {
    // DMLC invokes the listener on a RabbitMQ client dispatch thread.
}
~~~

If multiple DMLCs share one `CachingConnectionFactory`, sum total consumers and inspect the connection factory's **RabbitMQ Java client executor**, rather than only increasing each DMLC's `TaskExecutor`.

At the API level, Spring AMQP lets you configure the client executor on the connection factory (e.g., `CachingConnectionFactory.setExecutor(...)` depending on version). If constructing `CachingConnectionFactory` manually, preserve host, TLS, virtual host, credentials, publisher confirms/returns, lifecycle, and recovery settings that Spring Boot normally auto-configures. Never replace the entire production connection factory just to tweak an executor without auditing those parts.

A default Boot config for DMLC might look like:

~~~yaml
spring:
  rabbitmq:
    listener:
      type: direct
      direct:
        consumers-per-queue: 2
        prefetch: 10
~~~

Property names may differ across Spring Boot branches; check the application properties reference for your exact version. Never configure both `simple` and `direct` assuming both apply to every listener.

## 9. @RabbitListener(concurrency): Endpoint-Level Override

Besides factories, some Spring AMQP versions support setting `concurrency` directly on the annotation:

~~~java
@RabbitListener(
    queues = "orders.created.q",
    containerFactory = "ordersListenerFactory",
    concurrency = "4-8")
public void process(String body) {
    // ...
}
~~~

With SMLC, `"4-8"` denotes a min–max consumer range per container syntax. With DMLC, the right value is normally an integer specifying **consumers per queue**; do not mechanically copy SMLC range syntax.

**Note:** Annotations can override container factory concurrency; when verifying YAML changes, check whether an annotation pins a different value. Also, never assume `concurrency="8"` means eight handlers are always **busy processing**, as consumers may be idle.

## 10. Concurrency Limits: Account for Prefetch Too

Worker count sets **active processing** concurrency, while `prefetch` lets the broker push messages ahead before they are ACKed. Suppose a listener has:

~~~text
Replicas: 3
Consumers per replica: 4
Prefetch per consumer: 20

Projected consumers: 3 x 4 = 12
Deliveries potentially unacked:
       3 x 4 x 20 = 240
~~~

The number **240** is a conditional estimate of total unacknowledged deliveries, not 240 business methods executing simultaneously. For a synchronous listener handling one message at a time, concurrent business invocations stay closer to **12 consumers**, assuming each consumer has thread/callback capacity and no downstream bottleneck.

~~~mermaid
flowchart TD
    Q["Queue backlog"] --> A["Replica A<br/>4 consumers × prefetch 20"]
    Q --> B["Replica B<br/>4 consumers × prefetch 20"]
    Q --> C["Replica C<br/>4 consumers × prefetch 20"]
    A --> UA["Up to ~80 unacked"]
    B --> UB["Up to ~80 unacked"]
    C --> UC["Up to ~80 unacked"]
    UA --> DB["DB pool / downstream"]
    UB --> DB
    UC --> DB
~~~

These numbers shift with queue type, QoS semantics, manual/auto ACK, batching, queues per container, consumer restarts, and broker limits. Under `AcknowledgeMode.NONE` (broker auto-ack), the unacked metric behaves differently from confirmed manual/auto ACK modes.

### 10.1. Why Excessively High Prefetch Causes Imbalance

If consumer A buffers a large pile of unacked deliveries, a newly started consumer B may see few messages available even while B sits idle. For slow messages, a smaller `prefetch` improves fairness and cuts memory/locked work. High prefetch sometimes improves throughput for tiny fast messages by reducing round-trips, but must be verified on real workloads.

There is no single optimal prefetch value for all applications. Start with an observable baseline (e.g., 10–20 for moderately slow tasks), measure throughput, latency, ready/unacked, and memory, then tune.

### 10.2. Resource Budget Formulas

For synchronous listeners processing one message per consumer:

~~~text
Max business concurrency to budget
  ≈ replicas x max consumers / replica

Potential unacked delivery budget
  ≈ total consumers x prefetch / consumer

Effective throughput ceiling
  <= minimum of consumer execution capacity,
     DB pool/downstream concurrency,
     CPU/memory, and broker/network capacity.
~~~

If the DB connection pool has only 10 connections while 24 consumers can query the DB, threads will queue for connections. Raising `maxConcurrentConsumers` then adds contention without raising throughput.

**Never substitute prefetch for concurrency.** Prefetch 100 does not make a synchronous listener process 100 messages at once; it primarily lets the broker push more unacked messages ahead.

## 11. SMLC Dynamic Scaling: Min, Max, and Reaction Lag

SMLC does not necessarily scale the instant a queue gets a burst. With a min/max range, it evaluates receive cycles to classify consumers as **active** or **idle**, gated by minimum intervals between consumer starts and stops.

| Property group | Effect | Caveat |
|---|---|---|
| `concurrentConsumers` | Baseline floor | Must have enough threads |
| `maxConcurrentConsumers` | Upper ceiling | Not guaranteed immediately |
| `consecutiveActiveTrigger` | Consecutive active cycles required before considering scale-up | Short bursts may not trigger |
| `startConsumerMinInterval` | Minimum interval between adding consumers | Unsuited if expecting instant spike reaction |
| `consecutiveIdleTrigger` | Consecutive idle cycles required before considering scale-down | Does not shrink immediately when traffic stops |
| `stopConsumerMinInterval` | Minimum interval between removing consumers | May keep threads alive for a while |

Exact defaults and scaling conditions depend on Spring AMQP version. Never tweak every trigger simultaneously just because backlog grows. Distinguish **slow scale-up** from **slow business handlers** and **thread pool exhaustion**.

For spiky workloads, setting min closer to typical demand or pre-provisioning capacity can cut cold-start lag. However, keeping many idle consumers also consumes channels and broker resources.

## 12. Do Not Arbitrarily Offload Async Tasks off the Listener Thread

A common anti-pattern:

~~~java
@RabbitListener(queues = "payments.commands.q")
public void handle(String payload) {
    businessExecutor.execute(() -> chargePayment(payload));
    // Method returns before chargePayment finishes.
}
~~~

With `AcknowledgeMode.AUTO`, the container treats the handler as succeeded when the **method returns normally**, allowing it to ACK the delivery before `chargePayment` completes. If the async task throws an exception later, RabbitMQ is unaware and will not redeliver that message.

The right approach depends on the use case:

1. Keep business work synchronous inside the listener and size consumer concurrency, executors, and timeouts appropriately.
2. If an async listener is needed, use return types/ACK handling **supported in your Spring AMQP version**, verifying exception propagation and manual acknowledgements.
3. If handing a long job off to another worker system, establish a **durable handoff boundary**; never ACK a message before the job is durably persisted with recovery.

Never mix an application background thread pool into a listener and assume enlarging that pool scales RabbitMQ consumers. Those are two distinct concurrency layers requiring an explicit acknowledgement contract.

## 13. Ack, Retry, DLQ, and Concurrency Impact

Raising concurrency does not fix data-processing errors; it can make errors happen faster when retries/requeues are unbounded.

~~~mermaid
flowchart TD
    Q["Queue"] --> C["Listener consumer"]
    C --> H["@RabbitListener processing"]
    H -->|"Success"| A["Ack delivery"]
    H -->|"Transient error"| RET["Policy-based retry/backoff"]
    H -->|"Permanent error"| DL["Reject / dead-letter when configured"]
    RET -->|"Limit reached"| DL
    RET -->|"Retry"| H
~~~

| Mechanism | Impact on concurrency limits |
|---|---|
| `AcknowledgeMode.AUTO` | Container ACKs after handler finishes; failures pass through error handler |
| `AcknowledgeMode.MANUAL` | Missing ACK/NACK keeps messages unacked and consumes prefetch credit |
| Retrying synchronously in listener thread | Keeps worker busy, reducing capacity for new messages |
| Delayed retry via queues/DLX | Frees original worker, while creating extra message lifecycles |
| Unbounded `defaultRequeueRejected=true` | Can cause poison-message loops burning CPU/consumers |
| Idempotency | Limits damage when disconnects/retries cause duplicate deliveries |

Suppose a permanently invalid message loops on requeue: raising concurrency to 20 lets many consumers thrash on failing messages/other work simultaneously, causing log storms and DB strain. **Classify errors**, bound retries, and set up clear DLQ/quarantine paths before scaling consumers.

**Do not confuse publisher confirm with consumer ack:** publisher confirm reports broker handling of a publish; consumer ack reports delivery status at the listener. Enlarging thread pools does not guarantee either confirmation.

## 14. Monitor Metrics to Find the Real Limit

A useful dashboard correlates multiple signals:

| Metric / observation | Interpretation | Investigation direction |
|---|---|---|
| `messages_ready` | Undelivered messages waiting in queue | Producer > consumer or insufficient consumer capacity |
| `messages_unacknowledged` | Delivered messages awaiting ACK | Slow handler, high prefetch, missing manual ACK, network |
| Consumer count | Broker-visible consumer subscriptions | Do active consumers match config? |
| Active thread count | Running threads in executor | Hitting core/max or failing to scale as expected? |
| Executor queue depth | Tasks waiting in pool queue | Is pool `queueCapacity` masking a worker shortage? |
| Rejected tasks | Tasks refused because executor is full | Risk of consumers failing to start or tasks dropped |
| Handler latency p50/p95/p99 | Single-message processing time | Downstream bottlenecks and tail latency |
| Broker connection/channel count | Network/AMQP resources | Channel cache, checkout limits, multiple replicas |
| Consumer error/retry/DLQ rate | Processing reliability | Poison messages and retry policies |
| CPU, memory, DB pool utilization | Real system capacity | Never scale consumers past downstream capacity |

Quick diagnostic examples:

- **Ready rising, unacked low, active threads low:** too few consumers, broken routing/consumer registration, or config bottleneck.
- **Ready rising, unacked near `consumer × prefetch`, threads busy:** business logic or downstream dependency is bottlenecked.
- **Consumer count below expected, executor rejecting tasks:** investigate `TaskExecutor` and consumer startup lifecycle.
- **Many threads yet flat throughput:** measure DB pool, CPU, I/O waits, and lock contention before adding more.

Never conclude from a single metric. For instance, an empty Ready queue does not prove listeners are healthy if messages were prefetched and sit stalled in unacked state.

### 14.1. Name Threads Purposefully

~~~text
orders-listener-1
orders-listener-2
orders-listener-3
rabbit-client-1
rabbit-client-2
~~~

Thread names show whether a stack trace belongs to an SMLC invoker or a RabbitMQ Java client callback. If multiple factories share a prefix, include business domain/role. Never put passwords or personal data in thread names.

### 14.2. Observing Actual Containers

Spring AMQP provides `RabbitListenerEndpointRegistry` to manage annotation-registered listener containers. Look up containers by `@RabbitListener`'s `id` and inspect state and container-specific APIs. Example:

~~~java
import org.springframework.amqp.rabbit.config.RabbitListenerEndpointRegistry;
import org.springframework.amqp.rabbit.listener.MessageListenerContainer;
import org.springframework.stereotype.Component;

@Component
public class ListenerInspector {
    private final RabbitListenerEndpointRegistry registry;

    public ListenerInspector(RabbitListenerEndpointRegistry registry) {
        this.registry = registry;
    }

    public boolean isRunning(String listenerId) {
        MessageListenerContainer container =
                registry.getListenerContainer(listenerId);
        return container != null && container.isRunning();
    }
}
~~~

`isRunning()` only tells you the container is in an active state; it **does not prove** messages are succeeding. Also inspect broker consumer count, errors, latency, and business outcomes. Never stop or mutate containers in production casually just to check stats.

## 15. Hands-On Lab: Measuring Concurrency Layer by Layer

### 15.1. Preparing Test Topology

Create a dedicated test queue `jobs.work.q` bound from direct exchange `jobs.work.x` with key `job.created`. Ensure no other consumers compete during the test.

~~~java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class JobsTopology {
    @Bean
    DirectExchange jobsExchange() {
        return new DirectExchange("jobs.work.x", true, false);
    }

    @Bean
    Queue jobsQueue() {
        return QueueBuilder.durable("jobs.work.q").build();
    }

    @Bean
    Binding jobsBinding(Queue jobsQueue, DirectExchange jobsExchange) {
        return BindingBuilder.bind(jobsQueue)
                .to(jobsExchange)
                .with("job.created");
    }
}
~~~

### 15.2. Producer Sending a Burst with Unique IDs

~~~java
import org.springframework.amqp.rabbit.core.RabbitTemplate;

public void publishJobs(RabbitTemplate rabbitTemplate) {
    for (int i = 1; i <= 200; i++) {
        rabbitTemplate.convertAndSend(
                "jobs.work.x", "job.created", "job-" + i);
    }
}
~~~

This snippet simulates a burst; `convertAndSend` alone does not prove the broker confirmed every publish. For exact verification, enable publisher confirms/returns and validate routing. In tests, record publish outcomes so unroutable messages are not mistaken for low concurrency.

### 15.3. Listener Recording Actual Parallelism

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class JobsWorker {
    private final AtomicInteger active = new AtomicInteger();
    private final AtomicInteger maxSeen = new AtomicInteger();

    @RabbitListener(
        id = "jobs-worker",
        queues = "jobs.work.q",
        containerFactory = "ordersListenerFactory")
    public void onJob(String body) throws InterruptedException {
        int running = active.incrementAndGet();
        maxSeen.accumulateAndGet(running, Math::max);
        try {
            // Simulate slow I/O in test environment only.
            Thread.sleep(200);
            System.out.printf(
                    "%s handled %s, active=%d, maxSeen=%d%n",
                    Thread.currentThread().getName(),
                    body, running, maxSeen.get());
        } finally {
            active.decrementAndGet();
        }
    }
}
~~~

In this example, `ordersListenerFactory` from section 7 is reused to demonstrate SMLC mechanics. Real applications should create a dedicated `jobsListenerFactory` to avoid sharing unrelated business config.

`Thread.sleep(200)` only makes concurrency visible in the lab, **not a load-handling technique**. If real jobs take 200 ms and can run in parallel, more consumers can boost throughput until hitting thread/DB/network limits. `maxSeen` measures **concurrent handlers within one JVM instance**; with 3 replicas, observe aggregate system behavior.

### 15.4. Test Runs

| Run | Container | Executor | Prefetch | What to measure |
|---|---|---|---|---|
| A | SMLC min=max=1 | Pool sized for 1 | 1 | Baseline throughput and latency |
| B | SMLC min=max=4 | Pool sized for 4 | 10 | `maxSeen` reaches near 4 under backlog |
| C | SMLC min=4/max=8 | Pool core 4/max 8, queue capacity 0 | 20 | Whether dynamic scaling reaches 8 |
| D | SMLC max=8 | Pool core 2/max 2 | 20 | Thread shortage vs. expected consumers |
| E | DMLC consumersPerQueue=2 | Sufficient client executor | 10 | Callback thread names and throughput |
| F | DMLC consumersPerQueue=4 | Only raise container TaskExecutor | 10 | Whether client executor remains the bottleneck |

Do not run all test variants concurrently on the same queue, as competing consumers will skew measurements. Before each run, drain the test queue or use distinct event IDs and compare published, processed, failed, and unacked counts. When testing with `AcknowledgeMode.AUTO`, exceptions pass through the container error handler; configure retry/DLQ clearly to avoid infinite loops.

## 16. Common Pitfalls and How to Fix Them

| Symptom | Likely cause to check | Resolution |
|---|---|---|
| SMLC min is 8 yet only a few listener threads run | Executor core/max/queue capacity mismatch | Inspect active pool, queued/rejected tasks |
| Raising `maxConcurrentConsumers` doesn't raise throughput | Scaling not triggered or downstream saturated | Check active/idle triggers, DB pool, latency |
| DMLC runs slowly despite enlarging container TaskExecutor | Business callbacks run on client threads | Inspect RabbitMQ client executor and blocking logic |
| Queue ready climbs, unacked high | Large prefetch, slow handler, missing ACK | Measure handler latency, QoS, and ACK policy |
| Many consumers yet only one DB connection busy | Threads blocked on locks or tiny downstream pool | Inspect thread dumps, DB pool metrics, transactions |
| `@RabbitListener(concurrency)` ignores YAML | Annotation/custom factory overrides Boot defaults | Identify effective factory and config precedence |
| Channel checkout timeout as concurrency grows | Channel cache cap with positive checkout timeout | Sum needed channels, tune pool/connections properly |
| Messages reprocessed after reconnect | Unacked deliveries were redelivered | Use event IDs and idempotent consumers |
| Async task fails yet message was ACKed | Listener returned before background task finished | Use official async listener/ACK strategy or run synchronously |
| Unbounded retries spike CPU | Poison-message loop / endless requeue | Configure bounded retries, dead-letter/quarantine |

### Do Not Confuse Executor Timeouts with Connection Timeouts

`AmqpTimeoutException` when acquiring a channel may come from **channel checkout**, whereas an executor's `TaskRejectedException` comes from **pool thread and queue exhaustion**. `connection-timeout` governs socket setup to RabbitMQ; listener container `receive-timeout` governs delivery wait cycles. Read the stack trace to pinpoint the failing wait instead of raising every timeout blindly.

## 17. Exercises with Guided Solutions

### Exercise 1 — Pool Fails to Expand

An SMLC has min 4/max 8, yet `ThreadPoolTaskExecutor` has core 4/max 8/queueCapacity 100. Why might you see only 4 threads even when consumers need to scale?

**Hint:** the executor queues new invoker tasks while core threads are busy before spawning additional threads. For long-lived invokers, consider `queueCapacity=0` and ensure pool size covers max consumers, while also verifying whether dynamic scaling actually triggered.

### Exercise 2 — Does Prefetch Create Concurrency?

A synchronous listener has 2 consumers and prefetch 100. Are 200 `@RabbitListener` invocations guaranteed to run in parallel?

**Answer:** no. Concurrent handlers stay close to the active consumer count (around 2), while prefetch allows up to 200 deliveries to sit unacknowledged.

### Exercise 3 — SMLC and DMLC Use Different Executors

Why can enlarging SMLC's pool help listener invokers run, whereas enlarging DMLC's `TaskExecutor` may not increase handler concurrency?

**Hint:** SMLC invokes listeners from the container's task executor, while DMLC invokes them directly from RabbitMQ client dispatch threads. Check the executor matching the container's architecture.

### Exercise 4 — Consumers per Queue

A DMLC subscribes to 3 queues with `consumersPerQueue=2`. How many consumer subscriptions are expected in one instance?

**Answer:** roughly 6 subscriptions if all 3 queues exist and register successfully. Never apply this formula to assume SMLC `concurrentConsumers=2` spawns 6 invoker threads.

### Exercise 5 — Database Limit

With 4 replicas, 8 consumers each, and a system-wide DB pool handling only 12 concurrent queries effectively, should you raise consumers to 64 per replica?

**Hint:** do not blindly add consumers; first measure DB waits, throughput, latency, and query capacity. Enforce a downstream-compatible concurrency/backpressure budget rather than letting threads pile up waiting.

### Exercise 6 — Premature Async ACK

A listener receives a payment command, submits work to an `ExecutorService`, and returns. Under `AcknowledgeMode.AUTO`, what can go wrong?

**Answer:** the container can ACK as soon as the listener returns, before the payment task actually finishes. If the task fails, the broker will not retry an already-ACKed delivery. Manage completion/ACK properly or process synchronously.

### Exercise 7 — Slow Scaling

SMLC is configured with min 2/max 10, the queue gets a 100-message burst, yet consumer count stays at 2 and the burst drains quickly. Is this a bug?

**Hint:** not necessarily. SMLC's scaling inspects active/idle cycles and minimum intervals. Short bursts can finish before scale-up conditions trigger; measure processing duration and adjust baseline concurrency if needed.

### Exercise 8 — Unacked and Retries

A DMLC has 5 consumers with prefetch 50; the broker shows ~250 unacked yet throughput is low. List at least four hypotheses.

**Hint:** blocking business handlers, client executor lacking threads, saturated DB pool, forgotten manual ACKs, long synchronous retries holding callbacks, or network/broker flow control. Large prefetch does not guarantee many handlers are executing.

## 18. Pre-Production Checklist

- [ ] Confirm whether listeners use `SimpleMessageListenerContainer` or `DirectMessageListenerContainer`, along with Spring Boot/Spring AMQP versions.
- [ ] Identify the exact **executor running business handlers**; do not confuse SMLC's `TaskExecutor` with DMLC's RabbitMQ client dispatch executor.
- [ ] For SMLC, allocate enough threads for min/max consumers and **combined demand across all containers sharing the pool**.
- [ ] Understand `corePoolSize`, `maxPoolSize`, `queueCapacity`, and rejection policies; never let long-lived invokers sit queued instead of running.
- [ ] For DMLC, compute consumer subscriptions as queues × `consumersPerQueue` and verify RabbitMQ client executor capacity.
- [ ] Sum concurrency across **all replicas**, not just per-JVM configuration.
- [ ] Set `prefetch` according to processing duration, memory, and fairness; budget unacked deliveries.
- [ ] Align with DB connection pools, HTTP client pools, CPU, memory, and broker limits.
- [ ] Distinguish Boot application properties, factory customizations, and `@RabbitListener(concurrency)` overrides.
- [ ] Implement error handling/retries/DLX and idempotency; never raise consumers to mask poison-message loops.
- [ ] Never offload business work and ACK early; use verified async listener semantics when required.
- [ ] Monitor queue ready/unacked, consumer counts, active threads, executor queue/rejections, p95 latency, errors, and DLQ.
- [ ] Test traffic bursts, steady load, slow DBs, pool exhaustion, broker restarts, reconnects, rolling deployments, and graceful shutdown.
- [ ] Record metrics before and after every change; never alter concurrency, prefetch, and timeouts all at once without measuring.

## 19. References

Prioritize documentation matching your **running Spring AMQP and Spring Boot versions**:

- [Spring AMQP Reference — Listener Concurrency](https://docs.spring.io/spring-amqp/reference/amqp/listener-concurrency.html): `concurrentConsumers`, `maxConcurrentConsumers`, `consumersPerQueue`, and dynamic scaling.
- [Spring AMQP Reference — Threading and Asynchronous Consumers](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/threading.html): threading differences between SMLC and DMLC.
- [Spring AMQP Reference — Listener Container Attributes](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): `prefetchCount`, ACK, task executor, and container settings.
- [Spring AMQP Reference — Connections and Resource Management](https://docs.spring.io/spring-amqp/reference/amqp/connections.html): connections, channel cache, and client executor.
- [Spring Boot Reference — AMQP](https://docs.spring.io/spring-boot/reference/messaging/amqp.html): auto-configuration, listener container factories, and properties.
- [Spring Framework — ThreadPoolTaskExecutor](https://docs.spring.io/spring-framework/reference/integration/scheduling.html): thread pools, core/max/queue capacity, and lifecycle.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): QoS/prefetch semantics.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): consumer subscriptions, deliveries, acknowledgements, and operational limits.

**Key takeaway:** `TaskExecutor` is not a universal "speed-up" knob for every listener container. **SMLC** executes handlers on the container's executor, whereas **DMLC** invokes handlers on RabbitMQ client threads. Coordinate **consumer concurrency, pool sizing, `queueCapacity`, prefetch, and downstream capacity**, then measure from queue to business outcome. Only then will parallelism help Spring AMQP process messages faster without losing control of acknowledgements, retries, and system resources.

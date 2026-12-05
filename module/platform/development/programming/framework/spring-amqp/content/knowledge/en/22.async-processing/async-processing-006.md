# Managing Executors, Concurrent Work, and Resource Limits

> **Chapter:** Asynchronous Processing. **Context:** an application using **Spring AMQP** to send messages via `RabbitTemplate` and receive messages via `@RabbitListener` from RabbitMQ. This lesson focuses on controlling **execution threads, in-flight work count, unacknowledged message count, and downstream resources behind the consumer**, to keep the system from collapsing under traffic spikes.

## 1. Why Can an Asynchronous System Still Overload?

Suppose an order-processing service receives `order.created` events through an exchange, binding, and queue. Each event must call a payment API and then write to a database, taking 200 ms on average. Under normal load, the listener handles it smoothly. When a flash sale starts, producers send 1,000 messages/second; if consumers cannot keep up, messages pile up.

The danger is not just a longer queue:

- Too many **consumers/threads** can cause heavy CPU context switching and exhaust the DB connection pool.
- A **large prefetch** holds many messages in the *unacknowledged* state, consuming application memory and potentially reducing fairness across consumers.
- Unbounded thread creation or unlimited `CompletableFuture` scheduling causes queued tasks to spike even when very few tasks actually run.
- If `@RabbitListener` dispatches work to another executor and **returns immediately** under auto-ack mode, the broker can treat the message as successful before business work completes.
- If errors are continuously requeued immediately, the system can create a hot retry loop.

**Goal of resource management:** choose how much work each instance can safely complete, keep excess work inside RabbitMQ (or at a controlled ingress layer), and preserve accurate ack/retry semantics.

```mermaid
flowchart LR
    P[Producer<br/>RabbitTemplate] --> E[Exchange]
    E -->|Binding| Q[Queue: ready]
    Q -->|prefetch| C[Consumer<br/>unacknowledged]
    C --> L[Listener / business work]
    L --> D[DB / HTTP / Redis]
    L -->|ack after success| Q
    L -->|error| R[Retry / DLQ]
```

## 2. Distinguishing Four Levels of Concurrency

| Component | What is bounded? | Configuration mechanism |
| --- | --- | --- |
| **RabbitMQ consumers** | Number of consumers receiving messages from a queue or group of queues | `concurrentConsumers`, `maxConcurrentConsumers`, `@RabbitListener(concurrency = ...)` or `consumersPerQueue` |
| **Prefetch / unacked** | Number of messages delivered by the broker without ack **per consumer** | `prefetchCount` / QoS |
| **Listener executor** | Threads running consumer/listener machinery, depending on container type | `taskExecutor` on the listener container factory |
| **Business executor** (if offloading) | Business tasks running concurrently and waiting in an internal queue | `ThreadPoolTaskExecutor` / explicit bounds such as `Semaphore` |

*Consumers*, *prefetch*, and *pool size* are related yet **not synonymous**. Increasing threads in an executor does not automatically increase consumer count; increasing prefetch also does not make a synchronous listener process more messages at the same instant.

### Two Container Types and Their Impact on Executors

Spring AMQP provides two common containers for AMQP 0-9-1:

| Property | `SimpleMessageListenerContainer` (SMLC) | `DirectMessageListenerContainer` (DMLC) |
| --- | --- | --- |
| Where listener is invoked | On a **consumer invoker** thread, run by `taskExecutor` | **Directly on a RabbitMQ Java client thread** |
| Concurrency config | `concurrentConsumers`, `maxConcurrentConsumers`; can scale up/down dynamically | `consumersPerQueue`; does not use SMLC-style auto-scaling |
| `taskExecutor` in container | Supplies threads for consumer invokers, usually long-lived | Used mainly for container monitoring tasks; not the listener execution pool |
| What to ensure | Pool has enough threads for the desired number of consumers | **Connection factory / RabbitMQ client** dispatcher pool has enough threads for actual concurrency |

With SMLC, one consumer requires one dedicated invoker thread. If `maxConcurrentConsumers=8` is configured while the executor allows at most 4 threads and is occupied by other consumers, the container may fail to start enough consumers and log startup timeout warnings. With DMLC, enlarging `container.setTaskExecutor(...)` **does not increase** the number of threads executing listeners.

Beyond the listener executor, `CachingConnectionFactory` also has a **RabbitMQ Java client** executor to dispatch deliveries. Avoid using a tiny pool for all containers or connections without accounting for active consumers.

> In this lesson, the primary configuration uses **SMLC** because it clearly illustrates the relationship between threads, consumers, and prefetch. Verify which container type you use before applying these numbers.

## 3. Calculating Work Bounds with Concurrency and Prefetch

Let:

- `C` = active consumers on **one instance** for the listener under consideration.
- `P` = prefetch per consumer.
- `R` = number of application replicas consuming from that queue.
- `T` = average processing time per message, in seconds.

When using delivery acknowledgements (ack), approximately:

```text
Max unacked messages per listener on one instance ≈ C × P
Max unacked messages across R replicas            ≈ R × C × P

Ideal synchronous throughput per instance         ≈ C / T  (messages/second)
```

These are **estimates for setting limits**, not throughput guarantees: memory, message size, DB/API bottlenecks, processing-time variance, retries, and distribution across consumers can all reduce real-world results. With a synchronous listener running per consumer, there are typically **at most about `C` business operations executing** concurrently, even though the broker has delivered up to `C × P` messages.

Example for one instance with `C=4`, `P=8`, `T=0.2 seconds`:

| Metric | Result | Meaning |
| --- | ---: | --- |
| Concurrent business work (sync listener) | Up to about 4 | Typically 1 message actively processed per consumer |
| Max unacked messages | About 32 | Includes in-process and prefetched waiting messages |
| Ideal single-instance throughput | 20 messages/sec | `4 / 0.2`, before overhead |
| Three replicas | 12 consumers; up to ~96 unacked | Scales with instance count |

If messages arrive steadily at 35 messages/sec while processing handles only 20 messages/sec, queue depth tends to grow by roughly **15 messages/sec** (assuming no other consumers). Raising `P` from 8 to 250 does not turn 4 worker threads into 250 threads.

**Memory estimate:** 4 consumers × prefetch 250 = 1,000 unacked messages. If each message has a ~200 KiB payload, payload bytes alone equal roughly 195 MiB, **not counting** objects, buffers, and decoding overhead. This is why prefetch must be lowered when messages are large or processing takes long.

Spring AMQP sets the default prefetch to **250 since version 2.0**, so configure a deliberate value rather than assuming each consumer receives only one message.

## 4. Designing a Bounded Synchronous Consumer

### 4.1. Choosing a Resource Budget

Suppose an instance serves both HTTP APIs and message processing, with a DB connection pool capped at 12 connections. We can start with **4 consumers** for orders, reserving the remaining connections for HTTP traffic, background jobs, and admin operations. Choose `prefetch=8` so there are enough waiting messages without hoarding too many in the JVM.

In the synchronous model, business processing runs directly inside the listener. **There is no need** to create a separate business executor when the handler already executes on the consumer thread. Dedicate a separate `ThreadPoolTaskExecutor` for SMLC so threads are easy to manage and do not contend with pools running other tasks.

### 4.2. Java Configuration for SMLC

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration(proxyBeanMethods = false)
public class OrdersConsumerConfiguration {

    @Bean("ordersConsumerExecutor")
    ThreadPoolTaskExecutor ordersConsumerExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(4);
        // Consumer invokers are long-running tasks:
        // do not queue up extra waiting consumer invokers in the executor queue.
        executor.setQueueCapacity(0);
        executor.setThreadNamePrefix("rabbit-orders-");
        return executor; // Spring manages bean initialize/shutdown.
    }

    @Bean("ordersListenerContainerFactory")
    SimpleRabbitListenerContainerFactory ordersListenerContainerFactory(
            ConnectionFactory connectionFactory,
            @Qualifier("ordersConsumerExecutor")
            ThreadPoolTaskExecutor executor) {

        SimpleRabbitListenerContainerFactory factory =
            new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setTaskExecutor(executor);
        factory.setConcurrentConsumers(4);
        factory.setMaxConcurrentConsumers(4);
        factory.setPrefetchCount(8);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        // If DLX exists, unhandled errors go to the DLQ;
        // avoid immediate requeue causing a hot loop.
        factory.setDefaultRequeueRejected(false);
        return factory;
    }
}
```

Note: `queueCapacity=0` on the **executor** means no internal task queue inside the executor; it does **not** cap RabbitMQ queue depth. With SMLC, four consumer invokers hold four threads long-term, so this configuration fits when the executor is dedicated to this specific listener. If other listeners/containers share the executor, count the **total consumer invokers**; otherwise, launching consumers can be rejected.

Why `corePoolSize=maxPoolSize=4`? With SMLC, the four consumer tasks are long-lived. Keeping a fixed pool makes thread counts predictable. If elastic scaling with load is needed, you can raise `maxConcurrentConsumers` and must raise the thread limit accordingly; merely raising the executor's `maxPoolSize` does not make the container spawn extra consumers on its own.

### 4.3. Minimal Topology and Listener

In the example, `orders.events` is a direct exchange whose routing key `created` targets queue `orders.jobs`; DLX `orders.dlx` routes failed messages to `orders.failed`.

```java
import org.springframework.amqp.core.*;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class OrdersTopology {
    @Bean
    DirectExchange ordersEvents() {
        return new DirectExchange("orders.events");
    }

    @Bean
    DirectExchange ordersDlx() {
        return new DirectExchange("orders.dlx");
    }

    @Bean
    Queue ordersJobs() {
        return QueueBuilder.durable("orders.jobs")
            .deadLetterExchange("orders.dlx")
            .deadLetterRoutingKey("orders.failed")
            .build();
    }

    @Bean
    Queue ordersFailed() {
        return QueueBuilder.durable("orders.failed").build();
    }

    @Bean
    Binding ordersBinding(
            @Qualifier("ordersJobs") Queue jobs,
            @Qualifier("ordersEvents") DirectExchange events) {
        return BindingBuilder.bind(jobs).to(events).with("created");
    }

    @Bean
    Binding failedBinding(
            @Qualifier("ordersFailed") Queue failed,
            @Qualifier("ordersDlx") DirectExchange dlx) {
        return BindingBuilder.bind(failed).to(dlx).with("orders.failed");
    }
}
```

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;
import org.springframework.stereotype.Service;

@Component
class OrdersListener {
    private final OrderService orderService;

    OrdersListener(OrderService orderService) {
        this.orderService = orderService;
    }

    @RabbitListener(
        id = "ordersListener",
        queues = "orders.jobs",
        containerFactory = "ordersListenerContainerFactory")
    public void onOrder(String orderId) {
        // Runs on an SMLC consumer invoker thread.
        // Returns only after business processing finishes.
        orderService.process(orderId);
    }
}

@Service
class OrdersPublisher {
    private final RabbitTemplate rabbitTemplate;

    OrdersPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publish(String orderId) {
        rabbitTemplate.convertAndSend("orders.events", "created", orderId);
    }
}
```

`OrderService` is an application-supplied business interface/class. With `AcknowledgeMode.AUTO`, the container **acks after the listener finishes normally**. If the listener throws an exception, the container applies its configured reject/requeue rule: here `defaultRequeueRejected=false`, so the broker dead-letters to `orders.failed` **if a valid DLX topology exists**; without a DLX, messages can be dropped. In production, use a bounded retry policy for transient errors alongside a DLQ for unrecoverable errors; do not use an infinite immediate-requeue rule.

The topology beans above are intended for new queues or queues with matching settings; do not redeclare arguments conflicting with an existing queue on the broker. Durability and publish confirmations from `RabbitTemplate` (publisher confirms) are separate from consumer acks.

## 5. When You Truly Need a Dedicated Business Executor

`@RabbitListener` is already an asynchronous way to receive messages: the broker pushes messages to the consumer, so `@Async` is not needed just to "make it async". However, certain long business tasks can be dispatched to **another pool**, such as when performing I/O while needing to free consumer threads early. When offloading, you must preserve the link between **business completion and ack**.

### Mistake: fire-and-forget causes premature ack

```java
// BAD EXAMPLE when container uses AcknowledgeMode.AUTO
@RabbitListener(queues = "orders.jobs")
public void onOrder(String orderId) {
    businessExecutor.execute(() -> orderService.process(orderId));
    // Method finishes: container may ack immediately,
    // while process(orderId) has not finished running.
}
```

If the JVM crashes after the listener returns yet before the task completes, the message may already be acked and **will not be redelivered**. Likewise, exceptions thrown inside the task do not automatically return to the listener to decide ack/retry.

### Proper approach: return `CompletableFuture` to ack on completion

Spring AMQP supports listeners returning `CompletableFuture<?>` or `Mono<?>`. With this form, `AcknowledgeMode.MANUAL` semantics must be used; the framework **settles when the async result completes**. Modern Spring AMQP versions auto-detect async return types and set MANUAL, though setting it explicitly in example configuration improves readability.

When switching **from the synchronous listener in section 4** to the async pattern, run only **one** of the two listeners on the same queue. In the factory bean, set `factory.setConcurrentConsumers(2)`, `factory.setMaxConcurrentConsumers(2)`, `factory.setPrefetchCount(8)`, and `factory.setAcknowledgeMode(AcknowledgeMode.MANUAL)`. SMLC's two consumer invokers continue using the already-declared `ordersConsumerExecutor`.

Create a business executor **distinct** from the consumer executor, with a bounded task queue:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import java.util.concurrent.ThreadPoolExecutor;

@Configuration(proxyBeanMethods = false)
class BusinessExecutorConfiguration {
    @Bean("ordersBusinessExecutor")
    ThreadPoolTaskExecutor ordersBusinessExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(12);
        executor.setThreadNamePrefix("orders-work-");
        executor.setRejectedExecutionHandler(
            new ThreadPoolExecutor.AbortPolicy());
        return executor;
    }
}
```

And update the listener:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.RejectedExecutionException;
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.stereotype.Component;

@Component
class AsyncOrdersListener {
    private final OrderService orderService;
    private final ThreadPoolTaskExecutor businessExecutor;

    AsyncOrdersListener(
            OrderService orderService,
            @Qualifier("ordersBusinessExecutor")
            ThreadPoolTaskExecutor businessExecutor) {
        this.orderService = orderService;
        this.businessExecutor = businessExecutor;
    }

    @RabbitListener(
        id = "asyncOrdersListener",
        queues = "orders.jobs",
        containerFactory = "ordersListenerContainerFactory")
    public CompletableFuture<Void> onOrder(String orderId) {
        try {
            // Future completes only after business work finishes.
            return CompletableFuture.runAsync(
                () -> orderService.process(orderId),
                businessExecutor);
        } catch (RejectedExecutionException saturated) {
            // Must return a failed Future even when unable to schedule.
            // This example routes overload to the DLQ for controlled handling/replay.
            return CompletableFuture.failedFuture(
                new AmqpRejectAndDontRequeueException(
                    "Business executor is saturated", saturated));
        }
    }
}
```

In this example:

1. SMLC has **2 consumers**, `prefetch=8` ⇒ roughly **16 max unacked messages** on the instance for this listener.
2. The business executor has **4 running threads** and **12 task queue slots** ⇒ at most about **16 accepted tasks** from the listener, when the pool is not shared with other tasks.
3. Future succeeds ⇒ framework acks; Future fails ⇒ framework rejects/nacks according to exception type, requeue settings, and error handler. `AmqpRejectAndDontRequeueException` is chosen to illustrate **DLQ on full executor**; a corresponding DLX/DLQ and replay workflow must exist.

Routing overload errors to a DLQ here is **one specific policy to avoid losing load control**, not a universal default for every system. Another application might pause consumers, apply bounded delayed retries, or throttle producers. If choosing requeue, avoid creating an immediate loop while downstream remains overloaded.

**Do not call `basicAck` directly from a task running on an arbitrary worker thread** while also letting the framework manage Future ack. AMQP channels and delivery tags have strict rules; uncoordinated settlement across threads easily causes double acks, race conditions, lost messages, or closed channels. In the `CompletableFuture` pattern, let Spring AMQP own ack/nack.

### Bounded Executor Queue: Understanding `core/max/queueCapacity`

With `ThreadPoolTaskExecutor`, the standard rule is: first create threads up to `corePoolSize`; next **enqueue tasks into the queue**; only when the queue is full expand up to `maxPoolSize`; if both pool and queue are full, reject the task. Therefore:

| Configuration | Consequence |
| --- | --- |
| `core=4, max=12, queue=10000` | Can queue huge numbers of tasks before growing past 4 threads, increasing wait time and memory |
| `core=4, max=4, queue=12` | Clear bound: ~4 running tasks, 12 queued tasks; rejects when full |
| `core=4, max=8, queue=0` | Holds no task queue; when 4 threads are busy, scales to 8 then rejects |
| Unbounded queue | Easily spikes heap memory when downstream is slow |

For message-processing tasks, set **realistic bounds** and define behavior when limits are exceeded. Do not blindly use `CallerRunsPolicy`: it can force the consumer callback to execute work directly on the receiving thread, changing latency and how the system applies backpressure; occasionally useful, it must be tested against the container and ack rules.

## 6. Which Resources Besides Threads Must Be Bounded?

Adding more consumers cannot fix a DB or HTTP service that has already hit capacity. Treat every layer as a **finite budget**:

| Resource | Risk when exceeding limits | Mitigation |
| --- | --- | --- |
| CPU | Context switching, GC pauses, rising latency | Bound workers to core counts and measure saturation |
| Heap / message buffers | OOM from large prefetch or overly long executor queues | Small prefetch, bounded queues, payload size limits |
| JDBC connection pool | Threads waiting for connections, cascading timeouts | Keep concurrent DB tasks within their allocated budget |
| HTTP client / downstream | Rate limits, connection exhaustion | Timeouts, connection pools, bulkhead/semaphore, circuit breaker, backoff |
| RabbitMQ connections/channels | Many consumers/channels, broker pressure | Sum consumers across listeners and replicas; reuse connection factories |
| Broker queue storage | Backlog grows continuously when producer outpaces consumer | Alert on queue depth/age, rate-limit producers, set quotas/max length as required |
| Retries and DLQ | Retry storms, poison messages hogging workers | Bounded retries, delays, delivery limit/DLQ, monitoring and controlled replay |

**Practical rule of thumb:** if an instance has a JDBC pool maxed at 12 and HTTP APIs routinely use 6–8 connections at peak, do not enable 20 concurrent consumers that all need the DB. Starting with 3–4 consumers may be safer; measure real behavior before scaling out.

In multi-replica systems, a `Semaphore(4)` only caps **each instance**, not total calls to a downstream service across the entire cluster. If a cluster-wide ceiling must be enforced, add shared rate limiting/bulkheads or upstream throttling.

## 7. Controlling Load When the System Starts Congesting

Common signals:

| Symptom | Possible cause | First adjustment |
| --- | --- | --- |
| `messages_ready` rises, low CPU, DB not overloaded | Too few consumers, external limits, or queue not draining | Check consumers/threads, **carefully** increase concurrency |
| High `messages_unacknowledged`, growing heap | Prefetch too large, slow processing, queued async tasks | Lower prefetch, bound business executor queue |
| Rising DB connection timeouts | Too many concurrent DB tasks | Reduce workers/consumers, add bulkheads, optimize queries |
| Executor queue always full or `RejectedExecutionException` | Load exceeds real processing capacity | Inspect downstream; slow intake and define overflow/retry |
| `redelivered` and `requeue` spike | Hot retry loops, timeout/ack errors, or poison messages | Isolate errors, add backoff and DLQ; verify acks |
| Low ready queue yet high tail latency | Messages already prefetched/held in JVM or queued internally | Measure unacked, task queue, end-to-end time; reduce prefetch |

To reduce incoming work, you can **dynamically reduce concurrency**, **intentionally stop the container** temporarily, or throttle producers. When stopping, account for graceful shutdown duration, in-flight messages, timeouts, and possible redelivery of unacked work. Do not blindly scale workers up in an auto-scale loop while downstream is degraded: that can make the system fail faster.

When a backlog builds up, distinguish three metrics:

- **Throughput:** completed messages per second.
- **End-to-end latency:** from when the producer created the message until successful processing, including queue and executor wait time.
- **In-flight/unacked:** messages delivered by the broker awaiting ack, both actively running and waiting (prefetched).

Raising prefetch can sometimes help throughput for very short tasks by reducing gaps between deliveries, yet for slow tasks or large payloads, raising it primarily inflates in-flight count and memory usage.

## 8. Instrumentation: Broker, Container, and Executor

Use the RabbitMQ Management UI, Spring AMQP/Micrometer metrics, and logs carrying proper trace/message identifiers:

| Where to measure | Metrics to observe | Interpretation |
| --- | --- | --- |
| RabbitMQ queue | Ready, unacked, total consumers, publish/ack/deliver/requeue rates | Is the broker backing up? Are messages repeatedly redelivered? |
| Spring AMQP listener | Execution duration, error count, active observations, running containers | Is there a listener bottleneck or failure? |
| `ThreadPoolTaskExecutor` | `getActiveCount()`, `getPoolSize()`, `getThreadPoolExecutor().getQueue()` length, rejections | Is the pool saturated or holding tasks too long? |
| JVM | CPU, heap, GC, thread count | Does adding consumers impose excessive system overhead? |
| Downstream DB/HTTP | Active/idle connections, timeouts, rate limits, p95/p99 | Does the actual execution target have enough capacity? |
| DLQ | New message count, message age, error categories | Are there poison messages or misconfigured overflow policies? |

For example, observation can be enabled on the listener factory:

```java
factory.setObservationEnabled(true);
```

When Micrometer/Actuator and an appropriate registry are present, Spring AMQP provides observations such as `spring.rabbit.listener` and `spring.rabbit.listener.active`; available metrics and emitted names also depend on monitoring setup and version. For executors, if dashboards are needed, register thread pool metrics via Spring Boot Actuator or Micrometer; direct getters are handy for local debugging but do not replace continuous monitoring.

Set thread name prefixes (like `rabbit-orders-`, `orders-work-`) and log processing start/end timestamps. Avoid using `messageId` or `orderId` as high-cardinality **metric tags**; keep them in logs/tracing when investigation is needed.

## 9. Hands-On Lab: Finding Saturation and Verifying Acks

### Scenario

Create 200 order messages, each simulating 200 ms of work; use the synchronous configuration from section 4. Next, try the async pattern from section 5 (do not run both listeners concurrently on the same queue). The lab environment needs RabbitMQ, Spring Boot with `spring-boot-starter-amqp`, and a simulated `OrderService`; actual measurements may vary by machine and broker.

```java
import java.util.concurrent.TimeUnit;
import org.springframework.stereotype.Service;

@Service
class OrderService {
    void process(String orderId) {
        try {
            TimeUnit.MILLISECONDS.sleep(200); // Simulates I/O only.
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("Interrupted", ex);
        }
    }
}
```

| Experiment | Change | What to measure/verify |
| --- | --- | --- |
| A — Baseline | `C=4`, `P=8`, 200 ms work | ~4 active tasks, unacked can reach ~32; actual throughput near but usually under 20 msg/s |
| B — Increase prefetch | Keep `C=4`, change `P=250` | Throughput does not necessarily rise; unacked count and memory can jump noticeably |
| C — Slow downstream | Raise processing to 2 seconds | Ready grows, throughput drops; do not scale the pool infinitely |
| D — Increase concurrency | `C=8`, SMLC executor with ≥8 threads | Measure both throughput and DB/CPU to confirm higher concurrency truly helps |
| E — Premature ack | Briefly test fire-and-forget in an isolated environment | Observe listener returning before task finishes; explain message-loss risk |
| F — Future and overload | Use business executor `4 threads + 12 queue`; cap prefetch | Observe ack on Future completion; verify DLQ/overflow when executor rejects tasks |
| G — Failure | Make `OrderService` throw an exception | Message is not acked as successful; follows configured DLX/requeue |

When changing `C` from 4 to 8 in experiment D, **you must also update the dedicated SMLC pool**. Raising only consumer count while keeping the pool at 4 yields misleading results.

**Self-Check Questions:**

1. If one instance has 6 consumers, `prefetch=20`, across three replicas, what is the theoretical unacked ceiling? Are all 360 messages actively running in business code?
2. Why does `ThreadPoolTaskExecutor(core=4, max=20, queue=5000)` often stay at only 4 workers despite a large backlog?
3. Why can calling `businessExecutor.execute(...)` in a `void` listener and returning immediately lose messages if the JVM stops?
4. What needs to change when switching from SMLC to DMLC to control real concurrency?
5. When ready messages keep growing and the DB connection pool is already exhausted, will increasing consumers from 4 to 16 solve the problem?

## 10. Practical Implementation Recommendations

1. **Start with synchronous processing in the listener** when fast enough and easy to manage; let SMLC control concurrency and the container handle acks.
2. **Choose concurrency, prefetch, and executor sizes deliberately.** Calculate **per queue, per listener, per replica**, not just one global setting.
3. **Offload only when there is clear benefit** and use completion signals (`CompletableFuture`/`Mono`) to ack at the right time. Business executors must be bounded and define a task-rejection policy.
4. **Protect downstream systems** with timeouts, connection pools, concurrency limits, and backoff retries; separate a DLQ for final failures.
5. **Measure real load** (ready, unacked, active threads, executor queue, latency, DB errors) before tuning; never judge performance by consumer count alone.

This is an **at-least-once** design: a consumer may finish business side effects and lose connection before the broker receives the ack. Thus, idempotency (such as unique event/order IDs and deduplicated writes) is still required even when concurrency and executors are well configured.

## 11. Official References

- [Spring AMQP — Threading and Asynchronous Consumers](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/threading.html): SMLC, DMLC, and RabbitMQ Java client executors.
- [Spring AMQP — Listener Concurrency](https://docs.spring.io/spring-amqp/reference/amqp/listener-concurrency.html): dynamic consumers, `concurrentConsumers`, `consumersPerQueue`.
- [Spring AMQP — Message Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): `prefetchCount`, `taskExecutor`, `shutdownTimeout`, and related settings.
- [Spring AMQP — Asynchronous `@RabbitListener` Return Types](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-returns.html): `CompletableFuture`, `Mono`, and ack after Future completion.
- [Spring AMQP — Choosing a Container](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/choose-container.html): SMLC vs. DMLC differences.
- [Spring Framework — Task Execution and Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html): configuring `ThreadPoolTaskExecutor`.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): per-consumer unacked limits.
- [Spring AMQP — Micrometer Observation](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/micrometer-observation.html): listener observability.

**Core takeaway:** `@RabbitListener` already receives messages asynchronously from RabbitMQ. Operational quality lies in **bounding concurrent work (concurrency + executor), bounding delivered-but-unacked messages (prefetch), protecting downstream systems, and acknowledging messages at the right time**.

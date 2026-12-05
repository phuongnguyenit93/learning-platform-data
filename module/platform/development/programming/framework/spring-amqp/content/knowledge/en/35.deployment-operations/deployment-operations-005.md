# Graceful Shutdown, Handling In-Flight Deliveries, and Draining Consumers

> **Chapter:** Deployment and Operations  
> **Technologies:** Spring AMQP, RabbitMQ, Spring Boot, Kubernetes  
> **Focus:** During new version rollouts, scale-ins, or maintenance, stop accepting new messages, give in-flight deliveries enough time to complete, handle unacknowledged deliveries, and drain consumers from RabbitMQ without promising impossible exactly-once guarantees.

## 1. Scenario: Pod Terminated Mid-Order Update

`OrderWorker` defines a listener `@RabbitListener(queues = "orders.work")`. Upon receiving `order.paid`, the worker checks idempotency, updates the database, and sends an acknowledgment (ACK) to RabbitMQ. A rolling deployment starts. The orchestrator sends `SIGTERM` to the old pod while a delivery is in flight:

```text
RabbitMQ                                  Spring AMQP worker

Queue orders.work -- deliver M42 -------> @RabbitListener
                                           |
                                           +-- writes data to DB
                                           |
                           SIGTERM --------+-- hasn't ACKed yet
                                           |
                       channel closes <----+ 
                                           |
Queue retains/redelivers M42 <-------------+ (unacked requeued)
```

If designed properly, message `M42` may be reprocessed by another worker, yet **the business side effect happens only once** thanks to idempotency. If designed poorly, one of two failures occurs: **lost work** (ACKing too early) or **duplicate business effects** (DB committed while the ACK never reached the broker).

A safe shutdown procedure must answer four distinct questions:

1. How do we **stop receiving new deliveries** from RabbitMQ?
2. Where are deliveries that were **already delivered by the broker but not yet ACKed**? How many items are genuinely executing business logic?
3. When the wait budget expires, can we **close the channel** and let the broker redeliver unacked deliveries without corrupting state?
4. How do Kubernetes, Spring lifecycle, health checks, and queue metrics **adhere to a single unified time budget**?

**Core takeaway:** graceful shutdown is a way to **reduce interrupted work**, not magic that turns the network, RabbitMQ, and database into a single atomic transaction. Therefore, pair draining with timely acknowledgments, retry/DLQ, idempotency, and observability.

### Learning Objectives

After this lesson, you will be able to explain the differences between `basic.cancel`, `basic.ack`, `basic.nack`, and closing a channel; configure shutdown on `SimpleMessageListenerContainer`; manage listeners via `RabbitListenerEndpointRegistry`; design Kubernetes shutdown budgets; verify batch, manual ACK, and async processing; and build runbooks alongside targeted fault-injection tests.

## 2. Distinguishing Four Message States During Shutdown

| Observed State | What Happened | Consequence When Worker Stops |
|---|---|---|
| **Ready** in queue | Message has not been delivered to the current consumer. | Stays in queue (subject to durability, TTL, and queue policy); another consumer can take it later. |
| **Delivered, unacknowledged** | Broker sent the delivery over a channel without receiving a valid ACK. | If the channel/connection closes, RabbitMQ can requeue and redeliver; duplicate processing is possible. |
| **Business committed, ACK not yet recorded by broker** | Data mutation finished; delivery confirmation is still in flight or unsent. | **Post-commit redelivery window**: must deduplicate by `operationId`. |
| **ACK accepted by broker** | Broker considers the delivery processed for standard queues. | Delivery is gone from the queue; if business state was not durable, work is lost. |

`messages_ready` and `messages_unacknowledged` in RabbitMQ are two broker-visible states. They are **not** counters of "currently executing code" and "DB committed": prefetch can leave many deliveries unacked even when only one thread is running business logic.

### 2.1. Prefetch Determines How Much Work Can Sit Buffered on Consumers

Suppose one pod has **3 consumers** with `prefetch=20`: in principle, roughly **60 unacked deliveries** can be issued to that pod depending on queue, batching, ack mode, and runtime state. Only a subset is mid-transaction; the remainder may sit waiting in the consumer/channel.

If shutdown times out and channels must close, unacked deliveries get redelivered by the broker—increasing latency, altering ordering, and raising delivery counts. Excessive prefetch makes draining unpredictable. Yet do not blindly set `prefetch=1` everywhere just to drain faster: balance throughput, consumer count, p99 processing time, and in-flight memory/messages.

### 2.2. `redelivered` Is Not the Sole Proof of Duplicates

RabbitMQ sets the `redelivered` flag on redeliveries, but it is not a complete business deduplication mechanism: a producer may publish the same event twice as two fresh deliveries, or multiple forwarding paths may exist. Use a **durable business ID** like `operationId` and a database uniqueness constraint instead of relying solely on `redelivered=true` to skip work.

## 3. Stopping Consumers Has Three Phases, Not Just One `stop()` Call

```mermaid
flowchart TD
    A["Receive drain signal / SIGTERM"] --> B["Stop admitting new work"]
    B --> C["Cancel consumer, stop new deliveries"]
    C --> D["Wait for active handlers to commit and ACK"]
    D --> E{"Completed before deadline?"}
    E -->|"Yes"| F["Close container, channels, and connection cleanly"]
    E -->|"No"| G["Close channel upon timeout"]
    G --> H["Broker may requeue unacked"]
    F --> I["Pod exits"]
    H --> I
```

**Phase 1 — stop dispatching:** the Spring AMQP listener container is told to stop. At the AMQP 0-9-1 layer, canceling the consumer (`basic.cancel`) makes the broker stop pushing **new deliveries** to that consumer tag once the cancel takes effect. Deliveries already sent beforehand—including those in transit on the wire or sitting in prefetch—**do not vanish** because of `basic.cancel`.

**Phase 2 — finish in-flight work:** handlers can finish their business transaction and ACK received deliveries within the container's wait budget. If processing is synchronous, the listener method returns only after synchronous logic finishes; if work is handed off to another thread and the method returns immediately, the container may think the listener finished while business work is still running.

**Phase 3 — close resources:** if all handlers finish in time, channels/connections close cleanly. If the deadline expires, certain containers/settings force-close channels; RabbitMQ handles unacked deliveries per channel-loss semantics. Closing a channel **does not require deleting messages**, and **cannot roll back a committed DB transaction**.

### 3.1. Cancel, ACK, and Close Are Three Distinct Operations

| Operation | Direct Effect | What It Does Not Guarantee |
|---|---|---|
| `basic.cancel` | Unregisters the consumer so the broker stops sending new deliveries to that consumer tag. | Does not immediately ACK/requeue already-delivered messages. |
| `basic.ack` | Acknowledges one or more delivery tags on the **current channel**. | Does not prove DB commit unless the app enforces ordering itself. |
| `basic.nack` / `basic.reject` | Rejects a delivery; can request requeue or dead-lettering per config. | Does not bound retries or prevent poison messages on its own. |
| Closing channel/connection | Terminates the consumer channel; remaining unacked deliveries can be requeued. | Does not prevent duplicate business effects if the old worker already committed. |

**A delivery tag is only meaningful on the channel that received the message.** After a reconnect or channel replacement, never ACK an old delivery tag on a new channel; doing so causes protocol errors or ACKs the wrong message. With batch/manual ACK, never send ACK with `multiple=true` unless you are certain **every** covered delivery tag has been durably handled.

## 4. Configuring Spring AMQP for Bounded Shutdown

These examples use Spring AMQP **AMQP 0-9-1**, where `SimpleRabbitListenerContainerFactory` builds `SimpleMessageListenerContainer` instances for `@RabbitListener` methods. This is the standard choice for queue workers; `DirectMessageListenerContainer`, RabbitMQ Streams, and RabbitMQ AMQP 1.0 have their own lifecycle mechanics and **you must not assume identical options across all of them**.

### 4.1. Illustrative Container Configuration

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class DrainableOrdersContainerConfig {

    @Bean("drainableOrdersFactory")
    SimpleRabbitListenerContainerFactory drainableOrdersFactory(
            ConnectionFactory connectionFactory) {

        var factory = new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        factory.setConcurrentConsumers(2);
        factory.setMaxConcurrentConsumers(4);
        factory.setPrefetchCount(10);

        factory.setContainerCustomizer(container -> {
            // 30 seconds is an example; size from p99 handler + commit/ACK time.
            container.setShutdownTimeout(30_000L);
            // Use only when redelivery risks after shutdown timeout are understood.
            container.setForceCloseChannel(true);
        });
        return factory;
    }
}
```

This example configures **one** custom factory; it does not automatically replace the application-wide default factory. Key properties:

- `setShutdownTimeout(30_000L)`: wait budget for consumer shutdown. Never pick 30 seconds arbitrarily for handlers whose p99 runs several minutes.
- `setForceCloseChannel(true)`: when normal stop cannot complete within the wait window, allows closing the channel to **release unacked deliveries** back to the broker per protocol semantics. Do not use it under the false assumption that running tasks will always finish before channel closure.
- `setPrefetchCount(10)`: caps unacked deliveries per consumer per QoS settings, affecting how much work sits outside `messages_ready` during draining.
- `setConcurrentConsumers(2)` and `setMaxConcurrentConsumers(4)`: allows multiple consumers per pod; factor in total in-flight work and impact on pod stop.
- `AcknowledgeMode.AUTO`: Spring ACKs after the **listener returns successfully** (for synchronous processing); distinct from RabbitMQ automatic acknowledgment in `NONE` mode.

When using Spring Boot autoconfiguration, leverage your Boot version's `SimpleRabbitListenerContainerFactoryConfigurer` to preserve message converters, retries, and shared properties before customizing shutdown. Do not accidentally create a bare factory that drops converters, observation, or advice chains used in production. Some container options can also be set via `spring.rabbitmq.listener.simple.*` depending on version, so **verify actual property support** instead of guessing from setter names.

### 4.2. Synchronous Listener: Return Only After Data Is Durable

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrdersWorkerListener {
    private final OrdersBusinessService ordersBusinessService;

    public OrdersWorkerListener(OrdersBusinessService ordersBusinessService) {
        this.ordersBusinessService = ordersBusinessService;
    }

    @RabbitListener(
            id = "orders-worker",
            queues = "orders.work",
            containerFactory = "drainableOrdersFactory")
    public void handle(String payload) {
        // Service executes the DB transaction and deduplicates by operationId.
        // Upon return, the transaction has committed or duplicate handling is confirmed.
        ordersBusinessService.commitOrSkipDuplicate(payload);
    }
}
```

`OrdersBusinessService` is an application business service, assuming `commitOrSkipDuplicate` calls a transactional method whose transaction genuinely **completes before the method returns**. Under container AUTO ACK, the target sequence is:

```text
Deliver M42 -> validate -> DB transaction commit -> handler returns -> container ACK
```

If the DB commits and the connection drops before ACK, RabbitMQ can redeliver M42. Redelivery must detect that `operationId` was already handled and finish safely **without creating a second side effect**. Never invoke `@Async void` from a listener and return immediately if async work must finish before ACK: that causes the container to ACK prematurely.

## 5. AUTO, MANUAL, and NONE: Determining Safety During Shutdown

| Spring AMQP Acknowledge Mode | Who Acknowledges? | During Mid-Flight Shutdown | Biggest Risk |
|---|---|---|---|
| `AUTO` | Container ACKs after listener completes successfully; errors follow error/retry/requeue policy. | Active sync handlers can run up to the deadline; unacked messages redeliver if channel closes. | Listener returning before real work completes; misconfigured retry/DLQ. |
| `MANUAL` | App code calls `basicAck`/`basicNack`/`basicReject` or uses a proper async adapter. | Must ACK/NACK on the **exact channel** when done; channel may close on deadline expiration. | Forgetting ACK leaves unacked stuck; ACKing early loses work; ACKing on old channel. |
| `NONE` | RabbitMQ considers the message settled immediately on consumer delivery (automatic ack). | Broker holds no unacked deliveries to redeliver if the process dies mid-work. | **Silent work loss** when a worker crashes during processing. |

### 5.1. Manual ACK Illustrating Safe Ordering

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class ManualAckOrdersListener {
    private final OrdersBusinessService business;

    public ManualAckOrdersListener(OrdersBusinessService business) {
        this.business = business;
    }

    @RabbitListener(id = "orders-worker-manual", queues = "orders.manual",
                    containerFactory = "drainableOrdersFactory", ackMode = "MANUAL")
    public void handle(Message message, Channel channel) throws IOException {
        long deliveryTag = message.getMessageProperties().getDeliveryTag();
        try {
            business.commitOrSkipDuplicate(message);
            // ACK only after the business transaction actually commits.
            channel.basicAck(deliveryTag, false);
        }
        catch (NonRetryableBusinessException ex) {
            // requeue=false: goes to DLX if configured, otherwise may be discarded.
            channel.basicNack(deliveryTag, false, false);
        }
        catch (TransientBusinessException ex) {
            // Demo: requeue; production requires backoff, retry cap / DLQ.
            channel.basicNack(deliveryTag, false, true);
        }
    }
}
```

This is an **illustrative pattern**, not a copy-pasteable runnable handler: `OrdersBusinessService`, `NonRetryableBusinessException`, `TransientBusinessException`, queues, and DLX are application-defined. Do not attach both `AUTO` and `MANUAL` listeners to **the same queue** if you want deterministic test results; the example uses two distinct queues.

What matters is not the exact `basicAck` line, but the **commit boundary**:

1. If `commitOrSkipDuplicate()` fails before DB commit, no ACK was sent; the message is retried or routed to DLQ per policy.
2. If the DB committed yet `basicAck` fails because the channel closed, redelivery must be treated as a valid duplicate.
3. Calling `basicNack(requeue=true)` infinitely on a poison message creates a hot loop. Enforce backoff, max retries, and DLQ/quarantine.
4. Calling `basicNack(requeue=false)` on a queue without a DLX or failure store discards the message. Never assume a DLQ exists automatically.

If an exception **outside those two caught types** occurs, define clearly which error handler/container handles the delivery in MANUAL mode. In MANUAL mode you cannot always expect the container to auto-ACK/NACK for you. Ensure error paths never send both ACK and NACK for the same delivery.

### 5.2. Async Listeners and True Completion

In Spring AMQP versions supporting `@RabbitListener` returning `CompletableFuture`, `Mono`, or equivalent async types, the container can settle acknowledgments based on async **completion**; some versions automatically switch to manual acknowledgment when detecting an async return type. Verify exact behavior for your version, factory, and error/recovery semantics.

What is **unsafe**:

```java
@RabbitListener(queues = "orders.work")
public void handle(String payload) {
    // Wrong if this work isn't durable before the method returns.
    backgroundExecutor.submit(() -> business.handle(payload));
}
```

This handler returns immediately, so under AUTO ACK the container can ACK while the background thread has not committed yet. If the JVM stops, RabbitMQ has nothing left to redeliver. For long-running work, either tie completion to the listener lifecycle per your version's API, or **persist a durable work handoff** (DB/outbox/durable work queue) and ACK once the handoff commits. Never just stretch shutdown timeouts to cover untracked async tasks.

## 6. Runtime Listener Control via `RabbitListenerEndpointRegistry`

Spring AMQP tracks `@RabbitListener` endpoints via `RabbitListenerEndpointRegistry`. Given a listener with `id = "orders-worker"`, you can look up its container to stop or restart it.

```java
import java.time.Duration;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.rabbit.listener.MessageListenerContainer;
import org.springframework.amqp.rabbit.listener.RabbitListenerEndpointRegistry;
import org.springframework.boot.availability.AvailabilityChangeEvent;
import org.springframework.boot.availability.ReadinessState;
import org.springframework.context.ApplicationContext;
import org.springframework.stereotype.Component;

@Component
public class OrdersDrainCoordinator {
    private final RabbitListenerEndpointRegistry registry;
    private final ApplicationContext applicationContext;

    public OrdersDrainCoordinator(RabbitListenerEndpointRegistry registry,
                                   ApplicationContext applicationContext) {
        this.registry = registry;
        this.applicationContext = applicationContext;
    }

    public void drain(Duration timeout) throws InterruptedException {
        // Readiness signals orchestration/HTTP; it does NOT cancel AMQP consumers.
        AvailabilityChangeEvent.publish(
                applicationContext, ReadinessState.REFUSING_TRAFFIC);

        MessageListenerContainer container =
                registry.getListenerContainer("orders-worker");
        if (container == null) {
            throw new IllegalStateException("Missing listener orders-worker");
        }

        CountDownLatch stopped = new CountDownLatch(1);
        container.stop(stopped::countDown);
        if (!stopped.await(timeout.toMillis(), TimeUnit.MILLISECONDS)) {
            throw new IllegalStateException("Consumer drain exceeded deadline");
        }
    }
}
```

This code describes a **coordinator invoked by a controlled operational workflow**; it does not register a public management endpoint and must never be callable by arbitrary Internet callers. Because `stop(callback)` can involve waiting on and closing consumers, coordinate from a suitable thread and time budget. When **multiple listeners** live in the same context, stop **all relevant listeners** and budget draining across all containers, not just one ID.

After an intentional stop, `container.start()` can re-enable the listener if the app/context and broker remain healthy. However, on a **pod about to terminate**, never restart consumers merely because readiness changed, and never let a separate auto-scaler/reconciler call `start()` mid-drain. Maintain an explicit state machine such as `RUNNING → DRAINING → STOPPED` with clear ownership.

### 6.1. The Registry Does Not Track Every Possible Container

`RabbitListenerEndpointRegistry` manages containers registered by annotation-driven listener endpoints. Manually declared `SimpleMessageListenerContainer` beans or native RabbitMQ consumers outside Spring have separate lifecycles; locate the exact **owner object** for each consumer and stop it. With multi-broker or routing connection factories, avoid confusing listener IDs across contexts.

### 6.2. Stop Order Does Not Equal Transaction Completion Order

Spring `SmartLifecycle` and `DefaultLifecycleProcessor` support stopping by **phase**. During full `ApplicationContext` shutdown, higher phases typically stop first, bounded per phase; within one phase, beans may stop concurrently. If listeners depend on DB/transaction beans, connection pools must stay usable **until handlers finish**. Never write a `@PreDestroy` hook that closes a datasource before Spring AMQP listener containers finish draining.

If listener A receives a message and publishes via `RabbitTemplate` or writes to service B's outbox, check **lifecycle dependencies**: never tear down connection factories or DB pools while listener A is still executing. For complex topologies, configure explicit phase ordering or a dedicated coordinator rather than assuming Spring stops beans in your preferred business order.

## 7. Connecting Spring Boot Graceful Shutdown to RabbitMQ Timeouts

In a Spring Boot app, `SIGTERM` normally triggers `ApplicationContext` closure; `SmartLifecycle` beans—including Spring-managed listener containers—are asked to stop. Still, **HTTP graceful shutdown** and **AMQP graceful shutdown** are separate mechanisms.

```yaml
spring:
  lifecycle:
    timeout-per-shutdown-phase: 45s

server:
  shutdown: graceful

management:
  endpoint:
    health:
      probes:
        enabled: true
```

- `spring.lifecycle.timeout-per-shutdown-phase` bounds **how long Spring waits per lifecycle phase group**. It is not a global total shutdown timeout and does not raise `SimpleMessageListenerContainer.shutdownTimeout`.
- `server.shutdown: graceful` tells the **web server** to drain in-flight HTTP requests on shutdown; it **does not replace** `RabbitListenerEndpointRegistry` or AMQP container `shutdownTimeout`.
- Health readiness probes tell HTTP Services or orchestrators to stop routing **new HTTP traffic** to the pod. RabbitMQ consumers can still receive messages **until listener containers are stopped/canceled**.
- If the lifecycle phase times out before AMQP handlers finish, graceful completion is not guaranteed for those deliveries; align deadlines consistently.

**Never assume every listener stops sequentially inside exactly 45 seconds.** `45s` is a per-phase limit; Spring lifecycles can span multiple phases or concurrent beans. Inspect startup/shutdown logs on your Spring Boot/Spring AMQP version and measure actual drain times.

### 7.1. Sample Time Budget Allocation

| Step | Illustrative Budget | Notes |
|---|---|---|
| Stop ingress/readiness, trigger consumer stop | 5 seconds | Coordination target only; does not guarantee instant network propagation. |
| Wait for active AMQP handlers + commit + ACK | 30 seconds | `setShutdownTimeout(30_000L)`, sized from p99 or deliberate redelivery policy. |
| Spring lifecycle phase shutdown wait | 45 seconds | Must **exceed** container budget to leave room for other beans. |
| Kubernetes pod termination grace | 90 seconds | Covers preStop hooks, SIGTERM, Spring shutdown, and buffer; do not blindly sum overlapping windows. |

These numbers are illustrative only, **not default recommendations**. When handlers take longer than 30 seconds, pick one of three paths: raise the budget (if infra allows), split tasks into short checkpointed steps, or allow interruption and **recover safely via redelivery/idempotency**. Raising Kubernetes grace without adjusting ACK/timeout policies leaves failure windows unresolved.

## 8. Kubernetes: Readiness Is Not Draining RabbitMQ Consumers

When deleting a pod, Kubernetes runs any `preStop` hook, sends termination signals to the main process, and waits up to `terminationGracePeriodSeconds` before force-killing. The grace timer **includes `preStop` execution time**; it does not start after `preStop`. Removing an HTTP endpoint from load balancers also does not guarantee in-flight HTTP requests and consumers have drained.

Minimal deployment manifest illustrating budgets and readiness:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-worker
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: orders-worker
  template:
    metadata:
      labels:
        app: orders-worker
    spec:
      terminationGracePeriodSeconds: 90
      containers:
        - name: worker
          image: registry.example.internal/orders-worker:1.2.3
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: 8080
            periodSeconds: 5
```

Image/registry/version are **placeholders**, not built artifacts. The Deployment assumes HTTP Actuator on port 8080; for workers without an HTTP listener, use an appropriate alternative readiness probe. Kubernetes **never sends `basic.cancel`** to RabbitMQ when readiness goes false: consumer draining must be driven by Spring's listener lifecycle/coordinator on context close or an explicit `preStop` drain hook.

### 8.1. `preStop` Should Coordinate Draining, Not Just Sleep

If you need to stop consuming before `SIGTERM` arrives, you can expose an **authenticated, pod-local admin drain endpoint** called by `preStop` to invoke `OrdersDrainCoordinator.drain(...)`. Create and authorize that endpoint deliberately; never expose it on public Ingress. When `preStop` succeeds, consumers may already be stopped before `SIGTERM` arrives. Still, if the hook fails or times out, **the app's `SIGTERM` path must safely stop listeners on its own**.

Never use `preStop: sleep 30` as your sole "graceful shutdown solution": while sleeping, Spring may still receive new deliveries and Kubernetes has already consumed 30 seconds of termination grace. If a short sleep is used purely for HTTP endpoint propagation, keep it brief and justified—and **never replace** consumer cancellation and ACK waiting with sleep.

### 8.2. Signals and PID 1 in Containers

If a container entrypoint uses a shell wrapper that fails to forward termination signals to the JVM, Spring Boot may miss `SIGTERM`. For Java images, use an exec-form entrypoint or a wrapper running `exec java ...`, and verify termination behavior in logs. Never assume `kubectl delete pod` triggers `@PreDestroy` in all situations; `SIGKILL`, OOM kills, and node failures bypass clean shutdown hooks.

### 8.3. Rolling Deployments and Scale-In

Rollouts balance two sometimes conflicting goals: **keeping enough consumers to handle backlog** and **draining old pods promptly**. Typical flow:

1. Let new pods connect to RabbitMQ and start listeners as planned.
2. When old pods enter drain, stop accepting new messages; process in-flight deliveries and ACK completed work.
3. Remaining pods pick up deliveries requeued after old pods close channels.
4. Watch `messages_ready`, `messages_unacknowledged`, consumer count, redelivery rate, throughput, and business duplicate rate.

A `PodDisruptionBudget` helps regulate some **voluntary disruptions**, but does not protect against OOM/node failures and does not prevent RabbitMQ from redelivering unacked messages. Test HPA scale-down, `kubectl rollout restart`, image updates, and node drains through the same shutdown path. Avoid stopping all consumers on a critical queue simultaneously if backlog SLAs forbid it.

## 9. When Handlers Outlast the Shutdown Timeout

Suppose a listener normally finishes in 2 seconds, yet occasional file-processing jobs take 5 minutes. Choosing `shutdownTimeout=30s` means **deliberately accepting** that some deliveries cannot finish in the current attempt. When channels close, the broker can requeue them; this is safe only if work can resume or re-run without invalid side effects.

| Strategy | Fits When | Risks to Control |
|---|---|---|
| Wait until completion | Most handlers are short, p99 is bounded, infra permits long grace. | SIGKILL remains possible; cannot promise infinite waits. |
| Lower prefetch and concurrency during rollouts | Need to cap unacked deliveries per pod. | Reduces throughput, shifts load to remaining consumers; does not speed up running tasks. |
| Checkpoint long work | Tasks span minutes/hours with durable state. | Must define resume points and per-step idempotency. |
| ACK after *durable handoff* | Listener only enqueues work into a durable DB/outbox/internal queue. | Handoff must be truly durable; an in-memory queue is insufficient. |
| Allow redelivery after channel close | Work is safely repeatable with unique `operationId`. | Duplicates and reordering; requires DLQ/backoff and DB guards. |

### 9.1. Outbox and Idempotency Protect Different Boundaries

- **Transactional outbox** protects the **producer**: when a business transaction commits, the outbound event is stored in the same transaction; a relay can re-send if disconnected during publish.
- **Inbox/deduplication** protects the **consumer**: if the same event is redelivered by RabbitMQ after shutdown, the consumer detects prior completion and skips duplicating side effects.

Example schema for unique processing markers:

```sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(80) NOT NULL,
    operation_id VARCHAR(128) NOT NULL,
    PRIMARY KEY (consumer_name, operation_id)
);
```

Inside **the same transaction** as the business update, insert marker `(consumer_name, operation_id)` and apply the business logic. If the unique constraint rejects a duplicate, skip the business effect and ACK the delivery as a valid receipt. Never run `SELECT exists()` followed by update/insert in separate transactions, as concurrent consumers can both pass the check.

If a handler calls an external API outside the DB (sending email/charging payment), a DB inbox cannot roll back already-emitted external side effects. Use an idempotency key on the target API or a reconciliation workflow against completed state instead of promising "exactly once" via ACKs or SQL constraints alone.

### 9.2. Do Not Confuse DB Transactions with Broker Transactions

`@Transactional` for the database and `RabbitTemplate`/consumer ACKs do not create an atomic distributed transaction across both systems. ACKing after DB commit leaves a redelivery window. ACKing before DB commit risks losing events if the transaction rolls back. Unless using specialized transaction coordination with explicit trade-offs, design for **at-least-once delivery + idempotent business effects**.

## 10. Batch, Request/Reply, and Other Consumers During Shutdown

### 10.1. Consumer Batches and Producer Batches

With `consumerBatchEnabled`/`batchListener`, one listener invocation can span multiple physical deliveries. With producer-created batches, one physical delivery can hold multiple logical items. If one item fails during shutdown:

- Broker ACK/NACK applies to protocol-level **deliveries/tags**; it has no idea that 7 of 10 rows in a batch committed to the DB.
- If partial commits are allowed, deduplicate every individual `operationId` when the batch redelivers.
- With manual ACK using `multiple=true`, know precisely which tags finished; never ACK a tag range while items remain non-durable.
- `batchSize` is not identical to active tasks or fixed unacked count; prefetch, consumer count, and de-batching all interact.

When atomic batch effects are needed, wrap the entire batch in one transaction; when processing item-by-item, persist per-item checkpoints/idempotency and route failed items via retry/DLQ.

### 10.2. RPC / Request-Reply

If a worker uses `@RabbitListener` to reply to `RabbitTemplate.convertSendAndReceive()`, shutdown can strike after the server finishes processing **before the reply reaches the caller**. Callers can time out, especially with Direct Reply-To which lacks durable replay storage like a durable reply queue. Graceful draining lowers failure rates but never eliminates **UNKNOWN** outcomes: callers must reconcile by `operationId` and retry idempotently.

If an HTTP API both serves RPC callers and runs listeners, sequence shutdown carefully: stop **new ingress requests**, drain in-flight requests within SLA, stop accepting **new RabbitMQ request deliveries**, and finish sending pending replies. All steps must fit within the shutdown budget; never close `RabbitTemplate`/connections before RPC handlers send their replies.

### 10.3. RabbitMQ Streams and AMQP 1.0

Native RabbitMQ Stream consumers read logs by **offset**, unlike AMQP 0-9-1 queues that settle deliveries with `basicAck`. When stopping a stream consumer, stop receiving, persist offsets/consumer state per your strategy, and plan for replay on restart. Messages do not vanish from a stream simply because a consumer processed them. Writing to the DB before checkpointing the offset still produces duplicate replays on restart.

RabbitMQ AMQP 1.0 uses distinct **links and settlements**; AMQP 1.0 `RabbitAmqpTemplate`/listener containers should not be configured using AMQP 0-9-1 `SimpleMessageListenerContainer` setters. The principles remain identical: drain receivers, wait for durable business work, handle unsettled deliveries, and verify reconnect/redelivery behavior for your implementation.

## 11. Observability: "Consumer Count Dropped" Does Not Mean Drained

```mermaid
flowchart LR
    A["SIGTERM / draining"] --> B["Cancel consumer"]
    B --> C["Broker consumer count drops"]
    B --> D["In-flight handlers finish / timeout"]
    D --> E["ACK or channel close"]
    E --> F["Ready/unacked and redeliveries change"]
    C --> G["Dashboard / deployment gate"]
    F --> G
```

Monitor signals across **both broker and application**:

| Signal | Source | Interpretation |
|---|---|---|
| Consumer count per queue | RabbitMQ Management/Prometheus | Shows registered consumers; does not prove handlers committed/ACKed. |
| `messages_ready` | RabbitMQ | Waiting queue backlog; may rise when unacked deliveries requeue on close. |
| `messages_unacknowledged` | RabbitMQ | Dispatched deliveries awaiting ACK; may span multiple pods/channels. |
| Redelivery rate | RabbitMQ/metrics | Spikes during rollouts often indicate channels closed before ACK. |
| In-flight business handler count | Application Micrometer | Handlers actively running on a pod; use a gauge with low-cardinality labels. |
| Handler duration p95/p99 | Application | Guides `shutdownTimeout` and termination grace sizing. |
| DB commits + duplicate skips | Application/DB | Verifies business effects never duplicate despite redeliveries. |
| Stop callback duration/timeouts | Application logs/metrics | Measures consumer drain time and whether drains exceed deadlines. |
| DLQ depth and oldest message age | RabbitMQ | Reveals poison messages or retries piling up after rollout. |

Never attach `messageId`, `operationId`, or `customerId` as **labels** on Micrometer metrics: cardinality explodes rapidly. Keep IDs in access-controlled traces/logs; restrict metric labels to whitelisted `service`, `listener_group`, `outcome`, and `reason`.

### 11.1. A Checklist to Confirm Draining Completed

After a stop command is accepted, verify **together**:

1. Listener containers entered stopped/draining state and stopped receiving new deliveries.
2. In a fully graceful stop, active handler count on the pod reached **0** and corresponding ACKs were sent before channels closed.
3. The broker no longer lists consumers for the old pod; any unacked deliveries requeued on channel closure were **processed successfully by remaining consumers**.
4. Total **unique business effects** did not inflate with duplicates when checked by `operationId`.
5. No abnormal spikes appeared in DLQ depth, retries, or stagnant backlog.

`messages_unacknowledged=0` across the entire queue **is not required** while other pods keep working. Separate cluster-wide queue metrics from per-connection/channel/pod metrics, and never declare "drain succeeded" just because one snapshot showed `consumers=0`.

## 12. Testing Shutdown Against a Real Broker, Not Just Mocked Lifecycles

To test requeue/ACK mechanics, use real RabbitMQ (e.g., Testcontainers), a real test database, and listeners controllable via `CountDownLatch` or Awaitility. A unit test calling `registry.stop()` without a broker only tests Spring wiring—it does **not** prove delivery redelivery.

### 12.1. Case A — Completes Before Deadline

1. Test creates a dedicated queue with known consumer count and prefetch; listener receives `M1` and **blocks at a failpoint before DB commit**.
2. Publish `M1` and wait on a latch confirming the handler received it; avoid `Thread.sleep()`.
3. From another thread, call `container.stop(callback)`; the listener must receive no new messages once cancellation takes effect.
4. Release the latch so the listener commits the DB and returns; under AUTO ACK, the container sends ACK afterward.
5. Await the stop callback, assert `M1` produced 1 business effect, no redelivery of `M1` remains, and the stopped listener receives nothing further.

This is a **multi-threaded coordination test**: do not call a blocking stop on the thread holding the latch while waiting for the handler to release itself. Exact callback/deadline APIs must match your container version.

### 12.2. Case B — Deadline Expires, Broker Redelivers

1. Listener A receives `M2`, writes/commits business state, and pauses **before ACK**, or runs past shutdown timeout.
2. Stop listener/container A and simulate channel/connection closure in the test environment without killing the entire broker.
3. Active listener B receives `M2` or the redelivered message; assert the dedupe record blocks a second side effect.
4. Inspect `redelivered` (where available) alongside metrics/DB state, confirming the broker requeued due to **unacked channel closure**.

If test A uses `AcknowledgeMode.AUTO`, injecting a failpoint "after commit, before ACK" inside the container is awkward; build a **manual ACK** test listener to control this window deterministically. Never rely on firing random `SIGKILL`s hoping to hit the few milliseconds between commit and ACK.

### 12.3. Case C — Readiness False While AMQP Still Delivers

1. Publish `ReadinessState.REFUSING_TRAFFIC` while the listener is running.
2. Publish a test message; observe the listener still receives it because HTTP readiness does not send `basic.cancel`.
3. Call stop explicitly via the registry/container, await the callback, and prove the listener stops receiving new deliveries.

This test is especially valuable for teams experienced with HTTP graceful shutdown who are newer to message workers.

### 12.4. Case D — Rolling Deployment with High Prefetch

1. Run at least two consumers—one on pod A, one on pod B—with a known prefetch.
2. Publish N messages with distinct `operationId`s and deliberately stall some handlers on A.
3. Drain A; keep B consuming and count unique business outcomes.
4. Check total completed work, redeliveries, backlog age, and whether A drained cleanly before the grace deadline.

Do not assert strict global ordering when prefetch, concurrency, requeue, or retries are involved; RabbitMQ can reorder redeliveries. Assert **the set of processed IDs**, final business effect counts, and core business invariants.

### 12.5. Additional Tests for Batching, RPC, and Transactions

| Feature | Failure Window to Test | Assertion |
|---|---|---|
| Consumer batch | 2/5 items committed, timeout, then delivery requeues. | Per-item idempotency; clear DLQ/partial-failure policy. |
| Manual ACK | Channel closes before `basicAck`; ACK with old tag after reconnect. | Never ACK on old channel; redelivery handled safely. |
| RPC reply | Server commits before replying, pod terminates. | Caller timeout gets UNKNOWN status; reconciliation query works. |
| External API side effect | Payment call succeeds before ACK, redelivers. | Same idempotency key prevents double charging. |
| RabbitMQ unavailable on shutdown | ACK/close/reconnect fails. | Uncommitted jobs are not marked complete; recovers when broker returns. |

## 13. Operational Runbook for a Rollout

### Before Rollout

1. Verify RabbitMQ queue type, DLQ, message durability, retry/backoff, and idempotency. Record baseline `messages_ready`, `messages_unacknowledged`, consumer count, handler p99, and DLQ rate.
2. Confirm `shutdownTimeout`, lifecycle timeout, and Kubernetes termination grace **properly nest** per design.
3. Verify new code is compatible with existing event schemas, bindings, and queues. Never introduce incompatible queue arguments in the same rollout without a migration plan.
4. Ensure remaining replicas have capacity while a pod drains; configure `maxUnavailable` and `maxSurge` per SLA.

### During Rollout

1. Stop new HTTP traffic if the app serves ingress; **explicitly stop listener containers** to drain RabbitMQ consumers.
2. Allow in-flight handlers to commit and ACK within the wait window. Keep databases, connection factories, and executors alive until handlers finish.
3. If timeout expires, treat channel closure and unacked redelivery as an **expected failure path**, not a surprise. Watch duplicate rates, requeues, backlog, and DLQ.
4. Mark new pods ready only once RabbitMQ connections and expected consumers are working; readiness should reflect capacity to process work, not just an open HTTP socket.

### After Rollout

1. Verify consumer count matches target and no old pods or "zombie consumers" remain holding unacked messages.
2. Compare throughput, processing latency, queue age, DLQ, and dedupe rates against baseline.
3. Sample `operationId`s across logs/DB to verify zero lost side effects and zero duplicate business outcomes.
4. If the rollout fails, rollback plans must cover **event schema and idempotency compatibility**: old consumers may receive messages emitted by the new producer.

### Failure Decision Matrix

| Symptom | Likely Cause | Priority Action |
|---|---|---|
| Pod drains slowly, backlog stays flat | Handlers exceed p99, slow DB, huge prefetch, or prolonged retries. | Measure in-flight/p99, adjust budgets; consider checkpointing or safe requeue. |
| Consumer count drops, unacked spikes then flips to ready | Channels closed, broker redelivered unacked messages. | Check redeliveries/dedupe; confirm remaining workers absorb load. |
| Duplicate DB updates after deployment | Committed before ACK without idempotent consumer. | Block duplicate business effects first; deploy inbox/unique constraints. |
| Lost events when worker dies | Auto-ack (`NONE`) mode or ACKing before durable commit. | Fix ACK boundary; locate source for backfill/replay, don't just raise timeouts. |
| Readiness false yet RabbitMQ keeps delivering | HTTP readiness does not control AMQP consumers. | Stop registry/containers; add drain choreography. |
| `PRECONDITION_FAILED` or channel closed | ACK on wrong channel/invalid tag, broker consumer timeout, or topology conflict. | Inspect delivery tags, reconnects, consumer timeout, and broker logs. |
| HPA scale-in causes RPC timeouts | Worker stopped before replying; direct reply-to lacks reply persistence. | Fix drain order, timeouts/compensation, and idempotent RPC. |

## 14. Misconceptions to Avoid

| Misconception | Reality |
|---|---|
| "Readiness false makes RabbitMQ stop sending." | Readiness is orchestration/HTTP; AMQP consumers must be canceled/stopped. |
| "`container.stop()` ACKs all waiting messages." | Stop governs consumer lifecycle; only actually ACKed deliveries are settled by the broker. |
| "`basic.cancel` immediately returns all unacked messages to ready." | Cancel stops new deliveries; delivered messages stay unacked until ACKed or channel closes. |
| "Channel closed after timeout means messages finished." | Unacked messages may requeue; DB may or may not have committed—idempotency is required. |
| "`NONE` is the fastest and safest shutdown mode." | RabbitMQ automatic ack loses messages whenever a worker dies mid-delivery. |
| "`@Transactional` makes DB commit and ACK atomic." | Two separate systems do not share an automatic atomic transaction; duplicate/loss windows remain. |
| "Prefetch 100 means 100 handlers run in parallel." | Prefetch caps unacked deliveries, not concurrent business threads. |
| "Pod termination grace 90s guarantees every 90s task finishes." | SIGKILL/node failure, multiple phases, preStop, and connection drops can still interrupt work. |
| "Consumer count 0 means data is safe." | Must still check DB commits, unacked/requeues, replies, DLQ, and side effects. |
| "Retries alone prevent message loss or duplicates." | Retries can create duplicates; you need outbox/idempotency and clear ACK boundaries. |

## 15. Decision Checklist and Summary

Before declaring a Spring AMQP application ready for rolling deployments and scale-in, answer:

1. **Listener ownership:** which listeners are managed by `RabbitListenerEndpointRegistry`, and which are manually created or use other protocols?
2. **Stop mechanics:** how are new deliveries halted, in-flight handlers awaited, and channel closures time-bounded?
3. **ACK semantics:** are you using `AUTO`, `MANUAL`, or `NONE`? If the DB commits and ACK fails, is the handler idempotent?
4. **Prefetch/batch:** how many unacked deliveries can each pod hold? Are there batched items, manual multiple ACKs, or untracked async threads?
5. **Time budget:** do `shutdownTimeout`, lifecycle phase timeouts, `preStop`, and Kubernetes grace align with handler p99?
6. **Availability:** does readiness=false actually pair with stopping AMQP consumers, or only halt HTTP?
7. **Observability:** are you tracking drain duration, in-flight count, unacked, redeliveries, backlog, DLQ, and business deduplication?
8. **Resilience tests:** have you injected faults before/after DB commit, before ACK, and via pod SIGKILL to verify final state?

**Conclusion:** Gracefully stopping a Spring AMQP worker is a **stateful consumer-draining workflow**, not merely a JVM exit command. Stop dispatching new deliveries, give active handlers enough time to commit and ACK, tear down resources in lifecycle order, and accept redelivery of unacked work when forced to stop abruptly. `shutdownTimeout`, `forceCloseChannel`, `RabbitListenerEndpointRegistry`, Spring Boot lifecycle, and Kubernetes termination grace must align. Alongside `RabbitTemplate`, `@RabbitListener`, exchanges, queues, bindings, retries, and DLQs, **the ultimate guarantee rests on idempotently processed business data**, never on assuming shutdown always finishes every message once.

### References

- [Spring AMQP — Message Listener Containers](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): `SimpleMessageListenerContainer`, consumer lifecycle, ACK, and shutdown.
- [Spring AMQP — Using Container Factories](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/using-container-factories.html): listener factory configuration and container customizers.
- [Spring AMQP — Annotation-Driven Listener Endpoints](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven.html): `@RabbitListener`, registry, container IDs, and runtime control.
- [Spring AMQP — Choosing a Container](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/choose-container.html): differences between Simple and Direct listener containers.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): acknowledgments, channel closure, redelivery, and prefetch behavior.
- [RabbitMQ — Consumer Guide](https://www.rabbitmq.com/docs/consumers): consumer cancellation, consumer timeout, and redelivery semantics.
- [Spring Boot — Graceful Shutdown](https://docs.spring.io/spring-boot/reference/web/graceful-shutdown.html): `server.shutdown`, lifecycle timeouts, and shutdown timing.
- [Kubernetes — Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/): SIGTERM, preStop, termination grace, and terminating state.
- [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/): rolling updates, `maxSurge`, and `maxUnavailable`.

# Listener Idle Events and Consumer Failure Events

## 1. Why Observe Consumer Lifecycle, Not Just Message Counts?

In the **Observability** chapter of the **SPRING_AMQP** module, we use RabbitMQ through `RabbitTemplate`, `@RabbitListener`, exchanges, queues, and bindings to build asynchronous processing flows. Even with publisher confirms, consumer acknowledgments, retries, and dead-lettering, a system still needs to know **whether consumers are actively working or have stopped receiving messages**.

Suppose a payment-processing application consumes events from queue `payments.events.q`. When a dashboard shows **zero messages processed for 5 minutes**, at least four distinct situations can be happening:

1. **Normal:** no new payment events arrived, the queue is empty, and consumers are healthy.
2. **Abnormal consumer idleness:** publishers are still sending and the queue has a backlog, yet the listener receives no deliveries.
3. **Consumer failure:** the RabbitMQ connection closed, the queue is missing, permissions failed, or consumer registration failed.
4. **Application stuck in processing:** the listener received earlier messages and hung on a database/API call; unacked count rises while completion rate drops.

Counting messages/second alone cannot distinguish those causes. Spring AMQP emits **application events** from listener containers to observe **periods without deliveries** and **consumer or container lifecycle failures**. Two core events in this lesson:

- `ListenerContainerIdleEvent`: the container has **received no new deliveries** for the configured interval.
- `ListenerContainerConsumerFailedEvent`: a consumer in the listener container encountered a failure, carrying a reason, exception, and `fatal` flag.

> **Most important point:** *Idle* does not automatically mean "the queue has no messages", and *consumer failed* does not mean "a business message threw an error". You must combine these events with RabbitMQ state, ready/unacked counts, throughput, latency, and recovery history before firing accurate alerts.

This lesson covers how to enable and handle both event types, Java examples with `@EventListener`, metric instrumentation, low-noise alerting, safe container stop/restart handling, and realistic test scenarios.

## 2. Distinguishing Three Failure Layers

In a Spring AMQP pipeline, failures happen across three distinct boundaries:

| Layer | Examples | How to observe and respond |
| --- | --- | --- |
| **Message processing** | Invalid JSON, business validation error, DB timeout inside `@RabbitListener` | `ErrorHandler`/retry interceptor, ack/nack/requeue, DLQ, listener metrics, and business logs |
| **Consumer lifecycle** | Connection loss, unable to subscribe to queue, consumer canceled, startup/recovery error | `ListenerContainerConsumerFailedEvent`, started/restarted/stopped events, broker connections/consumers |
| **Traffic / activity** | No new messages, producer stopped sending, listener idle for a period | `ListenerContainerIdleEvent`, publish/deliver rates, queue ready/unacked, time since last business success |

A listener throwing an exception on a message **does not necessarily** kill the consumer. The container can handle it via retry, reject, or dead-lettering and keep consuming subsequent messages. Never build a "catch all business errors" alert solely on `ListenerContainerConsumerFailedEvent`.

Conversely, a consumer can receive zero messages because the queue is missing or the connection failed while **zero `@RabbitListener` methods are ever invoked**. Monitoring only inside business code misses that completely.

### Relationship Diagram

```mermaid
flowchart TD
    P["RabbitTemplate<br/>publish"] --> X["RabbitMQ<br/>exchange -> queue"]
    X --> C["Listener container<br/>consumer lifecycle"]
    C -->|Delivery received| L["@RabbitListener<br/>business processing"]
    C -->|No deliveries<br/>past idleEventInterval| I["ListenerContainerIdleEvent"]
    C -->|Consumer down /<br/>startup or recovery error| F["ListenerContainerConsumerFailedEvent"]
    L -->|Success| A["ACK and business metrics"]
    L -->|Error| E["ErrorHandler / retry / NACK / DLQ"]
    I --> O["Event observer<br/>metrics + logs"]
    F --> O
    E --> O
    O --> D["Dashboard + alerts<br/>combined with RabbitMQ metrics"]
```

## 3. `ListenerContainerIdleEvent`: What Does Container "Idle" Mean?

Spring AMQP has supported `ListenerContainerIdleEvent` since version **1.6**. When `idleEventInterval` (in **milliseconds**) is configured, the listener container publishes an event after that duration passes **without a message delivery**. While remaining idle, the event fires repeatedly **at the configured interval**.

Example with `idleEventInterval=60000`:

```text
00:00  Consumer receives the last message
01:00  No new delivery -> ListenerContainerIdleEvent
02:00  Still no delivery -> another ListenerContainerIdleEvent
03:00  Consumer receives a new message -> idle interval resets
04:00  If still no new message -> next event can fire
```

These timestamps are illustrative; real timing depends on how the container pulls messages, schedulers, timeouts, thread scheduling, and system load. It is **not** a millisecond-exact stopwatch.

### 3.1. What Idle Events Tell You—and What They Don't

**An idle event tells you:**

- The monitored listener container received no new messages per its idle criteria over the reported interval.
- You can identify the specific listener/container via `listenerId` and its watched queues.
- It provides a signal for dashboards and anomaly-detection workflows.

**An idle event does NOT prove:**

- That the queue is actually **empty**. The broker may hold a backlog while the consumer is temporarily unable to receive.
- That all prior messages were **ACKed** or business-committed.
- That producers are healthy; a stopped producer also makes consumers idle.
- That the consumer is **healthy** merely because an idle event fired. Cross-check failure/lifecycle events and container status.
- That if the container has **completely stopped**, an idle event will keep firing. Absence of events is not proof of health.

**Two very different situations:** after 60 seconds idle, if `messages_ready=0`, `messages_unacknowledged=0`, and no traffic is expected, that is likely normal. If `messages_ready=10_000` and publishers are sending yet no deliveries arrive, investigate consumers, vhost permissions, connections, prefetch, and queue status.

### 3.2. Fields Available on the Event

| Property / method | Meaning | Note |
| --- | --- | --- |
| `getSource()` | The listener container instance that emitted the event | Useful to filter for the exact container |
| `getListenerId()` | `@RabbitListener` ID or container bean name | Can be `null` if no ID was assigned |
| `getIdleTime()` | Calculated idle duration, **milliseconds** | Not total time messages waited in the queue |
| `getQueueNames()` | Queues watched by the container | May list multiple queues; do not infer every queue is empty |
| `getTimestamp()` | Spring application event timestamp | When the event object was created; not when the broker got the last message |

These methods belong to `org.springframework.amqp.rabbit.listener.ListenerContainerIdleEvent`.

### 3.3. Where to Enable Idle Events?

This event is **not enabled by default with a custom interval**. Configure `idleEventInterval` on the listener container or factory. Three common paths:

- `SimpleMessageListenerContainer.setIdleEventInterval(60000L)` when constructing a container manually.
- `SimpleRabbitListenerContainerFactory.setIdleEventInterval(60000L)` when using `@RabbitListener` with a dedicated factory.
- XML config `idle-event-interval="60000"` on the matching listener container.

With multiple factories, each container can use its own `idleEventInterval`. Avoid enabling it only on a factory that your endpoint never uses.

## 4. Complete Example: Topology, Listener Factory, and `@RabbitListener`

These snippets use **Spring AMQP 3.2.x with Spring Boot 3.x / Java 17+** as a reference, and the core APIs exist across many Spring AMQP versions. You need `spring-boot-starter-amqp`. To export Micrometer metrics, add `spring-boot-starter-actuator` and a Prometheus registry when deploying with Prometheus.

### 4.1. Creating the Exchange, Queue, and Binding

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class PaymentQueueTopology {

    @Bean
    DirectExchange paymentsExchange() {
        return new DirectExchange("payments.x", true, false);
    }

    @Bean
    Queue paymentsEventsQueue() {
        return QueueBuilder.durable("payments.events.q").build();
    }

    @Bean
    Binding paymentBinding(Queue paymentsEventsQueue,
                           DirectExchange paymentsExchange) {
        return BindingBuilder.bind(paymentsEventsQueue)
                .to(paymentsExchange)
                .with("payment.completed");
    }
}
```

A durable queue only gives the queue definition durability; it does not guarantee persistent messages or quorum replication by itself. Event observation **does not replace** publisher confirms, retries, DLQs, and idempotency required in real applications.

### 4.2. Defining a Listener Factory with an Idle Interval

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class PaymentListenerConfig {

    @Bean("observedPaymentListenerFactory")
    SimpleRabbitListenerContainerFactory observedPaymentListenerFactory(
            ConnectionFactory connectionFactory) {

        var factory = new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);

        // Purely an observation threshold; not a business timeout.
        factory.setIdleEventInterval(30_000L);

        factory.setConcurrentConsumers(2);
        factory.setMaxConcurrentConsumers(2);
        factory.setPrefetchCount(10);

        // Spring AUTO: listener succeeds -> container ACKs.
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        return factory;
    }
}
```

**Key points to understand:**

- `setIdleEventInterval(30_000L)`: container can emit an idle event after ~30 seconds without a delivery, and keep emitting while idle.
- `setConcurrentConsumers(2)`: two consumers per instance on `SimpleMessageListenerContainer`; not two cluster nodes.
- `setPrefetchCount(10)`: each consumer can hold several unacked deliveries; not an idle timeout.
- `AcknowledgeMode.AUTO` means the Spring container actively ACKs/NACKs, unlike RabbitMQ auto-ack (`NONE`).
- **Never set the interval absurdly low** (e.g., 1 ms) just to get more events: frequent events and repeated logs create needless monitoring overhead.

When using Spring Boot's default factory, configure via the properties matching your **Boot version**; the example above uses a Java factory intentionally to avoid confusion over `spring.rabbitmq.listener.simple.*` properties across versions.

### 4.3. Listener with a Stable ID

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class PaymentEventsConsumer {
    private final PaymentAuditService auditService;

    PaymentEventsConsumer(PaymentAuditService auditService) {
        this.auditService = auditService;
    }

    @RabbitListener(
            id = "paymentsWorker",
            queues = "payments.events.q",
            containerFactory = "observedPaymentListenerFactory")
    public void handle(String paymentId) {
        // Synchronous call: commit DB before returning.
        auditService.recordOnce(paymentId);
    }
}
```

`PaymentAuditService.recordOnce` is a project-implemented business service that should use a transaction and an idempotency key on `paymentId`. On business errors, let exceptions propagate to container/retry handling instead of swallowing them and returning normally.

**Why set `id="paymentsWorker"`?** With multiple listeners, a stable ID lets you filter events and tag metrics cleanly. Never use auto-generated IDs or per-message random UUIDs as metric labels.

## 5. Receiving `ListenerContainerIdleEvent` with `@EventListener`

Spring publishes these through **Spring `ApplicationEvent`**, not a RabbitMQ exchange or queue. It is an **in-process `ApplicationContext` event**; nothing extra is published to the broker just because you attach `@EventListener`.

### 5.1. Filtering for Only the Target Listener

```java
import java.util.Arrays;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.rabbit.listener.ListenerContainerIdleEvent;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class PaymentIdleLogger {
    private static final Logger log =
            LoggerFactory.getLogger(PaymentIdleLogger.class);

    @EventListener(condition = "event.listenerId == 'paymentsWorker'")
    public void onIdle(ListenerContainerIdleEvent event) {
        log.info("Rabbit listener idle: listener={}, idleMs={}, queues={}",
                event.getListenerId(),
                event.getIdleTime(),
                Arrays.toString(event.getQueueNames()));
    }
}
```

The `event.listenerId == 'paymentsWorker'` condition uses **Spring Expression Language** to run only for the target listener ID. Without the condition, the handler receives idle events from **every listener container** in the same `ApplicationContext`.

In a single-listener app, an unfiltered `@EventListener` still works, but once you expand to 10 queues it mixes logs together. With multiple queues on one container, do not report "queue A is idle" solely from a container-level event watching A and B together: verify container semantics and per-queue metrics.

### 5.2. Counting Events Without Exploding Metric Cardinality

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.amqp.rabbit.listener.ListenerContainerIdleEvent;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class PaymentIdleMetrics {
    private final Counter idleEvents;

    PaymentIdleMetrics(MeterRegistry meters) {
        this.idleEvents = Counter.builder("app.rabbit.listener.idle.events")
                .tag("listener", "paymentsWorker")
                .description("Number of container idle notifications")
                .register(meters);
    }

    @EventListener(condition = "event.listenerId == 'paymentsWorker'")
    public void countIdle(ListenerContainerIdleEvent event) {
        idleEvents.increment();
    }
}
```

The `app.rabbit.listener.idle.events` counter here is an **application-defined metric**, **not a default metric created by Spring AMQP**. Because the event repeats at every interval while idle, this counter tracks **notification count**, not **active → idle state transitions** and not how long the queue stayed empty.

If you want "idle transitions" or "time since last message received", track **separate state** and detect when activity resumes rather than simply incrementing a counter on every event.

### 5.3. Receiving Events via `ApplicationListener`

An alternative to annotations:

```java
import org.springframework.amqp.rabbit.listener.ListenerContainerIdleEvent;
import org.springframework.context.ApplicationListener;
import org.springframework.stereotype.Component;

@Component
class IdleApplicationListener
        implements ApplicationListener<ListenerContainerIdleEvent> {

    @Override
    public void onApplicationEvent(ListenerContainerIdleEvent event) {
        if (!"paymentsWorker".equals(event.getListenerId())) {
            return;
        }
        // Short handling: log, increment counter, or enqueue event for a monitor.
    }
}
```

**This is an alternative example**; you do not need to register `PaymentIdleLogger`, `PaymentIdleMetrics`, and `IdleApplicationListener` all at once. If multiple observers are registered intentionally, each receives the same event—do not double-count them into one total metric.

## 6. `ListenerContainerConsumerFailedEvent`: How Consumers Fail

Spring AMQP has supported `ListenerContainerConsumerFailedEvent` since **1.5**. The container publishes it when a **consumer** fails. This is invaluable for pinpointing why messages stopped arriving—such as failing to subscribe to a queue, broken RabbitMQ connections, or permission/queue-declaration issues.

The event is in `org.springframework.amqp.rabbit.listener` and provides:

| API | Value | How to use |
| --- | --- | --- |
| `getSource()` | Listener container emitting the event | Match against container/ID via registry |
| `getReason()` | Description of why the consumer failed | Log after sanitization; never use verbatim as a metric label |
| `isFatal()` | `true` when the error is considered fatal; `false` when recoverable | Tier alert severity; do not treat as an absolute system guarantee |
| `getThrowable()` | Associated Exception/Throwable; may be null | Log root cause and classify exception |
| `getTimestamp()` | Time the event was created | Useful for building an incident timeline |

**Meaning of the `fatal` flag:**

- `fatal=true`: the container considers the failure severe in that context and normally **does not retry startup** under the same recovery loop. Inspect container state and exact configuration.
- `fatal=false`: the container may attempt recovery. In `SimpleMessageListenerContainer`, retries follow `recoveryInterval` or `recoveryBackoff`; in `DirectMessageListenerContainer`, checks/recovery tie to `monitorInterval`.

This is **not** a taxonomy for per-message JSON/DB errors. `fatal=false` does not mean zero user impact, and `fatal=true` does not by itself explain every root cause.

### 6.1. Safely Handling Failure Events

`ListenerContainerConsumerFailedEvent` does not have `getListenerId()` like idle events do. Rather than assuming it exists, **compare the event source** against the container in `RabbitListenerEndpointRegistry`:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.rabbit.listener.ListenerContainerConsumerFailedEvent;
import org.springframework.amqp.rabbit.listener.RabbitListenerEndpointRegistry;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class PaymentConsumerFailureObserver {
    private static final Logger log =
            LoggerFactory.getLogger(PaymentConsumerFailureObserver.class);

    private final RabbitListenerEndpointRegistry listenerRegistry;
    private final Counter recoverableFailures;
    private final Counter fatalFailures;

    PaymentConsumerFailureObserver(
            RabbitListenerEndpointRegistry listenerRegistry,
            MeterRegistry meters) {
        this.listenerRegistry = listenerRegistry;
        this.recoverableFailures =
                Counter.builder("app.rabbit.consumer.failures")
                        .tag("listener", "paymentsWorker")
                        .tag("fatal", "false")
                        .register(meters);
        this.fatalFailures =
                Counter.builder("app.rabbit.consumer.failures")
                        .tag("listener", "paymentsWorker")
                        .tag("fatal", "true")
                        .register(meters);
    }

    @EventListener
    public void onFailure(ListenerContainerConsumerFailedEvent event) {
        var target = listenerRegistry.getListenerContainer("paymentsWorker");
        if (target == null || event.getSource() != target) {
            return;
        }

        if (event.isFatal()) {
            fatalFailures.increment();
            log.error("Rabbit consumer fatal: listener={}, reason={}",
                    "paymentsWorker", event.getReason(),
                    event.getThrowable());
        }
        else {
            recoverableFailures.increment();
            log.warn("Rabbit consumer failed: listener={}, reason={}",
                    "paymentsWorker", event.getReason(),
                    event.getThrowable());
        }
    }
}
```

**Explanation:**

- `RabbitListenerEndpointRegistry.getListenerContainer("paymentsWorker")` returns the container backing the `@RabbitListener` with that ID. Registry-managed containers may **not be standalone named Spring beans** you can autowire by name.
- `event.getSource()` is the container instance emitting the event. Object-identity comparison cleanly filters events from the chosen endpoint without guessing names via `toString()`.
- Metrics use only `listener` and `fatal` tags with **small, stable value sets**. Never put `reason`, dynamic exception names, request-scoped queue names, or `messageId` into labels.
- In production, review exception logs and verbatim `reason` strings because they can contain endpoints, usernames, or infra details; never log secrets or sensitive data.
- When a shared broker outage hits an app with multiple consumers, **multiple failure events can fire**. The counter counts events, **not independent incidents**.

To observe all containers globally, implement `ApplicationListener<ListenerContainerConsumerFailedEvent>` and classify via `getSource()`/the registry instead of watching only one listener.

### 6.2. One Broker Incident Can Make Multiple Consumers Report Failures

Suppose `concurrentConsumers=4`:

```text
10:00:00 RabbitMQ connection lost
10:00:01 Consumer #1 failed (non-fatal)
10:00:01 Consumer #2 failed (non-fatal)
10:00:02 Consumer #3 failed (non-fatal)
10:00:02 Consumer #4 failed (non-fatal)
10:00:10 Consumers restarted / subscriptions recovered
```

One physical outage can generate four events—and even more across multi-replica clusters. Never fire **four separate urgent pages** and conclude four root causes. Group by service, cluster, time window, exception class, and connection state; cross-check RabbitMQ node health.

### 6.3. Fatal, Non-Fatal, and Configuration Errors

Scenarios to watch:

| Symptom | First check | Related events / metrics |
| --- | --- | --- |
| Broker restarted or network dropped | TCP/TLS, heartbeat, broker logs, reconnects | Non-fatal consumer failures, recovery/restarted, RabbitMQ connection count |
| Queue deleted | Queue name, vhost permissions, `missingQueuesFatal` | `MissingQueueEvent`, failure events, container inactive |
| Exclusive consumer conflict | Is another consumer holding an exclusive queue/consumer? | Failure event, debug logs in Spring AMQP 3.1+ |
| Wrong username/password or vhost | Auth logs, secret rotation, `possibleAuthenticationFailureFatal` | Failure may be fatal or enter recovery depending on container/config |
| Broker resource exhaustion | Memory/disk alarms, blocked connections, queue leader/quorum | Failures or throughput stalls; ready/unacked climbing |
| DB processing hung | HikariCP pending, thread dumps, HTTP timeouts, high unacked | May produce **zero consumer failed events** |
| Repeated JSON parse errors | Converter/error handler, DLQ, retry policy | Message-level failures, not necessarily consumer failures |

Do not judge fatal vs. non-fatal solely from the "exception class" without inspecting `missingQueuesFatal`, `possibleAuthenticationFailureFatal`, container type, and timing (startup vs. runtime).

## 7. Other Lifecycle Events Completing the Timeline

Spring AMQP also emits these lifecycle events:

| Event | When is it useful? | Notes |
| --- | --- | --- |
| `AsyncConsumerStartedEvent` | A new consumer started | Confirms startup signal |
| `AsyncConsumerRestartedEvent` | Consumer restarted after an error | Applies to `SimpleMessageListenerContainer` |
| `AsyncConsumerStoppedEvent` | Consumer stopped | Applies to `SimpleMessageListenerContainer` |
| `AsyncConsumerTerminatedEvent` | Consumer exited normally | Separates planned stop from failure |
| `ConsumeOkEvent` | Broker confirmed `basic.consume` | Carries queue name and consumer tag |
| `MissingQueueEvent` | Container detected a missing queue | Aids topology investigation |
| `ListenerContainerIdleEvent` | No message deliveries over interval | Not equivalent to consumer failure |
| `ListenerContainerConsumerFailedEvent` | Consumer encountered an error | Carries reason, throwable, fatal |

**Container type note:** `SimpleMessageListenerContainer` (SMLC) and `DirectMessageListenerContainer` (DMLC) manage consumers and threads differently. Do not assume both emit identical lifecycle events. `AsyncConsumerRestartedEvent` and `AsyncConsumerStoppedEvent` are specifically documented for SMLC.

### Recovery Timeline

```mermaid
sequenceDiagram
    participant B as RabbitMQ
    participant C as Spring Listener Container
    participant O as Event Observer
    B--xC: Connection lost
    C->>O: ListenerContainerConsumerFailedEvent(fatal=false)
    Note over C: Recovery/backoff or monitorInterval
    C->>B: Reconnect, basic.consume
    B-->>C: consume-ok
    C->>O: ConsumeOkEvent / restarted event depending on container
    Note over C: No new messages within idleEventInterval
    C->>O: ListenerContainerIdleEvent
```

**Never treat a restarted event alone as proof the whole pipeline recovered.** Verify an actual message is received and ACKed, check publisher confirms, queue leader/quorum state, and downstream health.

## 8. How Recovery Settings Affect Failure Events

Key differences between the two container types:

| Attribute | `SimpleMessageListenerContainer` | `DirectMessageListenerContainer` |
| --- | --- | --- |
| Receive model | Consumer via internal queue and container worker threads | Closer to client callbacks, sharing client threads |
| Scaling concurrency | `concurrentConsumers`, `maxConcurrentConsumers` | `consumersPerQueue` |
| Non-fatal recovery | `recoveryInterval` or `recoveryBackoff` | `monitorInterval` checks failed consumers |
| Idle checks | Container's `idleEventInterval` | `idleEventInterval` paired with DMLC's monitor/scheduler |
| Restart tracking | Has `AsyncConsumerRestartedEvent` | Do not rely on SMLC-specific events |

Example creating a standalone SMLC without annotations (to illustrate properties):

```java
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.listener.SimpleMessageListenerContainer;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageListener;
import org.springframework.context.annotation.Bean;

@Bean
SimpleMessageListenerContainer directSmlcExample(
        ConnectionFactory connectionFactory) {

    var container = new SimpleMessageListenerContainer(connectionFactory);
    container.setQueueNames("payments.events.q");
    container.setMessageListener((MessageListener) message -> {
        // Replace with business service, processed synchronously.
        String payload = new String(message.getBody(),
                java.nio.charset.StandardCharsets.UTF_8);
        System.out.println(payload);
    });
    container.setIdleEventInterval(30_000L);
    container.setRecoveryInterval(5_000L);
    return container;
}
```

**Do not enable `directSmlcExample` and Section 4's `@RabbitListener` at the same time on the same queue** if you intend to observe a single consumer: they will compete for messages.

In the main lab, we use Section 4's factory, so the SMLC snippet only demonstrates setting `setRecoveryInterval` on a manually managed container. For DMLC, configure `monitorInterval`/`TaskScheduler` via `DirectRabbitListenerContainerFactory`, and never copy SMLC's `setRecoveryInterval` onto DMLC.

### 8.1. Fatal Does Not Mean "Never Retrying", Non-Fatal Does Not Mean "Working"

Some startup errors can be treated as fatal and halt the application context or container depending on `missingQueuesFatal` or `possibleAuthenticationFailureFatal`. Conversely, when recovery is allowed, a container may retry forever with backoff, leaving the app **running** yet **consuming zero messages**.

That is why you must check **liveness, readiness, and active consumer status** separately. A container can be inactive while the JVM stays up. A non-fatal consumer may recover quickly, yet if it cycles through failure-recovery nonstop it still violates SLOs.

## 9. Avoiding Dangerous Operations Inside `@EventListener`

### 9.1. Do Not Call `container.stop()` Directly Inside an Idle Event

Per Spring AMQP documentation, if you use idle events to stop a container, **do not call `container.stop()` directly on the thread publishing the event from the listener**. Doing so can introduce delays, noisy logs, or hard-to-diagnose deadlocks.

Instead of stopping synchronously, hand the decision off to a **separate orchestration thread**. Conceptual flow:

```text
ListenerContainerIdleEvent
    -> EventListener records metric, signals control executor
    -> Control executor evaluates policy / queue state
    -> RabbitListenerEndpointRegistry.getListenerContainer("paymentsWorker")
    -> stop() or start() under a guarded decision
```

**Never auto-stop a consumer just because one idle event fired**: in low-traffic systems, idleness is normal. Once stopped, a container may **stop emitting idle events** to wake itself back up; you need a separate scheduler/controller or operator action to restart it at the right time.

### 9.2. Event Listeners Must Be Fast and Never Throw Unhandled Exceptions

In default Spring configuration, many application events are dispatched **synchronously** on the publishing thread. A slow `@EventListener` (such as a blocking 10-second HTTP call to a monitoring API) can stall the consumer/container thread itself.

Best practices:

- Record counters/gauges/timestamps and log at an appropriate level **immediately**.
- If external notifications are needed, hand them to a **bounded-queue executor with a saturation policy**, or let Prometheus/Alertmanager scrape metrics.
- Never run `stop()`, heavy DB checks, full queue scans, or blocking HTTP calls inside the event handler.
- Catch/log exceptions inside event handlers so they do not disrupt the container or trigger error loops.
- If using `@Async`, remember exceptions in async event handlers do not return to the caller thread; add an `AsyncUncaughtExceptionHandler` or dedicated error metrics.

### 9.3. Do Not Treat ApplicationEvents as a Distributed Event Bus

Spring `ApplicationEvent` exists only inside the running **`ApplicationContext`/JVM**. With 8 deployment replicas, each replica emits idle/failure events for its local containers; no replica sees another replica's events automatically.

For cluster-wide observability:

- Export metrics to Prometheus/OpenTelemetry with bounded `service`, `instance`, `listener`, and `cluster` labels.
- Collect RabbitMQ broker metrics on connections, consumers, and queue depth.
- Attach trace/log context when debugging business messages; never use `messageId` as a metric label.
- Design alerts across replica/service/queue scopes to avoid duplicate pages from one shared broker outage.

## 10. Holistic Observability Using Metrics, Logs, and Broker State

### 10.1. Useful Metric Set

| Source | Metric / information | Purpose |
| --- | --- | --- |
| Application custom | `app.rabbit.listener.idle.events` | Count of container idle notifications |
| Application custom | `app.rabbit.consumer.failures{fatal}` | Count of consumer failure events by severity |
| Application custom | Timestamp of last business success | Computes silence duration of **business completion**, distinct from idle |
| Spring AMQP / Micrometer | Listener success/failure timers | Processing p95/p99 and listener error counts |
| RabbitMQ | `messages_ready` | Messages awaiting delivery |
| RabbitMQ | `messages_unacknowledged` | Unacked deliveries |
| RabbitMQ | Consumer/connection/channel counts | Is the container subscribed or disconnected? |
| RabbitMQ | Publish/deliver/ack/redeliver rates | Are messages arriving, reaching consumers, and settling? |
| RabbitMQ | DLQ depth / dead-letter rate | Are failed messages piling up? |
| App + downstream | DB pool pending, HTTP 429/503, thread pools, GC | Consumers can stall without emitting failure events |

In Spring AMQP you can enable Micrometer/Observation per your version; listener containers emit success/failure timers when Micrometer requirements are met. **Library-provided metric names differ from the custom metrics** in Sections 5 and 6; verify exact exported names via Actuator/Prometheus before writing rules.

### 10.2. Distinguishing Scenarios on Dashboards

| Scenario | Idle events | Consumer failed events | Broker queue / consumer metrics | Initial conclusion |
| --- | --- | --- | --- | --- |
| No traffic, healthy system | May repeat | None | `ready ≈ 0`, `unacked ≈ 0`, expected consumer count | Normal idleness |
| Broker or consumer disconnected | May stop appearing | May spike | Consumer count drops, connection/recovery errors | Investigate connectivity, auth, or topology |
| Listener hung on DB/API | Unreliable indicator of "idle" | Possibly none | `unacked` high, completion rate drops, DB/API slow | Check thread dumps, timeouts, pools |
| Producer stopped sending | Rises per interval | Not necessarily any | Publish rate ≈ 0, `ready ≈ 0` | Investigate upstream if continuous traffic expected |
| Slow consumer, queue backing up | Probably none (still receiving) | None | `ready` climbing, `ack` rate low | Downstream bottleneck, concurrency/throughput |

**Remember:** *no events* does not equal healthy. If the listener was stopped, the process was killed, or event publishing was miswired, the event mechanism itself produces nothing.

## 11. Designing Low-Noise Alerts

### 11.1. Alerting Principles

1. **Idle is a signal, not an incident:** alert only when idleness is **abnormal relative to expected load** and backed by other evidence (producers still publishing, broker backlog growing, consumers not receiving).
2. **Fatal failures need high priority:** inspect promptly because misconfig/vhost/queue errors can prevent automatic recovery; still check current status to avoid stale alerts.
3. **Non-fatal failures need rate and recovery checks:** a single brief disconnect followed by fast recovery can be normal operations; alert when repeated frequently or recovery fails past a threshold.
4. **Missing consumers need an independent alert:** active consumer count below expected or rising queue age detects outages even when zero events fire.
5. **Separate message errors from consumer failures:** track retries/DLQs and listener errors with their own metrics.

### 11.2. Example Alert Conditions (Not Universal Thresholds)

| Hypothetical condition | Action |
| --- | --- |
| `paymentsWorker` idle for 3 intervals **and** broker `ready > 0` sustained, publish rate > 0 | Alert consumer stalled/not receiving; check connections/prefetch/locks |
| `consumer.failures{fatal=true}` increments | Early alert; check container running state and startup logs |
| Repeated non-fatal failures over 10 minutes with unsuccessful restart/recovery | Report connectivity or configuration outage |
| Queue consumer count == 0 for > 2 minutes when service should be up | Alert availability issue |
| `messages_unacknowledged` rising and successful processing rate == 0 | Alert hung handler/downstream, independent of idle events |
| `DLQ depth` rising steadily | Investigate payload format/business errors, not a dead consumer |

Values like 3 intervals, 2 minutes, and 10 minutes are **design examples**; derive yours from real SLOs and traffic patterns. For an hourly batch job, 5 minutes idle is normal. For a continuous payment pipeline, sustained idle with backlog > 0 warrants attention.

### 11.3. Hypothetical PromQL

If the custom metric is exported as `app_rabbit_consumer_failures_total` with label `listener="paymentsWorker"`:

```promql
sum(
  increase(
    app_rabbit_consumer_failures_total{
      listener="paymentsWorker",
      fatal="true"
    }[5m]
  )
) > 0
```

This is an **example following Prometheus's dot-to-underscore naming convention**, not a guarantee of the exact name across every registry/version. Verify `/actuator/prometheus`, labels, and actual metric names. Across replicas, a grouped sum can trigger across multiple pods during one shared broker outage; pair with deduplication and severity rules.

## 12. Testing: Which Events Appear in Each Scenario?

Run exercises against an isolated RabbitMQ instance with Spring Boot, Actuator, and stable listener ID `paymentsWorker`.

### 12.1. Testing Idle Events

1. Start RabbitMQ and create the exchange/queue/binding from Section 4.
2. Set `idleEventInterval=3000` **in test environments only** to shorten the observation cycle.
3. Publish nothing and wait several intervals; check `PaymentIdleLogger` or the counter.
4. Publish one `paymentId` via `RabbitTemplate`, verify `@RabbitListener` succeeds, and confirm the idle timeline resets.
5. Stop publishing and verify idle events resume.
6. Check `getQueueNames()` and `getListenerId()`; add a second listener to verify the filter works cleanly.

Publisher snippet to generate test traffic:

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
class PaymentTestPublisher {
    private final RabbitTemplate template;

    PaymentTestPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public void publish(String paymentId) {
        template.convertAndSend(
                "payments.x", "payment.completed", paymentId);
    }
}
```

### 12.2. Testing Consumer Failure Events

1. Start the app and broker; confirm the listener subscribed.
2. In the test environment, stop the broker or sever the connection between app and broker.
3. Observe `ListenerContainerConsumerFailedEvent`, `getReason()`, `isFatal()`, exceptions, and recovery logs. Do not assume every failure emits the exact same event sequence.
4. Restore the broker and wait for container reconnect; verify consumer count recovers and send a message to confirm processing resumes.
5. Test a missing queue in a separate environment; note `missingQueuesFatal` may fail startup, so configure recovery intentionally before simulating.
6. To test **business handler** errors, intentionally throw an exception in `PaymentAuditService` and verify it enters error handling/retry/DLQ; do **not** expect `ListenerContainerConsumerFailedEvent`.

**Warning:** never delete queues or alter production vhosts to test. Use a test cluster or Testcontainers with clear timeouts and cleanup.

### 12.3. Expected Observations to Record

| Scenario | Expected output | Additional observation |
| --- | --- | --- |
| Queue empty, consumer healthy | Periodic idle events; zero consumer failures from empty queue | Broker `ready=0`, stable consumer count |
| Publish after idle period | Listener receives message, idle timer resets upon delivery | ACK and business success rise |
| Broker disconnected | Consumer failure/recovery events may fire | Connections/consumers drop; app logs reconnect attempts |
| Broker recovered | Consumers re-subscribe and process new messages | `ConsumeOkEvent`/restart events per container |
| Missing queue | `MissingQueueEvent` or failure/startup error per config | Startup status, `missingQueuesFatal` |
| Business exception | Error handler/retry/DLQ activates | Listener failure timer; not consumer failed event by default |
| Listener hung in DB | Completion rate drops, `unacked` rises | Thread dumps and DB pool; idle alone cannot diagnose |
| App killed | No new app events emitted | Uptime/scrape failure + broker consumer count drops |

## 13. Troubleshooting Missing Events

If `idleEventInterval` is set yet no logs appear:

- **Right factory?** `@RabbitListener(containerFactory="observedPaymentListenerFactory")` must reference the factory with the interval set.
- **Container running?** Check `RabbitListenerEndpointRegistry`, broker consumer count, and queue name.
- **Listener ID matches?** `@EventListener(condition="event.listenerId == 'paymentsWorker'")` ignores all other IDs.
- **Messages arriving continuously?** A busy consumer receiving steady deliveries rarely fires idle events.
- **Log level visible?** The metric may increment while `INFO` logs are suppressed by logger config.
- **Timing and resources?** `idleEventInterval` is in milliseconds and depends on scheduler/receive timeouts; wait long enough in tests.
- **Valid `ApplicationContext`?** Containers built manually outside Spring without an `ApplicationEventPublisher` may not emit application events.
- **Container stopped?** Once stopped, there are no idle events to rely on; inspect the registry/broker state.

If **too many consumer failed events** appear:

- Check whether one broker connection outage emitted events for **every consumer** or whether distinct causes occurred.
- Check vhost/credential auth, network/TLS, queue existence, broker alarms, and backoff intervals.
- Check current consumer count, not only historical failure counts.
- Never trigger tight retry/restart loops **from inside the event handler**, which can create instability loops.

## 14. Common Mistakes

**Equating idle with empty queue.** A listener not receiving deliveries can be caused by broker, consumer, prefetch, or network issues—not only an empty queue.

**Equating consumer failed with per-message errors.** JSON, DB, or validation exceptions can be handled while the consumer stays alive; use dedicated listener error metrics.

**Treating every failure event as a separate outage.** One shared connection loss fires across many consumers/replicas; group signals, check broker health, and avoid page storms.

**Calling `stop()` synchronously inside an idle event.** Can block the publishing thread and cause delays; use a control executor/scheduler with a clear policy.

**Using `reason` or message IDs as metric labels.** Causes high cardinality, inflates Prometheus costs, and risks leaking data; keep labels small and bounded.

**Putting blocking HTTP inside `@EventListener`.** Event dispatch is typically synchronous; slow handlers impact container lifecycle. Use a monitoring pipeline or bounded executor.

**Setting `idleEventInterval` too short.** Idle events spam logs continuously during quiet periods and create noise. Tune the interval to traffic patterns.

**Ignoring container state after `fatal`.** Fatal/non-fatal is only the event's classification. Verify whether the container is actually running or recovered.

**Assuming an `ApplicationEvent` notifies the broker.** Local Spring `ApplicationEvent`s are neither durable nor cross-cluster and vanish on process exit.

**Ignoring queue age and `unacked`.** Consumers can stay busy receiving yet fail to finish work; idle events never replace business latency, backlog, and DLQ metrics.

## 15. Production Readiness Checklist

1. Assign a **stable ID** to every `@RabbitListener`; know whether each uses SMLC or DMLC.
2. Set `idleEventInterval` on the right container/factory with a traffic-appropriate interval.
3. Register `@EventListener`/`ApplicationListener` for `ListenerContainerIdleEvent` and filter by exact listener ID.
4. Handle `ListenerContainerConsumerFailedEvent`, log sanitized `reason`/`fatal`/exceptions, and identify sources via `getSource()`.
5. Add started/restarted/stopped events, `MissingQueueEvent`, and `ConsumeOkEvent` if needed to build timelines.
6. Keep **idle counts, consumer failure counts, and message processing failures** in separate metric groups.
7. Maintain broker metrics for **ready, unacked, consumers, publish/deliver/ack** alongside downstream DB/API metrics.
8. Alert on **abnormal idle + queue backlog / publish rate / consumer state**; prioritize fatal failures while verifying current state.
9. Never call `container.stop()`, restarts, blocking HTTP, or queue scans directly from an event handler.
10. Test normal idleness, broker loss, missing queues, business exceptions, and hung listeners.
11. Keep retries, dead-lettering, transactions, publisher confirms, and idempotency independent of observability code.
12. After upgrading Spring AMQP, re-verify container type, recovery intervals, event logging, and actual metric names.

**Conclusion:** `ListenerContainerIdleEvent` answers *"how long has the container gone without receiving a message?"*, while `ListenerContainerConsumerFailedEvent` answers *"how did a consumer fail and how recoverable did the container judge it?"*. Combining both application events with RabbitMQ broker metrics, listener timers, connection/consumer status, queue backlogs, and business outcomes lets you spot when an asynchronous system is **genuinely broken**, instead of mistaking normal quiet periods for outages.

## References

- [Spring AMQP — Detecting Idle Asynchronous Consumers](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/idle-containers.html): `idleEventInterval`, `ListenerContainerIdleEvent`, `@EventListener` filtering, and avoiding stopping containers on the event thread.
- [Spring AMQP — Consumer Events](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/consumer-events.html): `ListenerContainerConsumerFailedEvent`, `fatal`, recovery, other lifecycle events, and logging.
- [Spring AMQP — Listener Container Attributes](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): `recoveryInterval`, `recoveryBackoff`, `monitorInterval`, `missingQueuesFatal`, `possibleAuthenticationFailureFatal`.
- [Spring AMQP 3.2 — ListenerContainerIdleEvent API](https://docs.spring.io/spring-amqp/docs/3.2.x/api/org/springframework/amqp/rabbit/listener/ListenerContainerIdleEvent.html): `getListenerId()`, `getIdleTime()`, `getQueueNames()`.
- [Spring AMQP 3.2 — ListenerContainerConsumerFailedEvent API](https://docs.spring.io/spring-amqp/docs/3.2.x/api/org/springframework/amqp/rabbit/listener/ListenerContainerConsumerFailedEvent.html): `getReason()`, `getThrowable()`, `isFatal()`.
- [Spring Framework — Application Events](https://docs.spring.io/spring-framework/reference/core/beans/context-introduction.html): application event multicaster and synchronous/asynchronous event handlers.
- [RabbitMQ — Consumer Acknowledgments and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): ack/requeue/redelivery and differences between broker state and app events.

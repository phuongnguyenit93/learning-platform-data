# Idle Events, Consumer Failures, and State Changes

A running `@RabbitListener` can go **without receiving new messages** for several minutes with zero errors. Conversely, the application may still report "running" while the RabbitMQ consumer is trying to recover a lost connection. Looking solely at "Spring Boot started" logs makes it hard to tell true idleness apart from misrouting, lost consumers, or a stalled backlog.

In **Spring AMQP**, listener containers emit **application events** to observe these states. Three key groups are **idle events** (no new deliveries within an interval), **consumer failed events** (a consumer encountered a failure), and **state-change lifecycle events** (consumer started, stopped, restarted, or container controlled via `start()/stop()`).

This lesson belongs to the **Listener container** chapter of the **SPRING_AMQP** module. We will configure `SimpleRabbitListenerContainerFactory`, handle `ListenerContainerIdleEvent` and `ListenerContainerConsumerFailedEvent`, connect with `RabbitListenerEndpointRegistry`, and practice an end-to-end flow with `RabbitTemplate`, exchange, queue, binding, and `@RabbitListener`. Understanding lifecycle events is foundational for operating acknowledgements, retries, dead-lettering, transactions, and monitoring in reliable asynchronous systems.

## 1. Distinguishing Container Events, Messages, and Broker State

Do not treat "the consumer is not receiving messages" as a single cause. There are at least three independent layers:

| Layer | Question | Typical signals |
| --- | --- | --- |
| **RabbitMQ broker** | Does the queue have messages? Are consumers registered? | `Ready`, `Unacked`, consumer count, publish/deliver/ack rates |
| **Spring listener container** | Is the container running, creating consumers, recovering, or shutting down? | `isRunning()`, consumer events, connection/channel logs |
| **Business handler** | Did messages reach the method? Did business logic succeed? | `@RabbitListener` logs, processing duration, converter errors, retries, DB outcomes |

```mermaid
flowchart LR
    P["RabbitTemplate"] --> E{{"Exchange + Binding"}}
    E --> Q[("orders.events.queue")]
    Q --> C["Spring listener container"]
    C --> L["@RabbitListener handler"]
    C -. "No deliveries for an interval" .-> I["ListenerContainerIdleEvent"]
    C -. "Consumer not operating normally" .-> F["ListenerContainerConsumerFailedEvent"]
    C -. "Start / Restart / Stop" .-> S["Consumer lifecycle events"]
    I --> M["ApplicationEvent listeners / metrics"]
    F --> M
    S --> M
```

**An idle event is not a consumer acknowledgement.** Consumer ACK/NACK operates at the **delivery** level. Idle/failure/start/stop are signals at the **container or consumer** level; they do not prove messages were written to the database or that producers received publisher confirms.

### Lifecycle Concepts

A container can transition through the following **conceptual** states:

```text
Spring context creates beans
        |
        v
Container STARTING -> Consumer RUNNING -> receive message -> process -> ack/nack
                           |
                           +--> IDLE: still running, but no new deliveries
                           |
                           +--> CONSUMER FAILED -> RECOVERY / RESTART
                           |                           |
                           +<---------------------------+
                           |
                      STOP REQUESTED
                           |
                           v
                    Consumer STOPPED
```

`STARTING`, `IDLE`, and `RECOVERY` in the diagram are **explanatory labels**, not a universal status enum exposed by `MessageListenerContainer`. Depending on `SimpleMessageListenerContainer` (SMLC), `DirectMessageListenerContainer` (DMLC), Spring AMQP version, and load, callbacks can differ. Never build business logic that strictly relies on a fixed event sequence.

## 2. ListenerContainerIdleEvent: When a Listener Has No New Messages

`ListenerContainerIdleEvent` is emitted by Spring AMQP when a listener container **receives no new deliveries for a configured period**, provided `idleEventInterval` is enabled. This is an observational event—it **does not stop the container or expire messages**.

For example, setting `idleEventInterval = 30_000L` asks the container to check for idle spans of **30,000 milliseconds = 30 seconds**. Events repeat while the container continues receiving no messages; exact emission timing depends on the container's check cadence and container specifics.

Information commonly carried by the event:

- `getListenerId()`: listener/container identifier, usually tied to `@RabbitListener(id=...)`; with multiple consumers or custom configs, verify how the ID is formatted.
- `getIdleTime()`: reported idle duration in **milliseconds**; not "age of the oldest message."
- `getQueueNames()`: queues monitored by the container.
- `getSource()`: event source from the container side; never assume this is a RabbitMQ `Channel` or `Message`.

### Does Idle Mean the Queue Is Empty?

**Not necessarily.** Idle indicates **no new deliveries arrived at the listener container**, while RabbitMQ may be in a different state:

| Scenario | Can idle events fire? | Broker checks needed |
| --- | --- | --- |
| No publisher is sending messages to the queue | Yes | `Ready=0`, normal consumer count |
| Producer is sending to wrong exchange/routing key | Yes | Publisher returns, bindings, publish rate, vhost |
| Broker/consumer cannot deliver due to config or resources | Possibly | Queue `Ready`, consumer count, `Unacked`, broker alarms |
| Listener is busy on a long task with no new deliveries | Possibly, depending on container and version | Processing time, prefetch, `Unacked` |
| One instance receives nothing because another instance consumed all | Yes | Consumer count on same queue, aggregate deliver rate |
| Messages moved to DLQ before reaching this listener | Yes | DLQ depth, dead-letter reasons, and policies |

**Do not automatically treat idle as an error.** A queue that receives events only a few times a day and sits idle for hours is normal. Sensible alerts must combine **expected message SLA**, **producer publish rate**, **queue backlog**, **consumer health**, and deployment context.

## 3. ListenerContainerConsumerFailedEvent: Consumer Encounters a Failure

`ListenerContainerConsumerFailedEvent` notifies you when a container-managed consumer hits an operational failure. It helps surface conditions such as failing to start a consumer, queue access errors, or abnormal consumer termination; read exact causes from the event and logs.

Commonly used methods:

```java
String reason = event.getReason();
boolean fatal = event.isFatal();
Throwable cause = event.getThrowable();
```

| Event field | Explanation | Usage note |
| --- | --- | --- |
| `reason` | Summary reason supplied by the container | Use to classify and search logs; do not parse business semantics solely from text |
| `fatal` | Container flags the error as fatal for the consumer | May require intervention/reconfiguration; check whether container is still running or recovering |
| `throwable` | Associated exception, if present | Log exception class and controlled stack trace; scrub sensitive data |

A `consumer failed` event **does not mean all business messages failed**. A `@RabbitListener` method throwing an exception can be handled via the container's error handler, ACK/reject/requeue, and keep consuming. That situation **does not necessarily** emit `ListenerContainerConsumerFailedEvent`.

Conversely, a consumer losing connection can cause delivered but **unacknowledged** messages to be redelivered by the broker once the old connection drops. Spring may restart consumers per recovery policy; **never assume** one failure event maps to one lost message.

### Failure Cases Worth Checking

| Symptom | Common cause | Where to verify |
| --- | --- | --- |
| `consumer failed` with permission error | User lacks `read` on queue/vhost | RabbitMQ permissions, broker logs |
| Consumer fails to start due to missing queue | Queue not declared, wrong vhost, or topology mismatch | `RabbitAdmin`, `missingQueuesFatal`, queue list |
| Consumer stops during broker restart | TCP/AMQP connection invalidated | Connection logs, heartbeat, and recovery backoff |
| Consumer restarts continuously | Queue deleted, flaky network, exclusive consumer conflict | Container logs, broker consumer details |
| Consumer runs yet handlers always fail | Bad data/schema or business dependency error | Listener exceptions, retries, DLQ; may not emit consumer failed event |

Some failures set `fatal=true` because the container cannot proceed in its current state; yet **recovery behavior depends on container type, config, and Spring AMQP version**. Never blindly trigger infinite restarts on fatal flags. Distinguish permanent configuration bugs from transient network glitches.

## 4. Consumer Start, Stop, and Restart Events

Beyond idle and failure, Spring AMQP provides **consumer lifecycle events**. On supported Spring Rabbit versions and corresponding listener containers, you may encounter:

| Event | General meaning | Appropriate operational action |
| --- | --- | --- |
| `AsyncConsumerStartedEvent` | Consumer started operating | Record activity, cross-check broker consumer count |
| `AsyncConsumerRestartedEvent` | Consumer restarted after a lifecycle event | Track churn/recovery; investigate prior cause |
| `AsyncConsumerTerminatedEvent` | Consumer terminated | Log state and related cause |
| `AsyncConsumerStoppedEvent` | Consumer stopped per container-reported lifecycle | Distinguish intentional stop from consumer failure |
| `ListenerContainerIdleEvent` | Container idle past interval | Monitor listener idleness |
| `ListenerContainerConsumerFailedEvent` | A consumer failed | Classify fatal/nonfatal and investigate |

**Exact event types and emission timing can vary across Spring AMQP versions and SMLC/DMLC containers.** When implementing, consult the docs/API for the exact `spring-rabbit` version managed by Spring Boot. Never assume **every event in the table always fires** in every mode or that every `start()/stop()` produces a single matching started/stopped pair.

### State-Change Events Do Not Equal a Strict State Machine

- `isRunning()` is a **Spring** lifecycle state; it can be `true` while the container is trying to recover even though the broker has zero active consumers.
- `AsyncConsumerStartedEvent` or a similar callback reflects a container event, not proof that a downstream DB is ready.
- Calling `stop()` intentionally can emit consumer stop/terminated events; do not label every shutdown event an "incident."
- In a container with high concurrency, **multiple consumers** can start/stop close together; one event does not represent the entire container.
- Multi-replica apps run multiple application contexts; events reflect **only the emitting instance**, not global cluster state.

## 5. Preparing Spring Boot and Lab Topology

Maven dependency (using Spring Boot parent or BOM for version management):

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

Or with Gradle:

```groovy
implementation 'org.springframework.boot:spring-boot-starter-amqp'
```

Example `application-local.yml` assuming test RabbitMQ already has user `app_local` and vhost `orders_local`:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: app_local
    password: local-demo-only
    virtual-host: orders_local
```

These are **not production credentials**. In real deployments, supply secrets through a proper secret manager, configure TLS/permissions, and verify networking. If Spring Boot runs in a different container from the broker, `localhost` will not point to the RabbitMQ container.

### 5.1. Declaring Exchange, Queue, and Binding

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ConsumerEventTopology {
    public static final String EXCHANGE = "orders.consumer.events";
    public static final String QUEUE = "orders.consumer.events.queue";
    public static final String KEY = "orders.created";

    @Bean
    DirectExchange consumerEventExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue consumerEventQueue() {
        return QueueBuilder.durable(QUEUE).build();
    }

    @Bean
    Binding consumerEventBinding(
            Queue consumerEventQueue,
            DirectExchange consumerEventExchange) {
        return BindingBuilder.bind(consumerEventQueue)
                .to(consumerEventExchange).with(KEY);
    }
}
```

Spring Boot can auto-configure `RabbitAdmin` to declare topology on the broker when conditions are met. Still, **beans existing in the Spring context do not prove the queue was declared**. Verify the exchange, queue, binding, and virtual host in RabbitMQ Management UI before testing.

### 5.2. Configuring a Listener Factory to Emit Idle Events

Example for **Spring Boot 3.x and compatible Spring AMQP**: use Boot's `SimpleRabbitListenerContainerFactoryConfigurer` to retain default settings (converter, ACK mode, retry, etc.) before adding `idleEventInterval` for a specific listener group.

```java
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.boot.autoconfigure.amqp.SimpleRabbitListenerContainerFactoryConfigurer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ConsumerEventContainerConfiguration {

    @Bean("observedRabbitListenerFactory")
    SimpleRabbitListenerContainerFactory observedRabbitListenerFactory(
            ConnectionFactory connectionFactory,
            SimpleRabbitListenerContainerFactoryConfigurer configurer) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();

        configurer.configure(factory, connectionFactory);
        factory.setIdleEventInterval(30_000L); // 30 seconds
        factory.setConcurrentConsumers(1);
        factory.setPrefetchCount(10);
        return factory;
    }
}
```

Not every Spring Boot version uses the exact same package for `SimpleRabbitListenerContainerFactoryConfigurer`; on newer lines, check the API for your version. From Spring AMQP's standpoint, the key part is calling **`setIdleEventInterval(30_000L)`** on the right factory/container and having the annotation select **that** factory.

**Do not confuse this with connection idle timeout.** This setting monitors **listener container idleness regarding message deliveries**; it does not instruct the broker to close connections after 30 seconds and does not govern TCP heartbeats.

### 5.3. Business Listener with an Explicit ID

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class ConsumerEventOrderHandler {
    private static final Logger log =
            LoggerFactory.getLogger(ConsumerEventOrderHandler.class);

    @RabbitListener(
        id = "ordersConsumerEvents",
        queues = ConsumerEventTopology.QUEUE,
        containerFactory = "observedRabbitListenerFactory"
    )
    public void onOrder(String payload) {
        log.info("Order message received, bodySize={}", payload.length());

        if ("INVALID".equals(payload)) {
            // Simulate a data error that retries cannot fix.
            // Goes to DLQ only if the queue has matching DLX/binding configured.
            throw new AmqpRejectAndDontRequeueException(
                    "Demo invalid event");
        }

        // Production: validate schema, process idempotently, persist DB cleanly.
        // With Spring AUTO ack, the container decides ACK after processing.
    }
}
```

Here `@RabbitListener(id="ordersConsumerEvents")` ties event logs to a concrete listener. `containerFactory` must name the bean from section 5.2; using a default factory without an idle interval means **no idle events** will fire as expected.

For payload `INVALID`, `AmqpRejectAndDontRequeueException` requests **non-requeued** error handling under Spring AMQP's mechanism. **Do not mistake this for testing `consumer failed` events**: it illustrates failing **one message**, while the consumer keeps running. Use only in local/test demos with a DLQ plan to avoid losing failed messages.

## 6. Listening to Application Events with @EventListener

Spring publishes container events via `ApplicationEventPublisher`. We register an application listener using `@EventListener`, without needing an auxiliary RabbitMQ queue for internal events.

Example handling both **idle** and **consumer failed**:

```java
import java.util.Arrays;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.rabbit.listener.ListenerContainerConsumerFailedEvent;
import org.springframework.amqp.rabbit.listener.ListenerContainerIdleEvent;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
public class RabbitListenerContainerEvents {
    private static final Logger log =
            LoggerFactory.getLogger(RabbitListenerContainerEvents.class);

    @EventListener
    public void onIdle(ListenerContainerIdleEvent event) {
        log.info("Rabbit listener idle, id={}, idleMs={}, queues={}",
                event.getListenerId(),
                event.getIdleTime(),
                Arrays.toString(event.getQueueNames()));
    }

    @EventListener
    public void onConsumerFailed(ListenerContainerConsumerFailedEvent event) {
        Throwable cause = event.getThrowable();
        String exceptionType = cause == null
                ? "none"
                : cause.getClass().getSimpleName();

        log.warn("Rabbit consumer failed, fatal={}, reason={}, exceptionType={}",
                event.isFatal(),
                event.getReason(),
                exceptionType);
    }
}
```

Characteristics of this example:

1. **`@EventListener` receives Spring internal events** inside **this JVM**, not messages from business queues.
2. `onIdle` exposes `listenerId`, idle duration, and queue names to correlate with `@RabbitListener(id=...)`.
3. `onConsumerFailed` logs warnings and exception classification while avoiding raw bodies or sensitive connection details.
4. `@EventListener` can receive events from **multiple listener containers** in the same application context. Filter by `listenerId` or source rather than assuming every idle event belongs to one queue.
5. When exporting metrics, convert events into counters/timers with low-cardinality labels like `listenerId`, `queue`, and `fatal`; never turn individual `messageId`s, generated consumer tags, or raw exception text into metric labels.

### Should You Also Listen for Started/Restarted/Stopped Events?

You can register `@EventListener` for `AsyncConsumerStartedEvent`, `AsyncConsumerRestartedEvent`, or matching termination events **if your version emits them**. Verify your version and actual logs before building logic on event class names. Production monitoring can track `consumer_started_total`, `consumer_restart_total`, `consumer_failed_total`, and `listener_idle_total` to measure **lifecycle churn frequency**, not just point-in-time snapshots.

**Caution:** Event listeners may execute on the container/consumer thread under the default event multicaster. Never run heavy DB queries, external API calls, long locks, or **call `container.stop()` directly inside an idle event**. Doing so can block shutdown or deadlock; if control actions are needed, **hand off the signal to a separate operational executor/work queue** governed by policies, backoff, and authorization.

## 7. Publishing Test Messages with RabbitTemplate and Observing Idle

A simple producer:

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class ConsumerEventPublisher {
    private final RabbitTemplate template;

    public ConsumerEventPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public void publish(String text) {
        template.convertAndSend(
                ConsumerEventTopology.EXCHANGE,
                ConsumerEventTopology.KEY,
                text);
    }
}
```

With the appropriate `SimpleMessageConverter`, `String` is sent as text and `onOrder(String)` handles it directly. This example uses **text payloads**, not JSON DTOs; JSON DTOs require configuring a `MessageConverter` on both producer and consumer.

### 7.1. Steps for the Idle Experiment

1. Start **test/local** RabbitMQ and Spring Boot with the section 5 configuration. Verify the listener has an active consumer on `orders.consumer.events.queue`.
2. **Publish nothing for longer than the idle interval** (e.g., 45–60 seconds with a 30-second interval), then look for `Rabbit listener idle` logs.
3. Publish `"ORDER-1001"` via `ConsumerEventPublisher.publish`; verify `onOrder` logs receipt.
4. Stop publishing and watch idle events resume after the delivery-free window crosses the threshold.
5. Change the idle interval in the **test environment** and restart; compare log frequency. Never assume events fire at **exactly** millisecond 30,000.
6. Inspect Management UI: queue `Ready`, `Unacked`, active consumers, and publish/deliver rates.

If no idle events appear: check `containerFactory`, `idleEventInterval`, listener ID, whether the app is continuously receiving messages, and log levels. An `@EventListener` in a class skipped by Spring component scanning will also never receive application events.

### 7.2. Testing a Handler Error Does Not Mean Consumer Failure

```java
publisher.publish("INVALID");
```

`onOrder` throws `AmqpRejectAndDontRequeueException`. Under AUTO acknowledgement and matching error handling, the container rejects the delivery **without requeue**, then continues serving subsequent messages. Without a DLX, the message may be **discarded**; to inspect a DLQ, declare a dead-letter exchange, target queue, and binding.

This is a **negative message-handling test**, not a reliable way to trigger `ListenerContainerConsumerFailedEvent`. Seeing `onIdle` keep firing and `onOrder` keep handling new messages afterward demonstrates the distinction between a **single-delivery business error** and a **failed consumer**.

## 8. Testing Consumer Failures and Tracking State Changes

### 8.1. Stopping and Restarting Test RabbitMQ

If local broker runs in a container named `rabbit-local` (adjust to your real container name):

```bash
docker stop rabbit-local
# Watch Spring Boot and RabbitMQ logs.
docker start rabbit-local
```

Expected behavior: when the broker disconnects, the listener container logs connection/channel shutdown, consumer failure/recovery, and creates fresh consumers once the broker returns. **There is no guarantee every outage emits the exact same event set or exact counts**: heartbeat timing, timeouts, container implementation, and framework version all affect behavior.

In Management UI, verify queue consumer count and broker status after recovery; any `Unacked` messages from before the outage can be redelivered by the broker. Consumers must process **idempotently** by eventId/business key.

### 8.2. Testing Queue or Permission Errors in an Isolated Environment

In an **isolated practice virtual host**, you can point a listener at a nonexistent queue or use an account lacking read permissions to watch the container report consumer initialization failures. These tests **can fail startup** depending on `missingQueuesFatal` and container config; save logs and restore a valid environment afterward.

Never delete a queue containing business messages just to provoke `consumer failed`; deleting a queue risks losing data. Never test permission failures on a production broker.

### 8.3. Intentional Stop/Start of a Listener Container

`RabbitListenerEndpointRegistry` lets you look up containers by `@RabbitListener(id)`. Example inside an authorized service:

```java
import org.springframework.amqp.rabbit.listener.MessageListenerContainer;
import org.springframework.amqp.rabbit.listener.RabbitListenerEndpointRegistry;

MessageListenerContainer container =
        registry.getListenerContainer("ordersConsumerEvents");

if (container == null) {
    throw new IllegalStateException("Unknown listener id");
}

boolean wasRunning = container.isRunning();
container.stop();
// Wait for stop to complete per container contract if required.
container.start();
```

This is an **illustrative snippet**, assuming `registry` is injected. In real apps, **never invoke stop/start back-to-back unconditionally** just to check lifecycle: stop, wait for completion, verify broker state, and start intentionally upon operational decision.

Crucially, `container.isRunning()` is a **Spring lifecycle state**, not proof that the broker has registered consumers. A running container can still be recovering. Conversely, during an intentional stop, stopped/terminated events are **not automatically errors**.

With multiple replicas/pods, one JVM's registry **does not control** consumers in other JVMs. To stop consuming an entire queue, coordinate all instances or use centralized operations tooling; monitor broker-wide consumer count to confirm.

## 9. Designing Meaningful Metrics and Alerts

Use events as **observability data**, paired with broker measurements:

| Metric / condition | Source | When should it alert? |
| --- | --- | --- |
| `listener_idle_total{listenerId}` | `ListenerContainerIdleEvent` | Only when business expects steady traffic or backlog exists while consumers stall |
| `consumer_failed_total{fatal}` | `ListenerContainerConsumerFailedEvent` | Fatal failures or failure frequency exceeding threshold over a window |
| `consumer_restart_total` | Consumer lifecycle events | Abnormal consumer churn, repeating continuously |
| Active consumer count | RabbitMQ Management/metrics | Drops to 0 outside maintenance windows |
| `messages_ready` | RabbitMQ queue | Backlog grows while deliver/ack rate stays low |
| `messages_unacknowledged` | RabbitMQ queue | Unacked lingers long, consumer stalled or prefetch mis-sized |
| Publish vs. deliver rate | RabbitMQ | Producers send steadily yet consumers do not receive |
| Listener processing latency | Application | Slow handlers, downstream timeouts, or DB bottlenecks |
| DLQ depth, redelivery rate | RabbitMQ/Application | Data errors or retry loops inflating backlog |
| Connection failures / broker alarms | ConnectionFactory and broker | Network/TLS/permissions, disk/memory alarms triggered |

**Never create a rule saying "every idle event is an alert."** With `idleEventInterval=30s`, a quiet queue over several hours emits hundreds of events; paging every 30 seconds causes noise and alert fatigue. Use rate limiting/deduplication and SLA-based thresholds.

### Decision Flow When Idle Is Detected

```mermaid
flowchart TD
    I["ListenerContainerIdleEvent"] --> B{"Queue Ready > 0?"}
    B -->|"No"| P{"Are messages expected per SLA?"}
    P -->|"No"| N["Normal idle, record metric"]
    P -->|"Yes"| R["Check producer / exchange / binding / returns"]
    B -->|"Yes"| C{"Does broker have active consumers?"}
    C -->|"No"| K["Check listener lifecycle, queue permissions, recovery"]
    C -->|"Yes"| U["Check Unacked, prefetch, throughput, downstream"]
    U --> A["Correlate logs + metrics and alert if impacted"]
```

These branches describe an **investigation workflow**, not logic that must run synchronously inside `@EventListener`. Querying the Management API/broker upon idle should run on a separate coordinator worker with timeouts and rate limits.

## 10. Common Mistakes and Misconceptions

| Symptom | Likely causes | Resolution |
| --- | --- | --- |
| No `ListenerContainerIdleEvent` fires | `idleEventInterval` not enabled, wrong factory selected, or deliveries arrive continuously | Check factory/annotation, interval, and logs |
| Idle event fires yet queue has messages | Messages sit in another queue, another consumer processed them, listener throttled by prefetch/downstream, or snapshot skew | Check exact vhost/queue, `Ready`, `Unacked`, consumer count |
| `consumer failed` fires repeatedly | Unstable broker/network, missing queue, wrong permissions | Read `reason`, `fatal`, exception type, and broker logs |
| Handler throws errors yet no consumer failed event fires | Error handler handled the delivery and consumer stayed alive | Track listener exceptions, reject/requeue, and DLQ separately |
| `isRunning=true` yet consumer count = 0 | Container is recovering or failing to create consumers | Inspect logs, connection, queue, and permissions |
| Consumer stop during redeploy triggers failure alerts | Intentional stop events treated as failures | Correlate with deployment/audit events and shutdown reason |
| Raising concurrency does not improve throughput | DB/API/broker bottleneck or insufficient traffic | Benchmark load, measure processing time and prefetch |
| Logging events only without metrics | Logs are hard to aggregate; alerts lag | Add Micrometer and bounded-cardinality broker metrics |
| Calling `container.stop()` directly from `@EventListener` | Can block container threads and cause lifecycle hangs | Dispatch commands via a separate orchestration executor |
| Restarted consumer reprocesses a message | Unacked delivery was redelivered | Enforce `eventId` idempotency and safe DB writes |
| Idle disappears after changing JSON converter | Consumer may loop on deserialization errors and requeue continuously | Inspect conversion errors, redeliveries, and DLQ |

## 11. Reliability: Events Do Not Replace ACK, Retry, DLQ, and Confirms

To ensure messages are processed accurately, observe these distinct boundaries:

1. **Publisher confirms/returns:** `RabbitTemplate` sends to an exchange; the broker confirms publishing or returns unroutable messages. Consumer idle events **provide zero** publish-confirm signal.
2. **Consumer acknowledgement:** `@RabbitListener` processes messages; the container ACKs on success or rejects/requeues per error handler. Emitting `IdleEvent` does not mean every prior delivery was ACKed.
3. **Bounded retry/backoff:** transient errors need a retry policy avoiding infinite immediate requeues. Malformed schemas/unrecoverable errors should reject/DLQ per policy.
4. **Dead-letter queue:** exists only when the queue has a valid dead-letter exchange and binding; `ListenerContainerConsumerFailedEvent` does not auto-create a DLQ.
5. **Transaction boundary:** a consumer committing DB changes then dying before ACK can receive the message again. Use idempotency; when emitting events after DB writes, consider a transactional outbox.
6. **Connection/channel recovery:** broker restarts cause containers to recreate consumers. Recreating consumers does not prove backlogs were processed.

### An Easy-to-Misread Timeline

```text
10:00:00  Producer publishes orders.created, receives publisher ACK.
10:00:01  Broker delivers message to consumer.
10:00:02  Consumer commits DB write successfully.
10:00:03  JVM crashes before basic.ack.
10:00:10  Spring Boot restarts; new consumer is created.
10:00:11  Broker may redeliver the same message.
```

`AsyncConsumerStartedEvent` (if emitted) only tells you a new consumer started; it **does not resolve** duplicate DB side effects. You need `eventId` and deduplication inside the same business transaction.

## 12. Practice Exercises and Checklist

### Exercise A — Observing Normal Idle

1. Run the demo app with `idleEventInterval=30_000`.
2. Send no messages for over 30 seconds; record `listenerId`, `idleMs`, and queue names.
3. Send one text message, verify the handler runs, and observe the next idle interval.
4. Explain why idle is **not** the `stopped` state.

### Exercise B — Distinguishing Handler Errors from Consumer Failures

1. Publish `INVALID` to the test queue with controlled non-requeue rejection.
2. Check message-processing errors in logs, then publish a valid message.
3. Observe the consumer still receives subsequent messages despite the earlier listener exception.
4. Explain why `ListenerContainerConsumerFailedEvent` does not necessarily fire.

### Exercise C — Observing Recovery

1. Stop the local broker (never production), observing connection/consumer logs and events.
2. Start the broker again and inspect consumer count and delivery rate.
3. If any messages are redelivered, explain idempotent handling.
4. Record which events **actually fired**, rather than assuming every version emits the same event names.

### Exercise D — Distinguishing Start/Stop from Failures

1. Use `RabbitListenerEndpointRegistry` to look up the container for `ordersConsumerEvents`.
2. Stop it following an internal runbook; check `isRunning` and consumer count.
3. Publish another message to the queue (assuming queue retention) and inspect the backlog.
4. Start it again, observe backlog drain and lifecycle events, distinguishing intentional stop from failure.

### Operational Checklist

- [ ] `idleEventInterval` is configured on **the right listener's factory**, not confused with TCP idle/heartbeat.
- [ ] `@RabbitListener` has a stable `id` to correlate events and registry lookups.
- [ ] `@EventListener` receives `ListenerContainerIdleEvent` and `ListenerContainerConsumerFailedEvent` in test environments.
- [ ] Separate tests exist for **handler errors** vs. **consumer/connection failures**.
- [ ] `isRunning` state is distinguished from active broker consumer count.
- [ ] No blocking I/O or direct `container.stop()` calls inside event callbacks.
- [ ] Metrics/alerts rely on SLA, backlog, delivery/ack rate, and consumer count rather than alerting on every idle event.
- [ ] Publisher confirms/returns, consumer ACKs, retries/DLQ, and idempotency are designed separately.
- [ ] Broker restarts, prefetch/unacked, and multi-replica behavior have been evaluated.
- [ ] Payloads, credentials, and unnecessary personal data are excluded from logs.

## 13. References

- [Spring AMQP – Consumer Events](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/consumer-events.html): idle events, consumer failed events, consumer lifecycle events, and caveats on calling container lifecycle inside event listeners.
- [Spring AMQP – Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/containerAttributes.html): `idleEventInterval`, concurrency, prefetch, acknowledgement, and recovery.
- [Spring AMQP – Asynchronous Consumer](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): differences between listener container, `@RabbitListener`, and consumer.
- [Spring AMQP – Annotation-Driven Listener Endpoints](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven.html): listener ID, container factory, and endpoint registration.
- [RabbitMQ – Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): scope of consumer ACK vs. publisher confirm.

**Key takeaway:** `ListenerContainerIdleEvent` tells you a listener **has received no new messages within the configured interval**, while `ListenerContainerConsumerFailedEvent` signals **a consumer failure**. Consumer lifecycle events and `RabbitListenerEndpointRegistry` help observe lifecycle and start/stop, yet reflect **only the state of one Spring instance**. To conclude a RabbitMQ system is healthy, combine container events with **consumer counts, queue Ready/Unacked, delivery/ack rates, publisher confirms, retry/DLQ, and business outcomes**.

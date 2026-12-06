# Safely Stopping an Application While Listeners and Publishers Have In-Flight Work in Spring AMQP

## 1. Goal and Context

This lesson belongs to the **Reliability in Spring** chapter of the **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ** module, where we build asynchronous messaging systems with RabbitMQ using exchanges, queues, bindings, routing, and Java/Spring AMQP. Earlier lessons covered publisher confirms, publisher returns, manual/automatic consumer acknowledgements, retries, dead-letter queues (DLQ), quorum queues, and load limits. Those safeguards only hold up operationally if **stopping the process** does not drop in-flight work or misreport messages as sent.

**Problem:** A new version of `order-service` is being deployed. The orchestrator sends `SIGTERM` to the old version while it currently holds:

- 6 messages received by listeners and still writing to the database;
- 4 `RabbitTemplate` publishes still awaiting publisher confirms;
- an outbox worker preparing to dispatch the next batch;
- incoming HTTP requests generating new events;
- a connection and multiple channels managed by Spring AMQP.

If you merely call `connection.close()` inside `@PreDestroy` as fast as possible, is all data safe? **No.** Messages exist in several states, and each requires a different recovery strategy.

After this lesson, you will be able to:

1. Explain the difference between **draining listeners**, **awaiting publisher confirms**, and **closing connections/channels**.
2. Describe the sequence **stop accepting new work → stop consuming messages → finish in-flight processing → wait for pending publishes → let Spring release resources**.
3. Configure `shutdownTimeout`, `forceStop`, `prefetch`, Spring Boot graceful shutdown, and container termination deadlines.
4. Use `RabbitListenerEndpointRegistry` and `ContextClosedEvent` to illustrate an ordered shutdown when coordinating multiple components.
5. Track publishes using `CorrelationData`, publisher confirms/returns, and await outcomes **with a timeout**.
6. Distinguish **`AUTO`** and **`MANUAL` listener acknowledgement** behavior during shutdown.
7. Apply **outbox and idempotency** to survive connection loss or `SIGKILL` between commit and ack/confirm.
8. Design test scenarios and metrics proving shutdown works cleanly.

> **Scope:** This lesson uses Spring Boot + `spring-boot-starter-amqp` over AMQP 0-9-1. Native RabbitMQ Streams listeners use a different offset/checkpoint model; never interchange `Channel.basicAck` with stream offsets.

## 2. What Does Stopping Cleanly Actually Stop?

### 2.1. Messages Can Be in Many Places

```text
HTTP / Scheduler / Outbox worker
              |
              v
      RabbitTemplate publisher
              |
       [publish in flight]
              |
       [awaiting broker confirm]
              |
        Exchange / Binding
              |
              v
         RabbitMQ queue
              |
       [Ready] -> [Unacked]
                       |
                @RabbitListener
                       |
                  DB / API call
                       |
               ACK or NACK
```

A deployment does more than close a socket. It must coordinate three pipelines:

- **Ingress:** sources generating new work—HTTP endpoints, schedulers, outbox pollers, consumers emitting downstream events.
- **Consumer / listener:** messages already delivered by the broker that the app has not finished processing or acking.
- **Publisher:** started publishes not yet confirmed by the broker or verified as routable.

Establish clear boundaries between **accepting work**, **draining**, **rejecting new work**, and **closed**.

### 2.2. Non-Equivalent Signals

| Signal / State | What Does It Prove? | What Does It **NOT** Prove? |
| --- | --- | --- |
| `RabbitTemplate.convertAndSend(...)` returns | Client executed the send call without a synchronous error | Broker persisted it, message reached a queue, or consumer processed it |
| Publisher confirm `ack=true` | Broker confirmed processing the publish per confirm semantics | Message entered the right queue without checking returns; consumer finished |
| `CorrelationData.getReturned() != null` | A message was returned under proper mandatory + returns config | Broker nacked the publish; DB was updated |
| Listener finishes DB work | Business/transaction may have committed | Broker received the consumer ack |
| Consumer `basicAck(...)` called | Client attempted to send delivery acknowledgement | Synchronous confirmation of the ack itself; DB rollback on network loss |
| `RabbitListenerEndpointRegistry.stop(...)` finishes | Registry-managed listener containers stopped per their semantics | All app publisher confirms, outbox jobs, or HTTP requests completed |
| `ApplicationContext` closed | Beans/lifecycle shut down per Spring lifecycle | Zero redeliveries or duplicates during a crash |

**Conclusion:** Draining listeners and draining publishers are **two distinct conditions**; both also depend on time budgets and failure modes. A resilient system must tolerate failing to meet either condition cleanly.

## 3. Sequence of Events During Application Shutdown

### 3.1. Recommended Flowchart

```mermaid
flowchart TD
    A["SIGTERM / ApplicationContext close requested"] --> B["Set stopping flag; stop accepting new work"]
    B --> C["Halt HTTP intake / schedulers / new outbox claims"]
    C --> D["Stop RabbitListener containers; cancel consumers"]
    D --> E{"Listeners drained before deadline?"}
    E -- "Yes" --> F["Keep publisher open for pending publishes"]
    E -- "No" --> G["Log unfinished work; prepare for redelivery"]
    G --> F
    F --> H["Reject new publishes, await CorrelationData confirms/returns"]
    H --> I{"All outcomes received?"}
    I -- "Yes" --> J["Persist outbox state / settle outcome"]
    I -- "Timeout" --> K["Keep UNKNOWN/PENDING in outbox, do not assume failure"]
    J --> L["Let Spring close RabbitTemplate/connection factory and resources"]
    K --> L
    L --> M["Process exits or termination grace period expires"]
```

This is the **target sequence** when producers and consumers coexist in one application and all work sources pass through coordination. For simpler apps that only consume or only publish, omit inapplicable steps.

Ordering may shift depending on business flows—specifically **consume → transform → publish → ack**. If a listener must publish output before acking input, **never shut down the publisher before listeners finish draining**. If a listener simply writes DB + outbox in one transaction, unfinished outbox dispatches can safely wait for a new instance.

### 3.2. Illustrative Timeline

```text
T+0s   SIGTERM; mark stopping, halt new incoming work
T+1s   Stop listeners; broker delivers no new messages after cancel
T+2s   3 callbacks still running DB work, 2 messages sitting in client prefetch
T+5s   Callbacks succeed; container sends acks per config
T+6s   Listener containers stopped
T+7s   Publisher blocks new sends; 4 confirms still in flight
T+9s   3 confirms ack, 1 return NO_ROUTE -> outbox marks routing failure
T+10s  Zero pending publishes; bean lifecycle closes remaining resources
T+11s  JVM exits before deadline
```

A publisher confirm may also never arrive before the timeout. Never assume the broker missed the message; the state is **UNKNOWN**, requiring idempotency on retry.

## 4. Spring Boot and the Application Lifecycle

### 4.1. `SIGTERM`, `ContextClosedEvent`, `SmartLifecycle`, and `@PreDestroy`

During normal shutdown—such as a Spring Boot app receiving `SIGTERM` and the JVM executing orderly shutdown—Spring closes the `ApplicationContext`.

Key milestones:

1. `ContextClosedEvent` is published when context closure begins. With the default synchronous event multicaster, listeners for this event can prepare/coordinate shutdown **before** the lifecycle processor stops `SmartLifecycle` beans.
2. Spring stops `SmartLifecycle` beans in **descending phase order**; higher phases stop earlier, lower phases stop later.
3. `RabbitListenerEndpointRegistry` manages listener containers created from `@RabbitListener` and implements `SmartLifecycle` itself.
4. After stopping lifecycle beans, Spring destroys singletons, running `@PreDestroy` / `DisposableBean` / destroy methods per framework rules.
5. Shutdown hooks are never guaranteed to run on `SIGKILL`, power loss, JVM crashes, or forced container termination.

**Do not abuse `@PreDestroy` to wait for publisher confirms:** by the bean-destruction phase, other required beans may already be stopped or closing. When ordering matters between listeners and publishers, coordinate via `SmartLifecycle` phases or a well-designed `ContextClosedEvent` listener.

**Never call `connectionFactory.destroy()` or `channel.close()` manually inside `@RabbitListener`.** Spring owns those resources; closing them prematurely breaks active callbacks and publishers.

### 4.2. Graceful HTTP Shutdown Does Not Automatically Drain RabbitMQ

Spring Boot provides graceful shutdown for embedded web servers. Example:

```yaml
server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 25s
```

Meaning:

- The web server stops accepting new requests and lets active requests finish per server semantics.
- `spring.lifecycle.timeout-per-shutdown-phase` is the **budget per shutdown phase** in Spring's lifecycle, **not a single global process deadline**.
- Rabbit listeners, outbox workers, and publishers continue running on their own lifecycles. HTTP stopping **does not mean** RabbitMQ has drained.

Depending on Spring Boot version, graceful web shutdown may be default or require `server.shutdown=graceful`. Setting it explicitly aids readability, yet always check your exact Spring Boot release.

### 4.3. Choosing a Coordination Approach

| Approach | Pros | Limits / Caveats |
| --- | --- | --- |
| Rely on default Spring container lifecycle | Minimal code; fits simple listener-only apps | Unaware of arbitrary HTTP/outbox/publisher work in flight |
| Custom `SmartLifecycle` with deliberate phases | Integrates cleanly into start/stop order | Must understand listener/producer phases and dependencies |
| `ContextClosedEvent` + `RabbitListenerEndpointRegistry.stop(Runnable)` | Sequential drain of listeners then publishers within explicit deadlines | Subsequent lifecycle stop may re-run stop; must be idempotent and synchronous |
| Custom shutdown hook calling `close()` manually | Fits non-Spring Java apps | In Spring, races with context close and closes connections too early |
| Durable outbox + default lifecycle | Resilient to crashes/`SIGKILL`; reduces reliance on perfect shutdown | Requires DB, dispatcher, deduplication, and reconciliation |

This lesson uses **outbox + a `ContextClosedEvent` coordinator** to highlight explicit ordering. Not every app needs a custom coordinator; simpler services should prefer default stop mechanics, tuned `shutdownTimeout`, and thorough testing.

## 5. Stopping Listeners: ACK, Prefetch, and Timeouts

### 5.1. What Does `RabbitListenerEndpointRegistry` Manage?

Listeners declared with `@RabbitListener` are registered in `RabbitListenerEndpointRegistry`. You can look up individual containers by ID or operate on the whole group:

```java
import org.springframework.amqp.rabbit.listener.RabbitListenerEndpointRegistry;
import org.springframework.amqp.rabbit.listener.MessageListenerContainer;

RabbitListenerEndpointRegistry registry = /* injected by Spring */;

// One specific listener:
MessageListenerContainer orders =
    registry.getListenerContainer("orders-listener");

if (orders != null) {
    orders.stop(); // stop individual listener
}

// All listeners managed by registry:
registry.stop(); // or registry.stop(callback)
```

`stop(Runnable callback)` comes from `SmartLifecycle`. The callback tells you when registry containers have finished stopping per their semantics, rather than assuming stopping finished as soon as `stop()` was called. It **does not manage** Rabbit consumers created directly via the raw Java Client outside the registry.

### 5.2. Stopping and Prefetch

Suppose `prefetch=10`, two listeners are busy, and RabbitMQ already pushed several messages into the client buffer. Upon stop:

- By default, Spring AMQP normally cancels the consumer and then **processes remaining prefetched messages** before completing stop.
- `shutdownTimeout` bounds how long to wait for in-flight messages to finish (Spring AMQP docs cite a default of **5 seconds**).
- If the timeout expires and `forceCloseChannel=true` (default in documented versions), the channel may be forced shut; **unacked messages are requeued by RabbitMQ**.
- `forceStop=true` (available since Spring AMQP 2.4.14 / 3.0.6 branches) stops **after the currently executing message finishes**, rather than draining every prefetched message; remaining prefetched messages are requeued.

| Strategy | When Appropriate | Caveats |
| --- | --- | --- |
| `forceStop=false` (default) | Want to finish all already-prefetched messages if time permits | Can extend drain time with large prefetch or slow handlers |
| `forceStop=true` | Want fast handover to another instance, especially single-active/exclusive consumers | Unprocessed prefetched items requeue elsewhere; needs idempotency |
| Increase `shutdownTimeout` | Valid handlers take longer to finish | Still bounded by container termination grace period |
| Decrease `prefetchCount` | Large messages or unpredictable drain times | Can reduce throughput if set too small |

**Never** treat `forceStop=true` as "deleting work" or "marking messages processed": unacked items can be redelivered. On quorum queues, requeue/delivery limits also depend on broker version and poison-message policies.

### 5.3. `AcknowledgeMode.AUTO` vs. `NONE`

```java
@RabbitListener(id = "orders-listener", queues = "orders.in")
public void onOrder(String eventJson) {
    orderService.commitBusinessChangeAndOutbox(eventJson);
    // When method finishes normally, AUTO container can ack.
}
```

In Spring's `AcknowledgeMode.AUTO`, the container acks **after listener execution succeeds** (and per transaction/batch settings). It is **not** RabbitMQ autoAck. Spring `AcknowledgeMode.NONE` disables consumer acknowledgements, suitable in very few reliability-sensitive cases.

If the listener throws an exception, the container handles reject/requeue per error handler and retry configuration. Unfinished work may re-run after restart, requiring idempotent DB transactions.

### 5.4. `AcknowledgeMode.MANUAL` and Async Processing

With manual acks:

```java
@RabbitListener(
    id = "payments-listener",
    queues = "payments.in",
    containerFactory = "manualAckFactory"
)
public void handlePayment(
        org.springframework.amqp.core.Message message,
        com.rabbitmq.client.Channel channel) throws java.io.IOException {

    long tag = message.getMessageProperties().getDeliveryTag();

    try {
        paymentService.commitIdempotently(message.getBody());
    } catch (PermanentValidationException e) {
        channel.basicReject(tag, false);   // DLX/DLQ must be pre-configured
        return;
    } catch (RuntimeException e) {
        channel.basicNack(tag, false, true); // demo: production needs bounded retry
        return;
    }

    channel.basicAck(tag, false); // only after DB transaction succeeds
}
```

This illustrates a synchronous listener; `manualAckFactory` is an app-configured bean with `AcknowledgeMode.MANUAL`, and `PermanentValidationException` is an app-defined business exception.

**Special shutdown considerations:**

- Ack/nack must be sent on the **exact `Channel`** associated with the delivery; never open a new channel in a shutdown hook to ack an old delivery tag.
- If the listener hands work off to an `ExecutorService`, the framework callback returning **does not mean work finished**. Before stopping, drain queued tasks too—not just framework callbacks.
- Avoid `basicAck(tag, true)` when workers finish out of order; you risk acking unfinished deliveries.
- If the channel closes while a worker computes, late acks become invalid. Never carry delivery tags across reconnects; rely on redelivery + idempotency.
- If the DB commits yet the ack fails to reach the broker due to disconnect, the delivery can redeliver; manual ack alone gives no exactly-once guarantee.

## 6. Unconfirmed Publishers: A Separate Problem from Draining Listeners

### 6.1. Why `RabbitTemplate.convertAndSend(...)` Returning Is Not Enough

RabbitMQ publishing is **asynchronous**. When `RabbitTemplate.convertAndSend(...)` returns, the broker may not have confirmed the message yet. Closing the connection at that moment leaves uncertain outcomes:

```text
Producer                       RabbitMQ
   |                              |
   |-- basic.publish(event-17) -->|
   |                              |-- persisted to queue?
   |<-- connection severed ------X|
   |
   | No publisher confirm received!
   | State: UNKNOWN, not definitely FAIL
```

If the broker persisted the message yet the confirm was lost, retrying can duplicate it. If the broker never stored it, skipping retries loses the event. The reliable answer is persisting events in a **transactional outbox** and making consumers **idempotent by `eventId`**.

### 6.2. Spring Boot Configuration

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true

    listener:
      type: simple
      simple:
        acknowledge-mode: auto
        concurrency: 2
        max-concurrency: 6
        prefetch: 10
```

Three publisher properties serve distinct roles:

- `publisher-confirm-type=correlated` matches confirms to each publish attempt via `CorrelationData`.
- `publisher-returns=true` + `template.mandatory=true` catches cases where an exchange **cannot route the message to any queue**.
- Confirm `ack=true` **can still arrive alongside a publisher return**; check `CorrelationData.getReturned()` before declaring success.

If the exchange **does not exist**, the error is typically a channel-level exception; do not expect a `NO_ROUTE` return as when the exchange exists without matching bindings.

### 6.3. Four Outcomes to Distinguish

| Broker Confirm | Returned Message | Publish Outcome | Pre-Shutdown Action |
| --- | --- | --- | --- |
| `ack=true` | `null` | `ROUTED_CONFIRMED` under active mandatory/returns config | May mark outbox routed; do not claim consumer finished |
| `ack=true` | Non-`null` | `UNROUTABLE` | Keep/fix outbox record; inspect routing/bindings |
| `ack=false` | Any | `NACK` | Record cause if present, controlled retry |
| No confirm before timeout | Unknown | `UNKNOWN` | Keep outbox pending for reconciliation / idempotent retry |

Each publish passes its own `CorrelationData` ID. Confirm/return callbacks can run on another thread; never block awaiting confirms inside `ReturnsCallback` or on a narrow executor.

**Without confirms enabled, there is no equivalent proof that pending publishes were accepted before shutdown.** Publisher draining becomes an application/outbox coordination problem rather than something solvable by `RabbitTemplate.convertAndSend` alone.

## 7. Spring Boot Example: Configuring Listeners with a Stop Timeout

### 7.1. Dependency

```xml
<!-- Spring Boot BOM manages the compatible Spring AMQP version -->
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

### 7.2. Configuring Only Necessary Options

Example for Spring Boot 3.x / Spring AMQP 3.x with Java 17+. Place each `public` class in its corresponding Java file in your project (this lesson provides snippets only).

```java
package example.reliability;

import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.boot.autoconfigure.amqp.SimpleRabbitListenerContainerFactoryConfigurer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class ListenerShutdownConfiguration {

    @Bean(name = "rabbitListenerContainerFactory")
    SimpleRabbitListenerContainerFactory rabbitListenerContainerFactory(
            SimpleRabbitListenerContainerFactoryConfigurer bootConfigurer,
            ConnectionFactory connectionFactory) {

        SimpleRabbitListenerContainerFactory factory =
            new SimpleRabbitListenerContainerFactory();

        // Keep settings from application.yml, converters, and retry if any.
        bootConfigurer.configure(factory, connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        factory.setPrefetchCount(10);

        // false: on stop, typically finishes prefetched messages too.
        // true: stops after current message; requeues remaining prefetched items.
        factory.setForceStop(false);

        // shutdownTimeout lives on the container, not directly on factory API.
        factory.setContainerCustomizer(container -> {
            container.setShutdownTimeout(15_000);   // ms
            container.setForceCloseChannel(true);  // when timeout exceeded
        });
        return factory;
    }
}
```

**Do not set `forceStop(true)` blindly for every workload.** If messages process fast and prefetch is small, draining prefetched items can be helpful. When fast active handover is needed or messages are long-running, enable force stop and expect redelivery.

Container `shutdownTimeout` is an **internal wait during stop**, not a replacement for Spring lifecycle or Kubernetes grace periods. When multiple containers stop concurrently or across phases, calculate budgets based on how they actually stop rather than naively summing numbers and assuming deadlines hold.

### 7.3. Listener: Business Transaction + Outbox

```java
package example.reliability;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrdersListener {
    private final OrderDatabaseService orderDatabaseService;

    public OrdersListener(OrderDatabaseService orderDatabaseService) {
        this.orderDatabaseService = orderDatabaseService;
    }

    @RabbitListener(id = "orders-listener", queues = "orders.in")
    public void onEvent(String eventJson) {
        // Different Spring Bean so @Transactional runs through Spring proxy.
        orderDatabaseService.applyEventAndInsertOutbox(eventJson);

        // When method returns normally, Spring AUTO acks per container.
        // If DB transaction fails, method throws and container decides retry.
    }
}
```

Business service contract (illustrative interface):

```java
public interface OrderDatabaseService {
    // Implement @Transactional on a Spring-managed service:
    // 1. Check eventId; if already processed, skip re-applying.
    // 2. Update order state.
    // 3. INSERT outbox(id, exchange, routingKey, payload, state='PENDING').
    // 4. COMMIT in the same DB transaction before returning.
    void applyEventAndInsertOutbox(String eventJson);
}
```

Because the listener **writes only DB + outbox** without publishing synchronously inside the callback, any unsent outbox rows survive shutdown for another instance to dispatch later. This is usually far more resilient than updating DB, publishing output, and acking input inline without durable state.

**Limitation:** `@Transactional` on the service must target the actual DB transaction manager; calling methods on `this` bypasses the proxy, and using unlinked data sources breaks atomic commit assumptions. Every event needs a stable ID, unique constraint/inbox, or transactional idempotency check.

## 8. Example: Tracking Individual In-Flight Publisher Confirms

To stop publishers cleanly, we wrap `RabbitTemplate`. This sample code aims to:

- **Register** an in-flight publish **before** calling `convertAndSend`.
- **Reject new publishes** once draining starts.
- Match confirm/return outcomes to the **exact `eventId`**, without mixing callbacks across messages.
- Await registered futures with a timeout; if still pending, log `UNKNOWN` and **keep the outbox record durably** rather than deleting it.

### 8.1. `TrackedRabbitPublisher`

```java
package example.reliability;

import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

@Component
public class TrackedRabbitPublisher {

    public enum Outcome {
        ROUTED_CONFIRMED,
        UNROUTABLE,
        NACK,
        UNKNOWN
    }

    private final RabbitTemplate rabbitTemplate;
    private final Object admissionLock = new Object();

    private boolean accepting = true;

    private final ConcurrentMap<String, CompletableFuture<Outcome>> pending =
        new ConcurrentHashMap<>();

    public TrackedRabbitPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public CompletableFuture<Outcome> publish(
            String eventId, String eventJson) {

        CorrelationData correlation = new CorrelationData(eventId);
        CompletableFuture<Outcome> result = new CompletableFuture<>();

        // Admission gate shares the lock with closeAdmission():
        // no publish can slip in between snapshotting and closing intake.
        synchronized (admissionLock) {
            if (!accepting) {
                throw new RejectedExecutionException(
                    "Publisher is draining; keep event in outbox");
            }
            if (pending.putIfAbsent(eventId, result) != null) {
                throw new IllegalArgumentException(
                    "Event is already in flight: " + eventId);
            }
        }

        correlation.getFuture().whenComplete((confirm, failure) -> {
            Outcome outcome;
            if (failure != null || confirm == null) {
                outcome = Outcome.UNKNOWN;
            } else if (!confirm.isAck()) {
                outcome = Outcome.NACK;
            } else if (correlation.getReturned() != null) {
                outcome = Outcome.UNROUTABLE;
            } else {
                outcome = Outcome.ROUTED_CONFIRMED;
            }

            // Production app: persist this outcome to outbox safely
            // before declaring the full publish workflow finished.
            result.complete(outcome);
            pending.remove(eventId, result);
        });

        try {
            rabbitTemplate.convertAndSend(
                "shop.events",
                "orders.created",
                eventJson,
                message -> {
                    message.getMessageProperties().setMessageId(eventId);
                    return message;
                },
                correlation
            );
        } catch (RuntimeException sendError) {
            // Send error does not prove the broker failed to store the message.
            result.complete(Outcome.UNKNOWN);
            pending.remove(eventId, result);
        }

        return result;
    }

    public boolean closeAdmissionAndAwait(Duration timeout)
            throws InterruptedException {

        CompletableFuture<?>[] snapshot;

        synchronized (admissionLock) {
            accepting = false; // no new publishes accepted from here on
            snapshot = pending.values().toArray(new CompletableFuture<?>[0]);
        }

        try {
            CompletableFuture.allOf(snapshot).get(
                Math.max(1L, timeout.toMillis()), TimeUnit.MILLISECONDS);
            return true;
        } catch (TimeoutException | ExecutionException incomplete) {
            return false;
        }
    }

    public int pendingCount() {
        return pending.size();
    }
}
```

**Purpose:** `closeAdmissionAndAwait` does not close `ConnectionFactory`. It merely blocks **registering** new publishes and waits for confirms of already-registered ones. Spring retains ownership of the connection factory and closes it during lifecycle teardown.

**Gaps in this sample to address before production:**

1. `result.complete(...)` fires on **broker/client signals**, not after outbox DB status persistence finishes. If outcomes persist asynchronously, include the **DB-write future** in the drained work set or persist synchronously before completing the future.
2. If `result` times out without completing, the snapshot wait returns false; once budget expires, the event must stay in the outbox for retry on a future run.
3. If code accepted a request yet has not called `publish` before admission closes, the wrapper rejects it. **Request handlers must persist to the outbox first**, letting workers publish when permitted; otherwise an app gate drops work.
4. Never send two concurrent publishes for the same `eventId` in one instance; keep IDs stable for business logic while ensuring at most one active in-flight attempt per event at a time.
5. For **end-to-end durable outcomes**, implement an outbox state machine (`PENDING`, `IN_FLIGHT`, `ROUTED_CONFIRMED`, `UNROUTABLE`, `UNKNOWN`), monitoring, and retries. Never delete outbox rows right after `convertAndSend` returns.

### 8.2. Future Timeouts and Ambiguous Outcomes

```text
CONFIRM_RECEIVED       -> classify ROUTED_CONFIRMED / UNROUTABLE / NACK
SEND_EXCEPTION         -> UNKNOWN unless proven definitely failed
NO_CONFIRM_BY_DEADLINE -> UNKNOWN
```

If the broker accepted the publish right before disconnect yet the confirm missed the deadline, another instance retrying the outbox can emit a duplicate. Make consumers **idempotent by `eventId`**, avoid tight retry loops, and log attempts.

Using `RabbitTemplate.invoke(...)` with `waitForConfirmsOrDie(timeout)` lets you await a **group of publishes on a dedicated channel** within one scope. Never call `waitForConfirms` casually outside `invoke(...)` on a channel-cached `RabbitTemplate`; channel isolation must be guaranteed. For concurrent publish sources, `CorrelationData` is usually easier to track per message.

## 9. Coordinator Example: Stop Listeners First, Publishers Second

### 9.1. New-Work Admission Gate

Stopping listeners alone is insufficient because HTTP endpoints or schedulers can keep producing events. Use an `IngressGate` flag to signal shutdown:

```java
package example.reliability;

import java.util.concurrent.atomic.AtomicBoolean;
import org.springframework.stereotype.Component;

@Component
public class IngressGate {

    private final AtomicBoolean acceptingNewWork = new AtomicBoolean(true);

    public void close() {
        acceptingNewWork.set(false);
    }

    public boolean acceptsNewWork() {
        return acceptingNewWork.get();
    }
}
```

**Important:** This flag works only if **every work-creating entry point** (HTTP controllers, `@Scheduled` pollers, queue consumers publishing downstream) checks and respects it. For already-accepted requests, never return success without persisting work; use a transactional outbox to retain data once the gate closes.

### 9.2. `ContextClosedEvent` Coordinator

In standard Spring Framework setups, `ContextClosedEvent` fires before the lifecycle processor stops `SmartLifecycle` beans. A synchronous listener can direct **stop registry → drain publishers** within bounded deadlines:

```java
package example.reliability;

import java.time.Duration;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

import org.springframework.amqp.rabbit.listener.RabbitListenerEndpointRegistry;
import org.springframework.context.ApplicationListener;
import org.springframework.context.event.ContextClosedEvent;
import org.springframework.stereotype.Component;

@Component
public class RabbitStopCoordinator
        implements ApplicationListener<ContextClosedEvent> {

    private final IngressGate ingress;
    private final RabbitListenerEndpointRegistry registry;
    private final TrackedRabbitPublisher publisher;

    private final AtomicBoolean stopping = new AtomicBoolean(false);

    public RabbitStopCoordinator(
            IngressGate ingress,
            RabbitListenerEndpointRegistry registry,
            TrackedRabbitPublisher publisher) {
        this.ingress = ingress;
        this.registry = registry;
        this.publisher = publisher;
    }

    @Override
    public void onApplicationEvent(ContextClosedEvent event) {
        if (!stopping.compareAndSet(false, true)) {
            return; // idempotent: prevent running twice
        }

        // 1. All work-intake sources must check this gate.
        ingress.close();
        System.out.println("Shutdown: external intake disabled");

        // 2. Stop Rabbit listeners and wait for callback once stopped.
        CountDownLatch listenersStopped = new CountDownLatch(1);
        registry.stop(listenersStopped::countDown);

        try {
            boolean stopped = listenersStopped.await(18, TimeUnit.SECONDS);

            if (!stopped) {
                System.err.println(
                    "Listener drain timed out; unacked deliveries may redeliver");
            } else {
                System.out.println("Listener containers stopped");
            }

        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            System.err.println("Interrupted while draining listeners");
        }

        // 3. Reject new publish attempts; wait for previously registered
        // attempts to receive broker outcomes or hit deadline.
        try {
            boolean confirmsDone =
                publisher.closeAdmissionAndAwait(Duration.ofSeconds(8));

            if (!confirmsDone) {
                System.err.printf(
                    "Publisher confirms pending=%d; keep outbox for retry%n",
                    publisher.pendingCount());
            } else {
                System.out.println("Publisher tracking drained");
            }

        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            System.err.println("Interrupted while draining publisher");
        }

        // 4. Do NOT manually close RabbitTemplate / ConnectionFactory / Channel here.
        // Spring context continues stopping lifecycle and destroying beans.
    }
}
```

**Conditions for this ordering example to behave properly:**

- The Section 7 listener handler **writes DB + outbox** and **does not depend on an inline publish completing during the callback**. If a listener publishes output inline before acking input, keep the publisher open until listeners drain or move to a durable outbox.
- HTTP/outbox/scheduler sources **respect `IngressGate`** and never call `RabbitTemplate` after `closeAdmissionAndAwait` snapshots pending work.
- All relevant `@RabbitListener`s are managed by **`RabbitListenerEndpointRegistry`**. Raw Java Client consumers require separate lifecycle handling.
- `ContextClosedEvent` is dispatched **synchronously** under standard event multicaster config. If switched to async, redesign the ordering logic.
- `registry.stop(...)` relies on container stop callbacks; if a container error prevents the callback, the latch times out. Never treat timeout as success.
- When the lifecycle processor later stops lifecycle beans, `stop` may be called again; keep stop operations idempotent and avoid closing shared resources prematurely.

**Why not `Thread.sleep(30_000)`?** Waiting a fixed interval proves neither that listeners finished nor that confirms arrived, while needlessly delaying clean shutdowns. Inspect **actual completion state** and apply deadlines only as failure safeguards.

### 9.3. Technical Example vs. Production Solution

`TrackedRabbitPublisher` and `RabbitStopCoordinator` demonstrate quiescence/draining mechanics, not a complete production framework. Add:

- Durable outbox persistence and transaction-safe outcome transitions.
- Stopping/pausing schedulers via `SmartLifecycle` or job managers, not just a flag if tasks are mid-run.
- Explicit policies for HTTP requests accepted yet still in flight.
- A **shared global time budget** propagating remaining deadlines across every step; the sample uses two fixed timeouts (18 + 8 seconds) for clarity.
- DB/HTTP timeouts even for requests started before shutdown.
- Structured logging, metrics, alerts, and `SIGTERM`/`SIGKILL` chaos tests.
- If adding custom `SmartLifecycle` beans, coordinate phases/`depends-on` so producer resources do not close while consumers still need them.

## 10. When Listeners Publish Output Inline Before Acking Input

Not every application uses a transactional outbox. A consumer might transform `orders.in` into `orders.processed` directly:

```text
Consume orders.in
     |
Validate / DB transaction
     |
Publish orders.processed
     |
Await confirm + check return
     |
Ack orders.in
```

This workflow involves explicit failure trade-offs:

- **Output publish succeeds yet input ack drops on network:** input redelivers; output may publish **twice**.
- **DB commits yet output publish stays unconfirmed:** after restart, you need a way to re-emit output.
- **Publisher stops too early:** active callbacks fail to publish output; input stays unacked and redelivers.
- **Input acked before output publish is durable:** crash between ack and output **loses** the downstream event.

The safest model for critical workloads is **inbox/outbox**:

1. Listener uses one transaction to commit business work and an outbox row for output.
2. Only after DB commit does the listener return and the container ack input.
3. An independent outbox dispatcher publishes output using correlated confirms + returns.
4. Mark the outbox completed only upon verified outcome persistence.
5. Even if the process dies between steps 2 and 3, the output event stays in the DB for a new instance to send.
6. If a publish succeeded yet its confirm was lost, retries may duplicate; target consumers deduplicate by event ID.

No atomic cross-system transaction automatically spans **RabbitMQ consumer ack + DB commit + RabbitMQ publish** merely from Spring AMQP or `@Transactional` on a listener.

## 11. Stopping Schedulers and HTTP Ingress: Commonly Missed Spots

A single instance can emit publishes from multiple entry points:

| Source | On `SIGTERM` | If Still Running After Publisher Closes |
| --- | --- | --- |
| `@RabbitListener` | Container stop/drain via registry | Listener may attempt output publish and fail |
| `@Scheduled` outbox poller | Stop claiming new batches; await current batch or keep outbox | `IN_FLIGHT` rows can get stranded without lease timeouts |
| HTTP controller | Return 503 or stop new intake; honor accepted requests per contract | API may claim success though message never sent |
| WebSocket / streaming request | Finish or cancel cleanly and persist pending work | Background callbacks may publish past deadline |
| `@Async` / `ExecutorService` | Stop submitting new tasks, `shutdown()` + bounded `awaitTermination` | Live tasks can hit closed connections |
| Raw Java Client consumer | Manually `basicCancel`/drain/close exact channels | Unknown to Spring's registry |

**Rule:** "Pending publishers equal zero" only means zero **tracked** publishes remain. If a scheduler can still start a new publish, that check becomes invalid. **Lock down all ingress sources** before snapshotting pending work.

With lease-based outbox polling, e.g.:

```text
PENDING -> CLAIMED (lease until T) -> PUBLISHING
      -> ROUTED_CONFIRMED
      -> RETRY / UNKNOWN on error or lease expiry
```

On shutdown, pollers stop claiming new rows. Rows currently claimed whose confirms miss the deadline become eligible for retry via lease/recovery mechanics. Never delete a row merely because a worker called `RabbitTemplate.convertAndSend`.

## 12. Timing Configuration in Docker and Kubernetes

### 12.1. Distinguishing Timeout Types

| Timeout | Enforced By | What It Protects |
| --- | --- | --- |
| DB/HTTP operation timeout | Business clients | Prevents callbacks from hanging forever |
| Listener `shutdownTimeout` | Spring AMQP container | Time waiting for in-flight handlers during stop |
| Publisher await timeout | Coordinator / outbox dispatcher | Time waiting for broker confirms/returns |
| `spring.lifecycle.timeout-per-shutdown-phase` | Spring lifecycle processor | Wait budget **per phase**, not total shutdown time |
| Web graceful shutdown timeout | Embedded web server / Spring lifecycle | Time allowed for active HTTP requests to finish |
| `terminationGracePeriodSeconds` | Kubernetes | Total time from termination start until possible `SIGKILL` |
| External deployment timeout | Orchestrator / CI pipeline | Rollout wait window; not an AMQP ack timeout |

If individual timeouts exceed the termination grace period, shutdown will still be forcibly killed before finishing.

### 12.2. Example Budget

Assuming a pod grace period of 50 seconds:

```yaml
# Illustrative Kubernetes Deployment PodSpec fragment:
spec:
  terminationGracePeriodSeconds: 50
```

Target budget:

| Phase | Max Expected Duration |
| --- | ---: |
| Stop ingress, readiness / HTTP drain | 4 seconds |
| Listener stop / drain | 18 seconds |
| Publisher confirm / outbox settlement | 8 seconds |
| Spring close connections, flush metrics/logs | 6 seconds |
| Margin for jitter / SIGTERM scheduling | 14 seconds |

**These numbers are examples, not universal defaults.** In reality, phases can overlap or multiple `SmartLifecycle` beans may exist, so measure via traces/metrics instead of relying on paper arithmetic. Keep DB/API timeouts small enough to fit inside the budget and plan for post-crash duplicates.

### 12.3. Readiness Probes Do Not Cancel Rabbit Consumers

Kubernetes removing a pod from Service endpoints on readiness failure reduces HTTP traffic, yet **does not stop** RabbitMQ consumers. RabbitMQ keeps delivering messages until listener containers cancel or channels close. Conversely, stopping Rabbit listeners does not stop HTTP/schedulers from publishing. Both sides must be coordinated.

If using a `preStop` hook, remember it **consumes the pod's termination grace period** and can execute before `SIGTERM`. Avoid long `sleep`s in `preStop` that starve actual draining time.

### 12.4. `SIGKILL` and Crashes

No Java/Spring shutdown hook executes on `SIGKILL` or power loss. Safety must rest on:

- RabbitMQ retaining unacked messages and requeueing them after disconnect;
- DB transactions and idempotency preventing duplicate updates;
- durable outbox preserving events with unconfirmed publish states;
- controlled producer retries and duplicate-tolerant consumers;
- monitoring and reconciliation to catch stranded events.

**Graceful shutdown is an optimization to cut redeliveries and interrupted work, not an exactly-once protocol.**

## 13. Observing Shutdown and Measuring "Drained"

### 13.1. Recommended Metrics

| Metric / Event | Meaning | Alerting Hint |
| --- | --- | --- |
| `shutdown_phase_duration_seconds` | Duration of each shutdown stage | Exceeding allocated budget |
| `listener_inflight_count` | Active callbacks/processing tasks | Non-zero after deadline |
| RabbitMQ `messages_unacknowledged` | Deliveries unacked on broker | High unacked during rollout or post-stop |
| `publisher_pending_confirm_count` | Sent publishes awaiting outcomes | Non-zero at publisher deadline |
| `publisher_confirm_nack_total` | Broker/framework confirm failures | Abnormal spike |
| `publisher_return_total` | Unroutable messages | Topology/routing drift |
| `outbox_pending_age_seconds` | Age of unsent/unconfirmed outbox events | Stuck events |
| `consumer_redelivery_total` | Redelivered messages | Spiking after deploys, duplicate risk |
| `shutdown_timeout_total` | Listener or publisher stop timeouts | Needs sizing or policy tuning |
| `duplicate_event_skipped_total` | Duplicates caught by idempotency | Spikes after network/stop events |

Never put delivery tags or random correlation IDs in metric labels with unbounded cardinality. Include them in structured logs with proper security redaction.

### 13.2. Easily Parseable Sample Logs

```text
2026-11-28T15:05:00+07:00 INFO  shutdown.begin reason=SIGTERM pod=orders-v2-5
2026-11-28T15:05:00+07:00 INFO  ingress.closed newWorkAccepted=false
2026-11-28T15:05:01+07:00 INFO  listeners.stop.started registryCount=2
2026-11-28T15:05:03+07:00 INFO  listener.business.committed eventId=evt-41
2026-11-28T15:05:03+07:00 INFO  listener.ack.sent eventId=evt-41
2026-11-28T15:05:05+07:00 INFO  listeners.stop.completed
2026-11-28T15:05:05+07:00 INFO  publisher.admission.closed pending=3
2026-11-28T15:05:07+07:00 INFO  publisher.outcome eventId=evt-51 result=ROUTED_CONFIRMED
2026-11-28T15:05:07+07:00 WARN  publisher.outcome eventId=evt-52 result=UNROUTABLE
2026-11-28T15:05:08+07:00 INFO  publisher.drained pending=0
2026-11-28T15:05:08+07:00 INFO  shutdown.coordination.completed
```

`listener.ack.sent` indicates only that the client **sent** the ack—there is no separate broker confirmation for consumer acks. If the network drops at that instant, the broker may miss it and redeliver the message. Keep event IDs for reconciliation.

### 13.3. When Can Shutdown Be Considered Successful?

For a controlled shutdown:

- All new work intake has stopped or accepted work was durably persisted.
- Listener stop callback arrived before the deadline; no untracked business tasks remain running.
- All **tracked** publishers received confirms/returns or were durably marked `UNKNOWN`/`PENDING`.
- Spring releases connections/channels in lifecycle order; process exits before `SIGKILL`.
- After restart, unfinished outbox items resume, and redelivered messages do not re-apply business mutations.

Merely observing "process exit code 0" or "consumer count = 0" is insufficient proof of zero data loss.

## 14. Hands-On Testing

### 14.1. Preparation

- RabbitMQ with queue `orders.in`, exchange `shop.events`, and binding `orders.created`; enable publisher confirms and returns.
- Spring Boot app with the Section 7 listener, event-ID outbox, and `TrackedRabbitPublisher`.
- Test harness capable of sending `SIGTERM`, cutting connections, or simulating broker faults.
- Test table tracking `eventId`, `orderId`, timestamp, and execution count to verify idempotency.
- If using `@Scheduled` for outbox dispatch, ensure it honors the gate/lease in the lab.

### 14.2. Scenario Matrix

| Test | Simulation | Expected Behavior to Verify |
| --- | --- | --- |
| T1 — Idle shutdown | No pending messages/publishes, send `SIGTERM` | Fast clean stop, zero errors; resources close in lifecycle order |
| T2 — Listener mid-DB-write | Simulate 3s DB work, send `SIGTERM` mid-flight | Callback commits and acks before timeout |
| T3 — Listener exceeds deadline | DB sleeps longer than `shutdownTimeout` | Container may force-close channel; unacked messages requeue |
| T4 — Large prefetch | Prefetch 50, slow handler, stop | Compare `forceStop=false` vs `true`; unprocessed items may redeliver |
| T5 — Slow publisher confirms | Broker/network delays confirm | Coordinator waits up to timeout; does not close early |
| T6 — Lost confirm | Sever connection post-publish before confirm | Outbox stays `UNKNOWN`; idempotent retry on next run |
| T7 — Unroutable publish | Send bad routing key with mandatory | Return + confirm classified `UNROUTABLE`; never marked succeeded |
| T8 — Active scheduler | Attempt publish after gate closes | Gate rejects, outbox keeps row for later, zero lost work |
| T9 — Accepted HTTP request | Request running as `SIGTERM` arrives | Returns success only after business/outbox transaction commits |
| T10 — Inline consume→publish | Listener publishes output before acking input | Never stop publisher before listener; test duplicate possibilities |
| T11 — Manual ack thread pool | Handler submits async and returns early | Drain includes active workers, acks on right channel, no double ack |
| T12 — `SIGKILL` | Force kill mid-DB/outbox work | Hooks do not run; restart recovers messages/outbox safely |
| T13 — Broker down | Stop app while broker is offline | Does not hang forever; logs `UNKNOWN`, preserves outbox |
| T14 — Two-instance rolling update | Stop instance A while B stays up | B receives any redeliveries without duplicate business processing |

**Note:** Never run broker-killing or force-kill tests against production. Save RabbitMQ Management UI snapshots, logs, database rows, and outbox states to verify message paths.

### 14.3. Extended Exercises

1. Test `prefetchCount=1` vs. `prefetchCount=50` with 1-second handler duration. Measure stop times with `forceStop` on and off.
2. Modify `TrackedRabbitPublisher` to return `CompletionStage<Outcome>` and persist outcomes transaction-safely to the outbox **before** allowing drain to finish.
3. Add a scheduled outbox dispatcher with lease/expiry; verify rows claimed by instance A are recovered by B after A crashes.
4. Switch the listener from `AUTO` to `MANUAL`, inject processing faults, and settle all `ack/nack/reject` paths on the exact channel.
5. Publish with an unbound routing key; confirm `publisher confirm ack=true` can still arrive alongside `return=NO_ROUTE`.
6. Write an integration test verifying **zero dropped events**, tolerating message redeliveries, while DB state remains strictly idempotent.

**Passing criteria:** Learners prove a "clean stop" using listener/publisher/outbox state rather than relying solely on a `"Spring context closed"` log line.

## 15. Troubleshooting Common Shutdown Failures

| Symptom | Likely Cause | Resolution |
| --- | --- | --- |
| App exits fast yet outbox still has unsent events | Connections closed before confirms or outbox worker did not drain | Retain `PENDING/UNKNOWN` rows; add publisher tracking and worker resume |
| Spring listener stops slower than expected | Large prefetch, slow DB handlers, huge backend timeouts | Tune prefetch, `forceStop`, deadlines, and DB timeouts |
| Messages processed twice after rollout | DB committed before ack and ack was lost; channel closed | Enforce idempotency by `eventId`; never use delivery tags as durable IDs |
| Publisher confirms enabled yet pending forever | Callback broken/network lost, tracker missed registration or completion | Verify `publisher-confirm-type=correlated`, connections, futures, and monitoring |
| `ack=true` yet message missing from queue | Exchange unroutable, publisher return arrived | Enable mandatory + returns, check `getReturned()` and bindings |
| App stopping yet scheduler keeps publishing | Not all publish sources gated | Add gates/leases and manage scheduler lifecycle |
| `@PreDestroy` calling `RabbitTemplate` gets connection closed | ConnectionFactory bean already closing/closed | Move drain to lifecycle phase or `ContextClosedEvent` |
| Manual ack throws `unknown delivery tag` at stop | Acked on wrong channel or async callback acked after close/reconnect | Ack on exact channel; never keep tags past delivery lifetime |
| Consumers keep running after registry stop | Custom thread pool unmanaged by container or stop timed out | Track/drain custom pools explicitly; add timeouts and idempotency |
| `forceStop=true` spikes Ready count after shutdown | Unacked prefetched messages requeued | Expected behavior; monitor redeliveries |
| `SIGKILL` hits before stop logs finish | Grace period shorter than real drain, or `preStop` wastes time | Increase/optimize budgets and inspect per-step timeouts |
| Pod removed from Service yet Rabbit listener keeps consuming | Readiness affects HTTP only | Explicitly stop containers and await callbacks |
| Outbox row deleted right when `convertAndSend` returns | No verified confirm/return yet | Finalize outbox only on broker outcome, or keep `UNKNOWN` |
| Multiple callbacks overwrite outbox status out of order | Confirm, retry, and timeout racing | Enforce idempotent state transitions by event ID / attempt ID |
| Setting the same 30s timeout on every step | Sum exceeds termination grace period | Share one deadline and budget across steps |

## 16. Self-Assessment Questions

1. **Does Spring Boot graceful HTTP shutdown automatically stop `@RabbitListener` and await publisher confirms?** No; listeners and producers have separate lifecycles requiring explicit configuration and coordination.
2. **Why must new work intake stop before waiting for pending publisher confirms to hit 0?** Otherwise a scheduler or HTTP handler could initiate new publishes right after snapshotting, invalidating the drained check.
3. **What does `RabbitListenerEndpointRegistry.stop(Runnable)` wait for?** The callback runs once registry-managed containers complete stop per their semantics; this excludes outbox workers, publishers, and consumers outside the registry.
4. **Does `forceStop=true` ack all prefetched messages?** No. It allows stopping after the current message and requeues remaining unprocessed prefetched messages.
5. **How do `shutdownTimeout` and `terminationGracePeriodSeconds` differ?** The former bounds internal listener-container wait during stop; the latter is the Kubernetes pod termination deadline.
6. **Is Spring's `AcknowledgeMode.AUTO` equivalent to RabbitMQ autoAck?** No; the container typically acks after the listener finishes cleanly. `NONE` corresponds to autoAck.
7. **What happens if the DB commits and the connection drops before consumer ack?** The message may redeliver. Consumers must be idempotent by event ID.
8. **Does a publisher confirm timeout mean the broker never received the message?** No. The state is `UNKNOWN`; retrying can create duplicates.
9. **Does publisher confirm `ack=true` prove the message routed properly?** Not alone; check returns when mandatory/returns are enabled.
10. **Why avoid closing the connection factory manually inside `@RabbitListener` or `@PreDestroy`?** It can cut off pending callbacks/publishes and race with Spring's lifecycle.
11. **If a listener only writes DB + outbox, does stopping before the outbox dispatches lose the message?** No, provided the transaction committed durably and a dispatcher can resume.
12. **Can graceful shutdown be guaranteed to run on `SIGKILL`?** No. Rely on redelivery, outbox, and idempotency to survive hard crashes.
13. **Does `spring.lifecycle.timeout-per-shutdown-phase=25s` mean the whole app has only 25 seconds?** No, that budget applies **per phase**; overall limits also depend on the orchestrator deadline.
14. **The registry was stopped, yet a custom Java Client consumer still receives messages—why?** The registry does not manage consumers created outside `@RabbitListener`.
15. **Why monitor outbox age?** Because zero pending publisher confirms does not prove events not yet picked up for publishing have been processed.

## 17. Key Production Takeaways

- **Stop accepting new work first, drain listeners then publishers, and then let Spring release resources.**
- For consume→publish apps, never cut off publishers before listeners finish, or switch to a **transactional outbox**.
- Size `shutdownTimeout`, `forceStop`, prefetch, worker pools, and DB/API timeouts alongside **`terminationGracePeriodSeconds`**.
- Track publishes via `CorrelationData` and check **confirm + return** rather than inferring success from `convertAndSend`.
- Whenever confirm or ack outcomes are ambiguous, **keep outbox rows and tolerate redeliveries**; never assume messages were lost or succeeded.
- **Idempotency** is mandatory to survive network drops, rollbacks, `SIGKILL`, and rolling deployments.
- `ContextClosedEvent` or `SmartLifecycle` can coordinate order, provided duplicate stops are avoided and all work-intake paths are controlled.
- Test thoroughly against `SIGTERM`, timeouts, broker disconnects, publisher returns, and forced kills; verify via DB, outbox, and queue metrics.

## References

- [Spring AMQP — Message Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): `shutdownTimeout`, `forceStop`, `forceCloseChannel`, prefetch, and acknowledgement modes.
- [Spring AMQP — Container Management](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/container-management.html): `RabbitListenerEndpointRegistry`, stop/start management, and prefetched message handling.
- [Spring AMQP — AmqpTemplate / Correlated Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html): `CorrelationData`, publisher confirms/returns, `RabbitTemplate.invoke`, and scoped operations.
- [Spring Boot — Graceful Shutdown](https://docs.spring.io/spring-boot/reference/web/graceful-shutdown.html): `server.shutdown` and `spring.lifecycle.timeout-per-shutdown-phase`.
- [Spring Framework — Lifecycle and `SmartLifecycle`](https://docs.spring.io/spring-framework/reference/core/beans/factory-nature.html): start/stop phases and callbacks.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): delivery ack, publisher confirm, and redelivery.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): disconnects, message safety, and idempotency.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): connection/channel lifecycles and recovery.

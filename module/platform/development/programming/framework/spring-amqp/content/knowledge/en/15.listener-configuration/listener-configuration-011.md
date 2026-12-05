# RabbitListenerEndpointRegistry and Start/Stop Management by ID

In an asynchronous processing system, you sometimes need to **temporarily pause one specific group of consumers** while keeping the rest of the Spring Boot application running. For example, if the invoicing service encounters a database outage, operations may want to stop consuming new messages from the billing queue, resolve the issue, and then resume processing the backlog. Shutting down the entire JVM would disrupt other listeners that are still working normally.

With **Spring AMQP**, `@RabbitListener` methods are wrapped by the framework into **listener containers**. `RabbitListenerEndpointRegistry` lets you look up those containers by the **`id` declared on the annotation**, inspect their lifecycle state, and invoke `start()`/`stop()` per container.

This lesson sits in the **Declarative Listeners** chapter of the **SPRING_AMQP** module, bringing together `RabbitTemplate`, exchanges, queues, bindings, `@RabbitListener`, and real operational scenarios. At the same time, we will distinguish stopping a container from consumer acknowledgements, retries, dead-lettering, transactions, and RabbitMQ monitoring so you never confuse "stopped" with "finished processing every message."

## 1. Why Control Individual Listeners by ID?

Suppose a single application handles two responsibilities: processing orders for billing and sending notifications.

```mermaid
flowchart LR
    P["Order Service / RabbitTemplate"] --> E{{"orders.lifecycle.exchange"}}
    E -->|"orders.billing"| BQ[("orders.billing.jobs")]
    E -->|"orders.notification"| NQ[("orders.notification.jobs")]
    BQ --> BC["billingListener container"]
    NQ --> NC["notificationListener container"]
    BC --> BH["@RabbitListener billing"]
    NC --> NH["@RabbitListener notification"]
    R["RabbitListenerEndpointRegistry"] -. "stop billingListener" .-> BC
    R -. "start notificationListener" .-> NC
```

When you pause `billingListener`, Spring stops actively consuming new deliveries for that listener once shutdown completes. The `orders.billing.jobs` queue **still exists**, exchanges/bindings **do not disappear**, producers **can still publish** to the queue, and other listeners **do not have to stop**.

| Requirement | Appropriate Control | What Not to Do |
| --- | --- | --- |
| Billing maintenance | `stop()` the `billingListener` container | Stop all of RabbitMQ or the JVM when only one group has an error |
| Hold backlog briefly to inspect payloads | Stop the consumer and inspect `Ready` and `Unacked` | Delete the queue or binding to "pause" |
| Resume consumption after fixing the issue | `start()` the exact container | Spin up extra uncontrolled containers on the same queue |
| Only one environment auto-starts the listener | `autoStartup=false` or matching lifecycle config | Rely on connection timing and "hope" the listener hasn't started |
| Multi-instance deployment | Coordinate state **per instance** and at deployment level | Assume one JVM's registry stops consumers across all JVMs |

**The registry controls listener containers, not broker queues directly.** Nor is it a tool to delete, purge, or move messages to a DLQ.

## 2. What Does `RabbitListenerEndpointRegistry` Manage?

When annotation processing for `@RabbitListener` is enabled, Spring creates and registers listener endpoints, typically through `RabbitListenerAnnotationBeanPostProcessor` and `RabbitListenerEndpointRegistrar`. Those endpoints produce **message listener containers** via an appropriate `RabbitListenerContainerFactory`. `RabbitListenerEndpointRegistry` manages the lifecycle of containers registered through this mechanism.

Key APIs:

```java
import org.springframework.amqp.rabbit.listener.MessageListenerContainer;
import org.springframework.amqp.rabbit.listener.RabbitListenerEndpointRegistry;

// registry injected from Spring context
MessageListenerContainer container =
        registry.getListenerContainer("billingListener");

if (container != null) {
    boolean running = container.isRunning();
    if (!running) {
        container.start();
    }
    // When needed:
    container.stop();
}
```

This snippet is illustrative; in real applications, handle `null`, authorization, transitional states, and startup failures.

### Important Boundaries

- **`@RabbitListener`'s `id`** is a container lookup key. It is not a routing key, queue name, consumer tag, or message ID.
- The registry primarily manages **containers created for annotated endpoints**. A `SimpleMessageListenerContainer` you define manually as a `@Bean` does not automatically appear in this registry via the same mechanism; to control it, inject that bean directly.
- The registry is a bean inside the **current `ApplicationContext`**, not a distributed state store. Two replicas of the same service have **two separate registries**.
- `container.isRunning()` reflects **Spring-side lifecycle state**. It does not guarantee the consumer is actually connected, receiving broker deliveries, or that the backlog is empty.
- `start()`/`stop()` control container activity; they **do not alter exchange, queue, or binding definitions** and do not change retry, acknowledgement, or DLX rules.

Some Spring AMQP versions expose APIs like `getListenerContainerIds()`, `getListenerContainers()`, and `getAllListenerContainers()`. When listing container states, check the API for your **exact project version**; notably, containers managed by the endpoint registry can differ from container beans declared directly in the context.

## 3. Declaring Explicit `id` and `autoStartup`

A basic listener:

```java
@RabbitListener(
    id = "billingListener",
    queues = "orders.billing.jobs",
    autoStartup = "false"
)
public void handleBilling(String payload) {
    // Process billing.
}
```

Each attribute plays a distinct role:

| Attribute | Role | Operational Impact |
| --- | --- | --- |
| `id` | Identifier of the listener container in the context's registry | Used with `getListenerContainer("billingListener")` |
| `queues` | Queues consumed by the container | Do not use as the container ID when a separate `id` is set |
| `autoStartup` | Whether the container starts automatically with the context | `"false"` lets you wait for an explicit `start()` |
| `containerFactory` | Selects container configuration for the listener | Affects concurrency, prefetch, acknowledgement, and error handler |
| `concurrency` | Tunes consumer/container concurrency per factory | Does not change application replica count |

Pick an **explicit, stable `id` unique within the `ApplicationContext`**; for example `billingListener`, `notificationListener`, or `invoiceRetryListener`. If omitted, the framework generates a name, which should never be relied on as an operational control contract.

`autoStartup="false"` means the listener **does not start automatically during standard context startup**; the application can later call `start()` at the right moment. Good use cases include waiting for a readiness check, planned maintenance, or post-migration processing. However, if the entire application restarts, a previous `stop()` state **is not automatically persisted**. To keep a listener stopped across restarts, store external coordination config/state and apply it on boot.

**Never assign the same `id` to two annotated listeners** in the same registry. Duplicate IDs can cause endpoint registration to fail or make it unclear which container is actually controlled.

## 4. Sample Project: One Exchange, Two Queues, and Two Listeners

Assume a Spring Boot project whose parent/BOM manages dependency versions:

```xml
<!-- pom.xml -->
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

For local use, against a broker with user `app_local` and virtual host `orders_local`:

```yaml
# application-local.yml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: app_local
    password: local-demo-only
    virtual-host: orders_local
```

These are **practice-only** settings, not production secrets. In containers/Kubernetes, `localhost` does not point to a RabbitMQ instance in another container. Production should use dedicated configuration, secure credentials, and TLS where appropriate.

### 4.1. Declaring Topology

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.amqp.rabbit.annotation.EnableRabbit;

@Configuration
@EnableRabbit
public class ListenerLifecycleTopology {
    public static final String EXCHANGE = "orders.lifecycle.exchange";
    public static final String BILLING_QUEUE = "orders.billing.jobs";
    public static final String NOTIFICATION_QUEUE = "orders.notification.jobs";
    public static final String BILLING_KEY = "orders.billing";
    public static final String NOTIFICATION_KEY = "orders.notification";

    @Bean
    public DirectExchange lifecycleExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    public Queue billingQueue() {
        return QueueBuilder.durable(BILLING_QUEUE).build();
    }

    @Bean
    public Queue notificationQueue() {
        return QueueBuilder.durable(NOTIFICATION_QUEUE).build();
    }

    @Bean
    public Binding billingBinding(
            @Qualifier("billingQueue") Queue queue,
            @Qualifier("lifecycleExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange).with(BILLING_KEY);
    }

    @Bean
    public Binding notificationBinding(
            @Qualifier("notificationQueue") Queue queue,
            @Qualifier("lifecycleExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange).with(NOTIFICATION_KEY);
    }
}
```

Spring Boot normally auto-configures `RabbitAdmin` with `spring-boot-starter-amqp` when conditions match; once connected, topology beans can be declared on RabbitMQ. **Creating beans in Spring does not guarantee the broker declared them successfully.** Verify exchange, queue, binding names, user permissions, and virtual host in the RabbitMQ Management UI.

### 4.2. Two Listeners with Different Lifecycles

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderLifecycleConsumers {
    private static final Logger log =
            LoggerFactory.getLogger(OrderLifecycleConsumers.class);

    @RabbitListener(
        id = "billingListener",
        queues = ListenerLifecycleTopology.BILLING_QUEUE,
        autoStartup = "false"
    )
    public void onBilling(String text) {
        log.info("Billing event received: {}", text);
        // Validate, process business logic, record eventId/idempotency.
    }

    @RabbitListener(
        id = "notificationListener",
        queues = ListenerLifecycleTopology.NOTIFICATION_QUEUE
    )
    public void onNotification(String text) {
        log.info("Notification event received: {}", text);
        // Send notifications and handle errors independently from billing.
    }
}
```

What to verify after boot: `billingListener` is registered in the registry yet **does not start automatically** due to `autoStartup=false`; `notificationListener` starts normally. Both methods accept `String` because the demo sends text through a suitable converter. When switching to JSON DTOs, align `MessageConverter` and schemas across producer and consumer.

### 4.3. Sending Messages with `RabbitTemplate`

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderLifecyclePublisher {
    private final RabbitTemplate template;

    public OrderLifecyclePublisher(RabbitTemplate template) {
        this.template = template;
    }

    public void publishBilling(String text) {
        template.convertAndSend(
                ListenerLifecycleTopology.EXCHANGE,
                ListenerLifecycleTopology.BILLING_KEY, text);
    }

    public void publishNotification(String text) {
        template.convertAndSend(
                ListenerLifecycleTopology.EXCHANGE,
                ListenerLifecycleTopology.NOTIFICATION_KEY, text);
    }
}
```

The producer keeps publishing to the **exchange and routing key** even when the billing listener is stopped. As long as the queue exists and routing succeeds, messages can wait for the consumer to return—subject to TTL, queue length limits, delivery mode, queue type, broker health, and policies. Never assume "every message is guaranteed to stay forever" simply because you called `stop()` on the container.

## 5. Safe Start/Stop Control Service by ID

Inject `RabbitListenerEndpointRegistry` into an operational service. Use an **allowlist of known IDs** instead of accepting arbitrary names from untrusted requests:

```java
import java.util.Set;

import org.springframework.amqp.rabbit.listener.MessageListenerContainer;
import org.springframework.amqp.rabbit.listener.RabbitListenerEndpointRegistry;
import org.springframework.stereotype.Service;

@Service
public class ListenerLifecycleManager {
    private static final Set<String> ALLOWED_IDS =
            Set.of("billingListener", "notificationListener");

    private final RabbitListenerEndpointRegistry registry;

    public ListenerLifecycleManager(RabbitListenerEndpointRegistry registry) {
        this.registry = registry;
    }

    private MessageListenerContainer find(String id) {
        if (!ALLOWED_IDS.contains(id)) {
            throw new IllegalArgumentException("Unsupported listener id: " + id);
        }
        MessageListenerContainer container = registry.getListenerContainer(id);
        if (container == null) {
            throw new IllegalStateException("Listener not registered: " + id);
        }
        return container;
    }

    public boolean isRunning(String id) {
        return find(id).isRunning();
    }

    public void start(String id) {
        MessageListenerContainer container = find(id);
        if (!container.isRunning()) {
            container.start();
        }
    }

    public void stop(String id) {
        MessageListenerContainer container = find(id);
        if (container.isRunning()) {
            container.stop();
        }
    }
}
```

Here `MessageListenerContainer` is the interface in `org.springframework.amqp.rabbit.listener`; containers created for `@RabbitListener` implement Spring's lifecycle, exposing `start()`, `stop()`, and `isRunning()`.

**Why check `isRunning()`?** To avoid redundant state-transition calls and keep code readable. It is **not a synchronization lock**: two threads controlling the same container concurrently can read stale state. In real systems, serialize operational commands and guard against concurrent duplicate commands from multiple administrators.

**Never expose an unauthenticated public REST endpoint** for `start/stop`. If you provide an operational endpoint, enforce authentication, admin authorization, audit logging, and environment/instance checks; consider controlled deployment orchestration or runbooks.

### 5.1. Does `stop` Wait for Completion?

`stop()` initiates shutdown per the container's lifecycle; depending on container type and config, it may block or perform parts of shutdown asynchronously. If you need notification **when stop truly completes**, Spring's `SmartLifecycle` supports a callback:

```java
MessageListenerContainer container =
        registry.getListenerContainer("billingListener");
if (container != null) {
    container.stop(() -> {
        // Called when the container reports stop completion.
        // Record status only; avoid blocking work inside the callback.
    });
}
```

Never treat this callback as "every business task committed cleanly." If the listener was processing a long-running message, verify stop mechanics, shutdown timeouts, outstanding deliveries, and ack outcomes independently. Do not run long database transactions or bulk republishes inside lifecycle callbacks.

## 6. Controlling Startup in Practical Scenarios

### 6.1. Starting Based on Readiness

A simple pattern is leaving `billingListener` with `autoStartup=false`, then calling `start` **only after** the application verifies downstream dependencies are ready. Example creating a runner **only in the `local` profile**—do not copy verbatim to production:

```java
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;

@Configuration
public class ListenerLifecycleDemo {
    @Bean
    @Profile("local")
    ApplicationRunner demoLifecycle(
            OrderLifecyclePublisher publisher,
            ListenerLifecycleManager manager) {
        return args -> {
            // Billing is not auto-started, so sample messages can accumulate.
            publisher.publishBilling("bill:ORD-1001");
            publisher.publishNotification("notify:ORD-1001");

            // In this demo, start billing after publishing.
            manager.start("billingListener");
        };
    }
}
```

**Keep relative timing in mind:** the runner runs after context initialization, yet `notificationListener` may already have connected and started receiving messages earlier. If the broker is not ready yet, publishing or starting can fail; production needs proper readiness and recovery policies rather than treating a runner as a delivery guarantee.

### 6.2. Stopping for Maintenance, Then Resuming

Operational runbook order:

1. Identify the listener ID and **instance** to stop; record the reason, operator, and timestamp.
2. Call `manager.stop("billingListener")` via an authorized control path.
3. Verify in RabbitMQ Management UI: the queue's consumer count from that instance drops; if no other instances remain, the consumer count drops to 0.
4. Inspect any in-flight deliveries, `Unacked`, `Ready` backlog, and errors; wait for safe drain/stop conditions.
5. Fix the downstream service or configuration, and verify readiness and broker health.
6. Call `manager.start("billingListener")`, verify the new consumer appears, and watch the backlog drain.
7. Monitor redelivery rates, retries, DLQs, business errors, and load limits during catch-up.

If maintenance requires **zero new deliveries across all instances**, stop that listener on **every replica** or use centralized orchestration. Calling stop on one pod does not stop consumers running on other pods.

### 6.3. Starting All Containers Is Not Always Right

The registry is a `SmartLifecycle` component that manages the lifecycle of multiple containers. However, when business needs require stopping **only billing** while keeping notifications active, **do not use** `registry.stop()`/`registry.start()` as a per-listener admin tool. Fetch the exact container by ID instead.

Especially when some listeners have `autoStartup=false`, a bulk start should not be relied upon to respect per-endpoint startup policies identically across every Spring AMQP version. The clearest operational flow is controlling the specific containers whose state needs to change.

## 7. How Stopping a Listener Affects Messages and ACKs

Stopping does not undo publish outcomes. **Producers can still publish to the queue**, while the broker only dispatches messages to registered, ready consumers.

```text
RabbitTemplate --> exchange --> queue (durable)
                                  |
                  billingListener STOPPED
                                  |
                 Ready may grow with publish rate

billingListener STARTED --> broker dispatches delivery --> process --> ack/nack
```

Scenarios to evaluate:

| State When Stopping | What Can Happen | What to Observe |
| --- | --- | --- |
| Messages still **Ready** in queue | Wait for a consumer, unless TTL expires, length limit hits, or another broker policy applies | `messages_ready`, TTL, queue policies |
| Messages already delivered and **Unacked** | Container may wait for processing/ack to finish, or closing channel/connection causes broker redelivery | `messages_unacknowledged`, shutdown timeout, redelivery |
| Listener uses Spring **AUTO ack** | Container normally acks after successful execution; errors route to error handler/requeue per config | Consumer exceptions, retries, reject/DLQ |
| Listener uses **MANUAL ack** | Business code must issue valid ack/nack on the channel | Delivery tags, lingering unacked messages, stop timeout |
| Other consumers also read the queue | **Remaining live** consumers keep receiving messages | Consumer count per queue and per instance |
| Queue has TTL, length limit, overflow policy | Backlog may be dropped/rejected/dead-lettered per policy | Effective policy, DLQ, and broker metrics |

**Spring AMQP `AUTO` ack** differs from RabbitMQ `autoAck=true` (no-ack). `AcknowledgeMode.AUTO` has the listener container ack when the method succeeds; `AcknowledgeMode.NONE` corresponds to delivering without consumer acks. Never confuse start/stop state with ack mode.

### Risks with Long Processing and Restarts

Suppose `billingListener` writes an invoice to the DB, and the JVM dies before the consumer acks. Once the listener or another instance restarts, RabbitMQ can **redeliver the same message**. Therefore:

- Use `eventId` or a business key with a database unique constraint/transaction for idempotent processing.
- Ensure recovery logic tolerates partially processed messages.
- Keep processing times bounded and tune prefetch and concurrency appropriately.
- Never assume `stop()` acts as a "transaction" guaranteeing all in-flight work completed.

If a consumer fails repeatedly, configure bounded retries with backoff and DLX/DLQ. Stopping the consumer only **stops new deliveries**; it does not send failed messages to a DLQ or fix the root cause. With quorum queues, also account for delivery limits and how your RabbitMQ version handles failed deliveries.

## 8. Registry and Listener Container Factory Configuration

The registry controls **lifecycle**, while `RabbitListenerContainerFactory` defines **how the container operates**.

Example custom billing configuration when prefetch/concurrency control is needed (Spring Boot usually provides a default factory; this is only a custom example):

```java
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class BillingListenerFactoryConfig {
    @Bean
    SimpleRabbitListenerContainerFactory billingContainerFactory(
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setConcurrentConsumers(2);
        factory.setMaxConcurrentConsumers(4);
        factory.setPrefetchCount(20);
        return factory;
    }
}
```

When using a custom factory, point the annotation to it:

```java
@RabbitListener(
    id = "billingListener",
    queues = ListenerLifecycleTopology.BILLING_QUEUE,
    autoStartup = "false",
    containerFactory = "billingContainerFactory"
)
public void onBilling(String text) {
    // Handle event.
}
```

This is an **alternative method illustration** replacing `onBilling` in Section 4—do not declare **two** `@RabbitListener` methods with the same ID simultaneously. In a practice app, pick **one** declaration for the billing listener.

When overriding Spring Boot's default factory, you must check all other settings yourself—acknowledgement, retry/error handler, message converter, observation, transactions, and executor. Constructing a factory manually does not automatically inherit every property set for the default factory. If an exercise only needs start/stop by ID, creating a custom factory is **optional**.

### Changing Concurrency Differs from Stopping a Container

For some container types, Spring AMQP lets you adjust concurrency via container APIs. Scaling consumers up or down affects throughput/prefetch, which **does not mean the same thing** as `stop()`. If a system is overloaded, pinpoint whether the bottleneck is the consumer, broker, database, or downstream before raising concurrency. Adding consumers can make DB or downstream API failures worse.

## 9. Observing State and Building Operational Dashboards

Combine **local registry state** with **actual RabbitMQ broker state**:

| Signal | Source | Question Answered |
| --- | --- | --- |
| `registry.getListenerContainer(id) == null` | Spring app | Is the ID registered in this instance? |
| `container.isRunning()` | Spring app | Is the container in the `running` lifecycle state? |
| Active consumer count | RabbitMQ Management | How many consumers does the broker see on the queue? |
| `messages_ready` | Broker queue | How many messages are waiting for delivery? |
| `messages_unacknowledged` | Broker queue | How many deliveries are awaiting ack? |
| Delivery/ack/redelivery rate | RabbitMQ / metrics | Is the listener actually processing and settling messages? |
| Listener error count, retries, DLQ | Application + RabbitMQ | Which messages failed and were they quarantined? |
| Connection health / resource alarms | Broker + Actuator | Is the broker available or under resource alarms? |

**`isRunning=true` is not sufficient as a consumer readiness check.** A container might be stuck recovering connections, missing a queue, or failing authorization. Conversely, `isRunning=false` may be an intentional maintenance pause rather than an outage.

### Recording Control Events

When operating via a management service, log an appropriate audit record:

```text
timestamp=2026-11-26T02:30:00Z
instance=order-worker-2
listenerId=billingListener
action=STOP
reason=database-maintenance
requestedBy=ops-user
beforeRunning=true
afterRunning=false
```

This is an **example audit entry**, not proof that all in-flight deliveries have finished. Never log payloads, passwords, or personal data. To prove work has fully drained, track real activity, `Unacked` count, and business state.

With Spring Boot Actuator/Micrometer, you can expose custom metrics or health contributions for critical listeners. However, avoid marking the **entire application DOWN** solely because one listener was intentionally paused for maintenance without considering service readiness policy.

## 10. Common Mistakes and Resolutions

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `getListenerContainer("billingListener")` returns `null` | Wrong ID, listener bean not created, annotation processor disabled, disabled by profile/conditional | Check `@EnableRabbit`, `@RabbitListener(id=...)`, context, and actual ID |
| Called `start()`, yet no messages received | Queue empty, wrong routing key, broker connection error, wrong permissions/queue | Inspect Management UI, connections, consumer count, and exchanges/bindings |
| Called `stop()`, yet queue still drains | Another instance or another container reads the same queue | Check consumer tags, connections/instances, and each replica's registry |
| A few deliveries still finish after `stop()` | Deliveries arrived before stop; shutdown is draining | Watch `Unacked` and stop callback instead of assuming stop failed |
| Listener restarts automatically after app reboot | `autoStartup=true` or pause state existed only in RAM | Set `autoStartup=false` and apply coordination policy on boot |
| Two listeners share the same ID | Duplicate endpoint/registry key | Keep IDs unique within an `ApplicationContext` |
| Added custom factory, lost converter/retry | New factory did not inherit default settings as expected | Configure explicitly or use Boot's configurer |
| Listener fails and backlog grows endlessly | Infinite retry/requeue; downstream still down | Classify errors, add backoff, DLQ, and alerting |
| Pausing consumer made messages "disappear" | TTL, overflow limit, queue deleted, or another consumer still active | Check queue policies, DLX/DLQ, and active consumers |
| One pod stopped, other pods keep processing | Registry is JVM-scoped | Coordinate across all replicas for global pauses |
| `isRunning=true` but broker shows no consumer | Container recovering or hitting connection/queue errors | Inspect logs, consumer count, network/TLS, and RabbitMQ health |

## 11. Practice: Start/Stop by ID and Verifying Backlogs

### 11.1. Before Running

1. Prepare a test RabbitMQ broker, user, and `orders_local` vhost with proper permissions.
2. Create the topology, publisher, listeners, and manager classes from Sections 4–5.
3. Run Spring Boot with the `local` profile; keep `billingListener` at `autoStartup=false` while `notificationListener` starts normally.
4. Confirm the registry holds both IDs and billing reports `isRunning=false`.
5. Inspect `orders.lifecycle.exchange`, both queues, and their bindings in the Management UI.

### 11.2. Publishing While the Listener Is Stopped

Send:

```java
publisher.publishBilling("bill:ORD-1001");
publisher.publishBilling("bill:ORD-1002");
publisher.publishNotification("notify:ORD-1001");
```

With one instance and no other consumers on the billing queue, `orders.billing.jobs` will hold two waiting messages (assuming no TTL/overflow and successful routing). Meanwhile, notifications continue processing normally. Do not rely on exact `Ready=2` if multiple consumers or leftover test data exist on the broker.

### 11.3. Starting Billing and Observing

From a test harness or authorized internal control path:

```java
manager.start("billingListener");
boolean running = manager.isRunning("billingListener");
```

Verify a billing consumer appears in Management UI, `onBilling` logs received messages, `Ready` drops, and `Unacked` clears as processing completes. If `isRunning=true` yet the broker shows no consumer, inspect recovery logs, `NOT_FOUND` errors, permissions, and connection status.

### 11.4. Stopping Billing and Publishing Again

```java
manager.stop("billingListener");
publisher.publishBilling("bill:ORD-1003");
```

Observe that once stop completes, this instance's billing consumer stops receiving new messages while the producer continues sending. With a single consumer, new messages accumulate in the queue. Next, call `manager.start("billingListener")` and watch the backlog drain.

### 11.5. Testing Failures and Retries

Make `onBilling` throw an exception upon receiving a test message. Observe how the listener container handles the exception per its ack mode and error handler:

- If requeued, the message is redelivered; cap retries and add backoff.
- If rejected without requeue and the queue has a valid DLX/binding, it enters the DLQ.
- If stopped mid-processing, ack/redelivery depends on timing, shutdown timeout, and connection state.

**Never use stop/start as a retry counter.** Stop manages consumer availability, whereas retry/dead-lettering are message error-handling policies. Test error scenarios on isolated queues with loop safeguards so production is unaffected.

## 12. Checklist and Self-Check Questions

After this lesson, verify you can:

- [ ] Declare explicit `@RabbitListener(id="...")` values with no duplicates inside one `ApplicationContext`.
- [ ] Explain how `autoStartup="false"` differs from calling `stop()` after a listener has started.
- [ ] Inject `RabbitListenerEndpointRegistry` and call `getListenerContainer(id)` properly.
- [ ] Handle missing IDs (`null`) and reject unauthorized IDs.
- [ ] Treat `isRunning()` as lifecycle state, not consumer health or message settlement.
- [ ] Call `start()`, `stop()`, and consider stop-completion callbacks.
- [ ] Distinguish a single JVM's registry from coordinating across all replicas/pods.
- [ ] Verify exchange, queue, binding, and consumer count on the broker after each action.
- [ ] Plan for backlogs, prefetch, unacked deliveries, and idempotency around stop/restart.
- [ ] Monitor retries, DLQs, and producer confirms independently of lifecycle actions.
- [ ] Never expose public start/stop APIs or log secrets/sensitive payloads in audits.

Self-check:

1. Why doesn't `@RabbitListener(id="billingListener")` necessarily match the queue name `orders.billing.jobs`?
2. When `autoStartup=false`, why can the registry still find the container right after startup?
3. If `stop()` is called on one replica yet RabbitMQ still shows a billing consumer, what should you check?
4. When a listener is stopped, can producers still publish to the queue? What policies might prevent the backlog from being retained?
5. Why is `isRunning()` insufficient proof that a listener has finished processing all messages?
6. If a DB commit succeeds and the consumer dies before acking, what side effect can `start()` trigger? What mechanism prevents it?
7. How do APIs and responsibilities differ between tuning prefetch/concurrency and pausing a listener?

## 13. References

- [Spring AMQP – Annotated Listener Endpoint](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven.html): `@RabbitListener`, IDs, lifecycle, and managed containers.
- [Spring AMQP – Listener Container](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/containerAttributes.html): `autoStartup`, acknowledgements, concurrency, prefetch, and shutdown.
- [Spring AMQP API – RabbitListenerEndpointRegistry](https://docs.spring.io/spring-amqp/docs/current/api/org/springframework/amqp/rabbit/listener/RabbitListenerEndpointRegistry.html): methods to look up and control containers.
- [Spring AMQP API – RabbitListener](https://docs.spring.io/spring-amqp/docs/current/api/org/springframework/amqp/rabbit/annotation/RabbitListener.html): `id`, `queues`, `autoStartup`, `containerFactory`.
- [RabbitMQ – Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): consumer acks and how they differ from publisher confirms.

**Key takeaway:** `RabbitListenerEndpointRegistry` lets you **retrieve listener containers by `@RabbitListener(id=...)`** to explicitly `start()` and `stop()` individual consumers within **one Spring `ApplicationContext`**. `autoStartup=false` helps control when consumption begins. Still, stopping a listener **does not delete the queue, stop producers, or mean messages were acked**. Coordinate across replicas, watch `Ready`/`Unacked`, and combine retries/DLQs, publisher confirms, and idempotency to operate Spring AMQP flows safely.

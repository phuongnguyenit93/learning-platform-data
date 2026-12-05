# autoStartup, SmartLifecycle, and Startup Ordering

## 1. Why Does Listener Startup Timing Matter?

In a **Spring AMQP** application integrated with RabbitMQ, `RabbitTemplate` publishes messages through exchanges, queues, and bindings; `@RabbitListener` and listener containers receive, convert, process, and ACK/NACK deliveries. A common real-world scenario is when the application context starts up, yet the service is **not yet ready** to process messages:

- Billing Service connected to RabbitMQ, but the database is not ready yet.
- Reference data or caches have not finished loading.
- The system just deployed a new release and must verify schema migrations before consuming.
- The application needs to **pause receiving new messages** for maintenance or graceful shutdown.
- Multiple components depend on one another and must start and stop in a sensible order.

If a listener starts too early, it can pull a flood of messages and fail because dependencies are unready. If it stops too late, it can accept more messages after underlying resources have closed. These faults directly impact retries, requeues, dead-lettering, queue latency, transactions, and system observability.

Three concepts to master are:

1. **`autoStartup`**: whether a listener container automatically starts during Spring's lifecycle startup phase.
2. **`SmartLifecycle`**: Spring's interface for controlling `start()`, `stop()`, running state, and **phase**.
3. **Startup/shutdown ordering**: lower-phase components typically start first, while higher-phase components typically stop first; exact behavior also depends on how they are registered and managed.

This article belongs to the **Listener container** chapter of the **SPRING_AMQP** module, connecting directly to `RabbitTemplate`, `@RabbitListener`, exchanges/queues/bindings, publisher confirms, ACK/NACK, retries, DLX, and reliable asynchronous operations.

After this lesson, you will be able to:

- Distinguish the lifecycles of **Spring beans**, **listener containers**, **consumers**, **channels**, **connections**, and **queues**.
- Configure `autoStartup` in Spring Boot, container factories, and individual `@RabbitListener`s.
- Understand `SmartLifecycle.getPhase()`, start/stop rules, and the limitations of phases.
- Look up, start, and stop listeners via `RabbitListenerEndpointRegistry`.
- Choose how to delay consumption until dependencies are genuinely ready.
- Design graceful shutdown to minimize unintended requeues and duplicate side effects.
- Monitor startup errors, recovery, missing queues, unacked processing, and multi-instance rollout scenarios.

## 2. Distinguishing Different Lifecycles

A RabbitMQ application does not have a single "start" switch. Multiple layers run concurrently.

| Component | Who owns its lifecycle? | Does stopping a listener stop that component? |
| --- | --- | --- |
| Spring `ApplicationContext` | Spring Framework | No; a container can stop while the context keeps running |
| `RabbitTemplate` | Application bean / connection factory | No; publishers can still send messages |
| `RabbitListenerEndpointRegistry` | Spring AMQP | Manages containers registered via `@RabbitListener` |
| Listener container | Spring AMQP / `SmartLifecycle` | Yes, when `stop()` is called on that container |
| RabbitMQ consumer | Broker/client, created by container | Can be cancelled/closed along the container's lifecycle |
| AMQP connection/channel | Connection factory, container, and client | Depends on the owner; not all app connections necessarily close |
| Exchange, queue, and binding | RabbitMQ broker resources | **Not** deleted merely because a listener stops |
| Messages waiting in a queue | RabbitMQ | Persist according to durability, TTL, queue limits, and broker policy |

```mermaid
flowchart LR
    P["Order Service<br/>RabbitTemplate"] --> EX["orders.events<br/>exchange"]
    EX -->|"orders.created"| Q["billing.orders<br/>queue"]
    Q -->|"consume while container running"| L["Billing @RabbitListener<br/>container"]
    CTRL["RabbitListenerEndpointRegistry"] -->|"start()/stop()"| L
    SPR["Spring ApplicationContext<br/>SmartLifecycle"] --> CTRL
    Q -.->|"When listener stops:<br/>messages can still enter queue"| P
```

The diagram emphasizes that **pausing a consumer does not pause producers or the broker**. When a listener stops receiving messages while the exchange still routes them, `messages_ready` backlog can grow. If the queue has TTL or max-length limits, messages may expire, dead-letter, or be dropped while consumers are paused.

### 2.1. Questions to Answer Before Adjusting Startup

- Is the goal to **stop receiving messages** or **stop publishing messages**?
- Pausing on a single **pod/instance** or across the entire consumer group?
- What is the longest wait before backlog breaches SLA?
- Must in-flight messages finish before stopping?
- When the container restarts and receives redeliveries, is the business handler idempotent?
- Does the queue have appropriate TTL, max-length, DLX, and monitoring policies?

Do not use `autoStartup=false` as a blanket fix for every dependency error. It is a lifecycle coordination tool; underlying faults must still be detected, reported, and resolved.

## 3. Spring's SmartLifecycle: Fundamental Rules

`SmartLifecycle` lives in `org.springframework.context` and extends Spring's lifecycle mechanism. Key concepts:

- `start()`: instructs the component to transition to the active state.
- `stop()`: requests stopping.
- `stop(Runnable callback)`: supports asynchronous shutdown and notifies the lifecycle processor once truly finished.
- `isRunning()`: active status reported by the component.
- `isAutoStartup()`: whether Spring auto-starts the component when the context starts.
- `getPhase()`: phase value used to order start/stop inside the lifecycle processor.

Under Spring's standard phase mechanism:

1. **Startup:** lower phases start earlier; higher phases start later.
2. **Shutdown:** higher phases stop earlier; lower phases stop later.
3. Components with `depends-on` dependencies can also constrain lifecycle order: a dependent component starts after its dependency and stops before it.
4. **Phase is not a readiness verification mechanism.** If `start()` spawns an asynchronous warm-up task and returns immediately, higher phases may start before warm-up completes.

```mermaid
flowchart TD
    subgraph START["Startup: ascending phase"]
      A["Phase -1000<br/>prepare caches / dependencies"] --> B["Phase 0<br/>business components"]
      B --> C["High phase<br/>listener containers"]
    end
    subgraph STOP["Shutdown: descending phase"]
      D["High phase<br/>listeners stop receiving"] --> E["Phase 0<br/>business components"]
      E --> F["Phase -1000<br/>auxiliary resources"]
    end
```

The values in the diagram illustrate **relative order**, not mandatory defaults of Spring AMQP. Many listener containers use a default phase near the end of startup, though exact numbers and how the registry coordinates containers should be checked in your Spring AMQP version.

### 3.1. Phase Differs from Bean Creation Order

Do not conflate:

- **Bean creation / dependency injection:** Spring instantiates and wires beans, resolving constructor dependencies.
- **Lifecycle start:** Spring invokes `start()` on eligible `SmartLifecycle` beans ordered by phase/dependencies.
- **RabbitMQ consumer registration:** the container registers consumers with the broker and begins receiving deliveries.
- **Business readiness:** databases, partner APIs, caches, schemas, or deployment state are ready to process safely.

An injected bean does not guarantee external systems are ready. `@DependsOn("cacheBean")` declares bean dependency order, yet does not automatically wait for an external API to become healthy. Likewise, `phase` does not replace an explicit readiness check.

### 3.2. What If You Do Not Override Phase?

`SmartLifecycle` implementations inherit a default phase from Spring Framework. Spring AMQP listener containers and the registry may supply their own phases; moreover, the registry manages multiple endpoints created from annotations. Therefore:

- Do not write logic depending on a **hardcoded default phase number** without verifying your version.
- Do not assume two `@RabbitListener`s with different phases will start endpoint-by-endpoint in a custom order when **both are orchestrated by the registry**.
- When a hard rule like "only consume after migrations finish" is required, use a readiness gate + explicit `start()`; phase only orders lifecycle-aware components appropriately.

## 4. What Does autoStartup Mean?

A listener container normally starts automatically with the Spring application when configured to do so. Setting `autoStartup=false` prevents the container from **starting automatically during normal lifecycle startup**; it can still be started manually later.

| Configuration / state | Behavior |
| --- | --- |
| `autoStartup=true` and normal context startup | Container is allowed to auto-start per lifecycle |
| `autoStartup=false` | Container is registered, yet **does not consume** on normal startup |
| `autoStartup=false`, then `container.start()` called | Container can start consumers despite the false auto-start flag |
| Running container, then `container.stop()` called | Container requests stopping consumers; does not delete queue/binding |
| Context closes | Spring orchestrates stop/shutdown of lifecycle components |
| Broker disconnects while listener is running | Container/connection factory applies configured recovery; not the same as intentionally setting `autoStartup=false` |

**`autoStartup` is not a broker shutdown command.** Other consumers, other instances, and publishers keep working. If a queue has no consumers, valid messages keep entering the queue and wait per broker policy.

### 4.1. Configuration Scopes Can Differ

There are multiple configuration layers:

1. **Spring Boot listener defaults** via `spring.rabbitmq.listener.simple.*` or `spring.rabbitmq.listener.direct.*`.
2. **Application-declared listener container factory**, e.g., `SimpleRabbitListenerContainerFactory#setAutoStartup(false)`.
3. **Specific endpoint** via `@RabbitListener(autoStartup = "...")`.
4. **Runtime control** via container/registry `start()/stop()` APIs.

An explicit setting on the annotation can override the auto-start setting provided by the container factory for that endpoint. To avoid surprises, adopt one clear convention: **shared defaults in factory/Boot, deliberate exceptions per endpoint**.

## 5. Setting autoStartup in Spring Boot

### 5.1. Disabling Auto-Start for Simple Listeners

When using `SimpleRabbitListenerContainerFactory` or Boot auto-configured simple listeners:

```yaml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    username: ${RABBITMQ_USERNAME:guest}
    password: ${RABBITMQ_PASSWORD:guest}
    virtual-host: ${RABBITMQ_VHOST:/}
    listener:
      type: simple
      simple:
        auto-startup: false
        acknowledge-mode: auto
        prefetch: 20
        concurrency: 2
```

`spring.rabbitmq.listener.simple.auto-startup: false` configures **matching simple listener factories/containers**—it is not a broker-wide flag and does not force every manually constructed factory in the app to inherit it. Verify whether manually defined factory beans invoke Boot's configurer.

If the application uses Boot-managed **`DirectMessageListenerContainer`**, the corresponding settings live under `spring.rabbitmq.listener.direct.*`; for example:

```yaml
spring:
  rabbitmq:
    listener:
      type: direct
      direct:
        auto-startup: false
```

This is an **alternative** to simple listeners—do not enable both blocks expecting both to control one container. Check your Spring Boot release to verify compatible property and factory names.

### 5.2. Disabling Only One Listener via Annotation

```java
package example.messaging;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class BillingListener {

    @RabbitListener(
            id = "billing-orders-listener",
            queues = "billing.orders",
            autoStartup = "false")
    public void onMessage(String orderId) {
        System.out.println("Billing order: " + orderId);
    }
}
```

This is useful when other listeners should auto-start while Billing must wait for migrations or a dedicated dependency.

**Real execution condition:** the queue `billing.orders` must exist in the right vhost; `@RabbitListener(queues = "billing.orders")` alone does not guarantee exchanges, queues, and bindings are declared.

### 5.3. Driving autoStartup from External Configuration

```yaml
app:
  messaging:
    billing:
      endpoint-id: billing-orders-listener
      queue: billing.orders
      auto-startup: false
```

```java
@RabbitListener(
        id = "${app.messaging.billing.endpoint-id}",
        queues = "${app.messaging.billing.queue}",
        autoStartup = "${app.messaging.billing.auto-startup:false}")
public void onMessage(String orderId) {
    // Business handler.
}
```

`${...}` is a Spring property placeholder resolved when configuring the endpoint. It is **not** re-evaluated per delivery. Editing `application.yml` while the app runs does not automatically stop running containers; runtime changes require container management APIs or a deliberate restart/refresh.

**Operational note:** defaulting to `false` safely avoids consuming when configuration is missing, yet can leave a service running with zero active consumers. Monitor registry/container running state, consumer counts, and backlog rather than just Spring Boot liveness.

## 6. Custom Configuration via Listener Container Factory

In a Spring Boot project, you can configure a dedicated factory for the Billing group. For instance, retain Boot's shared defaults while customizing auto-start on the factory:

```java
package example.messaging;

import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.boot.autoconfigure.amqp.SimpleRabbitListenerContainerFactoryConfigurer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class BillingListenerFactoryConfig {

    @Bean("billingListenerContainerFactory")
    SimpleRabbitListenerContainerFactory billingListenerContainerFactory(
            SimpleRabbitListenerContainerFactoryConfigurer configurer,
            ConnectionFactory connectionFactory) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();

        // Apply supported Spring Boot defaults.
        configurer.configure(factory, connectionFactory);

        // Override auto-start specifically for endpoints using this factory.
        factory.setAutoStartup(false);
        factory.setPrefetchCount(20);
        return factory;
    }
}
```

Listener attached to the factory:

```java
@RabbitListener(
        id = "billing-orders-listener",
        queues = "billing.orders",
        containerFactory = "billingListenerContainerFactory")
public void onMessage(String orderId) {
    // Only consumes after the container is manually started.
}
```

Key points:

- `containerFactory` is the Spring factory bean name, **not** an already-running listener container.
- `factory.setAutoStartup(false)` applies to containers created by this factory unless overridden by an endpoint.
- If an app defines multiple factories, `spring.rabbitmq.listener.simple.auto-startup` does not explain every active factory; inspect registration code.
- Do not copy another listener with the same `id` into the app while running the annotation example from section 5: **every endpoint ID must be unique within the same registry**.

### 6.1. Comparing Simple and Direct Containers

| Aspect | SimpleMessageListenerContainer | DirectMessageListenerContainer |
| --- | --- | --- |
| Typical factory | `SimpleRabbitListenerContainerFactory` | `DirectRabbitListenerContainerFactory` |
| Consumer organization | Dedicated threads/task executor and consumer scheduling | Consumers tied more directly to RabbitMQ client callback dispatch |
| Concurrency tuning | `concurrentConsumers`, `maxConcurrentConsumers`, or equivalent settings | `consumersPerQueue` and equivalent settings |
| autoStartup / lifecycle | Yes | Yes |
| Works with `@RabbitListener` | Yes | Yes |
| Changing startup phase | Via container lifecycle or factory-supported configuration | Via container lifecycle or factory-supported configuration |

Do not benchmark by taking Simple's `concurrency` and assuming it means the same thing on Direct. Both container types support `@RabbitListener`, yet have different consumer management, scaling, and recovery strategies. Decide from workload and operational requirements, not just the type name.

## 7. RabbitListenerEndpointRegistry: Starting/Stopping the Right Endpoint

With `@RabbitListener`, Spring AMQP registers endpoints into `RabbitListenerEndpointRegistry`. The registry allows looking up containers by **endpoint ID** while participating in Spring's lifecycle mechanism.

### 7.1. A Service Controlling the Billing Listener

```java
package example.messaging;

import org.springframework.amqp.rabbit.listener.RabbitListenerEndpointRegistry;
import org.springframework.amqp.rabbit.listener.MessageListenerContainer;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;

@Service
public class BillingListenerControl {

    private final RabbitListenerEndpointRegistry registry;
    private final String listenerId;

    public BillingListenerControl(
            RabbitListenerEndpointRegistry registry,
            @Value("${app.messaging.billing.endpoint-id:billing-orders-listener}")
                    String listenerId) {
        this.registry = registry;
        this.listenerId = listenerId;
    }

    private MessageListenerContainer target() {
        MessageListenerContainer container =
                registry.getListenerContainer(listenerId);
        if (container == null) {
            throw new IllegalStateException(
                    "Listener endpoint not registered: " + listenerId);
        }
        return container;
    }

    public boolean isRunning() {
        return target().isRunning();
    }

    public void start() {
        target().start();
    }

    public void stop() {
        target().stop();
    }
}
```

For this service to work, `@RabbitListener.id` must resolve to the exact `listenerId`. If IDs differ, `getListenerContainer(...)` returns `null`; the queue existing on the broker does not prove the endpoint was registered.

**`start/stop` affects only the container inside the current process.** Across three Billing Service replicas, calling `stop()` on pod A does not stop the other two pods. Inspect real consumer counts on the broker when performing service-wide maintenance.

### 7.2. Do Not Use stop/start as a Per-Message Retry Mechanism

If a handler hits a data error, stopping and restarting the container does not fix the schema, make messages safer, or grant extra retries. Retry and error handling must be configured independently:

- Transient errors: retry with backoff and an explicit budget.
- Permanent data errors: reject/quarantine or dead-letter.
- Business effects committed before ACK was lost: idempotency to avoid duplicate execution.
- Broker/connection loss: listener container recovery mechanisms and monitoring real status.

Stopping a consumer repeatedly increases redeliveries and backlog. It is a **listener-level** operational control, not a message-level error handler.

## 8. Orchestrating Startup After the Application Is Ready

### 8.1. Using ApplicationReadyEvent and an Explicit Readiness Gate

Suppose you want Billing to consume only after Spring Boot finishes initialization and a business dependency check passes. A clear pattern is:

1. Set `autoStartup=false` on the Billing endpoint.
2. Register `@EventListener(ApplicationReadyEvent.class)` to run activation logic.
3. Verify dependencies according to application rules.
4. If ready, invoke `registry.getListenerContainer(id).start()`.

Example:

```java
package example.messaging;

import org.springframework.amqp.rabbit.listener.RabbitListenerEndpointRegistry;
import org.springframework.amqp.rabbit.listener.MessageListenerContainer;
import org.springframework.boot.context.event.ApplicationReadyEvent;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
public class BillingStartupGate {

    private final RabbitListenerEndpointRegistry registry;
    private final BillingDependencyHealth dependencyHealth;

    public BillingStartupGate(
            RabbitListenerEndpointRegistry registry,
            BillingDependencyHealth dependencyHealth) {
        this.registry = registry;
        this.dependencyHealth = dependencyHealth;
    }

    @EventListener(ApplicationReadyEvent.class)
    public void startWhenReady() {
        if (!dependencyHealth.canProcessOrders()) {
            // Alert and keep the listener stopped.
            // Add separate retry/readiness checks if dependencies recover later.
            return;
        }

        MessageListenerContainer container =
                registry.getListenerContainer("billing-orders-listener");

        if (container == null) {
            throw new IllegalStateException(
                    "Missing billing listener endpoint");
        }

        container.start();
    }

    public interface BillingDependencyHealth {
        boolean canProcessOrders();
    }
}
```

`BillingDependencyHealth` here is a **contract requiring a real bean implementation**: for example, checking database migration version, a readiness flag in the DB, or loaded caches. Never treat an `isRunning()` call or startup log line as a dependency check.

**`ApplicationReadyEvent` does not guarantee all external systems are healthy.** It is simply a Spring Boot lifecycle milestone. That is why the example uses `dependencyHealth.canProcessOrders()`.

If dependencies are unready and the listener stays stopped, you need an **active monitoring and retry mechanism**, a readiness endpoint, or operational tooling to start it once conditions pass. Never simply return and leave the container stopped indefinitely.

### 8.2. Do Not Rely Solely on @DependsOn to Wait for DB or External Services

Example:

```java
@DependsOn("databaseClient")
@Component
class BillingResources {
    // Bean is created after databaseClient,
    // yet the actual database may still be unavailable.
}
```

`@DependsOn` only manages bean relationships and dependent lifecycle order; it does not verify that the database is accepting queries or migrations finished. If consumers require business readiness, verify those conditions before starting listeners.

### 8.3. Avoid Startup Deadlocks

An anti-pattern:

- `BillingStartupGate` waits for a message from a queue to finish warm-up.
- That queue's listener has `autoStartup=false` and only starts after warm-up.
- Neither component can make progress.

Never make readiness checks depend on a delivery from the very listener being gated. Separate a bootstrap channel or adjust readiness rules so no logical deadlock forms.

## 9. SmartLifecycle Phase: Ordering Components Within the Context

### 9.1. Example Data-Preparation Component with a Low Phase

Here is an example of a **custom `SmartLifecycle`**, independent of listeners:

```java
package example.messaging;

import org.springframework.context.SmartLifecycle;
import org.springframework.stereotype.Component;

@Component
public class WarmupCoordinator implements SmartLifecycle {

    private volatile boolean running;

    @Override
    public void start() {
        // Perform critical synchronous warm-up here.
        // Replace with real application validation/loading logic.
        loadRequiredReferenceData();
        running = true;
    }

    private void loadRequiredReferenceData() {
        // If data preparation fails, fail loudly and do not
        // set running=true.
    }

    @Override
    public void stop() {
        running = false;
    }

    @Override
    public void stop(Runnable callback) {
        try {
            stop();
        } finally {
            callback.run();
        }
    }

    @Override
    public boolean isRunning() {
        return running;
    }

    @Override
    public boolean isAutoStartup() {
        return true;
    }

    @Override
    public int getPhase() {
        return -1_000; // Runs earlier than higher-phase components.
    }
}
```

If warm-up takes time, `start()` must actually wait for **that component's readiness** or expose another readiness signal. Launching `CompletableFuture.runAsync(...)` and returning does not make the lifecycle processor wait. If warm-up fails, surface logs, exceptions, and explicit operational handling.

### 9.2. Example Adjusting Phase on a Directly Declared Container

`SimpleMessageListenerContainer` implements `SmartLifecycle`. For containers declared directly as beans, the application can set a phase:

```java
package example.messaging;

import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageListener;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.listener.SimpleMessageListenerContainer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class StandaloneAuditContainerConfig {

    @Bean
    SimpleMessageListenerContainer auditContainer(
            ConnectionFactory connectionFactory) {

        SimpleMessageListenerContainer container =
                new SimpleMessageListenerContainer(connectionFactory);

        container.setQueueNames("audit.orders");
        container.setMessageListener((MessageListener) (Message message) -> {
            // Illustrative raw MessageListener only.
            System.out.println(message.getBody().length);
        });

        container.setAutoStartup(true);
        container.setPhase(2_000);
        return container;
    }
}
```

Because this container is a Spring-managed lifecycle bean, its phase participates in startup/shutdown ordering. **This example is an alternative to `@RabbitListener`**: do not simultaneously declare both a `@RabbitListener` and another container reading the same queue unless you intentionally want competing consumers.

### 9.3. Limitations of Phase for Registry-Managed Endpoints

`@RabbitListener`s are registered in `RabbitListenerEndpointRegistry`, which has its own lifecycle and coordinates the containers it manages. Therefore, **do not assume setting phases on containers via multiple factories automatically yields deterministic startup order across all annotation endpoints**. How the registry and containers coordinate phases can vary by Spring AMQP version and configuration.

When the true requirement is **A becomes ready before B consumes**:

- Check condition A via readiness probes / business contracts.
- Configure endpoint B with `autoStartup=false`.
- Start B only once A satisfies the condition.
- Test across restarts, parallel rollouts, and broker reconnects.
- Use phase to keep lifecycle ordering sensible, **never as a substitute for readiness**.

## 10. Intentional Startup and Shutdown Across Multiple Dependencies

### 10.1. Start: Prepare First, Consume After

A controlled startup sequence:

```mermaid
flowchart TD
    A["Spring context initializes"] --> B["Create ConnectionFactory, RabbitTemplate,<br/>listener registry"]
    B --> C["Verify config/vhost,<br/>DB migrations, and caches"]
    C --> D{"Business readiness met?"}
    D -->|No| HOLD["Keep listener stopped<br/>log/alert, retry probe"]
    D -->|Yes| E["Start listener container"]
    E --> F["Consumer registers with RabbitMQ"]
    F --> G["Begin receiving and processing deliveries"]
    HOLD --> C
```

You do not necessarily wait for all **publishers** to stop or queues to empty; the goal is ensuring consumers can process safely when deliveries arrive. Some apps take an alternative route: auto-start listeners and handle transient failures with bounded retries. Both strategies carry trade-offs; choose based on backlog impact, recovery time, and idempotency.

### 10.2. Stop: Stop Accepting New Work, Finish In-Flight, Close Dependencies Last

A desirable shutdown sequence:

```mermaid
flowchart TD
    STOP["Shutdown request / rollout"] --> R["Mark instance unavailable for new work<br/>per orchestration"]
    R --> L["Stop listener container"]
    L --> WAIT["Give in-flight handlers time to finish/ACK<br/>within timeout"]
    WAIT --> DB["Stop downstream services / DB pools"]
    DB --> CLOSE["Close Spring ApplicationContext"]
```

In practice, ACK timing, consumer cancellation, executor shutdown, and recovery depend on container type, configuration, and Spring version. **Stopping does not mean "every recently received delivery succeeded."** If shutdown times out and connections/channels close, unacknowledged deliveries will be redelivered by the broker.

Parameters to review:

- Maximum handler execution duration and DB/API timeouts.
- `prefetch` and active consumer counts, which determine max in-flight deliveries.
- Application/orchestrator graceful shutdown timeout.
- Listener container shutdown timeout for your Spring version.
- ACK mode, requeue, and dead-letter policies.
- Idempotency when handlers commit business effects yet ACKs fail to reach the broker.

### 10.3. SmartLifecycle.stop(Runnable) and Asynchronous Shutdown

`stop(Runnable callback)` lets a component signal to Spring's lifecycle processor that stopping has finished. When writing a custom `SmartLifecycle` with async shutdown, always invoke the callback once stop work truly finishes; forgetting the callback stalls shutdown until timeout.

Still, **the callback firing** does not mean every business transaction across the cluster succeeded. Verify handler state, DB commits, ACK/redelivery, and broker metrics. Clean listener shutdown is one layer of graceful shutdown.

## 11. Relationship Between autoStartup and Recovery on Broker Failures

Never confuse **not auto-starting** with **started but lost broker connectivity**.

| State | Container / consumer | How to evaluate |
| --- | --- | --- |
| `autoStartup=false` and start not called | Container has not created consumers | Intentionally stopped state |
| `autoStartup=true` and broker healthy | Container creates consumers | Check `isRunning()` + consumer count |
| Container running while broker briefly lost | Consumers/channels may be recovering | Inspect connection errors, recovery logs, consumer count; `isRunning()` alone is not enough |
| `container.stop()` called | Stopped per lifecycle for that instance | Do not expect the framework to auto-restart when the broker recovers while the container stays stopped |
| Broker recovers after disconnect | Running container recreates consumers | Depends on recovery strategy/config; verify with integration tests |

### 11.1. Do Not Look Only at isRunning()

`isRunning()` reports container lifecycle state; **it does not prove** active consumers exist on the broker. For example, the connection may be down or the queue missing.

To verify an instance **can actually consume**, combine:

- Registry: does `getListenerContainer(id)` exist?
- Container: is `isRunning()` true?
- Broker: are queue `consumers` count and connections/channels active?
- Consumer logs: startup, cancellations, missing queues, recovery, and errors.
- End-to-end: does a test event enter the queue and get processed/ACKed (only in appropriate environments)?

### 11.2. Missing Queue When Listener Starts

`@RabbitListener(queues = "billing.orders")` only names the queue to consume from. If the queue is missing, the application may log declaration/consume failures or run container retry/redeclaration mechanisms depending on config and version.

Design options:

1. **Declare topology** via `Queue`, `Exchange`, `Binding`, and `RabbitAdmin` when permitted.
2. Let IaC/operators provision topology before consumers start.
3. Choose a **missing queues fatal** policy suited to your environment and recovery model.
4. Never retry infinitely on permission failures or wrong vhost without alerting.

Never let a listener create a differently named queue and assume producers routed there. Queue names, exchanges, bindings, and vhosts must match the publish contract.

## 12. End-to-End Example with RabbitTemplate and Controlled Listener Startup

### 12.1. Core Topology

```java
package example.messaging;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrdersTopology {
    public static final String EXCHANGE = "orders.events";
    public static final String ROUTING_KEY = "orders.created";
    public static final String QUEUE = "billing.orders";

    @Bean
    Declarables orderResources() {
        DirectExchange exchange =
                new DirectExchange(EXCHANGE, true, false);
        Queue queue = QueueBuilder.durable(QUEUE).build();
        Binding binding = BindingBuilder.bind(queue)
                .to(exchange)
                .with(ROUTING_KEY);
        return new Declarables(exchange, queue, binding);
    }
}
```

When Spring AMQP's `RabbitAdmin` is configured and the broker permits declarations, these resources are created when connections are established. Still, do not assume having a `Declarables` bean proves the broker created the queue; verify vhost and permissions, and avoid conflicts with pre-existing resources.

### 12.2. Publisher Continues Sending While Listener Has Not Started

```java
package example.messaging;

import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderPublisher {
    private final RabbitTemplate template;

    public OrderPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public void publishCreated(String orderId) {
        template.convertAndSend(
                OrdersTopology.EXCHANGE,
                OrdersTopology.ROUTING_KEY,
                orderId);
    }
}
```

When listener auto-start is off, producers still publish to the exchange and the broker routes to the queue if topology is valid. Messages remain `ready` until the listener starts. For the app to know whether the broker received/routed publishes, configure publisher confirms/returns; **`convertAndSend()` returning normally does not prove a listener processed the message**.

### 12.3. Listener Initially Paused

```java
package example.messaging;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class BillingOrdersConsumer {
    @RabbitListener(
            id = "billing-orders-listener",
            queues = OrdersTopology.QUEUE,
            autoStartup = "false")
    public void consume(String orderId) {
        // Real handlers should use transactions and idempotency by event ID.
        System.out.println("Billing consumes " + orderId);
    }
}
```

Lab steps: publish `order-001`, `order-002` before starting the container. RabbitMQ queue `billing.orders` holds two `ready` messages (assuming no other consumers). Then call `BillingListenerControl.start()` from section 7 so the container starts receiving messages.

**Observation:** if the queue has TTL, expiration, or capacity limits, messages may expire or drop while the listener stays stopped; do not assume backlogs stay untouched forever. If another instance consumes the same queue, queue depth drops even while the test instance remains stopped.

## 13. Common Startup and Lifecycle Issues

| Symptom | Possible cause | How to check / resolve |
| --- | --- | --- |
| App reports ready yet zero consumers | `autoStartup=false` on annotation/factory/Boot; never started manually | Inspect effective config, registry ID, broker consumer count |
| Registry lookup returns `null` | Wrong endpoint ID, annotation not scanned, or separate context | Cross-check `@RabbitListener.id` and registry |
| `start()` called yet consumers stay 0 | Broker disconnected, missing queue, read permission denied, container recovering | Check RabbitMQ Management, logs, vhost/credentials, startup errors |
| Consumer starts receiving before DB is ready | Relied solely on startup order while dependency wasn't healthy | Use readiness gate, `autoStartup=false`, start after checks pass |
| Listener stays stopped after dependency recovers | Gate checked only once and returned | Add bounded retry/probes, alerts, or controlled start action |
| Stopped listener yet queue messages keep draining | Another instance consumes the same queue | Check consumers by connection/pod; coordinate cluster-wide |
| Queue backlog climbs while listener is stopped | Producers still publish, queue still bound | Monitor publish rate, TTL, max-length, and storage |
| Prolonged shutdown | Handler still running, waiting on API/DB, excessive timeout, or stuck callbacks | Tune handler timeouts, graceful timeouts, and dependencies |
| Messages reprocessed after restart | DB commit succeeded before consumer ACK reached broker | Idempotency, unique event IDs, deduplication in same DB transaction |
| Failing messages requeue endlessly | Unbounded retry/requeue, misconfigured dead-lettering | Set retry budgets, error handlers, DLX/DLQ, and metrics |
| `PRECONDITION_FAILED` when admin declares queue | Existing queue has different durability/arguments | Align topology and migration plans |
| Phase specified yet startup order surprises | Registry and containers have separate lifecycles; async warm-up | Check lifecycle version, dependencies, and true readiness gates |
| Listener stops consuming after reconnect | Container intentionally stopped or recovery failed | Distinguish `isRunning`, connection state, consumer count, and logs |

### 13.1. Do Not Treat Listener ID as a Default Consumer Tag

`@RabbitListener(id = "billing-orders-listener")` names the endpoint for registry management. It is **not automatically** the RabbitMQ consumer tag or message ID. When correlating logs/metrics with broker connections/consumers, configure version-appropriate observability or consumer tag strategies instead of assuming endpoint ID equals consumer tag.

### 13.2. Do Not Use SmartLifecycle to "Guarantee Exactly Once"

Start/stop ordering helps **reduce** deliveries arriving while dependencies are unready, yet cannot eliminate these gaps:

- Broker delivered a message, then the connection dropped mid-processing.
- Consumer committed DB, then the ACK was lost.
- Publisher retried after timeout and resent the same event.
- Multiple replicas consume the same queue concurrently.

Therefore, consumers still need **idempotency** and producers need **publisher confirms/outbox/retries** when required. Graceful shutdown is one layer of protection, not a substitute for delivery guarantees.

## 14. Observing Startup, Shutdown, and Backlog

### 14.1. Minimum Signals

| Signal | Meaning | Common alerts |
| --- | --- | --- |
| Endpoint registered | Registry holds container for ID | Misconfiguration/scan issue or duplicate IDs |
| Container running | `isRunning()` lifecycle state | Listener unexpectedly still stopped |
| RabbitMQ consumer count | Broker-side consumers | Zero when work is expected; drops during rollout |
| `messages_ready` | Backlog awaiting delivery | Climbs when listeners stopped or slow |
| `messages_unacknowledged` | Delivered, awaiting ACK | Spikes abnormally when handlers stall |
| Publish/ack rates | Balance between producers and consumers | Producers outpace consumers or consumers dropped |
| Connection recovery events | Broker/network disruptions | Repeated reconnect loops, instability |
| Listener exceptions/retries/DLQ | Processing failures | Poison messages or dependency outages |
| Time-to-ready | Time from context start to business-ready | Gate failing or waiting too long |
| Shutdown duration | Time to stop consumers and drain in-flight work | Exceeding termination grace period |

Every dashboard should distinguish **per-pod/application instance** from **broker-wide queue** metrics. The registry on pod A only knows containers in context A; broker queue depth and consumer counts aggregate all connections.

### 14.2. Reading Operational Situations

**Container stopped, queue ready rising:** RabbitMQ is not necessarily broken. Publishers may be healthy; check whether the stop was intentional or a failure, and watch TTL/queue limits.

**Container running, consumer count equals 0:** the broker may be unreachable, the queue missing, or consumer registration failing. Inspect connection/recovery logs rather than blindly calling `start()` repeatedly.

**Shutdown hits timeout, messages reappear:** unacked deliveries remained when connections closed. Check business commits and idempotency safeguards instead of just raising shutdown timeouts and ignoring long-running bugs.

## 15. Practice Labs: Verifying autoStartup, Phase, and Shutdown

Use a local/test RabbitMQ broker; never alter production listener lifecycles without an operational runbook.

### Lab A — `autoStartup=false` Still Retains Messages in the Queue

1. Create `orders.events`, `billing.orders`, and binding `orders.created` as in section 12.
2. Set `autoStartup=false` on `billing-orders-listener`.
3. Start the app and verify the registry returns the container while `isRunning()` is initially false.
4. Publish `order-001`, `order-002`, `order-003` sequentially.
5. Observe `messages_ready` rising on the broker (assuming no other consumers and no TTL expiry).
6. Call `BillingListenerControl.start()` and observe the listener process and ACK them.
7. Call `stop()`, send more events, and verify that listener stops consuming after shutdown finishes.

### Lab B — Distinguishing Pausing One Pod from Pausing the Whole Service

1. Run two Billing instances pointing to the same `billing.orders`.
2. Stop the container on instance A via A's registry.
3. Publish several new messages.
4. Verify instance B continues consuming; queue backlog does not necessarily grow.
5. Stop instance B, send again, and watch queue `ready` grow.
6. Start instances one by one and observe throughput, consumer count, and in-flight messages.

Record observations **per instance/pod**, not just assuming identical endpoint IDs across pods act as one unit.

### Lab C — Readiness Gate After Spring Boot Startup

1. Keep the Billing listener at `autoStartup=false`.
2. Configure `BillingDependencyHealth` to return `false` in the test environment.
3. Let `ApplicationReadyEvent` fire during real startup; verify the listener stays stopped with a clear warning.
4. Flip the dependency to ready via test hooks, then trigger start via your management service or intentional retry gate.
5. Verify the listener starts receiving messages.
6. Test the dependency failing after the container has started; decide whether handlers do bounded retries, pause the listener, or mark readiness unhealthy.

**A single startup check cannot replace a runtime health strategy.**

### Lab D — Observing SmartLifecycle Phase

1. Add `WarmupCoordinator` with `getPhase()=-1000` from section 9 and log when `start()`/`stop()` run.
2. Run programmatic `auditContainer` with phase `2000` on its own declared test queue.
3. Check logs for startup order: lower-phase component starts before higher-phase component (absent other dependency constraints).
4. Shut down the app and verify reverse shutdown order.
5. Change warm-up to async returning immediately; demonstrate that phase does not wait for true readiness, then fix it with a readiness gate.
6. Note any differences when registry/container auto-configuration participates.

### Lab E — Graceful Shutdown with Slow Handlers

1. Write a test handler with a finite delay, avoiding production calls.
2. Publish several messages with stable event IDs.
3. Trigger controlled shutdown while several deliveries remain unacknowledged.
4. Observe wait duration and how many deliveries finish/ACK before connections close.
5. Restart the consumer and check for redeliveries if any timed out.
6. Verify idempotency prevents duplicate side effects for events that committed prior to shutdown.

### Lab Results Table

| Case | Container before action | Expected queue / consumer state | What to prove |
| --- | --- | --- | --- |
| `autoStartup=false` | Registered, not running | Broker still accepts publishes; backlog can grow | Auto-start only affects consumers |
| `registry.start()` | Stopped | Consumers register and receive deliveries | Manual start overrides `autoStartup=false` |
| `registry.stop()` | Running | Stops consumers in this instance | Does not delete queue/binding or stop other pods |
| Low / high phase | Two `SmartLifecycle` beans with different phases | Ascending start, descending stop | Phase orders lifecycle, does not check readiness |
| `ApplicationReadyEvent` + gate | Listener stopped | Starts only once condition passes | Ready event and dependency health differ |
| Graceful stop while in-flight | Handler running | Finishes or redelivers depending on timeout | ACK and idempotency remain critical |

## 16. Pre-Production Checklist

- [ ] Identify clearly which listeners auto-start and which are gated, with business rationale.
- [ ] Keep one auditable source of `autoStartup` truth across Boot/factory/annotation; avoid conflicting overrides.
- [ ] Give every `@RabbitListener` a unique ID and maintain a runbook to start/stop via the registry.
- [ ] Never confuse endpoint ID with queue name, consumer tag, or business message ID.
- [ ] Understand `SmartLifecycle` ascending start / descending stop phases, without relying on phase as a readiness check.
- [ ] Verify dependencies needed by business handlers **before consuming** or handle with safe retries.
- [ ] If a startup gate fails, ensure alerts fire and an automatic or manual mechanism starts the listener once dependencies recover.
- [ ] Confirm exchange/queue/binding/vhost topology is declared properly with needed read/configure permissions.
- [ ] Never treat `container.isRunning()` as sole proof of consumer availability; measure broker consumer counts and event flow.
- [ ] Establish a graceful shutdown strategy covering in-flight ACKs, handler timeouts, and termination grace periods.
- [ ] Ensure producers have publisher confirms/returns and outbox/retries where needed; pausing consumers does not stop publishers.
- [ ] Enforce idempotent consumers, bounded retry/requeue/DLX, and DLQ monitoring.
- [ ] Maintain dashboards for backlog, ready/unacked, consumer counts, startup/recovery, and shutdown duration per instance.
- [ ] Run local tests for `autoStartup=false`, registry start/stop, phases, missing queues, and crash/reconnect.

## 17. Self-Assessment Questions

1. What does `autoStartup=false` prevent? Does it stop `RabbitTemplate` publishers or delete queues from RabbitMQ?
2. With `SmartLifecycle.getPhase()`, in what order do two components with phases `-100` and `500` start and stop?
3. Why does a `SmartLifecycle.start()` that only calls `CompletableFuture.runAsync(...)` and returns fail to guarantee dependencies are ready before other listeners start?
4. How does `@DependsOn` differ from a database or external API readiness check?
5. Does `spring.rabbitmq.listener.simple.auto-startup` affect a manually constructed factory that bypasses Boot's configurer?
6. Why might `RabbitListenerEndpointRegistry.getListenerContainer("billing-orders-listener")` return `null` even when queue `billing.orders` exists?
7. A listener has `autoStartup=false`, yet `registry.getListenerContainer(id).start()` is called. Can the listener consume? Explain.
8. Calling `stop()` on pod A of Billing Service does not make the queue backlog grow. What should you check?
9. Is `isRunning()=true` sufficient to assert the broker has active consumers? Name two more signals to measure.
10. During shutdown, a consumer commits to the DB successfully, yet the ACK never reaches the broker. Can the message reappear? What protection is required?
11. When a queue is missing at startup, why doesn't adding a listener ID or increasing phase fix routing/topology errors?
12. When pausing consumers for a migration, how can TTL and queue max-length affect the backlog?
13. Why shouldn't startup ordering across multiple registry-managed `@RabbitListener`s be inferred solely from phase without checking how the registry coordinates them?
14. How would you design a multi-pod rollout plan so the entire cluster neither stops consuming too long nor lets new consumers read data before schema migrations complete?

**Key takeaway:** **`autoStartup` controls whether a container starts automatically, `SmartLifecycle` coordinates start/stop and phase, and `RabbitListenerEndpointRegistry` manages endpoints by ID.** Phase orders lifecycle transitions, yet **does not verify business readiness**; stopping a listener neither deletes queues nor blocks publishers. In Spring AMQP, combine readiness gates, valid topology, graceful shutdown, publisher confirms/returns, consumer ACK/NACK, retries, dead-lettering, idempotency, and metrics to ensure reliable asynchronous processing.

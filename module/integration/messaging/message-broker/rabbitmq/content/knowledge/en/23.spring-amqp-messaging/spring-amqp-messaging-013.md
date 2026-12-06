# Controlling Startup, Pausing, and Stopping Listener Containers

An ordering system built with Spring Boot and RabbitMQ may need to **pause receiving new messages** during database maintenance, **start consumers only after** verifying dependencies, or **stop listeners cleanly** before a Kubernetes pod is terminated. Simply calling `Thread.sleep()` inside `@RabbitListener`, blocking a worker thread, or deleting a queue to "pause" can leave hundreds of unacknowledged messages held, grow backlogs, cause duplicates on restart, or lose business work.

Spring AMQP provides **listener containers** to manage connections/channels, consumer registrations, message dispatching, ACK/NACK, concurrency, retries, and lifecycle. Instead of manually managing `basicConsume` loops, an application can access `RabbitListenerEndpointRegistry`, call `start()` and `stop()` at the right listener scope, coordinate via `SmartLifecycle`, and choose between graceful and forced stops.

Example: service `order-projection` processes `OrderPaid` events from a quorum queue. When operations deploy a DB migration, the service must stop accepting **new deliveries**, wait for in-flight work to commit and ACK, record its stopped status, and resume consuming only once the new schema is ready. Producers can keep publishing to the queue; **pausing a listener does not pause publishers or pause the RabbitMQ broker**. Because consumers operate under at-least-once semantics, restarts can trigger redeliveries; idempotency by `eventId` is required.

This lesson belongs to the **Messaging with Spring AMQP** chapter of the `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ` module. Within the broader picture of asynchronous messaging using exchanges, queues, bindings and routing, Java/Spring AMQP, publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limits, security, and cluster operations, this lesson focuses on **controlling when message consumption starts, pauses, and stops via listener container lifecycles**.

> **Scope:** examples target **Spring AMQP with RabbitMQ AMQP 0-9-1** and Spring Boot—not Spring Kafka `pause()/resume()`, not native RabbitMQ Stream Protocol, and not broker-side queue behavior. Container types and properties vary across Spring AMQP releases; pin your project version and verify [Container Management](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/container-management.html) and [Container Attributes](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html) for that exact release. Never execute stop/start commands in production without authorization and an approved runbook.

## 1. Learning Objectives

After this lesson, you can:

1. Describe the roles of `@RabbitListener`, `RabbitListenerContainerFactory`, `MessageListenerContainer`, `RabbitListenerEndpointRegistry`, and `SmartLifecycle`.
2. Distinguish **bean creation**, **listener endpoint initialization**, **starting consumers**, and **broker message delivery**.
3. Control `autoStartup` at three levels: Spring Boot configuration, container factory, and `@RabbitListener(autoStartup=...)`.
4. Look up containers by **listener ID**, and start/stop **a single listener**, a group of listeners, or the entire registry.
5. Build a "**pause new work**" workflow based on `stop()` and `start()`, without assuming a native pause API not guaranteed in Spring AMQP.
6. Understand how default `stop()` processes prefetched messages, how `forceStop` requeues unprocessed ones, and how `shutdownTimeout`/`forceCloseChannel` behave on timeout.
7. Compare `SimpleMessageListenerContainer` (SMLC) and `DirectMessageListenerContainer` (DMLC) behavior.
8. Separate **listener stopped**, **application readiness**, **broker queue depth**, **unacked messages**, and **business processing completion**.
9. Structure startup around dependency readiness, manual ACK after commit, retries/idempotency, and Kubernetes graceful shutdown.
10. Design an operational API with authentication/authorization, auditing, idempotent commands, and start/stop race protection.
11. Write integration tests verifying zero new deliveries when stopped, safe redelivery, zero lost business events, and clean recovery after incidents.

## 2. What Does a Listener Container Do?

When you write:

```java
@RabbitListener(queues = "orders.events.main")
public void onOrderPaid(String json) {
    // Business processing.
}
```

Your application does not call `Channel.basicConsume` directly inside this method. Spring AMQP creates a listener endpoint, uses a **container factory** to construct a `MessageListenerContainer`, and registers it with the registry. The container connects to RabbitMQ, opens consumers, receives deliveries, dispatches to the method, and handles ACK/reject and recovery per config.

```mermaid
flowchart LR
    BOOT["ApplicationContext / Spring Boot"] --> REG["RabbitListenerEndpointRegistry"]
    ANN["@RabbitListener(id=...)"] --> REG
    FACT["RabbitListenerContainerFactory"] --> REG
    REG --> SMLC["MessageListenerContainer (SMLC/DMLC)"]
    SMLC --> CH["AMQP Connection + Channel + basicConsume"]
    CH --> Q[("orders.events.main / RabbitMQ queue")]
    Q --> HANDLER["Business handler: DB commit then ACK"]
```

### Key Terminology

| Component | Role | Not Equivalent To |
| --- | --- | --- |
| `@RabbitListener` | Declares a listener endpoint; `id` identifies the container | Not a worker thread |
| `RabbitListenerContainerFactory` | Creates containers with default settings | Not a running consumer instance |
| `SimpleMessageListenerContainer` | Container dispatching through internal work queue / container consumer threads | Not a RabbitMQ queue |
| `DirectMessageListenerContainer` | Container invoking listeners more directly on client consumer threads | Not identical to SMLC in concurrency/config |
| `RabbitListenerEndpointRegistry` | Manages annotation-created containers; lookup by ID, group start/stop | Not a broker-side registry |
| `SmartLifecycle` | Spring lifecycle contract: `isAutoStartup`, `getPhase`, `start/stop` | Not "message ACK" |
| `Consumer tag` | Broker identifier for a `basic.consume` subscription | Not the Java listener ID |
| `Delivery tag` | Per-AMQP-channel delivery identifier for ACK/NACK | Invalid across new channels |

One container can spawn **multiple consumers** based on `concurrency`, and one pod can host **multiple listener containers**. When saying "stop listener X," remember you are stopping **one endpoint ID inside one JVM**, not all consumers across every pod/replica.

### Logical Lifecycle

```mermaid
stateDiagram-v2
    [*] --> REGISTERED: @RabbitListener detected
    REGISTERED --> STOPPED: autoStartup=false
    REGISTERED --> STARTING: autoStartup=true
    STOPPED --> STARTING: start()
    STARTING --> RUNNING: Consumers registered / active
    RUNNING --> STOPPING: stop()
    STOPPING --> STOPPED: Drain/cancel complete
    RUNNING --> RECOVERING: Connection or broker failure
    RECOVERING --> RUNNING: Reconnect + consumers recovered
    RECOVERING --> STOPPING: Operator requests stop
    STOPPED --> [*]: ApplicationContext closes
```

This diagram is a **conceptual mental model**, not an official Spring AMQP `State` enum. `isRunning()` indicates the container has been started at the lifecycle level—it **does not prove a consumer successfully subscribed to the queue or that the broker is healthy**. A container can report running while actively attempting recovery or facing a missing queue.

## 3. Two Easily Confused "Pause" Operations

In Spring Kafka, developers are accustomed to calling `container.pause()` and `container.resume()`. **Do not copy those two method names straight into Spring AMQP** without checking whether your release provides corresponding APIs on `MessageListenerContainer`.

For RabbitMQ AMQP 0-9-1, the **portable, documented** way to pause receiving new work on a listener is:

1. Identify the exact container ID.
2. Call `container.stop()`; the container cancels consumer subscriptions (`basic.cancel`) and drains in-flight work per policy.
3. Keep the application process alive while producers and the broker continue running.
4. Once recovery criteria are met, call `container.start()` to register fresh consumers.

| Term | Technical Action | Receives New Deliveries? | Data Remaining in Queue? |
| --- | --- | --- | --- |
| **Pause consumption** in this runbook | `stop()` a container, then `start()` when ready | No once stop completes; in-flight may continue during stop | Yes, subject to queue retention/TTL/overflow |
| **Graceful shutdown** | Stop listeners, drain, then shut down app | No after containers stop | Yes, unless TTL/overflow/DLX or other consumers act |
| **Publisher backpressure** | Throttle producer / limit in-flight | Consumers may continue receiving | Depends on broker/producer |
| **Broker pause/maintenance** | RabbitMQ node/cluster maintenance | Can affect multiple apps | Depends on queue/quorum state |
| **Application busy-wait** | Sleeping inside handler | Consumer still holds unacked messages | Not a true pause |
| **Readiness DOWN** | Load balancer stops sending HTTP traffic to pod | Listeners **may still consume** | Does not touch queue |

**Pausing a listener ≠ draining or freezing the queue.** Producers continue writing to the queue while listeners are stopped, so `messages_ready` grows. If the queue enforces TTL, max-length/overflow, or delivery limits, prolonged pauses can **expire, dead-letter, or drop messages**. Monitor and capacity-plan for pause windows.

## 4. `SmartLifecycle` and Startup/Shutdown Ordering

`MessageListenerContainer` implements `SmartLifecycle` with `start()`, `stop()`, `isRunning()`, `isAutoStartup()`, and `getPhase()`. Spring invokes these hooks during `ApplicationContext` lifecycle transitions:

- When the context refreshes, **auto-startup containers** typically start in ascending phase order.
- `autoStartup=false` keeps consumers **from starting automatically** at boot; the app can call `start()` later once dependencies are verified.
- Spring shuts down in **reverse phase order** relative to startup: lower phases start earlier and stop later.
- `SmartLifecycle.stop(Runnable callback)` lets Spring know when async shutdown finishes rather than assuming stops are instantaneous.
- Calling `registry.start()`/`registry.stop()` affects **containers managed by the registry**, not arbitrarily all background threads in the app.

### Phases and Resource Dependencies

Suppose a consumer needs the DB ready before running and must stop accepting messages **before** the DB connection pool closes. Because higher phases start **later** and stop **earlier**, listeners typically take a **higher** phase than resources they depend on. Still, DB pools often do not implement `SmartLifecycle` directly, so verify actual shutdown ordering rather than treating listener phase as a guarantee over the entire DB lifecycle.

```text
Startup:
  Spring beans created
    -> database/schema/outbox ready
    -> listener.start()
    -> basic.consume registered
    -> messages dispatched

Shutdown:
  ingress/readiness disabled
    -> listener.stop() and drain
    -> in-flight business commits/ACKs
    -> DB and connection resources close
```

**Never use `@PostConstruct` to force-start listeners before the application context finishes initializing.** Use lifecycle/ready events and controlled readiness predicates to avoid initialization and connection races.

## 5. Controlling Auto-Startup via Spring Boot Properties

Spring Boot AMQP 0-9-1 auto-configures listener factories and exposes these properties:

```yaml
spring:
  rabbitmq:
    listener:
      type: simple
      simple:
        auto-startup: false
        acknowledge-mode: manual
        prefetch: 10
        concurrency: 2
        max-concurrency: 4
```

With this setup, **listeners using the auto-configured `SimpleRabbitListenerContainerFactory`** typically **do not start automatically on boot**, unless overridden by an annotation or custom factory. Containers are still created and registered so `start()` can be called later.

If choosing the direct listener container:

```yaml
spring:
  rabbitmq:
    listener:
      type: direct
      direct:
        auto-startup: false
        acknowledge-mode: manual
        prefetch: 10
        consumers-per-queue: 2
```

These are **two separate property groups**. Setting `spring.rabbitmq.listener.simple.auto-startup=false` while the app uses a `direct` factory **does not stop DMLCs**. Check [Spring Boot Common Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/) for your exact major version.

### Global Default vs. Per-Listener Override

```java
@RabbitListener(
    id = "orders-projection",
    queues = "orders.events.main",
    autoStartup = "false")
public void onOrderEvent(String body) {
    // This listener requires manual startup,
    // regardless of the factory's default auto-startup.
}
```

The annotation's `autoStartup` parameter is a **String** supporting literals and property placeholders; pass `"false"`, **not** the Java boolean `false`. You can write `autoStartup = "${app.messaging.listeners.orders.auto-start:false}"` so deployments control startup behavior.

### Special Note on Multi-Profile Config

```yaml
# application.yml
app:
  messaging:
    listeners:
      orders:
        auto-start: false

# application-local.yml (sample in separate profile file)
app:
  messaging:
    listeners:
      orders:
        auto-start: true
```

`app.messaging.*` is custom application configuration—it **does not configure Spring listeners automatically** unless wired via `@RabbitListener(autoStartup="${...}")` or a custom factory. Active profiles and OS environment variables can override YAML values; always inspect effective configuration before drawing conclusions.

## 6. Using Stable Listener IDs to Target the Right Container

Assign `id` deliberately:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderListeners {
    @RabbitListener(
        id = "orders-projection",
        queues = "orders.events.main",
        autoStartup = "false",
        ackMode = "MANUAL")
    public void projection(
            org.springframework.amqp.core.Message message,
            com.rabbitmq.client.Channel channel)
            throws java.io.IOException {
        // Business logic + ACK after commit, see later section.
    }

    @RabbitListener(
        id = "orders-notification",
        queues = "orders.notifications",
        autoStartup = "true")
    public void notification(String body) {
        // Independent listener lifecycle.
    }
}
```

Now you can start `orders-projection` independently **without affecting `orders-notification`**. This ID identifies a **container within one JVM**—it is not a RabbitMQ queue name, consumer tag, or cluster-wide ID. Across a 5-pod deployment, there are **5 independent containers with the same ID across 5 JVMs**.

### Why Avoid Auto-Generated IDs?

Spring generates an ID if omitted from the annotation. Auto-generated IDs are poor choices for runbooks because stability across refactors or redeploys is hard to guarantee. Specify explicit, convention-driven IDs and inspect them using `registry.getListenerContainerIds()`.

### Registry vs. Manually Declared Beans

Containers created from `@RabbitListener` **are generally not standalone Spring beans you can `@Autowired SimpleMessageListenerContainer` directly**. They are managed by `RabbitListenerEndpointRegistry`. Conversely, if you declare a `@Bean SimpleMessageListenerContainer` yourself, it is a Spring bean with its own bean lifecycle. Use the right management path; **never call `registry.getListenerContainer(id)` and treat `null` as a broker outage** if the listener was actually defined as a standalone bean.

## 7. `RabbitListenerEndpointRegistry`: Finding, Starting, and Stopping by ID

This is the central API for managing annotation-created containers. Common methods:

| API | Effect | Notes |
| --- | --- | --- |
| `getListenerContainer(String id)` | Returns container or `null` | ID is `@RabbitListener.id`; `null` may indicate different config/annotation |
| `getListenerContainerIds()` | Lists registered IDs | Useful for startup diagnostics and allowlists |
| `getListenerContainers()` | Collection of registry-managed containers | Excludes manually declared standalone `@Bean` containers |
| `registry.start()` | Starts all registry-managed containers per lifecycle | Can open many consumers; avoid calling carelessly in production |
| `registry.stop()` | Stops all registry-managed containers | Broad impact; can stall multiple queues simultaneously |
| `registry.stop(Runnable)` | Stops entire registry and invokes callback on completion | Used in bounded shutdown orchestration |
| `container.start()` | Starts one container | Does not publish or resume queues on the broker |
| `container.stop()` | Requests stopping one container | May wait for in-flight/drain |
| `container.stop(Runnable)` | Stops and notifies callback | Do not skip business checks just because callback fired |
| `container.isRunning()` | Container lifecycle running flag | Does not replace broker health or consumer counts |

**Do not call `ApplicationContext.getBean("orders-projection")` to locate an annotated container.** Handler beans have their own names; containers are indexed by listener ID inside the registry.

### Java: Control Service with an Allowlist

```java
package example.messaging;

import org.springframework.amqp.rabbit.listener.MessageListenerContainer;
import org.springframework.amqp.rabbit.listener.RabbitListenerEndpointRegistry;
import org.springframework.stereotype.Service;

import java.util.Set;
import java.util.concurrent.CompletableFuture;

@Service
public final class ListenerLifecycleService {
    private static final Set<String> MANAGED_IDS =
            Set.of("orders-projection", "orders-notification");

    private final RabbitListenerEndpointRegistry registry;

    public ListenerLifecycleService(
            RabbitListenerEndpointRegistry registry) {
        this.registry = registry;
    }

    private MessageListenerContainer requireContainer(String id) {
        if (!MANAGED_IDS.contains(id)) {
            throw new IllegalArgumentException(
                    "Listener not allowed for management: " + id);
        }
        MessageListenerContainer container =
                registry.getListenerContainer(id);
        if (container == null) {
            throw new IllegalStateException(
                    "No registered listener with id: " + id);
        }
        return container;
    }

    public Set<String> registeredIds() {
        return registry.getListenerContainerIds();
    }

    public boolean isRunning(String id) {
        return requireContainer(id).isRunning();
    }

    public void start(String id) {
        MessageListenerContainer container = requireContainer(id);
        if (!container.isRunning()) {
            container.start();
        }
    }

    public CompletableFuture<Void> stop(String id) {
        MessageListenerContainer container = requireContainer(id);
        CompletableFuture<Void> stopped = new CompletableFuture<>();
        if (!container.isRunning()) {
            stopped.complete(null);
        } else {
            try {
                container.stop(() -> stopped.complete(null));
            } catch (RuntimeException e) {
                stopped.completeExceptionally(e);
            }
        }
        return stopped;
    }
}
```

**Scope of this code:** demonstrates API usage, allowlisting, and callback wrapping. This is **not yet a complete production coordinator**: concurrent `stop` and `start` calls still race between STOPPING and STARTING, and `isRunning()` is no distributed lock. Production needs command serialization **per listener ID**, owned desired state, `STOPPING` timeouts/statuses, and auditing. A state coordinator pattern appears later.

### Never Await `stop()` on a Message-Processing Thread

If inside `@RabbitListener` you detect a failing dependency and call `registry.getListenerContainer(...).stop()` synchronously on that consumer thread, you risk waiting for the very handler thread that has not exited yet—causing delays, deadlocks, or timeouts. Even for `ListenerContainerIdleEvent`, Spring AMQP recommends **not calling `stop()` directly on the event/listener thread**; delegate the request to a lifecycle executor/supervisor.

```java
// Conceptual sketch — signal only from the listener:
if (databaseCircuitBreaker.isOpen()) {
    lifecycleSupervisor.requestPause("orders-projection");
    // Supervisor executes stop off the callback thread.
}
```

`databaseCircuitBreaker` and `lifecycleSupervisor` are **application components you must implement**, not Spring AMQP built-ins. Do not copy this snippet as a standalone compilable class.

## 8. What Actually Happens When `start()` Is Called?

Calling `container.start()` typically performs:

1. Container checks lifecycle state and queue configuration.
2. Borrows or opens an AMQP connection/channel via `CachingConnectionFactory`.
3. Declares/validates queues according to container and `RabbitAdmin` config.
4. Sends `basic.qos` if prefetch applies and registers `basic.consume`.
5. Broker begins dispatching deliveries to active consumers (subject to prefetch and competing consumers).
6. Container routes messages to the listener callback.

These steps **do not guarantee instant success** if the broker is down, credentials fail, queues are missing, quorum is lost, or a network partition occurs. Spring AMQP applies recovery/consumer restart logic for certain errors; missing queues or declaration mismatches may fail/retry/stop depending on flags like `missingQueuesFatal` and release version.

### Three Separate States to Measure

```text
Container.isRunning():  true
RabbitMQ queue consumers:  0
Business records processed:  0

=> Container is "running" yet may have zero active consumers.
   Check broker connectivity/auth/queue availability and logs.
```

To confirm a listener is **truly ready**, inspect container lifecycle, active broker consumer count, queue/vhost health, and (where business allows) a synthetic event. Never rely on `isRunning()` as the sole readiness predicate.

### Starting in One JVM vs. Across the Entire Deployment

With four pods A/B/C/D all running `@RabbitListener(id="orders-projection")`:

- Calling `start("orders-projection")` on pod A **starts only pod A's container**.
- Pods B/C/D maintain independent state.
- A Kubernetes Service does not fan out lifecycle commands to every replica.
- The broker continues delivering messages to consumers B/C/D while A is stopped.

To **pause an entire fleet**, use centralized coordination: a versioned desired-state flag in a control plane/DB/config, broadcast/events, or deployment-wide rollout, followed by **verifying every pod** stopped its consumers prior to migration. With Single Active Consumer, stopping the active consumer on one pod simply promotes another consumer in the fleet; **never mistake stopping one SAC pod for pausing the whole queue**.

## 9. Default `stop()`: Cancel Consumer, Then Process Prefetched Messages

Per Spring AMQP Container Management, by default when stopping a container, Spring cancels the consumer and **processes already-prefetched messages before fully stopping** (bounded by shutdown timeouts). That differs from an "instant halt processing zero more messages."

Suppose:

```text
Listener: orders-projection
prefetch = 10
concurrency = 2
broker already pushed to pod:
  Consumer #1 holds 6 deliveries (1 processing)
  Consumer #2 holds 8 deliveries (1 processing)

Operator calls stop():
  -> requests subscription cancel
  -> stops receiving new deliveries once cancel completes
  -> already-prefetched deliveries may keep executing
  -> callback fires once container stops
```

With `prefetch=10` and 2 consumers, one pod can already hold up to roughly **20 unacked deliveries**. If each message takes 5 seconds to commit, shutdown can wait a long time; Spring containers enforce `shutdownTimeout` and close-channel policies if exceeded.

**Key takeaway:** `stop()` is **not** a bulk ACK of all deliveries, does not purge the queue, and does not auto-commit the database. With MANUAL ACK, the listener still must call `basicAck` **after DB commit**; if the channel closes before the ACK reaches the broker, messages can redeliver.

### When No Other Consumers Exist

After stop completes:

- The queue remains intact (if durable/quorum and not auto-delete).
- Producers continue publishing if the exchange/broker/queue remain healthy.
- `messages_ready` rises since no active consumers are draining it.
- TTL, max-length/overflow, and dead-letter policies keep running on the broker; **pausing does not freeze message lifetimes**.

### When Other Consumers Exist

Stopping one container does not halt broker routing. The broker immediately shifts new deliveries to remaining consumers on the same queue. This is **ideal for rolling deployments**, yet defeats "stop all business DB writes" if other consumers remain alive.

## 10. `forceStop`: Stopping Faster, Prioritizing Handoff

In Spring AMQP 2.4.14/3.0.6 and later, `forceStop=true` lets a container stop **right after finishing the currently executing message**, **requeuing** unprocessed prefetched messages instead of draining them all. This helps **Single Active Consumer** and exclusive consumers transfer ownership faster.

| Mode | Core Behavior | When to Consider |
| --- | --- | --- |
| `forceStop=false` (default) | Cancels then continues processing prefetched deliveries | Want to finish already-received work within shutdown budget |
| `forceStop=true` | Stops after current record, requeuing unprocessed prefetched messages | Need rapid consumer handoff; SAC/exclusive, rolling restarts |
| `shutdownTimeout` expires | Depending on `forceCloseChannel`, may close channel forcing unacked requeue | Must account for timeout/duplicate risks |

**Do not interpret `forceStop=true` as "abort the active DB transaction."** The in-flight message may still run to completion; if the handler ignores cancellation or runs too long, shutdown timeout / forced channel close can cause redeliveries and **duplicate business side effects** without idempotency.

### Configuring a Container Factory for Controlled `forceStop`

```java
package example.messaging;

import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class OrderListenerFactoryConfig {

    @Bean
    SimpleRabbitListenerContainerFactory
    handoffRabbitListenerContainerFactory(
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setAcknowledgeMode(
                org.springframework.amqp.core.AcknowledgeMode.MANUAL);
        factory.setPrefetchCount(5);
        factory.setConcurrentConsumers(1);
        factory.setContainerCustomizer(container -> {
            container.setForceStop(true);
            container.setShutdownTimeout(15_000L);
            container.setForceCloseChannel(true);
        });
        return factory;
    }
}
```

Applying to a specific listener:

```java
@RabbitListener(
    id = "orders-exclusive",
    queues = "orders.exclusive.main",
    containerFactory = "handoffRabbitListenerContainerFactory",
    autoStartup = "false",
    ackMode = "MANUAL")
public void exclusiveOrderHandler(
        org.springframework.amqp.core.Message message,
        com.rabbitmq.client.Channel channel)
        throws java.io.IOException {
    // Business idempotency + ACK after commit.
}
```

`15_000L` is a sample duration, **not a universal default or recommendation**. If your transactions run for 2 minutes, a 15-second timeout will likely close the channel before workers commit/ACK. Size timeouts to SLOs, cancellation strategy, DB transaction timeouts, and Kubernetes termination grace periods.

### Verify Your Exact Version

`setForceStop(...)` exists on Spring AMQP container releases that support the feature; verify against your running Spring AMQP version. Do not assume adding `spring.rabbitmq.listener.simple.force-stop=true` to YAML automatically binds in Boot (not every container property has a corresponding Boot auto-config key).

## 11. `shutdownTimeout` and `forceCloseChannel`: The Real Hard Stop

`shutdownTimeout` defines **how long to wait for consumers/workers before stopping times out**. Spring AMQP docs commonly cite a 5-second default (verify your exact release). If consumers fail to finish within the timeout and `forceCloseChannel=true`, the container can close the channel; AMQP brokers **requeue unacknowledged deliveries** when channels/connections close.

### Timeline with ACK After Commit

```mermaid
sequenceDiagram
    participant OP as Lifecycle supervisor
    participant LC as Listener container
    participant W as Business handler
    participant DB as Database
    participant Q as RabbitMQ queue
    OP->>LC: stop() / stop(callback)
    LC->>Q: Cancel consumer
    Note over LC,W: In-flight / prefetched messages are considered
    W->>DB: COMMIT business transaction
    DB-->>W: Committed
    W->>Q: basicAck(deliveryTag)
    LC-->>OP: Stop callback after completion
```

If the DB commits cleanly yet the ACK is lost when the channel closes:

```text
T1: E99 delivered
T2: Handler COMMITs to DB
T3: Container stop times out / connection closes
T4: basicAck not confirmed by broker (UNKNOWN)
T5: E99 may redeliver to another consumer
T6: New consumer checks processed_events(E99) → no-op → ACK
```

**At-least-once delivery** means stop/start must never be relied upon for "exactly-once." Consumers writing a unique `eventId` atomically inside the business transaction ensure duplicate deliveries **never produce duplicate effects**.

### Why `isRunning=false` Alone Doesn't Prove Draining Finished

Even after a container reaches STOPPED, an async task submitted by a listener before returning may **still be running outside the container**. Under auto ACK on method return, you can end up with an ACKed message whose DB work never committed. **Never use fire-and-forget `CompletableFuture.runAsync(...)` inside a listener** unless you use a supported async return/ack contract and durable work handoff.

## 12. SMLC and DMLC: Same Lifecycle Goal, Different Mechanics

Spring AMQP offers two common AMQP 0-9-1 containers:

| Feature | SMLC | DMLC |
| --- | --- | --- |
| Class | `SimpleMessageListenerContainer` | `DirectMessageListenerContainer` |
| Dispatch | Client thread receives, hands off to container consumer/invoker threads | Listener invoked more directly from Rabbit Java Client dispatch threads |
| Concurrency | `concurrentConsumers`/`maxConcurrentConsumers`, adaptive scaling | `consumersPerQueue`, lacks SMLC's adaptive auto-scale |
| Runtime queue changes | Often restarts container consumers | Adds/removes per-queue consumers with less impact on unaffected queues |
| stop/start | Via `MessageListenerContainer`/`SmartLifecycle` | Same lifecycle contract |
| Shutdown handling | `shutdownTimeout`, `forceStop` where supported | Check release for corresponding flags |
| Consumer threads | Requires sufficiently sized task executor | Requires sufficiently sized Rabbit client executor |
| Runtime trade-off | Fits most standard Spring Boot apps | Fits dynamic queue lists and direct latency paths |

For both containers, **never execute blocking stops on a consumer callback or idle-event thread**. With DMLC, doing so is even more likely to stall Rabbit Java Client dispatch threads and other consumers sharing the connection.

### Selecting via Spring Boot

```yaml
spring:
  rabbitmq:
    listener:
      type: simple
      simple:
        auto-startup: false
        prefetch: 10
        concurrency: 2
        max-concurrency: 4
```

Or:

```yaml
spring:
  rabbitmq:
    listener:
      type: direct
      direct:
        auto-startup: false
        prefetch: 10
        consumers-per-queue: 2
```

**Do not configure `simple.concurrency` expecting it to affect `direct.consumers-per-queue`.** Which properties bind depends on the container factory actually instantiated/referenced and the Spring Boot major version.

## 13. Conditional Startup When Dependencies Are Truly Ready

A valid reason for `autoStartup=false` is starting consumers only after:

- New DB migrations have finished.
- The consumer holds valid permissions for the target vhost/queue.
- Required schema/config versions are readable.
- Idempotency ledgers and downstream dependencies are ready.
- The application is not in maintenance mode and circuit breakers allow work.

**Avoid starting listeners in `@PostConstruct`** before beans and connections finish wiring. Coordinate from `ApplicationReadyEvent` or a startup supervisor invoked after real health checks pass.

### Example Starting a Listener After `ApplicationReadyEvent`

```java
package example.messaging;

import org.springframework.boot.context.event.ApplicationReadyEvent;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
public final class OrderListenerStartupGate {

    private final ListenerLifecycleService lifecycle;
    private final ConsumerPrerequisites prerequisites;

    public OrderListenerStartupGate(
            ListenerLifecycleService lifecycle,
            ConsumerPrerequisites prerequisites) {
        this.lifecycle = lifecycle;
        this.prerequisites = prerequisites;
    }

    @EventListener(ApplicationReadyEvent.class)
    public void afterApplicationReady() {
        // Check DB/schema & dependencies, not "sleep(30000)".
        if (!prerequisites.safeToConsumeOrders()) {
            // Stay STOPPED and update business readiness appropriately.
            return;
        }
        lifecycle.start("orders-projection");
    }

    public interface ConsumerPrerequisites {
        boolean safeToConsumeOrders();
    }
}
```

`ConsumerPrerequisites` is an application-implemented interface; `true` must reflect real checks. This pattern **checks only once**, so if the DB isn't ready when the event fires, the listener stays stopped forever; production needs a **supervisor retrying with backoff/jitter or an explicit start trigger**. If starting can block, never block the startup event thread; use a managed executor and track status.

### Pitfall: Connection Health Checks Don't Prove Business Readiness

Seeing `rabbitHealth=UP` does not prove DB migrations finished or queues match expected schemas. Readiness should verify queue topology, target DB, and business invariants. Never treat `getListenerContainer(id).isRunning()` alone as proof consumers handle all message versions safely.

### Never Auto-Restart a Listener Intentionally Paused by an Operator

If a periodic supervisor sees `isRunning()==false` and unconditionally calls `start()`, it will **undo an operator's pause command**. Maintain **desired state**:

```text
desiredState(orders-projection) = PAUSED
actualState                    = STOPPED
=> Do NOT auto-start.

desiredState(orders-projection) = RUNNING
actualState                    = STOPPED
prerequisites                 = READY
=> Supervisor may start.
```

Desired state needs clear ownership, auditing, and durable persistence so pod restarts don't revert behavior. A local `volatile` field covers only **one JVM**, not a multi-pod fleet.

## 14. Stop the Whole Registry, a Group, or One ID?

`RabbitListenerEndpointRegistry` can stop all annotation listeners at once:

```java
// Call from an authorized orchestration layer, NOT from callbacks.
registry.stop();   // affects all containers in this registry
registry.start();  // invokes lifecycle start per registry semantics
```

In microservices handling multiple queues, stopping everything halts notifications, auditing, and order processing together. Prefer **targeting a single ID** or a well-defined group.

### Groups on `@RabbitListener`

```java
@RabbitListener(
    id = "orders-created",
    group = "ordersListeners",
    queues = "orders.created.queue",
    autoStartup = "false")
public void onCreated(String body) {
    // ...
}

@RabbitListener(
    id = "orders-paid",
    group = "ordersListeners",
    queues = "orders.paid.queue",
    autoStartup = "false")
public void onPaid(String body) {
    // ...
}
```

With `group="ordersListeners"`, Spring AMQP creates a `Collection<MessageListenerContainer>` bean for that group in `ApplicationContext` (per registry docs):

```java
import org.springframework.amqp.rabbit.listener.MessageListenerContainer;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

import java.util.Collection;

@Service
public class OrdersGroupLifecycle {
    private final Collection<MessageListenerContainer> containers;

    public OrdersGroupLifecycle(
            @Qualifier("ordersListeners")
            Collection<MessageListenerContainer> containers) {
        this.containers = containers;
    }

    public void startGroup() {
        containers.forEach(MessageListenerContainer::start);
    }

    public void stopGroup() {
        containers.forEach(MessageListenerContainer::stop);
    }
}
```

This is **not atomic**: one container may finish stopping before another. When pausing for migrations that require everything stopped, **verify stop completion and active consumer counts** rather than calling `forEach` and immediately migrating. Group beans live in **one JVM**; they do not coordinate across pods.

### Groups Can Affect Business Ordering

If `created` and `paid` queues feed two separate listeners, stopping and resuming the group does not create global ordering. Prefetched, acked, or requeued messages may arrive in a shifted order. Business logic needs version/sequence gates whenever strict per-order ordering is required.

## 15. Manually Declared `@Bean` Containers: Managed via Bean Lifecycle

Not every listener uses `@RabbitListener`. You can declare an SMLC manually:

```java
package example.messaging;

import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.listener.SimpleMessageListenerContainer;
import org.springframework.amqp.rabbit.listener.api.ChannelAwareMessageListener;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class ManualContainerConfig {

    @Bean
    SimpleMessageListenerContainer invoiceListenerContainer(
            ConnectionFactory connectionFactory,
            InvoiceHandler invoiceHandler) {
        SimpleMessageListenerContainer container =
                new SimpleMessageListenerContainer(connectionFactory);
        container.setQueueNames("invoices.created.queue");
        container.setConcurrentConsumers(1);
        container.setPrefetchCount(5);
        container.setAcknowledgeMode(AcknowledgeMode.MANUAL);
        container.setAutoStartup(false);
        container.setMessageListener(
                (ChannelAwareMessageListener) (message, channel) -> {
                    invoiceHandler.applyCommitted(message);
                    channel.basicAck(
                            message.getMessageProperties()
                                    .getDeliveryTag(),
                            false);
                });
        return container;
    }

    public interface InvoiceHandler {
        void applyCommitted(
                org.springframework.amqp.core.Message message)
                throws Exception;
    }
}
```

Here `invoiceListenerContainer` is a **Spring Bean**. Inject the bean directly to call `start()`/`stop()`; it **does not automatically appear in `RabbitListenerEndpointRegistry`**. If your system mixes both container styles, runbooks must document exact ownership and lookup paths. Never double-register a manual container bean with the registry under the same listener ID, or you risk double consumption.

### Why Is a `@Bean` Also a Lifecycle Component?

The Spring context invokes `SmartLifecycle` callbacks on lifecycle-aware beans. `setAutoStartup(false)` keeps the container stopped after initialization; to start manually:

```java
@Service
public class InvoiceLifecycle {
    private final SimpleMessageListenerContainer invoices;

    public InvoiceLifecycle(
            @org.springframework.beans.factory.annotation.Qualifier(
                "invoiceListenerContainer")
            SimpleMessageListenerContainer invoices) {
        this.invoices = invoices;
    }

    public void start() {
        invoices.start();
    }

    public void stop() {
        invoices.stop();
    }
}
```

**Restrict access to these methods**: they change processing capacity and build queue backlogs. Stopping a running production container is not a harmless read operation.

## 16. Designing a Verifiable Business "Pause"

Suppose the DB needs a 2-minute schema migration and queue retention can hold the backlog. Procedure:

1. **Close the intake gate** across all pods by setting desired state to `PAUSED`.
2. Supervisors call `stop()` on the target listener IDs in every pod.
3. Wait for stop callbacks and verify RabbitMQ consumer count on the queue.
4. Wait for remaining transactions and async tasks to commit or enter durable handoff.
5. Verify queue `messages_unacknowledged` holds zero work owned by the paused fleet per contract.
6. Perform the migration/maintenance.
7. Verify the new schema, DB health, compatibility, and absence of poison messages.
8. Switch desired state to `RUNNING` and start listeners incrementally or via rollout.
9. Monitor backlog drain, p95/p99 latency, DB pools, and DLQs.
10. Conclude once business outcomes are reconciled.

### Diagram from Pause to Resume

```mermaid
sequenceDiagram
    participant OP as Operator / control plane
    participant A as Pod A listener supervisor
    participant B as Pod B listener supervisor
    participant Q as RabbitMQ queue
    participant DB as Database
    OP->>A: desired=PAUSED
    OP->>B: desired=PAUSED
    A->>Q: basic.cancel consumers
    B->>Q: basic.cancel consumers
    A->>DB: finish/commit in-flight
    B->>DB: finish/commit in-flight
    A-->>OP: stopped + drained
    B-->>OP: stopped + drained
    OP->>DB: schema migration
    DB-->>OP: ready
    OP->>A: desired=RUNNING
    OP->>B: desired=RUNNING
    A->>Q: basic.consume
    B->>Q: basic.consume
    Q-->>A: new delivery
    Q-->>B: new delivery
```

In systems where **producers also write directly to the DB** or non-RabbitMQ jobs run, pausing listeners alone is not enough to lock down schema changes. Audit **all write paths** and use backward-compatible migrations instead of assuming listener pause halts all DB activity.

### When Stopping Takes Too Long

If handlers are calling external payment APIs or running long transactions:

- Never kill threads after a few seconds and assume side effects rolled back.
- Define clear DB/HTTP timeouts, cancellation rules, or durable handoff policies.
- Allocate adequate `shutdownTimeout` and Kubernetes termination grace periods.
- If the broker must requeue, require **idempotency tokens** on external side effects.
- Record any `UNKNOWN`-state IDs in an audit/reconciliation log for post-resume verification.

**Pausing is not a natural distributed transaction or global barrier.** Proof often requires **stop acknowledgements from every pod + zero-active-consumer broker metrics + business in-flight ledgers**.

## 17. Security: Never Expose Start/Stop APIs to the Public Internet

Controlling consumer lifecycles has operational impact akin to "halting order processing." Enforce:

- Authentication + authorization scoped to `MESSAGING_OPERATOR`.
- Dedicated internal management channel, TLS/mTLS, and network policies.
- Allowlisted listener IDs—never let callers pass arbitrary queue names or control everything.
- Audit actor, reason, request ID, old/new desired state, pod/cluster ID, and timestamp.
- Protect against concurrent start/stop commands by serializing per ID or using versioned desired state.
- Rate-limit commands to prevent request storms churning consumers and channels.
- Distinguish **action accepted** from **stop completed**.
- Idempotency: repeated pause while already PAUSED is a no-op; repeated resume is safe.

### HTTP Management Interface: Contract Illustration Only

```text
POST /internal/operations/listeners/orders-projection/pause
  -> 202 Accepted + operationId

GET  /internal/operations/listeners/orders-projection
  -> desiredState=PAUSED
     actualState=STOPPING|STOPPED
     activeConsumers=<measured or unknown>

POST /internal/operations/listeners/orders-projection/resume
  -> 202 Accepted + operationId
```

This is a **proposed contract**, not an API generated automatically by Spring Boot. If implemented via `@RestController`, enforce real Spring Security, `@PreAuthorize`, or security filters; **never expose management endpoints on public ingress** relying solely on `/internal` in the path.

### Minimal Single-JVM Race-Guarding Coordinator

```java
package example.messaging;

import org.springframework.stereotype.Service;

import java.util.concurrent.CompletableFuture;

@Service
public final class OnePodOrdersControl {
    private final ListenerLifecycleService lifecycle;
    private boolean stopping;
    private boolean desiredRunning;

    public OnePodOrdersControl(ListenerLifecycleService lifecycle) {
        this.lifecycle = lifecycle;
    }

    public synchronized CompletableFuture<Void> pause() {
        desiredRunning = false;
        if (stopping) {
            // Production: return the existing in-flight future,
            // not a new completed one; this is a simplified policy.
            return CompletableFuture.failedFuture(
                    new IllegalStateException("Stop already in progress"));
        }
        stopping = true;
        CompletableFuture<Void> done =
                lifecycle.stop("orders-projection");
        return done.whenComplete((ok, error) -> {
            synchronized (this) {
                stopping = false;
            }
        });
    }

    public synchronized void resume() {
        if (stopping) {
            throw new IllegalStateException("Cannot start while stopping");
        }
        desiredRunning = true;
        lifecycle.start("orders-projection");
    }

    public synchronized boolean isDesiredRunning() {
        return desiredRunning;
    }
}
```

**Limitations:** Java `synchronized` coordinates only within **one JVM**, desired state is unpersisted, and stop/start errors require observation/recovery. Never declare "listener active" solely from `desiredRunning=true` when the broker may be down. Across a fleet, use a control plane/distributed desired-state reconciler with operational fencing.

## 18. Graceful Shutdown in Spring Boot and Kubernetes

A pod evicted during a rolling deployment typically receives **SIGTERM** first, then **SIGKILL** once `terminationGracePeriodSeconds` expires. Spring Boot gracefully shuts down HTTP servers and stops Spring lifecycle beans; Rabbit listener containers also need time to cancel consumers and finish/ACK in-flight messages.

### Sample Config (Illustrative Only — Benchmark for Your Workload)

```yaml
# application-prod.yml
server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 35s
  rabbitmq:
    listener:
      type: simple
      simple:
        auto-startup: true
        acknowledge-mode: manual
        prefetch: 5
        concurrency: 2
```

`server.shutdown=graceful` primarily governs Spring Boot's **HTTP server**; it **does not promise** listeners finished draining. `spring.lifecycle.timeout-per-shutdown-phase` bounds each Spring shutdown phase and must align with container `shutdownTimeout`, DB timeouts, external API timeouts, and orchestrator termination grace.

Kubernetes fragment:

```yaml
spec:
  template:
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: orders-service
          image: registry.example.invalid/orders-service:<pinned-tag>
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: 8080
            periodSeconds: 5
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: 8080
            periodSeconds: 10
            failureThreshold: 3
```

This is a **fragment**, not a complete Deployment. Values like `35s/60s` must fit actual SLOs and execution times; never hardcode them as universal defaults.

### Calculating the Pod Termination Budget

Let:

- `T_route`: time for orchestrator/ingress to stop routing HTTP traffic to the pod (if applicable).
- `T_cancel`: time for containers to cancel consumer subscriptions.
- `T_work`: worst-case time to finish/commit already-received deliveries per stop policy.
- `T_close`: time to close channels, connections, and other resources.
- `T_margin`: buffer for GC and network jitter.

\[
T_{\text{terminationGrace}}
\;>\; T_{\text{route}}+T_{\text{cancel}}+T_{\text{work}}+T_{\text{close}}+T_{\text{margin}}
\]

This is an **approximate worst-case budget**; some phases overlap. If `T_work` takes 2 minutes while the pod gets only 30 seconds of grace, **no config flag can guarantee every ACK reaches the broker in time**. You need idempotency, bounded work, or durable handoffs—and longer grace periods where permitted.

### Recommended Shutdown Sequence

```mermaid
flowchart TD
    S["Kubernetes rollout / SIGTERM"] --> G["Mark pod draining / do not accept new business"]
    G --> STOP["Stop target Rabbit listeners"]
    STOP --> WAIT{"In-flight commits / ACKs completed?"}
    WAIT -->|yes| CLOSE["Close channels + DB / Spring context"]
    WAIT -->|timeout| REQUEUE["Stop policy: close channel; unacked redeliver"]
    REQUEUE --> CLOSE
    CLOSE --> EXIT["Process exits before SIGKILL"]
```

**Readiness=false does not stop Rabbit listeners.** HTTP readiness merely stops Service/Ingress HTTP routing; `@RabbitListener`s continue pulling AMQP deliveries until the container actually stops. Conversely, stopping a listener does not require marking HTTP readiness=false if the HTTP API writes cleanly to a durable outbox.

### PreStop and Startup Races

A Kubernetes `preStop` hook can signal "draining" prior to SIGTERM, but:

- The hook **shares the termination grace budget**.
- Never use `sleep 30` as a substitute for graceful listener draining.
- Abnormal crashes/force kills skip preStop hooks.
- Always maintain **application-level graceful shutdown** alongside preStop.
- In readiness checks, distinguish operator-requested PAUSE from temporary rollout DRAIN.

### When the Spring Context Shuts Down

Spring-managed containers stop via `SmartLifecycle`. If you instantiate external lifecycle supervisors or unmanaged thread pools, ensure they shut down and join cleanly; never leave DB transactions running after the connection pool closes.

## 19. Manual ACK After Business Commit: The Safety Key During Stops

To keep STOP/START safe in an order-processing system, business handlers need:

1. Unique `eventId` and immutable payloads.
2. **Atomic** transaction updating business state and a `processed_events` table.
3. Listener calling `basicAck` only after the transaction commits.
4. When an ACK is lost on stop/reconnect, redelivery is a **business side-effect no-op**.
5. Dedicated bounded retry/backoff/quarantine policies on errors instead of hot infinite requeues.

### MANUAL Listener Example

```java
package example.messaging;

import com.rabbitmq.client.Channel;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

import java.io.IOException;

@Component
public final class ManagedOrderProjectionListener {
    private final IdempotentOrderStore store;

    public ManagedOrderProjectionListener(
            IdempotentOrderStore store) {
        this.store = store;
    }

    @RabbitListener(
            id = "orders-projection",
            queues = "${app.messaging.queue}",
            autoStartup = "false",
            ackMode = "MANUAL")
    public void handle(Message message, Channel channel)
            throws IOException {
        long tag = message.getMessageProperties().getDeliveryTag();
        String eventId = message.getMessageProperties().getMessageId();

        // Store must validate eventId, commit transaction, then return.
        // Duplicate eventIds with matching hash must no-op.
        store.applyCommitted(eventId, message.getBody());

        // ACK outside business try/catch:
        // ACK failure post-commit => outcome UNKNOWN, never blindly NACK.
        channel.basicAck(tag, false);
    }

    public interface IdempotentOrderStore {
        void applyCommitted(String eventId, byte[] body);
    }
}
```

**This snippet is not a complete production listener**: `IdempotentOrderStore` needs full implementation, schema validation, exception classification, and a proper container error handler. When `store` throws, the method has not ACKed; verify container manual-ACK error policies and RabbitMQ DLX routing. Never assume throwing in MANUAL mode automatically moves messages to a DLQ. This code illustrates the **post-commit happy path**, not bounded retries or poison-message handling.

### Why Shouldn't `basicAck` Sit Inside the DB `try/catch`?

Mistake:

```java
try {
    store.applyCommitted(eventId, body);
    channel.basicAck(tag, false);
} catch (Exception e) {
    channel.basicNack(tag, false, true);
}
```

If the DB committed and `basicAck` threw because the channel closed, the `catch` tries to call `basicNack` on an already-broken channel or triggers an unintended requeue loop, muddying the outcome. Instead **let redelivery + idempotency handle it** and log ACK UNKNOWN; never assume client callbacks can tell for certain whether the broker received the ACK.

### Manual ACK vs. `AcknowledgeMode.AUTO`

| Mode | Who Sends ACK? | When Listener Finishes |
| --- | --- | --- |
| `AUTO` (Spring listener) | Container | Method succeeds → ACK; throws → error/requeue policy |
| `MANUAL` | Listener / application | Must explicitly ACK/NACK with the right delivery tag |
| `NONE` | AMQP auto-ack | Broker treats delivery as processed on dispatch; easy to lose work on crash |

Spring's `AcknowledgeMode.AUTO` is **not** AMQP 0-9-1 `autoAck=true`. For many synchronous use cases, AUTO with transactional handlers **works well**, provided transactions commit before method return and error handlers are verified. For fire-and-forget async work, AUTO can ACK prematurely when the method returns early.

## 20. Poison Messages, DLXs, and the Risk of Pausing Masking Bugs

Suppose a consumer permanently fails on E42 due to an invalid schema:

- Calling `stop()` after the error stops new deliveries, yet **does not fix E42**.
- With `defaultRequeueRejected=true`, E42 requeues and loops again upon resume.
- Calling `basicNack(requeue=false)` **without a DLX** can drop E42 from the source queue.
- With a DLX whose routing fails or target is unavailable, dead-letter transfers can fail depending on queue type/strategy.
- On quorum queues, release-specific delivery limits or poison handling may dead-letter or drop after repeated attempts.

### Safer Pipeline

```mermaid
flowchart LR
    Q[("orders.events.main")] --> L["Listener / manual ACK"]
    L -->|success + COMMIT| ACK["basicAck"]
    L -->|transient failure| RETRY["Bounded retry / delayed strategy"]
    L -->|permanent failure| DLX["DLX -> failed queue"]
    RETRY --> Q
    DLX --> OPS["Alert + inspect + replay with same eventId"]
```

**Pausing is not a retry policy.** When pausing for a DB outage, define how in-flight messages will ACK, requeue, or quarantine—especially when `forceCloseChannel` triggers on timeout.

### Pause Duration and TTL

Queues keep applying TTL/expiration rules while consumers are stopped. If a planned pause lasts 2 hours while the queue max TTL is 30 minutes, messages can expire and move to the DLX or be dropped. Evaluate:

- Message TTL / queue TTL and dead-letter policies.
- Queue max-length/overflow and quorum delivery limits.
- Expected producer rate × pause duration → backlog count/bytes.
- Disk/memory alarms and replication headroom.
- Source outbox retention/replay or producer-side backpressure.

For example, 2,000 messages/s over a 10-minute pause accumulates up to **1.2 million new messages** if producers keep pace with no other consumers. That capacity must be budgeted—pausing is never free.

## 21. Scaling Concurrency Is Not a Substitute for Stop/Resume

SMLC exposes `concurrentConsumers`/`maxConcurrentConsumers`; DMLC exposes `consumersPerQueue`. Adjusting them **throttles consumption capacity**, which differs from `start/stop`.

| Goal | Appropriate Tool |
| --- | --- |
| Receive zero new deliveries after draining | `container.stop()` across the entire fleet |
| Reduce DB load while still consuming | Lower concurrency/prefetch or rate-limit workers |
| Pause processing while dependency is down | Desired state PAUSED + stop, with watchdog/backoff |
| Strict per-queue ordering | SAC/partitioning + sequence gates, not merely concurrency=1 per pod |
| Quickly yield exclusive/SAC consumer | Conditional `forceStop=true`, monitor redelivery |
| Finish processing prefetched work | Graceful stop + adequate timeout |

### Bounding In-Flight Work During Drain

With `prefetch=10`, `concurrency=4` per pod, and 6 pods:

\[
\operatorname{maxUnackedApprox}
\lesssim10\times4\times6=240
\]

If `max-concurrency=8`, the upper bound reaches around `10 × 8 × 6 = 480` deliveries. Actual counts depend on active consumers and queue traffic. Total drain time **is not a single message's latency**, especially when each consumer holds a chain of prefetched work.

### Can You Reduce Concurrency to Zero?

Do not assume `container.setConcurrentConsumers(0)` or `setConsumersPerQueue(0)` is a universally supported or reliable "pause" API across releases. Methods impose minimum bounds and update mechanics vary. For **complete pausing**, use documented `stop()/start()` and measure broker consumer counts rather than passing concurrency=0.

## 22. Readiness, Liveness, and Listener State

Applications often distinguish three health dimensions:

| State | Question | Do Not Infer |
| --- | --- | --- |
| **Process liveness** | Is the JVM/service alive and capable of recovering? | That a RabbitMQ outage should restart all pods |
| **HTTP/business readiness** | Should this pod receive new HTTP requests? | That consumers are definitely stopped or running |
| **Listener readiness** | Has the container started, does the broker have healthy consumers/queues, and can the DB commit? | That `container.isRunning()` alone suffices |

When pausing listeners for DB maintenance, you might report `readiness=OUT_OF_SERVICE` if HTTP requests depend on immediate consumer execution. Yet if HTTP APIs write reliably to a **durable transactional outbox**, you need not pull pods out of HTTP rotation merely because consumers are paused. That is a **business contract decision**.

### Sample Spring Boot Actuator Probe

```yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
      group:
        readiness:
          include: readinessState,ordersConsumerReadiness
  endpoints:
    web:
      exposure:
        include: health,info
```

To reference `ordersConsumerReadiness`, you must **define a `HealthIndicator` bean with that name**. Otherwise, the health group can fail at startup. Never include `rabbit` inside liveness probes across all pods and trigger restart storms during broker-wide outages.

### Sample Custom Indicator

```java
package example.messaging;

import org.springframework.boot.actuate.health.Health;
import org.springframework.boot.actuate.health.HealthIndicator;
import org.springframework.stereotype.Component;

@Component("ordersConsumerReadiness")
public final class OrdersConsumerReadiness
        implements HealthIndicator {
    private final ListenerLifecycleService lifecycle;

    public OrdersConsumerReadiness(ListenerLifecycleService lifecycle) {
        this.lifecycle = lifecycle;
    }

    @Override
    public Health health() {
        boolean running = lifecycle.isRunning("orders-projection");
        if (!running) {
            return Health.outOfService()
                    .withDetail("listener", "orders-projection")
                    .withDetail("status", "not-running")
                    .build();
        }
        // Local signal only: final health requires broker/DB checks.
        return Health.up()
                .withDetail("listener", "orders-projection")
                .build();
    }
}
```

**This is a minimal example.** When the broker is down, `container.isRunning()==true` can still appear during recovery; add broker consumer counts, DB/inbox checks, or heartbeat metrics where contracts require. Never expose credentials or raw queue payloads in health details, and restrict public access to detailed health endpoints.

### The "Intentionally Paused" State

Do not page on-call engineers for an intentionally paused listener as an unplanned outage. Monitoring should distinguish:

```text
desiredState = PAUSED, actualState = STOPPED
  => planned state; monitor backlog and time budget.

desiredState = RUNNING, actualState = STOPPED
  => alert/restart or investigate broker.

desiredState = RUNNING, actualState = RUNNING, activeConsumers = 0
  => container lifecycle is up, yet AMQP subscription failed.
```

Across multi-pod consumers, one pod's health never proves the whole fleet has enough capacity.

## 23. Observing Listener Lifecycle and Queue Backlog

| Signal | Source | Question |
| --- | --- | --- |
| Registered listener IDs | `RabbitListenerEndpointRegistry` | Which annotation endpoints exist? |
| `isAutoStartup`, `isRunning` | Container API | What are the start policy and lifecycle state? |
| Desired state/version | Control plane / database | Do operators want it running or paused? |
| Active consumer count | RabbitMQ Management/CLI | Does the broker still see live consumers on the queue? |
| Consumer tags/channels | RabbitMQ CLI | Were subscriptions canceled on stop? |
| `messages_ready` | Broker queue | Is the undelivered backlog growing? |
| `messages_unacknowledged` | Broker queue | Is in-flight work still held? |
| Redelivery/requeue rate | Broker + app metrics | Did stop/restart trigger duplicate deliveries? |
| Business commit rate | App/DB | How fast are events actually completing? |
| Oldest pending age | DB/outbox or event timestamp | Is pause duration threatening SLOs or TTLs? |
| DLQ depth/oldest age | RabbitMQ | Are poison messages piling up? |
| Stop duration, timeout count | App lifecycle supervisor | Do graceful stops finish within grace limits? |
| Listener start/recovery attempts | App logs/metrics | Is there a retry storm or missing queue? |
| Processing p95/p99 | Micrometer/Observation | How long must shutdown wait for in-flight work? |

### RabbitMQ CLI — Read-Only in Authorized Environments

```bash
# Read consumers/ready/unacked for queues in a vhost.
rabbitmqctl list_queues -p /orders-staging \
  name consumers messages_ready messages_unacknowledged

# Inspect active consumer tags/channels when needed:
rabbitmqctl list_consumers -p /orders-staging

# Cluster-wide status during incidents:
rabbitmqctl cluster_status
```

Run these on authorized RabbitMQ nodes/vhosts using CLI syntax matching your release. For managed brokers or Kubernetes Operators, use the Management HTTP API or Prometheus exporter when CLI access isn't exposed; never grant broker admin privileges to application users just to read consumer counts.

### Sample Metrics and Alerts

```text
listener_desired_running{listener="orders-projection"} = 1
listener_actual_running{listener="orders-projection"}  = 0
=> alert if mismatched past threshold outside maintenance windows.

rabbitmq_queue_consumers{queue="orders.events.main"} = 0
queue_ready > 0
=> consumers stopped/unavailable; inspect rollout and desired state.

listener_stop_duration_seconds p99 > termination budget
=> raise grace period or lower prefetched work / optimize handler.
```

These are **illustrative application metric names**; do not assume RabbitMQ's Prometheus exporter ships these exact names. Across multi-pod fleets, keep label cardinality bounded across namespace/cluster/vhost labels and never confuse prod with staging.

## 24. `ListenerContainerIdleEvent` vs. Stop/Pause

Spring AMQP emits **`ListenerContainerIdleEvent`** when a container receives no deliveries over the configured `idleEventInterval`.

```java
import org.springframework.amqp.rabbit.listener.ListenerContainerIdleEvent;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
public final class OrderListenerIdleObserver {
    @EventListener
    public void idle(ListenerContainerIdleEvent event) {
        if ("orders-projection".equals(event.getListenerId())) {
            // Log/record minimal metrics; do NOT call stop directly
            // on the event/listener thread.
        }
    }
}
```

`idleEventInterval` measures **time with no delivered messages**, which does not always mean the queue is empty: a listener could have lost its subscription, the queue could be partitioned, or routing may not be reaching the queue. Nor does it mean the listener is paused.

### Factory Configured with Idle Event Interval

```java
@Bean
org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory
idleAwareListenerFactory(
    org.springframework.amqp.rabbit.connection.ConnectionFactory cf) {
    var factory =
        new org.springframework.amqp.rabbit.config
            .SimpleRabbitListenerContainerFactory();
    factory.setConnectionFactory(cf);
    factory.setIdleEventInterval(60_000L);
    return factory;
}
```

In production, never stop a listener merely because it was idle for 60 seconds: low-traffic applications are completely healthy. If implementing scale-to-zero or idle pausing, build a control plane ensuring initial messages arriving right after idle are never missed.

## 25. Race Conditions Under Rapid Stop/Start or Multiple Operators

### Common Races

| Scenario | Risk | Mitigation |
| --- | --- | --- |
| `start` arrives before `stop` callback finishes | Container/consumer churn, ambiguous state | Serialize per ID; await STOPPED |
| Operator A pauses, Operator B resumes | Later command breaks maintenance | Versioned desired state + approvals/audit |
| Pod restarts while fleet is paused | `autoStartup=true` resumes consuming prematurely | Durable source-of-truth desired state + startup gate |
| Auto-restart supervisor sees stopped | Overrides intentional pause | Compare desired vs. actual rather than `isRunning` alone |
| Consumers for same queue on other pods | One pod stops yet queue keeps ACKing | Fleet-wide coordination |
| Active SAC pod stops | Active role shifts to another pod | Stop all contenders if pausing the whole queue |
| Grace timeout + channel close | Redelivery after business commit | `eventId` idempotency, replay audit |
| Multiple stop callbacks | Duplicate completion/audit status | Idempotent operation IDs / once semantics |
| Queue deleted/redeclared between stop and resume | Start fails or consumes wrong topology | Topology validator and migration plan |

### Recommended Management State Machine

```mermaid
stateDiagram-v2
    [*] --> PAUSED: desired=PAUSED
    PAUSED --> STARTING: authorize resume
    STARTING --> RUNNING: consumers healthy
    STARTING --> DEGRADED: broker/queue not ready
    DEGRADED --> STARTING: bounded recovery
    RUNNING --> STOPPING: authorize pause/drain
    DEGRADED --> STOPPING: operator stop
    STOPPING --> PAUSED: stop callback + checks
    STOPPING --> STOP_FAILED: timeout/recovery needed
    STOP_FAILED --> STOPPING: investigate/retry
    RUNNING --> DEGRADED: connection lost / no consumers
```

This is an **application-built state machine**, not a built-in Spring AMQP enum or lifecycle status. `STARTING` and `STOPPING` require operation IDs, timestamps, and watchdogs; `DEGRADED` does not mean the container is stopped.

### When Do You Need Centralized Control?

- Multiple pods consume the same queue and require a **global pause**.
- Rolling upgrades or failovers restart instances asynchronously.
- Compliance or migration requires proving all consumers stopped accepting new work beforehand.
- Auditing requires knowing who halted and resumed business processing.

A `ConfigMap` or `desired_state` DB row can serve as the source of truth, yet **updating a ConfigMap does not automatically call `container.stop()` inside running JVMs**; a controller/reconciler must watch and apply changes. Alternatively, Kubernetes rollouts can achieve fleet-wide pauses, though rollout completion and broker consumers still require verification.

## 26. Single Active Consumer, Exclusive Consumers, and Ownership Handoff

**Single Active Consumer (SAC)** lets the broker select one active consumer among multiple consumers subscribed to the same queue. Stopping the active container:

1. Broker detects the old consumer canceled/disconnected.
2. A standby consumer can be promoted to active.
3. In-flight messages on the old consumer may finish ACKing or requeue/redeliver on shutdown.
4. Business side effects can overlap if the old handler is still committing while the new active consumer begins.

Therefore **SAC is not a distributed lock for DB/HTTP side effects**. Ownership handoffs still demand `eventId` idempotency and sometimes fencing tokens or sequence gates when two handlers might mutate the same aggregate.

### When Does `forceStop` Help?

When holding prefetched messages and needing fast handoff of the active role, `forceStop=true` stops after the current record and requeues unprocessed prefetched deliveries. Operators must accept **redeliveries**. Where strict ordering matters, low prefetch, sequential processing, and per-key sequence checks outweigh rapid failover.

### Exclusive Consumers

An exclusive consumer blocks other consumers from subscribing to the same queue. Stopping an exclusive container frees the subscription so another consumer can register if the exclusive lock drops. Do not confuse this with an **exclusive queue**, whose lifecycle is tied to the connection and is deleted when that connection closes. Stopping/starting on auto-delete/exclusive queues **can affect topology existence**, not just message flow.

## 27. Event-Driven Stop: Using a Supervisor Instead of Callback Threads

When a database circuit breaker turns unhealthy, a handler can request a pause without **waiting for stop on the processing thread itself**.

```java
package example.messaging;

import org.springframework.stereotype.Component;

import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

@Component
public final class ListenerPauseSupervisor
        implements org.springframework.beans.factory.DisposableBean {
    private final ListenerLifecycleService lifecycle;
    private final ExecutorService operations =
            Executors.newSingleThreadExecutor(r -> {
                Thread thread = new Thread(r, "listener-operations");
                thread.setDaemon(false);
                return thread;
            });

    public ListenerPauseSupervisor(ListenerLifecycleService lifecycle) {
        this.lifecycle = lifecycle;
    }

    public void requestPause(String id) {
        // Bounded orchestration: production must add coalescing,
        // auth/audit, dedup, and desired-state reconciliation.
        operations.submit(() ->
                lifecycle.stop(id).whenComplete((ok, error) -> {
                    if (error != null) {
                        System.err.println(
                            "Could not stop " + id + ": " + error);
                    }
                }));
    }

    @Override
    public void destroy() {
        operations.shutdown();
    }
}
```

This sketch **does not bound the internal work queue** of `newSingleThreadExecutor` (the default queue is unbounded); production code should **coalesce repeated stop requests and use a bounded executor**, executing start/stop commands sequentially per ID until callbacks finish. Never let untrusted event sources submit 10,000 pause requests per second.

**Shutdown warning:** `destroy()` runs as the context/bean tears down; if tasks remain queued or listeners are still processing, coordinate lifecycles explicitly rather than assuming `shutdown()` means all operations finished.

## 28. Integration Test: Start, Stop, and Redelivering Messages

To prove listener lifecycles actually work, a **unit test mocking the registry** is insufficient. Run at least one integration test against real RabbitMQ via Testcontainers or an isolated lab cluster.

### Test Dependencies

Use the Spring Boot AMQP 0-9-1 module matching your version (Boot 3.x typically `spring-boot-starter-amqp`, Boot 4.x the RabbitMQ starter per release docs), plus `spring-boot-starter-test` and Testcontainers RabbitMQ/JUnit. Never run tests against production brokers or real customer messages.

### Listener Fixture with `autoStartup=false`

```java
package example.messaging;

import org.springframework.amqp.rabbit.annotation.RabbitListener;

import java.util.concurrent.BlockingQueue;
import java.util.concurrent.LinkedBlockingQueue;

public final class LifecycleProbeListener {
    private final BlockingQueue<String> seen =
            new LinkedBlockingQueue<>();

    @RabbitListener(
            id = "lab-probe",
            queues = "lab.lifecycle.orders",
            autoStartup = "false")
    public void handle(String payload) {
        seen.add(payload);
    }

    public BlockingQueue<String> seen() {
        return seen;
    }
}
```

Use a single dedicated listener and fresh test queue; extra consumers on the same queue will steal deliveries and break assertions. This fixture uses basic String conversion to isolate lifecycle mechanics; production apps use MANUAL ACK and idempotent DB persistence as in Section 19.

### JUnit + Testcontainers

```java
package example.messaging;

import org.junit.jupiter.api.Test;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.rabbit.core.RabbitAdmin;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.amqp.rabbit.listener.MessageListenerContainer;
import org.springframework.amqp.rabbit.listener.RabbitListenerEndpointRegistry;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.RabbitMQContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

import static org.junit.jupiter.api.Assertions.*;

@Testcontainers
@SpringBootTest
@ActiveProfiles("test")
@Import(LifecycleContainerIT.Fixtures.class)
class LifecycleContainerIT {

    @Container
    static RabbitMQContainer broker =
            new RabbitMQContainer("rabbitmq:4.1-management");

    @DynamicPropertySource
    static void rabbit(DynamicPropertyRegistry registry) {
        registry.add("spring.rabbitmq.host", broker::getHost);
        registry.add("spring.rabbitmq.port", broker::getAmqpPort);
        registry.add("spring.rabbitmq.username",
                broker::getAdminUsername);
        registry.add("spring.rabbitmq.password",
                broker::getAdminPassword);
    }

    @TestConfiguration
    static class Fixtures {
        @Bean
        Queue lifecycleQueue() {
            return new Queue("lab.lifecycle.orders", true);
        }

        @Bean
        LifecycleProbeListener lifecycleProbeListener() {
            return new LifecycleProbeListener();
        }
    }

    @Autowired RabbitListenerEndpointRegistry registry;
    @Autowired RabbitTemplate rabbitTemplate;
    @Autowired RabbitAdmin rabbitAdmin;
    @Autowired LifecycleProbeListener probe;

    @Test
    void stopThenStartKeepsQueuedMessages() throws Exception {
        rabbitAdmin.initialize(); // lab-only topology beans

        MessageListenerContainer listener =
                registry.getListenerContainer("lab-probe");
        assertNotNull(listener);
        assertFalse(listener.isRunning());

        rabbitTemplate.convertAndSend(
                "", "lab.lifecycle.orders", "E1");
        assertNull(probe.seen().poll(300, TimeUnit.MILLISECONDS));

        listener.start();
        assertEquals(
                "E1", probe.seen().poll(10, TimeUnit.SECONDS));

        CountDownLatch stopped = new CountDownLatch(1);
        listener.stop(stopped::countDown);
        assertTrue(stopped.await(15, TimeUnit.SECONDS));

        rabbitTemplate.convertAndSend(
                "", "lab.lifecycle.orders", "E2");
        assertNull(probe.seen().poll(300, TimeUnit.MILLISECONDS));

        listener.start();
        assertEquals(
                "E2", probe.seen().poll(10, TimeUnit.SECONDS));

        listener.stop();
    }
}
```

**Integration test limitations:** this synthetic test does not prove duplicate-free side effects since the handler pushes into an in-memory queue under Spring AUTO ACK. In CI:

- Ensure `spring.rabbitmq.addresses` is not overridden by external environment variables, or inject addresses from the container per policy.
- Only one test fixture should own `lab.lifecycle.orders` per container.
- Pin container image versions and compatible dependency versions.
- Ensure `@RabbitListener` processing is active (Spring Boot Rabbit AMQP auto-config or `@EnableRabbit` per setup).
- Wait for `stop(callback)`; calling plain `stop()` and immediately publishing can race.
- Where `0 active consumers` must be proven, query broker Management/CLI consumer counts after stopping.
- Bound timeouts so CI cannot hang indefinitely.

### Why Isn't a 300 ms Poll Alone Proof of Stop?

A consumer slowed by CPU or GC can also fail to deliver within 300 ms even when **still running**. Therefore "stop succeeded" must rely on **stop callback completion + broker consumer count + zero new side effects**, not merely `assertNull(poll(...))`. This test is a baseline; add topology and multi-pod tests before production rollouts.

## 29. Integration Test: Force Stop and Redelivery

Another test validates the at-least-once boundary:

1. Declare a durable queue in a lab broker, manual ACK listener, prefetch=5.
2. Publish 10 messages with unique `eventId`s and a ledger of source IDs.
3. Hold message E1 inside a test DB transaction using a latch while E2..E5 are prefetched by the broker.
4. Invoke `stop()` with `forceStop=true` from a supervisor thread.
5. Release E1 to commit/ACK; unprocessed prefetched messages are **requeued**.
6. Start a replacement consumer on the queue (same or different pod).
7. Reconcile E1..E10 as applied exactly once for **business effects**, even if physical deliveries exceed 10.
8. Verify RabbitMQ `messages_unacknowledged` returns to 0 and the queue was not purged.

**Never use `Thread.sleep` for critical test synchronization**: use `CountDownLatch`, barriers/signals, and explicit deadlines. Because requeue ordering depends on broker/consumer timing, never assert a **fixed delivery sequence** post-failover; assert event IDs and terminal business outcomes.

### Testing DB Commit Followed by Lost ACK

```text
E42 delivered, tag=7 on channel A
Consumer transaction commits processed_event(E42)
Channel A closes before ACK arrives
E42 redelivered on channel B, tag=1
Consumer sees E42 already committed => no-op
Consumer ACKs tag=1 on channel B

Business effect E42 = exactly one
Physical deliveries of E42 >= one (possibly two)
```

**Never attempt to ACK tag=7 on channel B.** AMQP delivery tags are scoped per channel; the idempotency key must be the producer/business `eventId`.

## 30. Testing Startup Gating, Readiness, and Multi-Pod Fleets

| Test | Setup | PASS Criteria |
| --- | --- | --- |
| `autoStartup=false` | App context starts, queue holds messages | Container registered yet zero active consumers created |
| Manual `start()` | DB/schema prerequisites ready | Consumers subscribe and process messages |
| Missing prerequisites | DB migration pending | Desired RUNNING does not make listener consume |
| Bad broker credentials | Invalid user/vhost in lab | Start creates no healthy consumers; proper alert emitted |
| Invalid listener ID | Registry lookup for non-existent ID | Controlled error; no unrelated listener stopped |
| Stop specific ID | Two listeners on different queues | Listener A stops, B continues running |
| Registry/group stop | Multiple listener IDs | Only specified scope affected |
| Stop timeout | Handler blocks past grace | Warning logged; unacked redelivers safely |
| Force stop SAC | Active + standby consumers | Clean handoff and idempotency; zero duplicate effects |
| K8s rolling restart | 2–3 pods sharing queue | Zero lost business obligations |
| Global pause | Desired PAUSED pushed to all pods | Broker consumers=0 in scope, in-flight commits finish |
| Auto-recovery | Broker connection drops/recovers | Desired RUNNING recovers per policy |
| Resume after maintenance | Migration finishes | Backlog drains, no poison loop, DB healthy |
| Restart while paused | New pod boots | Does not start consuming while control plane says PAUSED |

### Realistic Production-Like Staging Test

To prove fleet-wide pausing, single-pod tests are insufficient. Use an isolated staging cluster with **at least two pods**: the operator sets desired PAUSED, receives acknowledgements from every pod, confirms broker consumer count for the queue drops to **0** (excluding explicitly allowed other services), and checks queue backlog stays within retention/capacity budgets. Then restart a pod while PAUSED and confirm it **does not auto-start**. Finally resume and reconcile recovery and business IDs.

### Never Run Fault Injection in Production Just to Prove Theory

Simulate pod kills, broker outages, slow DBs, and lost quorums only in **authorized lab/staging environments** using synthetic data, rollback paths, and designated alert owners. Testing application start/stop does not require shutting down a live RabbitMQ cluster.

## 31. Runbook: Preparing to Pause Listeners Before Maintenance

Every production lifecycle command needs **clear scope**, an approver, telemetry, and exit criteria.

### Before Pausing

1. Confirm cluster, vhost, queue, listener ID, deployment/pod names, and maintenance goal.
2. Identify every consumer on that queue (are other services, pods, or batch jobs reading it?).
3. Measure `messages_ready`, `messages_unacknowledged`, consumer count, publish rate, and p95/p99 latency.
4. Check queue TTL, max-length, overflow, and DLX: can the backlog survive the pause duration?
5. Verify transactional idempotency, ACK UNKNOWN handling, and DB/HTTP timeouts.
6. Confirm the control plane persists desired state `PAUSED` and **will not auto-start on pod restart**.
7. Compute worst-case drain duration against Kubernetes termination grace.
8. Agree on backout/rollback: if maintenance runs long or migration fails, which compatible schema do we resume on?

### During the Pause

1. Transition desired state to `PAUSED` (with actor, reason, operation ID).
2. Dispatch command to each pod's supervisor.
3. Wait for stop completion callbacks; **never stop at logging "stop requested."**
4. Verify broker consumer count drops to target and in-flight work/ACKs settle.
5. Monitor queue depth/TTL and alerts throughout maintenance.
6. Never purge queues/DLQs or change queue types just to shrink backlogs.

### Resuming

1. Verify migration/DB schema readiness, credentials/TLS, and queue topology.
2. Transition desired state to `RUNNING` under a new operation ID/version.
3. Start listeners incrementally/canary if needed; avoid unleashing 100 pods at once onto a massive backlog.
4. Watch consumer count, DB pool, p99 commits, redeliveries, DLQs, and queue backlog age.
5. Reconcile source events against the processed-events ledger; never declare completion just because `ready=0`.

### Criteria for a Successful PAUSE

- Every pod in scope reports actual state STOPPED.
- Broker shows zero active consumers **within scope**.
- In-flight work has committed/ACKed or sits cleanly in a recovery ledger.
- Backlog did not expire/drop via TTL/overflow outside business policy.
- Resume succeeds and business completion returns to normal.

## 32. Runbook: Listener Fails to Start When Requested

| Symptom | Likely Cause | How to Verify |
| --- | --- | --- |
| `getListenerContainer(id)==null` | Wrong ID, unscanned annotation, or standalone `@Bean` | `getListenerContainerIds()`, component scan, factory config |
| `isRunning=false` after start | Startup exception, stopped container, desired PAUSED | Container logs and operation ID |
| `isRunning=true`, broker consumers=0 | Auth/connection/missing queue, ongoing recovery | Broker CLI, vhost/permissions/TLS, listener logs |
| `ACCESS_REFUSED` | Bad credentials/permissions/vhost | Secret rotation/ACL and queue read permissions |
| `NOT_FOUND - no queue` | Queue not provisioned or wrong vhost | IaC/topology check; never blindly auto-create |
| `PRECONDITION_FAILED` | Redeclaring queue with different type/durable/arguments | Proper migration; never drop/redeclare blindly |
| Broker down | Retry/recovery state | Heartbeat/network/cluster health |
| Quorum queue lacks majority | Nodes alive yet queue unavailable | Quorum member/leader status |
| Listener keeps auto-restarting | Supervisor desired state mismatch | Startup gate, reconciliation, config flags |
| Correct listener starts yet receives nothing | Empty queue or broken routing | Exchange/binding, producer confirms/returns |
| Consumer receives yet never ACKs | Missing manual ACK branch or hung DB | Unacked count, delivery tags, transaction/handler logs |

### Safe Actions

1. Never spam `registry.start()` hundreds of times to "wake up" the system.
2. Never relax credentials or SSL verification casually.
3. Verify dependencies and broker health before retrying with backoff.
4. When start fails on topology, fix provisioning first; never bypass by declaring another queue of the same name in a different vhost.
5. On lost quorum, restore quorum via release-specific RabbitMQ runbooks rather than force-resetting.
6. Emit `desiredState=RUNNING`, `actualState=DEGRADED` and alert so operators know this is **not an intentional pause**.

## 33. Runbook: Stop Hangs or Exceeds Deadline

### Symptoms

- `PAUSE` operation remains in `STOPPING` too long.
- `container.stop(callback)` has not fired its callback.
- `messages_unacknowledged` stays flat.
- In-flight DB transactions or HTTP calls are hung.
- K8s sends SIGKILL before application shutdown finishes.

### Ordered Investigation

1. Capture start/stop timestamps, consumer tags, thread dumps, and in-flight event IDs.
2. Verify configured `shutdownTimeout`, `forceStop`, `forceCloseChannel`, and Kubernetes grace period.
3. Measure handler DB transaction times, connection pool exhaustion, and downstream API timeouts.
4. Inspect prefetch and concurrency: how many messages did each consumer buffer?
5. Check whether unmanaged `CompletableFuture`/worker tasks outlived the container while callbacks returned prematurely.
6. If forced close triggers at deadline, log events with ACK UNKNOWN into reconciliation and anticipate redelivery.
7. Evaluate lowering prefetch, speeding up handlers, tuning timeouts, or adopting durable handoffs.
8. Never mark an operation PAUSED simply because Java's `stop()` returned; wait for callback/actual/consumer counts.

### Stop Timeout Does Not Equal Data Loss

When channels close, RabbitMQ normally **requeues and redelivers** unacked messages (if retained by queue policies). Thus tests may observe delivery counts rising. What matters is proving **zero duplicated business effects** and ensuring source events reach terminal states. By contrast, under `AcknowledgeMode.NONE`/AMQP autoack, the broker removes messages on dispatch, so abrupt shutdowns can drop in-flight work.

## 34. Runbook: Listener Still Consuming After "Pause"

### Common Causes

| Cause | How to Detect |
| --- | --- |
| Stopped only one pod | Broker shows consumers on other pods |
| Another application reads the same queue | Different consumer tags / connection names |
| Group missed some listener IDs | Compare registry IDs against group members |
| New pod booted with `autoStartup=true` | Startup logs / active profile config |
| Supervisor auto-resumed | Broken desired-state reconciliation |
| `isRunning=false` yet async worker still committing | Active DB transactions / worker queue |
| Standby SAC promoted | Broker SAC status / consumer tags |
| Operator called `stop` without awaiting callback | State still `STOPPING` |
| Stopped wrong `@Bean` container vs. registry | Bean identity / listener registry IDs |
| Queue has auto-delete/exclusive semantics | Reconnect creates/destroys topology |

**Never try to "firewall off the entire broker" to pause one listener**: that breaks unrelated apps' connections and spikes publisher UNKNOWN states. Target the exact container scope and verify across the fleet.

### Preventing Restart Storms During DB Outages

If handlers hit DB failures, every listener may retry/requeue rapidly. Instead:

- Transition desired state to PAUSED with a reason and bounded window.
- Stop and await target consumers; retain source messages in queues/outboxes per retention.
- Alert downstream DB owners and throttle publisher ingress if storage approaches limits.
- Once DB recovers, canary-start one listener before gradually scaling concurrency/replicas.
- Rely on idempotency for events committed just before connections stopped.

Never "pause" by making `@RabbitListener` immediately throw exceptions: containers can hot-requeue messages, overloading the broker and logs.

## 35. Operational KPIs to Measure

| KPI | How to Measure | Nuance to Separate |
| --- | --- | --- |
| **Pause request latency** | Request received → stop initiated | Distinct from total stop duration |
| **Listener stop duration** | Stop requested → callback completed | Depends on prefetched work and timeouts |
| **Consumer drain duration** | Stop requested → in-flight business commits/ACKs finished | Can differ from callback if async work is unmanaged |
| **Resume latency** | Start requested → broker consumer active | `isRunning()==true` does not prove healthy queue |
| **First business completion latency** | Start requested → transaction committed | Can lag due to DB/downstream warm-up |
| **Backlog growth while paused** | Ingress - effective consume rate | TTL/overflow can make `ready` drop misleadingly |
| **Redeliveries per restart** | Broker redelivered + event ID audit | Does not mean duplicate business effects |
| **Duplicate side effects** | DB/external idempotency ledger | Target is 0 |
| **Desired/actual mismatch age** | Control plane vs. pod & broker | Catches stuck starts/stops |
| **Graceful shutdown deadline breach** | SIGTERM → callback/exit vs. grace | Can trigger channel closes and requeues |

### Estimating Backlog Growth During a Pause

With production rate `λ` events/s and zero consumer throughput over duration `t`:

\[
\operatorname{newReadyMessages}\approx \lambda t
\]

Example: 1,500 messages/s over a 15-minute pause:

\[
1\,500\times(15\times60)=1\,350\,000\ \text{messages}
\]

This estimate assumes **no other consumers, no TTL/overflow, and steady publish rate**. With 2 KiB average payload, that is ~2.57 GiB of logical data (excluding indexes/replication/overhead); replicated quorum queues multiply storage and replication traffic. Long pauses therefore require a **queue/disk/retention budget** and sometimes publisher rate limiting.

### Alert on Intent, Not Metrics Alone

```text
IF desired=PAUSED AND actual=STOPPED:
    page? No — planned, monitor backlog and time budget.

IF desired=RUNNING AND actual=STOPPED > threshold:
    alert — unexpected lack of consumption.

IF desired=PAUSED AND broker activeConsumers>0 after deadline:
    alert — incomplete fleet-wide pause.

IF outbox/queue oldest age > business SLA:
    alert even if pause was intentional.
```

## 36. Hands-On Lab Suite: Controlling and Verifying Listener Lifecycles

**Environment:** isolated lab RabbitMQ or Testcontainers, synthetic vhost/queues, a Spring Boot app with `@RabbitListener`, and at least one listener with `autoStartup=false`. Never expose experimental management APIs to the public Internet. Perform fault injection/pod kills only in authorized environments with recovery plans.

### Lab A — Inspecting Registry and IDs

1. Define two listeners `orders-projection` and `orders-notification` with explicit IDs.
2. Inject `RabbitListenerEndpointRegistry` and print `getListenerContainerIds()`.
3. Inspect `getListenerContainer(id)`, `isRunning()`, `isAutoStartup()`, and broker consumer counts.
4. Test looking up a non-existent ID and handle `null` cleanly with a controlled error.
5. **PASS:** distinguish annotation endpoint IDs from broker consumer tags and queue names.

### Lab B — Global `auto-startup=false`

1. Set `spring.rabbitmq.listener.simple.auto-startup=false` in `application-test.yml`.
2. Boot the app and publish synthetic events to a durable queue.
3. Verify the listener is registered without consuming automatically.
4. Call container `start()` and wait for processing/ACKs.
5. **PASS:** messages stay safely queued until started.

### Lab C — Per-Listener `autoStartup` Override

1. Global factory `autoStartup=true`.
2. Listener A sets `autoStartup="false"`, B uses default.
3. Boot the app and log A/B states and broker consumers.
4. Start A only when the test prerequisite returns true.
5. **PASS:** A does not auto-consume while B consumes as permitted.

### Lab D — Startup Blocked by Pending DB Migration

1. Mock an unready schema via `ConsumerPrerequisites`.
2. Trigger `ApplicationReadyEvent` in a test or boot with it.
3. Verify desired START / actual STOPPED or waiting state with zero consumed events.
4. Flip schema to ready and let a backoff supervisor start the listener.
5. **PASS:** zero reliance on `Thread.sleep` to guess migration time.

### Lab E — Stop One ID Without Disrupting Others

1. Two listeners on two independent queues.
2. Call `lifecycle.stop("orders-projection")` and await the callback.
3. Publish to both queues.
4. Verify notification listener B keeps processing while projection A stays idle.
5. Resume A and reconcile both event sets.
6. **PASS:** never use `registry.stop()` when only one consumer needs stopping.

### Lab F — Group Stop

1. Assign `group="ordersListeners"` to two listeners.
2. Inject the `Collection<MessageListenerContainer>` group.
3. Start and stop the group with callback and consumer-count verification.
4. Verify a listener outside the group remains unaffected.
5. **PASS:** explain why group scope applies only per JVM.

### Lab G — Manually Declared `@Bean` Container

1. Define `@Bean SimpleMessageListenerContainer` with `setAutoStartup(false)`.
2. Look up `ApplicationContext.getBean("invoiceListenerContainer")`.
3. Verify the annotation registry IDs do not include that bean container.
4. Start/stop the bean directly and observe the broker.
5. **PASS:** never confuse managing a `@Bean` container with the registry.

### Lab H — Graceful Stop with `prefetch=5`

1. Publish 10 synthetic events gated by a processing latch.
2. Start a MANUAL ACK consumer with prefetch 5.
3. Call `stop(callback)` while one message is running and others are prefetched.
4. Release the handler to commit, await callback, and record applied business IDs.
5. **PASS:** no new deliveries after stop completes; in-flight work settles cleanly per policy.

### Lab I — `forceStop=true` and Requeue

1. Enable `setForceStop(true)` on a lab container.
2. Have one message processing and several prefetched unprocessed.
3. Stop the container and let the active message finish.
4. Start a standby consumer and observe unprocessed prefetched messages requeue/redeliver.
5. **PASS:** zero duplicate business side effects; understand contrast with default drain.

### Lab J — Stop Timeout and Channel Close

1. Use a manual ACK listener with a synthetic transaction slower than `shutdownTimeout`.
2. Enable `forceCloseChannel=true` in the test environment.
3. Trigger stop and log unacked/requeue/timeout behavior.
4. Start another consumer and handle redeliveries idempotently by event ID.
5. **PASS:** never assume an ACK arrived once a channel forcibly closes.

### Lab K — Lost ACK After DB Commit

1. Consumer writes processed-event record and business effect in one transaction.
2. Immediately after commit, close the connection/channel before or during ACK.
3. Let the event redeliver and verify matching unique ID and payload hash.
4. ACK the new delivery without repeating side effects.
5. **PASS:** business effect count per event is 1 even when delivery count > 1.

### Lab L — AUTO, MANUAL, and NONE ACK

1. Run three separate lab factories/queues.
2. Send one event to each queue.
3. Simulate handler exceptions/process crashes in each mode.
4. Inspect broker redelivery/ACK/DLX behavior alongside error handlers.
5. **PASS:** distinguish Spring AUTO from AMQP autoack/NONE; never use NONE for critical data.

### Lab M — Stopping from Idle Event Without Blocking Consumer Threads

1. Configure `idleEventInterval` and listen for `ListenerContainerIdleEvent`.
2. From the event listener, only dispatch pause requests to a supervisor executor.
3. Confirm stop callback completes with zero deadlocks/timeouts on callback threads.
4. **PASS:** idle events reflect delivery inactivity, not proof of an empty queue.

### Lab N — Back-to-Back Start and Stop Commands

1. Start listener and hold a handler for 2–5 seconds via latch.
2. Issue `pause` followed immediately by `resume`.
3. Controller must reject or queue resume until STOPPED, never executing concurrently.
4. Log operation IDs and desired/actual timelines.
5. **PASS:** no uncontrolled STOPPING→RUNNING transition.

### Lab O — Fleet-Wide Pause Across Two Pods

1. Deploy two pods consuming the same synthetic queue.
2. Push desired `PAUSED` to both and await stop completion from each.
3. Confirm RabbitMQ queue consumers drop to 0 (no other services consuming).
4. Publish more synthetic events and watch backlog grow.
5. Resume each pod and verify terminal business IDs match source events.
6. **PASS:** true global pause across the fleet, not just whichever pod handled the REST call.

### Lab P — New Pod Booting Does Not Break Pause

1. Keep control plane desired state at PAUSED.
2. Scale deployment from 2 to 3 pods or restart a pod.
3. Ensure the startup gate reads desired state before starting listeners.
4. Confirm the broker sees zero new consumers from the newly booted pod.
5. **PASS:** auto-startup never violates a maintenance window.

### Lab Q — Single Active Consumer Handoff

1. Create an SAC queue with proper broker policy/arguments in the lab.
2. Start two consumer containers and observe active vs. standby.
3. Stop the active container with `forceStop=true`.
4. Observe standby promotion and potential redeliveries.
5. **PASS:** never treat SAC as a mutex for side effects; enforce dedup/ordering guards.

### Lab R — Quorum Queue Losing Majority

1. Use a 3-node lab RabbitMQ cluster and a synthetic quorum queue.
2. Stop one node per lab runbook and watch queue/consumer recovery.
3. Observe that listeners can still report `isRunning()` while the queue is unavailable/recovering.
4. Restore quorum and confirm consumers re-register and drain backlog.
5. **PASS:** never treat `isRunning=true` as proof of quorum health.

### Lab S — Rolling Deployment on Kubernetes

1. Deploy multiple pods with durable queues, synthetic producer, and DB ledger.
2. Align `terminationGracePeriodSeconds`, Spring lifecycle timeout, and container `shutdownTimeout`.
3. Roll pods one by one and record SIGTERM, stop callbacks, and broker consumer/connection churn.
4. Reconcile events and side effects post-rollout.
5. **PASS:** zero lost business obligations; redeliveries possible yet zero duplicate effects.

### Lab T — TTL/Overflow During Prolonged Maintenance

1. Create a synthetic queue with TTL/overflow policy and DLX in the lab.
2. Pause all consumers long enough to trigger backlog expiration/overflow.
3. Observe ready counts, expired/dead-lettered counts, disk usage, and DLQ.
4. Resume and reconcile source event IDs against business and DLQ outcomes.
5. **PASS:** never assume "pause holds messages forever" when broker retention says otherwise.

### Lab U — Poison Message + Circuit Breaker Pause

1. Inject one schema-invalid event and one valid batch.
2. Enforce permanent errors → DLQ, transient DB failures → bounded retry/pause.
3. Confirm zero hot requeue loops.
4. Resume when DB recovers and process valid events.
5. **PASS:** never use `stop()` as a replacement for DLX/retry classification.

### Lab V — Authenticated and Audited Management Endpoint

1. Build a test-only management API requiring an operator role/scope.
2. Verify anonymous requests → 401, unauthorized users → 403.
3. Authorized user sends pause with reason/operation ID; API returns 202 on acceptance.
4. Poll status until STOPPED, logging audit trails and broker consumer counts.
5. **PASS:** non-public endpoint; never report "completed" before stop actually finishes.

### Lab W — Readiness Separate from Listener State

1. App exposes an HTTP API writing a durable outbox alongside a projection consumer.
2. Pause the consumer while allowing HTTP requests to continue committing outbox rows.
3. Test readiness policies both coupled to and decoupled from consumer state.
4. Evaluate business SLOs; never tie Kubernetes liveness to RabbitMQ availability.
5. **PASS:** readiness accurately reflects the application's service contract.

### Lab X — Assembling a Complete Runbook

Produce a test runbook covering: `listenerId`, deployment/cluster/vhost, desired/actual states, event IDs, prefetch/concurrency, stop duration, redeliveries, DLQ, backlog age, timeouts, approver, and rollback. Execute a pause/resume cycle across at least two pods, confirm broker consumer counts match, and reconcile the business ledger.

**PASS:** another team can repeat the procedure **without stopping the RabbitMQ broker or deleting queues**, clearly separating "command accepted" from "listeners actually stopped."

## 37. Start/Pause/Stop Result Report Template

```text
RUN_ID:                   <uuid>
SPRING_BOOT_VERSION:      <exact major.minor.patch>
SPRING_AMQP_VERSION:      <exact major.minor.patch>
RABBITMQ_VERSION:         <exact broker release>
CLUSTER / VHOST:          lab / /orders-lab
QUEUE:                    orders.events.main
LISTENER_IDS:             [orders-projection, orders-notification]
CONTROL_SCOPE:            single-container | group | all-pods
CONTAINER_TYPE:           SMLC
DESIRED_STATE_BEFORE:     RUNNING
DESIRED_STATE_AFTER:      PAUSED
AUTOSTARTUP_POLICY:       false
PREFETCH / CONCURRENCY:   5 / 2 per pod
POD_COUNT:                3
FORCE_STOP:               false
SHUTDOWN_TIMEOUT_MS:      30000
STOP_REQUESTED_AT:        <timestamp>
STOP_COMPLETED_AT:        <timestamp>
BROKER_CONSUMERS_BEFORE:  <measured>
BROKER_CONSUMERS_AFTER:   <measured>
UNACKED_AFTER_STOP:       <measured>
SOURCE_EVENT_IDS:         <measured>
BUSINESS_APPLIED_IDS:     <measured>
REDELIVERY_COUNT:         <measured>
DUPLICATE_EFFECTS:        <measured>
QUEUED_BACKLOG:           <measured>
TTL/OVERFLOW_SAFE:        yes | no | unknown
RESUME_COMPLETED_AT:      <timestamp>
RESULT:                   PASS | FAIL | INCONCLUSIVE
EVIDENCE:                 <logs, DB, broker metrics, operation IDs>
```

Values above are a **measurement template**, not data from an actual run. A run earns PASS only when source/outcome events reconcile, the target listener scope actually stopped, data safety held, and recovery met SLOs. If you cannot verify whether consumers exist on other pods, record **INCONCLUSIVE** instead of guessing the whole queue paused.

## 38. Self-Check Questions

1. Is `@RabbitListener` itself a listener container, or does it declare a listener endpoint?
2. Why doesn't Spring AMQP require writing manual `basicConsume` loops for every listener method?
3. Is `RabbitListenerContainerFactory` an actively running listener container?
4. Which kind of containers does `RabbitListenerEndpointRegistry` manage?
5. Why should `@RabbitListener(id="orders-projection")` use an explicit ID rather than relying on Spring auto-generation?
6. How do a listener ID and a broker consumer tag differ?
7. If `getListenerContainer(id)` returns `null`, does that mean the RabbitMQ broker is down?
8. Does a `@Bean SimpleMessageListenerContainer` automatically appear in the registry like an annotated listener?
9. Does `spring.rabbitmq.listener.simple.auto-startup=false` apply to `DirectRabbitListenerContainerFactory`?
10. Does `@RabbitListener(autoStartup="false")` accept a Java boolean `false` or a String?
11. Where does `@RabbitListener(autoStartup="${app.listeners.orders.enabled:false}")` resolve its value from?
12. When a container is registered with `autoStartup=false`, can the queue still hold published messages?
13. How does `SmartLifecycle` sequence start and stop operations by phase?
14. Does a lower phase start earlier or later; does it stop earlier or later?
15. Why shouldn't you use `@PostConstruct` to directly invoke `listener.start()` on all listeners?
16. Can `ApplicationReadyEvent` replace DB/schema prerequisite checks?
17. When a prerequisite returns false on the initial check, what mechanism allows starting later?
18. How does `registry.start()` differ from `registry.getListenerContainer(id).start()`?
19. Does `registry.stop()` stop every consumer across the entire RabbitMQ cluster?
20. What scope does `group` on `@RabbitListener` coordinate?
21. Does stopping one pod in a four-pod deployment pause the whole queue?
22. Why must you verify broker consumer counts after `stop(callback)`?
23. Does `isRunning()==true` prove an active consumer exists on the broker?
24. If `desired=PAUSED` and a supervisor sees `isRunning()==false`, should it call start?
25. Why must pause commands persist desired state durably across pod restarts?
26. Which Spring AMQP API implements "pause" in this runbook?
27. Should you copy Spring Kafka's `container.pause()/resume()` into Spring RabbitMQ?
28. Does stopping a container automatically pause publishers or stop messages from entering the queue?
29. What does default `stop()` do with prefetched messages?
30. Why doesn't `stop()` mean every unacked message has already been ACKed?
31. How does `forceStop=true` alter handling of prefetched messages?
32. Why can `forceStop` be helpful with Single Active Consumer?
33. Does `forceStop` automatically roll back the DB transaction of the currently executing record?
34. How does `shutdownTimeout` differ from `spring.rabbitmq.connection-timeout`?
35. If `shutdownTimeout` expires and `forceCloseChannel=true`, what can the broker do with unacked deliveries?
36. Why can a message redeliver after the consumer already committed to the DB?
37. In MANUAL ACK, should `basicAck` run before or after the DB commit?
38. Why shouldn't `basicAck` sit inside the DB `try/catch` paired with `basicNack` if ACK fails?
39. Is Spring's `AcknowledgeMode.AUTO` equivalent to AMQP `autoAck=true`?
40. How is `AcknowledgeMode.NONE` dangerous for critical messages on app crashes?
41. Why is a processed-event ledger with a unique `eventId` required?
42. What problem can calling stop on a consumer callback thread cause?
43. Does `ListenerContainerIdleEvent` prove a queue has zero messages?
44. Should an idle event handler call `stop()` directly on the event thread or hand off to a supervisor?
45. How do SMLC and DMLC differ in concurrency and dispatching?
46. Is `spring.rabbitmq.listener.direct.consumers-per-queue` the same as `simple.max-concurrency`?
47. With prefetch=10, concurrency=4, and 6 pods, roughly how many unacked deliveries can exist?
48. Even if setting concurrency to 0 were permitted in a release, should it replace `stop()` as a general rule?
49. Does Kubernetes `readiness=false` automatically stop `@RabbitListener`s?
50. Does `server.shutdown=graceful` guarantee Spring AMQP listeners finished draining?
51. Which timeouts must `spring.lifecycle.timeout-per-shutdown-phase` be balanced against?
52. Why must `terminationGracePeriodSeconds` exceed worst-case commit/ACK time?
53. Can a `preStop sleep` replace container stop procedures?
54. During a RabbitMQ outage, why shouldn't every pod's liveness probe depend on rabbit health?
55. Does SAC having one active consumer act as a distributed lock for external payment side effects?
56. When the active SAC stops, can a standby consumer take over even if an operator wanted a "pause"?
57. Why does an operator API require an ID allowlist, auth, auditing, and operation IDs?
58. Once an API returns 202 Accepted for pause, is it safe to start the DB migration immediately?
59. If operator A sends pause and B sends resume, how should the race be resolved?
60. Does a STOPPED container guarantee async tasks spawned by the handler have completed?
61. What happens to message TTL/max-length during a long listener pause?
62. At 1,500 events/s paused for 15 minutes, roughly how many new events await processing?
63. Why can `messages_ready=0` occur while business work is still unfinished?
64. In Testcontainers start-stop-resume tests, why wait on stop callbacks instead of sleeping?
65. Is a single-pod integration test enough to prove global pause across a multi-pod fleet?
66. How does `getListenerContainerIds()` help catch annotation refactoring mistakes?
67. How does deleting/redeclaring a queue between pause and resume affect starting?
68. Does `defaultRequeueRejected=false` create a DLX/DLQ automatically?
69. When consumers hit transient DB errors, why is throwing/hot-requeuing a poor retry policy?
70. When should a runbook conclude **INCONCLUSIVE** instead of PASS?

## 39. Official References

- [Spring AMQP — Container Management](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/container-management.html): registry, lookup by ID, group management, default stop semantics, and `forceStop`.
- [Spring AMQP — Message Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): `autoStartup`, `phase`, `shutdownTimeout`, `forceCloseChannel`, `forceStop`, prefetch, concurrency, and recovery.
- [Spring AMQP — Asynchronous Consumer / Message Listener Container](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): SMLC/DMLC, connections, channels, and async consumer lifecycles.
- [Spring AMQP — Enabling Annotation-Driven Listeners](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/enable.html): `@RabbitListener.id`, `autoStartup`, `ackMode`, `concurrency`, and container factories.
- [Spring AMQP — Choosing a Container](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/choose-container.html): trade-offs between `SimpleMessageListenerContainer` and `DirectMessageListenerContainer`.
- [Spring AMQP — Using Container Factories](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/using-container-factories.html): container factories, programmatic endpoints, and standalone containers.
- [Spring AMQP — Detecting Idle Asynchronous Consumers](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/idle-containers.html): `ListenerContainerIdleEvent`, `idleEventInterval`, and why not to stop on the listener thread.
- [Spring AMQP — Asynchronous Listener Return Types](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-returns.html): async listener completion/ACK semantics, avoiding fire-and-forget.
- [Spring AMQP — Listener Concurrency](https://docs.spring.io/spring-amqp/reference/amqp/listener-concurrency.html): SMLC adaptive concurrency vs. DMLC `consumersPerQueue`.
- [Spring AMQP — RabbitTemplate and Message Consumers](https://docs.spring.io/spring-amqp/reference/amqp/template.html): AMQP client and sending/receiving contexts.
- [Spring Boot — AMQP Support](https://docs.spring.io/spring-boot/reference/messaging/amqp.html): Boot listener auto-configuration, `RabbitListenerContainerFactory`, and properties.
- [Spring Boot — Common Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/): `spring.rabbitmq.listener.simple.auto-startup`, `direct.auto-startup`, prefetch/concurrency.
- [Spring Boot — Graceful Shutdown](https://docs.spring.io/spring-boot/reference/web/graceful-shutdown.html): `server.shutdown` and `spring.lifecycle.timeout-per-shutdown-phase`.
- [Spring Boot — Kubernetes Probes](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html#actuator.endpoints.kubernetes-probes): liveness/readiness and business-specific health.
- [Spring Framework — SmartLifecycle API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/context/SmartLifecycle.html): auto startup, phase order, `stop(Runnable)`.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): delivery tag scope, ACK/NACK, redelivery, and channel close.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): consumer registration, cancel, priorities, and single active consumers.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): durable/exclusive/auto-delete queues, queue lifecycle, ready/unacked.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): availability, membership, delivery limit, dead-lettering.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): TTL/poison/retry routes and dead-letter risks.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): consumers, ready/unacked, alerts, Management/Prometheus.
- [Testcontainers — RabbitMQ Module](https://java.testcontainers.org/modules/rabbitmq/): ephemeral RabbitMQ containers for integration tests.

These references may evolve across Spring AMQP and Spring Boot releases. When copying examples, pin exact dependency versions and **verify real APIs** before deployment. This lesson explains Spring AMQP **AMQP 0-9-1 container lifecycles**; do not assume Kafka, Streams, or AMQP 1.0 APIs carry over unchanged.

## 40. Takeaway

**A listener container is the lifecycle unit managing RabbitMQ message consumption in Spring AMQP.** `@RabbitListener` declares endpoints, `RabbitListenerContainerFactory` builds containers, `RabbitListenerEndpointRegistry` looks up containers by `id`, and `SmartLifecycle` governs auto-startup, phase order, and start/stop. For conditional startup, set `autoStartup=false` on the appropriate factory/annotation and call `start()` once dependencies are genuinely ready.

**Safe consumption pausing typically uses `stop()` followed by `start()`**—never sleeping in handlers, setting concurrency to 0, or copying `pause()/resume()` from Spring Kafka. Default stopping processes prefetched messages; `forceStop=true` prioritizes handoff by requeuing unprocessed prefetched messages. `shutdownTimeout` and `forceCloseChannel` govern what happens when handlers cannot finish within shutdown windows. Even during a "graceful" stop, ACKs can be lost and messages redelivered.

**Business reliability lives at the DB commit → ACK boundary.** MANUAL ACK listeners must commit transactions/idempotent no-ops before ACKing the current delivery tag; when ACKs are lost, fresh consumers must safely absorb redeliveries. Never treat `isRunning()` as broker consumer health, never equate queue depth with pending business effects, and never confuse stopping one pod with pausing an entire fleet. TTL/overflow, DLX/retries, and backlog capacity keep operating while consumers are stopped.

**Production operations require coordination across desired state, scope, and evidence.** Expose pause/resume only through authenticated/audited control planes, serialize races between start and STOPPING, synchronize across pods, and monitor broker consumer counts, in-flight commits, and stop callbacks. During Kubernetes shutdowns, align Spring lifecycle timeouts, container drains, and SIGTERM grace periods; on resume, verify dependencies, ramp consumers incrementally, and reconcile event IDs.

Declare a listener lifecycle **safe** only after proving all four conditions: **the right scope stopped**, **no committed source work was lost beyond recovery**, **zero duplicate business side effects occurred**, and **resuming drained backlog within SLOs**. A returning `stop()` call or a lone `isRunning=false` metric is never sufficient proof on its own.

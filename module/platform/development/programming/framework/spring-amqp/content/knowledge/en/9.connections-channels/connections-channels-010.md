# ConnectionListener, ChannelListener, and Resource Close Events

While a **Spring AMQP** application is publishing events with `RabbitTemplate` or processing messages via `@RabbitListener`, RabbitMQ may proactively close a channel due to an invalid AMQP operation, close a connection because of a network outage, or temporarily block publishers due to resource shortages. These scenarios typically surface as publish errors, disconnected consumers, abnormal channel growth, or redelivered messages.

This lesson belongs to the **Connections and Channels** chapter of the **SPRING_AMQP** module. It focuses on Spring Rabbit's two callbacks—**`ConnectionListener`** and **`ChannelListener`**—how to register them with `CachingConnectionFactory`, what resource creation/closure events mean, and how to diagnose RabbitMQ incidents. This underpins exchange–queue–binding routing, delivery confirmations, retries, dead-lettering, transactions, and observability in reliable asynchronous systems.

## 1. Distinguishing Connections, Channels, and Listeners

RabbitMQ uses a **connection** (a TCP connection, typically TLS when security is enabled) to carry multiple AMQP 0-9-1 **channels**. A channel is a lighter logical link used for operations such as publish, `basic.consume`, `basic.ack`, `queue.declare`, and `exchange.declare`.

```mermaid
flowchart LR
    APP["Spring Boot application"] --> CF["CachingConnectionFactory"]
    CF --> CONN["TCP/AMQP connection"]
    CONN --> PUB["Publish channel"]
    CONN --> LISTENER["Consumer channel"]
    CONN --> ADMIN["Topology declare channel"]
    PUB --> RMQ[("RabbitMQ broker")]
    LISTENER --> RMQ
    ADMIN --> RMQ
    CF -. "ConnectionListener" .-> CEV["onCreate / onClose / onShutDown"]
    CF -. "ChannelListener" .-> HEV["onCreate / onShutDown"]
```

| Component | Scope | Example Activity | Events to Observe |
| --- | --- | --- | --- |
| `org.springframework.amqp.rabbit.connection.ConnectionFactory` | Manages how connections to the broker are opened | Supplies connections to `RabbitTemplate`, listener containers, and `RabbitAdmin` | Not a physical connection itself |
| `org.springframework.amqp.rabbit.connection.Connection` | Spring wrapper around a RabbitMQ connection | Holds AMQP channels, creates channels on demand | Create, close, shutdown |
| `com.rabbitmq.client.Channel` | Logical communication session on a connection | Publish, consume, ack, declare queues | Created, shutdown |
| `ConnectionListener` | Connection-level callback | Logs when broker connects / disconnects | `onCreate`, `onClose`, `onShutDown`, `onFailed` (version-dependent) |
| `ChannelListener` | Channel-level callback | Observes new channels, channels closed by broker | `onCreate`, `onShutDown` |

**One connection can hold multiple channels.** A `NOT_FOUND` error when declaring a queue with a wrong name usually causes RabbitMQ to close only the affected **channel**; it does not necessarily close the entire connection. Conversely, losing the connection invalidates all channels belonging to it; listener containers and the application must recover according to policy.

Do not confuse lifecycle callbacks with business callbacks:

- `ConnectionListener.onCreate` **does not mean** the publisher sent a message or a consumer processed successfully.
- `ChannelListener.onCreate` **does not mean** queues, exchanges, or bindings have finished declaring.
- `ChannelListener.onShutDown` **does not mean** messages were `nack`ed or dead-lettered; unacked deliveries, container config, and broker state still apply.
- Publisher confirms, consumer acknowledgements, and transactions are **separate mechanisms** that must be verified independently.

## 2. CachingConnectionFactory and Resource Lifecycles

In a Spring Boot application with `spring-boot-starter-amqp`, Spring Boot normally auto-configures **`CachingConnectionFactory`** when no alternative configuration is provided. In the common `CHANNEL` cache mode, the factory shares a connection proxy across the app and creates/retains channels on demand.

```text
RabbitTemplate.convertAndSend(...)
    -> borrow channel from CachingConnectionFactory
    -> execute publish on channel
    -> logically close channel / return to cache if still usable
    -> a subsequent publish can borrow that same channel again
```

Unlike creating a new physical channel on every call, reusing channels reduces AMQP channel setup overhead and broker load. Listener containers may hold channels for the duration a consumer is active, so borrow/return behavior differs from per-call `RabbitTemplate` sends.

### 2.1. Logical Close Differs from Physical Shutdown

| Phenomenon | What Actually Happens? | Does `ChannelListener` Necessarily Report Close? |
| --- | --- | --- |
| `RabbitTemplate` finishes a send | Framework returns valid channel to cache (logical close) | **No**: physical channel can stay open |
| Cache already has enough idle channels | Excess channel may be physically closed upon return | Shutdown notification may fire |
| Broker raises channel exception | Physical channel is closed | `onShutDown` may fire |
| Broker disconnects / network failure | Connection and active channels become invalid | Multiple shutdown callbacks may fire in sequence |
| Application shuts down cleanly | Factory/container closes resources | Normal close callbacks may fire |

Therefore, **do not subtract `onShutDown` count from `onCreate` count to compute currently open channels**. Caching, on-demand creation, asynchronous callback delivery, and shutdowns can skew naive counters. Use the RabbitMQ Management UI together with the factory's cache metrics to observe open connections/channels.

### 2.2. Channel Cache Size Does Not Inherently Cap Concurrent Channels

With `CachingConnectionFactory`, `channelCacheSize` defaults to **idle cache size**, not a ceiling on total channels allowed under load. Only if `channelCheckoutTimeout > 0` is configured does cache size become a limit on available channels per connection; when exhausted, threads wait until timeout and may receive `AmqpTimeoutException`.

Spring Boot configuration example (check property docs for your exact Boot version):

```yaml
spring:
  rabbitmq:
    cache:
      channel:
        size: 25
        checkout-timeout: 0s
```

This example illustrates **not limiting channels via checkout timeout**. If the system needs a hard channel cap, replace `checkout-timeout` with a positive wait duration and benchmark alongside concurrency/prefetch. Do not increase cache size just to mask channel leaks or hung consumers.

If the app uses `CacheMode.CONNECTION`, the factory can cache multiple connections and create/close callbacks will differ. That mode has limitations with `RabbitAdmin` topology auto-declaration; do not switch cache modes just to get more event logs. See [Spring AMQP – Connection and Resource Management](https://docs.spring.io/spring-amqp/reference/amqp/connections.html).

## 3. ConnectionListener: Observing Connection Lifecycle

The `ConnectionListener` interface resides in `org.springframework.amqp.rabbit.connection`. Core callbacks:

```java
public interface ConnectionListener {
    void onCreate(Connection connection);

    default void onClose(Connection connection) {}

    default void onShutDown(ShutdownSignalException signal) {}

    // Available in supported Spring AMQP lines, since 2.2.17.
    default void onFailed(Exception exception) {}
}
```

The snippet above **summarizes the API signatures for explanation**, not code to copy into your project; import the real interface from Spring AMQP. `Connection` here is **Spring's wrapper**, while `ShutdownSignalException` comes from `com.rabbitmq.client`.

| Callback | Timing / Purpose | Notes |
| --- | --- | --- |
| `onCreate(connection)` | When the factory creates a new connection | Can be called on initial RabbitMQ usage or on reconnect |
| `onClose(connection)` | When the connection closes via a factory-emitted lifecycle path | Not guaranteed to fire for every kind of disconnect |
| `onShutDown(signal)` | When RabbitMQ Java client reports connection shutdown | Distinguish app-initiated, broker, and network closes via signal info |
| `onFailed(exception)` | When a connection attempt fails | Useful for DNS, timeout, auth/vhost errors; do not assume every retry emits a separate event |

**Do not assume** every `onCreate` always has a matching `onClose`. Power loss, killed processes, network drops, or abrupt broker stops can prevent callbacks from running in neat order. When a connection is recreated, a new `onCreate` can fire; old channels must never be reused after a physical shutdown.

### 3.1. Reading ShutdownSignalException Properly

RabbitMQ Java client provides `ShutdownSignalException` with basic inspection methods:

- `isHardError()`: reflects whether the error scope is **connection** (`true`) or **channel** (`false`) as classified by the RabbitMQ Java client.
- `isInitiatedByApplication()`: indicates whether shutdown originated from the application side, helping avoid false alarms on normal stops.
- `getReason()`: may contain the AMQP reply method or shutdown reason for diagnostics, though log carefully because it may hold sensitive details or lengthy text.

Connection-level and channel-level signals can relate to the same incident; **do not mechanically sum** callback counts into the number of actual broker outages.

## 4. ChannelListener: Observing Channel Creation and Shutdown

`ChannelListener` resides in the same `org.springframework.amqp.rabbit.connection` package. Main signatures:

```java
public interface ChannelListener {
    void onCreate(com.rabbitmq.client.Channel channel, boolean transactional);

    default void onShutDown(ShutdownSignalException signal) {}
}
```

- `onCreate(channel, transactional)`: called when the factory creates a **new physical channel**. The `transactional` flag tells which kind of channel the factory is creating; **it does not mean a business transaction committed** and does not confirm a database transaction.
- `onShutDown(signal)`: runs when the underlying RabbitMQ channel closes for a client-observed reason; there is no `onClose(Channel)` callback for logical closes returning channels to the cache.
- `channel.getChannelNumber()`: returns the channel number on **that connection**, not a system-wide unique ID. Channel numbers can be reused after an old channel closes.

### When Does the Broker Proactively Close a Channel?

Common situations:

| Scenario | Typical Error Scope | Consequence |
| --- | --- | --- |
| `queueDeclarePassive("missing.queue")` for a non-existent queue | Channel-level, usually `404 NOT_FOUND` | Channel closes; a new channel is needed for subsequent operations |
| Re-declaring a queue with different `durable`, `arguments`, or type | Channel-level, `406 PRECONDITION_FAILED` | Old channel can no longer be used; topology must be fixed |
| Publishing to a non-existent exchange | Channel-level, usually `404 NOT_FOUND` | Publish fails; channel closes |
| `basicAck` with wrong delivery tag / double ack | Channel-level, can be `406 PRECONDITION_FAILED` | Acknowledgement logic bug that must be fixed |
| Broker stops, TCP connection drops | Connection-level | All channels on that connection become invalid |

Do not automatically retry publishing messages **indefinitely** just because `onShutDown` fired. For publish failures, use publisher confirms/returns, correlation IDs, and controlled retries; sometimes the producer cannot be sure whether the broker persisted the message before disconnecting, so retrying can create duplicates.

## 5. Registering Listeners on Spring Boot's Auto-Configured CachingConnectionFactory

In Spring Boot, **keep `CachingConnectionFactory` auto-configured** so you do not have to manually replicate host, port, credentials, TLS, publisher confirms, and listener container configuration. Merely declaring `@Bean ConnectionListener` or `@Bean ChannelListener` **should not be assumed to automatically register** them on the factory. The explicit approach is calling `addConnectionListener(...)` and `addChannelListener(...)` on the factory actually in use.

To capture events from the moment Spring creates the factory, the example below uses a `BeanPostProcessor` before bean initialization completes. The sample targets **Spring Boot on Java 17+** where `CachingConnectionFactory` is the active bean:

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.ShutdownSignalException;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.rabbit.connection.CachingConnectionFactory;
import org.springframework.amqp.rabbit.connection.ChannelListener;
import org.springframework.amqp.rabbit.connection.Connection;
import org.springframework.amqp.rabbit.connection.ConnectionListener;
import org.springframework.beans.BeansException;
import org.springframework.beans.factory.config.BeanPostProcessor;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class RabbitLifecycleLoggingConfiguration {
    private static final Logger log =
            LoggerFactory.getLogger(RabbitLifecycleLoggingConfiguration.class);

    @Bean
    public static BeanPostProcessor rabbitLifecycleLogging() {
        return new BeanPostProcessor() {
            @Override
            public Object postProcessBeforeInitialization(
                    Object bean, String beanName) throws BeansException {
                if (bean instanceof CachingConnectionFactory factory) {
                    factory.addConnectionListener(new ConnectionListener() {
                        @Override
                        public void onCreate(Connection connection) {
                            log.info("AMQP connection created, bean={}", beanName);
                        }

                        @Override
                        public void onClose(Connection connection) {
                            log.info("AMQP connection closed, bean={}", beanName);
                        }

                        @Override
                        public void onShutDown(ShutdownSignalException signal) {
                            log.warn(
                                    "AMQP connection shutdown, bean={}, hard={}, appInitiated={}",
                                    beanName, signal.isHardError(),
                                    signal.isInitiatedByApplication());
                        }

                        @Override
                        public void onFailed(Exception exception) {
                            log.warn("AMQP connection creation failed, bean={}, exceptionType={}",
                                    beanName, exception.getClass().getSimpleName());
                        }
                    });

                    factory.addChannelListener(new ChannelListener() {
                        @Override
                        public void onCreate(Channel channel, boolean transactional) {
                            log.debug("AMQP channel created, bean={}, channelNo={}, tx={}",
                                    beanName, channel.getChannelNumber(), transactional);
                        }

                        @Override
                        public void onShutDown(ShutdownSignalException signal) {
                            log.warn(
                                    "AMQP channel shutdown, bean={}, hard={}, appInitiated={}",
                                    beanName, signal.isHardError(),
                                    signal.isInitiatedByApplication());
                        }
                    });
                }
                return bean;
            }
        };
    }
}
```

**Technical design explanation:**

1. `BeanPostProcessor` registers callbacks **before** Spring finishes initializing the factory bean, reducing the risk of missing the first connection event. Declaring the `@Bean` method `static` lets Spring register the post-processor early enough.
2. Checking `bean instanceof CachingConnectionFactory` scopes registration to the sample factory type without creating a second factory or altering connection settings.
3. Registering via `add...` avoids wiping out listeners already attached by the framework, including listeners supporting `RabbitAdmin` auto-declaration.
4. At `INFO/WARN`, log only connection events and errors. Keep channel creation logs at `DEBUG` to avoid thousands of log lines under high throughput.
5. Logs contain `beanName`, shutdown flags, and channel number; **never log passwords, URIs with credentials, payloads, or raw `exception.getMessage()`** unless data-filtering policies are enforced.

If using a **very old Spring AMQP version before `ConnectionListener.onFailed` existed**, omit the `onFailed` override or upgrade dependencies alongside your Spring Boot version. If multiple factories exist (e.g., separate publisher connection, routing connection factory, multiple vhosts), each factory emits its own events; track which factory `RabbitTemplate` and listener containers actually use. This pattern is for observability, not a replacement for connection recovery configuration.

### 5.1. Direct Registration When Manually Configuring a Factory

If the application already creates a `CachingConnectionFactory` itself, you can register listeners before returning the bean:

```java
// Place inside your existing factory @Bean, after configuring credentials/TLS:
factory.addConnectionListener(connection -> {
    // Only log or increment a fast metric; do not block the callback thread.
});
factory.addChannelListener((channel, transactional) -> {
    // Record channel creation event.
});
```

This snippet illustrates **where to register**, not a complete `@Bean`; avoid creating a second factory just to add listeners when Spring Boot already supplies the shared factory.

## 6. Combining Blocked/Unblocked Events and Consumer Events

**Connection shutdown** events do not cover every RabbitMQ issue. When the broker runs low on RAM or disk, it can **block publishers** instead of closing the connection. Spring AMQP can publish:

- `ConnectionBlockedEvent`: broker blocked the connection due to a resource alarm or related cause.
- `ConnectionUnblockedEvent`: broker cleared the blocked state.
- `ListenerContainerConsumerFailedEvent`: listener container encountered a consumer failure, carrying `reason`, `fatal`, and throwable info.

Example observing Spring events (without low-level callbacks):

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionBlockedEvent;
import org.springframework.amqp.rabbit.connection.ConnectionUnblockedEvent;
import org.springframework.amqp.rabbit.listener.ListenerContainerConsumerFailedEvent;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
public class RabbitOperationalEvents {
    private static final Logger log =
            LoggerFactory.getLogger(RabbitOperationalEvents.class);

    @EventListener
    public void onBlocked(ConnectionBlockedEvent event) {
        log.warn("RabbitMQ connection blocked; check broker memory/disk alarms");
    }

    @EventListener
    public void onUnblocked(ConnectionUnblockedEvent event) {
        log.info("RabbitMQ connection unblocked");
    }

    @EventListener
    public void onConsumerFailed(ListenerContainerConsumerFailedEvent event) {
        log.warn("RabbitMQ consumer failure, fatal={}", event.isFatal());
    }
}
```

For broker resource alarms, verify root cause and status in the RabbitMQ Management UI/broker logs. One blocked connection can stall publishing while other connections and consumers are in different states. When isolation between publishers and consumers is needed, evaluate Spring AMQP's **separate publisher connection** option along with transaction constraints.

For consumer errors, events from the listener container are often more informative than a raw channel callback because they tell **which container is affected** and whether recovery is underway. Event class names and details can vary across Spring AMQP lines; verify APIs against your project's Spring Boot version.

## 7. Hands-on: Generating Events and Observing Lifecycles

### 7.1. Preparing a Broker and a Local Topology

The Spring Boot application needs the dependency:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

Example `application-local.yml` for a lab broker with a provisioned user/vhost:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: app_local
    password: local-demo-only
    virtual-host: orders_local
logging:
  level:
    # Enable DEBUG on the event-logging class when you want to see created channels.
    # Change the package name to match your project.
    com.example.rabbit.RabbitLifecycleLoggingConfiguration: DEBUG
```

Username, password, and vhost here are **local sample values**, not created automatically by Spring Boot. Verify connectivity first via RabbitMQ Management UI or `/actuator/health` if Actuator is present. In real systems, use a secret manager and TLS where needed.

Declare topology so `RabbitTemplate` and `@RabbitListener` have targets to exercise:

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class LifecycleProbeTopology {
    public static final String EXCHANGE = "lifecycle.probe.exchange";
    public static final String QUEUE = "lifecycle.probe.queue";

    @Bean
    DirectExchange lifecycleProbeExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue lifecycleProbeQueue() {
        return QueueBuilder.durable(QUEUE).build();
    }

    @Bean
    Binding lifecycleProbeBinding(Queue lifecycleProbeQueue,
                                  DirectExchange lifecycleProbeExchange) {
        return BindingBuilder.bind(lifecycleProbeQueue)
                .to(lifecycleProbeExchange).with("probe");
    }
}
```

Keep this topology in test/local environments only, or rename it so it does not collide with existing production resources. Spring's `RabbitAdmin` can auto-declare these beans once a connection is established and properly configured.

### 7.2. Creating Real Connections/Channels

Example `ApplicationRunner` for the `local` profile:

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Component;

@Component
@Profile("local")
public class LifecycleProbeRunner implements ApplicationRunner {
    private final RabbitTemplate template;

    public LifecycleProbeRunner(RabbitTemplate template) {
        this.template = template;
    }

    @Override
    public void run(ApplicationArguments args) {
        Integer channelNo =
                template.execute(channel -> channel.getChannelNumber());
        System.out.println("Borrowed AMQP channel no=" + channelNo);
        template.convertAndSend(
                LifecycleProbeTopology.EXCHANGE, "probe", "lifecycle-test");
    }
}
```

To test a consumer, add an independent listener:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Component;

@Component
@Profile("local")
public class LifecycleProbeConsumer {
    @RabbitListener(queues = LifecycleProbeTopology.QUEUE)
    public void consume(String message) {
        System.out.println("Received: " + message);
    }
}
```

Expectation: when the broker is ready, `onCreate` callbacks for connections/channels fire when physical resources are **actually** created. `RabbitAdmin` or the listener container may open the connection before the runner executes, so do not force callback ordering to match code ordering. Subsequent `template.execute` calls may borrow **an existing cached channel**, so no new `ChannelListener.onCreate` necessarily fires.

### 7.3. Triggering a Controlled Channel Error

In a **test environment**, try passive-declaring a queue that definitely does not exist:

```java
try {
    template.execute(channel -> {
        channel.queueDeclarePassive("missing.lifecycle.probe.queue");
        return null;
    });
} catch (org.springframework.amqp.AmqpException expected) {
    System.out.println("Expected missing queue/channel failure");
}
```

RabbitMQ typically returns `404 NOT_FOUND` and **closes the channel** that performed the declaration. `ChannelListener.onShutDown` can fire; the connection may remain open and subsequent publishes use another valid channel. Never run this experiment against production business queues and never leave startup test code enabled in production.

### 7.4. Triggering a Controlled Connection Error

On a test machine/container, temporarily stop RabbitMQ and observe lifecycle logs:

```bash
docker stop spring-amqp-local
```

If using a container with a different name, adjust the command. You may observe `ConnectionListener.onShutDown`, multiple `ChannelListener.onShutDown` events, and consumer failure events. Then restart it:

```bash
docker start spring-amqp-local
```

Observe the application re-establishing connections/channels and consumers via Spring AMQP's recovery mechanism. Callback arrival timing and counts depend on heartbeat, timeouts, container settings, and load. Do not measure recovery time assuming "a callback definitely arrives within 1 second".

In the demo, compare:

| Test | Observable Signs | Conclusion |
| --- | --- | --- |
| Successful send | Connection/channel created or taken from cache | AMQP link exists; does not yet prove publisher confirm |
| Multiple sends | Not necessarily creating a new channel each time | Channel cache is working |
| Passive-declare missing queue | Channel shutdown, likely 404 error | Channel-scoped error; connection can remain alive |
| Stop broker | Connection shutdown and consumer errors/recovery | Connection-scoped outage |
| Restart broker | New connection/channel created, consumer recovers | Connection-level recovery; does not yet prove zero message loss |

## 8. Limits of Using Lifecycle Callbacks for Recovery

`ConnectionListener` and `ChannelListener` primarily help **observe resource lifecycles**—they do not automatically solve message consistency. Spring AMQP has built-in connection and listener container recovery; normally you should not also enable RabbitMQ Java client's **automatic topology recovery** simultaneously, as the two mechanisms can overlap. `RabbitAdmin` can re-declare managed exchange/queue/binding beans when a new connection appears.

### 8.1. Do Not Perform Blocking Work Inside Callbacks

Callbacks may execute on sensitive RabbitMQ Java client threads, connection creation paths, or event dispatch threads. Avoid calling:

- `RabbitTemplate.convertAndSend(...)` from `onShutDown` to "report an error", especially when that very connection was just lost.
- Synchronous RPCs such as opening new channels, slow database/API calls, or global locks inside callbacks.
- `channel.close()`, `connection.close()`, or `factory.resetConnection()` as an automatic reflex to every event.

Those actions easily cause blocking, deadlocks, resource exhaustion, or reconnect loops. Callbacks should **record a fast metric/log, never throw exceptions, and never mutate business state**. If follow-up action is required, hand off to a dedicated orchestrator with backoff and idempotency, treating the event as a diagnostic signal.

### 8.2. A Recovered Connection Does Not Prove Messages Are Safe

When a connection drops:

1. Deliveries not yet acked by the consumer may be redelivered by the broker after the old connection expires; the application must process **idempotently** by `eventId` or business key.
2. Publishers may not know whether a prior message was accepted by the broker. To design safe retries, use **publisher confirms**, handle uncertain outcomes, and deduplicate on the destination side.
3. Unroutable messages require **publisher returns/mandatory** or an appropriate alternate exchange; connection callbacks do not reflect routing key/binding issues.
4. A consumer throwing an exception may be retried, rejected/requeued, or dead-lettered by the listener container; **channel shutdown is not a retry/DLQ mechanism**.
5. RabbitMQ channel transactions do not automatically wrap database transactions. When DB writes and event publishing must stay consistent, consider the **outbox** pattern; do not treat `transactional=true` in `ChannelListener.onCreate` as an exactly-once guarantee.

### 8.3. Shutdown During Redeploys Is Normal

When an application stops cleanly on schedule, connections can close intentionally. `ShutdownSignalException.isInitiatedByApplication()` and deployment context help distinguish expected shutdowns from incidents. Do not fire critical alerts for every `onClose`/`onShutDown` callback without inspecting initiator and frequency.

## 9. Production Observability and Diagnostics

Combine **application logs/metrics**, **RabbitMQ Management UI**, **Actuator/Micrometer** when configured, and broker logs:

| Signal | Common Explanation | Next Diagnostic Step |
| --- | --- | --- |
| Repeated `onFailed`, no `onCreate` | Unable to open AMQP connection | Check DNS, host/port, TLS, username/password, vhost, firewall |
| Connection `onShutDown` with mass channel shutdowns | Physical connection lost; channels torn down | Broker logs, heartbeat, TCP, resource alarms |
| Channel shutdown 404 | Queue/exchange missing when accessed | Wrong vhost, undeclared topology, typo in resource name |
| Channel shutdown 406 | Queue/exchange properties mismatch or invalid ack | Compare arguments/type/durable, verify delivery tags |
| Channel count grows fast, few idle channels | Unsuitable cache, high concurrency, or channels held too long | `CachingConnectionFactory.getCacheProperties()`, broker channel count, consumer concurrency |
| Connection open yet publishers stall | Broker may be blocked due to RAM/disk | `ConnectionBlockedEvent`, broker alarms, separating publisher/consumer connections |
| Many consumer failure events | Container repeatedly recovering, missing queue, or config error | Container logs, recovery backoff, active consumers, queue/vhost |
| Publish succeeds yet no messages arrive | Mismatched routing/binding or consumer grabbed immediately | Exchanges/bindings, publisher returns, queue metrics, consumer logs |

To compare the channel cache with the broker, take a snapshot (strictly for **observability**, never printing secrets) from the factory:

```java
// When cache statistics need to be observed:
java.util.Properties cacheStats = cachingConnectionFactory.getCacheProperties();
// Read keys like idleChannelsNotTx, idleChannelsTx, ... per docs
// and forward selected metrics; avoid dumping all properties into logs.
```

Key names and numbers depend on cache mode and Spring AMQP version. **A channel returned to the cache does not mean a physically closed channel**, so cross-check active channel counts in the RabbitMQ UI before resizing caches. Also track connection/channel churn rates, consumer count, queue depth, `ready`, `unacked`, publisher confirms/returns, retries, and DLQs.

### Intentional Channel Close Logging

Spring AMQP logs channel shutdowns differently by reason. In current versions, normal closes (AMQP reply 200 OK) are typically suppressed, certain passive-declaration/exclusive-consumer errors log at DEBUG, and other errors log at ERROR. You can customize the factory's `ConditionalExceptionLogger` when needed; weigh the diagnostic impact before changing log levels application-wide.

## 10. Mistakes to Avoid

| Misconception | Correct Understanding |
| --- | --- |
| "Every `RabbitTemplate` call triggers a `ChannelListener.onCreate`." | Channels can be cached and reused; the callback only reflects physical creation. |
| "Closing a logical channel is the same as closing a connection." | Returning a channel to the cache normally does not tear down the physical AMQP connection. |
| "A 404 channel close means the RabbitMQ broker died." | `404 NOT_FOUND` typically closes only the failing operation's channel; other connections/channels keep working. |
| "`onShutDown` is the signal to immediately resend messages." | Publish outcome may be indeterminate; confirms, deduplication, and bounded retries are required. |
| "A new connection `onCreate` means consumers finished the backlog." | Inspect containers, queues, acks, and business outcomes. |
| "`transactional=true` means the DB transaction committed." | That indicates an AMQP channel transaction, not a distributed transaction. |
| "`ConnectionListener` replaces health checks." | Callbacks are events; health/readiness probes and metrics reflect current status. |
| "A shutdown callback must fire exactly once per incident." | Multiple channels and listeners, abrupt disconnects, or overlapping callbacks occur in practice. |

## 11. Application Checklist and Exercises

After practicing, verify:

- [ ] You can distinguish physical connections, logical channels, channel caches, and listener containers.
- [ ] You know the exact `ConnectionListener` and `ChannelListener` signatures for your Spring AMQP version.
- [ ] You register listeners with `addConnectionListener`/`addChannelListener` on the **factory the application actually uses**, without accidentally creating a second factory.
- [ ] You observe `onCreate` events when connections/channels are first established locally.
- [ ] You understand why borrowing a cached channel does not necessarily emit a new `onCreate` event.
- [ ] You test a missing-queue error and observe channel shutdown without blaming the whole connection.
- [ ] You test local broker stop/start and observe recovery, consumer events, and `ready`/`unacked` queue states.
- [ ] Logging/metrics do not expose credentials or sensitive payloads and do not block callback threads.
- [ ] You know publisher confirms, acks, retries, DLQs, idempotency, and transactions must be verified **independently**.

**Exercise A – Channel cache:** Call `RabbitTemplate.execute` repeatedly under low load. Record `ChannelListener.onCreate` counts and cache statistics. Explain why neither number equals the message send count.

**Exercise B – Channel shutdown:** Try `queueDeclarePassive` with a non-existent queue name, inspect `onShutDown` and reply code 404, then publish a valid message again. Identify which operations require a new channel.

**Exercise C – Broker outage:** Stop the test broker, observe `ConnectionListener` and consumer events, then restart the broker. Send a message with a unique `eventId`, evaluate redelivery behavior, and verify how the consumer prevents duplicate processing.

**Exercise D – Alert classification:** Create a monitoring rule table for a planned deploy shutdown, a TCP failure, a missing queue (404), and a blocked broker. Specify the event, metric, and appropriate alert severity.

## 12. References

- [Spring AMQP – Connection and Resource Management](https://docs.spring.io/spring-amqp/reference/amqp/connections.html): factories, caches, connection/channel listeners, blocked/unblocked events, close logging, and recovery.
- [Spring AMQP API – ConnectionListener](https://docs.spring.io/spring-amqp/docs/3.1.x/api/org/springframework/amqp/rabbit/connection/ConnectionListener.html): `onCreate`, `onClose`, `onShutDown`, `onFailed`.
- [Spring AMQP API – ChannelListener](https://docs.spring.io/spring-amqp/docs/3.2.x/api/org/springframework/amqp/rabbit/connection/ChannelListener.html): `onCreate(Channel, boolean)`, `onShutDown`.
- [Spring AMQP – Consumer Events](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/consumer-events.html): listener container events, consumer failure/restart.

**Remember:** `ConnectionListener` tracks RabbitMQ connections being created, closed, or failing; `ChannelListener` tracks physical channels being created or shut down. With `CachingConnectionFactory`, returning a channel to the cache does not mean the channel was closed. Register callbacks on the right factory, combine logs/metrics with RabbitMQ Management and recovery testing, and handle message reliability separately via confirms, acks, retries, dead-lettering, idempotency, and explicit transaction boundaries.

# Is channelCacheSize a Cache Size or an Active Usage Limit?

## 1. One Setting, Two Very Different Interpretations

In **Spring AMQP** using RabbitMQ over **AMQP 0-9-1**, `CachingConnectionFactory` manages connections and reuses channels so `RabbitTemplate` sends messages and `@RabbitListener` consumes messages efficiently. The `channelCacheSize` property is often misunderstood as "the application can open at most N channels". In reality:

> **By default, `channelCacheSize` is the maximum number of idle channels Spring retains for reuse; it is not a limit on concurrently active channels. Only when `channelCheckoutTimeout > 0` does this property also become a limit on how many channels can be allocated per connection.**

For example:

- `channelCacheSize=10` and `channelCheckoutTimeout=0`: if 40 tasks need channels simultaneously, Spring can create **more than 10 channels**; as they are returned one by one, at most 10 idle channels of the corresponding kind are kept in the cache, and the excess is physically closed.
- `channelCacheSize=10` and `channelCheckoutTimeout=2000 ms`: at most **10 channels per connection** can be allocated/held within that factory; the 11th task when all are borrowed will wait for a channel to be returned, up to 2 seconds, and then may throw `AmqpTimeoutException`.

That is the central point of this **Connections and Channels** lesson. Understanding this configuration pair helps avoid both mistakes: assuming a small cache automatically protects the broker from opening too many channels; or raising the cache size repeatedly when the system is actually hitting a concurrent channel limit because a checkout timeout was enabled.

## 2. What Roles Do Connections, Channels, and Caches Play?

RabbitMQ allows **one TCP connection** to carry multiple **AMQP channels**. Each channel is a logical AMQP 0-9-1 communication stream over the connection, carrying operations such as `basic.publish`, `basic.consume`, `basic.ack`, and transactions. Continuously opening and closing channels incurs overhead; keeping too many channels open also consumes resources on both client and broker.

~~~mermaid
flowchart TB
    APP["Spring application"]
    CF["CachingConnectionFactory<br/>CacheMode.CHANNEL"]
    TCP["One TCP connection to RabbitMQ"]
    C1["Channel 1: producer"]
    C2["Channel 2: producer"]
    C3["Channel 3: listener"]
    CN["Channel N"]
    Q["RabbitMQ exchange / queue"]
    APP --> CF --> TCP
    TCP --> C1
    TCP --> C2
    TCP --> C3
    TCP --> CN
    C1 --> Q
    C2 --> Q
    C3 --> Q
    CN --> Q
~~~

| Component | Role | Is It Equivalent to `channelCacheSize`? |
| --- | --- | --- |
| **Connection** | TCP/AMQP connection to the broker; can carry multiple channels. | No. |
| **Channel** | Logical channel executing AMQP 0-9-1 operations. | No; a channel can be currently borrowed or idle in the cache. |
| **Channel cache** | Keeps used channels for reuse next time. | Yes: `channelCacheSize` adjusts this retention size when timeout is 0. |
| **Checkout limit** | Limits how many channels can be granted on a connection when waiting is enabled. | Yes: when `channelCheckoutTimeout > 0`, `channelCacheSize` also acts as a limit. |
| **RabbitMQ `channel_max`** | Protocol-level channel limit negotiated between client and server. | No; this is a separate client/broker limit. |
| **Listener concurrency** | Number of consumers that can process messages in parallel. | No; related to channel demand, but must be configured independently. |
| **Prefetch** | Maximum unacked deliveries the broker can pre-send per QoS scope. | No; relates to message delivery, not cached channel count. |

In `CachingConnectionFactory.CacheMode.CHANNEL` (the default mode), a factory typically uses one shared connection and manages the channel cache on that connection. An application can have **another connection** for publishers, or multiple connection factories; therefore you cannot look at `channelCacheSize=10` and conclude the **entire JVM** opens at most 10 channels.

Another important Spring class is `RabbitTemplate`. It can be shared across threads; the framework borrows and returns appropriate channels. Avoid directly sharing **the same `com.rabbitmq.client.Channel`** across multiple threads for concurrent publishing, because operations on a raw channel do not carry the same thread-safety contract as `RabbitTemplate`.

## 3. Default Case: channelCacheSize Is Cache Capacity

### 3.1. `channelCheckoutTimeout=0` Means Channel Limiting Is Disabled

By default, `channelCheckoutTimeout` is **0**. In that case, `CachingConnectionFactory` behaves as follows:

1. A task needs a channel, so the factory looks for an eligible idle channel in the cache.
2. If no idle channel exists, the factory can **create a new channel**, even if the number of borrowed channels already exceeds `channelCacheSize`.
3. When the task completes and returns the channel, if the cache has room, the channel is retained.
4. If the cache is already full, the returned channel is **physically closed** instead of being retained.

In this configuration, the practical limit on open channels depends on system resources and RabbitMQ limits, especially **channel_max**. Spring does not cap total active channels at `channelCacheSize` when timeout is 0.

~~~text
Suppose channelCacheSize = 3; channelCheckoutTimeout = 0:

Time T1: 5 tasks running concurrently
  Channel A: IN USE
  Channel B: IN USE
  Channel C: IN USE
  Channel D: IN USE
  Channel E: IN USE
  ==> 5 channels in use despite cache size = 3.

Time T2: all 5 tasks have returned their channels
  Cache retains at most 3 eligible idle channels.
  The remaining two channels are physically closed.

Time T3: a new task
  Usually reuses a cached channel.
~~~

**It does not pre-create 3 or 25 channels just because a cache size was set**: the cache grows according to actual demand. The default value of `channelCacheSize` in modern `CachingConnectionFactory` is **25**, yet a low-traffic application may easily use only a handful of channels.

### 3.2. Why Does Too Small a Cache Waste Resources?

Suppose 20 publishing threads are occasionally active simultaneously, yet the cache only keeps 2 channels. After each burst, many new channels must be closed; the next burst re-opens them. If this repeats continuously:

- RabbitMQ Management UI records high **channel opened/closed** rates.
- Broker and client spend CPU, memory, and time opening/closing channels.
- Publish/consume latency can increase due to resource creation overhead.

When needed, raising `channelCacheSize` can **reduce churn**. However, if load is low, raising it from 25 to 100 usually does not mean Spring immediately occupies 100 channels.

### 3.3. The Cache Can Have Separate Channel Groups

`CachingConnectionFactory` manages **transactional** and **non-transactional** channel caches separately. Metrics such as `idleChannelsTx` and `idleChannelsNotTx` must therefore be read **separately**, especially when mixing `channelTransacted=true` with regular publish operations.

For example, a system has cache size 10 and you observe two groups of idle channels; you should not mechanically add all stats together and claim "the cache exceeded 10". In checkout-limited mode, the channel permit pool is tracked per **connection**, covering channel demand from the relevant operation types.

## 4. When Checkout Timeout Is Greater Than 0: channelCacheSize Becomes a Limit

### 4.1. Rule

When calling:

~~~java
connectionFactory.setChannelCacheSize(10);
connectionFactory.setChannelCheckoutTimeout(2000);
~~~

The factory enables **channel limiting**. Now `channelCacheSize=10` is not only the number of channels kept when idle, but also the **maximum number of channels opened/allocated per connection** managed by the factory. If all 10 channels are in use and an 11th thread needs another channel:

1. The 11th thread **waits** for a channel to be returned.
2. If a channel is returned within **2000 ms**, the operation can proceed with that channel.
3. If the timeout elapses with no channel available, Spring throws **`org.springframework.amqp.AmqpTimeoutException`** indicating a channel could not be acquired.

~~~mermaid
flowchart TD
    START["Task requests channel"]
    IDLE{"Eligible idle channel available?"}
    ROOM{"Allocated channels < channelCacheSize?"}
    WAIT["Wait up to channelCheckoutTimeout"]
    BACK{"Channel returned before timeout?"}
    OK["Acquire channel, run RabbitTemplate / listener"]
    FAIL["AmqpTimeoutException"]
    START --> IDLE
    IDLE -- Yes --> OK
    IDLE -- No --> ROOM
    ROOM -- Yes --> OK
    ROOM -- No --> WAIT
    WAIT --> BACK
    BACK -- Yes --> OK
    BACK -- No --> FAIL
~~~

The diagram shows the conceptual flow. Technical details around semaphores, transactional channels, separate publisher connections, and listener containers can cause actual counts observed on RabbitMQ to differ from a single-factory example.

### 4.2. Scenario Table with `channelCacheSize=5`

| Checkout timeout | 8 concurrent tasks needing channels on the same connection | Expected Outcome |
| --- | --- | --- |
| `0` (default) | Can create 8 channels if broker resources allow. | Cache size 5 only limits how many are retained for reuse; excess channels close when returned. |
| `500 ms` | 5 channels are borrowed, the other 3 tasks wait. | If enough channels return before timeout they proceed; timed-out tasks receive `AmqpTimeoutException`. |
| `2000 ms` | Still grants at most 5 channels on the connection. | Tasks have longer to wait; a 6th channel is **not** granted. |

Increasing checkout timeout from 500 ms to 2000 ms **does not increase parallelism**; it only increases how long a task can wait. Increasing channel cache size when the limiter is enabled can raise parallelism, but broker resources, channel hold duration, and actual demand must be checked first.

### 4.3. This Is Not Broker channel_max

RabbitMQ has a `channel_max` / `max_channels_per_connection` limit on the broker side and a value negotiated with the client. This limit is **independent** of `channelCacheSize`.

For example:

- Broker allows at most 32 channels/connection, Spring `channelCacheSize=5`, checkout timeout 0: Spring can attempt to create the 6th, 7th... channel and hit the broker limit if channels are not returned promptly.
- Broker allows at most 32, Spring cache size 5 and positive checkout timeout: Spring stops granting at 5 on the connection before reaching the broker limit.
- Broker allows at most 4, Spring cache size 20 and checkout timeout 0: setting cache to 20 **does not bypass** the broker limit of 4.

Do not use `channelCacheSize` to alter RabbitMQ's `channel_max` limit policy.

## 5. Configuring in Spring Boot and Java

### 5.1. Spring Boot 3.x: Illustrating Both Modes

With a Spring Boot 3.x application having `spring-boot-starter-amqp` and using AMQP 0-9-1, keeping **cache-only** mode:

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    cache:
      connection:
        mode: channel
      channel:
        size: 10
        checkout-timeout: 0ms
~~~

Here `size: 10` means keeping at most 10 idle channels of the corresponding cache group for reuse, **not** an in-use channel ceiling.

If you want to **limit channels** on a connection:

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    cache:
      connection:
        mode: channel
      channel:
        size: 10
        checkout-timeout: 2s
~~~

These are two **alternative** examples. Do not put two duplicate `spring` blocks in the same YAML file. The duration `2s` is bound by Spring Boot as a Duration and passed down as the appropriate millisecond timeout.

Important property names:

| Spring Boot property | Java API | Meaning |
| --- | --- | --- |
| `spring.rabbitmq.cache.channel.size` | `CachingConnectionFactory#setChannelCacheSize(int)` | Idle cache size; becomes channel limit when checkout timeout is positive. |
| `spring.rabbitmq.cache.channel.checkout-timeout` | `setChannelCheckoutTimeout(long)` | Time to wait for a channel; `0` disables limiting. |
| `spring.rabbitmq.cache.connection.mode` | `setCacheMode(...)` | `CHANNEL` or `CONNECTION`; default `CHANNEL`. |
| `spring.rabbitmq.cache.connection.size` | `setConnectionCacheSize(int)` | Maximum idle connections cached in `CONNECTION` mode. |

The `guest/guest` account and `localhost:5672` are only suitable for local demo RabbitMQ environments. In real systems, use dedicated credentials, virtual hosts, and secured connections.

### 5.2. Java Configuration

If configuring Spring AMQP directly without Boot auto-configuration:

~~~java
import org.springframework.amqp.rabbit.connection.CachingConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class RabbitConnectionConfiguration {

    @Bean
    CachingConnectionFactory rabbitConnectionFactory() {
        CachingConnectionFactory factory = new CachingConnectionFactory("localhost");
        factory.setPort(5672);
        factory.setUsername("guest");
        factory.setPassword("guest");
        factory.setCacheMode(CachingConnectionFactory.CacheMode.CHANNEL);
        factory.setChannelCacheSize(10);
        factory.setChannelCheckoutTimeout(2000); // milliseconds; enable channel limiting
        return factory;
    }
}
~~~

**If using Spring Boot, prefer configuring via properties** to preserve auto-configuration. The Java example above illustrates an alternative option: if you define a connection factory bean yourself, you must understand which factory the remaining auto-configured beans will connect to, avoiding accidentally creating multiple distinct factories.

### 5.3. Do Not Change Cache Size at Runtime While Ignoring Existing Connections

According to the Javadoc, once checkout limiting is enabled, changing `channelCacheSize` **does not automatically update the limit on an existing connection**. You must recreate the connection in a controlled manner (via Javadoc-supported mechanisms such as `destroy()` or restarting the application at an appropriate time) for the new limit to take effect consistently.

Do not call `destroy()` unconditionally on a production factory serving active consumers or in-flight publishes: swapping the connection can interrupt in-flight operations and trigger redeliveries. Apply changes in a planned rollout, watching publisher confirms and consumer ACKs during restart.

## 6. Easy Verification Example: Holding Channels Without Returning Them

Simply calling `RabbitTemplate.convertAndSend(...)` 100 times sequentially on a single thread usually reuses one channel, so it **does not prove** whether 10 is a limit or a cache size.

To observe the difference, you need a scenario with **multiple channels borrowed simultaneously**. The following example demonstrates this in a Spring component with an application-managed `CachingConnectionFactory`:

~~~java
import com.rabbitmq.client.Channel;
import org.springframework.amqp.AmqpTimeoutException;
import org.springframework.amqp.rabbit.connection.CachingConnectionFactory;
import org.springframework.amqp.rabbit.connection.Connection;
import org.springframework.stereotype.Component;

@Component
public class ChannelCheckoutProbe {

    private final CachingConnectionFactory factory;

    public ChannelCheckoutProbe(CachingConnectionFactory factory) {
        this.factory = factory;
    }

    public void runProbe() throws Exception {
        // Demo setup: cache mode CHANNEL, channelCacheSize=2.
        Connection connection = factory.createConnection();
        Channel first = connection.createChannel(false);
        Channel second = connection.createChannel(false);

        try {
            try {
                Channel third = connection.createChannel(false);
                try {
                    System.out.println("Acquired third channel");
                } finally {
                    third.close();
                }
            } catch (AmqpTimeoutException ex) {
                System.out.println("Timed out acquiring third channel: " + ex.getMessage());
            }
        } finally {
            // Always return channels whether successful or failed.
            second.close();
            first.close();
        }
    }
}
~~~

Test **both configurations sequentially** with the same `channelCacheSize=2`:

~~~yaml
# Experiment A: cache only
spring:
  rabbitmq:
    cache:
      channel:
        size: 2
        checkout-timeout: 0ms
~~~

~~~yaml
# Experiment B: limit enabled
spring:
  rabbitmq:
    cache:
      channel:
        size: 2
        checkout-timeout: 1s
~~~

**Expected results:**

- **A:** The factory can grant a third channel despite size=2; when closed, only eligible channels fitting within the cache capacity are retained.
- **B:** While `first` and `second` are borrowed, requesting `third` waits about 1 second and then throws `AmqpTimeoutException` if no channel is returned in that window.

Run this test only in a development environment with a ready broker. The code intentionally holds channels to illustrate cache behavior; in real applications, `RabbitTemplate` and listener containers normally manage channel lifecycles for you. If you explicitly call `createChannel(...)`, you must **return the channel properly**, usually via `close()` in `finally`; never hold raw channels indefinitely.

One more point: when using a separate factory for publishers or `CacheMode.CONNECTION`, channels on another connection **do not share the same per-connection limit** from the experiment above.

## 7. Impact on RabbitTemplate and @RabbitListener

### 7.1. RabbitTemplate and Concurrent Publishing

`RabbitTemplate` is designed to be shared across multiple threads. When sending a message, it borrows an appropriate channel from Spring AMQP, then returns it once the operation completes. Suppose:

~~~java
rabbitTemplate.convertAndSend(
        "orders.events",
        "order.created",
        "ORD-1001"
);
~~~

If the application has many concurrent publishing tasks:

- With timeout 0: when the cache has no idle channels left, Spring can open more channels to serve demand.
- With a positive timeout and all channel slots in use: new send tasks may block waiting to borrow a channel, then throw a timeout.
- Publisher confirms, transactions, or request/reply can make channel hold durations differ from ordinary fire-and-forget; you must **measure under real workload**.

Publisher confirm **does not turn into consumer acknowledgment**. Even with plenty of channels, a successful publish still must traverse the exchange, binding, and queue before `@RabbitListener` processes it. Error handling, retries, dead-lettering, and idempotency are separate reliability layers.

### 7.2. Listeners Can Hold Channels for the Consumer Lifecycle

A container running `@RabbitListener` typically uses a channel for the consumer and holds it for as long as the consumer is active, rather than borrowing/returning per message. For example:

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class OrdersListener {

    @RabbitListener(queues = "orders.created.q")
    public void handle(String orderId) {
        System.out.println("Processed: " + orderId);
    }
}
~~~

If many consumers run simultaneously, channel demand grows. In an application with a **low checkout limit** sharing a factory/connection between listeners and publishers, channels held long-term by listeners can cause producers to hit `AmqpTimeoutException`.

Therefore, before setting a low limit:

1. Determine the number of concurrently running consumers, along with producer, request/reply, and admin operations needing channels.
2. Determine whether producers use a **separate connection/factory**.
3. Leave enough headroom for channels needed at peak load.
4. Verify with publisher confirms, consumer ACKs, and reconnection behavior—not just channel counts when the system is idle.

**Do not use `channelCacheSize` as a knob to adjust consumer count**. Concurrency is a property of the listener container; prefetch controls message delivery; cache size manages channel resources.

### 7.3. Regarding Separate Publisher Connections

Spring AMQP has a mechanism to use a separate **publisher connection** in certain configurations. In that case, producers and consumers can have distinct connections and channel pools. Having `channelCacheSize=10` applied per connection does not mean there are at most 10 channels across the entire application.

Sharing or separating connections is a design decision depending on workload, publisher confirms, transactions, and broker connection-blocking behavior. Do not infer that all `RabbitTemplate` calls definitely share the same connection as listeners; verify actual factory configuration and RabbitMQ Management UI.

## 8. CacheMode.CHANNEL vs. CacheMode.CONNECTION

`CachingConnectionFactory` has two main modes. They differ in how **connections** are cached, while channel caching still exists:

| Configuration | `CacheMode.CHANNEL` (default) | `CacheMode.CONNECTION` |
| --- | --- | --- |
| `createConnection()` | Returns the factory's shared connection. | Can take an idle connection or create a new connection. |
| `channelCacheSize` | Channel cache size (or channel limit with positive timeout) **per connection**. | Also channel cache/limit size **per connection**. |
| `connectionCacheSize` | Not used to expand connections in this mode. | Caps **idle connections retained in cache**; not inherently max total connections. |
| `connectionLimit` | Not a tuning knob for CHANNEL mode. | Can cap total connections and make connection borrows wait per appropriate timeout. |
| Auto-declare with `RabbitAdmin` | Queue/exchange/binding auto-declare is supported in standard configurations. | **Automatic declaration is not supported** via RabbitAdmin per Spring AMQP documentation. |

Do not switch to `CONNECTION` just to "get more channels". Typically, `CHANNEL` can carry many channels on a single connection, whereas `CONNECTION` raises TCP connection overhead and requires considering topology provisioning, executor management, and broker limits.

If an application has **3 connections** and each connection is capped at **5 channels**, you cannot conclude the whole application uses only 5 channels. A per-connection limit means different channel groups can exist on each connection. Document clearly which connections belong to producers, consumers, and admin.

## 9. Observing and Tuning with Data

### 9.1. Metrics from Spring

`CachingConnectionFactory` provides `getCacheProperties()` to inspect cache statistics at runtime:

~~~java
import java.util.Properties;
import org.springframework.amqp.rabbit.connection.CachingConnectionFactory;

public void logCacheStats(CachingConnectionFactory factory) {
    Properties props = factory.getCacheProperties();
    System.out.println("channelCacheSize = " + props.getProperty("channelCacheSize"));
    System.out.println("idleChannelsNotTx = " + props.getProperty("idleChannelsNotTx"));
    System.out.println("idleChannelsNotTxHighWater = "
            + props.getProperty("idleChannelsNotTxHighWater"));
    System.out.println("idleChannelsTx = " + props.getProperty("idleChannelsTx"));
    System.out.println("idleChannelsTxHighWater = "
            + props.getProperty("idleChannelsTxHighWater"));
}
~~~

This is an illustrative method to add to a bean/utility receiving an injected `CachingConnectionFactory`. In `CacheMode.CONNECTION`, channel stat keys may carry a `:<localPort>` suffix to distinguish each connection.

| Property in `CacheMode.CHANNEL` | Interpretation |
| --- | --- |
| `channelCacheSize` | Configured cache size, not active borrowed count. |
| `idleChannelsNotTx` | Non-transactional channels currently idle in the cache. |
| `idleChannelsTx` | Transactional channels currently idle in the cache. |
| `idleChannelsNotTxHighWater` | Highest recorded count of non-transactional **cached idle channels**. |
| `idleChannelsTxHighWater` | Highest recorded count of transactional **cached idle channels**. |
| `localPort` | Local port helping correlate with the connection in RabbitMQ Management UI. |

**Idle cache high-water is not "peak in-use channels".** If high-water hits cache size and RabbitMQ shows channels constantly being created/closed, increasing cache size may be warranted. However, a low high-water alone is not enough to prove the workload never bursts in-use channels; cross-reference open channel counts and real traffic.

### 9.2. What to Look For in RabbitMQ Management UI

On RabbitMQ, inspect:

- **Connections**: how many connections each application instance holds, which belong to publishers/consumers, host, vhost, and client properties.
- **Channels per connection**: open channels, channels used by consumers and publishers, any signs of approaching `channel_max`.
- **Channel open/close rate**: continuous opening/closing signals a cache that is too small for load fluctuations or channels failing/closing abnormally.
- **Consumer count and unacknowledged messages**: slow listener processing or long-held deliveries; these are not cached channel counts.
- **Publisher confirms, exceptions, `AmqpTimeoutException` logs**: channel borrow timeout errors happen before or when requesting a channel; distinguish them from broker NACKs or listener rejections.
- **Memory and CPU**: too many channels can pressure the broker even when connection count is low.

### 9.3. Quick Diagnostic Table

| Symptom | Causes to Check | Resolution |
| --- | --- | --- |
| Cache size 5 yet Management UI shows > 5 open channels | Timeout is 0; many tasks running concurrently; or multiple connections exist. | Check checkout timeout, cache mode, and real connections; do not assume this is automatically an error. |
| `AmqpTimeoutException: No available channels` | Positive timeout, all channel slots on the connection are occupied. | Check channel hold duration, listener concurrency, consumer/producer sharing a connection, increase limit if appropriate. |
| Many channels opened and closed continuously | Idle cache too small for load spikes, or channel errors causing closures. | Inspect channel churn, logs, and idle high-water; increase cache with evidence. |
| Channels keep growing, broker reports hitting `channel_max` | Channels not closed/returned, timeout=0 allowing unbounded creation, or too many consumers. | Find channel leaks, lower concurrency, or enable a sensible limit; do not merely raise cache size. |
| Raised `channelCacheSize` yet throughput did not improve | Bottleneck in DB, network, broker, consumer processing, publisher confirms, or prefetch. | Measure latency, ready/unacked, CPU, network, and processing time. |
| Changed cache size at runtime yet checkout limit stayed the same | Existing connection still uses the old limit. | Recreate the connection in a controlled way or restart per procedure. |

## 10. Relationship with Retries, Dead-Lettering, and Transactions

In reliable asynchronous applications, **failing to acquire a channel** differs from **failing to process a message**:

| Error | Stage | Response to Consider |
| --- | --- | --- |
| `AmqpTimeoutException` when borrowing a channel to send | Before or while attempting to publish. | Log/metrics, determine whether message was published based on context; apply backoff and controlled retry. |
| Publisher confirm NACK | Broker response to publish. | Track correlation ID, reason, and redelivery policy. |
| Unroutable message | Exchange/binding has no target queue. | Use mandatory returns and monitor topology/routing keys. |
| Listener processing error | After broker delivers message. | Ack/nack per policy, bounded retries, DLX/DLQ, and idempotency. |
| DB committed but consumer ACK lost | After business side effects, before broker confirms delivery. | Idempotent consumer via event ID; independent of channel cache size. |

When a positive `channelCheckoutTimeout` is set, channel exhaustion errors can happen when many tasks contend for one connection. Do not automatically turn every such error into "immediate infinite retries": retries without backoff worsen contention.

With `channelTransacted=true`, channels carry extra transactional steps and may be held longer; size transactional and non-transactional groups separately. **AMQP channel transactions do not automatically merge a database commit and a RabbitMQ publish** into an exactly-once distributed transaction. If you need to guarantee event emission after a DB commit, consider the **transactional outbox** pattern.

## 11. Hands-on Exercises

Use a local RabbitMQ instance with the Management UI and a Spring Boot 3.x app with `spring-boot-starter-amqp`; do not run channel-exhaustion tests against production.

1. **Cache mode**: set `spring.rabbitmq.cache.channel.size=2` and `checkout-timeout=0ms`. Run `ChannelCheckoutProbe` from section 6. Check whether the code acquires the third channel; observe idle channel count after returning them.
2. **Limit mode**: restart the app with the same size 2 and `checkout-timeout=1s`. Re-run the probe; expect a timeout error while the first two channels remain unreturned.
3. **Test early channel return**: modify the probe to close the second channel before requesting the third. In limited mode, the new request should be able to proceed using the returned channel.
4. **Observe cache stats**: print `getCacheProperties()` after each run. Record `idleChannelsNotTx` and `idleChannelsNotTxHighWater`; distinguish them from channels open on the broker.
5. **Producer load**: send test messages via `RabbitTemplate` from multiple threads and measure channel open/close rates. Change size 2 to 10 while keeping timeout 0, and inspect the difference in churn; actual open counts depend on workload.
6. **Consumer load**: create a queue and `@RabbitListener`; increase concurrent consumers in a controlled way. With a low checkout limit, observe whether listener channels occupy most slots on the shared connection.
7. **Check broker limits**: view the negotiated `channel_max` and confirm `channelCacheSize` does not replace this setting.
8. **Test failure and recovery**: track publisher confirms, consumer acknowledgments, and event IDs during a controlled app restart so you do not conflate a channel borrow timeout with the broker having ACKed/NACKed a message.

### Result Recording Template

~~~text
Spring AMQP / Boot version:
RabbitMQ version / negotiated channel_max:
CacheMode:
Separate publisher connection used?:
channelCacheSize:
channelCheckoutTimeout:
Concurrent publishers:
Concurrent consumers:
RabbitMQ open channels peak:
Channel open / close rate:
idleChannelsNotTx / idleChannelsNotTxHighWater:
idleChannelsTx / idleChannelsTxHighWater:
AmqpTimeoutException count:
Publish confirms / returned messages:
Messages ready / unacknowledged:
Bottleneck notes:
~~~

## 12. Misconceptions to Avoid

**"`channelCacheSize=10` means at most 10 channels in use?"** No, if checkout timeout remains 0. By default it is the idle channel retention cap for reuse.

**"`channelCacheSize=25` makes Spring open 25 channels immediately at startup?"** No. The cache grows on demand.

**"Increasing `channelCacheSize` definitely increases throughput?"** No. It can reduce channel churn; throughput also depends on broker, network, database, publisher confirms, and listeners.

**"`channelCheckoutTimeout=2s` means RabbitMQ only has 2 seconds to ACK a message?"** No. It is the time to **wait to borrow a channel when the cache/limit is exhausted**, not a wait timeout for publisher confirms or consumer acknowledgments.

**"With a positive timeout, channelCacheSize is a JVM-wide limit?"** No. The limit applies per **connection** of that factory; an application can have multiple connections/factories.

**"Increasing `connectionCacheSize` gives `CacheMode.CHANNEL` more connections?"** No. That property applies to `CONNECTION` cache mode, and even there it caps idle cached connections, not max open connections.

**"Can `channelCacheSize` replace listener concurrency or prefetch?"** No. The three settings solve three different concerns: resource reuse/limiting, parallel consumer count, and deliveries awaiting ACK.

**"Closing a channel borrowed from `CachingConnectionFactory` always closes the TCP connection?"** No. Under normal caching, `Channel.close()` on the proxy returns the channel to the cache if room exists; it does not mean closing the TCP connection. Physical closure happens when needed and when channels are not retained in the cache.

## 13. Self-Check Questions

**Question 1.** `channelCacheSize=4`, `channelCheckoutTimeout=0`. Six tasks need channels simultaneously. Will the fifth task definitely be blocked?

**Answer:** No. With timeout 0, Spring can open more than four active channels; cache size only limits idle channels retained.

**Question 2.** `channelCacheSize=4`, `channelCheckoutTimeout=1500 ms`. All four channels are borrowed. What happens to the fifth task?

**Answer:** It waits for a channel to be returned; if none becomes available after roughly 1500 ms, it receives `AmqpTimeoutException`.

**Question 3.** An application has two connections, each capped at 4 channels. Can we say the application only has 4 channels in use?

**Answer:** No. The limit is **per connection**; the total can be higher depending on connection count and demand.

**Question 4.** Does `idleChannelsNotTxHighWater` tell you the peak number of producer channels in use?

**Answer:** No. It is the peak of non-transactional **cached idle channels**; cross-check broker metrics for open channels.

**Question 5.** Why can `@RabbitListener` consumers cause producers to run out of channels even when producers send few messages?

**Answer:** Consumers can hold channels long-term while running. If producers share the same connection as listeners and the checkout limit is low, few slots remain for producers.

**Question 6.** If RabbitMQ reports exceeding `channel_max`, will raising `channelCacheSize` definitely solve it?

**Answer:** No. Check for channel leaks, concurrency, broker limits, and checkout mode; raising the cache does not change the broker-negotiated limit.

## 14. References

- [Spring AMQP Reference — Connection and Resource Management](https://docs.spring.io/spring-amqp/reference/amqp/connections.html): `CachingConnectionFactory`, `CacheMode.CHANNEL`, `channelCacheSize`, `channelCheckoutTimeout`, and `getCacheProperties()`.
- [Spring AMQP Javadoc — CachingConnectionFactory](https://docs.spring.io/spring-amqp/api/org/springframework/amqp/rabbit/connection/CachingConnectionFactory.html): setter semantics, conditions enabling channel limiting, and notes on changing cache size on existing connections.
- [Spring Boot 3.5 — Common Application Properties](https://docs.spring.io/spring-boot/3.5/appendix/application-properties/): `spring.rabbitmq.cache.channel.size` and `spring.rabbitmq.cache.channel.checkout-timeout`.
- [RabbitMQ — Channels](https://www.rabbitmq.com/docs/channels): channels over TCP connections, resources, `channel_max`, monitoring channel counts, and channel churn.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): differences between publish confirmation and message-processing acknowledgment.

**Remember:** With **Spring AMQP's `CachingConnectionFactory` for RabbitMQ AMQP 0-9-1**, **`channelCacheSize` defaults to the idle channel cache capacity**, not an active-channel limit. When **`channelCheckoutTimeout > 0`**, that value participates in limiting channels **per connection** and can cause tasks to wait and throw `AmqpTimeoutException`. Tune according to concurrent producers/consumers, channel hold duration, actual connection count, and broker statistics; then evaluate end-to-end delivery reliability using publisher confirms, consumer acknowledgments, retries/dead-lettering, and idempotency.

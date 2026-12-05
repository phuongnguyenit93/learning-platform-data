# channelCheckoutTimeout, connectionLimit, and Resource Wait Time in Spring AMQP

In applications integrating **RabbitMQ with Spring AMQP**, `RabbitTemplate` sends messages and `@RabbitListener` receives messages through **connections** and **channels**. These objects carry creation and maintenance costs. When the number of concurrent sending/receiving threads spikes, the application may have to **wait to borrow a channel or connection**; waiting too long triggers timeouts, whereas unbounded creation can exhaust broker resources.

The **Connections and Channels** chapter introduces two important `CachingConnectionFactory` settings: **`channelCheckoutTimeout`** and **`connectionLimit`**. They must be understood alongside `cacheMode`, `channelCacheSize`, `connectionCacheSize`, and publisher/consumer concurrency.

After this lesson, you will be able to:

- Distinguish the limit on **actively used channels** from the number of channels retained for reuse.
- Explain when `channelCheckoutTimeout` makes a thread wait, when a timeout occurs, and which configuration determines the limit.
- Confirm that `connectionLimit` only applies under `CacheMode.CONNECTION` and how wait time applies when connections are exhausted.
- Configure Spring Boot/Spring AMQP, monitor the pool, and handle overload without message loss or uncontrolled retries.
- Distinguish **client resource-wait timeouts** from network timeouts, RPC timeouts, publisher confirms, and RabbitMQ connection blocking.

## 1. Where Do Connections, Channels, and Caches Live?

RabbitMQ AMQP 0-9-1 uses a **connection** (a TCP connection, optionally over TLS) and **channels** (logical streams multiplexed inside the connection). Exchanges, queues, and bindings belong to the connection's virtual host. Publishers and consumers normally use channels to publish, consume, and acknowledge messages.

```mermaid
flowchart TB
    A["Spring application"] --> F["CachingConnectionFactory"]
    F --> C["AMQP connection / TCP socket"]
    C --> CH1["Channel: publisher"]
    C --> CH2["Channel: listener A"]
    C --> CH3["Channel: listener B"]
    CH1 --> MQ["RabbitMQ broker / vhost"]
    CH2 --> MQ
    CH3 --> MQ
```

Spring AMQP's **`CachingConnectionFactory`** helps reuse connections/channels instead of creating new ones on every `RabbitTemplate` call. Calling `close()` on a cache-managed channel/connection proxy usually **returns the resource to the cache** for reuse; the application should not proactively close the underlying connection or hold onto channels long-term when using the `RabbitTemplate` API.

Two caching models exist:

| Mode | Conceptual Behavior | When to Consider |
| --- | --- | --- |
| **`CacheMode.CHANNEL`** | One connection is shared across factory operations; channels are borrowed and returned to the cache. This is the common/default mode. | Most applications sending and receiving messages via Spring Rabbit |
| **`CacheMode.CONNECTION`** | Factory caches **multiple connections**; the application can borrow/return connections and use channels on each connection. | Special needs requiring multiple physical connections or traffic isolation |

An application can have multiple independent `ConnectionFactory` instances, such as a dedicated factory for publishers. In that case, the limits discussed here are **per factory**, not a global cap across all connections to RabbitMQ. The broker also has its own resource limits, so one factory's `connectionLimit` cannot serve as a system-wide ceiling.

## 2. Do Not Confuse Cache Size with Resource Limits

In `CacheMode.CHANNEL`, the `channelCacheSize` property has **two meanings depending on `channelCheckoutTimeout`**:

| Configuration | Role of `channelCacheSize` | When More Operations Run Than Cache Size |
| --- | --- | --- |
| `channelCheckoutTimeout = 0` (common default) | Primarily the **maximum number of idle channels retained for reuse** | Factory can create additional active channels; does not block creation just for exceeding cache size |
| `channelCheckoutTimeout > 0` | Becomes the **limit on open channels per connection** within the channel cache mechanism | When the limit is reached, threads wait until a channel is returned or the timeout expires |

Thus, a `channelCacheSize=10` configuration **does not inherently mean the system creates at most 10 channels**. Only when a positive channel checkout timeout is enabled in the applicable mode is that limit enforced to restrict concurrent channels.

**Example:** a factory in CHANNEL mode has `channelCacheSize=3`, `channelCheckoutTimeout=2000 ms`. Three channels are currently in use by operations:

```mermaid
sequenceDiagram
    participant T4 as Thread D
    participant CF as CachingConnectionFactory
    participant POOL as Channel pool
    T4->>CF: Borrow fourth channel
    CF->>POOL: Idle channel available?
    POOL-->>CF: No; limit of 3 reached
    Note over T4,POOL: Wait up to 2 seconds
    alt An operation returns a channel in time
        POOL-->>CF: Returned channel
        CF-->>T4: Grant channel and continue publish
    else No channel before deadline
        CF-->>T4: Resource wait timeout
    end
```

- If one of the three operations completes and returns its channel within the wait window, the fourth operation can proceed.
- If no channel becomes available before the deadline, Spring can throw **`AmqpTimeoutException`** (or a related wrapping exception, depending on call/version) when checkout fails.
- The timeout occurs **before or while acquiring the resource to execute an AMQP operation**—it does not prove whether the broker received the message or not; check logs and exact operation boundaries.

Enabling a limit is useful to control resource usage, but setting it too small can block publishers due to channels held long-term by listeners or transactions.

## 3. channelCheckoutTimeout: Meaning and Scope

`channelCheckoutTimeout` is the **maximum time to wait for a resource from `CachingConnectionFactory` when limiting is active**. The unit in the Java API is **milliseconds**; in Spring Boot properties you can use duration syntax such as `2s` if your Boot version supports it.

Key points to note:

1. **`0` is a configuration meaning**, not "wait forever". In `CacheMode.CHANNEL`, a value of 0 makes `channelCacheSize` behave primarily as a cache size rather than a limit on open channels.
2. **A positive value** allows waiting for resources over a bounded period. This helps apply *backpressure* on the client side under rising concurrency.
3. **Waiting for a channel is not waiting for a consumer ACK.** `RabbitTemplate` may need a channel to send; once the broker receives the message, publish confirmation and consumer processing are separate steps.
4. A listener holds a channel for the consuming lifecycle; when increasing consumer count, account for long-lived channel demand alongside publishers and admin tasks.
5. Waiting does not guarantee **strict fairness** across all contending threads; measure latency under real load.

### 3.1. How to Choose the Wait Interval?

There is no single right number for every system. Start from the **SLA of the message-sending call**, how long each operation holds a channel, publish rate, listener concurrency, and resource headroom.

For instance, a synchronous API with only a 500 ms response budget: setting a 10-second checkout timeout can leave many requests hanging far too long even while the broker is healthy. Conversely, setting 20 ms during traffic peaks can cause unnecessary transient failures if channels are normally returned within a few hundred milliseconds.

An experimental value like `2s` or `3s` should only be treated as a **starting point for measurement**, not a recommended universal default.

### 3.2. Why Can Timeouts Spike Suddenly?

- Increasing `@RabbitListener` concurrency keeps more channels busy long-term.
- Many concurrent producers calling `RabbitTemplate`, especially when operations reuse a channel across a long scope.
- Using AMQP transactions or `RabbitTemplate.invoke(...)` can prolong channel hold duration.
- Channels held by code directly using lower-level APIs and not released properly per lifecycle.
- A factory shared across background jobs, web requests, listeners, and publishers with a low limit.

Do not simply increase the timeout to mask prolonged resource exhaustion. Identify **which tasks are occupying channels** and inspect actual connection/channel usage on the broker.

## 4. connectionLimit: Capping Connections in CacheMode.CONNECTION

`connectionLimit` is meaningful when **`CachingConnectionFactory` uses `CacheMode.CONNECTION`**. This mode manages a pool of connections; another related setting is `connectionCacheSize`.

| Property | Role in `CacheMode.CONNECTION` |
| --- | --- |
| `connectionCacheSize` | Number of **idle** connections the factory aims to keep cached for reuse; **not** inherently a cap on open connections |
| `connectionLimit` | Cap on total connections allowed to be opened/maintained by the factory in CONNECTION mode |
| `channelCheckoutTimeout` | Wait time for an idle connection when `connectionLimit` is reached and no new connection can be created |
| `channelCacheSize` | Number of idle channels cached **per connection**, under the corresponding channel caching mechanism |

Suppose:

- `cacheMode=CONNECTION`
- `connectionCacheSize=2`
- `connectionLimit=4`
- `channelCheckoutTimeout=3000 ms`

If four connections are currently borrowed and none have been returned, an operation needing a fifth connection **waits up to three seconds**. If a connection is returned in time, the operation can take it; otherwise, a resource wait timeout occurs.

Note that **`connectionCacheSize=2` does not mean the third connection is rejected**. Cache size and total limit play different roles.

### 4.1. connectionLimit Does Not Limit All Broker Connections

In `CacheMode.CHANNEL`, `connectionLimit` is **not** a parameter controlling channel counts. Nor does it limit connections opened by other applications/factories, including a separate publisher factory, management tools, and other services.

Furthermore, `connectionLimit` is a limit on the **client factory**. RabbitMQ can enforce additional limits per broker/vhost/user, or reject connections due to infrastructure state and configuration. The two mechanisms must be monitored separately.

### 4.2. Trade-offs of CONNECTION Mode

CONNECTION mode allows multiple TCP connections, but increases connection handshakes, heartbeats, sockets, and the number of connections the broker must track. It **does not automatically increase throughput** for a publisher or make every consumer faster.

**Note on `RabbitAdmin`:** with `CacheMode.CONNECTION`, *automatic declaration* of exchanges/queues/bindings via `RabbitAdmin` is not supported the same way as in CHANNEL mode per Spring AMQP documentation. If you need to use this mode, design topology provisioning through administrative tooling, infrastructure workflows, or controlled explicit operations; do not assume merely registering `Queue`, `Exchange`, and `Binding` beans will always declare successfully.

For most applications using `RabbitTemplate` and `@RabbitListener`, **`CacheMode.CHANNEL` is the better starting point**. Switch to CONNECTION only when there is a clear measured/architectural need.

## 5. Spring Boot Configuration for Both Models

The examples below use the `spring.rabbitmq.cache.*` property group in Spring Boot for Spring Rabbit/AMQP 0-9-1. Verify exact property names and support against the configuration metadata of your **running Spring Boot version**.

### 5.1. Option A: Limiting Channel Count

```yaml
# application.yml - example for CacheMode.CHANNEL
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    virtual-host: ${RABBITMQ_VHOST:/jobs}
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    cache:
      connection:
        mode: channel
      channel:
        size: 16
        checkout-timeout: 2s
    listener:
      simple:
        concurrency: 4
        max-concurrency: 8
        prefetch: 20
```

How to read this:

- `cache.connection.mode: channel`: uses the single shared connection and channel cache model.
- `cache.channel.size: 16` with `checkout-timeout: 2s`: limits concurrently checked-out channels on the connection via the channel cache mechanism, waiting up to two seconds when exhausted.
- `listener.simple.concurrency: 4` and `max-concurrency: 8`: the container can run multiple consumers; **reserve capacity** for them and publishers.
- `prefetch: 20`: limits unacked deliveries dispatched to a consumer per container/broker policy; **not** channel count.

If using `@RabbitListener` across multiple queues, multiple listener containers, or a separate publisher factory, actual channel counts can differ from a simple estimate. Measure in the application and RabbitMQ Management UI.

Do not copy `16` without accounting for listener counts. If all 16 channels are occupied by consumers or long-lived operations, publishers will wait for an available channel; raising `max-concurrency` can worsen timeout errors.

### 5.2. Option B: Limiting Connection Count

```yaml
# application.yml - alternative example: CacheMode.CONNECTION
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    virtual-host: ${RABBITMQ_VHOST:/jobs}
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    cache:
      connection:
        mode: connection
        size: 2
        limit: 4
      channel:
        size: 8
        checkout-timeout: 3s
```

This is an **alternative configuration**, not additive to Option A:

- `connection.mode: connection` enables multi-connection caching.
- `connection.size: 2` sets the connection cache size.
- `connection.limit: 4` limits how many connections the factory can open.
- `channel.checkout-timeout: 3s` is the resource wait timeout when allowed connections are exhausted in this mode.
- `channel.size: 8` manages cached channels per connection; it does not turn `connectionLimit=4` into a rigid "32 total channels" guarantee across all situations.

When using this option, proactively design topology declaration lifecycles; verify whether exchanges, queues, and bindings are created **before publishers/consumers start**.

### 5.3. Java Configuration Without Properties

```java
import org.springframework.amqp.rabbit.connection.CachingConnectionFactory;

CachingConnectionFactory factory =
        new CachingConnectionFactory("localhost");

factory.setUsername("app_user");
// Illustrative example; retrieve password from a secret in a real application.
factory.setPassword("replace-with-secret");

factory.setCacheMode(CachingConnectionFactory.CacheMode.CHANNEL);
factory.setChannelCacheSize(16);
factory.setChannelCheckoutTimeout(2_000); // milliseconds
```

Or replace the last three lines with a CONNECTION configuration:

```java
factory.setCacheMode(CachingConnectionFactory.CacheMode.CONNECTION);
factory.setConnectionCacheSize(2);
factory.setConnectionLimit(4);
factory.setChannelCacheSize(8);
factory.setChannelCheckoutTimeout(3_000); // milliseconds
```

The two Java snippets illustrate **two alternative configurations**, not sequential settings to apply together. When Spring Boot auto-configures `CachingConnectionFactory`, prefer properties; avoid creating an extra factory arbitrarily without clearly identifying which factory `RabbitTemplate` and listener containers use.

## 6. Publisher, Listener, and Channel Pressure Example

A simple test topology with exchange `jobs.events`, queue `jobs.processing`, and binding `job.created`:

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class JobMessagingConfig {
    @Bean
    public TopicExchange jobsExchange() {
        return new TopicExchange("jobs.events", true, false);
    }

    @Bean
    public Queue jobsQueue() {
        return QueueBuilder.durable("jobs.processing").build();
    }

    @Bean
    public Binding jobsBinding(Queue jobsQueue, TopicExchange jobsExchange) {
        return BindingBuilder.bind(jobsQueue)
                .to(jobsExchange)
                .with("job.created");
    }
}
```

Publisher:

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class JobPublisher {
    private final RabbitTemplate rabbitTemplate;

    public JobPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publish(String jobId) {
        rabbitTemplate.convertAndSend("jobs.events", "job.created", jobId);
    }
}
```

Consumer:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class JobConsumer {
    @RabbitListener(queues = "jobs.processing")
    public void handle(String jobId) {
        // Perform real business logic with an idempotency mechanism.
        System.out.println("Process job " + jobId);
    }
}
```

To study channel exhaustion, you can simultaneously raise publish traffic and `listener.simple.concurrency` in a **test environment** with channel limiting enabled. Observe `publish(...)` latency, checkout exceptions, broker channel counts, and messages queued.

**Relationships to distinguish:**

- A `@RabbitListener` consumer normally occupies a channel while active.
- A `RabbitTemplate.convertAndSend(...)` call needs a channel to publish; Spring manages borrowing and returning the resource per operation lifecycle.
- If channels are at the limit and not yet returned, publishers can block **before executing the publish**.
- If messages already reached the queue but consumers are slow, the issue shows up in **backlog, unacked, and throughput**, not necessarily checkout timeouts.
- If publishers receive confirms slowly, analyze publisher confirms and broker health rather than blaming every delay on the channel pool.

In Spring AMQP, using transactional channels, `RabbitTemplate.invoke(...)`, or transaction-managed flows can extend resource hold durations. Measure **checkout time** and **operation execution time** separately when investigating causes.

## 7. Distinguishing Important Timeout Types

Timeout names in messaging systems are easily confused:

| Timeout | Waiting For What? | Example Context |
| --- | --- | --- |
| **`channelCheckoutTimeout`** | Idle channel or connection from `CachingConnectionFactory` when the corresponding limiting mechanism is enabled | Client lacks resources to start an operation |
| **Client/network `connectionTimeout`** | Establishing a network connection to RabbitMQ | Broker unreachable or network failure |
| **Handshake timeout / heartbeat** | Protocol handshake and dead-connection detection | TCP connection exists, but AMQP negotiation stalls or peer stops responding |
| **`RabbitTemplate.replyTimeout`** | Reply for a request–reply/RPC operation | Publisher sent a request but received no reply within the deadline |
| **Publisher confirm timeout/future wait** | Broker confirming a publish when the app actively waits for confirms | Checking publish outcome, not channel checkout |
| **Consumer ACK / retry backoff** | Processing and acknowledging delivery, or waiting for retry attempt | Consumer error or slow processing |
| **Blocked connection** due to RabbitMQ resource alarm | Broker throttling publishers when RAM/disk is low | Publishing may block even when the client still has channels |

An example of reading logs: **`AmqpTimeoutException` on channel checkout** is not a sign that RabbitMQ received the message but failed to ACK it. If the operation never got a channel, it may not have published yet; if the exception occurs after a sequence of operations, determine the exact failed step before retrying.

Another scenario: a **RabbitMQ memory/disk alarm** can make the broker block publisher connections even though `CachingConnectionFactory` still has idle channels. Raising `channelCacheSize` or `connectionLimit` will not fix that; address broker resources and backlog instead.

## 8. Diagnosing Resource Bottlenecks Layer by Layer

When timeouts appear or throughput drops, trace from the failure point and correlate information across both the application and broker.

### 8.1. Observing Cache State on the Spring Side

`CachingConnectionFactory` exposes diagnostic info via `getCacheProperties()`. You can read it on demand or feed it into a metrics system appropriately.

```java
import org.springframework.amqp.rabbit.connection.CachingConnectionFactory;
import org.springframework.stereotype.Component;

@Component
public class RabbitCacheInspector {
    private final CachingConnectionFactory factory;

    public RabbitCacheInspector(CachingConnectionFactory factory) {
        this.factory = factory;
    }

    public void logSnapshot() {
        System.out.println(factory.getCacheProperties());
    }
}
```

This is a manual inspection example—**do not continuously print sensitive data or spam logs**. Depending on `CacheMode` and Spring AMQP version, returned cache properties can vary; cross-reference with broker stats to understand active vs. idle connections/channels.

If the project uses Micrometer/Actuator or a custom observability stack, add metrics for checkout counts/latency, timeouts, concurrent send operations, publisher confirm latency, and consumer failures. Do not assume every Spring Boot version provides identical built-in metric names for the channel cache.

### 8.2. Observing on RabbitMQ

In environments with admin access, useful commands include:

```bash
# View existing connections; the channels column shows channels per connection
rabbitmqctl list_connections name user vhost state channels

# View channels and their consumer counts
rabbitmqctl list_channels connection number consumer_count messages_unacknowledged

# Inspect queue backlog and consumers
rabbitmqctl list_queues -p /jobs name messages_ready messages_unacknowledged consumers
```

The RabbitMQ Management UI also lets you view connection counts, channel counts, publish/deliver/ack throughput, memory/disk alarms, and blocked connection states. Looking only at the Java cache without checking the broker makes it easy to confuse a **client pool** error with server limits or unacked message buildup.

### 8.3. Quick Diagnostic Table

| Symptom | Possible Cause | What to Check |
| --- | --- | --- |
| Publisher hits occasional checkout timeouts under higher load | `channelCacheSize` limit too low for concurrent channels | Cache mode, channel checkout timeout, listener concurrency, operation scope |
| Using CONNECTION mode, concurrent calls exceed `connectionLimit` | Exhausted borrowable connections | `connectionCacheSize`, `connectionLimit`, connection hold/return times |
| Broker has many channels despite small `channelCacheSize` | Cache has no hard limit because timeout is 0, or multiple factories/connections exist | `channelCheckoutTimeout`, factory count, listener count |
| Slow sends despite idle channels available | Slow publisher confirms, blocked broker, network/IO, or infrastructure overload | Broker status, publisher confirms, memory/disk alarms |
| Queue has many `messages_unacknowledged` | Slow consumer processing or high prefetch | Listener latency, concurrency, ACK, retries, transactions |
| Connections to broker rejected | Broker overloaded, connection/permission/vhost limits, or network issue | Connection logs, broker limits, user/vhost, and connectivity |
| After mode change, queues/bindings no longer auto-declare | Using CONNECTION mode without provisioning topology explicitly | RabbitAdmin, provisioning workflow, and actual queue state |
| Timeouts occur while broker appears healthy | Code holds channels/connections too long or pool limit is too low | Thread dumps, transaction/invoke scope, concurrent checkouts |

Note that applications can use multiple `ConnectionFactory` beans (such as a separate publisher connection); if so, analyze the **exact instance** throwing errors. One factory having spare resources does not prove the other factory still has channels.

## 9. Tuning Limits to Asynchronous Processing Needs

You can proceed in this order:

1. **Measure baseline concurrency:** how many listener consumers, how many concurrent publish calls, average and peak processing time, and how many factories exist.
2. **Determine which limit to enforce:** use `CacheMode.CHANNEL` if the main goal is controlling channels on a shared connection; use `CacheMode.CONNECTION` and `connectionLimit` only if genuinely needing multi-connection management.
3. **Set experimental values with headroom:** `channelCacheSize` must account for long-lived consumer channels, publishers, and admin/transactional channels. `channelCheckoutTimeout` must fit within the call's latency budget.
4. **Load and chaos test:** increase concurrent requests, simulate slow listeners, restart the broker, or drop the network temporarily; monitor timeouts, throughput, queues, and connection states.
5. **Define a checkout-timeout reaction policy:** bounded retries, backoff, circuit breakers, or retryable error responses depending on business needs; avoid hot retries that worsen resource contention.
6. **Monitor post-deployment:** track channel counts, connection counts, queue depth, publisher confirms, ACKs, redeliveries, DLQs, and broker alarms.

### 9.1. Simple Capacity Reasoning

Suppose a single factory uses CHANNEL cache mode with:

- 6 active consumers, each holding one channel.
- At most 5 publish operations needing channels at the same moment.
- Occasional admin or transactional operations needing an extra channel.

When `channelCheckoutTimeout > 0`, setting `channelCacheSize=8` clearly invites contention: 6 channels for consumers leave very little room for publishers. Starting at `12` or higher can be a baseline to measure, though it is **not a fixed formula**, because listener/publisher architectures may use separate connection factories and container behavior has its own nuances.

Do not hard-set an entire system from simple addition and skip real measurement. The goal is headroom for traffic swings and channel hold times within what the broker can sustain.

### 9.2. Checkout Timeouts and Message Reliability

Channel/connection limits prevent resource explosions, but **they do not replace delivery confirmation mechanisms**:

- Publishers sending via `RabbitTemplate` still need **publisher confirms** if you need to know the broker accepted responsibility for the publish.
- Publishers may need **publisher returns** for unroutable messages; confirm ACK alone does not prove every intended queue received it.
- Consumers using `@RabbitListener` need proper ACK/NACK and retry/DLQ handling.
- When an operation times out and the caller retries, consider **ambiguous outcomes** in steps where a publish may already have occurred; use event IDs and idempotency.
- AMQP transactions do not automatically provide atomicity with a database; if you must guarantee an event is emitted after a DB commit, consider the transactional outbox pattern.

An improperly handled checkout timeout can make an API return an error, causing the client to retry and create **two business events** if event generation lacks an idempotency key.

## 10. Practical Checklist

- [ ] Identify whether `CachingConnectionFactory` uses `CacheMode.CHANNEL` or `CacheMode.CONNECTION`.
- [ ] Distinguish `channelCacheSize`/`connectionCacheSize` from effective caps when a timeout or `connectionLimit` is active.
- [ ] If limiting channels in CHANNEL mode, set `channelCheckoutTimeout` **greater than 0** and measure channel hold durations.
- [ ] If limiting connections in CONNECTION mode, set `connectionLimit` explicitly and check connection wait times.
- [ ] Account for resource needs of listeners, publishers, admin, and transactions—not just HTTP request counts.
- [ ] Do not conflate checkout timeout with network timeout, reply timeout, publisher confirms, or broker blocked connections.
- [ ] Verify exchange/queue/binding declarations after switching cache modes, especially CONNECTION mode.
- [ ] Monitor both `getCacheProperties()` on Spring and connections/channels/queue metrics on RabbitMQ.
- [ ] Set bounded retry/backoff for transient errors; handle messages idempotently whenever duplicate sends/deliveries are possible.
- [ ] Test overload and recovery before raising concurrency or rolling new limits into production.

**Remember:** `channelCheckoutTimeout` is the resource wait timeout, and in `CacheMode.CHANNEL`, a positive value also activates total channel limiting per `channelCacheSize`. `connectionLimit` is the connection limit for `CacheMode.CONNECTION`, where resource waiting also uses `channelCheckoutTimeout` when allowed connections are exhausted. These limits protect client resources, but must be paired with concurrency tuning, delivery confirmations, retries, and observability for a RabbitMQ/Spring AMQP system to operate reliably.

### References

- [Spring AMQP Reference — Connections and Resource Management](https://docs.spring.io/spring-amqp/reference/amqp/connections.html)
- [Spring AMQP API — CachingConnectionFactory](https://docs.spring.io/spring-amqp/api/org/springframework/amqp/rabbit/connection/CachingConnectionFactory.html)
- [Spring Boot — AMQP and RabbitMQ Configuration](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
- [RabbitMQ — Connections](https://www.rabbitmq.com/docs/connections)
- [RabbitMQ — Channels](https://www.rabbitmq.com/docs/channels)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms)

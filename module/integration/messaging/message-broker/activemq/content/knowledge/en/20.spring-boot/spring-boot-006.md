# Distinguishing CachingConnectionFactory from JmsPoolConnectionFactory

> **Chapter:** Spring Boot  
> **Scope:** JMS connectivity from Spring Boot to Apache ActiveMQ Classic or Artemis, focusing on `org.springframework.jms.connection.CachingConnectionFactory` and `org.messaginghub.pooled.jms.JmsPoolConnectionFactory` (the `pooled-jms` library).  
> **Objective:** Understand how Connections, Sessions, producers, and consumers are retained and reused; see how caching differs from pooling in resource caps and concurrency handling; configure them properly in Spring Boot without double caching; and pick the right management strategy for `JmsTemplate`, `@JmsListener`, and transactions.

## 1. A common capacity planning mistake

A payment service has 50 HTTP threads calling `JmsTemplate.convertAndSend(...)` concurrently. The team sets:

```yaml
spring:
  jms:
    cache:
      enabled: true
      session-cache-size: 5
```

They believe this setting means **"at most five active JMS Sessions."** That conclusion is **wrong**.

With `CachingConnectionFactory`, `sessionCacheSize=5` is the **cache capacity of reusable Sessions** per Session/acknowledgment mode, **not a semaphore capping concurrent Sessions**. When the cache runs out of idle Sessions, Spring can still create new Sessions from the shared Connection; if the cache is already full when a Session is returned, the excess Session is closed. The number of Sessions created during a traffic spike can exceed five.

With `JmsPoolConnectionFactory`, behavior is completely different:

```yaml
spring:
  activemq:
    pool:
      enabled: true
      max-connections: 2
      max-sessions-per-connection: 8
```

In this pool model, you have **a cap on physical Connections** and **a cap on Sessions per Connection**. When concurrent Sessions reach the pool's supported limit, new borrowers must **wait or fail** per pool configuration; it does not silently open unlimited Sessions like a simple reuse cache.

**Opening takeaway:** `CachingConnectionFactory` optimizes **reuse** of one Connection and JMS resources; `JmsPoolConnectionFactory` combines reuse with **capacity bounds/backpressure** across multiple Connections and Sessions.

## 2. Two resource diagrams

### 2.1. Spring `CachingConnectionFactory`

```mermaid
flowchart TB
    R["Multiple request threads"] --> T["JmsTemplate"]
    T --> CCF["CachingConnectionFactory"]
    CCF --> CO["One shared physical Connection"]
    CO --> SC["Session cache<br/>by mode"]
    CO --> E["Can create new Session when cache exhausted"]
    SC --> P["Producer cache on Session"]
    SC --> U["Consumer cache if enabled"]
    E --> X["Excess Session closed on return<br/>if cache is full"]
```

- Spring's `CachingConnectionFactory` extends `SingleConnectionFactory`: multiple logical callers share **one underlying Connection**.
- It caches `Session` and, when enabled, `MessageProducer`/`MessageConsumer` attached to the Session.
- `Session.close()` is intercepted on the wrapper: if room remains, the Session returns to the cache; otherwise, the underlying Session closes.
- If no idle Session is available, it can **create a new one**. `sessionCacheSize` is **not `maxConcurrency`**.
- A broken broker connection affects all Sessions on that Connection; the wrapper can reset/reconnect per policy, though it does not make transport failure-proof.

### 2.2. `JmsPoolConnectionFactory` from pooled-jms

```mermaid
flowchart TB
    R["Multiple request threads"] --> T["JmsTemplate"]
    T --> POOL["JmsPoolConnectionFactory"]
    POOL --> C1["Physical Connection 1"]
    POOL --> C2["Physical Connection 2"]
    C1 --> S11["Bounded<br/>Session pool"]
    C2 --> S21["Bounded<br/>Session pool"]
    S11 --> L["Borrow / return Sessions"]
    S21 --> L
    L --> W["When full: block or fail<br/>per pool policy"]
```

- `pooled-jms` creates/manages a set of physical Connections rather than fixing one shared Connection.
- Each Connection has a maximum number of Sessions controlled by `maxSessionsPerConnection`.
- `maxConnections` caps physical Connections in the pool; theoretical max Sessions relates to the product of both parameters, though real concurrency can be lower due to resource distribution and pool behavior.
- Calling `close()` on a logical pooled Connection/Session usually **returns the resource to the pool** rather than immediately closing the physical socket.
- The pool reuses producers per library mechanics, yet **does not treat consumers as safely reusable in all scenarios the way producers are**; consumers/subscriptions carry their own lifecycle and receive state.

## 3. Behavioral comparison, not just class names

| Dimension | `CachingConnectionFactory` | `JmsPoolConnectionFactory` |
|---|---|---|
| Library | Spring Framework JMS | MessagingHub `pooled-jms` |
| Primary goal | Cache JMS resources over a shared Connection | Pool Connections/Sessions to control reuse and concurrency |
| Physical Connections | Normally one shared Connection | Up to `maxConnections` |
| Sessions | Cached by ack mode; can create extra beyond cache | Borrowed/returned within per-Connection bounds |
| Is cache size a hard limit? | **No** | Connection/Session limits **are enforced bounds** |
| When idle Sessions run out | Can create a new Session | Blocks or fails per pool policy |
| Producers | Cached per Session/destination, typically enabled by default | Pooled producer mechanism per library |
| Consumers | Can be cached if enabled; watch selectors, durable subscriptions, lifecycle | Consumers are not pooled in the same way as Spring consumer caching |
| Connection failover | Single shared Connection must be reset/recovered | Pool must invalidate/recreate failed resources |
| Shutdown | `resetConnection()`/wrapper destroy via Spring | Call `stop()` or corresponding pool lifecycle close |
| Sizing | `sessionCacheSize` is **retained** Session count | `maxConnections` and `maxSessionsPerConnection` are capacity bounds |
| Typically fits | Moderate/steady `JmsTemplate` send volume, single broker Connection | Many concurrent send threads wanting explicit socket/Session bounds |
| Poor fit when | Hard resource cap needed yet only `sessionCacheSize` set | Pool sized too small for listener concurrency or unbounded blocking |

**Neither makes a JMS `Session` thread-safe.** Sessions are borrowed/reused **sequentially** across threads; never store a Session in a singleton and call it concurrently. Wrappers simply manage allocation and return lifecycles when used via Spring/JMS APIs.

## 4. What does `CachingConnectionFactory` cache?

This class is a Spring Framework utility. Notable features:

- **Shared Connection:** the underlying connection is reused across calls.
- **Session cache:** Sessions are reused when the caller closes the logical Session.
- **Producer cache:** when `cacheProducers=true`, producers in a cached Session can be reused per destination and configuration.
- **Consumer cache:** when `cacheConsumers=true`, consumers in a cached Session can be retained, with caveats around subscriptions and selectors.
- **Connection recovery:** Spring's `SingleConnectionFactory`/`CachingConnectionFactory` can reset the Connection on JMS exceptions per policy; applications still must handle uncertain send/commit outcomes.

### 4.1. `sessionCacheSize` is tracked per mode

The Session cache is not one flat uniform bucket. Sessions can differ by:

- `AUTO_ACKNOWLEDGE`;
- `CLIENT_ACKNOWLEDGE`;
- `DUPS_OK_ACKNOWLEDGE`;
- transacted Session.

`CachingConnectionFactory` maintains caches per Session creation mode/acknowledgment configuration. Therefore, the total **retained** Sessions can exceed a single `sessionCacheSize` when the app uses multiple modes. Do not count total Sessions on the broker and immediately conclude "caching is broken."

Illustrative example:

```text
sessionCacheSize = 4

Caches can exist for:
  AUTO_ACKNOWLEDGE   -> retains up to 4 Sessions
  SESSION_TRANSACTED -> retains up to 4 Sessions

Plus temporary Sessions created when concurrent demand exceeds cache.
```

This is a capacity model, **not** a guarantee that the broker always holds eight Sessions. Actual resources depend on demand, created objects, and how the wrapper is invoked.

### 4.2. `close()` on a Session does not necessarily close the underlying resource

With a raw ConnectionFactory:

```java
Session s = connection.createSession(false, Session.AUTO_ACKNOWLEDGE);
try {
    // send / receive
} finally {
    s.close(); // Typically closes the underlying Session.
}
```

With `CachingConnectionFactory`, the same `close()` on the Session proxy returns that Session to the cache for future callers.

This is why `JmsTemplate` pairs well with caching: each operation acquires and returns resources via Spring's lifecycle, without application fields holding raw Sessions. However, caching only works when code **closes/returns Sessions** per contract.

### 4.3. When should consumers not be cached?

A consumer is unlike a producer: it holds **receive state**, selectors, subscription identity, durable/non-durable lifecycle, and Session ownership. Caching consumers can keep subscriptions alive between brief `JmsTemplate.receive()` calls.

Potential consequences include:

- A non-durable Topic subscription stays alive longer than the author intended.
- Changing selectors or destinations frequently creates/retains many consumer resources.
- Retained consumers remain active in broker dispatch/prefetch models, obscuring which messages are buffered.
- With durable subscriptions, retaining an active consumer can block unsubscribe/reconnect lifecycles from another client.

If the application mainly **sends**, you can often configure:

```java
CachingConnectionFactory cache =
    new CachingConnectionFactory(rawConnectionFactory);
cache.setSessionCacheSize(8);
cache.setCacheProducers(true);
cache.setCacheConsumers(false);
```

This does not mean `cacheConsumers=false` is always optimal for every workload; if short-lived receives happen frequently, measure consumer creation cost and Topic/durable subscription semantics before deciding.

### 4.4. Spring listener containers maintain their own caching

`DefaultMessageListenerContainer` has its own caching levels (`CACHE_NONE`, `CACHE_CONNECTION`, `CACHE_SESSION`, `CACHE_CONSUMER`, `CACHE_AUTO`). It can retain consumers/Sessions for the lifetime of message-receiving workers.

This is **a separate layer** from an outer `CachingConnectionFactory`. Never stack caches simply thinking "more caching means faster"; understand which resources the container holds, which the ConnectionFactory proxy holds, and whether errors/restarts reset them cleanly.

## 5. `JmsPoolConnectionFactory`: capacity, borrow/return, and backpressure

A pool is a tool for governing **the number of open resources**. Two primary parameters:

```text
maxConnections = 3
maxSessionsPerConnection = 16

Under ideal distribution:
  at most ~3 physical Connections
  and 16 Sessions per physical Connection

Do not assume every app always opens 48 Sessions:
  opened on demand, per pool policies and broker state.
```

### 5.1. When all Sessions are currently borrowed

Suppose total capacity supports 12 concurrent Sessions; 12 workers hold Sessions waiting on the broker or DB, and a 13th worker wants to send:

- If `blockIfSessionPoolIsFull=true`, the pool can **wait** until a borrower returns a Session.
- If configured with a wait timeout, the borrower can receive a **timeout error**.
- If `blockIfSessionPoolIsFull=false`, it can fail immediately when capacity is full.
- If borrowers leak Sessions or tasks hang indefinitely, the pool can **exhaust even while the broker is healthy**.

This is a key difference from Spring caching: an exhausted cache **does not by default** make callers block waiting for a slot.

**Practical impact:** A bounded pool creates backpressure, yet infinite blocking causes a downstream stall to hang many HTTP threads waiting on Sessions. Pool size and borrow timeout must align with API gateway timeouts, JMS send latency, listener worker counts, and DB capacity.

### 5.2. A Session pool does not mean sharing one Session concurrently

A pooled Session is **exclusively leased** by one caller and then returned. Never place a pooled Session into a singleton:

```java
// WRONG: storing a raw Session from the pool in a singleton shared across threads.
private Session sharedSession;
```

That violates the lease model, mixes transaction states, and causes races. Use `JmsTemplate`, a listener container, or keep the Session scoped to one task and close it in `finally`.

### 5.3. Producer and consumer asymmetry inside pools

Producers can be reused conveniently because they mainly send, with attributes reset per library contract. Consumers carry selectors, listener callbacks, prefetch, durable subscriptions, and ties to a specific Session; pooling consumers across borrows easily corrupts state.

Therefore, do not assume `JmsPoolConnectionFactory` caches consumers like `CachingConnectionFactory` with `cacheConsumers=true`. For `@JmsListener`, the **listener container** manages long-lived `MessageConsumer` lifecycles.

### 5.4. Idle Connections and recovery

Pools can offer idle timeouts and connection validation depending on `pooled-jms` features/versions. Still:

- An active Connection can break due to network/broker failover.
- Sessions returned to the pool after errors must be properly invalidated/recreated.
- Broker failover does not guarantee an in-flight transaction continues as if nothing failed.
- Send/commit exceptions can leave an **unknown outcome** on the producer side; the pool does not solve idempotency.

**A good pool reduces connection setup overhead and enforces capacity; it does not replace transaction or retry policies.**

## 6. Configuring Spring Boot with `CachingConnectionFactory`

Examples target **Spring Boot 3.x**, using a single JMS broker/provider and current configuration keys for that line. On other versions, check the matching Boot configuration metadata/docs.

Assuming the Artemis native client:

```yaml
spring:
  artemis:
    mode: native
    broker-url: tcp://127.0.0.1:61616

  jms:
    cache:
      enabled: true
      session-cache-size: 8
      producers: true
      consumers: false
```

**Meaning:**

1. `spring.artemis.mode=native` directs the Artemis client to an external broker via `broker-url`.
2. `spring.jms.cache.enabled=true` instructs Boot to apply the caching wrapper in the matching auto-configuration path.
3. `session-cache-size=8` is cache capacity, **not max active Sessions**.
4. `producers=true` permits producer caching where appropriate.
5. `consumers=false` intentionally avoids keeping consumers in `CachingConnectionFactory`'s cache. For listener containers, inspect the container's own caching level.

When the app declares a custom `ConnectionFactory` bean or also enables pooling, auto-config behavior can change: **never just read YAML without checking the actual bean type injected** into `JmsTemplate` and listener containers.

### 6.1. Configuration on ActiveMQ Classic

If using **ActiveMQ Classic**, swap the broker block:

```yaml
spring:
  activemq:
    broker-url: tcp://127.0.0.1:61616
  jms:
    cache:
      enabled: true
      session-cache-size: 8
      producers: true
      consumers: false
```

Keep the starter/client version compatible with your Spring Boot namespace. Spring Boot 3/Jakarta Messaging uses `jakarta.jms`; older Classic 5.x `javax.jms` clients are incompatible with the Jakarta APIs expected by the framework. Do not swap only the broker URL and forget dependencies.

### 6.2. Manual declaration when explicit control is needed

Given a raw Spring Boot 3–compatible `jakarta.jms.ConnectionFactory`, Spring can construct the wrapper:

```java
import jakarta.jms.ConnectionFactory;
import org.springframework.jms.connection.CachingConnectionFactory;

// rawFactory is a pre-configured provider ConnectionFactory.
CachingConnectionFactory caching =
    new CachingConnectionFactory(rawFactory);
caching.setSessionCacheSize(8);
caching.setCacheProducers(true);
caching.setCacheConsumers(false);
```

When configuring beans manually, ensure **a single owner** manages the wrapper and underlying factory/connection lifecycle. Never declare a wrapper bean while letting another auto-config wrap it a second time. The cleanest approach is choosing **either Boot properties or manual Java config**, not accidentally applying both sources.

## 7. Configuring Spring Boot with `JmsPoolConnectionFactory`

`pooled-jms` is a separate dependency, typically supplied via artifact:

```xml
<dependency>
  <groupId>org.messaginghub</groupId>
  <artifactId>pooled-jms</artifactId>
</dependency>
```

With compatible Spring Boot dependency management/BOM, the version can be managed; otherwise, select a `pooled-jms` version matching `jakarta.jms` or `javax.jms` and your Java/Spring versions. **Do not omit the version on a Maven dependency if the project has no BOM managing it.**

### 7.1. With Artemis in Spring Boot 3.x

```yaml
spring:
  artemis:
    mode: native
    broker-url: tcp://127.0.0.1:61616
    pool:
      enabled: true
      max-connections: 4
      max-sessions-per-connection: 16

  jms:
    cache:
      enabled: false
```

This configuration uses `pooled-jms` to supply resources, **avoiding stacking Spring ConnectionFactory caching** on top of the pool without a specific reason. In Boot, when `pooled-jms` is on the classpath and pooling is enabled, verify Boot selected the pooled factory and no custom `ConnectionFactory` bean intervened.

### 7.2. With ActiveMQ Classic

```yaml
spring:
  activemq:
    broker-url: tcp://127.0.0.1:61616
    pool:
      enabled: true
      max-connections: 4
      max-sessions-per-connection: 16

  jms:
    cache:
      enabled: false
```

**Pick only one provider for the example app.** If using both Classic and Artemis, explicitly configure two named ConnectionFactories and matching `JmsTemplate`/listener factories; do not expect auto-config to resolve multiple factories automatically.

### 7.3. Manual pool wiring

With a Jakarta Messaging–compatible Artemis client and matching `pooled-jms` release:

```java
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;
import org.messaginghub.pooled.jms.JmsPoolConnectionFactory;

ActiveMQConnectionFactory raw =
    new ActiveMQConnectionFactory("tcp://127.0.0.1:61616");

JmsPoolConnectionFactory pool = new JmsPoolConnectionFactory();
pool.setConnectionFactory(raw);
pool.setMaxConnections(4);
pool.setMaxSessionsPerConnection(16);
pool.setBlockIfSessionPoolIsFull(true);

// In Spring, configure the pool bean with destroyMethod="stop"
// and manage the raw Artemis factory lifecycle via its owner.
```

This code shows **factory setup**, not a complete Spring `@Configuration`. In real applications, use managed beans and constructor/dependency injection; never instantiate a new pool **per HTTP request**. A pool helps only when resources are reused long enough and must be shut down properly when the application stops.

### 7.4. Do not arbitrarily chain the two wrappers

```text
Not recommended by default:

Raw provider factory
   -> JmsPoolConnectionFactory
      -> CachingConnectionFactory
         -> JmsTemplate
```

Stacking wrappers can make one layer retain logical Sessions/Connections for extended periods, obscuring capacity and when resources return to the pool. For instance, an outer cache holding a Session makes the inner pool see it as still leased; inspecting `maxSessionsPerConnection` and `sessionCacheSize` individually makes connection usage hard to explain.

**Baseline recommendation:** one primary connection management strategy on the producer path. If a special requirement demands both caching and pooling, test broker connection/session counts and understand how each layer closes/returns resources.

## 8. `JmsTemplate`: synchronous send path and concurrency

`JmsTemplate` is a Spring component designed for reuse across threads once configured. Example:

```java
import org.springframework.jms.core.JmsTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderEventPublisher {
    private final JmsTemplate jmsTemplate;

    public OrderEventPublisher(JmsTemplate jmsTemplate) {
        this.jmsTemplate = jmsTemplate;
    }

    public void publish(String orderId) {
        jmsTemplate.convertAndSend("orders.process", orderId);
    }
}
```

A singleton `OrderEventPublisher` bean can be called concurrently by many HTTP requests without storing a singleton JMS Session. `JmsTemplate` borrows a resource, performs the operation, and cleans up/returns the resource per ConnectionFactory/framework transaction context.

### 8.1. When `CachingConnectionFactory` hits a 100-request spike

Suppose `sessionCacheSize=8` and 100 concurrent requests invoke `convertAndSend`:

- Eight cached Sessions are not a hard cap.
- Once all idle Sessions are borrowed, Spring can create additional Sessions from the shared Connection.
- After the requests finish, only up to the cache limit per mode is retained; excess Sessions are closed.
- The spike can create many short-lived Sessions/producers, increasing broker/client overhead.

If the goal is **never exceeding a predefined capacity**, setting `sessionCacheSize=8` alone will not satisfy it. You need a bounded pool, an application semaphore, or an internal queue with backpressure.

### 8.2. When `JmsPoolConnectionFactory` hits the same spike

Suppose the pool has `maxConnections=2`, `maxSessionsPerConnection=8`:

- Concurrent leased Sessions are constrained by pool capacity.
- Callers exceeding capacity wait or error, depending on `blockIfSessionPoolIsFull` and timeout.
- p99 latency may climb due to **Session borrow wait time**, before network/broker send time even starts.
- Tuning should balance max HTTP concurrency, broker capacity, producer send timeout, and bounded business SLAs.

If operators measure only total `JmsTemplate.convertAndSend` duration without tracking pool borrow wait, they easily misattribute the delay to the broker.

### 8.3. `JmsTemplate` transactions are a separate topic

`JmsTemplate` can participate in a Spring-managed JMS transaction or use a transacted Session per configuration. Still:

- `convertAndSend()` completing inside a transaction may not mean the JMS commit finished at method exit.
- `@Transactional` managed by a JDBC/JPA transaction manager **does not automatically** create an atomic transaction between database and broker.
- Pooled/cached ConnectionFactories do not alter transaction boundaries; they strictly manage resources.
- If a producer needs durable DB updates + JMS events, evaluate transactional outbox or true JTA/XA; never assume pooling/caching gives exactly-once.

That is why end-to-end tests must cover **send success, transaction commit, broker persistence, and idempotent consumers** per business requirements.

## 9. `@JmsListener`: listener containers have their own lifecycle

Example listener:

```java
import org.springframework.jms.annotation.JmsListener;
import org.springframework.stereotype.Component;

@Component
public class OrderWorker {
    @JmsListener(destination = "orders.process", concurrency = "3-6")
    public void onMessage(String orderId) {
        processIdempotently(orderId);
    }

    private void processIdempotently(String orderId) {
        // Persist DB side effect with an appropriate idempotency key.
    }
}
```

Concurrent consumers/listeners must each hold **their own Session**; a JMS Session is not thread-safe. `DefaultMessageListenerContainer` creates and manages Sessions/Consumers per lane, as well as recovery on connection errors.

### 9.1. Why can listeners "starve" a pool?

Long-lived listeners typically hold a Session/Consumer across many messages; they do not borrow a Session for a few milliseconds and return it like a quick `JmsTemplate` send.

Example:

```text
Pool configured:
  maxConnections=1
  maxSessionsPerConnection=4

Listener:
  concurrency=4
  -> can hold all 4 Sessions long-term.

JmsTemplate producer:
  needs a 5th Session
  -> can block or fail because the pool is full.
```

This is not the broker rejecting sends; **the application exhausted its own pool capacity**. To prevent producer starvation:

- Measure and increase capacity, or
- Use separate ConnectionFactories/pools for **producers** and **listeners** when quota isolation is needed, or
- Ensure listener container resource management does not monopolize the Session pool.

Account for all listeners, max concurrency, destination counts, and active concurrent producer tasks together—never just multiply one annotation's concurrency.

### 9.2. DMLC caching vs. ConnectionFactory caching

`DefaultMessageListenerContainer` supports cache levels—for example, `CACHE_CONSUMER` keeps the Session and consumer across the invoker/container lifecycle, while `CACHE_NONE` reacquires resources more often.

When paired with a pooled factory, container-level caching may still make performance sense, yet you must understand how long session leases are held. With JTA/external transaction managers, resource enlistment/recovery and cache levels must match the container contract; never fix a cache level without verifying enlistment.

**Operational target:** one listener lane owns one Session at a time; broker connection/session counts match concurrency; on stop/restart, consumers close cleanly and durable subscriptions do not duplicate unexpectedly.

### 9.3. Transacted Sessions and rollback in listener containers

If business rules forbid auto-ack before handler completion, configure the Spring listener container for local JMS transactions:

```java
import jakarta.jms.ConnectionFactory;
import org.springframework.boot.autoconfigure.jms.DefaultJmsListenerContainerFactoryConfigurer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jms.config.DefaultJmsListenerContainerFactory;

@Configuration
public class ListenerConfiguration {

    @Bean
    DefaultJmsListenerContainerFactory jmsListenerContainerFactory(
            ConnectionFactory connectionFactory,
            DefaultJmsListenerContainerFactoryConfigurer configurer) {

        DefaultJmsListenerContainerFactory factory =
            new DefaultJmsListenerContainerFactory();
        configurer.configure(factory, connectionFactory);
        factory.setSessionTransacted(true);
        factory.setConcurrency("3-6");
        return factory;
    }
}
```

With local JMS transactions, the container commits when the listener returns normally and rolls back when the handler throws an exception. This **does not** combine the database transaction with the JMS transaction. If the DB commits successfully yet the JMS commit fails, the message can redeliver: handle idempotently by event ID.

If the project already uses a JTA/XA transaction manager, do not add local transaction config without assessing its interaction with global transactions.

## 10. Resource types to size: not just Connections

| Resource | Increased by | Bottleneck symptoms |
|---|---|---|
| Physical Connections | `maxConnections`, number of application instances, multiple factories | Sockets/FDs/TLS sessions, reconnect storms |
| Active Sessions | Concurrent HTTP sends, listener concurrency, request/reply, long transactions | Pool borrow waits/timeouts, broker session count |
| Producers | Session count and target destinations, cache/pool policy | Producer create/close overhead, broker routing pressure |
| Consumers | Listener concurrency, multiple queues/topics, selector caching | Consumer count, prefetched/in-flight messages, subscription ownership |
| JVM heap | Producer buffers, consumer prefetch/window, cached Sessions | GC pauses, OOM, latency |
| Broker memory/storage | Backlog, persistence, paging, unacked messages | Broker flow control, queue age |
| Database | Listener handler concurrency, transaction duration | Connection pool exhaustion, lock contention |

### 10.1. Distinguishing connection cap, Session cap, and message rate cap

A pool capping Sessions does not directly cap **messages/second**. One Session can send many messages sequentially; one transaction can hold a Session for a long time waiting on DB or external APIs. To protect the broker from publish bursts, add:

- Rate limiters/bounded work queues ahead of JMS sends.
- Request and pool borrow timeouts.
- Producer flow control/broker resource limits.
- Circuit breakers mindful of unknown send/commit outcomes.
- Metrics for success/unknown outcomes and idempotent retries.

### 10.2. Sizing guidance from real concurrency

Suppose a single instance peaks at:

- 12 concurrent HTTP sends;
- 6 listener consumer sessions;
- 2 sessions for retry/admin tasks.

If **sharing one pool**, plan for at least ~20 concurrent Session slots plus measured headroom. For instance, `maxConnections=2` and `maxSessionsPerConnection=12` yield a theoretical capacity of 24 Sessions, though real utilization depends on distribution across Connections, listener leases, and idle behavior.

**Do not treat 24 as a universal "standard."** Optimal pool size also depends on broker socket limits, disk latency, DB pools, message size, and transaction duration. If using separate producer and consumer factories/pools, size each independently and track the application's total socket budget.

### 10.3. Which layer's timeout can cause hangs?

A JMS send request can block at:

1. Application semaphore/rate limiter.
2. Pool `borrowSession` when capacity is full.
3. Broker connection/transport.
4. Producer flow control (broker waiting on memory/storage).
5. JMS transaction commit and persistent journal sync.

Measure per-phase latency and set appropriate timeouts/cancellation. Lowering `maxSessionsPerConnection` applies backpressure yet does not automatically ensure HTTP requests finish before their deadlines.

## 11. Verifying the actual class Spring Boot injects

One of the most frequent mistakes is **setting `pool.enabled=true` in YAML while the app uses a different factory** due to a custom bean or dependency/auto-config path.

A simple startup check:

```java
import jakarta.jms.ConnectionFactory;
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jms.core.JmsTemplate;

@Configuration
class JmsFactoryInspection {

    @Bean
    ApplicationRunner inspectJmsFactory(
            ConnectionFactory connectionFactory, JmsTemplate jmsTemplate) {

        return args -> {
            System.out.println("Injected ConnectionFactory: "
                + connectionFactory.getClass().getName());
            System.out.println("JmsTemplate ConnectionFactory: "
                + jmsTemplate.getConnectionFactory().getClass().getName());
        };
    }
}
```

When a factory is proxied or transaction-wrapped, the outer class may be another wrapper. To inspect the underlying provider, inspect the wrapper chain via Spring APIs/documentation rather than blindly casting to `JmsPoolConnectionFactory` or `CachingConnectionFactory`.

Beyond logging class names, observe the broker after load tests:

- Does physical Connection count match expectations?
- Is Session count rising past `sessionCacheSize` valid caching behavior?
- Does the pool block/fail when capacity is exhausted?
- Does consumer count match listener concurrency?
- Do Connection/Session counts return to baseline after spikes/shutdown?

**Never conclude pooling works correctly from a class name alone.** Load tests and metrics validate runtime behavior.

## 12. Controlled hands-on lab suite

Use a test ActiveMQ Classic or Artemis broker, one provider at a time matching your Spring Boot version. Create queue `orders.process`, enable Connection/Session/Consumer monitoring, and use small payloads with `eventId` to guard against duplicate side effects. Never run concurrency stress tests against production brokers.

### Exercise A — Prove `sessionCacheSize` is not max Sessions

1. Configure `CachingConnectionFactory` with `sessionCacheSize=2`.
2. Launch 20 concurrent `JmsTemplate.send` tasks; hold Sessions briefly in a controlled test (e.g., via `execute(SessionCallback)` using a latch to hold leases temporarily).
3. Observe active Session count on the broker while all 20 tasks pause at the barrier.
4. Release the barrier; allow all tasks to complete and return Sessions.
5. Measure idle retained Sessions after tasks finish.

**PASS:** active Sessions exceed two during the spike, while the cache does not keep unbounded Sessions after tasks return them. This proves cache size is not a concurrency limit.

**Test safety:** every latch must have a timeout to avoid deadlocks. When using `SessionCallback`, never share one Session object concurrently across tasks.

### Exercise B — Prove the pool enforces Session limits

1. Configure `JmsPoolConnectionFactory`: `maxConnections=1`, `maxSessionsPerConnection=2`.
2. Enable `blockIfSessionPoolIsFull=true` with a finite borrow timeout per your `pooled-jms` version.
3. Have two workers borrow Sessions and hold them at a test barrier.
4. Have a third worker attempt to borrow a Session.
5. Observe the third worker waiting or timing out; release one Session and retry.

**PASS:** capacity is enforced; no extra Sessions open beyond the limit when full. Measure both borrow wait duration and physical Connection count.

### Exercise C — `@JmsListener` exhausting Session slots

1. Share a small pool, e.g., one Connection/two Sessions.
2. Create a listener with `concurrency=2` consuming continuously or pausing long.
3. Call `JmsTemplate.convertAndSend` in the same application.
4. Observe whether the send blocks waiting for a Session because listeners hold both leases.
5. Split producer/listener pools or increase capacity intentionally, then retest.

**PASS:** distinguish pool starvation from broker routing/memory issues; the updated config prevents indefinite hangs.

### Exercise D — Producer cache vs. consumer cache

1. With Spring caching, benchmark `cacheProducers=true` vs. `false` under identical message counts and Session modes.
2. Compare producer creation overhead and latency while holding other variables constant.
3. Toggle `cacheConsumers` in a test topic setup with non-durable subscriptions.
4. Observe consumer/subscription counts and resource lifetimes after each `receive`.
5. Verify no subscriber remains alive unintentionally when consumer caching is enabled.

**PASS:** explain the difference between producer caching and consumer caching; do not enable consumer caching unconditionally.

### Exercise E — Spring transactions and redelivery

1. Configure a listener container with local JMS transactions `sessionTransacted=true`.
2. Have the consumer perform an idempotent DB write and throw an exception on one attempt to force JMS rollback.
3. Observe redelivery per broker/client policy and verify business side-effect count.
4. Repeat with both `CachingConnectionFactory` and `JmsPoolConnectionFactory` under identical transaction settings.
5. Compare functional outcomes; measure resource usage separately.

**PASS:** both connection management strategies honor transactions/ACK; no double business effects occur.

### Exercise F — Shutdown and broker failover

1. With 10 sends and active listeners running, shut down the application cleanly.
2. Verify Connection/Session/Consumer counts drop to zero clients on the broker.
3. In a separate test, restart the broker mid-send/commit to trigger an unknown outcome.
4. Observe how the cache resets or the pool recreates resources once the broker recovers.
5. Retry with the stable `eventId` and verify side effects are not duplicated.

**PASS:** no leaks; transport errors are not silently assumed to be guaranteed send failures; retries/idempotency hold.

### Exercise G — Real workload comparison

Benchmark three configurations:

- **Cache:** `sessionCacheSize=8`.
- **Small pool:** `maxConnections=1`, `maxSessionsPerConnection=8`.
- **Larger pool:** `maxConnections=2`, `maxSessionsPerConnection=16`.

At 1, 8, 16, 32, and 64 concurrent requests, measure:

| Variant | Concurrent requests | Physical connections | Peak active Sessions | Borrow wait p95 | Send p95 | Errors / timeouts |
|---|---:|---:|---:|---:|---:|---|
| Caching, cache=8 | 1 | | | N/A | | |
| Caching, cache=8 | 32 | | | N/A | | |
| Pool 1×8 | 32 | | | | | |
| Pool 2×16 | 32 | | | | | |
| Pool 2×16 | 64 | | | | | |

**PASS:** choose configuration based on latency, resource counts, broker health, and concurrency bounds—not peak throughput alone. For caching, "Borrow wait" is not equivalent to pool borrowing; measure Session creation overhead if relevant.

## 13. Symptom-based troubleshooting

| Symptom | Possible cause | Verification step |
|---|---|---|
| `sessionCacheSize=5` yet broker shows 30 Sessions | Cache size is retained count, not active Session cap | Stress test and count Sessions after load subsides |
| `JmsTemplate` suddenly slows despite healthy broker | Pool hit Session cap, callers waiting to borrow | Pool metrics, thread dumps, and borrow timeout |
| Listener works yet producer blocks | Long-lived listener Sessions monopolize the pool | Listener concurrency vs. `maxSessionsPerConnection` |
| Topic subscriber remains active after `receive` | Consumer cache retains Session/Consumer | Check `cacheConsumers` and listener container |
| Many Connections despite caching | Multiple cache wrappers/app instances/factories | Inventory bean topology and physical connections |
| Pool unbounded despite YAML | Boot not using pooled factory; bean override or missing dependency | Print factory bean class, check auto-config and BOM |
| Pool full despite low HTTP traffic | Session leaks, long-held listener Sessions, hung transactions | Thread dumps, active/idle Sessions, lease lifecycle |
| Send exception on failover yet message arrived | Broker committed before reply was lost | Unknown outcome, idempotent retry by `eventId` |
| Duplicate messages sent after restart | Retry didn't preserve `eventId` or consumer isn't idempotent | DB unique `eventId`, outbox/reconciliation |
| `@JmsListener` throughput flat despite large pool | Concurrency setting/DB bottleneck/consumer prefetch | Measure callback concurrency and DB connection pool |
| Disabled `spring.jms.cache` yet Sessions still reused | `pooled-jms` or separate container caching | Inspect actual factory/container classes |
| `ConnectionFactory` bean created twice | Manual wrapper combined with Boot auto-config | Pick one strategy, identify primary factory |

## 14. Selection rules and production checklist

### 14.1. Choose by actual requirements

| Requirement | Initial choice | Rationale |
|---|---|---|
| Small Spring Boot app, mostly moderate-load sending | `CachingConnectionFactory` | Minimal config, effective reuse over shared Connection |
| High-load HTTP publisher needing bounded JMS concurrency | `JmsPoolConnectionFactory` | Caps Connections/Sessions, creates backpressure |
| Many long-lived listeners | Listener container manages consumers; size factory accordingly | Prevent listeners from exhausting producer Sessions |
| Need budget isolation for publishers vs. listeners | Two separate factories/pools with distinct owners and metrics | Prevents cross-path resource starvation |
| Many short-lived destinations/subscriptions/selectors | Avoid unconditional consumer caching | Prevents retaining unintended consumers and subscriptions |
| Strict HA/failover requirements | Configure client reconnect + test cache/pool under failure | No wrapper substitutes for recovery/idempotency |
| DB + JMS need business atomicity | Outbox/idempotency or XA/JTA when justified | Cache/pool does not merge two transactions |

### 14.2. Checklist

- [ ] Distinguished **cache capacity** from **pool concurrency cap**.
- [ ] Verified whether Spring Boot actually injects `CachingConnectionFactory` or `JmsPoolConnectionFactory`.
- [ ] Only one matching broker/client namespace on the auto-config path; `jakarta.jms` used for Spring Boot 3.
- [ ] Never stacked two wrappers without testing resource lifecycles.
- [ ] Understood `sessionCacheSize` as retained Sessions per creation mode, not max active.
- [ ] Pool configures `maxConnections`, `maxSessionsPerConnection`, and block/fail/timeout behavior when full.
- [ ] Raw `Session`/`MessageProducer`/`MessageConsumer` are never shared concurrently across threads.
- [ ] `cacheConsumers` chosen based on subscription lifecycle, not send benchmarks alone.
- [ ] Listener concurrency and DMLC caching factored into pool Session capacity.
- [ ] Producers and listeners have sufficient headroom to avoid pool starvation.
- [ ] `JmsTemplate` mutable configuration is never mutated concurrently at runtime.
- [ ] Transaction owners are clear; local JMS transactions do not automatically enclose DB transactions.
- [ ] Broker failover, unknown send outcomes, retries, idempotency, and DLQ rehearsed.
- [ ] Metrics track Connections, active/idle Sessions, borrow wait, send latency, listener concurrency, and backlog.
- [ ] Graceful shutdown closes pools/caches/underlying factories in proper order.

## 15. References and review questions

### Official sources

1. [Spring Framework — CachingConnectionFactory Javadoc](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/jms/connection/CachingConnectionFactory.html): Session cache, producer/consumer caching, and connection lifecycle.
2. [Spring Framework — SingleConnectionFactory Javadoc](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/jms/connection/SingleConnectionFactory.html): shared Connection and recovery management.
3. [Spring Framework — JMS Integration](https://docs.spring.io/spring-framework/reference/integration/jms.html): `JmsTemplate`, `DefaultMessageListenerContainer`, transactions, and cache levels.
4. [Spring Boot — JMS](https://docs.spring.io/spring-boot/reference/messaging/jms.html): auto-configuration for ActiveMQ Classic/Artemis, caching, and pooled connections.
5. [MessagingHub pooled-jms](https://github.com/messaginghub/pooled-jms): `JmsPoolConnectionFactory` and pool parameters.
6. [Jakarta Messaging Specification](https://jakarta.ee/specifications/messaging/3.1/): Connection/Session/threading and transaction semantics.

### Self-check

1. Why doesn't `sessionCacheSize=5` stop 50 tasks from creating up to 50 concurrent Sessions?
2. If listeners hold 8 Sessions and the pool allows at most 8, what happens when a publisher tries to borrow a Session?
3. Why might `CachingConnectionFactory` keep a non-durable subscriber alive longer than expected?
4. When `session.commit()` throws an exception after broker failover, does a pool prove the message was never delivered?
5. Why doesn't raising `maxConnections` guarantee higher listener throughput if the DB pool is exhausted?

> **Conclusion:** `CachingConnectionFactory` is a **cache-based reuse** strategy over a shared Connection, whereas `JmsPoolConnectionFactory` is a **bounded pool** strategy for Connections and Sessions. Both require proper management of lifecycle, concurrency, transactions, and failover; base your choice on **retained resources, lease durations, load pressure, and backpressure needs**, not because "cache" or "pool" sounds faster.

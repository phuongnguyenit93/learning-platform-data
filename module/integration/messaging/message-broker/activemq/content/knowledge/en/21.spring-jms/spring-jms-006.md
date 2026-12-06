# Listener Concurrency and Its Relationship to Session, Ordering, and Load

> **Chapter:** Spring JMS  
> **Module:** `INTEGRATION_MESSAGING_MESSAGE_BROKER_ACTIVEMQ` — learning Apache ActiveMQ Classic and Artemis for asynchronous communication over queues/topics and JMS, with Java producers/consumers, acknowledgment, transactions, redelivery, DLQ, security, and reliable operations.  
> **Lesson objective:** Understand exactly **how many JMS consumers/Sessions** `@JmsListener` creates, how `DefaultMessageListenerContainer` scales concurrency, its impact on message ordering, prefetch/window, throughput, and resources; practice in Spring Boot with multiple listener invokers and choose configurations **from measurements**, rather than merely adding threads.

## 1. One Listener Method Does Not Mean One Consumer

The code:

```java
@JmsListener(destination = "invoice.jobs")
public void handle(String payload) {
    process(payload);
}
```

is **one listener endpoint in source code**. Spring creates a **message listener container** behind that annotation. The container manages JMS `Connection`, `Session`, `MessageConsumer`, handler invocation scheduling, transactions, recovery, and concurrency.

When `concurrency="3-6"` is set on `DefaultMessageListenerContainer`, the container can open **a minimum of 3 and a maximum of 6 consumer invokers** serving a single queue. Each running invoker owns its own Session and MessageConsumer (in native setups, caching applies per configuration). Consequently, a **singleton listener bean** can receive **multiple concurrent calls** across multiple threads.

```mermaid
flowchart LR
    P["Producer"] --> Q["Queue: invoice.jobs"]
    Q --> C["DefaultMessageListenerContainer"]
    C --> I1["Invoker 1 / Session 1 / Consumer 1"]
    C --> I2["Invoker 2 / Session 2 / Consumer 2"]
    C --> I3["Invoker 3 / Session 3 / Consumer 3"]
    I1 --> H["Same @JmsListener bean"]
    I2 --> H
    I3 --> H
    H --> DB[("DB / HTTP service")]
```

**Three boundaries to keep distinct:**

- **Spring container concurrency:** the number of invokers actively receiving and running the listener on an endpoint.
- **JMS concurrency:** a single Session is a sequential processing context, while **multiple independent Sessions** can consume in parallel from the same queue.
- **Business concurrency:** the number of DB transactions, HTTP calls, or business locks that can proceed in parallel; this is at most the configured total concurrency, and can be much lower if downstream systems bottleneck.

Adding listener threads **does not** make a single Session thread-safe, nor does it speed up a job constrained by DB locks or external service rate limits.

## 2. How Does Spring Use Sessions When Concurrency Increases?

### 2.1. Path of a Single Delivery

```mermaid
sequenceDiagram
    participant B as Artemis / Classic queue
    participant C as Spring DefaultMessageListenerContainer
    participant S as Session + MessageConsumer of invoker A
    participant L as Singleton @JmsListener bean
    B-->>S: Dispatch message M1
    S->>C: receive() returns M1
    C->>L: invoke handle(M1) on thread A
    L->>L: business processing
    alt Handler returns normally
        L-->>C: success
        C->>S: Session.commit() if transacted
        S->>B: ACK / commit
    else Handler throws exception
        L--xC: exception
        C->>S: rollback if transacted
        S-->>B: Message may redeliver
    end
```

With `DefaultMessageListenerContainer`, message reception typically runs in a `MessageConsumer.receive()` loop across **listener invoker tasks**. Within one invoker's `Session`, delivery and callback execution are sequential. With 4 invokers, up to 4 messages can be **in flight simultaneously**, each on its own Session.

```text
Invoker A / Session A: receive M1 -> handle M1 -> commit -> receive M5
Invoker B / Session B: receive M2 -> handle M2 -> commit -> receive M6
Invoker C / Session C: receive M3 -> handle M3 -> commit -> receive M7
Invoker D / Session D: receive M4 -> handle M4 -> commit -> receive M8
```

**It does not open a brand-new Session per message** in typical native caching configurations. The container can reuse an invoker's JMS resources; during failover, cache-level changes, or external transaction managers, resource lifecycles may differ. Thread names and `System.identityHashCode(session)` are only useful for **observing the current session**, never as stable business identifiers.

### 2.2. Never Use One Session Concurrently Across Multiple Threads

A JMS `Session` is a **single-threaded** processing context. The valid model is:

```text
Consumer A -> Session A -> thread A -> handle(job X)
Consumer B -> Session B -> thread B -> handle(job Y)
```

The invalid model is:

```text
Consumer A -> Session A -> share Session A across ThreadPool(16)
                                   -> concurrent commit / receive from many threads
```

Never store a Spring-injected `Session` in a singleton field and access it from another `CompletableFuture`. When a listener receives `Session` as a method parameter, permission to use that Session is scoped to **the current invocation** and its lifecycle is managed by the container.

**Singleton bean pitfall:** DMLC invokes the same bean instance across multiple invokers. Unsynchronized instance fields such as `currentOrderId`, `ArrayList`, `SimpleDateFormat`, or a `long` counter will race. Keep processing variables local to the method; use `LongAdder`/Micrometer for metrics; persist business state in a database/transaction rather than listener fields.

### 2.3. Spring Container Controls ACK/Rollback

With a factory configured with `setSessionTransacted(true)`, Spring calls commit **after the listener method returns normally**, and rolls back when the listener throws a matching exception.

```java
@JmsListener(destination = "invoice.jobs", containerFactory = "workQueueFactory")
public void handle(String payload) {
    invoiceService.process(payload); // must complete synchronously
    // DO NOT call session.commit() here.
    // On normal return, the container commits the JMS Session.
}
```

If the listener catches errors, only logs, and returns, the container may **commit the failed message**:

```java
@JmsListener(destination = "invoice.jobs", containerFactory = "workQueueFactory")
public void broken(String payload) {
    try {
        process(payload);
    } catch (Exception ex) {
        log.error("Failed", ex);
        // Wrong if retry is desired: normal return => JMS commit.
    }
}
```

The fix is to **let the exception propagate** (or throw an appropriate business exception) when rollback is required. Distinguish **retryable** failures from malformed/poison messages; permanent errors need a DLQ/quarantine policy and alerting, not an endless rollback loop.

**Important:** `sessionTransacted=true` covers only the **local JMS transaction** on that Session. Writing to PostgreSQL, calling a payment HTTP API, and committing JMS **do not automatically form one atomic transaction**. If the DB commits and the JVM dies before JMS commits, the message can be redelivered to another invoker; you need a stable `eventId`, inbox/idempotency, and DB unique constraints.

## 3. `concurrency`: Fixed, Dynamic Scaling, and Practical Range

### 3.1. Configuring via `DefaultJmsListenerContainerFactory`

Spring Java config example:

```java
@Configuration
@EnableJms
public class JmsConfig {

    @Bean
    public DefaultJmsListenerContainerFactory workQueueFactory(
            ConnectionFactory connectionFactory) {
        var factory = new DefaultJmsListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setPubSubDomain(false); // queue, not topic
        factory.setSessionTransacted(true);
        factory.setConcurrency("2-5");
        factory.setReceiveTimeout(1000L);
        return factory;
    }
}
```

`setConcurrency("2-5")` corresponds to **`concurrentConsumers=2` and `maxConcurrentConsumers=5`** on `DefaultMessageListenerContainer`. Actual active invokers may be 2, 3, 4, or 5 depending on load and scheduling—**not always 5**.

Common patterns:

| Setting | Expected Effect | Note |
| --- | --- | --- |
| `setConcurrency("1")` | Single consumer invoker (min = max = 1) | Good baseline for ordering/throughput comparisons |
| `setConcurrency("4")` | **Between 1 and 4 consumers**; a single number sets the upper bound | Do not use when you want exactly four fixed consumers |
| `setConcurrency("4-4")` | **Four fixed consumers** (min = max = 4) | Does not guarantee completion ordering |
| `setConcurrency("2-5")` | At least two, up to five invokers under load | Scales dynamically; depends on `receiveTimeout` and idle/task scheduling |

A listener can override its factory:

```java
@JmsListener(
    destination = "invoice.jobs",
    containerFactory = "workQueueFactory",
    concurrency = "1"
)
public void strictlySingleInvoker(String event) {
    // concurrency="1" on the annotation overrides the factory's default.
}
```

**Do not deploy `strictlySingleInvoker` and the handler above on the same queue simultaneously while measuring one endpoint**, because they become **two competing listener containers**, obscuring consumer counts and distribution results.

Placeholders work on the annotation as well, such as `concurrency = "${app.jms.listener-concurrency:2-5}"`; the annotation setting **takes precedence over** the factory's default concurrency.

### 3.2. `DefaultMessageListenerContainer` vs. `SimpleMessageListenerContainer`

| Criterion | DefaultMessageListenerContainer (DMLC) | SimpleMessageListenerContainer |
| --- | --- | --- |
| Reception | Polls `MessageConsumer.receive()` via invoker tasks | Registers JMS `MessageListener` via `setMessageListener()` |
| Consumer count | Supports min/max and dynamic scaling | Fixed consumer count per configuration |
| External/JTA transactions | Can coordinate with an external transaction manager | Does not offer equivalent DMLC capabilities |
| Native local JMS transactions | Yes, `sessionTransacted=true` | Yes |
| Recovery | Controlled recovery/reconnect loop | Less flexible |
| Typical use | Queue workers needing concurrency tuning and reliability | Simple cases and fixed listeners |

Do not infer from the name that "Simple is faster and therefore better." For variable workloads, queue concurrency, and recovery, DMLC is the standard choice. Also do not treat executor thread count as **the sole metric**: check **active/scheduled consumers** and actual sessions/consumers on the broker.

### 3.3. Dynamic Scaling Is Not Instantaneous

With `2-5`, Spring must observe enough work to schedule **surplus consumer invokers**; when messages are scarce, surplus invokers stop after idle limits. Scaling behavior depends on:

- `receiveTimeout`: how long each poll waits when the queue is empty.
- `idleTaskExecutionLimit`, `idleReceivesPerTaskLimit`: thresholds for considering a task idle and shrinking surplus consumers.
- `maxMessagesPerTask` and `TaskExecutor`: how many receives a task performs and how tasks are scheduled.
- Whether the broker has messages **ready to dispatch** or already buffered in another client.
- Session/consumer caching and connection setup time.

Do not tune every parameter on your first pass. Start with `setConcurrency("2-5")` and `setReceiveTimeout(1000L)`, then record **actual consumer counts** on the broker and `getActiveConsumerCount()`/`getScheduledConsumerCount()` during a burst test.

### 3.4. Multiple Replicas Multiply Concurrency

If you deploy 3 pods each configured with `concurrency="2-5"`:

```text
                 One queue: invoice.jobs
                  /        |         \
           Pod A        Pod B       Pod C
          2..5 invokers 2..5       2..5

Configured total min ≈ 3 × 2 = 6 consumers
Configured total max ≈ 3 × 5 = 15 consumers
```

These are **configuration bounds**, not a promise that the broker always sees 6–15 consumers at every instant: pods may restart, fail to connect, or be resource-constrained. Scaling out 5 more replicas while forgetting each pod allows max=10 can rapidly exhaust JMS/DB connection budgets.

## 4. Ordering: Sequential Per Session, Not Across the Queue

### 4.1. A FIFO Queue Still Lacks Global Completion Ordering with Multiple Consumers

Suppose the broker dispatches `M1, M2, M3` in order:

```text
t=0 ms   Consumer A receives M1 (processing takes 200 ms)
t=1 ms   Consumer B receives M2 (processing takes 20 ms)
t=2 ms   Consumer C receives M3 (processing takes 30 ms)

t=21ms   B commits M2
t=32ms   C commits M3
t=200ms  A commits M1
```

**Dispatch order** may be M1 → M2 → M3, while **completion order** is M2 → M3 → M1. The more independent Sessions exist, the more likely jobs complete out of order. Priorities, redelivery, expiry, selectors, prefetch, and multithreaded producers further complicate observed ordering.

**A sequential Session** only guarantees that an invoker will not concurrently execute two callbacks on that same Session. It does **not** guarantee global business ordering when multiple Sessions exist or when producers send out of order.

### 4.2. If You Need Ordering Per `orderId`: Attach `JMSXGroupID`

ActiveMQ Classic and Artemis support **message groups**. The producer sets `JMSXGroupID` to the business key:

```java
TextMessage m = session.createTextMessage("OrderChanged");
m.setStringProperty("JMSXGroupID", tenantId + ":" + orderId);
m.setIntProperty("aggregateVersion", version);
producer.send(m);
```

The broker strives to keep messages sharing a group assigned to one owner consumer on the queue, while distributing other groups to other consumers. For example:

```text
ORDER-101 seq=1,2,3 -> Consumer A (Session A)
ORDER-202 seq=1,2   -> Consumer B (Session B)
ORDER-303 seq=1,2   -> Consumer C (Session C)
```

**Limitations to understand:**

- `JMSXGroupID` provides **affinity/routing**; it does **not reorder** messages if the producer sends seq=3 before seq=2.
- Positive `JMSXGroupSeq` values are metadata—the broker does not wait for missing sequence numbers; negative values like `-1` **close the group**, allowing a new owner to be assigned.
- Rebalancing, consumer crashes, redelivery, or group-map eviction can change the owner; business logic still needs idempotency and `aggregateVersion` checks in the DB.
- A "hot" group with heavy traffic is bottlenecked by one owner; adding more consumers will not increase throughput for that single group.

### 4.3. Queue and Topic Have Different Concurrency Semantics

On a **queue**, multiple consumers are competing consumers: each **delivery** goes to one consumer at a time (and may redeliver on failure).

On a **topic with ordinary independent subscriptions**, multiple consumers can **each receive a copy of every publication**. Spring's DMLC warns against raising concurrency on topics unless an appropriate vendor/JMS shared subscription is configured, because plain topic subscribers are not a worker-pool queue.

If you need both fan-out to Billing/Analytics **and** multiple workers per group, use **dedicated subscription queues per group** (e.g., Artemis MULTICAST queues; Classic virtual topics) so workers within each group **compete on their group's queue**. For shared durable subscriptions, configure client/subscription identity and provider support; never assume raising `concurrency` on a factory creates a shared group automatically.

## 5. Load and Buffering: Concurrency Does Not Replace Prefetch/Window

### 5.1. When the Broker Has Already Pre-Dispatched Many Messages

```text
Broker queue holds 200 jobs
  -> Consumer A prefetches 150 messages into client buffer
  -> Consumer B receives 50 messages
  -> A processes slowly
  -> B finishes its batch and sits idle
```

Increasing Spring invokers from 2 to 8 will not immediately free the 150 messages already **dispatched into consumer A's buffer**. You must understand the provider's prefetch mechanism.

| Broker / Client | Buffering Mechanism | Reduced Buffer Value to Test | Unit |
| --- | --- | --- | --- |
| **ActiveMQ Classic + OpenWire** | `consumer.prefetchSize` or `ActiveMQPrefetchPolicy` | `queuePrefetch=1` for slow jobs | **Message count** |
| **ActiveMQ Artemis Core client** | `consumerWindowSize` | `0` (no prebuffering), or `64 KiB` to test | **Byte window/credits** |

**Never set `consumerWindowSize=1` assuming it means "prefetch one message."** Positive Artemis window sizes count bytes, so message metadata and protocol framing make the exact buffered message count variable.

Typical scenarios:

- Long-running jobs, variable sizes, uneven worker speeds: test **small Classic prefetch** or **Artemis `consumerWindowSize=0`**.
- Ultra-fast jobs, uniform sizes, expensive broker round-trips: test larger window/prefetch for higher throughput.
- With `JMSXGroupID`: the group owner is pinned; reducing buffering **does not migrate an already-assigned group**.
- Batch-committing consumers: many messages are received yet unacked; fix transaction boundaries before tuning prefetch.

### 5.2. Concurrency Increases Both Broker and Downstream Resource Usage

Scaling from 2 to 8 invokers increases:

- JMS `Session` / `MessageConsumer` state and broker-side tracking resources.
- **In-flight** messages and aggregate client buffering.
- DB connections if each handler holds a JDBC connection while running.
- Concurrent downstream HTTP requests, risking 429 / rate limiting.
- Transaction contention, lock waits, and rollback/redelivery frequency.
- Listener invoker threads and JVM memory footprint.

If the DB connection pool only has 8 connections while total listener concurrency across instances is 30, most invokers just sit waiting for a DB connection. **ACK/s** fails to rise while p95/p99 queue age and timeouts worsen.

## 6. Estimating Consumer Count From Metrics

Suppose messages arrive at rate `λ` and a single invoker takes on average `S` seconds **including business processing and commit**. With sequential workers and roughly independent tasks, nominal capacity per invoker is `1/S` messages/s.

With a target utilization `ρ_target` leaving headroom for bursts:

\[
N_{\mathrm{start}}=\left\lceil\frac{\lambda S}{\rho_{\mathrm{target}}}\right\rceil.
\]

Example:

```text
Arrival rate λ = 80 msg/s
Mean service+commit S = 0.05 s/msg
Target utilization ρ_target = 0.7

N_start = ceil(80 × 0.05 / 0.7) = ceil(5.714...) = 6 consumers
```

This is a **starting estimate**, not proof of meeting SLAs:

1. Measure **mean service time** over a representative window; do not plug p95 in as the mean.
2. Base `λ` on meaningful peak load; for a short 20-second spike, buffering + queue-age SLAs may be more economical than extreme consumer counts.
3. When DB/APIs saturate, `S` grows with concurrency; "N × single-worker throughput" breaks down.
4. `maxConcurrentConsumers` is a ceiling, not a constant active count; dynamic scaling lags behind sudden bursts.
5. With a hot message group key, throughput for that key stays capped near one worker regardless of N.

Measure **enqueue/s vs. ACK/s**, `queue age p95/p99`, `delivering/inFlight`, and **p95 handler duration** together. Never optimize solely for "max concurrency" or CPU utilization.

### 6.1. Experimental Matrix (Illustrative Numbers)

| Test | `concurrency` | Artemis window | Observed ACK/s | Queue age p95 | Peak in-flight | DB pool | Initial Conclusion |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| A | `1` | 1 MiB | 20 | 35 s | 150 | 15% | Under-provisioned |
| B | `2` | 1 MiB | 39 | 15 s | 260 | 30% | Near-linear scaling |
| C | `2-6` | 1 MiB | 72 | 5.5 s | 450 | 65% | Good gain, large buffer |
| D | `2-6` | 0 B | 70 | 3.8 s | 7 | 62% | Better fairness, slight throughput dip |
| E | `4-10` | 0 B | 73 | 4.2 s | 13 | 98% | DB near saturation, not worth increasing |

**These figures illustrate how to read the table, not an executed benchmark.** Test D may suit an SLO focused on queue age and low memory better than C; test E raises the concurrency ceiling with almost no gain in ACK/s. All comparisons must hold message size, producer rate, transaction mode, replica count, business work, and broker resources constant.

## 7. Runnable Lab: Spring Boot, Artemis, and Multiple Listener Invokers

The project uses **Java 17**, **Spring Boot 3.5.6**, the Artemis starter for `jakarta.jms`, and an external **native** Artemis broker at `tcp://127.0.0.1:61616`. Versions here are **pinned for reproducibility**, not claimed as the latest. Two profiles are used:

- `worker`: creates `@JmsListener` with configurable concurrency.
- `seed`: sends interleaved jobs across `orderId` groups using **one JMS Session and one MessageProducer** for clear observation.

### 7.1. Artemis Broker Configuration

Add `<address>` into the existing `<addresses>` section of your **lab broker's** `broker.xml`:

```xml
<addresses>
  <address name="lab.spring.jobs">
    <anycast>
      <queue name="lab.spring.jobs">
        <durable>true</durable>
      </queue>
    </anycast>
  </address>
  <address name="lab.spring.DLQ">
    <anycast>
      <queue name="lab.spring.DLQ"/>
    </anycast>
  </address>
</addresses>
```

And a retry policy inside the **existing** `<address-settings>`:

```xml
<address-settings>
  <address-setting match="lab.spring.jobs">
    <redelivery-delay>1000</redelivery-delay>
    <max-delivery-attempts>5</max-delivery-attempts>
    <dead-letter-address>lab.spring.DLQ</dead-letter-address>
  </address-setting>
</address-settings>
```

**Both XML blocks are excerpts:** merge `<address>` / `<address-setting>` into the existing sections without creating duplicate top-level elements. The lab broker needs persistence for persistent messages, an Artemis Core acceptor, and an account with SEND/CONSUME permissions. Never use production queues for intentional failure/rollback tests.

### 7.2. Maven `pom.xml`

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>3.5.6</version>
    <relativePath/>
  </parent>
  <groupId>example.messaging</groupId>
  <artifactId>spring-jms-concurrency-lab</artifactId>
  <version>1.0.0</version>
  <properties>
    <java.version>17</java.version>
  </properties>
  <dependencies>
    <dependency>
      <groupId>org.springframework.boot</groupId>
      <artifactId>spring-boot-starter-artemis</artifactId>
    </dependency>
  </dependencies>
  <build>
    <plugins>
      <plugin>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-maven-plugin</artifactId>
      </plugin>
    </plugins>
  </build>
</project>
```

The starter supplies Spring JMS and a compatible Artemis Jakarta client via Boot dependency management; **do not simultaneously add a Classic `javax.jms` client** to this project.

### 7.3. `src/main/resources/application.yml`

```yaml
spring:
  application:
    name: spring-jms-concurrency-lab
  artemis:
    mode: native
    broker-url: "${BROKER_URL:tcp://127.0.0.1:61616?consumerWindowSize=0}"
    user: "${BROKER_USER}"
    password: "${BROKER_PASSWORD}"

app:
  jms:
    queue: lab.spring.jobs
    concurrency: "${LISTENER_CONCURRENCY:2-4}"
    receive-timeout-ms: 1000
  worker:
    delay-ms: "${WORKER_DELAY_MS:150}"
    fail-first-seq: "${FAIL_FIRST_SEQ:0}"
  seed:
    count: "${SEED_COUNT:60}"
    groups: "${SEED_GROUPS:6}"
```

Notes:

- `mode: native` connects to an **externally running Artemis broker**, not an embedded one.
- `consumerWindowSize=0` is the starting point to disable Artemis client prebuffering while studying distribution. To compare, change it to `1048576` (roughly 1 MiB).
- `LISTENER_CONCURRENCY=2-4` controls **a single listener container in one JVM**. If running multiple `worker` JVMs, sum concurrency across all instances.
- Credentials come from environment variables; never commit real passwords to the repository.

### 7.4. Java: Main Application and Listener Factory

`src/main/java/example/messaging/SpringJmsLabApplication.java`:

```java
package example.messaging;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class SpringJmsLabApplication {
    public static void main(String[] args) {
        SpringApplication.run(SpringJmsLabApplication.class, args);
    }
}
```

`src/main/java/example/messaging/JmsListenerConfig.java`:

```java
package example.messaging;

import jakarta.jms.ConnectionFactory;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.jms.ConnectionFactoryUnwrapper;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jms.annotation.EnableJms;
import org.springframework.jms.config.DefaultJmsListenerContainerFactory;

@Configuration(proxyBeanMethods = false)
@EnableJms
public class JmsListenerConfig {

    @Bean("workQueueFactory")
    DefaultJmsListenerContainerFactory workQueueFactory(
            ConnectionFactory connectionFactory,
            @Value("${app.jms.concurrency:2-4}") String concurrency,
            @Value("${app.jms.receive-timeout-ms:1000}") long receiveMs) {

        var factory = new DefaultJmsListenerContainerFactory();

        // Spring Boot may wrap CachingConnectionFactory for JmsTemplate.
        // DMLC manages/caches JMS sessions and recovery itself; use the native factory.
        factory.setConnectionFactory(
                ConnectionFactoryUnwrapper.unwrapCaching(connectionFactory));
        factory.setPubSubDomain(false); // consume from queue only
        factory.setSessionTransacted(true);
        factory.setConcurrency(concurrency);
        factory.setReceiveTimeout(receiveMs);
        return factory;
    }
}
```

`ConnectionFactoryUnwrapper.unwrapCaching(...)` is available in Spring Boot **3.4.1+**, matching the pinned Boot 3.5.6 version. Unwrapping the caching wrapper lets DMLC manage connection/recovery lifecycles directly; `JmsTemplate` in the seed runner can continue using Boot's cached factory.

**Do not add `JmsTransactionManager` just to get `sessionTransacted=true`.** Local JMS Session transactions suffice for this consumer demo. If the app uses JTA/XA or local DB transactions, design the transaction boundary explicitly rather than overlapping two transaction managers unclearly.

### 7.5. Java: Concurrent Listener on **One Bean**

`src/main/java/example/messaging/JobWorker.java`:

```java
package example.messaging;

import jakarta.jms.JMSException;
import jakarta.jms.Session;
import jakarta.jms.TextMessage;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Profile;
import org.springframework.jms.annotation.JmsListener;
import org.springframework.stereotype.Component;

@Component
@Profile("worker")
public class JobWorker {

    private final long delayMs;
    private final int failFirstSeq;

    public JobWorker(
            @Value("${app.worker.delay-ms:150}") long delayMs,
            @Value("${app.worker.fail-first-seq:0}") int failFirstSeq) {
        this.delayMs = delayMs;
        this.failFirstSeq = failFirstSeq;
    }

    @JmsListener(
        id = "invoiceWorker",
        destination = "${app.jms.queue}",
        containerFactory = "workQueueFactory"
    )
    public void onJob(TextMessage message, Session session)
            throws JMSException {

        String eventId = message.getStringProperty("eventId");
        String groupId = message.getStringProperty("JMSXGroupID");
        int sequence = message.getIntProperty("aggregateVersion");
        boolean redelivered = message.getJMSRedelivered();
        String thread = Thread.currentThread().getName();

        long started = System.nanoTime();
        try {
            Thread.sleep(delayMs); // simulate synchronous business work

            if (sequence == failFirstSeq && !redelivered) {
                throw new IllegalStateException(
                        "Simulated error before listener returns");
            }

            // Real app: call DB transaction + idempotency service here.
            // Do not spawn an async task and return before it completes.
            double elapsedMs =
                    (System.nanoTime() - started) / 1_000_000.0;

            System.out.printf(
                "HANDLER_OK thread=%s session=%x group=%s seq=%d "
                + "eventId=%s redelivered=%s timeMs=%.1f%n",
                thread, System.identityHashCode(session),
                groupId, sequence, eventId, redelivered, elapsedMs);

            // Do not call message.acknowledge() or session.commit().
            // Container commits JMS after the method returns normally.
        } catch (InterruptedException stop) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(
                    "Interrupted: force container rollback", stop);
        }
    }
}
```

**Reading the logs accurately:**

- `HANDLER_OK` only confirms **the handler returned along the success path**; it **does not prove the broker recorded the JMS commit**. Verify ACKs in queue management (`messagesAcknowledged`/`DequeueCount`).
- `session=%x` is merely an identity hash to observe Session instances; it can change after recovery or cache resets. Never use it as a deduplication key.
- A single `JobWorker` bean will print **interleaved** thread names because multiple consumer invokers invoke the method concurrently on that instance.
- `FAIL_FIRST_SEQ=2` simulates a first-delivery error on messages with `aggregateVersion=2`. The exception propagates to the container, rolling back the Session; the broker can redeliver after the delay or move to DLQ if attempts are exceeded.
- When callbacks have external side effects, a persistent `eventId` and idempotent DB/API handling are required to survive redelivery.

### 7.6. Java: Producer Publishing Interleaved Groups on **One JMS Session**

`src/main/java/example/messaging/SeedRunner.java`:

```java
package example.messaging;

import java.util.UUID;

import jakarta.jms.DeliveryMode;
import jakarta.jms.TextMessage;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Profile;
import org.springframework.jms.core.JmsTemplate;
import org.springframework.stereotype.Component;

@Component
@Profile("seed")
public class SeedRunner implements ApplicationRunner {

    private final JmsTemplate jmsTemplate;
    private final String queueName;
    private final int count;
    private final int groups;

    public SeedRunner(
            JmsTemplate jmsTemplate,
            @Value("${app.jms.queue}") String queueName,
            @Value("${app.seed.count:60}") int count,
            @Value("${app.seed.groups:6}") int groups) {
        this.jmsTemplate = jmsTemplate;
        this.queueName = queueName;
        this.count = count;
        this.groups = groups;
    }

    @Override
    public void run(ApplicationArguments args) {
        if (count < 1 || count > 100_000 ||
                groups < 1 || groups > count) {
            throw new IllegalArgumentException(
                    "Require 1 <= groups <= count <= 100000");
        }

        String runId = UUID.randomUUID().toString();

        // JmsTemplate.execute(destination, ProducerCallback) uses one
        // Session and one MessageProducer for the entire send loop.
        jmsTemplate.execute(queueName, (session, producer) -> {
            for (int i = 0; i < count; i++) {
                int groupNo = i % groups;
                int seq = i / groups + 1;
                String groupId = "tenant-demo:ORDER-" + groupNo;
                String eventId = runId + "-" + groupNo + "-" + seq;

                TextMessage message =
                        session.createTextMessage("Invoice job " + eventId);
                message.setStringProperty("eventId", eventId);
                message.setStringProperty("JMSXGroupID", groupId);
                message.setIntProperty("JMSXGroupSeq", seq);
                message.setIntProperty("aggregateVersion", seq);

                producer.send(
                        message, DeliveryMode.PERSISTENT, 4, 0L);
            }
            return null;
        });

        System.out.printf("SEED_DONE run=%s messages=%d groups=%d%n",
                          runId, count, groups);
    }
}
```

Publishing sequentially from one Session/Producer makes each group's `seq` easy to trace. However, `JMSXGroupSeq` **does not** cause the broker to reorder messages and **does not** replace version checks under multithreaded producers, failover, or replay.

Note: `JmsTemplate.execute(...)` above **does not wrap the entire batch in one JMS transaction** by default. Each `send` uses `PERSISTENT` delivery individually; if one send fails mid-loop, earlier sends may already have succeeded. This lab measures **listener concurrency**, without introducing producer transaction batching as a second benchmark variable.

## 8. Running and Observing Concurrency and Ordering

### 8.1. Preparation

Set `BROKER_USER` and `BROKER_PASSWORD` in **every terminal's** environment. Use the same broker URL, credentials, queue, and `pom.xml`/Java files above.

Build the project:

```bash
mvn package
```

This build command is **an instruction for learners running inside the sample project**, not a claim that builds were executed against the lesson repository. Output jar: `target/spring-jms-concurrency-lab-1.0.0.jar`.

### 8.2. Trial A — Single Invoker

**Terminal A:**

```bash
java -jar target/spring-jms-concurrency-lab-1.0.0.jar --spring.profiles.active=worker --app.jms.concurrency=1 --app.worker.delay-ms=300
```

**Terminal B:**

```bash
java -jar target/spring-jms-concurrency-lab-1.0.0.jar --spring.profiles.active=seed --app.seed.count=24 --app.seed.groups=4
```

With one consumer and one Session, each handler execution runs sequentially, so completion throughput approaches a single worker's capacity (roughly `1/0.3 ≈ 3.3` messages/s for the sleep duration, excluding commit and overhead). Any leftover backlog will skew observations; use an empty lab queue or filter by `runId`.

### 8.3. Trial B — 4 Invokers in **One JVM**

Stop worker A cleanly; ensure no pending messages remain from the previous run (or use a dedicated demo queue). Then run:

```bash
java -jar target/spring-jms-concurrency-lab-1.0.0.jar --spring.profiles.active=worker --app.jms.concurrency=4-4 --app.worker.delay-ms=300
```

In the producer terminal, run `seed` again with `count=24`/`groups=4`.

Observations:

- Multiple `HANDLER_OK` lines appear **concurrently**, with distinct thread/session identities.
- `seq=2` of a group is routed to the same owner as `seq=1` of that group.
- Completions **across different groups** have no global ordering.
- Aggregate throughput increases compared to N=1 when broker, CPU, and downstream allow.

**Never claim an exact 4× speedup**: commit latency, scheduled delivery, network, message grouping, and overhead all affect scaling. Measure from broker `ACK/s` and queue age, not solely by counting `HANDLER_OK` log lines.

### 8.4. Trial C — Dynamic Scaling `2-5` and Asymmetric Workers

```bash
java -jar target/spring-jms-concurrency-lab-1.0.0.jar --spring.profiles.active=worker --app.jms.concurrency=2-5 --app.worker.delay-ms=100
```

Increase the seed volume, e.g., `--app.seed.count=300 --app.seed.groups=20`, and watch `ConsumerCount` in the Artemis Console. `2-5` is only a scaling range; it does not guarantee all 5 consumers always spawn or receive 60 jobs each.

To test **two worker JVMs at different speeds**, start two processes both with `--app.jms.concurrency=1`, one with `--app.worker.delay-ms=800` and the other with `--app.worker.delay-ms=100`. Both share the lab queue; total consumers = 2. Inspect logs to see which groups get pinned to the slow worker and how completion time is affected.

### 8.5. Trial D — Failures and Redelivery

Run the worker with the intentional error flag:

```bash
java -jar target/spring-jms-concurrency-lab-1.0.0.jar --spring.profiles.active=worker --app.jms.concurrency=2-2 --app.worker.fail-first-seq=2
```

Send 12 messages across 3 groups and observe:

- Events with `seq=2` throw on first delivery; the Spring container rolls back the JMS Session.
- Messages are redelivered after `redelivery-delay` with `JMSRedelivered=true`.
- Log order may differ from expectations during redelivery or owner changes; track by `eventId`/`aggregateVersion` rather than concluding Spring lost messages from log ordering.
- Repeated failures exceeding `max-delivery-attempts` move the message to the configured DLQ.

**Critical trap:** Replacing the thrown exception in the listener with `catch(Exception e) { log; }` and returning lets the transacted container commit, eliminating redelivery. That is a logic bug, not concurrency tuning.

### 8.6. Inspecting Spring Active Consumers and the Broker

Spring exposes `JmsListenerEndpointRegistry`, allowing container lookup by `@JmsListener(id="invoiceWorker")`:

```java
import org.springframework.jms.config.JmsListenerEndpointRegistry;
import org.springframework.jms.listener.DefaultMessageListenerContainer;

DefaultMessageListenerContainer container =
        (DefaultMessageListenerContainer)
        registry.getListenerContainer("invoiceWorker");

System.out.printf("min=%d max=%d scheduled=%d active=%d%n",
        container.getConcurrentConsumers(),
        container.getMaxConcurrentConsumers(),
        container.getScheduledConsumerCount(),
        container.getActiveConsumerCount());
```

`registry` is a `JmsListenerEndpointRegistry` bean obtained via Spring dependency injection; this is a **monitoring snippet**, not a seventh Java file to create. `scheduled` and `active` are **point-in-time snapshots** and can differ from `min/max` due to recovery, idleness, and scheduling. Cross-check against `ConsumerCount` on the Artemis queue to distinguish Spring-scheduled invokers from consumers actually registered on the broker.

## 9. Production Rollout: Measurements and Guardrails

### 9.1. Define Targets Before Raising Concurrency

Minimum measurement set:

| Metric | Scope | Alert Condition |
| --- | --- | --- |
| `enqueue/s` and `ACK/s` | Broker queue | ACK rate stays below enqueue rate, backlog grows |
| `queue age p95/p99` | Broker/app with reliable timestamps | Job SLA breached |
| `ConsumerCount` / `activeConsumerCount` | Broker + Spring | Fails to reach configured concurrency or workers unexpectedly idle |
| `deliveringCount` / `InFlightCount` | Broker queue | Large dispatch buffer while ACKs lag |
| `handler duration p95/p99` | App Micrometer/timer | Business/DB bottleneck emerging |
| `DB connection pool active/wait` | App/pool | Higher concurrency exhausts the pool |
| `redelivery/DLQ rate` | Broker | Retry storm, poison messages, or side-effect errors |
| `JMS commit latency` | App/provider | Broker disk/network bottleneck |

**Never draw full conclusions from one metric:** `QueueSize` may not reflect client-buffered in-flight messages the way you assume. Consumer count may hit max while most workers sit waiting on locks. Evaluate **over 30–60 second deltas and across multiple peaks**, never a single snapshot.

### 9.2. Stepwise Concurrency Rollout

Example plan:

```text
Baseline:           concurrency=2, Artemis consumerWindowSize=1MiB
Hypothesis:         slow worker buffers too many messages; ACK/s below SLO
Experiment A:       keep concurrency=2, change window=0
Experiment B:       keep window=0, test concurrency=4
Experiment C:       keep window=0, test concurrency=2-6
Selection criteria: queue age p95 < 10 s, ACK/s >= enqueue/s steadily,
                    no rise in redeliveries, DB pool retains headroom
Rollback when:      deadlocks/timeouts jump, p99 degrades, or DLQ spikes
```

Never change concurrency, prefetch, session transaction mode, and DB pool size all at once. Keep message size, producer rate, payload mix, broker, replica count, and ACK mode fixed across comparisons. When running a canary on **the same queue**, competing workers make samples non-independent; use reproducible workloads on a lab queue for quantitative conclusions.

### 9.3. Shutdown, Failover, and Indeterminate Commit Outcomes

During deployments or scale-down:

1. Stop accepting new messages via container lifecycle (managed by Spring) with an appropriate grace period.
2. Allow in-flight handlers to finish/commit within the shutdown budget.
3. If a pod is killed between DB commit and JMS ACK, the message may redeliver; inbox/idempotency is essential.
4. Never offload side effects to a thread pool and let `@JmsListener` return early: the container can ACK before the async task finishes.
5. Size the shutdown grace period from **p99 processing + JMS commit time**, not just `receiveTimeout`.

For Spring singleton beans, inject only **thread-safe** dependencies (e.g., `JdbcTemplate`, stateless services, bounded client pools). Store per-order processing state in DB transactions, never in shared fields on the listener bean.

## 10. Practice Questions and Common Pitfalls

### Exercise A — One Bean, How Many Sessions?

`DefaultJmsListenerContainerFactory.setConcurrency("3-7")` with a single `@JmsListener` method on a singleton bean, across 2 application pods.

**Question:** What is the configured maximum number of consumer invokers? Is one Session shared across all 14 threads?

*Solution guide:* At most **14 invokers** across the two pods when both hit max; each invoker has its own Session/consumer in standard native setups. Actual active counts may be lower and vary with load.

### Exercise B — Completion Order Differs From Send Order

Producer sends Created → Paid → Shipped; three listener invokers read the same queue. Paid commits before Created.

**Question:** Is this necessarily a broker bug? How do you preserve ordering per order?

*Solution guide:* No. Multiple Sessions running in parallel do not guarantee global completion order. Use `JMSXGroupID=orderId`, ensure the producer publishes in version order, process sequentially within each group, and enforce DB version checks/idempotency.

### Exercise C — Why Didn't an Error Redeliver?

Listener has `sessionTransacted=true`, yet code catches the exception, logs it, and returns normally.

**Question:** What will the container do, and how do you fix it?

*Solution guide:* The container may commit the local JMS Session because the callback returned normally. Rethrow retryable exceptions, or route permanently invalid messages to quarantine within an explicitly designed transaction.

### Exercise D — Does Adding Consumers Speed Up a Topic?

A topic has three **independent** subscriptions. The Analytics team increases `concurrency` from 1 to 3 on a factory without shared subscriptions configured.

**Question:** Does that guarantee the three subscribers split the messages 1/3 each?

*Solution guide:* No. Independent topic subscriptions follow publish-subscribe semantics and can each receive copies; you need provider-supported shared subscriptions, or a dedicated subscription queue for Analytics with multiple workers competing on that queue.

### Exercise E — Saturated Resources

Scaling from 4 to 12 invokers does not raise ACK/s; DB pool usage jumps from 60% to 100%, and timeouts/DLQ rise.

**Question:** Keep 12 or roll back? Which metrics prove the bottleneck?

*Solution guide:* Stop scaling or roll back; measure DB pool wait time, lock contention, SQL latency, commit latency, ACK/s, and queue age. Adding invokers cannot fix downstream saturation.

### Exercise F — Classic Prefetch vs. Artemis Window

Classic queue `prefetch=1000` causes a slow worker to hoard jobs; Artemis `consumerWindowSize=1MiB` can likewise buffer many messages.

**Question:** Which parameters should be changed to reduce skewed distribution, and why can't the two numbers be compared directly?

*Solution guide:* Test Classic `queuePrefetch=1` and Artemis `consumerWindowSize=0`, holding concurrency and ACK mode constant during benchmarks. Classic counts messages; positive Artemis windows count bytes.

### Exercise G — Verifying Dynamic Concurrency

Run `2-5`, generate a burst of 300 jobs, then let the queue drain. Observe Spring's scheduled/active consumer counts, Artemis `ConsumerCount`, ACK/s, and queue age.

**Question:** Why might active count stay at 2–3 even though max=5? Which parameters affect scaling up and down?

*Solution guide:* Max is a ceiling, not a fixed active count. Scaling depends on ready backlog, `receiveTimeout`, idle/task limits, `TaskExecutor`, prefetch, and real connections; observe metrics before tuning.

## 11. Official Documentation

1. Spring Framework — [Annotation-driven Listener Endpoints](https://docs.spring.io/spring-framework/reference/integration/jms/annotated.html): `@JmsListener`, `@EnableJms`, `DefaultJmsListenerContainerFactory`, and concurrency.
2. Spring Framework — [DefaultMessageListenerContainer Javadoc](https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/jms/listener/DefaultMessageListenerContainer.html): Session/consumer per invoker, `concurrentConsumers`/`maxConcurrentConsumers`, dynamic scheduling, and topic ordering warnings.
3. Spring Framework — [Using Spring JMS](https://docs.spring.io/spring-framework/reference/integration/jms/using.html): `SimpleMessageListenerContainer` vs. DMLC, native JMS transactions, recovery, and caching.
4. Spring Framework — [Receiving a Message](https://docs.spring.io/spring-framework/reference/integration/jms/receiving.html): listener container local JMS transactions, redelivery, and transaction limits with databases.
5. Spring Framework — [`JmsTemplate` Javadoc](https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/jms/core/JmsTemplate.html): `execute(ProducerCallback)` and Session callbacks.
6. Spring Boot — [JMS Support](https://docs.spring.io/spring-boot/3.5/reference/messaging/jms.html): `spring-boot-starter-artemis`, native broker, auto-configured ConnectionFactory/JmsTemplate, listener factories.
7. Spring Boot — [ConnectionFactoryUnwrapper Javadoc](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/jms/ConnectionFactoryUnwrapper.html): `unwrapCaching` for native factories.
8. Apache ActiveMQ Classic — [Prefetch Limit](https://activemq.apache.org/components/classic/documentation/what-is-the-prefetch-limit-for): prefetch message counts and slow consumers.
9. Apache ActiveMQ Artemis — [Consumer Flow Control](https://artemis.apache.org/components/artemis/documentation/latest/flow-control.html): byte-based `consumerWindowSize` and no-buffer mode.
10. Apache ActiveMQ Classic — [Message Groups](https://activemq.apache.org/components/classic/documentation/message-groups) and Artemis — [Message Grouping](https://artemis.apache.org/components/artemis/documentation/latest/message-grouping.html): `JMSXGroupID`, group ownership, and key-based ordering.
11. Jakarta Messaging — [Jakarta Messaging Specification 3.1](https://jakarta.ee/specifications/messaging/3.1/): semantics of Session, MessageConsumer, queue/topic, ACK, and transactions.

> **Takeaway:** Spring JMS `concurrency` increases **the number of independent consumer invokers/Sessions** in the listener container; it does not make a single Session multithreaded. That can raise throughput on a **queue**, yet never guarantees **global completion ordering** across all messages; for topics, re-verify subscription semantics. Size invokers using enqueue/ACK rates, p95 queue age, downstream capacity, and prefetch/window. For reliability, use transacted listeners, never ack manually or return early on failure, and protect business state with idempotency against redelivery.

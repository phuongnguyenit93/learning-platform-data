# Tuning Connections, Sessions, Producers, and Consumers

> **Chapter:** Performance  
> **Scope:** Optimizing the lifecycle and count of JMS objects on **ActiveMQ Classic** (OpenWire) and **ActiveMQ Artemis** (CORE), with Java 17+, Jakarta Messaging, and Spring Boot 3.x. The goal is to achieve required throughput/latency without causing connection churn, session contention, excessive consumer prefetch, or broker overload. The numbers below are **experimental starting points**, not universal optimal configurations.

## 1. Why "Adding More Consumers" Can Slow the System Down

Suppose an order-processing service has 3 replicas, an Artemis broker, a queue `orders.work`, and a downstream database allowing only **16 concurrent queries**. Each pod is configured with 16 listeners, totaling **48 consumers**. When backlog grows, every consumer pulls messages, yet most end up waiting for a DB connection. Result: high latency, many messages in *delivering* state, client memory occupied by prefetch, and consumer timeouts/retries.

The issue here is not an underpowered broker; **consumer count exceeds downstream processing capacity**.

```mermaid
flowchart LR
    P["Producer threads"] --> CF["JMS ConnectionFactory\ncache / pool"]
    CF --> C["Physical Connection(s)"]
    C --> S1["Session 1\none thread"]
    C --> S2["Session 2\none thread"]
    C --> S3["Session N\none thread"]
    S1 --> Pr["Producer reused"]
    S2 --> Co1["Consumer 1"]
    S3 --> CoN["Consumer N"]
    Pr --> B[("Broker queue")]
    B --> Co1
    B --> CoN
    Co1 --> D["Downstream DB/API\nshared capacity"]
    CoN --> D
```

The proper tuning order is:

1. **Reuse JMS resources instead of creating/destroying them repeatedly.**
2. **Enforce one-thread-per-session** when using the JMS API directly.
3. **Scale concurrency in a controlled manner**, based on actual DB/API/CPU throughput.
4. **Tune prefetch/window** according to processing time and fair distribution.
5. **Measure end-to-end throughput, latency, queue age, broker CPU/disk, and delivering counts** before scaling further.

Scaling from 4 to 32 consumers without measuring `p95` or `DeliveringCount` may simply shift backlog from the **broker queue** into **client buffers/in-flight**.

## 2. Distinguishing the Four Resource Types and Threading Constraints

| Resource | Created By | How It Can Be Reused | Impact of Scaling Up |
| --- | --- | --- | --- |
| `Connection` | `ConnectionFactory.createConnection()` | Can host multiple sessions; long-lived or pooled | Sockets, TLS/authentication, heartbeats, broker connection state |
| `Session` | `Connection.createSession(...)` | Reused **sequentially within one thread**; each worker usually has its own | Transaction/ack context and broker/session resources |
| `MessageProducer` | `Session.createProducer(...)` | Reused on the same session; can send many messages | Avoids producer creation overhead; bound to session/thread |
| `MessageConsumer` | `Session.createConsumer(...)` | Long-lived consumer bound to session/queue/subscription | Prefetch/credit buffers, broker dispatch, in-flight messages |

**A JMS Session is a single-threaded context.** Never share a single `Session` or `JMSContext` across multiple worker threads, even if every thread only sends. Per Jakarta Messaging, to process listener callbacks concurrently, create **multiple sessions**; each session serializes its own listener callbacks. `close()` is the specified threading exception when closing from another thread is needed.

```java
// WRONG: multiple tasks sharing one Session and MessageProducer.
Session sharedSession = connection.createSession(false,
        Session.AUTO_ACKNOWLEDGE);
MessageProducer sharedProducer =
        sharedSession.createProducer(queue);

ExecutorService executor = Executors.newFixedThreadPool(8);
for (int i = 0; i < 8; i++) {
    executor.submit(() -> {
        // Wrong: providers do not guarantee concurrent Session use.
        sharedProducer.send(sharedSession.createTextMessage("hello"));
    });
}
```

This is an **illustrative anti-pattern; do not run it**. Both `createTextMessage` and `send` touch the same session; wrapping the whole send section in `synchronized` avoids races but also **serializes all throughput**, defeating concurrency.

**Correct pattern:** multiple worker threads each with their **own Session + Producer or Consumer**, potentially **sharing one JMS Connection** if the provider permits multiple sessions and has been benchmarked. When using a connection pool, return resources to the pool after use and never store a session in a singleton accessed by multiple threads.

### Connection ≠ Session ≠ Consumer

For example, **one** physical connection with **8** sessions and **8** consumers is completely valid. A `Connection` does not necessarily map 1:1 to a dedicated socket per session. Conversely, one consumer can hold many **in-flight** messages due to prefetch without having finished processing them.

**Do not treat "pods × consumer concurrency" as a formula for TCP connection count.** Inspect `CachingConnectionFactory` wrappers, pools, listener containers, and provider behavior, and measure **actual active connections on the broker**.

## 3. Budgeting Concurrency from Load and Processing Time

In steady state, required workers can be estimated using the capacity relation:

\[
N_{\mathrm{concurrent}}\ \gtrsim\ \lambda \times W
\]

Where:

- `λ`: target throughput (messages/s).
- `W`: average processing time **per message at the consumer** (seconds), including DB/API and transaction.
- `N`: minimum concurrency needed to sustain throughput if the workload is parallelizable.

**Example:** target 600 msg/s with average 20 ms processing time per message gives `600 × 0.020 = 12` busy workers. Test **12–16** consumers and measure; **do not** assume 64 will automatically be faster. If the database pool has only 10 connections and each message holds 1 DB connection throughout processing, **10** may be the effective ceiling before redesigning batching or the DB pool.

This is an **estimate**, not a guaranteed formula. If service times are heavy-tailed, or under CPU saturation, lock contention, ordering constraints, large messages, or broker paging, measure `p95/p99` rather than relying on averages alone.

### Pre-Scaling Budget Table

| Variable | Illustrative Value | What to Verify |
| --- | ---: | --- |
| `replicas` | 3 | Is auto-scaling fast enough? |
| `minConsumersPerPod` | 2 | Idle cost and burst latency |
| `maxConsumersPerPod` | 6 | Fleet peak up to **18** queue consumers |
| DB pool per pod | 6 | Total DB connections permitted by the server |
| System-wide downstream HTTP concurrency | 16 | Is there a shared rate limit? |
| Expected physical JMS connections | 1–3/pod | Does cache/pool open extra connections when scaling? |
| Prefetch/window | Set by processing speed | How many messages/bytes sit on the client? |

**The effective ceiling** is usually the minimum of: downstream capacity, effective CPU, DB pool, broker dispatch, queue `max-consumers` limit, and connection budget. When increasing workers stops raising ACK rate while `DeliveringCount`, GC, and DB waits climb, you have passed the "knee" of the throughput curve.

## 4. Connections: Prefer Reuse Over Per-Message Creation

### 4.1. Why Connection Churn Is Expensive

`ConnectionFactory.createConnection` may involve socket connect, SSL/TLS handshake, login, provider session negotiation, failover/reconnect, and broker-side resource allocation. Creating a connection per message increases:

- Open/closing sockets, `TIME_WAIT` entries, and file descriptors.
- Authentication/TLS CPU and control traffic.
- Broker connection events, management objects, and cleanup.
- Send latency without parallelizing consumer-side DB work.

**Do not benchmark message throughput in an open/close connection loop** if production uses long-lived connections; that measures handshakes rather than JMS sends.

### 4.2. One Connection with Multiple Sessions: When Is It Suitable?

In many JMS clients, **one long-lived connection** is an effective baseline for a producer service. Creating one session per worker thread achieves concurrency without opening N sockets.

However, a single connection is also a **shared failure/transport bottleneck**: if the socket saturates, all sessions suffer. When throughput or serialization hits a ceiling on one connection, test **2–4 connections** in a pool and measure before increasing further. Do not assume one connection equals one CPU core or one consumer.

### 4.3. Connection Pools vs. Spring Caching

| Mechanism | Nature | When to Use |
| --- | --- | --- |
| **Long-lived Connection + Dedicated Sessions** | You manage resource lifecycles manually | Plain Java JMS needing exact control |
| `CachingConnectionFactory` | Spring caches connection/session/producers (per options) to cut recreation | Spring `JmsTemplate` with relatively steady send traffic |
| `JmsPoolConnectionFactory` (`pooled-jms`) | Pools physical connections, sessions, and producers with explicit caps | Many producer threads, bursts, needing strict limits |
| `DefaultMessageListenerContainer` | Long-lived listeners, each invoker using its own session/consumer with lifecycle caching | Consumer services using `@JmsListener` |

**Do not stack multiple caching/pooling layers arbitrarily.** `CachingConnectionFactory` with `cacheConsumers=true` can hold prefetched messages on an idle consumer, especially with short-lived `receive` calls; most systems should **not pool consumers arbitrarily**. `DefaultMessageListenerContainer` with `CACHE_CONSUMER` differs: the consumer is **bound to a long-lived listener invoker**, not returned to an arbitrary pool after each receive call.

### 4.4. Spring Boot 3.x — Enable Pooling Only When Needed

Artemis native CORE baseline (without `pooled-jms`):

```yaml
spring:
  artemis:
    mode: native
    broker-url: "tcp://localhost:61616"
    user: ${ARTEMIS_USER}
    password: ${ARTEMIS_PASSWORD}
  jms:
    cache:
      enabled: true
      session-cache-size: 5
      producers: true
      consumers: false
```

`session-cache-size=5` configures Spring's **session resource cache**, **not** 5 broker connections or 5 consumers. Measure actual resources when multiple threads request sessions.

Under high concurrent producer load where physical connections must be capped, use the **alternative** configuration below only after adding `org.messaginghub:pooled-jms` (let the BOM manage the version where available):

```xml
<dependency>
    <groupId>org.messaginghub</groupId>
    <artifactId>pooled-jms</artifactId>
</dependency>
```

```yaml
spring:
  artemis:
    mode: native
    broker-url: "tcp://localhost:61616"
    user: ${ARTEMIS_USER}
    password: ${ARTEMIS_PASSWORD}
    pool:
      enabled: true
      max-connections: 3
      max-sessions-per-connection: 16
      block-if-full: true
      block-if-full-timeout: 2s
  jms:
    cache:
      enabled: false
```

`max-connections` caps physical connections **per pool instance**, **not** across the entire application fleet and not consumer count. With 4 pods capped at 3, this pool group alone can open up to 12 connections, while listeners/admin tools may open additional ones.

**Do not interpret pool size 3 as a maximum throughput of 3 concurrent messages.** Each connection can serve multiple sessions, bounded by `max-sessions-per-connection`, provider semantics, and pool allocation behavior. Verify actual `block-if-full-timeout` behavior in your library version when the pool is exhausted.

For Classic OpenWire, replace the starter and `spring.artemis.*` with `spring.activemq.*`; Spring Boot supports `spring.activemq.pool.*` with the same concept. **Do not pull both Classic and Artemis starters** into one build just to test performance.

## 5. Session: The Actual Unit of JMS Concurrency

### 5.1. A Session Can Host Multiple Producers/Consumers Yet Remains Serialized

A `Session` scopes:

- Factory for creating `Message`, `Producer`, and `Consumer`.
- Sequential processing chain on the session and local JMS transactions.
- Receive and ACK/commit per session.
- `MessageListener` callbacks serialized per session.

If one session has **3 consumers** receiving via callbacks, they do not automatically spawn 3 parallel processing threads. Adding consumers on the same session may **not increase handler throughput**; to achieve parallel delivery, create multiple sessions.

### 5.2. Transaction Batch Size Also Affects Throughput

Suppose each worker session sends 1,000 persistent messages:

- Committing **every 1 message** incurs many network/storage round trips.
- Committing **every 50 messages** can boost throughput by amortizing overhead.
- Committing **every 1,000 messages** increases the number of messages per transaction, recovery state, and batch-wide redelivery risk on error.

The goal is a batch size large enough to amortize overhead yet small enough to bound latency, lock duration, and duplicate surface. Measure `commit latency p95` and rollback/replay counts rather than picking from a generic table.

**Loss boundary:** increasing throughput by disabling durability, skipping ACKs, or using async sends **changes delivery guarantees**; never group those tests alongside a persistent + transacted benchmark.

## 6. Producer: Reuse per Session, Do Not Create per Send

In plain Java JMS, a `MessageProducer` can be created once on a session and send many messages. Two choices:

- **Destination-bound producer:** `session.createProducer(queue)` then `producer.send(message)` — explicit destination, good for fixed flows.
- **Anonymous producer:** `session.createProducer(null)` then `producer.send(queue, message)` — reusable across destinations when appropriate for the producer/session.

A producer **inherits the session's threading constraints**. Just because a producer object can be long-lived does not mean it can be placed in a singleton shared by 20 threads on the same session.

### 6.1. Java 17 Artemis Example: 1 Connection, 4 Sessions, 4 Producers

**Prerequisites:** Test Artemis CORE broker with anycast queue `perf.orders`. Maven:

```xml
<dependency>
    <groupId>org.apache.artemis</groupId>
    <artifactId>artemis-jakarta-client</artifactId>
    <version>2.57.0</version>
</dependency>
```

> Starting with Artemis **2.50.0**, the official Maven groupId is `org.apache.artemis`; the code uses **2.57.0** as an example. Choose a version compatible with your broker and project BOM; never mix different client versions on the same classpath.

File `ProducerConcurrencyProbe.java` (Java 17):

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import jakarta.jms.Connection;
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSException;
import jakarta.jms.MessageProducer;
import jakarta.jms.Queue;
import jakarta.jms.Session;
import jakarta.jms.TextMessage;

import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public final class ProducerConcurrencyProbe {
    private static final int WORKERS = 4;
    private static final int MESSAGES_PER_WORKER = 2_000;
    private static final int COMMIT_EVERY = 50;

    public static void main(String[] args) throws Exception {
        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(required("ARTEMIS_URL"));
        ExecutorService executor =
                Executors.newFixedThreadPool(WORKERS);

        try (Connection connection = factory.createConnection(
                required("ARTEMIS_USER"), required("ARTEMIS_PASSWORD"))) {
            // Producer-only: connection.start() is not required.
            long begin = System.nanoTime();

            List<Future<Integer>> futures = new ArrayList<>();
            for (int worker = 0; worker < WORKERS; worker++) {
                final int workerId = worker;
                futures.add(executor.submit(
                        () -> publishWorker(connection, workerId)));
            }

            int sent = 0;
            for (Future<Integer> future : futures) {
                sent += future.get(); // Propagates error if a worker fails.
            }

            double seconds =
                    (System.nanoTime() - begin) / 1_000_000_000.0;
            System.out.printf(
                    "committed=%d time=%.3fs throughput=%.1f msg/s%n",
                    sent, seconds, sent / seconds);
        } finally {
            executor.shutdownNow();
            executor.awaitTermination(10, TimeUnit.SECONDS);
        }
    }

    private static int publishWorker(Connection connection, int id)
            throws JMSException {
        // Session + producer belong exclusively to the current worker thread.
        try (Session session = connection.createSession(
                     true, Session.SESSION_TRANSACTED);
             MessageProducer producer = session.createProducer(
                     session.createQueue("perf.orders"))) {
            producer.setDeliveryMode(DeliveryMode.PERSISTENT);

            int pending = 0;
            try {
                for (int n = 0; n < MESSAGES_PER_WORKER; n++) {
                    String eventId = id + "-" + n;
                    TextMessage message =
                            session.createTextMessage("order-" + eventId);
                    message.setStringProperty("eventId", eventId);
                    producer.send(message);
                    pending++;

                    if (pending == COMMIT_EVERY) {
                        session.commit();
                        pending = 0;
                    }
                }
                if (pending > 0) {
                    session.commit();
                }
                return MESSAGES_PER_WORKER;
            } catch (JMSException | RuntimeException failure) {
                try {
                    session.rollback();
                } catch (JMSException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }
    }

    private static String required(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing " + key);
        }
        return value;
    }
}
```

**Structural correctness:**

1. `ExecutorService` has **4 threads**, each creating **one Session** and **one Producer**.
2. All sessions share one `Connection`; actual parallelism depends on client transport, broker, journal, and CPU.
3. `Session.SESSION_TRANSACTED` + `session.commit()` sends persistent messages in batches of 50.
4. `Future.get()` forces the caller to observe exceptions; if one worker fails, total message count **must not be reported as successful**. When commit outcome is uncertain after connection loss, reconcile by `eventId` instead of assuming the whole batch rolled back.
5. This is a **producer throughput probe**; it does not prove consumers can drain at the same rate. Running without a consumer builds backlog on the broker; bound message/backup counts and clean up per lab runbook.

**Maven note:** Artemis's pre-2.50.0 groupId `org.apache.activemq` moved to `org.apache.artemis`. Use official coordinates and verify BOM/client–broker compatibility rather than mixing client versions just because artifact names look similar.

### 6.2. Testing One Variable at a Time

| Test | Held Constant | Varied |
| --- | --- | --- |
| A | Single connection, payload/commit mode | `WORKERS` 1, 2, 4, 8 |
| B | `WORKERS=4`, payload | Connections 1, 2, 4 via pool/partitioned workers |
| C | `WORKERS=4`, 1 connection | `COMMIT_EVERY` 1, 10, 50, 100 |
| D | `WORKERS=4`, batch 50 | Payload 1 KiB, 32 KiB, 256 KiB |
| E | Same broker/client | Concurrent consumer running and steady queue depth |

Record **broker CPU/disk IOPS, journal fsync, producer latency, queue growth, and GC** for each case. If adding workers stops increasing throughput, the bottleneck may be the broker journal or flow control; opening 100 more connections will not fix it.

## 7. Consumer: Scale Parallelism While Controlling Prefetch/Window and Ordering

### 7.1. Queues vs. Topics

- On a **queue**, multiple consumers are **competing consumers**, each message normally going to one consumer. Adding consumers parallelizes independent work.
- On a **topic**, adding another non-shared subscription usually creates a **duplicate stream of messages for another subscriber**, not shared work distribution. Never apply a queue's `concurrency=8` setting to a topic without a **shared subscription** design and provider support.
- If ordering per key/aggregate is needed, adding consumers can break global ordering. Consider `JMSXGroupID` and group affinity if supported by the broker, while still measuring hot keys.

### 7.2. ActiveMQ Classic: Prefetch Measured in **Messages**

The Classic OpenWire client defaults to a queue prefetch of **1000 messages**. A slow consumer can pre-receive many messages, leaving a newly started fast consumer **with no work** even though backlog has been dispatched.

Example Classic client configuration for slow handlers using the **OpenWire**-specific query parameter:

```text
tcp://localhost:61616?jms.prefetchPolicy.queuePrefetch=10
```

Setting via Java Classic client is also supported:

```java
// ActiveMQ Classic client, version compatible with the app's JMS API.
ActiveMQConnectionFactory factory =
        new ActiveMQConnectionFactory("tcp://localhost:61616");
factory.getPrefetchPolicy().setQueuePrefetch(10);
```

Here `ActiveMQConnectionFactory` is `org.apache.activemq.ActiveMQConnectionFactory`, not the Artemis factory.

| `queuePrefetch` | Best For | Risks |
| --- | --- | --- |
| `1` | Slow handlers needing fair distribution across consumers | More round trips, throughput may drop |
| `10–50` | Medium handlers balancing throughput/fairness | Must benchmark against payload and latency |
| `1000` | Very fast/batched handlers where large buffers are acceptable | Slow consumer can hoard hundreds/1,000 messages |
| `0` | Pull/poll one message at a time in Classic | May hurt push efficiency/latency at high throughput |

**Do not assume 1000 is always wrong**: for tiny messages and ultra-fast consumers, large prefetch lowers overhead. But in a system taking 200 ms/message on DB calls, it can scatter tens of thousands of messages across client buffers.

### 7.3. Artemis CORE: Consumer Window Measured in **Bytes**

The Artemis client uses `consumerWindowSize`, not `queuePrefetch`. Core documentation specifies a default **1 MiB buffer per consumer** unless overridden.

Artemis URI example:

```text
tcp://localhost:61616?consumerWindowSize=65536
```

`65536` is **64 KiB**. For 8 KiB messages, this roughly corresponds to about eight messages in the window by size, though **there is no guarantee of exactly eight** due to framing, credits, and internal encoding.

| `consumerWindowSize` | Meaning | Scenario |
| --- | --- | --- |
| `0` | No client-side pre-buffering | Slow handlers, prioritizing fairness |
| `65536` | ~64 KiB window | Small balance for medium messages |
| `1048576` | ~1 MiB (typically default) | General throughput |
| `-1` | Unbounded client-side buffering | Benchmarks with very fast consumers only; high memory risk |

**Do not use Classic's `queuePrefetch=10` on an Artemis CORE URI.** Those parameters belong to two different client protocols and use different units.

### 7.4. Estimating Client-Side Buffering

With 24 consumers:

- Classic prefetch `1000`, 20 KiB average message: rough upper bound `24 × 1000 × 20 KiB ≈ 469 MiB` of dispatched/preloaded data, **excluding object overhead**.
- Artemis window `64 KiB`/consumer: rough budget `24 × 64 KiB = 1.5 MiB`, though a large message, protocol overhead, and provider buffering can exceed a naive estimate.

**These are not hard heap caps.** Delivered/unacked message counts and flow-control credits are the real evidence; do not infer from a single Java heap profiler snapshot.

## 8. Java Consumer: Dedicated Sessions Sharing One Connection

Example `ConsumerConcurrencyProbe.java`, using the same Maven Artemis Jakarta JMS dependency as the producer. Run on a **test broker** queue `perf.orders` after seeding a bounded backlog.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import jakarta.jms.Connection;
import jakarta.jms.JMSException;
import jakarta.jms.Message;
import jakarta.jms.MessageConsumer;
import jakarta.jms.Queue;
import jakarta.jms.Session;

import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public final class ConsumerConcurrencyProbe {
    private static final int WORKERS = 4;
    private static final long DURATION_MS = 20_000L;

    public static void main(String[] args) throws Exception {
        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(required("ARTEMIS_URL"));
        ExecutorService executor =
                Executors.newFixedThreadPool(WORKERS);

        try (Connection connection = factory.createConnection(
                required("ARTEMIS_USER"), required("ARTEMIS_PASSWORD"))) {
            connection.start(); // Receive requires a started connection.

            long start = System.nanoTime();
            long deadline = start +
                    TimeUnit.MILLISECONDS.toNanos(DURATION_MS);

            List<Future<Integer>> futures = new ArrayList<>();
            for (int i = 0; i < WORKERS; i++) {
                futures.add(executor.submit(
                        () -> drainWorker(connection, deadline)));
            }

            int acked = 0;
            for (Future<Integer> future : futures) {
                acked += future.get();
            }

            double seconds =
                    (System.nanoTime() - start) / 1_000_000_000.0;
            System.out.printf(
                    "acked=%d duration=%.2fs rate=%.1f msg/s%n",
                    acked, seconds, acked / seconds);
        } finally {
            executor.shutdownNow();
            executor.awaitTermination(10, TimeUnit.SECONDS);
        }
    }

    private static int drainWorker(
            Connection connection, long deadlineNs) throws JMSException {
        try (Session session = connection.createSession(
                     true, Session.SESSION_TRANSACTED)) {
            Queue queue = session.createQueue("perf.orders");
            try (MessageConsumer consumer = session.createConsumer(queue)) {
                int count = 0;

                while (System.nanoTime() < deadlineNs
                        && !Thread.currentThread().isInterrupted()) {
                    Message message = consumer.receive(250L);
                    if (message == null) {
                        continue;
                    }

                    try {
                        // Lab only: production needs validation + DB write
                        // before session.commit().
                        String eventId =
                                message.getStringProperty("eventId");
                        if (eventId == null) {
                            throw new JMSException("Missing eventId");
                        }

                        session.commit(); // ACK for this message.
                        count++;
                    } catch (JMSException | RuntimeException failure) {
                        try {
                            session.rollback();
                        } catch (JMSException rollbackFailure) {
                            failure.addSuppressed(rollbackFailure);
                        }
                        throw failure;
                    }
                }
                return count;
            }
        }
    }

    private static String required(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing " + key);
        }
        return value;
    }
}
```

**Probe properties:**

- One connection receiving with **4 active sessions/consumers** in parallel; each session is used solely by its own thread.
- Each message is committed individually to make ACK counting straightforward; production may choose another batch size after testing reliability.
- `consumer.receive(250L)` is a receive wait timeout, **not** a prefetch/window size.
- The probe performs no external side effects, so it can run **much** faster than a real DB handler. Never use this probe's output to directly forecast production throughput.
- If `Future.get()` throws an exception, **do not** assume every message rolled back; inspect queue/transactions on the broker.
- Run on a test queue because `receive` + `commit` **consumes and removes messages from the queue**, unlike inspecting with a `QueueBrowser`.

To evaluate consumer count, run `WORKERS=1,2,4,8` sequentially against **fresh datasets** and a controlled backlog, rather than comparing 8 workers draining a nearly empty queue against 1 worker draining a full queue.

## 9. Spring JMS: Tuning Listener Concurrency Within the Right Scope

In Spring Boot, `@JmsListener` typically relies on `DefaultMessageListenerContainer`, allowing multiple consumer invokers to operate within a concurrency range.

### 9.1. App-Wide Configuration via Properties

```yaml
spring:
  jms:
    listener:
      min-concurrency: 2
      max-concurrency: 6
      session:
        transacted: true
    cache:
      consumers: false
```

These properties configure concurrency **for the default listener container factory**, not a fleet-wide consumer cap.

- `min-concurrency=2`: each listener container keeps at least 2 consumers.
- `max-concurrency=6`: the container can scale up to 6 consumers under load, not necessarily running 6 at all times.
- `session.transacted=true` uses a local JMS session transaction to ACK after the handler succeeds; it does not atomically enlist a database transaction with JMS.
- `cache.consumers=false` on Spring's caching factory avoids holding idle consumers. The listener container has its **own** consumer reuse mechanism and should not be confused with a generic consumer pool.

If there are **2 `@JmsListener` endpoints** across **3 pods**, each with max 6, the theoretical total reaches **2 × 3 × 6 = 36 consumers**. Do not read `6` in properties and assume the entire system has at most 6 consumers.

### 9.2. Customizing a Specific Listener

```java
import org.springframework.jms.annotation.JmsListener;
import org.springframework.stereotype.Component;

@Component
public class OrderListener {
    @JmsListener(
        destination = "orders.work",
        concurrency = "2-6")
    public void handle(String payload) {
        // Must validate, execute DB/API work, and deduplicate here.
        // Do not spawn an async task and return before it finishes
        // if JMS ACK/commit happens when the method returns.
    }
}
```

`concurrency="2-6"` on the annotation sets endpoint-specific concurrency and overrides the default container setting. For **non-shared** topic subscriptions, do not raise concurrency this way if each publication must be processed once; queues are the standard competing-consumers model.

### 9.3. `CachingConnectionFactory` and Listener Containers

Two layers are frequently confused:

- Spring Boot typically caches `JmsTemplate` resources via `CachingConnectionFactory`.
- `DefaultMessageListenerContainer` has its own **cache levels** (`CACHE_CONNECTION`, `CACHE_SESSION`, `CACHE_CONSUMER`); the consumer is retained for the lifecycle of the listener invoker.

Do not set `spring.jms.cache.consumers=true` and invoke `receiveAndConvert` from dozens of HTTP threads assuming you have a safe *consumer pool*. Consumers maintain their own prefetch buffers; a consumer returned to a cache can retain unprocessed messages.

If using XA/JTA, caching sessions/consumers can affect enlistment and recovery; design according to your transaction manager instead of blindly applying `CACHE_CONSUMER` everywhere.

## 10. Producer vs. Consumer: Bottleneck-Based Tuning Table

| Observation | What to Increase First? | What Not to Do |
| --- | --- | --- |
| High producer latency from opening connections repeatedly | Reuse connections, sessions/producers; bounded cache/pool | Open a new `Connection` per message |
| Producer throughput scales with workers then stops | Measure journal, credits, broker CPU, locks | Keep scaling to hundreds of sessions without measuring |
| Queue backlog grows, consumer CPU idle, DB has headroom | Increase consumers/sessions gradually | Increase connection count before finding the bottleneck |
| Consumer CPU/DB saturated | Batch/optimize handler, increase downstream capacity | Add more consumers just to inflate `DeliveringCount` |
| One consumer hoards prefetched messages | Lower Classic `queuePrefetch` or Artemis `consumerWindowSize` | Change `receiveTimeout` thinking it fixes fairness |
| Consumer threads block on slow external API | Timeouts/circuit breakers, bounded concurrency | Spawn unbounded threads |
| Topic delivers each event multiple times after scaling | Check shared vs non-shared subscription semantics | Apply queue tuning to topics |
| Per-orderId ordering breaks | Consumer groups/partitions/`JMSXGroupID` per provider | Add consumers and promise queue-wide order |
| Broker hits connection cap | Count physical sockets, reuse/pool properly | Raise `maximumConnections`/`connectionsAllowed` indefinitely |
| Pool waits long for sessions | Measure pool saturation, worker count, and session lifetime | Enable two layers of pool + cache and raise max limits |
| High throughput but bad p99 latency | Lower batch/prefetch, reduce saturation; measure queue age | Maximize msg/s while ignoring SLOs |

**On ActiveMQ Classic:** monitor dispatch prefetch/cursors, broker memory/store usage, and queue consumers. **On Artemis:** monitor consumer credits/window, delivering count, address size, paging, and journal I/O. Metric names differ, but the capacity questions are equivalent.

## 11. Designing Benchmarks Without Fooling Yourself

### 11.1. Independent Variables and Fixed Conditions

Pick a representative workload, for example:

```text
Broker:            Artemis CORE, persistent journal enabled
Queue:             perf.orders (pre-created)
Producer:          persistent TextMessage, 1 KiB payload
Consumer:          transacted, simulating 10 ms/message DB work
Warm-up:           60 s
Measurement:       180 s
Replicas:          3
Concurrency sweep: 1, 2, 4, 8 consumers/pod
Window sweep:      0, 64 KiB, 1 MiB
```

Do not compare a `NON_PERSISTENT + AUTO_ACK` run against `PERSISTENT + TRANSACTED` to determine the optimal producer count; **those are two different durability contracts**. Keep message size, routing, connection factory config, machine load, CPU quota, disk persistence, and producer msg/s constant.

Run at least two modes:

1. **Open-loop controlled ingress:** producer emits at a fixed rate; measure whether consumers keep backlog stable or if it grows. Good for testing peak capacity.
2. **Saturated throughput:** producer pushes until a component saturates; measure peak throughput and latency impact. Never use this alone for SLOs.

### 11.2. Mandatory Metric Set

| Metric | Interpretation |
| --- | --- |
| `enqueue/s` and `ack/s` | Ingress and JMS processing completion |
| End-to-end `p50/p95/p99 latency` | Time from event creation to business commit; synchronize clocks or use one timebase |
| Queue depth and **oldest message age** | Is backlog actually draining? |
| `ConsumerCount`, `DeliveringCount` | How many consumers exist, how many messages are delivered but unacked |
| Active broker connections/sessions | Are pools/caches leaking connections? |
| Client JVM heap/GC and threads | How much overhead do buffers/prefetch and session objects cause? |
| Broker CPU, disk IOPS, journal fsync | Is the bottleneck truly in the message store? |
| DB/API pool wait, error/timeout rate | Is downstream limiting throughput? |
| Redelivery/rollback/DLQ | Higher throughput with rising errors may be a regression |

### 11.3. Example **Simulated** Results Table (Not an Executed Benchmark)

| Consumers/pod × 3 pods | ACK/s | p99 latency | DB pool wait p95 | Assessment |
| ---: | ---: | ---: | ---: | --- |
| 1 × 3 = 3 | 210 | 1,100 ms | 0 ms | Under-provisioned concurrency |
| 2 × 3 = 6 | 405 | 620 ms | 3 ms | Headroom remaining |
| 4 × 3 = 12 | 598 | 410 ms | 12 ms | Near sweet spot |
| 8 × 3 = 24 | 601 | 1,450 ms | 310 ms | DB saturated, heavy queueing |

**Do not choose 24** just because ACK/s is 601 vs 598: the throughput gain is negligible while p99 degrades severely. With this simulated data, 12 fleet-wide consumers is the better candidate, followed by stability testing over time, error rate checks, and burst tests.

### 11.4. Safe Change Methodology

1. Capture a baseline over at least one representative load cycle.
2. Change **one variable**: consumers, sessions, connections, producer reuse, prefetch, or batch commit.
3. Wait for warm-up and stable connection/consumer counts before measuring.
4. Capture full throughput, p95/p99, queue age, broker/DB resources, and errors.
5. Repeat multiple times (at least 3 in lab) and pick levels with low variance.
6. Canary in production with backlog caps and a rollback plan; never scale all pods simultaneously.
7. Save chosen settings alongside measurement conditions as a baseline for future broker/client upgrades.

## 12. Hands-On Diagnosis of Common Anti-Patterns

### Lab A — One Session Shared Across Threads

1. Inspect the **WRONG** snippet in Section 2 and identify which threads can concurrently call `createTextMessage`/`send` on the same session.
2. Refactor to one session + producer **per worker**, or use `JmsTemplate` with properly configured ConnectionFactory caching/pooling.
3. Ensure producers/sessions close in `finally` or try-with-resources, and avoid closing the connection before workers finish.

**PASS:** no concurrent execution path shares a session; worker count has an explicit bound.

### Lab B — Scaling Producer Workers

1. With `ProducerConcurrencyProbe`, run `WORKERS=1,2,4,8`; keep batch=50 and payload fixed.
2. Record elapsed time, committed messages, and broker metrics for connections/sessions/producers.
3. Verify that with 1 physical connection, session count rises while connection count does not rise proportionally.
4. If throughput flattens while broker journal/CPU are high, stop adding workers blindly.

**PASS:** throughput curve plotted alongside evidence of physical connections vs session count.

### Lab C — Consumer Fairness When Prefetch Is Too Large

1. Classic test: start consumer A with queue prefetch=1000, send 100 messages, then start consumer B; observe B may get no messages because A already prefetched them.
2. Set `queuePrefetch=1` or `10`, restart consumers, and repeat the workload; compare distribution and throughput.
3. Artemis test: compare `consumerWindowSize=1048576` against `0`/`65536` when two consumers process at different speeds.
4. Record `DeliveringCount`, queue age, and processed messages per consumer, not just total ACK/s.

**PASS:** demonstrated that buffering can trap messages on a slow client; distinguished message units (Classic) from byte units (Artemis).

### Lab D — Spring Listener Concurrency

1. With `@JmsListener(concurrency="2-6")` across 3 pods, verify actual consumer count via Artemis Console/JMX.
2. Test increasing concurrency on the same queue; ensure queue `max-consumers` (if set) and DB pool have headroom.
3. Compare business p95/p99 latency and DB wait at 2, 4, and 6 max consumers/pod.
4. Add a second `@JmsListener` for another queue and recalculate total consumers per pod.
5. Test topics separately: raise concurrency only after verifying shared subscription semantics.

**PASS:** accurately calculated total consumers as endpoints × pods and located the saturation point where throughput stops rising.

### Lab E — Caching/Pooling

1. Measure a Spring Boot `CachingConnectionFactory` baseline with `session-cache-size=5`.
2. Switch to the **alternative** `pooled-jms` configuration with `max-connections=3`, `max-sessions-per-connection=16`, and no external caching layer enabled.
3. Burst producer threads past pool capacity; observe wait times, timeouts, pool-exhausted errors, and actual physical connections.
4. Verify zero connection/session leaks after thousands of sends.
5. Distinguish `JmsTemplate` sends from `@JmsListener` receives; do not attempt to "pool" JMS consumers arbitrarily.

**PASS:** resource counts stay bounded; throughput/latency compared against baseline under identical workload.

## 13. Pre-Production Parameter Selection Checklist

- [ ] Defined throughput and **p95/p99 end-to-end latency** SLOs; measured errors/duplicates too.
- [ ] Distinguished connections, sessions, producers, and consumers; **Session/JMSContext is single-threaded**.
- [ ] No connection/session/producer creation and teardown per message on the hot path.
- [ ] Chosen producer worker count based on CPU, journal, broker flow control, and service demand.
- [ ] Scaled physical connections only after proving one connection is an actual bottleneck.
- [ ] Dedicated session + producer per worker; no unsafe concurrent sharing of mutable JMS resources.
- [ ] Sized consumer concurrency from target throughput, processing time, and **downstream pool limits**.
- [ ] Multiplied concurrency by **pods and listener endpoints**, not just a single annotation.
- [ ] Designed queue competition and topic subscriptions separately; accounted for ordering/message groups.
- [ ] Tuned Classic `queuePrefetch` in **messages** and Artemis `consumerWindowSize` in **bytes**.
- [ ] Verified prefetch/window is not hiding most of the backlog in client memory while the queue looks empty.
- [ ] Distinguished caching from pooling; no unmeasured nested caching/pooling.
- [ ] Did not sacrifice persistence, ACKs, or transactions just for prettier msg/s numbers.
- [ ] Monitored broker/client connections, sessions, consumers, inflight/delivering, heap/GC, and disk/DB latency.
- [ ] Recorded 1/2/4/8 consumer or producer sweep tables, baseline, and rollback plan.
- [ ] Validated heavy loads on a test broker rather than copying example numbers straight to production.

## References

1. [Jakarta Messaging 3.1 — Session](https://jakarta.ee/specifications/messaging/3.1/apidocs/jakarta.messaging/jakarta/jms/session): single-threaded context, producers/consumers, and threading.
2. [Jakarta Messaging 3.1 — Specification](https://jakarta.ee/specifications/messaging/3.1/jakarta-messaging-spec-3.1.html): `Session`/`JMSContext` restrictions and callback concurrency.
3. [ActiveMQ Classic — Performance Tuning](https://activemq.apache.org/components/classic/documentation/performance-tuning): prefetch and producer/consumer optimization.
4. [ActiveMQ Classic — What is the Prefetch Limit For?](https://activemq.apache.org/components/classic/documentation/what-is-the-prefetch-limit-for): queue prefetch, fairness, and consumer pooling caveats.
5. [ActiveMQ Artemis — Performance Tuning](https://artemis.apache.org/components/artemis/documentation/latest/perf-tuning.html): reusing Connection/Session/Producer/Consumer and throughput trade-offs.
6. [ActiveMQ Artemis — Flow Control](https://artemis.apache.org/components/artemis/documentation/latest/flow-control.html): `consumerWindowSize`, `producerWindowSize`, and client-side buffering.
7. [Spring Boot — JMS Messaging](https://docs.spring.io/spring-boot/reference/messaging/jms.html): `CachingConnectionFactory` and `pooled-jms` for Classic/Artemis.
8. [Spring Boot — Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/): `spring.jms.listener.*`, `spring.jms.cache.*`, and `spring.artemis.pool.*`.
9. [Spring Framework — Using Spring JMS](https://docs.spring.io/spring-framework/reference/6.2/integration/jms/using.html): listener containers, caching, and transactions.

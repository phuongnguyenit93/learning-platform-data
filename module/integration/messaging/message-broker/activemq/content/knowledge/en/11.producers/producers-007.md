# Reusing Connections, Sessions, and Producers Instead of Creating Them per Message

> **Chapter:** Producer  
> **Scope:** ActiveMQ Classic and ActiveMQ Artemis with Java/JMS applications. This lesson focuses on producer-side resource lifecycles, thread safety, bounded caches/pools, and effects on throughput/latency.

## 1. The problem: creating a full JMS resource stack on every `send()`

Suppose an order service sends 5,000 events per second. A deceptively simple approach executes the entire cycle below **for every event**:

```text
createConnection()
  -> createSession()
  -> createProducer()
  -> createTextMessage()
  -> send()
  -> close producer / session / connection
```

This mixes the **connection lifecycle** (long-lived) with the **message lifecycle** (short-lived). The typical result is wasted resources, excessive TCP connections and auth handshakes, elevated broker pressure, and higher per-send latency. Under rising load, this creates a vicious cycle: slower sends → more concurrent waiting requests → more connections opened → even more broker overload.

Reorganize as follows:

```mermaid
flowchart TB
  F["ConnectionFactory<br/>shared configuration"] --> C["1 Long-lived Connection<br/>in the application"]
  C --> S1["Session worker 1"]
  C --> S2["Session worker 2"]
  C --> S3["Session worker 3"]
  S1 --> P1["MessageProducer 1"]
  S2 --> P2["MessageProducer 2"]
  S3 --> P3["MessageProducer 3"]
  P1 --> M1["Many Messages sent sequentially"]
  P2 --> M2["Many Messages sent sequentially"]
  P3 --> M3["Many Messages sent sequentially"]
```

**Principle:** Reuse `ConnectionFactory`, `Connection`, and `Session`–`MessageProducer` pairs within an appropriate scope; **create a new `Message` for each event**. In particular, a `Session` is a single-threaded context under JMS, so never share one global session across concurrent requests calling `send()`.

## 2. Cost of each resource

| Resource | Cost/role | Appropriate lifecycle | Should it be shared across threads? |
|---|---|---|---|
| `ConnectionFactory` | Holds client config, endpoints, authentication, TLS, reconnect | Bean/singleton per broker config | Commonly shared as a factory; check implementation guarantees |
| `Connection` | Manages logical connection to broker, TCP/TLS transport, authentication, associated sessions | Long-lived per app instance, or pool-managed | **Can** serve multiple sessions running on different threads |
| `Session` | JMS ordering and transaction/acknowledgment context; creates Messages/Producers | One sequential worker thread, or controlled borrow/return from a pool | **Must NOT be used concurrently** from multiple threads |
| `MessageProducer` | Message sender bound to a `Session` and default destination | Reused alongside its session, usually for the same destination | Do not use concurrently across threads when owning session is non-thread-safe |
| `Message` | Data and metadata for a single event | Created per send | Never share mutable messages across concurrent sends |

### 2.1. Why should a connection be long-lived?

Opening a new connection can involve TCP setup, protocol negotiation, authentication, TLS, and broker resource registration. Large connection counts consume sockets, threads/event loops, memory, heartbeats, and administrative quotas.

One JMS connection can host **multiple sessions**. This is the natural unit of sharing for a producer application with multiple parallel sender workers. Do not interpret "one connection" as a rigid rule for every app: some architectures or pools use multiple connections to isolate faults, tenants, transactions, or server limits. The key is keeping the count **intentional and bounded**, not scaling linearly with message volume.

### 2.2. Why should sessions be reused yet not shared concurrently?

A JMS `Session` is a **single-threaded context**. Send ordering, transactions, and `commit/rollback` belong to that session. If two threads share one session, operations can interleave contrary to application assumptions, for example:

```text
Thread A: send(OrderA)
Thread B: send(OrderB)
Thread A: commit()
```

In a transacted session, A's commit can unintentionally include B's operation when misused across threads. This also **violates JMS session access rules**, rather than being a valid batching strategy.

Two safe options:

- **Thread confinement:** each worker owns its own `Session` and `MessageProducer` and reuses them across its lifetime.
- **Bounded pool:** a request borrows a session/producer **exclusively**, completes its transaction, and returns it; the pool guarantees no two borrowers use the same session simultaneously.

Do not treat `synchronized(session)` as a default fix for everything: it serializes the send path, still complicates transaction/lifecycle management, and invites lock contention.

### 2.3. Producers and Messages have different lifecycles

A `MessageProducer` can send many `TextMessage`, `BytesMessage`, etc. in sequence. You do not need to close the producer after each `send`. Conversely, create a **new `Message`** per event to avoid leftover body/properties/headers mutated by the provider during an earlier send, especially on async send paths.

For a fixed destination, `session.createProducer(queue)` is straightforward. When sending to multiple dynamic destinations, JMS supports an **anonymous producer** created via `session.createProducer(null)` followed by `producer.send(destination, message)`; verify client support and destination governance. Avoid building a brand-new producer per destination name when an anonymous producer can safely serve them.

## 3. Lifecycle model for high-request services

A producer service handling continuous HTTP traffic must not create connections/sessions/producers per request. Instead:

1. **Application startup:** configure `ConnectionFactory`, set up a pool/cache, or initialize long-lived connections.
2. **Initialize sender workers:** each worker holds one session and one producer; worker count is bounded.
3. **Request handling:** hand off the event to a worker or borrow a session exclusively; create a fresh `Message`, call `send`, and commit per policy.
4. **Error handling:** classify failures cleanly before retrying; uncertain transaction commits need reconciliation rather than blind retries.
5. **Shutdown:** stop admitting new work, drain internal queues with a timeout, close producer → session → connection, and release pools.

```mermaid
sequenceDiagram
  participant A as Application
  participant C as Shared Connection
  participant W as Sender worker
  participant B as Broker
  A->>C: createConnection() at startup
  A->>W: initialize worker
  W->>C: createSession()
  W->>C: session.createProducer(queue)
  loop N events
    A->>W: event with unique eventId
    W->>W: session.createTextMessage(...)
    W->>B: producer.send(message)
  end
  W->>B: session.commit() per batch
  Note over W: Reuse Session and Producer
  A->>W: shutdown
  W->>W: close producer, session
  A->>C: close connection
```

In a **publish-only application**, you do not need to call `connection.start()` to enable sending; `start()` primarily controls initiating message delivery to consumers. Omitting `start()` in producer-only examples is intentional.

## 4. Java JMS example: one connection, four sender workers

The example uses the **ActiveMQ Classic JMS client 5.x** (`javax.jms`/OpenWire) and can be tested against ActiveMQ Classic or Artemis with an **OpenWire acceptor** enabled. Resource reuse rules also apply to the Artemis Core JMS client, though its connection factory class and reconnect settings are configured separately.

### 4.1. Maven dependency

```xml
<dependency>
  <groupId>org.apache.activemq</groupId>
  <artifactId>activemq-client</artifactId>
  <version>5.18.5</version>
</dependency>
```

The pinned version is illustrative; pick a version supported by your project and compatible with your Java runtime and broker. The example assumes queue `orders.commands` exists or can be auto-created by the broker, with no consumer draining messages during verification.

### 4.2. Complete Java source

Create `ReusedProducerDemo.java`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import javax.jms.Connection;
import javax.jms.DeliveryMode;
import javax.jms.JMSException;
import javax.jms.MessageProducer;
import javax.jms.Queue;
import javax.jms.Session;
import javax.jms.TextMessage;

import org.apache.activemq.ActiveMQConnectionFactory;

public final class ReusedProducerDemo {

    private static final int WORKERS = 4;
    private static final int TOTAL_MESSAGES = 100;
    private static final int BATCH_SIZE = 5;

    public static void main(String[] args) throws Exception {
        String brokerUrl = args.length > 0
                ? args[0]
                : "tcp://localhost:61616";

        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(brokerUrl);
        String user = System.getenv("BROKER_USER");
        String password = System.getenv("BROKER_PASSWORD");

        // One shared connection serving separate sessions.
        Connection connection =
                user != null && !user.isEmpty()
                        ? factory.createConnection(user, password)
                        : factory.createConnection();

        ExecutorService executor = Executors.newFixedThreadPool(WORKERS);
        try {
            List<Future<?>> tasks = new ArrayList<>();
            for (int workerId = 0; workerId < WORKERS; workerId++) {
                final int id = workerId;
                tasks.add(executor.submit(() -> publishOnWorker(
                        connection, id)));
            }

            // Check every worker; do not report success early.
            for (Future<?> task : tasks) {
                task.get();
            }
            System.out.println("All 100 messages committed");
        } finally {
            executor.shutdown();
            if (!executor.awaitTermination(15, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
            connection.close();
        }
    }

    private static void publishOnWorker(
            Connection connection, int workerId) {

        Session session = null;
        MessageProducer producer = null;
        try {
            // Each worker OWNS a dedicated session.
            session = connection.createSession(
                    true, Session.SESSION_TRANSACTED);
            Queue queue = session.createQueue("orders.commands");

            // Producer is created ONCE for this worker.
            producer = session.createProducer(queue);
            producer.setDeliveryMode(DeliveryMode.PERSISTENT);

            int pending = 0;
            for (int i = workerId; i < TOTAL_MESSAGES; i += WORKERS) {
                String eventId = "order-" + i;

                // Only Message is instantiated per event.
                TextMessage message = session.createTextMessage(
                        "{\"eventId\":\"" + eventId + "\"}");
                message.setStringProperty("eventId", eventId);
                producer.send(message);
                pending++;

                if (pending == BATCH_SIZE) {
                    session.commit();
                    pending = 0;
                }
            }

            if (pending > 0) {
                session.commit();
            }
        } catch (JMSException failure) {
            // Rollback only affects the current transaction.
            // If commit hit a network error, outcome may be unknown.
            if (session != null) {
                try {
                    session.rollback();
                } catch (JMSException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
            }
            throw new RuntimeException(
                    "Producer worker " + workerId + " failed", failure);
        } finally {
            closeProducer(producer);
            closeSession(session);
        }
    }

    private static void closeProducer(MessageProducer producer) {
        if (producer == null) return;
        try {
            producer.close();
        } catch (JMSException error) {
            System.err.println("Producer close failed: " + error);
        }
    }

    private static void closeSession(Session session) {
        if (session == null) return;
        try {
            session.close();
        } catch (JMSException error) {
            System.err.println("Session close failed: " + error);
        }
    }
}
```

### 4.3. Why is this example safer?

| Resource | Count for 100 messages | Who owns it? |
|---|---:|---|
| `ConnectionFactory` | 1 | Main thread/configuration |
| `Connection` | 1 | Entire demo application |
| `Session` | 4 | One dedicated session per worker |
| `MessageProducer` | 4 | One producer matching each worker's session |
| `TextMessage` | 100 | One new object created per send |
| `commit()` | 20 calls (5 per worker) | Committed in batches of 5 messages |

Each worker processes 25 messages (`i=workerId, workerId+4, ...`), forming five batches, totaling 100 messages. Sessions and producers **are never accessed concurrently by two threads**.

This setup also highlights that **connection reuse** and **batch commits** are two distinct optimizations. To measure the benefit of resource reuse alone, hold commit policy constant between baseline and optimized runs; never compare "commit per message" against "commit every 5 messages" and attribute the entire gain to producer caching.

### 4.4. Practical outputs to observe

Run against a test broker:

```bash
java -cp "target/classes:target/dependency/*" \
    ReusedProducerDemo "tcp://localhost:61616"
```

The classpath syntax above targets Unix environments with dependencies copied into `target/dependency`; on Windows use `;` as the classpath separator, or use the project's configured Java execution plugin.

Expected output when permissions and broker are working:

```text
All 100 messages committed
```

Inspect queue `orders.commands` on the broker: with no consumers, no expiry/purge, and an empty starting state, the queue should hold 100 messages once the transactions commit. Also monitor active connection/session/producer counts on the broker or via JMX/console per version; **never use queue message count to prove how many sessions were created**.

### 4.5. Limitations of the example

- This is a **producer-only** program; `connection.start()` is unnecessary.
- If one worker fails after other workers have already committed, **partial publication may have occurred**. Do not claim the entire 100-message run is atomic.
- If the broker disconnects right at `session.commit()`, commit outcome can be **uncertain** even though the client gets an exception. Retrying the whole batch without idempotency can create duplicates.
- Sharding work via `i % WORKERS` does not preserve global ordering across workers; if ordering per `orderId` is required, choose partitioning and worker/session counts accordingly.
- Resources are created inside each worker and closed when the worker finishes. In a long-running service, workers keep their session/producer **across requests** and close them only on shutdown or rebuild.

## 5. Web applications: never expose one global session to all HTTP threads

A frequent web-service anti-pattern:

```java
// DO NOT DO THIS: multiple HTTP threads sharing one JMS Session.
private final Session sharedSession;
private final MessageProducer sharedProducer;

public void publish(Request request) throws JMSException {
    sharedProducer.send(sharedSession.createTextMessage(request.toJson()));
}
```

A `Session` and its associated producer must not be used concurrently that way. Two sounder architectures:

**A. Dedicated sender workers.** HTTP threads enqueue events into a bounded `BlockingQueue`. Sender workers read and publish sequentially, each owning its session/producer. This controls concurrency and applies backpressure, though if the HTTP response returns **before** the broker accepts the message, the application must clarify its guarantee to callers. An in-memory queue is not a durable outbox.

**B. Session/producer pool.** HTTP threads borrow a session/producer pair **exclusively**, send, finalize the transaction, and return it. The pool caps concurrent resources in use; when exhausted, requests wait up to a timeout or are rejected gracefully.

```mermaid
flowchart LR
  H1["HTTP request A"] --> POOL["JMS resource pool<br/>size = 8"]
  H2["HTTP request B"] --> POOL
  H3["HTTP request C"] --> POOL
  POOL --> S1["Lease Session 1<br/>Producer 1"]
  POOL --> S2["Lease Session 2<br/>Producer 2"]
  POOL --> S3["... max 8 leases"]
  S1 --> B["Broker"]
  S2 --> B
  S3 --> B
```

### 5.1. Critical rules for pools

1. A session has **at most one active borrower** at any moment; return it inside `finally`/framework try-with-resources once finished.
2. Before returning a transacted session, **explicitly commit or roll back**. Never leave an open transaction dangling for the next request.
3. If a session/producer suffers a fatal error, **evict it from the pool and recreate it**; never return a broken session for another request.
4. Size the pool together with HTTP workers/producer tasks. Pool exhaustion is a backpressure signal—do not allocate unbounded resources past limits.
5. A pool sharing a single underlying connection still shares blast radius if that connection drops; implement tested reconnection and recovery.

Avoid unbounded `ThreadLocal<Session>` in containers where threads are dynamically spawned/destroyed without cleanup hooks. It easily leaves sessions alive longer than intended, hides resource counts, and leaks resources across thread-pool churn.

## 6. Spring JMS: using caching properly

In Spring applications, `JmsTemplate` handles borrowing, sending, and closing resources per operation; pairing it with `CachingConnectionFactory` avoids recreating connections, sessions, and producers.

**Example for Spring Framework 5 + `javax.jms` and ActiveMQ Classic client 5.x** (do not mix directly with Spring 6 / `jakarta.jms`):

```java
import org.apache.activemq.ActiveMQConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jms.connection.CachingConnectionFactory;
import org.springframework.jms.core.JmsTemplate;

@Configuration
public class JmsConfig {

    @Bean
    public ActiveMQConnectionFactory nativeFactory() {
        return new ActiveMQConnectionFactory("tcp://localhost:61616");
    }

    @Bean(destroyMethod = "destroy")
    public CachingConnectionFactory cachedConnectionFactory(
            ActiveMQConnectionFactory nativeFactory) {

        CachingConnectionFactory cache =
                new CachingConnectionFactory(nativeFactory);
        cache.setSessionCacheSize(8);
        cache.setCacheProducers(true);
        cache.setCacheConsumers(false); // Publish-only demo
        return cache;
    }

    @Bean
    public JmsTemplate jmsTemplate(
            CachingConnectionFactory cachedConnectionFactory) {
        return new JmsTemplate(cachedConnectionFactory);
    }
}
```

Producer using the `JmsTemplate` bean:

```java
public void publishOrder(JmsTemplate jmsTemplate, String eventId) {
    jmsTemplate.send("orders.commands", session -> {
        TextMessage message =
                session.createTextMessage("{\"eventId\":\"" + eventId + "\"}");
        message.setStringProperty("eventId", eventId);
        return message;
    });
}
```

**Important mechanism:** `JmsTemplate` acquires a connection/session/producer from the factory, sends, and closes the handles it borrowed; `CachingConnectionFactory` retains eligible resources for reuse. A single `jmsTemplate.send` call in this snippet does not imply a transaction; if transactions are required, configure `JmsTemplate` and a matching transaction manager.

**Do not mistake `sessionCacheSize=8` for a hard cap of 8 sessions across the entire app.** It is the **cache size per acknowledgment mode**; when concurrent operations exceed available cached sessions, the factory can create additional sessions and simply discard excess ones upon return. To enforce a strict concurrency ceiling, use a worker pool/semaphore or a bounded JMS resource pool alongside caching.

Additional notes:

- Producer caching can accumulate entries if the app sends to **unbounded dynamic destinations**; revisit your addressing or caching strategy.
- Spring Boot may already wrap `ConnectionFactory` with caching/pooling; inspect active beans before adding another caching layer.
- Spring 6 uses `jakarta.jms`, requiring matching client artifacts and dependencies rather than just swapping imports.
- When using transactions or consumer listener containers, session caching rules have extra constraints. This lesson considers producers only.

## 7. Batching and reuse are independent decisions

Keeping sessions/producers long-lived does not force you to batch transactions. There are two distinct choices:

| Strategy | Effect | Risks/limits |
|---|---|---|
| **Reuse + per-message commit** | Eliminates resource creation overhead; small transaction scope | Many commits can increase latency and I/O |
| **Reuse + batched commit** | Fewer transactions/round trips depending on provider; can raise throughput | Larger batches increase confirmation delay, rollback blast radius, and uncertain commit scope |
| **Create resources per message** | Looks simple when written naively | Heavy TCP/session/producer overhead and connection churn; rarely fits high-volume flows |
| **Bounded cache/pool** | Reuses resources across requests while bounding load | Must design transaction reset, invalidation, and health/reconnect handling |

With the 5-message batch in the example, one `commit()` confirms all five sends in that session transaction. If the transaction fails before commit, all five roll back; if connectivity drops right at commit, the outcome for all five can be **unknown**. Balance batch size against latency requirements and duplicate tolerance rather than assuming "bigger batch is always better."

Other factors also govern throughput: `DeliveryMode.PERSISTENT`, fsync/persistence, client sync/async sends, broker producer flow control, network RTT, concurrent producer count, and payload size. Never switch from persistent to non-persistent just to win benchmarks if business rules require durability.

## 8. Reconnect, recovery, and correctness on broker loss

Reusing connections extends resource lifetimes; therefore, **you must have a strategy to detect and recover broken connections**.

### 8.1. Two failure states to distinguish

- **Failures definitely before the broker accepted the message**: such as failing to create a connection/session or failing before client send initiation. Safe to retry after reconnecting per application policy.
- **Failures after send/commit started with unknown outcome**: the broker may have received/committed while the client lost the reply. Blind retries can introduce duplicate business events.

Example failover URI for the **ActiveMQ Classic OpenWire client**:

```text
failover:(tcp://broker-a:61616,tcp://broker-b:61616)?randomize=false
```

This URI illustrates endpoint selection for Classic clients, **not a universal syntax for Artemis Core/AMQP clients**. Reconnect, transaction replay, and retry mechanics vary by provider and version. Test by stopping the broker right before/during commit and reconciling via `eventId`, rather than checking only that the app reconnects.

### 8.2. Recovering resources at the right scope

If a connection closes or a session becomes invalid, the application/pool must discard the old producer and session and recreate them from a valid connection. Never keep an old producer while swapping only an outer connection reference: a producer belongs to the session bound to that specific connection.

To avoid duplicate side effects, combine:

- Stable `eventId` across retries;
- Idempotent consumers backed by unique constraints/inboxes;
- An outbox when producer publishing must align with database transactions;
- Metrics for reconnects, send failures, uncertain commit outcomes, and accepted message counts.

Resource reuse **is purely a lifecycle optimization**; it does not provide exactly-once delivery.

## 9. Benchmarking reuse properly

A valid benchmark **holds semantics constant**. For example, to isolate resource creation cost:

| Variable | Baseline | Reuse variant |
|---|---|---|
| Message count | 50,000 | 50,000 |
| Payload, properties | Identical | Identical |
| Delivery mode | Same persistent/non-persistent | Same as baseline |
| Transaction commit | **Once per message** | **Once per message** |
| Connection/session/producer | Created/closed per send | Reused per worker |
| Worker concurrency | Same worker count | Same worker count |
| Broker/persistence/HA | Identical | Identical |

After isolating resource reuse, run a second experiment varying batch sizes `1/5/20`. Changing batch size, delivery mode, and concurrency simultaneously obscures which factor drove the gain.

Track these metrics:

- Throughput (**messages/s**) and p50/p95/p99 send latency measured from before send until the application achieves the required confirmation level.
- Active **connections, sessions, and producers** on the broker and their creation/close rates.
- Client/broker CPU, heap/GC, socket counts, threads, and authentication/TLS handshakes.
- Rates of send/commit errors, reconnects, transaction rollbacks, and duplicate event IDs.
- Session borrow wait times, pool saturation, and request backlogs.
- Broker producer flow control, paging/disk, and persistence I/O; when the broker is applying backpressure, reuse will not push load past safe limits.

**Never benchmark by opening tens of thousands of connections against a production broker.** Use a test environment, bound request rates, and watch broker resource quotas.

## 10. Common implementation mistakes

| Symptom | Typical cause | Fix |
|---|---|---|
| Active connections grow with message count | Creating connections per `send`, no reuse or leaks | Use long-lived/pooled connections and close on shutdown |
| Unbounded session growth | Uncleaned `ThreadLocal`, caching many modes/destinations, or missing close | Bound workers/pools and manage lease lifecycles |
| Intermittent concurrent send errors or mixed transactions | Sharing one `Session`/`MessageProducer` across threads | One session per thread or exclusive pool lease |
| Throughput stays flat despite reuse | Broker bottlenecked on disk, flow control, network, or downstream | Measure real bottlenecks instead of only optimizing object creation |
| Spring cache still spawns extra sessions | Cache only holds idle instances, not a hard cap | Enforce concurrency limits via pool/semaphore |
| Producer fails to send after failover | Holding stale producer/session from a dead connection | Invalidate and recreate resources per provider policy |
| Duplicates after retry | Uncertain commit outcome retried with a new ID | Stable `eventId`, idempotency/inbox/outbox |
| HTTP returns success yet messages vanish | Buffered only in RAM without broker commit | Clarify API contract; use durable outbox/commit when required |
| Shutdown leaves partial transactions | Closing connection while workers are still sending | Stop admission, drain with timeout, commit/rollback, then close |
| Adding producers slows the broker down further | Pool too large for broker storage/network | Bound concurrency, watch p99 and backpressure |

## 11. Practice exercises and verification questions

1. **Resource math:** With 20 instances, four sender workers each, each worker owning its session/producer and sharing one connection, what are the maximum connections, sessions, and producers in this design? How do those numbers change as load grows if every message opens a new connection?
2. **Transaction isolation:** Worker A is committing its batch while Worker B is sending a different batch. Explain why separate sessions prevent one worker from committing the other's messages.
3. **Fair performance comparison:** Fix 1,000 persistent messages with per-message commit. Run three warm-ups plus measured runs comparing session/producer reuse against per-message creation; report median/p95 and connection churn.
4. **Failure injection:** Stop the broker right as a worker commits a 5-message batch. Can you conclude the batch was definitely not sent? Design a reconciliation step using `eventId`.
5. **Spring cache:** Does `sessionCacheSize=8` strictly cap active sessions at eight? If 100 HTTP requests arrive concurrently, what else is needed?
6. **API design:** If an HTTP API returns `201 Created` right after placing an event into an in-memory `BlockingQueue`, what does that actually promise and what happens on a pod crash? Propose a more durable alternative.

## 12. References

- [Jakarta Messaging Specification](https://jakarta.ee/specifications/messaging/) — semantics of `Connection`, `Session`, `MessageProducer`, and transactions.
- [JMS Session Javadoc (javax.jms)](https://docs.oracle.com/javaee/7/api/javax/jms/Session.html) — sessions as single-threaded JMS contexts and usage rules.
- [Spring Framework — JMS](https://docs.spring.io/spring-framework/reference/integration/jms/using.html) — `JmsTemplate`, `CachingConnectionFactory`, and transactional resources.
- [ActiveMQ Artemis — Using JMS/Jakarta Messaging](https://artemis.apache.org/components/artemis/documentation/latest/using-jms.html) — clients and connections.
- [ActiveMQ Artemis — Performance Tuning](https://artemis.apache.org/components/artemis/documentation/latest/perf-tuning.html) — diagnosing throughput/persistence bottlenecks.
- [ActiveMQ Classic — Failover Transport](https://activemq.apache.org/components/classic/documentation/failover-transport-reference) — OpenWire client reconnect/failover.

**Key takeaway:** **Keep connections long-lived, reuse sessions and producers per worker or bounded pool, and create fresh Messages per event.** Never share a `Session` concurrently across threads; measure reuse and batching separately; and handle reconnects, uncertain commit outcomes, and shutdown cleanly to optimize performance while preserving business semantics.

# Thread-Sharing Limits for Session, Producer, and Consumer

> **Chapter:** JMS Programming  
> **Scope:** Java Message Service (JMS) with Apache ActiveMQ Classic and Apache Artemis; main examples use `javax.jms` (JMS 1.1-compatible API), while noting differences when using `JMSContext`/Jakarta Messaging.  
> **Goal:** Design multi-threaded producers/consumers without concurrently using a single `Session`; understand transaction, acknowledgment, listener callback, and resource lifecycle boundaries; verify scaling consumers with multiple independent Sessions.

## 1. A subtle concurrency bug: two threads calling `Session.commit()` together

A Java service uses an 8-thread pool to publish order events to ActiveMQ. Trying to "save connections," a developer creates **one `Session` and one `MessageProducer`** and stores them in a singleton:

```java
// BUG ILLUSTRATION — do not use in production.
Connection connection = factory.createConnection();
Session sharedSession = connection.createSession(
        true, Session.SESSION_TRANSACTED);
Queue orders = sharedSession.createQueue("orders.process");
MessageProducer sharedProducer =
        sharedSession.createProducer(orders);

// Multiple threads invoke concurrently:
pool.submit(() -> {
    try {
        sharedProducer.send(sharedSession.createTextMessage("A"));
        sharedSession.commit();
    } catch (JMSException e) {
        throw new RuntimeException(e);
    }
});
pool.submit(() -> {
    try {
        sharedProducer.send(sharedSession.createTextMessage("B"));
        sharedSession.commit();
    } catch (JMSException e) {
        throw new RuntimeException(e);
    }
});
```

This approach violates JMS's `Session` usage model. A `Session` is a **single-threaded communication context at any given time**. It holds transaction and acknowledgment state; `MessageProducer` and `MessageConsumer` objects created from it also operate within that context.

Suppose A sends a message and then B sends a message before A commits. Because **the transaction belongs to the Session**, a commit may include both sends instead of isolating per request. In reality, when calls execute concurrently, behavior also becomes provider-dependent and unguaranteed: wrong ordering, sporadic errors, races, or closing resources while another thread is still using them.

**Fundamental solution:** share `ConnectionFactory`, share `Connection` where scope and configuration allow, but **every concurrent JMS processing thread must own its own `Session`** along with the producers/consumers created from that Session.

```mermaid
flowchart TB
    CF["ConnectionFactory (shared config)"] --> C["Shared Connection"]
    C --> S1["Session worker A"]
    C --> S2["Session worker B"]
    C --> S3["Session worker C"]
    S1 --> P1["Producer A"]
    S2 --> P2["Producer B"]
    S3 --> Q3["Consumer C"]
    P1 --> B["ActiveMQ broker"]
    P2 --> B
    B --> Q3
```

This guide focuses on **Session ownership and concurrency on the Java client**. The broker can accept many connections/sessions and handle queues/topics, redelivery, and DLQs normally; those features do not make a Java-side Session thread-safe.

## 2. Sharing rules per JMS object

| Object | Can it be shared across threads? | Pragmatic rule |
|---|---|---|
| `ConnectionFactory` | Usually **yes** once configured; provider/pool may have specific rules | Use a shared factory or dependency-injected bean; do not mutate config while threads use it |
| `Connection` | JMS allows one Connection to serve multiple Sessions and threads | Connection can be shared; centrally control `start()`, `stop()`, `close()`, and failover |
| `Session` | **Never use concurrently from multiple threads** | Each active work stream gets its own Session; transaction/ack belong to the Session |
| `MessageProducer` | Do not assume thread-safe; it belongs to a Session | Use a producer from the Session owned by the current thread; do not share a singleton producer across threads |
| `MessageConsumer` | Do not use one consumer across threads for concurrent `receive()`/callbacks | Each worker has its own consumer bound to its own Session, or use a listener container |
| `MessageListener` | Callback runs in the Session's context | One Session does not execute multiple `onMessage()` callbacks concurrently; multiple Sessions are needed for parallelism |
| `Message` | Do not assume safe while multiple threads mutate properties/body | Create a dedicated message per send or pass immutable payloads; do not modify a Message while another thread uses it |
| `JMSContext` (JMS 2.0/Jakarta) | Also follows a single-threaded-at-a-time usage model | Create a dedicated `JMSContext` per task/worker; `JMSProducer`/`JMSConsumer` bind to that context |
| `Destination` (`Queue`/`Topic`) | Usually a destination descriptor, reusable when provider permits | Immutable destination names/configs can be shared; **sharing a Destination does not mean sharing a Session** |

**Reading "single-threaded Session" accurately:** what is forbidden is **concurrent access to a Session**, not a hard requirement that one Session object may only ever be touched by one physical Java `Thread` for eternity. In theory, strictly synchronized sequential handoff can exist; however, a Session also holds transaction state and asynchronous callbacks, so the simple, verifiable rule is **each worker keeps its own Session for its entire work lifecycle**.

### 2.1. Connection and Session have different responsibility scopes

```text
Connection
  ├── Session A ── Producer A ── Transaction/ack state A
  ├── Session B ── Producer B ── Transaction/ack state B
  └── Session C ── Consumer C ── Transaction/ack state C
```

One Connection can hold multiple Sessions, yet **that does not mean those Sessions share a transaction**. If Session A sends and commits while Session B rolls back, A is not rolled back merely because both Sessions belong to the same Connection.

Conversely, calling `connection.stop()` affects delivery across Sessions on that Connection; `connection.close()` closes dependent resources. Thus a Connection can be shared, but its **lifecycle must be managed by a single application/container-level owner**.

### 2.2. Classic and Artemis brokers follow the same rule

Whether using:

- ActiveMQ Classic client over OpenWire,
- Artemis Core JMS client,
- Artemis accepting OpenWire clients,
- or another JMS provider,

**the single-threaded Session rule stems from the JMS contract**, not a broker tuning option. Classic `queuePrefetch` or Artemis `consumerWindowSize` affects how many messages the client buffers ahead, yet **never permits multiple threads to call into one Session concurrently**.

## 3. Why is `Session` not thread-safe? Three shared states

### 3.1. A transacted Session has only one active JMS transaction

```java
Session session = connection.createSession(
        true, Session.SESSION_TRANSACTED);
```

When `transacted=true`:

- Valid send/receive operations within the same Session participate in that Session's JMS transaction.
- `session.commit()` completes **the Session's entire current transaction**, not just the message sent by the calling producer.
- `session.rollback()` rolls back the current transaction; uncommitted received messages become eligible for redelivery per policy.
- After commit/rollback, the Session transitions to the next transaction per provider semantics.

An illustrative timeline when misusing a shared Session:

```mermaid
sequenceDiagram
    participant A as Thread A
    participant S as Shared Session
    participant B as Thread B
    A->>S: send(order-A)
    B->>S: send(order-B)
    A->>S: commit()
    Note over S: May commit both A and B<br/>in the Session's single transaction
    B->>S: rollback()
    Note over S: B no longer owns a separate<br/>transaction to roll back order-B
```

The timeline illustrates **transaction scope**, not a guarantee of any specific ordering in a program already violating thread-safety. The bug cannot be fixed by "whichever thread sends should commit" as long as the Session remains shared.

### 3.2. `CLIENT_ACKNOWLEDGE` is Session-scoped

With `Session.CLIENT_ACKNOWLEDGE`, `message.acknowledge()` in JMS 1.1 acknowledges **messages already consumed by that Session**, not only the current Java message object.

If two threads share a Session to receive messages A and B, and thread A calls `acknowledge()` when A finishes, message B can be marked acknowledged **before B's work completes**. If the JVM crashes, B may not be redelivered even though its side effect was never written.

```text
Single Session (WRONG):
  Thread A receives A ─ finishes ─ acknowledge()
  Thread B receives B ─ writing DB ...
  => ack scope belongs to Session, not individual Thread.

Two Sessions (RIGHT):
  Thread A / Session A ─ receives A ─ ack/commit A
  Thread B / Session B ─ receives B ─ ack/commit B
```

If the requirement is "ACK only the processed message," the controllable pattern is **a dedicated transacted Session per consumer/worker**, committing right after the side effect succeeds and designing idempotency. Even with separate Sessions, committing the DB before committing JMS can still cause redelivery; separating Sessions does **not** create end-to-end exactly-once semantics.

### 3.3. Session serializes callbacks and `receive()` order

One Session can create multiple consumers, yet listener callbacks within the same Session **are serialized**. Creating five consumers on the same Session does not magically create five parallel processing lanes.

```java
// MISCONCEPTION ILLUSTRATION.
Session session = connection.createSession(
        false, Session.AUTO_ACKNOWLEDGE);

MessageConsumer a = session.createConsumer(
        session.createQueue("orders.process"));
MessageConsumer b = session.createConsumer(
        session.createQueue("payments.process"));

a.setMessageListener(message -> slowProcess(message));
b.setMessageListener(message -> slowProcess(message));

// Callbacks belong to the same Session; do not expect them to run in parallel.
```

One slow callback can delay other callbacks belonging to that Session. For parallel processing: **each consumer/listener gets its own Session**; if using a framework, let the listener container create Sessions/consumers according to configured concurrency.

## 4. Common anti-patterns and what breaks

| Anti-pattern | Symptom | Cause |
|---|---|---|
| Singleton `Session` injected into every HTTP request | Intermittent errors under load; cross-request commits | Single transaction state used by multiple threads |
| Singleton `MessageProducer` from shared Session | Send races, sporadic `JMSException` | Producer mutates Session state unsafe for concurrent calls |
| Multiple threads calling `receive()` on one `MessageConsumer` | Unpredictable blocking, receive contention errors | Consumer is not designed as a thread-safe internal queue |
| Listener receives and hands Message off to another thread, ACKing immediately | Lost work when downstream worker hasn't finished | Ack happens before business side effect |
| One Session holding 10 consumers/10 listeners | Throughput stays like a single worker | Callback serialization inside the Session |
| Thread A in receive while thread B calls `session.close()` uncoordinated | Resources closed mid-processing, exceptions | Lifecycle and in-flight work overlap |
| Wrapping individual `send` calls with `synchronized(session)` while committing outside | Context crossing transactions | Lock does not cover the full send→commit span and fails to address callbacks |
| Storing `Session` in `ThreadLocal` without cleanup | Session leaks, stale open transactions | Thread pool threads live long; Session never closed when task finishes |
| Scaling by raising prefetch while keeping one Session | Client heap grows, processing stays sequential | Prefetch is a buffer; Session remains serial |

### 4.1. Why adding `synchronized` does not reliably fix the problem

```java
synchronized (sharedSession) {
    producer.send(message);
}
sharedSession.commit(); // Another thread can still interleave here.
```

Locking a single call does not protect the **logical operation sequence** of message creation, send, processing, commit/rollback, and cleanup. Even if you lock the entire transaction, you have **serialized** requests, losing concurrency benefits. For asynchronous listener callbacks invoked by the provider, application-level locks may also fail to cover provider internals.

Instead of sharing a Session with locks, create **independent Sessions** and let the broker handle concurrency across multiple producers/consumers.

## 5. Safe pattern for producers: shared Connection, dedicated Session per worker

Below is an example using `javax.jms` compatible with JMS 1.1, useful for ActiveMQ Classic and Artemis clients with the corresponding namespace.

### 5.1. Desired architecture

```text
                          +--> Worker 1: Session 1 -> Producer 1
ConnectionFactory -> Conn +--> Worker 2: Session 2 -> Producer 2 -> orders.process
                          +--> Worker 3: Session 3 -> Producer 3
```

To support multiple workers, you can:

- Give each worker a `Session` and a `MessageProducer`, and have the worker send multiple messages sequentially.
- Create a Session per request/task scope, closing right upon completion (simple, though higher create/close cost).
- Use **connection/session pooling** from a tested library/framework, ensuring each borrowed Session is used by only one task and returned when done.

One Connection can serve Sessions across multiple threads. Each Session should be created and closed by a single owner.

### 5.2. Complete example: four producer workers, one Session per worker

```java
import javax.jms.Connection;
import javax.jms.ConnectionFactory;
import javax.jms.DeliveryMode;
import javax.jms.JMSException;
import javax.jms.MessageProducer;
import javax.jms.Queue;
import javax.jms.Session;
import javax.jms.TextMessage;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

public final class ParallelOrderPublisher {

    public static void publish(
            ConnectionFactory factory, List<String> orderIds)
            throws Exception {

        final int workerCount = 4;
        Connection connection = factory.createConnection();
        ExecutorService executor =
                Executors.newFixedThreadPool(workerCount);

        try {
            List<Future<Integer>> results = new ArrayList<>();

            // Partition the list into 4 independent groups.
            for (int i = 0; i < workerCount; i++) {
                final int workerIndex = i;

                Callable<Integer> task = () -> {
                    // Session created, used, and closed on this worker.
                    Session session = connection.createSession(
                            true, Session.SESSION_TRANSACTED);
                    try {
                        Queue queue = session.createQueue("orders.process");
                        MessageProducer producer =
                                session.createProducer(queue);
                        try {
                            producer.setDeliveryMode(
                                    DeliveryMode.PERSISTENT);
                            int completed = 0;

                            for (int j = workerIndex;
                                    j < orderIds.size();
                                    j += workerCount) {

                                String orderId = orderIds.get(j);
                                TextMessage message =
                                        session.createTextMessage(orderId);
                                message.setStringProperty(
                                        "eventId", "order:" + orderId);

                                try {
                                    producer.send(message);
                                    session.commit();
                                    completed++;
                                } catch (JMSException | RuntimeException e) {
                                    try {
                                        session.rollback();
                                    } catch (JMSException rollbackError) {
                                        e.addSuppressed(rollbackError);
                                    }
                                    throw e;
                                }
                            }
                            return completed;
                        } finally {
                            producer.close();
                        }
                    } finally {
                        session.close();
                    }
                };

                results.add(executor.submit(task));
            }

            int total = 0;
            for (Future<Integer> result : results) {
                total += result.get(); // Observe worker errors; do not swallow exceptions.
            }
            System.out.println("Committed sends: " + total);

        } finally {
            executor.shutdown();
            if (!executor.awaitTermination(30, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
            connection.close();
        }
    }
}
```

**Checks to verify in the example:**

1. `connection` is shared, while each `task` calls `connection.createSession(...)` separately.
2. `producer` exists and is used solely within the thread of its corresponding Session.
3. `commit()` applies **exclusively to the current Session's transaction**, never committing another worker's messages.
4. `send/commit` failures go into `rollback` on the **same Session**.
5. `Future.get()` propagates worker failures back to the coordinator thread, preventing "background thread died while API still reports success."
6. Resources are closed when the worker finishes; the Connection is closed after the executor has been shut down.

**Limitations of the example:** creating a Session and holding it for the entire task is an illustrative model. In long-running systems, manage graceful shutdown, stop accepting tasks, draining, and timeouts; if one task fails, other tasks may still be running while the coordinator handles the exception. When the connection drops between `send` and `commit`, the final outcome can be indeterminate from the producer's view: design retries with an **idempotency key** (`eventId`) rather than assuming "an exception means the message definitely did not enter the broker."

### 5.3. One producer/Session per task or per worker?

| Strategy | Strengths | Cost and caveats |
|---|---|---|
| Session/producer per message | Simple isolation, early resource closure | Heavy create/close churn, inefficient at high message rates |
| Session/producer per long-lived worker | Good reuse; independent transactions per worker | Must handle connection loss, session recreation, and shutdown |
| Session pool/container | Centralized resource management, concurrency cap | Must verify exclusive leasing per checkout and proper cleanup |
| Shared singleton Session/producer | Fewer objects | **Unsafe** under concurrent threads |

Producer count does not have to equal HTTP request count. Bound worker counts according to broker throughput, allowed connection/session limits, memory, send latency, and backpressure strategy.

### 5.4. Does a producer need `connection.start()`?

`Connection.start()` enables **message delivery to consumers** on the Connection. A send-only producer normally does not need `start()` to send. When the same Connection also hosts consumers, the Connection owner must call `start()` at the right moment after creating the consumers.

Avoid arbitrarily calling `start()`/`stop()` from individual producer tasks when the Connection is shared: those lifecycle operations affect other Sessions on the Connection.

## 6. Safe pattern for consumers: one Session and one consumer per worker

For queue `orders.process`, multiple consumers across separate Sessions act as **competing consumers**. The broker delivers each message to one consumer at a time; on transaction rollback or consumer crash, messages can be redelivered per policy.

```mermaid
flowchart LR
    B["Queue: orders.process"] --> C1["Session 1 → Consumer 1 → DB"]
    B --> C2["Session 2 → Consumer 2 → DB"]
    B --> C3["Session 3 → Consumer 3 → DB"]
```

### 6.1. Synchronous `receive(timeout)` consumer on its own thread

```java
import javax.jms.Connection;
import javax.jms.JMSException;
import javax.jms.Message;
import javax.jms.MessageConsumer;
import javax.jms.Queue;
import javax.jms.Session;
import javax.jms.TextMessage;

public final class OrderWorker implements Runnable {

    private final Connection connection;

    public OrderWorker(Connection connection) {
        this.connection = connection;
    }

    @Override
    public void run() {
        Session session = null;
        MessageConsumer consumer = null;

        try {
            session = connection.createSession(
                    true, Session.SESSION_TRANSACTED);
            Queue queue = session.createQueue("orders.process");
            consumer = session.createConsumer(queue);

            while (!Thread.currentThread().isInterrupted()) {
                Message message = consumer.receive(1_000L);
                if (message == null) {
                    continue;
                }

                try {
                    if (!(message instanceof TextMessage)) {
                        throw new IllegalArgumentException("Expected text");
                    }

                    String eventId =
                            message.getStringProperty("eventId");
                    String orderId =
                            ((TextMessage) message).getText();

                    // Production: idempotent DB operation keyed by eventId.
                    handleOrder(eventId, orderId);
                    session.commit();

                } catch (JMSException | RuntimeException error) {
                    try {
                        session.rollback();
                    } catch (JMSException rollbackError) {
                        error.addSuppressed(rollbackError);
                        throw rollbackError;
                    }
                    // Real logs/metrics; message can be redelivered.
                    System.err.println("Rolled back: " + error);
                }
            }
        } catch (JMSException error) {
            // May need to reconnect and create a new Session.
            System.err.println("JMS worker stopped: " + error);
        } finally {
            if (consumer != null) {
                try { consumer.close(); }
                catch (JMSException error) {
                    System.err.println(error);
                }
            }
            if (session != null) {
                try { session.close(); }
                catch (JMSException error) {
                    System.err.println(error);
                }
            }
        }
    }

    private static void handleOrder(String eventId, String orderId) {
        if (eventId == null || eventId.isEmpty()) {
            throw new IllegalArgumentException("Missing eventId");
        }
        System.out.println(eventId + " / " + orderId);
        // Illustration: real implementation must commit DB idempotently.
    }
}
```

A coordinator initializes the workers:

```java
Connection connection = factory.createConnection();
ExecutorService consumers = Executors.newFixedThreadPool(3);

for (int i = 0; i < 3; i++) {
    consumers.submit(new OrderWorker(connection));
}

connection.start(); // Enable delivery for all Sessions of the Connection.

// On shutdown: signal workers to stop, wait for completion/rollback,
// then close Connection last; do not close while workers are still processing.
```

In a real program, retain `Future` references or a worker supervisor to detect dead workers, add health checks, retry/backoff, and graceful shutdown. `receive(1000)` uses a timeout so the loop polls interrupt status; it does **not** automatically recover from all connection failures. On reconnect, recreate Sessions and consumers per provider/framework guidance.

### 6.2. Why not simply create multiple consumers from one Session?

```java
Session oneSession = connection.createSession(
        false, Session.AUTO_ACKNOWLEDGE);

MessageConsumer first =
        oneSession.createConsumer(oneSession.createQueue("orders.process"));
MessageConsumer second =
        oneSession.createConsumer(oneSession.createQueue("orders.process"));

// Attaching two listeners does not turn oneSession into two parallel processing lanes.
```

Two consumers belonging to one Session still share one processing context, acknowledgment scope, and serial callback execution. If a handler takes 200 ms/message, a single Session becomes a bottleneck regardless of high prefetch. To process multiple messages concurrently, use **multiple Sessions**, not just multiple consumers.

### 6.3. Should one Session be used for a consumer and a reply producer?

You can use the same Session when **the same worker/thread** receives a message, sends a related message, and commits them together in one JMS transaction:

```java
Session session = connection.createSession(
        true, Session.SESSION_TRANSACTED);

Queue inbound = session.createQueue("orders.process");
Topic outbound = session.createTopic("orders.events");

MessageConsumer consumer = session.createConsumer(inbound);
MessageProducer producer = session.createProducer(outbound);

// Inside a single worker:
// receive(inbound) -> process -> producer.send(outbound) -> session.commit()
```

In that case, receiving the command and emitting the event can participate in **the Session's shared local JMS transaction**. However, **external database** updates are not automatically pulled into this transaction. To avoid the case where the DB commits yet JMS rolls back, use idempotency/outbox or a properly supported and operated transaction coordination mechanism.

## 7. Asynchronous `MessageListener`: which thread owns the Session?

With a callback:

```java
consumer.setMessageListener(message -> {
    // JMS provider/container invokes callback in the Session context.
    process(message);
});
```

The developer might not spawn the callback thread themselves; the **JMS provider or listener container** schedules the execution thread. Yet the principles remain:

- Do not call `session.send/receive/commit/rollback/close` from an external thread **concurrently** with the Session's callback, except for lifecycle/exceptions explicitly permitted by provider/spec/framework.
- Callbacks on **one Session** are serialized. To run multiple `onMessage` executions in parallel, allocate multiple independent Sessions.
- Do not spawn a `Thread` inside `onMessage` and hand off the `Message`/`Session` for another worker to ACK. Once the callback returns, the provider may perform ACK per mode while the application's business work is still unfinished.
- If the framework manages the Session transaction, do not manually call `commit()` from inside the callback if the container owns commit/rollback.

### 7.1. Two patterns easy to confuse

**Pattern A — callback finishes the work before returning:**

```text
Broker -> listener callback -> validate -> DB commit -> callback return
                                 (container/JMS acks per configured mode)
```

**Pattern B — callback merely enqueues work into an executor:**

```text
Broker -> listener callback -> executor.submit(work) -> callback return
                                        |
                                        +-- DB commit may happen much later
```

Pattern B is dangerous if returning from the callback causes JMS auto-ack before the executor finishes; a worker crash loses work even though the broker already cleared the pending state. If background processing is required, preserve proper acknowledgment contracts, persist **durable work** prior to ACK, or let the container process synchronously with dedicated concurrency.

### 7.2. Can `commit()` be called inside `onMessage()`?

In certain self-managed transacted-Session JMS listener setups, calling commit/rollback inside the callback may be supported by the provider. However, with containers like Spring JMS, **the container typically owns the transaction and ack policy**. Mixing manual commits with container-managed commits can cause premature ACKs or lifecycle errors.

Operational rule: **decide on strictly one transaction owner**. When using a framework listener container, configure transactions on the container and have the callback return normally or throw exceptions per the framework contract.

### 7.3. Do not call `stop()` or `close()` arbitrarily from inside a callback

Connection/Session lifecycle operations may wait for active callbacks to complete or disrupt other consumers. Calling `connection.stop()`/`close()` directly inside `onMessage()` can cause hangs, deadlocks, or provider-specific errors. Instead, send a shutdown signal to the coordinator/container so the coordinator stops accepting new work and closes resources in order.

## 8. Do JMS 2.0 `JMSContext` and `JMSProducer` change the rules?

**No.** JMS 2.0 offers a simplified API, yet `JMSContext` still wraps a single connection/session context and must not be used concurrently from multiple threads.

Example of **creating a dedicated context per task** (JMS 2.0 `javax.jms`, not applicable if only the JMS 1.1 API is present):

```java
import javax.jms.ConnectionFactory;
import javax.jms.JMSContext;
import javax.jms.JMSProducer;
import javax.jms.Queue;
import javax.jms.Session;

public final class ContextPublisher {

    public static void sendOne(
            ConnectionFactory factory, String orderId) {

        try (JMSContext context =
                 factory.createContext(Session.SESSION_TRANSACTED)) {

            Queue queue = context.createQueue("orders.process");
            JMSProducer producer = context.createProducer();

            try {
                producer.setProperty("eventId", "order:" + orderId)
                        .send(queue, orderId);
                context.commit();

            } catch (RuntimeException error) {
                context.rollback();
                throw error;
            }
        }
    }
}
```

Each call to `sendOne` has its own context so multiple tasks can execute concurrently, provided the provider and ConnectionFactory/connection pooling are configured properly. `JMSContext` implements `AutoCloseable`, supporting try-with-resources; **JMS 1.1-style `Session`/`Connection` do not share the same AutoCloseable contract**.

**Be careful with versions:**

- JMS 1.1 API: `javax.jms`, `Connection`/`Session`/`MessageProducer`/`MessageConsumer`.
- JMS 2.0: adds `JMSContext`/`JMSProducer`/`JMSConsumer` under the same `javax.jms` namespace.
- Jakarta Messaging 3.x: corresponding types belong to `jakarta.jms`; pick the **client artifact** matching your namespace and framework.

Classic/Artemis broker configuration does not rewrite Java imports. Never grab a `javax.jms` snippet and pair it with `jakarta.jms.ConnectionFactory` in the same class.

## 9. With Spring JMS: share `JmsTemplate`, never share a raw `Session`

In Spring applications, a standard way to avoid manually managing Sessions is using `JmsTemplate` alongside listener containers.

### 9.1. Sending from multiple request threads

Once configured, `JmsTemplate` is designed to be reused safely across threads. It acquires/creates connections and sessions via the `ConnectionFactory` and pooling/caching policies during operations:

```java
@Service
public class OrderPublisher {
    private final JmsTemplate jmsTemplate;

    public OrderPublisher(JmsTemplate jmsTemplate) {
        this.jmsTemplate = jmsTemplate;
    }

    public void publish(String orderId) {
        jmsTemplate.convertAndSend("orders.process", orderId);
    }
}
```

The singleton `OrderPublisher` bean can be invoked concurrently by many HTTP requests without storing a raw `Session` in a field. **Do not mutate `JmsTemplate` configuration while threads are sending.** Delivery mode and transaction settings must match the application's `ConnectionFactory`, transaction manager, and setup.

With Spring Boot 3/Jakarta, JMS imports are `jakarta.jms`; the Spring class above illustrates the pattern and requires matching dependencies/context.

### 9.2. Scaling consumers via listener container

Spring JMS annotation example:

```java
@JmsListener(destination = "orders.process",
             concurrency = "3-8")
public void onOrder(String orderId) {
    processIdempotently(orderId);
}
```

The listener container manages independent consumers/Sessions according to concurrency and configuration. `"3-8"` is illustrative and must be verified on the specific container; do not assume every callback immediately spawns 8 Java threads.

For reliable rollback/redelivery, configure container transactions appropriately—such as `sessionTransacted=true` where supported on the factory/container, or an appropriate transaction manager. Remember **a local JMS transaction does not include DB transactions** unless a coordination mechanism is configured; idempotent processing remains necessary.

### 9.3. Session pooling must respect ownership

A well-behaved session pool:

1. Leases a Session to **only one borrower at a time**.
2. Allows the same session to be reused sequentially after the borrower returns it.
3. Resets/rolls back uncommitted state and cleans up cached producers/consumers per policy.
4. Caps Session/connection counts and invalidates broken resources after failover.
5. Never retains a borrowed `Session` in a singleton or in a callback executing after returning to the pool.

**Never use `ThreadLocal<Session>` as a "DIY pool"** without managing cleanup, transaction recovery, and thread-pool lifecycles.

## 10. When scaling consumers, what resources actually increase?

Creating more Sessions/consumers increases concurrency, but it is not free.

| Increasing count | Positive impact | Costs/risks to measure |
|---|---|---|
| Connection | Isolates transport, credentials, failover | Sockets, TLS handshakes, reconnect storms, file descriptors |
| Session | Adds independent JMS processing lanes | Session state, transaction overhead, thread/container resources |
| Consumer | Reads in parallel from queue as broker distributes | Prefetch/window, unacked messages, fairness, client memory |
| Producer | Enables parallel publishing | Send buffers, journal pressure, broker/disk throughput |
| Thread/worker | Increases CPU parallelism for independent handlers | Context switching, DB pool contention, memory, lock contention |

### 10.1. Prefetch/window affects client RAM, does not replace Sessions

ActiveMQ Classic typically uses **message-count prefetch** for queue consumers; Artemis Core JMS uses a **byte-based consumer window**. Increasing Session/consumer counts can sharply increase in-flight messages buffered inside the client.

For example, 8 consumers each with prefetch 100 and average 128 KiB payloads:

```text
8 × 100 × 128 KiB = 102,400 KiB ≈ 100 MiB payload
```

That is payload estimate alone, excluding objects, buffers, processing queues, and garbage collection. As a result, adding consumers can boost throughput yet cause consumer JVM OOM if windows are too wide or handlers are slow.

With Artemis, byte-window limits and provider/version semantics should be measured empirically. Lowering prefetch/window reduces in-flight memory but increases network round-trips. Avoid assuming one setting fits all payload sizes.

### 10.2. Watch message ordering and `JMSXGroupID`

A queue with multiple consumers/Sessions does not guarantee **business completion order** stays strictly ordered under parallel processing, redelivery, or failover.

If each `orderId` requires sequential processing, consider message grouping (`JMSXGroupID`) per broker/provider alongside database idempotency. A message group is typically pinned to one consumer at a time, yet failover/rollback can still cause redelivery; test under real scenarios.

### 10.3. Shared topic subscriptions differ from sharing a Java `MessageConsumer`

If multiple Billing instances need to share load on a **JMS topic subscription**, use a shared subscription per JMS 2.0/provider or an explicitly managed subscription queue. Each instance should still hold **its own Session/consumer**. "Shared subscription" means **sharing a subscription's backlog inside the broker**, not sharing one **`MessageConsumer` object** in the JVM across threads.

## 11. Error handling, restarts, and transactions when each worker owns a Session

Separating Sessions solves thread safety, yet distributed failure design is still required:

| Scenario | Behavior to expect | How to handle |
|---|---|---|
| `send()` timeout or `commit()` disconnect | Producer cannot tell whether broker committed | Retry with `eventId`; idempotent downstream; log uncertain outcome |
| Consumer DB commit then crash before `session.commit()` | Broker may redeliver | Unique key/idempotency table in DB |
| Consumer throws exception | Rollback and retry per broker policy | Redelivery delay, max attempts, DLQ, poison-message handling |
| Worker thread dies | Session/consumer may leak without cleanup | `try/finally`, supervisor, health checks |
| Broker failover | Old Session may become invalid; client reconnects depending on provider | Test recovery/transaction state; recreate resources as needed |
| App shutdown | Uncommitted in-flight messages exist | Stop taking work, wait for handlers, commit/rollback, then close consumer/session/connection |
| Shared Connection closed by one worker | All Sessions on Connection are disrupted | Only the coordinator/container owner may close the Connection |

### 11.1. JMS transactions and database transactions remain separate

A worker with its own Session:

```text
receive(JMS)
    -> process and DB commit
    -> JMS session.commit()
```

If the process crashes between the two commits, the message can be redelivered. To avoid executing side effects twice:

- Design an idempotency key by `eventId`/business key with a unique constraint in the DB.
- Persist the "processed" marker in the same DB transaction as the business update.
- If a producer must emit events after a DB update, consider the transactional outbox pattern.
- Use XA/JTA only when infrastructure and actual requirements justify the operational cost of distributed transaction recovery.

Never accidentally bundle unrelated orders into one Session transaction by leaving a Session shared.

### 11.2. Cleanup boundaries belong to the owner

For Sessions created by a worker, the worker is responsible for closing `MessageConsumer`/`MessageProducer` and `Session` in `finally`. For a shared Connection, the coordinator is responsible for closing the Connection **after** workers have stopped using their Sessions.

If Sessions come from a pool/framework, do not arbitrarily call `connection.close()` from a worker unless the pooling contract states otherwise; "close" may mean **returning the resource** to the pool rather than closing the underlying socket.

## 12. Hands-on exercises and required verifications

Do not just run two threads and conclude thread-safety because "no exception occurred." Races can be rare and load-dependent. Set up tests with measurable outcomes.

### Experiment A — Reproducing a shared Session bug (test-only)

1. Create one transacted Session and one shared producer.
2. Have two tasks send messages with distinct `eventId`s using a barrier so send/commit calls overlap closely.
3. Record the order of send, commit, rollback, callback outcomes, and messages on the queue.
4. Compare against two separate Sessions.

**Purpose:** observe that a Session does not isolate transactions per task. **Do not treat an error-free run as valid proof**; the shared design violates the rule even when a test rarely triggers a race.

### Experiment B — Two producer workers, two independent transactions

1. Run two workers, each with its own Session.
2. Worker A sends 100 events and commits each event.
3. Worker B sends 100 events, intentionally rolling back every 10th event.
4. Reconcile truly committed `eventId`s via a consumer and DLQ if configured.

**Pass criterion:** rolling back B does not lose A's messages; each Session affects only its own transaction. To avoid ambiguous results, configure a clean queue per test and control when consumers read.

### Experiment C — Concurrent consumers vs. Session count

1. Run 1 Session + 2 consumers/listeners with a simulated 200 ms handler.
2. Measure throughput and simultaneous active callbacks.
3. Run 2 Sessions + 2 consumers on the same queue under the same workload.
4. Compare throughput, concurrent callbacks, broker delivering count, and CPU.

**Pass criterion:** prove multiple consumers sharing one Session do not equal multiple parallel Sessions. Measure rather than guessing throughput scales linearly.

### Experiment D — CLIENT_ACKNOWLEDGE and Session scope

1. In a sequential test, use one `Session.CLIENT_ACKNOWLEDGE` to receive messages A and B.
2. Call `acknowledge()` on B, then restart the consumer cleanly.
3. Observe whether A and B remain pending/redelivered per Session semantics.
4. Repeat with two Sessions, each receiving one message.

**Pass criterion:** understand `acknowledge()` as Session-scoped rather than tied to a single Java variable/Thread. You do not need two concurrent threads to prove this property.

### Experiment E — Callback offloading can ACK prematurely

1. Use an `AUTO_ACKNOWLEDGE` listener that hands work to an executor and returns immediately.
2. Pause the executor before DB write; observe the callback has already returned.
3. Kill the app during the test and check whether work was lost.
4. Switch to container concurrency with proper transactions, finishing work before ack/commit, and retest.

**Pass criterion:** the listener must not ack/return successfully before work is completed or durably stored elsewhere.

### Experiment F — Worker crash and resource recovery

1. Run 4 Sessions/4 consumers.
2. Kill or disconnect one worker mid-processing.
3. Inspect redelivery, requeue/DLQ, in-flight counts, and Session/consumer metrics after reconnect.
4. Gracefully shut down the app and compare in-flight counts before/after.

**Pass criterion:** no prolonged resource leaks; uncommitted messages are still handled per policy; idempotency protects side effects.

### Sample result table

| Case | Threads | Connections | Sessions | Producers/Consumers | Ack/transaction | Expected | Result |
|---|---:|---:|---:|---|---|---|---|
| Shared Session (bug repro) | 2 | 1 | 1 | 1 producer | Transacted | Lacks isolation; do not use | |
| Correct producers | 4 | 1 | 4 | 4 producers | Separate commits | No cross-commits | |
| Shared-Session consumers | 1 callback lane | 1 | 1 | 2 consumers | AUTO_ACK | Serialized callbacks | |
| Correct consumers | 3 | 1 | 3 | 3 consumers | Transacted | Concurrent processing; independent retries | |
| Spring listener container | Per config | Per factory | >= concurrent lanes | Container-managed | Container config | Bounded concurrency | |

**Evidence to keep:** test data/`eventId`s, broker producer/consumer counts, Session counts, enqueue/ack rates, pending/delivering messages, send/rollback errors, callback start/end logs, unique business effects in DB, client heap and GC.

## 13. Choosing an architecture by requirement

| System | Recommended pattern | Reason |
|---|---|---|
| HTTP service receiving many requests to send JMS | `JmsTemplate`/pooled factory or bounded publisher workers | Never exposes raw Sessions to request threads |
| High-throughput batch publisher | One Session/producer per worker, committing in suitable batches | Resource reuse, per-worker transaction isolation |
| Order-processing consumers | N Sessions + N consumers on the same queue | Competing consumers, independent callbacks/acks |
| Multi-instance Billing topic | Shared subscription or shared subscription queue, each instance with its own Session | Single group backlog distributed across workers |
| Consumer receiving command and emitting JMS event | One transacted Session **within the same worker** for receive/send | Shared local JMS transaction, not shared cross-thread |
| Small Java SE app, low message rate | One Session on one sequential thread | Simple, contract-compliant; scale after measuring |
| Spring Boot/Jakarta app | Container-managed JMS resources and matching namespace | Framework handles lifecycle/pooling and errors |

**There is no universal optimal Session count.** The balance depends on throughput, handler latency, DB pool size, transaction size, prefetch/window, payload size, broker CPU/disk, and network.

## 14. Pre-production checklist

- [ ] No singleton/static `Session`, `MessageProducer`, or `MessageConsumer` is used concurrently across threads.
- [ ] Each worker/callback lane owns an independent Session or is exclusively container-managed.
- [ ] Transactions and acknowledgments are explicitly scoped at the **Session level**.
- [ ] `message.acknowledge()` is never called from another thread while the Session holds unfinished work.
- [ ] `onMessage()` callbacks never return successfully before completing/persisting work requiring ACK.
- [ ] `Connection.start/stop/close` has a single lifecycle owner; workers never close the shared Connection.
- [ ] Producers/consumers/Sessions are properly closed or returned to the pool on failure/shutdown.
- [ ] Worker failures are observed via `Future`/logs/metrics; tasks never vanish silently.
- [ ] Session pools, Spring listener containers/`JmsTemplate` are configured and tested with the right JMS/Jakarta namespace.
- [ ] Session/consumer counts, in-flight/prefetch, heap, throughput, and backlog have been measured under scale.
- [ ] Retry/rollback/DLQ and idempotency have been tested on crashes between DB commit and JMS commit.
- [ ] `synchronized` is never relied upon to paper over shared transaction state.
- [ ] ActiveMQ Classic/Artemis/JMS client versions have been tested under realistic concurrency scenarios.

## 15. Official references

1. [Java EE 7 JMS Session API](https://docs.oracle.com/javaee/7/api/javax/jms/Session.html): defines Session as a single-threaded context, transactions, acknowledgment, and callbacks.
2. [Jakarta Messaging 3.1 Specification](https://jakarta.ee/specifications/messaging/3.1/): Session/`JMSContext` contract, simplified API, and concurrency rules.
3. [Apache ActiveMQ Classic — Prefetch Limit](https://activemq.apache.org/components/classic/documentation/what-is-the-prefetch-limit-for): role of prefetch in consumers.
4. [Apache Artemis — Using JMS](https://artemis.apache.org/components/artemis/documentation/latest/using-jms.html): Java JMS applications with Artemis.
5. [Apache Artemis — Flow Control](https://artemis.apache.org/components/artemis/documentation/latest/flow-control.html): consumer window and producer flow control.
6. [Spring Framework — JMS Integration](https://docs.spring.io/spring-framework/reference/integration/jms.html): `JmsTemplate`, listener containers, and transactions.

> **Remember:** **A Connection can serve multiple threads via multiple Sessions; a Session is the boundary of one thread and one transaction/acknowledgment context at a time.** Producers, consumers, and listeners must respect that boundary. To scale throughput, create multiple independent Sessions or let a framework/container manage them; never turn one Session into a shared resource across an entire thread pool.

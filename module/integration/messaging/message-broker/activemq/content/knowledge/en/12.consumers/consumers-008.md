# Stopping Reception, Finishing In-Flight Work, and Closing Consumers Safely

> **Chapter:** Consumer  
> **Scope:** Java/JMS with Apache ActiveMQ Artemis and ActiveMQ Classic. Focuses on *graceful shutdown* of standalone consumers, including synchronous `receive()`, asynchronous `MessageListener`, transactions/acknowledgment, and broker redelivery effects.

## 1. Scenario: Receiving SIGTERM While Processing an Order

A `fulfillment-worker` service is consuming from the `shutdown.jobs` queue. Each message requires calling a warehouse system and updating a database over 3–20 seconds. During a new deployment, the orchestrator sends a stop signal to the process. If the worker closes its connection immediately, an active job may be cut off after DB commit but before JMS confirmation; the broker will redeliver it and potentially create a duplicate shipment. If the worker keeps receiving indefinitely, the rollout never finishes cleanly.

Therefore, shutdown requirements are:

1. **Stop starting new work.** Upon receiving a stop request, the worker takes no more jobs from the queue; remaining jobs wait for other workers or later restart.
2. **Allow in-progress tasks to finish within a time budget.** If a job has already been received and started, finish it and `commit()`/ACK properly.
3. **Return unprocessed messages.** If a message was just received right as the stop signal arrived before business logic began, `rollback()` in a transacted session instead of silently ACKing.
4. **Close consumer, session, and connection after draining.** Release client resources and return uncommitted deliveries to the broker's redelivery mechanism.
5. **Enforce a finite shutdown deadline.** If an external DB/API hangs, you cannot wait forever; configure timeouts, readiness, and process grace periods alongside idempotent handlers.

**Graceful shutdown does not guarantee business-level exactly-once.** It reduces mid-work interruptions; you must still tolerate redeliveries when broker/client connectivity drops or processes are forcibly killed.

~~~mermaid
flowchart LR
    R[RUNNING: receiving jobs] -->|SIGTERM / stop request| Q[QUIESCING: stop taking new jobs]
    Q -->|Job in progress| D[DRAINING: complete task]
    Q -->|No job in progress| C[CLOSING]
    D -->|Business succeeds| A[Commit JMS / ACK]
    D -->|Cannot complete| B[Rollback / redelivery]
    A --> C
    B --> C
    C --> X[CLOSED: release consumer/session/connection]
~~~

Note that `rollback()` does not automatically compensate actions already written outside JMS. Specifically, if an HTTP email call succeeded and JMS rolls back, redelivery still risks sending the email twice. The idempotency section at the end addresses that limit.

## 2. Easily Confused JMS Methods During Shutdown

Suppose an application holds `Connection`, `Session`, and `MessageConsumer` in classic JMS, or `JMSContext` and `JMSConsumer` in Jakarta Messaging.

| Operation | Primary effect | What **must not** be inferred |
|---|---|---|
| Set application flag `stopRequested=true` | Worker proactively stops calling `receive()` on next loop iteration | Broker has not yet closed the consumer or reclaimed already-received messages |
| `Connection.stop()` or `JMSContext.stop()` | Pauses **delivery for consumers sharing the connection**; waits for active `MessageListener`s to finish before returning | Does not close connection, commit/ACK transactions, or delete queues |
| `MessageConsumer.close()` / `JMSConsumer.close()` | Closes **this consumer**; if `receive()` or a listener is executing on another thread, close must wait per spec | Does not guarantee external side effects outside JMS succeeded |
| `Session.commit()` / `JMSContext.commit()` | Commits the JMS transaction: confirms consumed messages and finalizes sends in that transaction | Does not commit external DB transactions without an integration mechanism |
| `Session.rollback()` / `JMSContext.rollback()` | Aborts current JMS transaction; uncommitted received messages become eligible for redelivery per policy | Does not undo prior emails, HTTP requests, or DB commits |
| `Session.close()` | Closes the session and its consumers; **rolls back** open local transactions | Does not auto-commit an uncommitted transaction |
| `Connection.close()` / `JMSContext.close()` | Tears down JMS resources, waits for related callbacks/receives per API contract; uncommitted local transactions roll back | Not equivalent to "all hanging jobs succeeded" |

Two points from the Jakarta Messaging spec are especially important:

- `Connection.stop()` **does not return before current listeners return**. Meanwhile, active callbacks remain allowed to use their connection/session features to finish processing. A `receive(timeout)` on a stopped connection can still time out and return `null`.
- `Session.close()` and `JMSContext.close()` **do not auto-commit** incomplete transactions. With `CLIENT_ACKNOWLEDGE` sessions, closing the connection also does not force-ACK unacknowledged messages.

### Avoid Calling stop/close from Inside `onMessage()`

A `MessageListener` should not call `connection.stop()`, `connection.close()`, `session.close()`, `context.stop()`, or `context.close()` on the objects hosting that callback itself. Jakarta Messaging allows implementations either to throw `IllegalStateException`/`IllegalStateRuntimeException` or perform specific stop/close actions, making such code **non-portable**. In some older models, it also risks circular waiting and deadlock.

Spec exception: a callback **is permitted** to close its own `MessageConsumer`/`JMSConsumer`. Even so, to manage worker-wide shutdown cleanly, this article uses a **separate orchestrator thread** to request stopping while the callback simply finishes its work.

**Do not call arbitrary session methods concurrently from multiple threads.** `Session`/`JMSContext` normally restricts usage to one thread; keep `receive`, `commit`, and `rollback` on the session-owning thread. The fact that `close` is permitted concurrently in some cases does not make all session operations thread-safe.

## 3. Choosing a Strategy by Message Reception Style

### 3.1. Synchronous Consumer Using `receive(timeout)`

This is the easiest path to control for a worker:

~~~text
while (!stopRequested) {
    message = consumer.receive(500 ms);
    if (message == null) continue;

    if (stopRequested) {
        session.rollback();   // Just received, not yet processed: return it.
        break;
    }

    processBusiness(message); // Complete or fail cleanly.
    session.commit();         // Only after business logic succeeds.
}

consumer.close();
session.close();
connection.close();
~~~

A shutdown hook callback **only sets the stop flag**. The worker executes all JMS calls sequentially on its own thread. Choosing `receive(500)` over infinite `receive()` lets the worker spot stop signals quickly even when the queue is empty; 500 ms is an example value balancing shutdown latency against polling overhead.

**Race window:** if `receive()` returns a message right as the stop signal arrives, check `stopRequested` again **after receive**. If business work hasn't started, roll back that message and exit; if it has started, try to finish and commit within the budget.

### 3.2. Asynchronous Consumer Using `MessageListener`

With `consumer.setMessageListener(listener)`, a provider-managed thread invokes `onMessage()`. Calling `Connection.stop()` from **another orchestrator thread** forces the provider to wait for active callbacks to return; those callbacks must still `commit()` or `rollback()` before returning.

~~~mermaid
sequenceDiagram
    participant O as Orchestrator
    participant M as Shutdown controller
    participant J as JMS Connection
    participant L as onMessage()
    participant D as Business DB
    O->>M: SIGTERM
    M->>J: stop() from orchestrator thread
    Note over J: No new callbacks dispatched
    L->>D: Finish current processing
    D-->>L: Commit DB
    L->>J: JMS session.commit()
    L-->>J: onMessage() returns
    J-->>M: stop() returns
    M->>J: close consumer/session/connection
~~~

**Beware async offloading inside callbacks:** if `onMessage()` just runs `executor.submit(job)` and returns immediately, `Connection.stop()` may return while the executor job **is still running**. You would then have to track `inFlight` yourself, drain the executor with a timeout, and tie ACK to job completion. Because `Session` is not thread-safe, never arbitrarily call `session.commit()` from another executor task.

### 3.3. Choosing an ACK Mode That Enables Meaningful Draining

| Mode | When acknowledgment occurs | Suitable for shutdown? |
|---|---|---|
| `AUTO_ACKNOWLEDGE` + synchronous receive | Provider auto-acks when `receive()` returns the message per JMS | **Unsuitable** if business logic runs after `receive()` and needs rollback on failure |
| `AUTO_ACKNOWLEDGE` + MessageListener | Provider auto-acks when `onMessage()` returns normally | Usable for short handlers, though lacks explicit commit point for external work |
| `CLIENT_ACKNOWLEDGE` | Code calls `message.acknowledge()`; can ACK **all messages received in the same session** | Requires controlling unacked counts; do not assume it ACKs only the current message |
| `SESSION_TRANSACTED` | Code calls `commit()`/`rollback()` per JMS unit of work | **Used in this lab**, because completion boundaries are explicit and verifiable |

For shutdowns that wait for a message to finish processing before confirming, a transacted session is clear. However, JMS transactions only cover **JMS operations on that session**, unless your app coordinates external resources via an appropriate mechanism. Never put a DB commit and JMS commit next to each other assuming they are atomic.

## 4. Preparing the Broker and Test Messages

Examples use a local **ActiveMQ Artemis** broker with a CORE acceptor at `tcp://127.0.0.1:61616` and an anycast queue created before producers send.

In `ARTEMIS_INSTANCE/etc/broker.xml`, place this **inside the existing `<addresses>` section**:

~~~xml
<address name="shutdown.jobs">
    <anycast>
        <queue name="shutdown.jobs">
            <durable>true</durable>
        </queue>
    </anycast>
</address>
~~~

Only add if no address/queue with that name exists; preserve all other broker settings. The lab user needs `send` permission for the producer and `consume` for the consumer on this address; use an appropriately authorized lab account.

Example redelivery policy inside the existing `<address-settings>` if you want to observe retries:

~~~xml
<address-setting match="shutdown.jobs">
    <redelivery-delay>1000</redelivery-delay>
    <max-delivery-attempts>5</max-delivery-attempts>
    <dead-letter-address>DLQ</dead-letter-address>
</address-setting>
~~~

`DLQ` must be declared or provisioned per your broker configuration. Do not assume every instance predefines this queue; verify before using. Other policies like TTL, expiry, and dead addresses also affect message retention.

**Broker distinction:** ActiveMQ Classic uses different destination/redelivery configurations than Artemis. The `broker.xml` snippet above is **Artemis-specific**; the graceful shutdown logic uses standard JMS APIs and transfers to Classic once you update the `ConnectionFactory`, namespace, and broker configuration for your running version.

## 5. Complete Java Code: Graceful Shutdown for Synchronous Consumers

### 5.1. Prerequisites

Uses Java 17, Artemis Jakarta Messaging client, and an account with consume permission. In `pom.xml` of a separate practice project:

~~~xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
    <artemis.version>2.33.0</artemis.version>
</properties>
<dependencies>
    <dependency>
        <groupId>org.apache.activemq</groupId>
        <artifactId>artemis-jakarta-client</artifactId>
        <version>${artemis.version}</version>
    </dependency>
</dependencies>
~~~

The client version here is a **published example** illustrating a dependency set; verify Java, broker, and API namespace compatibility in real runs. If your app uses `javax.jms.*`, pick the corresponding client line; do not mix with `jakarta.jms.*`.

Supply `ARTEMIS_USER` and `ARTEMIS_PASSWORD` via process environment variables. Store real passwords in environment secrets/configs, never directly in source code.

### 5.2. Consumer with Stop Flag, Transactions, and Shutdown Hook

~~~java
import jakarta.jms.JMSConsumer;
import jakarta.jms.JMSContext;
import jakarta.jms.Message;
import jakarta.jms.Queue;
import jakarta.jms.TextMessage;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

import java.util.concurrent.atomic.AtomicBoolean;

public final class GracefulOrderConsumer {
    private static final String URL = "tcp://127.0.0.1:61616";
    private static final String QUEUE = "shutdown.jobs";
    private static final long POLL_MS = 500;
    private static final long SHUTDOWN_WAIT_MS = 35_000;

    public static void main(String[] args) throws InterruptedException {
        AtomicBoolean stopRequested = new AtomicBoolean(false);

        Thread worker = new Thread(
            () -> runWorker(stopRequested), "jms-consumer-worker");

        // Hook does not call JMSContext.close()/stop() on the worker thread.
        // It only sets the stop signal and waits for the worker to finish.
        Runtime.getRuntime().addShutdownHook(new Thread(() -> {
            System.out.println("[shutdown] requesting stop accepting jobs");
            stopRequested.set(true);
            try {
                worker.join(SHUTDOWN_WAIT_MS);
                if (worker.isAlive()) {
                    System.err.println(
                        "[shutdown] drain timed out, process exiting; "
                        + "uncommitted messages may be redelivered");
                } else {
                    System.out.println("[shutdown] worker closed JMS");
                }
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
            }
        }, "jms-shutdown-hook"));

        worker.start();
        worker.join();
    }

    private static void runWorker(AtomicBoolean stopRequested) {
        String user = requiredEnv("ARTEMIS_USER");
        String password = requiredEnv("ARTEMIS_PASSWORD");

        ActiveMQConnectionFactory factory =
            new ActiveMQConnectionFactory(URL);

        try (JMSContext context = factory.createContext(
                user, password, JMSContext.SESSION_TRANSACTED)) {

            context.setAutoStart(false);
            Queue queue = context.createQueue(QUEUE);
            JMSConsumer consumer = context.createConsumer(queue);
            context.start();

            System.out.println("[worker] started receiving messages");
            while (!stopRequested.get()) {
                Message message = consumer.receive(POLL_MS);
                if (message == null) {
                    continue; // Timed out; loop back to check stop flag.
                }

                if (stopRequested.get()) {
                    // Race: message just received, business logic not started.
                    context.rollback();
                    System.out.println(
                        "[worker] returned unprocessed message to queue");
                    break;
                }

                try {
                    process(message);  // Has real business timeouts.
                    context.commit();  // ACK message in JMS transaction.

                    System.out.println("[worker] committed "
                        + message.getStringProperty("eventId"));
                } catch (Exception failure) {
                    try {
                        context.rollback();
                    } catch (Exception rollbackFailure) {
                        failure.addSuppressed(rollbackFailure);
                    }

                    if (failure instanceof InterruptedException) {
                        Thread.currentThread().interrupt();
                    }
                    System.err.println(
                        "[worker] error, attempted rollback: " + failure);

                    // Stop demo to avoid tight-looping a poison message.
                    // Production needs retry/backoff/DLQ and alerting policy.
                    break;
                }
            }

            // Only the worker thread touches JMSContext and consumer.
            // No business logic is still executing at this point.
            context.stop();
            consumer.close();
            System.out.println("[worker] consumer closed safely");
        } catch (Exception failure) {
            // If connection fails during stop/close, provider decides
            // redelivery of uncommitted messages.
            System.err.println("[worker] JMS error: " + failure);
        }
    }

    private static void process(Message message) throws Exception {
        if (!(message instanceof TextMessage text)) {
            throw new IllegalArgumentException(
                "Lab only accepts TextMessage");
        }

        String eventId = text.getStringProperty("eventId");
        System.out.println(
            "[business] starting eventId=" + eventId
            + ", body=" + text.getText());

        // Simulate a 3-second task. Real systems need explicit
        // HTTP/DB timeouts, idempotency, and controlled error handling.
        Thread.sleep(3_000);

        System.out.println("[business] finished eventId=" + eventId);
    }

    private static String requiredEnv(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing variable " + key);
        }
        return value;
    }
}
~~~

### 5.3. Why Does This Design Handle All Three Stop Timings?

| When stop signal arrives | What the worker does |
|---|---|
| Waiting inside `receive(500)` | Waits for timeout/message, checks flag, starts no new work |
| `receive()` just returned a message before entering `process()` | `rollback()` then exits loop; message is eligible for redelivery |
| Already inside `process()` | Finishes processing, calls `commit()`; then sees stop flag and closes JMS |

**Code observation:** the stop flag is checked before the loop and right after `receive` returns. When the stop signal arrives **during `process()`**, the hook **does not interrupt the worker**; the worker proceeds to commit. Bounded shutdown is enforced by `SHUTDOWN_WAIT_MS` and real I/O timeouts.

This code is for **one worker / one session**. To process multiple jobs concurrently, create multiple independent workers with their own sessions/contexts and wait for all to finish. Never share one `JMSContext` across worker threads.

**Important deadline note:** if the shutdown hook waits 35 seconds while external work hangs indefinitely, once the hook finishes the JVM may be killed by the OS/orchestrator before the context closes. Uncommitted messages must remain eligible for redelivery. Never report "shutdown fully succeeded" simply because the hook returned.

### 5.4. Producer to Generate Test Data

Run the sender program after the broker and queue are ready. It sends 5 persistent messages in a single JMS transaction:

~~~java
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSContext;
import jakarta.jms.Queue;
import jakarta.jms.TextMessage;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public final class GracefulTestPublisher {
    public static void main(String[] args) throws Exception {
        String user = System.getenv("ARTEMIS_USER");
        String password = System.getenv("ARTEMIS_PASSWORD");
        if (user == null || user.isBlank()
                || password == null || password.isBlank()) {
            throw new IllegalStateException("Missing Artemis credentials");
        }

        ActiveMQConnectionFactory factory =
            new ActiveMQConnectionFactory("tcp://127.0.0.1:61616");

        try (JMSContext context = factory.createContext(
                user, password, JMSContext.SESSION_TRANSACTED)) {
            Queue queue = context.createQueue("shutdown.jobs");
            for (int i = 1; i <= 5; i++) {
                String eventId = "shutdown-lab-" + i;
                TextMessage message = context.createTextMessage(
                    "{\"eventId\":\"" + eventId + "\"}");
                message.setStringProperty("eventId", eventId);

                context.createProducer()
                    .setDeliveryMode(DeliveryMode.PERSISTENT)
                    .send(queue, message);
            }
            context.commit();
            System.out.println("Published 5 messages.");
        }
    }
}
~~~

Here `eventId` is fixed for lab simplicity. In real systems, it must be assigned once per **business event**, kept identical across timeout retries, and used by consumers for deduplication.

## 6. SIGTERM Practice: Stop Receiving While Finishing In-Flight Jobs

### 6.1. Verifying a Normal Run

1. Use Artemis Console to confirm `shutdown.jobs` is empty with no other consumers.
2. Run `GracefulTestPublisher` once. The queue holds 5 messages once committed if no one else consumes them.
3. Start `GracefulOrderConsumer` in a terminal.
4. Watch the log sequence `[business] starting` → `[business] finished` → `[worker] committed` for each message; each simulated job takes ~3 seconds.
5. Let the worker consume all five messages and observe the queue count drop to 0; then request shutdown.

Expected result: the worker creates no new messages on shutdown; `context.stop()` and `consumer.close()` run at the end, and connection/session close via `try-with-resources`.

### 6.2. Verifying Shutdown Mid-Processing

1. Empty the queue again; run the publisher to enqueue 5 messages.
2. Start the consumer and wait until logs show a message started processing.
3. Request process termination: on Linux/macOS send `SIGTERM` via orchestrator or `kill -TERM <pid>`; in an interactive terminal use Ctrl+C. On Windows, Ctrl+C in a console can trigger shutdown hooks; forceful "End task" does not necessarily run hooks.
4. Observe: the hook prints `requesting stop accepting jobs`, the active message continues to `finished` and `committed`, and then the worker closes the consumer.
5. Restart the consumer to process remaining messages sitting in the queue.

Example plausible log sequence:

~~~text
[worker] started receiving messages
[business] starting eventId=shutdown-lab-1
[shutdown] requesting stop accepting jobs
[business] finished eventId=shutdown-lab-1
[worker] committed shutdown-lab-1
[worker] consumer closed safely
[shutdown] worker closed JMS
~~~

Do not require **exactly one message** to commit before shutdown on every run: SIGTERM timing, prefetch, and processing speed vary. What to verify is *no new job is intentionally started after the stop flag is observed; any in-flight job explicitly commits or rolls back; remaining messages are not lost*.

### 6.3. Key Failure Tests

| Test | What to observe | Interpretation |
|---|---|---|
| Stop on empty queue | Worker exits after poll timeout; does not hang in infinite `receive()` | Stop flag works |
| Stop while job running | Job finishes and JMS commits before close | Drain works |
| Throw exception in `process()` | JMS rolls back; message eligible for redelivery per policy | Does not falsely ACK failed jobs |
| Forced kill, hook cannot run | Broker detects lost session/connection; uncommitted message can be redelivered | Graceful shutdown **does not replace** idempotency |
| Reduce grace period shorter than job duration | Worker risks being killed before commit | Adjust I/O timeouts and stop deadline |
| Two competing consumers on same queue | Surviving consumer handles remaining backlog | Queue stays served after one instance stops |

Also inspect `delivering count` or unacknowledged messages on the broker if supported by admin tools; queue depth alone can trick you into confusing **in-flight** messages with ACKed messages.

## 7. Callback Consumers: Stopping Safely with `MessageListener`

For applications using the classic JMS API, an example single-listener flow:

~~~java
Connection connection = factory.createConnection(user, password);
Session session = connection.createSession(
    true, Session.SESSION_TRANSACTED);
Queue queue = session.createQueue("shutdown.jobs");
MessageConsumer consumer = session.createConsumer(queue);

consumer.setMessageListener(message -> {
    try {
        processBusiness(message); // Runs synchronously inside onMessage.
        session.commit();         // ACK right after task succeeds.
    } catch (Exception failure) {
        try {
            session.rollback();
        } catch (JMSException rollbackFailure) {
            failure.addSuppressed(rollbackFailure);
        }
        logFailure(failure);
    }
});
connection.start();
~~~

This snippet is a **logic pattern placed inside a class defining `processBusiness` and `logFailure`**, not a standalone compilable program. Create objects using the client matching `jakarta.jms.*` or `javax.jms.*`; the listener uses **only its own session**, never handing the `Session` off to other threads.

When shutdown is needed, the **orchestrator thread**—never `onMessage()`—calls:

~~~java
// Must run from the lifecycle orchestrator thread outside the callback.
connection.stop();   // Wait for all running onMessage calls to finish.
consumer.close();    // Close consumer after delivery is paused.
session.close();     // No uncommitted transactions remain.
connection.close();  // Release sockets and provider resources.
~~~

If a callback takes 20 seconds, `connection.stop()` can wait until the callback returns. If the callback updated the DB successfully yet `session.commit()` fails, the catch block should roll back if possible and **not mark the job successful**; the message can still be redelivered.

**Defining "in-flight":** for a JMS listener, the `stop()` contract waits until `onMessage()` returns. If the callback submits work to a thread pool and returns immediately, the orchestrator must **independently** drain that pool and enforce safe confirmation rules; you cannot rely on `connection.stop()` alone. The simplest safe approach is processing and committing **synchronously on the listener thread**, or using a framework/listener container that manages session lifecycles and acknowledgment.

### Operations to Avoid

~~~java
consumer.setMessageListener(message -> {
    // DO NOT do the following:
    // connection.stop();  // Can fail or cause non-portable behavior.
    // session.close();    // Non-portable from inside the listener itself.
    // connection.close(); // Non-portable from inside the listener itself.
});
~~~

Also avoid arbitrarily calling `setMessageListener(null)` while a listener is active; the spec does not guarantee behavior when swapping listeners concurrently. To stop a consumer, use an explicit lifecycle and call `close`/`stop` at the proper time.

## 8. Relation to ActiveMQ Artemis, Classic, and Consumer Buffers

When a broker dispatches messages, clients may **pre-receive/prefetch** them to raise throughput. Thus, never assume "the worker hasn't called `process()` yet" means the message is still sitting ready on the broker.

- **ActiveMQ Artemis:** clients use consumer windows/credits and buffering. Messages may be recorded by the broker as *delivering* even before the app finishes processing. If a session closes without ACK/commit, those messages become eligible to return to the queue per broker mechanics.
- **ActiveMQ Classic:** clients have their own prefetch, redelivery, and failover policies. Messages may already be dispatched to the consumer before shutdown. Measure `in-flight` and verify the redelivery policy for your exact version.
- **Both:** gracefully closing a queue consumer **does not delete the queue** and does not erase stored backlog. For a **durable topic subscription**, closing a consumer is not equivalent to calling `unsubscribe()`; the durable subscription persists while no subscriber is online, per broker policy.

If the goal is reducing "messages buffered at the client", you can test provider consumer window/prefetch settings under realistic load. However, lowering prefetch can markedly reduce throughput; you do not need to change it just to implement proper stop–drain–commit–close logic.

## 9. Shutdown Deadlines and Behavior When Exceeded

Real-world consumers are usually stopped by systemd, Docker, or Kubernetes. The orchestrator grants the process a **grace period**, after which it can force-kill. For example:

~~~yaml
# Pod/Deployment snippet; place inside appropriate spec.template.spec.
terminationGracePeriodSeconds: 45
~~~

Suppose:

- A job has a maximum HTTP/DB timeout of **20 seconds**.
- Polling with `receive(500)` adds at most **~0.5 seconds** of flag-check latency when idle.
- The shutdown hook waits for the worker up to **35 seconds**.
- The orchestrator's grace period is **45 seconds**, leaving a buffer.

This is an **illustrative** budget—measure it from real processing percentiles. If a job can run 3 minutes, a 45-second grace period will not always let it finish; split jobs, checkpoint, add timeouts/cancellation, or tune broker redelivery policy.

**Note on SIGTERM and readiness:** before draining, the application should stop accepting new requests or jobs per its lifecycle. For polling consumers, the stop flag takes effect at the loop/poll boundary; for listeners, call `connection.stop()` from the orchestrator thread. In Spring JMS, Quarkus, or application servers, prefer framework-managed listener container lifecycles and verify `stop/close/ack` behavior in practice. Never manually close a container-injected `JMSContext` if Jakarta EE manages its lifecycle.

When the deadline is exceeded:

1. Log the timeout and active job state, if still possible.
2. Never ACK/commit a job that hasn't met its business completion criteria.
3. Let the broker recover the message once session/connection drops; handle duplicates via `eventId`.
4. Never call `Thread.stop()` or blindly "ACK everything quickly" just to make the process exit on time.

Shutdown hooks are never guaranteed to run on `SIGKILL`, kernel panics, power loss, or JVM crashes. That is why systems still require persistence, redelivery, and idempotency alongside graceful shutdown.

## 10. Idempotency and Transactions When Messages Are Redelivered

A connection-loss scenario:

~~~mermaid
sequenceDiagram
    participant B as ActiveMQ broker
    participant C as Consumer
    participant D as Business DB
    B->>C: Job eventId=E-100
    C->>D: INSERT/UPDATE business state
    D-->>C: DB commit succeeds
    Note over C: JVM dies before JMS commit
    B->>C: Redeliver E-100
    C->>D: Check E-100 already processed
    D-->>C: Skip duplicate side effect
    C->>B: JMS commit
~~~

When jobs update a DB, a common pattern is:

~~~sql
BEGIN;

-- Requires a UNIQUE constraint on (consumer_name, event_id).
INSERT INTO processed_messages (consumer_name, event_id)
VALUES ('fulfillment-worker', 'E-100');

-- Same DB transaction; update only if event was not yet processed.
UPDATE orders
SET status = 'READY_FOR_SHIPPING'
WHERE order_id = 'ORD-100'
  AND status = 'PAID';

COMMIT;
~~~

If redelivery hits a unique-constraint violation, the handler classifies it as an **already-processed event**, skips re-running the side effect, and still completes the JMS transaction. Deduplication and business mutations must share **the same DB transaction**; a "`SELECT` if absent then `INSERT`" pattern fails when multiple replicas run concurrently.

For external APIs like sending emails or creating shipments, add downstream-supported idempotency keys, or use an outbox/saga pattern. A JMS transaction cannot "roll back" an email already sent if the message is redelivered.

## 11. Observability Checklist and Common Errors

| Symptom | Cause to check | Fix |
|---|---|---|
| Shutdown hangs on empty queue | Using blocking `receive()` with no wake-up mechanism | Poll with `receive(timeout)` or controlled stop/close lifecycle |
| Consumer exits, yet active job loses work | ACKed before processing, or killed mid-task | Move ACK/transaction boundary, increase grace period, add idempotency |
| `Connection.stop()` takes many seconds | `MessageListener` still running; stop **waits for listener return** | Add task timeouts, measure drain duration |
| Stop finishes, yet broker still shows `delivering` | Prefetch/client buffer, uncommitted transactions | Inspect consumer window/prefetch and session state; do not assume lost messages |
| `Session.close()` returns messages to queue | Uncommitted transaction rolled back on close | Commit after successful work; roll back intentionally on error |
| Stop finishes, yet app stays alive | `stop()` only **pauses delivery**; connection/session remain open | Close consumer/session/connection in order after drain |
| Hook times out | Downstream I/O hung or job exceeds budget | Configure timeouts/cancellation, shrink jobs, tune grace period |
| Event processed twice after restart | DB committed before JMS ACK; broker redelivered | Unique idempotency key and safe side effects |
| Calling `connection.close()` inside `onMessage()` throws | Non-portable per spec | Move shutdown to lifecycle management thread |
| Queue empty while DLQ grows | Poison message hit max retries and moved to dead-letter | Investigate root cause; use controlled replay |
| Two messages ACKed together unintentionally | `CLIENT_ACKNOWLEDGE` across multiple deliveries in one session | Separate sessions or use explicit JMS transactions |

### Which Metrics Should You Track?

- **In-flight/processing count** inside the app, job processing latency, and JMS commit/rollback counts.
- **Queue ready/delivering counts**, consumer count, redelivery count, DLQ growth, and oldest message age.
- **Shutdown requested timestamp**, drain duration, clean shutdown count, and deadline-exceeded count.
- **Idempotency duplicate-detected count**, unrecoverable side effects, and downstream DB/API errors.

Never declare shutdown safe merely because the process exited with code 0; check broker backlogs, unacknowledged deliveries, unfinished tasks, and real side effects.

## 12. Self-Check Exercises

1. A consumer uses `AUTO_ACKNOWLEDGE`, calls synchronous `receive()`, and spends 10 seconds updating the DB. If the process dies at second 5, what risk prevents the job from being redelivered?
2. How does `Connection.stop()` differ from `Connection.close()`? Does `stop()` auto-commit open JMS transactions?
3. Explain why the shutdown hook in the example **only sets a flag** and calls `join()` instead of calling `context.close()` directly from the hook thread.
4. When SIGTERM arrives after `process()` has started, when should you `commit()` and when should you `rollback()`?
5. With three `MessageListener`s running on different sessions sharing one connection, what happens when the orchestrator calls `connection.stop()`?
6. If `onMessage()` submits a job to an executor and returns immediately, is `Connection.stop()` enough to ensure the executor's job completes?
7. An Artemis broker reports `delivering count = 8` right before a consumer closes. Does that mean the app already ACKed all eight messages?
8. Why doesn't raising `terminationGracePeriodSeconds` to 120 seconds eliminate the need for idempotency if DB commit succeeds and JMS commit fails?

**Suggested answers:** (1) synchronous `AUTO_ACKNOWLEDGE` can ACK when `receive()` returns, losing the side effect; (2) `stop` pauses delivery without closing/committing; (3) avoids concurrent calls on session/context and ensures the worker handles/commits itself; (4) commit on success, roll back on failure or if work hasn't started; (5) `stop` waits for all executing listeners to finish; (6) no—you must drain the executor and manage ACKs; (7) no—they may just be in client buffers/in-flight; (8) crashes and disconnects can still cause duplicates, requiring business keys.

## 13. Standard Reference Documentation

- [Jakarta Messaging — Connection API](https://jakarta.ee/specifications/platform/11/apidocs/jakarta/jms/connection): semantics of `stop()`, `close()`, and callback constraints.
- [Jakarta Messaging — JMSContext API](https://jakarta.ee/specifications/platform/11/apidocs/jakarta/jms/jmscontext): `stop()`, `close()`, transactions/rollback, and container-managed context limits.
- [Jakarta Messaging — Session API](https://jakarta.ee/specifications/platform/11/apidocs/jakarta/jms/session): thread confinement, `AUTO_ACKNOWLEDGE`, `CLIENT_ACKNOWLEDGE`, `commit()`/`rollback()`, and `close()`.
- [Jakarta Messaging — MessageConsumer API](https://jakarta.ee/specifications/platform/11/apidocs/jakarta/jms/messageconsumer): how `close()` interacts with `receive()` and `MessageListener`.
- [ActiveMQ Artemis — Message Redelivery and Undelivered Messages](https://artemis.apache.org/components/artemis/documentation/latest/undelivered-messages): delayed redelivery, max delivery attempts, and DLQ.
- [ActiveMQ Artemis — Address Model](https://artemis.apache.org/components/artemis/documentation/latest/address-model.html): queue/address routing and routing types.

**Conclusion:** Safe consumer shutdown is a **stateful procedure**, not a single `close()` call: *stop receiving → finish or roll back active jobs → ACK/commit at the right boundary → close consumer/session/connection → verify backlog/redelivery*. For polling consumers, a stop flag and `receive(timeout)` keep all JMS calls on one thread; for listeners, an orchestrator thread calls `stop()` and waits for callbacks to complete. Across both ActiveMQ Classic and Artemis, combine deadlines, redelivery, and idempotency to survive forced terminations beyond your control.

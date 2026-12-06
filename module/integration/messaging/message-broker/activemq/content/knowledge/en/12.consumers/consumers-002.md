# Receiving with MessageListener and Consumer Lifecycle

> **Chapter:** Consumer  
> **Scope:** Java/JMS programming on Apache ActiveMQ Classic and ActiveMQ Artemis. This article dives into **asynchronous consumers**, how the provider invokes `MessageListener.onMessage()`, the states of `Connection`/`Session`/`MessageConsumer`, and how to stop a consumer without accidentally acknowledging or abandoning a message mid-flight.

When using `consumer.receive(timeout)`, the application thread actively waits for a message. When using **`MessageListener`**, the application registers a callback; the JMS provider coordinates receiving and invokes `onMessage()` when the connection is permitted to deliver. This is a suitable model for continuously processing services, but handler authors must understand **who owns the thread, when delivery starts, and what happens when a worker stops in the middle of a message**.

A very common mistake is creating a consumer, registering a listener, and letting `main()` exit, causing the entire connection to close before any message arrives. Another mistake is closing the connection inside `onMessage()` or sharing a `Session` across multiple threads, leading to stalled callbacks and indeterminate acknowledgment states. The sections below focus on solving these exact scenarios.

## 1. Dispatch Model When Using `MessageListener`

```mermaid
sequenceDiagram
    participant App as Application thread
    participant Conn as JMS Connection
    participant Session as JMS Session
    participant Consumer as MessageConsumer
    participant Broker as ActiveMQ broker
    App->>Conn: createConnection()
    App->>Session: createSession(ackMode)
    App->>Consumer: session.createConsumer(queue)
    App->>Consumer: setMessageListener(listener)
    Note over Consumer: Listener registered,<br/>no delivery if connection not started
    App->>Conn: start()
    Broker-->>Consumer: Message M1
    Session->>Consumer: Coordinate delivery
    Consumer->>App: onMessage(M1) on provider thread
    App-->>Session: Processing complete + appropriate ack/commit
    Note over App,Conn: Management thread can call stop()<br/>to wait for callback completion
    App->>Conn: stop()
    App->>Consumer: close()
    App->>Session: close()
    App->>Conn: close()
```

**Roles in the diagram:**

- `Connection` represents the JMS connection to the broker; it has **started/stopped** states for delivery.
- `Session` is the context for receiving/sending and acknowledgment or transactions. A JMS `Session` follows a **single-threaded context** model; do not use the same session for concurrent JMS operations from multiple application threads.
- `MessageConsumer` is bound to a destination (and a selector, if any); it can receive via `receive()` or the `setMessageListener()` callback.
- `MessageListener` is application code invoked by a dispatch thread managed by the provider. **Do not** assume `onMessage()` runs on the thread that called `connection.start()`.
- The Broker tracks pending/in-flight message state, prefetch/credits, and acks per provider/config; callback invocation does not mean the business operation has committed successfully.

In the classic JMS API:

```java
MessageConsumer consumer = session.createConsumer(queue);
consumer.setMessageListener(message -> {
    // Invoked when the JMS provider dispatches a message to the consumer.
    handle(message);
});
connection.start(); // Allow delivery to begin.
```

`handle(message)` here is a placeholder business function. **Registering the callback before `start()`** is a controllable sequence: there is no race between the broker delivering a message and the application finishing listener setup.

## 2. State Machine: Connection and Consumer Lifecycle

There is no independent `consumer.start()` API in classic JMS. Starting and pausing delivery is managed on the **`Connection`**; the consumer must be created on a valid session and closed when no longer needed.

```mermaid
stateDiagram-v2
    [*] --> Created: createConnection()
    Created --> Configured: createSession() / createConsumer() / setMessageListener()
    Configured --> Running: connection.start()
    Running --> Paused: connection.stop() from management thread
    Paused --> Running: connection.start()
    Configured --> Closed: close resources
    Running --> Closed: stop/close per procedure
    Paused --> Closed: close resources
    Closed --> [*]
```

| Operation | Primary effect | What **does not** happen |
|---|---|---|
| `session.createConsumer(queue)` | Creates a consumer under the session and registers receiving interest with the broker/provider. | Does not automatically trigger message delivery if the connection is not started. |
| `consumer.setMessageListener(listener)` | Selects an asynchronous callback for the consumer. | Does not create a new application-controlled thread; does not replace `connection.start()`. |
| `connection.start()` | Allows the provider to start or resume delivering messages to the connection's consumers. | Does not mean the queue already has messages or that handlers have succeeded. |
| `connection.stop()` | Pauses delivery to the connection; per JMS, a synchronous operation that waits for currently executing message listeners to finish before returning. | Does not delete consumers/subscriptions, does not commit pending messages, does not close the TCP connection. |
| `consumer.close()` | Closes the consumer, preventing further use of this receiver object. | Does not automatically delete a normal queue or a durable subscription. |
| `session.close()` | Terminates the session and its dependent resources. | Not a safe "ack everything" shortcut for unfinished work. |
| `connection.close()` | Closes the connection and its child sessions/consumers per provider rules; a closed connection cannot be `start()`ed again. | Does not delete unacknowledged persistent messages under proper broker policy. |

`start()`/`stop()` can be used in pairs to pause and resume **while the connection remains open**. In the stopped state, producers can still send via the appropriate API; what is paused is **delivery to consumers** on that connection. Do not treat `stop()` as a rollback, queue drain, or disconnect.

### 2.1. Timeline With and Without `connection.start()`

```text
T0  createConnection()
T1  createSession()
T2  createConsumer()
T3  setMessageListener(...)
T4  Producer sends M1; broker has matching message
T5  connection.start()  ---> onMessage(M1) callback can begin
T6  connection.stop()   ---> waits for running callback to return, stops new deliveries
T7  connection.start()  ---> resumes delivering remaining pending messages
T8  consumer/session/connection.close() from management thread
```

At T4, a message may already be accepted by the broker and even prefetched by the provider per configuration, yet **the application callback will not execute before the connection is started**. Thus, when debugging "producer sent messages but listener is silent", check `start()` before suspecting queue routing or selectors.

### 2.2. Stopping Abruptly Mid-Callback

Suppose a handler is writing to the database and the process dies before acking:

```text
Broker -> dispatch M1 -> onMessage(M1) -> database commit OK
                                         |
                                         +-- process crash, JMS ack incomplete
Broker recovers/redelivers M1 -> new consumer may receive it again
```

This makes **idempotency by business key** a prerequisite for reliable workers. Calling `close()` does not eliminate the uncertainty window between external side effects outside JMS and acknowledgment; you must design transaction boundaries or record idempotency markers.

## 3. Threading Rules: Where Do Callbacks Run and Are They Parallel?

The JMS provider decides which thread invokes `onMessage()`. Applications must not rely on specific thread names, thread counts, or scheduling order. Within the scope of **one `Session`**, the JMS model guarantees that listener deliveries are serialized by the session context, so do not code as if every message automatically gets its own worker thread.

| Organization | Expected behavior | When to use |
|---|---|---|
| 1 connection, 1 session, 1 consumer | Single flow executing callbacks per session; simple and easy to verify ack/transactions. | Starting labs, fast handlers. |
| 1 connection, 1 session, **multiple consumers** | Callbacks share the same session; **should not** be treated as parallel workers. | When multiple destinations are needed but serialized under one context. |
| 1 connection, **N sessions**, 1 consumer each | Multiple deliveries/handlers can run concurrently because each session is independent. | In-process scaling where each session has its own ack/transaction. |
| N connections, each with its own session/consumer | Isolates failures/flow-control or applies per-instance limits. | Independent workers or multiple processes/pods. |

**Do not perform the following actions:**

- Pass the `Session` running the listener into a thread pool and call `commit()`/`rollback()` from multiple tasks.
- Start multiple async tasks to process messages while **acking immediately inside the callback** before tasks finish; messages get marked complete while actual work is still running.
- Call `connection.stop()` or `connection.close()` directly inside `onMessage()`. Stop/close operations must wait for the active delivery callback to finish, risking waiting on itself, deadlocking, or being rejected by the provider.
- Create unlimited `Session`/consumers to "add more threads"; higher concurrency increases in-flight messages, consumes connections, and puts pressure on downstream dependencies.

A slow handler (for instance, a REST call blocking for 60 seconds) can prevent **subsequent deliveries on that session** from invoking callbacks even if thousands of messages sit in the broker. Measure processing times and configure application-level timeouts; do not assume increasing `prefetch` will cure a blocking callback.

## 4. Acknowledgment in Asynchronous Listeners: When Is It Actually Done?

The acknowledgment mode determines when the broker can consider a message completely processed. With `MessageListener`, what matters is **how the callback exits** and **who controls the transaction/ack**.

| Session mode | Meaning in `onMessage()` | Mistakes to avoid |
|---|---|---|
| `AUTO_ACKNOWLEDGE` | For asynchronous consumers, the provider normally auto-acks when `onMessage()` **returns normally** per JMS semantics. | Catching business errors, merely logging, and returning normally; the application may inadvertently acknowledge an unprocessed message. |
| `CLIENT_ACKNOWLEDGE` | Application calls `message.acknowledge()` **after** business work succeeds. | Per JMS, acknowledge can confirm **all messages consumed in the same session** up to the call, not just the current object. |
| `DUPS_OK_ACKNOWLEDGE` | Provider may defer/batch acks; favors throughput and allows higher chance of duplicates on failure. | Choosing this mode for business logic that cannot tolerate duplicates. |
| **Transacted session** | `session.commit()` confirms JMS receives/sends in the transaction; `session.rollback()` makes messages eligible for redelivery. | Thinking `acknowledge()` controls a transacted session or thinking JMS commit automatically commits an external database. |

### 4.1. Mistake: Swallowing Exceptions and Auto-Acknowledging

```java
// BUGGY EXAMPLE: asynchronous AUTO_ACKNOWLEDGE.
consumer.setMessageListener(message -> {
    try {
        callPaymentGateway(message);
    } catch (Exception failure) {
        System.err.println("Payment failed: " + failure);
        // Normal return: provider may treat delivery as complete.
    }
});
```

`callPaymentGateway` is a placeholder business function. Logging an error **does not send a rollback signal to the broker**. To explicitly control redelivery, use an appropriate acknowledgment mode/transaction and avoid catch-all blocks that let the callback return normally.

### 4.2. Two Completion Control Strategies

**Strategy A – single `CLIENT_ACKNOWLEDGE` session, sequential processing:**

```java
consumer.setMessageListener(message -> {
    try {
        applyBusinessChange(message);
        message.acknowledge();  // Only after processing succeeds.
    } catch (JMSException | RuntimeException problem) {
        signalUnhealthy(problem);
        // Do not acknowledge; supervisor closes/recreates session.
        // Requires retry/DLQ policy to avoid infinite poison message loops.
    }
});
```

This example only illustrates the ack decision and stop signal; `applyBusinessChange` and `signalUnhealthy` are application-provided. Do not call `Session.recover()` from another thread sharing the session; coordinate recovery per session ownership and JMS semantics.

**Strategy B – transacted session:**

```java
Session session = connection.createSession(
        true, Session.SESSION_TRANSACTED);
MessageConsumer consumer = session.createConsumer(queue);
consumer.setMessageListener(message -> {
    try {
        applyBusinessChange(message);
        session.commit();           // JMS transaction succeeds.
    } catch (RetryableBusinessException temporary) {
        try {
            session.rollback();     // Can be redelivered per broker policy.
        } catch (JMSException rollbackFailure) {
            signalUnhealthy(rollbackFailure);
        }
    } catch (JMSException jmsFailure) {
        // Commit/transport may have changed state before error returned.
        signalUnhealthy(jmsFailure);
    }
});
```

The business methods/types in snippet B are Java pseudocode illustrating transaction boundaries; the **complete runnable example** in Section 7 uses `CLIENT_ACKNOWLEDGE` for consumer lifecycle. `Session.commit()` may throw `JMSException` after the broker has already committed if the response is lost: the state is then **indeterminate**, and you must not assume the broker did nothing. Handling redeliveries and side effects requires idempotency.

### 4.3. Another Session Cannot Ack on Behalf of This One

When scaling concurrency, each session has its own transaction/acknowledgment scope. Do not pass a `Message` received from session A to a consumer on session B and expect calling `acknowledge()` on B to confirm A's receipt. Keep processing and acknowledgment bound to the same session/consumer ownership.

## 5. Designing Shutdown: Stop Receiving First, Release Resources After

A consumer service normally must not exit right after registering a listener. The main thread needs to sustain the service lifecycle and provide a **controlled shutdown** mechanism. A suitable sequence for standalone JMS is:

1. Receive a stop signal from the operator/container or `ExceptionListener`; transition readiness to **not ready**.
2. From the **management thread**, call `connection.stop()` to halt new deliveries and wait for running `onMessage()` invocations to finish per JMS semantics. Set timeouts on business I/O so callbacks cannot hang indefinitely.
3. Close `MessageConsumer`, `Session`, and finally `Connection`; log cleanup errors without marking messages "processed".
4. Only after old resources are handled should you create new connection/session/consumer objects if restarting.

```mermaid
flowchart TD
    R["RUNNING<br/>receiving messages"] -->|"SIGTERM / admin stop request"| P["NOT READY<br/>stop accepting new service work"]
    P --> S["Supervisor calls connection.stop()"]
    S --> W["Wait for running callbacks to return"]
    W --> X["Close consumer → session → connection"]
    X --> D["STOPPED"]
    R -->|"ExceptionListener reports connection error"| U["UNHEALTHY"]
    U --> X
    D -->|"Recovery with backoff, if requested"| N["Create new resources"]
    N --> R
```

**Limitation:** `Connection.stop()` does not mean "drain the entire broker backlog". It only waits for listener callbacks currently executing, not for all pending messages to be processed. If a callback spawns another async task and returns before that task finishes, `stop()` **has no way of knowing** to wait for that task. You must track external `Future`/workers yourself if the design offloads work.

**Do not call `stop()` from inside `onMessage()`** to self-terminate the worker: this risks deadlock because `stop()` waits for the active listener to return. Callbacks should signal via a `CountDownLatch` or control queue so the lifecycle-owning thread executes shutdown.

### 5.1. `ExceptionListener` and Lifecycle

`Connection.setExceptionListener(...)` reports certain severe connection errors detected **asynchronously** by the provider. This callback does not receive all business errors or all `JMSException`s thrown by synchronous calls. A simple pattern:

```java
CountDownLatch stopSignal = new CountDownLatch(1);
connection.setExceptionListener(error -> {
    System.err.println("Connection error: " + error.getMessage());
    stopSignal.countDown();    // Do not touch Session here.
});
```

The management thread wakes up, marks the worker unhealthy, and decides whether to close/recreate resources. If using Classic's failover transport or Artemis client reconnect mechanisms, coordinate with the **provider's recovery policy**, avoiding creating a custom reconnect loop on every callback without understanding connection state. The outcome of `send()`/`commit()` during a connection failure can also be indeterminate; recovery does not replace idempotency.

### 5.2. Shutdown of a Durable Topic Subscriber

If a `MessageConsumer` is reading a topic **durable subscription**, `consumer.close()` only terminates the active consumer; the subscription remains to continue retaining eligible backlog per policy. Canceling a subscription is a separate operation (e.g., `Session.unsubscribe(subscriptionName)` in the classic JMS API when conditions allow). Do not call `unsubscribe` during normal shutdown if you want to receive messages published while the consumer is offline.

Conversely, a **non-durable** topic subscriber typically has no dedicated backlog retained for offline periods. That comes from the subscription type, **not** from the closing order of consumer/session/connection.

## 6. Hands-On Java: Producer and Asynchronous Consumer with Explicit Lifecycle

This example runs on **Apache ActiveMQ Classic 5.x**, OpenWire at `tcp://127.0.0.1:61616`. The goal is to observe the full flow:

```text
createConnection → createSession → createConsumer → setMessageListener
               → connection.start → onMessage → acknowledge
               → connection.stop → consumer/session/connection.close
```

The application uses a dedicated lab queue `lab.consumer.lifecycle`, one consumer on one session, `CLIENT_ACKNOWLEDGE`, and a management thread waiting up to 60 seconds. The demo has two modes: `listen` and `publish`. No Spring is needed to see the JMS API clearly.

### 6.1. Maven

Create `pom.xml` in a separate Maven project:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>lab.activemq</groupId>
    <artifactId>async-consumer-lifecycle</artifactId>
    <version>1.0-SNAPSHOT</version>

    <properties>
        <maven.compiler.release>11</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.apache.activemq</groupId>
            <artifactId>activemq-client</artifactId>
            <version>5.18.4</version>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.11.0</version>
            </plugin>
            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.2.0</version>
            </plugin>
        </plugins>
    </build>
</project>
```

`5.18.4` is an illustrative version for the Classic client using the `javax.jms` package; do not treat it as an assertion of the latest release. When using Artemis/Jakarta Messaging, different dependencies and imports are required—see Section 9.

### 6.2. Complete Source Code

Create `src/main/java/lab/ConsumerLifecycleLab.java`:

```java
package lab;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import javax.jms.Connection;
import javax.jms.DeliveryMode;
import javax.jms.JMSException;
import javax.jms.Message;
import javax.jms.MessageConsumer;
import javax.jms.MessageProducer;
import javax.jms.Queue;
import javax.jms.Session;
import javax.jms.TextMessage;
import org.apache.activemq.ActiveMQConnectionFactory;

public final class ConsumerLifecycleLab {
    private static final String QUEUE = "lab.consumer.lifecycle";

    private ConsumerLifecycleLab() {
    }

    public static void main(String[] args) throws Exception {
        if (args.length == 0) {
            throw new IllegalArgumentException(
                "Usage: listen | publish [ORDER:101]");
        }
        String url = System.getenv("ACTIVEMQ_BROKER_URL");
        if (url == null || url.trim().isEmpty()) {
            url = "tcp://127.0.0.1:61616";
        }
        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(url);

        switch (args[0]) {
            case "listen":
                listen(factory);
                break;
            case "publish":
                String value = args.length > 1 ? args[1] : "ORDER:101";
                publish(factory, value);
                break;
            default:
                throw new IllegalArgumentException("Invalid mode");
        }
    }

    private static Connection openConnection(
            ActiveMQConnectionFactory factory) throws JMSException {
        String user = System.getenv("ACTIVEMQ_USER");
        String password = System.getenv("ACTIVEMQ_PASSWORD");
        return user == null || user.trim().isEmpty()
                ? factory.createConnection()
                : factory.createConnection(user, password);
    }

    private static void publish(
            ActiveMQConnectionFactory factory, String payload)
            throws JMSException {
        Connection connection = openConnection(factory);
        Session session = null;
        MessageProducer producer = null;
        try {
            session = connection.createSession(
                    false, Session.AUTO_ACKNOWLEDGE);
            Queue queue = session.createQueue(QUEUE);
            producer = session.createProducer(queue);
            producer.setDeliveryMode(DeliveryMode.PERSISTENT);

            TextMessage message = session.createTextMessage(payload);
            message.setStringProperty("kind", "OrderCommand");
            producer.send(message);
            System.out.println("SENT: " + payload
                    + " | id=" + message.getJMSMessageID());
            // connection.start() is not needed just for producer.send().
        } finally {
            closeQuietly(producer);
            closeQuietly(session);
            closeQuietly(connection);
        }
    }

    private static void listen(ActiveMQConnectionFactory factory)
            throws JMSException, InterruptedException {
        CountDownLatch stopSignal = new CountDownLatch(1);
        AtomicBoolean unhealthy = new AtomicBoolean(false);
        Connection connection = openConnection(factory);
        Session session = null;
        MessageConsumer consumer = null;
        try {
            connection.setExceptionListener(problem -> {
                System.err.println("ASYNC_CONNECTION_FAILURE: "
                        + problem.getMessage());
                unhealthy.set(true);
                stopSignal.countDown(); // Signal only.
            });

            session = connection.createSession(
                    false, Session.CLIENT_ACKNOWLEDGE);
            Queue queue = session.createQueue(QUEUE);
            consumer = session.createConsumer(queue);

            consumer.setMessageListener(message -> {
                try {
                    if (!(message instanceof TextMessage)) {
                        throw new IllegalArgumentException(
                            "Only TextMessage supported in lab");
                    }
                    String payload = ((TextMessage) message).getText();
                    if (payload == null || !payload.startsWith("ORDER:")) {
                        throw new IllegalArgumentException(
                            "Malformed payload: " + payload);
                    }
                    // Simulate business completion here.
                    System.out.println("HANDLED " + payload
                            + " | id=" + message.getJMSMessageID());

                    // Placed after successful processing.
                    message.acknowledge();
                    System.out.println("ACKED " + payload);
                } catch (JMSException | RuntimeException problem) {
                    System.err.println("HANDLER_FAILURE: " + problem);
                    unhealthy.set(true);
                    stopSignal.countDown();
                    // Do not ack and do not close Connection in callback.
                }
            });

            connection.start();
            System.out.println("LISTENER_READY; receiving for up to 60 seconds.");

            boolean stoppedByError =
                    stopSignal.await(60, TimeUnit.SECONDS);
            if (stoppedByError && unhealthy.get()) {
                System.err.println(
                    "UNHEALTHY; supervisor starting shutdown");
            } else {
                System.out.println(
                    "LISTEN_WINDOW_COMPLETE; controlled stop");
            }
        } finally {
            // Current thread is management thread; not called from onMessage().
            try {
                connection.stop(); // Waits for executing callbacks to return.
            } catch (JMSException problem) {
                System.err.println("STOP_FAILURE: "
                        + problem.getMessage());
            }
            closeQuietly(consumer);
            closeQuietly(session);
            closeQuietly(connection);
        }
    }

    private static void closeQuietly(MessageProducer item) {
        if (item != null) {
            try {
                item.close();
            } catch (JMSException e) {
                System.err.println("Producer close failed: " + e);
            }
        }
    }

    private static void closeQuietly(MessageConsumer item) {
        if (item != null) {
            try {
                item.close();
            } catch (JMSException e) {
                System.err.println("Consumer close failed: " + e);
            }
        }
    }

    private static void closeQuietly(Session item) {
        if (item != null) {
            try {
                item.close();
            } catch (JMSException e) {
                System.err.println("Session close failed: " + e);
            }
        }
    }

    private static void closeQuietly(Connection item) {
        if (item != null) {
            try {
                item.close();
            } catch (JMSException e) {
                System.err.println("Connection close failed: " + e);
            }
        }
    }
}
```

### 6.3. Which Parts of the Example Represent Lifecycle Mechanics?

**`listen` keeps the management thread alive via `CountDownLatch.await()`:** `setMessageListener()` only registers the callback; it does not keep the JVM running indefinitely once main exits. The lab uses a 60-second window for easy observation and automatic exit; real services need a stop signal from the container/process.

**`connection.start()` is the gate enabling delivery:** before this, the listener is already attached. A producer can send messages from another process before the listener starts; once delivery is enabled, pending messages can be dispatched.

**`stopSignal` allows callbacks to report errors without closing resources:** `ExceptionListener` or `onMessage` callbacks only mark unhealthy. The management thread enters `finally`, calls `stop()`, and performs cleanup according to ownership.

**`CLIENT_ACKNOWLEDGE` is called only after success:** if the handler fails before ack, the message remains eligible for redelivery after session/connection termination, depending on broker policy and state. Because the example has **one consumer on one session with sequential callbacks**, the ack scope is straightforward to observe. In applications with multiple messages/sessions, you must understand the cumulative ack rules of this mode.

**Cleanup does not erase errors:** every error from `close()` is logged, and closing the connection must not be treated as proof that messages committed. This is a lab program; production systems must ensure handlers do not block indefinitely and coordinate shutdown with container/SIGTERM signals.

## 7. Running the Lab and Observing the Lifecycle

Start a standalone Classic broker at `tcp://127.0.0.1:61616` or set `ACTIVEMQ_BROKER_URL` accordingly. If the broker enforces authentication, set `ACTIVEMQ_USER` and `ACTIVEMQ_PASSWORD` in the lab terminal. Do not use shared queues from other services for practice, and do not purge data not belonging to the lab.

### 7.1. Start Listening First, Then Send Messages

**Terminal A**, from the Maven directory containing `pom.xml`:

```bash
mvn -q compile exec:java "-Dexec.mainClass=lab.ConsumerLifecycleLab" "-Dexec.args=listen"
```

Wait for the log:

```text
LISTENER_READY; receiving for up to 60 seconds.
```

**Terminal B** within the 60-second window:

```bash
mvn -q compile exec:java "-Dexec.mainClass=lab.ConsumerLifecycleLab" "-Dexec.args=publish ORDER:101"
mvn -q compile exec:java "-Dexec.mainClass=lab.ConsumerLifecycleLab" "-Dexec.args=publish ORDER:102"
```

Terminal A logs something like:

```text
HANDLED ORDER:101 | id=ID:...
ACKED ORDER:101
HANDLED ORDER:102 | id=ID:...
ACKED ORDER:102
LISTEN_WINDOW_COMPLETE; controlled stop
```

The two `onMessage()` invocations are dispatched asynchronously while the main thread stays in `await()`. After 60 seconds, the main thread calls `connection.stop()`, closes consumer/session/connection, and exits. There is no need to place a `while(true) { receive(...) }` loop alongside the listener.

**Observation caveat:** if the two sender processes run too slowly and the listen window expires, messages may still wait in the queue per persistence/policy. Run `listen` again to receive remaining pending backlog; this differs from non-durable topic subscriptions.

### 7.2. Send First, Then Start the Listener

While no `listen` process is running, invoke:

```bash
mvn -q compile exec:java "-Dexec.mainClass=lab.ConsumerLifecycleLab" "-Dexec.args=publish ORDER:103"
```

Then run `listen`. Because `lab.consumer.lifecycle` is a **queue**, pending messages can be delivered when the connection starts delivery. This verifies that **an offline consumer does not mean the message is lost**, subject to broker state, expiry, storage, and other consumers.

If other consumers are reading the same queue, there is no guarantee the new consumer will be the one to receive `ORDER:103`; consumers on the same queue **compete** for messages.

### 7.3. Trigger a Controlled Handler Failure

On the unshared lab queue, run:

```bash
mvn -q compile exec:java "-Dexec.mainClass=lab.ConsumerLifecycleLab" "-Dexec.args=publish BAD_PAYLOAD"
```

In `listen`, the handler detects the invalid format, **does not ack**, and signals the supervisor. By demo design, the supervisor stops/closes the connection. The message may be redelivered on the next run; this serves as a reminder that **permanent payload errors must not be retried indefinitely**. Real systems need a quarantine/DLQ path with clear termination conditions. After the experiment, manage failed messages separately on the lab queue without accidentally deleting messages from other applications.

### 7.4. Pausing and Resuming a Live Connection

In a service with a dedicated management thread, an illustrative sequence is:

```java
// Supervisor thread, not the onMessage() thread.
connection.stop();
System.out.println("Delivery paused; consumer still exists.");

// Other producers can continue sending to the queue on the broker.
// Resume if connection has not been closed:
connection.start();
System.out.println("Delivery resumed.");
```

Unlike `close()`, calling `stop()` does not destroy the consumer. In prefetched environments, the provider may have already received/buffered some messages before stopping; **do not treat "pending count on broker" as conclusive proof there are no in-flight messages**. Inspect both delivering/in-flight counts and currently executing callbacks when evaluating shutdown.

## 8. Scaling Concurrency Properly

A slow listener can bottleneck throughput even when the queue holds many messages. The proper way to scale is adding **independent sessions/consumers**, not forcing multiple threads to access a shared session. Illustrative example:

```java
// connection has been created, but not yet started.
int concurrency = 3;
Session[] sessions = new Session[concurrency];
MessageConsumer[] consumers = new MessageConsumer[concurrency];

for (int i = 0; i < concurrency; i++) {
    Session session = connection.createSession(
            false, Session.CLIENT_ACKNOWLEDGE);
    MessageConsumer consumer =
            session.createConsumer(session.createQueue("orders.work"));
    final int workerId = i;

    consumer.setMessageListener(message -> {
        try {
            processOrder(workerId, message);
            message.acknowledge(); // Within this worker's dedicated session.
        } catch (JMSException | RuntimeException failure) {
            reportWorkerFailure(workerId, failure);
            // Supervisor decides whether to close/recreate session per policy.
        }
    });
    sessions[i] = session;
    consumers[i] = consumer;
}

connection.start();
// On shutdown: from management thread, stop connection first,
// close each consumer/session, then close connection.
```

`processOrder` and `reportWorkerFailure` are placeholder application functions; the snippet focuses on the pattern of allocating **one session per callback chain**. Production systems must implement timeouts, retry/quarantine, in-flight tracking, and full shutdown.

With a queue, three consumers on three sessions normally **split messages among themselves**. Do not assume each message is processed by all three workers. If an unacked message is redelivered, another worker may pick it up. **Business completion order** can differ from producer send order because handlers execute concurrently.

### 8.1. Choosing Worker Count and Prefetch

| Parameter | Impact | Warning |
|---|---|---|
| **Session/consumer count** | Increases the number of callbacks able to work concurrently. | Also increases connection/session resources, DB/HTTP concurrency, and in-flight count. |
| **Prefetch/consumer credits** | Provider can pre-hold messages to reduce round-trips. | Can skew load between consumers, or cause broker pending counts to differ from unprocessed app messages. |
| **Callback processing duration** | Fast handlers allow receiving the next message on the session sooner. | Blocking too long slows shutdown and degrades throughput. |
| **Ack/transaction boundary** | Determines when a message is considered complete. | Acking before side effects finish loses retry capability on process crash. |
| **Message group / ordering policy** | Can help preserve a processing stream per key if broker-supported and configured properly. | Do not assume global ordering holds when scaling multiple consumers. |

Do not raise `prefetch` indefinitely to mask a blocking callback. When workers process slowly, cap downstream resources (HTTP pools, DB connections) and measure backlog, latency, and redeliveries; scale workers only to match downstream capacity.

### 8.2. Do Not Mix `receive()` and `setMessageListener()` on the Same Consumer

The two receive styles are distinct models. Do not register a listener on a `MessageConsumer` while another thread calls `consumer.receive()` on the same object. Doing so causes receive contention and non-portable behavior. If you genuinely need both synchronous and asynchronous receiving in the same application, use **independent consumers/sessions**, each choosing one mode with clear ownership.

### 8.3. How Queue Consumers and Topic Subscribers Differ When Closed

| Listener target | On `consumer.close()` | When recreating consumer |
|---|---|---|
| Queue consumer | Queue may retain unacked/pending messages per policy. | Another consumer can receive remaining pending messages. |
| Non-durable topic subscriber | Short-lived subscription ends; no dedicated offline backlog. | New consumer typically only receives eligible events from when it registers/activates. |
| Durable topic subscriber | Consumer closes but the **durable subscription** persists unless unsubscribed. | Reuse the exact subscription identity to receive eligible backlog. |

`MessageListener` is merely the **application-side receiving mechanism**; queues/topics and durable subscriptions determine the broker's distribution and backlog model.

## 9. Applying on ActiveMQ Artemis

The semantics of `MessageConsumer.setMessageListener()`, `Connection.start()/stop()`, and acknowledgment modes come from the JMS API and still apply on **Artemis**. However, do not merely swap the URL while mistakenly keeping the ActiveMQ Classic client library. For modern Artemis using Jakarta Messaging:

| Component | ActiveMQ Classic 5.x in lab | Artemis Jakarta client |
|---|---|---|
| JMS package | `javax.jms.*` | `jakarta.jms.*` |
| Connection factory | `org.apache.activemq.ActiveMQConnectionFactory` | `org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory` |
| Illustrative dependency | `activemq-client:5.18.4` | `artemis-jakarta-client:2.38.0` |
| Receive API | `consumer.setMessageListener(...)` | Same `consumer.setMessageListener(...)` API |
| Queue on broker | Queue destination managed by Classic. | Queue binding on an address with appropriate routing type, typically **ANYCAST** for a JMS queue. |
| Delivery tuning | Prefetch, redelivery policy per Classic client/broker config. | Consumer credits/window, redelivery, and DLQ per Artemis client/broker config. |

These are example versions compatible with the illustrated API usage, not assertions of the latest release. Choose client/broker/JDK versions suitable for your actual system.

### 9.1. Configuring the Queue in Artemis

To ensure the client does not accidentally auto-create a queue with the wrong routing type, declare it inside the `<addresses>` section of **`<artemis-instance>/etc/broker.xml`**:

```xml
<address name="lab.consumer.lifecycle">
  <anycast>
    <queue name="lab.consumer.lifecycle" durable="true"/>
  </anycast>
</address>
```

This is a **fragment**, not the full `broker.xml`. Apply it to the right instance and check that the address/queue elements are not duplicated. Address/queue auto-creation and access permissions depend on broker configuration. Creating a `MessageConsumer` on the Java side does not prove the server-side queue exists and routes properly if the broker disallows auto-creation.

### 9.2. Swapping the Client While Keeping Equivalent Lifecycle

Replace the dependency with:

```xml
<dependency>
    <groupId>org.apache.activemq</groupId>
    <artifactId>artemis-jakarta-client</artifactId>
    <version>2.38.0</version>
</dependency>
```

Initialization example:

```java
import jakarta.jms.Connection;
import jakarta.jms.MessageConsumer;
import jakarta.jms.Queue;
import jakarta.jms.Session;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

// Lab Artemis broker has an appropriate JMS acceptor on this endpoint.
ActiveMQConnectionFactory factory =
        new ActiveMQConnectionFactory("tcp://127.0.0.1:61616");
Connection connection =
        factory.createConnection(
                System.getenv("ARTEMIS_USER"),
                System.getenv("ARTEMIS_PASSWORD"));

Session session = connection.createSession(
        false, Session.CLIENT_ACKNOWLEDGE);
Queue queue = session.createQueue("lab.consumer.lifecycle");
MessageConsumer consumer = session.createConsumer(queue);
consumer.setMessageListener(message -> {
    try {
        // Process successfully, then ack within this session's scope.
        System.out.println("Received: " + message.getJMSMessageID());
        message.acknowledge();
    } catch (jakarta.jms.JMSException failure) {
        // Notify supervisor; do not close Connection inside callback.
        System.err.println("Handler JMS error: " + failure);
    }
});
connection.start();
// Keep service alive on management thread; stop and close from management thread.
```

This is an **API snippet** for comparison; place it in a method with `throws jakarta.jms.JMSException` and add shutdown/supervisor logic like the Classic version. When the broker permits unauthenticated access, `factory.createConnection()` can be used; if authentication is enabled, pass valid credentials. **Do not mix `javax.jms` and `jakarta.jms` in the same program**.

In Artemis, an async consumer can still see messages belonging to a queue routed via **ANYCAST**. If an address has multiple queues or both `ANYCAST` and `MULTICAST`, verify which queue actually receives the messages; the listener does not determine routing type. When `onMessage()` fails, redelivery/DLQ depends on `address-settings` and client/broker policy, regardless of whether you use callbacks or `receive()`.

## 10. Troubleshooting an Inactive Consumer Listener

| Symptom | First check | Common explanation |
|---|---|---|
| `setMessageListener` called, no callbacks | Has `connection.start()` been called? | Consumer registered, but connection is still stopped. |
| `LISTENER_READY` logged, nothing received | Correct queue, consume permission, selector, matching messages? | Not every message sent to the broker belongs to this consumer. |
| A message is only received by one of several consumers | Are the consumers reading the same queue? | Competing consumers split messages; it is not fan-out. |
| Callback takes very long per message | Is the thread blocked in handler/REST/DB? | Subsequent deliveries on the same session are serialized. |
| Consumer stops right as main exits | Did main close the connection or exit the process? | `setMessageListener` does not keep the process alive on its own. |
| Duplicate processing observed after restart | Message executed side effects before ack/commit? | Redelivery is expected behavior and requires idempotency. |
| `stop()` appears to hang | Is a callback running or blocked? Was stop called inside callback? | Stop waits for active listeners; calling from the wrong thread risks deadlock. |
| Browser sees messages, listener receives none | Selector, routing, or messages in-flight to another consumer? | Browsing and dispatch have different states/conditions. |
| Added 5 consumers but throughput did not increase | Sharing a single `Session` or downstream bottleneck? | Split into independent sessions; measure latency and resources. |
| Handler errors out, yet message "disappears" | `AUTO_ACKNOWLEDGE` mode with catch returning normally? | Provider may consider the callback successful. |
| Callback not notified immediately on broker failure | What are timeout/network detection/failover settings? | `ExceptionListener` is not an instant health probe for all failures. |

### 10.1. Lifecycle Metrics

A consumer service should record metrics that explain its state:

1. **Readiness / connection state:** running, stopped, unhealthy, reconnecting; state transition timestamps.
2. **Consumer/session count:** how many sessions and consumers actually exist.
3. **Active callback count and processing latency:** which callbacks are stuck too long, how many messages completed business logic.
4. **Ack/commit success, rollback, redelivery, DLQ/quarantine:** separate delivery from completion.
5. **Queue pending, delivering/in-flight, and age:** does the broker have a backlog, or has the provider dispatched to consumers that haven't finished processing?

For example, **consumer count = 1** does not mean processing is progressing; the callback might be stuck in an HTTP call. **Pending count = 0** also does not guarantee all messages are done if the broker/provider holds in-flight messages.

## 11. Practice Exercises and Review Questions

**Exercise 1 — Fixing a missing `start()`.** A program creates a connection, session, consumer, attaches a listener, and sleeps 30 seconds without calling `connection.start()`. A producer sends two messages, but the callback never runs. Add `connection.start()` **after registering the listener** and before the management thread begins waiting, then retest. The queue can retain messages while the connection is stopped.

**Exercise 2 — Confirming the scope of `CLIENT_ACKNOWLEDGE`.** A session has two consumers and receives M1 then M2. If M1 has not finished processing yet the application calls `M2.acknowledge()`, what is the risk? **Answer:** JMS `CLIENT_ACKNOWLEDGE` can acknowledge all messages consumed on the session, including M1. Design proper session boundaries, sequential processing, or transactions.

**Exercise 3 — Shutdown with a slow callback.** A handler is making a REST API call and blocks; the management thread calls `connection.stop()`. What determines how long stop takes? **Answer:** Stop waits for executing callbacks to complete; business timeouts/cancellations determine whether the callback returns promptly. Do not call stop directly from the callback, and do not expect stop to immediately abort blocking I/O.

**Exercise 4 — Scaling concurrency.** One session has three consumers, yet throughput hasn't improved. Switch to three independent sessions/consumers and measure active callbacks. **Expected answer:** The provider can process sessions concurrently; ack/transaction boundaries are isolated. Business completion order may vary, so idempotency remains necessary.

**Exercise 5 — Wrong error category.** `onMessage()` calls the database and hits a payload validation error. Should you wait for `ExceptionListener` to recover? **Answer:** No. `ExceptionListener` relates to asynchronous connection failures; validation is a business error inside the handler. You need dedicated error handling/rejection paths.

**Exercise 6 — Queue vs. durable topic on shutdown.** Close a listener on a durable topic subscription and restart with the same client ID/name. Do you need to recreate a new subscription? **Answer:** You can reuse the already registered durable subscription; closing the consumer is not unsubscribing. If you change the identity or delete the subscription, old backlog does not automatically transfer to the new identity.

**Exercise 7 — Demo limitation.** Send `BAD_PAYLOAD` to the lab queue; the handler signals stop and does not ack. Restart the listener, and the message may arrive again. **Design solution:** distinguish transient errors from permanent ones; use bounded retries, DLQ/quarantine, and manual remediation. Do not treat restarting the worker as a fix for bad payloads.

## 12. Key Takeaways

With **`MessageListener`**, the consumer receives asynchronously while **the application manages the lifecycle**: create connection/session/consumer → attach callback → `start()` → process and ack/commit intentionally → `stop()` from management thread → close consumer/session/connection. Do not call connection stop/close operations from `onMessage()`, and do not share a `Session` across threads performing concurrent JMS operations.

To increase throughput, increase **the number of independent sessions/consumers** and measure downstream capacity. To prevent lost or duplicated business work, use proper acknowledgment/transactions and idempotency. When moving between **ActiveMQ Classic** and **Artemis**, the same JMS callback/lifecycle model still applies, but you must align dependencies, `javax.jms`/`jakarta.jms` namespaces, queue/routing configuration, and broker redelivery policies.

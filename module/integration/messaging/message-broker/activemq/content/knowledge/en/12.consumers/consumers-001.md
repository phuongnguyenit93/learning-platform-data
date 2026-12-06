# Receiving with receive, receiveNoWait, and timeout

> **Chapter:** Consumer  
> **Context:** Java JMS/Jakarta Messaging with Apache ActiveMQ Classic and Apache Artemis. Main examples use the `javax.jms` API in JMS 1.1 style; message reception semantics apply similarly to `jakarta.jms` when choosing the appropriate client.  
> **Objective:** Distinguish between blocking receive, timed receive, and non-blocking receive; accurately explain `null` return cases; design consumer loops that are stoppable, error-resilient, and observable.

## 1. Three Ways to Receive: Same `MessageConsumer`, Different Waiting Policies

Suppose an `InvoiceWorker` service consumes from the `invoices.issue` queue. The broker is currently empty, and a producer sends a message after 2 seconds. The worker has three options:

| Call | If a message is already ready for delivery | If no matching message is currently available | Meaning |
|---|---|---|---|
| `consumer.receive()` | Returns the `Message` upon delivery | **Waits indefinitely** until a delivery arrives or a termination/error event occurs | Suitable for synchronous consumers that want to wait for work |
| `consumer.receive(1500)` | Returns the `Message` upon delivery | **Waits up to approximately 1,500 ms** in the receive operation, then returns `null` if timed out | Suitable for polling in a loop that checks a stop signal |
| `consumer.receiveNoWait()` | May return an available `Message` | **Immediately returns `null`** if no message is available at the time of the call | Suitable for attempting to fetch work in an event loop or a process doing other tasks |

All three methods are **synchronous receives**: the Java thread invokes the API and obtains the message from the return value. They differ from `setMessageListener(...)`, where the JMS provider invokes a callback asynchronously.

An illustrative timeline model:

```text
Time:                 0 ms       1500 ms       2000 ms
Broker has message:    -             -             M

receive():            [---------- wait -----------] -> M
receive(1500):        [---- wait ----] -> null
receiveNoWait():      [] -> null

Then calling receive(1500) again around 1600 ms:
                      [---- wait --- M] -> M
```

These intervals are **illustrative**, not real-time precision guarantees. JVM scheduling, network connections, reconnect/failover, and provider implementation can cause observed timings to vary.

**Important distinction:** `receive(0)` means **wait indefinitely**, equivalent in intent to `receive()`; it does **not** mean "no wait". To avoid waiting, you must use `receiveNoWait()`. Only pass `timeout >= 0` according to the API contract.

## 2. Preconditions Before Calling receive: The Consumer Must Actually Be Permitted to Receive

A `MessageConsumer` is bound to a `Session`, and a Session belongs to a `Connection`. For a synchronous consumer, the common initialization flow is:

```java
Connection connection = factory.createConnection();
Session session = connection.createSession(
        false, Session.AUTO_ACKNOWLEDGE);
Queue queue = session.createQueue("invoices.issue");
MessageConsumer consumer = session.createConsumer(queue);

connection.start();             // Enable message delivery to the consumer
Message message = consumer.receive(1500);
```

### 2.1. `Connection.start()` Is an Easily Forgotten Step

After creating a Connection, delivery is normally in the **stopped** state until `connection.start()` is called. Therefore:

- Having messages in the broker **does not mean** `receiveNoWait()` will receive them if delivery is not enabled.
- `receive(timeout)` may time out and return `null` even when the queue has a backlog while the connection remains stopped.
- `receive()` may block for a very long time because delivery is not enabled.

`connection.start()` affects the **Connection**, meaning all Sessions/consumers belonging to the same Connection are affected. Do not let individual workers independently call `stop()/start()` on a shared Connection without a clear lifecycle owner.

### 2.2. A Consumer Only Receives Messages Matching Its Destination and Selector

```java
MessageConsumer vnConsumer = session.createConsumer(
        queue, "region = 'VN' AND eventType = 'IssueInvoice'");
```

If the queue holds 100 messages with `region='SG'`, `vnConsumer.receive(1000)` can still return `null`. The state "the queue is not empty" and "there is a message eligible **to be delivered to this consumer**" are two different things. Similarly, a message might be held *in-flight* by another consumer, or not yet eligible for delivery due to scheduled delivery, transactions, authorization, or flow control.

With a Topic, a non-durable subscriber only receives messages within the lifetime of its subscription; creating a subscriber **after** a publisher sends does not turn `receive()` into a historical event replay command. A durable subscription must also be created before the time you want messages retained while the subscriber is offline.

## 3. `receive()`: When Should You Wait Indefinitely?

`MessageConsumer.receive()` blocks the calling thread until a message is received, the consumer is closed, or a termination/error condition occurs according to the JMS contract and provider handling.

```java
Message message = consumer.receive();
if (message != null) {
    process(message);
}
```

This call is useful in a dedicated program with a single consumer that needs to continuously wait for jobs and whose lifecycle is managed by a container/provider. However, in a Java service that manages its own threads, **indefinite waiting makes shutdown unpredictable**:

- A `running=false` flag cannot be checked if the thread remains blocked inside `receive()`.
- `Thread.interrupt()` is not a receive-cancellation mechanism guaranteed by the JMS standard to behave identically across all providers.
- When the broker loses connectivity, failover transport may automatically reconnect and prolong the wait.
- Closing the Connection/consumer from another thread while a receive is in progress must follow the provider's lifecycle rules; do not assume every concurrent close is safe.

If you need to check a stop signal, use `receive(timeout)` with a finite wait duration, or delegate consumer management to a listener container that already supports shutdown.

**Do not use `receive()` inside an HTTP request/response handler** without an explicit wait policy: the request can hang when no message is available and exhaust the thread pool.

## 4. `receive(long timeout)`: Limits the Receive Wait, Not the Entire Business Operation

```java
Message message = consumer.receive(2_000L);
if (message == null) {
    // No matching message received within the wait window of this call.
} else {
    // Begin processing the message.
}
```

Here `2_000L` is measured in **milliseconds**. If a message becomes available sooner, the method may return immediately. If no message is available within the wait window, the normal result is `null`.

### 4.1. Receive Timeout Is **Not** Other Timeouts

| Timeout type | What does it limit? | Does it expire the message or move it to DLQ? |
|---|---|---|
| `consumer.receive(2000)` | Wait time for a message in **a single receive call** | **No** |
| JMS message TTL/`JMSExpiration` | Valid lifetime of the message under expiration policy | May lead to expiration/expiry address per broker policy |
| Producer send/connection timeout | Send or connection process per provider/config | Not the consumer receive timeout |
| Handler/DB timeout | Business processing duration after receive has returned the message | Not directly; transaction/rollback is managed by the app |
| Redelivery delay | Delay before the broker redelivers a failed message | Does not occur simply because `receive()` returned `null` |
| Shutdown deadline | Total time allowed for the worker to terminate | Must coordinate the loop, business processing, and transport |

Suppose `receive(2000)` returns a message after 20 ms, and then the DB takes 10 seconds to finish processing: the receive method **already completed at 20 ms**, and it is valid for the overall business step to take longer than 2 seconds. End-to-end timeouts must be designed separately at the application and data-source layers.

### 4.2. Why Is Timeout Useful for Shutdown?

A consumer loop can proactively check:

```java
while (running.get()) {
    Message message = consumer.receive(1_000L);
    if (message == null) {
        continue; // Can check the running flag on the next iteration.
    }
    process(message);
}
```

If there are no messages, the loop gets a chance to read the stop flag after each timeout. This is a simple way to avoid a thread getting stuck in `receive()` when the queue is quiet.

**Practical limitation:** `receive(1000)` does not strictly guarantee the thread terminates within 1 second if a reconnect/failover is underway or `process(message)` has not finished. The shutdown deadline also depends on client configuration, DB timeouts, and in-flight draining policy.

### 4.3. Do Not Use a Timeout of 0 for Polling

```java
consumer.receive(0);       // Waits indefinitely!
consumer.receiveNoWait();   // Does not wait for new messages.
```

The `receive(0)` bug often appears when an application reads timeout from configuration: `timeoutMs` defaults to `0`, and the developer assumes "poll immediately". Validate configuration according to semantics:

```java
if (receiveTimeoutMs <= 0) {
    throw new IllegalArgumentException(
        "receiveTimeoutMs must be > 0 for consumers that check shutdown");
}
```

## 5. `receiveNoWait()`: Fetch an Available Message Immediately, Avoid Busy Polling

```java
Message message = consumer.receiveNoWait();
if (message == null) {
    doOtherWork();
} else {
    process(message);
}
```

`receiveNoWait()` is useful when the thread already has other scheduled work, such as checking a queue at checkpoints or a command-line tool that wants to immediately check whether a message is ready.

However, **do not use a tight loop calling it continuously without backoff**:

```java
// WRONG: spin loop can burn CPU when the queue is empty.
while (running.get()) {
    Message message = consumer.receiveNoWait();
    if (message != null) {
        process(message);
    }
}
```

An empty spin loop can execute millions of times per second, causing CPU overhead without making the broker receive or deliver messages any faster. For a dedicated consumer, `receive(500)` or `receive(1000)` is usually easier to operate because it waits in a controlled way.

If your architecture requires non-blocking polling, configure a **polling frequency**, backoff, or scheduler; you also need to manage races between polling and dispatch. A simple example for an application with two tasks:

```java
Message message = consumer.receiveNoWait();
if (message != null) {
    process(message);
} else {
    runPeriodicMaintenance();
    // Let the scheduler or next run tick decide when to poll again.
}
```

### 5.1. `null` from `receiveNoWait()` Does Not Prove the Queue Is Empty

With ActiveMQ Classic and Artemis, messages can be **prefetched/buffered** to the client, or the broker dispatches according to credits/window. `receiveNoWait()` returns `null` when no message is **available for the current call**; it is not an administrative command asking "is QueueSize equal to 0?".

For example:

- The queue has 500 messages, but none match the consumer's selector.
- Another consumer received them first and is holding them in-flight unacknowledged.
- The Connection has not called `start()`.
- Messages are scheduled for a future time.
- The client is reconnecting; dispatch has not reached the consumer.
- A transaction is holding delivery state, or the broker is applying flow control.

Therefore, do not use `receiveNoWait()==null` to decide "the system has finished processing the entire backlog" or "it is safe to delete the queue".

## 6. Hands-On Java Example: Comparing the Three Modes on the Same Queue

The example below uses the ActiveMQ Classic client with `javax.jms`. You can replace `ConnectionFactory` with the appropriate Artemis client while **keeping the JMS logic unchanged**. Ensure the client dependency, protocol, Java version, and `javax.jms`/`jakarta.jms` namespace match your environment.

### 6.1. Program to Send One Message

```java
import javax.jms.Connection;
import javax.jms.DeliveryMode;
import javax.jms.JMSException;
import javax.jms.MessageProducer;
import javax.jms.Queue;
import javax.jms.Session;
import javax.jms.TextMessage;
import org.apache.activemq.ActiveMQConnectionFactory;

public final class SendDemo {
    public static void main(String[] args) throws JMSException {
        ActiveMQConnectionFactory factory =
            new ActiveMQConnectionFactory("tcp://127.0.0.1:61616");

        Connection connection = factory.createConnection();
        try {
            Session session = connection.createSession(
                    false, Session.AUTO_ACKNOWLEDGE);
            try {
                Queue queue = session.createQueue("demo.receive.modes");
                MessageProducer producer = session.createProducer(queue);
                try {
                    producer.setDeliveryMode(DeliveryMode.PERSISTENT);

                    TextMessage message = session.createTextMessage("invoice-42");
                    message.setStringProperty("eventId", "invoice:42");
                    producer.send(message);
                    System.out.println("Sent JMSMessageID="
                            + message.getJMSMessageID());
                } finally {
                    producer.close();
                }
            } finally {
                session.close();
            }
        } finally {
            connection.close();
        }
    }
}
```

In this example, `connection.start()` is not required for a **send-only producer**; `start()` serves to enable delivery to consumers. A client sending a persistent message does not guarantee the consumer processes it successfully; this is just a fixture for observing the three receive modes.

### 6.2. Program to Receive by Mode Parameter

```java
import javax.jms.Connection;
import javax.jms.JMSException;
import javax.jms.Message;
import javax.jms.MessageConsumer;
import javax.jms.Queue;
import javax.jms.Session;
import javax.jms.TextMessage;
import org.apache.activemq.ActiveMQConnectionFactory;

public final class ReceiveModesDemo {

    public static void main(String[] args) throws JMSException {
        if (args.length != 1) {
            System.err.println("Usage: ReceiveModesDemo nowait|timed|blocking");
            return;
        }

        ActiveMQConnectionFactory factory =
            new ActiveMQConnectionFactory("tcp://127.0.0.1:61616");

        Connection connection = factory.createConnection();
        try {
            Session session = connection.createSession(
                    false, Session.AUTO_ACKNOWLEDGE);
            try {
                Queue queue = session.createQueue("demo.receive.modes");
                MessageConsumer consumer = session.createConsumer(queue);
                try {
                    connection.start(); // Required to enable delivery.

                    long beginNanos = System.nanoTime();
                    Message message;

                    switch (args[0]) {
                        case "nowait":
                            message = consumer.receiveNoWait();
                            break;
                        case "timed":
                            message = consumer.receive(1_500L);
                            break;
                        case "blocking":
                            message = consumer.receive(); // Can wait indefinitely.
                            break;
                        default:
                            throw new IllegalArgumentException(
                                    "Unknown mode: " + args[0]);
                    }

                    long elapsedMs =
                            (System.nanoTime() - beginNanos) / 1_000_000L;

                    if (message == null) {
                        System.out.println("No message, waited " +
                                elapsedMs + " ms");
                    } else {
                        String body = message instanceof TextMessage
                                ? ((TextMessage) message).getText()
                                : "<non-text>";
                        System.out.println("Received " + body
                                + ", eventId=" +
                                message.getStringProperty("eventId")
                                + ", waited " + elapsedMs + " ms");
                    }
                } finally {
                    consumer.close();
                }
            } finally {
                session.close();
            }
        } finally {
            connection.close();
        }
    }
}
```

**Why does the demo choose `AUTO_ACKNOWLEDGE`?** To isolate and observe the effects of the three receive APIs. With a successful synchronous receive, the provider automatically acknowledges according to `AUTO_ACKNOWLEDGE` semantics when the receive method returns the message. **If the program crashes during processing after `receive()`, the message may already have been acknowledged**; therefore, the demo does not represent a business consumer that needs retry guarantees.

For systems with a database that cannot tolerate lost work, use a transacted Session/rollback or an acknowledgment mechanism explicitly designed in Section 8.

### 6.3. Test Execution Matrix

Run in a dedicated test queue cleaned by a test procedure, then execute:

| Step | Action | Expected |
|---|---|---|
| 1 | Empty queue; run `ReceiveModesDemo nowait` | Returns `null` almost immediately |
| 2 | Empty queue; run `ReceiveModesDemo timed` | Returns `null` after about 1,500 ms |
| 3 | Empty queue; run `ReceiveModesDemo blocking` | Keeps waiting; send with `SendDemo` from another process |
| 4 | After sending, observe the blocking command | Receives the message and exits |
| 5 | Send beforehand with `SendDemo`, then run `timed` | Usually returns the message quickly when ready |
| 6 | Send beforehand with `SendDemo`, then run `nowait` | May receive immediately if already dispatched; **do not use a single null to conclude the queue is empty** |

For a fair comparison, reset the test queue/broker to the expected state between runs; a message already received and auto-acked is no longer pending as before. When another consumer is active on the queue, latency and results may change.

## 7. Long-Running Consumer Pattern: Timed Receive + Transacted Session

The pattern below fits a Java service that manages its own workers. Each worker **creates its own Session and MessageConsumer**, receives with a finite timeout, commits JMS upon completing business logic, and rolls back on error. This is a structural skeleton and does not include full orchestration, JDBC, metrics, or connection recovery.

```java
import java.util.concurrent.atomic.AtomicBoolean;
import javax.jms.Connection;
import javax.jms.ConnectionFactory;
import javax.jms.JMSException;
import javax.jms.Message;
import javax.jms.MessageConsumer;
import javax.jms.Queue;
import javax.jms.Session;
import javax.jms.TextMessage;

public final class InvoiceWorker implements Runnable {

    private final ConnectionFactory factory;
    private final AtomicBoolean running = new AtomicBoolean(true);

    public InvoiceWorker(ConnectionFactory factory) {
        this.factory = factory;
    }

    public void requestStop() {
        running.set(false);
    }

    @Override
    public void run() {
        Connection connection = null;
        Session session = null;
        MessageConsumer consumer = null;

        try {
            connection = factory.createConnection();
            session = connection.createSession(
                    true, Session.SESSION_TRANSACTED);
            Queue queue = session.createQueue("invoices.issue");
            consumer = session.createConsumer(queue);
            connection.start();

            while (running.get()) {
                Message message = consumer.receive(1_000L);
                if (message == null) {
                    continue; // No message-processing transaction to commit.
                }

                try {
                    if (!(message instanceof TextMessage)) {
                        throw new IllegalArgumentException("Expected TextMessage");
                    }
                    String eventId = message.getStringProperty("eventId");
                    String payload = ((TextMessage) message).getText();

                    issueInvoiceOnce(eventId, payload); // Must be idempotent.
                    session.commit(); // Ack the receive within the JMS transaction.
                } catch (JMSException | RuntimeException error) {
                    try {
                        session.rollback(); // Allow redelivery per policy.
                    } catch (JMSException rollbackFailure) {
                        error.addSuppressed(rollbackFailure);
                        throw rollbackFailure;
                    }
                    // Production: log with eventId, metrics, and retry/backoff.
                    System.err.println("Rolled back invoice: " + error);
                }
            }
        } catch (JMSException error) {
            // Production: report unhealthy, supervisor recreates resources.
            System.err.println("JMS worker stopped: " + error);
        } finally {
            closeQuietly(consumer);
            closeQuietly(session);
            closeQuietly(connection);
        }
    }

    private static void issueInvoiceOnce(String eventId, String payload) {
        if (eventId == null || eventId.isEmpty()) {
            throw new IllegalArgumentException("Missing eventId");
        }
        // Production: use unique eventId in DB transaction along with side effect.
        System.out.println(eventId + " -> " + payload);
    }

    private static void closeQuietly(MessageConsumer consumer) {
        if (consumer != null) {
            try { consumer.close(); }
            catch (JMSException error) { System.err.println(error); }
        }
    }

    private static void closeQuietly(Session session) {
        if (session != null) {
            try { session.close(); }
            catch (JMSException error) { System.err.println(error); }
        }
    }

    private static void closeQuietly(Connection connection) {
        if (connection != null) {
            try { connection.close(); }
            catch (JMSException error) { System.err.println(error); }
        }
    }
}
```

### 7.1. Stopping Without Cutting Off a Transaction Mid-Flight

A coordinator holds `InvoiceWorker worker` and `Future<?> future`, then:

1. Stops dispatching new work at the application layer (if applicable).
2. Calls `worker.requestStop()`.
3. Waits for the worker to finish its current `receive(1000)` call or finish processing an already-received message; sets an appropriate shutdown wait deadline.
4. Reads the result from `Future` to detect exceptions; if the worker does not stop in time, executes a provider-specific escalation procedure.
5. Closes Connection/Session/consumer **inside the owner worker** once the loop exits.

In the example, each worker has its own Connection to keep ownership clear. If using a **shared Connection** across multiple workers, only the coordinator should manage the Connection lifecycle; each worker still needs its own Session/consumer.

**Do not assume `Future.cancel(true)` will interrupt a blocking JMS receive call** or safely abort a JDBC side effect. Set timeouts at both the broker client and DB layers, manage shutdown via your framework, and test real stop/failover scenarios.

### 7.2. Why Doesn't `receive(timeout)==null` Call `rollback()`?

When receive has not handed over any message, there is no newly received message to mark as failed. `null` simply means "no message was available on this call"; **it is not a poison message or a delivery failure**. Do not route to DLQ, increment retry counters, or continuously log errors.

If the application attempts to perform other send/receive operations within the same transacted Session, you must consider the active transaction scope. The `InvoiceWorker` pattern above intentionally processes **one message and then commits/rolls back** to keep boundaries clear.

## 8. Acknowledgment: When Receive Returns a Message Does Not Mean Business Processing Is Done

All three methods return a `Message` or `null`; reliability depends on the Session's **acknowledgment mode and transaction**.

| Session mode | After `receive*` returns a message | When the business handler fails |
|---|---|---|
| `AUTO_ACKNOWLEDGE` | Provider automatically acknowledges per synchronous receive semantics; the message may already be acked before downstream business logic finishes | An exception in business code **does not automatically make the broker redeliver** an already auto-acked message |
| `CLIENT_ACKNOWLEDGE` | Message is not acked until `acknowledge()` is called per Session contract | `session.recover()` can be used to request redelivery of unacked messages; understand ack scope |
| `SESSION_TRANSACTED` | Received message belongs to the current transaction | `session.rollback()` makes uncommitted messages eligible for redelivery; `commit()` confirms |
| Provider-specific mode | Per client/broker documentation | Do not infer standard JMS behavior when using extensions |

With `CLIENT_ACKNOWLEDGE`, **a single `message.acknowledge()` call in JMS 1.1 covers all messages consumed by that Session**, not just the specific message object invoked. If you receive A and then B in the same Session and ack B, A is also acked by semantics. Do not share the same Session across multiple threads processing independently.

### 8.1. Dangerous Mistake: Using `AUTO_ACKNOWLEDGE` for Slow Business Logic

```java
Session session = connection.createSession(
        false, Session.AUTO_ACKNOWLEDGE);

Message message = consumer.receive(1_000L);
// By this point, a successfully returned message may already be auto-acked.
writeInvoiceToDatabase(message); // May throw or the process may crash.
```

If the DB write fails after receive, you cannot assume the broker will redeliver. For work that must complete, use a **transacted Session** or an appropriate acknowledgment strategy and design idempotency in the DB. Even with a transacted Session, if the DB commits and the JVM dies before the JMS commit, the message may be redelivered, so deduplication is still required.

### 8.2. Timeouts Do Not Change the Delivery Count

```java
Message message = consumer.receive(500L);
if (message == null) {
    // No message was delivered on this call.
}
```

When no message is returned, there is no "failed receive" for the broker to increment `JMSXDeliveryCount` or move to DLQ. Retry/redelivery applies when the broker **has delivered a message** and subsequently sees an incomplete transaction/ack or applies an error policy. Repeating `receive(500)` 100 times on an empty queue does not count as 100 redeliveries.

### 8.3. When a Consumer Crashes After DB Commit

```mermaid
sequenceDiagram
    participant B as Broker
    participant C as Consumer
    participant D as Database
    B->>C: deliver message eventId=evt-42
    C->>D: INSERT invoice + processed_event(evt-42)
    D-->>C: DB commit
    Note over C: Process dies before session.commit()
    B->>C: Redelivery to new consumer
    C->>D: processOnce(evt-42)
    D-->>C: Already processed; no second invoice created
    C->>B: JMS session.commit()
```

To guarantee **once-only business side effects**, use a unique `eventId`/constraint inside the DB transaction alongside the side effect. `receive(timeout)` only coordinates waiting for messages; it does not solve this distributed transaction problem.

## 9. ActiveMQ Classic vs. Artemis: Why Does the Same API Return at Different Times?

JMS standardizes how applications call `receive`, while brokers/clients implement **dispatch, prefetch/credits, and failover** differently. Two systems with the same queue depth can still exhibit different receive latencies.

### 9.1. ActiveMQ Classic: Message-Count-Based Prefetch

ActiveMQ Classic has a `prefetch policy`, typically measured by **message count**. The broker can push messages ahead of time to the consumer. A `receiveNoWait()` call reading a message already buffered on the client will be fast; however, `null` still does not prove the broker queue is empty.

Example configuration specifically for queue consumers using the Classic client:

```java
import org.apache.activemq.ActiveMQConnectionFactory;
import org.apache.activemq.ActiveMQPrefetchPolicy;

ActiveMQConnectionFactory factory =
        new ActiveMQConnectionFactory("tcp://127.0.0.1:61616");

ActiveMQPrefetchPolicy prefetch = new ActiveMQPrefetchPolicy();
prefetch.setQueuePrefetch(20); // Example, not a universally optimal value.
factory.setPrefetchPolicy(prefetch);
```

**Do not increase prefetch to "fix" every `receiveNoWait()==null` case**. Large prefetch can increase in-flight messages, consume more client RAM, unbalance consumers, or prolong redelivery time after a crash.

### 9.2. Artemis Core JMS: Consumer Window and Credits

Artemis Core JMS uses client-side flow control with `consumerWindowSize` typically measured in **bytes**, unlike Classic `queuePrefetch` measured in message count.

```java
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

ActiveMQConnectionFactory factory =
        new ActiveMQConnectionFactory("tcp://127.0.0.1:61616");

factory.setConsumerWindowSize(256 * 1024); // 256 KiB, experimental value.
```

Window/credits affect how many messages can be pushed to the client, memory usage, and latency. When Artemis is used over OpenWire or AMQP, client/protocol mechanisms may differ, so do not apply a single parameter blindly across all protocols.

**Measure in practice:** use the same workload, consumer count, message size, selector, ack mode, persistence, and network latency to compare `receive(timeout)`/`receiveNoWait()`. Do not infer performance from the broker name alone.

### 9.3. Queue Metrics to Explain Why a Receive Call Returned null

When a consumer repeatedly receives no messages while the dashboard shows a queue backlog, check:

- Pending/ready message count, delivering/in-flight, scheduled, and expired counts.
- Consumer count and actual destination, including name/case and Queue vs. Topic.
- Selector or queue filter; durable subscription identity.
- Connection started/stopped state, reconnect/failover, and authentication/authorization.
- Prefetch/consumer window and dispatch eligibility.
- Broker congestion, flow control, memory/page/disk limits, or another consumer holding unacked messages.

Specifically: **queue depth = 0** does not necessarily mean all business work is complete; messages can be in-flight and uncommitted. `receiveNoWait()==null` provides even less information than queue depth.

## 10. Do Not Mix Synchronous Receive with `MessageListener` on the Same Consumer/Session

There are two distinct models:

**Synchronous polling:**

```java
Message m = consumer.receive(1_000L);
if (m != null) {
    process(m);
}
```

**Asynchronous listener:**

```java
consumer.setMessageListener(m -> process(m));
// Provider/container invokes callback when a delivery arrives.
```

On a single consumer/Session, do not try to both call `receive*` from an application thread and have the provider invoke `onMessage()`. Improperly sharing Session/consumer ownership can cause races and behavior not guaranteed by JMS.

A Session is a **one-thread-at-a-time** context. If you want to process multiple messages in parallel, create **multiple Sessions + consumers** or use a listener container with configured concurrency; do not spawn 10 threads calling `receive()` on a single consumer.

In Spring, `JmsTemplate.receive(...)` has a **receive timeout** configured via `setReceiveTimeout(...)`; if using `@JmsListener`, the container typically manages receive/ack and threads. Do not call `JmsTemplate.receive` while also running a listener container competing for the same messages unless intentionally designed. When using Spring Boot 3/Jakarta, the import namespace is `jakarta.jms`; select the matching provider client.

## 11. Choosing an API by Scenario

| Scenario | Reasonable choice | Accompanying conditions |
|---|---|---|
| One-shot CLI tool: grab a message if available | `receiveNoWait()` | Do not interpret `null` as "the queue is strictly empty" |
| Self-managed worker needing predictable shutdown | `receive(500–2000)` based on measurement | Stop flag, in-flight handling, session transaction, and downstream timeouts |
| Dedicated consumer managed by provider/container | `receive()` or listener container | Tested stop/close/recovery mechanisms |
| HTTP request needing to wait for a JMS reply | `receive(timeout)` on an appropriately managed request/reply consumer | End-to-end timeout, correlation ID, temporary destination cleanup; never hang indefinitely |
| Application polling queue while doing other work | Scheduled `receiveNoWait()`, or short timeout | No busy-spin; include backoff/polling cadence |
| High throughput with multiple workers | N Sessions/consumers or listener container | Concurrency, prefetch/window, DB pool, idempotency, backpressure |
| Cannot lose work when handler fails | `SESSION_TRANSACTED` + bounded receive | Commit after processing; rollback, redelivery, DLQ, and idempotency |

If the system is a pure message consumer, there is usually no benefit to "checking the queue every 10 ms with `receiveNoWait()`"; the broker can naturally wait and wake the consumer when a delivery is ready. Using `receive(timeout)` or a listener container avoids hot polling.

## 12. Repeatable Verification Labs

### Lab A — Distinguishing `receive(0)` and `receiveNoWait()`

1. Create an empty test queue and call `connection.start()`.
2. Have a test thread call `receiveNoWait()` and measure elapsed time.
3. Have another thread call `receive(0)`, and only send a message after 2 seconds.
4. Compare the results and timings.

**Pass criteria:** `receiveNoWait()` returns `null` immediately when no message is available; `receive(0)` waits until delivery arrives. Run in a test process with a clear stop path to avoid leaving hanging threads unintentionally.

### Lab B — Timeout Does Not Trigger DLQ

1. On an empty queue, have a consumer using a transacted Session call `receive(250)` 20 times in a row.
2. Record `null` results and wait counts; inspect queue metrics, redelivery count, and DLQ.
3. Send one message, then receive and commit it.

**Pass criteria:** 20 `null` results do not cause any message retries or DLQ moves. Only once a message arrives and is successfully processed does the broker record an ack/commit.

### Lab C — Missing `connection.start()`

1. Create a Connection/Session/consumer without calling `start()`.
2. Send a persistent message to the test queue from another producer.
3. Call `receive(500)`, then call `connection.start()`, then call `receive(1500)`.
4. Inspect the queue and received message.

**Pass criteria:** Able to explain why a stopped connection blocks delivery and how calling start changes receive behavior. Do not conclude a message is lost just from receiving `null` while the connection is not started.

### Lab D — Selector Causes a Queue with Backlog to Return null to a Consumer

1. Send 10 messages with property `region='SG'`.
2. Create a consumer with selector `region='VN'` and call `receive(1000)`.
3. Check pending queue depth and in-flight message count.
4. Create another consumer without a selector (or with selector SG) to receive them.

**Pass criteria:** The VN consumer can receive `null` even though messages remain in the queue; verified via backlog metrics and the SG consumer.

### Lab E — AUTO_ACK vs. Transaction

1. With `AUTO_ACKNOWLEDGE`, receive a message and intentionally trigger a DB error after the receive method returns the message.
2. Observe whether the message can be redelivered.
3. Repeat with `SESSION_TRANSACTED` and `rollback()` on DB error.
4. Allow the DB to succeed, `commit()`, and verify the count of unique business side effects by `eventId`.

**Pass criteria:** Distinguish timeout from ack/rollback and explain why transactions + idempotency are needed.

### Lab F — Shutdown and Reconnect

1. Run `InvoiceWorker` on an empty queue, call `requestStop()`, and measure termination time.
2. Send a message so the worker is actively processing, call `requestStop()` mid-handler, and verify proper processing/commit or rollback before resources close.
3. In a test environment, disconnect the broker while the consumer is inside `receive(timeout)`.
4. Observe exceptions, failover delay, and actual shutdown duration; add supervisor/recovery configuration if needed.

**Pass criteria:** Do not rely solely on `Thread.interrupt()`; have a clear operational mechanism when the client loses connection or a handler gets stuck.

### Results Collection Table

| Test | API | Queue ready | Selector/connection | Measured time | Return value | Conclusion |
|---|---|---:|---|---|---|---|
| A1 | `receiveNoWait()` | 0 | started | | `null` | |
| A2 | `receive(0)` | 0→1 after 2s | started | | Message | |
| B | `receive(250)` x20 | 0 | started, tx | | `null` x20 | |
| C1 | `receive(500)` | 1 | stopped | | `null` | |
| C2 | `receive(1500)` | 1 | started | | Message | |
| D | `receive(1000)` | 10 | selector VN, data SG | | `null` | |
| E | `receive(1500)` | 1 | transacted rollback | | Message/redelivery | |

When measuring, also record Classic/Artemis version, client namespace, protocol (OpenWire/Core/AMQP), prefetch/window, delivery mode, consumer count, and in-flight count; these conditions make comparisons meaningful.

## 13. Common Errors and How to Fix Them

| Symptom | Common cause | Check/fix |
|---|---|---|
| `receive()` "hangs" forever | Quiet queue, missing `connection.start()`, wrong selector, connection reconnecting | Verify start/selector/consumer count; use finite timeout if stopping is needed |
| `receive(0)` does not exit on empty queue | `0` means wait indefinitely | Change to a positive ms value or `receiveNoWait()` |
| `receiveNoWait()` returns `null` despite console QueueSize > 0 | Prefetch/dispatch, selector, in-flight messages, stopped connection, scheduling | Compare ready/delivering, selector, and connection status |
| High CPU on empty queue | Calling `receiveNoWait()` in a spin loop | Use `receive(timeout)` or scheduler/backoff |
| Consumer receives message but DB fails without redelivery | `AUTO_ACKNOWLEDGE` already acked when receive returned | Use transacted Session/appropriate ack strategy |
| Message processed twice after restart | DB commit occurred before JMS commit | Idempotency by `eventId` in DB |
| All workers stop receiving after `connection.stop()` | Shared Connection stopped by another worker | Have a coordinator own the lifecycle |
| 1-second timeout but shutdown takes long | Handler/DB running, failover/transport delay, blocking cleanup | Measure each phase, downstream timeouts, and shutdown orchestration |
| Multiple `null` polls then message eventually lands in DLQ | Misattributed cause; retry/DLQ comes from rollback or another policy | Trace delivery attempt logs, DLQ reason, and transaction boundaries |
| 10 threads calling `receive` together yields poor throughput | Sharing a Session/consumer against semantics | One Session/consumer per worker, tune concurrency |

## 14. Pre-Production Consumer Checklist

- [ ] Know exactly when to use `receive()`, `receive(timeout)`, and `receiveNoWait()`.
- [ ] Never confuse `receive(0)` with non-blocking.
- [ ] Connection has called `start()` before expecting to receive messages.
- [ ] Never use `null` as proof of an empty queue or expired message.
- [ ] Receive loop has a finite timeout when shutdown checks are needed; no busy-spinning.
- [ ] Session/consumer is not used concurrently by multiple threads.
- [ ] Ack/commit happens after business side effects complete according to contract.
- [ ] Rollback/redelivery/DLQ configured for handler failures; idempotency handles redeliveries.
- [ ] Prefetch/consumer window sized and measured against payload, latency, concurrency, and memory.
- [ ] When no messages arrive, check selector, destination, in-flight, stopped connection, and scheduled messages.
- [ ] Metrics exist for `null`/idle polls, receive wait latency, handler duration, ack/rollback, reconnects, and queue age.
- [ ] Tested against broker offline, graceful shutdown, pending messages, and in-progress message handling.
- [ ] Namespace and client artifact pinned to match ActiveMQ Classic/Artemis and framework version.

## 15. Official References

1. [JMS MessageConsumer API (`javax.jms`)](https://docs.oracle.com/javaee/7/api/javax/jms/MessageConsumer.html): `receive()`, `receive(long)`, `receiveNoWait()`.
2. [JMS Connection API](https://docs.oracle.com/javaee/7/api/javax/jms/Connection.html): meaning of `start()` and `stop()` for delivery.
3. [JMS Session API](https://docs.oracle.com/javaee/7/api/javax/jms/Session.html): transactions and acknowledgment.
4. [Jakarta Messaging specification](https://jakarta.ee/specifications/messaging/3.1/): modern semantics of JMS/Jakarta Messaging.
5. [ActiveMQ Classic — Prefetch](https://activemq.apache.org/components/classic/documentation/what-is-the-prefetch-limit-for): dispatch and message-count prefetch.
6. [Apache ActiveMQ Artemis — Flow Control](https://artemis.apache.org/components/artemis/documentation/latest/flow-control.html): credits/consumer window.
7. [Spring Framework — JMS Integration](https://docs.spring.io/spring-framework/reference/integration/jms.html): synchronous receive via `JmsTemplate` and listener containers.

> **Remember:** `receive()` waits indefinitely, `receive(timeout>0)` waits for a finite duration, and `receiveNoWait()` tries to fetch a message immediately. **`null` only means the call did not receive a matching message**; it does not prove the queue is empty, does not trigger retry/DLQ, and does not determine business success or failure. Ack/transactions, connection lifecycle, and error handling must be designed separately from the waiting policy.

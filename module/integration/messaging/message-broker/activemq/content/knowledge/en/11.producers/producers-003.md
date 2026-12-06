# Distinguishing Synchronous Send, Asynchronous Send, and Broker Confirmation

> **Chapter:** Producer  
> **Scope:** JMS/Jakarta Messaging producers with Apache ActiveMQ Artemis, compared with ActiveMQ Classic. Focuses on **when a send method completes**, **broker confirmation**, **message durability**, and **uncertain send outcomes**.

## 1. The problem: when a producer logs "SENT," what actually happened?

Order Service sends `OrderCreated(eventId=E-101)` to queue `lab.producer.confirm`, and then the application or network is disrupted. Operations needs to know: Did the broker receive it? Is the data in the journal yet? Has the consumer processed it? Should it be resent?

You cannot answer all of these solely from Java `send(...)` returning. You must distinguish **four milestones**:

1. **API return:** `MessageProducer.send(...)` returns on the calling thread. With an asynchronous overload, return can happen **before** the send finishes.
2. **Provider completion/broker confirmation:** the client finishes the send operation per the JMS contract and the provider's confirmation mechanism. Server-response waiting behavior can vary by version and configuration.
3. **Broker persistence:** the broker has routed and durably stored the message according to delivery mode, transactions, journal sync, storage, and HA. Actual fault tolerance depends on configuration.
4. **Consumer business completion:** the consumer receives, performs business processing, and acknowledges/commits. The producer does **not** automatically learn this milestone merely by calling send.

```mermaid
flowchart LR
    A["Java Producer<br/>send()"] --> B["JMS provider client<br/>buffer / transport"]
    B --> C["ActiveMQ broker<br/>accept & route"]
    C --> D["Store / journal<br/>if persistent"]
    C --> E["Queue"]
    E --> F["Consumer<br/>business processing + ack"]
```

**Three questions belong to three different dimensions:** **synchronous** vs. **asynchronous** send describes how the API yields control and reports results; **broker confirmation** describes what the client/provider waits for from the server; **consumer acknowledgment** is the outcome on the receiving side. They are not one single kind of ACK.

One synchronous send call can be configured not to wait for the same level of broker acknowledgment as another synchronous send call. An asynchronous send call can still report success through `CompletionListener` after the provider finishes its work. You need to inspect **both the API and client/broker configuration** to evaluate guarantees.

## 2. How do synchronous, asynchronous, and confirmation differ?

| Form | What does the calling thread wait for? | How is the result observed? | What must NOT be inferred? |
|---|---|---|---|
| `producer.send(message)` | Traditional send call completes; may block on transport, broker, flow control, or server wait mode | Normal return or exception from send | Does not prove consumer processing, nor reveal journal sync level by itself |
| `producer.send(message, listener)` | Initiates asynchronous send per JMS 2.0+/Jakarta; may proceed before completion | `onCompletion` / `onException`; setup errors can still throw immediately | Return of async send is not yet the send result |
| `JMSProducer.setAsync(listener)` | Same, using the simplified `JMSContext` API | `CompletionListener` | Not a new wire protocol |
| Client waiting for **broker send confirmation** | Depends on provider/protocol waiting mechanism | Success/failure per contract and client config | Not consumer `Message.acknowledge()` |
| Transacted session producer | `commit()` finalizes the send JMS transaction | Result of `commit()` or error | `send` before commit does not guarantee the transaction completed |

### 2.1. Synchronous send is still part of an asynchronous messaging architecture

```text
Producer thread          JMS client                Broker                 Consumer
      | send(message)        |                       |                         |
      |--------------------->| ---- transfer ------>|                         |
      |                      |<-- reply (if wait) --|                         |
      |<-- send() return ----|                       |  queue holds message    |
      | continues work       |                       | --- delivery ---------->|
      |                      |                       |<-- consumer ack --------|
```

The producer does not wait for the consumer to be online. Thus, "synchronous at the send method" **does not** mean "synchronous HTTP request/response communication with the consumer."

### 2.2. Asynchronous does not mean send always returns immediately

An async call may still have to serialize the message, acquire a buffer/socket, wait for credits/producer flow control, or fail immediately before returning. When the broker slows down, the client can apply **backpressure** to avoid exhausting RAM. Async changes how *completion* is tracked; it does not promise zero latency.

Do not use log line ordering between the main thread and the callback as proof of when the broker wrote to its journal: the callback can execute very quickly on another thread.

## 3. What does JMS CompletionListener tell you?

JMS 2.0 added asynchronous send support, retained in Jakarta Messaging. Under package `jakarta.jms`:

```java
void onCompletion(jakarta.jms.Message message);
void onException(jakarta.jms.Message message, Exception exception);
```

- `onCompletion` reports that the provider completed the send successfully under provider semantics.
- `onException` reports that the asynchronous send failed.
- `send(...)` **can still throw an exception immediately** due to invalid arguments, session/connection state, or send initiation errors, so the callback does not replace exception handling around send.

**While waiting for the callback**, the state to track is *pending*. If the application times out or loses the connection, the result may be an **unknown outcome**, because the message may have reached the broker even though confirmation never reached the client.

Callbacks should only record small state changes, update a thread-safe data structure, or signal an executor. Avoid calling JMS operations on the same `Session` inside the callback, performing long I/O, closing the session from the callback, or mutating the in-flight message. Above all, never use one `Session` concurrently from different threads.

## 4. Lab: two ways to send to the same Artemis queue

The lab uses the Jakarta Messaging API `jakarta.jms`, the `artemis-jakarta-client` library, and an Artemis broker. You need JDK 17, Maven, and a running broker. Example version `2.38.0` is pinned for the lab; select an artifact/version compatible with your broker and JDK in practice.

### 4.1. Destination and environment

- The broker listens on the endpoint referenced by `BROKER_URL` (e.g., `tcp://localhost:61616`) and has a user with `send` permission on `lab.producer.confirm`.
- If auto-create is not enabled, insert this **`address` element** into the existing `<addresses>` block of `broker.xml` and apply configuration per your broker version:

```xml
<address name="lab.producer.confirm">
    <anycast>
        <queue name="lab.producer.confirm"/>
    </anycast>
</address>
```

- Pause any consumer while checking queue depth so you do not confuse "empty queue" with "consumer already received/acked."
- Pass passwords via environment variables; example code contains no real credentials.

### 4.2. Maven configuration

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
           https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>lab.messaging</groupId>
    <artifactId>producer-confirm-lab</artifactId>
    <version>1.0.0</version>
    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <artemis.version>2.38.0</artemis.version>
    </properties>
    <dependencies>
        <dependency>
            <groupId>org.apache.activemq</groupId>
            <artifactId>artemis-jakarta-client</artifactId>
            <version>${artemis.version}</version>
        </dependency>
    </dependencies>
    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.3.0</version>
            </plugin>
        </plugins>
    </build>
</project>
```

### 4.3. Java producer program

Create `src/main/java/ProducerSendSemanticsLab.java`:

```java
import jakarta.jms.CompletionListener;
import jakarta.jms.Connection;
import jakarta.jms.ConnectionFactory;
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSException;
import jakarta.jms.Message;
import jakarta.jms.MessageProducer;
import jakarta.jms.Queue;
import jakarta.jms.Session;
import jakarta.jms.TextMessage;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

public final class ProducerSendSemanticsLab {
    private static final String QUEUE = "lab.producer.confirm";

    public static void main(String[] args) throws Exception {
        if (args.length != 2 ||
                (!"sync".equals(args[0]) && !"async".equals(args[0]))) {
            throw new IllegalArgumentException(
                "Usage: sync <eventId> | async <eventId>");
        }
        String mode = args[0];
        String eventId = args[1];
        if (eventId.isBlank()) {
            throw new IllegalArgumentException("eventId must not be blank");
        }

        String url = System.getenv().getOrDefault(
                "BROKER_URL", "tcp://localhost:61616");
        String user = System.getenv().getOrDefault("BROKER_USER", "lab");
        String password = System.getenv("BROKER_PASSWORD");
        if (password == null || password.isBlank()) {
            throw new IllegalStateException("Set BROKER_PASSWORD");
        }

        ConnectionFactory factory = new ActiveMQConnectionFactory(url);
        Connection connection = factory.createConnection(user, password);
        try {
            // Non-transacted: decouple completion callback from commit().
            Session session = connection.createSession(
                    false, Session.AUTO_ACKNOWLEDGE);
            try {
                Queue destination = session.createQueue(QUEUE);
                MessageProducer producer = session.createProducer(destination);
                try {
                    producer.setDeliveryMode(DeliveryMode.PERSISTENT);
                    producer.setTimeToLive(0L);
                    TextMessage message = session.createTextMessage(
                            "OrderCreated:" + eventId);
                    message.setStringProperty("eventId", eventId);
                    message.setStringProperty("eventType", "OrderCreated");

                    if ("sync".equals(mode)) {
                        sendSynchronously(producer, message, eventId);
                    } else {
                        sendAsynchronously(producer, message, eventId);
                    }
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

    private static void sendSynchronously(MessageProducer producer,
                                          TextMessage message,
                                          String eventId) throws JMSException {
        long start = System.nanoTime();
        producer.send(message);
        long elapsedMs = TimeUnit.NANOSECONDS.toMillis(
                System.nanoTime() - start);
        System.out.printf(
                "SYNC_RETURN eventId=%s jmsMessageId=%s callMs=%d%n",
                eventId, message.getJMSMessageID(), elapsedMs);
    }

    private static void sendAsynchronously(MessageProducer producer,
                                            TextMessage message,
                                            String eventId)
            throws JMSException, InterruptedException {
        CountDownLatch done = new CountDownLatch(1);
        AtomicReference<Exception> failure = new AtomicReference<>();
        long start = System.nanoTime();

        producer.send(message, new CompletionListener() {
            @Override
            public void onCompletion(Message sentMessage) {
                long elapsedMs = TimeUnit.NANOSECONDS.toMillis(
                        System.nanoTime() - start);
                System.out.printf(
                        "ASYNC_CALLBACK_OK eventId=%s elapsedMs=%d%n",
                        eventId, elapsedMs);
                done.countDown();
            }

            @Override
            public void onException(Message failedMessage,
                                    Exception exception) {
                failure.set(exception);
                System.err.println(
                        "ASYNC_CALLBACK_FAILED eventId=" + eventId);
                done.countDown();
            }
        });
        long returnedMs = TimeUnit.NANOSECONDS.toMillis(
                System.nanoTime() - start);
        System.out.printf(
                "ASYNC_SEND_RETURN eventId=%s callMs=%d%n",
                eventId, returnedMs);

        // Wait for completion signal before closing producer/session.
        if (!done.await(30, TimeUnit.SECONDS)) {
            System.err.println("UNKNOWN_OUTCOME eventId=" + eventId);
            // App timeout does not prove the broker did not receive it.
            return;
        }
        Exception error = failure.get();
        if (error != null) {
            throw new IllegalStateException(
                    "Asynchronous send failed for eventId=" + eventId,
                    error);
        }
    }
}
```

**Reading the example accurately:** `producer.send(message)` uses the synchronous API. `producer.send(message, CompletionListener)` uses the asynchronous API, with success/failure signals from the callback. In async mode, `ASYNC_SEND_RETURN` only means the method returned, whereas `ASYNC_CALLBACK_OK` is the evidence that the provider reported send completion. The callback and return may print nearly simultaneously or in reversed order due to thread scheduling, so do not compare log order to infer when the broker wrote to its journal.

**Why not call `connection.start()`?** `start()` controls message delivery to consumers; a producer can send on an unstarted connection. The example also passes `AUTO_ACKNOWLEDGE` only because `createSession` requires an ack mode value for a non-transacted session; there is no consumer here, so no consumer acknowledgment occurs.

**Why use `CountDownLatch`?** To wait for completion before closing the producer/session/connection. Real applications should track pending sends, bound in-flight messages, and perform graceful shutdown. After 30 seconds with no callback, the outcome is **unknown**, not conclusive proof of failure. Even though the example closes resources to exit the lab, the broker may still have received the message.

### 4.4. Run commands and expected output

Bash/WSL:

```bash
export BROKER_URL='tcp://localhost:61616'
export BROKER_USER='lab'
export BROKER_PASSWORD='replace-with-local-lab-secret'

mvn -q compile exec:java -Dexec.mainClass=ProducerSendSemanticsLab -Dexec.args="sync E-101"
mvn -q compile exec:java -Dexec.mainClass=ProducerSendSemanticsLab -Dexec.args="async E-102"
```

PowerShell:

```powershell
$env:BROKER_URL = 'tcp://localhost:61616'
$env:BROKER_USER = 'lab'
$env:BROKER_PASSWORD = 'replace-with-local-lab-secret'

mvn -q compile exec:java -Dexec.mainClass=ProducerSendSemanticsLab -Dexec.args="sync E-101"
mvn -q compile exec:java -Dexec.mainClass=ProducerSendSemanticsLab -Dexec.args="async E-102"
```

A successful run may print:

```text
SYNC_RETURN eventId=E-101 jmsMessageId=ID:... callMs=...
ASYNC_SEND_RETURN eventId=E-102 callMs=...
ASYNC_CALLBACK_OK eventId=E-102 elapsedMs=...
```

**Verify on the broker:** in the Artemis management console, inspect queue `lab.producer.confirm` for messages added, ready/delivering counts, consumer count, and `eventId` message properties. On a clean queue with no consumers and no expiry, two successful sends produce two messages. If the queue remains empty, check queue bindings, routing, auto-create, TTL, and stray consumers before blaming the callback.

## 5. Artemis: mechanisms for waiting on broker confirmation

When using the **Artemis native client**, waiting on the server during send is also governed by **Artemis Core-specific options**, alongside the JMS/Jakarta Messaging contract. Do not confuse these with `Message.acknowledge()` on the consumer side.

### 5.1. `blockOnDurableSend` and `blockOnNonDurableSend`

- `blockOnDurableSend`: controls whether the client waits for server send confirmation on **durable/persistent** messages under Artemis semantics.
- `blockOnNonDurableSend`: controls waiting for the server on **non-durable** messages.

Example configuration on the Artemis connection factory:

```java
ActiveMQConnectionFactory factory =
        new ActiveMQConnectionFactory("tcp://localhost:61616");
factory.setBlockOnDurableSend(true);
factory.setBlockOnNonDurableSend(false);

// Configure factory before creating a Connection.
```

These are **provider-specific** settings. Default values, confirmation level, interaction with JMS asynchronous send, and client-version behavior must be verified on the actual running Artemis version. When the client waits for a broker response, latency increases with network/server/disk time; when it does not wait, calls proceed faster but disconnect outcomes are harder to determine.

**Broker wait settings are not a callback on/off switch.** You can enable API-level asynchronous send with `CompletionListener`, yet the provider still handles flow control; callbacks do not replace durability conditions. Conversely, calling synchronous `producer.send(message)` does not imply waiting for a journal sync across every configuration.

### 5.2. Broker received vs. broker durably persisted

For Artemis using a journal, two server options control journal synchronization for the corresponding operations:

```xml
<!-- Example inside the <core> section of broker.xml.
     Evaluate against SLA and broker storage capabilities. -->
<journal-sync-non-transactional>true</journal-sync-non-transactional>
<journal-sync-transactional>true</journal-sync-transactional>
```

Do not assume those two lines alone guarantee zero message loss. You also have persistence enablement, journal type, transaction boundaries, filesystem/disk cache, failover/replication, volume write permissions, TTL/expiry, and consumer operations. "Durability" must be tied to a **specific failure class to survive**, such as clean restart, process crash, disk failure, or failover from active to backup broker.

```text
Producer PERSISTENT
   |
   v
Client transport / server send confirmation
   |
   v
Broker accept & route to binding/queue
   |
   v
Journal/storage flush per configuration
   |
   v
Consumer business processing + ack/commit (independent)
```

The event **broker receives the message** is not identical to **broker flushes data durably**, and neither is identical to **consumer finishes processing**. When the client is notified of success depends on provider semantics and active options; measure and verify under the actual configuration.

### 5.3. Decision table for durability and confirmation

| Mechanism | Effect | What it does NOT solve |
|---|---|---|
| `DeliveryMode.PERSISTENT` | Requests the JMS provider to handle the message with persistent delivery | Does not auto-commit transactions or acknowledge consumers |
| `blockOnDurableSend=true` (Artemis) | Client waits for send confirmation on durable messages per Artemis mechanics | Does not guarantee consumer database commit |
| `blockOnNonDurableSend=true` (Artemis) | Can increase waiting on the broker for non-durable messages | Does not turn non-durable into persistent |
| `journal-sync-non-transactional=true` | Controls journal sync for non-transactional operations | Does not eliminate all disk/HA failures or duplicate processing |
| `journal-sync-transactional=true` | Controls journal sync for transactional operations | Does not turn `send()` itself into `commit()` |
| `CompletionListener` | Reports async send completion outcome per provider | Not consumer ACK or business outcome |

**Design takeaway:** if reliability requirements are strict, treat persistent delivery, when the producer receives confirmation, commit boundaries, journal sync mode, and HA configuration as **one combined system**, and test restarts/failures. Never decide based solely on a method named `send`.

## 6. Transactions: `send()` does not replace `commit()`

In a JMS transacted `Session`, sends can share one transaction. The completion boundary for the batch of operations is `session.commit()`, not individual `producer.send(...)` calls. The snippet below assumes an initialized `Connection`:

```java
Session tx = connection.createSession(
        true, Session.SESSION_TRANSACTED);
try {
    Queue queue = tx.createQueue("lab.producer.confirm");
    MessageProducer producer = tx.createProducer(queue);
    try {
        producer.setDeliveryMode(DeliveryMode.PERSISTENT);
        for (int i = 1; i <= 3; i++) {
            TextMessage message = tx.createTextMessage(
                    "BatchOrder-" + i);
            message.setStringProperty("batchId", "B-202");
            producer.send(message);
        }
        tx.commit();  // JMS transaction completion boundary.
    } catch (JMSException exception) {
        tx.rollback();
        throw exception;
    } finally {
        producer.close();
    }
} finally {
    tx.close();
}
```

Here we choose the **synchronous send API inside a transacted session** to make the commit boundary explicit. Before `commit()`, even if all three `send()` calls throw no error, the send transaction is not confirmed complete. On `rollback()`, uncommitted sends in the transaction are canceled per JMS semantics. If `commit()` fails during a network drop, an **unknown outcome** is still possible: the broker may have committed while the reply never reached the application.

Do not substitute observing `CompletionListener` for `session.commit()`. Combining async sends with transactions requires following the specification and provider limits/behavior; the examples here keep them **in separate tests** so send milestones and transaction milestones do not blur together.

### 6.1. The boundary between database and broker still remains

Order Service code can hit this failure mode:

```text
DB commit Order O-1001             -> SUCCESS
JMS send/commit broker response    -> UNKNOWN_OUTCOME
Application retry same event      -> MAY BE DUPLICATE
```

A JMS transaction only manages JMS operations within its session; it **does not automatically include** Order Service's database transaction. When you must never drop an event tied to a DB commit, one pattern is the **transactional outbox**: write the order and outbox event in the same DB transaction, and have a publisher relay the outbox entry with a stable event ID and retry capability. Consumers must be idempotent because retries may resend an event the broker already received.

## 7. Classifying errors and uncertain send states

Do not write retry logic like:

```java
try {
    producer.send(message);
} catch (JMSException e) {
    // WRONG: assumes broker definitely did NOT receive the first attempt.
    producer.send(message);
}
```

If the broker received the message but the reply was lost, resending can cause **duplicate business side effects**. Keep a stable `eventId` so the consumer can deduplicate; `JMSMessageID` assigned by the provider per send is not a stable business key across retries.

| Observed state | Sound interpretation | Action |
|---|---|---|
| Synchronous `send()` returns normally | Send completed per provider contract/config | Record event ID, check broker metrics if needed; does not prove consumer processed it |
| Async send returns, **no** callback yet | Waiting for result | Track as in-flight; do not mark completed |
| `onCompletion` invoked | Provider reported successful send completion | Record producer completion; evaluate durability per config |
| `onException` or `send` throws | Error reported; certainty of broker receipt depends on timing | Classify error, apply controlled retry and idempotency |
| No callback before deadline | **Unknown outcome**, not guaranteed lost | Persist pending state, reconcile, and retry idempotently |
| Connection lost while waiting for broker confirmation | Response may have been lost after broker processed it | Do not assume broker never received it |
| Consumer reports ack | Additional info from receiver side | Distinguish consumer ack from separate business transaction |

### 7.1. Artemis duplicate detection: helpful, but bounded

Artemis supports broker-side duplicate message detection via a duplicate detection ID. You can set the dedicated property on the JMS message:

```java
String eventId = "E-101"; // Keep identical when retrying the same business event.
TextMessage message = session.createTextMessage(
        "OrderCreated:" + eventId);
message.setStringProperty("eventId", eventId);
message.setStringProperty("_AMQ_DUPL_ID", eventId);
producer.send(message);
```

`_AMQ_DUPL_ID` is **not a portable JMS property across all brokers**. You must inspect the duplicate-ID cache size, address scope, cache persistence, and broker/version policies. If the cache no longer holds the ID or the event is sent to a different destination, the broker may accept it again. Therefore, duplicate detection is an additional defense layer, **not a replacement** for consumer-side unique constraints/inbox/idempotency.

An event ID should be generated **once per business event**, persisted durably (such as in an outbox), reused across retries, and recorded in logs/tracing. Do not generate a new ID on every `send()` call if it represents the same existing event.

## 8. ActiveMQ Classic: non-blocking transport send differs from JMS callbacks

ActiveMQ Classic provides `org.apache.activemq.ActiveMQConnectionFactory` and, in corresponding versions, provider options such as `useAsyncSend` and `alwaysSyncSend`. These control whether the **OpenWire client waits for a broker response during send**; this is **not** the JMS 2.0 `send(message, CompletionListener)` overload.

| Criterion | ActiveMQ Artemis | ActiveMQ Classic |
|---|---|---|
| Common native protocol | Artemis Core | OpenWire |
| Client send-confirmation options | `blockOnDurableSend`, `blockOnNonDurableSend` | `useAsyncSend`, `alwaysSyncSend` depending on client/version |
| Java namespace | `artemis-jakarta-client` uses `jakarta.jms` | Many older Classic clients use `javax.jms`; pick the version-appropriate artifact |
| Async send via `CompletionListener` | Use when Jakarta/JMS 2.0+ client supports it | Use only if client actually supports the callback API; do not infer from `useAsyncSend` |
| Persistent storage | Artemis journal/persistence/HA | KahaDB or configured Classic persistence adapter |

In a Classic application with `useAsyncSend` enabled, calling Java `send(message)` still looks like a **synchronous API**, yet the transport may send without waiting for the same level of broker reply. Conversely, the listener-based async API is a mechanism for reporting completion back to Java. These two layers cannot be swapped by renaming a setting. Migrating from Classic to Artemis requires checking versions, protocols, persistence, transaction semantics, and confirmation levels—not just changing host/port.

## 9. Practical testing and measuring the right milestones

Run tests on an isolated lab queue, recording **event ID, logs, queue state, and timestamps** for each case:

| Test case | Action | Results/evidence to reconcile |
|---|---|---|
| **Sync success** | Send `sync E-201` with broker up and no consumer | `SYNC_RETURN`, message ID, and `messages added` on queue |
| **Async success** | Send `async E-202` | Both return and `ASYNC_CALLBACK_OK`; do not rely on log order between threads |
| **Consumer offline** | Stop consumer, send persistent message | Send can succeed without consumer running; backlog grows if queue/storage valid |
| **Wrong endpoint** | Point `BROKER_URL` to a dead endpoint with appropriate connection timeout | Distinguish connection/`JMSException` from callback timeout |
| **Broker disconnect mid-send** | Test on isolated lab broker | May hit error or unknown outcome; reconcile event ID after restart |
| **Transaction rollback** | In transacted session, send then `rollback` | Messages sent in rolled-back transaction are not committed |
| **Backpressure** | Apply controlled load and watch broker limits | API call latency, callback latency, queue/paging/disk, and producer flow control |
| **Retry same event ID** | Resend an event with a stable key | Evaluate broker duplicate detection (if enabled) and consumer idempotency |

### 9.1. Do not call everything "send latency"

```text
t0 = right before send call
t1 = after send(...) returns
t2 = when CompletionListener finishes (async)
t3 = when broker metrics/logs show message routed/stored
t4 = when consumer business commit completes

Sync API call latency       = t1 - t0
Async API call latency      = t1 - t0
Async completion latency    = t2 - t0
End-to-end business latency = t4 - t0
```

`t3` is not always observable from the producer with high precision; broker, client, and consumer may have unsynchronized clocks. Never compare `t1-t0` of async send against `t2-t0` of another mode to claim better throughput or durability. Latency measurements must specify the **milestone and completion condition**.

### 9.2. What to inspect in Artemis management

Useful metrics on the exact queue/address:

- **Messages added**, **message count/ready**, and **delivering**: distinguish successful routing, backlog, and messages currently held by consumers.
- **Acknowledged/consumer count**: avoid misdiagnosis when fast consumers drain messages immediately.
- **Producer count**, bindings/routing, send permissions, expiry/DLQ: verify the right destination and why a message "disappeared."
- **Paging, memory, disk, producer flow control, logs, and connection drops**: pinpoint delayed callbacks, blocked sends, or uncertain send outcomes.
- **Journal/persistence/failover logs**: verify data recovery after restart/crash, rather than looking solely at send success messages.

A queue count of 0 does not prove the producer never sent: a consumer may have acked it, the message may have expired, or it may have routed elsewhere. When testing send confirmation, stop consumers and reconcile **message ID/`eventId` along with `messages added`**.

## 10. Choosing a producer strategy by requirement

| Situation | Recommended approach | Accompanying conditions |
|---|---|---|
| Moderate traffic, want error handling right on calling thread | Synchronous `MessageProducer.send` with appropriate broker wait config | Do not equate return with business success |
| High volume, do not want calling thread waiting on every completion | JMS async send + `CompletionListener` | Bound in-flight count, track callbacks, shut down cleanly |
| Need to group messages as one JMS transaction unit | Transacted `Session` + `commit()` | Handle commit errors / unknown outcomes |
| Emitting events tied to a DB transaction | Transactional outbox + retry | Stable event ID, consumer idempotency |
| Messages must survive broker restart/crash | `PERSISTENT` + persistence/journal sync/HA | Test recovery under the exact failure mode |
| Need non-duplicated business side effects | Idempotent consumer/inbox/unique key | Provider send confirmation cannot guarantee DB side effects |

**Pre-production producer review checklist:**

1. Explicitly define success at **API return**, **completion callback**, **broker confirmation**, **JMS commit**, or **consumer business commit**.
2. Decide sync/async based on latency, throughput, in-flight bounds, and outcome observability requirements.
3. Configure `DeliveryMode`, Artemis blocking send, journal sync, and broker persistence/HA to match durability targets.
4. Implement timeouts, queue bounds, graceful shutdown, and thread-safe callback handling; never close a session with pending sends without handling their outcomes.
5. Persist stable event IDs and send state durably enough to retry after crashes; handle unknown outcomes and outbox/deduplication.
6. Test real faults across broker, network, storage, offline consumers, retries, and backpressure; compare metrics at each milestone.

## 11. Self-check exercises

**Exercise 1 — Four milestones:** A producer reports `send` succeeded at 10:00:00.100, the broker routed the message, and the consumer committed its database at 10:00:03.200. State what is known and unknown at 10:00:00.100.

**Exercise 2 — Measuring async:** Run `sync E-301` and `async E-302`, measure API return/callback latency, and inspect the queue. Explain why log print order does not prove journal flush order.

**Exercise 3 — Unknown outcome:** The broker received an event, but confirmation was lost. The producer timed out and, after restarting, sees the message in the queue. Design a retry strategy using a stable `eventId`, an outbox, and idempotent processing.

**Exercise 4 — Transactions:** In a transacted session, send three messages then `rollback()`; send three other messages and `commit()`. Compare the number of received messages and clearly distinguish the role of `PERSISTENT` from `commit()`.

**Exercise 5 — Technology comparison:** Explain the differences among `CompletionListener`, Artemis `blockOnDurableSend`, and Classic `useAsyncSend`. What three things do they control, and why are these names not interchangeable?

**Exercise 6 — Design decision:** Order Service emits 3,000 events/second, HTTP requests cannot be held long, and database and broker do not share a transaction. Propose a producer pipeline, in-flight limit, callback tracking, outbox, and minimum metric set.

**Completion criteria:** You can distinguish **API-level synchronous send**, **callback-based asynchronous send**, and **broker confirmation**; run both modes on Artemis; accurately explain the milestones of `send`, `onCompletion`, `commit`, and consumer ack; and design **unknown outcome** handling with durable event IDs, retry/idempotency, and appropriate persistence settings.

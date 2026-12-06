# MessageListener and Asynchronous Receiving

> **Chapter:** JMS Programming  
> **Module:** `INTEGRATION_MESSAGING_MESSAGE_BROKER_ACTIVEMQ` — asynchronous communication via Apache ActiveMQ Classic and Artemis, queues/topics/routing, Java/JMS, acknowledgment, transactions, redelivery, dead-letter queues (DLQ), security, and reliable broker operations.  
> **Lesson scope:** Designing a **JMS MessageListener** for asynchronous message reception; focusing on lifecycle, execution threads, commit/rollback, errors, and processing guarantees. Runnable code illustrates **Artemis 2.40.0 + Jakarta Messaging 3.1**. For ActiveMQ Classic 5.x, use the matching client artifacts with the `javax.jms` namespace.

## 1. Why use MessageListener?

A worker receives `shipping.create` commands from a queue. Instead of continuously polling `receive()`, whenever a message arrives the JMS library invokes an application-registered `onMessage(Message message)` method. From a developer's perspective, this is **callback-based asynchronous receiving**.

~~~mermaid
sequenceDiagram
    participant P as Producer
    participant B as ActiveMQ broker
    participant S as JMS Session
    participant L as MessageListener
    participant D as Business database

    P->>B: send shipping.create(eventId)
    B->>S: deliver message via consumer
    S->>L: onMessage(message)
    L->>D: update business state, commit DB
    D-->>L: success
    L->>S: commit JMS transaction
    S-->>B: ACK/commit
    Note over L,B: If failure occurs before ACK commit, message may be redelivered
~~~

The crux is not lambda syntax, but **who owns the processing thread**, **when the broker considers a message consumed**, and **where the message goes if the callback fails**.

### Comparing synchronous and asynchronous receiving

| Criterion | `consumer.receive(timeout)` | `consumer.setMessageListener(listener)` |
|---|---|---|
| Who initiates reception? | Application thread calls `receive` | JMS provider invokes `onMessage` when a message arrives |
| Control model | Application-built polling/long-polling loop | Provider-dispatched callback |
| When queue is empty | `receive` thread blocks until message or timeout | No callback invoked until a delivery occurs |
| Lifecycle | Application controls the receive loop | Must keep `Connection`/`Session`/`MessageConsumer` alive |
| Error handling | `try/catch` around each `receive` + processing turn | `try/catch` **inside** callback; needs explicit rollback/recovery |
| Concurrency | Application allocates threads/sessions | Each JMS Session dispatches listener serially; parallelism needs more sessions/consumers |
| Best suited for | Batch jobs, tests, processing with active timeouts | Long-running workers, event streams, background consumer services |

Both approaches use a **JMS consumer** and are subject to broker routing, transaction, redelivery, and DLQ policies. **Asynchronous callbacks do not mean parallel processing, do not guarantee exactly-once delivery, and do not replace business data design.**

## 2. Exact lifecycle of a JMS listener

Steps to initialize a listener in the traditional JMS API:

~~~text
ConnectionFactory
       |
       v
createConnection(user, password)
       |
       v
createSession(transacted, acknowledgeMode)
       |
       v
createConsumer(queue | topic, optionalSelector)
       |
       v
setMessageListener(listener)  ---> register callback
       |
       v
connection.start()            ---> allow message delivery to begin
       |
       v
provider thread --> onMessage(message) --> ACK/commit/rollback
       |
       v
connection.stop()             ---> pause delivery, wait for running callbacks
       |
       v
close consumer/session/connection from management thread
~~~

### 2.1. `setMessageListener()` alone is not enough to receive messages

`MessageConsumer.setMessageListener(MessageListener)` only attaches the handler; **`Connection.start()`** is what enables delivery to begin. A created consumer on an unstarted connection sits idle even when the queue holds messages.

Attach the listener **before starting the connection**. Starting first and registering the listener afterward makes it hard to know when reception starts, especially with multiple consumers on the same connection.

With **JMS 2.0/3.1 `JMSContext`**, auto-start is enabled by default in many simplified API patterns. Do not mechanically apply the classic `Connection.start()` rule to every `JMSContext` usage. In this lesson we intentionally use `Connection` / `Session` to control the exact order.

### 2.2. Who calls `onMessage()`?

The **JMS provider** dispatches callbacks on a thread it manages. Applications should not assume it is an HTTP request thread or `main()`. Within a **JMS Session**, listener message delivery is **serialized**: one session does not execute multiple listener callbacks concurrently.

Consequences:

- A listener spending 15 seconds on one message keeps that session busy for 15 seconds.
- Multiple consumers created on the **same session** do not yield independent parallel processing.
- For concurrent processing, you need multiple **Sessions/Consumers** (or a container/framework creating them).
- If multiple sessions invoke a shared handler object, the handler must ensure thread safety for any shared state.
- `Session` holds ACK/transaction state; **never use one Session concurrently from multiple threads** just to boost throughput.

### 2.3. Stopping and closing from the right thread

Do not call `session.close()` or `connection.close()` from inside the very callback using that session. JMS imposes restrictions on closing resources while a message listener is running; providers may block, throw errors, or behave inconsistently. Let the **lifecycle-management thread** call `connection.stop()`, wait for active processing to finish, and then close consumer/session/connection.

`Connection.stop()` pauses delivery, yet **does not delete queues, delete messages, or resolve incomplete application transactions**. If the server/consumer stops abruptly, un-ACKed/uncommitted messages may be redelivered per broker policy.

## 3. Acknowledgment determines asynchronous receive outcomes

### 3.1. Comparing modes

| Session mode | When is it acknowledged? | Behavior with `onMessage` | Risk to manage |
|---|---|---|---|
| `AUTO_ACKNOWLEDGE` | Provider auto-ACKs after callback completes successfully per JMS contract | Application does not call ACK manually | No shared transaction with DB; failure after side effect yet before ACK can cause reprocessing |
| `CLIENT_ACKNOWLEDGE` | Application calls `message.acknowledge()` | Can ACK from callback once processed | One `acknowledge()` confirms **all consumed messages in the same Session** per JMS semantics, not per individual message |
| `DUPS_OK_ACKNOWLEDGE` | Provider is allowed to ACK lazily | Callback may receive previously delivered messages | Permits duplicate delivery in some cases; requires idempotency |
| `SESSION_TRANSACTED` | ACK is part of `session.commit()`; rollback discards uncommitted ACKs | Callback calls `commit()` or `rollback()` based on outcome | Redelivery can still occur on disconnect/uncertain commit; does not automatically wrap DB transactions |

With a **transacted session**, the acknowledge mode passed to `createSession(true, ...)` is ignored for message acknowledgment; the transaction governs ACK. Use `Session.SESSION_TRANSACTED` to express intent clearly.

### 3.2. Do not rely on exceptions to substitute for rollback

A callback like this lacks explicit boundaries:

~~~java
consumer.setMessageListener(message -> {
    updateDatabase(message); // Might throw RuntimeException
});
~~~

If `updateDatabase` fails, there is no transparent ACK/rollback decision. Especially with asynchronous callbacks, **do not rely on throwing `RuntimeException` from `onMessage` as a portable retry API**; provider reactions to unhandled exceptions vary and leave the application with little control.

More accurately: **record the error, roll back the JMS transaction (if used), and let the broker apply its redelivery policy and DLQ**. If using non-transacted `CLIENT_ACKNOWLEDGE`, understand `Session.recover()` and session-wide ACK scope before applying it; do not treat it arbitrarily as "retry just the current message."

### 3.3. ACK does not equal business success

JMS ACK/commit only marks a checkpoint with the broker/session. An HTTP call to a partner, a DB update, or an email send may already have executed **before** ACK.

Example:

~~~text
T0: Broker delivers shipping.create(eventId=E1)
T1: Worker writes shipping label to DB successfully
T2: Process crashes before JMS session.commit()
T3: Broker redelivers E1
T4: Worker must recognize E1 was already processed, avoiding duplicate label creation
~~~

Thus **at-least-once + idempotent consumer** is usually the real-world contract. No single JMS flag guarantees end-to-end exactly-once semantics when a system also interacts with external databases or APIs.

## 4. Lab: MessageListener with a JMS transaction on Artemis

This example jumps straight into asynchronous processing without repeating broker startup instructions. Assume an Artemis broker is already running with an Artemis JMS native client acceptor at `tcp://127.0.0.1:61616` and a lab account with send/consume permissions.

### 4.1. Broker destinations and redelivery policy

For consistent results, declare an ANYCAST **queue `shipping.create`** in Artemis's `broker.xml`. This snippet is inserted **inside the existing `<addresses>` section**, not as a standalone XML file:

~~~xml
<address name="shipping.create">
    <anycast>
        <queue name="shipping.create"/>
    </anycast>
</address>
<address name="DLQ">
    <anycast>
        <queue name="DLQ"/>
    </anycast>
</address>
~~~

If the address/queue already exists, do not redeclare it. Configure DLQ and delay inside the **existing `<address-settings>` block**, merging with any overlapping scope rules:

~~~xml
<address-setting match="shipping.#">
    <dead-letter-address>DLQ</dead-letter-address>
    <max-delivery-attempts>3</max-delivery-attempts>
    <redelivery-delay>2000</redelivery-delay>
</address-setting>
~~~

Distinguish clearly:

- `max-delivery-attempts=3` is the **Artemis** policy for how many times the broker attempts delivery within the matched scope.
- `redelivery-delay=2000` sets the initial redelivery delay (ms) per broker policy.
- `dead-letter-address=DLQ` specifies where unprocessable messages go; verify the actual DLQ queue/binding and permissions exist.
- **ActiveMQ Classic** configuration uses a different mechanism involving client-side `RedeliveryPolicy` and broker dead-letter strategies; do not copy Artemis XML to Classic.

In production, pick retry counts and delays based on error type, business SLA, worker capacity, and DLQ replay procedures. Never set repeated retries for data errors that retrying clearly cannot fix.

### 4.2. Maven/JDK

Project layout:

~~~text
jms-async-lab/
├── pom.xml
└── src/main/java/lab/AsyncListenerLab.java
~~~

`pom.xml` uses Java 17 and the Artemis client supporting **`jakarta.jms`**:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>lab</groupId>
    <artifactId>jms-async-lab</artifactId>
    <version>1.0.0</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.apache.activemq</groupId>
            <artifactId>artemis-jakarta-client</artifactId>
            <version>2.40.0</version>
        </dependency>
        <dependency>
            <groupId>jakarta.jms</groupId>
            <artifactId>jakarta.jms-api</artifactId>
            <version>3.1.0</version>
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
                <version>3.5.0</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

This is a fixed-version example set for reproducibility, **not a claim of the latest release**. If using Classic 5.x, you need `org.apache.activemq:activemq-client` and the `javax.jms` API; do not merely swap imports while keeping the same provider.

### 4.3. Single Java program with two modes

Create `src/main/java/lab/AsyncListenerLab.java`:

~~~java
package lab;

import java.util.UUID;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

import jakarta.jms.Connection;
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSException;
import jakarta.jms.Message;
import jakarta.jms.MessageConsumer;
import jakarta.jms.MessageProducer;
import jakarta.jms.Queue;
import jakarta.jms.Session;
import jakarta.jms.TextMessage;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public final class AsyncListenerLab {

    private static final String QUEUE_NAME = "shipping.create";

    private AsyncListenerLab() {}

    public static void main(String[] args) throws Exception {
        if (args.length == 0
                || (!"send".equals(args[0]) && !"listen".equals(args[0]))) {
            throw new IllegalArgumentException(
                    "Use: send [payload] or listen");
        }

        String url = System.getenv().getOrDefault(
                "BROKER_URL", "tcp://127.0.0.1:61616");
        String user = requiredEnv("BROKER_USER");
        String password = requiredEnv("BROKER_PASSWORD");

        ActiveMQConnectionFactory factory = new ActiveMQConnectionFactory(url);
        Connection connection = factory.createConnection(user, password);

        try {
            // Async connection/provider errors differ from business errors
            // inside onMessage. Observe both error sources.
            connection.setExceptionListener(error ->
                    System.err.println("JMS CONNECTION ERROR: "
                            + error.getMessage()));

            if ("send".equals(args[0])) {
                String payload = args.length > 1
                        ? args[1] : "ship-order-101";
                sendOne(connection, payload);
            } else {
                listen(connection);
            }
        } finally {
            connection.close();
        }
    }

    private static String requiredEnv(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(
                    "Missing environment variable " + key);
        }
        return value;
    }

    private static void sendOne(Connection connection, String payload)
            throws JMSException {
        Session session =
                connection.createSession(false, Session.AUTO_ACKNOWLEDGE);
        try {
            Queue queue = session.createQueue(QUEUE_NAME);
            MessageProducer producer = session.createProducer(queue);
            try {
                producer.setDeliveryMode(DeliveryMode.PERSISTENT);

                TextMessage message =
                        session.createTextMessage(payload);
                message.setStringProperty("eventId",
                        UUID.randomUUID().toString());

                producer.send(message);

                System.out.println("SENT messageId="
                        + message.getJMSMessageID());
                System.out.println("SENT eventId="
                        + message.getStringProperty("eventId"));
                System.out.println("SENT body=" + payload);
            } finally {
                producer.close();
            }
        } finally {
            session.close();
        }
    }

    private static void listen(Connection connection) throws Exception {
        // JMS transaction: auto-ack mode is ignored in a transacted session.
        Session session =
                connection.createSession(true, Session.SESSION_TRANSACTED);
        try {
            Queue queue = session.createQueue(QUEUE_NAME);
            MessageConsumer consumer = session.createConsumer(queue);

            CountDownLatch oneSuccessfulCommit = new CountDownLatch(1);

            try {
                // Callback runs on provider thread, using the exact Session
                // that created the consumer. Do not share Session to another worker thread.
                consumer.setMessageListener(message ->
                        onDelivery(session, message, oneSuccessfulCommit));

                connection.start();
                System.out.println("LISTENING queue=" + QUEUE_NAME);
                System.out.println(
                        "Main thread waiting up to 30 seconds; "
                        + "callback processes on JMS provider thread.");

                boolean completed =
                        oneSuccessfulCommit.await(30, TimeUnit.SECONDS);
                if (!completed) {
                    System.out.println(
                            "NO_SUCCESS: no delivery committed "
                            + "within the wait window.");
                }
            } finally {
                // Stop from management thread, outside onMessage; wait for
                // running callback to finish before closing consumer/session.
                try {
                    connection.stop();
                } finally {
                    consumer.close();
                }
            }
        } finally {
            session.close();
        }
    }

    private static void onDelivery(
            Session session,
            Message message,
            CountDownLatch oneSuccessfulCommit) {

        try {
            if (!(message instanceof TextMessage textMessage)) {
                throw new IllegalArgumentException(
                        "Only TextMessage is handled");
            }

            String eventId = textMessage.getStringProperty("eventId");
            if (eventId == null || eventId.isBlank()) {
                throw new IllegalArgumentException(
                        "Message missing eventId");
            }

            String payload = textMessage.getText();
            int deliveryCount = message.propertyExists("JMSXDeliveryCount")
                    ? message.getIntProperty("JMSXDeliveryCount")
                    : -1;

            System.out.println("RECEIVED eventId=" + eventId
                    + " deliveryCount=" + deliveryCount
                    + " redelivered=" + message.getJMSRedelivered()
                    + " payload=" + payload
                    + " thread=" + Thread.currentThread().getName());

            // Simulated business error only to observe rollback / DLQ.
            // Do not put real DB work here without idempotency.
            if (payload.startsWith("FAIL:")) {
                throw new IllegalStateException(
                        "Simulated poison message: " + payload);
            }

            // In production: call idempotent business handler and
            // COMMIT DB transaction successfully before JMS commit.
            System.out.println("BUSINESS_HANDLED eventId=" + eventId);

            session.commit(); // Commit ACK of message in transaction.
            System.out.println("JMS_COMMITTED eventId=" + eventId);
            oneSuccessfulCommit.countDown();

        } catch (Exception failure) {
            System.err.println("HANDLING_FAILED: " + failure.getMessage());
            try {
                session.rollback(); // Allow redelivery per broker policy.
            } catch (JMSException rollbackFailure) {
                System.err.println(
                        "JMS_ROLLBACK_FAILED: "
                        + rollbackFailure.getMessage());
                // Transaction state may be indeterminate.
                // Mark consumer unhealthy and resynchronize.
            }
        }
    }
}
~~~

#### Why does the code pass `Session` into the callback?

The listener is registered on a `MessageConsumer` of a specific session. In this **one-consumer, one-session** example, the provider invokes `onMessage` serially in that session. `session.commit()` and `session.rollback()` execute inside the callback handling that same session, keeping the JMS transaction scope consistent.

The code does not `close()` the session from `onMessage`; the `main` thread keeps the session and connection alive, then calls `stop()` and closes at the end. Beyond a lab, a worker needs process/application-container graceful shutdown rather than relying on a `CountDownLatch`.

#### Why use `JMSXDeliveryCount` and `JMSRedelivered`?

- `JMSRedelivered` indicates the provider marks this delivery as a redelivery; it does not explain the full business cause.
- `JMSXDeliveryCount`, when supplied by the provider, reports how many times the message was delivered; it helps inspect redeliveries, yet must never serve as an idempotency key.
- **`eventId`**, assigned by the producer and kept stable by the application, is a proper key for detecting duplicate processing.

In a standard messaging protocol, every application property like `eventId` must share an agreed schema with senders; never rename properties arbitrarily across a multi-service system.

### 4.4. Test runs

On PowerShell, configure the credentials matching your lab environment:

~~~powershell
$env:BROKER_URL = "tcp://127.0.0.1:61616"
$env:BROKER_USER = "lab"
$env:BROKER_PASSWORD = "lab-password"
~~~

The account needs send/consume permissions on queue `shipping.create`. Never commit real passwords into source code. Compile:

~~~powershell
mvn -q -DskipTests package
~~~

**Run 1 — normal message.** Send first:

~~~powershell
mvn -q exec:java "-Dexec.mainClass=lab.AsyncListenerLab" "-Dexec.args=send order-101"
~~~

Then run:

~~~powershell
mvn -q exec:java "-Dexec.mainClass=lab.AsyncListenerLab" "-Dexec.args=listen"
~~~

Expected output:

~~~text
LISTENING queue=shipping.create
RECEIVED eventId=... deliveryCount=1 redelivered=false payload=order-101 thread=...
BUSINESS_HANDLED eventId=...
JMS_COMMITTED eventId=...
~~~

After one commit, the consumer closes and the queue normally returns to having no waiting messages (assuming no other clients).

**Run 2 — intentional failure.** Send:

~~~powershell
mvn -q exec:java "-Dexec.mainClass=lab.AsyncListenerLab" "-Dexec.args=send FAIL:simulate"
mvn -q exec:java "-Dexec.mainClass=lab.AsyncListenerLab" "-Dexec.args=listen"
~~~

Expected: the callback logs `HANDLING_FAILED` and calls `session.rollback()`; the broker may redeliver after the delay up to `max-delivery-attempts`, then move the message to DLQ if fully configured. The code does not call `oneSuccessfulCommit.countDown()` for failed messages, so `listen` mode may hit the 30-second timeout and print `NO_SUCCESS`. That is the expected outcome for the failure test.

**Do not assert an exact log order or line count** if the broker holds other messages, policies weren't loaded, or versions differ. Also cross-check queue depth, delivering count, and DLQ message count on the broker console/JMX.

**Run 3 — empty queue.** Run `listen` with no new messages and wait up to 30 seconds; no `onMessage` callback will fire. Unlike `receive(timeout)`, the wait duration is governed by the application **keeping the listener lifecycle alive**, not a `receive` timeout.

## 5. Execution threads: scaling consumers properly

### 5.1. One Session does not mean multiple concurrent callbacks

Suppose 100 messages arrive and a `MessageListener` averages 500 ms per message. If the listener holds a single session and callbacks execute serially, callback time alone approaches 50 seconds (excluding overhead). Attaching another consumer to the **same session** does not process the 100 messages concurrently.

Common solution: create **N Sessions and N Consumers** (potentially from managed connections) on the same queue, one listener per session, bounded by database and downstream capacity.

~~~mermaid
flowchart LR
    Q[("Queue shipping.create")] --> C1["Consumer 1\nSession 1"]
    Q --> C2["Consumer 2\nSession 2"]
    Q --> C3["Consumer 3\nSession 3"]
    C1 --> L1["Listener 1"]
    C2 --> L2["Listener 2"]
    C3 --> L3["Listener 3"]
    L1 --> DB[("Business DB")]
    L2 --> DB
    L3 --> DB
~~~

If multiple sessions share a single business service object, that service must be thread-safe. Objects such as a DB connection or a `Session` must never be shared freely across callback threads.

### 5.2. Should you offload to your own thread pool inside `onMessage`?

A risky pattern:

~~~java
consumer.setMessageListener(message -> {
    executor.submit(() -> processBusiness(message));
    // Callback returns immediately, before business processing finishes.
});
~~~

With `AUTO_ACKNOWLEDGE`, the callback finishes and the provider can ACK **before** the thread pool completes processing. With a transacted session, trying to call `commit()` from another thread pool breaks the session/callback ownership model.

To increase concurrency, prefer **multiple JMS sessions/consumers** managed by a container or library; if handoff to a worker pool is unavoidable, explicitly redesign acknowledgment and durable handoff—never pass JMS `Session` objects across arbitrary threads.

**Principle:** a callback must never signal success merely because work was enqueued into transient memory. An in-memory process queue is far from a confirmed transaction.

### 5.3. Keep callback execution bounded

A reliable listener typically:

1. Validates schema/type/properties.
2. Checks the idempotency key.
3. Executes business logic with timeouts and resource limits.
4. Commits business state, then commits/ACKs JMS.
5. Records metrics for duration, success/failure, and redelivery.
6. Avoids logging sensitive payloads or dumping full messages.

A callback hung on an HTTP call without a timeout pins the session and can drive queue backlog up. If the broker uses prefetch/consumer windows, messages may already sit on the client un-ACKed; monitor **queue depth, delivering count, message age, and consumer count** together.

### 5.4. Do not infer completion order from send order

With multiple consumers on one queue, the broker distributes messages across sessions, and business work may finish out of order. Redeliveries, rollbacks, priorities, selectors, or consumer changes also alter observed ordering.

If all events for one `orderId` must run sequentially, choose strategies such as key partitioning, provider message groups, or database locking/version checks. **A `MessageListener` does not automatically provide global ordering when scaling out.**

## 6. Idempotency: preventing reprocessing when DB commits before JMS commits

The goal is **one business side effect per `eventId`**, even when the broker delivers the same message multiple times.

A database transaction pattern (for example **PostgreSQL**) can use a table:

~~~sql
CREATE TABLE processed_events (
    event_id VARCHAR(128) PRIMARY KEY,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
~~~

Pseudo-flow for the business handler:

~~~text
BEGIN DB TRANSACTION

  INSERT INTO processed_events(event_id)
  VALUES (:eventId)
  ON CONFLICT DO NOTHING;

  IF inserted_one_row THEN
      UPDATE shipments ...;        -- business side effect in same DB txn
      INSERT INTO shipment_audit...;
  ELSE
      -- already processed previously: do not apply business side effect twice
  END IF

COMMIT DB TRANSACTION
session.commit()  -- JMS ACK commits after DB commit
~~~

**Technical notes:**

- Never insert into `processed_events` in one DB transaction while performing business DB updates in a separate transaction; otherwise dedup markers and business state can diverge.
- For external APIs such as creating a shipping label, local DB deduplication does not prevent duplicate calls if the partner received the request before a network timeout. Prefer a stable **idempotency key** on the partner API or reconciliation before retrying.
- If a producer writes to a DB before sending JMS, the producer should consider **transactional outbox** to avoid committing the DB without publishing the message.
- When one callback processes multiple messages in the same transacted session, the transaction spans multiple operations; the lab uses one callback/commit per message to keep scope clear.

Idempotency is a **property of the business handler**, not a `MessageListener` option.

## 7. Error classification and retry/redelivery policies

Errors may be transient (database unreachable), permanent data errors (bad schema), or uncertain outcomes (external API timed out after possibly executing).

| Error | Recommended handling | Why |
|---|---|---|
| Transient DB timeout/network blip | Roll back JMS, broker redelivery with delay/backoff, capped attempts | Error is likely self-healing |
| Bad JSON/schema, missing required field | Log explicit validation error; do not retry infinitely; send to DLQ or quarantine path per policy | Retrying never fixes malformed data |
| Partner API returns 429 | Delay retry per partner limits to avoid flooding; use idempotency key | Prevents amplifying the incident |
| Partner API times out with unknown outcome | Query/reconcile by request ID before calling again | Avoids duplicate side effects |
| JVM crashes after DB commit, before JMS commit | Message can be redelivered; dedup by eventId | At-least-once delivery and commit gap |
| Producer sends duplicate event | Consumer dedups by eventId | Producer timeouts can cause duplicate sends |
| Broker stop/failover | Reconnect; verify transaction state, avoid assuming send/ACK committed | Commit outcome may be uncertain |
| Consumer repeatedly rolls back a message | Cap attempts and move to DLQ, alert, investigate root cause | Prevents poison message from blocking queue/workers |

### 7.1. Redelivery and DLQ are not created by the Java listener itself

Calling `session.rollback()` leaves the JMS transaction uncommitted. When a message is redelivered, how long the delay is, how many attempts are allowed, and which DLQ it moves to are governed by **provider/broker policies**.

- With **Artemis**, check `address-settings` for the target address, especially `max-delivery-attempts`, `redelivery-delay`, and `dead-letter-address`.
- With **ActiveMQ Classic**, check client redelivery policy and broker dead-letter strategy; do not apply Artemis XML to Classic.
- Never look solely at `JMSRedelivered=true` to declare an error permanent; inspect history/idempotency and error class.

### 7.2. Never swallow errors and commit anyway

The snippet below is wrong if business logic did not succeed:

~~~java
try {
    processBusiness(message);
} catch (Exception error) {
    log(error);  // Only logs and continues.
}
session.commit();  // Wrong: ACKs despite business handler failure.
~~~

A proper `catch` block must explicitly decide: **roll back**, classify to move to DLQ per policy, or finish a true compensating/quarantine action before committing. If discarding an unfixable message via ACK, enforce an explicit quarantine/audit policy to prevent silent data loss.

## 8. Message selectors with listeners: filtering works, yet never replaces business validation

A JMS selector lets a consumer receive only messages whose properties match an expression, such as `priorityGroup = 'HIGH'`:

~~~java
// Producer
TextMessage msg = session.createTextMessage("ship-order-101");
msg.setStringProperty("priorityGroup", "HIGH");
producer.send(msg);

// Consumer in a separate session
MessageConsumer consumer = session.createConsumer(
        session.createQueue("shipping.create"),
        "priorityGroup = 'HIGH'");
consumer.setMessageListener(myListener);
~~~

Selectors evaluate **JMS properties/headers**, and do not SQL-parse JSON bodies. Non-matching messages stay on the queue for other matching consumers; if none match, backlog grows.

Never substitute selectors for **schema validation** or authorization. Producers can still send bad properties; the listener must still validate content and business invariants.

On topics, selectors filter messages for a subscription; **non-durable subscribers** normally do not retain messages while offline, whereas **durable subscriptions** have different persistence contracts and require proper client/subscription identities. That is a subscription-design concern, not a change to `MessageListener` basics.

## 9. ExceptionListener vs. MessageListener

Two similarly named interfaces have completely different roles:

| Interface | Triggered by | What should it do? |
|---|---|---|
| `MessageListener.onMessage(Message)` | Broker/JMS provider delivering a **business message** to consumer | Process message, handle business errors, manage transaction/ACK |
| `ExceptionListener.onException(JMSException)` | Provider reporting an **asynchronous connection/JMS error** | Log/metrics, health status, trigger appropriate lifecycle/recovery |
| `try/catch` around connection/session creation | **Synchronous** errors during creation, config, or operations | Report error, clean up, retry per policy |

`ExceptionListener` is **not** a default catch-all for exceptions thrown by your business code inside `onMessage`. That is why the Java sample places `try/catch` inside the callback and `setExceptionListener` on the connection independently.

If a framework manages connection pooling and automatic recovery, let the framework own the lifecycle rather than writing a competing manual reconnect loop that spawns duplicate listeners and unexpected deliveries.

## 10. Operating asynchronous consumers

### 10.1. Metrics to monitor

| Metric | Meaning | When to investigate |
|---|---|---|
| Queue depth / pending | Backlog of unconsumed messages reported by broker | Climbs steadily despite steady producer rate |
| Oldest message age | Age of the oldest waiting message | SLA breached even with moderate queue depth |
| Enqueue/dequeue rate | Rates entering and leaving the queue | Dequeue lags enqueue over sustained intervals |
| Delivering/in-flight | Dispatched messages awaiting ACK | High while callbacks execute too slowly |
| Consumer count | Registered consumers | Drops abruptly to 0 after deploy or broker failover |
| Redelivery count | Rate at which messages are redelivered | Spikes after schema/DB changes or timeouts |
| DLQ count / age | Failed messages awaiting handling | Poison messages growing or re-drive neglected |
| Listener duration p95/p99 | Callback runtime including DB/HTTP | Spikes after downstream degradation |
| Commit/rollback failures | Failures confirming JMS transactions | Suspected connection loss or uncertain transaction outcomes |

To alert on "worker stopped processing," combine **consumer count + queue age + throughput + listener error rate** rather than watching a single metric. An attached consumer does not guarantee a healthy business handler.

### 10.2. Graceful shutdown

When the service receives a stop signal:

1. Stop accepting new deliveries via `Connection.stop()` or the container's listener shutdown mechanism.
2. Allow in-flight callbacks to finish within the allowed shutdown window.
3. Commit DB and JMS on success; roll back or allow redelivery if incomplete.
4. Close consumer/session/connection from the management thread to release resources.
5. Never forcefully kill the process between DB commit and ACK without idempotency.

In Kubernetes or similar orchestrators, the graceful termination period must be realistic enough to finish message handling, or rollback/redelivery policies must be explicit. A `SIGTERM` signal does not replace transactions.

### 10.3. Backpressure and session count

Adding more listeners speeds up consumption only if downstream systems can absorb the load. If the database handles 100 requests/s, raising sessions from 10 to 100 can worsen database contention.

Load-test with realistic message sizes, real ACKs/commits, and real retries; account for provider windows/prefetch:

- Artemis JMS native clients use Artemis's credit/consumer window mechanism; exact parameters vary by version/client.
- ActiveMQ Classic has its own prefetch policy; never apply Artemis configuration verbatim to Classic.
- Large windows/prefetch can keep many messages buffered on one client, skewing distribution across workers when some workers are slow.
- Small windows improve fairness yet can reduce throughput under high network latency.

**Never hardcode "optimal" values** without measuring real workloads. Prioritize transaction correctness first, backlog/SLA second, and throughput tuning third.

## 11. Common design mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Forgetting `connection.start()` in classic JMS API | Listener receives nothing despite queued messages | Attach listener then call `start()` |
| Closing connection right after `setMessageListener()` | Callback has no window to run | Maintain service/worker lifecycle |
| Using `AUTO_ACKNOWLEDGE` and offloading to a thread pool | Can ACK before task finishes | Use session/consumer concurrency and explicit commits |
| Treating `message.acknowledge()` as per-message in `CLIENT_ACKNOWLEDGE` | Can ACK other deliveries on the same session | Scope sessions properly; consider transacted sessions |
| Using one `Session` from multiple threads | Races in transaction/ACK/session state | Dedicate one session per processing flow or let container manage |
| Catching exceptions, logging, and committing anyway | Loses messages despite business failure | Roll back or classify errors explicitly |
| Retrying bad messages endlessly | Backlog buildup, log floods, degraded throughput | Delay + max attempts + DLQ + controlled re-drive |
| Assuming DB and JMS share one transaction | Duplicate processing after crashes | Idempotency + outbox aligned with data flow |
| Not measuring callback latency | Queue stalls even with normal consumer counts | Track duration, queue age, and downstream health |
| Treating `JMSRedelivered` as an event ID | Fails to prevent duplicate side effects | Stable event ID + DB unique constraint |
| Confusing ExceptionListener and MessageListener | Business errors handled improperly | Separate business errors from connection/provider errors |

## 12. Reasoning questions and hands-on exercises

### Question 1: Does `onMessage` actually "run in parallel"?

A listener attached to one session receives asynchronous callbacks relative to `main`, yet **callbacks within the same session are serialized**. To process multiple messages concurrently, use multiple lifecycle-managed sessions/consumers.

### Question 2: Why can `JMSRedelivered=true` arrive even though business code committed the DB?

Because the broker did not receive or confirm the ACK commit. The DB may commit right before connection loss. Consumers must deduplicate by event ID and commit JMS after confirming business state.

### Question 3: Does `ExceptionListener` automatically handle every exception from `onMessage`?

No. `ExceptionListener` is designed for asynchronous JMS/provider errors, especially at the connection level. Callbacks must catch business errors themselves and decide transactions, logging, and health state. Never treat unchecked exceptions as a portable retry contract.

### Question 4: Can a worker submit 1,000 tasks to an `ExecutorService` inside the callback and immediately call `session.commit()`?

Only if enqueuing into that executor **is already a durable handoff with explicit ACK design**; with a plain in-memory queue, committing early loses redelivery if the process dies before running tasks. For concurrency, open multiple JMS sessions/consumers or build a controlled durable handoff.

### Question 5: Does a DLQ solve every message error?

No. A DLQ holds failed messages per broker policy for investigation and re-drive. It does not fix schemas, undo earlier external API calls, prevent business duplicates, or replace monitoring. You need controlled observability, triage, fixes, and replay workflows.

### Hands-on exercises

1. Run the listener and send three sequential `TextMessage`s with distinct `eventId`s. Modify the lab to process multiple messages (remove the single-use `CountDownLatch`); confirm each delivery commits.
2. Send a message with body `FAIL:simulate`; observe redelivery counts and DLQ on Artemis. Adjust `max-delivery-attempts` in the lab environment and re-run—**never alter production** just to test.
3. Run two consumers **on two separate JMS Sessions** against the same queue. Log `threadName`, `eventId`, and processing time; compare throughput and completion order.
4. Simulate a crash after DB commit yet before JMS commit using a deduplicating business handler. Prove redelivery causes no second side effect.
5. Enable queue depth and callback duration metrics. Inject downstream latency to observe backpressure, then choose concurrency based on data.

## 13. Technical conclusions

**`MessageListener` is an asynchronous entry point dispatched by the JMS provider.** Delivery starts properly only after the listener is registered and the connection is started per lifecycle rules. Within a JMS Session, callbacks execute serially; parallelism requires multiple sessions/consumers or a listener container.

Reliable processing comes from **ACK/commit after business completion, rollback on failures, bounded redelivery/DLQ, event-ID deduplication, and callback latency monitoring**. Across Artemis and ActiveMQ Classic, JMS APIs align conceptually while client artifacts, `jakarta.jms`/`javax.jms` namespaces, and broker configs differ. Never mistake an invoked callback for proof that a message was processed durably end-to-end.

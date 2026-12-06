# Connection Lifecycle: create, start, stop, and close

> **Chapter:** JMS Programming  
> **Scope:** JMS/Jakarta Messaging connection lifecycle when a Java application communicates with Apache ActiveMQ Artemis or ActiveMQ Classic.  
> **Focus:** Exact meaning of `createConnection()`, `start()`, `stop()`, and `close()`; effects on producers, consumers, in-flight messages, transactions, and resource release.

## 1. Scenario: connection created yet consumer receives no messages

A Java application initializes a JMS connection to Artemis, registers a consumer, and sends a test message:

```java
Connection connection = factory.createConnection();
Session session = connection.createSession(
        false, Session.AUTO_ACKNOWLEDGE);

Queue queue = session.createQueue("orders.tasks");
MessageConsumer consumer = session.createConsumer(queue);
MessageProducer producer = session.createProducer(queue);

producer.send(session.createTextMessage("order-1001"));
Message message = consumer.receive(1000);
```

This code can receive `null` at the final step even though the broker is running and the message entered the queue: **a newly created JMS connection starts in the stopped state**. For the broker/provider to deliver messages to the consumer, the application must call:

```java
connection.start();
Message message = consumer.receive(1000);
```

Calling `start()` does not mean "start the broker" or "open TCP for the first time" as an absolute guarantee. It is the operation that **enables message delivery to the connection's consumers**. A JMS provider may open a socket immediately during `createConnection()` or defer certain network activity; the application must not rely on when the socket opens to infer message-receiving readiness.

Therefore, distinguish the four operations by **JMS semantics** rather than by method names:

| Operation | Meaning under the JMS contract | Can producer send messages? | Can consumer receive new messages? |
| --- | --- | --- | --- |
| `createConnection()` | Creates a `Connection`, **initially stopped**, used to create `Session`s | Can create session/producer and send | Delivery **not yet** enabled |
| `connection.start()` | Allows the provider to start/resume delivery on the connection | Yes | **Yes** |
| `connection.stop()` | Pauses delivery on the connection; waits for running listeners to finish before returning | **Still able to send** | **No further delivery** to consumers until `start()` again |
| `connection.close()` | Closes the connection and child resources, ending its lifecycle | Cannot use a closed connection to send | No; must create a new connection |

**Core principle:** `start/stop` controls **client-side message reception on a connection**; `close` terminates **the entire connection lifecycle**. None of these operations is a "pause the broker" command.

## 2. State model of a JMS `Connection`

```mermaid
stateDiagram-v2
    [*] --> Stopped: createConnection()
    Stopped --> Started: start()
    Started --> Stopped: stop()
    Stopped --> Stopped: stop() or create session/producer/consumer
    Started --> Started: start()
    Stopped --> Closed: close()
    Started --> Closed: close()
    Closed --> [*]
```

Easy-to-remember state table:

| State | What is allowed? | What to avoid |
| --- | --- | --- |
| **Created / stopped** | Create session, queue/topic objects, producer, consumer, register listener, send messages | Expecting `receive()` to succeed while forgetting `start()` |
| **Started** | Send and receive messages; listeners are invoked by the provider | Using the same `Session` from multiple threads or calling `stop()` directly inside `onMessage` |
| **Stopped after starting** | Retains connection, session, subscriptions/consumers; can still send; later call `start()` to resume | Treating `stop()` as rollback, unsubscribe, or socket release |
| **Closed** | Can drop references and create a **new** connection via the factory | Reusing a session/consumer from a closed connection or calling `start()` to "reopen" |

Repeating `start()` when a connection is already started, or repeating `stop()` when already stopped, does not create extra deliveries or extra connections. `close()` is terminal; to keep communicating, call `ConnectionFactory.createConnection(...)` to create a new connection.

### 2.1. The state scope is **one connection**, not one session

A `Connection` can own multiple `Session`s and consumers:

```text
Connection (start / stop / close)
    |
    +-- Session A -- Consumer orders.tasks
    |
    +-- Session B -- Consumer payments.tasks
    |
    +-- Session C -- Producer audit.events
```

When `connection.stop()` is called, delivery to consumers in **both sessions A and B** is paused. Session C's producer is not "forbidden to send" merely because the connection is stopped. If you want to pause **one worker** while others continue, do not put them all on one connection and call `stop()`. Use separate connections, pause the corresponding listener container, or control the consumer through framework mechanisms.

**Threading:** A JMS `Connection` is designed to hold multiple sessions; `Session` itself follows a sequential processing model. Never turn one `Session` into a shared object accessed concurrently by multiple worker threads sending/receiving/committing.

## 3. `createConnection()`: prepares resources without delivering messages yet

### 3.1. What typically happens when creating a connection

```java
Connection connection = factory.createConnection();
// If clientID is needed, set it early before constrained operations.
connection.setClientID("billing-worker-a");

Session session = connection.createSession(
        false, Session.CLIENT_ACKNOWLEDGE);

Queue queue = session.createQueue("billing.tasks");
MessageConsumer consumer = session.createConsumer(queue);
connection.start();
```

Common order:

1. Obtain a `ConnectionFactory` configured with broker URL, credentials, TLS/failover.
2. `createConnection()` (or `createConnection(user, password)`) creates the connection object.
3. If a `clientID` is needed for the subscription model, set it during the valid stage per JMS/provider rules, **before using the connection in ways that forbid changing clientID**.
4. Create `Session`, create producers/consumers, attach `MessageListener` or prepare synchronous receiver.
5. Call `start()` when ready to begin receiving.

In practice, client providers may authenticate and open sockets earlier or later. Broker URL, credential, and TLS errors may surface at `createConnection()` or on subsequent operations; the program must handle `JMSException` at the relevant points.

### 3.2. Creating consumers before `start()` is often helpful

For a **non-durable topic subscriber**, messages are delivered only according to when the subscription exists and broker rules. Setting up subscribers/listeners before `start()` prevents enabling delivery prematurely before handlers are ready:

```java
Connection connection = factory.createConnection();
try {
    Session session = connection.createSession(
            false, Session.AUTO_ACKNOWLEDGE);

    Topic events = session.createTopic("orders.events");
    MessageConsumer consumer = session.createConsumer(events);

    consumer.setMessageListener(message -> {
        // Handler registered before connection starts delivery.
        System.out.println("Received: " + message);
    });

    connection.start();

    // Application continues serving; lifecycle managed by owning component.
} finally {
    connection.close();
}
```

This example only illustrates **API call ordering**: real code must keep the connection open for as long as the listener needs to serve. A `finally` block executing right after the `try` body will close the connection; do not copy this snippet verbatim expecting the listener to run forever. With Spring or Jakarta EE, the framework typically manages listener container and connection lifecycles.

### 3.3. Do not confuse `createQueue()` with creating a physical queue on the broker

`session.createQueue("orders.tasks")` primarily creates a **JMS destination object**. Whether the physical queue already exists, is auto-created, or is rejected depends on the broker/configuration/permissions. `Connection.start()` does not substitute for granting permissions or creating queues on Artemis.

If you want to experiment with lifecycle alone without predefining permanent queues, you can use a JMS `TemporaryQueue` in a **lab** (full example in section 7). This is a temporary queue tied to the connection that disappears when the connection closes; do not use it to evaluate message retention across broker restarts.

## 4. `start()`: enables delivery, not a prerequisite for producers to send

### 4.1. Producers can send while the connection is still stopped

```java
Connection connection = factory.createConnection();
try {
    Session session = connection.createSession(
            false, Session.AUTO_ACKNOWLEDGE);
    Queue queue = session.createQueue("orders.tasks");

    MessageProducer producer = session.createProducer(queue);
    MessageConsumer consumer = session.createConsumer(queue);

    producer.send(session.createTextMessage("order-1001"));

    // Connection is stopped: consumer does not receive delivery yet.
    Message beforeStart = consumer.receiveNoWait();  // expected null

    connection.start();

    Message afterStart = consumer.receive(5_000);    // can receive message
} finally {
    connection.close();
}
```

**Why is this valid?** In JMS, `start/stop` manages **message delivery to client consumers**, not producer send capability. `send()` is still subject to destination, broker persistence, transactions, flow control, and networking; however, a stopped connection **does not forbid producers from sending**.

`receiveNoWait()` on a stopped connection returns `null`. With `receive(timeout)`, do not conclude a timeout is a network error if you forgot to call `start()`. With an unbounded `receive()`, forgetting `start()` can block the thread indefinitely; production applications should have timeouts, lifecycle logging, and shutdown support.

### 4.2. Distinguish enabling delivery from acknowledgment

`start()` does **not** mean "commit" or "acknowledge" a message:

- `AUTO_ACKNOWLEDGE`: provider ACKs per JMS rules when `receive` succeeds or listener returns normally.
- `CLIENT_ACKNOWLEDGE`: application calls `message.acknowledge()`; watch out for session-wide acknowledgment scope.
- `SESSION_TRANSACTED`: consumer commits or rolls back the session. `start()` does not commit, and `stop()` does not roll back.
- For messages already in delivered/unacknowledged state, pausing and resuming does not replace idempotent processing logic.

Some messages may already sit in a **prefetch/client buffer** when the provider pauses delivery. What matters by API contract is that they **are not newly delivered to the consumer while stopped**, while the exact timing of broker byte transfers, credit deductions, or message buffering is provider-dependent.

### 4.3. Do not treat `start()` as a cure-all for every failure

If `start()` was called yet no messages arrive, check separately:

- Wrong destination name or queue has a different address/routing than expected.
- Consumer not created or lacks read/consume permissions.
- Non-durable topic created after the message was already sent.
- Message selector does not match.
- Queue had messages, but another worker took them or they are in-flight.
- Uncommitted transaction, expired message, DLQ, or broker failover.
- Broker connection lost and client is reconnecting.

`start()` only opens the delivery gate on **this connection**; all the conditions above still require individual verification.

## 5. `stop()`: controlled pause of delivery

### 5.1. What remains intact after `stop()`?

```java
connection.start();
// Consumer is receiving normally.

connection.stop();
// Connection, Session, MessageProducer, MessageConsumer remain live resources.

producer.send(session.createTextMessage("sent-while-stopped"));
// Producer is still permitted to send.

connection.start();
// Consumer resumes receiving per JMS/broker rules.
```

`stop()` does **not**:

- Close the TCP connection per the API contract.
- Delete queues/topics on the broker.
- Cancel durable subscriptions.
- Unsubscribe non-durable consumers (the consumer still exists on the connection).
- Automatically commit/roll back transactions.
- Reclaim every prefetched or in-progress message immediately.
- Pause all other producers connected to the same broker.

It is useful for establishing a **controlled pause boundary for message delivery** at the client connection level—for example, maintaining a group of consumers, coordinating shutdown, or pausing during tests.

### 5.2. Crucial behavior with an active `MessageListener`

JMS requires `stop()` **not to return before currently executing listener deliveries finish**. Visualize:

```text
Provider thread:   onMessage(M1) -----------------> return
Management thread:        stop() ------------------> return
                         | waits for M1 to finish |
After stop returns: no new deliveries start on the connection.
```

This does not automatically solve transaction boundaries:

- A listener using `AUTO_ACKNOWLEDGE` typically ACKs only after returning normally.
- A listener using a transacted session still needs valid `commit()`/`rollback()`.
- If a listener waits indefinitely on an API/DB call, `stop()` can **block for a long time**; design timeouts/interrupts/handler execution limits suited to the runtime model.
- Do not call `connection.stop()` directly inside `onMessage()` of a listener on the same connection: the operation must wait for that very running listener to finish and is prohibited by JMS / causes an error or deadlock depending on the provider. Instead, signal the **lifecycle-owning thread** to stop.

**Similarly, do not call `close()` directly inside `onMessage()` to tear down its own connection.** Separate message-processing logic from the lifecycle controller to avoid callback/cleanup deadlocks.

### 5.3. Safe pattern for stopping listeners

A management pattern in Java SE:

```text
1. Mark application as shutting down, stop accepting new external work.
2. Management thread calls connection.stop().
3. Wait for stop() to complete: no onMessage invocations remain active.
4. Complete/verify transaction state, commit/rollback as needed.
5. Close consumer/session and finally connection.close().
6. Shut down executors and release application resources.
```

If using a transacted session with multiple messages in one transaction, consider commit points **before** shutdown. `stop()` does not interrupt a running listener to auto-rollback on your behalf.

**Race condition:** If one thread calls `stop()` concurrently with another thread calling `start()` or `close()`, application-level outcomes become unpredictable. Have **a single lifecycle owner** coordinate state transitions, and let handlers emit stop-request signals rather than manipulating the connection directly.

## 6. `close()`: ending lifecycle and cleaning up resources

### 6.1. What does `close()` close?

A `Connection` owns its `Session`s; each session owns producers, consumers, and related resources. Calling `connection.close()` releases **JMS resources belonging to the connection** (including sessions/consumers not individually closed).

```java
Connection connection = factory.createConnection();
try {
    Session session = connection.createSession(
            false, Session.AUTO_ACKNOWLEDGE);
    MessageConsumer consumer =
            session.createConsumer(session.createQueue("orders.tasks"));

    connection.start();
    // Use connection...
} finally {
    connection.close();
}
```

Although closing the connection directly suffices to release child JMS objects, closing individual producers/consumers/sessions can be necessary to **proactively release resources on a shorter scope** while the connection still serves other sessions.

Per JMS, calling `close()` on an already closed connection should be a no-op (not creating a new connection). However, you **must not** use a closed connection to call `start()` or create new sessions. Once closed, create a new connection from the factory.

### 6.2. Impact on subscriptions and messages

| Resource/state | When closing connection |
| --- | --- |
| TCP, session, producer, consumer belonging to connection | Released/closed per provider |
| **TemporaryQueue/TemporaryTopic** created on connection | Deleted per the connection's lifecycle |
| **Non-durable topic** consumer | Consumer's subscription is no longer active; later messages are not held for the closed consumer |
| **Durable topic subscription** | Remains intact until properly unsubscribed; queue/backlog follows retention/persistence configuration |
| **Durable, physical** queue | Not automatically deleted just because a client closes its connection |
| Successfully acked/committed messages | Not "un-acked" or rolled back by calling close afterward |
| Open/uncommitted transactions | Must not rely on `close()` to commit; uncommitted messages may be rolled back/redelivered per provider/contract |

**Important boundary:** `close()` on a **JMS connection** does not equal "delete queue," "delete durable subscription," "delete messages on broker," or "shut down broker."

### 6.3. When can `close()` block a thread?

Like `stop()`, `close()` must coordinate in-progress message deliveries and reclaim resources. If a listener runs long, cleanup may not complete immediately; if the provider is failing over or the network is broken, close duration also depends on configured timeouts and client version.

Do not call close on a UI thread or a request thread with a tight SLA assuming it always finishes instantaneously. Design a **shutdown deadline**, per-message processing bounds, and listener state monitoring; avoid forcefully killing the process immediately after close while transactions remain unprocessed.

### 6.4. Error handling and closing in `finally`

```java
Connection connection = null;
try {
    connection = factory.createConnection();
    Session session = connection.createSession(
            false, Session.AUTO_ACKNOWLEDGE);
    MessageConsumer consumer =
            session.createConsumer(session.createQueue("orders.tasks"));

    connection.start();

    Message message = consumer.receive(5_000);
    if (message != null) {
        // Business processing / record event ID.
    }
} catch (JMSException ex) {
    // Distinguish broker/network/auth/transaction by code and linked exception.
    throw ex;
} finally {
    if (connection != null) {
        try {
            connection.close();
        } catch (JMSException closeError) {
            // Log with context; avoid masking the original business error.
            System.err.println("Failed to close connection: " + closeError);
        }
    }
}
```

With JMS 2.0 code, `Connection` also implements `AutoCloseable` and works with `try-with-resources`. In Java SE or self-managed connection libraries, this reduces leak risk; in containers/frameworks, **the connection owner** must be the one deciding when to close it.

## 7. Runnable Artemis lab: sequentially verifying create → start → stop → start → close

This lab focuses strictly on **connection lifecycle**, not throughput or HA. It uses **Apache ActiveMQ Artemis** supporting JMS 2.0 via `javax.jms`. The dependency example below matches the `artemis-jms-client` model of Artemis 2.50.0; select the broker/client versions verified in your project if changing them.

### 7.1. Maven dependency

```xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
</properties>

<dependencies>
    <dependency>
        <groupId>org.apache.artemis</groupId>
        <artifactId>artemis-jms-client</artifactId>
        <version>2.50.0</version>
    </dependency>
</dependencies>
```

The Artemis client **package `org.apache.activemq.artemis.jms.client`** uses the Artemis **Core wire protocol** underneath. Starting with Artemis 2.50.0, the official Maven groupId of Artemis moved to `org.apache.artemis`; for older versions, verify the corresponding dependency and API. This example uses `javax.jms`; `jakarta.jms` projects must choose `artemis-jakarta-client` and update all imports.

The lab broker needs a Core listener at `tcp://localhost:61616` allowing connections and temporary destination creation. If the broker requires authentication, replace `createConnection()` with `createConnection(username, password)`; retrieve credentials from a secure config source rather than hard-coding.

### 7.2. Complete Java program

```java
import javax.jms.Connection;
import javax.jms.JMSException;
import javax.jms.Message;
import javax.jms.MessageConsumer;
import javax.jms.MessageProducer;
import javax.jms.Session;
import javax.jms.TemporaryQueue;
import javax.jms.TextMessage;

import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public final class ConnectionLifecycleProbe {

    private static String body(Message message) throws JMSException {
        if (!(message instanceof TextMessage)) {
            throw new IllegalStateException(
                    "Expected TextMessage but got: " + message);
        }
        return ((TextMessage) message).getText();
    }

    private static void require(boolean condition, String explanation) {
        if (!condition) {
            throw new IllegalStateException(explanation);
        }
    }

    public static void main(String[] args) throws Exception {
        String brokerUrl = args.length == 0
                ? "tcp://localhost:61616"
                : args[0];

        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(brokerUrl);

        // (1) createConnection(): connection starts in stopped state.
        Connection connection = factory.createConnection();
        System.out.println("1. Connection created; delivery stopped");

        try {
            // All operations on main thread: single sequential Session.
            Session session = connection.createSession(
                    false, Session.AUTO_ACKNOWLEDGE);

            // Temp queue isolated from other tests; removed on close().
            TemporaryQueue queue = session.createTemporaryQueue();
            MessageProducer producer = session.createProducer(queue);
            MessageConsumer consumer = session.createConsumer(queue);

            // (2) Before start: producer can still send.
            producer.send(session.createTextMessage("M1"));
            require(consumer.receiveNoWait() == null,
                    "Stopped connection unexpectedly delivered M1");
            System.out.println("2. Sent M1, no consumer delivery before start");

            // (3) start: allows receiving M1.
            connection.start();
            Message first = consumer.receive(5_000);
            require(first != null, "Timed out waiting for M1");
            require("M1".equals(body(first)), "Wrong message: M1");
            System.out.println("3. Started -> received M1");

            // (4) stop: pauses receiving; producer can still send.
            connection.stop();
            producer.send(session.createTextMessage("M2"));
            require(consumer.receiveNoWait() == null,
                    "Stopped connection unexpectedly delivered M2");
            System.out.println("4. Stopped -> M2 sent, not delivered");

            // (5) start again: receive M2.
            connection.start();
            Message second = consumer.receive(5_000);
            require(second != null, "Timed out waiting for M2");
            require("M2".equals(body(second)), "Wrong message: M2");
            System.out.println("5. Restarted delivery -> received M2");

            // stop before close is not mandatory; shown here to clarify state.
            connection.stop();
        } finally {
            // (6) close ends lifecycle, closing session/consumer/temporary queue.
            connection.close();
            System.out.println("6. Connection closed");
        }

        System.out.println("PASS: create/start/stop/start/close");
    }
}
```

**Expected output:**

```text
1. Connection created; delivery stopped
2. Sent M1, no consumer delivery before start
3. Started -> received M1
4. Stopped -> M2 sent, not delivered
5. Restarted delivery -> received M2
6. Connection closed
PASS: create/start/stop/start/close
```

Verifiable takeaway: **the producer successfully sent M1/M2 while the connection was stopped**, yet `receiveNoWait()` did not deliver them to the consumer; after `start()`, `receive(5000)` received them. The temporary queue exists only for the connection's lifetime, so the test touches no business data.

**Verification caveat:** The example assumes no connection/security errors and that the broker allows temporary destinations. A message may be transferred/prefetched by the broker at a different moment from when `receive()` returns; the test result proves **delivery via the JMS consumer**, not raw network frame timing.

## 8. `JMSContext`: easy to overlook because auto-start is enabled by default

With JMS 2.0/Jakarta Messaging, `JMSContext` merges `Connection` and `Session` lifecycles at the API level. Notably, **`autoStart=true` by default**: when creating a consumer, the provider automatically starts the underlying connection.

```java
try (JMSContext context = factory.createContext()) {
    Queue queue = context.createQueue("orders.tasks");
    JMSConsumer consumer = context.createConsumer(queue);
    // Default autoStart=true: delivery may already be started here.
}
```

Therefore, you must not carry over the conclusion "creating a `JMSContext` and calling `createConsumer()` always leaves it stopped" from the classic `ConnectionFactory.createConnection()` pattern.

### 8.1. Manual lifecycle control with `setAutoStart(false)`

```java
import javax.jms.JMSConsumer;
import javax.jms.JMSContext;
import javax.jms.Message;
import javax.jms.Queue;

try (JMSContext context =
             factory.createContext(JMSContext.AUTO_ACKNOWLEDGE)) {

    // Must be set before creating JMSConsumer.
    context.setAutoStart(false);

    Queue queue = context.createQueue("orders.tasks");
    JMSConsumer consumer = context.createConsumer(queue);

    // Can prepare producer/consumer before delivery is enabled.
    context.createProducer().send(queue, "order-1001");

    Message beforeStart = consumer.receiveNoWait(); // null
    context.start();

    Message afterStart = consumer.receive(5_000);  // receives message
    context.stop();                                // pauses delivery
}  // automatic close()
```

`context.setAutoStart(false)` only disables **auto-starting** on consumer creation; it does not forbid calling `context.start()` manually. Set this option **early**, before creating the consumer, to avoid receiving deliveries prematurely.

**Warning when testing in a real environment:** If using a queue shared with other workers, there is no guarantee the example consumer receives the exact message sent by the example producer. Use a dedicated queue or `TemporaryQueue` to keep tests deterministic.

### 8.2. Comparing the Classic API and Simplified API

| Question | `Connection` + `Session` (JMS 1.1/2.0) | `JMSContext` (JMS 2.0/Jakarta) |
| --- | --- | --- |
| Receive state after initialization? | `Connection` is **stopped** by default | Auto-starts when creating consumer, **default** `autoStart=true` |
| Want to prepare consumer before receiving? | Create consumer first, call `connection.start()` later | Call `context.setAutoStart(false)` **before** creating consumer; call `context.start()` later |
| Pause? | `connection.stop()` | `context.stop()` |
| Terminate? | `connection.close()` (closes child resources) | `context.close()` or `try-with-resources` |
| Can context/session be shared across workers? | Session has sequential usage rules | Must still obey session/context sequential usage rules |

Do not confuse `JMSContext`'s `autoStart` with client **auto-reconnect/failover**: one decides **when delivery is enabled**, while the other decides **when to reconnect after network/broker failures**.

## 9. Transactions, acknowledgment, and redelivery during stop/close

This article focuses on **connection lifecycle**, yet the ack/transaction boundary is where losing or duplicating business side effects happens most easily.

### 9.1. `stop()` does not commit transactions

With a transacted session:

```java
Session txSession = connection.createSession(
        true, Session.SESSION_TRANSACTED);

Queue queue = txSession.createQueue("orders.tasks");
MessageConsumer consumer = txSession.createConsumer(queue);

connection.start();
Message message = consumer.receive(5_000);

if (message != null) {
    try {
        // Idempotent business processing before JMS confirmation.
        processOrder(message);
        txSession.commit();
    } catch (Exception ex) {
        txSession.rollback();
        throw ex;
    }
}

connection.stop();
// Does not "reopen" an already committed transaction.
```

`processOrder` here is an **illustrative** business method, not part of the JMS API. If consistency with a DB transaction is required, pick an appropriate design pattern (such as outbox, inbox, or XA when supported and clearly justified); `Session.SESSION_TRANSACTED` alone does not include the database in the same transaction.

### 9.2. If failure occurs right during a state transition

Consider the sequence:

```text
t0  Consumer receives message M
t1  Handler updates database successfully
t2  Broker/network interrupted before JMS ack/commit succeeds
t3  Application stops/closes or provider reconnects
t4  Broker may redeliver M
```

`stop()`/`close()` does not guarantee business work `M` was processed exactly once. When ack/commit is uncertain, the broker may redeliver the message. Safe handling requires:

- A stable **idempotency key** (e.g., `eventId`, `orderId + version`) and persisting processed markers.
- Explicit transactions/commits; logging ack results, rollbacks, and errors.
- Redelivery policies and DLQ to prevent infinite retries.
- Distinguishing **message received** from **business work committed** and **JMS acked** in metrics.

### 9.3. `close()` and in-flight messages

If a connection is closed while messages are being processed, the broker/provider may return un-acked messages to a deliverable state per delivery and transaction policies. Closing does not mean "message processed successfully"; nor may you arbitrarily mark work complete simply because Java passed through `finally`.

In applications needing graceful shutdown, finish active handlers and complete valid commits/acks **before** closing. If forced to shut down urgently, accept redelivery and rely on idempotency rather than guessing state.

## 10. Common lifecycle errors and how to diagnose them

| Symptom | Likely cause | How to diagnose |
| --- | --- | --- |
| `receiveNoWait()` always returns `null` | `start()` not called; no messages; wrong selector; taken by another consumer | Log connection state, queue depth, selector, and consumer count |
| `receive()` waits forever | Forgot `start()` or no messages exist | Use timeouts; check before and after `start()` |
| Listener not called despite `setMessageListener` | Connection still stopped or no messages | Call `start()` from lifecycle owner; verify subscription/destination |
| Producer sends fine yet consumer receives nothing | Producer is not blocked by stopped state; or wrong queue/routing | Verify send, `JMSDestination`, and receive state |
| `stop()` takes a long time | `onMessage` is running and has not returned | Trace handler, measure p99 processing time, check downstream timeouts |
| Calling `stop()`/`close()` in `onMessage` errors or hangs | Callback tries to stop the very connection delivering its message | Signal the lifecycle-managing thread instead |
| Message redelivered after restart/close | Not acked/committed, transaction rolled back, or connection dropped | Inspect `JMSRedelivered`, delivery count, DB idempotency |
| `IllegalStateException`/`JMSException` on restarting `start()` | Connection already `close()`d, provider failing, or client object invalid | Create a new connection; inspect linked exception |
| Broker connection count keeps climbing | Missing `finally`/`close` or broken lifecycle ownership | Monitor JMX/console and stack traces of connection creation |
| `JMSContext` receives messages "too early" | Default `autoStart=true` | Call `setAutoStart(false)` before `createConsumer()` |

**Note:** `JMSException` can contain `getLinkedException()`. Logging the nested cause helps distinguish state errors, authentication, broker failover, and TLS rather than blaming everything on "forgot start."

## 11. Safe operation in services, Spring, and containers

### 11.1. Clear lifecycle owner

A service usually has one of three resource ownership models:

1. **Self-managed Java SE:** create connection once at service startup; create sessions/consumers per worker; control `start/stop/close` from the manager component; clean up in `finally`.
2. **Spring JMS listener container:** container manages connections, sessions, consumers, start/stop, and recovery. Do not manually close the container's connection inside a `@JmsListener`; control lifecycle via container/framework APIs.
3. **Jakarta EE managed JMS/Jakarta Messaging:** connection/context may be container-managed, with transactions and lifecycle constrained by the environment. Prefer injection/managed contexts over calling start/stop/close arbitrarily inside components.

### 11.2. Should `stop()` always be called before `close()`?

**Not mandatory.** `close()` terminates the lifecycle and also coordinates in-progress deliveries. Calling `stop()` before `close()` is useful when the application wants **a deterministic gate against new deliveries**, then waits for in-flight work to finish and handles cleanup. If the connection has no running listeners and tasks are done, calling `close()` directly is sufficient.

Reference shutdown pattern:

```java
public void shutdown() {
    Connection current = this.connection; // owned by lifecycle owner
    if (current == null) return;

    try {
        current.stop();   // Pause consumer delivery and wait for listeners.
        // Verify transactions/handlers have finished.
    } catch (JMSException ex) {
        logLifecycleError("stop", ex);
    } finally {
        try {
            current.close(); // Release even if stop failed.
        } catch (JMSException ex) {
            logLifecycleError("close", ex);
        } finally {
            this.connection = null;
        }
    }
}
```

`logLifecycleError` is an illustrative service method. In multithreaded systems, synchronize ownership so no other thread continues using `current` after shutdown begins.

### 11.3. Connection lifecycle vs. failover/reconnect

If the Artemis broker restarts:

- Client providers may attempt reconnect/failover per configured URL, connection factory, and parameters.
- `Connection.start()` does **not** mean "reconnect at all costs," nor does it configure HA.
- `Connection.stop()` does **not** close TCP to trigger failover.
- `Connection.close()` is an explicit request to **terminate** the client connection.

To test HA, test failover/reconnect **separately** alongside acknowledgment and transactions; do not substitute a `stop/start` loop for failover testing.

## 12. Broker acceptance test suite

For the section 7 lab, verify both positive and negative behaviors:

| ID | Sequence | Expected | Meaning |
| --- | --- | --- | --- |
| L1 | `createConnection → createSession → createConsumer → send → receiveNoWait` | `null` | Delivery not enabled yet |
| L2 | From L1 call `start → receive(timeout)` | Receives M1 | `start` enables delivery |
| L3 | `stop → send(M2) → receiveNoWait` | `null` | `stop` does not block producer yet stops delivery |
| L4 | From L3 call `start → receive(timeout)` | Receives M2 | Same connection can resume |
| L5 | `stop` while listener is running | `stop` waits for listener to return | Does not interrupt an active callback |
| L6 | `close` after use | Consumer/session/temp queue cleaned up; client connection gone from broker | Cleanup works |
| L7 | `start` on a `close`d connection | Does not recover connection; state error raised per API/provider | `close` is terminal |
| L8 | `JMSContext` with `setAutoStart(false)` before consumer | No delivery until `context.start()` | Separates autoStart from manual start |
| L9 | `JMSContext` default autoStart | Can receive right after consumer creation | Avoid confusing the two APIs |
| L10 | Processing uncommitted transaction then close/disconnect | May redeliver; not considered acked | Lifecycle does not replace transaction |

### 12.1. Observing on Artemis Console/JMX

Before and after each step, record:

- Active **connection** count and client ID if present.
- **Consumer** count attached to the queue/temporary queue.
- Queue `messageCount` and `deliveringCount` if observable on the broker.
- Successful ack/commit, rollback, and redelivery in logs/metrics.
- After `close()`, connection and temporary destinations no longer exist per broker policy.

Note: broker metrics may reflect **prefetch/inflight** before the application's `receive()` returns; do not rely solely on a queue depth number to prove `start/stop` behaved properly. The best evidence correlates **API call timestamps** with **actual received messages** and ack state.

### 12.2. Deliberately reproducing failures

Run three isolated lab cases:

- Remove `connection.start()` in the section 7 example: M1 still sends, yet the consumer receives no delivery.
- Remove `setAutoStart(false)` in the `JMSContext` example: the consumer may start receiving before the application calls `context.start()`.
- Close the connection before receiving M2, then try calling `start()` on the old connection: cannot resume; must create a new connection.

Do not test on business queues carrying real data. Temporary destinations suit isolating lifecycle tests, while durability tests should use a dedicated persistent queue and distinct message IDs.

## 13. Code review checklist

- [ ] There is **one clear owner** responsible for creating and closing the connection.
- [ ] `start()` is called when using the classic `Connection` API to receive messages.
- [ ] `JMSContext` default `autoStart=true` is understood; if delaying delivery, set false before creating the consumer.
- [ ] `stop()` is not used to block producers from sending or to roll back a session.
- [ ] `stop()`/`close()` are not called directly inside `onMessage()` on the connection delivering the message.
- [ ] `receive(timeout)`/`receiveNoWait()` are used properly without uninterruptible infinite wait loops.
- [ ] Ack/transaction and idempotency strategies exist for in-flight messages during close/failover.
- [ ] `close()` is called even on failure paths; cleanup errors do not completely mask the original error.
- [ ] Closed connections/sessions/consumers are never reused after closing.
- [ ] When using framework/container-managed JMS, container-owned resources are never closed manually.
- [ ] Lifecycle logs for create/start/stop/close and connection/consumer metrics are sufficient to detect leaks.

## 14. Self-check questions

1. Right after calling `createConnection()`, creating a consumer, and calling `receiveNoWait()`, why might it always return `null` even when the queue has messages?
2. Is a producer allowed to call `send()` while the connection is stopped? What does `stop()` change?
3. If one connection has three sessions/consumers, which consumers are affected by `stop()`?
4. Why shouldn't you call `connection.stop()` directly inside `onMessage()`?
5. Does `stop()` commit transactions or automatically return un-acked messages to the queue?
6. Does `close()` delete durable queues or durable subscriptions?
7. How does `JMSContext` differ from the classic `Connection` model when creating a consumer?
8. Why can redelivery still appear after service restart even though `connection.close()` appears in the logs?

**Answer guide:** (1) new connections start stopped by default; (2) yes, stop only pauses delivery to consumers; (3) all consumers belonging to that connection; (4) stop waits for running listeners to finish; (5) no, commit/ack are separate mechanisms; (6) no; (7) `autoStart` defaults to true; (8) incomplete transactions/acks remained and processing outcome may be uncertain.

## 15. Reference documentation

- [Java EE 7 API — javax.jms.Connection](https://docs.oracle.com/javaee/7/api/javax/jms/Connection.html): `start()`, `stop()`, `close()` contract and connection usage.
- [Java EE 7 API — javax.jms.JMSContext](https://docs.oracle.com/javaee/7/api/javax/jms/JMSContext.html): `autoStart`, `setAutoStart`, `start/stop/close` in the Simplified API.
- [Jakarta Messaging Specification](https://jakarta.ee/specifications/messaging/): definitions of connection states, delivery, sessions, and transactions; choose the edition matching `javax` or `jakarta`.
- [Apache ActiveMQ Artemis — Client Classpath](https://artemis.apache.org/components/artemis/documentation/latest/client-classpath.html): selecting version-appropriate JMS/Jakarta clients.
- [Apache ActiveMQ Artemis — Using JMS](https://artemis.apache.org/components/artemis/documentation/latest/using-jms.html): creating connection factories, JMS producers/consumers, and connecting to the broker.
- [Apache ActiveMQ Artemis — Address Model](https://artemis.apache.org/components/artemis/documentation/latest/address-model.html): queues/addresses and routing when inspecting messages on the broker.

> **Key takeaway:** `createConnection()` creates an **initially stopped** connection; `start()` enables message reception; `stop()` pauses reception while preserving resources and without blocking producers; `close()` releases the connection and child resources. With `JMSContext`, remember **`autoStart` defaults to true**, so call `setAutoStart(false)` before creating a consumer if you want to control when reception starts.
